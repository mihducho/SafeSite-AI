"""Quan ly ca lam (DA7 buoc 2, DE_TAI_DO_AN.md muc 6.5, docs/LOGIC_CHAM_CONG.md muc 5): tao, sua, ngung dung ca; ca mac dinh cua to; phan ca
cho nhieu nguoi; ngay le; ngay ngung viec. Buoc 3 moi co API va trang web goi cac ham nay (tru sua_ca: trang Cau hinh ca dang dung).

Moi lenh kiem tra het roi moi ghi: sai thi ChamCongError (cau tieng Viet), khong doi gi. Ghi xong thi commit, dung 1 dong nhat_ky_he_thong.
Lenh khong lam doi gi (dat lai dung gia tri dang co) thi khong ghi nhat ky. Noi doc cac bang nay: LichCa (app/services/ca.py).
"""
from datetime import date, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import NgayLe, NgayNgungViec, PhanCa, Shift, Team, User, Worker
from app.services import cham_cong
from app.services.ca import MOT_NGAY, ChamCongError, LichCa, mui_gio, ngay_cong, ngay_nghi_tuan
from app.services.cham_cong import SHIFT_FIELDS, cac_phien, dat_gia_tri_ca, khoa_cong_nhan, kiem_tra_ca
from app.services.tai_khoan import SUA_CA, ghi_nhat_ky_he_thong, mo_ta_thay_doi
from app.services.tinh_cong import nghi_tuan_tu_cau_hinh

PHAN_CA_TOI_DA_NGAY = 62
KE_TOI_DA = 15  # cau tu choi ke toi da chung nay ngay
# nhat_ky_he_thong.hanh_dong (ten hien thi: tai_khoan.TEN_HANH_DONG)
TAO_CA, NGUNG_CA, DUNG_LAI_CA, CA_MAC_DINH_TO = "tao_ca", "ngung_ca", "dung_lai_ca", "ca_mac_dinh_to"
PHAN_CA, XOA_PHAN_CA = "phan_ca", "xoa_phan_ca"
THEM_NGAY_LE, XOA_NGAY_LE = "them_ngay_le", "xoa_ngay_le"
THEM_NGUNG_VIEC, XOA_NGUNG_VIEC = "them_ngung_viec", "xoa_ngung_viec"
NHAN_CA = {"name": "Tên ca", "start_time": "Bắt đầu", "end_time": "Kết thúc", "break_start": "Nghỉ từ",
           "break_minutes": "Số phút nghỉ", "grace_minutes": "Ân hạn (phút)", "early_checkin_minutes": "Cho vào sớm (phút)",
           "phut_chong_trung": "Chống quét trùng (phút)", "ngay_nghi_tuan": "Ngày nghỉ hằng tuần"}


# --- ca ---
def ca_json(s: Shift, att_cfg: dict) -> dict:
    return {"id": s.id, "name": s.name, "start_time": f"{s.start_time:%H:%M}", "end_time": f"{s.end_time:%H:%M}",
            "break_start": f"{s.break_start:%H:%M}", "break_minutes": s.break_minutes, "grace_minutes": s.grace_minutes,
            "early_checkin_minutes": s.early_checkin_minutes, "phut_chong_trung": s.phut_chong_trung,
            "ngay_nghi_tuan": ngay_nghi_tuan(s, att_cfg)}


def _chu(chu: str | None, ten: str, toi_da: int) -> str:
    chu = (chu or "").strip()
    if not chu:
        raise ChamCongError(f"{ten} không được để trống")
    if len(chu) > toi_da:
        raise ChamCongError(f"{ten} dài tối đa {toi_da} ký tự")
    return chu


def _kiem_tra_ten_ca(db: Session, ten: str, tru: int | None = None) -> None:
    """Bang cong chi ghi ten ca, nen hai ca (ke ca ca da ngung dung) khong duoc trung ten."""
    ten = _chu(ten, "Tên ca", 50)
    if any(s.id != tru and s.name.casefold() == ten.casefold() for s in db.scalars(select(Shift))):
        raise ChamCongError(f"Đã có ca tên {ten}")


