"""Ho so an toan (DA3, PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 1, 3; DE_TAI_DO_AN.md muc 6.3, 6.9): nha thau, danh muc chung
chi, chung chi, kham suc khoe, hop dong, tep scan.

- Kiem tra du lieu -> HoSoError (API tra 400, cau tieng Viet): ngay het han truoc ngay cap; ngay cap / ngay kham o tuong
  lai; hop dong ket thuc truoc bat dau; hai hop dong chong thoi gian; tep sai loai hoac qua lon; nhom huan luyen ngoai
  1-6 (cong_nhan.py).
- Moi thao tac them, sua, thu hoi ghi 1 dong nhat_ky_he_thong. Kham suc khoe CHI ghi "thêm / sửa bản ghi khám" (khong
  ghi ket luan, ngay kham tiep...): du lieu suc khoe la du lieu nhay cam (Luat 91/2025/QH15).
- Sau moi thay doi chung chi / kham / hop dong cua 1 cong nhan: xoa dem dieu kien vao lam cua nguoi do (dieu_kien.xoa_dem);
  danh muc chung chi doi: xoa dem cua moi nguoi.
- Tep scan (JPG, PNG, PDF; toi da web.max_upload_mb) luu o paths.ho_so/<loai>/<id>_<ngau nhien>.<duoi> (data/ho_so,
  khong dua vao git); chi tra qua API co kiem tra quyen. Nhan dien loai tep bang vai byte dau (khong tin duoi tep).
"""
import os
import re
import uuid
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChungChi, HopDong, KhamSucKhoe, LoaiChungChi, NhaThau, Team, User, Worker
from app.services.dieu_kien import (DU, HIEU_LUC, KHONG_DU, KHONG_XAC_DINH, NHOM_HUAN_LUYEN, THU_HOI, XAC_DINH,
                                    xoa_dem)
from app.services.tai_khoan import ghi_nhat_ky_he_thong, mo_ta_thay_doi

CHINH, PHU = "chinh", "phu"
TEN_LOAI_NHA_THAU = {CHINH: "Nhà thầu chính", PHU: "Nhà thầu phụ"}
TEN_KET_LUAN = {DU: "Đủ sức khoẻ", KHONG_DU: "Không đủ sức khoẻ"}
TEN_LOAI_HOP_DONG = {XAC_DINH: "Xác định thời hạn", KHONG_XAC_DINH: "Không xác định thời hạn"}
TEN_TRANG_THAI_CC = {HIEU_LUC: "Hiệu lực", THU_HOI: "Đã thu hồi"}
LOAI_TEP = {"chung_chi": "chung_chi", "kham_suc_khoe": "suc_khoe", "hop_dong": "hop_dong"}  # bang -> thu muc con
DUOI_TEP = {"jpg": "image/jpeg", "png": "image/png", "pdf": "application/pdf"}
_MST = re.compile(r"\d{10}(-\d{3})?")

# nhat_ky_he_thong.hanh_dong / doi_tuong (ten hien thi: tai_khoan.TEN_HANH_DONG, TEN_DOI_TUONG)
TAO_NHA_THAU, SUA_NHA_THAU = "tao_nha_thau", "sua_nha_thau"
TAO_LOAI_CC, SUA_LOAI_CC = "tao_loai_chung_chi", "sua_loai_chung_chi"
THEM_CC, SUA_CC, THU_HOI_CC = "them_chung_chi", "sua_chung_chi", "thu_hoi_chung_chi"
THEM_KHAM, SUA_KHAM = "them_kham_suc_khoe", "sua_kham_suc_khoe"
THEM_HD, SUA_HD = "them_hop_dong", "sua_hop_dong"
TAI_TEP = "tai_tep_scan"


class HoSoError(ValueError):
    pass


# --- tien ich ---
def _clean(data: dict, fields) -> dict:
    out = {}
    for k in fields:
        if k in data:
            v = data[k]
            out[k] = (v.strip() or None) if isinstance(v, str) else v
    return out


