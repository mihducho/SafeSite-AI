"""Test DA6 buoc 1 (prompt_dai_tu/PROMPT_DA6_VI_PHAM_BIEN_BAN.md): goi Zalo Bot API, scripts/thu_zalo.py, vi_pham.zalo, bien Zalo trong .env.

KHONG goi Zalo that: moi yeu cau di qua httpx.MockTransport, ket noi mang that bi chan o TestZalo.setUp. Token, chat id deu la gia.
Chay: .venv\\Scripts\\python.exe -m unittest tests.test_zalo -v"""
import contextlib
import io
import json
import logging
import os
import sys
import tempfile
import traceback
import unittest
from email import message_from_bytes
from pathlib import Path
from unittest import mock
from urllib.parse import quote

import cv2
import httpx
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import AppConfig, load_app_config  # noqa: E402
from app.services.zalo import ANH_TOI_DA, CHU_TOI_DA, ZaloBot, ZaloError  # noqa: E402
from scripts import thu_zalo  # noqa: E402
from src.config import DEFAULT_SETTINGS, MAC_DINH_DO_AN, load_settings  # noqa: E402

TOKEN = "123456789:TOKEN-gia+chi=de-test"
CHAT = "chat-gia-0001"
BI_MAT = (TOKEN, TOKEN.split(":")[1], quote(TOKEN, safe=""), quote(TOKEN.split(":")[1], safe=""), CHAT)
GUI_DUOC = {"ok": True, "result": {"message_id": "m1", "date": 1}}
BOT = {"ok": True, "result": {"id": "1", "account_name": "bot.Thu", "account_type": "BASIC", "can_join_groups": False}}
JPG = cv2.imencode(".jpg", np.zeros((8, 8, 3), np.uint8))[1].tobytes()
PNG = cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes()


def loi(ma, mo_ta="mo ta"):
    return {"ok": False, "error_code": ma, "description": mo_ta}


def tin(chat_id=CHAT, loai="PRIVATE", ten="Nguyễn Văn Thử"):
    return {"ok": True, "result": {"event_name": "message.text.received", "message": {
        "message_id": "m", "date": 1, "from": {"id": "u", "display_name": ten, "is_bot": False},
        "chat": {"id": chat_id, "chat_type": loai}, "text": "xin chào"}}}


class ZaloGia(httpx.MockTransport):
    """May chu Zalo gia. tra: lan luot cac cau tra loi (muc cuoi lap lai): dict, (ma HTTP, dict | chuoi) hoac loi can nem ra."""

    def __init__(self, *tra):
        super().__init__(self._tra_loi)
        self.tra, self.goi = list(tra), []

    def _tra_loi(self, yc: httpx.Request) -> httpx.Response:
        yc.read()
        self.goi.append(yc)
        t = self.tra.pop(0) if len(self.tra) > 1 else self.tra[0]
        if isinstance(t, BaseException):
            raise t
        ma, than = t if isinstance(t, tuple) else (200, t)
        return httpx.Response(ma, text=than) if isinstance(than, str) else httpx.Response(ma, json=than)

    @property
    def ham(self) -> list[str]:
        return [yc.url.path.rsplit("/", 1)[1] for yc in self.goi]


class TestZalo(unittest.TestCase):
    def setUp(self):
        chan = mock.patch.object(httpx.HTTPTransport, "handle_request", side_effect=AssertionError("test goi mang that"))
        chan.start()
        self.addCleanup(chan.stop)
        log = logging.getLogger("httpx")
        self.addCleanup(log.setLevel, log.level)

    def loi_cua(self, *tra, goi=lambda bot: bot.gui_chu(CHAT, "x")) -> ZaloError:
        with self.assertRaises(ZaloError) as c:
            goi(ZaloBot(TOKEN, ZaloGia(*tra)))
        return c.exception

    def assert_khong_lo(self, chu: str):
        for bi_mat in BI_MAT:
            self.assertNotIn(bi_mat, chu)


