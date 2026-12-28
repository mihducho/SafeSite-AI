"""Test DA5a buoc 5 (docs/GIAM_SAT_PHONG_LAB.md): giam sat chay trong ung dung web, luu su kien vi pham vao CSDL. Camera, bo phat hien va khuon mat
gia; bo theo doi, trang thai do, danh tinh, su kien, luong ghi anh va clip la that. CSDL: tep SQLite tam hoac TEST_DATABASE_URL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_giam_sat_service.py"""
import json
import logging
import os
import sys
import tempfile
import threading
import time
import unittest
import warnings
from collections import Counter
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

warnings.filterwarnings("ignore", message=".*httpx.*")
logging.getLogger("uvicorn.error").setLevel(logging.ERROR)
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402

from app_helpers import PASSWORD, TEST_DB, add_admin, add_shift, add_worker, app_config, ca_ca_ngay, near, unit  # noqa: E402
from fakes import CAM_CFG, FULL, ZONE, FakeCapture  # noqa: E402
from test_danh_tinh import MatGia, tam_mat  # noqa: E402
from test_face import HEAD_FACE  # noqa: E402
from test_gate import AlwaysDetector, FakeEmbedder, FakeFaceDetector  # noqa: E402
from test_giam_sat import AO, CAO, DU, MU, NAMES, RONG, THIEU, ao, mu, nguoi  # noqa: E402

from app import giam_sat_service as dv  # noqa: E402
from app.db import Database, utcnow  # noqa: E402
from app.giam_sat_service import GiamSatService, MoHinh, trung_nguon  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import CameraGiamSat, FaceSample, Gate, PpeCheck, SuKienViPham  # noqa: E402
from app.services import vi_pham as vp  # noqa: E402
from app.services.nhan_dien import NhanDien, vector_to_embedding  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader  # noqa: E402
from src.checkpoint.detector import Detections  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.danh_tinh import GAN, NGHI_NGO, DoiDanhTinh  # noqa: E402
from src.giam_sat.ghi_su_kien import XuLySuKien  # noqa: E402
from src.giam_sat.nghi_ngo import NghiNgo  # noqa: E402
from src.giam_sat.quy_trinh import KetQua  # noqa: E402

A, B, LA = 1, 2, 9  # diem anh danh dau khuon mat: A = CN001, B = CN002, LA = khong co mau; 0 = khong thay mat
RUT = {"fps": 20, "cua_so_giay": 0.4, "so_khung_hop_le_toi_thieu": 2, "phu_cua_so": 0.5, "xac_nhan_thieu_giay": 0.3, "dong_sau_giay": 1.0,
       "mat_dau_giay": 0.5, "kiem_tra_lai_giay": 0.3, "clip_truoc_giay": 0.5, "clip_sau_giay": 0.4, "cho_nguoi_lai_giay": 0.5,
       "tach_ro_giay": 0.2, "vung": None, "conf": 0.35, "conf_theo_lop": {}, "luu_anh_ngay": 90, "bat": False, "nguon": "1"}
URL_GIA = "rtsp://admin:MatKhauGia123@192.0.2.10:554/cam/realmonitor?channel=1&subtype=0"
TEP_MAU = r"\d{4}-\d\d-\d\d/\d{6}_[0-9a-f]{12}\."


class MatApp(MatGia):
    def embed(self, ds):
        return np.array([near(int(v) - 1, seed=50) for v in ds], np.float32)


class PhatHienCanh:
    """Bo phat hien gia: canh cua khung nam trong diem anh (0, 0), kenh 2 = so thu tu trong DocGia.cac_canh."""
    names = NAMES

    def __init__(self, doc):
        self.doc = doc

    def __call__(self, khung):
        box, lop = [], []
        for _, b, do in self.doc.cac_canh[khung[0, 0, 2]]:
            box.append(b)
            lop.append(1)
            for d in do:
                box.append(mu(b) if d == "mu" else ao(b))
                lop.append(0 if d == "mu" else 2)
        return Detections(np.array(box, np.float32).reshape(-1, 4), np.array(lop, int), np.full(len(box), 0.9, np.float32))


class DocGia:
    """CameraReader gia. dat(canh): canh = [(khuon mat, box, cac mon dang mac)]; None = camera khong co hinh."""

    def __init__(self):
        self.cac_canh, self.so, self.id, self.loi, self.lan_mo, self.nguon, self.dang_mo = [[]], 0, 0, None, 0, None, 0

    def __call__(self, nguon, cam_cfg):
        self.nguon, self.lan_mo = nguon, self.lan_mo + 1
        return self

    def dat(self, canh):
        if canh is not None:
            self.cac_canh.append(canh)
        self.so = None if canh is None else len(self.cac_canh) - 1

    def start(self):
        if self.loi:
            raise CameraError(self.loi)
        self.dang_mo += 1
        return self

    def stop(self):
        self.dang_mo -= 1

    def wait_new(self, cu, timeout):
        so = self.so
        if so is None:
            time.sleep(0.02)
            return None
        k = np.zeros((CAO, RONG, 3), np.uint8)
        k[0, 0, 2] = so
        for ai, b, _ in self.cac_canh[so]:
            x, y = tam_mat(b)
            k[y, x, 0] = ai
        self.id += 1
        return self.id, k


