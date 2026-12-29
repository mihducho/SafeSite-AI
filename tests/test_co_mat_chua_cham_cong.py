"""Test DA5a buoc 8 (docs/GIAM_SAT_PHONG_LAB.md), phan ung dung: tap duoc phep co mat; luu, thong bao su kien nguoi_la va chua_cham_cong;
API vi pham; Viec can xu ly "co mat nhung chua cham cong". Camera, khuon mat gia nhu test_giam_sat_service.py. Phan AI: test_su_kien_nguoi.py.
CSDL: SQLite hoac TEST_DATABASE_URL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_co_mat_chua_cham_cong.py"""
import contextlib
import itertools
import json
import sys
import threading
import time
import unittest
from datetime import date, timedelta
from datetime import time as gio
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_giam_sat_service as goc  # noqa: E402
from app_helpers import FAST_HASH, PASSWORD, TZ, add_shift, add_worker, ca_ca_ngay, co_dinh_gio, luot, near, vn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event, func, select  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from test_cham_cong_v2 import V2Case  # noqa: E402
from test_giam_sat import AO, CAO, DU, MU, RONG, nguoi  # noqa: E402
from test_giam_sat_service import A, B, LA  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, VAI_TRO, PhanQuyenCase  # noqa: E402
from test_su_kien_nguoi import MatRo  # noqa: E402
from test_thong_bao_giam_sat import TRUONG, EventsGia  # noqa: E402
from test_vang_chua_phep import ATT, ATT_VANG, D13, D14, VangCase  # noqa: E402
from test_vi_pham_api import MOC, ViPhamCase  # noqa: E402

from app import giam_sat_service as dv  # noqa: E402
from app.db import utcnow  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import (Attendance, AttendanceSegment, CameraGiamSat, NhatKyChamCong, Phep, Shift, SuKienViPham, Team,  # noqa: E402
                        User, Worker)
from app.services import bao_cao, cham_cong  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402
from app.services.cham_cong import (BO_QUA_CHUA_CHAM_CONG, GHI_VAO, ChamCongError, bo_qua_chua_cham_cong, huy_phien, ngay_cong,  # noqa: E402
                                    them_phien)
from app.services.luot import xu_ly_luot  # noqa: E402
from src.giam_sat.danh_tinh import GAN, DoiDanhTinh  # noqa: E402
from src.giam_sat.nghi_ngo import NghiNgo  # noqa: E402
from src.giam_sat.quy_trinh import KetQua  # noqa: E402

LOI_CSDL = OperationalError("SELECT", {}, Exception("Can't connect to 127.0.0.1"))
CO_MAT = "co_mat_chua_cham_cong"


def them_phien_tho(s, worker_id: int, vao, ra=None, trang_thai=None) -> int:
    """Ghi thang 1 phien cong vao CSDL, bo qua quy tac cua cong."""
    a = Attendance(worker_id=worker_id, work_date=ngay_cong(vao, TZ), shift_id=s.scalar(select(Shift.id)), check_in=vao, check_out=ra)
    a.segments.append(AttendanceSegment(worker_id=worker_id, vao_at=vao, ra_at=ra, nguon_vao=tc.TU_DONG, nguon_ra=tc.TU_DONG if ra else None,
                                        trang_thai=trang_thai or (tc.DONG if ra else tc.MO)))
    s.add(a)
    s.commit()
    return a.segments[0].id


class DuocPhepTest(V2Case):
    """A3: cham_cong.ma_duoc_phep_co_mat."""

    def duoc(self, now) -> set[str]:
        self.s.expire_all()
        return cham_cong.ma_duoc_phep_co_mat(self.s, 10, now)

    def test_dang_lam_va_vua_ra_cong(self):
        self.assertEqual(self.duoc(vn(29, 6, 0)), set())
        self.run_luot(vn(29, 7, 0))
        self.assertEqual(self.duoc(vn(29, 12, 0)), {"CN001"})
        self.run_luot(vn(29, 17, 0))
        for phut, kq in ((0, {"CN001"}), (10, {"CN001"}), (11, set())):
            self.assertEqual(self.duoc(vn(29, 17, phut)), kq, phut)

    def test_phien_mo_tu_hom_truoc(self):
        them_phien_tho(self.s, self.an.id, vn(28, 22, 0))
        self.assertEqual((self.duoc(vn(29, 3, 0)), self.duoc(vn(30, 3, 0))), ({"CN001"}, {"CN001"}))

    def test_phien_huy_va_thieu_gio_ra_khong_tinh(self):
        them_phien_tho(self.s, self.an.id, vn(29, 7, 0), trang_thai=tc.HUY)
        them_phien_tho(self.s, self.binh.id, vn(29, 7, 0), trang_thai=tc.THIEU_GIO_RA)
        them_phien_tho(self.s, add_worker(self.s, "CN003", "Lê Văn Cường").id, vn(29, 7, 0), vn(29, 11, 55), trang_thai=tc.HUY)
        self.assertEqual(self.duoc(vn(29, 12, 0)), set())


