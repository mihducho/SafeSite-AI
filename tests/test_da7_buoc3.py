"""Test nghiem thu DA7 buoc 3 - API cho ca, phan ca, ngay le, ngung viec, phep nhieu ngay, cham bu nhieu nguoi (DE_TAI_DO_AN.md muc 6.5,
docs/LOGIC_CHAM_CONG.md muc 3.6, 5, 11, 12, 14). So trong ten test = so tinh huong cua buoc 3 (1-21) trong
prompt_dai_tu/PROMPT_DA7_CA_TANG_CA.md.
Ca chung 07:00-17:00 (nghi 11:30, 60 phut), ca dem 22:00-06:00 (nghi 02:00), ca sang 06:00-14:00; thang 11/2026: 1, 8, 15, 22 la Chu nhat, 10 thu Ba.
CSDL: SQLite trong bo nho hoac TEST_DATABASE_URL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_da7_buoc3.py -v   (tu thu muc goc)"""
import io
import json
import random
import re
import sys
import unittest
from datetime import date, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from openpyxl import load_workbook  # noqa: E402
from sqlalchemy import event, func, select  # noqa: E402

import test_phan_quyen  # noqa: E402
from app_helpers import add_worker, co_dinh_gio  # noqa: E402
from test_da7_buoc2 import D8, D9, D10, D11, D12, VAO_LAM, B2Case, v  # noqa: E402
from test_phan_quyen import BCH, KHONG_THUOC_TO, NS, QT, TT, PhanQuyenCase  # noqa: E402
from test_vang_chua_phep import ATT, ATT_VANG  # noqa: E402

from app.models import (Attendance, AttendanceSegment, LichSuTo, NgayLe, NgayNgungViec, NhatKyChamCong, NhatKyHeThong, PhanCa, Phep,  # noqa: E402
                        PpeCheck, Shift, Team, Worker)
from app.routers import ca as router_ca  # noqa: E402
from app.services import bao_cao, phep, quan_ly_ca as ql  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402
from app.services.cham_cong import (GHI_VAO, KHONG_GHI, NGOAI_GIO_VAO, SAP_HET_CA, ChamCongError, danh_dau_thieu_gio_ra,  # noqa: E402
                                    them_phien)
from app.services.luot import anh_trung_luot, da_co_anh_gan_day  # noqa: E402

D7, D13, D14 = date(2026, 11, 7), date(2026, 11, 13), date(2026, 11, 14)  # 7, 14: thu Bay
AN, BINH, CUONG = "CN001 Nguyễn Văn An", "CN002 Trần Văn Bình", "CN003 Lê Văn Cường"
CA_DEM = {"name": "Ca đêm", "start_time": "22:00", "end_time": "06:00", "qua_dem": True}
CA_CHUNG = {"name": "Ca hành chính", "start_time": "07:00", "end_time": "17:00", "qua_dem": False}
CAC_BANG = (Shift, Team, Worker, LichSuTo, PhanCa, NgayLe, NgayNgungViec, Phep, Attendance, AttendanceSegment, NhatKyChamCong, NhatKyHeThong)


def iso(ngay: int) -> str:
    return date(2026, 11, ngay).isoformat()


class ApiCase(PhanQuyenCase):
    """Ung dung that, dong ho dung o thu Ba 10/11/2026 09:00. CN001 An (khong to), CN002 Binh (to cop pha, co to truong), CN003 Cuong (to cot
    thep). self.hc (ca chung), self.dem, self.sang: id ca. Dang nhap san quan tri."""

    def setUp(self):
        super().setUp()
        co_dinh_gio(self, D10, time(9))
        self.hom_nay = D10
        with self.csdl() as s:
            self.hc = s.scalar(select(Shift.id))
            moi = [Shift(name=ten, start_time=vao, end_time=het, break_start=nghi, break_minutes=60, grace_minutes=5, early_checkin_minutes=60,
                         phut_chong_trung=10)
                  for ten, vao, het, nghi in (("Ca đêm", time(22), time(6), time(2)), ("Ca sáng", time(6), time(14), time(10)))]
            for ca in moi:
                s.add(ca)
                s.commit()
            self.dem, self.sang = (ca.id for ca in moi)
        self.dang_nhap(QT)

    def csdl(self):
        return self.app.state.db.session()

    def goi(self, method: str, path: str, body: dict | None = None, ma: int = 200, **params) -> dict:
        r = self.client.request(method, f"/api{path}", json=body, params=params)
        self.assertEqual(r.status_code, ma, f"{method} {path}: {r.text}")
        return r.json()

    def chup(self) -> dict:
        """Moi dong cua cac bang ma lenh cua buoc nay ghi vao."""
        with self.csdl() as s:
            return {b.__tablename__: [tuple(x) for x in s.execute(select(*b.__table__.c).order_by(b.id))] for b in CAC_BANG}

    def tu_choi(self, cau: str, method: str, path: str, body: dict | None = None, ma: int = 400) -> None:
        """Lenh bi tu choi voi dung cau do va khong doi gi trong CSDL."""
        truoc = self.chup()
        with self.subTest(cau=cau, body=body):
            self.assertEqual(self.goi(method, path, body, ma)["detail"], cau)
            self.assertEqual(self.chup(), truoc)

    def dem_truy_van(self, ham) -> tuple[int, object]:
        so, engine = [], self.app.state.db.engine

        def ghi(conn, cursor, statement, *a):
            so.append(statement)
        event.listen(engine, "before_cursor_execute", ghi)
        try:
            kq = ham()
        finally:
            event.remove(engine, "before_cursor_execute", ghi)
        return len(so), kq

    def ngay_cong(self, worker_id: int, ngay: int) -> dict:
        return self.goi("GET", f"/bang-cong/cong-nhan/{worker_id}/{iso(ngay)}")

    def ca_hom_nay(self, worker_id: int) -> tuple | None:
        ca = self.goi("GET", f"/cong-nhan/{worker_id}")["ca_hom_nay"]
        return None if ca is None else (ca["name"], ca["nguon"])


# ============================== 1. Quyen ==============================
class QuyenTest(ApiCase):
    def test_1_moi_api_moi_deu_co_trong_danh_sach_cua_q2(self):
        """Q2 (test_phan_quyen.py) goi moi API trong danh sach do bang ca 6 vai tro."""
        def gon(method: str, path: str) -> tuple:
            return method, re.sub(r"\{\w+\}|(?<=/)\d+", "{id}", path)
        co = {gon(m, p) for m, p, _, _ in test_phan_quyen.MaTranTest.api_dai_dien(self)}
        moi = {gon(m, r.path) for r in router_ca.router.routes for m in r.methods}
        moi |= {("POST", "/api/phep/nhieu-ngay"), ("POST", "/api/phep/nhieu"), ("POST", "/api/phien/nhieu-nguoi")}
        self.assertEqual((moi - co, len(moi)), (set(), 19))

    def test_1_to_truong_chi_thay_to_minh(self):
        for to in (self.t1, self.t2):
            self.goi("POST", f"/to-doi/{to}/ca-mac-dinh", {"shift_id": self.dem})
        for team_id, ly_do in ((None, "Mưa bão"), (self.t1, "Chờ vật tư")):
            self.goi("POST", "/ngay-ngung-viec", {"ngay": iso(12 if team_id else 11), "team_id": team_id, "ly_do": ly_do}, 201)
        self.goi("POST", "/ngay-ngung-viec", {"ngay": iso(12), "team_id": self.t2, "ly_do": "Sửa giàn giáo"}, 201)

        def thay() -> tuple:
            return ({c["name"]: c["cac_to"] for c in self.goi("GET", "/ca")["ds"]}["Ca đêm"],
                    [r["ma"] for r in self.goi("GET", "/phan-ca", to_doi=self.t2)["ds"]],
                    [x["ly_do"] for x in self.goi("GET", "/ngay-ngung-viec")["ds"]])
        self.assertEqual(thay(), (["Tổ cốp pha", "Tổ cốt thép"], ["CN003"], ["Mưa bão", "Chờ vật tư", "Sửa giàn giáo"]))
        self.dang_nhap(TT)
        self.assertEqual(thay(), (["Tổ cốp pha"], ["CN002"], ["Mưa bão", "Chờ vật tư"]))
        self.assertEqual([r["ma"] for r in self.goi("GET", "/phan-ca")["ds"]], ["CN002"])


