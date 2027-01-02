"""Test nghiem thu DA7 buoc 1 - docs/LOGIC_CHAM_CONG.md muc 2.4, 7, 8, 10, 12.2, 14.2, 18.2 (N1, N2): khong tu ghi gio vao o
cuoi ca va loi nhac tu luot quet o cong; ngay cong tu nua ca; cong tac khong qua cong; phep trung gio; co phep nghi ma van di
lam; cong khong luu anh lien tuc. So trong ten test = so cua nhom trong prompt DA7 buoc 1 (1-13).
Ca mau: 07:00-17:00, nghi 11:30-12:30, chuan 540 phut; thang 10/2026: 11, 25 la Chu nhat, 12 thu Hai, 29 thu Nam.
CSDL: SQLite trong bo nho hoac TEST_DATABASE_URL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_da7_buoc1.py -v   (tu thu muc goc)"""
import io
import sys
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402
from sqlalchemy import event, func, select  # noqa: E402

from app_helpers import FAST_HASH, SETTINGS, TZ, add_worker, app_config, co_dinh_gio, luot, near, vn  # noqa: E402
from test_cham_cong_v2 import D29, V2Case  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, PhanQuyenCase  # noqa: E402
from test_vang_chua_phep import ATT, ATT_VANG, BAY_GIO, D12, D13, D14, VangCase  # noqa: E402

from app.events import Broadcaster  # noqa: E402
from app.gate_service import GateService  # noqa: E402
from app.models import (Attendance, AttendanceSegment, CameraGiamSat, NhatKyChamCong, Phep, PpeCheck, SuKienViPham,  # noqa: E402
                        User)
from app.services import bao_cao, phep  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402
from app.services.cham_cong import (BO_QUA_CHUA_CHAM_CONG, BO_QUA_TRUNG, GHI_RA, GHI_VAO, KHONG_GHI, NGOAI_GIO_VAO, SAP_HET_CA,  # noqa: E402
                                    VAO, ChamCongError, bo_qua_chua_cham_cong, danh_dau_thieu_gio_ra, huy_phien,
                                    quet_cong_chua_cham_cong, sua_phien, them_phien)
from app.services.luot import VANG, xu_ly_luot  # noqa: E402
from src.checkpoint.evaluate import DAT, KHONG_CO_NGUOI, KHONG_DAT  # noqa: E402
from src.config import DEFAULT_SETTINGS, load_settings  # noqa: E402

CO_MAT, VE_SOM_VIEC, MUON_VIEC = "co_mat_chua_cham_cong", "ve_som_khong_phep", "di_muon_khong_phep"
NGHI_VAN_LAM = "nghi_phep_van_di_lam"
CU = {**ATT_VANG, "khong_vao_cuoi_ca_phut": 0, "nguong_ngay_cong": 0}  # tat hai quy tac moi
D11 = date(2026, 10, 11)  # Chu nhat


def ngay_cong_cua(r: dict) -> tuple:
    return r["trang_thai_ngay"], r["ngay_cong"], r["cong_quy_doi"]


class B1Case(VangCase):
    """VangCase (An = mat 0, Binh = mat 1, xet viec 31 ngay) + tien ich cua file nay."""

    def muc(self, loai=CO_MAT, now=vn(29, 22, 0), att=ATT_VANG) -> list[tuple]:
        """(ma, ngay, mo ta) cac muc mot loai trong Viec can xu ly, cu truoc moi sau."""
        self.s.expire_all()
        return sorted((x["ma"], x["ngay"], x["mo_ta"]) for x in bao_cao.viec_can_xu_ly(self.s, att, now) if x["loai"] == loai)

    def quet(self, *cac_luc, face_index=0, att=None) -> dict:
        """Quet o cong lan luot; tra ve su kien cua lan cuoi. att: cau hinh cham cong khac mac dinh."""
        for t in cac_luc:
            ev = xu_ly_luot(self.s, luot(t, DAT, (), face_index), settings={**SETTINGS, "attendance": att or ATT}, nhan_dien=self.nd,
                            image_dir=self.dir / "anh_luot")
        return ev

    def di(self, d: date, tu: time, den: time, worker=None, user=None, tinh_cong=None) -> Phep:
        """Phep ra ngoai cong viec, tao luc 06:00 ngay do."""
        return phep.them_phep(self.s, worker or self.an, d, "ra_ngoai_cong_viec", "Đi lấy vật tư", user or self.admin, ATT, tu_gio=tu,
                              den_gio=den, tinh_cong=tinh_cong, now=datetime.combine(d, time(6), tzinfo=TZ))

    def phep_tho(self, worker, d: date, loai: str, tu: time | None = None, den: time | None = None, tinh_cong=True,
                 trang_thai="da_duyet") -> Phep:
        """Ghi thang vao CSDL: du lieu cu, khong qua kiem tra trung."""
        p = Phep(worker_id=worker.id, ngay=d, loai=loai, tu_gio=tu, den_gio=den, tinh_cong=tinh_cong, ly_do="Dữ liệu cũ",
                 trang_thai=trang_thai)
        self.s.add(p)
        self.s.commit()
        return p

    def to_truong(self) -> User:
        """Chi co quyen de nghi: phep nguoi nay tao o trang thai cho duyet."""
        u = User(username="tt", password_hash=FAST_HASH, full_name="Tổ trưởng", role="to_truong", is_active=True)
        self.s.add(u)
        self.s.commit()
        return u

    def dem_truy_van(self, ham) -> tuple[int, object]:
        so = []

        def ghi(conn, cursor, statement, *a):
            so.append(statement)
        event.listen(self.db.engine, "before_cursor_execute", ghi)
        try:
            with self.db.session() as s:
                kq = ham(s)
        finally:
            event.remove(self.db.engine, "before_cursor_execute", ghi)
        return len(so), kq


# ============================== 1. Khong tu ghi gio vao o cuoi ca ==============================
class CuoiCaTest(B1Case):
    def test_1_bien_gio(self):
        ev = self.run_luot(vn(29, 16, 29, 59))
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"]), (GHI_VAO, None))
        self.assertEqual(len(self.phien()), 1)
        for gio in ((16, 30, 0), (17, 0, 0)):
            ev = self.run_luot(vn(29, *gio), face_index=1)
            self.assertEqual((ev["hanh_dong"], ev["huong"], ev["ly_do_ghi"], ev["mau"], ev["ghi_cong"]),
                             (KHONG_GHI, VAO, "sap_het_ca", VANG, False), gio)
            self.assertEqual((ev["thong_bao"], ev["thong_bao_phu"]),
                             ("Trần Thị Bình: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ", None))
            self.assertEqual(self.check(ev).action_reason, "sap_het_ca")
        ev = self.run_luot(vn(29, 17, 0, 1), face_index=1)
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"], ev["mau"], ev["thong_bao"]),
                         (KHONG_GHI, "ngoai_gio_vao", VANG, "Đã hết giờ vào ca hôm nay"))
        self.assertIsNone(self.att(self.binh))

    def test_1_luot_ra_va_chong_trung_van_xet_truoc(self):
        self.run_luot(vn(29, 7, 0))
        self.assertEqual(self.run_luot(vn(29, 16, 40))["hanh_dong"], GHI_RA)
        self.assertEqual(self.run_luot(vn(29, 16, 49, 59))["hanh_dong"], BO_QUA_TRUNG)
        ev = self.run_luot(vn(29, 16, 50))
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"]), (KHONG_GHI, SAP_HET_CA))
        self.assertEqual(ev["thong_bao"], "Nguyễn Văn An: đã ghi giờ ra 16:40, sắp hết ca nên không ghi giờ vào nữa")

    def test_1_xet_gio_truoc_bao_ho(self):
        for kq, thieu in ((KHONG_DAT, ["thieu_mu"]), (KHONG_CO_NGUOI, [])):
            ev = self.run_luot(vn(29, 16, 45), kq, thieu)
            self.assertEqual((ev["ly_do_ghi"], ev["mau"], ev["thong_bao"]),
                             (SAP_HET_CA, VANG, "Nguyễn Văn An: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ"), kq)
        ev = self.run_luot(vn(29, 16, 45), face_index=50)  # nguoi chua nhan ra: nhu cu
        self.assertEqual((ev["ly_do_ghi"], ev["thong_bao"]), (None, "Chưa nhận diện được, mời nhìn thẳng camera"))

    def test_1_can_bo_them_tay_khong_bi_chan(self):
        them_phien(self.s, self.an, D29, time(16, 40), time(17, 0), "Làm bù", self.admin, ATT, now=vn(29, 17, 5))
        self.assertEqual([(p.vao_at, p.ra_at) for p in self.phien()], [(vn(29, 16, 40), vn(29, 17, 0))])


