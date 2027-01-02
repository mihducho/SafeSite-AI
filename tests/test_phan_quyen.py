"""Test phan quyen DA2 (prompt_dai_tu/PROMPT_DA2_PHAN_QUYEN.md muc 6; DE_TAI_DO_AN.md muc 5).

Q1  Moi duong dan /api (tru /api/dang-nhap, /api/dang-xuat), /stream/gate, /docs, /openapi.json, /cu/... deu gan kiem
    tra quyen (danh dau tren ham dependency do app/quyen.py sinh ra).
Q2  Ma tran quyen trong app/quyen.py dung voi BAN CHEP doc lap cua bang muc 5; moi vai tro goi API dai dien -> 200 /
    403 dung ma tran (403: "Bạn không có quyền ...").
Q3  To truong chi thay to minh: cong nhan, bang cong ngay, luot kiem tra, phep, to doi.
Q4  To truong mo cong nhan to khac -> 403 "Công nhân này không thuộc tổ của bạn".
Q5  Bao ve: luot hom nay duoc; luot hom qua va bang cong -> 403.
Q6  Nhan su xem chi tiet mau khuon mat (co diem that, do net); ban chi huy -> 403 (VIEC_TREO muc 6).
Q7  Khoa tai khoan dang dang nhap -> yeu cau ke tiep 401.
Q8  Khoa / ha vai tro quan tri cuoi cung, tu khoa minh -> 400, du lieu khong doi.
Q9  Dat lai mat khau: mat khau tam dang nhap duoc, phai doi truoc khi dung tiep, doi xong mat khau tam het tac dung;
    nhat ky va log ung dung khong chua mat khau.
Q10 To truong them phep -> cho_duyet, ngay cong khong doi.
Q11 Nhan su duyet -> da_duyet, ngay cong tinh lai (vang -> nghi_phep), 1 dong nhat ky duyet_phep.
Q12 Tu choi khong ly do -> 400; co ly do -> tu_choi, ngay cong khong doi.
Q13 Quan tri them phep -> da_duyet ngay (hanh vi cu).
Q14 Viec can xu ly theo vai tro va to.
Q15 Migration 0003 len / xuong, admin -> quan_tri (SQLite; MariaDB khi co TEST_DATABASE_URL).
Q16 /api/toi tra vai tro, ten vai tro, danh sach quyen, to.
"""
import contextlib
import io
import logging
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import FAST_HASH, PASSWORD, TEST_DB, add_worker, ca_ca_ngay, co_dinh_gio, reset_db, vn  # noqa: E402
from fastapi.routing import APIRoute, APIWebSocketRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, inspect, select, text  # noqa: E402
from test_app import AppCase  # noqa: E402

from app import quyen  # noqa: E402
from app.db import Database, utcnow  # noqa: E402
from app.models import Gate, NhatKyChamCong, NhatKyHeThong, Team, User  # noqa: E402
from app.phien_ban_csdl import ha_cap, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import tai_khoan  # noqa: E402
from app.services.cham_cong import danh_dau_thieu_gio_ra, mui_gio, ngay_cong  # noqa: E402

QT, BCH, GS, TT, NS, BV = "quan_tri", "ban_chi_huy", "giam_sat_an_toan", "to_truong", "nhan_su", "bao_ve"
VAI_TRO = (QT, BCH, GS, TT, NS, BV)
CONG_KHAI = {"/api/dang-nhap", "/api/dang-xuat"}
KHONG_THUOC_TO = "Công nhân này không thuộc tổ của bạn"

# BAN CHEP DOC LAP bang muc 5 DE_TAI_DO_AN.md (khong doc tu app/quyen.py): ma quyen -> {vai tro: "co" / "to"}.
# "Xem" (ban chi huy, chung chi) = co quyen xem; "Lượt hôm nay" (bao ve) la ma rieng luot.xem_hom_nay; dong "Cau hinh
# ... tai khoan" tach 3 ma; "Bao cao" tach cham cong / an toan (giam sat: "Có (an toàn)").
MA_TRAN_MUC_5 = {
    "cong_nhan.xem": {QT: "co", BCH: "co", GS: "co", TT: "to", NS: "co"},
    "cong_nhan.sua": {QT: "co", NS: "co"},
    "mau_mat.quan_ly": {QT: "co", NS: "co"},
    "chung_chi.xem": {QT: "co", BCH: "co", GS: "co", TT: "to", NS: "co"},
    "chung_chi.sua": {QT: "co", GS: "co", NS: "co"},
    "suc_khoe.chi_tiet": {QT: "co", NS: "co"},
    "dieu_kien.xem": {QT: "co", BCH: "co", GS: "co", TT: "to", NS: "co", BV: "co"},
    "cham_cong.xem": {QT: "co", BCH: "co", TT: "to", NS: "co"},
    "luot.xem_hom_nay": {BV: "co"},
    "cham_cong.sua": {QT: "co", NS: "co"},
    "phep.de_nghi": {QT: "co", TT: "to", NS: "co"},
    "tang_ca.de_nghi": {QT: "co", TT: "to", NS: "co"},
    "phep.duyet": {QT: "co", BCH: "co", NS: "co"},
    "tang_ca.duyet": {QT: "co", BCH: "co"},
    "phan_ca.sua": {QT: "co", TT: "to", NS: "co"},
    "cau_hinh.sua": {QT: "co"},
    "tai_khoan.quan_ly": {QT: "co"},
    "nhat_ky_he_thong.xem": {QT: "co"},
    "man_hinh_cong.xem": {QT: "co", BCH: "co", GS: "co", TT: "co", NS: "co", BV: "co"},
    "giam_sat.xem": {QT: "co", BCH: "co", GS: "co"},
    "vi_pham.xem": {QT: "co", BCH: "co", GS: "co", TT: "to"},
    "vi_pham.xac_minh": {QT: "co", GS: "co"},
    "luot.danh_gia": {QT: "co", NS: "co", BV: "co"},
    "bao_cao.xem": {QT: "co", BCH: "co", TT: "to", NS: "co"},
    "bao_cao.an_toan": {QT: "co", BCH: "co", GS: "co", TT: "to", NS: "co"},
}


