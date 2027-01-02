"""Quan ly ca lam (DA7, DE_TAI_DO_AN.md muc 6.5, docs/LOGIC_CHAM_CONG.md muc 5): tao, sua, ngung dung ca; ca mac dinh cua to; phan ca cho nhieu
nguoi; ngay le; ngay ngung viec. API: app/routers/ca.py (va /api/ca-lam, /api/to-doi o app/routers/api.py).

Moi lenh kiem tra het roi moi ghi: sai thi ChamCongError (cau tieng Viet), khong doi gi. Ghi xong thi commit, dung 1 dong nhat_ky_he_thong (them
ngay le: moi ngay 1 dong). Lenh khong lam doi gi (dat lai dung gia tri dang co) thi khong ghi nhat ky. Noi doc cac bang nay: LichCa
(app/services/ca.py).
"""
import threading
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import Attendance, NgayLe, NgayNgungViec, PhanCa, Phep, Shift, Team, User, Worker
from app.services import cham_cong
from app.services.ca import (MOT_NGAY, ChamCongError, LichCa, ca_gon_json, ca_mac_dinh, chu_gio_ca, gio_ca, kiem_tra_nam, la_nghi_tuan,
                             moi_ngay, mui_gio, ngay_cong, ngay_nghi_tuan)
from app.services.cham_cong import SHIFT_FIELDS, cac_cong_nhan, cac_phien, dat_gia_tri_ca, khoa_cong_nhan, kiem_tra_ca
from app.services.phep import CHO_DUYET, DA_DUYET, TEN_TRANG_THAI, mo_ta
from app.services.tai_khoan import SUA_CA, ghi_nhat_ky_he_thong, mo_ta_thay_doi
from app.services.tinh_cong import NGHI_CA_NGAY, GioCa, nghi_tuan_tu_cau_hinh

PHAN_CA_TOI_DA_NGAY = 62
NGAY_LE_TOI_DA_NGAY, TEN_NGAY_LE_TOI_DA = 15, 100
NGHI_GIUA_HAI_CA_GIO = 12  # canh bao phan ca: nghi giua hai ca khac nhau it hon chung nay gio
KE_TOI_DA = 15  # cau tu choi, canh bao ke toi da chung nay ngay
# nhat_ky_he_thong.hanh_dong (ten hien thi: tai_khoan.TEN_HANH_DONG)
TAO_CA, NGUNG_CA, DUNG_LAI_CA, CA_MAC_DINH_TO = "tao_ca", "ngung_ca", "dung_lai_ca", "ca_mac_dinh_to"
PHAN_CA, XOA_PHAN_CA = "phan_ca", "xoa_phan_ca"
THEM_NGAY_LE, XOA_NGAY_LE = "them_ngay_le", "xoa_ngay_le"
THEM_NGUNG_VIEC, XOA_NGUNG_VIEC = "them_ngung_viec", "xoa_ngung_viec"
NHAN_CA = {"name": "Tên ca", "start_time": "Bắt đầu", "end_time": "Kết thúc", "break_start": "Nghỉ từ",
           "break_minutes": "Số phút nghỉ", "grace_minutes": "Ân hạn (phút)", "early_checkin_minutes": "Cho vào sớm (phút)",
           "phut_chong_trung": "Chống quét trùng (phút)", "ngay_nghi_tuan": "Ngày nghỉ hằng tuần"}
_KHOA_LENH = threading.RLock()


@contextmanager
def _lan_luot(db: Session):
    """Cac lenh ghi cua tep nay chay lan luot: bam luu hai lan lien tiep thi lenh sau thay dung du lieu lenh truoc vua ghi, nen bi tu choi bang cau
    tieng Viet thay vi ghi trung hoac vap khoa duy nhat. Nhu khoa_cong_nhan: ket thuc giao dich cu, doc lai moi doi tuong, loi thi rollback."""
    db.commit()
    with _KHOA_LENH:
        db.expire_all()
        try:
            yield
        except BaseException:
            db.rollback()
            raise