# ============================== 2-4. Loi nhac tu luot quet o cong ==============================
class NhacTuCongTest(B1Case):
    def test_2_nghi_trua_roi_quen_quet_den_cuoi_ca(self):
        self.quet(vn(29, 7, 0), vn(29, 11, 30))
        self.assertEqual(self.quet(vn(29, 17, 0))["ly_do_ghi"], SAP_HET_CA)
        self.assertEqual(len(self.phien()), 1)
        r = self.ngay()
        self.assertEqual((*ngay_cong_cua(r), r["ve_som_phut"]), (tc.TT_VE_SOM, 1, 0.5, 330))
        self.assertEqual(self.muc(), [("CN001", "2026-10-29", "Quét ở cổng lúc 17:00, sau giờ ra 11:30")])
        self.assertEqual(self.muc(VE_SOM_VIEC),
                         [("CN001", "2026-10-29", "Về sớm 330 phút, chưa có phép (có quét ở cổng lúc 17:00)")])
        sua_phien(self.s, self.phien()[0], None, time(17, 0), "Trưa không ra ngoài", self.admin, ATT, now=vn(29, 18, 0))
        self.assertEqual((self.muc(), self.muc(VE_SOM_VIEC)), ([], []))
        self.assertEqual(ngay_cong_cua(self.ngay()), (tc.TT_DU_CONG, 1, 1.0))

    def test_2_nhap_gio_ra_17h_cho_nguoi_quet_luc_17h_le_giay(self):
        self.quet(vn(29, 7, 0), vn(29, 11, 30))
        self.assertEqual(self.quet(vn(29, 17, 0, 23))["ly_do_ghi"], NGOAI_GIO_VAO)
        self.assertEqual(len(self.muc()), 1)
        them_phien(self.s, self.an, D29, time(12, 30), time(17, 0), "Quên quét chiều", self.admin, ATT, now=vn(29, 18, 0))
        self.assertEqual((self.muc(), self.muc(VE_SOM_VIEC)), ([], []))

    def test_3_ca_ngay_chi_quet_luc_17h(self):
        self.quet(vn(13, 17, 0))
        nhac = [("CN001", "2026-10-13", "Quét ở cổng lúc 17:00, chưa có giờ vào")]
        self.assertEqual(self.muc(now=vn(13, 18, 0)), nhac)
        self.assertNotIn(D13, self.muc_vang(now=vn(13, 18, 0)))  # hom do chua phai vang
        self.assertEqual(self.muc_vang()[D13]["mo_ta"], "Vắng cả ngày, chưa có phép (có quét ở cổng lúc 17:00)")
        self.assertEqual(self.muc_vang()[D12]["mo_ta"], "Vắng cả ngày, chưa có phép")
        self.assertEqual(self.muc_vang(self.binh)[D13]["mo_ta"], "Vắng cả ngày, chưa có phép")
        self.assertEqual(self.muc(now=BAY_GIO), nhac)
        bo_qua_chua_cham_cong(self.s, self.an, D13, "Ghé lấy đồ", self.admin, ATT_VANG, BAY_GIO)
        self.assertEqual(self.muc(now=BAY_GIO), [])
        nk = self.nhat_ky(BO_QUA_CHUA_CHAM_CONG)
        self.assertEqual([(x.gia_tri_moi, x.ly_do) for x in nk], [("Quét ở cổng lúc 17:00, chưa có giờ vào", "Ghé lấy đồ")])
        self.assertIsNone(self.att(self.an, 13))
        with self.assertRaisesRegex(ChamCongError, "đã được bỏ qua"):
            bo_qua_chua_cham_cong(self.s, self.an, D13, "Lần nữa", self.admin, ATT_VANG, BAY_GIO)

    def test_3_them_gio_cong_thi_mat_ca_hai_muc(self):
        self.quet(vn(13, 17, 0))
        them_phien(self.s, self.an, D13, time(7, 0), time(17, 0), "Máy cổng hỏng", self.admin, ATT, now=BAY_GIO)
        self.assertEqual(self.muc(now=BAY_GIO), [])
        self.assertNotIn(D13, self.muc_vang())
        with self.assertRaisesRegex(ChamCongError, "không có lời nhắc"):
            bo_qua_chua_cham_cong(self.s, self.an, D13, "Thừa", self.admin, ATT_VANG, BAY_GIO)

    def test_4_da_co_gio_ra_cuoi_ca_hoac_quet_ngoai_khung(self):
        self.quet(vn(29, 7, 0), vn(29, 16, 40))
        ev = self.quet(vn(29, 16, 55))
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"]), (KHONG_GHI, SAP_HET_CA))
        self.assertEqual((len(self.phien()), self.muc()), (1, []))
        for t in (vn(29, 5, 30), vn(29, 23, 20)):
            self.assertEqual(self.quet(t, face_index=1)["ly_do_ghi"], NGOAI_GIO_VAO)
        self.assertEqual(self.muc(now=vn(29, 23, 30)), [])

    def test_4_khung_gio_va_nhieu_lan_quet(self):
        """Tu 16:30:00 den 21:00:00 (het ca + 4 gio), ca hai bien."""
        self.quet(vn(28, 21, 0, 1), vn(29, 21, 0, 0))
        self.assertEqual(self.muc(), [("CN001", "2026-10-29", "Quét ở cổng lúc 21:00, chưa có giờ vào")])
        self.quet(vn(29, 16, 30), vn(29, 18, 15))
        self.assertEqual(self.muc(), [("CN001", "2026-10-29", "Quét ở cổng lần đầu 16:30, lần cuối 21:00, chưa có giờ vào")])
        self.assertEqual({x["mo_ta"] for d, x in self.muc_vang(now=vn(30, 9, 0)).items() if d == D29},
                         {"Vắng cả ngày, chưa có phép (có quét ở cổng lần đầu 16:30, lần cuối 21:00)"})

    def test_4_cua_so_ngay(self):
        self.quet(vn(13, 17, 0))
        for now, co in ((vn(13, 17, 0), True), (vn(13, 12, 0, month=11), True), (vn(14, 12, 0, month=11), False)):
            self.assertEqual(bool(self.muc(now=now)), co, now)  # 31 ngay truoc 13/11 la 13/10
        self.assertEqual(self.muc(now=BAY_GIO, att=ATT), [])   # vang_xet_toi_da_ngay = 0: chi hom nay
        self.assertEqual(len(self.muc(now=vn(13, 18, 0), att=ATT)), 1)

    def test_4_di_cong_tac_toi_cuoi_ca_thi_khong_nhac(self):
        """Phep ra ngoai cong viec DA DUYET, den_gio tu 16:30 tro di: coi nhu da co gio cuoi ca, luc ve di ngang cong khong bi nhac."""
        ca_ngay, chieu, sang = (time(7), time(17)), (time(13), time(17)), (time(8), time(10))
        tt = self.to_truong()
        ds = {}
        for d, quet, tu_den, nguoi_tao in ((12, [(16, 45)], ca_ngay, None),
                                           (13, [(7, 0), (11, 30), (16, 45)], chieu, None),        # lam sang, chieu di cong tac
                                           (14, [(17, 0)], sang, None),                            # cong tac xong tu 10:00: van nhac
                                           (15, [(16, 45)], ca_ngay, tt),                          # cho duyet: van nhac
                                           (16, [(16, 45)], (time(13), time(16, 30)), None),       # dung bien
                                           (19, [(16, 45)], (time(13), time(16, 29)), None)):      # truoc bien 1 phut: van nhac
            ds[d] = self.di(date(2026, 10, d), *tu_den, user=nguoi_tao)
            self.assertEqual(self.quet(*(vn(d, *g) for g in quet))["ly_do_ghi"], SAP_HET_CA, d)
        now = vn(19, 22, 0)

        def nhac() -> list[tuple]:
            return [(ngay, mo_ta) for _, ngay, mo_ta in self.muc(now=now)]
        self.assertEqual(nhac(), [("2026-10-14", "Quét ở cổng lúc 17:00, chưa có giờ vào"),
                                  ("2026-10-15", "Quét ở cổng lúc 16:45, chưa có giờ vào"),
                                  ("2026-10-19", "Quét ở cổng lúc 16:45, chưa có giờ vào")])
        so, kq = self.dem_truy_van(lambda s: len(quet_cong_chua_cham_cong(s, ATT_VANG, now)))
        self.assertEqual((so, kq), (11, 3))  # 1 truy van luot + 10 truy van gop; khong tang theo so nguoi: test so truy van o duoi
        phep.duyet_phep(self.s, ds[15], self.admin, ATT, now=now)
        phep.huy_phep(self.s, ds[12], "Không đi nữa", self.admin, ATT, now=now)
        self.assertEqual([ngay for ngay, _ in nhac()], ["2026-10-12", "2026-10-14", "2026-10-19"])

    def test_phien_dang_mo_hoac_thieu_gio_ra_thi_khong_nhac(self):
        self.quet(vn(29, 17, 0))
        p = them_phien(self.s, self.an, D29, time(13, 0), None, "Quên quét", self.admin, ATT, now=vn(29, 17, 30))
        self.assertEqual(self.muc(now=vn(29, 17, 30)), [])      # phien dang mo
        danh_dau_thieu_gio_ra(self.s, ATT, now=vn(29, 21, 30))
        self.assertEqual(self.phien()[0].trang_thai, tc.THIEU_GIO_RA)
        self.assertEqual(self.muc(now=vn(29, 21, 30)), [])      # da co muc "Thieu gio ra" rieng
        huy_phien(self.s, p, "Nhập nhầm", self.admin, ATT, now=vn(29, 21, 40))
        self.assertEqual(len(self.muc()), 1)                    # phien huy khong tinh: loi nhac hien lai

    def test_gop_voi_camera_phong_lab(self):
        cam = CameraGiamSat(ten="Lab")
        self.s.add(cam)
        self.s.flush()
        for w, t in ((self.an, vn(13, 8, 15)), (self.binh, vn(13, 9, 0))):
            self.s.add(SuKienViPham(khoa=f"c{w.id}", camera_id=cam.id, loai="chua_cham_cong", worker_id=w.id, danh_tinh="da_xac_dinh",
                                    mon_thieu=[], bat_dau_luc=t, ket_thuc_luc=t + timedelta(minutes=1), trang_thai="cho_xac_minh",
                                    chi_tiet={}))
        self.s.commit()
        self.quet(vn(13, 17, 0))
        cau = "Camera phòng lab thấy lúc 08:15, quét ở cổng lúc 17:00, chưa có giờ vào"
        self.assertEqual(self.muc(now=BAY_GIO), [("CN001", "2026-10-13", cau),
                                                 ("CN002", "2026-10-13", "Camera phòng lab thấy lúc 09:00, chưa có giờ vào")])
        self.assertEqual(self.muc_vang()[D13]["mo_ta"], "Vắng cả ngày, chưa có phép (camera phòng lab có thấy trong ngày)"
                                                        " (có quét ở cổng lúc 17:00)")
        bo_qua_chua_cham_cong(self.s, self.an, D13, "Khách", self.admin, ATT_VANG, BAY_GIO)  # mot lan bo qua cho ca hai nguon
        self.assertEqual([x[0] for x in self.muc(now=BAY_GIO)], ["CN002"])
        self.assertEqual(self.nhat_ky(BO_QUA_CHUA_CHAM_CONG)[0].gia_tri_moi, cau)

    def test_so_truy_van_nguon_cong_co_dinh(self):
        def dem():
            return self.dem_truy_van(lambda s: len(quet_cong_chua_cham_cong(s, ATT_VANG, BAY_GIO)))
        self.assertEqual(dem(), (1, 0))  # khong ai quet muon: chi 1 truy van
        self.quet(vn(12, 7, 0), vn(12, 11, 30), vn(12, 17, 0))
        self.quet(vn(13, 17, 0), face_index=1)
        it = dem()
        self.assertEqual(it[1], 2)
        for i in range(18):
            w = add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}")
            self.s.add_all(PpeCheck(worker_id=w.id, checked_at=t, face_status="DA_NHAN_RA", result=DAT, action=KHONG_GHI,
                                    action_reason=ly_do) for t, ly_do in ((vn(12, 17, 0), SAP_HET_CA), (vn(13, 18, 0), NGOAI_GIO_VAO)))
        self.s.commit()
        nhieu = dem()
        self.assertEqual(nhieu, (it[0], 2 + 18 * 2))


