"""Bien ban nhac nho (DA6 buoc 3; DE_TAI_DO_AN.md muc 6.8, 13). Mot bien ban gom cac vi pham Đúng cua MOT nguoi.

  nhap    sua duoc, moi nguoi toi da mot ban. PDF ve luc xem, co chu BẢN NHÁP
  cho_ky  da chot: cap so, luu PDF, chup thong_tin (ten, to, nha thau, cac vi pham...) roi khong doi nua
  da_ky   da tai ban ky len; khong huy duoc
  huy     tu nhap hoac cho_ky, bat buoc ly do. So da cap khong dung lai; cac vi pham duoc tra ra de lap bien ban khac

Lan thu = 1 + so bien ban da chot (cho_ky, da_ky) cua nguoi do co vi_pham_luc trong cua_so_ngay ngay truoc vi_pham_luc cua bien ban nay, tinh ca
hai dau. vi_pham_luc = luc bat dau cua vi pham moi nhat trong bien ban. Ban nhap tinh lai moi lan xem, luc chot thi giu co dinh.

Chot lan 2 tro di thi bao to truong, ban chi huy (thong_bao.bao_bien_ban), trong cung giao dich.

Khoa dong theo thu tu bien ban, vi pham (theo id), cong nhan. xac_minh va luong ghi cua giam sat cung khoa vi pham truoc, cong nhan sau.
Lenh dau tien cua giao dich luon la lenh khoa (xem xu_ly_vi_pham.xac_minh). Tep ghi truoc roi moi commit, moi tep mot ten moi: ghi PDF loi thi
ban nhap con nguyen va chua mat so nao.
"""
import hashlib
import json
import logging
import os
import uuid
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from functools import wraps
from pathlib import Path

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import BienBan, SuKienViPham, User, Worker
from app.quyen import VI_PHAM_XAC_MINH, co_quyen, ten_vai_tro
from app.services.bien_ban_pdf import ve
from app.services.cham_cong import khoang_ngay
from app.services.ho_so import kiem_tra_tep
from app.services.tai_khoan import ghi_nhat_ky_he_thong
from app.services.thong_bao import bao_bien_ban
from app.services.vi_pham import tep_trong
from app.services.xu_ly_vi_pham import (DUNG, GHI_TAY, TOI_DA_MOT_LAN, VuaDoiError, XuLyViPhamError, ai_nhan_ra, da_sua_nguoi, ten_nguoi_dung,
                                        trong_bien_ban)
from src.giam_sat.su_kien import CHUA_CHAM_CONG

log = logging.getLogger("uvicorn.error")
NHAP, CHO_KY, DA_KY, HUY = "nhap", "cho_ky", "da_ky", "huy"
TEN_TRANG_THAI = {NHAP: "Bản nháp", CHO_KY: "Chờ ký", DA_KY: "Đã ký", HUY: "Đã huỷ"}
DA_CHOT = (CHO_KY, DA_KY)
MUC_XU_LY = {  # theo lan thu 1, 2, tu 3 tro di; giao dien: frontend/src/lib/labels.js, test so hai noi
    "nhac_nho": "Nhắc nhở",
    "bao_to_truong": "Nhắc nhở và báo tổ trưởng",
    "de_xuat_xu_ly": "Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động",
}
SUA, CHOT, TAI_BAN_KY = "sua", "chot", "tai_ban_ky"
HANH_DONG = {NHAP: [SUA, CHOT, HUY], CHO_KY: [TAI_BAN_KY, HUY], DA_KY: [], HUY: []}
KHONG_CON_ANH, KHONG_CO_ANH = "Không còn ảnh", "Không có ảnh"  # da xoa vi qua han luu / chua bao gio co
THU_TOI_DA = 8
E = SuKienViPham


@dataclass(frozen=True)
class CaiDat:
    """app/main.py dat mot lan luc khoi dong."""
    don_vi: str
    dia_diem: str
    cua_so_ngay: int
    luu_anh_ngay: int
    thu_muc: Path       # paths.bien_ban
    thu_muc_anh: Path   # paths.giam_sat
    tz: tzinfo
    zalo: bool = False  # Zalo dang bat: chot thi tao ca tin Zalo