class CoMatTest(unittest.TestCase):
    def test_nhip_doc_va_csdl_loi(self):
        nay, doc, khop = [0.0], mock.Mock(return_value={"CN001"}), SimpleNamespace(loi=None, cap_nhat=mock.Mock())
        cm = dv.CoMat(SimpleNamespace(session=contextlib.nullcontext), khop, 10)

        def xem(giay, kq, so_lan):
            nay[0] = 100 + giay
            self.assertEqual((cm(), doc.call_count), (kq, so_lan), giay)
        with mock.patch.object(dv, "ma_duoc_phep_co_mat", doc), mock.patch.object(dv.time, "monotonic", lambda: nay[0]):
            for giay, so_lan in ((0, 1), (2.9, 1), (3, 2), (5.9, 2), (6, 3)):
                xem(giay, {"CN001"}, so_lan)
            doc.side_effect = LOI_CSDL
            with self.assertLogs("uvicorn.error", "WARNING") as log:
                for giay, so_lan in ((9, 4), (23.9, 4), (24, 5), (38.9, 5)):  # loi: 15 giay moi thu lai
                    xem(giay, None, so_lan)
            self.assertEqual(len(log.output), 1)
            self.assertNotIn("127.0.0.1", cm.loi + log.output[0])
            doc.side_effect = None
            xem(39, {"CN001"}, 6)
            self.assertIsNone(cm.loi)
            khop.loi = "mất CSDL"  # SoKhop da bao loi: chi SoKhop thu lai, o day khong tu ket noi
            xem(60, None, 6)
            khop.cap_nhat.assert_called_once()
            khop.loi = None
            xem(60.1, {"CN001"}, 7)


class DichVuCase(goc.DichVuCase):
    """Dich vu that, CSDL that; camera, khuon mat gia (co diem moc de biet mat thang). Ca lam ca ngay de cham cong duoc luc nao cung hop le."""
    box, du = nguoi(), ("ao", "mu")

    class MatApp(MatRo, goc.MatApp):
        pass

    def setUp(self):
        super().setUp()
        self.cfg.settings["giam_sat"].update(chua_cham_cong_giay=0.6, nguoi_la_toi_thieu_giay=0.5, nguoi_la_so_lan=4, nguoi_la_dong_sau_giay=1.5)
        self.va(dv, "CO_MAT_GIAY", 0.1)
        self.ev = EventsGia(self.db)
        with self.db.session() as s:
            add_shift(s)
            ca_ca_ngay(s)

    def mo_hinh(self, st):
        return dv.MoHinh(goc.PhatHienCanh(self.doc), *(self.MatApp() for _ in range(4)))

    def chay_them(self, giay: float) -> None:
        moc = self.dv._xu_ly.giay if self.dv._xu_ly else 0
        self.cho(lambda: self.dv._xu_ly and self.dv._xu_ly.giay >= moc + giay)

    def qua_cong(self) -> None:
        """Cong nhan A cham cong vao o cong, bang ham that cua cong."""
        with self.db.session() as s:
            e = xu_ly_luot(s, luot(utcnow(), face_index=0), settings=self.cfg.settings, nhan_dien=self.nd, image_dir=self.goc.parent / "anh_luot")
        self.assertEqual(e["hanh_dong"], GHI_VAO)

    def khong_co_vector(self, *them) -> None:
        chu = json.dumps([[{k: str(v) for k, v in vars(e).items()} for e in self.ds()], [ev for ev, _, _ in self.ev.ds], *them], default=str)
        for x in ("array", "[[0.", "embedding", "vector"):
            self.assertNotIn(x, chu)