def cong_thang(d: date, so_thang: int) -> date:
    """d + so_thang thang; ngay vuot cuoi thang thi lay ngay cuoi thang (31/01 + 1 thang = 28/02 hoac 29/02)."""
    import calendar
    m = d.month - 1 + so_thang
    nam, thang = d.year + m // 12, m % 12 + 1
    return date(nam, thang, min(d.day, calendar.monthrange(nam, thang)[1]))


def _ngay(d: date | None) -> str:
    return f"{d:%d/%m/%Y}" if d else "(trống)"


def _log(db: Session, user: User | None, hanh_dong: str, doi_tuong: str, obj_id: int | None, cu=None, moi=None):
    ghi_nhat_ky_he_thong(db, user, hanh_dong, doi_tuong, obj_id, cu=cu, moi=moi)


# --- nha thau ---
NHA_THAU_FIELDS = ("ten", "ma_so_thue", "loai", "nguoi_lien_he", "dien_thoai", "ghi_chu", "dang_hoat_dong")
NHAN_NHA_THAU = {"ten": "Tên", "ma_so_thue": "Mã số thuế", "loai": "Loại", "nguoi_lien_he": "Người liên hệ",
                 "dien_thoai": "Điện thoại", "ghi_chu": "Ghi chú", "dang_hoat_dong": "Đang hoạt động"}


def _kiem_tra_nha_thau(values: dict) -> None:
    if "ten" in values and not values["ten"]:
        raise HoSoError("Tên nhà thầu không được để trống")
    if "loai" in values and values["loai"] not in TEN_LOAI_NHA_THAU:
        raise HoSoError("Loại nhà thầu phải là chính hoặc phụ")
    if values.get("ma_so_thue") and not _MST.fullmatch(values["ma_so_thue"]):
        raise HoSoError("Mã số thuế gồm 10 chữ số (chi nhánh: 10 chữ số, gạch ngang, 3 chữ số)")


def _gia_tri_nha_thau(nt: NhaThau) -> dict:
    return {k: getattr(nt, k) for k in NHA_THAU_FIELDS}


def tao_nha_thau(db: Session, data: dict, user: User | None) -> NhaThau:
    values = _clean(data, NHA_THAU_FIELDS)
    values.setdefault("ten", None)
    values["loai"] = values.get("loai") or PHU
    if values.get("dang_hoat_dong") is None:
        values["dang_hoat_dong"] = True
    _kiem_tra_nha_thau(values)
    nt = NhaThau(**values)
    db.add(nt)
    db.flush()
    _log(db, user, TAO_NHA_THAU, "nha_thau", nt.id, moi=f"{nt.ten} ({TEN_LOAI_NHA_THAU[nt.loai]})")
    db.commit()
    return nt


def sua_nha_thau(db: Session, nt: NhaThau, data: dict, user: User | None) -> NhaThau:
    values = _clean(data, NHA_THAU_FIELDS)
    if values.get("dang_hoat_dong", False) is None:
        values.pop("dang_hoat_dong")
    _kiem_tra_nha_thau(values)
    cu = _gia_tri_nha_thau(nt)
    for k, v in values.items():
        setattr(nt, k, v)
    if "ten" in values and values["ten"] != cu["ten"]:  # giu cot chu teams.contractor khop ten nha thau
        for t in db.scalars(select(Team).where(Team.nha_thau_id == nt.id)):
            t.contractor = nt.ten[:100]
    c, m = mo_ta_thay_doi(cu, _gia_tri_nha_thau(nt), NHAN_NHA_THAU)
    if c is not None:
        _log(db, user, SUA_NHA_THAU, "nha_thau", nt.id, cu=c, moi=m)
    db.commit()
    return nt