# --- ca ---
def ca_json(s: Shift, att_cfg: dict) -> dict:
    return {"id": s.id, "name": s.name, "start_time": f"{s.start_time:%H:%M}", "end_time": f"{s.end_time:%H:%M}",
            "break_start": f"{s.break_start:%H:%M}", "break_minutes": s.break_minutes, "grace_minutes": s.grace_minutes,
            "early_checkin_minutes": s.early_checkin_minutes, "phut_chong_trung": s.phut_chong_trung,
            "ngay_nghi_tuan": ngay_nghi_tuan(s, att_cfg)}


def ds_ca(db: Session, att_cfg: dict, team_id: int | None = None) -> dict:
    """Moi ca (dang dung truoc, da ngung sau) va ca se thay neu ngung ca he thong. se_la_ca_chung: ca da ngung, dung lai thi no thanh ca he thong
    (id nho nhat). team_id (to truong): chi ke ten to do."""
    cac_ca = db.scalars(select(Shift).order_by(Shift.dang_dung.desc(), Shift.id)).all()
    cac_to: dict[int, list[str]] = {}
    for tid, ca_id, ten in db.execute(select(Team.id, Team.ca_mac_dinh_id, Team.name).where(Team.ca_mac_dinh_id.is_not(None)).order_by(Team.name)):
        if team_id is None or tid == team_id:
            cac_to.setdefault(ca_id, []).append(ten)
    dang_dung, tz = [s for s in cac_ca if s.dang_dung], mui_gio(att_cfg)
    return {"ds": [{**ca_json(s, att_cfg), "qua_dem": s.end_time <= s.start_time, "phut_chuan": gio_ca(s, date(2000, 1, 1), tz).phut_chuan,
                    "dang_dung": s.dang_dung, "la_ca_he_thong": s is dang_dung[0] if dang_dung else False,
                    "se_la_ca_chung": not s.dang_dung and all(s.id < x.id for x in dang_dung), "cac_to": cac_to.get(s.id, [])}
                   for s in cac_ca],
            "ca_thay_khi_ngung": ca_gon_json(dang_dung[1]) if len(dang_dung) > 1 else None}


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
    with _lan_luot(db):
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
    with _lan_luot(db):
        if data.get("name") is not None:
            _kiem_tra_ten_ca(db, data["name"], shift.id)
        cu = ca_json(shift, att_cfg)
        n = cham_cong.sua_ca(db, shift, data, att_cfg, now, cho_qua_dem)
        c, m = mo_ta_thay_doi(cu, ca_json(shift, att_cfg), NHAN_CA)
        if c is not None:
            ghi_nhat_ky_he_thong(db, user, SUA_CA, "shifts", shift.id, cu=c, moi=m, now=now)
            db.commit()
    return n


def ngung_ca(db: Session, shift: Shift, att_cfg: dict, user: User | None, now: datetime | None = None, hoi_ca_thay: bool = False,
             ca_thay_id: int | None = None) -> None:
    """Ngung dung chu khong xoa: dong cong va phan ca cu van giu ca do. Ngung ca he thong thi ca dang dung co id nho nhat ke tiep thay vao;
    hoi_ca_thay (API): khi do ca_thay_id phai dung ca se thay, de nguoi bam biet ai chua duoc phan ca se theo ca nao."""
    now = now or utcnow()
    with _lan_luot(db):
        if not shift.dang_dung:
            raise ChamCongError(f"{shift.name} đã ngưng dùng")
        khong = f"Không ngưng được {shift.name}: "
        khac = db.scalars(select(Shift).where(Shift.dang_dung.is_(True), Shift.id != shift.id).order_by(Shift.id)).all()
        if not khac:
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
        if hoi_ca_thay and shift.id == ca_mac_dinh(db).id and ca_thay_id != khac[0].id:
            raise ChamCongError(f"{shift.name} đang là ca chung. Ca thay vào: {khac[0].name}, {chu_gio_ca(khac[0].start_time, khac[0].end_time)}. "
                                "Xác nhận đúng ca này thì mới ngưng được")
        shift.dang_dung = False
        ghi_nhat_ky_he_thong(db, user, NGUNG_CA, "shifts", shift.id, cu=f"{shift.name}: đang dùng", moi=f"{shift.name}: ngưng dùng", now=now)
        db.commit()


