"""Test DA6 buoc 4: luong gui tin Zalo (app/zalo_service.py): noi dung, anh, thu lai, qua han, khoi dong lai, vi pham bi gop truoc khi gui, khong giu
ket noi CSDL, dung nhanh, log khong co token hay chat id, va ca duong tu camera gia toi tin Zalo.
Khong goi Zalo that: ZaloGia la httpx.MockTransport, app_helpers.py chan mang cua httpx.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_gui_zalo.py"""
import json
import logging
import sys
import threading
import time
import unittest
from datetime import timedelta
from email import message_from_bytes
from pathlib import Path
from unittest import mock

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import TEST_DB, TZ  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from test_giam_sat import MU, nguoi  # noqa: E402
from test_giam_sat_service import A  # noqa: E402
from test_thong_bao import CHAT, ThongBaoCase  # noqa: E402
from test_zalo import GUI_DUOC, JPG, TOKEN, ZaloGia, loi  # noqa: E402

from app import zalo_service as zs  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import BienBan, SuKienViPham, ThongBao, User, Worker  # noqa: E402
from app.services import thong_bao as tb  # noqa: E402
from app.services import xu_ly_vi_pham as xl  # noqa: E402
from app.services.vi_pham import DA_GOP  # noqa: E402
from app.zalo_service import ZaloService  # noqa: E402

ANH = "2026-10-20/100000_0123456789ab.jpg"
MANG = httpx.ConnectError("khong co mang")


def doc_tin(yc: httpx.Request) -> tuple[str, str, bytes | None]:
    """(chat id, chu, anh) cua mot yeu cau gui toi Zalo."""
    if yc.url.path.endswith("/sendMessage"):
        d = json.loads(yc.content)
        assert set(d) == {"chat_id", "text"}, d
        return d["chat_id"], d["text"], None
    assert yc.url.path.endswith("/sendPhoto"), yc.url.path
    phan = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True)
            for p in message_from_bytes(b"Content-Type: " + yc.headers["content-type"].encode() + b"\r\n\r\n" + yc.content).get_payload()}
    assert set(phan) == {"chat_id", "caption", "photo"}, set(phan)
    return phan["chat_id"].decode(), phan["caption"].decode(), phan["photo"]


class GuiZaloCase(ThongBaoCase):
    def setUp(self):
        super().setUp()
        self.cfg.zalo_enabled, self.cfg.zalo_bot_token, self.cfg.zalo_chat_id = True, TOKEN, CHAT
        (self.goc / ANH).parent.mkdir(parents=True)
        (self.goc / ANH).write_bytes(JPG)

    def may(self, *tra, **kw) -> tuple[ZaloService, ZaloGia]:
        z = ZaloGia(*(tra or (GUI_DUOC,)))
        for k, v in kw.items():
            self.cfg.settings["vi_pham"]["zalo"][k] = v
        return ZaloService(self.cfg, self.db, self.goc, z), z

    def co_anh(self, khoa: str, rel: str = ANH) -> None:
        self.hang.tep(khoa, "anh", rel)
        self.assertTrue(self.hang.cho_xong(10))

    def sau(self, giay: float) -> None:
        self.gio += timedelta(seconds=giay)

    def gui_het(self, sv: ZaloService) -> int:
        n = 0
        while sv.gui_mot_tin():
            n += 1
        return n

    def zalo(self, *trang_thai) -> list[ThongBao]:
        return [x for x in self.cac(None, *trang_thai) if x.kenh == "zalo"]

    def mot_chat(self) -> None:
        """Chi con mot tin Zalo cho de gui, de dem cho gon."""
        with self.db.session() as s:
            for x in s.scalars(select(ThongBao).where(ThongBao.kenh == "zalo", ThongBao.chat_id == CHAT[1])):
                s.delete(x)
            s.commit()


