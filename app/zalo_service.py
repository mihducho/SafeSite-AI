"""Gui tin Zalo tu hang cho trong CSDL (DA6 buoc 4; bang thong_bao, app/services/thong_bao.py). Mot luong rieng nen web, cong, giam sat khong phai
cho mang.

Bat khi ZALO_ENABLED=1 trong .env, khong co bien nay thi theo vi_pham.zalo.bat. Bat ma thieu token, token sai dang: web van chay, khong tao tin
Zalo nao, log noi ro vi sao.

Moi tin: lay noi dung theo CSDL luc nay, tinh mot lan thu, dong phien CSDL; goi Zalo; mo phien moi ghi ket qua. Mat mang, may chu Zalo loi: thu lai
sau CHO_LAI_PHUT, toi da so_lan_thu lan. Sai token, sai chat id, het han muc: khong thu lai. Cho qua HAN_GIO gio thi bo. Mat mang dung luc cho Zalo
tra loi, hoac tat may giua chung, thi co the thanh hai tin.
"""
import logging
import threading
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.config import AppConfig
from app.db import Database, utcnow
from app.models import ThongBao
from app.services.cham_cong import mui_gio
from app.services.thong_bao import BO, CHO_GUI, DA_GUI, LOI, ZALO, so_tai_khoan_zalo, tin_zalo
from app.services.vi_pham import tep_trong
from app.services.zalo import ZaloBot, ZaloError
from src.config import DIA_CHI_WEB

log = logging.getLogger("uvicorn.error")
NHIP_GIAY = 3.0                  # bao lau xem hang cho mot lan
CHO_CSDL_GIAY = 15.0             # CSDL loi: bay nhieu giay sau xem lai
CHO_LAI_PHUT = (1, 5, 30, 120)   # sau lan thu 1, 2, 3, tu 4 tro di
HAN_GIO = 24
CHO_TAT_GIAY = 3.0               # tat web: cho tin dang gui toi da bay nhieu giay
T = ThongBao


