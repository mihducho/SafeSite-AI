"""Cap phat do bao ho ca nhan (DA3 muc 5, PROMPT_DA3_HO_SO_DIEU_KIEN.md; bang cap_phat_bao_ho, migration 0004b).

Quy tac:
- Moi lan cap 1 dong: mon, co, so luong, ngay cap (khong o tuong lai), han thay (NULL = khong theo doi; co thi phai sau
  ngay cap), da ky nhan, ghi chu. Them, sua ghi 1 dong nhat_ky_he_thong.
- Lan cap MOI NHAT cua cung 1 mon (ngay_cap lon nhat, cung ngay thi id lon nhat) thay cho cac lan truoc: cac lan cu
  coi nhu "da thay". Mon "khac" cung tinh chung mot nhom.
- Viec can xu ly bao_ho_den_han_thay: lan moi nhat cua tung mon co han_thay trong bao_truoc_ngay ngay toi (vang) hoac
  da qua (do). Chi cong nhan dang lam; 1 truy van cho moi nguoi (khong tang theo so nguoi).
- Co cau hinh cap_phat_bao_ho.bat (configs/settings.yaml): false -> API 404, khong co muc Viec can xu ly, giao dien an
  tab. Nguong "sap den han" dung chung dieu_kien.bao_truoc_ngay.
- Quyen (quyet dinh DA3, chua co dong rieng o DE_TAI_DO_AN.md muc 5): xem chung_chi.xem (to truong: to minh), them,
  sua chung_chi.sua (cung nhom "Chung chi, huan luyen an toan").
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DANG_LAM, CapPhatBaoHo, User, Worker
from app.services.ho_so import HoSoError
from app.services.tai_khoan import ghi_nhat_ky_he_thong, mo_ta_thay_doi

MON = {"mu": "Mũ bảo hộ", "ao_phan_quang": "Áo phản quang", "giay": "Giày bảo hộ", "gang_tay": "Găng tay bảo hộ",
       "day_dai_an_toan": "Dây đai an toàn", "khac": "Đồ bảo hộ khác"}
FIELDS = ("mon", "co", "so_luong", "ngay_cap", "han_thay", "da_ky_nhan", "ghi_chu")
NHAN = {"mon": "Món", "co": "Cỡ", "so_luong": "Số lượng", "ngay_cap": "Ngày cấp", "han_thay": "Hạn thay",
        "da_ky_nhan": "Đã ký nhận", "ghi_chu": "Ghi chú"}
SO_LUONG_TOI_DA = 100
THEM, SUA = "them_cap_phat_bao_ho", "sua_cap_phat_bao_ho"  # nhat_ky_he_thong.hanh_dong
DOI_TUONG = "cap_phat_bao_ho"
# trang thai tinh khi doc (khong luu): lan cu cua cung mon -> da_thay
CON_HAN, SAP_DEN_HAN, QUA_HAN, KHONG_HAN, DA_THAY = "con_han", "sap_den_han", "qua_han", "khong_han", "da_thay"
LOAI_VIEC = "bao_ho_den_han_thay"
TAB = "bao-ho"


class BaoHoError(HoSoError):
    """Loi du lieu cap phat -> 400 cau tieng Viet (main.py bat HoSoError)."""


def cau_hinh(settings: dict) -> dict | None:
    """Khoi cap_phat_bao_ho + nguong bao_truoc_ngay (dieu_kien). Tat (hoac thieu khoi) -> None."""
    cfg = settings.get("cap_phat_bao_ho") or {}
    if not cfg.get("bat"):
        return None
    return {**cfg, "bao_truoc_ngay": int((settings.get("dieu_kien") or {}).get("bao_truoc_ngay", 30))}


def _ngay(d: date | None) -> str:
    return f"{d:%d/%m/%Y}" if d else "(trống)"


def _clean(data: dict) -> dict:
    out = {}
    for k in FIELDS:
        if k in data:
            v = data[k]
            out[k] = (v.strip() or None) if isinstance(v, str) else v
    return out


def _kiem_tra(values: dict, hom_nay: date, cu: CapPhatBaoHo | None = None) -> None:
    if "mon" in values and values["mon"] not in MON:
        raise BaoHoError("Món đồ bảo hộ không hợp lệ")
    if "so_luong" in values:
        n = values["so_luong"]
        if n is None and cu is not None:
            values.pop("so_luong")
        elif isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= SO_LUONG_TOI_DA:
            raise BaoHoError(f"Số lượng phải từ 1 đến {SO_LUONG_TOI_DA}")
    if "ngay_cap" in values:
        if values["ngay_cap"] is None:
            raise BaoHoError("Chưa nhập ngày cấp")
        if values["ngay_cap"] > hom_nay:
            raise BaoHoError(f"Ngày cấp {_ngay(values['ngay_cap'])} ở tương lai")
    if values.get("da_ky_nhan", False) is None:
        values.pop("da_ky_nhan")
    ngay_cap = values.get("ngay_cap", cu.ngay_cap if cu else None)
    han = values.get("han_thay", cu.han_thay if cu else None)
    if han is not None and ngay_cap is not None and han <= ngay_cap:
        raise BaoHoError("Hạn thay phải sau ngày cấp")


def _mo_ta(b: CapPhatBaoHo) -> str:
    co = f" cỡ {b.co}" if b.co else ""
    return f"{MON.get(b.mon, b.mon)}{co} x{b.so_luong}, cấp {_ngay(b.ngay_cap)}"


def them(db: Session, worker: Worker, data: dict, user: User | None, hom_nay: date) -> CapPhatBaoHo:
    values = _clean(data)
    for k in ("mon", "ngay_cap"):
        values.setdefault(k, None)
    if values.get("so_luong") is None:
        values["so_luong"] = 1
    if worker.status != DANG_LAM:
        raise BaoHoError("Công nhân đã nghỉ việc, không cấp phát được")
    _kiem_tra(values, hom_nay)
    values["da_ky_nhan"] = bool(values.get("da_ky_nhan"))
    b = CapPhatBaoHo(worker_id=worker.id, nguoi_tao=user.id if user else None, **values)
    db.add(b)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, THEM, DOI_TUONG, b.id, moi=f"{worker.code}: {_mo_ta(b)}")
    db.commit()
    return b


def sua(db: Session, b: CapPhatBaoHo, data: dict, user: User | None, hom_nay: date) -> CapPhatBaoHo:
    values = _clean(data)
    if "mon" in values and values["mon"] is None:
        values.pop("mon")
    _kiem_tra(values, hom_nay, b)
    cu = {k: getattr(b, k) for k in FIELDS}
    for k, v in values.items():
        setattr(b, k, v)
    c, m = mo_ta_thay_doi(cu, {k: getattr(b, k) for k in FIELDS}, NHAN)
    if c is not None:
        code = db.get(Worker, b.worker_id).code
        ghi_nhat_ky_he_thong(db, user, SUA, DOI_TUONG, b.id, cu=f"{code}: {c}", moi=f"{code}: {m}")
    db.commit()
    return b


def moi_nhat(ds) -> set[int]:
    """id lan cap moi nhat cua tung (cong nhan, mon)."""
    tot: dict[tuple, CapPhatBaoHo] = {}
    for b in ds:
        k = (b.worker_id, b.mon)
        if k not in tot or (b.ngay_cap, b.id) > (tot[k].ngay_cap, tot[k].id):
            tot[k] = b
    return {b.id for b in tot.values()}


def trang_thai(b: CapPhatBaoHo, la_moi_nhat: bool, hom_nay: date, bao_truoc_ngay: int) -> str:
    if not la_moi_nhat:
        return DA_THAY
    if b.han_thay is None:
        return KHONG_HAN
    if b.han_thay < hom_nay:
        return QUA_HAN
    return SAP_DEN_HAN if b.han_thay <= hom_nay + timedelta(days=bao_truoc_ngay) else CON_HAN


def cau_han(b: CapPhatBaoHo, hom_nay: date) -> str:
    ten = MON.get(b.mon, b.mon) + (f" cỡ {b.co}" if b.co else "")
    so = (b.han_thay - hom_nay).days
    if so < 0:
        return f"{ten}: quá hạn thay (hạn {_ngay(b.han_thay)})"
    if so == 0:
        return f"{ten}: đến hạn thay hôm nay ({_ngay(b.han_thay)})"
    return f"{ten}: còn {so} ngày đến hạn thay ({_ngay(b.han_thay)})"


def viec_den_han_thay(db: Session, cfg: dict, hom_nay: date, team_id: int | None = None) -> list[dict]:
    """Muc Viec can xu ly bao_ho_den_han_thay (khung giong cac muc ho so an toan, bao_cao.viec_can_xu_ly). 1 truy van."""
    q = (select(CapPhatBaoHo, Worker).join(Worker, CapPhatBaoHo.worker_id == Worker.id)
         .where(Worker.status == DANG_LAM, CapPhatBaoHo.ngay_cap <= hom_nay))
    if team_id is not None:
        q = q.where(Worker.team_id == team_id)
    rows = db.execute(q).all()
    ids = moi_nhat(b for b, _ in rows)
    den = hom_nay + timedelta(days=cfg["bao_truoc_ngay"])
    out = []
    for b, w in rows:
        if b.id not in ids or b.han_thay is None or b.han_thay > den:
            continue
        out.append({"loai": LOAI_VIEC, "ten_loai": "Đồ bảo hộ đến hạn thay", "attendance_id": None, "worker_id": w.id,
                    "ma": w.code, "ho_ten": w.full_name, "ngay": b.han_thay.isoformat(), "mo_ta": cau_han(b, hom_nay),
                    "phut": None, "gio_vao": None, "gio_ra": None, "segment_id": None, "phien_vao": None,
                    "tab": TAB, "muc": "do" if b.han_thay < hom_nay else "vang", "han": b.han_thay.isoformat(),
                    "cap_phat_id": b.id})
    return out