class GoiZaloTest(TestZalo):
    def test_duong_dan_va_noi_dung_tung_lenh(self):
        z = ZaloGia(BOT, tin(), GUI_DUOC)
        bot = ZaloBot(TOKEN, z)
        self.assertEqual(bot.thong_tin()["account_name"], "bot.Thu")
        self.assertEqual(bot.lay_tin(7), tin()["result"])
        bot.gui_chu(CHAT, "Thiếu mũ")
        self.assertEqual([(yc.method, str(yc.url)) for yc in z.goi],
                         [("POST", f"https://bot-api.zaloplatforms.com/bot{TOKEN}/{h}") for h in ("getMe", "getUpdates", "sendMessage")])
        self.assertEqual(json.loads(z.goi[1].content), {"timeout": "7"})  # tai lieu Zalo: timeout la chuoi
        self.assertGreater(z.goi[1].extensions["timeout"]["read"], 7)     # khong bo cuoc truoc khi Zalo tra loi 408
        self.assertEqual(json.loads(z.goi[2].content), {"chat_id": CHAT, "text": "Thiếu mũ"})

    def test_gui_anh_dang_multipart(self):
        for anh, ten, kieu in ((JPG, "anh.jpg", "image/jpeg"), (PNG, "anh.png", "image/png")):
            with self.subTest(ten):
                z = ZaloGia(GUI_DUOC)
                ZaloBot(TOKEN, z).gui_anh(CHAT, anh, "Chú thích có dấu")
                yc = z.goi[0]
                self.assertEqual((yc.method, str(yc.url)), ("POST", f"https://bot-api.zaloplatforms.com/bot{TOKEN}/sendPhoto"))
                than = message_from_bytes(b"Content-Type: " + yc.headers["content-type"].encode() + b"\r\n\r\n" + yc.content)
                phan = {p.get_param("name", header="content-disposition"): p for p in than.get_payload()}
                self.assertEqual(set(phan), {"chat_id", "caption", "photo"})
                self.assertEqual(phan["chat_id"].get_payload(decode=True).decode(), CHAT)
                self.assertEqual(phan["caption"].get_payload(decode=True).decode(), "Chú thích có dấu")
                self.assertEqual((phan["photo"].get_filename(), phan["photo"].get_content_type()), (ten, kieu))
                self.assertIn(anh, yc.content)

    def test_loi_nao_thu_lai_duoc(self):
        for ma, thu_lai in {400: False, 401: False, 404: False, 410: False, 422: False, 423: False, 424: False, 429: False, 431: False,
                            403: True, 408: True, 503: True, 500: True, 502: True}.items():
            # tai lieu khong noi ma HTTP co bang error_code khong: ca hai kieu deu phai hieu, ke ca khi than khong phai JSON
            for tra in ((200, loi(ma)), (ma, loi(ma)), (200, loi(str(ma))), (ma, "<html>loi</html>")):
                with self.subTest(tra=tra):
                    e = self.loi_cua(tra)
                    self.assertEqual((e.ma, e.thu_lai), (ma, thu_lai))

    def test_loi_mang_va_tra_loi_la_thi_thu_lai_duoc(self):
        for e in (httpx.ConnectError("x"), httpx.ConnectTimeout(""), httpx.ReadTimeout("x"), httpx.RemoteProtocolError("x")):
            with self.subTest(e=type(e).__name__):
                ra = self.loi_cua(e)
                self.assertEqual((ra.ma, ra.thu_lai), (None, True))
                self.assertIn("Không kết nối được tới Zalo", str(ra))
        for tra in ((200, "<html>dang nhap Wi-Fi</html>"), (200, "[]"), {"result": {}}, {"ok": "true"}, (302, "")):
            with self.subTest(tra=tra):
                ra = self.loi_cua(tra)
                self.assertEqual((ra.ma, ra.thu_lai), (None, True))

    def test_gui_xong_thi_khong_bao_loi_du_ket_qua_la(self):
        """ok = true la tin da di: bao loi o day thi se gui lai thanh hai tin."""
        for ket_qua in (None, True, [], {}):
            ZaloBot(TOKEN, ZaloGia({"ok": True, "result": ket_qua})).gui_chu(CHAT, "x")

    def test_lay_tin_408_la_chua_co_tin(self):
        for tra in ((408, loi(408)), (200, loi(408)), (408, ""), {"ok": True, "result": None}, {"ok": True, "result": {}}):
            with self.subTest(tra=tra):
                self.assertIsNone(ZaloBot(TOKEN, ZaloGia(tra)).lay_tin(1))
        self.assertEqual(self.loi_cua(loi(401), goi=lambda b: b.lay_tin(1)).ma, 401)
        self.assertIn("không đúng dạng", str(self.loi_cua({"ok": True, "result": [1]}, goi=lambda b: b.lay_tin(1))))

    def test_anh_loi_thi_gui_lai_dang_chu_dung_mot_lan(self):
        z = ZaloGia(loi(424), GUI_DUOC)
        self.assertFalse(ZaloBot(TOKEN, z).gui(CHAT, "Thiếu mũ", JPG))
        self.assertEqual(z.ham, ["sendPhoto", "sendMessage"])
        self.assertEqual(json.loads(z.goi[1].content), {"chat_id": CHAT, "text": "Thiếu mũ"})
        z = ZaloGia(loi(424), loi(503))
        with self.assertRaises(ZaloError) as c:
            ZaloBot(TOKEN, z).gui(CHAT, "x", JPG)
        self.assertEqual((c.exception.ma, z.ham), (503, ["sendPhoto", "sendMessage"]))
        for ma in (403, 422, 429):  # loi khac thi khong gui chu thay
            z = ZaloGia(loi(ma), GUI_DUOC)
            with self.assertRaises(ZaloError):
                ZaloBot(TOKEN, z).gui(CHAT, "x", JPG)
            self.assertEqual(z.ham, ["sendPhoto"])

    def test_co_anh_hoac_khong_anh(self):
        z = ZaloGia(GUI_DUOC)
        self.assertTrue(ZaloBot(TOKEN, z).gui(CHAT, "x", JPG))
        self.assertFalse(ZaloBot(TOKEN, z).gui(CHAT, "x"))
        self.assertEqual(z.ham, ["sendPhoto", "sendMessage"])

    def test_tep_khong_phai_anh_hoac_qua_lon_thi_khong_gui_tep(self):
        for anh in (b"", b"%PDF-1.7", b"chu", JPG + bytes(ANH_TOI_DA)):
            z = ZaloGia(GUI_DUOC)
            self.assertFalse(ZaloBot(TOKEN, z).gui(CHAT, "x", anh))
            self.assertEqual(z.ham, ["sendMessage"])

    def test_tin_rong_hoac_qua_dai_thi_khong_goi_zalo(self):
        z = ZaloGia(GUI_DUOC)
        bot = ZaloBot(TOKEN, z)
        for chu in ("", "  \n", "a" * (CHU_TOI_DA + 1)):
            for goi in (lambda: bot.gui_chu(CHAT, chu), lambda: bot.gui(CHAT, chu, JPG)):
                with self.assertRaises(ZaloError) as c:
                    goi()
                self.assertFalse(c.exception.thu_lai)
        self.assertEqual(z.goi, [])
        bot.gui_chu(CHAT, "ă" * CHU_TOI_DA)
        self.assertEqual(z.ham, ["sendMessage"])