class ZaloService:
    def __init__(self, cfg: AppConfig, db: Database, thu_muc_anh: str | Path, transport=None):
        """thu_muc_anh: noi giam sat luu anh. transport: chi de test (httpx.MockTransport)."""
        st = cfg.settings["vi_pham"]["zalo"]
        self.db, self.thu_muc_anh, self.tz = db, Path(thu_muc_anh), mui_gio(cfg.settings["attendance"])
        self.so_lan_thu, self.kem_anh = st["so_lan_thu"], st["kem_anh"]
        web = cfg.zalo_dia_chi_web or st["dia_chi_web"]
        self._web_sai = web is not None and not DIA_CHI_WEB.fullmatch(web)
        self.dia_chi_web = None if web is None or self._web_sai else web.rstrip("/")
        self._bot: ZaloBot | None = None
        self._vi_sao: str | None = None          # muon bat ma khong gui duoc
        if st["bat"] if cfg.zalo_enabled is None else cfg.zalo_enabled:
            try:
                if not cfg.zalo_bot_token:
                    raise ZaloError("Chưa có ZALO_BOT_TOKEN trong .env")
                self._bot = ZaloBot(cfg.zalo_bot_token, transport)
            except ZaloError as e:
                self._vi_sao = str(e)
        self.chat_id_vi_pham = cfg.zalo_chat_id if self.bat else ()
        self._ket_qua: tuple[int, str | None, bool] | None = None   # (id, loi, thu lai duoc) cua tin vua goi Zalo ma chua ghi vao CSDL
        self._loi_truoc: str | None = None
        self._csdl_loi = False
        self._dung = threading.Event()
        self._luong: threading.Thread | None = None

    @property
    def bat(self) -> bool:
        return self._bot is not None

    # --- bat / tat ---
    def start(self) -> None:
        log.log(*self._cau_khoi_dong())
        if self.bat:
            self._dung.clear()
            self._luong = threading.Thread(target=self._chay, name="zalo", daemon=True)
            self._luong.start()

    def stop(self, cho: float = CHO_TAT_GIAY) -> None:
        self._dung.set()
        if self._luong is not None:
            self._luong.join(cho)

    def _cau_khoi_dong(self) -> tuple[int, str]:
        if self._vi_sao:
            return logging.WARNING, f"SafeGate: Zalo duoc bat nhung KHONG gui duoc tin nao: {self._vi_sao}"
        if not self.bat:
            return logging.INFO, "SafeGate: Zalo dang tat, chi thong bao tren web"
        with self.db.session() as s:
            tai_khoan = so_tai_khoan_zalo(s)
        vi_pham = len(self.chat_id_vi_pham)
        if not vi_pham and not tai_khoan:
            return logging.WARNING, ("SafeGate: Zalo dang bat nhung chua co chat id nao de gui. Tin vi pham: dat ZALO_CHAT_ID trong .env. Tin bien "
                                     "ban: dien Zalo chat id cho tai khoan to truong, ban chi huy")
        cau = (f"SafeGate: Zalo dang bat. Tin vi pham gui toi {vi_pham} chat id" if vi_pham else
               "SafeGate: Zalo dang bat. Tin vi pham: chua co ZALO_CHAT_ID trong .env nen khong gui") + f". Tin bien ban: {tai_khoan} tai khoan co Zalo chat id"
        if self._web_sai:
            cau += ". ZALO_DIA_CHI_WEB khong dung dang (can http://dia-chi:cong ma dien thoai mo duoc, khong dung localhost) nen tin khong co duong dan"
        return logging.INFO if vi_pham and not self._web_sai else logging.WARNING, cau

    # --- luong gui ---
    def _chay(self) -> None:
        cho = 0.0
        while not self._dung.wait(cho):
            cho = NHIP_GIAY
            try:
                while self.gui_mot_tin():
                    pass
                self._csdl_loi = False
            except Exception as e:  # cau loi goc co the chua dia chi, tai khoan CSDL
                if not self._csdl_loi:
                    log.warning("SafeGate: luong gui Zalo chua doc, ghi duoc CSDL (%s), se thu lai", type(e).__name__)
                self._csdl_loi, cho = True, CHO_CSDL_GIAY

    def gui_mot_tin(self) -> bool:
        """Gui mot tin da toi luc gui; False = khong con tin nao, hoac dang dung."""
        if self._ket_qua is not None:  # lan truoc goi Zalo xong thi mat CSDL: ghi not, khong gui lai
            self._ghi_ket_qua()
        tin = self._lay_tin()
        if tin is None:
            return False
        tb_id, chat_id, chu, rel = tin
        loi, thu_lai, anh = None, False, self._doc_anh(rel)
        try:
            if not self._bot.gui(chat_id, chu, anh) and anh is not None:
                log.warning("SafeGate: Zalo khong nhan anh cua mot tin, da gui lai dang chu")
        except ZaloError as e:
            loi, thu_lai = str(e), e.thu_lai
        except Exception as e:  # loi la: thu lai nhu loi mang
            loi, thu_lai = type(e).__name__, True
        if loi is not None and loi != self._loi_truoc:
            log.warning("SafeGate: chua gui duoc tin Zalo, %s: %s", "se thu lai" if thu_lai else "khong thu lai tin nay", loi)
        self._loi_truoc = loi
        self._ket_qua = tb_id, loi, thu_lai
        self._ghi_ket_qua()
        return True

    def _lay_tin(self) -> tuple[int, str, str, str | None] | None:
        """(id, chat id, chu, duong dan anh) cua tin toi luc gui, da tinh mot lan thu. Tin khong can gui nua, qua han: dong lai roi xet tin sau."""
        while not self._dung.is_set():
            with self.db.session() as s:
                now = utcnow()
                toi_luc = T.kenh == ZALO, T.trang_thai == CHO_GUI, T.thu_lai_luc <= now
                tb_id = s.scalar(select(T.id).where(*toi_luc).order_by(T.thu_lai_luc, T.id).limit(1))
                if tb_id is None:
                    return None
                s.commit()  # nhu xu_ly_vi_pham.xac_minh: lenh dau tien cua giao dich la lenh khoa
                tb = s.scalar(select(T).where(T.id == tb_id, *toi_luc).with_for_update())
                if tb is None:  # vua duoc xu ly o noi khac
                    continue
                try:
                    chu = tin_zalo(tb, self.tz, self.dia_chi_web)
                except SQLAlchemyError:
                    raise
                except Exception as e:  # mot tin hong khong duoc chan cac tin sau
                    log.exception("SafeGate: khong soan duoc tin Zalo cua thong bao %d", tb_id)
                    tb.trang_thai, tb.xong_luc, tb.loi_cuoi = LOI, now, f"Không soạn được tin ({type(e).__name__})"
                else:
                    if chu is None:
                        tb.trang_thai, tb.xong_luc = BO, now
                    elif now - tb.tao_luc > timedelta(hours=HAN_GIO):
                        cu = f" Lỗi lần cuối: {tb.loi_cuoi}" if tb.loi_cuoi else ""
                        tb.trang_thai, tb.xong_luc, tb.loi_cuoi = LOI, now, f"Chờ quá {HAN_GIO} giờ nên không gửi nữa.{cu}"
                    else:
                        tb.so_lan_thu += 1
                        tb.thu_lai_luc = now + timedelta(minutes=CHO_LAI_PHUT[min(tb.so_lan_thu, len(CHO_LAI_PHUT)) - 1])
                        ra = tb_id, tb.chat_id, chu, tb.su_kien.anh if tb.su_kien is not None and self.kem_anh else None
                        s.commit()
                        return ra
                s.commit()
        return None

    def _doc_anh(self, rel: str | None) -> bytes | None:
        """None = khong co anh, hoac tep khong con: gui tin chu."""
        tep = tep_trong(self.thu_muc_anh, rel) if rel else None
        try:
            return tep.read_bytes() if tep else None
        except OSError:
            return None

    def _ghi_ket_qua(self) -> None:
        tb_id, loi, thu_lai = self._ket_qua
        with self.db.session() as s:
            tb = s.scalar(select(T).where(T.id == tb_id).with_for_update())
            if tb is not None and (loi is None or tb.trang_thai == CHO_GUI):
                tb.loi_cuoi = loi
                if loi is None or not thu_lai or tb.so_lan_thu >= self.so_lan_thu:
                    tb.trang_thai, tb.xong_luc = DA_GUI if loi is None else LOI, utcnow()
            s.commit()
        self._ket_qua = None
