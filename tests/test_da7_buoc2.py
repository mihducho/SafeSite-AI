"""Test nghiem thu DA7 buoc 2 - docs/LOGIC_CHAM_CONG.md muc 5, 8-14: nhieu ca, ca qua dem, ngay le, ngung viec, lich su to va dot lam
viec, migration 0007_ca_lam. So trong ten test = so cua muc trong prompt DA7 buoc 2, phan 13 (1-19).
Ca he thong 07:00-17:00 (nghi 11:30, 60 phut), ca dem 22:00-06:00 (nghi 02:00, 60 phut, chuan 420 phut), ca sang 06:00-14:00; thang 11/2026:
1, 8, 15 la Chu nhat, 10 thu Ba, 11 thu Tu.
CSDL: SQLite trong bo nho hoac TEST_DATABASE_URL; rieng migration: tep SQLite tam va TEST_DATABASE_URL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_da7_buoc2.py -v   (tu thu muc goc)"""
import contextlib
import io
import re
import sys
import tempfile
import threading
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402
from alembic import command  # noqa: E402
from openpyxl import load_workbook  # noqa: E402
from sqlalchemy import func, inspect, select, text  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app_helpers import TEST_DB, TZ, add_shift, add_worker, co_dinh_gio, reset_db, vn  # noqa: E402
from test_co_mat_chua_cham_cong import CoSuKien  # noqa: E402
from test_da7_buoc1 import MUON_VIEC, VE_SOM_VIEC, B1Case  # noqa: E402
from test_phan_quyen import NS, QT, TT, PhanQuyenCase  # noqa: E402
from test_vang_chua_phep import ATT, ATT_VANG  # noqa: E402

from app.db import Database  # noqa: E402
from app.models import (Attendance, AttendanceSegment, DotLamViec, LichSuTo, NgayLe, NgayNgungViec, NhatKyHeThong,  # noqa: E402
                        PhanCa, PpeCheck, Shift, Team, Worker)
from app.phien_ban_csdl import cau_hinh, ha_cap, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import bao_cao, cham_cong, cong_nhan, phep, quan_ly_ca as ql  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402
from app.services.ca import LichCa, thanh_gio_ca, thoi_diem  # noqa: E402
from app.services.cham_cong import (BO_QUA_TRUNG, GHI_RA, GHI_VAO, KHONG_GHI, NGOAI_GIO_VAO, SAP_HET_CA, ChamCongError,  # noqa: E402
                                    bo_qua_chua_cham_cong, cac_phien, danh_dau_thieu_gio_ra, huy_phien, sua_ca, sua_phien, them_phien, tim_bang_cong)
from app.services.tai_khoan import TEN_DOI_TUONG, TEN_HANH_DONG  # noqa: E402
from scripts import khoi_tao_ngay_le  # noqa: E402
from src.config import DEFAULT_SETTINGS, load_settings  # noqa: E402

SQLITE = TEST_DB.startswith("sqlite")
D8, D9, D10, D11, D12 = (date(2026, 11, d) for d in range(8, 13))
VAO_LAM = date(2026, 1, 1)  # ngay vao lam mac dinh cua add_worker


def v(ngay: int, gio: int, phut: int = 0, giay: int = 0) -> datetime:
    return vn(ngay, gio, phut, giay, month=11)


class B2Case(B1Case):
    """B1Case (An = mat 0, Binh = mat 1, ca he thong self.shift) + ca dem, ca sang va tien ich thang 11."""

    def setUp(self):
        super().setUp()
        self.dem = self.them_ca("Ca đêm", time(22), time(6), time(2))
        self.sang = self.them_ca("Ca sáng", time(6), time(14), time(10))

    def them_ca(self, ten: str, vao: time, het: time, nghi: time, nghi_phut: int = 60, **khac) -> Shift:
        ca = Shift(name=ten, start_time=vao, end_time=het, break_start=nghi, break_minutes=nghi_phut,
                   **{"grace_minutes": 5, "early_checkin_minutes": 60, "phut_chong_trung": 10, **khac})
        self.s.add(ca)
        self.s.commit()
        return ca

    def phan(self, ca: Shift, *ngay: date, worker: Worker | None = None) -> None:
        """Phan ca thang vao CSDL (ham nghiep vu: QuanLyCaTest)."""
        self.s.add_all(PhanCa(worker_id=(worker or self.an).id, ngay=d, shift_id=ca.id, tao_luc=v(1, 0)) for d in ngay)
        self.s.commit()

    def to(self, ten: str, *cac_nguoi: Worker, ca: Shift | None = None) -> Team:
        """Tao to, dua cac_nguoi vao to (khong ghi lich su)."""
        t = Team(name=ten, ca_mac_dinh_id=ca.id if ca else None)
        self.s.add(t)
        self.s.flush()
        for w in cac_nguoi:
            w.team_id = t.id
        self.s.commit()
        return t

    def le(self, *ngay: date, ten: str = "Ngày lễ thử") -> None:
        self.s.add_all(NgayLe(ngay=d, ten=ten) for d in ngay)
        self.s.commit()

    def ngung(self, d: date, to: Team | None = None, ly_do: str = "Mưa bão") -> None:
        self.s.add(NgayNgungViec(ngay=d, team_id=to.id if to else None, ly_do=ly_do, tao_luc=v(1, 0)))
        self.s.commit()

    def trang_thai(self, d: date, now: datetime, worker: Worker | None = None) -> str:
        return self.ngay(worker, d, now)["trang_thai_ngay"]

    def dong(self, d: date, worker: Worker | None = None) -> Attendance | None:
        self.s.expire_all()
        return tim_bang_cong(self.s, (worker or self.an).id, d)

    def cac_phien(self, d: date, worker: Worker | None = None) -> list[tuple]:
        return [(s.vao_at, s.ra_at, s.trang_thai) for s in cac_phien(self.dong(d, worker))]

    def huy(self, d: date, worker: Worker | None = None) -> None:
        """Huy moi phien cua ngay."""
        for s in cac_phien(self.dong(d, worker)):
            huy_phien(self.s, s, "Ghi nhầm", self.admin, ATT, v(12, 12))

    def quet_cho(self, *cac_luc, face_index: int = 0, att: dict | None = None) -> tuple:
        """Quet lan luot, tra (hanh dong, ly do, cau thong bao) cua lan cuoi."""
        ev = self.quet(*cac_luc, face_index=face_index, att=att)
        return ev["hanh_dong"], ev["ly_do_ghi"], ev["thong_bao"]


# ============================== 1-6. Ca dem o cong ==============================
class CaDemOCongTest(B2Case):
    def setUp(self):
        super().setUp()
        self.phan(self.dem, D10, D11)

    def so_lieu(self, d: date = D10, now: datetime = v(11, 12)) -> tuple:
        r = self.ngay(d=d, now=now)
        return r["gio_vao"], r["gio_ra"], r["so_phut_lam"], r["di_muon_phut"], r["ve_som_phut"], r["trang_thai_ngay"], r["ngay_cong"]

    def test_1_vao_toi_ra_sang_la_cong_cua_ngay_bat_dau_ca(self):
        self.assertEqual(self.quet_cho(v(10, 21, 55))[0], GHI_VAO)
        self.assertEqual(self.quet_cho(v(11, 6, 2)), (GHI_RA, None, "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 06:02"))
        self.assertEqual(self.so_lieu(), ("21:55", "06:02", 420, 0, 0, tc.TT_DU_CONG, 1))
        self.assertIsNone(self.dong(D11))
        a = self.dong(D10)
        self.assertEqual((a.shift_id, a.ca_bat_dau, a.ca_ket_thuc, a.ca_nghi_tu), (self.dem.id, time(22), time(6), time(2)))

    def test_2_di_muon_ve_som(self):
        self.quet(v(10, 22, 20), v(11, 5))
        self.assertEqual(self.so_lieu(), ("22:20", "05:00", 340, 20, 60, tc.TT_DI_MUON_VE_SOM, 1))
        self.assertIsNone(self.dong(D11))

    def test_2_ra_ngoai_giua_dem_roi_vao_lai(self):
        self.quet(v(10, 21, 55), v(10, 23, 30), v(11, 0, 15))  # ra truoc nua dem, vao lai sau nua dem: van la ngay 10
        self.assertEqual(self.cac_phien(D10), [(v(10, 21, 55), v(10, 23, 30), tc.DONG), (v(11, 0, 15), None, tc.MO)])
        self.quet(v(11, 2, 5), v(11, 2, 55), v(11, 6))  # nghi giua ca 02:00-03:00
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((len(r["phien"]), r["phut_ra_ngoai"], r["so_phut_lam"], r["trang_thai_ngay"]), (3, 45, 375, tc.TT_DU_CONG))

    def test_3_quen_ra(self):
        self.quet(v(10, 21, 55))
        self.assertEqual(danh_dau_thieu_gio_ra(self.s, ATT, v(11, 10)), 0)
        self.assertEqual(self.ngay(d=D10, now=v(11, 10))["trang_thai_ngay"], tc.TT_DANG_LAM)
        self.assertEqual(danh_dau_thieu_gio_ra(self.s, ATT, v(11, 10, 0, 1)), 1)
        self.assertEqual(self.ngay(d=D10, now=v(11, 10, 1))["trang_thai_ngay"], tc.TT_THIEU_GIO_RA)
        self.assertEqual(self.quet_cho(v(11, 21, 30))[0], GHI_VAO)
        self.assertEqual((self.cac_phien(D10), self.cac_phien(D11)),
                         ([(v(10, 21, 55), None, tc.THIEU_GIO_RA)], [(v(11, 21, 30), None, tc.MO)]))

    def test_3_han_gio_ra_tinh_ca_khi_tac_vu_nen_chua_chay(self):
        self.quet(v(10, 21, 55))
        self.phan(self.dem, D10, D11, worker=self.binh)
        self.quet(v(10, 21, 56), face_index=1)
        self.assertEqual(self.quet_cho(v(11, 10))[0], GHI_RA)  # dung het ca + 4 gio: van la gio ra
        self.assertEqual(self.quet_cho(v(11, 10, 0, 1), face_index=1), (KHONG_GHI, NGOAI_GIO_VAO, "Chưa đến giờ vào ca (từ 21:00)"))
        self.assertEqual(self.quet_cho(v(11, 21, 30), face_index=1)[0], GHI_VAO)
        self.assertEqual([x[2] for x in self.cac_phien(D10, self.binh)], [tc.MO])  # tac vu nen se danh dau sau

    def test_4_hai_ca_noi_nhau_chon_ca_co_gio_vao_gan_hon(self):
        c = add_worker(self.s, "CN003", "Lê Văn Cường", face_index=2)
        for w in (self.binh, c):
            self.phan(self.dem, D10, worker=w)
            self.phan(self.sang, D11, worker=w)
        self.assertEqual(self.quet_cho(v(11, 5, 30), face_index=1)[0], GHI_VAO)
        self.assertEqual((self.cac_phien(D10, self.binh), self.cac_phien(D11, self.binh)), ([], [(v(11, 5, 30), None, tc.MO)]))
        self.assertEqual(self.dong(D11, self.binh).shift_id, self.sang.id)
        self.assertEqual(self.quet_cho(v(11, 4, 30), face_index=2)[0], GHI_VAO)
        self.assertEqual((self.cac_phien(D10, c), self.cac_phien(D11, c)), ([(v(11, 4, 30), None, tc.MO)], []))

    def test_4_cach_deu_thi_lay_hom_nay(self):
        som = self.them_ca("Ca sáng vào sớm", time(6), time(14), time(10), early_checkin_minutes=240)
        self.phan(self.dem, D10, worker=self.binh)
        self.phan(som, D11, worker=self.binh)
        self.assertEqual(self.quet_cho(v(11, 2), face_index=1)[0], GHI_VAO)  # 22:00 va 06:00 deu cach 4 gio
        self.assertEqual((self.cac_phien(D10, self.binh), self.cac_phien(D11, self.binh)), ([], [(v(11, 2), None, tc.MO)]))

    def test_4_phien_dem_dang_mo_thi_la_gio_ra_du_ca_sang_da_mo_cua(self):
        self.phan(self.sang, D12)
        self.quet(v(11, 21, 50))
        self.assertEqual(self.quet_cho(v(12, 5, 30))[0], GHI_RA)
        self.assertEqual((self.cac_phien(D11), self.cac_phien(D12)), ([(v(11, 21, 50), v(12, 5, 30), tc.DONG)], []))

    def test_5_chong_trung_voi_gio_ra_cua_ngay_cong_truoc(self):
        self.phan(self.dem, D10, worker=self.binh)  # ngay 11: ca he thong 07:00-17:00
        self.quet(v(10, 21, 55), v(11, 6, 2), face_index=1)
        self.assertEqual(self.quet_cho(v(11, 6, 5), face_index=1), (BO_QUA_TRUNG, None, "Trần Thị Bình: đã ghi giờ ra 06:02, không ghi lặp"))
        self.assertEqual(self.quet_cho(v(11, 6, 30), face_index=1)[0], GHI_VAO)
        self.assertEqual(self.cac_phien(D11, self.binh), [(v(11, 6, 30), None, tc.MO)])

    def test_6_rang_sang_sau_mot_ca_ngay_la_ngoai_gio_vao(self):
        self.assertEqual(self.quet_cho(v(11, 3), face_index=1), (KHONG_GHI, NGOAI_GIO_VAO, "Chưa đến giờ vào ca (từ 06:00)"))

    def test_6_hom_qua_chua_vao_lam_thi_khong_xet_ca_dem_hom_qua(self):
        moi = add_worker(self.s, "CN003", "Lê Văn Cường", face_index=2, ngay_vao_lam=D11)
        self.phan(self.dem, D10, D11, worker=moi)
        self.assertEqual(self.quet_cho(v(11, 2), face_index=2), (KHONG_GHI, NGOAI_GIO_VAO, "Chưa đến giờ vào ca (từ 21:00)"))
        self.assertEqual(self.quet_cho(v(12, 2), face_index=2)[0], GHI_VAO)  # dem ngay 11: da vao lam
        self.assertEqual([x[0] for x in self.cac_phien(D11, moi)], [v(12, 2)])

    def test_6_cuoi_ca_dem_khong_tu_ghi_gio_vao(self):
        self.assertEqual(self.quet_cho(v(11, 5, 29, 59))[0], GHI_VAO)
        self.phan(self.dem, D10, D11, worker=self.binh)
        self.assertEqual(self.quet_cho(v(11, 5, 30), face_index=1),
                         (KHONG_GHI, SAP_HET_CA, "Trần Thị Bình: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ"))
        self.assertIsNone(self.dong(D10, self.binh))

    def test_6_dong_chi_con_phien_huy_thi_theo_ca_moi(self):
        """Dong da co phien giu ca da chep; chi con phien huy ma ca cua ngay da doi thi vao lai theo ca moi."""
        self.quet(v(10, 21, 55))
        doi = self.s.query(PhanCa).filter_by(worker_id=self.an.id, ngay=D10).one()
        doi.shift_id = self.shift.id
        self.s.commit()
        self.assertEqual(self.ngay(d=D10, now=v(10, 23))["ca"], "Ca đêm")
        self.huy(D10)
        self.assertEqual(self.ngay(d=D10, now=v(10, 23))["ca"], "Ca hành chính")
        self.quet(v(10, 16))
        a = self.dong(D10)
        self.assertEqual((a.shift_id, a.ca_bat_dau, a.ca_ket_thuc), (self.shift.id, time(7), time(17)))