class KhongLoBiMatTest(TestZalo):
    """Token nam trong duong dan, httpx ghi duong dan ra log o muc INFO."""

    def setUp(self):
        super().setUp()
        goc, ra = logging.getLogger(), io.StringIO()
        ghi = logging.StreamHandler(ra)
        goc.addHandler(ghi)
        self.addCleanup(goc.removeHandler, ghi)
        self.addCleanup(goc.setLevel, goc.level)
        goc.setLevel(logging.DEBUG)
        self.log = ra.getvalue

    def test_doi_chung_httpx_tu_ghi_token_ra_log(self):
        """Khong tat log cua httpx thi token lo that: co cho nay thi test duoi moi co nghia."""
        logging.getLogger("httpx").setLevel(logging.NOTSET)
        with httpx.Client(transport=ZaloGia(GUI_DUOC)) as c:
            c.post(f"https://bot-api.zaloplatforms.com/bot{TOKEN}/getMe")
        self.assertIn(TOKEN, self.log())
        ZaloBot(TOKEN)
        self.assertEqual(logging.getLogger("httpx").level, logging.WARNING)

    def test_log_va_cau_loi_khong_co_token_chat_id(self):
        url = f"https://bot-api.zaloplatforms.com/bot{TOKEN}/sendMessage"
        nhac_lai = " | ".join((url, *BI_MAT))
        for ten, tra in {"gui duoc": GUI_DUOC, "Zalo nhac lai bi mat": (400, loi(400, nhac_lai)), "ma la": loi(499, nhac_lai),
                         "than khong phai JSON": (502, nhac_lai), "loi mang": httpx.ConnectError(nhac_lai),
                         "qua gio": httpx.ReadTimeout(nhac_lai)}.items():
            for goi in (lambda b: b.gui_chu(CHAT, "x"), lambda b: b.gui(CHAT, "x", JPG)):
                with self.subTest(ten):
                    try:
                        goi(ZaloBot(TOKEN, ZaloGia(tra)))
                        self.assertEqual(ten, "gui duoc")
                    except ZaloError as e:
                        logging.getLogger("thu").exception("gui Zalo loi: %s", e)
                        self.assert_khong_lo(f"{e} {e!r} {''.join(traceback.format_exception(e))}")
        self.assertIn("gui Zalo loi", self.log())
        self.assert_khong_lo(self.log())

    def test_token_viet_sai_bi_tu_choi_va_khong_in_ra(self):
        for sai in ("", " ", "<123:abcdef>", "123:abcdef # ghi chu", "123/abcdef", "123:abcdéf", "123:abcdef\n", "123:abcdef?x"):
            with self.subTest(sai), self.assertRaises(ZaloError) as c:
                ZaloBot(sai)
            self.assertEqual((c.exception.ma, c.exception.thu_lai), (401, False))
            self.assertNotIn("abcd", str(c.exception))

    def test_repr_cau_hinh_khong_co_token_chat_id(self):
        cfg = AppConfig(settings={}, database_url="", secret_key="", zalo_bot_token=TOKEN, zalo_chat_id=(CHAT,))
        self.assert_khong_lo(repr(cfg))