def dung_lai_ca(db: Session, shift: Shift, user: User | None, now: datetime | None = None) -> None:
    with _lan_luot(db):
        if shift.dang_dung:
            raise ChamCongError(f"{shift.name} vẫn đang dùng")
        shift.dang_dung = True
        ghi_nhat_ky_he_thong(db, user, DUNG_LAI_CA, "shifts", shift.id, cu=f"{shift.name}: ngưng dùng", moi=f"{shift.name}: đang dùng", now=now)
        db.commit()


def dat_ca_mac_dinh_to(db: Session, team: Team, shift: Shift | None, user: User | None, now: datetime | None = None) -> None:
    """shift None: to theo ca he thong."""
    with _lan_luot(db):
        if shift is not None and not shift.dang_dung:
            raise ChamCongError(f"{shift.name} đã ngưng dùng, không đặt làm ca mặc định của tổ được")
        ca_cu, moi_id = team.ca_mac_dinh_id, shift.id if shift is not None else None
        if ca_cu != moi_id:
            team.ca_mac_dinh_id = moi_id
            cu, moi = (f"{team.name}: Ca mặc định: {'(trống)' if i is None else db.get(Shift, i).name}" for i in (ca_cu, moi_id))
            ghi_nhat_ky_he_thong(db, user, CA_MAC_DINH_TO, "teams", team.id, cu=cu, moi=moi, now=now)
            db.commit()


# --- phan ca ---
def _ke(nguoi_ngay: dict[str, list[date | str]]) -> str:
    """{"CN001 An": [ngay, ...]} -> "CN001 An ngày 10/11/2026, 11/11/2026; CN002 ..."; dai qua thi chi noi con bao nhieu ngay. Ngay co the la chu
    viet san, de ghi them trong ngoac."""
    con, doan = KE_TOI_DA, []
    for nguoi, cac_ngay in nguoi_ngay.items():
        if con:
            doan.append(f"{nguoi} ngày " + ", ".join(d if isinstance(d, str) else f"{d:%d/%m/%Y}" for d in cac_ngay[:con]))
            con -= len(cac_ngay[:con])
    thua = sum(len(ds) for ds in nguoi_ngay.values()) - KE_TOI_DA
    return "; ".join(doan) + (f" và {thua} ngày khác" if thua > 0 else "")


def _dem_ca(db: Session, cac_ca_id: list[int]) -> str:
    """Cac dong phan ca cu, gom theo ca: "Ca đêm: 5 ngày công; Ca sáng: 2 ngày công"."""
    return "; ".join(f"{db.get(Shift, i).name}: {cac_ca_id.count(i)} ngày công" for i in sorted(set(cac_ca_id)))


def _mo_ta_lenh(cong_nhan: list[Worker], tu: date, den: date, bo_nghi: bool = False) -> str:
    return f"{tu:%d/%m/%Y}–{den:%d/%m/%Y}{' (trừ ngày nghỉ hằng tuần)' if bo_nghi else ''}, {len(cong_nhan)} người: " \
           + ", ".join(w.code for w in cong_nhan)


@dataclass(frozen=True)
class _KeHoach:
    """Mot lenh phan ca da qua moi kiem tra, chua ghi gi."""
    shift: Shift
    cong_nhan: list[Worker]
    cac_ngay: list[date]                           # da tru ngay nghi hang tuan neu duoc yeu cau
    doi: list[tuple[Worker, date, PhanCa | None]]  # (nguoi, ngay) se ghi; PhanCa: dong dang co, se bi ghi de
    ghi_de: list[int]                              # ca cua cac dong bi ghi de
    lich: LichCa                                   # ca TRUOC lenh, doc ca ngay lien truoc va lien sau
    dong: dict[int, dict[date, Attendance]]