def tao_ca(db: Session, data: dict, att_cfg: dict, user: User | None, now: datetime | None = None) -> Shift:
    """data nhu sua_ca, bat buoc name, start_time, end_time; truong khac bo trong thi lay mac dinh cua bang shifts."""
    values = {k: data[k] for k in SHIFT_FIELDS if data.get(k) is not None}
    if not {"name", "start_time", "end_time"} <= set(values):
        raise ChamCongError("Cần nhập tên ca, giờ vào ca và giờ hết ca")
    values = {**{k: Shift.__table__.c[k].default.arg for k in SHIFT_FIELDS if Shift.__table__.c[k].default is not None}, **values}
    kiem_tra_ca(values, data.get("ngay_nghi_tuan"), cho_qua_dem=True)
    _kiem_tra_ten_ca(db, values["name"])
    shift = Shift()
    dat_gia_tri_ca(shift, values, data.get("ngay_nghi_tuan"))
    db.add(shift)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, TAO_CA, "shifts", shift.id, moi=mo_ta_thay_doi({}, ca_json(shift, att_cfg), NHAN_CA)[1], now=now)
    db.commit()
    return shift


def sua_ca(db: Session, shift: Shift, data: dict, att_cfg: dict, user: User | None, now: datetime | None = None,
           cho_qua_dem: bool = True) -> int:
    """cham_cong.sua_ca va nhat ky. Tra ve so dong cong da tinh lai."""
    if data.get("name") is not None:
        _kiem_tra_ten_ca(db, data["name"], shift.id)
    cu = ca_json(shift, att_cfg)
    n = cham_cong.sua_ca(db, shift, data, att_cfg, now, cho_qua_dem)
    c, m = mo_ta_thay_doi(cu, ca_json(shift, att_cfg), NHAN_CA)
    if c is not None:
        ghi_nhat_ky_he_thong(db, user, SUA_CA, "shifts", shift.id, cu=c, moi=m, now=now)
        db.commit()
    return n


def ngung_ca(db: Session, shift: Shift, att_cfg: dict, user: User | None, now: datetime | None = None) -> None:
    """Ngung dung chu khong xoa: dong cong va phan ca cu van giu ca do. Ngung ca he thong thi ca dang dung co id nho nhat ke tiep thay vao."""
    now = now or utcnow()
    if not shift.dang_dung:
        raise ChamCongError(f"{shift.name} đã ngưng dùng")
    khong = f"Không ngưng được {shift.name}: "
    if db.scalar(select(func.count(Shift.id)).where(Shift.dang_dung.is_(True), Shift.id != shift.id)) == 0:
        raise ChamCongError(khong + "đây là ca cuối cùng đang dùng")
    cac_to = db.scalars(select(Team.name).where(Team.ca_mac_dinh_id == shift.id).order_by(Team.name)).all()
    if cac_to:
        raise ChamCongError(f"{khong}đang là ca mặc định của {', '.join(cac_to)}")
    nguoi_ngay: dict[str, list[date]] = {}
    for ma, ten, ngay in db.execute(select(Worker.code, Worker.full_name, PhanCa.ngay).join(PhanCa, PhanCa.worker_id == Worker.id).where(
            PhanCa.shift_id == shift.id, PhanCa.ngay >= ngay_cong(now, mui_gio(att_cfg))).order_by(Worker.code, PhanCa.ngay)):
        nguoi_ngay.setdefault(f"{ma} {ten}", []).append(ngay)
    if nguoi_ngay:
        raise ChamCongError(f"{khong}đã phân cho hôm nay hoặc những ngày tới ({_ke(nguoi_ngay)}). Đổi hoặc xoá phân ca trước")
    shift.dang_dung = False
    ghi_nhat_ky_he_thong(db, user, NGUNG_CA, "shifts", shift.id, cu=f"{shift.name}: đang dùng", moi=f"{shift.name}: ngưng dùng", now=now)
    db.commit()


def dung_lai_ca(db: Session, shift: Shift, user: User | None, now: datetime | None = None) -> None:
    if shift.dang_dung:
        raise ChamCongError(f"{shift.name} vẫn đang dùng")
    shift.dang_dung = True
    ghi_nhat_ky_he_thong(db, user, DUNG_LAI_CA, "shifts", shift.id, cu=f"{shift.name}: ngưng dùng", moi=f"{shift.name}: đang dùng", now=now)
    db.commit()


def dat_ca_mac_dinh_to(db: Session, team: Team, shift: Shift | None, user: User | None, now: datetime | None = None) -> None:
    """shift None: to theo ca he thong."""
    if shift is not None and not shift.dang_dung:
        raise ChamCongError(f"{shift.name} đã ngưng dùng, không đặt làm ca mặc định của tổ được")
    ca_cu, moi_id = team.ca_mac_dinh_id, shift.id if shift is not None else None
    if ca_cu == moi_id:
        return
    team.ca_mac_dinh_id = moi_id
    cu, moi = (f"{team.name}: Ca mặc định: {'(trống)' if i is None else db.get(Shift, i).name}" for i in (ca_cu, moi_id))
    ghi_nhat_ky_he_thong(db, user, CA_MAC_DINH_TO, "teams", team.id, cu=cu, moi=moi, now=now)
    db.commit()