# ============================== 2-4. Ca lam ==============================
class CaLamTest(ApiCase):
    MOI = {"name": "Ca tối", "start_time": "20:00", "end_time": "04:00", "break_start": "00:00", "break_minutes": 30}

    def test_2_them_va_sua_ca_qua_dem(self):
        ca = self.goi("POST", "/ca", self.MOI, 201)
        self.assertEqual(ca, {"id": ca["id"], "name": "Ca tối", "start_time": "20:00", "end_time": "04:00", "break_start": "00:00",
                              "break_minutes": 30, "grace_minutes": 5, "early_checkin_minutes": 60, "phut_chong_trung": 10,
                              "ngay_nghi_tuan": ["chu_nhat"], "qua_dem": True, "phut_chuan": 450, "dang_dung": True, "la_ca_he_thong": False,
                              "se_la_ca_chung": False, "cac_to": []})
        sua = self.goi("PATCH", f"/ca/{ca['id']}", {"end_time": "05:00", "ngay_nghi_tuan": []})
        self.assertEqual(sua, {**ca, "end_time": "05:00", "phut_chuan": 510, "ngay_nghi_tuan": [], "so_dong_tinh_lai": 0})
        for cau, sua_doi in (("Đã có ca tên ca ĐÊM", {"name": "ca ĐÊM"}), ("Giờ nghỉ phải nằm trong giờ ca", {"break_start": "12:00"}),
                             ("Giờ vào ca và giờ hết ca không được trùng nhau", {"start_time": "05:00", "end_time": "05:00"}),
                             ("Số phút ân hạn phải từ 0 đến 120", {"grace_minutes": 121})):
            self.tu_choi(cau, "POST", "/ca", {**self.MOI, "name": "Ca khác", **sua_doi})
            self.tu_choi(cau, "PATCH", f"/ca/{ca['id']}", sua_doi)
        self.tu_choi("Cần nhập tên ca, giờ vào ca và giờ hết ca", "POST", "/ca", {"name": "Ca thiếu giờ"})

    def test_2_sua_ca_tinh_lai_hom_nay(self):
        self.goi("POST", "/phien", {"worker_id": self.an_id, "ngay": iso(10), "gio_vao": "07:20", "ly_do": "Quên quét"}, 201)
        self.assertEqual(self.ngay_cong(self.an_id, 10)["di_muon_phut"], 20)
        self.assertEqual(self.goi("PATCH", f"/ca/{self.hc}", {"start_time": "07:30"})["so_dong_tinh_lai"], 1)
        self.assertEqual(self.ngay_cong(self.an_id, 10)["di_muon_phut"], 0)

    def test_2_api_cu_van_khong_nhan_ca_qua_dem(self):
        cau = "Giờ kết thúc ca phải sau giờ bắt đầu (trang này chưa đặt được ca qua đêm)"
        self.tu_choi(cau, "PATCH", "/ca-lam", {"start_time": "22:00", "end_time": "06:00", "break_start": "02:00"})
        self.assertEqual(self.goi("PATCH", "/ca-lam", {"grace_minutes": 7})["grace_minutes"], 7)
        chi_ca_moi = {"qua_dem", "phut_chuan", "dang_dung", "la_ca_he_thong", "se_la_ca_chung", "cac_to"}
        self.assertEqual(self.goi("GET", "/ca-lam"), {k: x for k, x in self.goi("GET", "/ca")["ds"][0].items() if k not in chi_ca_moi})

    def cac_ca(self) -> list[tuple]:
        return [(c["name"], c["dang_dung"], c["la_ca_he_thong"]) for c in self.goi("GET", "/ca")["ds"]]

    def test_3_ngung_ca_chung_phai_xac_nhan_dung_ca_thay_vao(self):
        self.assertEqual(self.goi("GET", "/ca")["ca_thay_khi_ngung"], {"id": self.dem, **CA_DEM})
        cau = "Ca hành chính đang là ca chung. Ca thay vào: Ca đêm, 22:00–06:00 (hôm sau). Xác nhận đúng ca này thì mới ngưng được"
        for body in (None, {}, {"ca_thay_id": None}, {"ca_thay_id": self.sang}, {"ca_thay_id": self.hc}):
            self.tu_choi(cau, "POST", f"/ca/{self.hc}/ngung", body)
        r = self.goi("POST", f"/ca/{self.hc}/ngung", {"ca_thay_id": self.dem})
        self.assertEqual((r["id"], r["dang_dung"], r["la_ca_he_thong"]), (self.hc, False, False))
        self.assertEqual(self.cac_ca(), [("Ca đêm", True, True), ("Ca sáng", True, False), ("Ca hành chính", False, False)])
        self.assertEqual(self.goi("GET", "/ca")["ca_thay_khi_ngung"]["name"], "Ca sáng")
        self.assertEqual(self.ca_hom_nay(self.an_id), ("Ca đêm", "ca_chung"))
        self.goi("POST", f"/ca/{self.sang}/ngung")  # khong phai ca chung: khong can ca_thay_id
        self.assertIsNone(self.goi("GET", "/ca")["ca_thay_khi_ngung"])
        self.tu_choi("Không ngưng được Ca đêm: đây là ca cuối cùng đang dùng", "POST", f"/ca/{self.dem}/ngung", {"ca_thay_id": self.sang})
        # dung lai ca hanh chinh thi no lai la ca chung (id nho nhat): web dua vao co nay de hoi lai truoc khi dung lai
        self.assertEqual({c["name"]: c["se_la_ca_chung"] for c in self.goi("GET", "/ca")["ds"]},
                         {"Ca đêm": False, "Ca hành chính": True, "Ca sáng": False})
        self.assertTrue(self.goi("POST", f"/ca/{self.hc}/dung-lai")["la_ca_he_thong"])
        self.assertEqual(self.ca_hom_nay(self.an_id), ("Ca hành chính", "ca_chung"))

    def test_4_ngung_ca_dang_co_nguoi_dung_va_dung_lai(self):
        self.goi("POST", f"/to-doi/{self.t2}/ca-mac-dinh", {"shift_id": self.sang})
        self.goi("POST", "/phan-ca", {"worker_ids": [self.an_id], "tu": iso(11), "den": iso(12), "shift_id": self.dem})
        self.tu_choi("Không ngưng được Ca sáng: đang là ca mặc định của Tổ cốt thép", "POST", f"/ca/{self.sang}/ngung")
        self.tu_choi(f"Không ngưng được Ca đêm: đã phân cho hôm nay hoặc những ngày tới ({AN} ngày 11/11/2026, 12/11/2026). "
                     "Đổi hoặc xoá phân ca trước", "POST", f"/ca/{self.dem}/ngung")
        self.goi("POST", f"/to-doi/{self.t2}/ca-mac-dinh", {"shift_id": None})
        self.goi("POST", f"/ca/{self.sang}/ngung")
        self.tu_choi("Ca sáng đã ngưng dùng", "POST", f"/ca/{self.sang}/ngung")
        self.tu_choi("Ca sáng đã ngưng dùng, không đặt làm ca mặc định của tổ được", "POST", f"/to-doi/{self.t2}/ca-mac-dinh",
                     {"shift_id": self.sang})
        self.assertTrue(self.goi("POST", f"/ca/{self.sang}/dung-lai")["dang_dung"])
        self.tu_choi("Ca sáng vẫn đang dùng", "POST", f"/ca/{self.sang}/dung-lai")
        for path in ("ngung", "dung-lai"):
            self.tu_choi("Không có ca làm id=999", "POST", f"/ca/999/{path}", ma=404)


# ============================== 5-6. Ca cua to, chuyen to tu ngay ==============================
class ToDoiTest(ApiCase):
    def test_5_ca_hom_nay_lay_tu_dau(self):
        to = f"/to-doi/{self.t1}/ca-mac-dinh"
        self.assertEqual(self.goi("GET", f"/cong-nhan/{self.binh_id}")["ca_hom_nay"], {"id": self.hc, **CA_CHUNG, "nguon": "ca_chung"})
        r = self.goi("POST", to, {"shift_id": self.dem})
        self.assertEqual([r[k] for k in ("ca_mac_dinh_id", "ten_ca_mac_dinh", "gio_ca_mac_dinh")], [self.dem, "Ca đêm", "22:00–06:00 (hôm sau)"])
        self.assertEqual({t["name"]: t["ten_ca_mac_dinh"] for t in self.goi("GET", "/to-doi")["ds"]}, {"Tổ cốp pha": "Ca đêm", "Tổ cốt thép": None})
        self.assertEqual(self.goi("GET", f"/cong-nhan/{self.binh_id}")["ca_hom_nay"], {"id": self.dem, **CA_DEM, "nguon": "to"})
        self.goi("POST", "/phan-ca", {"worker_ids": [self.binh_id], "tu": iso(10), "den": iso(10), "shift_id": self.sang})
        self.assertEqual(self.ca_hom_nay(self.binh_id), ("Ca sáng", "phan_ca"))
        self.goi("POST", "/phan-ca/xoa", {"worker_ids": [self.binh_id], "tu": iso(10), "den": iso(10)})
        self.assertIsNone(self.goi("POST", to, {"shift_id": None})["gio_ca_mac_dinh"])
        self.assertEqual(self.ca_hom_nay(self.binh_id), ("Ca hành chính", "ca_chung"))
        # da co gio cong roi ca cua to moi doi: hom nay van la ca da ghi cong
        self.goi("POST", "/phien", {"worker_id": self.binh_id, "ngay": iso(10), "gio_vao": "07:00", "ly_do": "Quên quét"}, 201)
        self.goi("POST", to, {"shift_id": self.dem})
        self.assertEqual(self.ca_hom_nay(self.binh_id), ("Ca hành chính", "gio_cong"))
        self.assertEqual(self.client.post(f"/api{to}", json={}).status_code, 422)  # phai gui ro null thi moi bo ca cua to

    def test_5_chua_vao_lam_thi_khong_co_ca_hom_nay(self):
        with self.csdl() as s:
            moi = add_worker(s, "CN004", "Phan Văn Lâm", ngay_vao_lam=D11).id
        self.assertIsNone(self.ca_hom_nay(moi))

    def test_6_chuyen_to_tu_ngay(self):
        self.dang_nhap(NS)
        duong = f"/cong-nhan/{self.binh_id}"
        for ngay in ("2025-12-31", iso(11)):
            self.tu_choi("Ngày chuyển tổ phải từ 01/01/2026 (ngày đầu ở tổ hiện tại) đến 10/11/2026", "PATCH", duong,
                         {"team_id": self.t2, "chuyen_to_tu_ngay": ngay})
        self.goi("PATCH", duong, {"full_name": "Trần Văn Bình", "team_id": self.t1, "chuyen_to_tu_ngay": iso(11)})  # to khong doi: bo qua ngay
        self.assertEqual(self.goi("PATCH", duong, {"team_id": self.t2, "chuyen_to_tu_ngay": iso(5)})["team_name"], "Tổ cốt thép")
        with self.csdl() as s:
            self.assertEqual([(x.team_id, x.tu_ngay, x.den_ngay) for x in s.scalars(select(LichSuTo))], [(self.t1, VAO_LAM, date(2026, 11, 4))])

        def ma(ngay: int, to: int) -> list[str]:
            return [r["ma"] for r in self.goi("GET", "/bang-cong", ngay=iso(ngay), to_doi=to)["ds"]]
        self.assertEqual([ma(4, self.t1), ma(4, self.t2), ma(5, self.t1), ma(5, self.t2)], [["CN002"], ["CN003"], [], ["CN002", "CN003"]])
        thang = {to: {r["ma"]: r["trang_thai_ngay"] for r in self.goi("GET", "/bang-cong/thang", thang="2026-11", to_doi=to)["ds"]}
                 for to in (self.t1, self.t2)}
        self.assertEqual([thang[to]["CN002"][str(d)] for to in (self.t1, self.t2) for d in (4, 5)],
                         [tc.TT_VANG, tc.TT_KHAC_TO, tc.TT_KHAC_TO, tc.TT_VANG])