def url_test(tmp: str) -> str:
    return TEST_DB if not TEST_DB.startswith("sqlite") else "sqlite:///" + (Path(tmp) / "a.db").as_posix()


class DichVuCase(unittest.TestCase):
    def setUp(self):
        tam = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tam.cleanup)
        self.cfg = app_config(url_test(tam.name), tam.name)
        self.cfg.settings["giam_sat"].update(RUT)
        self.cfg.settings["camera"]["reconnect_delay_s"] = 0.05
        self.cfg.giam_sat_source = "7"
        self.goc = Path(self.cfg.settings["paths"]["giam_sat"])
        self.db = Database(self.cfg.database_url)
        self.addCleanup(self.db.engine.dispose)
        with self.db.session() as s:
            self.a = add_worker(s, "CN001", "Nguyễn Văn An", face_index=0).id
            self.b = add_worker(s, "CN002", "Trần Văn Bình", face_index=1).id
        self.doc = DocGia()
        self.nd = NhanDien(self.cfg.settings["face"])
        for ten, gia_tri in (("THU_LAI_GIAY", 0.2), ("KHONG_HINH_GIAY", 0.3), ("XET_NGUON_GIAY", 0.1)):
            self.va(dv, ten, gia_tri)
        self.va(vp, "CHO_LAI_GIAY", (0.05,))
        self.va(mc, "THU_LAI_GIAY", 0.1)
        self.dv = None

    def va(self, *a, **kw):
        p = mock.patch.object(*a, **kw)
        p.start()
        self.addCleanup(p.stop)
        return p

    def mo_hinh(self, st):
        return MoHinh(PhatHienCanh(self.doc), MatApp(), MatApp(), MatApp(), MatApp())

    def bat(self, canh=(), **kw):
        self.doc.dat(None if canh is None else list(canh))
        self.dv = GiamSatService(self.cfg, self.db, self.nd, self.goc, **{"models_factory": self.mo_hinh, "reader_factory": self.doc, **kw})
        self.addCleanup(self.dv.stop)
        self.dv.start()
        return self.dv

    def cho(self, dk, giay=15.0):
        het = time.monotonic() + giay
        while time.monotonic() < het:
            if x := dk():
                return x
            time.sleep(0.02)
        self.fail(f"het {giay} giay: {self.dv and self.dv.trang_thai()}, {[vars(e) for e in self.ds()]}")

    def ds(self) -> list:
        with self.db.session() as s:
            return s.scalars(select(SuKienViPham).order_by(SuKienViPham.id)).all()

    def tep(self) -> list:
        return sorted(p.relative_to(self.goc).as_posix() for p in self.goc.rglob("*") if p.is_file()) if self.goc.exists() else []

    def mot(self, dk=lambda e: True):
        """Cho toi khi co dung 1 su kien thoa dk."""
        return self.cho(lambda: (d := self.ds()) and len(d) == 1 and dk(d[0]) and d[0])


