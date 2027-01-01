"""Test DA6 buoc 2: xac minh vi pham, ghi vi pham bang tay, giam sat khong dung vao vi pham da xac minh, migration 0006, ma Zalo cua tai khoan.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_xu_ly_vi_pham.py"""
import re
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta
from datetime import time as gio
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import func, inspect, select, text  # noqa: E402

from app_helpers import FAST_HASH, TEST_DB, TZ, co_dinh_gio, reset_db, vn  # noqa: E402
from test_giam_sat import AO, DU, MU, THIEU  # noqa: E402
from test_giam_sat_service import NoiLuuTest  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, PhanQuyenCase  # noqa: E402
from test_vi_pham_api import MOC, ViPhamCase  # noqa: E402

from app.db import Database, utcnow  # noqa: E402
from app.models import BienBan, NhatKyHeThong, SuKienViPham, User  # noqa: E402
from app.phien_ban_csdl import ha_cap, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import xu_ly_vi_pham as xl  # noqa: E402
from app.services.vi_pham import DA_GOP, don_minh_chung  # noqa: E402
from src.giam_sat.danh_tinh import GAN, NGHI_NGO, TRUNG  # noqa: E402

SQLITE = TEST_DB.startswith("sqlite")
NOW = vn(20, 10, 0)  # gio co dinh cua cac test ghi bang tay


class XuLyCase(ViPhamCase):
    """Them 1 nguoi la, 1 loi nhac chua_cham_cong; dang nhap Giam sat an toan; gio co dinh 10:00 ngay 20/10/2026."""

    def setUp(self):
        super().setUp()
        with self.app.state.db.session() as s:
            s.get(SuKienViPham, self.sk_chua_ro).diem = None  # nhu that: AI rut ten thi bo ca diem
            la, nhac = (SuKienViPham(khoa=k, camera_id=self.cam, loai=loai, worker_id=w, danh_tinh=dt, mon_thieu=[], bat_dau_luc=MOC,
                                     ket_thuc_luc=MOC, chi_tiet={})
                        for k, loai, w, dt in (("la", "nguoi_la", None, "chua_ro"), ("nhac", "chua_cham_cong", self.binh_id, "da_xac_dinh")))
            s.add_all([la, nhac])
            s.commit()
            self.sk_la, self.sk_nhac = la.id, nhac.id
        co_dinh_gio(self, date(2026, 10, 20))
        p = mock.patch.object(self.app.state.events, "publish_threadsafe")
        self.bao = p.start()
        self.addCleanup(p.stop)
        self.dang_nhap(GS)

    def xm(self, ids, hanh_dong, ma=200, **kw):
        r = self.client.post("/api/vi-pham/xac-minh", json={"ids": ids if isinstance(ids, list) else [ids], "hanh_dong": hanh_dong, **kw})
        self.assertEqual(r.status_code, ma, r.text)
        return r.json() if ma in (200, 422) else r.json()["detail"]

    def sk(self, i) -> SuKienViPham:
        with self.app.state.db.session() as s:
            return s.get(SuKienViPham, i)

    def da_sua(self, i) -> bool:
        """Giao dien dua vao day de ghi chu ten in tren anh la ten cu."""
        return self.client.get(f"/api/vi-pham/{i}").json()["da_sua_nguoi"]

    def dong(self) -> dict:
        """Moi cot cua moi vi pham va so dong nhat ky: de kiem tra "khong lam gi"."""
        with self.app.state.db.session() as s:
            return {"nhat_ky": s.scalar(select(func.count(NhatKyHeThong.id))),
                    **{e.id: {c.name: getattr(e, c.name) for c in SuKienViPham.__table__.columns} for e in s.scalars(select(SuKienViPham))}}

    def nhat_ky(self) -> list[tuple]:
        with self.app.state.db.session() as s:
            return [(n.hanh_dong, n.doi_tuong_id, n.gia_tri_cu, n.gia_tri_moi, n.user_id)
                    for n in s.scalars(select(NhatKyHeThong).where(NhatKyHeThong.doi_tuong == "su_kien_vi_pham").order_by(NhatKyHeThong.id))]

    def tin(self) -> list[tuple]:
        ra = [(c.args[0], c.args[1]) for c in self.bao.call_args_list]
        self.bao.reset_mock()
        return ra


