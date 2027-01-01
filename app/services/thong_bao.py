"""Thong bao vi pham va bien ban (DA6 buoc 4; DE_TAI_DO_AN.md muc 6.8, 6.9). Bang thong_bao, moi dong MOT nguoi nhan:

  kenh web    user_id; chua_doc -> da_doc. Chuong tren thanh tren (app/routers/thong_bao.py)
  kenh zalo   chat_id; cho_gui -> da_gui hoac loi. app/zalo_service.py gui; Zalo tat thi khong tao dong nao
  ca hai      bo: khong hien, khong gui nua (vi pham da gop vao vi pham khac hoac Báo nhầm, bien ban da huy)

Vi pham: bao nguoi co quyen xac minh va cac chat id trong .env. Chi thieu_bao_ho, nguoi_la do camera thay, moi vi pham mot lan. Luong ghi cua
giam sat goi BaoViPham trong cung giao dich voi su kien. Nguoi chua ro ten va nguoi la: moi camera toi da mot thong bao trong gian_cach_phut
phut, tinh tu chinh bang nay nen khoi dong lai van dung. Vi pham chua duoc bao vi vay, sau do co ten thi bao luc co ten.
Bien ban: lan 2 bao to truong cua nguoi do, tu lan 3 bao them ban chi huy; tao trong giao dich chot.

Chu cua vi pham lay tu su kien luc doc, luc gui nen theo ten hien tai. Chu cua bien ban ghi luc chot, nhu chinh bien ban.
"""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.db import Database, utcnow
from app.models import BienBan, SuKienViPham, ThongBao, User, Worker
from app.quyen import BAN_CHI_HUY, TO_TRUONG, VI_PHAM_XAC_MINH, co_quyen, pham_vi_to, vai_tro
from app.services.bien_ban_pdf import mo_ta_vi_pham
from app.services.vi_pham import CHO_XAC_MINH, DA_GOP
from app.services.xu_ly_vi_pham import BAO_NHAM
from src.giam_sat.su_kien import NGUOI_LA, THIEU_BAO_HO

WEB, ZALO = "web", "zalo"
CHUA_DOC, DA_DOC = "chua_doc", "da_doc"
CHO_GUI, DA_GUI, LOI = "cho_gui", "da_gui", "loi"
BO = "bo"
VI_PHAM, CHUA_RO, BIEN_BAN = "vi_pham", "chua_ro", "bien_ban"  # thong_bao.loai; chua_ro: luc bao chua ro ten, hoac nguoi la
BIEN_BAN_HUY = "huy"  # bien_ban.HUY; bien_ban.py import tep nay
CHUA_RO_DANH_TINH = "Chưa rõ danh tính"
T, E = ThongBao, SuKienViPham


def _dang_hoat_dong(s: Session) -> list[User]:
    return list(s.scalars(select(User).where(User.is_active.is_(True)).order_by(User.id)))


def _tao(s: Session, nguoi: list[User], chat_id: Iterable[str], gui_luc: datetime, **chung) -> None:
    """Hai nguoi chung mot chat id thi chi mot tin Zalo."""
    s.add_all([T(kenh=WEB, user_id=u.id, trang_thai=CHUA_DOC, **chung) for u in nguoi]
              + [T(kenh=ZALO, chat_id=c, trang_thai=CHO_GUI, thu_lai_luc=gui_luc, **chung) for c in dict.fromkeys(chat_id)])


# ---------- vi pham do camera thay ----------
def _noi(e: SuKienViPham) -> dict:
    return {"su_kien_id": e.id, "tieu_de": f"Vi phạm số {e.id}", "duong_dan": f"/vi-pham/{e.id}"}


def _da_bao(s: Session, e: SuKienViPham) -> bool:
    return s.scalar(select(T.id).where(T.su_kien_id == e.id).limit(1)) is not None


