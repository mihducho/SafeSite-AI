"""Test DA5a buoc 1 (docs/VIEC_TREO.md muc 15, 16).

- LuongHinhKhongGiuKetNoiTest: 3 luong /stream/gate dang phat -> khong giu ket noi CSDL nao (SQLite dang TEP: CSDL trong
  bo nho dung chung 1 ket noi nen khong do duoc).
- LocSuKienTest: su kien WebSocket loc theo quyen va to. Loai gia khai bao tam bang mock.patch.dict.
Kiem "khong nhan": sau su kien can thu, phat them 1 su kien "luot" lam moc (ai cung nhan); cai den truoc moc la da nhan.
"""
import asyncio
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import app_config, vn  # noqa: E402
from test_app import AppCase  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, VAI_TRO, PhanQuyenCase  # noqa: E402

from app import quyen  # noqa: E402
from app.events import QUYEN_SU_KIEN, Broadcaster, NguoiNhan  # noqa: E402
from app.models import User  # noqa: E402

MOC = {"loai": "luot", "id": -1}
CHO_TOI_DA = 10.0  # giay


class LuongHinhKhongGiuKetNoiTest(AppCase):
    def make_app(self, **kw):
        self.cfg = app_config(f"sqlite:///{Path(self.tmp.name, 'tam.db').as_posix()}", tmp=self.tmp.name)
        return super().make_app(**kw)

    def test_3_luong_dang_phat_khong_giu_ket_noi(self):
        self.login()
        dang_phat, tha = threading.Semaphore(0), threading.Event()
        ket_qua = []

        def ve_khung():  # moi luong dung lai o khung dau (da qua kiem quyen, dang phat) cho toi khi test do xong
            dang_phat.release()
            tha.wait(CHO_TOI_DA)
            return b"\xff\xd8gia"

        def xem():
            r = self.client.get("/stream/gate", params={"so_khung": 2})
            ket_qua.append((r.status_code, r.content.count(b"--frame")))

        luong = [threading.Thread(target=xem, daemon=True) for _ in range(3)]
        with mock.patch.object(self.app.state.gate, "render_frame", ve_khung):
            try:
                for t in luong:
                    t.start()
                han = time.monotonic() + CHO_TOI_DA
                da_phat = [dang_phat.acquire(timeout=max(0.0, han - time.monotonic())) for _ in luong]
                dang_giu = self.app.state.db.engine.pool.checkedout()
            finally:
                tha.set()
                for t in luong:
                    t.join(CHO_TOI_DA)
        self.assertEqual(da_phat, [True] * 3, "khong du 3 luong cung phat")
        self.assertEqual(dang_giu, 0)
        self.assertEqual(ket_qua, [(200, 2)] * 3)  # dong phien som khong lam hong luong hinh


