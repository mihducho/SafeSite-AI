"""Test DA5a buoc 6 (docs/VIEC_TREO.md muc 17): tai khoan cua ket noi dang mo (WebSocket, luong hinh) duoc kiem lai dinh ky.
CSDL: tep SQLite tam hoac TEST_DATABASE_URL (SQLite trong bo nho dung chung 1 ket noi nen khong do duoc).
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_ket_noi.py"""
import asyncio
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.responses import FileResponse  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from app_helpers import TEST_DB, app_config  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, VAI_TRO, PhanQuyenCase  # noqa: E402

from app import ket_noi  # noqa: E402
from app.db import utcnow  # noqa: E402
from app.events import Broadcaster, NguoiNhan  # noqa: E402
from app.ket_noi import SoKetNoi  # noqa: E402
from app.models import CameraGiamSat, SuKienViPham, User  # noqa: E402
from app.routers import stream  # noqa: E402

LUOT, TRANG_THAI, MOC = {"loai": "luot", "id": 1}, {"loai": "trang_thai", "trang_thai": "dang_chay"}, {"loai": "luot", "id": -1}
GIAM_SAT = {"loai": "giam_sat_trang_thai", "trang_thai": "dang_chay"}


class KetNoiCase(PhanQuyenCase):
    def make_app(self, **kw):
        if TEST_DB.startswith("sqlite"):
            self.cfg = app_config(f"sqlite:///{Path(self.tmp.name, 'tam.db').as_posix()}", tmp=self.tmp.name)
        return super().make_app(**kw)

    def setUp(self):
        super().setUp()
        self.vp1, self.vp2, self.vp_chua_ro = ({"loai": "vi_pham", "id": i} for i in (1, 2, 3))
        self.tat_ca = [LUOT, TRANG_THAI, GIAM_SAT, self.vp1, self.vp2, self.vp_chua_ro]
        self.dang_mo = []

    def tearDown(self):
        self.client.portal.call(self.app.state.shutting_down.set)  # test truot giua chung: cat moi ket noi roi moi tat ung dung
        for ws in self.dang_mo:
            try:
                ws.__exit__(None, None, None)
            except Exception:  # may chu da dong truoc
                pass
        super().tearDown()

    def mo(self, vai_tro: str):
        """Mo WebSocket bang tai khoan nay (cookie chi doc luc ket noi, nen mo xong co the dang nhap tai khoan khac)."""
        self.dang_nhap(vai_tro)
        ws = self.client.websocket_connect("/ws/events").__enter__()
        self.dang_mo.append(ws)
        self.assertEqual(ws.receive_json()["loai"], "trang_thai")
        return ws

    def nhan(self, ws) -> list:
        """Phat moi loai tin -> nhung tin ket noi nay nhan duoc."""
        for ev, to in ((LUOT, None), (TRANG_THAI, None), (GIAM_SAT, None), (self.vp1, self.t1), (self.vp2, self.t2), (self.vp_chua_ro, None),
                       (MOC, None)):
            self.client.portal.call(self.app.state.events.publish, ev, to)
        ra = []
        while (ev := ws.receive_json()) != MOC:
            ra.append(ev)
        return ra

    def bi_dong(self, ws) -> int:
        with self.assertRaises(WebSocketDisconnect) as e:
            while True:
                ws.receive_json()
        return e.exception.code

    def sua(self, vai_tro: str, **gia_tri):
        with self.app.state.db.session() as s:
            u = s.get(User, self.ids[vai_tro])
            for k, v in gia_tri.items():
                setattr(u, k, v)
            s.commit()

    def kiem_lai(self):
        self.client.portal.call(self.app.state.ket_noi.kiem_lai)

    def cho(self, dk, giay=10.0):
        het = time.monotonic() + giay
        while time.monotonic() < het:
            if dk():
                return
            time.sleep(0.02)
        self.fail(f"het {giay} giay")

    def xem(self, duong_dan: str):
        """Xem luong hinh phat mai o luong khac. Tra ve (thread, ket qua) khi hinh dang phat."""
        so, ket_qua = len(self.app.state.ket_noi._ds), []
        t = threading.Thread(target=lambda: ket_qua.append(self.client.get(duong_dan)), daemon=True)
        t.start()
        self.cho(lambda: len(self.app.state.ket_noi._ds) > so)
        return t, ket_qua

    def dung_xem(self, t, ket_qua):
        t.join(10)
        self.assertFalse(t.is_alive(), "luong hinh khong dung")
        self.assertEqual(ket_qua[0].status_code, 200)
        return ket_qua[0].content