class NoiDungTest(GuiZaloCase):
    def test_cho_du_giay_roi_gui_anh_kem_chu(self):
        self.ghi("a", self.a)
        self.co_anh("a")
        sv, z = self.may()
        self.sau(9.9)
        self.assertEqual((self.gui_het(sv), len(z.goi)), (0, 0))
        self.sau(0.1)
        self.assertEqual(self.gui_het(sv), 2)
        chu = f"Vi phạm số {self.sk('a').id}: thiếu mũ bảo hộ\nNguyễn Văn An\nCamera phòng lab, 10:00 ngày 20/10/2026"
        self.assertEqual([doc_tin(yc) for yc in z.goi], [(c, chu, JPG) for c in CHAT])
        self.assertEqual({(x.trang_thai, x.so_lan_thu, x.loi_cuoi, x.xong_luc) for x in self.zalo()}, {("da_gui", 1, None, self.gio)})
        self.sau(3600)
        self.assertEqual(self.gui_het(sv), 0)

    def test_khong_co_anh_thi_gui_chu(self):
        (self.goc.parent / "bi_mat.jpg").write_bytes(JPG)
        for khoa, rel, kem in (("chua_co", None, True), ("tep_mat", "2026-10-20/khong_co.jpg", True), ("ngoai_thu_muc", "../bi_mat.jpg", True),
                               ("khong_kem", ANH, False)):
            with self.subTest(khoa):
                self.ghi(khoa, self.a)
                if rel:
                    self.co_anh(khoa, rel)
                sv, z = self.may(kem_anh=kem)
                self.sau(10)
                self.assertEqual((self.gui_het(sv), z.ham), (2, ["sendMessage"] * 2))
                self.assertIn("Nguyễn Văn An", doc_tin(z.goi[0])[1])

    def test_zalo_khong_nhan_anh_thi_gui_lai_dang_chu(self):
        self.ghi("a", self.a)
        self.mot_chat()
        self.co_anh("a")
        sv, z = self.may(loi(424), GUI_DUOC)
        self.sau(10)
        with self.assertLogs("uvicorn.error", "WARNING") as nk:
            self.assertEqual((self.gui_het(sv), z.ham), (1, ["sendPhoto", "sendMessage"]))
        self.assertIn("khong nhan anh", nk.output[0])
        self.assertEqual([x.trang_thai for x in self.zalo()], ["da_gui"])

    def test_nguoi_la_chua_ro_ten_va_duong_dan(self):
        self.ghi("la", loai="nguoi_la")
        self.ghi("chua_ro", cam=self.cam2, mon_thieu=["hardhat", "vest"])
        self.cfg.zalo_dia_chi_web = "http://192.168.1.10:8000/"
        sv, z = self.may()
        self.sau(10)
        self.gui_het(sv)
        la, chua_ro = self.sk("la").id, self.sk("chua_ro").id
        self.assertEqual([doc_tin(yc)[1] for yc in z.goi[::2]],
                         [f"Vi phạm số {la}: người lạ\nChưa rõ danh tính\nCamera phòng lab, 10:00 ngày 20/10/2026\nhttp://192.168.1.10:8000/vi-pham/{la}",
                          f"Vi phạm số {chua_ro}: thiếu mũ bảo hộ, áo phản quang\nChưa rõ danh tính\nCamera kho, 10:00 ngày 20/10/2026\n"
                          f"http://192.168.1.10:8000/vi-pham/{chua_ro}"])

    def test_chi_co_cac_muc_cho_phep(self):
        """DE_TAI_DO_AN.md muc 6.9: khong ma cong nhan, khong diem, khong so dien thoai, khong clip."""
        with self.db.session() as s:
            s.get(Worker, self.a).phone = "0912345678"
            s.commit()
        self.ghi("a", self.a, diem=0.7321)
        self.hang.tep("a", "clip", "2026-10-20/100000_0123456789ab.mp4")
        self.co_anh("a")
        sv, z = self.may()
        self.sau(10)
        self.gui_het(sv)
        for yc in z.goi:
            for cam in (b"CN001", b"0912345678", b"0.7", b".mp4", TOKEN.encode()):
                self.assertNotIn(cam, yc.content)

    def test_bien_ban(self):
        with self.db.session() as s:
            b = BienBan(worker_id=self.a, so="BB-2026-0002", vi_pham_luc=self.gio, trang_thai="cho_ky", lan_thu=2, anh=[])
            s.add(b)
            s.flush()
            s.scalar(select(User).where(User.username == "tt")).zalo_chat_id = "chattt"
            s.flush()
            tb.bao_bien_ban(s, b, {"cong_nhan": {"ma": "CN001", "ten": "Nguyễn Văn An", "to": "Tổ cốp pha"}, "cua_so_ngay": 30}, "Nhắc nhở và báo tổ trưởng", True,
                            self.gio)
            s.commit()
            i = b.id
        self.cfg.zalo_dia_chi_web = "http://192.168.1.10:8000"
        sv, z = self.may()
        self.assertEqual(self.gui_het(sv), 1)  # gui ngay, khong cho anh
        self.assertEqual(doc_tin(z.goi[0]), ("chattt", "Biên bản BB-2026-0002\nCN001 Nguyễn Văn An, Tổ cốp pha\nLần thứ 2 trong 30 ngày. Nhắc nhở và báo tổ "
                                                       f"trưởng.\nhttp://192.168.1.10:8000/vi-pham/bien-ban/{i}", None))

        with self.db.session() as s:  # huy truoc khi gui thi bo tin
            tb.bao_bien_ban(s, s.get(BienBan, i), {"cong_nhan": {"ma": "", "ten": "", "to": None}, "cua_so_ngay": 30}, "x", True, self.gio)
            s.get(BienBan, i).trang_thai = "huy"
            s.commit()
        self.assertEqual((self.gui_het(sv), len(z.goi)), (0, 1))
        self.assertEqual(sorted(x.trang_thai for x in self.zalo()), ["bo", "da_gui"])