# --- phan ca ---
def _ke(nguoi_ngay: dict[str, list[date]]) -> str:
    """{"CN001 An": [ngay, ...]} -> "CN001 An ngày 10/11/2026, 11/11/2026; CN002 ..."; dai qua thi chi noi con bao nhieu ngay."""
    con, doan = KE_TOI_DA, []
    for nguoi, cac_ngay in nguoi_ngay.items():
        if con:
            doan.append(f"{nguoi} ngày " + ", ".join(f"{d:%d/%m/%Y}" for d in cac_ngay[:con]))
            con -= len(cac_ngay[:con])
    thua = sum(len(ds) for ds in nguoi_ngay.values()) - KE_TOI_DA
    return "; ".join(doan) + (f" và {thua} ngày khác" if thua > 0 else "")


def _khoang_ngay(tu: date, den: date) -> list[date]:
    so_ngay = (den - tu).days + 1
    if so_ngay < 1:
        raise ChamCongError("Đến ngày phải từ ngày bắt đầu trở đi")
    if so_ngay > PHAN_CA_TOI_DA_NGAY:
        raise ChamCongError(f"Mỗi lần phân ca tối đa {PHAN_CA_TOI_DA_NGAY} ngày (đang chọn {so_ngay} ngày)")
    return [tu + i * MOT_NGAY for i in range(so_ngay)]


def _cac_cong_nhan(db: Session, worker_ids: list[int]) -> list[Worker]:
    ds = db.scalars(select(Worker).where(Worker.id.in_(worker_ids)).order_by(Worker.code)).all()
    thieu = sorted(set(worker_ids) - {w.id for w in ds})
    if thieu:
        raise ChamCongError(f"Không có công nhân id={', '.join(map(str, thieu))}")
    return ds


def _dem_ca(db: Session, cac_ca_id: list[int]) -> str:
    """Cac dong phan ca cu, gom theo ca: "Ca đêm: 5 ngày công; Ca sáng: 2 ngày công"."""
    return "; ".join(f"{db.get(Shift, i).name}: {cac_ca_id.count(i)} ngày công" for i in sorted(set(cac_ca_id)))


def _mo_ta_lenh(cong_nhan: list[Worker], tu: date, den: date, bo_nghi: bool = False) -> str:
    return f"{tu:%d/%m/%Y}–{den:%d/%m/%Y}{' (trừ ngày nghỉ hằng tuần)' if bo_nghi else ''}, {len(cong_nhan)} người: " \
           + ", ".join(w.code for w in cong_nhan)


def phan_ca(db: Session, worker_ids: list[int], tu: date, den: date, shift: Shift, att_cfg: dict, user: User | None,
            bo_ngay_nghi_tuan: bool = False, now: datetime | None = None) -> int:
    """Phan `shift` cho moi nguoi trong moi ngay [tu, den], ghi de phan ca cu; bo_ngay_nghi_tuan: tru ngay nghi tuan cua chinh ca do. Tu choi CA
    LENH neu co ngay ngoai dot lam viec, hoac ngay da co phien cong cua ca khac (phien giu ca da chep, phan ca se noi sai). Tra ve so dong
    (nguoi, ngay) da ghi."""
    now, cac_ngay = now or utcnow(), _khoang_ngay(tu, den)
    if not worker_ids:
        raise ChamCongError("Chưa chọn công nhân nào")
    with khoa_cong_nhan(db, *worker_ids):
        cong_nhan = _cac_cong_nhan(db, worker_ids)
        if not shift.dang_dung:
            raise ChamCongError(f"{shift.name} đã ngưng dùng, không phân được")
        if bo_ngay_nghi_tuan:
            nghi = nghi_tuan_tu_cau_hinh({"ngay_nghi_tuan": ngay_nghi_tuan(shift, att_cfg)})
            cac_ngay = [d for d in cac_ngay if d.weekday() not in nghi]
        if not cac_ngay:
            raise ChamCongError("Khoảng ngày này chỉ có ngày nghỉ hằng tuần")
        lich, dong = LichCa(db, att_cfg, tu, den, worker_ids), cham_cong.dong_cong(db, worker_ids, tu, den)
        ngoai, vuong = {}, {}
        for w in cong_nhan:
            for ngay in cac_ngay:
                att = dong.get(w.id, {}).get(ngay)
                if not lich.trong_dot(w, ngay):
                    ngoai.setdefault(f"{w.code} {w.full_name}", []).append(ngay)
                elif cac_phien(att) and att.shift_id != shift.id:
                    vuong.setdefault(f"{w.code} {w.full_name}", []).append(ngay)
        loi = [f"{cau}: {_ke(ds)}" for cau, ds in (("Ngoài thời gian làm việc", ngoai), ("Đã có giờ công theo ca khác", vuong)) if ds]
        if loi:
            raise ChamCongError("Chưa phân ca cho ai. " + ". ".join(loi))
        co = {(p.worker_id, p.ngay): p for p in db.scalars(select(PhanCa).where(PhanCa.worker_id.in_(worker_ids), PhanCa.ngay.between(tu, den)))}
        so, ghi_de, nguoi_tao = 0, [], user.id if user else None
        for w in cong_nhan:
            for ngay in cac_ngay:
                p = co.get((w.id, ngay))
                if p is None:
                    db.add(PhanCa(worker_id=w.id, ngay=ngay, shift_id=shift.id, nguoi_tao=nguoi_tao, tao_luc=now))
                elif p.shift_id != shift.id:
                    ghi_de.append(p.shift_id)
                    p.shift_id, p.nguoi_tao, p.tao_luc = shift.id, nguoi_tao, now
                else:
                    continue
                so += 1
        if so:
            ghi_nhat_ky_he_thong(db, user, PHAN_CA, "phan_ca", cu=_dem_ca(db, ghi_de) or None,
                                 moi=f"{shift.name}: {so} ngày công; {_mo_ta_lenh(cong_nhan, tu, den, bo_ngay_nghi_tuan)}", now=now)
        db.commit()
    return so