def cac_duong_dan(routes) -> list:
    """Moi duong dan cua ung dung (FastAPI moi boc router da include trong _IncludedRouter: di vao original_router)."""
    out = []
    for r in routes:
        if hasattr(r, "original_router"):
            out += cac_duong_dan(r.original_router.routes)
        else:
            out.append(r)
    return out


def cac_ham_dependency(dependant) -> list:
    """Moi ham dependency (ke ca long nhau) cua 1 duong dan."""
    out = []
    for d in dependant.dependencies:
        out.append(d.call)
        out += cac_ham_dependency(d)
    return out


def ngay_lam_gan_nhat(hom_nay):
    """Ngay lam viec gan nhat TRUOC hom nay (bo chu nhat - ngay nghi tuan cua test)."""
    d = hom_nay - timedelta(days=1)
    while d.weekday() == 6:
        d -= timedelta(days=1)
    return d


class PhanQuyenCase(AppCase):
    """2 to: to 1 (Bình, to truong tt), to 2 (Cường). An (khong to) tu AppCase. Moi vai tro 1 tai khoan."""

    def setUp(self):
        super().setUp()
        with self.app.state.db.session() as s:
            t1, t2 = Team(name="Tổ cốp pha"), Team(name="Tổ cốt thép")
            s.add_all([t1, t2, Gate(name="Cổng test", camera_source="0", zone=[[0, 0], [1, 0], [1, 1], [0, 1]],
                                    rotate=0)])
            s.commit()
            self.t1, self.t2 = t1.id, t2.id
            self.binh_id = add_worker(s, "CN002", "Trần Văn Bình", face_index=1, team_id=t1.id).id
            self.cuong_id = add_worker(s, "CN003", "Lê Văn Cường", face_index=2, team_id=t2.id).id
            self.ids = {}
            for vt in VAI_TRO:
                u = User(username=vt, password_hash=FAST_HASH, full_name=f"Người {vt}", role=vt, is_active=True,
                         team_id=t1.id if vt == TT else None)
                s.add(u)
                s.commit()
                self.ids[vt] = u.id
        self.tz = mui_gio(self.app.state.settings["attendance"])
        self.hom_nay = ngay_cong(utcnow(), self.tz)

    def dang_nhap(self, username: str, password: str = PASSWORD, client: TestClient | None = None) -> dict:
        r = (client or self.client).post("/api/dang-nhap", json={"username": username, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def them_phep(self, worker_id: int, ngay, ly_do: str = "Việc gia đình") -> dict:
        r = self.client.post("/api/phep", json={"worker_id": worker_id, "ngay": ngay.isoformat(), "loai": "nghi_ca_ngay",
                                                "ly_do": ly_do})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()

    def trang_thai_ngay(self, worker_id: int, ngay) -> str:
        r = self.client.get(f"/api/bang-cong/cong-nhan/{worker_id}/{ngay.isoformat()}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["trang_thai_ngay"]


class RouteCoverageTest(PhanQuyenCase):
    def test_q1_moi_duong_dan_deu_gan_quyen(self):
        thieu, da_xet = [], 0
        for route in cac_duong_dan(self.app.routes):
            if isinstance(route, APIRoute):
                p = route.path
                if p in CONG_KHAI:
                    continue
                calls = cac_ham_dependency(route.dependant)
                if p.startswith("/api") or p == "/stream/gate":
                    da_xet += 1
                    if not any(hasattr(c, "ma_quyen") for c in calls):
                        thieu.append(p)
                elif p in ("/docs", "/openapi.json"):
                    da_xet += 1
                    if not any(getattr(c, "__name__", "") == "docs_page" for c in calls):
                        thieu.append(p)
                elif p.startswith("/cu/") and p not in ("/cu/login", "/cu/logout"):
                    da_xet += 1
                    if not any(getattr(c, "__name__", "") == "quan_tri_page" for c in calls):
                        thieu.append(p)
            elif isinstance(route, APIWebSocketRoute):
                self.assertEqual(route.path, "/ws/events")  # kiem tra quyen trong ham (test_q2_websocket)
        self.assertEqual(thieu, [])
        self.assertGreater(da_xet, 60)

    def test_q1_ma_quyen_tren_duong_dan_deu_co_trong_ma_tran(self):
        for route in cac_duong_dan(self.app.routes):
            if isinstance(route, APIRoute):
                for c in cac_ham_dependency(route.dependant):
                    for ma in getattr(c, "ma_quyen", ()):
                        self.assertIn(ma, quyen.QUYEN, route.path)


class MaTranTest(PhanQuyenCase):
    def test_q2_ma_tran_code_dung_muc_5(self):
        code = {ma: {vt: ("co" if m == quyen.CO else "to") for vt, m in muc.items()}
                for ma, _mo_ta, _dong, muc in quyen.MA_TRAN}
        self.assertEqual(code, MA_TRAN_MUC_5)
        self.assertEqual(list(quyen.VAI_TRO), list(VAI_TRO))
        self.assertEqual(quyen.vai_tro(User(role="admin")), QT)  # gia tri cu van la quan tri

    # (phuong thuc, duong dan, body, ma quyen theo muc 5 - co MOT trong cac ma la duoc)
    def api_dai_dien(self) -> list:
        h = self.hom_nay.isoformat()
        return [
            ("GET", "/api/cong-nhan", None, ("cong_nhan.xem",)),
            ("GET", "/api/to-doi", None, ("cong_nhan.xem",)),
            ("POST", "/api/to-doi", {"name": "Tổ mới {vt}"}, ("cong_nhan.sua",)),
            ("POST", "/api/cong-nhan", {"code": "X{vt}", "full_name": "Người mới"}, ("cong_nhan.sua",)),
            ("GET", "/api/dong-y/noi-dung", None, ("mau_mat.quan_ly",)),
            ("GET", f"/api/cong-nhan/{self.binh_id}/mau-mat", None, ("mau_mat.quan_ly",)),
            ("GET", "/api/bang-cong", None, ("cham_cong.xem",)),
            ("GET", "/api/bang-cong/thang", None, ("cham_cong.xem",)),
            ("GET", f"/api/bang-cong/cong-nhan/{self.binh_id}/{h}", None, ("cham_cong.xem",)),
            ("GET", "/api/bang-cong/thang/excel", None, ("bao_cao.xem",)),
            ("GET", "/api/tong-quan", None, ("cham_cong.xem", "chung_chi.xem")),  # DA3 duoc duyet: mo cho GS
            ("GET", "/api/luot", None, ("cham_cong.xem", "luot.xem_hom_nay")),
            ("PATCH", "/api/luot/999999/danh-gia", {"danh_gia": "dung"}, ("luot.danh_gia",)),
            ("POST", "/api/cham-cong-thu-cong", {}, ("cham_cong.sua",)),
            ("POST", "/api/phien", {}, ("cham_cong.sua",)),
            ("POST", "/api/viec-can-xu-ly/xac-nhan-khong-phep", {}, ("cham_cong.sua",)),
            ("GET", "/api/viec-can-xu-ly", None, ("cham_cong.sua", "phep.de_nghi", "phep.duyet", "chung_chi.xem")),
            ("GET", "/api/phep", None, ("cham_cong.xem", "phep.duyet")),
            ("POST", "/api/phep", {}, ("phep.de_nghi",)),
            ("POST", "/api/phep/999999/duyet", None, ("phep.duyet",)),
            ("POST", "/api/phep/999999/tu-choi", {"ly_do": "x"}, ("phep.duyet",)),
            ("GET", "/api/ca-lam", None, ("cham_cong.xem", "cau_hinh.sua")),
            ("PATCH", "/api/ca-lam", {}, ("cau_hinh.sua",)),
            ("GET", "/api/cong", None, ("cau_hinh.sua",)),
            ("GET", "/api/cong/trang-thai", None, ("man_hinh_cong.xem",)),
            ("GET", "/api/tai-khoan", None, ("tai_khoan.quan_ly",)),
            ("GET", "/api/nhat-ky-he-thong", None, ("nhat_ky_he_thong.xem",)),
            ("GET", "/api/toi", None, ()),
            # DA7 buoc 3 (app/routers/ca.py va 3 API nhieu ngay / nhieu nguoi)
            ("GET", "/api/ca", None, ("cham_cong.xem", "cau_hinh.sua", "phan_ca.sua")),
            ("POST", "/api/ca", {}, ("cau_hinh.sua",)),
            ("PATCH", "/api/ca/999999", {}, ("cau_hinh.sua",)),
            ("POST", "/api/ca/999999/ngung", None, ("cau_hinh.sua",)),
            ("POST", "/api/ca/999999/dung-lai", None, ("cau_hinh.sua",)),
            ("POST", "/api/to-doi/999999/ca-mac-dinh", {}, ("cong_nhan.sua",)),
            ("GET", "/api/phan-ca", None, ("phan_ca.sua", "cham_cong.xem")),
            ("POST", "/api/phan-ca", {}, ("phan_ca.sua",)),
            ("POST", "/api/phan-ca/xoa", {}, ("phan_ca.sua",)),
            ("GET", "/api/ngay-le", None, ("cham_cong.xem", "cau_hinh.sua")),
            ("POST", "/api/ngay-le", {}, ("cau_hinh.sua",)),
            ("POST", "/api/ngay-le/tao-san", {}, ("cau_hinh.sua",)),
            ("DELETE", "/api/ngay-le/999999", None, ("cau_hinh.sua",)),
            ("GET", "/api/ngay-ngung-viec", None, ("cham_cong.xem", "cau_hinh.sua")),
            ("POST", "/api/ngay-ngung-viec", {}, ("cham_cong.sua",)),
            ("DELETE", "/api/ngay-ngung-viec/999999", None, ("cham_cong.sua",)),
            ("POST", "/api/phep/nhieu-ngay", {}, ("phep.de_nghi",)),
            ("POST", "/api/phep/nhieu", {}, ("phep.de_nghi", "phep.duyet")),
            ("POST", "/api/phien/nhieu-nguoi", {}, ("cham_cong.sua",)),
        ]

    def test_q2_moi_vai_tro_goi_api_dai_dien_dung_ma_tran(self):
        for vt in (*VAI_TRO, "admin"):
            self.dang_nhap(vt)
            muc = MA_TRAN_MUC_5
            for method, path, body, ma in self.api_dai_dien():
                duoc = not ma or any((QT if vt == "admin" else vt) in muc[m] for m in ma)
                if isinstance(body, dict):
                    body = {k: v.format(vt=vt) if isinstance(v, str) else v for k, v in body.items()}
                with self.subTest(vai_tro=vt, api=f"{method} {path}"):
                    r = self.client.request(method, path, json=body)
                    if duoc:
                        self.assertNotIn(r.status_code, (401, 403), r.text)
                        if method == "GET" and "999999" not in path:
                            self.assertEqual(r.status_code, 200, r.text)
                    else:
                        self.assertEqual(r.status_code, 403, r.text)
                        self.assertTrue(r.json()["detail"].startswith("Bạn không có quyền "), r.text)
            self.client.post("/api/dang-xuat")

    def test_q2_websocket_va_luong_hinh(self):
        for vt in VAI_TRO:  # moi vai tro deu xem man hinh cong
            self.dang_nhap(vt)
            with self.subTest(vai_tro=vt):
                with self.client.websocket_connect("/ws/events") as ws:
                    self.assertEqual(ws.receive_json()["loai"], "trang_thai")
                self.assertEqual(self.client.get("/stream/gate?so_khung=1").status_code, 200)

    def test_q2_giao_dien_cu_va_docs_chi_quan_tri(self):
        self.dang_nhap(NS)
        for path in ("/cu/", "/cu/cong-nhan", "/docs", "/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)
        self.dang_nhap(QT)
        for path in ("/cu/", "/docs", "/openapi.json"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)


class ToTruongTest(PhanQuyenCase):
    def test_q3_to_truong_chi_thay_to_minh(self):
        self.ca_ca_ngay()
        # Co dinh 10:00 hom nay: luot "truoc 3 phut" luon cung ngay voi Tong quan, ke ca khi chay 00:00-00:03
        # (truoc day luot cua Binh roi sang hom qua -> (1, 0, 0); docs/VIEC_TREO.md muc 8)
        now = co_dinh_gio(self, self.hom_nay)
        self.add_check(now - timedelta(minutes=3), face_index=1)  # Bình (tổ 1)
        self.add_check(now - timedelta(minutes=2), face_index=2)  # Cường (tổ 2)
        self.login()
        d = ngay_lam_gan_nhat(self.hom_nay)
        p_binh, p_cuong = self.them_phep(self.binh_id, d)["id"], self.them_phep(self.cuong_id, d)["id"]
        self.assertEqual(len(self.client.get("/api/luot").json()["ds"]), 2)
        self.dang_nhap(TT)
        ma = lambda ds: sorted(x["code"] for x in ds)  # noqa: E731
        self.assertEqual(ma(self.client.get("/api/cong-nhan").json()["ds"]), ["CN002"])
        self.assertEqual(ma(self.client.get("/api/cong-nhan", params={"to_doi": self.t2}).json()["ds"]), ["CN002"])
        self.assertEqual([t["id"] for t in self.client.get("/api/to-doi").json()["ds"]], [self.t1])
        ds = self.client.get("/api/bang-cong").json()["ds"]
        self.assertEqual([x["ma"] for x in ds], ["CN002"])
        ds = self.client.get("/api/bang-cong", params={"to_doi": self.t2}).json()["ds"]
        self.assertEqual([x["ma"] for x in ds], ["CN002"])
        thang = self.client.get("/api/bang-cong/thang").json()["ds"]
        self.assertEqual([x["ma"] for x in thang], ["CN002"])
        luot = self.client.get("/api/luot").json()
        self.assertEqual([x["cong_nhan"]["ma"] for x in luot["ds"]], ["CN002"])
        self.assertEqual([p["id"] for p in self.client.get("/api/phep", params={"ngay": d.isoformat()}).json()["ds"]],
                         [p_binh])
        tq = self.client.get("/api/tong-quan").json()
        self.assertEqual((tq["so_cong_nhan"], tq["da_vao"], tq["so_luot"]), (1, 1, 1))
        self.assertNotIn(p_cuong, [p["id"] for p in self.client.get("/api/phep").json()["ds"]])

    def test_q4_to_truong_mo_cong_nhan_to_khac_bi_403(self):
        self.ca_ca_ngay()
        c = self.add_check(utcnow() - timedelta(minutes=1), face_index=2)  # luot cua Cường
        self.dang_nhap(TT)
        h = self.hom_nay.isoformat()
        for method, path, body in (
                ("GET", f"/api/cong-nhan/{self.cuong_id}", None),
                ("GET", f"/api/cong-nhan/{self.cuong_id}/bang-cong", None),
                ("GET", f"/api/bang-cong/cong-nhan/{self.cuong_id}/{h}", None),
                ("GET", "/api/phep", {"worker_id": self.cuong_id}),
                ("POST", "/api/phep", {"worker_id": self.cuong_id, "ngay": h, "loai": "nghi_ca_ngay", "ly_do": "x"})):
            with self.subTest(api=f"{method} {path}"):
                r = (self.client.get(path, params=body) if method == "GET" else self.client.post(path, json=body))
                self.assertEqual(r.status_code, 403, r.text)
                self.assertEqual(r.json()["detail"], KHONG_THUOC_TO)
        r = self.client.get(f"/api/luot/{c['id']}")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.binh_id}").status_code, 200)


class BaoVeVaMauMatTest(PhanQuyenCase):
    def test_q5_bao_ve_chi_luot_hom_nay(self):
        self.ca_ca_ngay()
        now = co_dinh_gio(self, self.hom_nay)  # 10:00 hom nay: luot "truoc 1 phut" khong roi sang hom qua khi chay 00:00-00:01
        hom_nay = self.add_check(now - timedelta(minutes=1), face_index=1)
        hom_qua = self.add_check(now - timedelta(days=1), face_index=2)
        self.dang_nhap(BV)
        r = self.client.get("/api/luot")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([x["id"] for x in r.json()["ds"]], [hom_nay["id"]])
        self.assertEqual(self.client.get("/api/luot", params={"ngay": self.hom_nay.isoformat()}).status_code, 200)
        self.assertEqual(self.client.get(f"/api/luot/{hom_nay['id']}").status_code, 200)
        r = self.client.get("/api/luot", params={"ngay": (self.hom_nay - timedelta(days=1)).isoformat()})
        self.assertEqual((r.status_code, r.json()["detail"]), (403, "Bạn chỉ được xem lượt kiểm tra hôm nay"))
        self.assertEqual(self.client.get(f"/api/luot/{hom_qua['id']}").status_code, 403)
        self.assertEqual(self.client.get(f"/api/luot/{hom_qua['id']}/anh").status_code, 403)
        for path in ("/api/bang-cong", "/api/bang-cong/thang", "/api/cong-nhan", "/api/tong-quan"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)
        r = self.client.patch(f"/api/luot/{hom_nay['id']}/danh-gia", json={"danh_gia": "dung"})
        self.assertEqual(r.status_code, 200, r.text)  # bao ve danh gia luot dung / bao nham

    def test_q6_chi_tiet_mau_mat_nhan_su_duoc_ban_chi_huy_khong(self):
        path = f"/api/cong-nhan/{self.binh_id}/mau-mat"
        self.dang_nhap(NS)
        r = self.client.get(path)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["ds"])
        self.assertTrue(all("diem_that" in m and "do_net" in m for m in r.json()["ds"]))
        self.dang_nhap(BCH)
        r = self.client.get(path)
        self.assertEqual(r.status_code, 403)
        self.assertNotIn("diem_that", r.text)
        w = self.client.get(f"/api/cong-nhan/{self.binh_id}").json()  # ban chi huy xem cong nhan: khong co diem mau
        self.assertNotIn("diem_that", w)
        self.assertNotIn("do_net", w)
        mau = self.client.get(f"/api/mau-mat/1/anh")
        self.assertEqual(mau.status_code, 403)


class TaiKhoanTest(PhanQuyenCase):
    def test_q7_khoa_khi_dang_dang_nhap_thi_yeu_cau_ke_tiep_401(self):
        tt = TestClient(self.app)
        self.dang_nhap(TT, client=tt)
        self.assertEqual(tt.get("/api/cong-nhan").status_code, 200)
        self.login()
        r = self.client.post(f"/api/tai-khoan/{self.ids[TT]}/khoa")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()["hoat_dong"])
        self.assertEqual(tt.get("/api/cong-nhan").status_code, 401)
        self.assertEqual(tt.get("/api/toi").status_code, 401)
        r = tt.post("/api/dang-nhap", json={"username": TT, "password": PASSWORD})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.client.post(f"/api/tai-khoan/{self.ids[TT]}/mo-khoa").status_code, 200)
        self.dang_nhap(TT, client=tt)

    def dem_nhat_ky(self) -> int:
        with self.app.state.db.session() as s:
            return s.scalar(select(func.count(NhatKyHeThong.id)))

    def test_q8_khoa_ha_vai_tro_quan_tri_cuoi_cung_va_tu_khoa(self):
        self.dang_nhap(QT)
        self.assertEqual(self.client.post(f"/api/tai-khoan/{self.admin_id}/khoa").status_code, 200)  # con quan_tri
        n = self.dem_nhat_ky()
        for method, path, body, cau in (
                ("POST", f"/api/tai-khoan/{self.ids[QT]}/khoa", None, "Không tự khoá tài khoản của chính mình"),
                ("PATCH", f"/api/tai-khoan/{self.ids[QT]}", {"vai_tro": NS}, "quản trị cuối cùng")):
            with self.subTest(path=path):
                r = self.client.request(method, path, json=body)
                self.assertEqual(r.status_code, 400, r.text)
                self.assertIn(cau, r.json()["detail"])
        with self.app.state.db.session() as s:
            u = s.get(User, self.ids[QT])
            self.assertEqual((u.role, u.is_active), (QT, True))
            # khoa quan tri cuoi cung (nguoi lam khac): goi thang service vi qua API chi quan tri moi khoa duoc
            with self.assertRaises(tai_khoan.TaiKhoanError) as cm:
                tai_khoan.khoa_tai_khoan(s, s.get(User, self.ids[NS]), u)
            self.assertIn("quản trị cuối cùng", str(cm.exception))
            s.rollback()
            self.assertTrue(s.get(User, self.ids[QT]).is_active)
        self.assertEqual(self.dem_nhat_ky(), n)

    def test_q8_tai_khoan_khong_hop_le(self):
        self.login()
        for body, cau in (({"username": NS, "full_name": "Trùng", "vai_tro": NS}, "đã có"),
                          ({"username": "tt2", "full_name": "Tổ trưởng 2", "vai_tro": TT}, "phải gắn với một tổ")):
            with self.subTest(body=body):
                r = self.client.post("/api/tai-khoan", json=body)
                self.assertEqual(r.status_code, 400, r.text)
                self.assertIn(cau, r.json()["detail"])
        r = self.client.post("/api/tai-khoan", json={"username": "tt2", "full_name": "Tổ trưởng 2", "vai_tro": TT,
                                                     "team_id": self.t2, "zalo_chat_id": "123456"})
        self.assertEqual(r.status_code, 201, r.text)
        tk = r.json()["tai_khoan"]
        self.assertEqual((tk["vai_tro"], tk["ten_to"], tk["phai_doi_mat_khau"]), (TT, "Tổ cốt thép", True))
        self.assertGreaterEqual(len(r.json()["mat_khau_tam"]), 8)
        self.assertNotIn("password", str(self.client.get("/api/tai-khoan").json()))
        r = self.client.patch(f"/api/tai-khoan/{tk['id']}", json={"vai_tro": GS})  # bo vai tro to truong -> bo to
        self.assertEqual((r.json()["vai_tro"], r.json()["team_id"]), (GS, None))
        hanh_dong = [n["hanh_dong"] for n in self.client.get("/api/nhat-ky-he-thong").json()["ds"]]
        self.assertEqual(hanh_dong, ["sua_tai_khoan", "doi_vai_tro", "tao_tai_khoan"])

    def test_q9_dat_lai_mat_khau(self):
        bat = logging.getLogger()
        ghi = []

        class Bat(logging.Handler):
            def emit(self, record):
                ghi.append(record.getMessage())

        h = Bat(level=logging.DEBUG)
        muc_cu = bat.level
        bat.addHandler(h)
        bat.setLevel(logging.DEBUG)
        self.addCleanup(bat.removeHandler, h)
        self.addCleanup(bat.setLevel, muc_cu)

        self.login()
        r = self.client.post(f"/api/tai-khoan/{self.ids[TT]}/dat-lai-mat-khau")
        self.assertEqual(r.status_code, 200, r.text)
        tam = r.json()["mat_khau_tam"]
        self.assertTrue(r.json()["tai_khoan"]["phai_doi_mat_khau"])
        tt = TestClient(self.app)
        r = tt.post("/api/dang-nhap", json={"username": TT, "password": PASSWORD})
        self.assertEqual(r.status_code, 401)  # mat khau cu het tac dung
        toi = self.dang_nhap(TT, tam, client=tt)
        self.assertTrue(toi["phai_doi_mat_khau"])
        r = tt.get("/api/cong-nhan")
        self.assertEqual((r.status_code, r.json()["detail"]), (403, "Bạn cần đổi mật khẩu trước khi tiếp tục"))
        with self.assertRaises(Exception):
            with tt.websocket_connect("/ws/events") as ws:
                ws.receive_json()
        self.assertEqual(tt.get("/api/toi").status_code, 200)
        self.assertEqual(tt.get("/api/cau-hinh-web").status_code, 200)
        moi = "Mat-khau-moi-2026"
        for body, cau in (({"mat_khau_cu": "sai", "mat_khau_moi": moi}, "không đúng"),
                          ({"mat_khau_cu": tam, "mat_khau_moi": "ngan"}, "ít nhất 8"),
                          ({"mat_khau_cu": tam, "mat_khau_moi": tam}, "phải khác")):
            with self.subTest(body=body["mat_khau_moi"]):
                r = tt.post("/api/toi/doi-mat-khau", json=body)
                self.assertEqual(r.status_code, 400, r.text)
                self.assertIn(cau, r.json()["detail"])
        r = tt.post("/api/toi/doi-mat-khau", json={"mat_khau_cu": tam, "mat_khau_moi": moi})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()["phai_doi_mat_khau"])
        self.assertEqual(tt.get("/api/cong-nhan").status_code, 200)
        tt.post("/api/dang-xuat")
        self.assertEqual(tt.post("/api/dang-nhap", json={"username": TT, "password": tam}).status_code, 401)
        self.dang_nhap(TT, moi, client=tt)
        with self.app.state.db.session() as s:
            u = s.get(User, self.ids[TT])
            self.assertIsNotNone(u.doi_mat_khau_luc)
            nk = s.scalars(select(NhatKyHeThong)).all()
            self.assertEqual([n.hanh_dong for n in nk], ["dat_lai_mat_khau", "doi_mat_khau"])
            for n in nk:
                for mk in (tam, moi, PASSWORD):
                    self.assertNotIn(mk, f"{n.gia_tri_cu} {n.gia_tri_moi}")
        for dong in ghi:
            for mk in (tam, moi):
                self.assertNotIn(mk, dong)

    def test_q8_sua_ca_va_cong_ghi_nhat_ky_he_thong(self):
        self.login()
        r = self.client.patch("/api/ca-lam", json={"grace_minutes": 10})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.client.patch("/api/cong", json={"name": "Cổng chính mới", "khoi_dong_lai": False})
        self.assertEqual(r.status_code, 200, r.text)
        ds = self.client.get("/api/nhat-ky-he-thong").json()["ds"]
        self.assertEqual([n["hanh_dong"] for n in ds], ["sua_cau_hinh_cong", "sua_ca"])
        self.assertIn("Ân hạn (phút): 10", ds[1]["gia_tri_moi"])
        self.assertIn("Tên cổng: Cổng chính mới", ds[0]["gia_tri_moi"])
        loc = self.client.get("/api/nhat-ky-he-thong", params={"hanh_dong": "sua_ca"}).json()
        self.assertEqual(loc["tong"], 1)
        loc = self.client.get("/api/nhat-ky-he-thong", params={"tu": self.hom_nay.isoformat(),
                                                                "den": self.hom_nay.isoformat()}).json()
        self.assertEqual(loc["tong"], 2)


