"""Test DA5a buoc 6 (docs/GIAM_SAT_PHONG_LAB.md): thong bao vi pham va trang thai giam sat qua WebSocket, hinh truc tiep /stream/giam-sat.
Camera, bo phat hien, khuon mat gia nhu test_giam_sat_service.py; phan con lai la that.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_thong_bao_giam_sat.py"""
import contextlib
import json
import sys
import threading
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_giam_sat_service as goc  # noqa: E402
from app_helpers import FAST_HASH, PASSWORD  # noqa: E402
from fakes import ZONE  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from test_giam_sat import AO, DU, MU, THIEU, nguoi  # noqa: E402
from test_giam_sat_service import A, B, LA, URL_GIA  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, VAI_TRO  # noqa: E402

from app import giam_sat_service as dv  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Gate, SuKienViPham, Team, User, Worker  # noqa: E402
from app.routers.ws import su_kien_giam_sat  # noqa: E402
from app.services import vi_pham as vp  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.danh_tinh import GAN, NGHI_NGO  # noqa: E402
from src.giam_sat.theo_doi import KetQuaKhung, Nguoi  # noqa: E402
from src.giam_sat.trang_thai_nguoi import CHUA_RO  # noqa: E402
from src.utils.visualize import RED  # noqa: E402

TRUONG = {"loai", "loai_vi_pham", "id", "thay_doi", "cong_nhan", "mon_thieu", "bat_dau_luc", "ket_thuc_luc"}


class EventsGia:
    """Thay Broadcaster. Nhan tin thi doc CSDL bang mot phien KHAC: chi thay nhung gi da commit."""

    def __init__(self, db):
        self.db, self.ds, self.hong = db, [], False

    def publish_threadsafe(self, ev, to=None):
        if self.hong:
            raise RuntimeError("hong")
        with self.db.session() as s:
            self.ds.append((ev, to, s.get(SuKienViPham, ev["id"])))

    @property
    def loai(self) -> list:
        return [x for ev, _, _ in self.ds for x in ev["thay_doi"]]


class CoTo(goc.DichVuCase):
    box = nguoi()

    def setUp(self):
        super().setUp()
        with self.db.session() as s:
            to = [Team(name=f"Tổ {i}") for i in (1, 2)]
            s.add_all(to)
            s.flush()
            self.to_a, self.to_b = to[0].id, to[1].id
            s.get(Worker, self.a).team_id, s.get(Worker, self.b).team_id = self.to_a, self.to_b
            s.commit()
        self.ev = EventsGia(self.db)