# ============================== 5. Ngay cong tu nua ca ==============================
class NuaCaTest(B1Case):
    def test_5_duoi_nua_ca_thi_khong(self):
        for d, ra, phut, quy_doi, cong in ((26, (7, 11), 11, 0.02, 0), (27, (11, 0), 240, 0.44, 0), (28, (11, 29, 59), 269, 0.5, 0),
                                           (29, (11, 30), 270, 0.5, 1)):
            self.quet(vn(d, 7, 0), vn(d, *ra))
            r = self.ngay(d=date(2026, 10, d))
            self.assertEqual((r["so_phut_lam"], *ngay_cong_cua(r)), (phut, tc.TT_VE_SOM, cong, quy_doi), d)
        th = self.thang(self.an, now=vn(29, 23, 0))
        self.assertEqual((th["so_ngay_cong"], th["tong_phut"], th["tong_cong_quy_doi"]), (1, 790, 1.46))

    def test_5_cong_ca_phut_cong_tac_va_phep_tinh_cong(self):
        self.quet(vn(28, 7, 0), vn(28, 11, 0), vn(29, 7, 0), vn(29, 11, 0))  # 240 phut moi ngay
        self.di(date(2026, 10, 28), time(11, 0), time(11, 30))
        self.di(D29, time(11, 0), time(11, 30), tinh_cong=False)
        self.assertEqual(ngay_cong_cua(self.ngay(d=date(2026, 10, 28))), (tc.TT_VE_SOM, 1, 0.5))  # 240 + 30 phut cong tac
        self.assertEqual(ngay_cong_cua(self.ngay()), (tc.TT_VE_SOM, 0, 0.44))
        phep.them_phep(self.s, self.an, D29, "ve_som", "Khám bệnh", self.admin, ATT, tu_gio=time(16, 30), tinh_cong=True, now=vn(29, 12, 0))
        self.assertEqual(ngay_cong_cua(self.ngay()), (tc.TT_VE_SOM, 1, 0.5))                      # 240 + 30 phut phep tinh cong

    def test_5_thieu_gio_ra_van_la_0(self):
        self.quet(vn(29, 7, 0), vn(29, 12, 0), vn(29, 12, 30))
        danh_dau_thieu_gio_ra(self.s, ATT, now=vn(29, 21, 30))
        r = self.ngay()
        self.assertEqual((r["trang_thai_ngay"], r["ngay_cong"], r["so_phut_lam"]), (tc.TT_THIEU_GIO_RA, 0, 270))