@dataclass(frozen=True)
class BaoViPham:
    """Dung trong luong ghi cua giam sat (vi_pham.HangChoGhi), trong giao dich dang luu su kien."""
    gian_cach_phut: float             # vi_pham.zalo.gian_cach_chua_ro_phut
    chat_id: tuple[str, ...] = ()     # rong: khong gui Zalo
    cho_anh_giay: float = 0           # vi_pham.zalo.cho_anh_giay

    def bao(self, s: Session, e: SuKienViPham) -> None:
        """Su kien vua duoc luu lan dau, hoac vua co ten."""
        if e.loai not in (THIEU_BAO_HO, NGUOI_LA) or e.trang_thai != CHO_XAC_MINH or _da_bao(s, e):
            return
        now, chua_ro = utcnow(), e.worker_id is None
        if chua_ro and self._vua_bao_chua_ro(s, e.camera_id, now):
            return
        _tao(s, [u for u in _dang_hoat_dong(s) if co_quyen(u, VI_PHAM_XAC_MINH)], self.chat_id, now + timedelta(seconds=self.cho_anh_giay),
             loai=CHUA_RO if chua_ro else VI_PHAM, tao_luc=now, **_noi(e))

    def _vua_bao_chua_ro(self, s: Session, camera_id: int | None, now: datetime) -> bool:
        luc = s.scalar(select(T.tao_luc).join(E, T.su_kien_id == E.id).where(T.loai == CHUA_RO, T.trang_thai != BO, E.camera_id == camera_id)
                       .order_by(T.id.desc()).limit(1))
        return luc is not None and now - luc < timedelta(minutes=self.gian_cach_phut)

    @staticmethod
    def gop(s: Session, e: SuKienViPham, giu: SuKienViPham) -> None:
        """`e` sap bi xoa vi cung nguoi voi vi pham `giu`: chuyen thong bao cua no sang `giu` chu khong de mat theo. `giu` da duoc bao thi bo cac
        thong bao nay. Tin Zalo da gui van giu nguyen, de con biet camera nay vua bao luc nao."""
        da_bao, now = _da_bao(s, giu), utcnow()
        for tb in s.scalars(select(T).where(T.su_kien_id == e.id).with_for_update()):
            for cot, x in _noi(giu).items():
                setattr(tb, cot, x)
            if da_bao and tb.trang_thai in (CHUA_DOC, DA_DOC, CHO_GUI):
                tb.trang_thai, tb.xong_luc = BO, now


# ---------- bien ban ----------
def bao_bien_ban(s: Session, b: BienBan, tt: dict, muc_xu_ly: str, zalo: bool, now: datetime) -> None:
    """Goi trong giao dich chot. tt: thong tin vua chup de in. Khong co tai khoan nao de bao thi thoi."""
    if b.lan_thu < 2:
        return
    to, cn = b.worker.team_id, tt["cong_nhan"]
    nguoi = [u for u in _dang_hoat_dong(s) if vai_tro(u) == TO_TRUONG and to is not None and u.team_id == to
             or vai_tro(u) == BAN_CHI_HUY and b.lan_thu >= 3]
    ten_to = f", {cn['to']}" if cn["to"] else ""
    _tao(s, nguoi, [u.zalo_chat_id for u in nguoi if u.zalo_chat_id] if zalo else [], now, loai=BIEN_BAN, tao_luc=now, bien_ban_id=b.id,
         duong_dan=f"/vi-pham/bien-ban/{b.id}", tieu_de=f"Biên bản {b.so}",
         noi_dung=f"{cn['ma']} {cn['ten']}{ten_to}\nLần thứ {b.lan_thu} trong {tt['cua_so_ngay']} ngày. {muc_xu_ly}.")


# ---------- chu hien cho nguoi doc ----------
def _mo_ta(e: SuKienViPham) -> str:
    return "Người lạ" if e.loai == NGUOI_LA else mo_ta_vi_pham({"loai": e.loai, "mon_thieu": e.mon_thieu})


def chu_web(tb: ThongBao) -> tuple[str, str]:
    """(dong dau, cac dong duoi) trong danh sach cua chuong."""
    e = tb.su_kien
    if e is None:
        return tb.tieu_de, tb.noi_dung
    return _mo_ta(e), f"{f'{e.worker.code} {e.worker.full_name}' if e.worker else CHUA_RO_DANH_TINH}, {e.camera.ten}"


def da_huy(tb: ThongBao) -> bool:
    return tb.bien_ban is not None and tb.bien_ban.trang_thai == BIEN_BAN_HUY