def gan_nha_thau(db: Session, team: Team, nha_thau_id: int | None) -> None:
    """Gan nha thau cho to (chua commit); dong bo cot chu contractor (giao dien cu /cu/ van doc cot nay)."""
    if nha_thau_id is None:
        team.nha_thau_id, team.contractor = None, None
        return
    nt = db.get(NhaThau, nha_thau_id)
    if nt is None:
        raise HoSoError(f"Không có nhà thầu id={nha_thau_id}")
    team.nha_thau_id, team.contractor = nt.id, nt.ten[:100]


# --- danh muc chung chi ---
LOAI_FIELDS = ("ten", "ten_ngan", "nhom_ap_dung", "thoi_han_thang", "mo_ta", "dang_dung")
NHAN_LOAI = {"ten": "Tên", "ten_ngan": "Tên ngắn", "nhom_ap_dung": "Nhóm áp dụng", "thoi_han_thang": "Thời hạn (tháng)",
             "mo_ta": "Mô tả", "dang_dung": "Đang dùng"}


def _kiem_tra_loai(values: dict) -> None:
    if "ten" in values and not values["ten"]:
        raise HoSoError("Tên loại chứng chỉ không được để trống")
    if "nhom_ap_dung" in values:
        nhom = values["nhom_ap_dung"] or []
        if any(isinstance(n, bool) or not isinstance(n, int) or n not in NHOM_HUAN_LUYEN for n in nhom):
            raise HoSoError("Nhóm áp dụng chỉ gồm các nhóm huấn luyện từ 1 đến 6")
        values["nhom_ap_dung"] = sorted(set(nhom))
    t = values.get("thoi_han_thang")
    if t is not None and not 1 <= int(t) <= 600:
        raise HoSoError("Thời hạn phải từ 1 đến 600 tháng (bỏ trống nếu không hết hạn)")


def _gia_tri_loai(lo: LoaiChungChi) -> dict:
    return {k: getattr(lo, k) for k in LOAI_FIELDS}


def tao_loai(db: Session, data: dict, user: User | None) -> LoaiChungChi:
    values = _clean(data, LOAI_FIELDS)
    values.setdefault("ten", None)
    values["nhom_ap_dung"] = values.get("nhom_ap_dung") or []
    if values.get("dang_dung") is None:
        values["dang_dung"] = True
    _kiem_tra_loai(values)
    lo = LoaiChungChi(**values)
    db.add(lo)
    db.flush()
    _log(db, user, TAO_LOAI_CC, "loai_chung_chi", lo.id,
         moi=f"{lo.ten}; nhóm {lo.nhom_ap_dung or '(không bắt buộc)'}; thời hạn {lo.thoi_han_thang or 'không'} tháng")
    db.commit()
    xoa_dem(db)
    return lo


def sua_loai(db: Session, lo: LoaiChungChi, data: dict, user: User | None) -> LoaiChungChi:
    values = _clean(data, LOAI_FIELDS)
    for k in ("dang_dung", "nhom_ap_dung"):
        if values.get(k, False) is None:
            values.pop(k)
    _kiem_tra_loai(values)
    cu = _gia_tri_loai(lo)
    for k, v in values.items():
        setattr(lo, k, v)
    c, m = mo_ta_thay_doi(cu, _gia_tri_loai(lo), NHAN_LOAI)
    if c is not None:
        _log(db, user, SUA_LOAI_CC, "loai_chung_chi", lo.id, cu=c, moi=m)
    db.commit()
    xoa_dem(db)
    return lo


# --- chung chi ---
CC_FIELDS = ("loai_id", "so_hieu", "noi_cap", "ngay_cap", "ngay_het_han", "ghi_chu")
NHAN_CC = {"loai_id": "Loại", "so_hieu": "Số hiệu", "noi_cap": "Nơi cấp", "ngay_cap": "Ngày cấp",
           "ngay_het_han": "Ngày hết hạn", "ghi_chu": "Ghi chú"}


