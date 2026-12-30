"""Goi Zalo Bot API: kenh phu bao vi pham, web van la kenh chinh (DE_TAI_DO_AN.md muc 4, 6.9, 13).

Tai lieu https://bot.zaloplatforms.com/docs/ (doc ngay 31/12/2026): POST https://bot-api.zaloplatforms.com/bot<TOKEN>/<ham>, tra ve JSON
{ok, result, description, error_code}. Tai lieu khong noi ma HTTP co luon bang error_code hay khong, nen doc ca hai.

Duong dan co token. httpx ghi duong dan ra log o muc INFO nen ZaloBot tat log do; moi cau loi deu qua _che(). Khong dung
raise_for_status() vi cau loi cua no co ca duong dan.
"""
import logging
import re
from urllib.parse import quote

import httpx

from app.services.ho_so import loai_tep

URL_GOC = "https://bot-api.zaloplatforms.com"
HAN_GIAY = 20.0            # cho ket noi, gui, nhan tra loi
CHU_TOI_DA = 2000          # ky tu, ca tin chu lan chu thich anh
ANH_TOI_DA = 10_000_000    # byte
KIEU_ANH = {"jpg": "image/jpeg", "png": "image/png"}   # Zalo nhan ca WebP nhung he thong chi tao JPG, PNG
CHUA_CO_TIN = 408
ANH_LOI = 424
THU_LAI_DUOC = {403, 408, 503}   # 403: tai lieu Zalo ghi la loi he thong, khong phai thieu quyen
CAU_LOI = {
    400: "Zalo không nhận vì nội dung gửi chưa đúng",
    401: "Token của bot sai hoặc đã hết hạn. Kiểm tra ZALO_BOT_TOKEN trong .env",
    403: "Máy chủ Zalo đang lỗi",
    404: "Zalo không tìm thấy bot hoặc lệnh này. Kiểm tra ZALO_BOT_TOKEN trong .env",
    408: "Zalo chờ quá lâu",
    410: "Chat id không đúng. Kiểm tra ZALO_CHAT_ID trong .env",
    422: "Bot không được gửi tin cho chat id này. Thử nhắn cho bot một tin trước",
    423: "Zalo từ chối vì tin có từ bị cấm",
    424: "Zalo không đọc được ảnh",
    429: "Bot đã hết hạn mức tin của tháng",
    503: "Zalo đang bảo trì",
}


class ZaloError(Exception):
    """Goi Zalo khong duoc. Cau loi tieng Viet, khong bao gio co token hay chat id.

    ma: error_code cua Zalo, None = loi mang hoac Zalo tra loi khong dung dang.
    thu_lai: gui lai sau co the duoc. Loi mang luc cho tra loi thi tin co the da toi noi, gui lai co the thanh hai tin."""

    def __init__(self, cau: str, ma: int | None = None, thu_lai: bool = False):
        super().__init__(cau)
        self.ma, self.thu_lai = ma, thu_lai


def _ma_loi(than: dict, http: int) -> int | None:
    ma = str(than.get("error_code"))
    return int(ma) if ma.isdecimal() else http if http >= 400 else None