class LuuSuKienTest(DichVuCase):
    box = nguoi()

    def test_mo_dong_co_anh_clip_dung_nguoi_dung_gio(self):
        self.bat([(A, self.box, ("ao",))])
        e = self.mot(lambda e: e.anh)
        self.assertEqual((e.worker_id, e.nguoi_ai_doan, e.danh_tinh, e.loai, e.trang_thai, e.mon_thieu, e.ket_thuc_luc),
                         (self.a, self.a, "da_xac_dinh", "thieu_bao_ho", "cho_xac_minh", [MU], None))
        self.assertLess(abs((utcnow() - e.bat_dau_luc).total_seconds()), 15)
        st = self.dv.trang_thai()
        self.assertEqual((st["trang_thai"], st["loi"], st["mat_camera"], st["so_nguoi"]), ("dang_chay", None, False, 1))
        self.doc.dat([(A, self.box, ("ao", "mu"))])
        e = self.mot(lambda e: e.ket_thuc_luc and e.clip)
        self.assertGreater(e.ket_thuc_luc, e.bat_dau_luc)
        self.assertEqual((e.chi_tiet["ly_do_dong"], e.chi_tiet["da_gop"]), ("du_do", []))
        self.assertRegex(e.anh, TEP_MAU + "jpg")
        self.assertRegex(e.clip, TEP_MAU + "mp4")
        self.assertEqual(self.tep(), sorted([e.anh, e.clip]))
        self.assertGreater(self.cho(lambda: self.dv.trang_thai()["khung_giay"]), 1)
        with self.db.session() as s:
            self.assertEqual([(c.nguon, c.xoay, c.vung, c.do_bat_buoc, c.bat) for c in s.scalars(select(CameraGiamSat))], [(None,) * 5])

    def test_nhan_ten_sau_khi_mo_thi_cap_nhat_cung_dong(self):
        self.bat([(LA, self.box, ("ao",))])
        e = self.mot(lambda e: e.anh)
        self.assertEqual((e.danh_tinh, e.worker_id, e.diem), ("chua_ro", None, None))
        self.doc.dat([(A, self.box, ("ao",))])
        e2 = self.mot(lambda e: e.worker_id)
        self.assertEqual((e2.id, e2.worker_id, e2.danh_tinh), (e.id, self.a, "da_xac_dinh"))

    def test_tat_giua_chung_dong_su_kien_va_ghi_du_tep(self):
        self.bat([(A, self.box, ("mu",))])
        self.mot()
        self.dv.stop()
        e = self.ds()[0]
        self.assertEqual((e.chi_tiet["ly_do_dong"], e.mon_thieu), ("dung_chuong_trinh", [AO]))
        self.assertIsNotNone(e.ket_thuc_luc)
        self.assertEqual(self.tep(), sorted([e.anh, e.clip]))
        self.assertEqual((self.dv.trang_thai()["trang_thai"], self.doc.dang_mo), ("tat", 0))
        self.assertFalse([t.name for t in threading.enumerate() if t.name in ("giam-sat", "giam-sat-csdl", "ghi-minh-chung")])

    def test_khoi_dong_lai_khong_trung_ten_tep(self):
        self.bat([(A, self.box, ("ao",))])
        self.mot()
        self.dv.stop()
        self.bat([(A, self.box, ("ao",))])
        self.cho(lambda: len(self.ds()) == 2)
        self.dv.stop()
        self.assertEqual(self.tep(), sorted(x for e in self.ds() for x in (e.anh, e.clip)))
        self.assertEqual(len(self.tep()), 4)

    def test_them_mau_khuon_mat_khi_dang_chay(self):
        with self.db.session() as s:
            moi = add_worker(s, "CN003", "Lê Văn Cường").id
        self.bat([(3, self.box, ("ao",))])
        self.assertEqual(self.mot().danh_tinh, "chua_ro")
        with self.db.session() as s:
            s.add_all(FaceSample(worker_id=moi, embedding=vector_to_embedding(near(2, seed=k)), quality=0.9, thumb_path="x", source="upload")
                      for k in range(3))
            s.commit()
        self.nd.xoa_bo_nho_dem()  # nhu DangKyMat lam khi them mau
        self.assertEqual(self.mot(lambda e: e.worker_id).worker_id, moi)

    def test_khong_co_vector_trong_csdl(self):
        self.bat([(A, self.box, ())])
        self.mot(lambda e: e.clip)
        self.dv.stop()
        chu = json.dumps([{k: str(v) for k, v in vars(e).items()} for e in self.ds()])
        for x in ("array", "[[", "embedding", "vector"):
            self.assertNotIn(x, chu)


class MatHinhTest(DichVuCase):
    box = nguoi()

    def test_mat_hinh_dong_su_kien_roi_nguoi_khac_dung_cung_cho(self):
        """Nguoi moi dung dung cho nguoi cu (cung ma theo doi): luc chua thay mat phai la chua ro, khong mang ten nguoi cu."""
        self.bat([(A, self.box, ("ao",))])
        self.mot(lambda e: e.worker_id)
        self.doc.dat(None)
        e = self.mot(lambda e: e.ket_thuc_luc and e.clip)  # clip ghi voi phan da co
        self.assertEqual((e.chi_tiet["ly_do_dong"], e.worker_id), ("mat_hinh", self.a))
        st = self.dv.trang_thai()
        self.assertEqual((st["mat_camera"], st["so_nguoi"], st["khung_giay"]), (True, 0, None))
        self.assertIn("Mất kết nối camera", st["loi"])
        dong_luc = e.ket_thuc_luc
        self.doc.dat([(0, self.box, ("ao",))])
        self.cho(lambda: len(self.ds()) == 2)
        cu, moi = self.ds()
        self.assertEqual((moi.danh_tinh, moi.worker_id, moi.nguoi_ai_doan), ("chua_ro", None, None))
        self.assertEqual((cu.worker_id, cu.ket_thuc_luc), (self.a, dong_luc))
        self.doc.dat([(B, self.box, ("ao",))])
        self.cho(lambda: self.ds()[1].worker_id == self.b)
        self.assertEqual(self.dv.trang_thai()["loi"], None)

    def test_mat_hinh_ngan_nguoi_khac_khong_nhan_su_kien_dang_mo(self):
        """Mat hinh chua toi dong_sau_giay: su kien cua A chua dong, nhung nguoi moi khong duoc noi tiep su kien do."""
        self.cfg.settings["giam_sat"]["dong_sau_giay"] = 3.0
        self.bat([(A, self.box, ("ao",))])
        self.mot(lambda e: e.worker_id)
        self.doc.dat(None)
        time.sleep(0.8)
        self.assertIsNone(self.ds()[0].ket_thuc_luc)
        self.doc.dat([(B, self.box, ("ao",))])
        self.cho(lambda: {e.worker_id for e in self.ds()} == {self.a, self.b})
        e = self.cho(lambda: (x := self.ds()[0]).ket_thuc_luc and x)
        self.assertEqual((e.worker_id, e.chi_tiet["ly_do_dong"] in ("mat_dau", "chua_ro")), (self.a, True))

    def test_camera_mat_lau_thi_mo_lai(self):
        self.va(dv, "MO_LAI_GIAY", 1.5)
        self.bat([])
        self.cho(lambda: self.dv.trang_thai()["trang_thai"] == "dang_chay")
        self.doc.dat(None)
        self.cho(lambda: self.doc.lan_mo >= 2)