def _mo_ta_cc(cc: ChungChi) -> str:
    return f"{cc.loai.ten if cc.loai else cc.loai_id}, số {cc.so_hieu or '(trống)'}, cấp {_ngay(cc.ngay_cap)}, " \
           f"hết hạn {_ngay(cc.ngay_het_han)}"


def _kiem_tra_cc(db: Session, values: dict, hom_nay: date) -> LoaiChungChi | None:
    lo = None
    if "loai_id" in values:
        lo = db.get(LoaiChungChi, values["loai_id"]) if values["loai_id"] is not None else None
        if lo is None:
            raise HoSoError(f"Không có loại chứng chỉ id={values['loai_id']}")
    if "ngay_cap" in values:
        if values["ngay_cap"] is None:
            raise HoSoError("Chưa nhập ngày cấp")
        if values["ngay_cap"] > hom_nay:
            raise HoSoError(f"Ngày cấp {_ngay(values['ngay_cap'])} ở tương lai")
    return lo


def _kiem_tra_han(ngay_cap: date, ngay_het_han: date | None) -> None:
    if ngay_het_han is not None and ngay_het_han < ngay_cap:
        raise HoSoError(f"Ngày hết hạn {_ngay(ngay_het_han)} trước ngày cấp {_ngay(ngay_cap)}")


def them_chung_chi(db: Session, worker: Worker, data: dict, user: User | None, hom_nay: date) -> ChungChi:
    """ngay_het_han khong gui (hoac null) -> ngay_cap + loai.thoi_han_thang (loai khong het han: NULL)."""
    values = _clean(data, CC_FIELDS)
    values.setdefault("loai_id", None)
    values.setdefault("ngay_cap", None)
    lo = _kiem_tra_cc(db, values, hom_nay)
    if values.get("ngay_het_han") is None:
        values["ngay_het_han"] = cong_thang(values["ngay_cap"], lo.thoi_han_thang) if lo.thoi_han_thang else None
    _kiem_tra_han(values["ngay_cap"], values["ngay_het_han"])
    cc = ChungChi(worker_id=worker.id, trang_thai=HIEU_LUC, nguoi_tao=user.id if user else None, **values)
    cc.loai = lo
    db.add(cc)
    db.flush()
    _log(db, user, THEM_CC, "chung_chi", cc.id, moi=f"{worker.code}: {_mo_ta_cc(cc)}")
    db.commit()
    xoa_dem(db, worker.id)
    return cc


def sua_chung_chi(db: Session, cc: ChungChi, data: dict, user: User | None, hom_nay: date) -> ChungChi:
    if cc.trang_thai == THU_HOI:
        raise HoSoError("Chứng chỉ đã thu hồi, không sửa được")
    values = _clean(data, CC_FIELDS)
    _kiem_tra_cc(db, values, hom_nay)
    cu = {k: getattr(cc, k) for k in CC_FIELDS}
    _kiem_tra_han(values.get("ngay_cap", cc.ngay_cap), values.get("ngay_het_han", cc.ngay_het_han))
    for k, v in values.items():
        setattr(cc, k, v)
    if "loai_id" in values:
        cc.loai = db.get(LoaiChungChi, values["loai_id"])
    c, m = mo_ta_thay_doi(cu, {k: getattr(cc, k) for k in CC_FIELDS}, NHAN_CC)
    if c is not None:
        _log(db, user, SUA_CC, "chung_chi", cc.id, cu=c, moi=m)
    db.commit()
    xoa_dem(db, cc.worker_id)
    return cc