# ============================== 6-8. Cong tac khong qua cong ==============================
class CongTacTest(B1Case):
    def test_6_ca_ngay_khong_quet(self):
        self.di(D13, time(7, 0), time(17, 0))
        r = self.ngay(d=D13, now=BAY_GIO)
        self.assertEqual(ngay_cong_cua(r), ("cong_tac", 1, 1.0))
        self.assertEqual((r["ten_trang_thai"], r["phut_cong_tac"], r["so_phut_lam"], r["phien"], r["attendance_id"]),
                         ("Công tác", 540, 0, [], None))
        self.assertNotIn(D13, self.muc_vang())
        self.assertIn(D13, self.muc_vang(self.binh))

    def test_6_chua_het_ca_thi_chua_tinh_cong(self):
        self.di(D13, time(7, 0), time(17, 0))
        for now, kq in ((vn(13, 10, 0), (0, 0.0, 0)), (vn(13, 16, 59, 59), (0, 0.0, 0)), (vn(13, 17, 0), (1, 1.0, 540))):
            r = self.ngay(d=D13, now=now)
            self.assertEqual((r["trang_thai_ngay"], r["ngay_cong"], r["cong_quy_doi"], r["phut_cong_tac"]), (tc.TT_CONG_TAC, *kq), now)
        self.assertEqual(self.ngay(d=D13, now=vn(12, 12, 0))["trang_thai_ngay"], tc.TT_CHUA_DEN)

    def test_6_phep_khong_du_dieu_kien_thi_nhu_cu(self):
        """Cho duyet, khong tinh cong, hoac duoi nua ca: van la Chua vao trong ngay, Vang tu hom sau."""
        ds = [add_worker(self.s, f"CN1{i}", f"Công nhân {i}") for i in range(4)]
        self.di(D13, time(7, 0), time(17, 0), ds[0], self.to_truong())
        self.di(D13, time(7, 0), time(17, 0), ds[1], tinh_cong=False)
        self.di(D13, time(8, 0), time(10, 0), ds[2])
        self.di(D13, time(7, 0), time(11, 29), ds[3])
        for w in ds:
            self.assertEqual(ngay_cong_cua(self.ngay(w, D13, now=vn(13, 10, 0))), (tc.TT_CHUA_VAO, 0, 0.0), w.code)
            self.assertEqual(ngay_cong_cua(self.ngay(w, D13, now=BAY_GIO)), (tc.TT_VANG, 0, 0.0), w.code)
            self.assertIn(D13, self.muc_vang(w), w.code)
        self.di(D13, time(7, 0), time(11, 30))  # dung nua ca
        self.assertEqual(ngay_cong_cua(self.ngay(d=D13, now=BAY_GIO)), (tc.TT_CONG_TAC, 1, 0.5))

    def test_6_thu_tu_trang_thai(self):
        self.di(D11, time(7, 0), time(17, 0))
        self.assertEqual(ngay_cong_cua(self.ngay(d=D11, now=BAY_GIO)), (tc.TT_NGHI_TUAN, 0, 0.0))
        self.phep_tho(self.an, D13, "nghi_ca_ngay", tinh_cong=False)  # du lieu cu: vua nghi ca ngay vua cong tac
        self.phep_tho(self.an, D13, "ra_ngoai_cong_viec", time(7, 0), time(17, 0))
        self.assertEqual(ngay_cong_cua(self.ngay(d=D13, now=BAY_GIO)), (tc.TT_NGHI_PHEP, 0, 0.0))
        w = add_worker(self.s, "CN040", "Phan Văn Lâm", ngay_vao_lam=D14)
        self.phep_tho(w, D13, "ra_ngoai_cong_viec", time(7, 0), time(17, 0))
        self.assertEqual(self.ngay(w, D13, now=BAY_GIO)["trang_thai_ngay"], tc.TT_NGOAI_THOI_GIAN)

    def test_6_huy_phep_thi_ve_vang_va_phien_huy_khong_tinh(self):
        p = self.di(D13, time(7, 0), time(17, 0))
        seg = them_phien(self.s, self.an, D13, time(7, 0), time(8, 0), "Nhầm", self.admin, ATT, now=BAY_GIO)
        self.assertEqual(self.ngay(d=D13, now=BAY_GIO)["trang_thai_ngay"], tc.TT_VE_SOM_CO_PHEP)
        huy_phien(self.s, seg, "Nhập nhầm", self.admin, ATT, now=BAY_GIO)
        self.assertEqual(ngay_cong_cua(self.ngay(d=D13, now=BAY_GIO)), (tc.TT_CONG_TAC, 1, 1.0))
        phep.huy_phep(self.s, p, "Không đi nữa", self.admin, ATT, now=BAY_GIO)
        self.assertEqual(ngay_cong_cua(self.ngay(d=D13, now=BAY_GIO)), (tc.TT_VANG, 0, 0.0))

    def test_7_cong_tac_dau_ca(self):
        self.di(D29, time(7, 0), time(11, 30))
        self.quet(vn(29, 12, 30))
        r = self.ngay(now=vn(29, 13, 0))
        self.assertEqual((r["trang_thai_ngay"], r["muon_co_phep"], r["phut_cong_tac"]), (tc.TT_DANG_LAM, True, 0))  # phien dau chua dong
        self.quet(vn(29, 17, 0))
        r = self.ngay()
        self.assertEqual((*ngay_cong_cua(r), r["phut_cong_tac"], r["di_muon_phut"], r["so_phut_lam"]),
                         (tc.TT_DI_MUON_CO_PHEP, 1, 1.0, 270, 330, 270))
        self.assertEqual(self.muc(MUON_VIEC), [])
        th = self.thang(self.an, now=vn(29, 23, 0))
        self.assertEqual((th["so_lan_muon"], th["so_lan_muon_khong_phep"]), (1, 0))

    def test_7_cong_tac_cuoi_ca(self):
        self.di(D29, time(13, 0), time(17, 0))
        ev = self.quet(vn(29, 7, 0), vn(29, 13, 0))
        self.assertEqual((ev["thong_bao"], ev["thong_bao_phu"]), ("Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 13:00 (về sớm có phép)", None))
        r = self.ngay()
        self.assertEqual((*ngay_cong_cua(r), r["phut_cong_tac"], r["ve_som_phut"]), (tc.TT_VE_SOM_CO_PHEP, 1, 1.0, 240, 240))
        self.assertEqual(self.muc(VE_SOM_VIEC), [])

    def test_7_dung_sai_va_phep_khong_tinh_cong(self):
        """Con thieu toi 15 phut thi van la co phep; phep khong nam trong phan vang thi khong giup gi."""
        for d, vao, tu_den, trang_thai in ((26, (12, 45), (time(7), time(11, 30)), tc.TT_DI_MUON_CO_PHEP),
                                           (27, (12, 46), (time(7), time(11, 30)), tc.TT_DI_MUON),
                                           (28, (7, 10), (time(14), time(15)), tc.TT_DI_MUON)):
            self.di(date(2026, 10, d), *tu_den)
            self.quet(vn(d, *vao), vn(d, 17, 0))
            self.assertEqual(self.ngay(d=date(2026, 10, d))["trang_thai_ngay"], trang_thai, d)
        self.di(D29, time(7, 0), time(11, 30), tinh_cong=False)
        self.quet(vn(29, 12, 30), vn(29, 17, 0))
        r = self.ngay()
        self.assertEqual((*ngay_cong_cua(r), r["phut_cong_tac"]), (tc.TT_DI_MUON_CO_PHEP, 1, 0.5, 0))

    def test_7_cong_tac_noi_voi_phep_di_muon_ve_som(self):
        """Hai phep noi nhau che het phan vang thi co phep; phut cong tac va cong quy doi van tinh nhu cu. Ho nhau qua 15 phut, hoac
        phep cong tac khong nam trong phan vang, thi van la khong phep."""
        muon, som, ngoai = "di_muon", "ve_som", "ra_ngoai_cong_viec"
        for d, pheps, vao, ra, trang_thai, phut_ct, quy_doi in (
                (26, [(muon, None, time(9)), (ngoai, time(9), time(11))], (11, 0), (17, 0), tc.TT_DI_MUON_CO_PHEP, 120, 0.78),
                (27, [(ngoai, time(14), time(16)), (som, time(16), None)], (7, 0), (14, 0), tc.TT_VE_SOM_CO_PHEP, 120, 0.89),
                (28, [(muon, None, time(9)), (ngoai, time(9, 30), time(11))], (11, 0), (17, 0), tc.TT_DI_MUON, 90, 0.72),
                (29, [(muon, None, time(11, 30)), (ngoai, time(14), time(15))], (12, 40), (17, 0), tc.TT_DI_MUON, 0, 0.48)):
            ngay = date(2026, 10, d)
            for loai, tu, den in pheps:
                phep.them_phep(self.s, self.an, ngay, loai, "Việc nhà", self.admin, ATT, tu_gio=tu, den_gio=den, now=vn(d, 6, 0))
            self.quet(vn(d, *vao), vn(d, *ra))
            r = self.ngay(d=ngay)
            self.assertEqual((r["trang_thai_ngay"], r["phut_cong_tac"], r["cong_quy_doi"]), (trang_thai, phut_ct, quy_doi), d)
        self.assertEqual(self.muc(MUON_VIEC), [("CN001", "2026-10-28", "Đi muộn 240 phút, chưa có phép"),
                                               ("CN001", "2026-10-29", "Đi muộn 340 phút, chưa có phép")])
        self.assertEqual(self.muc(VE_SOM_VIEC), [])

    def test_7_cong_tac_giua_hai_phien_nhu_cu(self):
        self.di(D29, time(9, 0), time(11, 0))
        self.quet(vn(29, 7, 0), vn(29, 9, 0), vn(29, 11, 0), vn(29, 17, 0))
        r = self.ngay()
        self.assertEqual((*ngay_cong_cua(r), r["phut_cong_tac"], r["phut_ra_ngoai"], r["so_lan_ra_ngoai"]), (tc.TT_DU_CONG, 1, 1.0, 120, 0, 0))

    def test_8_hai_phep_cu_chong_nhau_khong_tinh_hai_lan(self):
        ngoai, t = "ra_ngoai_cong_viec", time
        for d, pheps, quet, kq in (
                (20, [(ngoai, t(7), t(13)), (ngoai, t(11), t(17))], [], (tc.TT_CONG_TAC, 1, 1.0)),
                (21, [(ngoai, t(8), t(12)), (ngoai, t(10), t(14))], [(7, 0), (8, 0), (14, 0), (17, 0)], (tc.TT_DU_CONG, 1, 1.0)),
                (22, [("di_muon", None, t(9)), (ngoai, t(7), t(10))], [(10, 0), (17, 0)], (tc.TT_DI_MUON_CO_PHEP, 1, 1.0)),
                (23, [("ve_som", t(15), None), (ngoai, t(14), t(17))], [(7, 0), (14, 0)], (tc.TT_VE_SOM_CO_PHEP, 1, 1.0))):
            for loai, tu, den in pheps:
                self.phep_tho(self.an, date(2026, 10, d), loai, tu, den)
            for gio in quet:
                self.quet(vn(d, *gio))
            r = self.ngay(d=date(2026, 10, d))
            self.assertEqual(ngay_cong_cua(r), kq, d)
            self.assertEqual(r["so_phut_lam"] + r["phut_cong_tac"] + r["phut_phep_tinh_cong"], 540, d)