# ---------- lan thu ----------
def cac_luc_da_chot(db: Session, cong_nhan: set[int | None]) -> dict[int | None, list[datetime]]:
    """{cong nhan: vi_pham_luc cua cac bien ban da chot}"""
    ra = defaultdict(list)
    for w, luc in db.execute(select(BienBan.worker_id, BienBan.vi_pham_luc).where(BienBan.worker_id.in_(cong_nhan), BienBan.trang_thai.in_(DA_CHOT))):
        ra[w].append(luc)
    return ra


def dem_lan(da_chot: list[datetime], luc: datetime, cua_so_ngay: int) -> int:
    return 1 + sum(luc - timedelta(days=cua_so_ngay) <= x <= luc for x in da_chot)


def muc_xu_ly(lan: int) -> str:
    return list(MUC_XU_LY)[min(lan, len(MUC_XU_LY)) - 1]


# ---------- vi pham cua bien ban ----------
def con_lap_duoc(worker_id: int):
    """Vi pham Đúng cua nguoi nay chua nam trong bien ban nao (bien ban da huy thi khong tinh)."""
    return select(E).where(E.worker_id == worker_id, E.trang_thai == DUNG, E.loai != CHUA_CHAM_CONG,
                           or_(E.bien_ban_id.is_(None), E.bien_ban_id.in_(select(BienBan.id).where(BienBan.trang_thai == HUY))))


def cac_vi_pham(db: Session, b: BienBan) -> list[SuKienViPham]:
    return list(db.scalars(select(E).where(E.bien_ban_id == b.id).order_by(E.bat_dau_luc, E.id)))


def ban_nhap_cua(db: Session, worker_id: int) -> BienBan | None:
    return db.scalar(select(BienBan).where(BienBan.worker_id == worker_id, BienBan.trang_thai == NHAP))


def _khoa_vi_pham(db: Session, dieu_kien) -> list[SuKienViPham]:
    return list(db.scalars(select(E).where(dieu_kien, E.loai != CHUA_CHAM_CONG).order_by(E.id).with_for_update()
                           .execution_options(populate_existing=True)))


def _so(ds) -> str:
    return "số " + ", ".join(map(str, sorted(e if isinstance(e, int) else e.id for e in ds)))


def _mot_nguoi(ds: list[SuKienViPham], ids: set[int], worker_id: int | None = None) -> int:
    """Kiem tra chi can cac dong da khoa, khong doc them. Tra ve cong nhan cua ca nhom."""
    if not ids:
        raise XuLyViPhamError("Chọn ít nhất một vi phạm")
    if len(ids) > TOI_DA_MOT_LAN:
        raise XuLyViPhamError(f"Một biên bản có tối đa {TOI_DA_MOT_LAN} vi phạm")
    if thieu := ids - {e.id for e in ds}:
        raise VuaDoiError(f"Không còn vi phạm {_so(thieu)}. Hãy xem lại danh sách.")
    if chua := [e for e in ds if e.trang_thai != DUNG]:
        raise VuaDoiError(f"Vi phạm {_so(chua)} chưa được xác nhận là đúng nên không đưa vào biên bản được.")
    if khong_ten := [e for e in ds if e.worker_id is None]:
        raise XuLyViPhamError(f"Vi phạm {_so(khong_ten)} chưa rõ là ai nên không lập biên bản được.")
    nguoi = {e.worker_id for e in ds}
    if len(nguoi) > 1 or worker_id not in (None, *nguoi):
        raise XuLyViPhamError("Một biên bản chỉ gồm vi phạm của cùng một người.")
    return nguoi.pop()


def _chua_o_bien_ban_khac(ds: list[SuKienViPham], b: BienBan | None = None) -> None:
    if trong := [e for e in ds if trong_bien_ban(e) and e.bien_ban is not b]:
        raise VuaDoiError(f"Vi phạm {_so(trong)} đã nằm trong {' và '.join(sorted({ten_goi(e.bien_ban) for e in trong}))}.")


def chua_chot_duoc(ds: list[SuKienViPham]) -> str | None:
    """Ly do chua chot duoc, None = chot duoc."""
    mo = [e for e in ds if e.ket_thuc_luc is None]
    return None if not mo else (f"Vi phạm {_so(mo)} còn đang diễn ra nên chưa chốt được. Chờ camera ghi nhận xong, hoặc bỏ vi phạm đó ra khỏi "
                                "biên bản.")


# ---------- noi dung ----------
def ten_goi(b: BienBan) -> str:
    return f"biên bản {b.so}" if b.so else "một bản nháp"