class PhepCoDuyetTest(PhanQuyenCase):
    def setUp(self):
        super().setUp()
        self.ngay = ngay_lam_gan_nhat(self.hom_nay)

    def dem_nhat_ky_phep(self, phep_id: int, hanh_dong: str) -> int:
        with self.app.state.db.session() as s:
            return s.scalar(select(func.count(NhatKyChamCong.id)).where(NhatKyChamCong.phep_id == phep_id,
                                                                        NhatKyChamCong.hanh_dong == hanh_dong))

    def test_q10_q11_to_truong_de_nghi_nhan_su_duyet(self):
        self.dang_nhap(TT)
        self.assertEqual(self.trang_thai_ngay(self.binh_id, self.ngay), "vang")
        p = self.them_phep(self.binh_id, self.ngay)
        self.assertEqual((p["trang_thai"], p["ten_trang_thai"]), ("cho_duyet", "Chờ duyệt"))
        self.assertIsNone(p["nguoi_duyet"])
        self.assertEqual(self.trang_thai_ngay(self.binh_id, self.ngay), "vang")
        chi_tiet = self.client.get(f"/api/bang-cong/cong-nhan/{self.binh_id}/{self.ngay.isoformat()}").json()
        self.assertEqual(([x["id"] for x in chi_tiet["phep_cho_duyet"]], chi_tiet["phep"]), ([p["id"]], []))
        r = self.client.post(f"/api/phep/{p['id']}/duyet")  # to truong khong duyet duoc
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.dem_nhat_ky_phep(p["id"], "duyet_phep"), 0)

        self.dang_nhap(NS)
        cho = self.client.get("/api/phep", params={"trang_thai": "cho_duyet"}).json()["ds"]
        self.assertEqual([x["id"] for x in cho], [p["id"]])
        r = self.client.post(f"/api/phep/{p['id']}/duyet")
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        self.assertEqual((d["trang_thai"], d["nguoi_duyet"]), ("da_duyet", self.ids[NS]))
        self.assertIsNotNone(d["thoi_diem_duyet"])
        self.assertEqual(self.trang_thai_ngay(self.binh_id, self.ngay), "nghi_phep")
        self.assertEqual(self.dem_nhat_ky_phep(p["id"], "duyet_phep"), 1)
        r = self.client.post(f"/api/phep/{p['id']}/duyet")  # duyet lan 2 -> 400
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.dem_nhat_ky_phep(p["id"], "duyet_phep"), 1)
        self.assertEqual(self.client.get("/api/phep", params={"trang_thai": "cho_duyet"}).json()["ds"], [])

    def test_q12_tu_choi_bat_buoc_ly_do(self):
        self.dang_nhap(TT)
        p = self.them_phep(self.binh_id, self.ngay)
        self.dang_nhap(BCH)
        for body in (None, {}, {"ly_do": "  "}):
            with self.subTest(body=body):
                r = self.client.post(f"/api/phep/{p['id']}/tu-choi", json=body)
                self.assertEqual(r.status_code, 400, r.text)
                self.assertEqual(r.json()["detail"], "Bắt buộc ghi lý do khi từ chối phép")
        r = self.client.post(f"/api/phep/{p['id']}/tu-choi", json={"ly_do": "Đang cao điểm đổ bê tông"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["trang_thai"], r.json()["ly_do_tu_choi"]), ("tu_choi", "Đang cao điểm đổ bê tông"))
        self.assertEqual(self.trang_thai_ngay(self.binh_id, self.ngay), "vang")
        self.assertEqual(self.dem_nhat_ky_phep(p["id"], "tu_choi_phep"), 1)
        self.assertEqual(self.client.post(f"/api/phep/{p['id']}/duyet").status_code, 400)  # da tu choi

    def test_q12_to_truong_chi_huy_phep_cho_duyet(self):
        self.dang_nhap(TT)
        p = self.them_phep(self.binh_id, self.ngay)
        r = self.client.post(f"/api/phep/{p['id']}/huy", json={"ly_do": "Nhầm ngày"})
        self.assertEqual((r.status_code, r.json()["trang_thai"]), (200, "huy"))
        p2 = self.them_phep(self.binh_id, self.ngay)
        self.dang_nhap(NS)
        self.assertEqual(self.client.post(f"/api/phep/{p2['id']}/duyet").status_code, 200)
        self.dang_nhap(TT)
        r = self.client.post(f"/api/phep/{p2['id']}/huy", json={"ly_do": "Đi làm lại"})
        self.assertEqual(r.status_code, 403)  # phep da duyet: ban chi huy / nhan su huy
        self.dang_nhap(NS)
        r = self.client.post(f"/api/phep/{p2['id']}/huy", json={"ly_do": "Đi làm lại"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.trang_thai_ngay(self.binh_id, self.ngay), "vang")

    def test_q13_quan_tri_them_phep_duyet_ngay(self):
        for vt in ("admin", NS):
            with self.subTest(vai_tro=vt):
                self.dang_nhap(vt)
                w = self.binh_id if vt == "admin" else self.cuong_id
                p = self.them_phep(w, self.ngay)
                self.assertEqual(p["trang_thai"], "da_duyet")
                self.assertEqual(p["nguoi_duyet"], self.admin_id if vt == "admin" else self.ids[NS])
                self.assertEqual(self.trang_thai_ngay(w, self.ngay), "nghi_phep")
                self.assertEqual(self.dem_nhat_ky_phep(p["id"], "duyet_phep"), 0)  # them_phep: 1 dong them_phep
                self.assertEqual(self.dem_nhat_ky_phep(p["id"], "them_phep"), 1)


class ViecCanXuLyTest(PhanQuyenCase):
    def test_q14_viec_can_xu_ly_theo_vai_tro(self):
        # 06/10/2026 (thu ba): Bình, Cường vào 08:00 (muộn 55 phút), ra 17:00; 07/10: vào 07:00, không ra -> thiếu giờ ra
        for f in (1, 2):
            self.add_check(vn(6, 8, 0), face_index=f)
            self.add_check(vn(6, 17, 0), face_index=f)
            self.add_check(vn(7, 7, 0), face_index=f)
        with self.app.state.db.session() as s:
            self.assertEqual(danh_dau_thieu_gio_ra(s, self.app.state.settings["attendance"], vn(8, 9, 0)), 2)
            tt2 = User(username="tt2", password_hash=FAST_HASH, full_name="Tổ trưởng 2", role=TT, is_active=True,
                       team_id=self.t2)
            s.add(tt2)
            s.commit()
        ngay = ngay_lam_gan_nhat(self.hom_nay)
        self.dang_nhap(TT)
        p1 = self.them_phep(self.binh_id, ngay)
        self.dang_nhap("tt2")
        p2 = self.them_phep(self.cuong_id, ngay)

        def viec(vt):
            self.dang_nhap(vt)
            r = self.client.get("/api/viec-can-xu-ly")
            if r.status_code != 200:
                return r.status_code
            return sorted((x["loai"], x["ma"]) for x in r.json()["ds"])

        muon = [("di_muon_khong_phep", "CN002"), ("di_muon_khong_phep", "CN003")]
        thieu = [("thieu_gio_ra", "CN002"), ("thieu_gio_ra", "CN003")]
        cho = [("phep_cho_duyet", "CN002"), ("phep_cho_duyet", "CN003")]
        self.assertEqual(viec(NS), sorted(muon + thieu + cho))
        self.assertEqual(viec(QT), sorted(muon + thieu + cho))
        self.assertEqual(viec(BCH), cho)                                  # chi duyet phep
        self.assertEqual(viec(TT), [("di_muon_khong_phep", "CN002")])      # to minh, giai trinh (them phep)
        self.assertEqual(viec("tt2"), [("di_muon_khong_phep", "CN003")])
        self.assertEqual(viec(GS), [])  # DA3 duoc duyet: GS mo duoc trang, chi muc ho so an toan (o day khong co)
        self.assertEqual(viec(BV), 403)
        self.dang_nhap(NS)
        ds = self.client.get("/api/viec-can-xu-ly").json()["ds"]
        cho_ds = {x["phep_id"]: x for x in ds if x["loai"] == "phep_cho_duyet"}
        self.assertEqual(set(cho_ds), {p1["id"], p2["id"]})
        self.assertEqual(cho_ds[p1["id"]]["nguoi_de_nghi"], f"Người {TT}")
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], 6)
        self.dang_nhap(TT)
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], 1)