def thu_hoi_chung_chi(db: Session, cc: ChungChi, ly_do: str | None, user: User | None) -> ChungChi:
    ly_do = (ly_do or "").strip()
    if not ly_do:
        raise HoSoError("Bắt buộc ghi lý do thu hồi")
    if cc.trang_thai == THU_HOI:
        raise HoSoError("Chứng chỉ này đã thu hồi")
    cc.trang_thai = THU_HOI
    cc.ghi_chu = f"{cc.ghi_chu}\nThu hồi: {ly_do}" if cc.ghi_chu else f"Thu hồi: {ly_do}"
    _log(db, user, THU_HOI_CC, "chung_chi", cc.id, cu=_mo_ta_cc(cc), moi=f"Thu hồi: {ly_do}")
    db.commit()
    xoa_dem(db, cc.worker_id)
    return cc


# --- kham suc khoe (du lieu nhay cam) ---
KHAM_FIELDS = ("ngay_kham", "noi_kham", "ket_luan", "ghi_chu", "ngay_kham_tiep")


def han_kham_tiep(worker: Worker, ngay_kham: date) -> date:
    """Luat ATVSLD 2015 Dieu 21: it nhat moi nam 1 lan; workers.kham_6_thang: 6 thang 1 lan."""
    return cong_thang(ngay_kham, 6 if worker.kham_6_thang else 12)


def _kiem_tra_kham(values: dict, hom_nay: date) -> None:
    if "ngay_kham" in values:
        if values["ngay_kham"] is None:
            raise HoSoError("Chưa nhập ngày khám")
        if values["ngay_kham"] > hom_nay:
            raise HoSoError(f"Ngày khám {_ngay(values['ngay_kham'])} ở tương lai")
    if "ket_luan" in values and values["ket_luan"] not in TEN_KET_LUAN:
        raise HoSoError("Kết luận phải là đủ hoặc không đủ sức khoẻ")


def them_kham(db: Session, worker: Worker, data: dict, user: User | None, hom_nay: date) -> KhamSucKhoe:
    """ngay_kham_tiep khong gui -> ngay_kham + 6 thang (kham_6_thang) hoac 12 thang. Nhat ky KHONG ghi ket luan."""
    values = _clean(data, KHAM_FIELDS)
    values.setdefault("ngay_kham", None)
    values.setdefault("ket_luan", None)
    _kiem_tra_kham(values, hom_nay)
    if values.get("ngay_kham_tiep") is None:
        values["ngay_kham_tiep"] = han_kham_tiep(worker, values["ngay_kham"])
    elif values["ngay_kham_tiep"] <= values["ngay_kham"]:
        raise HoSoError("Ngày khám tiếp theo phải sau ngày khám")
    k = KhamSucKhoe(worker_id=worker.id, nguoi_tao=user.id if user else None, **values)
    db.add(k)
    db.flush()
    _log(db, user, THEM_KHAM, "kham_suc_khoe", k.id, moi=f"{worker.code}: đã thêm bản ghi khám sức khoẻ")
    db.commit()
    xoa_dem(db, worker.id)
    return k


def sua_kham(db: Session, k: KhamSucKhoe, data: dict, user: User | None, hom_nay: date) -> KhamSucKhoe:
    """Doi ngay kham ma khong gui ngay kham tiep -> tinh lai ngay kham tiep."""
    values = _clean(data, KHAM_FIELDS)
    _kiem_tra_kham(values, hom_nay)
    worker = db.get(Worker, k.worker_id)
    if "ngay_kham" in values and values.get("ngay_kham_tiep") is None:
        values["ngay_kham_tiep"] = han_kham_tiep(worker, values["ngay_kham"])
    elif values.get("ngay_kham_tiep", False) is None:
        values.pop("ngay_kham_tiep")
    if values.get("ngay_kham_tiep", k.ngay_kham_tiep) <= values.get("ngay_kham", k.ngay_kham):
        raise HoSoError("Ngày khám tiếp theo phải sau ngày khám")
    doi = any(getattr(k, f) != v for f, v in values.items())
    for f, v in values.items():
        setattr(k, f, v)
    if doi:
        _log(db, user, SUA_KHAM, "kham_suc_khoe", k.id, moi=f"{worker.code}: đã sửa bản ghi khám sức khoẻ")
    db.commit()
    xoa_dem(db, k.worker_id)
    return k