def _chup_vi_pham(e: SuKienViPham, co_anh: bool, cd: CaiDat, iso, now: datetime) -> dict:
    ghi = e.loai == GHI_TAY
    # ghi bang tay la dung ngay: chi ke nguoi xac minh khi co nguoi xu ly lai sau do
    xac_minh = None if e.nguoi_xac_minh_user is None or ghi and e.xac_minh_luc == e.tao_luc else {
        "ten": ten_nguoi_dung(e.nguoi_xac_minh_user), "luc": iso(e.xac_minh_luc)}
    chua_co = ghi and not (e.chi_tiet or {}).get("co_anh") or e.anh is None and e.bat_dau_luc >= now - timedelta(days=cd.luu_anh_ngay)
    return {"id": e.id, "loai": e.loai, "loai_ghi_tay": e.loai_ghi_tay, "mo_ta": e.mo_ta, "mon_thieu": list(e.mon_thieu),
            "bat_dau_luc": iso(e.bat_dau_luc), "ket_thuc_luc": iso(e.ket_thuc_luc), "camera": e.camera.ten if e.camera else None,
            "ghi": {"ten": ten_nguoi_dung(e.nguoi_ghi_user), "luc": iso(e.tao_luc)} if ghi else None, "xac_minh": xac_minh,
            "sua_nguoi": {"ma_cu": None if ai_nhan_ra(e) is None else e.ai_doan.code} if da_sua_nguoi(e) and xac_minh else None,
            "khong_anh": None if co_anh else KHONG_CO_ANH if chua_co else KHONG_CON_ANH}


def _chup(b: BienBan, ds: list[SuKienViPham], cd: CaiDat, now: datetime) -> dict:
    """Moi thu can de in, lay tu du lieu hien tai. Ban nhap: chup lai moi lan xem. Luc chot: luu vao bien_ban.thong_tin."""
    def iso(t):
        return None if t is None else t.astimezone(cd.tz).isoformat(timespec="seconds")
    w, lap, co_anh = b.worker, b.nguoi_lap_user, {a["vi_pham"] for a in b.anh}
    to = w.team if w else None
    return {"don_vi": cd.don_vi, "dia_diem": cd.dia_diem, "cua_so_ngay": cd.cua_so_ngay,
            "cong_nhan": {"ma": w.code if w else "", "ten": w.full_name if w else "(không còn trong danh sách)", "to": to and to.name,
                          "nha_thau": to and (to.nha_thau.ten if to.nha_thau else to.contractor)},
            "nguoi_lap": {"ten": ten_nguoi_dung(lap) or "", "vai_tro": ten_vai_tro(lap.role) if lap else ""},
            "vi_pham": [_chup_vi_pham(e, e.id in co_anh, cd, iso, now) for e in sorted(ds, key=lambda e: (e.bat_dau_luc, e.id))]}


def xem(db: Session, b: BienBan, cd: CaiDat, now: datetime | None = None) -> tuple[dict, int | None]:
    """(thong tin, lan thu): cua ban nhap thi tinh tu du lieu hien tai, da chot hoac da huy thi la ban da luu."""
    if b.trang_thai != NHAP:
        return b.thong_tin, b.lan_thu
    return _chup(b, cac_vi_pham(db, b), cd, now or utcnow()), _lan_thu(db, b, cd)


def _lan_thu(db: Session, b: BienBan, cd: CaiDat) -> int:
    return dem_lan(cac_luc_da_chot(db, {b.worker_id})[b.worker_id], b.vi_pham_luc, cd.cua_so_ngay)


def tom_tat(db: Session, cac_ban: list[BienBan], cd: CaiDat) -> list[tuple[BienBan, dict, int | None, int]]:
    """Cho trang danh sach, khong doc tung vi pham: (bien ban, thong tin, lan thu, so vi pham)."""
    nhap, now = [b for b in cac_ban if b.trang_thai == NHAP], utcnow()
    dem = dict(db.execute(select(E.bien_ban_id, func.count()).where(E.bien_ban_id.in_([b.id for b in nhap])).group_by(E.bien_ban_id)).all())
    luc = cac_luc_da_chot(db, {b.worker_id for b in nhap})
    return [(b, b.thong_tin, b.lan_thu, len(b.thong_tin["vi_pham"])) if b.trang_thai != NHAP else
            (b, _chup(b, [], cd, now), dem_lan(luc[b.worker_id], b.vi_pham_luc, cd.cua_so_ngay), dem.get(b.id, 0)) for b in cac_ban]