def _lap_ke_hoach(db: Session, worker_ids: list[int], tu: date, den: date, shift: Shift, att_cfg: dict, bo_ngay_nghi_tuan: bool) -> _KeHoach:
    """Moi kiem tra cua lenh phan ca, dung chung cho ghi that va xem truoc. Tu choi CA LENH neu co ngay ngoai dot lam viec, hoac ngay da co phien cong
    cua ca khac (phien giu ca da chep, phan ca se noi sai). So truy van khong tang theo so nguoi, so ngay."""
    cac_ngay = moi_ngay(tu, den, PHAN_CA_TOI_DA_NGAY, "phân ca")
    if not worker_ids:
        raise ChamCongError("Chưa chọn công nhân nào")
    cong_nhan = cac_cong_nhan(db, worker_ids)
    if not shift.dang_dung:
        raise ChamCongError(f"{shift.name} đã ngưng dùng, không phân được")
    if bo_ngay_nghi_tuan:
        cac_ngay = [d for d in cac_ngay if not la_nghi_tuan(shift, d, att_cfg)]
    if not cac_ngay:
        raise ChamCongError("Khoảng ngày này chỉ có ngày nghỉ hằng tuần")
    khoang = tu - MOT_NGAY, den + MOT_NGAY
    lich, dong = LichCa(db, att_cfg, *khoang, worker_ids), cham_cong.dong_cong(db, worker_ids, *khoang)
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
    doi = [(w, ngay, co.get((w.id, ngay))) for w in cong_nhan for ngay in cac_ngay]
    doi = [(w, ngay, p) for w, ngay, p in doi if p is None or p.shift_id != shift.id]
    return _KeHoach(shift, cong_nhan, cac_ngay, doi, [p.shift_id for _, _, p in doi if p is not None], lich, dong)