class DichVuTest(DichVuCase):
    def test_nhac_roi_cham_cong_o_cong_thi_dong(self):
        with self.assertLogs("uvicorn.error", "DEBUG") as log:
            self.bat([(A, self.box, self.du)], events=self.ev)
            e = self.mot()
            self.assertEqual((e.loai, e.worker_id, e.danh_tinh, e.mon_thieu, e.trang_thai, e.ket_thuc_luc),
                             ("chua_cham_cong", self.a, "da_xac_dinh", [], "cho_xac_minh", None))
            self.qua_cong()
            e = self.mot(lambda e: e.ket_thuc_luc)
            self.chay_them(1.5)
            self.dv.stop()
        self.assertEqual((e.chi_tiet["ly_do_dong"], len(self.ds())), ("da_cham_cong", 1))
        self.assertEqual((e.anh, e.clip, self.tep(), self.ev.ds), (None, None, [], []))
        self.khong_co_vector(log.output)

    def test_phien_tu_hom_truoc_hoac_vua_ra_thi_khong_nhac(self):
        nay = utcnow()
        with self.db.session() as s:
            phien = them_phien_tho(s, self.a, nay - timedelta(days=1))
            them_phien_tho(s, self.b, nay - timedelta(hours=8), nay - timedelta(minutes=5))
        self.bat([(A, self.box, self.du), (B, nguoi(900), self.du)])
        self.cho(lambda: self.dv.trang_thai()["so_nguoi"] == 2)
        self.chay_them(2)
        self.assertEqual(self.ds(), [])
        with self.db.session() as s:
            s.get(AttendanceSegment, phien).trang_thai = tc.HUY
            s.commit()
        self.assertEqual((self.mot().loai, self.mot().worker_id), ("chua_cham_cong", self.a))

    def test_mot_nguoi_co_ca_hai_loai(self):
        self.bat([(A, self.box, ("ao",))], events=self.ev)
        self.cho(lambda: len(self.ds()) == 2 and any(e.clip for e in self.ds()))
        self.dv.stop()
        ds = {e.loai: e for e in self.ds()}
        self.assertEqual({k: (e.worker_id, e.mon_thieu, bool(e.anh), bool(e.clip), e.chi_tiet["ly_do_dong"]) for k, e in ds.items()},
                         {"thieu_bao_ho": (self.a, [MU], True, True, "dung_chuong_trinh"), "chua_cham_cong": (self.a, [], False, False, "dung_chuong_trinh")})
        self.assertEqual(self.tep(), sorted([ds["thieu_bao_ho"].anh, ds["thieu_bao_ho"].clip]))
        self.assertEqual({(ev["id"], ev["loai"], ev["loai_vi_pham"]) for ev, _, _ in self.ev.ds},
                         {(ds["thieu_bao_ho"].id, "vi_pham", "thieu_bao_ho")})

    def test_csdl_loi_khong_nhac_nhung_giam_sat_van_chay(self):
        hong, that = threading.Event(), dv.ma_duoc_phep_co_mat
        hong.set()

        def doc(*a, **kw):
            if hong.is_set():
                raise LOI_CSDL
            return that(*a, **kw)
        self.va(dv, "ma_duoc_phep_co_mat", doc)
        with self.assertLogs("uvicorn.error", "WARNING") as log:
            self.bat([(A, self.box, ("ao",))])
            vi_pham = self.mot(lambda e: e.anh)
            self.chay_them(1.5)
            st = self.dv.trang_thai()
        self.assertEqual(([e.loai for e in self.ds()], st["trang_thai"], st["van_de"]), (["thieu_bao_ho"], "dang_chay", ["csdl"]))
        self.assertNotIn("127.0.0.1", st["loi"] + "".join(log.output))
        self.assertEqual(sum("gio cong" in x for x in log.output), 1)
        hong.clear()
        self.cho(lambda: len(self.ds()) == 2)
        nhac = self.ds()[1]
        self.assertEqual(nhac.loai, "chua_cham_cong")
        self.assertLess(abs((nhac.bat_dau_luc - vi_pham.bat_dau_luc).total_seconds()), 1)  # tinh tu luc thay, khong tu luc CSDL co lai
        self.cho(lambda: self.dv.trang_thai()["van_de"] == [])

    def test_nguoi_la_co_anh_clip_thong_bao_roi_nhan_ra_cong_nhan(self):
        with self.db.session() as s:
            them_phien_tho(s, self.a, utcnow())
        with self.assertLogs("uvicorn.error", "DEBUG") as log:
            self.bat([(LA, self.box, self.du)], events=self.ev)
            e = self.mot(lambda e: e.anh and e.clip)
            self.assertEqual((e.loai, e.worker_id, e.nguoi_ai_doan, e.diem, e.danh_tinh, e.mon_thieu, e.ket_thuc_luc),
                             ("nguoi_la", None, None, None, "chua_ro", [], None))
            self.assertEqual(self.tep(), sorted([e.anh, e.clip]))
            self.doc.dat([(A, self.box, self.du)])
            e = self.mot(lambda e: e.ket_thuc_luc)
            self.dv.stop()
        self.assertEqual((e.worker_id, e.chi_tiet["ly_do_dong"], e.chi_tiet["nhan_ra"]), (None, "nhan_ra_cong_nhan", "CN001"))
        self.assertEqual((self.ev.loai[0], sorted(self.ev.loai)), ("mo", ["anh", "clip", "dong", "mo"]))
        for ev, to, _ in self.ev.ds:
            self.assertEqual((set(ev), ev["loai"], ev["loai_vi_pham"], ev["cong_nhan"], ev["mon_thieu"], to), (TRUONG, "vi_pham", "nguoi_la", None, [], None))
        self.khong_co_vector(log.output)

    def test_khong_doc_lai_duoc_mau_thi_khong_ket_luan_nguoi_la(self):
        """Dang dung mau cu: khuon mat khong khop ai co the la nguoi vua dang ky."""
        k = dv.SoKhop(self.db, self.nd)
        self.assertEqual((k(near(0, seed=9)).ma, k(near(8, seed=9)).ma, k(near(8, seed=9)).diem is None), ("CN001", None, False))
        with mock.patch.object(self.nd, "gallery", side_effect=LOI_CSDL):
            self.assertEqual((k(near(0, seed=9)).ma, k(near(8, seed=9)).diem), ("CN001", None))
        time.sleep(0.25)
        self.assertIsNotNone(k(near(8, seed=9)).diem)

    def test_sau_vai_tro_qua_websocket(self):
        """Ung dung that, 6 WebSocket: A (to cua to truong) chua cham cong, va 1 nguoi la."""
        self.cfg.giam_sat_enabled = True
        self.doc.dat([])
        app = create_app(self.cfg, start_gate=False, giam_sat_models=self.mo_hinh, giam_sat_reader=self.doc)
        self.addCleanup(app.state.db.engine.dispose)
        with self.db.session() as s:
            to = Team(name="Tổ 1")
            s.add(to)
            s.flush()
            s.get(Worker, self.a).team_id = to.id
            s.add_all(User(username=vt, password_hash=FAST_HASH, role=vt, is_active=True, team_id=to.id if vt == TT else None) for vt in VAI_TRO)
            s.commit()
        nhan = {vt: [] for vt in VAI_TRO}
        with TestClient(app) as c, contextlib.ExitStack() as mo:
            ws = {}
            for vt in VAI_TRO:
                self.assertEqual(c.post("/api/dang-nhap", json={"username": vt, "password": PASSWORD}).status_code, 200)
                ws[vt] = mo.enter_context(c.websocket_connect("/ws/events"))
            self.doc.dat([(A, nguoi(150), self.du), (LA, nguoi(950), self.du)])
            self.cho(lambda: sorted((e.loai, bool(e.clip)) for e in self.ds()) == [("chua_cham_cong", False), ("nguoi_la", True)])
            self.cho(lambda: app.state.giam_sat.trang_thai()["so_cho_luu"] == 0)
            c.portal.call(app.state.events.publish, {"loai": "luot", "id": -1})
            for vt in VAI_TRO:
                while (ev := ws[vt].receive_json()).get("id") != -1:
                    nhan[vt].append(ev)
        la = next(e.id for e in self.ds() if e.loai == "nguoi_la")
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt):
                self.assertEqual({(e["id"], e["loai_vi_pham"]) for e in nhan[vt] if e["loai"] == "vi_pham"}, {(la, "nguoi_la")} if vt in (QT, BCH, GS) else set())