def phien_ban(b: BienBan, tt: dict, lan: int | None) -> str:
    """Dau cua ban dang hien tren man hinh. Gui kem khi sua, chot, tai ban ky, huy: nguoi khac vua doi thi bao loi, khong lam tren ban chua xem."""
    return _bam([b.trang_thai, [v["id"] for v in tt["vi_pham"]], b.noi_dung, b.y_kien_nguoi_lao_dong, b.nguoi_chung_kien, lan])


def dau_ban_in(b: BienBan, tt: dict, lan: int | None) -> str:
    """Doi moi khi noi dung in doi (ca gio ket thuc vi pham, ten nguoi): dat vao duong dan PDF de trinh duyet tai lai dung luc."""
    return _bam([phien_ban(b, tt, lan), tt, b.anh])


def _bam(nd) -> str:
    return hashlib.sha1(json.dumps(nd).encode()).hexdigest()[:16]


def noi_dung_in(b: BienBan, tt: dict, lan: int, cd: CaiDat) -> dict:
    anh = {a["vi_pham"]: cd.thu_muc / a["tep"] for a in b.anh}
    return {**tt, "so": b.so, "luc": b.chot_luc and b.chot_luc.astimezone(cd.tz).isoformat(), "lan_thu": lan,
            "muc_xu_ly": MUC_XU_LY[muc_xu_ly(lan)] + ".", "noi_dung": b.noi_dung, "y_kien": b.y_kien_nguoi_lao_dong,
            "nguoi_chung_kien": b.nguoi_chung_kien, "vi_pham": [{**v, "anh": anh.get(v["id"])} for v in tt["vi_pham"]]}


def hanh_dong_duoc(b: BienBan, user: User) -> list[str]:
    return HANH_DONG[b.trang_thai] if co_quyen(user, VI_PHAM_XAC_MINH) else []


# ---------- tep ----------
def _tep_cua(b: BienBan | None) -> set[str]:
    return set() if b is None else {x for x in (b.pdf, b.ban_ky, *(a["tep"] for a in b.anh)) if x}


def _xoa(cd: CaiDat, cac_tep: set[str]) -> None:
    for rel in cac_tep:
        try:
            (cd.thu_muc / rel).unlink(missing_ok=True)
        except OSError:  # vd dang co nguoi xem
            log.warning("Bien ban: chua xoa duoc tep khong dung nua %s", rel)


@contextmanager
def _ghi_tep(db: Session, cd: CaiDat, b: BienBan):
    """Cho danh sach de ghi ten cac tep moi. Khong luu duoc bien ban thi xoa chung; luu xong thi xoa cac tep bien ban khong dung nua."""
    bien_ban_id, cu, moi = b.id, _tep_cua(b), []
    try:
        yield moi
    except Exception:
        try:
            db.rollback()
            # commit xong roi moi mat ket noi: CSDL da tro toi tep moi
            dang_dung = _tep_cua(db.get(BienBan, bien_ban_id, populate_existing=True))
        except SQLAlchemyError:  # thua tep con hon bien ban thieu PDF
            log.warning("Bien ban %d: mat ket noi CSDL, giu lai cac tep vua ghi", bien_ban_id)
        else:
            _xoa(cd, set(moi) - dang_dung)
        raise
    _xoa(cd, cu - _tep_cua(b))


def _luu(cd: CaiDat, b: BienBan, ten: str, duoi: str, du_lieu: bytes, moi: list[str]) -> str:
    rel = f"{b.id}/{ten}_{uuid.uuid4().hex[:12]}.{duoi}"
    tep = cd.thu_muc / rel
    moi.append(rel)
    try:
        tep.parent.mkdir(parents=True, exist_ok=True)
        with open(tep, "xb") as f:
            f.write(du_lieu)
            f.flush()
            os.fsync(f.fileno())  # mat dien ngay sau khi commit thi tep van con
    except OSError as e:
        log.exception("Bien ban: khong ghi duoc tep %s", rel)
        raise XuLyViPhamError("Chưa lưu được tệp vào ổ đĩa nên chưa thay đổi gì. Hãy thử lại.") from e
    return rel