def _chu_nghi(nghi: timedelta) -> str:
    """Khoang nghi giua hai ca: "nghỉ 11 giờ 59 phút", "nghỉ 45 phút"; hai ca lien nhau hoac chong gio len nhau thi noi ro."""
    phut = int(nghi.total_seconds() // 60)  # gio ca chi co gio:phut
    if phut <= 0:
        return "hai ca chồng giờ" if phut else "không có giờ nghỉ"
    return "nghỉ " + " ".join(f"{so} {chu}" for so, chu in zip(divmod(phut, 60), ("giờ", "phút")) if so)


def _nghi_ngan(kh: _KeHoach, att_cfg: dict) -> dict[str, list[str]]:
    """Hai ngay lien nhau khac ca ma tu gio het ca truoc toi gio vao ca sau chua du NGHI_GIUA_HAI_CA_GIO, tinh theo ca SAU lenh, ke ca ngay lien truoc
    va lien sau khoang ngay. Bo qua khi mot trong hai ngay la ngay nghi tuan, ngay le, ngoai thoi gian lam viec."""
    def ca_cua(w: Worker, ngay: date) -> tuple[Shift, GioCa] | None:
        att = kh.dong.get(w.id, {}).get(ngay)
        if kh.lich.ten_le(ngay) is not None or not kh.lich.trong_dot(w, ngay):
            return None
        if ngay in trong_lenh and not cac_phien(att):
            return None if la_nghi_tuan(kh.shift, ngay, att_cfg) else (kh.shift, gio_ca(kh.shift, ngay, kh.lich.tz))
        return None if kh.lich.nghi_tuan(w, ngay, att) else (kh.lich.ca_cua_dong(w, ngay, att)[0], kh.lich.gio_ca(w, ngay, att))

    trong_lenh, ra = set(kh.cac_ngay), {}
    cac_cap = sorted({(d, d + MOT_NGAY) for ngay in trong_lenh for d in (ngay - MOT_NGAY, ngay)})
    for w in kh.cong_nhan:
        for d, sau in cac_cap:
            truoc, tiep = ca_cua(w, d), ca_cua(w, sau)
            if truoc is None or tiep is None or truoc[0].id == tiep[0].id:
                continue
            nghi = tiep[1].bat_dau - truoc[1].ket_thuc
            if nghi < timedelta(hours=NGHI_GIUA_HAI_CA_GIO):
                ra.setdefault(f"{w.code} {w.full_name}", []).append(
                    f"{sau:%d/%m/%Y} ({truoc[0].name} hôm trước hết {truoc[1].ket_thuc:%H:%M}, {tiep[0].name} vào {tiep[1].bat_dau:%H:%M}, "
                    f"{_chu_nghi(nghi)})")
    return ra


def _phep_theo_gio(db: Session, kh: _KeHoach) -> dict[str, list[str]]:
    """Phep ve som, di muon, ra ngoai (cho duyet hoac da duyet) cua ngay ma lenh nay lam doi ca: gio trong phep co the khong con hop voi ca moi."""
    ten = {w.id: w for w in kh.cong_nhan}
    ra: dict[str, list[str]] = {}
    for p in db.scalars(select(Phep).where(Phep.worker_id.in_(list(ten)), Phep.ngay.in_(kh.cac_ngay), Phep.loai != NGHI_CA_NGAY,
                                           Phep.trang_thai.in_((CHO_DUYET, DA_DUYET))).order_by(Phep.ngay, Phep.id)):
        w, att = ten[p.worker_id], kh.dong.get(p.worker_id, {}).get(p.ngay)
        if kh.lich.ca_cua_dong(w, p.ngay, att)[0].id != kh.shift.id:
            ra.setdefault(f"{w.code} {w.full_name}", []).append(
                f"{p.ngay:%d/%m/%Y} ({mo_ta(p, kh.lich.gio_ca(w, p.ngay, att))}, {TEN_TRANG_THAI[p.trang_thai].lower()})")
    return dict(sorted(ra.items()))


def xem_truoc_phan_ca(db: Session, worker_ids: list[int], tu: date, den: date, shift: Shift, att_cfg: dict, bo_ngay_nghi_tuan: bool = False) -> dict:
    """Chay du moi kiem tra cua phan_ca nhung khong ghi gi. Tra ve so ngay cong se ghi va cac canh bao (khong chan lenh)."""
    kh = _lap_ke_hoach(db, worker_ids, tu, den, shift, att_cfg, bo_ngay_nghi_tuan)
    ngan, phep = _nghi_ngan(kh, att_cfg), _phep_theo_gio(db, kh)
    canh_bao = [("ghi_de", len(kh.ghi_de), f"Ghi đè phân ca cũ: {_dem_ca(db, kh.ghi_de)}"),
                ("nghi_ngan", sum(map(len, ngan.values())), f"Nghỉ giữa hai ca dưới {NGHI_GIUA_HAI_CA_GIO} giờ: {_ke(ngan)}"),
                ("phep_theo_gio", sum(map(len, phep.values())), f"Có phép theo giờ mà ca của ngày sẽ đổi, cần xem lại giờ trong phép: {_ke(phep)}")]
    return {"so_ngay_cong": len(kh.doi), "canh_bao": [{"loai": loai, "so": so, "cau": cau} for loai, so, cau in canh_bao if so]}


def phan_ca(db: Session, worker_ids: list[int], tu: date, den: date, shift: Shift, att_cfg: dict, user: User | None,
            bo_ngay_nghi_tuan: bool = False, now: datetime | None = None) -> int:
    """Phan `shift` cho moi nguoi trong moi ngay [tu, den], ghi de phan ca cu; bo_ngay_nghi_tuan: tru ngay nghi tuan cua chinh ca do. Tu choi khi nao:
    xem _lap_ke_hoach. Tra ve so dong (nguoi, ngay) da ghi."""
    now, nguoi_tao = now or utcnow(), user.id if user else None
    with _lan_luot(db), khoa_cong_nhan(db, *worker_ids):
        kh = _lap_ke_hoach(db, worker_ids, tu, den, shift, att_cfg, bo_ngay_nghi_tuan)
        for w, ngay, p in kh.doi:
            if p is None:
                db.add(PhanCa(worker_id=w.id, ngay=ngay, shift_id=shift.id, nguoi_tao=nguoi_tao, tao_luc=now))
            else:
                p.shift_id, p.nguoi_tao, p.tao_luc = shift.id, nguoi_tao, now
        if kh.doi:
            ghi_nhat_ky_he_thong(db, user, PHAN_CA, "phan_ca", cu=_dem_ca(db, kh.ghi_de) or None, now=now,
                                 moi=f"{shift.name}: {len(kh.doi)} ngày công; {_mo_ta_lenh(kh.cong_nhan, tu, den, bo_ngay_nghi_tuan)}")
        db.commit()
    return len(kh.doi)


def xoa_phan_ca(db: Session, worker_ids: list[int], tu: date, den: date, att_cfg: dict, user: User | None,
                now: datetime | None = None) -> int:
    """Xoa phan ca cua moi nguoi trong [tu, den]: cac ngay do theo lai ca cua to / ca he thong. Tu choi CA LENH neu co ngay da co phien cong ma ca
    se doi. Ngay ngoai dot lam viec van xoa duoc: do la phan ca thua cua nguoi da nghi viec. Tra ve so dong da xoa."""
    moi_ngay(tu, den, PHAN_CA_TOI_DA_NGAY, "xoá phân ca")
    if not worker_ids:
        raise ChamCongError("Chưa chọn công nhân nào")
    with _lan_luot(db), khoa_cong_nhan(db, *worker_ids):
        cong_nhan = {w.id: w for w in cac_cong_nhan(db, worker_ids)}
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
def _ghi_ngay_le(db: Session, ngay: date, ten: str, user: User | None, now: datetime | None) -> NgayLe:
    """Chua commit."""
    le = NgayLe(ngay=ngay, ten=ten)
    db.add(le)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, THEM_NGAY_LE, "ngay_le", le.id, moi=f"{ngay:%d/%m/%Y}: {ten}", now=now)
    return le