# ============================== 9. Phep trung gio ==============================
CA_NGAY, MUON, SOM, NGOAI = ("nghi_ca_ngay", None, None), ("di_muon", None, time(9, 0)), ("ve_som", time(15, 0), None), \
    ("ra_ngoai_cong_viec", time(9, 0), time(11, 0))


class PhepTrungTest(B1Case):
    D30 = date(2026, 10, 30)

    def them(self, p: tuple, user=None, worker=None, d=None) -> Phep:
        loai, tu, den = p
        return phep.them_phep(self.s, worker or self.an, d or self.D30, loai, "Việc nhà", user or self.admin, ATT, tu_gio=tu, den_gio=den,
                              now=vn(29, 9, 0))

    def dem(self) -> tuple[int, int]:
        return tuple(self.s.scalar(select(func.count(m.id))) for m in (Phep, NhatKyChamCong))

    def test_9_moi_cap_chong_nhau_bi_tu_choi(self):
        tt = self.to_truong()
        cap = [(CA_NGAY, x) for x in (CA_NGAY, MUON, SOM, NGOAI)] + [
            (MUON, ("di_muon", None, time(10, 0))), (SOM, ("ve_som", time(16, 0), None)),
            (NGOAI, ("ra_ngoai_cong_viec", time(10, 59), time(12, 0))), (NGOAI, ("ra_ngoai_cong_viec", time(9, 30), time(10, 0))),
            (("di_muon", None, time(9, 1)), NGOAI), (("ve_som", time(10, 59), None), NGOAI), (("di_muon", None, time(15, 1)), SOM)]
        for a, b in cap + [(b, a) for a, b in cap]:
            for user, ten_tt in ((self.admin, "đã duyệt"), (tt, "chờ duyệt")):
                with self.subTest(co_san=a, them=b, trang_thai=ten_tt):
                    cu = self.them(a, user)
                    truoc = self.dem()
                    with self.assertRaises(ChamCongError) as ctx:
                        self.them(b)
                    self.assertEqual(str(ctx.exception), f"Ngày 30/10/2026 đã có phép trùng giờ: {phep.mo_ta(cu)} ({ten_tt}). "
                                                         "Chọn giờ khác, hoặc huỷ phép đó trước")
                    self.assertEqual(self.dem(), truoc)
                    phep.huy_phep(self.s, cu, "Đổi giờ", self.admin, ATT, now=vn(29, 9, 0))  # huy phep cu roi thi them duoc
                    phep.huy_phep(self.s, self.them(b), "Xong", self.admin, ATT, now=vn(29, 9, 0))

    def test_9_chi_cham_nhau_hoac_khac_ngay_khac_nguoi_thi_duoc(self):
        for p in (MUON, NGOAI, ("ra_ngoai_cong_viec", time(11, 0), time(15, 0)), SOM):  # den 09:00, 09-11, 11-15, tu 15:00
            self.assertEqual(self.them(p).trang_thai, "da_duyet")
        self.them(CA_NGAY, worker=self.binh)
        self.them(CA_NGAY, d=date(2026, 10, 31))
        with self.assertRaises(ChamCongError) as ctx:  # neu du cac phep dang trung
            self.them(("ra_ngoai_cong_viec", time(8, 0), time(10, 0)))
        self.assertEqual(str(ctx.exception), "Ngày 30/10/2026 đã có phép trùng giờ: Đi muộn đến 09:00 (đã duyệt); "
                                             "Ra ngoài công việc 09:00–11:00 (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước")

    def test_9_phep_bi_tu_choi_khong_tinh(self):
        p = self.them(CA_NGAY, self.to_truong())
        phep.tu_choi_phep(self.s, p, "Thiếu người", self.admin, ATT, now=vn(29, 10, 0))
        self.assertEqual(self.them(NGOAI).trang_thai, "da_duyet")

    def test_9_du_lieu_cu_giu_nguyen(self):
        """Hai phep cho duyet da chong nhau tu truoc: van duyet duoc, khong ai bi sua."""
        ds = [self.phep_tho(self.an, self.D30, "ra_ngoai_cong_viec", time(8), time(10), trang_thai="cho_duyet") for _ in range(2)]
        for p in ds:
            phep.duyet_phep(self.s, p, self.admin, ATT, now=vn(29, 10, 0))
        self.assertEqual([p.trang_thai for p in self.s.scalars(select(Phep).order_by(Phep.id))], ["da_duyet"] * 2)