class KhoaDoiQuyenTest(KetNoiCase):
    def test_khoa_thi_ngat_nguoi_khac_khong_sao(self):
        gs, bv = self.mo(GS), self.mo(BV)
        hinh_bv = self.xem("/stream/gate")
        self.dang_nhap(GS)
        cong, giam_sat = self.xem("/stream/gate"), self.xem("/stream/giam-sat")
        self.sua(GS, is_active=False)
        self.kiem_lai()
        self.assertEqual(self.bi_dong(gs), 1008)
        self.assertGreater(self.dung_xem(*cong).count(b"--frame"), 0)
        self.dung_xem(*giam_sat)
        self.assertEqual(self.nhan(bv), [LUOT, TRANG_THAI])
        self.assertTrue(hinh_bv[0].is_alive())
        self.sua(BV, is_active=False)
        self.kiem_lai()
        self.dung_xem(*hinh_bv)
        self.assertEqual(self.bi_dong(bv), 1008)
        self.assertEqual((self.app.state.events.clients, len(self.app.state.ket_noi._ds)), (0, 0))

    def test_phai_doi_mat_khau_hoac_bi_xoa_thi_ngat(self):
        ws = self.mo(NS)
        self.sua(NS, phai_doi_mat_khau=True)
        self.kiem_lai()
        self.assertEqual(self.bi_dong(ws), 1008)
        ws = self.mo(BV)
        with self.app.state.db.session() as s:
            s.delete(s.get(User, self.ids[BV]))
            s.commit()
        self.kiem_lai()
        self.assertEqual(self.bi_dong(ws), 1008)

    def test_doi_vai_tro_thi_loc_theo_quyen_moi(self):
        ws = self.mo(GS)
        self.assertEqual(self.nhan(ws), self.tat_ca)
        self.sua(GS, role=NS)
        self.assertEqual(self.nhan(ws), self.tat_ca)  # chua kiem lai
        self.kiem_lai()
        self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI])
        self.sua(GS, role=BCH)
        self.kiem_lai()
        self.assertEqual(self.nhan(ws), self.tat_ca)

    def test_doi_to_thi_chi_nhan_to_moi(self):
        ws = self.mo(TT)
        self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI, self.vp1])
        self.sua(TT, team_id=self.t2)
        self.kiem_lai()
        self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI, self.vp2])
        self.sua(TT, team_id=None)
        self.kiem_lai()
        self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI])

    def test_mat_quyen_giam_sat_thi_hinh_giam_sat_dung_o_cau_bao(self):
        self.dang_nhap(GS)
        cong, giam_sat = self.xem("/stream/gate"), self.xem("/stream/giam-sat")
        self.sua(GS, role=NS)
        self.kiem_lai()
        self.assertTrue(self.dung_xem(*giam_sat).endswith(stream.mjpeg_part(self.app.state.giam_sat.anh_bao(stream.HET_QUYEN))))
        self.assertTrue(cong[0].is_alive())  # nhan su van duoc xem man hinh cong
        self.sua(GS, is_active=False)
        self.kiem_lai()
        self.dung_xem(*cong)