class LoiTest(DichVuCase):
    box = nguoi()

    def test_loi_camera_tu_thu_lai_va_khong_lo_mat_khau(self):
        self.cfg.giam_sat_source = URL_GIA
        self.doc.loi = f"Khong mo duoc nguon hinh: {URL_GIA} (sai mat khau MatKhauGia123)"
        with self.assertLogs("uvicorn.error", "INFO") as log:
            self.bat([(A, self.box, ("ao",))])
            st = self.cho(lambda: (x := self.dv.trang_thai())["mat_camera"] and x)
            self.assertEqual((st["trang_thai"], st["nguon"]), ("loi", "rtsp://admin:****@192.0.2.10:554/..."))
            self.doc.loi = None
            self.mot(lambda e: e.anh)
            self.dv.stop()
        with self.db.session() as s:
            chu = [str(vars(x)) for bang in (CameraGiamSat, SuKienViPham) for x in s.scalars(select(bang))]
        self.assertNotIn("MatKhauGia", json.dumps([st, self.dv.trang_thai(), log.output, chu, repr(self.cfg)], ensure_ascii=False))
        self.assertEqual(len(chu), 2)

    def test_loi_mo_hinh_tu_thu_lai(self):
        lan = []

        def nap(st):
            lan.append(1)
            if len(lan) < 3:
                raise FileNotFoundError("thieu best_openvino_model")
            return self.mo_hinh(st)
        self.bat([(A, self.box, ("ao",))], models_factory=nap)
        st = self.cho(lambda: (x := self.dv.trang_thai())["trang_thai"] == "loi" and x)
        self.assertIn("thieu best_openvino_model", st["loi"])
        self.mot()
        self.assertEqual((len(lan), self.dv.trang_thai()["trang_thai"], self.dv.trang_thai()["loi"]), (3, "dang_chay", None))

    def test_loi_khi_xu_ly_khung_thi_lam_lai(self):
        self.bat([(A, self.box, ("ao",))])
        self.mot(lambda e: e.anh)
        with mock.patch.object(XuLySuKien, "khung", side_effect=RuntimeError("hong")):
            self.cho(lambda: "hong" in (self.dv.trang_thai()["loi"] or ""))
        self.cho(lambda: self.dv.trang_thai()["trang_thai"] == "dang_chay")
        self.assertIsNotNone(self.cho(lambda: self.ds()[0].ket_thuc_luc))

    def test_o_dia_loi_roi_ghi_lai(self):
        that = os.replace
        hong = threading.Event()
        hong.set()

        def thay(a, b):
            if hong.is_set() and str(b).endswith(".jpg"):
                raise OSError(28, "No space left on device")
            return that(a, b)
        with mock.patch.object(mc.os, "replace", thay):
            self.bat([(A, self.box, ("ao",))])
            st = self.cho(lambda: (x := self.dv.trang_thai())["loi"] and x)
            self.assertIn("không ghi được anh, sẽ thử lại", st["loi"])
            self.assertEqual(st["trang_thai"], "dang_chay")
            self.assertIsNone(self.mot().anh)  # chua ghi duoc tep thi CSDL chua co duong dan
            hong.clear()
            e = self.mot(lambda e: e.anh)
            self.assertTrue((self.goc / e.anh).is_file())
            self.cho(lambda: self.dv.trang_thai()["loi"] is None)
        self.assertEqual(self.dv.trang_thai()["so_tep_mat"], 0)

    def test_csdl_loi_roi_hoi_phuc_khong_mat_khong_trung(self):
        """Ca hai kieu loi: truoc khi ghi, va mat ket noi NGAY SAU khi CSDL da commit (khong biet da ghi hay chua)."""
        that, dem = vp.HangChoGhi._ghi, Counter()
        hong = threading.Event()
        hong.set()

        def ghi(hang, khoa, v):
            if hong.is_set():
                dem["truoc"] += 1
                raise OperationalError("INSERT", {}, Exception("Can't connect to 127.0.0.1"))
            that(hang, khoa, v)
            dem["duoc"] += 1
            if dem["duoc"] in (1, 3):
                raise OperationalError("COMMIT", {}, Exception("Lost connection"))
        with mock.patch.object(vp.HangChoGhi, "_ghi", ghi):
            self.bat([(A, self.box, ("ao",)), (B, nguoi(900), ("ao", "mu"))])
            st = self.cho(lambda: (x := self.dv.trang_thai())["so_cho_luu"] and x["loi"] and x)
            self.assertNotIn("127.0.0.1", st["loi"])
            self.doc.dat([(A, self.box, ("ao", "mu")), (B, nguoi(900), ("mu",))])
            self.cho(lambda: self.dv.trang_thai()["so_cho_luu"] >= 2)
            time.sleep(0.6)
            self.assertEqual((self.ds(), self.tep()), ([], []))  # chua co trong CSDL thi chua co tep nao
            hong.clear()
            self.cho(lambda: len(self.ds()) == 2 and all(e.anh and e.clip for e in self.ds()))
            self.dv.stop()
        ds = self.ds()
        self.assertEqual([(e.worker_id, e.mon_thieu, e.chi_tiet["ly_do_dong"]) for e in ds],
                         [(self.a, [MU], "du_do"), (self.b, [AO], "dung_chuong_trinh")])
        self.assertEqual(self.tep(), sorted(x for e in ds for x in (e.anh, e.clip)))
        self.assertGreater(dem["truoc"], 1)
        self.assertEqual(self.dv.trang_thai()["so_bi_bo"], 0)

    def test_trung_nguon_cong_thi_khong_mo_camera(self):
        self.cfg.giam_sat_source = " 0 "
        with self.db.session() as s:
            s.add(Gate(name="Cổng", camera_source="0", zone=ZONE, rotate=0))
            s.commit()
        self.bat([])
        st = self.cho(lambda: (x := self.dv.trang_thai())["trang_thai"] == "loi" and x)
        self.assertIn("trùng camera của cổng", st["loi"])
        time.sleep(0.6)
        self.assertEqual(self.doc.lan_mo, 0)

    def test_cong_doi_sang_camera_giam_sat_dang_dung_thi_nhuong(self):
        cong = SimpleNamespace(trang_thai="dang_chay", source="0", camera_lost=lambda: False)
        self.bat([], cong=cong)
        self.cho(lambda: self.doc.dang_mo == 1)
        cong.source = "7"
        self.cho(lambda: "trùng camera" in (self.dv.trang_thai()["loi"] or "") and self.doc.dang_mo == 0)

    def test_so_nguon(self):
        for a, b, kq in (("0", "0", True), ("0", "1", False), (URL_GIA, URL_GIA.replace("admin:MatKhauGia123", "xem:khac"), True),
                         (URL_GIA, URL_GIA.replace(":554", ""), True), (URL_GIA, URL_GIA.replace("subtype=0", "subtype=1"), False),
                         ("data/x.mp4", str(Path("data/x.mp4").resolve()), True), ("0", None, False)):
            with self.subTest(b=b):
                self.assertEqual(trung_nguon(a, b), kq)

    def test_camera_tat_rieng_trong_csdl(self):
        with self.db.session() as s:
            s.add(CameraGiamSat(ten="Lab", bat=False))
            s.commit()
        self.bat([])
        self.cho(lambda: not self.dv._luong.is_alive())
        self.assertEqual((self.dv.trang_thai()["trang_thai"], self.doc.lan_mo), ("tat", 0))

    def test_cau_hinh_trong_csdl_duoc_dung(self):
        self.cfg.giam_sat_source = None
        vung = [[0, 0], [1, 0], [1, 1], [0, 1]]
        with self.db.session() as s:
            s.add(CameraGiamSat(ten="Lab", nguon="data/x.mp4", xoay=90, vung=vung, do_bat_buoc=[AO]))
            s.commit()
        d = GiamSatService(self.cfg, self.db, self.nd, self.goc)
        st, nguon, xoay = d._cau_hinh()
        self.assertEqual((nguon, xoay, st["giam_sat"]["vung"], st["ppe"]["required"]), ("data/x.mp4", 90, vung, [AO]))
        self.assertEqual((self.cfg.settings["giam_sat"]["vung"], self.cfg.settings["ppe"]["required"]), (None, [MU, AO]))
        self.cfg.giam_sat_source = "5"
        self.assertEqual(d._cau_hinh()[1], "5")  # .env duoc uu tien