# ============================== 9, 10 qua API: quyen, to ==============================
class QuyenVaToTest(PhanQuyenCase):
    """Dong ho ung dung co dinh 18:00 thu Nam 29/10/2026. Binh thuoc to 1 (co to truong), Cuong to 2."""

    def setUp(self):
        super().setUp()
        co_dinh_gio(self, D29, time(18, 0))

    def viec(self, vai_tro: str, loai: str) -> list[dict]:
        self.dang_nhap(vai_tro)
        r = self.client.get("/api/viec-can-xu-ly")
        self.assertEqual(r.status_code, 200, r.text)
        return sorted((x for x in r.json()["ds"] if x["loai"] == loai), key=lambda x: x["ma"])

    def them(self, worker_id: int, loai: str, ngay=D29, **gio):
        return self.client.post("/api/phep", json={"worker_id": worker_id, "ngay": ngay.isoformat(), "loai": loai, "ly_do": "Việc nhà", **gio})

    def lam_ca_ngay(self, face_index: int) -> None:
        for t in (vn(29, 7, 0), vn(29, 17, 0)):
            self.add_check(t, face_index=face_index)

    def test_9_api_tra_400_neu_ro_phep_dang_co(self):
        self.dang_nhap(TT)
        r = self.them(self.binh_id, "di_muon", den_gio="09:00")
        self.assertEqual((r.status_code, r.json()["trang_thai"]), (201, "cho_duyet"))
        for vt in (TT, NS, QT):
            self.dang_nhap(vt)
            r = self.them(self.binh_id, "ra_ngoai_cong_viec", tu_gio="08:00", den_gio="10:00")
            self.assertEqual((r.status_code, r.json()["detail"]), (400, "Ngày 29/10/2026 đã có phép trùng giờ: Đi muộn đến 09:00 (chờ duyệt). "
                                                                        "Chọn giờ khác, hoặc huỷ phép đó trước"), vt)
        self.assertEqual(self.them(self.binh_id, "ra_ngoai_cong_viec", tu_gio="09:00", den_gio="10:00").status_code, 201)

    def test_10_co_phep_nghi_nhung_van_di_lam(self):
        self.dang_nhap(NS)
        ids = [self.them(w, "nghi_ca_ngay").json()["id"] for w in (self.binh_id, self.cuong_id)]
        self.assertEqual(self.viec(QT, NGHI_VAN_LAM), [])  # co phep, chua di lam
        for i in (1, 2):
            self.lam_ca_ngay(i)
        for vt in (QT, BCH, NS):
            ds = self.viec(vt, NGHI_VAN_LAM)
            self.assertEqual([(x["ma"], x["ngay"], x["phep_id"]) for x in ds], [("CN002", "2026-10-29", ids[0]), ("CN003", "2026-10-29", ids[1])], vt)
        self.assertEqual((ds[0]["ten_loai"], ds[0]["mo_ta"]), ("Có phép nghỉ nhưng vẫn đi làm", "Có phép nghỉ cả ngày, nhưng đã vào làm lúc 07:00"))
        for vt in (TT, GS):  # to truong chi de nghi phep, khong duyet
            self.assertEqual(self.viec(vt, NGHI_VAN_LAM), [], vt)
        self.dang_nhap(BV)
        self.assertEqual(self.client.get("/api/viec-can-xu-ly").status_code, 403)

        def cong():
            r = self.client.get(f"/api/bang-cong/cong-nhan/{self.binh_id}/2026-10-29").json()
            return *ngay_cong_cua(r), r["so_phut_lam"]
        self.dang_nhap(TT)
        self.assertEqual(self.client.post(f"/api/phep/{ids[0]}/huy", json={"ly_do": "Đi làm"}).status_code, 403)
        self.dang_nhap(BCH)
        self.assertEqual(self.client.post(f"/api/phep/{ids[0]}/huy", json={"ly_do": "  "}).status_code, 400)
        self.assertEqual(cong(), (tc.TT_DU_CONG, 1, 1.0, 540))
        r = self.client.post(f"/api/phep/{ids[0]}/huy", json={"ly_do": "Đã đi làm"})
        self.assertEqual((r.status_code, r.json()["trang_thai"]), (200, "huy"))
        self.assertEqual(cong(), (tc.TT_DU_CONG, 1, 1.0, 540))  # cong khong doi
        self.assertEqual([x["ma"] for x in self.viec(BCH, NGHI_VAN_LAM)], ["CN003"])
        self.dang_nhap(NS)
        seg = self.client.get(f"/api/bang-cong/cong-nhan/{self.cuong_id}/2026-10-29").json()["phien"][0]["id"]
        self.assertEqual(self.client.post(f"/api/phien/{seg}/huy", json={"ly_do": "Quét hộ"}).status_code, 200)
        self.assertEqual(self.viec(NS, NGHI_VAN_LAM), [])       # huy het phien: dung la nghi phep

    def test_10_dung_to_dung_cua_so_va_chi_phep_da_duyet(self):
        self.dang_nhap(NS)
        for w, i in ((self.binh_id, 1), (self.cuong_id, 2)):
            self.them(w, "nghi_ca_ngay")
            self.lam_ca_ngay(i)
        self.dang_nhap(TT)
        self.assertEqual(self.them(self.binh_id, "nghi_ca_ngay", date(2026, 10, 28)).json()["trang_thai"], "cho_duyet")
        for t in (vn(28, 7, 0), vn(28, 17, 0)):
            self.add_check(t, face_index=1)
        with self.app.state.db.session() as s:
            def xem(att, now, to=None):
                return sorted((x["ma"], x["ngay"]) for x in bao_cao._viec_nghi_van_di_lam(s, att, now, to))
            hai = [("CN002", "2026-10-29"), ("CN003", "2026-10-29")]
            self.assertEqual(xem(ATT_VANG, vn(29, 18, 0)), hai)
            self.assertEqual((xem(ATT_VANG, vn(29, 18, 0), self.t1), xem(ATT_VANG, vn(29, 18, 0), self.t2)), (hai[:1], hai[1:]))
            self.assertEqual((xem(ATT, vn(30, 8, 0)), xem(ATT_VANG, vn(29, 8, 0, month=11)), xem(ATT_VANG, vn(30, 8, 0, month=11))),
                             ([], hai, []))  # 31 ngay truoc 29/11 la 29/10

    def test_nhac_tu_cong_dung_quyen_dung_to(self):
        for i in (1, 2):
            self.add_check(vn(29, 17, 0), face_index=i)
        for vt, ma in ((QT, ["CN002", "CN003"]), (NS, ["CN002", "CN003"]), (TT, ["CN002"]), (BCH, []), (GS, [])):
            self.assertEqual([x["ma"] for x in self.viec(vt, CO_MAT)], ma, vt)
        than = {"worker_id": self.binh_id, "ngay": "2026-10-29", "ly_do": "Ghé lấy đồ"}
        for vt, ma in ((TT, 403), (BCH, 403), (NS, 200)):
            self.dang_nhap(vt)
            self.assertEqual(self.client.post("/api/viec-can-xu-ly/bo-qua-chua-cham-cong", json=than).status_code, ma, vt)
        self.assertEqual([x["ma"] for x in self.viec(NS, CO_MAT)], ["CN003"])

    def test_cau_hinh_web(self):
        self.dang_nhap(TT)
        d = self.client.get("/api/cau-hinh-web").json()
        self.assertEqual((d["nguong_ngay_cong"], d["khong_vao_cuoi_ca_phut"]), (0.5, 30))