class TruocKhiGuiTest(GuiZaloCase):
    def test_ten_lay_luc_gui(self):
        self.ghi("a")
        self.sau(5)
        self.ghi("a", self.a)  # co ten truoc khi gui
        self.sau(5)
        sv, z = self.may()
        self.gui_het(sv)
        self.assertEqual([doc_tin(yc)[1].split("\n")[1] for yc in z.goi], ["Nguyễn Văn An"] * 2)

    def test_bi_gop_truoc_khi_gui(self):
        self.ghi("giu", self.a)
        self.ghi("moi")
        self.gop("moi", "giu")
        sv, z = self.may()
        self.sau(10)
        self.gui_het(sv)
        self.assertEqual([doc_tin(yc)[:2] for yc in z.goi],
                         [(c, f"Vi phạm số {self.sk('giu').id}: thiếu mũ bảo hộ\nNguyễn Văn An\nCamera phòng lab, 10:00 ngày 20/10/2026") for c in CHAT])

    def test_gop_sang_vi_pham_cu_hon_chua_bao_thi_tin_theo_vi_pham_do(self):
        self.ghi("truoc")
        self.sau(60)
        self.ghi("giu")
        self.sau(60)
        self.ghi("moi", self.b)
        self.gop("moi", "giu")
        self.ghi("giu", self.b, bat_dau_luc=self.gio - timedelta(seconds=60))
        sv, z = self.may()
        self.sau(10)
        self.gui_het(sv)
        so = [doc_tin(yc)[1].split("\n")[:2] for yc in z.goi]
        self.assertEqual(so, [[f"Vi phạm số {self.sk('truoc').id}: thiếu mũ bảo hộ", "Chưa rõ danh tính"]] * 2
                         + [[f"Vi phạm số {self.sk('giu').id}: thiếu mũ bảo hộ", "Trần Văn Bình"]] * 2)

    def test_bao_nham_hoac_da_dong_vi_gop_thi_bo_xac_minh_dung_thi_van_gui(self):
        for khoa, hanh_dong, kw, gui in (("nham", "bao_nham", {}, 0), ("gop", "dung", {"chi_tiet": {"ly_do_dong": DA_GOP}}, 0), ("dung", "dung", {}, 2)):
            with self.subTest(khoa):
                self.ghi(khoa, self.a, **kw)
                with self.db.session() as s:
                    xl.xac_minh(s, s.scalar(select(User).where(User.username == "gs")), [self.sk(khoa).id], hanh_dong, TZ, ly_do="x")
                sv, z = self.may()
                self.sau(10)
                self.gui_het(sv)
                self.assertEqual((len(z.goi), {x.trang_thai for x in self.cac(khoa) if x.kenh == "zalo"}), (gui, {"da_gui" if gui else "bo"}))

    @unittest.skipIf(TEST_DB.startswith("sqlite"), "SQLite khong co khoa dong")
    def test_dang_gop_dung_luc_sap_gui_thi_cho_roi_bo(self):
        self.ghi("giu", self.a)
        self.ghi("moi")
        self.dat("giu", "zalo", tb.DA_GUI)
        sv, z = self.may()
        self.sau(10)
        with self.db.session() as s:
            e, giu = (s.scalar(select(SuKienViPham).where(SuKienViPham.khoa == k)) for k in ("moi", "giu"))
            tb.BaoViPham.gop(s, e, giu)
            s.flush()
            t = threading.Thread(target=self.gui_het, args=(sv,))
            t.start()
            time.sleep(0.5)
            self.assertTrue(t.is_alive())
            s.commit()
        t.join(10)
        self.assertEqual((t.is_alive(), z.goi, len(self.zalo(tb.BO))), (False, [], 2))