# ============================== 7-9. Phan ca ==============================
class PhanCaApiTest(ApiCase):
    def lenh(self, *worker_ids: int, tu: int = 12, den: int = 13, **khac) -> dict:
        return {"worker_ids": worker_ids, "tu": iso(tu), "den": iso(den), **khac}

    def test_7_ngay_da_co_cong_theo_ca_khac(self):
        """CA13: khong ai trong lenh duoc phan."""
        self.goi("POST", "/phien", {"worker_id": self.an_id, "ngay": iso(9), "gio_vao": "07:00", "gio_ra": "17:00", "ly_do": "Quên quét"}, 201)
        cau = f"Chưa phân ca cho ai. Đã có giờ công theo ca khác: {AN} ngày 09/11/2026"
        for xem in (False, True):
            self.tu_choi(cau, "POST", "/phan-ca", self.lenh(self.an_id, self.binh_id, tu=9, den=12, shift_id=self.dem, chi_xem_truoc=xem))
        self.assertEqual(self.goi("POST", "/phan-ca", self.lenh(self.an_id, tu=10, den=12, shift_id=self.dem))["so_ngay_cong"], 3)

    def test_8_to_truong_chi_phan_to_minh_tu_hom_nay(self):
        """CA14."""
        self.dang_nhap(TT)
        ca = {"shift_id": self.dem}
        for path, them in (("/phan-ca", ca), ("/phan-ca", {**ca, "chi_xem_truoc": True}), ("/phan-ca/xoa", {})):
            self.tu_choi(KHONG_THUOC_TO, "POST", path, self.lenh(self.cuong_id, **them), 403)
            self.tu_choi(KHONG_THUOC_TO, "POST", path, self.lenh(self.binh_id, self.cuong_id, **them), 403)
            self.tu_choi("Tổ trưởng chỉ phân ca từ hôm nay trở đi. Ngày đã qua do nhân sự hoặc quản trị sửa", "POST", path,
                         self.lenh(self.binh_id, tu=9, **them), 403)
        self.assertEqual(self.goi("POST", "/phan-ca", self.lenh(self.binh_id, tu=10, **ca)), {"da_ghi": True, "so_ngay_cong": 4, "canh_bao": []})
        self.assertEqual(self.goi("POST", "/phan-ca/xoa", self.lenh(self.binh_id, tu=10)), {"so_ngay_cong": 4})
        self.dang_nhap(NS)
        self.assertEqual(self.goi("POST", "/phan-ca", self.lenh(self.binh_id, self.cuong_id, tu=9, **ca))["so_ngay_cong"], 10)

    def test_9_xem_truoc_khong_ghi_gi(self):
        lenh = self.lenh(self.an_id, self.binh_id, tu=12, den=16, shift_id=self.dem, bo_ngay_nghi_tuan=True)  # 15/11 la Chu nhat
        truoc = self.chup()
        xem = self.goi("POST", "/phan-ca", {**lenh, "chi_xem_truoc": True})
        self.assertEqual((xem["da_ghi"], xem["so_ngay_cong"], self.chup()), (False, 8, truoc))
        self.assertEqual(self.goi("POST", "/phan-ca", lenh)["so_ngay_cong"], 8)
        self.assertEqual({k: len(x) - len(truoc[k]) for k, x in self.chup().items() if x != truoc[k]}, {"phan_ca": 8, "nhat_ky_he_thong": 1})
        self.assertEqual(self.goi("POST", "/phan-ca", {**lenh, "chi_xem_truoc": True})["so_ngay_cong"], 0)  # da dung ca do roi
        xem = self.goi("POST", "/phan-ca", {**lenh, "shift_id": self.sang, "chi_xem_truoc": True})
        self.assertEqual((xem["so_ngay_cong"], [(x["loai"], x["so"], x["cau"]) for x in xem["canh_bao"]]),
                         (8, [("ghi_de", 8, "Ghi đè phân ca cũ: Ca đêm: 8 ngày công")]))

    def test_9_xem_truoc_tu_choi_y_nhu_ghi_that(self):
        for cau, lenh in (("Mỗi lần phân ca tối đa 62 ngày (đang chọn 63 ngày)", {"den": "2027-01-13"}),
                          ("Chưa chọn công nhân nào", {"worker_ids": []}),
                          ("Đến ngày phải từ ngày bắt đầu trở đi", {"den": iso(11)}), ("Không có công nhân id=999", {"worker_ids": [999]}),
                          ("Năm 26 không hợp lệ, cần từ 2000 đến 2100", {"tu": "0026-11-12", "den": "0026-11-12"})):
            for xem in (True, False):
                self.tu_choi(cau, "POST", "/phan-ca", {**self.lenh(self.an_id, tu=11, shift_id=self.dem, chi_xem_truoc=xem), "tu": iso(12), **lenh})
        self.tu_choi("Không có ca làm id=999", "POST", "/phan-ca", self.lenh(self.an_id, shift_id=999), 404)
        self.tu_choi("Không có phân ca nào trong khoảng ngày này", "POST", "/phan-ca/xoa", self.lenh(self.an_id))

    def test_12_luoi_mac_dinh_tuan_nay(self):
        def khoang(**p) -> tuple:
            r = self.goi("GET", "/phan-ca", **p)
            return r["tu"], r["den"], len(r["ds"][0]["ngay"])
        self.assertEqual(khoang(), (iso(9), iso(15), 7))
        self.assertEqual(khoang(tu=iso(16)), (iso(16), iso(22), 7))
        self.assertEqual(khoang(den=iso(8)), (iso(2), iso(8), 7))
        self.assertEqual(khoang(tu=iso(1), den="2027-01-01"), (iso(1), "2027-01-01", 62))
        for cau, p in (("Mỗi lần xem phân ca tối đa 62 ngày (đang chọn 63 ngày)", {"tu": iso(1), "den": "2027-01-02"}),
                       ("Đến ngày phải từ ngày bắt đầu trở đi", {"tu": iso(9), "den": iso(8)}),
                       ("Năm 26 không hợp lệ, cần từ 2000 đến 2100", {"tu": "0026-11-09"}),
                       ("Năm 26 không hợp lệ, cần từ 2000 đến 2100", {"den": "0026-11-09"})):
            with self.subTest(p=p):
                self.assertEqual(self.goi("GET", "/phan-ca", ma=400, **p)["detail"], cau)