class LocSuKienTest(PhanQuyenCase):
    def khai_bao(self, **loai):
        p = mock.patch.dict(QUYEN_SU_KIEN, loai)
        p.start()
        self.addCleanup(p.stop)

    def nhan_duoc(self, vai_tro: str, *su_kien) -> list:
        """Dang nhap vai tro, mo WebSocket, phat cac (su kien, ma to) -> cac su kien nhan duoc."""
        self.dang_nhap(vai_tro)
        events, out = self.app.state.events, []
        with self.client.websocket_connect("/ws/events") as ws:
            self.assertEqual(ws.receive_json()["loai"], "trang_thai")  # gui ngay khi ket noi
            for ev, to in (*su_kien, (MOC, None)):
                self.client.portal.call(events.publish, ev, to)
            while (ev := ws.receive_json()) != MOC:
                out.append(ev)
        return out

    def test_a_6_vai_tro_van_nhan_luot_va_trang_thai(self):
        luot, tt = {"loai": "luot", "id": 1, "mau": "xanh"}, {"loai": "trang_thai", "trang_thai": "dang_chay"}
        for vt in (*VAI_TRO, "admin"):
            with self.subTest(vai_tro=vt):
                self.assertEqual(self.nhan_duoc(vt, (luot, None), (tt, None), (luot, self.t2)), [luot, tt, luot])

    def test_b_khong_co_quyen_thi_khong_nhan(self):
        self.khai_bao(gia_xac_minh=quyen.VI_PHAM_XAC_MINH)
        ev = {"loai": "gia_xac_minh", "id": 5}
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt):
                self.assertEqual(self.nhan_duoc(vt, (ev, self.t1)), [ev] if vt in (QT, GS) else [])

    def test_c_to_truong_chi_nhan_to_minh(self):
        self.khai_bao(gia_theo_to=quyen.VI_PHAM_XEM)
        to_1, to_2, thieu = ({"loai": "gia_theo_to", "id": i} for i in (1, 2, 3))
        gui = ((to_1, self.t1), (to_2, self.t2), (thieu, None))
        self.assertEqual(self.nhan_duoc(TT, *gui), [to_1])
        for vt in (QT, BCH, GS):  # xem moi to: nhan ca tin thieu ma to
            with self.subTest(vai_tro=vt):
                self.assertEqual(self.nhan_duoc(vt, *gui), [to_1, to_2, thieu])
        for vt in (NS, BV):  # khong co quyen vi_pham.xem
            with self.subTest(vai_tro=vt):
                self.assertEqual(self.nhan_duoc(vt, *gui), [])
        with self.app.state.db.session() as s:
            s.get(User, self.ids[TT]).team_id = None
            s.commit()
        self.assertEqual(self.nhan_duoc(TT, *gui), [])  # to truong chua gan to: khong nhan tin nao

    def test_d_loai_chua_khai_bao_khong_gui_cho_ai(self):
        for vt in VAI_TRO:
            with self.subTest(vai_tro=vt), self.assertLogs("uvicorn.error", "WARNING") as nk:
                self.assertEqual(self.nhan_duoc(vt, ({"loai": "chua_khai_bao"}, self.t1), ({"id": 9}, None)), [])
            self.assertEqual(len([m for m in nk.output if "QUYEN_SU_KIEN" in m]), 2)

    def test_e_noi_dung_su_kien_cu_khong_doi(self):
        luot = self.add_check(vn(29, 7, 0), face_index=1)  # su kien that cua xu_ly_luot (Bình, to 1)
        tt = {"loai": "trang_thai", **self.app.state.gate.status()}
        self.assertEqual(self.nhan_duoc(TT, (luot, self.t1), (tt, None)), [luot, tt])
        self.assertEqual(set(luot), {
            "loai", "id", "mau", "thong_bao", "thong_bao_phu", "cong_nhan", "hanh_dong", "huong", "ly_do_ghi", "gio",
            "thoi_diem", "ket_qua", "thieu", "trang_thai_mat", "diem", "anh", "ghi_cong", "vao_lai", "som_co_phep",
            "canh_bao_dieu_kien", "mau_dieu_kien"})
        self.assertEqual(set(luot["cong_nhan"]), {"id", "ma", "ten"})
        self.assertEqual(set(tt), {"loai", "trang_thai", "loi", "mat_camera", "gian_doan", "pha", "so_luot", "nguon",
                                   "cong_id", "xoay", "do_phan_giai", "khung_giay"})


class BroadcasterTest(unittest.TestCase):
    def test_khai_bao_dung_ma_quyen(self):
        self.assertEqual(QUYEN_SU_KIEN, {"luot": "man_hinh_cong.xem", "trang_thai": "man_hinh_cong.xem",
                                         "vi_pham": "vi_pham.xem", "giam_sat_trang_thai": "giam_sat.xem"})
        self.assertLessEqual(set(QUYEN_SU_KIEN.values()), set(quyen.QUYEN))

    def test_hang_doi_day_chi_bo_tin_cu_cua_nguoi_duoc_nhan(self):
        async def chay():
            b = Broadcaster(queue_size=2)
            xem = b.subscribe(NguoiNhan.tu_tai_khoan(User(role=BV)))
            khong = b.subscribe(NguoiNhan(quyen={}, to=None))
            for i in range(3):
                await b.publish({"loai": "luot", "id": i})
            con = [xem.get_nowait()["id"] for _ in range(xem.qsize())]
            b.unsubscribe(xem)
            b.unsubscribe(xem)  # go hai lan khong loi
            return con, khong.qsize(), b.clients
        self.assertEqual(asyncio.run(chay()), ([1, 2], 0, 1))


if __name__ == "__main__":
    unittest.main()