class ThuLaiTest(GuiZaloCase):
    def mot_tin(self) -> ThongBao:
        x, = self.zalo()
        return x

    def test_mat_mang_thu_lai_thua_dan_roi_thoi(self):
        self.ghi("a", self.a)
        self.mot_chat()
        sv, z = self.may(MANG, so_lan_thu=5)
        self.sau(10)
        with self.assertLogs("uvicorn.error", "WARNING") as nk:
            self.assertEqual(self.gui_het(sv), 1)
            for i, phut in enumerate((1, 5, 30, 120), 1):
                x = self.mot_tin()
                self.assertEqual((x.trang_thai, x.so_lan_thu, x.thu_lai_luc, x.xong_luc), ("cho_gui", i, self.gio + timedelta(minutes=phut), None))
                self.assertIn("Không kết nối được tới Zalo", x.loi_cuoi)
                self.sau(phut * 60 - 1)
                self.assertEqual(self.gui_het(sv), 0)
                self.sau(1)
                self.assertEqual(self.gui_het(sv), 1)
        x = self.mot_tin()
        self.assertEqual((x.trang_thai, x.so_lan_thu, x.xong_luc, len(z.goi)), ("loi", 5, self.gio, 5))
        self.assertEqual(len(nk.output), 1)  # cung mot loi thi chi ghi log mot lan
        self.sau(86400)
        self.assertEqual(self.gui_het(sv), 0)

    def test_co_mang_lai_thi_gui_duoc(self):
        self.ghi("a", self.a)
        self.mot_chat()
        sv, z = self.may(MANG, (503, loi(503)), (500, "loi may chu"), GUI_DUOC)
        for phut in (1, 1, 5, 30):
            self.sau(phut * 60)
            self.gui_het(sv)
        x = self.mot_tin()
        self.assertEqual((x.trang_thai, x.so_lan_thu, x.loi_cuoi, len(z.goi)), ("da_gui", 4, None, 4))

    def test_loi_khong_gui_lai_duoc_thi_thoi_ngay(self):
        for ma, cau in ((401, "Token của bot sai"), (410, "Chat id không đúng"), (422, "không được gửi tin cho chat id này"), (429, "hết hạn mức"),
                        (400, "nội dung gửi chưa đúng"), (423, "từ bị cấm")):
            with self.subTest(ma):
                self.ghi(f"k{ma}", self.a)
                sv, z = self.may(loi(ma, f"chat_id {CHAT[0]} {CHAT[1]} token {TOKEN}"))
                self.sau(10)
                self.gui_het(sv)
                self.sau(3600)
                self.gui_het(sv)
                ds = [x for x in self.cac(f"k{ma}") if x.kenh == "zalo"]
                self.assertEqual((len(z.goi), {(x.trang_thai, x.so_lan_thu) for x in ds}), (2, {("loi", 1)}))
                for x in ds:
                    self.assertIn(cau, x.loi_cuoi)
                    for bi_mat in (TOKEN, TOKEN.split(":")[1], x.chat_id):
                        self.assertNotIn(bi_mat, x.loi_cuoi)

    def test_qua_24_gio_thi_bo_va_ghi_loi(self):
        self.ghi("a", self.a)
        self.mot_chat()
        sv, z = self.may(MANG, so_lan_thu=20)
        for phut in (1, 1, 5, 30):
            self.sau(phut * 60)
            self.gui_het(sv)
        self.sau(24 * 3600)
        n = len(z.goi)
        self.assertEqual(self.gui_het(sv), 0)
        x = self.mot_tin()
        self.assertEqual((n, len(z.goi), x.trang_thai, x.xong_luc), (4, 4, "loi", self.gio))
        self.assertRegex(x.loi_cuoi, r"^Chờ quá 24 giờ nên không gửi nữa\. Lỗi lần cuối: Không kết nối được tới Zalo")

    def test_khoi_dong_lai_gui_tiep_phan_con_lai(self):
        self.ghi("a", self.a)
        self.ghi("b", self.b)
        sv, z = self.may()
        self.sau(10)
        sv.gui_mot_tin()
        sv2, z2 = self.may()  # chay lai ung dung
        self.assertEqual(self.gui_het(sv2), 3)
        self.assertEqual((len(z.goi), len(z2.goi), {x.trang_thai for x in self.zalo()}), (1, 3, {"da_gui"}))
        self.assertEqual(len({(doc_tin(yc)[:2]) for yc in z.goi + z2.goi}), 4)

    def test_gui_xong_thi_mat_csdl_khong_gui_lai(self):
        self.ghi("a", self.a)
        commit, hong = Session.commit, []
        sv, z = self.may()
        goi = z.handler

        def gui(yc):
            hong.append(1)
            return goi(yc)
        z.handler = gui

        def luu(s):
            if hong and len(z.goi) == 1:  # CSDL tat dung luc ghi ket qua cua tin dau
                raise OperationalError("UPDATE", None, Exception("mat ket noi"))
            commit(s)
        self.sau(10)
        with mock.patch.object(Session, "commit", luu):
            for _ in range(3):  # CSDL van tat: khong goi Zalo them lan nao
                with self.assertRaises(OperationalError):
                    sv.gui_mot_tin()
                self.sau(600)
        self.assertEqual((len(z.goi), {x.trang_thai for x in self.zalo()}), (1, {"cho_gui"}))
        self.assertEqual(self.gui_het(sv), 1)
        self.assertEqual(([doc_tin(yc)[0] for yc in z.goi], {x.trang_thai for x in self.zalo()}), (list(CHAT), {"da_gui"}))

    def test_mot_tin_hong_khong_chan_cac_tin_sau(self):
        self.ghi("hong", self.a)
        self.ghi("tot", self.b)
        i, tin_zalo = self.sk("hong").id, tb.tin_zalo

        def soan(x, *a):
            if x.su_kien_id == i:
                raise KeyError("x")
            return tin_zalo(x, *a)
        sv, z = self.may()
        self.sau(10)
        with mock.patch.object(zs, "tin_zalo", soan), self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.gui_het(sv), 2)
        self.assertEqual([(x.trang_thai, x.loi_cuoi) for x in self.cac("hong") if x.kenh == "zalo"], [("loi", "Không soạn được tin (KeyError)")] * 2)