# ============================== 10-12. Canh bao, luoi phan ca ==============================
class XemTruocTest(B2Case):
    """An, Binh theo ca chung; canh bao nghi giua hai ca xet ca SAU lenh."""
    AN, BINH = AN, "CN002 Trần Thị Bình"

    def canh_bao(self, ca: Shift, tu: date, den: date, *cac_nguoi: Worker, **khac) -> dict[str, tuple]:
        self.s.expire_all()
        r = ql.xem_truoc_phan_ca(self.s, [w.id for w in cac_nguoi or (self.an,)], tu, den, ca, ATT, **khac)
        return {x["loai"]: (x["so"], x["cau"]) for x in r["canh_bao"]}

    def nghi_ngan(self, *doan: str) -> dict[str, tuple]:
        return {"nghi_ngan": (len(doan), "Nghỉ giữa hai ca dưới 12 giờ: " + "; ".join(doan))}

    def test_10_dung_12_gio_thi_khong_canh_bao(self):
        som, du = self.them_ca("Ca 1", time(4, 59), time(12), time(8)), self.them_ca("Ca 2", time(5), time(12), time(8))
        self.assertEqual(self.canh_bao(som, D11, D11), self.nghi_ngan(
            f"{self.AN} ngày 11/11/2026 (Ca hành chính hôm trước hết 17:00, Ca 1 vào 04:59, nghỉ 11 giờ 59 phút)"))
        self.assertEqual(self.canh_bao(du, D11, D11), {})

    def test_10_ngay_lien_truoc_va_lien_sau_khoang(self):
        self.phan(self.dem, D9)
        self.assertEqual(self.canh_bao(self.sang, D10, D10), self.nghi_ngan(
            f"{self.AN} ngày 10/11/2026 (Ca đêm hôm trước hết 06:00, Ca sáng vào 06:00, không có giờ nghỉ)"))
        self.assertEqual(self.canh_bao(self.dem, D11, D12, self.an, self.binh), self.nghi_ngan(
            *(f"{w} ngày 13/11/2026 (Ca đêm hôm trước hết 06:00, Ca hành chính vào 07:00, nghỉ 1 giờ)" for w in (self.AN, self.BINH))))
        som = self.them_ca("Ca 1", time(5, 30), time(12), time(8))
        self.assertIn("(Ca đêm hôm trước hết 06:00, Ca 1 vào 05:30, hai ca chồng giờ)", self.canh_bao(som, D10, D10)["nghi_ngan"][1])

    def test_10_qua_ngay_nghi_thi_khong_canh_bao(self):
        self.assertEqual(self.canh_bao(self.dem, D7, D7), {})      # dem thu Bay, sang Chu nhat nghi
        self.assertEqual(self.canh_bao(self.dem, D8, D8), {})      # chinh ngay duoc phan la ngay nghi tuan cua ca do
        self.assertIn("nghi_ngan", self.canh_bao(self.dem, D10, D10))
        self.le(D11)
        self.assertEqual(self.canh_bao(self.dem, D10, D10), {})
        self.binh.ngay_nghi_viec = D12
        self.s.commit()
        self.assertEqual(self.canh_bao(self.dem, D12, D12, self.binh), {})  # ngay 13 da nghi viec

    def test_10_cung_mot_ca_thi_khong_canh_bao(self):
        dai = self.them_ca("Ca dài", time(7), time(22), time(12))  # het 22:00, sang sau 07:00 vao: nghi 9 gio
        self.phan(dai, D9, D12)
        self.assertEqual(self.canh_bao(dai, D10, D11), {})

    def test_10_ngay_da_di_lam_tinh_theo_ca_da_ghi_cong(self):
        self.phan(self.dem, D9)
        them_phien(self.s, self.an, D9, time(22), time(5), "Quên quét", self.admin, ATT, now=v(10, 9))
        self.s.query(PhanCa).delete()                              # lich nay la ca chung, nhung ngay 9 da lam ca dem
        self.s.commit()
        self.assertIn("(Ca đêm hôm trước hết 06:00, Ca sáng vào 06:00", self.canh_bao(self.sang, D10, D10)["nghi_ngan"][1])

    def test_11_ghi_de_va_phep_theo_gio(self):
        self.phan(self.sang, D11, D12)
        self.phan(self.sang, D11, worker=self.binh)
        self.phep_tho(self.an, D10, "ve_som", tu=time(15), tinh_cong=False)
        self.phep_tho(self.binh, D11, "ra_ngoai_cong_viec", time(8), time(10), trang_thai="cho_duyet")
        self.phep_tho(self.an, D12, "nghi_ca_ngay")                # ca ngay: khong co gio de xem lai
        self.phep_tho(self.binh, D12, "di_muon", den=time(8), trang_thai="huy")
        self.phep_tho(self.binh, D13, "di_muon", den=time(8), trang_thai="tu_choi")
        ds = self.canh_bao(self.dem, D10, D13, self.an, self.binh)
        self.assertEqual(list(ds), ["ghi_de", "nghi_ngan", "phep_theo_gio"])
        self.assertEqual(ds["ghi_de"], (3, "Ghi đè phân ca cũ: Ca sáng: 3 ngày công"))
        self.assertEqual(ds["phep_theo_gio"], (2, "Có phép theo giờ mà ca của ngày sẽ đổi, cần xem lại giờ trong phép: "
                                                  f"{self.AN} ngày 10/11/2026 (Về sớm từ 15:00, đã duyệt); "
                                                  f"{self.BINH} ngày 11/11/2026 (Ra ngoài công việc 08:00–10:00, chờ duyệt)"))
        self.assertEqual(self.canh_bao(self.shift, D10, D10), {})  # phan dung ca dang theo: gio trong phep van dung

    def test_11_phep_cua_ca_dem_ghi_hom_sau_va_rut_gon(self):
        self.phan(self.dem, D10)
        self.phep_tho(self.an, D10, "ve_som", tu=time(2), tinh_cong=False)
        self.assertIn("(Về sớm từ 02:00 (hôm sau), đã duyệt)", self.canh_bao(self.sang, D10, D10)["phep_theo_gio"][1])
        for d in range(16, 36):
            self.phep_tho(self.binh, D8 + timedelta(days=d), "ve_som", tu=time(15), tinh_cong=False)
        so, cau = self.canh_bao(self.sang, D8 + timedelta(days=16), D8 + timedelta(days=35), self.binh)["phep_theo_gio"]
        self.assertEqual((so, cau.count("Về sớm từ 15:00")), (20, 15))
        self.assertTrue(cau.endswith(" và 5 ngày khác"), cau)

    def o(self, luoi: dict, ma: str, ngay: int) -> dict:
        return next(r for r in luoi["ds"] if r["ma"] == ma)["ngay"][iso(ngay)]

    def test_12_luoi_phan_ca(self):
        moc, sat = self.to("Tổ mộc"), self.to("Tổ sắt", self.an, ca=self.dem)
        self.s.add(LichSuTo(worker_id=self.an.id, team_id=moc.id, tu_ngay=VAO_LAM, den_ngay=D9, tao_luc=v(1, 0)))
        add_worker(self.s, "CN003", "Lê Văn Cường", ngay_vao_lam=D11)
        self.quet(v(10, 21, 55))
        self.phan(self.sang, D12)
        self.le(D11)
        self.ngung(D12, sat)
        luoi = bao_cao.luoi_phan_ca(self.s, D8, D12, ATT)
        thuong = {"ca_id": self.shift.id, "ca": "Ca hành chính", "bat_dau": "07:00", "ket_thuc": "17:00", "nguon": "ca_chung", "neu_bo_phan_ca": None,
                  "da_co_cong": False, "nghi_tuan": False, "ten_ngay_le": None, "ngung_viec": None, "ngoai_thoi_gian": False, "khac_to": False}
        dem = {**thuong, "ca_id": self.dem.id, "ca": "Ca đêm", "bat_dau": "22:00", "ket_thuc": "06:00", "nguon": "to"}
        self.assertEqual([self.o(luoi, "CN001", d) for d in range(8, 13)], [
            {**thuong, "nghi_tuan": True}, thuong, {**dem, "da_co_cong": True}, {**dem, "ten_ngay_le": "Ngày lễ thử"},
            {**thuong, "ca_id": self.sang.id, "ca": "Ca sáng", "bat_dau": "06:00", "ket_thuc": "14:00", "nguon": "phan_ca",
             "neu_bo_phan_ca": "Ca đêm 22:00–06:00 (hôm sau)", "ngung_viec": "Mưa bão"}])
        self.assertEqual(self.o(luoi, "CN003", 10), {"ca_id": None, "ngoai_thoi_gian": True, "khac_to": False})
        self.assertEqual([(r["ma"], r["ho_ten"], r["to_doi"]) for r in luoi["ds"]],
                         [("CN001", "Nguyễn Văn An", "Tổ sắt"), ("CN002", "Trần Thị Bình", None), ("CN003", "Lê Văn Cường", None)])
        self.assertEqual(([c["name"] for c in luoi["cac_ca"]], luoi["ca_da_ngung"]), (["Ca hành chính", "Ca đêm", "Ca sáng"], []))
        khac_to = {"ca_id": None, "ngoai_thoi_gian": False, "khac_to": True}
        theo_to = [bao_cao.luoi_phan_ca(self.s, D8, D12, ATT, t.id) for t in (sat, moc)]
        self.assertEqual([[r["ma"] for r in x["ds"]] for x in theo_to], [["CN001"]] * 2)
        self.assertEqual([self.o(theo_to[0], "CN001", d) == khac_to for d in range(8, 13)], [True, True, False, False, False])
        self.assertEqual([self.o(theo_to[1], "CN001", d) == khac_to for d in range(8, 13)], [False, False, True, True, True])
        self.sang.dang_dung = False
        self.s.commit()
        luoi = bao_cao.luoi_phan_ca(self.s, D12, D12, ATT)
        self.assertEqual(([c["name"] for c in luoi["cac_ca"]], [c["name"] for c in luoi["ca_da_ngung"]]), (["Ca hành chính", "Ca đêm"], ["Ca sáng"]))
        self.assertEqual(bao_cao.luoi_phan_ca(self.s, D11, D11, ATT)["ca_da_ngung"], [])  # ca da ngung chi ke khi con trong luoi

    def test_12_so_truy_van_khong_tang(self):
        def dem(den: date) -> int:
            return self.dem_truy_van(lambda s: bao_cao.luoi_phan_ca(s, D8, den, ATT))[0]
        for w in (self.an, self.binh):
            self.phan(self.dem, D10, worker=w)
        self.quet(v(10, 21, 55), v(11, 6))
        it = dem(D12)
        to = self.to("Tổ bê tông", ca=self.sang)
        for i in range(20):
            w = add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}", team_id=to.id)
            self.phan(self.dem, D10, D12, worker=w)
            them_phien(self.s, w, D9, time(6), time(14), "Quên quét", self.admin, ATT, now=v(10, 9))
        self.assertEqual((dem(D12), dem(D8 + timedelta(days=61))), (it, it))

    def test_12_xem_truoc_so_truy_van_khong_tang(self):
        """Ca canh bao cung doc theo lo."""
        ids = [self.an.id, self.binh.id]

        def dem(den: date) -> int:
            return self.dem_truy_van(lambda s: ql.xem_truoc_phan_ca(s, ids, D10, den, s.get(Shift, self.sang.id), ATT))[0]
        self.phan(self.dem, D9, D10)
        self.phep_tho(self.an, D10, "ve_som", tu=time(2))
        it = dem(D11)
        for i in range(15):
            w = add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}")
            self.phan(self.dem, D9, D10, D12, worker=w)
            self.phep_tho(w, D10, "ve_som", tu=time(2))
            ids.append(w.id)
        self.assertEqual((dem(D11), dem(D8 + timedelta(days=40))), (it, it))