class XacMinhTest(XuLyCase):
    def test_dung(self):
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_binh}").json()["hanh_dong"], ["dung", "bao_nham", "sua_nguoi"])
        self.assertEqual(self.xm(self.sk_binh, "dung"), {"so": 1})
        e = self.sk(self.sk_binh)
        self.assertEqual((e.trang_thai, e.nguoi_xac_minh, e.xac_minh_luc, e.ly_do_xac_minh, e.worker_id),
                         ("dung", self.ids[GS], NOW, None, self.binh_id))
        self.assertEqual(self.nhat_ky(), [("vi_pham_dung", self.sk_binh, f"Số {self.sk_binh}: Chờ xác minh, CN002 Trần Văn Bình",
                                           f"Số {self.sk_binh}: Đúng vi phạm, CN002 Trần Văn Bình", self.ids[GS])])
        self.assertEqual(self.tin(), [({"loai": "vi_pham", "thay_doi": ["xac_minh"], "ids": [self.sk_binh]}, self.t1)])
        d = self.client.get(f"/api/vi-pham/{self.sk_binh}").json()
        self.assertEqual((d["trang_thai"], d["nguoi_xac_minh"], d["xac_minh_luc"], d["hanh_dong"]),
                         ("dung", f"Người {GS}", "2026-10-20T10:00:00+07:00", ["bao_nham", "sua_nguoi"]))

    def test_bam_trung_va_nguoi_khac_xu_ly_truoc(self):
        self.xm(self.sk_binh, "dung")
        truoc = self.dong()
        self.assertEqual(self.xm(self.sk_binh, "dung", 409), f"Vi phạm số {self.sk_binh} đã được bạn xử lý lúc 10:00 ngày 20/10/2026: "
                                                             "Đúng vi phạm. Chưa thay đổi gì, hãy xem lại rồi làm lại.")
        self.dang_nhap(QT)
        self.assertIn(f"đã được Người {GS} xử lý lúc 10:00 ngày 20/10/2026", self.xm(self.sk_binh, "dung", 409))
        # nguoi thu hai van thay "Cho xac minh": bao nham, sua nguoi binh thuong lam duoc tu "dung" nhung o day phai bao
        self.assertIn("Đúng vi phạm", self.xm(self.sk_binh, "bao_nham", 409, ly_do="Bóng", dang_thay="cho_xac_minh"))
        self.assertIn("Đúng vi phạm", self.xm(self.sk_binh, "sua_nguoi", 409, worker_id=self.cuong_id, dang_thay="cho_xac_minh"))
        self.assertEqual(self.dong(), truoc)
        self.xm(self.sk_binh, "bao_nham", ly_do="Bóng", dang_thay="dung")

    def test_bao_nham(self):
        for ly_do in (None, "", "   "):
            self.assertEqual(self.xm(self.sk_binh, "bao_nham", 400, ly_do=ly_do), "Nhập lý do báo nhầm")
        self.xm(self.sk_binh, "bao_nham", ly_do="  Mũ bị che khuất ")  # tu cho_xac_minh
        self.xm(self.sk_cuong, "bao_nham", ly_do="Người khác")          # tu dung
        for i, ly_do in ((self.sk_binh, "Mũ bị che khuất"), (self.sk_cuong, "Người khác")):
            e = self.sk(i)
            self.assertEqual((e.trang_thai, e.ly_do_xac_minh, e.nguoi_xac_minh), ("bao_nham", ly_do, self.ids[GS]))
        self.assertEqual(self.nhat_ky()[0][3], f"Số {self.sk_binh}: Báo nhầm, CN002 Trần Văn Bình, lý do: Mũ bị che khuất")
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_binh}").json()["hanh_dong"], [])
        for h, kw in (("dung", {}), ("bao_nham", {"ly_do": "x"}), ("sua_nguoi", {"worker_id": self.binh_id})):
            self.assertIn("Báo nhầm", self.xm(self.sk_binh, h, 409, **kw))

    def test_sua_nguoi(self):
        for w in (None, 99999):
            self.assertEqual(self.xm(self.sk_binh, "sua_nguoi", 400, worker_id=w), "Chọn công nhân vi phạm")
        self.assertEqual([self.da_sua(i) for i in (self.sk_binh, self.sk_cuong, self.sk_chua_ro, self.sk_la)], [False] * 4)
        self.xm(self.sk_binh, "sua_nguoi", worker_id=self.cuong_id)
        self.assertTrue(self.da_sua(self.sk_binh))
        e = self.sk(self.sk_binh)
        self.assertEqual((e.trang_thai, e.worker_id, e.danh_tinh, e.nguoi_ai_doan, e.nguoi_xac_minh),
                         ("dung", self.cuong_id, "da_xac_dinh", self.binh_id, self.ids[GS]))
        self.assertEqual(self.nhat_ky()[0][:1] + self.nhat_ky()[0][2:4], ("vi_pham_sua_nguoi", f"Số {self.sk_binh}: Chờ xác minh, CN002 Trần Văn Bình",
                                                                       f"Số {self.sk_binh}: Đúng vi phạm, CN003 Lê Văn Cường"))
        self.assertEqual(sorted(self.tin(), key=lambda x: x[1]),  # ca to cu lan to moi phai tai lai
                         [({"loai": "vi_pham", "thay_doi": ["xac_minh"], "ids": [self.sk_binh]}, t) for t in (self.t1, self.t2)])
        self.assertIn("đã được bạn xử lý", self.xm(self.sk_binh, "sua_nguoi", 409, worker_id=self.cuong_id))  # bam trung
        self.xm(self.sk_binh, "sua_nguoi", worker_id=self.binh_id)  # chon nham thi sua lai duoc
        self.assertFalse(self.da_sua(self.sk_binh))                 # lai dung nguoi AI nhan ra: ten in tren anh dung
        self.xm(self.sk_chua_ro, "sua_nguoi", worker_id=self.cuong_id)
        self.assertTrue(self.da_sua(self.sk_chua_ro))
        e = self.sk(self.sk_chua_ro)
        self.assertEqual((e.worker_id, e.danh_tinh, e.nguoi_ai_doan), (self.cuong_id, "da_xac_dinh", self.binh_id))
        self.assertIn("không sửa người được", self.xm(self.sk_la, "sua_nguoi", 400, worker_id=self.binh_id))

    def test_mo_lai(self):
        self.xm(self.sk_binh, "sua_nguoi", worker_id=self.cuong_id)
        self.xm(self.sk_chua_ro, "sua_nguoi", worker_id=self.cuong_id)
        self.xm(self.sk_mai, "bao_nham", ly_do="Bóng")
        self.assertEqual(self.xm(self.sk_binh, "mo_lai", 403, ly_do="Nhầm"), "Chỉ quản trị mở lại được vi phạm đã xử lý")
        self.dang_nhap(QT)
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_mai}").json()["hanh_dong"], ["mo_lai"])
        self.assertEqual(self.xm(self.sk_binh, "mo_lai", 400), "Nhập lý do mở lại")
        self.xm([self.sk_binh, self.sk_chua_ro, self.sk_mai], "mo_lai", ly_do="Chọn nhầm người")
        for i, w, dt in ((self.sk_binh, self.binh_id, "da_xac_dinh"), (self.sk_chua_ro, None, "chua_ro"), (self.sk_mai, self.binh_id, "da_xac_dinh")):
            e = self.sk(i)  # nguoi vi pham ve lai ket qua cua AI
            self.assertEqual((e.trang_thai, e.worker_id, e.danh_tinh, e.nguoi_xac_minh, e.xac_minh_luc, e.ly_do_xac_minh),
                             ("cho_xac_minh", w, dt, None, None, "Chọn nhầm người"), i)
            self.assertFalse(self.da_sua(i), i)
        self.assertEqual(self.xm(self.sk_binh, "mo_lai", 409, ly_do="x"),
                         f"Vi phạm số {self.sk_binh} đang chờ xác minh. Chưa thay đổi gì, hãy xem lại rồi làm lại.")
        self.xm(self.sk_binh, "dung")
        self.assertIsNone(self.sk(self.sk_binh).ly_do_xac_minh)

    def test_tat_ca_hoac_khong_lam_gi(self):
        truoc = self.dong()
        self.assertIn(f"Vi phạm số {self.sk_cuong} đã được", self.xm([self.sk_binh, self.sk_cuong], "dung", 409))
        self.assertIn("Không còn vi phạm số 99999", self.xm([self.sk_binh, 99999], "dung", 409))
        self.xm([self.sk_binh, self.sk_la], "sua_nguoi", 400, worker_id=self.cuong_id)
        self.xm([self.sk_binh, self.sk_mai], "bao_nham", 400)
        for ids in ([], list(range(1, 52)), ["x"], None):
            r = self.client.post("/api/vi-pham/xac-minh", json={"ids": ids, "hanh_dong": "dung"})
            self.assertEqual(r.status_code, 422, ids)
        self.xm(self.sk_binh, "xoa", 422)
        with mock.patch.object(xl, "ghi_nhat_ky_he_thong", side_effect=[None, RuntimeError("hong")]), self.assertRaises(RuntimeError):
            self.xm([self.sk_binh, self.sk_mai], "dung")  # hong giua chung
        self.assertEqual(self.dong(), truoc)
        self.assertEqual(self.tin(), [])
        ba = [self.sk_binh, self.sk_chua_ro, self.sk_la]
        self.assertEqual(self.xm([*ba, self.sk_binh], "dung"), {"so": 3})
        self.assertEqual([self.sk(i).trang_thai for i in ba], ["dung"] * 3)
        self.assertEqual([n[:2] for n in self.nhat_ky()], [("vi_pham_dung", i) for i in ba])
        self.assertEqual(self.tin(), [({"loai": "vi_pham", "thay_doi": ["xac_minh"], "ids": [self.sk_binh]}, self.t1),
                                      ({"loai": "vi_pham", "thay_doi": ["xac_minh"], "ids": [self.sk_chua_ro, self.sk_la]}, None)])
        loi = self.xm([*ba, self.sk_mai], "dung", 409)
        self.assertIn(f"3 vi phạm đã chọn vừa đổi trạng thái (số {', '.join(map(str, ba))})", loi)

    def test_nam_trong_bien_ban(self):
        with self.app.state.db.session() as s:
            bb = BienBan(worker_id=self.cuong_id, vi_pham_luc=MOC, trang_thai="nhap")
            s.add(bb)
            s.flush()
            s.get(SuKienViPham, self.sk_cuong).bien_ban_id = bb.id
            s.commit()
            so = bb.id
        self.dang_nhap(QT)
        for tt in ("nhap", "cho_ky", "da_ky", "huy"):
            with self.app.state.db.session() as s:
                s.get(BienBan, so).trang_thai = tt
                s.commit()
            d = self.client.get(f"/api/vi-pham/{self.sk_cuong}").json()
            if tt == "huy":
                self.assertEqual(d["hanh_dong"], ["bao_nham", "sua_nguoi", "mo_lai"])
                self.xm(self.sk_cuong, "bao_nham", ly_do="x")
                break
            self.assertEqual(d["hanh_dong"], [], tt)
            for h, kw in (("dung", {}), ("bao_nham", {"ly_do": "x"}), ("sua_nguoi", {"worker_id": self.binh_id}), ("mo_lai", {"ly_do": "x"})):
                self.assertIn("đã nằm trong biên bản", self.xm(self.sk_cuong, h, 409, **kw))
        self.assertEqual(len(self.nhat_ky()), 1)

    def test_loi_nhac_chua_cham_cong_khong_phai_vi_pham(self):
        self.dang_nhap(QT)
        for h, kw in (("dung", {}), ("bao_nham", {"ly_do": "x"}), ("sua_nguoi", {"worker_id": self.binh_id}), ("mo_lai", {"ly_do": "x"})):
            self.assertIn("Không còn vi phạm", self.xm([self.sk_nhac, self.sk_binh], h, 409, **kw))
        self.assertEqual([self.sk(i).trang_thai for i in (self.sk_nhac, self.sk_binh)], ["cho_xac_minh"] * 2)

    def test_so_cho_va_so_bao_nham(self):
        so = lambda: self.client.get("/api/vi-pham/cho-xac-minh").json()  # noqa: E731
        self.assertEqual(so(), {"so": 4})  # moi ngay, khong tinh chua_cham_cong va vi pham da xu ly
        self.xm(self.sk_binh, "bao_nham", ly_do="x")
        self.xm(self.sk_la, "dung")
        self.assertEqual(so(), {"so": 2})
        d = self.client.get("/api/vi-pham?ngay=2026-10-20&so_dong=1").json()
        self.assertEqual((d["tong"], d["so_bao_nham"], len(d["ds"])), (4, 1, 1))
        d = self.client.get("/api/vi-pham?ngay=2026-10-19").json()
        self.assertEqual((d["tong"], d["so_bao_nham"]), (0, 0))

    def test_sau_vai_tro(self):
        tay = {"loai": "ruou_bia", "worker_id": self.binh_id, "luc": "2026-10-20T08:00"}
        for vt in (BCH, TT, NS, BV):
            self.dang_nhap(vt)
            for r in (self.client.get("/api/vi-pham/cho-xac-minh"), self.client.post("/api/vi-pham/ghi-tay", data=tay),
                      *(self.client.post("/api/vi-pham/xac-minh", json={"ids": [self.sk_binh], "hanh_dong": h, "ly_do": "x", "worker_id": 1})
                        for h in xl.CHUYEN)):
                self.assertEqual((r.status_code, r.json()["detail"]), (403, "Bạn không có quyền xác minh vi phạm, lập biên bản"), vt)
            if vt in (BCH, TT):
                self.assertEqual({tuple(e["hanh_dong"]) for e in self.client.get("/api/vi-pham").json()["ds"]}, {()}, vt)
        self.assertEqual(self.nhat_ky(), [])
        self.client.cookies.clear()
        for r in (self.client.get("/api/vi-pham/cho-xac-minh"), self.client.post("/api/vi-pham/ghi-tay", data=tay),
                  self.client.post("/api/vi-pham/xac-minh", json={"ids": [self.sk_binh], "hanh_dong": "dung"})):
            self.assertEqual(r.status_code, 401)
        for i, vt in enumerate((QT, GS)):
            self.dang_nhap(vt)
            self.assertEqual(self.client.get("/api/vi-pham/cho-xac-minh").status_code, 200)
            self.assertEqual(self.client.post("/api/vi-pham/ghi-tay", data={**tay, "luc": f"2026-10-20T08:0{i}"}).status_code, 201)
            self.xm([self.sk_binh, self.sk_mai][i], "dung")