class LuongGuiTest(GuiZaloCase):
    def setUp(self):
        super().setUp()
        self.va(zs, "NHIP_GIAY", 0.02)
        self.va(zs, "CHO_CSDL_GIAY", 0.05)

    def chay(self, sv: ZaloService) -> None:
        self.addCleanup(sv.stop)
        sv.start()

    def test_luong_tu_gui_va_khong_giu_ket_noi_luc_cho_mang(self):
        dang_muon = []
        sv, z = self.may()
        goi = z.handler
        z.handler = lambda yc: (dang_muon.append(self.db.engine.pool.checkedout()), goi(yc))[1]
        self.chay(sv)
        self.ghi("a", self.a)
        self.sau(10)
        self.cho(lambda: len(dang_muon) == 2)  # luc nay test khong duoc dong toi CSDL, keo dem ca ket noi cua test
        self.assertEqual(dang_muon, [0, 0])
        self.cho(lambda: len(self.zalo(tb.DA_GUI)) == 2)
        sv.stop()
        self.assertFalse([t.name for t in threading.enumerate() if t.name == "zalo"])

    def test_dung_nhanh_ca_khi_mang_dang_treo(self):
        self.va(zs, "CHO_TAT_GIAY", 0.3)
        vao, ra = threading.Event(), threading.Event()
        self.addCleanup(ra.set)
        sv, z = self.may()
        goi = z.handler
        z.handler = lambda yc: (vao.set(), ra.wait(30), goi(yc))[2]
        self.ghi("a", self.a)
        self.sau(10)
        sv.start()
        self.assertTrue(vao.wait(10))
        t = time.monotonic()
        sv.stop(0.3)
        self.assertLess(time.monotonic() - t, 2)
        ra.set()
        sv._luong.join(10)
        self.assertEqual((sv._luong.is_alive(), len(z.goi)), (False, 1))  # khong gui them tin nao sau khi bao dung

    def test_csdl_loi_thi_thu_lai_khong_ghi_log_lien_tuc(self):
        lay, lan = ZaloService._lay_tin, []

        def hong(sv):
            lan.append(1)
            if len(lan) <= 5:
                raise OperationalError("SELECT", None, Exception("mat khau csdl"))
            return lay(sv)
        self.ghi("a", self.a)
        self.sau(10)
        sv, z = self.may()
        with mock.patch.object(ZaloService, "_lay_tin", hong), self.assertLogs("uvicorn.error", "WARNING") as nk:
            self.chay(sv)
            self.cho(lambda: len(self.zalo(tb.DA_GUI)) == 2)
        loi_csdl = [x for x in nk.output if "CSDL" in x]
        self.assertEqual(len(loi_csdl), 1)
        self.assertNotIn("mat khau csdl", "".join(nk.output))