def xoa_phan_ca(db: Session, worker_ids: list[int], tu: date, den: date, att_cfg: dict, user: User | None,
                now: datetime | None = None) -> int:
    """Xoa phan ca cua moi nguoi trong [tu, den]: cac ngay do theo lai ca cua to / ca he thong. Tu choi CA LENH neu co ngay da co phien cong ma ca
    se doi. Ngay ngoai dot lam viec van xoa duoc: do la phan ca thua cua nguoi da nghi viec. Tra ve so dong da xoa."""
    _khoang_ngay(tu, den)
    if not worker_ids:
        raise ChamCongError("Chưa chọn công nhân nào")
    with khoa_cong_nhan(db, *worker_ids):
        cong_nhan = {w.id: w for w in _cac_cong_nhan(db, worker_ids)}
        cac_dong = PhanCa.worker_id.in_(worker_ids), PhanCa.ngay.between(tu, den)
        co = db.scalars(select(PhanCa).where(*cac_dong).order_by(PhanCa.worker_id, PhanCa.ngay)).all()
        if not co:
            raise ChamCongError("Không có phân ca nào trong khoảng ngày này")
        lich, dong = LichCa(db, att_cfg, tu, den, worker_ids), cham_cong.dong_cong(db, worker_ids, tu, den)
        vuong: dict[str, list[date]] = {}
        for p in co:
            w, att = cong_nhan[p.worker_id], dong.get(p.worker_id, {}).get(p.ngay)
            if cac_phien(att) and att.shift_id != lich.ca_khong_phan(w, p.ngay).id:
                vuong.setdefault(f"{w.code} {w.full_name}", []).append(p.ngay)
        if vuong:
            raise ChamCongError(f"Chưa xoá phân ca của ai. Đã có giờ công theo ca được phân: {_ke(vuong)}")
        co_phan = {p.worker_id for p in co}
        ghi_nhat_ky_he_thong(db, user, XOA_PHAN_CA, "phan_ca", cu=_dem_ca(db, [p.shift_id for p in co]),
                             moi=f"(xoá) {_mo_ta_lenh([w for w in cong_nhan.values() if w.id in co_phan], tu, den)}", now=now)
        db.execute(delete(PhanCa).where(*cac_dong))
        db.commit()
    return len(co)


# --- ngay le, ngay ngung viec ---
def them_ngay_le(db: Session, ngay: date, ten: str, user: User | None, now: datetime | None = None) -> NgayLe:
    ten = _chu(ten, "Tên ngày lễ", 100)
    co = db.scalar(select(NgayLe).where(NgayLe.ngay == ngay))
    if co is not None:
        raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} đã có trong danh sách ngày lễ ({co.ten})")
    le = NgayLe(ngay=ngay, ten=ten)
    db.add(le)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, THEM_NGAY_LE, "ngay_le", le.id, moi=f"{ngay:%d/%m/%Y}: {ten}", now=now)
    db.commit()
    return le