# ============================== 1, 7. Phut lam dem ==============================
class PhutLamDemTest(B2Case):
    def dem_va_lam(self, d: date = D10, now: datetime = v(12, 12), worker: Worker | None = None) -> tuple[int, int]:
        """(phut lam dem, phut lam) trong JSON; so da luu trong dong cong phai y het."""
        r, a = self.ngay(worker, d, now), self.dong(d, worker)
        self.assertEqual((a.phut_lam_dem, a.worked_minutes), (r["phut_lam_dem"], r["so_phut_lam"]))
        return r["phut_lam_dem"], r["so_phut_lam"]

    def test_1_ca_dem_tron_ven(self):
        self.phan(self.dem, D10)
        self.quet(v(10, 21, 55))
        self.assertEqual(self.dem_va_lam(now=v(11, 3)), (0, 0))  # phien chua dong thi chua tinh, nhu phut lam
        self.quet(v(11, 6, 2))
        self.assertEqual(self.dem_va_lam(), (420, 420))

    def test_7_ca_chieu_30_phut_dem(self):
        self.phan(self.them_ca("Ca chiều", time(14), time(22, 30), time(18)), D10)
        self.quet(v(10, 14), v(10, 22, 40))
        self.assertEqual(self.dem_va_lam(), (30, 450))

    def test_7_cac_ca_khac(self):
        for ten, vao, het, nghi, dem, lam in (("Ca ngày", time(7), time(17), time(12), 0, 540),
                                              ("Ca rạng sáng", time(4), time(12), time(8), 120, 420),
                                              ("Ca dài", time(18), time(10), time(2), 420, 900), ("Ca tối", time(16), time(0), time(20), 120, 420)):
            with self.subTest(ten=ten):
                w = add_worker(self.s, ten, ten)
                self.phan(self.them_ca(ten, vao, het, nghi), D10, worker=w)
                them_phien(self.s, w, D10, vao, het, "Quên quét", self.admin, ATT, now=v(12, 12))
                self.assertEqual(self.dem_va_lam(worker=w), (dem, lam))

    def test_7_lam_tron_xuong_va_sua_phien_thi_tinh_lai(self):
        self.phan(self.dem, D10)
        self.quet(v(10, 22, 0, 30), v(11, 1, 59, 40), v(11, 3, 0, 20), v(11, 5))  # 3:59:10 + 1:59:40
        self.assertEqual(self.dem_va_lam(), (358, 358))
        sua_phien(self.s, cac_phien(self.dong(D10))[1], None, time(4), "Sửa giờ", self.admin, ATT, now=v(12, 12))
        self.assertEqual(self.dem_va_lam(), (298, 298))
        self.huy(D10)
        self.assertEqual(self.dem_va_lam(), (0, 0))

    def test_7_khung_lam_dem_trong_cau_hinh(self):
        self.phan(self.dem, D10)
        self.quet(v(10, 21, 55), v(11, 6, 2))
        for tu, den, dem in (("21:00", "05:00", 360), ("22:00", "06:00", 420), ("00:00", "04:00", 180), ("23:30", "00:30", 60)):
            with self.subTest(tu=tu, den=den):
                self.s.expire_all()
                r = bao_cao.chi_tiet_ngay(self.s, self.an, D10, {**ATT, "lam_dem": {"tu": tu, "den": den}}, v(12, 12))
                self.assertEqual((r["phut_lam_dem"], r["so_phut_lam"]), (dem, 420))

    def test_7_cau_hinh_sai_thi_bao_ro(self):
        def doc(lam_dem):
            data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
            data["lam_dem"] = lam_dem
            path = self.dir / "settings.yaml"
            path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
            return load_settings(path)

        for khoa, gia_tri in (("tu", 1320), ("tu", "24:00"), ("den", "6:00"), ("den", "06:00:00"), ("tu", None)):
            with self.subTest(khoa=khoa, gia_tri=gia_tri), self.assertRaisesRegex(ValueError, rf"Cấu hình sai .*lam_dem\.{khoa} = .*dấu nháy"):
                doc({"tu": "22:00", "den": "06:00", khoa: gia_tri})
        with self.assertRaisesRegex(ValueError, "không được trùng nhau"):
            doc({"tu": "22:00", "den": "22:00"})
        self.assertEqual(doc({"tu": "21:30"})["attendance"]["lam_dem"], {"tu": "21:30", "den": "06:00"})
        self.assertEqual(doc(None)["attendance"]["lam_dem"], {"tu": "22:00", "den": "06:00"})


# ============================== 10. Cham tay va phep cua ca dem ==============================
class ChamTayPhepCaDemTest(B2Case):
    def setUp(self):
        super().setUp()
        self.phan(self.dem, D10, D11)

    def them(self, d: date, vao: time | None, ra: time | None, worker: Worker | None = None, now: datetime = v(12, 12)):
        return them_phien(self.s, worker or self.an, d, vao, ra, "Quên quét", self.admin, ATT, now=now)

    def sua(self, seg, vao: time | None, ra: time | None, now: datetime = v(12, 12)):
        return sua_phien(self.s, seg, vao, ra, "Sửa giờ", self.admin, ATT, now=now)

    def phep(self, loai: str, tu: time | None = None, den: time | None = None, d: date = D10, worker: Worker | None = None, **kw):
        return phep.them_phep(self.s, worker or self.an, d, loai, "Việc riêng", self.admin, ATT, tu_gio=tu, den_gio=den, now=v(10, 12), **kw)

    def loi(self, ham, *a, **kw) -> str:
        with self.assertRaises(ChamCongError) as cm:
            ham(*a, **kw)
        return str(cm.exception)

    def test_10_moc_chia_ngay_cua_gio_nhap_tay(self):
        tz = v(10, 0).tzinfo
        for vao, het, hom_sau, cung_ngay in (
                (time(22), time(6), (time(0), time(6, 5), time(13, 59)), (time(14), time(21, 55), time(23, 59))),
                (time(18), time(6), (time(0), time(11, 59)), (time(12), time(18))),
                (time(16), time(0), (time(0), time(7, 59)), (time(8), time(16))),
                (time(7), time(17), (), (time(0), time(7), time(23, 59))), (time(14), time(22, 30), (), (time(0, 15), time(22)))):
            ca = thanh_gio_ca(D10, tz, vao, het, vao, 0, 5, 60)
            self.assertEqual([thoi_diem(g, ca).date() for g in hom_sau + cung_ngay], [D11] * len(hom_sau) + [D10] * len(cung_ngay), (vao, het))

    def test_10_cham_tay_vao_toi_ra_sang(self):
        seg = self.them(D10, time(22, 10), time(6, 5))
        self.assertEqual((seg.vao_at, seg.ra_at, seg.trang_thai), (v(10, 22, 10), v(11, 6, 5), tc.DONG))
        r = self.ngay(d=D10, now=v(11, 12))
        self.assertEqual((r["gio_vao"], r["gio_ra"], r["so_phut_lam"], r["di_muon_phut"], r["ve_som_phut"]), ("22:10", "06:05", 410, 10, 0))
        self.assertIsNone(self.dong(D11))
        self.sua(seg, None, time(5))
        self.sua(seg, time(0, 30), None)
        self.huy(D10)
        self.assertEqual([(n.hanh_dong, n.ngay, n.gia_tri_cu, n.gia_tri_moi) for n in self.nhat_ky()],
                         [("them_phien", D10, None, "22:10:00–06:05:00 (hôm sau)"), ("sua_ra", D10, "06:05:00 (hôm sau)", "05:00:00 (hôm sau)"),
                          ("sua_vao", D10, "22:10:00", "00:30:00 (hôm sau)"),
                          ("huy_phien", D10, "00:30:00 (hôm sau)–05:00:00 (hôm sau)", "(huỷ)")])

    def test_10_cham_tay_bi_tu_choi(self):
        self.assertEqual(self.loi(self.them, D10, time(22), time(6), now=v(11, 2)), "Không chấm công cho thời điểm chưa tới (06:00 11/11/2026)")
        self.assertEqual(self.loi(self.them, D10, time(22), time(21)),
                         "Giờ ra phải sau giờ vào (ca qua đêm: giờ trước 14:00 là của sáng hôm sau)")
        self.assertEqual(self.loi(self.them, D10, time(8), time(7), worker=self.binh), "Giờ ra phải sau giờ vào")  # ca ngay: cau nhu cu
        self.them(D10, time(1), None)
        self.assertEqual(self.loi(self.them, D10, time(3), None), "Đã có phiên đang mở (vào 01:00:00 (hôm sau)): đóng phiên đó trước")

    def test_10_dong_phien_thieu_gio_ra(self):
        self.quet(v(10, 21, 55))
        danh_dau_thieu_gio_ra(self.s, ATT, v(11, 11))
        self.sua(cac_phien(self.dong(D10))[0], None, time(6), now=v(11, 12))
        self.assertEqual(self.cac_phien(D10), [(v(10, 21, 55), v(11, 6), tc.DONG)])
        self.assertEqual([(n.gia_tri_cu, n.gia_tri_moi) for n in self.nhat_ky("sua_ra")], [("(thiếu giờ ra)", "06:00:00 (hôm sau)")])

    def test_10_chong_len_phien_cua_ngay_ben_canh(self):
        b = self.binh
        self.phan(self.dem, D10, worker=b)
        self.phan(self.sang, D11, worker=b)
        dem = self.them(D10, time(22), time(6, 5), worker=b)
        self.assertEqual(self.loi(self.them, D11, time(5, 30), time(14), worker=b),
                         "Phiên 05:30:00–14:00:00 chồng lên phiên 22:00:00–06:05:00 (hôm sau) của ngày 10/11/2026")
        self.assertEqual(self.loi(self.them, D11, time(6, 4), None, worker=b),  # phien mo: chi xet gio vao
                         "Phiên 06:04:00–(trống) chồng lên phiên 22:00:00–06:05:00 (hôm sau) của ngày 10/11/2026")
        self.them(D11, time(6, 5), time(14), worker=b)  # cham nhau thi duoc
        self.assertEqual(self.loi(self.sua, dem, None, time(6, 30)),
                         "Phiên 22:00:00–06:30:00 (hôm sau) chồng lên phiên 06:05:00–14:00:00 của ngày 11/11/2026")

    def test_10_phien_chua_co_gio_ra_cua_ngay_khac_khong_chan(self):
        b = self.binh
        self.phan(self.dem, D10, worker=b)
        self.phan(self.sang, D11, worker=b)
        self.quet(v(10, 21, 55), face_index=1)              # dem ngay 10 dang mo
        self.them(D11, time(6), time(14), worker=b)         # van them duoc ca sang ngay 11
        self.assertEqual(self.cac_phien(D10, b)[0][2], tc.MO)
        danh_dau_thieu_gio_ra(self.s, ATT, v(12, 11))
        self.them(D11, time(15), time(16), worker=b)        # ngay 10 thieu gio ra: cung khong chan
        self.huy(D10, b)
        self.them(D10, time(22), None, worker=b)            # them phien chua co gio ra, ngay sau da co phien: duoc
        self.assertEqual(self.cac_phien(D10, b), [(v(10, 22), None, tc.MO)])

    def test_10_phep_ve_som_tu_3_gio_sang(self):
        self.quet(v(10, 22), v(11, 3))
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((r["ve_som_phut"], r["som_co_phep"], r["trang_thai_ngay"], r["can_giai_trinh"]), (180, False, tc.TT_VE_SOM, True))
        p = self.phep("ve_som", time(3), tinh_cong=True)
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((r["ve_som_phut"], r["som_co_phep"], r["trang_thai_ngay"], r["can_giai_trinh"], r["so_phut_lam"],
                          r["phut_phep_tinh_cong"], r["cong_quy_doi"]), (180, True, tc.TT_VE_SOM_CO_PHEP, False, 240, 180, 1.0))
        phep.huy_phep(self.s, p, "Nhập nhầm", self.admin, ATT, now=v(11, 8))
        self.assertEqual([(n.gia_tri_cu, n.gia_tri_moi) for n in self.nhat_ky() if n.phep_id],
                         [(None, "Về sớm từ 03:00 (hôm sau) (tính công)"), ("Về sớm từ 03:00 (hôm sau) (tính công)", "(huỷ)")])

    def test_10_phep_di_muon_toi_sau_nua_dem(self):
        self.phep("di_muon", den=time(1))
        self.quet(v(11, 1, 10), v(11, 6))  # dung sai 15 phut
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((r["di_muon_phut"], r["muon_co_phep"], r["trang_thai_ngay"]), (190, True, tc.TT_DI_MUON_CO_PHEP))

    def test_10_phep_ra_ngoai_qua_nua_dem(self):
        self.phep("ra_ngoai_cong_viec", time(23), time(1))
        self.quet(v(10, 22), v(10, 23), v(11, 1))
        self.assertEqual(self.quet_cho(v(11, 6))[0], GHI_RA)
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((r["so_phut_lam"], r["phut_cong_tac"], r["phut_ra_ngoai"], r["cong_quy_doi"], r["trang_thai_ngay"]),
                         (300, 120, 0, 1.0, tc.TT_DU_CONG))

    def test_10_cong_tac_ca_dem_khong_qua_cong(self):
        self.phep("ra_ngoai_cong_viec", time(22), time(6))
        r = self.ngay(d=D10, now=v(11, 7))
        self.assertEqual((r["trang_thai_ngay"], r["phut_cong_tac"], r["ngay_cong"]), (tc.TT_CONG_TAC, 420, 1))

    def test_10_hai_phep_trung_gio_qua_nua_dem(self):
        self.phep("ra_ngoai_cong_viec", time(23), time(1))
        loi = "Ngày 10/11/2026 đã có phép trùng giờ: Ra ngoài công việc 23:00–01:00 (hôm sau) (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước"
        for loai, tu, den in (("ra_ngoai_cong_viec", time(0, 30), time(2)), ("ve_som", time(0, 30), None), ("di_muon", None, time(23, 1)),
                              ("nghi_ca_ngay", None, None)):
            with self.subTest(loai=loai):
                self.assertEqual(self.loi(self.phep, loai, tu, den), loi)
        self.phep("di_muon", den=time(23))  # cham nhau thi duoc
        self.phep("ve_som", time(1))
        self.phep("nghi_ca_ngay", d=D11)    # ngay cong khac

    def test_10_den_gio_phai_sau_tu_gio(self):
        cu = "Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ"
        dem = " (ca qua đêm: giờ trước 14:00 là của sáng hôm sau)"
        self.assertEqual(self.loi(self.phep, "ra_ngoai_cong_viec", time(13), time(15)), cu + dem)
        self.assertEqual(self.loi(self.phep, "ra_ngoai_cong_viec", time(1), time(1)), cu + dem)
        self.assertEqual(self.loi(self.phep, "ra_ngoai_cong_viec", time(23), time(1), worker=self.binh), cu)  # ca ngay
        self.assertEqual(self.loi(self.phep, "ra_ngoai_cong_viec", time(23), None), cu)

    def test_10_cho_nghi_viec_giua_ca_dem(self):
        self.quet(v(10, 22))
        cong_nhan.cho_nghi_viec(self.s, self.an, self.dk, self.admin, now=v(11, 2))
        self.assertEqual(self.cac_phien(D10), [(v(10, 22), v(11, 2), tc.DONG)])
        self.assertEqual([n.gia_tri_moi for n in self.nhat_ky("dong_khi_nghi_viec")], ["02:00:00 (hôm sau)"])