class GhiTayTest(XuLyCase):
    MAU = {"loai": "hut_thuoc", "luc": "2026-10-20T09:15"}

    def ghi(self, ma=201, anh: bytes | None = None, **kw):
        r = self.client.post("/api/vi-pham/ghi-tay", data={**self.MAU, "worker_id": self.binh_id, **kw},
                             files=None if anh is None else {"anh": ("anh.jpg", anh, "image/jpeg")})
        self.assertEqual(r.status_code, ma, r.text)
        return r.json() if ma in (201, 422) else r.json()["detail"]

    def so_dong(self) -> int:
        with self.app.state.db.session() as s:
            return s.scalar(select(func.count(SuKienViPham.id)).where(SuKienViPham.loai == "ghi_tay"))

    def tep(self) -> list[str]:
        return sorted(p.relative_to(self.goc).as_posix() for p in self.goc.rglob("*") if p.is_file() and not re.match(r"09000\d_", p.name))

    @staticmethod
    def anh_dien_thoai(cao=600, rong=800, huong=1) -> bytes:
        """JPG co khoi EXIF: huong chup va vi tri GPS, nhu anh dien thoai. Nua tren cua diem anh goc mau trang."""
        a = np.zeros((cao, rong, 3), np.uint8)
        a[:cao // 2] = 255
        jpg = cv2.imencode(".jpg", a)[1].tobytes()
        o = lambda the, kieu, so, gt: the.to_bytes(2, "big") + kieu.to_bytes(2, "big") + so.to_bytes(4, "big") + gt  # noqa: E731
        tiff = (b"MM\x00\x2a\x00\x00\x00\x08" + b"\x00\x02" + o(0x0112, 3, 1, bytes([0, huong, 0, 0])) + o(0x8825, 4, 1, (38).to_bytes(4, "big"))
                + bytes(4) + b"\x00\x01" + o(1, 2, 2, b"N\x00\x00\x00") + bytes(4) + b"VI-TRI-GPS")
        khoi = b"Exif\x00\x00" + tiff
        return jpg[:2] + b"\xff\xe1" + (len(khoi) + 2).to_bytes(2, "big") + khoi + jpg[2:]

    def test_ghi_co_anh(self):
        goc = self.anh_dien_thoai()
        self.assertIn(b"VI-TRI-GPS", goc)
        d = self.ghi(anh=goc, mo_ta="  Hút cạnh kho sơn ")
        e = self.sk(d["id"])
        self.assertEqual((e.loai, e.loai_ghi_tay, e.mo_ta, e.camera_id, e.worker_id, e.danh_tinh, e.mon_thieu, e.trang_thai, e.clip, e.diem),
                         ("ghi_tay", "hut_thuoc", "Hút cạnh kho sơn", None, self.binh_id, "da_xac_dinh", [], "dung", None, None))
        self.assertEqual((e.bat_dau_luc, e.ket_thuc_luc, e.tao_luc, e.xac_minh_luc, e.nguoi_ghi, e.nguoi_xac_minh),
                         (vn(20, 9, 15), vn(20, 9, 15), NOW, NOW, self.ids[GS], self.ids[GS]))
        self.assertRegex(e.anh, r"^2026-10-20/091500_[0-9a-f]{12}\.jpg$")
        self.assertEqual(self.tep(), [e.anh])
        luu = (self.goc / e.anh).read_bytes()
        self.assertTrue(luu.startswith(b"\xff\xd8\xff"))
        for dau in (b"Exif", b"VI-TRI-GPS"):
            self.assertNotIn(dau, luu)
        self.assertEqual({k: d[k] for k in ("camera", "loai", "loai_ghi_tay", "mo_ta", "nguoi_ghi", "ghi_luc", "nguoi_xac_minh", "dang_mo", "anh", "clip",
                                            "ly_do_khong_anh", "ly_do_khong_clip", "hanh_dong", "bat_dau_luc")},
                         {"camera": None, "loai": "ghi_tay", "loai_ghi_tay": "hut_thuoc", "mo_ta": "Hút cạnh kho sơn", "nguoi_ghi": f"Người {GS}",
                          "ghi_luc": "2026-10-20T10:00:00+07:00", "nguoi_xac_minh": f"Người {GS}", "dang_mo": False, "anh": f"/api/vi-pham/{e.id}/anh",
                          "clip": None, "ly_do_khong_anh": None, "ly_do_khong_clip": "khong_kem", "hanh_dong": ["bao_nham"],
                          "bat_dau_luc": "2026-10-20T09:15:00+07:00"})
        self.assertEqual(self.nhat_ky(), [("vi_pham_ghi_tay", e.id, None, f"Số {e.id}: Đúng vi phạm, CN002 Trần Văn Bình, Hút thuốc sai nơi quy định, "
                                                                          "lúc 09:15 ngày 20/10/2026", self.ids[GS])])
        self.assertEqual(self.tin(), [({"loai": "vi_pham", "thay_doi": ["ghi_tay"], "ids": [e.id]}, self.t1)])
        for vt in (GS, TT):  # khong co camera van xem duoc o moi noi; to truong thay vi pham cua to minh
            self.dang_nhap(vt)
            self.assertIn(e.id, [x["id"] for x in self.client.get("/api/vi-pham").json()["ds"]])
            self.assertEqual([x["id"] for x in self.client.get("/api/vi-pham?loai=ghi_tay").json()["ds"]], [e.id])
            ct = self.client.get(f"/api/vi-pham/{e.id}").json()
            self.assertEqual((ct["mon"], ct["lap_lai"], ct["ly_do_khong_clip"], ct["camera"]), ({}, [], "khong_kem", None))
            for q in ("", "?nho=true"):
                r = self.client.get(f"/api/vi-pham/{e.id}/anh{q}")
                self.assertEqual((r.status_code, r.headers["content-type"]), (200, "image/jpeg"))

    def test_khong_kem_anh(self):
        d = self.ghi()
        self.assertEqual((d["anh"], d["ly_do_khong_anh"], d["ly_do_khong_clip"]), (None, "khong_kem", "khong_kem"))
        self.assertEqual((self.client.get(f"/api/vi-pham/{d['id']}/anh").status_code, self.client.get(f"/api/vi-pham/{d['id']}/clip").status_code), (404, 404))

    def test_tung_quy_tac(self):
        for kw, loi in ((dict(luc="2026-10-20T10:01"), "Thời điểm vi phạm không được ở tương lai"),
                        (dict(luc="2026-07-22T09:59"), "Chỉ ghi được vi phạm trong 90 ngày gần đây"),
                        (dict(worker_id=99999), "Không có công nhân này, hãy chọn lại"),
                        (dict(loai="khac"), "Chọn vi phạm khác thì phải ghi mô tả"), (dict(loai="khac", mo_ta="  "), "Chọn vi phạm khác thì phải ghi mô tả"),
                        (dict(anh=b""), "Ảnh phải là tệp JPG hoặc PNG"), (dict(anh=b"%PDF-1.4"), "Ảnh phải là tệp JPG hoặc PNG"),
                        (dict(anh=b"\xff\xd8\xffhong"), "Không đọc được ảnh này, hãy chọn ảnh khác"),
                        (dict(anh=b"\xff\xd8\xff" + bytes(10 * 1024 * 1024)), "Ảnh lớn hơn 10 MB")):
            with self.subTest(kw={k: v[:20] if isinstance(v, bytes) else v for k, v in kw.items()}):
                self.assertEqual(self.ghi(400, **kw), loi)
        for kw in (dict(loai="di_muon"), dict(loai="thieu_bao_ho"), dict(luc="hom qua"), dict(worker_id="x"), dict(mo_ta="x" * 1001)):
            self.ghi(422, **kw)
        for thieu in ("loai", "luc", "worker_id"):
            r = self.client.post("/api/vi-pham/ghi-tay", data={k: v for k, v in {**self.MAU, "worker_id": 1}.items() if k != thieu})
            self.assertEqual(r.status_code, 422, thieu)
        self.assertEqual((self.so_dong(), self.tep(), self.nhat_ky(), self.tin()), (0, [], [], []))
        self.ghi(luc="2026-10-20T10:00")        # dung luc nay
        self.ghi(luc="2026-10-20T01:30:00Z")    # co mui gio thi theo mui gio do
        self.ghi(luc="2026-07-22T10:00")        # vua du 90 ngay
        for i, loai in enumerate(xl.LOAI_GHI_TAY):
            self.ghi(loai=loai, mo_ta="mô tả", luc=f"2026-10-20T07:0{i}")
        with self.app.state.db.session() as s:
            luc = s.scalars(select(SuKienViPham.bat_dau_luc).where(SuKienViPham.loai == "ghi_tay").order_by(SuKienViPham.id)).all()
        self.assertEqual(luc[:3], [NOW, vn(20, 8, 30), vn(22, 10, 0, month=7)])

    def test_bam_trung(self):
        so = self.ghi(anh=self.anh_dien_thoai())["id"]
        self.assertEqual(self.ghi(409, anh=self.anh_dien_thoai()), f"Vi phạm này đã được ghi rồi (số {so})")
        self.assertEqual((self.so_dong(), len(self.tep()), len(self.nhat_ky())), (1, 1, 1))
        for kw in (dict(mo_ta="lần khác"), dict(loai="ruou_bia"), dict(luc="2026-10-20T09:16"), dict(worker_id=self.cuong_id)):
            self.ghi(**kw)
        self.xm(so, "bao_nham", ly_do="Ghi nhầm")
        self.ghi()  # da bao nham thi ghi lai duoc

    def test_anh_to_thu_nho_va_xoay_theo_huong_chup(self):
        a = cv2.imdecode(np.frombuffer((self.goc / self.sk(self.ghi(anh=self.anh_dien_thoai(3000, 4000, huong=6))["id"]).anh).read_bytes(), np.uint8),
                         cv2.IMREAD_COLOR)
        self.assertEqual(a.shape, (1920, 1440, 3))
        self.assertGreater(a[:, 1000:].mean(), 250)  # huong 6: xoay 90 do theo chieu kim dong ho, phan tren (trang) sang ben phai
        self.assertLess(a[:, :440].mean(), 5)
        png = cv2.imencode(".png", np.full((50, 60, 3), 9, np.uint8))[1].tobytes()
        e = self.sk(self.ghi(anh=png, loai="ruou_bia")["id"])
        self.assertTrue((self.goc / e.anh).read_bytes().startswith(b"\xff\xd8\xff"))

    def test_loi_giua_chung_khong_de_lai_gi(self):
        with mock.patch.object(xl.os, "replace", side_effect=OSError(28, "het cho")):
            self.assertIn("Chưa lưu được ảnh vào ổ đĩa nên chưa ghi vi phạm", self.ghi(400, anh=self.anh_dien_thoai()))
        self.assertEqual((self.so_dong(), self.tep(), self.nhat_ky()), (0, [], []))
        goc = xl._luu_anh

        def luu_roi_mat_csdl(tep, anh):  # ghi anh xong thi lenh commit bao loi
            goc(tep, anh)
            p = mock.patch("sqlalchemy.orm.Session.commit", side_effect=RuntimeError("mat CSDL"))
            p.start()
            self.addCleanup(p.stop)
            self.p = p
        with mock.patch.object(xl, "_luu_anh", luu_roi_mat_csdl), self.assertRaises(RuntimeError):
            self.ghi(anh=self.anh_dien_thoai())
        self.p.stop()
        self.assertEqual((self.so_dong(), self.tep(), self.nhat_ky()), (0, [], []))

    def test_het_han_thi_don_anh_giu_vi_pham(self):
        d = self.ghi(anh=self.anh_dien_thoai())
        self.assertEqual(don_minh_chung(self.app.state.db, self.goc, 90, TZ, nay=vn(20, 9, 0) + timedelta(days=90))["su_kien"], 0)
        self.assertEqual(len(self.tep()), 1)
        don_minh_chung(self.app.state.db, self.goc, 90, TZ, nay=vn(20, 10, 0) + timedelta(days=90))
        self.assertEqual((self.tep(), self.so_dong(), self.sk(d["id"]).anh), ([], 1, None))
        with mock.patch("app.routers.giam_sat.utcnow", return_value=vn(20, 10, 0) + timedelta(days=90)):
            self.assertEqual(self.client.get(f"/api/vi-pham/{d['id']}").json()["ly_do_khong_anh"], "da_xoa")

    def test_quan_tri_mo_lai_vi_pham_ghi_tay(self):
        d = self.ghi()
        self.assertIn("không sửa người được", self.xm(d["id"], "sua_nguoi", 400, worker_id=self.cuong_id))
        self.dang_nhap(QT)
        self.xm(d["id"], "mo_lai", ly_do="Xem lại")
        e = self.sk(d["id"])
        self.assertEqual((e.trang_thai, e.worker_id, e.danh_tinh, e.nguoi_ghi), ("cho_xac_minh", self.binh_id, "da_xac_dinh", self.ids[GS]))
        self.assertEqual(self.client.get(f"/api/vi-pham/{d['id']}").json()["hanh_dong"], ["dung", "bao_nham"])

    def test_ten_loai_giong_giao_dien(self):
        js = (Path(__file__).resolve().parents[1] / "frontend" / "src" / "lib" / "labels.js").read_text(encoding="utf-8")
        khoi = re.search(r"export const LOAI_GHI_TAY = \{(.*?)\n\}", js, re.S).group(1)
        self.assertEqual(dict(re.findall(r"^\s*(\w+): '([^']*)'", khoi, re.M)), xl.LOAI_GHI_TAY)


class KhoaDongTest(XuLyCase):
    """Hai phien CSDL that. innodb_snapshot_isolation (MariaDB 12): khoa mot dong da doi sau khi giao dich bat dau doc thi bao loi 1020."""

    def test_nguoi_sau_da_doc_truoc_khi_nguoi_truoc_ghi(self):
        db = self.app.state.db
        with db.session() as a, db.session() as b:
            ua, ub = a.get(User, self.ids[GS]), b.get(User, self.ids[QT])
            self.assertEqual(b.get(SuKienViPham, self.sk_binh).trang_thai, "cho_xac_minh")
            xl.xac_minh(a, ua, [self.sk_binh], "dung", TZ)
            with self.assertRaises(xl.VuaDoiError) as cm:
                xl.xac_minh(b, ub, [self.sk_binh], "dung", TZ)
        self.assertIn(f"đã được Người {GS} xử lý", str(cm.exception))

    @unittest.skipIf(SQLITE, "SQLite trong bo nho chi co mot ket noi")
    def test_bam_cung_luc_chi_mot_nguoi_duoc(self):
        db, kq = self.app.state.db, []

        def bam(vt, hanh_dong, cho):
            with db.session() as s:
                u = s.get(User, self.ids[vt])
                s.get(SuKienViPham, self.sk_binh)
                cho.wait(10)
                try:
                    xl.xac_minh(s, u, [self.sk_binh, self.sk_mai], hanh_dong, TZ, ly_do="x", dang_thay="cho_xac_minh")
                    kq.append(hanh_dong)
                except xl.VuaDoiError:
                    kq.append("409")
        for lan in range(10):
            with db.session() as s:
                for i in (self.sk_binh, self.sk_mai):
                    s.get(SuKienViPham, i).trang_thai = "cho_xac_minh"
                s.commit()
            kq.clear()
            cho = threading.Barrier(2)
            ds = [threading.Thread(target=bam, args=(vt, h, cho)) for vt, h in ((GS, "dung"), (QT, "bao_nham"))]
            [t.start() for t in ds]
            [t.join(20) for t in ds]
            self.assertEqual((len(kq), kq.count("409")), (2, 1), (lan, kq))
            duoc = next(h for h in kq if h != "409")
            self.assertEqual([self.sk(i).trang_thai for i in (self.sk_binh, self.sk_mai)], [duoc] * 2)
        self.assertEqual(len(self.nhat_ky()), 20)

    @unittest.skipIf(SQLITE, "SQLite trong bo nho chi co mot ket noi")
    def test_ghi_tay_cung_luc_chi_mot_dong(self):
        db, kq = self.app.state.db, []

        def bam(cho):
            with db.session() as s:
                u = s.get(User, self.ids[GS])
                cho.wait(10)
                try:
                    kq.append(xl.ghi_tay(s, u, "hut_thuoc", self.binh_id, vn(20, 9, lan), None, None, self.goc, 90, TZ).id)
                except xl.VuaDoiError:
                    kq.append("409")
        for lan in range(10):
            kq.clear()
            cho = threading.Barrier(2)
            ds = [threading.Thread(target=bam, args=(cho,)) for _ in range(2)]
            [t.start() for t in ds]
            [t.join(20) for t in ds]
            self.assertEqual((len(kq), kq.count("409")), (2, 1), (lan, kq))


class GiamSatSauXacMinhTest(NoiLuuTest):
    """Giam sat cap nhat, gop su kien SAU khi nguoi da xac minh. Su kien, hang ghi, luong ghi anh va clip la that."""

    def setUp(self):
        super().setUp()
        self.nl.thu_muc = self.goc
        with self.db.session() as s:
            u = User(username="gs", password_hash=FAST_HASH, full_name="Giám sát", role=GS, is_active=True)
            s.add(u)
            s.commit()
            self.u = u.id

    def xm(self, i, hanh_dong, **kw):
        with self.db.session() as s:
            xl.xac_minh(s, s.get(User, self.u), [i], hanh_dong, TZ, **kw)

    NGUOI = staticmethod(lambda e: (e.trang_thai, e.worker_id, e.danh_tinh, e.diem, e.nguoi_ai_doan, e.nguoi_xac_minh, e.ly_do_xac_minh))

    def kich_ban_rut_ten(self, xac_minh: bool) -> tuple[SuKienViPham, SuKienViPham]:
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        truoc, = self.ds()
        self.assertEqual((truoc.worker_id, truoc.ket_thuc_luc, truoc.clip), (self.a, None, None))
        if xac_minh:
            self.xm(truoc.id, "sua_nguoi", worker_id=self.b)
            truoc, = self.ds()
        self.chay(1, (THIEU, THIEU))
        self.chay(5, (THIEU, THIEU), (None, TRUNG))
        self.dong()
        sau, = self.ds()
        self.assertIsNotNone(sau.ket_thuc_luc)
        self.assertEqual(sorted(sau.mon_thieu), sorted([MU, AO]))
        self.assertEqual(self.tep(), sorted([sau.anh, sau.clip]))
        return truoc, sau

    def test_chua_xac_minh_thi_giam_sat_rut_ten(self):  # de biet kich ban nay co doi nguoi that
        _, e = self.kich_ban_rut_ten(False)
        self.assertEqual(self.NGUOI(e), ("cho_xac_minh", None, "chua_ro", None, self.a, None, None))

    def test_da_xac_minh_giu_nguoi_van_cap_nhat_gio_anh_clip(self):
        truoc, sau = self.kich_ban_rut_ten(True)
        self.assertEqual(self.NGUOI(truoc), ("dung", self.b, "da_xac_dinh", 0.5, self.a, self.u, None))
        self.assertEqual(self.NGUOI(sau), self.NGUOI(truoc))

    def kich_ban_gop(self, xac_minh: bool):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        self.chay(12, (THIEU, DU), (None, NGHI_NGO), xoa=True)  # mat ten: mo su kien chua ro
        mot, hai = self.ds()

        def du_tep():
            self.chay(0.2, (THIEU, DU))  # tep ghi xong thi khung sau moi bao cho CSDL
            return all(e.anh and e.clip for e in self.ds())
        self.cho(du_tep)
        if xac_minh:
            self.xm(hai.id, "sua_nguoi", worker_id=self.b)
        noi_dung = {k: (self.goc / getattr(self.ds()[1], k)).read_bytes() for k in ("anh", "clip")}
        self.chay(5, (THIEU, DU), ("CN001", GAN))
        self.dong()
        return mot, hai, noi_dung

    def test_gop_giu_vi_pham_da_xac_minh_kem_anh_clip(self):
        mot, hai, noi_dung = self.kich_ban_gop(True)
        self.assertEqual(hai.ket_thuc_luc, None)
        e1, e2 = self.ds()
        self.assertEqual((e1.id, e1.trang_thai, e1.worker_id, e2.id), (mot.id, "cho_xac_minh", self.a, hai.id))
        self.assertEqual(self.NGUOI(e2), ("dung", self.b, "da_xac_dinh", None, None, self.u, None))
        self.assertEqual((e2.chi_tiet["ly_do_dong"], e2.chi_tiet["mon"][MU]["ly_do"]), (DA_GOP, DA_GOP))
        self.assertGreater(e2.ket_thuc_luc, e2.bat_dau_luc)
        self.assertEqual({k: (self.goc / getattr(e2, k)).read_bytes() for k in ("anh", "clip")}, noi_dung)
        for rel in (e2.anh, e2.clip):
            self.assertRegex(rel, r"^\d{4}-\d\d-\d\d/\d{6}_[0-9a-f]{12}\.(jpg|mp4)$")  # don_minh_chung chi don ten dang nay
        self.assertEqual(self.tep(), sorted([e1.anh, e1.clip, e2.anh, e2.clip]))
        self.assertEqual(don_minh_chung(self.db, self.goc, 90, TZ, nay=utcnow() + timedelta(days=91))["su_kien"], 2)
        self.assertEqual(self.tep(), [])

    def test_gop_vi_pham_chua_xac_minh_khong_de_lai_gi(self):
        mot, _, _ = self.kich_ban_gop(False)
        e, = self.ds()
        self.assertEqual((e.id, self.tep()), (mot.id, sorted([e.anh, e.clip])))

    @unittest.skipIf(SQLITE, "SQLite khong co SELECT ... FOR UPDATE")
    def test_giam_sat_doi_nguoi_dang_xac_minh(self):
        """Nguoi giu khoa dong thi luong ghi cua giam sat cho, roi thay ket qua cua nguoi."""
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        e, = self.ds()
        with self.db.session() as s:
            dong = s.scalar(select(SuKienViPham).where(SuKienViPham.id == e.id).with_for_update())
            self.hang.luu(e.khoa, {**{k: getattr(e, k) for k in ("camera_id", "loai", "mon_thieu", "bat_dau_luc", "chi_tiet", "diem", "nguoi_ai_doan")},
                                   "worker_id": None, "danh_tinh": "chua_ro", "ket_thuc_luc": e.bat_dau_luc})
            time.sleep(0.5)
            self.assertEqual(self.hang.so_cho, 1)
            dong.trang_thai, dong.worker_id, dong.nguoi_xac_minh = "dung", self.b, self.u
            s.commit()
        self.assertTrue(self.hang.cho_xong(10))
        e, = self.ds()
        self.assertEqual((e.trang_thai, e.worker_id, e.danh_tinh, e.ket_thuc_luc), ("dung", self.b, "da_xac_dinh", e.bat_dau_luc))
        self.dong()


# lop nen da chay o tep cua no: khong chay lai cac test cu trong tep nay
for _ten in [t for t in dir(NoiLuuTest) if t.startswith("test_")]:
    if _ten not in GiamSatSauXacMinhTest.__dict__:
        setattr(GiamSatSauXacMinhTest, _ten, None)


class ZaloChatIdTest(PhanQuyenCase):
    def test_chu_va_so_khong_ghi_gia_tri_vao_nhat_ky(self):
        self.dang_nhap(QT)
        p = f"/api/tai-khoan/{self.ids[GS]}"
        r = self.client.patch(p, json={"zalo_chat_id": " a1B2c3d4E5 "})
        self.assertEqual((r.status_code, r.json()["zalo_chat_id"]), (200, "a1B2c3d4E5"), r.text)
        self.assertNotIn("telegram_chat_id", r.json())
        self.assertEqual(self.client.patch(p, json={"zalo_chat_id": "a1B2c3d4E6"}).json()["zalo_chat_id"], "a1B2c3d4E6")
        self.assertEqual(self.client.patch(p, json={"zalo_chat_id": "x" * 51}).status_code, 422)
        for sai in ("a b", "mã", "a-1", "a_1"):
            r = self.client.patch(p, json={"zalo_chat_id": sai})
            self.assertEqual((r.status_code, r.json()["detail"]), (400, "Zalo chat id chỉ gồm chữ không dấu và số, tối đa 50 ký tự"), sai)
        self.assertIsNone(self.client.patch(p, json={"zalo_chat_id": ""}).json()["zalo_chat_id"])
        with self.app.state.db.session() as s:
            nk = " ".join(f"{n.gia_tri_cu} {n.gia_tri_moi}" for n in s.scalars(select(NhatKyHeThong)))
        self.assertNotIn("a1B2c3d4", nk)
        self.assertIn("Zalo", nk)


class Migration0006Mixin:
    """0005 -> 0006 -> 0005 -> 0006 tren CSDL co du lieu cu."""
    url: str

    def lenh(self, *cau):
        with self.db.engine.begin() as c:
            return [c.execute(text(x)) for x in cau][-1]

    def mot(self, cau):
        with self.db.engine.connect() as c:
            return c.execute(text(cau)).all()

    def cot(self, bang) -> dict:
        return {c["name"]: c for c in inspect(self.db.engine).get_columns(bang)}

    def test_len_xuong_giu_du_lieu(self):
        self.db = Database(self.url)
        self.addCleanup(self.db.engine.dispose)
        nang_cap(self.db, "0005_giam_sat")
        sk = ("INSERT INTO su_kien_vi_pham (khoa, camera_id, loai, worker_id, danh_tinh, diem, nguoi_ai_doan, mon_thieu, bat_dau_luc, anh, trang_thai, "
              "chi_tiet, tao_luc) VALUES ('{}', 1, 'thieu_bao_ho', 1, 'da_xac_dinh', 0.5, 1, '[\"hardhat\"]', '2026-12-30 01:00:00', '{}.jpg', "
              "'cho_xac_minh', '{{}}', '2026-12-30 01:00:03')")
        self.lenh("INSERT INTO users (username, password_hash, full_name, role, is_active, telegram_chat_id, phai_doi_mat_khau) "
                  "VALUES ('gs', 'x', 'Giám sát', 'giam_sat_an_toan', 1, '12345', 0)",
                  "INSERT INTO workers (code, full_name, status, created_at, ngay_vao_lam) VALUES ('CN001', 'An', 'dang_lam', '2026-12-01 00:00:00', '2026-12-01')",
                  "INSERT INTO camera_giam_sat (ten) VALUES ('Lab')", sk.format("a", "a"), sk.format("b", "b"))
        cu = "SELECT khoa, camera_id, loai, worker_id, danh_tinh, diem, nguoi_ai_doan, mon_thieu, bat_dau_luc, anh, trang_thai, chi_tiet, tao_luc " \
             "FROM su_kien_vi_pham ORDER BY id"
        truoc = self.mot(cu)
        cot_cu = {b: set(self.cot(b)) for b in ("su_kien_vi_pham", "users")}

        nang_cap(self.db, "0006_xu_ly_vi_pham")
        self.assertEqual((phien_ban_hien_tai(self.db.engine), self.mot(cu)), ("0006_xu_ly_vi_pham", truoc))
        self.assertEqual(self.mot("SELECT zalo_chat_id FROM users"), [("12345",)])
        self.assertNotIn("telegram_chat_id", self.cot("users"))
        self.assertEqual(set(self.cot("su_kien_vi_pham")) - cot_cu["su_kien_vi_pham"], {"loai_ghi_tay", "mo_ta", "nguoi_ghi", "ly_do_xac_minh", "bien_ban_id"})
        self.assertTrue(self.cot("su_kien_vi_pham")["camera_id"]["nullable"])
        insp = inspect(self.db.engine)
        self.assertEqual({f["name"] for f in insp.get_foreign_keys("su_kien_vi_pham")}, {f"fk_su_kien_vi_pham_{c}" for c in (
            "camera_id", "worker_id", "nguoi_ai_doan", "nguoi_xac_minh", "nguoi_ghi", "bien_ban_id")})
        self.assertLessEqual({f"ix_su_kien_vi_pham_{c}" for c in ("bat_dau_luc", "worker_id", "trang_thai")},
                             {i["name"] for i in insp.get_indexes("su_kien_vi_pham")})

        # xoa theo khoa ngoai: xoa cong nhan giu bien ban; xoa vi pham thi thong bao mat theo
        tb = "INSERT INTO thong_bao (kenh, user_id, loai, tieu_de, su_kien_id, trang_thai, so_lan_thu, tao_luc) VALUES ('web', 1, 'x', 'x', {}, 'chua_doc', 0, '2026-12-31 00:00:00')"
        self.lenh(*([] if not SQLITE and self.url == TEST_DB else ["PRAGMA foreign_keys = ON"]), tb.format(1), tb.format(2),
                  "INSERT INTO bien_ban (worker_id, vi_pham_luc, trang_thai, tao_luc, anh) VALUES (1, '2026-12-30 01:00:00', 'nhap', '2026-12-31 00:00:00', '[]')",
                  "INSERT INTO bien_ban (worker_id, vi_pham_luc, trang_thai, tao_luc, anh) VALUES (1, '2026-12-30 01:00:00', 'nhap', '2026-12-31 00:00:00', '[]')",
                  "UPDATE su_kien_vi_pham SET trang_thai = 'dung', nguoi_xac_minh = 1, ly_do_xac_minh = 'x' WHERE khoa = 'a'")
        with self.assertRaises(RuntimeError) as cm:
            ha_cap(self.db, "0005_giam_sat")
        self.assertIn("0 vi phạm ghi bằng tay và 2 biên bản", str(cm.exception))
        self.lenh("DELETE FROM bien_ban", "INSERT INTO su_kien_vi_pham (khoa, loai, loai_ghi_tay, danh_tinh, mon_thieu, bat_dau_luc, trang_thai, chi_tiet, tao_luc) "
                  "VALUES ('c', 'ghi_tay', 'hut_thuoc', 'da_xac_dinh', '[]', '2026-12-31 01:00:00', 'dung', '{}', '2026-12-31 01:00:00')")
        truoc_ha = self.mot("SELECT * FROM su_kien_vi_pham ORDER BY id")
        with self.assertRaises(RuntimeError) as cm:
            ha_cap(self.db, "0005_giam_sat")
        self.assertIn("1 vi phạm ghi bằng tay và 0 biên bản", str(cm.exception))
        self.assertEqual((phien_ban_hien_tai(self.db.engine), self.mot("SELECT * FROM su_kien_vi_pham ORDER BY id")), ("0006_xu_ly_vi_pham", truoc_ha))
        self.assertIn("zalo_chat_id", self.cot("users"))  # chua doi gi

        self.lenh("DELETE FROM su_kien_vi_pham WHERE khoa = 'c'")
        ha_cap(self.db, "0005_giam_sat")
        self.assertEqual({b: set(self.cot(b)) for b in cot_cu}, cot_cu)
        self.assertFalse(self.cot("su_kien_vi_pham")["camera_id"]["nullable"])
        self.assertEqual(self.mot("SELECT telegram_chat_id FROM users"), [("12345",)])
        self.assertEqual({t for t in inspect(self.db.engine).get_table_names()} & {"bien_ban", "thong_bao"}, set())
        moi = self.mot(cu)
        self.assertEqual((moi[1], moi[0][:10] + moi[0][11:], moi[0][10]), (truoc[1], truoc[0][:10] + truoc[0][11:], "dung"))  # ket qua xac minh con
        nang_cap(self.db, "head")
        self.assertEqual(self.mot(cu), moi)


class SQLiteMigration0006Test(Migration0006Mixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "m6.db").as_posix()


@unittest.skipIf(SQLITE, "chi chay khi TEST_DATABASE_URL tro toi MariaDB")
class MariaDBMigration0006Test(Migration0006Mixin, unittest.TestCase):
    def setUp(self):
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)
        self.url = TEST_DB


del NoiLuuTest, PhanQuyenCase, ViPhamCase  # unittest khong chay lai lop nen nhap tu tep khac

if __name__ == "__main__":
    unittest.main()