class ToiTest(PhanQuyenCase):
    def test_q16_api_toi(self):
        toi = self.dang_nhap(TT)
        self.assertEqual(self.client.get("/api/toi").json(), toi)
        self.assertEqual((toi["vai_tro"], toi["ten_vai_tro"], toi["to"]),
                         (TT, "Tổ trưởng", {"id": self.t1, "ten": "Tổ cốp pha"}))
        self.assertEqual(toi["quyen"], sorted(m for m, muc in MA_TRAN_MUC_5.items() if TT in muc))
        self.assertFalse(toi["phai_doi_mat_khau"])
        toi = self.dang_nhap("admin")
        self.assertEqual((toi["role"], toi["vai_tro"], toi["ten_vai_tro"], toi["to"]),
                         ("admin", QT, "Quản trị", None))
        self.assertEqual(toi["quyen"], sorted(m for m, muc in MA_TRAN_MUC_5.items() if QT in muc))
        self.assertNotIn("luot.xem_hom_nay", toi["quyen"])  # quan tri xem moi luot (cham_cong.xem)
        toi = self.dang_nhap(BV)
        self.assertEqual(toi["quyen"], ["dieu_kien.xem", "luot.danh_gia", "luot.xem_hom_nay", "man_hinh_cong.xem"])
        self.assertIsNone(toi["to"])