def them_khoang_ngay_le(db: Session, tu: date, den: date, ten: str, user: User | None, now: datetime | None = None) -> list[NgayLe]:
    """Them moi ngay trong [tu, den] voi cung mot ten. Mot ngay da co trong danh sach thi khong them ngay nao."""
    ten, cac_ngay = _chu(ten, "Tên ngày lễ", TEN_NGAY_LE_TOI_DA), moi_ngay(tu, den, NGAY_LE_TOI_DA_NGAY, "thêm ngày lễ")
    with _lan_luot(db):
        co = db.scalars(select(NgayLe).where(NgayLe.ngay.in_(cac_ngay)).order_by(NgayLe.ngay)).all()
        if co and len(cac_ngay) == 1:
            raise ChamCongError(f"Ngày {tu:%d/%m/%Y} đã có trong danh sách ngày lễ ({co[0].ten})")
        if co:
            raise ChamCongError("Chưa thêm ngày nào. Đã có trong danh sách ngày lễ: " + ", ".join(f"{x.ngay:%d/%m/%Y} ({x.ten})" for x in co))
        ds = [_ghi_ngay_le(db, d, ten, user, now) for d in cac_ngay]
        db.commit()
    return ds


def them_ngay_le(db: Session, ngay: date, ten: str, user: User | None, now: datetime | None = None) -> NgayLe:
    return them_khoang_ngay_le(db, ngay, ngay, ten, user, now)[0]


def _doc_lai(db: Session, bang, dong_id: int):
    """Dong can xoa, doc lai SAU khi da toi luot: bam xoa hai lan lien tiep thi lenh truoc da xoa no roi."""
    dong = db.get(bang, dong_id)
    if dong is None:
        raise ChamCongError("Dòng này đã được xoá trước đó")
    return dong


def xoa_ngay_le(db: Session, le: NgayLe, user: User | None, now: datetime | None = None) -> None:
    le_id = le.id
    with _lan_luot(db):
        le = _doc_lai(db, NgayLe, le_id)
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
    for nam in cac_nam:
        kiem_tra_nam(nam)
    with _lan_luot(db):
        da_co = set(db.scalars(select(NgayLe.ngay)))
        ds = [_ghi_ngay_le(db, ngay, ten, user, None) for nam in cac_nam for ngay, ten in ngay_le_co_dinh(nam).items() if ngay not in da_co]
        db.commit()
    return ds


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