# ============================== 8, 13. Trang thai ngay: ca dem chua het, ngay le, ngung viec ==============================
class TrangThaiNgayTest(B2Case):
    def test_8_ca_dem_chua_het_thi_chua_phai_vang(self):
        self.phan(self.dem, D10)
        for now, tt, co_viec in ((v(10, 21), tc.TT_CHUA_VAO, False), (v(11, 2), tc.TT_CHUA_VAO, False), (v(11, 5, 59, 59), tc.TT_CHUA_VAO, False),
                                 (v(11, 6), tc.TT_VANG, True)):
            with self.subTest(now=now):
                self.assertEqual(self.trang_thai(D10, now), tt)
                self.assertEqual(D10 in self.muc_vang(now=now), co_viec)
        self.assertIn(D9, self.muc_vang(now=v(11, 2)))  # ca ngay 9/11 da het: van la vang

    def test_8_chua_xac_nhan_vang_duoc_khi_ca_dem_chua_het(self):
        self.phan(self.dem, D10)
        with self.assertRaisesRegex(ChamCongError, "Ngày 10/11/2026 không phải ngày vắng .đang là: Chưa vào."):
            self.xac_nhan(D10, now=v(11, 2))
        self.xac_nhan(D10, now=v(11, 6))

    def test_13_le_khong_di_lam(self):
        self.le(D9, D10, D12)
        r = self.ngay(d=D10, now=v(11, 12))
        self.assertEqual((r["trang_thai_ngay"], r["ten_trang_thai"], r["ngay_cong"], r["cong_quy_doi"]), (tc.TT_NGHI_LE, "Nghỉ lễ", 0, 0))
        self.assertEqual(self.trang_thai(D12, v(11, 12)), tc.TT_NGHI_LE)  # ngay chua toi cung hien
        self.assertEqual(set(self.muc_vang(now=v(12, 12))) & {D9, D10, D11, D12}, {D11})
        phep.them_phep(self.s, self.an, D10, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=v(9, 6))
        self.di(D9, time(7), time(17))
        self.assertEqual([self.trang_thai(d, v(11, 12)) for d in (D9, D10)], [tc.TT_NGHI_LE] * 2)  # le truoc nghi phep, cong tac
        moi = add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D11)
        self.assertEqual(self.trang_thai(D10, v(11, 12), moi), tc.TT_NGOAI_THOI_GIAN)

    def test_13_le_co_di_lam_tinh_nhu_thuong(self):
        self.le(D10)
        self.quet(v(10, 7, 20), v(10, 17))
        self.quet(v(11, 7, 20), v(11, 17), face_index=1)
        r, thuong = self.ngay(d=D10, now=v(11, 18)), self.ngay(self.binh, D11, v(11, 18))
        self.assertEqual((r["trang_thai_ngay"], r["ngay_cong"], r["so_phut_lam"], r["di_muon_phut"], r["can_giai_trinh"]),
                         (tc.TT_DI_MUON, 1, 520, 20, True))
        self.assertEqual({k: r[k] for k in ("trang_thai_ngay", "ngay_cong", "so_phut_lam", "di_muon_phut", "can_giai_trinh")},
                         {k: thuong[k] for k in ("trang_thai_ngay", "ngay_cong", "so_phut_lam", "di_muon_phut", "can_giai_trinh")})
        self.assertEqual((r["lam_ngay_le"], r["ten_ngay_le"], thuong["lam_ngay_le"], thuong["ten_ngay_le"]), (True, "Ngày lễ thử", False, None))

    def test_13_le_trung_chu_nhat(self):
        self.le(D8)
        self.quet(v(8, 7), v(8, 17))
        r, vang = self.ngay(d=D8, now=v(9, 12)), self.ngay(self.binh, D8, v(9, 12))
        self.assertEqual((r["lam_ngay_le"], r["lam_ngay_nghi"], r["trang_thai_ngay"]), (True, True, tc.TT_DU_CONG))
        self.assertEqual((vang["trang_thai_ngay"], vang["lam_ngay_le"], vang["ten_ngay_le"]), (tc.TT_NGHI_LE, False, "Ngày lễ thử"))

    def test_13_ngung_viec_mot_to(self):
        sat = self.to("Tổ sắt", self.an)
        self.ngung(D10, sat)
        r, khac = self.ngay(d=D10, now=v(11, 12)), self.ngay(self.binh, D10, v(11, 12))
        self.assertEqual((r["trang_thai_ngay"], r["ten_trang_thai"], r["ngung_viec"], r["ngay_cong"]), (tc.TT_NGUNG_VIEC, "Ngừng việc", "Mưa bão", 0))
        self.assertEqual((khac["trang_thai_ngay"], khac["ngung_viec"]), (tc.TT_VANG, None))
        self.assertEqual((D10 in self.muc_vang(now=v(11, 12)), D10 in self.muc_vang(self.binh, now=v(11, 12))), (False, True))

    def test_13_ngung_viec_ca_cong_truong_va_thu_tu_trang_thai(self):
        self.ngung(D10)
        self.ngung(D12)
        self.le(D12)
        self.assertEqual([self.trang_thai(D10, now, w) for w in (self.an, self.binh) for now in (v(9, 12), v(10, 8), v(11, 12))],
                         [tc.TT_NGUNG_VIEC] * 6)  # ngay chua toi, hom nay, ngay cu
        self.assertEqual(self.trang_thai(D12, v(11, 12)), tc.TT_NGHI_LE)  # le truoc ngung viec
        self.di(D10, time(7), time(17))  # di cong tac du ngay: truoc ngung viec, nhung ngay phai da toi
        self.assertEqual([self.trang_thai(D10, now) for now in (v(9, 12), v(10, 8), v(11, 12))], [tc.TT_NGUNG_VIEC, tc.TT_CONG_TAC, tc.TT_CONG_TAC])
        phep.them_phep(self.s, self.binh, D10, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=v(9, 6))
        self.assertEqual(self.trang_thai(D10, v(11, 12), self.binh), tc.TT_NGHI_PHEP)

    def test_13_ngung_viec_khi_da_vao_roi_cho_ve(self):
        self.quet(v(10, 7, 30), v(10, 9, 30))
        now = v(10, 18)
        r = self.ngay(d=D10, now=now)
        self.assertEqual((r["trang_thai_ngay"], r["can_giai_trinh"]), (tc.TT_DI_MUON_VE_SOM, True))
        self.assertEqual([len(self.muc(x, now)) for x in (MUON_VIEC, VE_SOM_VIEC)], [1, 1])
        self.ngung(D10)
        r = self.ngay(d=D10, now=now)
        self.assertEqual([r[k] for k in ("trang_thai_ngay", "muon_co_phep", "som_co_phep", "can_giai_trinh", "so_phut_lam", "cong_quy_doi",
                                         "ngay_cong")],
                         [tc.TT_DI_MUON_CO_PHEP, True, True, False, 120, 0.22, 0])  # cong theo phut lam that: 120 / 540
        self.assertEqual([self.muc(x, now) for x in (MUON_VIEC, VE_SOM_VIEC)], [[], []])
        self.quet(v(10, 7), face_index=1)
        ev = self.quet(v(10, 9, 30), face_index=1)
        self.assertEqual((ev["thong_bao"], ev["thong_bao_phu"]), ("Tạm biệt Trần Thị Bình. Đã ghi giờ ra 09:30 (về sớm có phép)", None))