class MigrationPhanQuyenMixin:
    """Q15: 0002 -> 0003 (admin -> quan_tri, them cot, bang nhat ky) -> 0002 (quan_tri -> admin, bo cot)."""
    url: str

    def test_q15_migration_0003_len_xuong(self):
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        nang_cap(db, "0002_mau_mat_v2")
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO users (username, password_hash, full_name, role, is_active) "
                           "VALUES ('admin', 'x', 'Quản trị', 'admin', 1)"))
            c.execute(text("INSERT INTO workers (code, full_name, status, created_at, ngay_vao_lam) "
                           "VALUES ('CN001', 'An', 'dang_lam', '2026-12-01 00:00:00', '2026-12-01')"))
            c.execute(text("INSERT INTO phep (worker_id, ngay, loai, tinh_cong, ly_do, trang_thai, nguoi_tao, thoi_diem_tao) "
                           "VALUES (1, '2026-12-02', 'nghi_ca_ngay', 0, 'Ốm', 'da_duyet', 1, '2026-12-01 00:00:00')"))
        nang_cap(db, "0003_phan_quyen")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0003_phan_quyen")
        insp = inspect(db.engine)
        cot = lambda t: {c["name"] for c in insp.get_columns(t)}  # noqa: E731
        self.assertTrue({"team_id", "telegram_chat_id", "doi_mat_khau_luc", "phai_doi_mat_khau"} <= cot("users"))
        self.assertTrue({"nguoi_duyet", "thoi_diem_duyet", "ly_do_tu_choi"} <= cot("phep"))
        self.assertIn("nhat_ky_he_thong", insp.get_table_names())
        self.assertEqual({i["name"] for i in insp.get_indexes("nhat_ky_he_thong")} >= {
            "ix_nhat_ky_he_thong_thoi_diem", "ix_nhat_ky_he_thong_doi_tuong"}, True)
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT role, phai_doi_mat_khau FROM users")).one(), ("quan_tri", 0))
            self.assertEqual(c.execute(text("SELECT trang_thai FROM phep")).scalar(), "da_duyet")
            c.execute(text("INSERT INTO teams (name) VALUES ('Tổ 1')"))
            c.execute(text("UPDATE users SET team_id = 1"))
            c.execute(text("INSERT INTO nhat_ky_he_thong (user_id, hanh_dong, doi_tuong, thoi_diem) "
                           "VALUES (1, 'tao_tai_khoan', 'users', '2026-12-01 00:00:00')"))
            c.execute(text("INSERT INTO users (username, password_hash, full_name, role, is_active, "
                           "phai_doi_mat_khau) VALUES ('tt', 'x', 'Tổ trưởng', 'to_truong', 1, 0)"))
        with self.assertRaises(RuntimeError) as cm:  # con tai khoan vai tro moi dang hoat dong -> tu choi ha cap
            ha_cap(db, "0002_mau_mat_v2")
        self.assertIn("1 tài khoản đang hoạt động", str(cm.exception))
        self.assertEqual(phien_ban_hien_tai(db.engine), "0003_phan_quyen")
        with db.engine.begin() as c:
            c.execute(text("UPDATE users SET is_active = 0 WHERE username = 'tt'"))
        ha_cap(db, "0002_mau_mat_v2")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0002_mau_mat_v2")
        insp = inspect(db.engine)
        self.assertNotIn("team_id", {c["name"] for c in insp.get_columns("users")})
        self.assertNotIn("nguoi_duyet", {c["name"] for c in insp.get_columns("phep")})
        self.assertNotIn("nhat_ky_he_thong", insp.get_table_names())
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT role FROM users WHERE username = 'admin'")).scalar(), "admin")
            self.assertEqual(c.execute(text("SELECT count(*) FROM phep")).scalar(), 1)
        nang_cap(db, "head")
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT role FROM users WHERE username = 'admin'")).scalar(), "quan_tri")