class CauHinhZaloTest(unittest.TestCase):
    MAC_DINH = {"bat": False, "so_lan_thu": 5, "cho_anh_giay": 10, "gian_cach_chua_ro_phut": 5, "kem_anh": True, "dia_chi_web": None}

    def doc(self, **zalo) -> dict:
        data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
        data["vi_pham"]["zalo"].update(zalo)
        with tempfile.TemporaryDirectory() as t:
            tep = Path(t) / "settings.yaml"
            tep.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
            return load_settings(tep)["vi_pham"]["zalo"]

    def test_mac_dinh(self):
        self.assertEqual(load_settings()["vi_pham"]["zalo"], self.MAC_DINH)
        self.assertEqual(MAC_DINH_DO_AN["vi_pham"]["zalo"], self.MAC_DINH)
        self.assertNotIn("telegram", load_settings()["vi_pham"])

    def test_gia_tri_dung(self):
        for khoa, cac in {"bat": (True,), "kem_anh": (False,), "so_lan_thu": (1, 20), "cho_anh_giay": (0, 2.5, 120),
                          "gian_cach_chua_ro_phut": (0, 0.5, 1440),
                          "dia_chi_web": (None, "http://192.168.1.10:8000", "https://safegate.example.vn/", "http://may-cong-truong:8000")}.items():
            for v in cac:
                with self.subTest(khoa=khoa, v=v):
                    self.assertEqual(self.doc(**{khoa: v})[khoa], v)

    def test_gia_tri_sai_bi_tu_choi_neu_ro_khoa(self):
        so_sai = (None, True, "5", -1, float("nan"), float("inf"))
        for khoa, cac in {"bat": ("co", 1, None), "kem_anh": ("khong", 0, None), "so_lan_thu": (*so_sai, 0, 2.5, 21),
                          "cho_anh_giay": (*so_sai, 121), "gian_cach_chua_ro_phut": (*so_sai, 1441),
                          "dia_chi_web": ("", "192.168.1.10:8000", "ftp://a", "http://", "http://a b", "http://[::1", "http://a:cong", 8000,
                                          "http://localhost:8000", "http://127.0.0.1:8000", "https://LOCALHOST", "http://0.0.0.0:8000",
                                          "http://[::1]:8000", "http://ten:mat-khau@may:8000", "http://may/?x=1", "http://may/#x")}.items():
            for v in cac:
                with self.subTest(khoa=khoa, v=v), self.assertRaises(ValueError) as c:
                    self.doc(**{khoa: v})
                self.assertIn(f"vi_pham.zalo.{khoa}", str(c.exception))
                self.assertIn("Giá trị hợp lệ", str(c.exception))

    def test_doc_env(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ):
            for ten in ("ZALO_BOT_TOKEN", "ZALO_CHAT_ID"):
                os.environ.pop(ten, None)
            tep = Path(t) / "thu.env"
            for chu, token, chat in (("", None, ()), ("ZALO_BOT_TOKEN=\nZALO_CHAT_ID=\n", None, ()),
                                     (f"ZALO_BOT_TOKEN= {TOKEN} \nZALO_CHAT_ID={CHAT}\n", TOKEN, (CHAT,)),
                                     ("ZALO_CHAT_ID= a1 , b2,,a1, \n", None, ("a1", "b2"))):
                tep.write_text(chu, encoding="utf-8")
                cfg = load_app_config(tep)
                self.assertEqual((cfg.zalo_bot_token, cfg.zalo_chat_id), (token, chat))

    def test_env_mau_de_trong(self):
        dong = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        self.assertEqual([d for d in dong if d.startswith("ZALO_")], ["ZALO_BOT_TOKEN=", "ZALO_CHAT_ID="])