# ============================== 9, 11, 12, 14, 18. Bao cao ==============================
class BaoCaoTest(CoSuKien, B2Case):
    def bang_ngay(self, d: date, to: Team | None = None, now: datetime = v(20, 12)) -> dict[str, dict]:
        self.s.expire_all()
        return {r["ma"]: r for r in bao_cao.bang_cong_ngay(self.s, d, ATT, now, to.id if to else None)}

    def bang_thang(self, to: Team | None = None, now: datetime = v(20, 12)) -> dict:
        self.s.expire_all()
        t = bao_cao.bang_cong_thang(self.s, 2026, 11, ATT, now, to.id if to else None)
        return {**t, "ds": {r["ma"]: r for r in t["ds"]}}

    def chuyen_to(self, w: Worker, to_cu: Team | None, tu: date, den: date) -> None:
        self.s.add(LichSuTo(worker_id=w.id, team_id=to_cu.id if to_cu else None, tu_ngay=tu, den_ngay=den, tao_luc=v(1, 0)))
        self.s.commit()

    def test_9_dang_lam_ca_dem_qua_nua_dem_thi_dang_co_mat(self):
        self.phan(self.dem, D10, D11)
        self.quet(v(10, 21, 55))

        def co_mat(now: datetime) -> tuple:
            self.s.expire_all()
            t = bao_cao.tong_quan(self.s, ATT, now)
            return t["da_vao"], t["dang_co_mat"], [(x["ma"], x["gio_vao"]) for x in t["dang_co_mat_ds"]]
        self.assertEqual(co_mat(v(10, 23)), (1, 1, [("CN001", "21:55")]))
        self.assertEqual(co_mat(v(11, 2)), (1, 1, [("CN001", "21:55")]))
        self.quet(v(11, 1), face_index=1)  # Binh: ca ngay, 01:00 la ngoai gio vao
        self.assertEqual(co_mat(v(11, 10)), (1, 1, [("CN001", "21:55")]))      # dung han het ca + 4 gio
        self.assertEqual(co_mat(v(11, 10, 0, 1)), (0, 0, []))                  # qua han: thieu gio ra, khong con coi la co mat
        self.quet(v(11, 6, 1))
        self.assertEqual(co_mat(v(11, 6, 30)), (0, 0, []))                     # da ra ve; ngay 11 chua vao
        self.quet(v(11, 21, 58))
        self.assertEqual(co_mat(v(11, 22)), (1, 1, [("CN001", "21:58")]))

    def test_11_quet_luc_rang_sang_la_cua_ngay_bat_dau_ca(self):
        self.phan(self.dem, D9, D10, D11)
        self.assertEqual(self.quet_cho(v(11, 5, 40))[1], SAP_HET_CA)
        self.assertEqual(self.quet_cho(v(11, 9, 59))[1], NGOAI_GIO_VAO)
        self.assertEqual(self.quet_cho(v(11, 10, 0, 1))[1], NGOAI_GIO_VAO)     # qua het ca + 4 gio: khong phai luot cuoi ca nua
        nhac = [("CN001", "2026-11-10", "Quét ở cổng lần đầu 05:40, lần cuối 09:59, chưa có giờ vào")]
        self.assertEqual(self.muc(now=v(11, 12)), nhac)
        self.assertEqual(self.muc_vang(now=v(11, 12))[D10]["mo_ta"],
                         "Vắng cả ngày, chưa có phép (có quét ở cổng lần đầu 05:40, lần cuối 09:59)")
        with self.assertRaisesRegex(ChamCongError, "Ngày 11/11/2026 không có lời nhắc"):
            bo_qua_chua_cham_cong(self.s, self.an, D11, "Nhầm ngày", self.admin, ATT_VANG, v(11, 12))
        bo_qua_chua_cham_cong(self.s, self.an, D10, "Ghé lấy đồ", self.admin, ATT_VANG, v(11, 12))
        self.assertEqual(self.muc(now=v(11, 12)), [])

    def test_11_camera_thay_luc_rang_sang(self):
        self.phan(self.dem, D9, D10, D11)
        self.phan(self.dem, D10, worker=self.binh)
        self.ghi_thay(self.s, self.an.id, v(10, 23, 30), v(11, 3), v(11, 6, 30))
        self.ghi_thay(self.s, self.binh.id, v(11, 3))
        self.assertEqual(self.muc(now=v(11, 12)), [("CN001", "2026-11-10", "Camera phòng lab thấy lần đầu 23:30, lần cuối 06:30, chưa có giờ vào"),
                                                   ("CN002", "2026-11-10", "Camera phòng lab thấy lúc 03:00, chưa có giờ vào")])
        self.quet(v(10, 22, 30), face_index=1)         # Binh dang lam ca dem: lan thay luc 03:00 da co cong
        self.quet(v(10, 22, 30), v(11, 6, 2))          # An ra luc 06:02, 06:30 van con trong phong lab
        self.assertEqual(self.muc(now=v(11, 12)), [("CN001", "2026-11-10", "Camera phòng lab thấy lúc 06:30, chưa có giờ vào")])

    def test_11_ngay_cong_cua_mot_thoi_diem(self):
        self.phan(self.dem, D9, D10)                   # ngay 11: ca he thong 07:00-17:00
        lich = LichCa(self.s, ATT, D9, D12, [self.an.id])
        for t, d in ((v(10, 20, 59), D10), (v(10, 21), D10), (v(11, 0), D10), (v(11, 5, 59), D10), (v(11, 6), D11), (v(11, 6, 30), D11),
                     (v(10, 6, 30), D9), (v(10, 10), D9), (v(10, 10, 0, 1), D10), (v(12, 3), D12), (v(11, 23), D11)):
            self.assertEqual(lich.ngay_cua_luc(self.an, t, {}, timedelta(hours=4)), d, t)
        moi = add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D10)
        self.phan(self.dem, D9, D10, worker=moi)
        lich = LichCa(self.s, ATT, D9, D12, [moi.id])
        self.assertEqual([lich.ngay_cua_luc(moi, t, {}, timedelta(hours=4)) for t in (v(10, 3), v(11, 3))], [D10, D10])  # 09/11 chua vao lam

    def test_11_cua_so_khong_lay_ngay_truoc_do(self):
        att = {**ATT, "vang_xet_toi_da_ngay": 1}
        self.phan(self.dem, D9, D10)
        self.quet(v(10, 5, 40), v(11, 5, 40))
        self.assertEqual([x[1] for x in self.muc(now=v(11, 12), att=att)], ["2026-11-10"])  # luot 05:40 ngay 10 la cua ngay 9: ngoai cua so
        self.assertEqual([x[1] for x in self.muc(now=v(10, 12), att=att)], ["2026-11-09"])

    def test_no_buoc_1_vang_co_phep_cong_tac_van_ghi_da_quet_o_cong(self):
        self.di(D10, time(15), time(17))               # 120 phut: chua du nua ca, ngay van la vang
        self.assertEqual(self.quet_cho(v(10, 17))[1], SAP_HET_CA)
        self.assertEqual(self.muc(now=v(11, 9)), [])   # khong co muc nhac rieng
        self.assertEqual(self.muc_vang(now=v(11, 9))[D10]["mo_ta"], "Vắng cả ngày, chưa có phép (có quét ở cổng lúc 17:00)")
        self.ghi_thay(self.s, self.an.id, v(10, 9))    # camera cung thay: muc nhac chi noi ve camera
        self.assertEqual(self.muc(now=v(11, 9)), [("CN001", "2026-11-10", "Camera phòng lab thấy lúc 09:00, chưa có giờ vào")])

    def test_12_thu_tu_chon_ca(self):
        bt = self.to("Tổ bê tông", self.an, ca=self.dem)
        self.phan(self.sang, D11)
        self.assertEqual([self.bang_ngay(d)["CN001"]["ca"] for d in (D10, D11, D12)], ["Ca đêm", "Ca sáng", "Ca đêm"])
        self.assertEqual({self.bang_ngay(d)["CN002"]["ca"] for d in (D10, D11)}, {"Ca hành chính"})
        bt.ca_mac_dinh_id = None
        self.s.commit()
        self.assertEqual(self.bang_ngay(D10)["CN001"]["ca"], "Ca hành chính")
        self.shift.dang_dung = False                   # ca he thong = ca dang dung co id nho nhat
        self.s.commit()
        self.assertEqual([self.bang_ngay(D10)[ma]["ca"] for ma in ("CN001", "CN002")], ["Ca đêm"] * 2)

    def test_12_hai_ca_cung_hien_du_trong_bang_cong(self):
        self.to("Tổ bê tông", self.an, ca=self.dem)
        self.quet(v(10, 21, 55), v(11, 6, 2), v(11, 21, 50), v(12, 6))
        self.quet(v(10, 7), v(10, 17), face_index=1)
        ngay = self.bang_ngay(D10)
        self.assertEqual([[ngay[m][k] for k in ("ca", "gio_vao", "gio_ra", "so_phut_lam", "ngay_cong")] for m in ("CN001", "CN002")],
                         [["Ca đêm", "21:55", "06:02", 420, 1], ["Ca hành chính", "07:00", "17:00", 540, 1]])
        t = self.bang_thang()
        an, binh = t["ds"]["CN001"], t["ds"]["CN002"]
        self.assertEqual((t["ca"], an["so_ngay_cong"], an["tong_phut"], an["tong_phut_lam_dem"], an["tong_cong_quy_doi"], sorted(an["ngay"])),
                         ("Ca hành chính, Ca đêm", 2, 840, 840, 2.0, [10, 11]))
        self.assertEqual((binh["so_ngay_cong"], binh["tong_phut"], binh["tong_phut_lam_dem"]), (1, 540, 0))
        wb = load_workbook(io.BytesIO(bao_cao.excel_bang_cong_thang({**t, "ds": list(t["ds"].values())})))
        self.assertEqual(wb["Bang cong"]["A1"].value, "BẢNG CÔNG THÁNG 11/2026 - Ca hành chính, Ca đêm")
        self.assertEqual(self.bang_thang(self.to("Tổ sắt", self.binh))["ca"], "Ca hành chính")  # loc to: chi ca co trong bang

    def test_13_tong_cua_thang(self):
        self.le(D9, D10)
        self.ngung(D11)
        self.ngung(D12)
        self.quet(v(10, 7), v(10, 17), v(12, 7), v(12, 9))
        r = self.bang_thang()["ds"]["CN001"]
        self.assertEqual({k: r[k] for k in ("so_ngay_cong", "so_ngay_nghi_le", "so_ngay_lam_le", "so_ngay_ngung_viec", "so_lan_ve_som_co_phep",
                                            "so_lan_ve_som_khong_phep", "tong_phut")},
                         {"so_ngay_cong": 1, "so_ngay_nghi_le": 1, "so_ngay_lam_le": 1, "so_ngay_ngung_viec": 1, "so_lan_ve_som_co_phep": 1,
                          "so_lan_ve_som_khong_phep": 0, "tong_phut": 660})
        self.assertEqual([r["trang_thai_ngay"][d] for d in (9, 10, 11, 12, 13)],
                         [tc.TT_NGHI_LE, tc.TT_DU_CONG, tc.TT_NGUNG_VIEC, tc.TT_VE_SOM_CO_PHEP, tc.TT_VANG])
        self.assertEqual(r["so_ngay_vang"], self.bang_thang()["ds"]["CN002"]["so_ngay_vang"])

    def test_14_doi_to_giua_thang(self):
        sat, betong = self.to("Tổ sắt"), self.to("Tổ bê tông", self.an, self.binh)
        self.chuyen_to(self.an, sat, date(2026, 1, 1), D10)  # An o to sat den het ngay 10, tu ngay 11 o to be tong
        self.quet(*(v(d, g) for d in (9, 10, 11, 12) for g in (7, 17)))
        cu, moi, het = self.bang_thang(sat), self.bang_thang(betong), self.bang_thang()
        self.assertEqual((set(cu["ds"]), set(moi["ds"]), set(het["ds"])), ({"CN001"}, {"CN001", "CN002"}, {"CN001", "CN002"}))
        a, b, c = (x["ds"]["CN001"] for x in (cu, moi, het))
        self.assertEqual([(x["to_doi"], x["so_ngay_cong"], x["tong_phut"], sorted(x["ngay"])) for x in (a, b, c)],
                         [("Tổ sắt", 2, 1080, [9, 10]), ("Tổ bê tông", 2, 1080, [11, 12]), ("Tổ bê tông", 4, 2160, [9, 10, 11, 12])])
        self.assertEqual([a["trang_thai_ngay"][d] for d in (8, 10, 11, 30)], [tc.TT_NGHI_TUAN, tc.TT_DU_CONG, tc.TT_KHAC_TO, tc.TT_KHAC_TO])
        self.assertEqual([b["trang_thai_ngay"][d] for d in (8, 10, 11, 30)], [tc.TT_KHAC_TO, tc.TT_KHAC_TO, tc.TT_DU_CONG, tc.TT_CHUA_DEN])
        self.assertNotIn(tc.TT_KHAC_TO, c["trang_thai_ngay"].values())
        for k in ("so_ngay_vang", "so_ngay_cong", "tong_phut", "tong_cong_quy_doi"):
            self.assertEqual(a[k] + b[k], c[k], k)
        self.assertEqual([c["ngay"][d]["to_doi"] for d in (10, 11)], ["Tổ sắt", "Tổ bê tông"])
        self.assertEqual([sorted(self.bang_ngay(d, to)) for d in (D10, D11) for to in (sat, betong)], [["CN001"], ["CN002"], [], ["CN001", "CN002"]])
        self.assertEqual(self.bang_ngay(D10)["CN001"]["to_doi"], "Tổ sắt")

    def test_14_to_cua_ngay_quyet_dinh_ca_va_ngung_viec(self):
        sat, betong = self.to("Tổ sắt", ca=self.dem), self.to("Tổ bê tông", self.an)
        self.chuyen_to(self.an, sat, date(2026, 1, 1), D10)
        self.ngung(D9, sat)
        self.ngung(D12, sat)
        r = self.bang_thang()["ds"]["CN001"]["trang_thai_ngay"]
        self.assertEqual((r[9], r[12]), (tc.TT_NGUNG_VIEC, tc.TT_VANG))
        self.assertEqual([self.bang_ngay(d)["CN001"]["ca"] for d in (D10, D11)], ["Ca đêm", "Ca hành chính"])
        self.assertEqual(betong.ca_mac_dinh_id, None)

    def test_14_loc_to_khong_hien_nguoi_chua_tung_o_to_trong_thang(self):
        sat, betong = self.to("Tổ sắt"), self.to("Tổ bê tông", self.an)
        self.chuyen_to(self.an, sat, date(2026, 1, 1), date(2026, 10, 31))  # chuyen di tu truoc thang 11
        self.assertEqual((set(self.bang_thang(sat)["ds"]), set(self.bang_thang(betong)["ds"])), (set(), {"CN001"}))
        moi = add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D9)  # chua vao lam: khong phai "o to khac"
        self.to("Tổ mộc", moi)
        self.chuyen_to(moi, sat, D9, D10)
        r = self.bang_thang(sat)["ds"]["CN003"]["trang_thai_ngay"]
        self.assertEqual([r[d] for d in (8, 9, 11)], [tc.TT_NGOAI_THOI_GIAN, tc.TT_VANG, tc.TT_KHAC_TO])

    def test_18_so_truy_van_khong_tang_theo_so_nguoi_so_ngay(self):
        to = self.to("Tổ bê tông", self.an, self.binh)
        to_id, an_id = to.id, self.an.id

        def dem(so_ngay_xet: int) -> tuple:
            att = {**ATT, "vang_xet_toi_da_ngay": so_ngay_xet}
            now = v(20, 12)
            return tuple(self.dem_truy_van(ham)[0] for ham in (
                lambda s: bao_cao.bang_cong_ngay(s, D10, att, now), lambda s: bao_cao.bang_cong_thang(s, 2026, 11, att, now),
                lambda s: bao_cao.bang_cong_thang(s, 2026, 11, att, now, to_id), lambda s: bao_cao.viec_can_xu_ly(s, att, now),
                lambda s: bao_cao.tong_quan(s, att, now), lambda s: bao_cao.chi_tiet_ngay(s, s.get(Worker, an_id), D10, att, now)))

        def them(w: Worker, i: int) -> None:
            self.phan(self.dem if i % 2 else self.sang, D10, D11, D12, worker=w)
            self.chuyen_to(w, None, date(2026, 1, 1), D9)
            self.s.add(DotLamViec(worker_id=w.id, vao_lam=date(2025, 1, 1), nghi_viec=date(2025, 6, 30)))
            them_phien(self.s, w, D10, *((time(22), time(5)) if i % 2 else (time(6, 30), time(13))), "Quên quét", self.admin, ATT,
                       now=v(12, 12))
            self.ghi_thay(self.s, w.id, v(11, 5, 45), v(12, 5, 45))
            self.s.add(PpeCheck(worker_id=w.id, checked_at=v(12, 5, 40), face_status="DA_NHAN_RA", result="DAT", action=KHONG_GHI,
                                action_reason=SAP_HET_CA))
            self.s.commit()
        for i, w in enumerate((self.an, self.binh)):
            them(w, i)
        it = dem(12)                                   # 12 ngay va 31 ngay deu co du lieu cua ngay 10-12
        self.assertEqual(dem(31), it)
        for i in range(18):
            w = add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}")
            w.team_id = to_id
            them(w, i)
        self.assertEqual(dem(12), it)