class CsdlTest(KetNoiCase):
    def test_csdl_loi_chi_ngung_vi_pham_va_giam_sat(self):
        ws = self.mo(QT)
        cong, giam_sat = self.xem("/stream/gate"), self.xem("/stream/giam-sat")
        with mock.patch.object(SoKetNoi, "_doc", side_effect=OperationalError("SELECT", {}, Exception("127.0.0.1 tu choi"))), \
                self.assertLogs("uvicorn.error", "WARNING") as log:
            for _ in range(3):
                self.kiem_lai()
            self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI])
            time.sleep(0.4)  # du de luong giam sat gui anh "tam dung"
        self.assertEqual((len(log.output), "127.0.0.1" in log.output[0]), (1, False))
        self.assertTrue(cong[0].is_alive() and giam_sat[0].is_alive())
        self.kiem_lai()
        self.assertEqual(self.nhan(ws), self.tat_ca)
        self.sua(QT, is_active=False)
        self.kiem_lai()
        self.dung_xem(*cong)
        self.assertIn(self.app.state.giam_sat.anh_bao(stream.CHUA_KIEM_LAI), self.dung_xem(*giam_sat))

    def test_csdl_treo_khong_chan_event_loop(self):
        ws, tha = self.mo(QT), threading.Event()
        self.addCleanup(tha.set)
        with mock.patch.object(ket_noi, "KIEM_LAI_GIAY", 0.2), mock.patch.object(SoKetNoi, "_doc", side_effect=lambda ids: tha.wait(10)):
            t = threading.Thread(target=self.kiem_lai)
            t.start()
            self.assertEqual(self.nhan(ws), self.tat_ca)  # dang hoi CSDL: tin van chay
            t.join(3)
            self.assertFalse(t.is_alive())
            self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI])
            tha.set()

    def test_khong_giu_ket_noi_csdl(self):
        self.mo(GS)
        luong = [self.xem(d) for d in ("/stream/gate", "/stream/giam-sat", "/stream/giam-sat")]
        self.kiem_lai()
        self.assertEqual(self.app.state.db.engine.pool.checkedout(), 0)
        self.sua(GS, is_active=False)
        self.kiem_lai()
        for x in luong:
            self.dung_xem(*x)
        with mock.patch.object(SoKetNoi, "_doc") as doc:  # khong con ket noi nao: khong hoi CSDL
            self.cho(lambda: not self.app.state.ket_noi._ds)
            self.kiem_lai()
        doc.assert_not_called()


    def test_dang_gui_anh_clip_khong_giu_ket_noi_csdl(self):
        self.app.state.thu_muc_giam_sat.mkdir(parents=True)
        (self.app.state.thu_muc_giam_sat / "a.mp4").write_bytes(b"x" * 1000)
        with self.app.state.db.session() as s:
            cam = CameraGiamSat(ten="Lab")
            s.add(cam)
            s.flush()
            e = SuKienViPham(khoa="k", camera_id=cam.id, loai="thieu_bao_ho", danh_tinh="chua_ro", mon_thieu=["vest"], bat_dau_luc=utcnow(),
                             anh="a.mp4", clip="a.mp4", chi_tiet={})
            s.add(e)
            s.commit()
            goc = f"/api/vi-pham/{e.id}"
        that, dang_giu = FileResponse.__call__, []

        async def gui(tra_loi, scope, receive, send):
            dang_giu.append(self.app.state.db.engine.pool.checkedout())
            await that(tra_loi, scope, receive, send)
        self.dang_nhap(GS)
        with mock.patch.object(FileResponse, "__call__", gui):
            self.assertEqual([self.client.get(f"{goc}/{loai}").status_code for loai in ("anh", "clip")], [200, 200])
        self.assertEqual(dang_giu, [0, 0])


class DinhKyTest(KetNoiCase):
    def setUp(self):
        p = mock.patch.object(ket_noi, "KIEM_LAI_GIAY", 0.1)
        p.start()
        self.addCleanup(p.stop)
        super().setUp()

    def test_tai_khoan_con_hieu_luc_khong_bi_ngat_khoa_thi_tu_ngat(self):
        lan, that = [], SoKetNoi._doc
        with mock.patch.object(SoKetNoi, "_doc", lambda so, ids: lan.append(1) or that(so, ids)):
            ws = self.mo(BV)
            hinh = self.xem("/stream/gate")
            self.cho(lambda: len(lan) >= 12)
            self.assertEqual(self.nhan(ws), [LUOT, TRANG_THAI])
            self.assertTrue(hinh[0].is_alive())
            self.sua(BV, is_active=False)
            self.assertEqual(self.bi_dong(ws), 1008)
            self.dung_xem(*hinh)


class QuyenLuongHinhTest(KetNoiCase):
    def test_sau_vai_tro_xem_hinh_giam_sat(self):
        self.assertEqual(TestClient(self.app).get("/stream/giam-sat?so_khung=1").status_code, 401)
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt):
                self.dang_nhap(vt)
                r = self.client.get("/stream/giam-sat?so_khung=1")
                self.assertEqual(r.status_code, 200 if vt in (QT, BCH, GS) else 403)
                if r.status_code == 200:
                    self.assertEqual((r.headers["cache-control"], r.content.count(b"--frame\r\nContent-Type: image/jpeg")), ("no-store", 1))
                    self.assertTrue(r.headers["content-type"].startswith("multipart/x-mixed-replace"))


class HangDoiTest(unittest.TestCase):
    def test_tin_dang_cho_cung_loc_lai(self):
        async def chay(truoc: User, sau: User):
            b = Broadcaster()
            q = b.subscribe(NguoiNhan.tu_tai_khoan(truoc))
            for ev in (LUOT, {"loai": "vi_pham", "id": 1}, GIAM_SAT):
                await b.publish(ev, 1)
            b.doi_nguoi(q, NguoiNhan.tu_tai_khoan(sau))
            b.doi_nguoi(asyncio.Queue(), NguoiNhan({}, None))  # ket noi da dong: bo qua
            return [q.get_nowait()["loai"] for _ in range(q.qsize())]
        for truoc, sau, con in ((User(role=GS), User(role=NS), ["luot"]), (User(role=GS), User(role=BCH), ["luot", "vi_pham", "giam_sat_trang_thai"]),
                                (User(role=TT, team_id=1), User(role=TT, team_id=2), ["luot"])):
            with self.subTest(sau=sau.role):
                self.assertEqual(asyncio.run(chay(truoc, sau)), con)


for _c in ("PhanQuyenCase",):
    del globals()[_c]

if __name__ == "__main__":
    unittest.main()