def _chep_anh(ds: list[SuKienViPham], cd: CaiDat, b: BienBan, moi: list[str]) -> list[dict]:
    """Chep anh vi pham sang thu muc bien ban, vi anh goc bi don khi het han luu. Lan nao cung chep lai: giam sat co the vua viet lai anh. Anh goc
    khong con thi giu ban da chep."""
    cu, ra = {a["vi_pham"]: a["tep"] for a in b.anh}, []
    for e in ds:
        goc = tep_trong(cd.thu_muc_anh, e.anh) if e.anh else None
        try:
            du_lieu = goc.read_bytes() if goc else None
        except FileNotFoundError:
            du_lieu = None
        rel = _luu(cd, b, f"anh_{e.id}", "jpg", du_lieu, moi) if du_lieu else cu.get(e.id)
        if rel:
            ra.append({"vi_pham": e.id, "tep": rel})
    return ra


# ---------- thao tac ----------
def _lam_lai(ham):
    """Trung so voi nguoi chot cung luc (uq_bien_ban_so), hoac MariaDB bao khoa cheo (1213), dong vua doi (1020): lam lai tu dau, lan sau thay
    du lieu moi nen lay so ke tiep."""
    @wraps(ham)
    def f(db: Session, *a, **kw):
        for lan in range(1, THU_TOI_DA + 1):
            try:
                return ham(db, *a, **kw)
            except (IntegrityError, OperationalError) as e:
                db.rollback()
                if lan == THU_TOI_DA or isinstance(e, OperationalError) and e.orig.args[0] not in (1020, 1213):
                    raise
    return f


def _khoa(db: Session, bien_ban_id: int) -> BienBan:
    db.commit()  # giao dich moi, lenh dau tien la lenh khoa
    b = db.scalar(select(BienBan).where(BienBan.id == bien_ban_id).with_for_update().execution_options(populate_existing=True))
    if b is None:
        raise XuLyViPhamError("Không có biên bản này")
    return b


def _con_dung_ban(b: BienBan, tt: dict, lan: int | None, dang_thay: str) -> None:
    if dang_thay != phien_ban(b, tt, lan):
        raise VuaDoiError("Biên bản vừa thay đổi so với bản bạn đang xem. Hãy xem lại rồi làm lại.")


def _nhat_ky(db: Session, user: User, hanh_dong: str, b: BienBan, now: datetime, moi: str, cu: str | None = None) -> None:
    ghi_nhat_ky_he_thong(db, user, f"bien_ban_{hanh_dong}", "bien_ban", b.id, cu=cu, moi=moi, now=now)


def _nguoi(tt: dict) -> str:
    return f"{tt['cong_nhan']['ma']} {tt['cong_nhan']['ten']}"


@_lam_lai
def tao(db: Session, user: User, ids: list[int], cd: CaiDat, now: datetime | None = None) -> BienBan:
    now, ids = now or utcnow(), set(ids)
    db.commit()
    ds = _khoa_vi_pham(db, E.id.in_(ids))
    w = db.scalar(select(Worker).where(Worker.id == _mot_nguoi(ds, ids)).with_for_update())  # khoa cong nhan: mot nguoi khong thanh hai ban nhap
    _chua_o_bien_ban_khac(ds)
    if ban_nhap_cua(db, w.id):
        raise VuaDoiError(f"{w.code} {w.full_name} đang có một bản nháp chưa chốt. Mở bản nháp đó để thêm vi phạm, hoặc huỷ nó trước.")
    b = BienBan(worker=w, vi_pham_luc=max(e.bat_dau_luc for e in ds), nguoi_lap_user=user, trang_thai=NHAP, tao_luc=now, anh=[])
    db.add(b)
    db.flush()
    with _ghi_tep(db, cd, b) as moi:
        b.anh = _chep_anh(ds, cd, b, moi)
        for e in ds:
            e.bien_ban = b
        _nhat_ky(db, user, "lap", b, now, f"Bản nháp cho {w.code} {w.full_name}, vi phạm {_so(ds)}")
        db.commit()
    return b