class NoiLuuTest(DichVuCase):
    """Kich ban theo thoi gian ao (nhu GhiSuKienTest cua buoc 4) qua XuLySuKien, luong ghi anh va hang cho CSDL that."""

    def setUp(self):
        super().setUp()
        st = {**self.cfg.settings, "giam_sat": {**self.cfg.settings["giam_sat"], "fps": 5, "xac_nhan_thieu_giay": 3.0, "dong_sau_giay": 10.0,
                                                "mat_dau_giay": 1.0, "clip_truoc_giay": 5, "clip_sau_giay": 5}}
        with self.db.session() as s:
            cam = CameraGiamSat(ten="Lab")
            s.add(cam)
            s.commit()
        self.hang = vp.HangChoGhi(self.db, lambda k: self.xl.minh_chung.duoc_ghi(self.nl.so_cua(k))).start()
        self.addCleanup(self.hang.dong)
        self.moc = utcnow() - timedelta(minutes=10)
        self.nl = vp.NoiLuuViPham(self.hang, cam.id, dv.mui_gio(st["attendance"]), {"CN001": self.a, "CN002": self.b}, lambda: self.moc)
        self.xl = XuLySuKien(st, mc.MinhChung(self.goc, st, MatApp(), self.nl.dat_ten, cho_phep=True), self.nl)
        self.i = 0

    def chay(self, giay, trang_thai, *doi, xoa=False):
        kq = SimpleNamespace(nguoi=[SimpleNamespace(ma=1, vi_tri=0)], moi_nguoi=np.array([nguoi()], np.float32))
        for j in range(round(giay * 5)):
            dd = [DoiDanhTinh(self.i / 5, 1, ten, ld, 0.5) for ten, ld in doi] if j == 0 else []
            ma_xoa = frozenset({1} if xoa and j == 0 else ())
            self.xl.khung(self.i / 5, np.zeros((CAO, RONG, 3), np.uint8),
                          KetQua(kq, {1: dict(zip((MU, AO), trang_thai))}, [], {}, dd, NghiNgo(frozenset(), ma_xoa)))
            self.i += 1
        self.assertTrue(self.hang.cho_xong(10))

    def dong(self):
        self.xl.dong_su_kien(self.xl.giay, "dung_chuong_trinh")
        self.hang.cho_xong(10)
        self.xl.dong()
        self.assertTrue(self.hang.cho_xong(10))

    def test_lap_chi_ghi_mon_thieu_cua_lan_do(self):
        self.kich_ban_lap()
        self.dong()
        e, luc = self.ds()[0], 0.2 + 20 + 3
        self.assertEqual(sorted(e.mon_thieu), sorted([MU, AO]))
        self.assertEqual(e.chi_tiet["lap_lai"], [{"giay": luc, "mon": MU}])
        self.assertEqual(e.chi_tiet["lap_lai_giay"], [luc])
        self.assertAlmostEqual((e.ket_thuc_luc - self.moc).total_seconds(), 10.2, 2)  # lan lap khong doi gio cua su kien

    def test_script_in_dung_mon_cua_lan_lap(self):
        from scripts.xem_giam_sat import GhiSuKien
        with mock.patch("builtins.print") as p, tempfile.TemporaryDirectory() as t:
            st = {**self.cfg.settings, "giam_sat": {**self.cfg.settings["giam_sat"], "xac_nhan_thieu_giay": 3.0, "clip_sau_giay": 1}}
            g = GhiSuKien(Path(t) / "sk", st, "thu", MatApp())
            self.xl.minh_chung.dong()
            self.xl = g.xu_ly
            self.kich_ban_lap()
            g.dong()
            js = json.loads((Path(t) / "sk" / "su_kien_001.json").read_text(encoding="utf-8"))
        dong = [c.args[0] for c in p.call_args_list if "LẶP" in c.args[0]]
        self.assertEqual(len(dong), 1)
        self.assertTrue(dong[0].endswith("LẶP sự kiện 1: CN001, thiếu mũ"), dong)
        self.assertEqual([x["mon"] for x in js["chi_tiet"]["lap_lai"]], [MU])

    def kich_ban_lap(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        for giay, tt in ((10, (THIEU, THIEU)), (10, (DU, DU)), (10, (THIEU, DU))):
            self.chay(giay, tt)  # doan cuoi: chi thao mu

    def test_noi_lai_mo_lai_cung_dong(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        self.chay(12, ("CHUA_RO", DU))
        e, = self.ds()
        self.assertEqual((e.chi_tiet["ly_do_dong"], e.ket_thuc_luc is None), ("chua_ro", False))
        self.chay(5, (THIEU, DU))
        e2, = self.ds()
        self.assertEqual((e2.id, e2.ket_thuc_luc, e2.chi_tiet["so_lan_noi_lai"], e2.chi_tiet["ly_do_dong"]), (e.id, None, 1, None))

    def test_gop_xoa_dong_va_tep_cua_su_kien_sau(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        self.chay(12, (THIEU, DU), (None, NGHI_NGO), xoa=True)  # mat ten: mo su kien chua ro
        self.assertEqual([e.danh_tinh for e in self.ds()], ["da_xac_dinh", "chua_ro"])
        self.cho(lambda: len(self.tep()) == 4)
        self.chay(5, (THIEU, DU), ("CN001", GAN))
        self.dong()
        e, = self.ds()
        self.assertEqual((e.worker_id, e.danh_tinh), (self.a, "da_xac_dinh"))
        self.assertEqual([(x["mon_thieu"], x["ma_theo_doi"]) for x in e.chi_tiet["da_gop"]], [([MU], [1])])
        self.assertEqual(self.tep(), sorted([e.anh, e.clip]))

    def test_hang_cho_co_gioi_han_va_dem(self):
        hang = vp.HangChoGhi(self.db, toi_da=3)
        for i in range(5):
            hang.luu(f"k{i}", {"n": 1})
        hang.luu("k0", {"n": 2})  # su kien da co trong hang: thay bang trang thai moi, khong tinh them cho
        hang.xoa("k9")            # lenh xoa khong bao gio bi bo
        self.assertEqual((hang.so_bi_bo, hang.so_cho, list(hang._cho), hang._cho["k0"].luu), (2, 4, ["k0", "k1", "k2", "k9"], {"n": 2}))

    def test_loi_khong_phai_ket_noi_khong_chan_ca_hang(self):
        moc = utcnow()
        tot = dict(camera_id=self.nl.camera_id, loai="thieu_bao_ho", worker_id=self.a, danh_tinh="da_xac_dinh", diem=0.5, nguoi_ai_doan=999,
                   mon_thieu=[MU], bat_dau_luc=moc, ket_thuc_luc=None, chi_tiet={})
        self.hang.luu("a" * 32, {**tot, "bat_dau_luc": moc.replace(tzinfo=None)})  # ghi se bao loi
        self.hang.luu("b" * 32, tot)
        self.assertTrue(self.hang.cho_xong(10))
        e, = self.ds()
        self.assertEqual((e.khoa, e.worker_id, e.nguoi_ai_doan, self.hang.so_bi_bo), ("b" * 32, self.a, None, 1))  # cong nhan 999 khong co


class UngDungTest(DichVuCase):
    """Qua create_app: cong va web khong bi anh huong."""

    def ung_dung(self, **kw):
        app = create_app(self.cfg, giam_sat_models=self.mo_hinh, giam_sat_reader=self.doc, **{"start_gate": False, **kw})
        self.addCleanup(app.state.db.engine.dispose)
        c = TestClient(app)
        c.__enter__()
        self.addCleanup(c.__exit__, None, None, None)
        with self.db.session() as s:
            add_admin(s)
        self.assertEqual(c.post("/api/dang-nhap", json={"username": "admin", "password": PASSWORD}).status_code, 200)
        return app, c

    def test_mac_dinh_tat_ung_dung_nhu_cu(self):
        app, c = self.ung_dung()
        st = c.get("/api/giam-sat/trang-thai").json()
        self.assertEqual((st["trang_thai"], st["loi"], st["so_cho_luu"], st["nguon"]), ("tat", None, 0, None))
        self.assertEqual((app.state.giam_sat._luong, self.doc.lan_mo, self.goc.exists()), (None, 0, False))
        with self.db.session() as s:
            self.assertEqual(s.scalars(select(CameraGiamSat)).all(), [])

    def test_bien_env_uu_tien_hon_settings(self):
        for yaml, env, kq in ((False, None, False), (True, None, True), (True, False, False), (False, True, True)):
            self.cfg.settings["giam_sat"]["bat"], self.cfg.giam_sat_enabled = yaml, env
            self.assertEqual(GiamSatService(self.cfg, self.db, self.nd, self.goc).bat, kq)

    def test_doc_bien_env(self):
        from app.config import load_app_config
        tep = self.goc.parent / "thu.env"
        for chu, nguon, bat in (("", None, None), ("GIAM_SAT_SOURCE=3\nGIAM_SAT_ENABLED=1\n", "3", True), ("GIAM_SAT_ENABLED=0\n", None, False)):
            tep.write_text(chu, encoding="utf-8")
            with mock.patch.dict(os.environ):
                for ten in ("GIAM_SAT_SOURCE", "GIAM_SAT_ENABLED"):
                    os.environ.pop(ten, None)
                with mock.patch("starlette.config.environ", os.environ):
                    c = load_app_config(tep)
            self.assertEqual((c.giam_sat_source, c.giam_sat_enabled), (nguon, bat))

    def test_giam_sat_hong_cong_van_xu_ly_luot(self):
        s = self.cfg.settings
        s["checkpoint"]["timeout_s"] = 0.3
        s["gate"].update(che_do="khuon_mat_bao_ho", idle_max_fps=200, trigger_frames=3, cooldown_seconds=4)
        self.cfg.giam_sat_enabled = True
        with self.db.session() as d:
            add_shift(d)
            ca_ca_ngay(d)
            d.add(Gate(name="Cổng test", camera_source="0", zone=ZONE, rotate=0))
            d.commit()
        for ten, sua in (("mo hinh", {"giam_sat_models": mock.Mock(side_effect=RuntimeError("hong mo hinh"))}),
                         ("camera", {"giam_sat_reader": mock.Mock(side_effect=CameraError("khong mo duoc"))})):
            with self.subTest(ten):
                app = create_app(self.cfg, start_gate=True, face_models=None,
                                 gate_models=lambda: (AlwaysDetector(FULL), FakeFaceDetector([HEAD_FACE]), FakeEmbedder()),
                                 reader_factory=lambda src, cam: CameraReader(src, CAM_CFG, capture_factory=lambda _: FakeCapture(read_delay=0.01)),
                                 **{"giam_sat_models": self.mo_hinh, "giam_sat_reader": self.doc, **sua})
                with TestClient(app) as c:
                    self.cho(lambda: app.state.gate.last_event)
                    self.cho(lambda: app.state.giam_sat.trang_thai()["trang_thai"] == "loi")
                    self.assertEqual((app.state.gate.status()["trang_thai"], c.get("/api/toi").status_code), ("dang_chay", 401))
                app.state.db.engine.dispose()
        with self.db.session() as d:
            self.assertGreaterEqual(len(d.scalars(select(PpeCheck)).all()), 2)

    def test_khoi_dong_dong_su_kien_lan_truoc_tat_dot_ngot(self):
        moc = utcnow() - timedelta(hours=1)
        with self.db.session() as s:
            cam = CameraGiamSat(ten="Lab")
            s.add(cam)
            s.flush()
            chung = dict(camera_id=cam.id, loai="thieu_bao_ho", danh_tinh="chua_ro", mon_thieu=[MU, AO], bat_dau_luc=moc, trang_thai="cho_xac_minh")
            s.add(SuKienViPham(khoa="mo", **chung, chi_tiet={"moc_luc": moc.isoformat(), "ly_do_dong": None, "mon": {
                MU: {"thay_cuoi_giay": 40.5, "ket_thuc_giay": None}, AO: {"thay_cuoi_giay": 9, "ket_thuc_giay": 9, "ly_do": "du_do"}}}))
            s.add(SuKienViPham(khoa="dong", ket_thuc_luc=moc, chi_tiet={"ly_do_dong": "du_do"}, **chung))
            s.commit()
        self.ung_dung()
        mo, dong = self.ds()
        self.assertEqual((mo.ket_thuc_luc - moc).total_seconds(), 40.5)
        self.assertEqual((mo.chi_tiet["ly_do_dong"], mo.chi_tiet["mon"][MU]["ly_do"], mo.chi_tiet["mon"][AO]["ly_do"]),
                         ("tat_dot_ngot", "tat_dot_ngot", "du_do"))
        self.assertEqual((dong.ket_thuc_luc, dong.chi_tiet["ly_do_dong"]), (moc, "du_do"))


class SoLuongTest(unittest.TestCase):
    def test_nap_mo_hinh_tra_lai_so_luong_cho_ca_tien_trinh(self):
        """Gia lap dung viec Ultralytics va bo OpenVINO lam: OpenCV va torch ve 1 luong."""
        import torch
        st = app_config(tmp=tempfile.gettempdir()).settings
        truoc_cv, ra = cv2.getNumThreads(), {}

        def yolo(_):
            cv2.setNumThreads(1)
            torch.set_num_threads(1)
            return PhatHienCanh(None)

        def chay():
            dv._luong_torch(3)
            with mock.patch("src.checkpoint.detector.tao_detector_giam_sat", yolo), \
                    mock.patch("src.face.face_detector.face_detector_from_settings", lambda f: object()), \
                    mock.patch("src.face.face_embedder.face_embedder_from_settings", lambda f: object()), \
                    mock.patch("src.face.recognizers.factory.tao_bo_nhan_dang_cong", lambda f, e: object()):
                m = dv.nap_mo_hinh(st)
            ra.update(cv=cv2.getNumThreads(), luong_nay=torch.get_num_threads(), luong_moi=dv._luong_torch(), rieng=m.tim_mat is not m.tim_mat_anh)
        goc = dv._luong_torch()
        t = threading.Thread(target=chay)
        t.start()
        t.join()
        dv._luong_torch(goc)
        cv2.setNumThreads(truoc_cv)
        self.assertEqual(ra, {"cv": st["face"]["opencv_threads"], "luong_nay": 1, "luong_moi": 3, "rieng": True})


assert unit(0).shape == (128,)
if __name__ == "__main__":
    unittest.main()