# --- hop dong ---
HD_FIELDS = ("so_hop_dong", "loai", "ngay_bat_dau", "ngay_ket_thuc", "ghi_chu")
NHAN_HD = {"so_hop_dong": "Số hợp đồng", "loai": "Loại", "ngay_bat_dau": "Ngày bắt đầu", "ngay_ket_thuc": "Ngày kết thúc",
           "ghi_chu": "Ghi chú"}


def _mo_ta_hd(h) -> str:
    return f"số {h.so_hop_dong or '(trống)'} ({_ngay(h.ngay_bat_dau)} – {_ngay(h.ngay_ket_thuc) if h.ngay_ket_thuc else 'không thời hạn'})"


def _kiem_tra_hd(db: Session, worker_id: int, bat_dau: date | None, ket_thuc: date | None, loai: str | None,
                 bo_qua: int | None = None) -> None:
    if loai not in TEN_LOAI_HOP_DONG:
        raise HoSoError("Loại hợp đồng phải là xác định thời hạn hoặc không xác định thời hạn")
    if bat_dau is None:
        raise HoSoError("Chưa nhập ngày bắt đầu hợp đồng")
    if loai == XAC_DINH and ket_thuc is None:
        raise HoSoError("Hợp đồng xác định thời hạn cần ngày kết thúc")
    if ket_thuc is not None and ket_thuc < bat_dau:
        raise HoSoError(f"Ngày kết thúc hợp đồng {_ngay(ket_thuc)} trước ngày bắt đầu {_ngay(bat_dau)}")
    for o in db.scalars(select(HopDong).where(HopDong.worker_id == worker_id)):
        if o.id == bo_qua:
            continue
        o_het = o.ngay_ket_thuc or date.max
        if bat_dau <= o_het and o.ngay_bat_dau <= (ket_thuc or date.max):
            raise HoSoError(f"Hợp đồng chồng thời gian với hợp đồng {_mo_ta_hd(o)}")


def them_hop_dong(db: Session, worker: Worker, data: dict, user: User | None) -> HopDong:
    values = _clean(data, HD_FIELDS)
    _kiem_tra_hd(db, worker.id, values.get("ngay_bat_dau"), values.get("ngay_ket_thuc"), values.get("loai"))
    h = HopDong(worker_id=worker.id, **values)
    db.add(h)
    db.flush()
    _log(db, user, THEM_HD, "hop_dong", h.id, moi=f"{worker.code}: hợp đồng {_mo_ta_hd(h)}")
    db.commit()
    xoa_dem(db, worker.id)
    return h


def sua_hop_dong(db: Session, h: HopDong, data: dict, user: User | None) -> HopDong:
    values = _clean(data, HD_FIELDS)
    moi = {k: values.get(k, getattr(h, k)) for k in HD_FIELDS}
    _kiem_tra_hd(db, h.worker_id, moi["ngay_bat_dau"], moi["ngay_ket_thuc"], moi["loai"], bo_qua=h.id)
    cu = {k: getattr(h, k) for k in HD_FIELDS}
    for k, v in values.items():
        setattr(h, k, v)
    c, m = mo_ta_thay_doi(cu, {k: getattr(h, k) for k in HD_FIELDS}, NHAN_HD)
    if c is not None:
        _log(db, user, SUA_HD, "hop_dong", h.id, cu=c, moi=m)
    db.commit()
    xoa_dem(db, h.worker_id)
    return h