class QuyenXemNgayCuTest(PhanQuyenCase):
    """14. Binh thuoc to 1 (co to truong), Cuong thuoc to 2."""

    def test_14_to_truong_xem_ngay_cu_cua_nguoi_da_chuyen_di(self):
        with self.app.state.db.session() as s:
            b = s.get(Worker, self.binh_id)
            to_1 = b.team_id
            b.team_id = s.get(Worker, self.cuong_id).team_id
            s.add(LichSuTo(worker_id=b.id, team_id=to_1, tu_ngay=date(2026, 1, 1), den_ngay=D10, tao_luc=v(11, 8)))
            s.commit()
        self.dang_nhap(TT)

        def ma(url: str) -> int:
            return self.client.get(url.format(self.binh_id)).status_code
        self.assertEqual([ma("/api/bang-cong/cong-nhan/{}/2026-11-" + d) for d in ("10", "11")], [200, 403])
        self.assertEqual(self.client.get(f"/api/bang-cong/cong-nhan/{self.binh_id}/2026-11-10").json()["ma"], "CN002")
        self.assertEqual([ma("/api/cong-nhan/{}"), ma("/api/cong-nhan/{}/bang-cong")], [403, 403])  # quyen khac: theo to hien tai
        self.assertEqual(self.client.get(f"/api/bang-cong/cong-nhan/{self.cuong_id}/2026-11-10").status_code, 403)
        self.assertEqual([[r["ma"] for r in self.client.get(f"/api/bang-cong?ngay=2026-11-{d}").json()["ds"]] for d in ("10", "11")], [["CN002"], []])
        thang = self.client.get("/api/bang-cong/thang?thang=2026-11").json()["ds"]
        self.assertEqual([(r["ma"], r["trang_thai_ngay"]["11"]) for r in thang], [("CN002", "khac_to")])
        self.dang_nhap(NS)
        self.assertEqual(ma("/api/bang-cong/cong-nhan/{}/2026-11-11"), 200)

    def test_14_doi_to_qua_api_ghi_lich_su_va_nhat_ky(self):
        co_dinh_gio(self, self.hom_nay)
        hom_qua = self.hom_nay - timedelta(days=1)
        self.dang_nhap(NS)
        for _ in range(2):  # gui lai lan hai: to da la to moi, khong ghi them
            self.assertEqual(self.client.patch(f"/api/cong-nhan/{self.binh_id}", json={"team_id": self.t2}).json()["team_name"], "Tổ cốt thép")
        with self.app.state.db.session() as s:
            self.assertEqual([(x.team_id, x.tu_ngay, x.den_ngay, x.nguoi_doi) for x in s.scalars(select(LichSuTo))],
                             [(self.t1, VAO_LAM, hom_qua, self.ids[NS])])
        self.dang_nhap(QT)
        nk = self.client.get("/api/nhat-ky-he-thong?hanh_dong=doi_to_cong_nhan").json()["ds"]
        self.assertEqual([(n["ten_hanh_dong"], n["ten_doi_tuong"], n["gia_tri_cu"], n["gia_tri_moi"]) for n in nk],
                         [("Đổi tổ của công nhân", "Công nhân", "CN002: Tổ đội: Tổ cốp pha",
                           f"CN002: Tổ đội: Tổ cốt thép, tính từ {self.hom_nay:%d/%m/%Y}")])
        self.dang_nhap(TT)
        self.assertEqual([self.client.get(f"/api/bang-cong/cong-nhan/{self.binh_id}/{d}").status_code for d in (hom_qua, self.hom_nay)], [200, 403])


# ============================== 14-15. Doi to, nghi viec roi di lam lai ==============================
class LichSuToTest(B2Case):
    """An vao lam 01/01/2026, dang o to sat."""

    def setUp(self):
        super().setUp()
        self.sat, self.betong, self.moc = self.to("Tổ sắt", self.an), self.to("Tổ bê tông"), self.to("Tổ mộc")

    def doi(self, to: Team | None, now: datetime, tu: date | None = None, worker: Worker | None = None, **data) -> None:
        cong_nhan.sua_cong_nhan(self.s, worker or self.an, {"team_id": to.id if to else None, **data}, self.admin, ATT, tu, now)

    def lich_su(self, worker: Worker | None = None) -> tuple:
        """(to hien tai, [(to, tu_ngay, den_ngay) cua cac dot da qua])."""
        self.s.expire_all()
        w = worker or self.an
        ten = {t.id: t.name for t in self.s.scalars(select(Team))}
        return ten.get(w.team_id), [(ten.get(x.team_id), x.tu_ngay, x.den_ngay) for x in self.s.scalars(
            select(LichSuTo).where(LichSuTo.worker_id == w.id).order_by(LichSuTo.tu_ngay))]

    def nhat_ky_to(self) -> list[tuple]:
        return [(n.doi_tuong_id, n.user_id, n.gia_tri_cu, n.gia_tri_moi) for n in self.s.scalars(
            select(NhatKyHeThong).where(NhatKyHeThong.hanh_dong == "doi_to_cong_nhan").order_by(NhatKyHeThong.id))]

    def test_14_mac_dinh_tinh_tu_hom_nay(self):
        self.doi(self.betong, v(11, 9))
        self.assertEqual(self.lich_su(), ("Tổ bê tông", [("Tổ sắt", VAO_LAM, D10)]))
        self.doi(None, v(12, 9))
        self.assertEqual(self.lich_su(), (None, [("Tổ sắt", VAO_LAM, D10), ("Tổ bê tông", D11, D11)]))
        self.assertEqual(self.nhat_ky_to(),
                         [(self.an.id, self.admin.id, "CN001: Tổ đội: Tổ sắt", "CN001: Tổ đội: Tổ bê tông, tính từ 11/11/2026"),
                          (self.an.id, self.admin.id, "CN001: Tổ đội: Tổ bê tông", "CN001: Tổ đội: (trống), tính từ 12/11/2026")])
        lich = LichCa(self.s, ATT, D8, D12)
        self.assertEqual([lich.to_id(self.an, d) for d in (VAO_LAM, D10, D11, D12)], [self.sat.id, self.sat.id, self.betong.id, None])

    def test_14_chon_ngay_chuyen_to(self):
        self.doi(self.betong, v(20, 9), D11)
        self.doi(self.sat, v(20, 9), D12)
        sau = ("Tổ sắt", [("Tổ sắt", VAO_LAM, D10), ("Tổ bê tông", D11, D11)])
        self.assertEqual(self.lich_su(), sau)
        for tu in (D11, date(2026, 11, 21)):  # lui vao dot da qua; ngay chua toi
            with self.subTest(tu=tu), self.assertRaises(cong_nhan.CongNhanError) as cm:
                self.doi(self.moc, v(20, 9), tu, full_name="Tên khác")
            self.assertEqual(str(cm.exception), "Ngày chuyển tổ phải từ 12/11/2026 (ngày đầu ở tổ hiện tại) đến 20/11/2026")
        self.assertEqual((self.lich_su(), self.an.full_name, len(self.nhat_ky_to())), (sau, "Nguyễn Văn An", 2))  # tu choi: khong doi gi

    def test_14_ngay_dau_dot_la_sua_nham(self):
        self.doi(self.betong, v(11, 9), VAO_LAM)
        self.assertEqual(self.lich_su(), ("Tổ bê tông", []))
        self.assertEqual(self.nhat_ky_to()[-1][3], "CN001: Tổ đội: Tổ bê tông, tính từ 01/01/2026")
        self.doi(self.sat, v(12, 9))
        self.doi(self.moc, v(12, 10))  # cung ngay: chon nham, sua lai
        self.assertEqual(self.lich_su(), ("Tổ mộc", [("Tổ bê tông", VAO_LAM, D11)]))
        self.doi(self.betong, v(12, 11))  # chuyen ve to cu ngay trong ngay: nhu chua tung chuyen
        self.assertEqual(self.lich_su(), ("Tổ bê tông", []))

    def test_14_gui_lai_dung_to_cu_khong_ghi_gi(self):
        self.doi(self.sat, v(11, 9), D9, full_name="Nguyễn Văn Ân")
        self.assertEqual((self.lich_su(), self.nhat_ky_to(), self.an.full_name), (("Tổ sắt", []), [], "Nguyễn Văn Ân"))

    def test_14_nguoi_moi_vao_lam(self):
        for ngay, doi_ngay in ((D11, None), (D12, None), (D12, D12)):  # vao lam hom nay; ngay mai moi vao
            moi = add_worker(self.s, f"CN1{ngay.day}{0 if doi_ngay is None else 1}", "Lê Văn Cường", ngay_vao_lam=ngay, team_id=self.sat.id)
            self.doi(self.betong, v(11, 9), doi_ngay, worker=moi)
            self.assertEqual(self.lich_su(moi), ("Tổ bê tông", []))
        with self.assertRaises(cong_nhan.CongNhanError):
            self.doi(self.moc, v(11, 9), D11, worker=moi)
        self.doi(self.betong, v(11, 9), ngay_vao_lam=D9)  # sua ngay vao lam cung luc: dot o to cu tinh tu ngay vao lam moi
        self.assertEqual(self.lich_su(), ("Tổ bê tông", [("Tổ sắt", D9, D10)]))

    def nghi_roi_di_lam_lai(self, nghi: datetime = v(11, 16), lai: datetime = v(18, 8), worker: Worker | None = None) -> list[tuple]:
        w = worker or self.an
        cong_nhan.cho_nghi_viec(self.s, w, self.dk, self.admin, now=nghi)
        cong_nhan.di_lam_lai(self.s, w, self.dk, now=lai)
        return [(x.vao_lam, x.nghi_viec) for x in self.s.scalars(select(DotLamViec).where(DotLamViec.worker_id == w.id).order_by(DotLamViec.id))]

    def test_15_ngay_cua_dot_cu_con_nguyen(self):
        self.quet(v(9, 7), v(9, 17))

        def thang(now: datetime) -> dict:
            self.s.expire_all()
            return bao_cao.bang_cong_thang(self.s, 2026, 11, ATT, now)["ds"][0]
        truoc = thang(v(11, 15))["trang_thai_ngay"]
        self.assertEqual(self.nghi_roi_di_lam_lai(), [(VAO_LAM, D11)])
        sau = thang(v(20, 12))
        self.assertEqual({d: sau["trang_thai_ngay"][d] for d in range(1, 11)}, {d: truoc[d] for d in range(1, 11)})
        self.assertEqual([sau["trang_thai_ngay"][d] for d in (9, 10, 11, 12, 17, 18, 19, 20)],
                         [tc.TT_DU_CONG, tc.TT_VANG, tc.TT_VANG, *[tc.TT_NGOAI_THOI_GIAN] * 2, tc.TT_VANG, tc.TT_VANG, tc.TT_CHUA_VAO])
        vang = [x["ngay"] for x in bao_cao.viec_can_xu_ly(self.s, ATT_VANG, v(20, 12)) if x["loai"] == "vang_khong_phep" and x["ma"] == "CN001"]
        self.assertTrue({"2026-11-10", "2026-11-11", "2026-11-18", "2026-11-19"} <= set(vang), vang)
        self.assertFalse({"2026-11-12", "2026-11-17"} & set(vang), vang)

    def test_15_cham_bu_va_ghi_phep_cho_dot_cu(self):
        self.nghi_roi_di_lam_lai()
        them_phien(self.s, self.an, D10, time(7), time(17), "Quên quét", self.admin, ATT, now=v(20, 12))
        self.assertEqual(self.trang_thai(D10, v(20, 12)), tc.TT_DU_CONG)
        phep.them_phep(self.s, self.an, D11, "nghi_ca_ngay", "Việc nhà", self.admin, ATT, now=v(20, 12))
        self.assertEqual(self.trang_thai(D11, v(20, 12)), tc.TT_NGHI_PHEP)
        for d in (12, 17):
            with self.assertRaises(ChamCongError) as cm:
                them_phien(self.s, self.an, date(2026, 11, d), time(7), time(17), "Quên quét", self.admin, ATT, now=v(20, 12))
            self.assertEqual(str(cm.exception), f"Ngày {d}/11/2026 nằm ngoài thời gian làm việc của công nhân "
                                                "(từ 01/01/2026 đến 11/11/2026; từ 18/11/2026)")
        self.doi(self.betong, v(18, 9))  # doi to ngay hom di lam lai: dot cu van thuoc to sat
        self.assertEqual(self.lich_su(), ("Tổ bê tông", [("Tổ sắt", VAO_LAM, date(2026, 11, 17))]))

    def test_15_ngay_vao_lam_khong_lui_vao_dot_cu(self):
        def sua(ngay: date | None, worker: Worker) -> date:
            cong_nhan.sua_cong_nhan(self.s, worker, {"ngay_vao_lam": ngay}, self.admin, ATT, now=v(20, 12))
            return worker.ngay_vao_lam
        self.nghi_roi_di_lam_lai()
        for ngay in (D11, D9, None):
            with self.subTest(ngay=ngay), self.assertRaises(cong_nhan.CongNhanError) as cm:
                sua(ngay, self.an)
            self.assertEqual(str(cm.exception), "Ngày vào làm phải sau ngày 11/11/2026 (ngày nghỉ việc của đợt làm việc trước)")
        self.assertEqual([sua(D12, self.an), sua(D9, self.binh), sua(None, self.binh)], [D12, D9, None])  # Binh chua nghi lan nao

    def test_15_nghi_va_di_lam_lai_cung_ngay_hoac_truoc_ngay_vao_lam(self):
        self.quet(v(10, 7))
        self.assertEqual(self.nghi_roi_di_lam_lai(v(10, 10), v(10, 14)), [(VAO_LAM, D10)])
        self.assertEqual((self.an.ngay_vao_lam, self.cac_phien(D10)), (D10, [(v(10, 7), v(10, 10), tc.DONG)]))
        self.assertEqual([self.trang_thai(d, v(12, 12)) for d in (D9, D10, D11)], [tc.TT_VANG, tc.TT_VE_SOM, tc.TT_VANG])
        self.an.ngay_vao_lam = None  # khong the co khi da co dot cu (sua_cong_nhan tu choi), chi de chac khong hong
        self.s.commit()
        cong_nhan.sua_cong_nhan(self.s, self.an, {"ngay_vao_lam": None, "phone": "0900000000"}, now=v(12, 12))
        moi = add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D12)
        self.assertEqual(self.nghi_roi_di_lam_lai(v(10, 10), v(11, 14), moi), [])  # nghi truoc ngay vao lam: khong co dot nao de ghi