class ZaloBot:
    """transport: chi de test (httpx.MockTransport)."""

    def __init__(self, token: str, transport: httpx.BaseTransport | None = None):
        if not re.fullmatch(r"[\w.~:+=-]+", token, re.ASCII):  # ky tu khac lam hong duong dan
            raise ZaloError("ZALO_BOT_TOKEN trong .env có dấu cách hoặc ký tự lạ. Chép lại đúng token Zalo đã gửi, "
                            "không thêm dấu < >, không ghi chú thích cùng dòng", 401)
        logging.getLogger("httpx").setLevel(logging.WARNING)
        self._token, self._transport = token, transport

    def _che(self, chu, chat_id: str = "") -> str:
        s = str(chu)
        for bi_mat in filter(None, (self._token, self._token.partition(":")[2], chat_id)):
            s = s.replace(bi_mat, "****").replace(quote(bi_mat, safe=""), "****")
        return s

    def _goi(self, ham: str, chat_id: str = "", cho_giay: float = HAN_GIAY, **than):
        """Tra ve `result`; khong duoc -> ZaloError."""
        try:
            with httpx.Client(transport=self._transport, timeout=httpx.Timeout(HAN_GIAY, read=cho_giay)) as c:
                r = c.post(f"{URL_GOC}/bot{self._token}/{ham}", **than)
        except httpx.HTTPError as e:
            ly_do = ": ".join(x for x in (type(e).__name__, self._che(e, chat_id)) if x)
            raise ZaloError(f"Không kết nối được tới Zalo, kiểm tra mạng Internet ({ly_do})", None, True) from None
        try:
            kq = r.json()
        except ValueError:
            kq = None
        kq = kq if isinstance(kq, dict) else {}
        if kq.get("ok") is True:
            return kq.get("result")
        ma = _ma_loi(kq, r.status_code)
        cau = CAU_LOI.get(ma, "Zalo từ chối yêu cầu") if ma else "Zalo trả lời không đúng dạng"
        mo_ta = self._che(kq.get("description") or "", chat_id)[:200]
        goc = ": ".join(x for x in (f"lỗi {ma}" if ma else f"HTTP {r.status_code}", mo_ta) if x)
        raise ZaloError(f"{cau} ({goc})", ma, ma is None or ma in THU_LAI_DUOC or ma >= 500)

    def _doc(self, ham: str, **kw) -> dict:
        kq = self._goi(ham, **kw)
        if kq is not None and not isinstance(kq, dict):
            raise ZaloError(f"Zalo trả lời không đúng dạng ({ham})")
        return kq or {}

    def thong_tin(self) -> dict:
        """getMe: account_name, can_join_groups..."""
        return self._doc("getMe")

    def lay_tin(self, cho_giay: int = 30) -> dict | None:
        """getUpdates: cho toi da cho_giay, tra ve MOT su kien; None = chua co tin moi. Khong chay duoc khi bot da dat webhook."""
        try:
            return self._doc("getUpdates", cho_giay=cho_giay + HAN_GIAY, json={"timeout": str(cho_giay)}) or None
        except ZaloError as e:
            if e.ma != CHUA_CO_TIN:
                raise
        return None

    def gui_chu(self, chat_id: str, chu: str) -> None:
        self._kiem_tra_chu(chu)
        self._goi("sendMessage", chat_id, json={"chat_id": chat_id, "text": chu})

    def gui_anh(self, chat_id: str, anh: bytes, chu: str) -> None:
        self._kiem_tra_chu(chu)
        duoi = loai_tep(anh)
        if duoi not in KIEU_ANH or len(anh) > ANH_TOI_DA:
            raise ZaloError("Ảnh gửi Zalo phải là JPG hoặc PNG, không quá 10 MB", ANH_LOI)
        self._goi("sendPhoto", chat_id, data={"chat_id": chat_id, "caption": chu},
                  files={"photo": (f"anh.{duoi}", anh, KIEU_ANH[duoi])})

    def gui(self, chat_id: str, chu: str, anh: bytes | None = None) -> bool:
        """Gui anh kem chu; Zalo khong nhan anh (424) thi gui lai dang chu dung mot lan. Tra ve True = anh da duoc gui."""
        if anh is not None:
            try:
                self.gui_anh(chat_id, anh, chu)
                return True
            except ZaloError as e:
                if e.ma != ANH_LOI:
                    raise
        self.gui_chu(chat_id, chu)
        return False

    @staticmethod
    def _kiem_tra_chu(chu: str) -> None:
        if not chu.strip() or len(chu) > CHU_TOI_DA:
            raise ZaloError(f"Tin Zalo phải có từ 1 đến {CHU_TOI_DA} ký tự", 400)