# ============================== 11. Cong khong luu anh lien tuc ngoai gio ==============================
class CongKhongLuuAnhTest(B1Case):
    def cong(self) -> GateService:
        """Dich vu cong dung CSDL cua test, khong mo camera (app_config("sqlite://"): khong dung toi CSDL MariaDB)."""
        gate = GateService(app_config("sqlite://", tmp=self.tmp.name), self.db, self.nd, Broadcaster(), self.dir / "anh_luot")
        p = mock.patch.object(gate.events, "publish_threadsafe")
        p.start()
        self.addCleanup(p.stop)
        return gate

    def test_11_on_result_cho_nguoi_roi_di(self):
        gate = self.cong()
        for hanh_dong, ly_do, kq in ((GHI_VAO, None, True), (GHI_RA, None, True), (BO_QUA_TRUNG, None, True),
                                     (KHONG_GHI, NGOAI_GIO_VAO, True), (KHONG_GHI, SAP_HET_CA, True),
                                     (KHONG_GHI, None, False), (KHONG_GHI, "chua_xac_thuc", False), (KHONG_GHI, "gia_mao", False),
                                     (KHONG_GHI, "khong_du_dieu_kien", False), (KHONG_GHI, "chua_du_dieu_kien", False)):
            with mock.patch("app.gate_service.xu_ly_luot", return_value={"hanh_dong": hanh_dong, "ly_do_ghi": ly_do}):
                r = gate._on_result({"ket_qua": DAT, "khuon_mat": {"vectors": []}, "bat_dau_luc": vn(29, 17, 0)})
            self.assertIs(r, kq, (hanh_dong, ly_do))

    def test_11_lap_trong_10_phut_khong_luu_anh(self):
        def quet(*gio, **kw) -> bool:
            ev = self.quet(vn(29, *gio), **kw)
            c = self.check(ev)
            self.assertEqual((c.action, c.image_path is not None), (KHONG_GHI, ev["anh"] is not None))
            if c.image_path:
                self.assertTrue((self.dir / "anh_luot" / c.image_path).is_file())
            return ev["anh"] is not None
        self.assertEqual([quet(16, 55), quet(16, 57), quet(17, 0), quet(17, 0, 5)], [True, False, False, True])  # ly do doi luc 17:00:01
        self.assertEqual([quet(17, 1, face_index=1), quet(17, 2, face_index=1)], [True, False])                  # tinh rieng tung nguoi
        self.assertEqual([quet(17, 10, 4), quet(17, 10, 5), quet(17, 15)], [False, True, False])                 # dung 10 phut: co anh lai
        self.assertEqual(self.s.scalar(select(func.count(PpeCheck.id))), 9)                                      # dong ppe_checks van du
        self.assertEqual(len(list((self.dir / "anh_luot").rglob("*.jpg"))), 4)
        # som qua gio vao cung vay; nguoi chua nhan ra va luot co ghi cong thi luon co anh
        self.assertEqual([quet(5, 30, face_index=2), quet(5, 31, face_index=2)], [True, True])
        for t in (vn(28, 7, 0), vn(28, 7, 1), vn(28, 7, 2)):
            self.assertIsNotNone(self.quet(t)["anh"])

    def test_11_qua_dich_vu_cong_that(self):
        """Ket qua luot -> GateService -> CSDL: nguoi den muon dung nguyen tai cong chi co 1 luot va 1 anh."""
        gate = self.cong()

        def ket_qua(mat: int | None, t) -> dict:
            return {"ket_qua": "KHONG_KIEM_TRA", "bat_dau_luc": t, "anh_jpeg": b"\xff\xd8gia\xff\xd9",
                    "khuon_mat": {"vectors": [] if mat is None else [near(mat, seed=10 + k) for k in range(3)]}}
        self.assertIs(gate._on_result(ket_qua(0, vn(29, 17, 30))), True)
        self.assertEqual(gate.last_event["ly_do_ghi"], NGOAI_GIO_VAO)
        self.assertIs(gate._on_result(ket_qua(50, vn(29, 17, 31))), False)   # nguoi la
        self.assertIs(gate._on_result(ket_qua(None, vn(29, 17, 32))), False)  # khong thay mat
        self.assertIs(gate._on_result(ket_qua(0, vn(29, 17, 33))), True)
        self.assertEqual([c.image_path is not None for c in self.s.scalars(select(PpeCheck).order_by(PpeCheck.id))], [True, True, True, False])