def xoa_ngay_le(db: Session, le: NgayLe, user: User | None, now: datetime | None = None) -> None:
    ghi_nhat_ky_he_thong(db, user, XOA_NGAY_LE, "ngay_le", le.id, cu=f"{le.ngay:%d/%m/%Y}: {le.ten}", now=now)
    db.delete(le)
    db.commit()


# Ngay le duong lich co dinh: (thang, ngay, ten, tu nam). Tet Am lich, Gio To Hung Vuong, ngay nghi thu hai cua Quoc khanh doi theo nam nen nhap
# tay. 24/11 va 27/07 la hai ngay moi: doi chieu van ban luat truoc khi dua vao bao cao (ke hoach DA7).
NGAY_LE_CO_DINH = ((1, 1, "Tết Dương lịch", 0), (4, 30, "Ngày Chiến thắng", 0), (5, 1, "Ngày Quốc tế lao động", 0),
                   (7, 27, "Ngày Tổ quốc tri ân và Ngày Thương binh, liệt sĩ", 2027), (9, 2, "Quốc khánh", 0),
                   (11, 24, "Ngày Văn hóa Việt Nam", 2026))


def ngay_le_co_dinh(nam: int) -> dict[date, str]:
    return {date(nam, thang, ngay): ten for thang, ngay, ten, tu_nam in NGAY_LE_CO_DINH if nam >= tu_nam}


def khoi_tao_ngay_le(db: Session, cac_nam, user: User | None = None) -> list[NgayLe]:
    """Them cac ngay le co dinh con thieu cua cac_nam, tra ve cac ngay vua them. So theo NGAY: chay lai khong nhan doi, ngay da sua ten giu nguyen."""
    da_co = set(db.scalars(select(NgayLe.ngay)))
    return [them_ngay_le(db, ngay, ten, user) for nam in cac_nam for ngay, ten in ngay_le_co_dinh(nam).items() if ngay not in da_co]


def nghi_bu(cac_ngay_le, nghi_tuan: frozenset[int]) -> dict[date, date]:
    """Ngay le trung ngay nghi hang tuan -> ngay nghi bu: ngay lam viec ke tiep (khong phai ngay nghi tuan, ngay le, hay ngay da nghi bu)."""
    nghi, ra = set(cac_ngay_le), {}
    for ngay in sorted(cac_ngay_le):
        if ngay.weekday() in nghi_tuan and len(nghi_tuan) < 7:
            bu = ngay + MOT_NGAY
            while bu.weekday() in nghi_tuan or bu in nghi:
                bu += MOT_NGAY
            ra[ngay] = bu
            nghi.add(bu)
    return ra


def _mo_ta_ngung_viec(x: NgayNgungViec, team: Team | None) -> str:
    return f"{x.ngay:%d/%m/%Y}, {team.name if team is not None else 'cả công trường'}: {x.ly_do}"


def them_ngay_ngung_viec(db: Session, ngay: date, ly_do: str, user: User | None, team: Team | None = None,
                         now: datetime | None = None) -> NgayNgungViec:
    """team None: ca cong truong (them duoc ca khi da co to ngung viec rieng). Ca cong truong da ngung thi khong them rieng to."""
    ly_do, now = _chu(ly_do, "Lý do ngừng việc", 200), now or utcnow()
    da_co = set(db.scalars(select(NgayNgungViec.team_id).where(NgayNgungViec.ngay == ngay)))
    if None in da_co:
        raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} cả công trường đã ngừng việc" + (", không cần thêm riêng tổ" if team is not None else ""))
    if team is not None and team.id in da_co:
        raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} {team.name} đã ngừng việc")
    x = NgayNgungViec(ngay=ngay, team_id=team.id if team is not None else None, ly_do=ly_do, nguoi_tao=user.id if user else None, tao_luc=now)
    db.add(x)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, THEM_NGUNG_VIEC, "ngay_ngung_viec", x.id, moi=_mo_ta_ngung_viec(x, team), now=now)
    db.commit()
    return x


def xoa_ngay_ngung_viec(db: Session, x: NgayNgungViec, user: User | None, now: datetime | None = None) -> None:
    team = db.get(Team, x.team_id) if x.team_id is not None else None
    ghi_nhat_ky_he_thong(db, user, XOA_NGUNG_VIEC, "ngay_ngung_viec", x.id, cu=_mo_ta_ngung_viec(x, team), now=now)
    db.delete(x)
    db.commit()