# ============================== 13-14. Ngay le, ngung viec ==============================
class NgayNghiTest(ApiCase):
    def cac_le(self, nam: int = 2027) -> dict:
        r = self.goi("GET", "/ngay-le", nam=nam)
        return {**r, "ds": [(x["ngay"], x["ten"]) for x in r["ds"]]}

    def test_13_them_mot_khoang_va_xoa(self):
        tet = {"tu_ngay": "2027-02-05", "den_ngay": "2027-02-08", "ten": " Tết Âm lịch "}
        ds = self.goi("POST", "/ngay-le", tet, 201)["ds"]
        self.assertEqual([(x["ngay"], x["ten"]) for x in ds], [(f"2027-02-0{d}", "Tết Âm lịch") for d in (5, 6, 7, 8)])
        self.assertEqual(self.cac_le()["ds"], [(x["ngay"], x["ten"]) for x in ds])
        self.tu_choi("Chưa thêm ngày nào. Đã có trong danh sách ngày lễ: 07/02/2027 (Tết Âm lịch), 08/02/2027 (Tết Âm lịch)", "POST", "/ngay-le",
                     {**tet, "tu_ngay": "2027-02-07", "den_ngay": "2027-02-09"})
        self.tu_choi("Ngày 05/02/2027 đã có trong danh sách ngày lễ (Tết Âm lịch)", "POST", "/ngay-le", {"tu_ngay": "2027-02-05", "ten": "Khác"})
        for cau, sua in (("Mỗi lần thêm ngày lễ tối đa 15 ngày (đang chọn 16 ngày)", {"den_ngay": "2027-02-20"}),
                         ("Đến ngày phải từ ngày bắt đầu trở đi", {"den_ngay": "2027-02-04"}), ("Tên ngày lễ không được để trống", {"ten": " "}),
                         ("Năm 27 không hợp lệ, cần từ 2000 đến 2100", {"tu_ngay": "0027-02-05", "den_ngay": None})):
            self.tu_choi(cau, "POST", "/ngay-le", {**tet, **sua})
        self.assertEqual(self.goi("DELETE", f"/ngay-le/{ds[0]['id']}"), {"ok": True})
        self.tu_choi(f"Không có ngày lễ id={ds[0]['id']}", "DELETE", f"/ngay-le/{ds[0]['id']}", ma=404)
        self.assertEqual(len(self.cac_le()["ds"]), 3)

    def test_13_ngay_co_dinh_va_ngay_con_thieu(self):
        tet, gio_to, quoc_khanh = (ten for ten, _, _ in ql.NGAY_LE_NHAP_TAY)
        self.assertEqual(self.cac_le(), {"nam": 2027, "ds": [], "goi_y_nghi_bu": [], "con_thieu": [tet, gio_to, quoc_khanh]})
        self.assertEqual([x["ngay"] for x in self.goi("POST", "/ngay-le/tao-san", {"nam": 2027})["ds"]],
                         [f"2027-{d}" for d in ("01-01", "04-30", "05-01", "07-27", "09-02", "11-24")])
        self.assertEqual(self.goi("POST", "/ngay-le/tao-san", {"nam": 2027}), {"ds": []})
        self.assertEqual(self.cac_le()["con_thieu"], [tet, gio_to, quoc_khanh])  # 30/04, 02/09 la ngay co dinh: khong tinh la da nhap
        for ngay, ten, con in (("2027-09-03", "Nghỉ bù Quốc khánh", [tet, gio_to, quoc_khanh]), ("2027-02-05", "Tết Âm lịch", [gio_to, quoc_khanh]),
                               ("2027-04-16", "Giỗ Tổ Hùng Vương", [quoc_khanh]), ("2027-09-01", "Quốc khánh (ngày thứ hai)", [])):
            self.goi("POST", "/ngay-le", {"tu_ngay": ngay, "ten": ten}, 201)
            self.assertEqual(self.cac_le()["con_thieu"], con, ten)
        self.assertEqual(self.cac_le(2028)["con_thieu"], [tet, gio_to, quoc_khanh])  # moi nam xet rieng
        self.assertEqual(self.goi("GET", "/ngay-le")["nam"], 2026)
        for nam in (1999, 2101):
            self.tu_choi(f"Năm {nam} không hợp lệ, cần từ 2000 đến 2100", "POST", "/ngay-le/tao-san", {"nam": nam})
            self.goi("GET", "/ngay-le", ma=400, nam=nam)

    def test_13_goi_y_nghi_bu_dung_yen(self):
        """30/04/2028 la Chu nhat, 01/05 cung la ngay le: bu ngay 02/05. Them xong thi het goi y, khong nhay sang 03/05."""
        self.goi("POST", "/ngay-le/tao-san", {"nam": 2028})
        goi_y = {"ngay_le": "2028-04-30", "ten_le": "Ngày Chiến thắng", "ngay": "2028-05-02", "ten": "Nghỉ bù Ngày Chiến thắng"}
        self.assertEqual(self.cac_le(2028)["goi_y_nghi_bu"], [goi_y])
        self.goi("POST", "/ngay-le", {"tu_ngay": goi_y["ngay"], "ten": goi_y["ten"]}, 201)
        self.assertEqual(self.cac_le(2028)["goi_y_nghi_bu"], [])
        self.goi("PATCH", f"/ca/{self.hc}", {"ngay_nghi_tuan": ["thu_bay", "chu_nhat"]})  # goi y theo ngay nghi tuan cua ca chung
        self.assertEqual([(x["ngay_le"], x["ngay"]) for x in self.cac_le(2028)["goi_y_nghi_bu"]],
                         [("2028-01-01", "2028-01-03"), ("2028-09-02", "2028-09-04")])
        self.goi("PATCH", f"/ca/{self.hc}", {"ngay_nghi_tuan": []})
        self.assertEqual(self.cac_le(2028)["goi_y_nghi_bu"], [])

    def test_13_ngay_le_doi_trang_thai_ngay_da_qua(self):
        self.assertEqual(self.ngay_cong(self.an_id, 9)["trang_thai_ngay"], tc.TT_VANG)
        le = self.goi("POST", "/ngay-le", {"tu_ngay": iso(9), "ten": "Ngày lễ thử"}, 201)["ds"][0]
        self.assertEqual(self.ngay_cong(self.an_id, 9)["trang_thai_ngay"], tc.TT_NGHI_LE)
        self.goi("DELETE", f"/ngay-le/{le['id']}")
        self.assertEqual(self.ngay_cong(self.an_id, 9)["trang_thai_ngay"], tc.TT_VANG)

    def test_14_ngung_viec(self):
        self.dang_nhap(NS)
        rieng = self.goi("POST", "/ngay-ngung-viec", {"ngay": iso(9), "team_id": self.t1, "ly_do": " Mất điện "}, 201)
        self.assertEqual(rieng, {"id": rieng["id"], "ngay": iso(9), "team_id": self.t1, "ten_to": "Tổ cốp pha", "ly_do": "Mất điện",
                                 "nguoi_tao": "Người nhan_su", "tao_luc": "2026-11-10T09:00:00+07:00"})
        self.tu_choi("Ngày 09/11/2026 Tổ cốp pha đã ngừng việc", "POST", "/ngay-ngung-viec", {"ngay": iso(9), "team_id": self.t1, "ly_do": "Mưa"})
        self.assertEqual([self.ngay_cong(w, 9)["trang_thai_ngay"] for w in (self.binh_id, self.cuong_id)], [tc.TT_NGUNG_VIEC, tc.TT_VANG])
        chung = self.goi("POST", "/ngay-ngung-viec", {"ngay": iso(9), "team_id": None, "ly_do": "Mưa bão"}, 201)
        self.assertEqual((chung["team_id"], chung["ten_to"]), (None, None))
        self.tu_choi("Ngày 09/11/2026 cả công trường đã ngừng việc", "POST", "/ngay-ngung-viec", {"ngay": iso(9), "team_id": None, "ly_do": "Mưa"})
        self.tu_choi("Ngày 09/11/2026 cả công trường đã ngừng việc, không cần thêm riêng tổ", "POST", "/ngay-ngung-viec",
                     {"ngay": iso(9), "team_id": self.t2, "ly_do": "Mưa"})
        self.tu_choi("Lý do ngừng việc không được để trống", "POST", "/ngay-ngung-viec", {"ngay": iso(11), "team_id": None, "ly_do": ""})
        self.tu_choi("Không có tổ đội id=999", "POST", "/ngay-ngung-viec", {"ngay": iso(11), "team_id": 999, "ly_do": "Mưa"}, 404)
        # ca cong truong thi phai gui ro team_id = null
        self.assertEqual(self.client.post("/api/ngay-ngung-viec", json={"ngay": iso(11), "ly_do": "Mưa"}).status_code, 422)
        self.goi("POST", "/ngay-ngung-viec", {"ngay": "2026-12-01", "team_id": None, "ly_do": "Bão số 9"}, 201)
        self.assertEqual([x["ly_do"] for x in self.goi("GET", "/ngay-ngung-viec")["ds"]], ["Mất điện", "Mưa bão"])
        self.assertEqual([x["ly_do"] for x in self.goi("GET", "/ngay-ngung-viec", thang="2026-12")["ds"]], ["Bão số 9"])
        self.assertEqual(self.goi("DELETE", f"/ngay-ngung-viec/{chung['id']}"), {"ok": True})
        self.tu_choi(f"Không có ngày ngừng việc id={chung['id']}", "DELETE", f"/ngay-ngung-viec/{chung['id']}", ma=404)
        self.assertEqual(self.ngay_cong(self.cuong_id, 9)["trang_thai_ngay"], tc.TT_VANG)
        self.dang_nhap(TT)
        self.assertEqual([self.client.request(m, f"/api/ngay-ngung-viec{p}", json=b).status_code for m, p, b in (
            ("POST", "", {"ngay": iso(11), "team_id": self.t1, "ly_do": "Mưa"}), ("DELETE", f"/{rieng['id']}", None))], [403, 403])

    def test_13_14_bam_luu_hai_lan(self):
        """Yeu cau thu hai da mo phien CSDL (MariaDB: da chup du lieu) truoc khi yeu cau thu nhat ghi xong: van thay dung du lieu vua ghi, nen tra
        400 bang cau tieng Viet chu khong phai loi trung khoa."""
        for bang, them, xoa, chu, cau in ((NgayLe, ql.them_ngay_le, ql.xoa_ngay_le, "Ngày lễ thử", "đã có trong danh sách ngày lễ"),
                                          (NgayNgungViec, ql.them_ngay_ngung_viec, ql.xoa_ngay_ngung_viec, "Mưa", "cả công trường đã ngừng việc")):
            with self.subTest(bang=bang.__tablename__), self.csdl() as a, self.csdl() as b:
                self.assertEqual([s.scalars(select(bang)).all() for s in (a, b)], [[], []])
                them(a, D10, chu, None)
                with self.assertRaisesRegex(ChamCongError, cau):
                    them(b, D10, chu, None)
                dong_a, dong_b = (s.scalars(select(bang)).one() for s in (a, b))
                xoa(a, dong_a, None)
                with self.assertRaisesRegex(ChamCongError, "Dòng này đã được xoá trước đó"):
                    xoa(b, dong_b, None)


# ============================== 15-16. Phep tu ngay den ngay ==============================
class PhepNhieuNgayTest(B2Case):
    def them(self, tu: date, den: date, loai: str = "nghi_ca_ngay", now=v(6, 8), user=None, **gio) -> tuple:
        return phep.them_phep_nhieu_ngay(self.s, self.an, tu, den, loai, "Về quê", user or self.admin, ATT, now=now, **gio)

    def tu_choi(self, cau: str, *a, **k) -> None:
        truoc = self.s.scalar(select(func.count(Phep.id))), len(self.nhat_ky())
        with self.subTest(cau=cau), self.assertRaises(ChamCongError) as cm:
            self.them(*a, **k)
        self.assertEqual(str(cm.exception), cau)
        self.assertEqual((self.s.scalar(select(func.count(Phep.id))), len(self.nhat_ky())), truoc)

    def test_15_bo_chu_nhat_va_ngay_le(self):
        self.le(D11)
        ds, bo = self.them(D7, D12)
        self.assertEqual([p.ngay for p in ds], [D7, D9, D10, D12])
        self.assertEqual(bo, [(D8, "ngày nghỉ hằng tuần"), (D11, "ngày lễ: Ngày lễ thử")])
        self.assertEqual({(p.thoi_diem_tao, p.nguoi_tao, p.trang_thai, p.ly_do) for p in ds}, {(v(6, 8), self.admin.id, "da_duyet", "Về quê")})
        self.assertEqual([(n.ngay, n.gia_tri_moi) for n in self.nhat_ky("them_phep")], [(p.ngay, "Nghỉ cả ngày") for p in ds])
        self.assertEqual([self.trang_thai(D7 + timedelta(days=i), v(13, 12)) for i in range(6)],
                         [tc.TT_NGHI_PHEP, tc.TT_NGHI_TUAN, tc.TT_NGHI_PHEP, tc.TT_NGHI_PHEP, tc.TT_NGHI_LE, tc.TT_NGHI_PHEP])
        self.assertEqual([len(self.them(D13, D13)[0]), self.them(D14, D14)[1]], [1, []])  # mot ngay cung duoc

    def test_15_ngay_nghi_tuan_theo_ca_cua_ngay_do(self):
        quay = self.them_ca("Ca quay vòng", time(7), time(15), time(11), ngay_nghi_tuan="thu_tu")
        self.phan(quay, D8, D11)                                   # Chu nhat di lam, thu Tu nghi
        ds, bo = self.them(D7, D12)
        self.assertEqual(([p.ngay for p in ds], bo), ([D7, D8, D9, D10, D12], [(D11, "ngày nghỉ hằng tuần")]))

    def test_15_mot_ngay_sai_thi_khong_tao_ngay_nao(self):
        self.phep_tho(self.an, D10, "ve_som", tu=time(15), trang_thai="cho_duyet", tinh_cong=False)
        self.phep_tho(self.an, D12, "nghi_ca_ngay")
        self.tu_choi("Chưa tạo phép ngày nào. Đã có phép trùng giờ: 10/11/2026 Về sớm từ 15:00 (chờ duyệt), "
                     "12/11/2026 Nghỉ cả ngày (đã duyệt)", D9, D12)
        self.an.ngay_nghi_viec = D9
        self.s.commit()
        self.tu_choi("Chưa tạo phép ngày nào. Ngoài thời gian làm việc: 10/11/2026, 11/11/2026", D9, D11)
        self.assertEqual(self.an.ngay_nghi_viec, D9)

    def test_15_gioi_han(self):
        for cau, tu, den in (("Mỗi lần thêm phép tối đa 31 ngày (đang chọn 32 ngày)", date(2026, 10, 5), date(2026, 11, 5)),
                             ("Đến ngày phải từ ngày bắt đầu trở đi", D10, D9),
                             ("Chỉ tạo phép trước tối đa 30 ngày (đến 06/12/2026)", date(2026, 12, 1), date(2026, 12, 7)),
                             ("Khoảng ngày này chỉ có ngày nghỉ hằng tuần và ngày lễ, không cần phép", D8, D8)):
            self.tu_choi(cau, tu, den)
        self.le(D9)
        self.tu_choi("Khoảng ngày này chỉ có ngày nghỉ hằng tuần và ngày lễ, không cần phép", D8, D9)
        self.assertEqual(len(self.them(date(2026, 10, 6), date(2026, 11, 5))[0]), 27)  # dung 31 ngay, 4 Chu nhat

    def test_15_phep_theo_gio_nhieu_ngay(self):
        self.phan(self.dem, D10)
        ds, _ = self.them(D9, D10, "ve_som", tu_gio=time(16), den_gio=time(20))
        self.assertEqual([(p.tu_gio, p.den_gio, p.tinh_cong) for p in ds], [(time(16), None, False)] * 2)
        cau = "Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ"
        self.tu_choi(cau, D11, D12, "ra_ngoai_cong_viec", tu_gio=time(8))
        # 23:00-01:00: nguoc gio voi ca ngay, xuoi voi ca dem; cau loi chi neu cac ngay ca ngay
        self.phan(self.dem, D12)
        self.tu_choi(f"Chưa tạo phép ngày nào. {cau}: 11/11/2026", D11, D12, "ra_ngoai_cong_viec", tu_gio=time(23), den_gio=time(1))
        p = self.them(D12, D12, "ra_ngoai_cong_viec", tu_gio=time(23), den_gio=time(1))[0][0]
        self.assertEqual(phep.mo_ta(p), "Ra ngoài công việc 23:00–01:00")

    def test_15_tinh_lai_ngay_da_co_cong(self):
        self.quet(v(9, 7), v(9, 15), v(10, 7), v(10, 16))
        self.assertEqual(self.ngay(d=D9, now=v(11, 8))["trang_thai_ngay"], tc.TT_VE_SOM)
        self.them(D9, D10, "ve_som", now=v(11, 8), tu_gio=time(15))
        self.assertEqual([self.ngay(d=d, now=v(11, 8))["trang_thai_ngay"] for d in (D9, D10)], [tc.TT_VE_SOM_CO_PHEP] * 2)