# --- tep scan ---
def loai_tep(data: bytes) -> str | None:
    """jpg / png / pdf theo vai byte dau; loai khac -> None."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"%PDF-"):
        return "pdf"
    return None


def kiem_tra_tep(data: bytes, ten: str | None, max_mb: float) -> str:
    """Tra ve duoi tep (jpg / png / pdf). Sai loai, rong, qua lon -> HoSoError."""
    if not data:
        raise HoSoError("Tệp rỗng")
    if len(data) > max_mb * 1024 * 1024:
        raise HoSoError(f"Tệp lớn hơn {max_mb:g} MB")
    duoi = loai_tep(data)
    ten_duoi = Path(ten or "").suffix.lower().lstrip(".")
    if duoi is None or (ten_duoi and {"jpeg": "jpg"}.get(ten_duoi, ten_duoi) != duoi):
        raise HoSoError("Chỉ nhận tệp JPG, PNG hoặc PDF")
    return duoi


def duong_dan_tep(goc: Path, rel: str) -> Path:
    """Duong dan tuyet doi cua tep scan; chan duong dan ra ngoai thu muc ho so."""
    goc = Path(goc).resolve()
    path = (goc / rel).resolve()
    if goc not in path.parents:
        raise HoSoError("Đường dẫn tệp không hợp lệ")
    return path


def luu_tep(db: Session, obj, goc: Path, data: bytes, ten: str | None, max_mb: float, user: User | None,
            mo_ta: str) -> str:
    """Ghi tep scan cho 1 dong chung_chi / kham_suc_khoe / hop_dong (ghi tep tam roi doi ten), cap nhat tep_scan,
    commit, roi xoa tep cu (neu co). Nhat ky chi ghi "tai tep scan" (khong ten tep goc)."""
    duoi = kiem_tra_tep(data, ten, max_mb)
    bang = obj.__tablename__
    rel = f"{LOAI_TEP[bang]}/{obj.id}_{uuid.uuid4().hex[:10]}.{duoi}"
    path = duong_dan_tep(goc, rel)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    cu = obj.tep_scan
    obj.tep_scan = rel
    try:
        _log(db, user, TAI_TEP, bang, obj.id, moi=mo_ta)
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    if cu:
        try:
            duong_dan_tep(goc, cu).unlink(missing_ok=True)
        except (HoSoError, OSError):
            pass
    return rel


# --- danh muc ban dau (scripts/khoi_tao_danh_muc.py) ---
CAN_CU = "Theo quy định hiện hành, cần đối chiếu văn bản gốc."
DANH_MUC_BAN_DAU = [
    {"ten": "Huấn luyện an toàn, vệ sinh lao động nhóm 3 (thẻ an toàn)", "ten_ngan": "Thẻ an toàn nhóm 3",
     "nhom_ap_dung": [3], "thoi_han_thang": 24,
     "mo_ta": "NĐ 44/2016/NĐ-CP (sửa bởi NĐ 140/2018/NĐ-CP): người làm công việc có yêu cầu nghiêm ngặt về an toàn, vệ "
              f"sinh lao động được cấp thẻ an toàn; giấy chứng nhận và thẻ an toàn có hạn 2 năm. {CAN_CU}"},
    {"ten": "Huấn luyện an toàn, vệ sinh lao động nhóm 4", "ten_ngan": "Huấn luyện an toàn nhóm 4",
     "nhom_ap_dung": [4], "thoi_han_thang": 12,
     "mo_ta": f"NĐ 44/2016/NĐ-CP: người lao động nhóm 4 huấn luyện định kỳ hằng năm. {CAN_CU}"},
]


def khoi_tao_danh_muc(db: Session, user: User | None = None) -> tuple[int, int]:
    """Them cac loai trong DANH_MUC_BAN_DAU chua co (so theo ten). Chay lai khong nhan doi. Tra ve (them, da co)."""
    da_co = set(db.scalars(select(LoaiChungChi.ten)))
    them = 0
    for muc in DANH_MUC_BAN_DAU:
        if muc["ten"] not in da_co:
            tao_loai(db, dict(muc), user)
            them += 1
    return them, len(DANH_MUC_BAN_DAU) - them