class TinViPhamTest(CoTo):
    def test_gui_sau_khi_commit_dung_loai_dung_noi_dung(self):
        self.bat([(A, self.box, ("ao",))], events=self.ev)
        self.mot(lambda e: e.anh and e.clip)
        self.doc.dat([(A, self.box, ("ao", "mu"))])
        self.mot(lambda e: e.ket_thuc_luc)
        self.dv.stop()
        self.assertEqual((self.ev.loai[0], sorted(self.ev.loai)), ("mo", ["anh", "clip", "dong", "mo"]))
        for ev, to, e in self.ev.ds:
            self.assertEqual((set(ev), ev["loai"], ev["mon_thieu"], to), (TRUONG, "vi_pham", [MU], self.to_a))
            self.assertEqual(ev["cong_nhan"], {"ma": "CN001", "ten": "Nguyễn Văn An"})
            self.assertEqual(datetime.fromisoformat(ev["bat_dau_luc"]), e.bat_dau_luc.replace(microsecond=0))
            self.assertTrue(ev["bat_dau_luc"].endswith("+07:00"))
            for loai, da_co in (("anh", e.anh), ("clip", e.clip), ("dong", e.ket_thuc_luc and ev["ket_thuc_luc"])):
                if loai in ev["thay_doi"]:
                    self.assertIsNotNone(da_co, loai)

    def test_chua_ro_roi_co_ten(self):
        self.bat([(LA, self.box, ("ao",))], events=self.ev)
        self.mot(lambda e: e.clip)
        self.doc.dat([(A, self.box, ("ao",))])
        self.mot(lambda e: e.worker_id)
        self.dv.stop()
        ev, to, _ = self.ev.ds[0]
        self.assertEqual((ev["thay_doi"], ev["cong_nhan"], to), (["mo"], None, None))
        self.assertEqual([(ev["cong_nhan"]["ma"], to) for ev, to, _ in self.ev.ds if "danh_tinh" in ev["thay_doi"]], [("CN001", self.to_a)])

    def test_loi_khi_gui_khong_anh_huong_viec_luu(self):
        self.ev.hong = True
        with self.assertLogs("uvicorn.error", "WARNING") as log:
            self.bat([(A, self.box, ("ao",))], events=self.ev)
            self.mot(lambda e: e.anh and e.clip)
            st = self.dv.trang_thai()
        self.assertEqual((st["trang_thai"], st["loi"], st["so_bi_bo"], st["van_de"]), ("dang_chay", None, 0, []))
        self.assertTrue(any("khong gui duoc thong bao" in x for x in log.output))

    def test_mat_ket_noi_luc_commit_van_bao_dung_mot_lan(self):
        """CSDL da commit nhung ung dung nhan loi: ghi lai thi khong con gi de doi, van phai bao la da mo."""
        that, lan = Session.commit, []

        def commit(s):
            that(s)
            if threading.current_thread().name == "giam-sat-csdl" and not lan:
                lan.append(1)
                raise OperationalError("COMMIT", {}, Exception("Lost connection"))
        with mock.patch.object(Session, "commit", commit):
            self.bat([(A, self.box, ("ao",))], events=self.ev)
            self.mot(lambda e: e.clip)
            self.dv.stop()
        self.assertEqual((lan, self.ev.loai.count("mo"), len(self.ds())), ([1], 1, 1))