@_lam_lai
def sua(db: Session, user: User, bien_ban_id: int, thay_doi: dict, dang_thay: str, cd: CaiDat, now: datetime | None = None) -> BienBan:
    """thay_doi: vi_pham_ids (ca danh sach moi), noi_dung, y_kien_nguoi_lao_dong, nguoi_chung_kien; khong gui thi giu nguyen."""
    b = _khoa(db, bien_ban_id)
    if b.trang_thai != NHAP:
        raise VuaDoiError("Biên bản này đã huỷ nên không sửa được nữa." if b.trang_thai == HUY else f"Biên bản {b.so} đã chốt nên không sửa được nữa.")
    ids = thay_doi.get("vi_pham_ids")
    ds = _khoa_vi_pham(db, E.bien_ban_id == b.id if ids is None else or_(E.bien_ban_id == b.id, E.id.in_(ids)))
    _con_dung_ban(b, *xem(db, b, cd, now), dang_thay)
    for truong in ("noi_dung", "y_kien_nguoi_lao_dong", "nguoi_chung_kien"):
        if truong in thay_doi:
            setattr(b, truong, (thay_doi[truong] or "").strip() or None)
    if ids is None:
        db.commit()
        return b
    giu = [e for e in ds if e.id in set(ids)]
    _mot_nguoi(giu, set(ids), b.worker_id)
    _chua_o_bien_ban_khac(giu, b)
    with _ghi_tep(db, cd, b) as moi:
        b.anh = _chep_anh(giu, cd, b, moi)
        for e in ds:
            e.bien_ban = b if e in giu else None
        b.vi_pham_luc = max(e.bat_dau_luc for e in giu)
        db.commit()
    return b


def so_moi(db: Session, nam: int) -> str:
    """So lon nhat cua nam, ke ca ban da huy, cong 1."""
    dau = f"BB-{nam}-"
    cu = db.scalar(select(BienBan.so).where(BienBan.so.like(f"{dau}%")).order_by(func.length(BienBan.so).desc(), BienBan.so.desc()).limit(1))
    return f"{dau}{int(cu.removeprefix(dau)) + 1 if cu else 1:04d}"


@_lam_lai
def chot(db: Session, user: User, bien_ban_id: int, dang_thay: str, cd: CaiDat, now: datetime | None = None) -> BienBan:
    """Cap so, luu PDF, khoa noi dung: duoc ca ba hoac khong lam gi."""
    now, b = now or utcnow(), _khoa(db, bien_ban_id)
    if b.trang_thai != NHAP:
        raise VuaDoiError("Bản nháp này đã bị huỷ." if b.trang_thai == HUY else f"Bản nháp này đã được chốt thành biên bản {b.so}.")
    ds = _khoa_vi_pham(db, E.bien_ban_id == b.id)
    _mot_nguoi(ds, {e.id for e in ds}, b.worker_id)
    if ly_do := chua_chot_duoc(ds):
        raise XuLyViPhamError(ly_do)
    _con_dung_ban(b, *xem(db, b, cd, now), dang_thay)
    with _ghi_tep(db, cd, b) as moi:
        b.vi_pham_luc = max(e.bat_dau_luc for e in ds)
        b.anh = _chep_anh(ds, cd, b, moi)
        b.lan_thu = _lan_thu(db, b, cd)
        b.muc_xu_ly = muc_xu_ly(b.lan_thu)
        b.so, b.trang_thai, b.chot_luc = so_moi(db, now.astimezone(cd.tz).year), CHO_KY, now
        tt = _chup(b, ds, cd, now)
        b.thong_tin = {**tt, "nguoi_chot": ten_nguoi_dung(user)}
        db.flush()  # trung so thi bao ngay o day, chua ton cong ve PDF
        try:
            b.pdf = _luu(cd, b, "bien_ban", "pdf", ve(noi_dung_in(b, tt, b.lan_thu, cd)), moi)
        except Exception as e:
            log.exception("Bien ban %d: khong tao duoc PDF", b.id)
            raise XuLyViPhamError("Chưa tạo được tệp PDF nên chưa chốt, chưa cấp số. Bản nháp vẫn còn nguyên, hãy thử lại.") from e
        _nhat_ky(db, user, "chot", b, now, f"{b.so}: {_nguoi(tt)}, vi phạm {_so(ds)}, lần thứ {b.lan_thu}, {MUC_XU_LY[b.muc_xu_ly]}", "Bản nháp")
        bao_bien_ban(db, b, tt, MUC_XU_LY[b.muc_xu_ly], cd.zalo, now)
        db.commit()
    return b