class DongHoGia:
    def __init__(self):
        self.gio = 0.0

    def monotonic(self) -> float:
        return self.gio

    def sleep(self, giay: float) -> None:
        self.gio += giay


class ScriptThuZaloTest(TestZalo):
    def setUp(self):
        super().setUp()
        self.dong_ho = DongHoGia()
        m = mock.patch.object(thu_zalo, "time", self.dong_ho)
        m.start()
        self.addCleanup(m.stop)

    def chay(self, *tham_so, tra=(GUI_DUOC,), token=TOKEN, chat=(CHAT,)):
        z, ra = ZaloGia(*tra), io.StringIO()
        cfg = AppConfig(settings={}, database_url="", secret_key="", zalo_bot_token=token, zalo_chat_id=chat)
        with contextlib.redirect_stdout(ra), contextlib.redirect_stderr(ra):
            ma = thu_zalo.main(list(tham_so), cfg, z)
        chu = ra.getvalue()
        self.assertNotIn(TOKEN, chu)
        self.assertNotIn(TOKEN.split(":")[1], chu)
        if "--lay-chat-id" not in tham_so:
            self.assertNotIn(CHAT, chu)
        return ma, chu, z

    def test_khong_tham_so_in_ten_bot(self):
        ma, chu, z = self.chay(tra=(BOT,), chat=())
        self.assertEqual((ma, z.ham), (0, ["getMe"]))
        self.assertIn("Tên bot: bot.Thu", chu)
        self.assertIn("(can_join_groups): không\n", chu)
        self.assertIn("--lay-chat-id", chu)
        ma, chu, _ = self.chay(tra=({"ok": True, "result": {"account_name": "bot.Thu", "display_name": "Bot SafeGate", "can_join_groups": True}},))
        self.assertIn("Tên bot: Bot SafeGate", chu)
        self.assertIn("(can_join_groups): có\n", chu)
        self.assertIn("1 người nhận", chu)
        self.assertIn("không rõ", self.chay(tra=({"ok": True, "result": None},))[1])

    def test_thieu_env_thi_huong_dan_va_khong_goi_zalo(self):
        for tham_so, token, chat, can_co in (((), None, (), "ZALO_BOT_TOKEN"), (("--lay-chat-id",), None, (), "ZALO_BOT_TOKEN"),
                                             (("--gui",), None, (CHAT,), "ZALO_BOT_TOKEN"), (("--gui",), TOKEN, (), "ZALO_CHAT_ID")):
            with self.subTest(tham_so):
                ma, chu, z = self.chay(*tham_so, token=token, chat=chat)
                self.assertEqual((ma, z.goi), (1, []))
                self.assertIn(f"Chưa có {can_co} trong .env", chu)

    def test_lay_chat_id_cho_den_khi_co_tin(self):
        khong_chat = {"ok": True, "result": {"event_name": "message.unsupported.received", "message": {"message_id": "m"}}}
        ma, chu, z = self.chay("--lay-chat-id", tra=((408, loi(408)), loi(503), {"ok": True, "result": {"event_name": "x"}}, khong_chat,
                                                     tin(loai="GROUP", ten="A\x1b[2J\nB")))
        self.assertEqual((ma, z.ham), (0, ["getUpdates"] * 5))
        self.assertIn(f"Chat id: {CHAT}\nLoại: GROUP (nhóm)\nNgười nhắn: A[2JB\n", chu)
        self.assertIn("Loại: PRIVATE (chat riêng)", self.chay("--lay-chat-id", tra=(tin(),))[1])

    def test_lay_chat_id_het_gio_thi_dung(self):
        ma, chu, z = self.chay("--lay-chat-id", tra=((408, loi(408)),))
        self.assertEqual(ma, 1)
        self.assertIn("Chưa thấy tin nào", chu)
        self.assertGreaterEqual(self.dong_ho.gio, thu_zalo.CHO_TOI_DA_GIAY)
        self.assertLessEqual(len(z.goi), thu_zalo.CHO_TOI_DA_GIAY)  # Zalo tra loi 408 ngay thi van nghi giua hai lan goi

    def test_lay_chat_id_loi_khong_thu_lai_hoac_ctrl_c_thi_dung_ngay(self):
        ma, chu, z = self.chay("--lay-chat-id", tra=(loi(401),))
        self.assertEqual((ma, len(z.goi)), (1, 1))
        self.assertIn("Lỗi: Token của bot sai hoặc đã hết hạn", chu)
        ma, chu, z = self.chay("--lay-chat-id", tra=(KeyboardInterrupt(),))
        self.assertEqual((ma, len(z.goi)), (1, 1))
        self.assertIn("Đã dừng", chu)

    def test_gui_mot_tin_chu_va_mot_anh_tu_ve(self):
        ma, chu, z = self.chay("--gui", chat=(CHAT, "chat-gia-0002"))
        self.assertEqual((ma, z.ham), (0, ["sendMessage", "sendPhoto"] * 2))
        self.assertIn("Người nhận 2/2: đã gửi ảnh", chu)
        self.assertIn("Đã gửi 4 tin", chu)
        self.assertNotIn("chat-gia-0002", chu)
        self.assertIn(b"chat-gia-0002", z.goi[3].content)
        anh = cv2.imdecode(np.frombuffer(thu_zalo.anh_thu(), np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(anh.shape, (720, 1280, 3))
        self.assertGreater(int(anh.max()), 200)  # co chu trang

    def test_gui_bao_ro_nguoi_nao_loi(self):
        ma, chu, z = self.chay("--gui", chat=(CHAT, "chat-gia-0002"), tra=(loi(410), GUI_DUOC, loi(424), GUI_DUOC))
        self.assertEqual((ma, z.ham), (1, ["sendMessage", "sendMessage", "sendPhoto", "sendMessage"]))
        self.assertIn("Người nhận 1/2: Chat id không đúng", chu)
        self.assertIn("Người nhận 2/2: Zalo không nhận ảnh, đã gửi lại dạng chữ", chu)
        self.assertIn("Đã gửi 2 tin", chu)
        self.assertEqual(self.chay("--gui", tra=(GUI_DUOC, loi(424), GUI_DUOC))[0], 1)  # chi anh loi: van la thu khong dat


if __name__ == "__main__":
    unittest.main()