# ============================== 16-17. Luu ca ==============================
class LuuCaTest(B2Case):
    def sua(self, ca: Shift, now: datetime = v(12, 12), cho_qua_dem: bool = True, **data) -> int:
        return sua_ca(self.s, ca, data, ATT, now, cho_qua_dem=cho_qua_dem)

    def test_17_ca_bi_tu_choi(self):
        nghi = {"break_start": time(12), "break_minutes": 30}
        for chu, data in (("Giờ vào ca và giờ hết ca không được trùng nhau", {"start_time": time(7), "end_time": time(7), **nghi}),
                          ("Ca dài tối đa 16 giờ", {"start_time": time(6), "end_time": time(22, 1), **nghi}),
                          ("Ca dài tối đa 16 giờ", {"start_time": time(18), "end_time": time(10, 1), "break_start": time(2)}),
                          ("Ca vào lúc 00:30 thì số phút cho vào sớm tối đa là 30, không được lùi sang hôm trước",
                           {"start_time": time(0, 30), "end_time": time(8), "break_start": time(4)}),
                          ("Giờ nghỉ phải nằm trong giờ ca", {"start_time": time(22), "end_time": time(6), "break_start": time(21, 30)}),
                          ("Giờ nghỉ phải nằm trong giờ ca", {"start_time": time(22), "end_time": time(6), "break_start": time(5, 30)}),
                          ("Giờ nghỉ phải nằm trong giờ ca", {"start_time": time(22), "end_time": time(6), "break_start": time(12)})):
            with self.subTest(chu=chu, data=data), self.assertRaises(ChamCongError) as cm:
                self.sua(self.shift, **data)
            self.assertEqual(str(cm.exception), chu)
        with self.assertRaises(ChamCongError) as cm:  # trang Cau hinh ca cu: chua dat duoc ca qua dem
            self.sua(self.shift, cho_qua_dem=False, start_time=time(22), end_time=time(6), break_start=time(2))
        self.assertIn("Giờ kết thúc", str(cm.exception))
        self.s.expire_all()
        self.assertEqual((self.shift.start_time, self.shift.end_time, self.shift.is_overnight), (time(7), time(17), False))

    def test_17_bien_duoc_nhan(self):
        for vao, het, nghi, som, qua_dem in ((time(6), time(22), time(12), 60, False), (time(18), time(10), time(2), 60, True),
                                             (time(1), time(9), time(5), 60, False), (time(22), time(6), time(5), 60, True),
                                             (time(22), time(6), time(22), 60, True), (time(16), time(0), time(20), 0, True)):
            with self.subTest(vao=vao, het=het, nghi=nghi):
                self.sua(self.shift, start_time=vao, end_time=het, break_start=nghi, early_checkin_minutes=som)
                self.assertEqual((self.shift.start_time, self.shift.end_time, self.shift.is_overnight), (vao, het, qua_dem))

    def test_16_sua_ca_chi_chep_lai_hom_nay_va_ca_dem_hom_qua_chua_het(self):
        self.phan(self.dem, D9, D10, D11)
        self.phan(self.dem, D10, worker=self.binh)
        self.quet(v(9, 22), v(10, 6), v(10, 22, 10))
        self.quet(v(10, 22, 10), v(11, 1), face_index=1)
        so = self.sua(self.dem, v(11, 1, 30), grace_minutes=15, ngay_nghi_tuan=["thu_tu"])
        self.assertEqual(so, 2)
        self.assertEqual([(a.ca_an_han, a.ca_nghi_tuan, a.late_minutes) for a in (self.dong(D9), self.dong(D10), self.dong(D10, self.binh))],
                         [(5, "chu_nhat", 0), (15, "thu_tu", 0), (15, "thu_tu", 0)])
        self.assertEqual(self.sua(self.dem, v(11, 6), grace_minutes=5), 0)  # 06:00: ca dem hom qua da het
        self.assertEqual(self.dong(D10).ca_an_han, 15)

    def test_16_doi_ngay_nghi_tuan_dong_cu_khong_doi_co(self):
        self.quet(v(8, 7), v(8, 17), v(9, 7), v(9, 17))  # Chu nhat, thu Hai
        self.quet(v(8, 7), v(8, 17), face_index=1)
        cu = self.dong(D8, self.binh)
        cu.ca_nghi_tuan = None  # dong tao truoc khi co cot nay, ca chua dat ngay nghi tuan
        self.s.commit()

        def co() -> list[bool]:
            return [self.ngay(w, d, v(12, 12))["lam_ngay_nghi"] for w, d in ((self.an, D8), (self.an, D9), (self.binh, D8))]
        self.assertEqual(co(), [True, False, True])
        self.sua(self.shift, ngay_nghi_tuan=["thu_hai"])
        self.assertEqual(co(), [True, False, True])
        # ngay khong co dong cong thi theo ca hien tai
        self.assertEqual(self.ngay(d=date(2026, 11, 2), now=v(12, 12))["trang_thai_ngay"], tc.TT_NGHI_TUAN)