# ============================== 12. Bang cong thang, Excel, so truy van ==============================
class BangThangTest(B1Case):
    def test_12_bang_thang_va_excel_co_ct(self):
        self.di(D12, time(7, 0), time(17, 0))
        self.quet(vn(13, 7, 0), vn(13, 17, 0))
        self.di(D14, time(7, 0), time(17, 0))
        data = bao_cao.bang_cong_thang(self.s, 2026, 10, ATT_VANG, BAY_GIO)
        r = next(x for x in data["ds"] if x["ma"] == "CN001")
        self.assertEqual(sorted(r["ngay"]), [12, 13, 14])
        self.assertEqual([ngay_cong_cua(r["ngay"][d]) for d in (12, 13, 14)],
                         [(tc.TT_CONG_TAC, 1, 1.0), (tc.TT_DU_CONG, 1, 1.0), (tc.TT_CONG_TAC, 0, 0.0)])  # 14/10: chua het ca
        self.assertEqual((r["so_ngay_cong"], r["tong_phut"], r["tong_phut_cong_tac"], r["tong_cong_quy_doi"]), (2, 540, 540, 2.0))
        self.assertEqual((r["trang_thai_ngay"][12], r["ngay"][12]["phien"], r["ngay"][12]["attendance_id"]), (tc.TT_CONG_TAC, [], None))
        self.assertEqual(next(x for x in data["ds"] if x["ma"] == "CN002")["ngay"], {})  # ngay vang van khong co o
        wb = load_workbook(io.BytesIO(bao_cao.excel_bang_cong_thang(data)))
        dong = {row[0]: row for row in wb["Bang cong"].iter_rows(min_row=3, values_only=True)}
        self.assertEqual(dong["CN001"][3 + 11:3 + 14], ("CT", "9:00", "CT"))
        self.assertFalse(any(dong["CN002"][3:3 + 31]))
        ct = [dict(zip([c.value for c in wb["Chi tiet"][1]], row)) for row in wb["Chi tiet"].iter_rows(min_row=2, values_only=True)]
        self.assertEqual([(x["Ngày"], x["Mã"], x["Trạng thái"], x["Số phiên"], x["Công tác (phút)"], x["Công quy đổi"]) for x in ct],
                         [("12/10/2026", "CN001", "Công tác", 0, 540, 1), ("13/10/2026", "CN001", "Đủ công", 1, 0, 1),
                          ("14/10/2026", "CN001", "Công tác", 0, 0, 0)])

    def test_12_bang_cong_gan_day_co_ngay_cong_tac(self):
        """Tab "Bang cong 30 ngay" o trang cong nhan: ngay co dong cong va ngay cong tac, moi nhat truoc. Ngay vang, ngay chi co phep
        nghi, cong tac duoi nua ca va cong tac cua nguoi khac thi khong."""
        self.di(D12, time(7, 0), time(17, 0))
        self.quet(vn(13, 7, 0), vn(13, 17, 0))
        self.di(D14, time(7, 0), time(17, 0))  # hom nay, chua het ca
        self.phep_tho(self.an, date(2026, 10, 9), "nghi_ca_ngay", tinh_cong=False)
        self.di(date(2026, 10, 8), time(8, 0), time(10, 0))
        self.di(date(2026, 10, 7), time(7, 0), time(17, 0), self.binh)

        def xem(so_ngay: int) -> list[dict]:
            self.s.expire_all()
            return bao_cao.bang_cong_gan_day(self.s, self.an, ATT_VANG, BAY_GIO, so_ngay)
        ds = xem(30)
        self.assertEqual([(r["ngay"], *ngay_cong_cua(r)) for r in ds], [
            ("2026-10-14", tc.TT_CONG_TAC, 0, 0.0), ("2026-10-13", tc.TT_DU_CONG, 1, 1.0), ("2026-10-12", tc.TT_CONG_TAC, 1, 1.0)])
        self.assertEqual((ds[2]["phien"], ds[2]["attendance_id"], ds[2]["phut_cong_tac"]), ([], None, 540))
        self.assertEqual(len(ds[1]["phien"]), 1)
        self.assertEqual([r["ngay"] for r in xem(2)], ["2026-10-14", "2026-10-13"])

    def test_12_so_truy_van_khong_tang_theo_cong_nhan(self):
        def them(w):
            """12/10 cong tac, 13/10 quet luc 17:00, 14/10 co phep nghi nhung van di lam."""
            self.phep_tho(w, D12, "ra_ngoai_cong_viec", time(7), time(17))
            self.phep_tho(w, D14, "nghi_ca_ngay", tinh_cong=False)
            a = Attendance(worker_id=w.id, work_date=D14, shift_id=self.shift.id, check_in=vn(14, 7, 0), check_out=vn(14, 11, 30))
            a.segments.append(AttendanceSegment(worker_id=w.id, vao_at=vn(14, 7, 0), ra_at=vn(14, 11, 30), nguon_vao=tc.TU_DONG,
                                                nguon_ra=tc.TU_DONG, trang_thai=tc.DONG))
            self.s.add_all([a, PpeCheck(worker_id=w.id, checked_at=vn(13, 17, 0), face_status="DA_NHAN_RA", result=DAT, action=KHONG_GHI,
                                        action_reason=SAP_HET_CA)])
            self.s.commit()

        def dem() -> tuple[int, int, dict, int]:
            n_viec, viec = self.dem_truy_van(lambda s: bao_cao.viec_can_xu_ly(s, ATT_VANG, vn(14, 20, 0)))
            n_thang, th = self.dem_truy_van(lambda s: bao_cao.bang_cong_thang(s, 2026, 10, ATT_VANG, vn(14, 20, 0)))
            so = {k: sum(x["loai"] == k for x in viec) for k in (CO_MAT, NGHI_VAN_LAM)}
            return n_viec, n_thang, so, sum(x["ngay"].get(12, {}).get("trang_thai_ngay") == tc.TT_CONG_TAC for x in th["ds"])
        for w in (self.an, self.binh):
            them(w)
        it = dem()
        self.assertEqual(it[2:], ({CO_MAT: 2, NGHI_VAN_LAM: 2}, 2))
        for i in range(18):
            them(add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}"))
        nhieu = dem()
        self.assertEqual(nhieu[2:], ({CO_MAT: 20, NGHI_VAN_LAM: 20}, 20))
        self.assertEqual(nhieu[:2], it[:2])


# ============================== 13. Tat hai quy tac moi ==============================
class TatQuyTacTest(B1Case):
    def ngay_cu(self, worker=None, now=vn(29, 23, 0)) -> dict:
        self.s.expire_all()
        return bao_cao.chi_tiet_ngay(self.s, worker or self.an, D29, CU, now)

    def test_13_ve_dung_ket_qua_cu(self):
        """Nhu truoc DA7: vao luc nao trong ca cung ghi, lam bao nhieu cung la 1 ngay cong, khong nhac tu cong."""
        self.quet(vn(29, 7, 0), vn(29, 11, 30), att=CU)
        ev = self.quet(vn(29, 17, 0), att=CU)
        self.assertEqual((ev["hanh_dong"], ev["thong_bao"]), (GHI_VAO, "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 17:00"))
        self.assertEqual(self.ngay_cu(now=vn(29, 18, 0))["trang_thai_ngay"], tc.TT_DANG_LAM)
        danh_dau_thieu_gio_ra(self.s, CU, now=vn(29, 21, 30))
        self.assertEqual((self.ngay_cu()["trang_thai_ngay"], self.ngay_cu()["ngay_cong"]), (tc.TT_THIEU_GIO_RA, 0))
        ev = self.quet(vn(29, 16, 45), face_index=1, att=CU)
        self.assertEqual((ev["hanh_dong"], ev["thong_bao"]), (GHI_VAO, "Xin chào Trần Thị Bình. Đã ghi giờ vào 16:45"))
        self.quet(vn(29, 17, 0), face_index=1, att=CU)
        r = self.ngay_cu(self.binh)
        self.assertEqual((*ngay_cong_cua(r), r["so_phut_lam"]), (tc.TT_DI_MUON, 1, 0.03, 15))
        self.assertEqual(self.muc(att=CU), [])

    def test_13_khong_co_nguon_nhac_tu_cong(self):
        self.assertEqual(self.quet(vn(13, 17, 30), att=CU)["ly_do_ghi"], NGOAI_GIO_VAO)
        self.assertEqual(self.dem_truy_van(lambda s: quet_cong_chua_cham_cong(s, CU, BAY_GIO)), (0, {}))
        self.assertEqual(self.muc(now=BAY_GIO, att=CU), [])
        self.assertEqual(self.muc_vang(att=CU)[D13]["mo_ta"], "Vắng cả ngày, chưa có phép")
        self.assertEqual(len(self.muc(now=BAY_GIO)), 1)  # bat len thi co

    def test_13_thieu_khoa_trong_cau_hinh_thi_nhu_cu(self):
        data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
        self.assertEqual((data["attendance"]["khong_vao_cuoi_ca_phut"], data["attendance"]["nguong_ngay_cong"]), (30, 0.5))
        for k in ("khong_vao_cuoi_ca_phut", "nguong_ngay_cong"):
            del data["attendance"][k]
        s = self.doc(data)["attendance"]
        self.assertEqual((s["khong_vao_cuoi_ca_phut"], s["nguong_ngay_cong"]), (0, 0))

    def test_13_gia_tri_sai_bi_tu_choi(self):
        for khoa, cac_gia_tri in (("khong_vao_cuoi_ca_phut", (-1, 241, 1.5, True, "30", None)), ("nguong_ngay_cong", (-0.1, 1.1, True, "0.5", None))):
            for v in cac_gia_tri:
                data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
                data["attendance"][khoa] = v
                with self.subTest(khoa=khoa, gia_tri=v), self.assertRaisesRegex(ValueError, rf"Cấu hình sai .*attendance\.{khoa}"):
                    self.doc(data)

    def doc(self, data: dict) -> dict:
        path = self.dir / "settings.yaml"
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        return load_settings(path)


del V2Case, VangCase, PhanQuyenCase  # unittest khong chay lai lop nen nhap tu tep khac (B1Case: test_da7_buoc2.py dung tiep)

if __name__ == "__main__":
    unittest.main()