class DotPhepTest(ApiCase):
    """To truong xin 5 ngay cho Binh: 16-20/11 (thu Hai den thu Sau)."""

    def xin(self, vai_tro: str = TT, tu: int = 16, den: int = 20, worker_id: int | None = None, **khac) -> list[int]:
        self.dang_nhap(vai_tro)
        r = self.goi("POST", "/phep/nhieu-ngay", {"worker_id": worker_id or self.binh_id, "tu_ngay": iso(tu), "den_ngay": iso(den),
                                                  "loai": "nghi_ca_ngay", "ly_do": "Về quê", **khac}, 201)
        self.assertEqual(r["so_ngay"], len(r["phep"]))
        return [p["id"] for p in r["phep"]]

    def viec(self) -> list[dict]:
        return sorted((x for x in self.goi("GET", "/viec-can-xu-ly")["ds"] if x["loai"] == "phep_cho_duyet"), key=lambda x: x["ngay"])

    def trang_thai_phep(self, ids: list[int]) -> list[str]:
        with self.csdl() as s:
            return [s.get(Phep, i).trang_thai for i in ids]

    def test_16_ca_dot_la_mot_muc_viec_can_xu_ly(self):
        ids = self.xin()
        le = self.xin(tu=23, den=23, loai="ve_som", tu_gio="15:00")  # dong ho test dung yen: cung thoi_diem_tao, khac loai
        self.dang_nhap(NS)
        dot, mot = self.viec()
        self.assertEqual({k: dot[k] for k in ("ma", "ngay", "den_ngay", "so_ngay", "phep_id", "phep_ids", "mo_ta", "nguoi_de_nghi")}, {
            "ma": "CN002", "ngay": iso(16), "den_ngay": iso(20), "so_ngay": 5, "phep_id": ids[0], "phep_ids": ids,
            "mo_ta": "Nghỉ cả ngày, 5 ngày từ 16/11/2026 đến 20/11/2026. Lý do: Về quê", "nguoi_de_nghi": "Người to_truong"})
        self.assertEqual({k: mot[k] for k in ("ngay", "den_ngay", "so_ngay", "phep_ids", "mo_ta")},
                         {"ngay": iso(23), "den_ngay": iso(23), "so_ngay": 1, "phep_ids": le, "mo_ta": "Về sớm từ 15:00. Lý do: Về quê"})
        viec = len(self.goi("GET", "/viec-can-xu-ly")["ds"])
        self.assertEqual(self.goi("GET", "/tong-quan")["viec_can_xu_ly"], viec)  # o dem cung tinh mot dot la mot viec
        self.assertEqual({p["id"]: p["dot"] for p in self.goi("GET", "/phep", worker_id=self.binh_id)["ds"]},
                         {**dict.fromkeys(ids, ids[0]), le[0]: le[0]})

    def test_16_duyet_tu_choi_huy_ca_dot(self):
        for hanh_dong, ly_do, vai_tro, sau in (("duyet", None, BCH, "da_duyet"), ("tu_choi", "Thiếu người", NS, "tu_choi"),
                                               ("huy", "Đổi lịch", TT, "huy")):
            with self.subTest(hanh_dong=hanh_dong):
                ids = self.xin()
                self.dang_nhap(vai_tro)
                if ly_do:
                    cau = "Bắt buộc ghi lý do khi " + ("từ chối phép" if hanh_dong == "tu_choi" else "chấm công thủ công")
                    self.tu_choi(cau, "POST", "/phep/nhieu", {"hanh_dong": hanh_dong, "ids": ids})
                r = self.goi("POST", "/phep/nhieu", {"hanh_dong": hanh_dong, "ids": ids[::-1], "ly_do": ly_do})
                self.assertEqual((r["so_phep"], [(p["id"], p["trang_thai"]) for p in r["ds"]]), (5, [(i, sau) for i in ids]))
                self.dang_nhap(NS)
                self.assertEqual(self.viec(), [])
                with self.csdl() as s:
                    nk = s.scalars(select(NhatKyChamCong).where(NhatKyChamCong.hanh_dong == {"duyet": "duyet_phep", "tu_choi": "tu_choi_phep",
                                                                                            "huy": "huy_phep"}[hanh_dong])).all()
                self.assertEqual([(n.phep_id, n.user_id, n.ly_do) for n in nk[-5:]], [(i, self.ids[vai_tro], ly_do or "Duyệt phép") for i in ids])
                if hanh_dong == "duyet":  # don de lan sau khong trung ngay
                    self.goi("POST", "/phep/nhieu", {"hanh_dong": "huy", "ids": ids, "ly_do": "Dọn"})

    def test_16_mot_phep_sai_trang_thai_thi_khong_doi_phep_nao(self):
        ids = self.xin()
        self.goi("POST", f"/phep/{ids[2]}/huy", {"ly_do": "Hôm đó đi làm"})
        self.dang_nhap(NS)
        self.tu_choi("Chưa đổi phép nào. Phép ngày 18/11/2026 không ở trạng thái chờ duyệt (đang là: Đã huỷ)", "POST", "/phep/nhieu",
                     {"hanh_dong": "duyet", "ids": ids})
        self.tu_choi("Chưa đổi phép nào. Phép ngày 18/11/2026 đã huỷ", "POST", "/phep/nhieu", {"hanh_dong": "huy", "ids": ids, "ly_do": "x"})
        self.tu_choi("Phép này đã huỷ", "POST", "/phep/nhieu", {"hanh_dong": "huy", "ids": ids[2:3], "ly_do": "x"})
        con = [i for i in ids if i != ids[2]]
        self.assertEqual([(x["so_ngay"], x["phep_ids"], x["mo_ta"]) for x in self.viec()],
                         [(4, con, "Nghỉ cả ngày, 4 ngày từ 16/11/2026 đến 20/11/2026. Lý do: Về quê")])
        self.goi("POST", "/phep/nhieu", {"hanh_dong": "duyet", "ids": con})
        self.assertEqual(self.trang_thai_phep(ids), ["da_duyet", "da_duyet", "huy", "da_duyet", "da_duyet"])

    def test_16_lan_hai_cong_nhan_va_quyen(self):
        cua_binh, cua_cuong = self.xin(), self.xin(NS, worker_id=self.cuong_id)
        self.tu_choi("Các phép phải của cùng một công nhân", "POST", "/phep/nhieu", {"hanh_dong": "huy", "ids": cua_binh + cua_cuong, "ly_do": "x"})
        self.tu_choi("Không có phép id=998, 999", "POST", "/phep/nhieu", {"hanh_dong": "duyet", "ids": [999, *cua_binh, 998]}, 404)
        self.dang_nhap(TT)
        for hanh_dong in ("duyet", "tu_choi"):
            r = self.client.post("/api/phep/nhieu", json={"hanh_dong": hanh_dong, "ids": cua_binh, "ly_do": "x"})
            self.assertEqual((r.status_code, r.json()["detail"][:20]), (403, "Bạn không có quyền d"))
        self.tu_choi(KHONG_THUOC_TO, "POST", "/phep/nhieu", {"hanh_dong": "huy", "ids": cua_cuong, "ly_do": "x"}, 403)
        self.tu_choi(KHONG_THUOC_TO, "POST", "/phep/nhieu-ngay", {"worker_id": self.cuong_id, "tu_ngay": iso(23), "den_ngay": iso(24),
                                                                  "loai": "nghi_ca_ngay", "ly_do": "x"}, 403)
        self.dang_nhap(BCH)
        self.goi("POST", "/phep/nhieu", {"hanh_dong": "duyet", "ids": cua_binh})
        self.dang_nhap(TT)
        self.tu_choi("Bạn chỉ được huỷ phép đang chờ duyệt; phép đã duyệt do ban chỉ huy hoặc nhân sự huỷ", "POST", "/phep/nhieu",
                     {"hanh_dong": "huy", "ids": cua_binh, "ly_do": "x"}, 403)

    def test_15_tra_ve_cac_ngay_da_bo(self):
        self.goi("POST", "/ngay-le", {"tu_ngay": iso(24), "ten": "Ngày Văn hóa Việt Nam"}, 201)
        r = self.goi("POST", "/phep/nhieu-ngay", {"worker_id": self.an_id, "tu_ngay": iso(21), "den_ngay": iso(25), "loai": "nghi_ca_ngay",
                                                  "ly_do": "Cưới"}, 201)
        self.assertEqual((r["so_ngay"], [p["ngay"] for p in r["phep"]], {p["trang_thai"] for p in r["phep"]}),
                         (3, [iso(21), iso(23), iso(25)], {"da_duyet"}))
        self.assertEqual(r["bo_qua"], [{"ngay": iso(22), "ly_do": "ngày nghỉ hằng tuần"},
                                       {"ngay": iso(24), "ly_do": "ngày lễ: Ngày Văn hóa Việt Nam"}])

    def test_16_so_truy_van_khong_tang_theo_so_phep(self):
        def dem() -> tuple:
            return tuple(self.dem_truy_van(lambda p=p: self.goi("GET", p))[0] for p in ("/viec-can-xu-ly", "/phep"))
        gio = {"loai": "ve_som", "tu_gio": "15:00"}  # phep co gio: con phai doc gio ca cua tung ngay
        self.xin(NS, 11, 12, **gio)
        self.xin(tu=16, den=17, **gio)
        self.dang_nhap(NS)
        it = dem()
        with self.csdl() as s:
            moi = [add_worker(s, f"CN1{i:02d}", f"Công nhân {i}", team_id=self.t1).id for i in range(12)]
        for w in moi:
            self.xin(TT, 11, 28, w, **gio)
        self.dang_nhap(NS)
        self.assertEqual(dem(), it)