NGHI_BU = "Nghỉ bù"  # ngay nghi bu la mot ngay le co ten bat dau bang chu nay
# Ngay doi theo nam, phai nhap tay: (ten, tu (thang, ngay), den (thang, ngay)). Trong khoang do da co ngay nao ngoai ngay co dinh thi coi la da nhap.
NGAY_LE_NHAP_TAY = (("Tết Âm lịch", (1, 20), (2, 25)), ("Giỗ Tổ Hùng Vương (10/3 âm lịch)", (3, 25), (4, 29)),
                    ("Ngày nghỉ thứ hai của Quốc khánh (liền trước hoặc liền sau ngày 02/09)", (9, 1), (9, 3)))


def _la_nghi_bu(ten: str) -> bool:
    return unicodedata.normalize("NFC", ten).casefold().startswith(NGHI_BU.casefold())


def goi_y_nghi_bu(cac_le: dict[date, str], nghi_tuan: frozenset[int]) -> dict[date, date]:
    """Ngay le -> ngay nghi bu CHUA co trong danh sach cac_le (moi ngay le, moi nam). Cac ngay "Nghỉ bù ..." khong dua vao nghi_bu(): neu dua vao thi
    them ngay bu xong, goi y lai nhay sang ngay ke tiep."""
    bu = nghi_bu([d for d, ten in cac_le.items() if not _la_nghi_bu(ten)], nghi_tuan)
    return {ngay: b for ngay, b in bu.items() if b not in cac_le}


def ngay_le_con_thieu(nam: int, cac_le: dict[date, str]) -> list[str]:
    """Cac ngay phai nhap tay ma danh sach cua nam chua co."""
    co_dinh = {(thang, ngay) for thang, ngay, _, _ in NGAY_LE_CO_DINH}
    co = {(d.month, d.day) for d, ten in cac_le.items() if d.year == nam and not _la_nghi_bu(ten)} - co_dinh
    return [ten for ten, tu, den in NGAY_LE_NHAP_TAY if not any(tu <= x <= den for x in co)]


def ngay_le_cua_nam(db: Session, nam: int, att_cfg: dict) -> tuple[list[NgayLe], list[dict], list[str]]:
    """(ngay le cua nam, goi y nghi bu, ten cac ngay phai nhap tay con thieu). Nghi bu xet theo ngay nghi hang tuan cua ca he thong."""
    kiem_tra_nam(nam)
    tat_ca = db.scalars(select(NgayLe).order_by(NgayLe.ngay)).all()
    cac_le = {x.ngay: x.ten for x in tat_ca}
    bu = goi_y_nghi_bu(cac_le, nghi_tuan_tu_cau_hinh({"ngay_nghi_tuan": ngay_nghi_tuan(ca_mac_dinh(db), att_cfg)}))
    return [x for x in tat_ca if x.ngay.year == nam], [
        {"ngay_le": d.isoformat(), "ten_le": cac_le[d], "ngay": b.isoformat(), "ten": f"{NGHI_BU} {cac_le[d]}"[:TEN_NGAY_LE_TOI_DA]}
        for d, b in bu.items() if d.year == nam], ngay_le_con_thieu(nam, cac_le)


def _mo_ta_ngung_viec(x: NgayNgungViec, team: Team | None) -> str:
    return f"{x.ngay:%d/%m/%Y}, {team.name if team is not None else 'cả công trường'}: {x.ly_do}"


def them_ngay_ngung_viec(db: Session, ngay: date, ly_do: str, user: User | None, team: Team | None = None,
                         now: datetime | None = None) -> NgayNgungViec:
    """team None: ca cong truong (them duoc ca khi da co to ngung viec rieng). Ca cong truong da ngung thi khong them rieng to."""
    ly_do, now = _chu(ly_do, "Lý do ngừng việc", 200), now or utcnow()
    kiem_tra_nam(ngay.year)
    with _lan_luot(db):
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
    x_id = x.id
    with _lan_luot(db):
        x = _doc_lai(db, NgayNgungViec, x_id)
        team = db.get(Team, x.team_id) if x.team_id is not None else None
        ghi_nhat_ky_he_thong(db, user, XOA_NGUNG_VIEC, "ngay_ngung_viec", x.id, cu=_mo_ta_ngung_viec(x, team), now=now)
        db.delete(x)
        db.commit()