@_lam_lai
def nhan_ban_ky(db: Session, user: User, bien_ban_id: int, du_lieu: bytes, ten_tep: str, max_mb: float, dang_thay: str, cd: CaiDat,
                now: datetime | None = None) -> BienBan:
    duoi = kiem_tra_tep(du_lieu, ten_tep, max_mb)
    now, b = now or utcnow(), _khoa(db, bien_ban_id)
    if b.trang_thai != CHO_KY:
        raise VuaDoiError({NHAP: "Chốt biên bản rồi mới tải bản đã ký lên.", DA_KY: f"Biên bản {b.so} đã có bản ký.",
                           HUY: "Biên bản này đã huỷ."}[b.trang_thai])
    _con_dung_ban(b, b.thong_tin, b.lan_thu, dang_thay)
    with _ghi_tep(db, cd, b) as moi:
        b.ban_ky = _luu(cd, b, "ban_ky", duoi, du_lieu, moi)
        b.trang_thai, b.ky_luc, b.thong_tin = DA_KY, now, {**b.thong_tin, "nguoi_nhan_ban_ky": ten_nguoi_dung(user)}
        _nhat_ky(db, user, "ky", b, now, f"{b.so}: {TEN_TRANG_THAI[DA_KY]}, tệp {duoi.upper()}", f"{b.so}: {TEN_TRANG_THAI[CHO_KY]}")
        db.commit()
    return b


@_lam_lai
def huy(db: Session, user: User, bien_ban_id: int, ly_do: str, dang_thay: str, cd: CaiDat, now: datetime | None = None) -> BienBan:
    """Ban nhap bi huy thi bo ca anh da chep; ban da chot thi giu PDF va anh cung so cua no."""
    now, ly_do = now or utcnow(), (ly_do or "").strip()
    if not ly_do:
        raise XuLyViPhamError("Nhập lý do huỷ")
    b = _khoa(db, bien_ban_id)
    if b.trang_thai in (DA_KY, HUY):
        raise VuaDoiError("Biên bản này đã được huỷ trước đó." if b.trang_thai == HUY else f"Biên bản {b.so} đã ký nên không huỷ được.")
    ds = _khoa_vi_pham(db, E.bien_ban_id == b.id)
    tt, lan = xem(db, b, cd, now)
    _con_dung_ban(b, tt, lan, dang_thay)
    with _ghi_tep(db, cd, b):
        _nhat_ky(db, user, "huy", b, now, f"{TEN_TRANG_THAI[HUY]}, lý do: {ly_do}", f"{b.so or 'Bản nháp'}: {_nguoi(tt)}, vi phạm {_so(ds)}")
        if b.trang_thai == NHAP:
            b.anh = []
        b.trang_thai, b.ly_do_huy = HUY, ly_do
        b.thong_tin = {**tt, "huy": {"ten": ten_nguoi_dung(user), "luc": now.astimezone(cd.tz).isoformat(timespec="seconds")}}
        for e in ds:
            e.bien_ban = None
        db.commit()
    return b


def pdf_ve_lai(db: Session, b: BienBan, cd: CaiDat) -> bytes:
    """Ban nhap, hoac ban da huy sau khi chot (them chu ĐÃ HUỶ; tep PDF luc chot van giu). Dong phien CSDL truoc khi ve."""
    nd = noi_dung_in(b, *xem(db, b, cd), cd)
    db.close()
    return ve(nd, {NHAP: "BẢN NHÁP", HUY: "ĐÃ HUỶ"}[b.trang_thai])


def co_the_them(db: Session, b: BienBan) -> list[SuKienViPham]:
    """Cac vi pham Đúng khac cua nguoi trong ban nhap ma chua nam trong bien ban nao, moi nhat truoc."""
    return list(db.scalars(con_lap_duoc(b.worker_id).order_by(E.bat_dau_luc.desc(), E.id.desc()).limit(TOI_DA_MOT_LAN)))


def goi_y(db: Session, e: SuKienViPham, cd: CaiDat) -> tuple[list[SuKienViPham], BienBan | None]:
    """Bam Lap bien ban tu vi pham e: cac vi pham con lap duoc cua nguoi do trong cung ngay (ca e), ban nhap nguoi do dang co."""
    _mot_nguoi([e], {e.id})
    _chua_o_bien_ban_khac([e])
    dau, cuoi = khoang_ngay(e.bat_dau_luc.astimezone(cd.tz).date(), cd.tz)
    ds = db.scalars(con_lap_duoc(e.worker_id).where(E.bat_dau_luc >= dau, E.bat_dau_luc < cuoi).order_by(E.bat_dau_luc, E.id))
    return list(ds), ban_nhap_cua(db, e.worker_id)