class LoaiThayDoiTest(goc.NoiLuuTest):
    """Thoi gian ao, hang cho CSDL that."""

    def setUp(self):
        super().setUp()
        self.tin = []
        self.hang.khi_doi = lambda tin, to: self.tin.append((tin["id"], *(x for x in tin["thay_doi"] if x not in ("anh", "clip"))))

    def lay(self) -> list:
        ra, self.tin = [x for x in self.tin if len(x) > 1], []
        return ra

    def test_moi_loai_thay_doi_cua_mot_su_kien(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        for giay, tt, doi in ((5, (THIEU, DU), "mo"), (5, (THIEU, THIEU), "mon_thieu"), (12, (CHUA_RO, CHUA_RO), "dong"), (5, (THIEU, DU), "mo_lai"),
                              (5, (DU, DU), "dong"), (5, (THIEU, DU), "lap"), (5, (CHUA_RO, DU), None), (5, (THIEU, DU), None), (5, (DU, DU), None)):
            self.chay(giay, tt)
            e, = self.ds()
            self.assertEqual(self.lay(), [(e.id, doi)] if doi else [], (tt, doi))

    def test_gop_thi_bao_su_kien_bi_xoa(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        self.chay(12, (THIEU, DU), (None, NGHI_NGO), xoa=True)
        cu, moi = self.ds()
        self.assertEqual(self.lay(), [(cu.id, "mo"), (moi.id, "mo"), (cu.id, "dong")])
        self.chay(5, (THIEU, DU), ("CN001", GAN))
        self.assertEqual(([e.id for e in self.ds()], sorted(self.lay())), ([cu.id], [(cu.id, "mo_lai"), (moi.id, "gop")]))


class QuaWebSocketTest(CoTo):
    def test_sau_vai_tro_nhan_dung_tin(self):
        """Ung dung that, 6 WebSocket mo san; 3 nguoi thieu do: A (to 1), B (to 2), nguoi la."""
        self.cfg.giam_sat_source, self.cfg.giam_sat_enabled = URL_GIA, True
        self.doc.dat([])
        app = create_app(self.cfg, start_gate=False, giam_sat_models=self.mo_hinh, giam_sat_reader=self.doc)
        self.addCleanup(app.state.db.engine.dispose)
        with self.db.session() as s:
            s.add_all(User(username=vt, password_hash=FAST_HASH, role=vt, is_active=True, team_id=self.to_a if vt == TT else None) for vt in VAI_TRO)
            s.commit()
        nhan = {vt: [] for vt in VAI_TRO}
        with TestClient(app) as c, contextlib.ExitStack() as mo:
            ws = {}
            for vt in VAI_TRO:
                self.assertEqual(c.post("/api/dang-nhap", json={"username": vt, "password": PASSWORD}).status_code, 200)
                ws[vt] = mo.enter_context(c.websocket_connect("/ws/events"))
            self.doc.dat([(A, nguoi(150), ("ao",)), (B, nguoi(550), ("ao",)), (LA, nguoi(950), ("mu",))])
            self.cho(lambda: len([e for e in self.ds() if e.anh and e.clip]) == 3)
            self.cho(lambda: app.state.giam_sat.trang_thai()["so_cho_luu"] == 0)
            time.sleep(1.2)  # them mot nhip cua theo_doi_giam_sat
            c.portal.call(app.state.events.publish, {"loai": "luot", "id": -1})
            for vt in VAI_TRO:
                while (ev := ws[vt].receive_json()).get("id") != -1:
                    nhan[vt].append(ev)
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt):
                vi_pham = [e for e in nhan[vt] if e["loai"] == "vi_pham"]
                self.assertEqual({(e["cong_nhan"] or {}).get("ma") for e in vi_pham},
                                 {"CN001", "CN002", None} if vt in (QT, BCH, GS) else {"CN001"} if vt == TT else set())
                self.assertEqual({"mo", "anh", "clip"} <= {x for e in vi_pham for x in e["thay_doi"]}, vt not in (NS, BV))
                giam_sat = [e for e in nhan[vt] if e["loai"] == "giam_sat_trang_thai"]
                self.assertEqual(bool(giam_sat), vt in (QT, BCH, GS))
                if giam_sat:
                    self.assertEqual((giam_sat[-1]["trang_thai"], giam_sat[-1]["so_nguoi"]), ("dang_chay", 3))
                    self.assertEqual({k for e in giam_sat for k in e}, {"loai", "trang_thai", "mat_camera", "van_de", "khung_giay", "so_nguoi"})
        chu = json.dumps([e for ds in nhan.values() for e in ds if e["loai"] in ("vi_pham", "giam_sat_trang_thai")], ensure_ascii=False)
        for x in ("diem", "doan", "vector", "embedding", "rtsp", "192.0.2", "MatKhau", "admin", ".jpg", ".mp4", "/api/", "team", '"to"', "nguon"):
            self.assertNotIn(x, chu)


class HinhTrucTiepTest(CoTo):
    def dem_ve(self) -> list:
        that, lan = dv.ve, []

        def ve(khung, kq, *a, **kw):
            lan.append((kq, threading.current_thread().name))
            return that(khung, kq, *a, **kw)
        self.va(dv, "ve", ve)
        return lan

    def bao(self) -> str | None:
        """Cau dang hien thay cho hinh; None = dang co hinh that."""
        h = self.dv.hinh()
        return next((c for c in (dv.MAT_CAMERA, dv.CHO_HINH, *dv.CAU_BAO.values()) if h == dv._anh_bao(c)), None)

    def test_khong_ai_xem_thi_khong_ve_nhieu_nguoi_xem_dung_chung(self):
        lan = self.dem_ve()
        self.bat([(A, self.box, ("ao",))])
        self.mot(lambda e: e.clip)
        self.assertEqual(lan, [])
        het, anh = time.monotonic() + 1.0, []

        def xem():
            while time.monotonic() < het:
                anh.append(self.dv.hinh())
                time.sleep(0.005)
        nguoi_xem = [threading.Thread(target=xem, name="nguoi-xem") for _ in range(4)]
        for t in nguoi_xem:
            t.start()
        for t in nguoi_xem:
            t.join()
        self.assertGreater(len(lan), 2)
        self.assertEqual(len({id(kq) for kq, _ in lan}), len(lan))  # moi khung ve toi da mot lan
        self.assertGreater(len(anh), 2 * len(lan))
        self.assertEqual({ten for _, ten in lan}, {"nguoi-xem"})    # khong ve trong luong giam sat
        self.assertEqual(cv2.imdecode(np.frombuffer(anh[-1], np.uint8), 1).shape, (720, 1280, 3))
        so = len(lan)
        time.sleep(0.3)
        self.assertEqual(len(lan), so)  # nguoi xem di het: thoi ve

    def test_khong_co_hinh_moi_thi_hien_cau_bao(self):
        self.dv = dv.GiamSatService(self.cfg, self.db, self.nd, self.goc)
        self.assertEqual(self.bao(), "Giám sát đang tắt")
        self.bat([(A, self.box, ("ao",))])
        self.cho(lambda: self.bao() is None)
        self.doc.dat(None)
        self.cho(lambda: self.bao() == "Mất kết nối camera, đang thử lại")
        self.doc.dat([(A, self.box, ("ao",))])
        self.cho(lambda: self.bao() is None)
        with mock.patch.object(goc.XuLySuKien, "khung", side_effect=RuntimeError("hong")):
            self.cho(lambda: self.bao() == "Giám sát đang gặp lỗi, sẽ tự thử lại")
        self.cho(lambda: self.bao() is None)
        self.dv.stop()
        self.assertEqual((self.bao(), self.dv._hinh), ("Giám sát đang tắt", None))

    def test_ve_tren_khung_thu_nho(self):
        k, b = np.zeros((1296, 2304, 3), np.uint8), np.array([1152, 400, 1400, 1000], np.float32)
        anh = dv.ve(k, KetQuaKhung((1296, 2304), [Nguoi(1, 0, b)]), {1: {MU: THIEU, AO: DU}}, danh_tinh={1: None}, canh_dai=1280)
        self.assertEqual((anh.shape, tuple(anh[400, 640]), tuple(anh[400, 1152])), ((720, 1280, 3), RED, (0, 0, 0)))
        self.assertFalse(k.any())


class VanDeTest(CoTo):
    """Ma tinh trang cho giao dien: khong co cau loi goc."""

    def doi(self, *van_de) -> dict:
        self.cho(lambda: self.dv.trang_thai()["van_de"] == list(van_de))
        ev = su_kien_giam_sat(self.dv)
        self.assertEqual((set(ev), ev["van_de"]), ({"loai", "trang_thai", "mat_camera", "van_de", "khung_giay", "so_nguoi"}, list(van_de)))
        return ev

    def test_camera(self):
        self.doc.loi = f"Khong mo duoc {URL_GIA}"
        self.bat([])
        self.assertTrue(self.doi("mat_camera")["mat_camera"])
        self.doc.loi = None
        self.assertEqual(self.doi()["trang_thai"], "dang_chay")

    def test_trung_camera_cong(self):
        with self.db.session() as s:
            s.add(Gate(name="Cổng", camera_source="7", zone=ZONE, rotate=0))
            s.commit()
        self.bat([])
        self.assertEqual(self.doi("trung_camera")["trang_thai"], "loi")

    def test_mo_hinh_csdl_o_dia(self):
        hong = {"mo_hinh", "csdl", "tep"}
        that_ghi, that_thay = vp.HangChoGhi._ghi, mc.os.replace

        def nap(st):
            if "mo_hinh" in hong:
                raise RuntimeError("thieu tep")
            return self.mo_hinh(st)

        def ghi(hang, khoa, v):
            if "csdl" in hong:
                raise OperationalError("INSERT", {}, Exception("127.0.0.1"))
            return that_ghi(hang, khoa, v)

        def thay(a, b):
            if "tep" in hong and str(b).endswith(".jpg"):
                raise OSError(28, "No space left on device")
            return that_thay(a, b)
        with mock.patch.object(vp.HangChoGhi, "_ghi", ghi), mock.patch.object(mc.os, "replace", thay):
            self.bat([(A, self.box, ("ao",))], models_factory=nap)
            self.assertEqual(self.doi("loi")["trang_thai"], "loi")
            hong.discard("mo_hinh")
            self.doi("csdl")
            hong.discard("csdl")
            self.doi("ghi_tep")
            hong.discard("tep")
            self.doi()


for _t in [t for t in dir(goc.NoiLuuTest) if t.startswith("test_")]:
    setattr(LoaiThayDoiTest, _t, None)  # khong chay lai test cua test_giam_sat_service.py
del CoTo

if __name__ == "__main__":
    unittest.main()