def tin_zalo(tb: ThongBao, tz, dia_chi_web: str | None) -> str | None:
    """Chu cua tin Zalo theo CSDL luc nay; None = khong can gui nua. Chi gom cac muc cho phep o DE_TAI_DO_AN.md muc 6.9."""
    e = tb.su_kien
    if da_huy(tb) or e is not None and (e.trang_thai == BAO_NHAM or (e.chi_tiet or {}).get("ly_do_dong") == DA_GOP):
        return None
    if e is None:
        dong = [tb.tieu_de, tb.noi_dung]
    else:
        loi = _mo_ta(e)
        dong = [f"{tb.tieu_de}: {loi[0].lower()}{loi[1:]}", e.worker.full_name if e.worker else CHUA_RO_DANH_TINH,
                f"{e.camera.ten}, {e.bat_dau_luc.astimezone(tz):%H:%M ngày %d/%m/%Y}"]
    return "\n".join(dong + ([f"{dia_chi_web}{tb.duong_dan}"] if dia_chi_web else []))


# ---------- cua tung nguoi ----------
def _cua(user: User) -> Select:
    """Thong bao web cua nguoi nay. To truong: chi cua cong nhan dang o to minh, nhu trang Vi pham."""
    q, to = select(T).where(T.kenh == WEB, T.user_id == user.id, T.trang_thai != BO), pham_vi_to(user)
    if to is None:
        return q
    trong_to = select(Worker.id).where(Worker.team_id == to)
    return q.where(or_(T.su_kien_id.in_(select(E.id).where(E.worker_id.in_(trong_to))),
                       T.bien_ban_id.in_(select(BienBan.id).where(BienBan.worker_id.in_(trong_to)))))


def danh_sach(db: Session, user: User, so_dong: int) -> tuple[int, int, list[ThongBao]]:
    """(so chua doc, tong so, cac thong bao moi nhat)"""
    q = _cua(user)
    chua_doc, tong = (db.scalar(select(func.count()).select_from(x.subquery())) for x in (q.where(T.trang_thai == CHUA_DOC), q))
    ds = db.scalars(q.options(selectinload(T.su_kien).selectinload(E.worker), selectinload(T.su_kien).selectinload(E.camera), selectinload(T.bien_ban))
                    .order_by(T.id.desc()).limit(so_dong))
    return chua_doc, tong, list(ds)


def danh_dau_da_doc(db: Session, user: User, thong_bao_id: int) -> bool:
    """False = khong co thong bao nay, hoac cua nguoi khac."""
    co = db.scalar(_cua(user).where(T.id == thong_bao_id)) is not None
    if co:
        _danh_dau(db, user, T.id == thong_bao_id)
    return co


def danh_dau_het(db: Session, user: User, den_id: int) -> None:
    """Chi toi thong bao moi nhat nguoi dung dang thay (den_id): cai den sau do van la chua doc."""
    _danh_dau(db, user, T.id <= den_id)


def _danh_dau(db: Session, user: User, nhung_cai) -> None:
    db.commit()  # nhu xu_ly_vi_pham.xac_minh: luong ghi co the vua them, vua doi thong bao sau khi yeu cau nay bat dau doc
    db.execute(update(T).where(T.kenh == WEB, T.user_id == user.id, T.trang_thai == CHUA_DOC, nhung_cai)
               .values(trang_thai=DA_DOC, xong_luc=utcnow()))
    db.commit()


# ---------- luc khoi dong va hang ngay ----------
def so_tai_khoan_zalo(s: Session) -> int:
    """So tai khoan nhan duoc tin bien ban qua Zalo."""
    return sum(1 for u in _dang_hoat_dong(s) if u.zalo_chat_id and vai_tro(u) in (TO_TRUONG, BAN_CHI_HUY))


def don_thong_bao(db: Database, luu_ngay: int) -> int:
    """Xoa thong bao cu hon luu_ngay ngay (giam_sat.luu_anh_ngay), ca hai kenh."""
    if luu_ngay < 1:
        raise ValueError(f"giam_sat.luu_anh_ngay = {luu_ngay}: cần từ 1 ngày trở lên")
    with db.session() as s:
        n = s.execute(delete(T).where(T.tao_luc < utcnow() - timedelta(days=luu_ngay))).rowcount
        s.commit()
        return n