# ============================== 17. Cham bu nhieu nguoi ==============================
class ChamBuTest(ApiCase):
    def lenh(self, *worker_ids: int, ngay: int = 9, **khac) -> dict:
        return {"worker_ids": worker_ids, "ngay": iso(ngay), "ly_do": "Mất điện", **khac}

    def phien(self, worker_id: int, ngay: int = 9) -> list[tuple]:
        return [(p["vao"], p["ra"], p["ra_hom_sau"], p["trang_thai"]) for p in self.ngay_cong(worker_id, ngay)["phien"]]

    def nhat_ky(self) -> list[tuple]:
        with self.csdl() as s:
            return [(n.worker_id, n.hanh_dong, n.gia_tri_cu, n.gia_tri_moi, n.ly_do, n.user_id) for n in s.scalars(
                select(NhatKyChamCong).order_by(NhatKyChamCong.id))]

    def test_17_them_phien_cho_nhieu_nguoi(self):
        self.dang_nhap(NS)
        hai = self.an_id, self.binh_id
        self.assertEqual(self.goi("POST", "/phien/nhieu-nguoi", self.lenh(*hai, self.an_id, gio_vao="07:00", gio_ra="17:00"), 201), {"so_nguoi": 2})
        self.assertEqual([self.phien(w) for w in hai], [[("07:00", "17:00", False, "dong")]] * 2)
        self.assertEqual(self.nhat_ky(), [(w, "them_phien", None, "07:00:00–17:00:00", "Mất điện", self.ids[NS]) for w in hai])
        self.goi("POST", "/phien/nhieu-nguoi", self.lenh(*hai, ngay=10, gio_vao="07:00"), 201)  # gio ra trong: phien dang mo
        self.assertEqual([self.ngay_cong(w, 10)["trang_thai_ngay"] for w in hai], [tc.TT_DANG_LAM] * 2)

    def test_17_dong_phien_dang_mo_hoac_thieu_gio_ra(self):
        for w, gio in ((self.an_id, "07:00"), (self.binh_id, "07:30")):
            self.goi("POST", "/phien", {"worker_id": w, "ngay": iso(9), "gio_vao": gio, "ly_do": "x"}, 201)
        with self.csdl() as s:
            danh_dau_thieu_gio_ra(s, ATT, v(10, 8))
            s.scalars(select(AttendanceSegment).where(AttendanceSegment.worker_id == self.binh_id)).one().trang_thai = tc.MO
            s.commit()
        self.assertEqual(self.goi("POST", "/phien/nhieu-nguoi", self.lenh(self.an_id, self.binh_id, gio_ra="17:00"), 201), {"so_nguoi": 2})
        self.assertEqual([self.phien(w) for w in (self.an_id, self.binh_id)],
                         [[("07:00", "17:00", False, "dong")], [("07:30", "17:00", False, "dong")]])
        self.assertEqual([x[1:4] for x in self.nhat_ky() if x[1] == "sua_ra"],
                         [("sua_ra", "(thiếu giờ ra)", "17:00:00"), ("sua_ra", "(trống)", "17:00:00")])
        self.tu_choi(f"Chưa ghi cho ai. {AN}, {BINH}, {CUONG}: Ngày 09/11/2026 không có phiên nào chưa có giờ ra", "POST", "/phien/nhieu-nguoi",
                     self.lenh(self.an_id, self.binh_id, self.cuong_id, gio_ra="18:00"))

    def test_17_ca_dem(self):
        self.goi("POST", "/phan-ca", {"worker_ids": [self.an_id, self.binh_id], "tu": iso(9), "den": iso(9), "shift_id": self.dem})
        self.goi("POST", "/phien/nhieu-nguoi", self.lenh(self.an_id, self.binh_id, gio_vao="21:55"), 201)
        self.goi("POST", "/phien/nhieu-nguoi", self.lenh(self.an_id, self.binh_id, gio_ra="06:05"), 201)
        self.assertEqual([self.phien(w) for w in (self.an_id, self.binh_id)], [[("21:55", "06:05", True, "dong")]] * 2)
        # An theo ca dem, Cuong theo ca ngay: cung gio nhap, 05:00 la sang hom sau voi An, nguoc gio voi Cuong -> khong ghi cho ai
        self.goi("POST", "/phan-ca", {"worker_ids": [self.an_id], "tu": iso(7), "den": iso(7), "shift_id": self.dem})
        self.tu_choi(f"Chưa ghi cho ai. {CUONG}: Giờ ra phải sau giờ vào", "POST", "/phien/nhieu-nguoi",
                     self.lenh(self.an_id, self.cuong_id, ngay=7, gio_vao="22:00", gio_ra="05:00"))

    def test_17_mot_nguoi_loi_thi_khong_ghi_cho_ai(self):
        self.goi("POST", "/phien", {"worker_id": self.binh_id, "ngay": iso(9), "gio_vao": "08:00", "gio_ra": "09:00", "ly_do": "x"}, 201)
        with self.csdl() as s:
            moi = add_worker(s, "CN004", "Phan Văn Lâm", ngay_vao_lam=D10).id
        self.tu_choi(f"Chưa ghi cho ai. {BINH}: Phiên 07:00:00–17:00:00 chồng lên phiên 08:00:00–09:00:00. CN004 Phan Văn Lâm: Ngày 09/11/2026 nằm "
                     "ngoài thời gian làm việc của công nhân (từ 10/11/2026)", "POST", "/phien/nhieu-nguoi",
                     self.lenh(self.an_id, self.binh_id, self.cuong_id, moi, gio_vao="07:00", gio_ra="17:00"))
        self.tu_choi(f"Chưa ghi cho ai. {AN}, {CUONG}: Không chấm công cho thời điểm chưa tới (17:00 10/11/2026)", "POST", "/phien/nhieu-nguoi",
                     self.lenh(self.an_id, self.cuong_id, ngay=10, gio_vao="07:00", gio_ra="17:00"))

    def test_17_lenh_khong_hop_le(self):
        for cau, sua in (("Cần nhập giờ vào hoặc giờ ra", {"gio_vao": None}), ("Chưa chọn công nhân nào", {"worker_ids": []}),
                         ("Bắt buộc ghi lý do khi chấm công thủ công", {"ly_do": " "}),
                         ("Không có công nhân id=999", {"worker_ids": [self.an_id, 999]}),
                         ("Mỗi lần chấm bù tối đa 100 người (đang chọn 101 người)", {"worker_ids": list(range(1, 102))})):
            self.tu_choi(cau, "POST", "/phien/nhieu-nguoi", {**self.lenh(self.an_id, gio_vao="07:00", gio_ra=None), **sua})