class SQLiteMigrationPhanQuyenTest(MigrationPhanQuyenMixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "q15.db").as_posix()


@unittest.skipIf(TEST_DB.startswith("sqlite"), "Q15 tren MariaDB chi chay khi TEST_DATABASE_URL tro toi MariaDB")
class MariaDBMigrationPhanQuyenTest(MigrationPhanQuyenMixin, unittest.TestCase):
    def setUp(self):
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)
        self.url = TEST_DB


class TaiKhoanDemoTest(unittest.TestCase):
    """seed_demo.py --tai-khoan-demo: 6 tai khoan (moi vai tro 1, to truong co to); chi CSDL demo / test."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.thu_muc = Path(tmp.name)

    def db(self, ten: str) -> Database:
        db = Database("sqlite:///" + (self.thu_muc / ten).as_posix())
        self.addCleanup(db.engine.dispose)
        db.create_all()
        return db

    def test_tao_6_tai_khoan_tren_csdl_demo(self):
        from scripts.seed_demo import DEMO_TEAMS, seed_tai_khoan_demo, seed_teams
        from app.auth import verify_password
        db = self.db("safegate_demo.db")
        cfg = SimpleNamespace(demo_password=None)
        with db.session() as s, contextlib.redirect_stdout(io.StringIO()) as out:
            seed_teams(s)
            self.assertEqual(len(seed_tai_khoan_demo(s, cfg)), 6)
            users = {u.username: u for u in s.scalars(select(User))}
            self.assertEqual(sorted(u.role for u in users.values()), sorted(VAI_TRO))
            tt = next(u for u in users.values() if u.role == TT)
            self.assertEqual(tt.team.name, DEMO_TEAMS[0]["name"])
            self.assertTrue(all(u.team_id is None for u in users.values() if u.role != TT))
            self.assertFalse(any(u.phai_doi_mat_khau for u in users.values()))
            mk = out.getvalue().split("ghi lai ngay): ")[1].split()[0]  # mat khau ngau nhien in ra 1 lan
            self.assertTrue(all(verify_password(mk, u.password_hash) for u in users.values()))
        with db.session() as s, contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(seed_tai_khoan_demo(s, cfg), [])  # chay lai: khong tao trung, khong in mat khau
            self.assertNotIn(mk, out.getvalue())
            self.assertEqual(s.scalar(select(func.count(User.id))), 6)

    def test_csdl_that_bi_chan_khong_tao_gi(self):
        from scripts import seed_demo
        from app_helpers import SETTINGS
        url = "sqlite:///" + (self.thu_muc / "safegate.db").as_posix()
        db = self.db("safegate.db")
        cfg = SimpleNamespace(settings=SETTINGS, database_url=url, demo_password=None)
        with mock.patch.object(seed_demo, "load_app_config", return_value=cfg), \
                mock.patch.object(sys, "argv", ["seed_demo.py", "--tai-khoan-demo"]), \
                mock.patch.object(seed_demo, "chuan_bi_csdl", side_effect=AssertionError("khong duoc chay tiep")), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            seed_demo.main()
        self.assertIn("--tai-khoan-demo chi chay voi CSDL", str(cm.exception.code))
        with db.session() as s:
            self.assertEqual(s.scalar(select(func.count(User.id))), 0)


if __name__ == "__main__":
    unittest.main()