class LogTest(GuiZaloCase):
    def khoi_dong(self, **kw) -> tuple[int, str]:
        for k, v in kw.items():
            setattr(self.cfg, k, v)
        with self.assertLogs("uvicorn.error", "INFO") as nk:
            sv, _ = self.may()
            sv.start()
            sv.stop()
        self.assertEqual(len(nk.records), 1, nk.output)
        chu = nk.records[0].getMessage()
        for bi_mat in (TOKEN, TOKEN.split(":")[1], *CHAT, "chattt", "may-la"):
            self.assertNotIn(bi_mat, chu)
        return nk.records[0].levelno, chu

    def test_mot_dong_luc_khoi_dong(self):
        muc, chu = self.khoi_dong(zalo_enabled=False)
        self.assertEqual((muc, "Zalo dang tat" in chu), (logging.INFO, True))
        muc, chu = self.khoi_dong(zalo_enabled=True)
        self.assertEqual((muc, chu), (logging.INFO, "SafeGate: Zalo dang bat. Tin vi pham gui toi 2 chat id. Tin bien ban: 0 tai khoan co Zalo chat id"))
        muc, chu = self.khoi_dong(zalo_dia_chi_web="http://localhost:8000/may-la")
        self.assertEqual((muc, "ZALO_DIA_CHI_WEB khong dung dang" in chu), (logging.WARNING, True))
        self.cfg.zalo_dia_chi_web = None
        muc, chu = self.khoi_dong(zalo_chat_id=())
        self.assertEqual((muc, "chua co chat id nao" in chu, "ZALO_CHAT_ID" in chu), (logging.WARNING, True, True))
        with self.db.session() as s:
            for ten in ("tt", "gs_khoa", "ns"):  # chi to truong, ban chi huy dang hoat dong moi nhan tin bien ban
                s.scalar(select(User).where(User.username == ten)).zalo_chat_id = "chattt"
            s.commit()
        muc, chu = self.khoi_dong()
        self.assertEqual((muc, "chua co ZALO_CHAT_ID" in chu, "1 tai khoan" in chu), (logging.WARNING, True, True))
        for token, can_co in ((None, "Chưa có ZALO_BOT_TOKEN"), ("co dau cach # ghi chu", "ký tự lạ")):
            muc, chu = self.khoi_dong(zalo_bot_token=token, zalo_chat_id=CHAT)
            self.assertEqual((muc, "KHONG gui duoc tin nao" in chu, can_co in chu), (logging.WARNING, True, True))

    def test_log_khi_gui_loi_khong_co_token_chat_id(self):
        # cau loi co ca token lan chat id cua tin dang gui; muc log mo het co
        for ten in ("httpx", "uvicorn.error"):
            lg = logging.getLogger(ten)
            self.addCleanup(lg.setLevel, lg.level)
            lg.setLevel(logging.DEBUG)
        self.ghi("a", self.a)
        self.co_anh("a")
        sv, z = self.may(httpx.ConnectError(f"https://bot-api.zaloplatforms.com/bot{TOKEN}/sendPhoto {CHAT[0]}"), loi(410, f"{CHAT[1]} {TOKEN}"))
        self.sau(10)
        with self.assertLogs(level="DEBUG") as nk:
            self.gui_het(sv)
        chu = "\n".join(nk.output) + "".join(x.loi_cuoi for x in self.zalo())
        self.assertEqual(len(z.goi), 2)
        self.assertIn("chua gui duoc tin Zalo", chu)
        for bi_mat in (TOKEN, TOKEN.split(":")[1], *CHAT):
            self.assertNotIn(bi_mat, chu)