class QuanLyCaTest(B2Case):
    """Ham nghiep vu cua buoc 3 (app/services/quan_ly_ca.py)."""
    AN, BINH = "CN001 Nguyễn Văn An", "CN002 Trần Thị Bình"

    def nhat_ky_ht(self) -> list[tuple]:
        return [(n.hanh_dong, n.gia_tri_cu, n.gia_tri_moi) for n in self.s.scalars(select(NhatKyHeThong).order_by(NhatKyHeThong.id))]

    def cac_phan_ca(self) -> dict[tuple[str, int], str]:
        """(ma, ngay trong thang) -> ten ca."""
        return {(ma, d.day): ca for ma, d, ca in self.s.execute(select(Worker.code, PhanCa.ngay, Shift.name).join(
            PhanCa, PhanCa.worker_id == Worker.id).join(Shift, Shift.id == PhanCa.shift_id))}

    def tu_choi(self, cau: str, ham, *a, **k) -> None:
        """ham bi tu choi voi dung cau do, khong ghi gi."""
        truoc = self.nhat_ky_ht(), self.cac_phan_ca()
        with self.subTest(cau=cau), self.assertRaises(ChamCongError) as cm:
            ham(self.s, *a, **k)
        self.assertEqual(str(cm.exception), cau)
        self.s.rollback()
        self.s.expire_all()
        self.assertEqual((self.nhat_ky_ht(), self.cac_phan_ca()), truoc)

    def test_17_tao_ca(self):
        chieu = ql.tao_ca(self.s, {"name": " Ca chiều ", "start_time": time(14), "end_time": time(22, 30), "break_start": time(18)}, ATT, self.admin)
        self.assertEqual((chieu.name, chieu.is_overnight, chieu.dang_dung, chieu.break_minutes, chieu.grace_minutes, chieu.early_checkin_minutes,
                          chieu.phut_chong_trung, chieu.ngay_nghi_tuan), ("Ca chiều", False, True, 60, 5, 60, 10, None))
        toi = ql.tao_ca(self.s, {"name": "Ca tối", "start_time": time(18), "end_time": time(6), "break_start": time(0), "break_minutes": 45,
                                 "ngay_nghi_tuan": []}, ATT, self.admin)
        self.assertEqual((toi.is_overnight, toi.break_minutes, toi.ngay_nghi_tuan), (True, 45, ""))
        self.assertEqual(self.nhat_ky_ht()[1], (
            "tao_ca", None, "Tên ca: Ca tối; Bắt đầu: 18:00; Kết thúc: 06:00; Nghỉ từ: 00:00; Số phút nghỉ: 45; Ân hạn (phút): 5; "
                            "Cho vào sớm (phút): 60; Chống quét trùng (phút): 10; Ngày nghỉ hằng tuần: (trống)"))
        dung = {"name": "Ca mới", "start_time": time(8), "end_time": time(16), "break_start": time(12)}
        for cau, sua_doi in (("Cần nhập tên ca, giờ vào ca và giờ hết ca", {"end_time": None}),
                             ("Cần nhập tên ca, giờ vào ca và giờ hết ca", {"name": None}),
                             ("Tên ca không được để trống", {"name": "  "}), ("Tên ca dài tối đa 50 ký tự", {"name": "x" * 51}),
                             ("Đã có ca tên ca ĐÊM", {"name": "ca ĐÊM"}), ("Giờ nghỉ phải nằm trong giờ ca", {"break_start": time(17)}),
                             ("Giờ vào ca và giờ hết ca không được trùng nhau", {"end_time": time(8)}),
                             ("Ca dài tối đa 16 giờ", {"end_time": time(0, 30)}), ("Số phút ân hạn phải từ 0 đến 120", {"grace_minutes": 121}),
                             ("Ngày nghỉ hằng tuần không hợp lệ: thu_tam", {"ngay_nghi_tuan": ["thu_tam"]})):
            self.tu_choi(cau, ql.tao_ca, {**dung, **sua_doi}, ATT, self.admin)
        self.assertEqual(self.s.scalar(select(func.count(Shift.id))), 5)

    def test_17_sua_ca_ghi_nhat_ky(self):
        ql.sua_ca(self.s, self.shift, {"start_time": time(20), "end_time": time(4), "break_start": time(0)}, ATT, self.admin, v(12, 12))
        self.assertTrue(self.shift.is_overnight)
        self.assertEqual(self.nhat_ky_ht(), [("sua_ca", "Bắt đầu: 07:00; Kết thúc: 17:00; Nghỉ từ: 11:30",
                                              "Bắt đầu: 20:00; Kết thúc: 04:00; Nghỉ từ: 00:00")])
        ql.sua_ca(self.s, self.shift, {"start_time": time(20), "name": "Ca hành chính"}, ATT, self.admin, v(12, 12))  # khong doi gi
        self.assertEqual(len(self.nhat_ky_ht()), 1)
        self.tu_choi("Đã có ca tên Ca đêm", ql.sua_ca, self.shift, {"name": "Ca đêm"}, ATT, self.admin)

    def test_17_ngung_dung_ca(self):
        sat = self.to("Tổ sắt", ca=self.dem)
        self.phan(self.sang, D9, D11, D12)
        self.tu_choi("Không ngưng được Ca đêm: đang là ca mặc định của Tổ sắt", ql.ngung_ca, self.dem, ATT, self.admin, v(11, 9))
        self.tu_choi(f"Không ngưng được Ca sáng: đã phân cho hôm nay hoặc những ngày tới ({self.AN} ngày 11/11/2026, 12/11/2026). "
                     "Đổi hoặc xoá phân ca trước", ql.ngung_ca, self.sang, ATT, self.admin, v(11, 9))
        ql.ngung_ca(self.s, self.sang, ATT, self.admin, v(13, 0))  # chi con phan ca da qua
        self.assertEqual(self.nhat_ky_ht(), [("ngung_ca", "Ca sáng: đang dùng", "Ca sáng: ngưng dùng")])
        self.assertEqual(LichCa(self.s, ATT, D9, D9).ca(self.an, D9).name, "Ca sáng")  # ngay cu van giu ca da phan
        self.tu_choi("Ca sáng đã ngưng dùng", ql.ngung_ca, self.sang, ATT, self.admin)
        self.tu_choi("Ca sáng đã ngưng dùng, không phân được", ql.phan_ca, [self.an.id], D9, D9, self.sang, ATT, self.admin)
        self.tu_choi("Ca sáng đã ngưng dùng, không đặt làm ca mặc định của tổ được", ql.dat_ca_mac_dinh_to, sat, self.sang, self.admin)
        ql.dat_ca_mac_dinh_to(self.s, sat, None, self.admin)
        ql.ngung_ca(self.s, self.shift, ATT, self.admin)
        self.tu_choi("Không ngưng được Ca đêm: đây là ca cuối cùng đang dùng", ql.ngung_ca, self.dem, ATT, self.admin)
        self.assertEqual(LichCa(self.s, ATT, D9, D9).ca(self.binh, D9).name, "Ca đêm")  # ca he thong: ca dang dung con lai
        ql.dung_lai_ca(self.s, self.shift, self.admin)
        self.assertEqual(self.nhat_ky_ht()[-1], ("dung_lai_ca", "Ca hành chính: ngưng dùng", "Ca hành chính: đang dùng"))
        self.tu_choi("Ca hành chính vẫn đang dùng", ql.dung_lai_ca, self.shift, self.admin)

    def test_12_dat_ca_mac_dinh_cua_to(self):
        sat = self.to("Tổ sắt", self.an)
        for ca in (self.dem, self.dem, self.sang, None, None):  # dat lai dung ca cu: khong ghi them
            ql.dat_ca_mac_dinh_to(self.s, sat, ca, self.admin)
        self.assertEqual(self.nhat_ky_ht(), [("ca_mac_dinh_to", f"Tổ sắt: Ca mặc định: {cu}", f"Tổ sắt: Ca mặc định: {moi}") for cu, moi in (
            ("(trống)", "Ca đêm"), ("Ca đêm", "Ca sáng"), ("Ca sáng", "(trống)"))])
        self.assertEqual(LichCa(self.s, ATT, D9, D9).ca(self.an, D9).name, "Ca hành chính")

    def test_12_phan_ca_nhieu_nguoi(self):
        ca_hai = [self.binh.id, self.an.id]
        self.assertEqual(ql.phan_ca(self.s, ca_hai, D8, D12, self.dem, ATT, self.admin, bo_ngay_nghi_tuan=True), 8)  # 8/11 la Chu nhat
        self.assertEqual(self.cac_phan_ca(), {(ma, d): "Ca đêm" for ma in ("CN001", "CN002") for d in (9, 10, 11, 12)})
        self.assertEqual(ql.phan_ca(self.s, ca_hai, D9, D12, self.dem, ATT, self.admin), 0)  # khong doi gi: khong ghi nhat ky
        self.assertEqual(ql.phan_ca(self.s, [self.an.id], D12, date(2026, 11, 13), self.sang, ATT, self.admin), 2)
        self.assertEqual({d: ca for (ma, d), ca in self.cac_phan_ca().items() if ma == "CN001"},
                         {9: "Ca đêm", 10: "Ca đêm", 11: "Ca đêm", 12: "Ca sáng", 13: "Ca sáng"})
        self.assertEqual(self.nhat_ky_ht(), [
            ("phan_ca", None, "Ca đêm: 8 ngày công; 08/11/2026–12/11/2026 (trừ ngày nghỉ hằng tuần), 2 người: CN001, CN002"),
            ("phan_ca", "Ca đêm: 1 ngày công", "Ca sáng: 2 ngày công; 12/11/2026–13/11/2026, 1 người: CN001")])
        self.assertEqual(set(self.s.scalars(select(PhanCa.nguoi_tao))), {self.admin.id})
        # dung 62 ngay, 2 ngay da dung ca
        self.assertEqual(ql.phan_ca(self.s, [self.an.id], date(2026, 10, 1), date(2026, 12, 1), self.sang, ATT, self.admin), 60)

    def test_17_phan_ca_bi_tu_choi(self):
        self.quet(v(10, 7), v(10, 17))
        ca_hai, moi = [self.an.id, self.binh.id], add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D10)
        self.tu_choi(f"Chưa phân ca cho ai. Đã có giờ công theo ca khác: {self.AN} ngày 10/11/2026",
                     ql.phan_ca, ca_hai, D9, D11, self.dem, ATT, self.admin)
        self.tu_choi("Chưa phân ca cho ai. Ngoài thời gian làm việc: CN003 Lê Văn Cường ngày 08/11/2026, 09/11/2026. "
                     f"Đã có giờ công theo ca khác: {self.AN} ngày 10/11/2026", ql.phan_ca, [*ca_hai, moi.id], D8, D11, self.dem, ATT, self.admin)
        self.assertEqual(ql.phan_ca(self.s, [self.an.id], D10, D10, self.shift, ATT, self.admin), 1)  # dung ca da lam: khong doi gi cua ngay do
        self.huy(D10)
        self.assertEqual(ql.phan_ca(self.s, ca_hai, D9, D11, self.dem, ATT, self.admin), 6)  # moi phien da huy: phan duoc
        self.assertEqual(self.quet_cho(v(10, 21, 55))[0], GHI_VAO)
        self.assertEqual((self.dong(D10).shift_id, self.dong(D10).ca_bat_dau), (self.dem.id, time(22)))
        for cau, ids, tu, den, khac in (("Mỗi lần phân ca tối đa 62 ngày (đang chọn 63 ngày)", ca_hai, date(2026, 10, 1), date(2026, 12, 2), {}),
                                        ("Đến ngày phải từ ngày bắt đầu trở đi", ca_hai, D10, D9, {}), ("Chưa chọn công nhân nào", [], D9, D10, {}),
                                        ("Không có công nhân id=998, 999", [self.an.id, 999, 998], D9, D10, {}),
                                        ("Khoảng ngày này chỉ có ngày nghỉ hằng tuần", ca_hai, D8, D8, {"bo_ngay_nghi_tuan": True})):
            self.tu_choi(cau, ql.phan_ca, ids, tu, den, self.dem, ATT, self.admin, **khac)

    def test_17_cau_tu_choi_dai_thi_rut_gon(self):
        for d in range(9, 28):
            self.s.add(Attendance(worker_id=self.an.id, work_date=date(2026, 11, d), shift_id=self.shift.id, segments=[
                AttendanceSegment(worker_id=self.an.id, vao_at=v(d, 7), ra_at=v(d, 17), trang_thai=tc.DONG)]))
        self.s.commit()
        with self.assertRaises(ChamCongError) as cm:
            ql.phan_ca(self.s, [self.an.id], D8, date(2026, 11, 30), self.dem, ATT, self.admin)
        self.assertEqual(str(cm.exception).count("/11/2026"), 15)
        self.assertTrue(str(cm.exception).endswith("23/11/2026 và 4 ngày khác"), cm.exception)

    def test_17_xoa_phan_ca(self):
        ql.phan_ca(self.s, [self.an.id, self.binh.id], D10, D12, self.dem, ATT, self.admin)
        self.quet(v(10, 21, 55), v(11, 6))
        xoa = ql.xoa_phan_ca, [self.an.id, self.binh.id]
        self.tu_choi(f"Chưa xoá phân ca của ai. Đã có giờ công theo ca được phân: {self.AN} ngày 10/11/2026", *xoa, D10, D12, ATT, self.admin)
        self.assertEqual(ql.xoa_phan_ca(self.s, [self.an.id], D11, D12, ATT, self.admin), 2)
        self.assertEqual(self.nhat_ky_ht()[-1], ("xoa_phan_ca", "Ca đêm: 2 ngày công", "(xoá) 11/11/2026–12/11/2026, 1 người: CN001"))
        self.tu_choi("Không có phân ca nào trong khoảng ngày này", ql.xoa_phan_ca, [self.an.id], D11, D12, ATT, self.admin)
        cong_nhan.cho_nghi_viec(self.s, self.binh, self.dk, self.admin, now=v(10, 9))  # phan ca thua cua nguoi da nghi: xoa duoc
        self.tu_choi(f"Không ngưng được Ca đêm: đã phân cho hôm nay hoặc những ngày tới ({self.BINH} ngày 11/11/2026, 12/11/2026). "
                     "Đổi hoặc xoá phân ca trước", ql.ngung_ca, self.dem, ATT, self.admin, v(11, 9))
        self.assertEqual(ql.xoa_phan_ca(self.s, [self.an.id, self.binh.id], D11, D12, ATT, self.admin), 2)
        self.assertEqual(self.nhat_ky_ht()[-1][2], "(xoá) 11/11/2026–12/11/2026, 1 người: CN002")
        self.to("Tổ sắt", self.an, ca=self.dem)  # ca cua to dung la ca da lam: xoa phan ca khong lam doi ca cua ngay
        self.assertEqual(ql.xoa_phan_ca(self.s, [self.an.id], D10, D10, ATT, self.admin), 1)
        self.assertEqual(self.ngay(d=D10, now=v(12, 12))["ca"], "Ca đêm")

    def test_17_khoa_nhieu_nguoi_cung_luc(self):
        cac_id = [self.binh.id, self.an.id, self.binh.id]

        def dang_khoa() -> list[bool]:
            ra = []

            def thu():
                for i in (self.an.id, self.binh.id):
                    duoc = cham_cong._KHOA[i].acquire(blocking=False)
                    ra.append(not duoc)
                    if duoc:
                        cham_cong._KHOA[i].release()
            t = threading.Thread(target=thu)
            t.start()
            t.join()
            return ra
        with cham_cong.khoa_cong_nhan(self.s, *cac_id):
            self.assertEqual(dang_khoa(), [True, True])
        self.assertEqual(dang_khoa(), [False, False])
        with self.assertRaises(RuntimeError), cham_cong.khoa_cong_nhan(self.s, *cac_id):
            self.an.full_name = "Chưa lưu"
            raise RuntimeError("hong giua chung")
        self.assertEqual((dang_khoa(), self.s.get(Worker, self.an.id).full_name), ([False, False], "Nguyễn Văn An"))

    def test_13_them_xoa_ngay_le(self):
        le = ql.them_ngay_le(self.s, D10, " Ngày hội ", self.admin)
        self.assertEqual((le.ten, self.trang_thai(D10, v(12, 12))), ("Ngày hội", tc.TT_NGHI_LE))
        self.tu_choi("Ngày 10/11/2026 đã có trong danh sách ngày lễ (Ngày hội)", ql.them_ngay_le, D10, "Khác", self.admin)
        self.tu_choi("Tên ngày lễ không được để trống", ql.them_ngay_le, D11, " ", self.admin)
        self.tu_choi("Tên ngày lễ dài tối đa 100 ký tự", ql.them_ngay_le, D11, "x" * 101, self.admin)
        ql.xoa_ngay_le(self.s, le, self.admin)
        self.assertEqual(self.trang_thai(D10, v(12, 12)), tc.TT_VANG)
        self.assertEqual(self.nhat_ky_ht(), [("them_ngay_le", None, "10/11/2026: Ngày hội"), ("xoa_ngay_le", "10/11/2026: Ngày hội", None)])

    def test_13_them_xoa_ngay_ngung_viec(self):
        sat, moc = self.to("Tổ sắt", self.an), self.to("Tổ mộc")
        rieng = ql.them_ngay_ngung_viec(self.s, D10, "Mất điện", self.admin, sat)
        self.assertEqual([self.trang_thai(D10, v(12, 12), w) for w in (self.an, self.binh)], [tc.TT_NGUNG_VIEC, tc.TT_VANG])
        self.tu_choi("Ngày 10/11/2026 Tổ sắt đã ngừng việc", ql.them_ngay_ngung_viec, D10, "Mưa", self.admin, sat)
        ql.them_ngay_ngung_viec(self.s, D10, "Mất nước", self.admin, moc)
        chung = ql.them_ngay_ngung_viec(self.s, D10, "Mưa bão", self.admin)  # da co to ngung rieng, nay ngung ca cong truong: duoc
        self.assertEqual([self.ngay(w, D10, v(12, 12))["ngung_viec"] for w in (self.an, self.binh)], ["Mất điện", "Mưa bão"])
        self.tu_choi("Ngày 10/11/2026 cả công trường đã ngừng việc, không cần thêm riêng tổ", ql.them_ngay_ngung_viec, D10, "Mưa", self.admin, sat)
        self.tu_choi("Ngày 10/11/2026 cả công trường đã ngừng việc", ql.them_ngay_ngung_viec, D10, "Mưa", self.admin)
        self.tu_choi("Lý do ngừng việc không được để trống", ql.them_ngay_ngung_viec, D11, "", self.admin)
        self.tu_choi("Lý do ngừng việc dài tối đa 200 ký tự", ql.them_ngay_ngung_viec, D11, "x" * 201, self.admin)
        ql.xoa_ngay_ngung_viec(self.s, chung, self.admin)
        ql.xoa_ngay_ngung_viec(self.s, rieng, self.admin)
        self.assertEqual([self.trang_thai(D10, v(12, 12), w) for w in (self.an, self.binh)], [tc.TT_VANG] * 2)
        self.assertEqual([x for x in self.nhat_ky_ht() if "mộc" not in (x[2] or "")], [
            ("them_ngung_viec", None, "10/11/2026, Tổ sắt: Mất điện"), ("them_ngung_viec", None, "10/11/2026, cả công trường: Mưa bão"),
            ("xoa_ngung_viec", "10/11/2026, cả công trường: Mưa bão", None), ("xoa_ngung_viec", "10/11/2026, Tổ sắt: Mất điện", None)])

    def test_17_ten_hanh_dong_trong_nhat_ky(self):
        self.assertLessEqual({ql.TAO_CA, ql.NGUNG_CA, ql.DUNG_LAI_CA, ql.CA_MAC_DINH_TO, ql.PHAN_CA, ql.XOA_PHAN_CA, ql.THEM_NGAY_LE, ql.XOA_NGAY_LE,
                              ql.THEM_NGUNG_VIEC, ql.XOA_NGUNG_VIEC, "doi_to_cong_nhan"}, set(TEN_HANH_DONG))
        self.assertLessEqual({"teams", "phan_ca", "ngay_le", "ngay_ngung_viec", "shifts", "workers"}, set(TEN_DOI_TUONG))


class NgayLeCoDinhTest(B2Case):
    """scripts/khoi_tao_ngay_le.py."""

    def test_danh_sach_theo_nam(self):
        cu = ["01/01", "30/04", "01/05", "02/09"]
        self.assertEqual([[f"{d:%d/%m}" for d in sorted(ql.ngay_le_co_dinh(nam))] for nam in (2025, 2026, 2027)],
                         [cu, [*cu, "24/11"], [*cu[:3], "27/07", "02/09", "24/11"]])

    def test_chay_lai_khong_nhan_doi(self):
        ql.them_ngay_le(self.s, date(2027, 9, 2), "Quốc khánh (tên tự đặt)", self.admin)
        lan_1, lan_2 = (khoi_tao_ngay_le.them_va_bao_cao(self.s, ATT, 2027) for _ in range(2))
        self.assertEqual([x[0] for x in (lan_1, lan_2)], ["Ngày lễ năm 2027 và 2028: thêm 11 ngày, 1 ngày đã có từ trước.",
                                                         "Ngày lễ năm 2027 và 2028: thêm 0 ngày, 12 ngày đã có từ trước."])
        self.assertIn("  27/07/2027 (thứ Ba): Ngày Tổ quốc tri ân và Ngày Thương binh, liệt sĩ", lan_1)
        ds = {x.ngay: x.ten for x in self.s.scalars(select(NgayLe))}
        self.assertEqual((len(ds), ds[date(2027, 9, 2)], ds[date(2028, 9, 2)]), (12, "Quốc khánh (tên tự đặt)", "Quốc khánh"))
        self.assertEqual(self.s.scalar(select(func.count(NhatKyHeThong.id)).where(NhatKyHeThong.hanh_dong == "them_ngay_le")), 12)
        for chu in ("Tết Âm lịch", "Giỗ Tổ", "thứ hai của Quốc khánh"):
            self.assertIn(chu, "\n".join(lan_2))

    def test_nhac_nghi_bu(self):
        nhac = "  30/04/2028 (Chủ nhật) Ngày Chiến thắng: nghỉ bù 02/05/2028 (thứ Ba)"  # 01/05 cung la ngay le
        self.assertEqual([x for x in khoi_tao_ngay_le.them_va_bao_cao(self.s, ATT, 2027) if "nghỉ bù 0" in x], [nhac])
        ql.them_ngay_le(self.s, date(2028, 5, 2), "Nghỉ bù 30/4", self.admin)
        self.assertEqual([x for x in khoi_tao_ngay_le.them_va_bao_cao(self.s, ATT, 2027) if "nghỉ bù 0" in x],
                         [nhac + ", đã có trong danh sách (Nghỉ bù 30/4)"])
        bay, tam = date(2033, 4, 30), date(2033, 5, 1)  # thu Bay, Chu nhat
        self.assertEqual([ql.nghi_bu([tam, bay], frozenset(x)) for x in ((5, 6), (6,), (), range(7))],
                         [{bay: date(2033, 5, 2), tam: date(2033, 5, 3)}, {tam: date(2033, 5, 2)}, {}, {}])

    def test_chay_script(self):
        """main() tren tep SQLite tam: CSDL chua nang cap thi dung; nang cap roi thi them ngay le."""
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(f"sqlite:///{Path(tmp, 'thu.db').as_posix()}")
            cfg = SimpleNamespace(settings={"attendance": ATT}, database_url=db.url)

            def chay() -> str:
                with mock.patch.multiple(khoi_tao_ngay_le, load_app_config=lambda: cfg, utcnow=lambda: v(10, 10)), \
                        mock.patch.object(sys, "argv", ["x"]), contextlib.redirect_stdout(io.StringIO()) as ra:
                    khoi_tao_ngay_le.main()
                return ra.getvalue()
            try:
                nang_cap(db, Migration0007Mixin.CU)
                with self.assertRaises(SystemExit) as cm:
                    chay()
                self.assertIn("0007_ca_lam", str(cm.exception))
                nang_cap(db)
                with self.assertRaises(SystemExit) as cm:
                    chay()
                self.assertIn("Chưa có ca làm", str(cm.exception))
                with db.session() as s:
                    add_shift(s)
                self.assertIn("Ngày lễ năm 2026 và 2027: thêm 11 ngày, 0 ngày đã có từ trước.", chay())
                self.assertIn("thêm 0 ngày, 11 ngày đã có", chay())
            finally:
                db.engine.dispose()