class NoiLuuTest(goc.NoiLuuTest):
    """Thoi gian ao, hang cho CSDL that: ma 1 = CN001, ma 2 = nguoi la tu giay thu 10. Chi chay cac test khai bao o day."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self.xl.minh_chung.dong)
        self.tin, self.duoc = [], set()
        self.hang.khi_doi = lambda tin, to: self.tin.append(tin)
        self.xl.quan_ly_nguoi.co_mat = lambda: self.duoc

    def chay(self, giay: float, a=True, la=False):
        kq = SimpleNamespace(nguoi=[SimpleNamespace(ma=1, vi_tri=0), SimpleNamespace(ma=2, vi_tri=1)], moi_nguoi=np.array([nguoi(300), nguoi(900)], np.float32))
        for _ in range(round(giay * 5)):
            t, dau = self.i / 5, self.i == 0
            self.xl.khung(t, np.zeros((CAO, RONG, 3), np.uint8),
                          KetQua(kq, {m: {MU: DU, AO: DU} for m in (1, 2)}, [], {1: "CN001" if a else None, 2: None},
                                 [DoiDanhTinh(t, 1, "CN001", GAN, 0.5)] if dau else [], NghiNgo(frozenset(), frozenset({1, 2} if dau else ())),
                                 {2: 0.0} if la and t >= 10 else {}))
            self.i += 1
        self.assertTrue(self.hang.cho_xong(10))

    def test_tat_dot_ngot_roi_mo_lai(self):
        self.chay(45, la=True)  # khong goi dong(): CSDL chi co nhung gi da luu luc mo su kien
        self.assertEqual([(e.loai, e.bat_dau_luc, e.ket_thuc_luc) for e in self.ds()], [("nguoi_la", self.moc, None), ("chua_cham_cong", self.moc, None)])
        app = create_app(self.cfg, start_gate=False)
        self.addCleanup(app.state.db.engine.dispose)
        with TestClient(app):
            pass
        for e, giay in zip(self.ds(), (10, 30)):
            self.assertAlmostEqual((e.ket_thuc_luc - self.moc).total_seconds(), giay, 2)
            self.assertEqual(e.chi_tiet["ly_do_dong"], "tat_dot_ngot")

    def test_noi_lai_va_dem_lap_van_mot_dong_khong_thong_bao(self):
        def dong():
            e, = self.ds()
            return e.loai, e.chi_tiet["ly_do_dong"], e.ket_thuc_luc is None, e.chi_tiet["so_lan_noi_lai"], len(e.chi_tiet["lap_lai"])
        for giay, thay, duoc, kq in ((31, True, set(), (None, True, 0, 0)), (12, False, set(), ("mat_dau", False, 0, 0)), (31, True, set(), (None, True, 1, 0)),
                                     (5, True, {"CN001"}, ("da_cham_cong", False, 1, 0)), (31, True, set(), ("da_cham_cong", False, 1, 1))):
            self.duoc = duoc
            self.chay(giay, thay)
            self.assertEqual(dong(), ("chua_cham_cong", *kq))
        self.assertEqual((self.tin, self.tep()), ([], []))


class ApiViPhamTest(ViPhamCase):
    """A4: 4 su kien thieu bao ho cua ViPhamCase, them 1 nguoi la va 1 loi nhac cua Binh (to 1), deu co tep that tren dia."""

    def setUp(self):
        super().setUp()
        with self.app.state.db.session() as s:
            ids = []
            for i, (loai, w) in enumerate((("nguoi_la", None), ("chua_cham_cong", self.binh_id))):
                tep = f"2026-10-20/10000{i}_{i:012x}"
                (self.goc / f"{tep}.jpg").write_bytes(b"\xff\xd8moi%d" % i)
                (self.goc / f"{tep}.mp4").write_bytes(b"clip%d" % i)
                e = SuKienViPham(khoa=loai, camera_id=self.cam, loai=loai, worker_id=w, nguoi_ai_doan=w, danh_tinh="da_xac_dinh" if w else "chua_ro",
                                 mon_thieu=[], bat_dau_luc=MOC + timedelta(minutes=5), ket_thuc_luc=MOC + timedelta(minutes=6), trang_thai="cho_xac_minh",
                                 anh=f"{tep}.jpg", clip=f"{tep}.mp4",
                                 chi_tiet={"moc_luc": MOC.isoformat(), "ly_do_dong": "mat_dau", "thay_cuoi_giay": 360.0, "mon": {}, "lap_lai": []})
                s.add(e)
                s.commit()
                ids.append(e.id)
        self.sk_la, self.sk_nhac = ids

    def test_loc_theo_loai(self):
        b, c, r, m = self.ids_sk
        self.dang_nhap(GS)
        for q, kq in (("", [m, self.sk_la, r, c, b]), ("?loai=nguoi_la", [self.sk_la]), ("?loai=thieu_bao_ho", [m, r, c, b]),
                      ("?loai=nguoi_la&ngay=2026-10-21", []), ("?loai=nguoi_la&mon=vest", [])):
            d = self.client.get(f"/api/vi-pham{q}").json()
            self.assertEqual(([e["id"] for e in d["ds"]], d["tong"]), (kq, len(kq)), q)
        for gia_tri in ("chua_cham_cong", "x", ""):
            self.assertEqual(self.client.get(f"/api/vi-pham?loai={gia_tri}").status_code, 422, gia_tri)

    def test_loi_nhac_khong_hien_du_loc_cach_nao(self):
        cac_loc = (("", "loai=thieu_bao_ho", "loai=nguoi_la"), ("", "ngay=2026-10-20"), ("", "trang_thai=cho_xac_minh"),
                   ("", f"cong_nhan_id={self.binh_id}"), ("", "danh_tinh=da_xac_dinh"), ("so_dong=200", "so_dong=1&trang=2"))
        for vt in (QT, BCH, GS, TT):
            self.dang_nhap(vt)
            for loc in itertools.product(*cac_loc):
                d = self.client.get("/api/vi-pham?" + "&".join(x for x in loc if x)).json()
                self.assertNotIn(self.sk_nhac, [e["id"] for e in d["ds"]], (vt, loc))
                if loc[-1] == "so_dong=200":
                    self.assertEqual(d["tong"], len(d["ds"]))
            for duoi in ("", "/anh", "/anh?nho=1", "/clip"):
                r = self.client.get(f"/api/vi-pham/{self.sk_nhac}{duoi}")
                self.assertEqual((r.status_code, r.json()["detail"]), (404, f"Không có sự kiện vi phạm id={self.sk_nhac}"), (vt, duoi))

    def test_nguoi_la_theo_vai_tro(self):
        for vt in (QT, BCH, GS):
            self.dang_nhap(vt)
            d = self.client.get(f"/api/vi-pham/{self.sk_la}").json()
            self.assertEqual((d["loai"], d["cong_nhan"], d["nguoi_ai_doan"], d["mon_thieu"], d["mon"], d["ly_do_dong"]),
                             ("nguoi_la", None, None, [], {}, "mat_dau"))
            self.assertEqual([self.client.get(d[k]).content for k in ("anh", "clip")], [b"\xff\xd8moi0", b"clip0"])
        self.dang_nhap(TT)
        self.assertEqual(self.client.get("/api/vi-pham?loai=nguoi_la").json()["tong"], 0)
        for duoi in ("", "/anh", "/clip"):
            self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_la}{duoi}").status_code, 403)


class CoSuKien:
    def ghi_thay(self, s, worker_id: int, *cac_luc, loai="chua_cham_cong") -> None:
        cam = s.scalar(select(CameraGiamSat.id)) or self.them_camera(s)
        s.add_all(SuKienViPham(khoa=f"{loai[:1]}{worker_id}-{t:%d%H%M%S}", camera_id=cam, loai=loai, worker_id=worker_id, danh_tinh="da_xac_dinh",
                               mon_thieu=[], bat_dau_luc=t, ket_thuc_luc=t + timedelta(minutes=1), trang_thai="cho_xac_minh", chi_tiet={}) for t in cac_luc)
        s.commit()

    @staticmethod
    def them_camera(s) -> int:
        cam = CameraGiamSat(ten="Lab")
        s.add(cam)
        s.flush()
        return cam.id


NAY = vn(14, 15, 0)  # thu Tu 14/10/2026


class ViecCoMatTest(CoSuKien, VangCase):
    """A5: bao_cao.viec_can_xu_ly. An, Binh; hom nay 14/10, xet 31 ngay."""

    def thay(self, *cac_luc, worker=None):
        self.ghi_thay(self.s, (worker or self.an).id, *cac_luc)

    def muc(self, now=NAY, att=ATT_VANG) -> list[tuple]:
        self.s.expire_all()
        ds = [x for x in bao_cao.viec_can_xu_ly(self.s, att, now) if x["loai"] == CO_MAT]
        return [(x["ma"], x["ngay"], x["mo_ta"].removeprefix("Camera phòng lab thấy ").removesuffix(", chưa có giờ vào"))
                for x in sorted(ds, key=lambda x: (x["ngay"], x["ma"]))]

    def bo_qua(self, ngay=D14, ly_do="Khách của công ty", now=NAY, worker=None):
        return bo_qua_chua_cham_cong(self.s, worker or self.an, ngay, ly_do, self.admin, ATT_VANG, now)

    def test_moi_nguoi_moi_ngay_mot_muc(self):
        self.thay(vn(14, 8, 15))
        ds = [x for x in bao_cao.viec_can_xu_ly(self.s, ATT_VANG, NAY) if x["loai"] == CO_MAT]
        self.assertEqual(ds, [{
            "loai": CO_MAT, "ten_loai": "Có mặt nhưng chưa chấm công", "attendance_id": None, "worker_id": self.an.id, "ma": "CN001",
            "ho_ten": "Nguyễn Văn An", "ngay": "2026-10-14", "mo_ta": "Camera phòng lab thấy lúc 08:15, chưa có giờ vào", "phut": None,
            "gio_vao": None, "gio_ra": None, "segment_id": None, "phien_vao": None}])
        self.thay(vn(14, 13, 40), vn(14, 10, 2))
        self.thay(vn(13, 9, 0), worker=self.binh)
        self.ghi_thay(self.s, self.binh.id, vn(14, 9, 0), loai="thieu_bao_ho")
        self.assertEqual(self.muc(), [("CN002", "2026-10-13", "lúc 09:00"), ("CN001", "2026-10-14", "lần đầu 08:15, lần cuối 13:40")])

    def test_mat_khi_cham_cong_vao_sau_do(self):
        self.thay(vn(14, 6, 30))
        self.assertEqual(len(self.muc()), 1)
        self.run_luot(vn(14, 7, 0))
        self.assertEqual(self.muc(), [])
        self.run_luot(vn(14, 11, 30))
        self.assertEqual(self.muc(), [])

    def test_them_phien_tay_roi_huy(self):
        self.thay(vn(14, 8, 15))
        them_phien(self.s, self.an, D14, gio(6, 30), gio(8, 0), "Quên quét", self.admin, ATT, now=NAY)
        self.assertEqual(self.muc(), [("CN001", "2026-10-14", "lúc 08:15")])  # phien nay het truoc luc camera thay
        p = them_phien(self.s, self.an, D14, gio(8, 10), gio(12, 0), "Quên quét", self.admin, ATT, now=NAY)
        self.assertEqual(self.muc(), [])
        huy_phien(self.s, p, "Nhập nhầm", self.admin, ATT, now=NAY)
        self.assertEqual(self.muc(), [("CN001", "2026-10-14", "lúc 08:15")])

    def test_sang_co_cong_chieu_quay_lai_khong_cham_cong(self):
        self.thay(vn(14, 6, 50))  # truoc khi qua cong: da co cong, khong nhac lai trong mo ta
        self.run_luot(vn(14, 7, 0))
        self.run_luot(vn(14, 11, 30))
        self.assertEqual(self.muc(), [])
        self.thay(vn(14, 13, 5))
        self.assertEqual(self.muc(), [("CN001", "2026-10-14", "lúc 13:05")])

    def test_phien_cua_ngay_khac(self):
        self.thay(vn(14, 0, 30), vn(12, 9, 0))
        them_phien_tho(self.s, self.an.id, vn(13, 22, 0), trang_thai=tc.THIEU_GIO_RA)
        self.assertEqual([x[1] for x in self.muc()], ["2026-10-12", "2026-10-14"])  # phien cu quen cham cong ra: khong che cac ngay sau
        them_phien_tho(self.s, self.binh.id, vn(13, 22, 0))
        self.thay(vn(14, 0, 30), worker=self.binh)
        self.assertEqual([x[0] for x in self.muc()], ["CN001", "CN001"])  # Binh: ca dem dang lam
        self.run_luot(vn(14, 7, 0))
        self.assertEqual([x[1] for x in self.muc()], ["2026-10-12"])  # hom nay co cong khong lam mat muc cua ngay 12
        them_phien_tho(self.s, self.an.id, vn(12, 8, 0), trang_thai=tc.THIEU_GIO_RA)
        self.assertEqual(self.muc(), [])  # ngay 12 da co muc "thieu gio ra"

    def test_cua_so_ngay_theo_gio_viet_nam(self):
        self.thay(vn(13, 23, 59), vn(14, 0, 1), vn(13, 8, 0, month=9), vn(12, 23, 59, month=9))
        self.assertEqual([x[1] for x in self.muc()], ["2026-09-13", "2026-10-13", "2026-10-14"])  # 31 ngay truoc 14/10 la 13/09
        self.assertEqual(self.muc(att=ATT), [("CN001", "2026-10-14", "lúc 00:01")])  # vang_xet_toi_da_ngay = 0: chi hom nay

    def test_bo_qua_chi_ghi_mot_dong_nhat_ky(self):
        self.run_luot(vn(14, 7, 0))
        self.run_luot(vn(14, 11, 30))
        self.thay(vn(14, 13, 5), vn(14, 14, 0))

        def bang_cong():
            self.s.expire_all()
            return (bao_cao.bang_cong_thang(self.s, 2026, 10, ATT_VANG, NAY), {k: v for k, v in self.ngay(d=D14, now=NAY).items() if k != "nhat_ky"},
                    [self.s.scalar(select(func.count(x.id))) for x in (Attendance, AttendanceSegment)])
        truoc, so_nk = bang_cong(), len(self.nhat_ky())
        nk = self.bo_qua(ly_do="  Lấy đồ để quên ")
        self.assertEqual((self.muc(), bang_cong(), len(self.nhat_ky())), ([], truoc, so_nk + 1))
        self.assertEqual((nk.worker_id, nk.ngay, nk.attendance_id, nk.user_id, nk.hanh_dong, nk.ly_do, nk.gia_tri_moi),
                         (self.an.id, D14, None, self.admin.id, BO_QUA_CHUA_CHAM_CONG, "Lấy đồ để quên",
                          "Camera phòng lab thấy lần đầu 13:05, lần cuối 14:00, chưa có giờ vào"))
        self.thay(vn(14, 14, 30))
        self.assertEqual(self.muc(), [])  # bo qua ca ngay
        self.thay(vn(15, 8, 0))
        self.assertEqual([x[1] for x in self.muc(now=vn(15, 9, 0))], ["2026-10-15"])

    def test_bo_qua_bi_tu_choi(self):
        self.thay(vn(14, 8, 15))
        for kw, cau in (({"ly_do": "  "}, "Bắt buộc ghi lý do khi bỏ qua"), ({"ly_do": None}, "Bắt buộc ghi lý do khi bỏ qua"),
                        ({"ngay": D13}, "Ngày 13/10/2026 không có lời nhắc có mặt nhưng chưa chấm công"),
                        ({"worker": self.binh}, "Ngày 14/10/2026 không có lời nhắc có mặt nhưng chưa chấm công")):
            with self.subTest(kw=kw), self.assertRaises(ChamCongError) as e:
                self.bo_qua(**kw)
            self.assertEqual(str(e.exception), cau)
        self.bo_qua()
        with self.assertRaises(ChamCongError) as e:
            self.bo_qua()
        self.assertEqual(str(e.exception), "Lời nhắc ngày 14/10/2026 đã được bỏ qua")
        self.assertEqual(len(self.nhat_ky(BO_QUA_CHUA_CHAM_CONG)), 1)

    def test_muc_vang_ghi_ro_camera_co_thay(self):
        vang, camera = "Vắng cả ngày, chưa có phép", " (camera phòng lab có thấy trong ngày)"
        self.thay(vn(13, 9, 0))
        self.assertEqual((self.muc_vang(now=NAY)[D13]["mo_ta"], self.muc_vang(self.binh, NAY)[D13]["mo_ta"]), (vang + camera, vang))
        self.assertNotIn(camera, self.muc_vang(now=NAY)[date(2026, 10, 12)]["mo_ta"])
        self.s.add(Phep(worker_id=self.an.id, ngay=D13, loai="nghi_ca_ngay", ly_do="Ốm", trang_thai="cho_duyet", tinh_cong=False))
        self.s.commit()
        self.assertEqual(self.muc_vang(now=NAY)[D13]["mo_ta"], vang + camera + " (có phép đang chờ duyệt)")
        self.assertEqual(self.muc(), [("CN001", "2026-10-13", "lúc 09:00")])
        self.bo_qua(D13)
        self.assertEqual((self.muc(), camera in self.muc_vang(now=NAY)[D13]["mo_ta"]), ([], True))

    def test_so_truy_van_khong_tang_theo_so_cong_nhan(self):
        ngay = [vn(d, 9, 0) for d in range(5, 14) if d != 11]

        def them(w):
            self.thay(*ngay, *(t + timedelta(hours=4) for t in ngay), worker=w)
            them_phien_tho(self.s, w.id, ngay[0] - timedelta(hours=1), ngay[0] + timedelta(hours=8))
            self.s.add(NhatKyChamCong(worker_id=w.id, ngay=ngay[1].date(), hanh_dong=BO_QUA_CHUA_CHAM_CONG, ly_do="x"))
            self.s.commit()

        def dem() -> tuple[int, int, int]:
            cau = []
            nghe = lambda conn, cur, statement, *a: cau.append(statement)  # noqa: E731
            event.listen(self.db.engine, "before_cursor_execute", nghe)
            try:
                with self.db.session() as s:
                    rieng = cham_cong.co_mat_chua_cham_cong(s, ATT_VANG, NAY)
                    so = len(cau)
                    ds = bao_cao.viec_can_xu_ly(s, ATT_VANG, NAY)
            finally:
                event.remove(self.db.engine, "before_cursor_execute", nghe)
            self.assertEqual(sum(bool(x.cac_lan) and not x.bo_qua for x in rieng.values()), sum(x["loai"] == CO_MAT for x in ds))
            return so, len(cau) - so, sum(x["loai"] == CO_MAT for x in ds)
        self.assertEqual(dem()[0], 1)  # khong co su kien nao: chi 1 truy van
        them(self.an)
        them(self.binh)
        rieng, ca_danh_sach, so_muc = dem()
        self.assertEqual((rieng, so_muc), (3, 2 * 6))  # 8 ngay, 1 ngay co cong, 1 ngay da bo qua
        for i in range(18):
            them(add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}"))
        self.assertEqual(dem(), (rieng, ca_danh_sach, 20 * 6))


class ApiViecCoMatTest(CoSuKien, PhanQuyenCase):
    """An (khong to), Binh (to 1, co to truong), Cuong (to 2) deu bi thay luc 08:15 hom nay 14/10, chua co phien cong nao."""
    URL = "/api/viec-can-xu-ly/bo-qua-chua-cham-cong"

    def setUp(self):
        super().setUp()
        co_dinh_gio(self, D14, gio(14, 0))
        with self.app.state.db.session() as s:
            for w in (self.an_id, self.binh_id, self.cuong_id):
                self.ghi_thay(s, w, vn(14, 8, 15))

    def cac_muc(self, vt: str) -> list[str] | int:
        self.dang_nhap(vt)
        r = self.client.get("/api/viec-can-xu-ly")
        return sorted(x["ma"] for x in r.json()["ds"] if x["loai"] == CO_MAT) if r.status_code == 200 else r.status_code

    def bo_qua(self, **kw):
        return self.client.post(self.URL, json={"worker_id": self.binh_id, "ngay": "2026-10-14", "ly_do": "Đã nhắc", **kw})

    def test_sau_vai_tro(self):
        xem = {QT: ["CN001", "CN002", "CN003"], NS: ["CN001", "CN002", "CN003"], TT: ["CN002"], BCH: [], GS: [], BV: 403}
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt):
                self.assertEqual(self.cac_muc(vt), xem[vt])
                if vt not in (QT, NS):
                    r = self.bo_qua()
                    self.assertEqual(r.status_code, 403, r.text)
        self.assertEqual(TestClient(self.app).post(self.URL, json={}).status_code, 401)
        self.assertEqual(self.cac_muc(QT), xem[QT])  # khong ai trong so do bo qua duoc
        self.assertEqual(self.bo_qua().status_code, 200)
        self.assertEqual((self.cac_muc(TT), self.cac_muc(NS)), ([], ["CN001", "CN003"]))
        self.assertEqual(self.bo_qua(worker_id=self.an_id).status_code, 200)

    def test_bo_qua_khong_doi_bang_cong(self):
        self.dang_nhap(NS)

        def doc():
            ngay = self.client.get(f"/api/bang-cong/cong-nhan/{self.binh_id}/2026-10-14").json()
            return (ngay.pop("nhat_ky"), ngay, self.client.get("/api/bang-cong/thang?thang=2026-10").json(),
                    self.client.get("/api/bang-cong?ngay=2026-10-14").json())
        nk, *truoc = doc()
        so_viec = self.client.get("/api/tong-quan").json()["viec_can_xu_ly"]
        r = self.bo_qua()
        self.assertEqual((r.status_code, r.json()["trang_thai_ngay"], r.json()["attendance_id"]), (200, truoc[0]["trang_thai_ngay"], None), r.text)
        nk2, *sau = doc()
        self.assertEqual((nk, sau), ([], truoc))
        self.assertEqual([(x["hanh_dong"], x["ly_do"]) for x in nk2], [(BO_QUA_CHUA_CHAM_CONG, "Đã nhắc")])
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], so_viec - 1)

    def test_yeu_cau_sai(self):
        self.dang_nhap(NS)
        self.assertEqual(self.client.post(self.URL, json={"worker_id": self.binh_id, "ngay": "2026-10-14"}).status_code, 422)
        for kw, ma, cau in (({"ly_do": " "}, 400, "Bắt buộc ghi lý do khi bỏ qua"), ({"worker_id": 999999}, 404, "Không có công nhân id=999999"),
                            ({"ngay": "2026-10-13"}, 400, "Ngày 13/10/2026 không có lời nhắc có mặt nhưng chưa chấm công"), ({}, 200, None),
                            ({}, 400, "Lời nhắc ngày 14/10/2026 đã được bỏ qua")):
            r = self.bo_qua(**kw)
            self.assertEqual((r.status_code, r.json().get("detail")), (ma, cau), kw)


for _t in [t for t in dir(goc.NoiLuuTest) if t.startswith("test_") and t not in vars(NoiLuuTest)]:
    setattr(NoiLuuTest, _t, None)  # khong chay lai test cua test_giam_sat_service.py
for _c in ("DichVuCase", "V2Case", "VangCase", "PhanQuyenCase", "ViPhamCase"):
    del globals()[_c]

if __name__ == "__main__":
    unittest.main()