class UngDungTest(GuiZaloCase):
    """Qua create_app that: giam sat (camera gia), hang ghi, luong Zalo, API."""

    def ung_dung(self, z: ZaloGia, **kw):
        self.va(zs, "NHIP_GIAY", 0.02)
        app = create_app(self.cfg, start_gate=False, giam_sat_models=self.mo_hinh, giam_sat_reader=self.doc, zalo_transport=z, **kw)
        self.addCleanup(app.state.db.engine.dispose)
        c = TestClient(app)
        c.__enter__()
        self.addCleanup(c.__exit__, None, None, None)
        return app, c

    def test_tu_camera_toi_chuong_va_tin_zalo(self):
        self.cfg.settings["vi_pham"]["zalo"]["cho_anh_giay"] = 1
        self.doc.dat([(A, nguoi(), ("ao",))])
        z = ZaloGia(GUI_DUOC)
        app, c = self.ung_dung(z, start_giam_sat=True)
        e = self.mot(lambda e: e.anh)
        self.assertEqual(self.ai(e.khoa), ["admin", *sorted(CHAT), "gs", "qt"])
        self.sau(1)
        self.cho(lambda: len(self.zalo(tb.DA_GUI)) == 2)
        chat, chu, anh = doc_tin(z.goi[0])
        self.assertEqual((chat, anh), (CHAT[0], (self.goc / e.anh).read_bytes()))
        self.assertTrue(chu.startswith(f"Vi phạm số {e.id}: thiếu mũ bảo hộ\nNguyễn Văn An\nCamera phòng lab, "), chu)
        self.assertEqual(c.post("/api/dang-nhap", json={"username": "gs", "password": "mat-khau-test"}).status_code, 200)
        d = c.get("/api/thong-bao").json()
        self.assertEqual((d["chua_doc"], d["ds"][0]["tieu_de"], d["ds"][0]["duong_dan"]), (1, "Thiếu mũ bảo hộ", f"/vi-pham/{e.id}"))

    def test_bat_ma_thieu_token_thi_web_van_chay_va_khong_tao_tin(self):
        self.cfg.zalo_bot_token = None
        self.doc.dat([(A, nguoi(), ("ao",))])
        z = ZaloGia(GUI_DUOC)
        with self.assertLogs("uvicorn.error", "WARNING") as nk:
            app, c = self.ung_dung(z, start_giam_sat=True)
        self.assertIn("Chưa có ZALO_BOT_TOKEN", "".join(nk.output))
        e = self.mot()
        self.assertEqual((self.ai(e.khoa), c.get("/api/toi").status_code, app.state.bien_ban.zalo, z.goi), (["admin", "gs", "qt"], 401, False, []))

    def test_tat_web_thi_luong_zalo_dung(self):
        luong = lambda: {t for t in threading.enumerate() if t.name == "zalo"}  # noqa: E731
        truoc = luong()
        app = create_app(self.cfg, start_gate=False, zalo_transport=ZaloGia(GUI_DUOC))
        self.addCleanup(app.state.db.engine.dispose)
        with TestClient(app):
            self.assertEqual(len(luong() - truoc), 1)
        self.assertEqual(luong() - truoc, set())

    def test_bat_thi_chot_bien_ban_cung_tao_tin_zalo(self):
        for bat in (True, False):
            self.cfg.zalo_enabled = bat
            app = create_app(self.cfg, start_gate=False, zalo_transport=ZaloGia(GUI_DUOC))
            self.assertEqual(app.state.bien_ban.zalo, bat)
            app.state.db.engine.dispose()

    def test_mon_thieu_trong_tin_la_mon_luc_gui(self):
        self.ghi("a", self.a)
        self.ghi("a", self.a, mon_thieu=["hardhat", "vest"])
        sv, z = self.may()
        self.sau(10)
        self.gui_het(sv)
        self.assertEqual(MU, "hardhat")
        self.assertIn("thiếu mũ bảo hộ, áo phản quang", doc_tin(z.goi[0])[1])


if __name__ == "__main__":
    unittest.main()