# ============================== 19. Migration 0007_ca_lam ==============================
class Migration0007Mixin:
    """0006 -> 0007 -> 0006 -> 0007 tren CSDL co du lieu cu; con cap trung hoac co du lieu moi thi dung, chua doi gi."""
    url: str
    CU, MOI = "0006_xu_ly_vi_pham", "0007_ca_lam"
    BANG_MOI = {"phan_ca", "ngay_le", "ngay_ngung_viec", "lich_su_to", "dot_lam_viec"}
    BANG_CU = ("users", "teams", "workers", "shifts", "attendance", "attendance_segments", "phep", "nhat_ky_cham_cong")
    CA = ("INSERT INTO shifts (name, start_time, end_time, break_start, break_minutes, grace_minutes, early_checkin_minutes, phut_chong_trung, "
          "ngay_nghi_tuan, is_overnight, is_overtime) VALUES ('{}', '{}', '{}', '{}', 60, 5, 60, 10, {}, 0, 0)")
    CONG = ("INSERT INTO attendance (worker_id, work_date, shift_id, check_in, check_out, late_minutes, early_leave_minutes, worked_minutes, "
            "so_lan_ra_ngoai, phut_ra_ngoai, phut_cong_tac, da_xac_nhan_khong_phep, ca_bat_dau, ca_ket_thuc, ca_nghi_tu, ca_nghi_phut, ca_an_han, "
            "ca_vao_som, status, note) VALUES ({}, '{}', {}, '{} 00:10:00', '{} 10:00:00', 10, 0, 530, 1, 15, 0, 1, '07:00:00', '17:00:00', "
            "'11:30:00', 60, 5, 60, 'cham_thu_cong', 'Quên quét')")

    def lenh(self, *cau):
        with self.db.engine.begin() as c:
            for x in cau:
                c.execute(text(x))

    def cot(self, bang) -> set[str]:
        return {c["name"] for c in inspect(self.db.engine).get_columns(bang)}

    def duy_nhat(self) -> set[tuple]:
        return {tuple(u["column_names"]) for u in inspect(self.db.engine).get_unique_constraints("attendance")}

    def chup(self) -> dict:
        """Cau truc: ban Alembic, bang, cot, khoa duy nhat cua attendance."""
        return {"ban": phien_ban_hien_tai(self.db.engine), "bang": set(inspect(self.db.engine).get_table_names()),
                "cot": {b: self.cot(b) for b in self.BANG_CU}, "duy_nhat": self.duy_nhat()}

    def du_lieu(self, cot: dict) -> dict:
        with self.db.engine.connect() as c:
            return {b: c.execute(text(f"SELECT {', '.join(sorted(cot[b]))} FROM {b} ORDER BY id")).all() for b in self.BANG_CU}

    def tao_du_lieu_cu(self) -> None:
        self.db = Database(self.url)
        self.addCleanup(self.db.engine.dispose)
        nang_cap(self.db, self.CU)
        self.lenh("INSERT INTO users (username, password_hash, full_name, role, is_active, phai_doi_mat_khau) VALUES "
                  "('qt', 'x', 'Quản trị', 'quan_tri', 1, 0)",
                  "INSERT INTO teams (name) VALUES ('Tổ sắt')",
                  "INSERT INTO workers (code, full_name, team_id, status, created_at, ngay_vao_lam) VALUES ('CN001', 'An', 1, 'dang_lam', "
                  "'2026-12-01 00:00:00', '2026-12-01'), ('CN002', 'Bình', NULL, 'dang_lam', '2026-12-01 00:00:00', NULL)",
                  self.CA.format("Ca hành chính", "07:00:00", "17:00:00", "11:30:00", "'chu_nhat'"),
                  *(self.CONG.format(w, d, 1, d, d) for w, d in ((1, "2026-12-20"), (1, "2026-12-21"), (2, "2026-12-20"))),
                  *(f"INSERT INTO attendance_segments (attendance_id, worker_id, vao_at, ra_at, nguon_vao, nguon_ra, trang_thai) VALUES ({a}, {w}, "
                    f"'{d} 00:10:00', '{d} 10:00:00', 'tu_dong', 'thu_cong', 'dong')" for a, w, d in ((1, 1, "2026-12-20"), (3, 2, "2026-12-20"))),
                  "INSERT INTO phep (worker_id, ngay, loai, tinh_cong, ly_do, trang_thai, thoi_diem_tao) VALUES "
                  "(1, '2026-12-22', 'nghi_ca_ngay', 0, 'Ốm', 'da_duyet', '2026-12-21 00:00:00')",
                  "INSERT INTO nhat_ky_cham_cong (worker_id, ngay, attendance_id, segment_id, hanh_dong, thoi_diem) VALUES "
                  "(1, '2026-12-20', 1, 1, 'sua_ra', '2026-12-20 11:00:00')")

    def test_19_len_xuong_giu_du_lieu(self):
        self.tao_du_lieu_cu()
        cu = self.chup()
        so_lieu = self.du_lieu(cu["cot"])
        self.assertEqual(len(so_lieu["attendance"]), 3)

        nang_cap(self.db, self.MOI)
        moi = self.chup()
        self.assertEqual((moi["ban"], moi["bang"] - cu["bang"], moi["duy_nhat"]), (self.MOI, self.BANG_MOI, {("worker_id", "work_date")}))
        self.assertEqual({b: moi["cot"][b] - cu["cot"][b] for b in self.BANG_CU if moi["cot"][b] != cu["cot"][b]},
                         {"attendance": {"phut_lam_dem", "ca_nghi_tuan"}, "shifts": {"dang_dung"}, "teams": {"ca_mac_dinh_id"}})
        self.assertEqual(self.du_lieu(cu["cot"]), so_lieu)
        with self.db.engine.connect() as c:
            self.assertEqual([tuple(r) for r in c.execute(text("SELECT phut_lam_dem, ca_nghi_tuan FROM attendance"))], [(0, "chu_nhat")] * 3)
            self.assertEqual(c.execute(text("SELECT dang_dung FROM shifts")).scalar(), 1)
            self.assertIsNone(c.execute(text("SELECT ca_mac_dinh_id FROM teams")).scalar())
            self.assertEqual([c.execute(text(f"SELECT COUNT(*) FROM {b}")).scalar() for b in sorted(self.BANG_MOI)], [0] * 5)

        # mot nguoi mot ngay mot dong, ke ca khac ca; roi chinh vi co hai ca nen khong ha cap duoc
        self.lenh(self.CA.format("Ca chiều", "14:00:00", "22:00:00", "18:00:00", "NULL"))
        with self.assertRaises(IntegrityError):
            self.lenh(self.CONG.format(1, "2026-12-20", 2, "2026-12-20", "2026-12-20"))
        tu_choi = [(None, "2 ca làm (bản cũ chỉ dùng một ca)", "DELETE FROM shifts WHERE id = 2"),
                   ("INSERT INTO phan_ca (worker_id, ngay, shift_id, tao_luc) VALUES (1, '2026-12-25', 1, '2026-12-24 00:00:00')",
                    "1 ngày phân ca", "DELETE FROM phan_ca"),
                   ("INSERT INTO ngay_le (ngay, ten) VALUES ('2027-01-01', 'Tết Dương lịch')", "1 ngày lễ", "DELETE FROM ngay_le"),
                   ("INSERT INTO ngay_ngung_viec (ngay, ly_do, tao_luc) VALUES ('2026-12-25', 'Mưa bão', '2026-12-24 00:00:00')",
                    "1 ngày ngừng việc", "DELETE FROM ngay_ngung_viec"),
                   ("INSERT INTO lich_su_to (worker_id, team_id, tu_ngay, den_ngay, tao_luc) VALUES (1, NULL, '2026-12-01', '2026-12-10', "
                    "'2026-12-11 00:00:00')", "1 đợt ở tổ cũ", "DELETE FROM lich_su_to"),
                   ("INSERT INTO dot_lam_viec (worker_id, vao_lam, nghi_viec) VALUES (1, '2026-01-01', '2026-06-30')",
                    "1 đợt làm việc cũ", "DELETE FROM dot_lam_viec"),
                   ("UPDATE teams SET ca_mac_dinh_id = 1", "1 tổ có ca mặc định riêng", "UPDATE teams SET ca_mac_dinh_id = NULL"),
                   ("UPDATE shifts SET end_time = '06:00:00'", "1 ca qua đêm", "UPDATE shifts SET end_time = '17:00:00'")]
        for tao, chu, xoa in tu_choi:
            with self.subTest(chu=chu):
                if tao:
                    self.lenh(tao)
                truoc = self.du_lieu(moi["cot"])
                with self.assertRaises(RuntimeError) as cm:
                    ha_cap(self.db, self.CU)
                self.assertIn(f"Không hạ cấp được: CSDL đang có {chu}, bản cũ không lưu được. Chưa thay đổi gì.", str(cm.exception))
                self.assertEqual((self.chup(), self.du_lieu(moi["cot"])), (moi, truoc))
                self.lenh(xoa)

        ha_cap(self.db, self.CU)
        self.assertEqual((self.chup(), self.du_lieu(cu["cot"])), (cu, so_lieu))
        nang_cap(self.db, self.MOI)
        self.assertEqual((self.chup(), self.du_lieu(cu["cot"])), (moi, so_lieu))

    def test_19_co_cap_trung_thi_dung_chua_doi_gi(self):
        self.tao_du_lieu_cu()
        self.lenh(self.CA.format("Ca chiều", "14:00:00", "22:00:00", "18:00:00", "NULL"),
                  *(self.CONG.format(w, d, 2, d, d) for w, d in ((1, "2026-12-20"), (2, "2026-12-20"), (2, "2026-12-22"))))
        truoc = self.chup()
        so_lieu = self.du_lieu(truoc["cot"])
        with self.assertRaises(RuntimeError) as cm:
            nang_cap(self.db, self.MOI)
        self.assertEqual(str(cm.exception), "Không nâng cấp được: có 2 trường hợp một người có nhiều dòng công trong một ngày: CN001 ngày 20/12/2026 "
                                            "(2 dòng), CN002 ngày 20/12/2026 (2 dòng). Từ bản 0007_ca_lam mỗi người mỗi ngày chỉ có một dòng công. "
                                            "Chưa thay đổi gì. Gộp các dòng đó rồi chạy lại.")
        self.assertEqual((self.chup(), self.du_lieu(truoc["cot"])), (truoc, so_lieu))
        self.lenh("DELETE FROM attendance WHERE shift_id = 2 AND work_date = '2026-12-20'")
        nang_cap(self.db, self.MOI)
        with self.db.engine.connect() as c:
            self.assertEqual([tuple(r) for r in c.execute(text("SELECT shift_id, ca_nghi_tuan FROM attendance ORDER BY id"))],
                             [(1, "chu_nhat")] * 3 + [(2, None)])


class SQLiteMigration0007Test(Migration0007Mixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "m7.db").as_posix()


@unittest.skipIf(SQLITE, "chi chay khi TEST_DATABASE_URL tro toi MariaDB")
class MariaDBMigration0007Test(Migration0007Mixin, unittest.TestCase):
    def setUp(self):
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)
        self.url = TEST_DB


class XemTruocSqlTest(unittest.TestCase):
    def test_19_xem_truoc_lenh_sql_khong_noi_csdl(self):
        """migrations/README.md: xem truoc bang `alembic upgrade <ban dang co>:head --sql`. Cong 1 khong co CSDL nao: lo noi la loi."""
        cfg = cau_hinh()
        cfg.attributes["url"] = "mysql+pymysql://x:x@127.0.0.1:1/test_khong_co"
        cfg.output_buffer = io.StringIO()
        command.upgrade(cfg, "0006_xu_ly_vi_pham:0007_ca_lam", sql=True)
        sql = cfg.output_buffer.getvalue()
        for doan in ("ADD CONSTRAINT uq_attendance_worker_ngay UNIQUE (worker_id, work_date)", "DROP INDEX uq_attendance_worker_ngay_ca",
                     "UPDATE attendance SET ca_nghi_tuan", "ADD COLUMN dang_dung", "fk_teams_ca_mac_dinh_id", "CREATE TABLE phan_ca",
                     "CREATE TABLE dot_lam_viec"):
            self.assertIn(doan, sql)


# ============================== Phan 12. Giao dien: chu va mau cua trang thai moi ==============================
class GiaoDienTest(unittest.TestCase):
    def test_moi_trang_thai_co_chu_va_mau(self):
        """labels.js co du trang thai cua backend, dung chu; moi lop mau co trong global.css; ba trang thai moi co trong chu thich."""
        src = Path(__file__).resolve().parents[1] / "frontend" / "src"
        js, css, trang = ((src / t).read_text(encoding="utf-8") for t in (
            "lib/labels.js", "styles/global.css", "pages/MonthlyAttendancePage.jsx"))
        khoi = re.search(r"export const TRANG_THAI_NGAY = \{(.*?)\n\}", js, re.S).group(1)
        ds = {ma: (chu, lop) for ma, chu, lop in re.findall(r"^\s*(\w+): \['([^']*)', '\w+', '(\w+)'\]", khoi, re.M)}
        self.assertEqual({ma: chu for ma, (chu, _) in ds.items()}, tc.TEN_TRANG_THAI)
        for ma, (chu, lop) in ds.items():
            self.assertRegex(css, rf"\.mcell\.{lop}[ ,]", ma)
        for ma in (tc.TT_NGHI_LE, tc.TT_NGUNG_VIEC, tc.TT_KHAC_TO):
            chu, lop = ds[ma]
            self.assertIn(f"['{lop}', '{chu}']", trang)
            self.assertIn(f".mcell-dot.{lop} ", css)


del B1Case, PhanQuyenCase  # unittest khong chay lai lop nen nhap tu tep khac

if __name__ == "__main__":
    unittest.main()