# ============================== 18-19. Ca dem trong bang cong, Viec can xu ly, Excel ==============================
class HomSauTest(B2Case):
    HOM_SAU = "(hôm sau)"

    def test_18_ngay_cong_ca_dem(self):
        self.phan(self.dem, D10)
        phep.them_phep(self.s, self.an, D10, "ve_som", "Đón con", self.admin, ATT, tu_gio=time(5), now=v(10, 8))
        phep.them_phep(self.s, self.an, D10, "di_muon", "Kẹt xe", self.to_truong(), ATT, den_gio=time(23), now=v(10, 8))
        self.quet(v(10, 21, 55), v(11, 0, 20), v(11, 0, 40), v(11, 6, 5))
        r = self.ngay(d=D10, now=v(11, 12))
        self.assertEqual([(p["vao"], p["vao_hom_sau"], p["ra"], p["ra_hom_sau"]) for p in r["phien"]],
                         [("21:55", False, "00:20", True), ("00:40", True, "06:05", True)])
        self.assertEqual([r[k] for k in ("gio_vao", "gio_vao_hom_sau", "gio_ra", "gio_ra_hom_sau", "ca")], ["21:55", False, "06:05", True, "Ca đêm"])
        self.assertEqual(r["ca_gio"], {"bat_dau": "22:00", "ket_thuc": "06:00", "qua_dem": True, "moc_hom_sau": "14:00"})
        self.assertEqual(([p["mo_ta"] for p in r["phep"]], [p["mo_ta"] for p in r["phep_cho_duyet"]]),
                         (["Về sớm từ 05:00 (hôm sau)"], ["Đi muộn đến 23:00"]))
        bang = next(x for x in bao_cao.bang_cong_ngay(self.s, D10, ATT, v(11, 12)) if x["ma"] == "CN001")
        self.assertEqual({k: bang[k] for k in ("gio_ra_hom_sau", "ca_gio", "phien")}, {k: r[k] for k in ("gio_ra_hom_sau", "ca_gio", "phien")})

    def test_18_ca_ngay_khong_co_hom_sau(self):
        phep.them_phep(self.s, self.an, D10, "ve_som", "Đón con", self.admin, ATT, tu_gio=time(16), now=v(10, 8))
        self.quet(v(10, 7), v(10, 16))
        r = self.ngay(d=D10, now=v(11, 12))
        self.assertEqual(r["ca_gio"], {"bat_dau": "07:00", "ket_thuc": "17:00", "qua_dem": False, "moc_hom_sau": None})
        self.assertEqual([r["gio_vao_hom_sau"], r["gio_ra_hom_sau"], *(p[k] for p in r["phien"] for k in ("vao_hom_sau", "ra_hom_sau"))], [False] * 4)
        self.assertNotIn(self.HOM_SAU, json.dumps([r, bao_cao.viec_can_xu_ly(self.s, ATT_VANG, v(12, 12))], ensure_ascii=False))

    def test_18_viec_can_xu_ly_cua_ca_dem(self):
        self.phan(self.dem, D9, D10)
        self.phan(self.dem, D10, worker=self.binh)
        phep.them_phep(self.s, self.an, D10, "ve_som", "Đón con", self.to_truong(), ATT, tu_gio=time(5), now=v(10, 8))
        phep.them_phep(self.s, self.binh, D10, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=v(10, 8))
        self.quet(v(11, 0, 30))
        self.quet(v(11, 0, 45), face_index=1)
        now = v(11, 12)
        danh_dau_thieu_gio_ra(self.s, ATT, now)
        self.s.expire_all()
        viec = {(x["ma"], x["loai"]): x for x in bao_cao.viec_can_xu_ly(self.s, ATT_VANG, now) if x["ngay"] == D10.isoformat()}
        thieu = viec["CN001", "thieu_gio_ra"]
        self.assertEqual((thieu["mo_ta"], thieu["phien_vao"], thieu["phien_vao_hom_sau"]),
                         ("Phiên vào 00:30 (hôm sau) chưa có giờ ra", "00:30", True))
        self.assertEqual(viec["CN001", "phep_cho_duyet"]["mo_ta"], "Về sớm từ 05:00 (hôm sau). Lý do: Đón con")
        self.assertEqual(viec["CN002", "nghi_phep_van_di_lam"]["mo_ta"], "Có phép nghỉ cả ngày, nhưng đã vào làm lúc 00:45 (hôm sau)")

    def test_19_excel(self):
        """CA15."""
        d = {n: date(2026, 11, n) for n in range(1, 31)}
        self.le(d[9], d[10])
        self.ngung(d[11])
        self.phep_tho(self.an, d[12], "nghi_ca_ngay")
        self.di(d[13], time(7), time(17))
        self.quet(v(10, 7), v(10, 17))
        self.phan(self.dem, d[17])
        self.quet(v(17, 21, 55), v(18, 6, 5))
        self.quet(v(12, 7), v(12, 17), face_index=1)
        data = bao_cao.bang_cong_thang(self.s, 2026, 11, ATT, v(20, 12))
        wb = load_workbook(io.BytesIO(bao_cao.excel_bang_cong_thang(data)))
        ws = wb["Bang cong"]
        dong = [list(r) for r in ws.iter_rows(min_row=2, values_only=True)]
        dau, an = dong[0], dong[1]
        self.assertEqual([an[2 + n] for n in (9, 10, 11, 12, 13, 16, 17, 18)], ["L", "9:00", "N", "P", "CT", None, "7:00", None])  # 16, 18/11: vang
        self.assertEqual([an[2 + n] for n in (8, 15, 20, 30)], [None] * 4)  # nghi tuan, hom nay, chua toi
        self.assertEqual(dau[-18:], ["Giờ làm đêm", "Ngày nghỉ lễ", "Ngày làm lễ", "Ngày ngừng việc", "Số ngày công", "Tổng giờ làm",
                                     "Số lần đi muộn", "Muộn không phép", "Muộn có phép", "Về sớm không phép", "Về sớm có phép",
                                     "Ngày nghỉ phép", "Ngày vắng", "Ngày thiếu giờ ra", "Giờ ra ngoài",
                                     "Giờ công tác", "Giờ phép tính công", "Công quy đổi"])
        self.assertEqual(an[-18:-12], ["7:00", 1, 1, 1, 3, "16:00"])
        self.assertEqual([[x for x in r if x is not None] for r in dong[-2:]], [[], [bao_cao.CHU_THICH_EXCEL]])
        self.assertEqual([r[0] for r in dong[1:-2]], ["CN001", "CN002"])
        ct = [dict(zip([c.value for c in wb["Chi tiet"][1]], r)) for r in wb["Chi tiet"].iter_rows(min_row=2, values_only=True)]
        cot = "Ngày", "Ca", "Giờ vào", "Giờ ra", "Làm đêm (phút)", "Trạng thái", "Ngày lễ"
        self.assertEqual([[x[k] for k in cot] for x in ct if x["Mã"] == "CN001"], [
            ["10/11/2026", "Ca hành chính", "07:00", "17:00", 0, "Đủ công", "Ngày lễ thử"],
            ["13/11/2026", "Ca hành chính", None, None, 0, "Công tác", None],
            ["17/11/2026", "Ca đêm", "21:55", "06:05 (hôm sau)", 420, "Đủ công", None]])

    def test_19_so_truy_van_khong_tang(self):
        def dem() -> int:
            return self.dem_truy_van(lambda s: bao_cao.excel_bang_cong_thang(bao_cao.bang_cong_thang(s, 2026, 11, ATT, v(20, 12))))[0]

        def them(w: Worker, *ngay: date) -> None:
            self.phan(self.dem, *ngay, worker=w)
            for d in ngay:
                them_phien(self.s, w, d, time(22), time(6), "Quên quét", self.admin, ATT, now=v(20, 12))
                self.phep_tho(w, d + timedelta(days=7), "ve_som", tu=time(2))
        self.le(D11)
        self.ngung(D12)
        them(self.an, D9)
        them(self.binh, D10)
        it = dem()
        for i in range(12):
            them(add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}"), D9, D10, D11, D12)
        self.assertEqual(dem(), it)


# ============================== 20-21. Luot khong co anh, man hinh cong ==============================
class LuotTest(ApiCase):
    def quet(self, *cac_luc, face_index: int = 0) -> list[int]:
        return [self.add_check(t, face_index=face_index)["id"] for t in cac_luc]

    def trung(self) -> dict[int, dict | None]:
        return {c["id"]: c["anh_trung_luot"] for c in self.goi("GET", "/luot", so_dong=100)["ds"]}

    def test_20_luot_trung_noi_ro_luot_co_anh(self):
        dau, lap, het_10_phut = self.quet(v(10, 19, 26), v(10, 19, 35, 59), v(10, 19, 36))
        khac_nguoi = self.quet(v(10, 19, 30), face_index=1)[0]
        la = self.quet(v(10, 19, 31), face_index=50)[0]                       # khong nhan ra: luon luu anh
        self.assertEqual(self.trung(), {dau: None, lap: {"id": dau, "gio": "19:26"}, het_10_phut: None, khac_nguoi: None, la: None})
        chi_tiet = self.goi("GET", f"/luot/{lap}")
        self.assertEqual((chi_tiet["anh"], chi_tiet["anh_trung_luot"]), (None, {"id": dau, "gio": "19:26"}))
        self.assertIsNotNone(self.goi("GET", f"/luot/{dau}")["anh"])
        self.assertEqual({c["id"]: c["anh_trung_luot"] for c in self.goi("GET", "/tong-quan")["luot_moi_nhat"]}, self.trung())
        self.assertEqual(self.goi("PATCH", f"/luot/{lap}/danh-gia", {"danh_gia": "dung"})["anh_trung_luot"], {"id": dau, "gio": "19:26"})

    def test_20_khac_ly_do_va_mat_anh_vi_ly_do_khac(self):
        sap_het, ngoai = self.quet(v(10, 16, 55), v(10, 17, 0, 1))            # sap_het_ca roi ngoai_gio_vao: hai ly do, deu luu anh
        with self.csdl() as s:
            s.get(PpeCheck, ngoai).image_path = None                          # mat anh vi ly do khac
            s.commit()
        self.assertEqual(self.trung(), {sap_het: None, ngoai: None})
        with self.csdl() as s:
            s.get(PpeCheck, sap_het).action_reason = NGOAI_GIO_VAO
            s.commit()
        self.assertEqual(self.trung()[ngoai], {"id": sap_het, "gio": "16:55"})

    def test_20_dung_dieu_kien_cua_luc_ghi(self):
        """So voi da_co_anh_gan_day tren 300 luot ngau nhien: cung dung, cung sai; tro dung luot co anh moi nhat."""
        r = random.Random(20261110)
        with self.csdl() as s:
            nguoi = [None, self.an_id, self.binh_id]
            ds = [PpeCheck(worker_id=r.choice(nguoi), checked_at=v(10, 19) + timedelta(seconds=60 * r.randrange(0, 90)), face_status="DA_NHAN_RA",
                           result="DAT", action=KHONG_GHI, action_reason=r.choice([NGOAI_GIO_VAO, SAP_HET_CA, "gia_mao", None]),
                           image_path="x.jpg" if r.random() < 0.3 else None) for _ in range(300)]
            s.add_all(ds)
            s.commit()
            trung = anh_trung_luot(s, ds)
            mong = {c.id for c in ds if c.image_path is None and c.worker_id is not None and c.action_reason in (NGOAI_GIO_VAO, SAP_HET_CA)
                    and da_co_anh_gan_day(s, c)}
            self.assertEqual(set(trung), mong)
            self.assertTrue(20 < len(mong) < 150, len(mong))
            for c_id, (goc_id, luc) in trung.items():
                c = s.get(PpeCheck, c_id)
                hop_le = [x for x in ds if x.image_path and x.worker_id == c.worker_id and x.action_reason == c.action_reason
                          and timedelta(0) <= c.checked_at - x.checked_at < timedelta(minutes=10)]
                self.assertEqual((goc_id, luc), max(((x.id, x.checked_at) for x in hop_le), key=lambda x: (x[1], x[0])))

    def test_20_danh_sach_them_nhieu_nhat_mot_truy_van(self):
        self.quet(v(10, 19, 26))
        khong_trung = self.dem_truy_van(self.trung)[0]
        self.quet(*(v(10, 19, 27 + i) for i in range(8)))
        self.quet(*(v(10, 19, 27 + i) for i in range(8)), face_index=1)
        so, trung = self.dem_truy_van(self.trung)
        self.assertEqual((so - khong_trung, sum(x is not None for x in trung.values())), (1, 15))

    def test_21_dong_phu_ca_hom_nay(self):
        self.goi("POST", "/phan-ca", {"worker_ids": [self.binh_id], "tu": iso(10), "den": iso(10), "shift_id": self.dem})

        def ev(t, face_index: int = 0) -> tuple:
            e = self.add_check(t, face_index=face_index)
            return e["hanh_dong"], e["ly_do_ghi"], e["thong_bao"], e["thong_bao_phu"], e.get("ca_hom_nay")
        ngay, dem = "Ca hôm nay: Ca hành chính 07:00–17:00", "Ca hôm nay: Ca đêm 22:00–06:00 (hôm sau)"
        self.assertEqual(ev(v(10, 5, 30)), (KHONG_GHI, NGOAI_GIO_VAO, "Chưa đến giờ vào ca (từ 06:00)", None, ngay))
        self.assertEqual(ev(v(10, 12), 1), (KHONG_GHI, NGOAI_GIO_VAO, "Chưa đến giờ vào ca (từ 21:00)", None, dem))
        self.assertEqual(ev(v(10, 19, 30)), (KHONG_GHI, NGOAI_GIO_VAO, "Đã hết giờ vào ca hôm nay", None, ngay))
        self.assertEqual((ev(v(10, 21, 30), 1)[0], ev(v(10, 16, 45), 2)[1:]), (GHI_VAO, (SAP_HET_CA, "Lê Văn Cường: sắp hết ca, chưa ghi giờ vào. "
                                                                                                    "Mời gặp cán bộ", None, None)))
        self.assertNotIn("ca_hom_nay", self.add_check(v(10, 16, 46), face_index=2))  # cac luot khac giu nguyen cac truong cu


if __name__ == "__main__":
    unittest.main()
