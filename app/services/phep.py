"""Phep / giai trinh (Q21, docs/LOGIC_CHAM_CONG.md muc 12.2) va phep co duyet (DA2, DE_TAI_DO_AN.md muc 6.4).

Loai: ve_som (tu_gio = gio duoc phep ve), di_muon (den_gio = gio du kien den), ra_ngoai_cong_viec [tu_gio, den_gio]
(mac dinh tinh cong), nghi_ca_ngay. Ngay cua phep: qua khu hoac tuong lai toi da attendance.phep_toi_da_truoc_ngay ngay,
trong khoang lam viec.

Trang thai: cho_duyet -> da_duyet / tu_choi; cho_duyet hoac da_duyet -> huy. CHI da_duyet co tac dung voi trang thai
ngay, so phut, cong quy doi (cham_cong.phep_cua_ngay, bao_cao._phep).
  - them_phep: nguoi tao co quyen phep.duyet (quan tri, nhan su) -> da_duyet ngay (giu hanh vi cu, test P1-P9 khong
    doi); chi co phep.de_nghi (to truong) -> cho_duyet. Phan quyen va pham vi to kiem o API (app/routers/api.py).
  - duyet_phep / tu_choi_phep (bat buoc ly do) chi cho phep cho_duyet.
  - DA7: phep moi khong duoc chong gio len phep cho_duyet / da_duyet khac cua cung ngay (_phep_trung). Chi kiem khi them;
    phep cu da chong nhau thi giu nguyen, tinh_cong.py khong tinh hai lan phan giao.
  - DA7 buoc 2: gio cua phep chi co gio:phut; ca qua dem thi ca.thoi_diem quyet dinh la cua ngay cong hay cua sang hom sau.
  - DA7 buoc 3: phep tu ngay den ngay (them_phep_nhieu_ngay) van la moi ngay mot dong; cac dong cua mot lenh la "mot dot" (khoa_dot), duyet /
    tu choi / huy duoc ca dot (xu_ly_phep).
Moi buoc 1 dong nhat_ky_cham_cong (them_phep / duyet_phep / tu_choi_phep / huy_phep) va tinh lai ngay cong do (neu da
co dong cong).
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, selectinload

from app.db import utcnow
from app.models import Attendance, Phep, User, Worker
from app.quyen import PHEP_DUYET, co_quyen
from app.services.ca import HOM_SAU, LichCa, khung_nhap_gio, kiem_tra_thu_tu, moi_ngay, thoi_diem
from app.services.cham_cong import (ChamCongError, _kiem_tra_ngay_lam, _ly_do, dong_cong, ghi_nhat_ky, khoa_cong_nhan, mui_gio,
                                    ngay_cong, phep_ngay, tinh_lai_ngay)
from app.services.tinh_cong import DI_MUON, LOAI_PHEP, NGHI_CA_NGAY, RA_NGOAI_CONG_VIEC, VE_SOM, GioCa

CHO_DUYET, DA_DUYET, TU_CHOI, HUY = "cho_duyet", "da_duyet", "tu_choi", "huy"
TRANG_THAI = (CHO_DUYET, DA_DUYET, TU_CHOI, HUY)
TEN_TRANG_THAI = {CHO_DUYET: "Chờ duyệt", DA_DUYET: "Đã duyệt", TU_CHOI: "Từ chối", HUY: "Đã huỷ"}
THEM_PHEP, HUY_PHEP, DUYET_PHEP, TU_CHOI_PHEP = "them_phep", "huy_phep", "duyet_phep", "tu_choi_phep"
TEN_LOAI = {VE_SOM: "Về sớm", DI_MUON: "Đi muộn", RA_NGOAI_CONG_VIEC: "Ra ngoài công việc", NGHI_CA_NGAY: "Nghỉ cả ngày"}
PHEP_TOI_DA_NGAY = 31  # mot lenh phep tu ngay den ngay
LOI_THU_TU = "Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ"


def mo_ta(p: Phep, ca: GioCa | None = None) -> str:
    """Chu de doc cho nhat ky / danh sach, vd "Về sớm từ 15:00". Co ca: gio cua sang hom sau ghi them "(hôm sau)"."""
    def gio(g: time) -> str:
        return f"{g:%H:%M}" + (HOM_SAU if ca is not None and thoi_diem(g, ca).date() > ca.bat_dau.date() else "")

    ten = TEN_LOAI.get(p.loai, p.loai)
    if p.loai == VE_SOM:
        return f"{ten} từ {gio(p.tu_gio)}" + (" (tính công)" if p.tinh_cong else "")
    if p.loai == DI_MUON:
        return f"{ten} đến {gio(p.den_gio)}" + (" (tính công)" if p.tinh_cong else "")
    if p.loai == RA_NGOAI_CONG_VIEC:
        return f"{ten} {gio(p.tu_gio)}–{gio(p.den_gio)}" + ("" if p.tinh_cong else " (không tính công)")
    return ten


def _khoang(p: Phep, ca: GioCa) -> tuple[datetime, datetime]:
    """Khoang [tu, den) cua phep: nghi ca ngay = ca khung ngay cong (khung_nhap_gio); di muon = dau khung den den_gio; ve som = tu_gio den het
    khung; ra ngoai = tu_gio den den_gio."""
    (dau, cuoi), q = khung_nhap_gio(ca), phep_ngay(p, ca)
    return (dau, cuoi) if p.loai == NGHI_CA_NGAY else (q.tu or dau, q.den or cuoi)


def _phep_trung(moi: Phep, ca: GioCa, cung_ngay: list[Phep]) -> list[str]:
    """Mo ta cac phep cung ngay chong gio len `moi`. Hai phep chi cham nhau (den 09:00 va tu 09:00) thi duoc."""
    (a1, a2), trung = _khoang(moi, ca), []
    for p in cung_ngay:
        b1, b2 = _khoang(p, ca)
        if a1 < b2 and b1 < a2:
            trung.append(f"{mo_ta(p, ca)} ({TEN_TRANG_THAI[p.trang_thai].lower()})")
    return trung


@dataclass(frozen=True)
class _NgayCuaPhep:
    """Dong cong (neu co) va gio ca cua ngay cua mot phep. Doc DUOI khoa_cong_nhan."""
    lich: LichCa
    att: Attendance | None
    ca: GioCa

    def tinh_lai(self, db: Session, att_cfg: dict, now: datetime) -> None:
        if self.att is not None:
            tinh_lai_ngay(db, self.att, att_cfg, now, self.lich)


def _doc_ngay(db: Session, worker: Worker, cac_ngay: list[date], att_cfg: dict) -> dict[date, _NgayCuaPhep]:
    """Moi ngay doc trong mot luot: so truy van khong tang theo so ngay."""
    tu, den = min(cac_ngay), max(cac_ngay)
    lich, dong = LichCa(db, att_cfg, tu, den, [worker.id]), dong_cong(db, [worker.id], tu, den).get(worker.id, {})
    return {d: _NgayCuaPhep(lich, dong.get(d), lich.gio_ca(worker, d, dong.get(d))) for d in cac_ngay}


def _con_hieu_luc(db: Session, worker: Worker, cac_ngay: list[date]) -> dict[date, list[Phep]]:
    """Cac phep cho duyet, da duyet cua moi ngay."""
    out: dict[date, list[Phep]] = {}
    for p in db.scalars(select(Phep).where(Phep.worker_id == worker.id, Phep.ngay.in_(cac_ngay),
                                           Phep.trang_thai.in_((CHO_DUYET, DA_DUYET))).order_by(Phep.id)):
        out.setdefault(p.ngay, []).append(p)
    return out


# --- them phep ---
def _noi_dung(ngay_cuoi: date, loai: str, ly_do: str | None, tu_gio: time | None, den_gio: time | None, tinh_cong: bool | None,
              att_cfg: dict, now: datetime) -> dict:
    """Kiem tra phan khong can doc CSDL (ngay_cuoi: ngay xa nhat cua lenh). Tra ve cac cot chung cua moi dong phep; gio ma loai do khong dung
    thi bo."""
    ly_do = _ly_do(ly_do)
    if loai not in LOAI_PHEP:
        raise ChamCongError(f"Loại phép không hợp lệ: {loai} (dùng {', '.join(LOAI_PHEP)})")
    han = ngay_cong(now, mui_gio(att_cfg)) + timedelta(days=att_cfg["phep_toi_da_truoc_ngay"])
    if ngay_cuoi > han:
        raise ChamCongError(f"Chỉ tạo phép trước tối đa {att_cfg['phep_toi_da_truoc_ngay']} ngày (đến {han:%d/%m/%Y})")
    if loai == VE_SOM and tu_gio is None:
        raise ChamCongError("Phép về sớm cần giờ được phép về (từ giờ)")
    if loai == DI_MUON and den_gio is None:
        raise ChamCongError("Phép đi muộn cần giờ dự kiến đến (đến giờ)")
    if loai == RA_NGOAI_CONG_VIEC and (tu_gio is None or den_gio is None):
        raise ChamCongError(LOI_THU_TU)
    return {"loai": loai, "ly_do": ly_do, "tu_gio": tu_gio if loai in (VE_SOM, RA_NGOAI_CONG_VIEC) else None,
            "den_gio": den_gio if loai in (DI_MUON, RA_NGOAI_CONG_VIEC) else None,
            "tinh_cong": (loai == RA_NGOAI_CONG_VIEC) if tinh_cong is None else bool(tinh_cong)}


def _phep_moi(worker: Worker, ngay: date, noi_dung: dict, user: User, now: datetime) -> Phep:
    """Dong phep chua dua vao session. Nguoi tao co quyen duyet: da duyet ngay."""
    duyet_ngay = co_quyen(user, PHEP_DUYET)
    return Phep(worker_id=worker.id, ngay=ngay, **noi_dung, trang_thai=DA_DUYET if duyet_ngay else CHO_DUYET, nguoi_tao=user.id,
                thoi_diem_tao=now, nguoi_duyet=user.id if duyet_ngay else None, thoi_diem_duyet=now if duyet_ngay else None)


def _kiem_tra_gio(p: Phep, ca: GioCa) -> None:
    if p.loai == RA_NGOAI_CONG_VIEC:
        kiem_tra_thu_tu(thoi_diem(p.tu_gio, ca), thoi_diem(p.den_gio, ca), ca, LOI_THU_TU)


def _ghi_phep_moi(db: Session, p: Phep, n: _NgayCuaPhep, user: User, att_cfg: dict, now: datetime) -> None:
    """Luu phep da qua moi kiem tra, nhat ky, tinh lai ngay cong. Chua commit."""
    db.add(p)
    ghi_nhat_ky(db, p.worker_id, p.ngay, THEM_PHEP, att=n.att, phep=p,
                moi=mo_ta(p, n.ca) + (" (chờ duyệt)" if p.trang_thai == CHO_DUYET else ""), ly_do=p.ly_do, user=user, now=now)
    if p.trang_thai == DA_DUYET:  # phep cho duyet chua co tac dung: ngay cong khong doi
        n.tinh_lai(db, att_cfg, now)


def them_phep(db: Session, worker: Worker, ngay: date, loai: str, ly_do: str, user: User, att_cfg: dict, *,
              tu_gio: time | None = None, den_gio: time | None = None, tinh_cong: bool | None = None,
              now: datetime | None = None) -> Phep:
    now = now or utcnow()
    noi_dung = _noi_dung(ngay, loai, ly_do, tu_gio, den_gio, tinh_cong, att_cfg, now)
    with khoa_cong_nhan(db, worker.id):
        n, p = _doc_ngay(db, worker, [ngay], att_cfg)[ngay], _phep_moi(worker, ngay, noi_dung, user, now)
        _kiem_tra_gio(p, n.ca)
        _kiem_tra_ngay_lam(worker, ngay, n.lich)
        trung = _phep_trung(p, n.ca, _con_hieu_luc(db, worker, [ngay]).get(ngay, []))
        if trung:
            raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} đã có phép trùng giờ: {'; '.join(trung)}. Chọn giờ khác, hoặc huỷ phép đó trước")
        _ghi_phep_moi(db, p, n, user, att_cfg, now)
        db.commit()
    return p


def them_phep_nhieu_ngay(db: Session, worker: Worker, tu: date, den: date, loai: str, ly_do: str, user: User, att_cfg: dict, *,
                         tu_gio: time | None = None, den_gio: time | None = None, tinh_cong: bool | None = None,
                         now: datetime | None = None) -> tuple[list[Phep], list[tuple[date, str]]]:
    """Moi ngay cua [tu, den] mot dong phep, bo ngay nghi hang tuan (theo ca cua ngay do) va ngay le. Mot ngay sai (ngoai thoi gian lam viec, trung
    phep khac) thi khong tao ngay nao. Moi dong CUNG mot thoi_diem_tao: dau hieu cua mot dot (khoa_dot). Tra ve (cac phep, cac ngay da bo kem ly
    do)."""
    now, cac_ngay = now or utcnow(), moi_ngay(tu, den, PHEP_TOI_DA_NGAY, "thêm phép")
    noi_dung = _noi_dung(den, loai, ly_do, tu_gio, den_gio, tinh_cong, att_cfg, now)
    with khoa_cong_nhan(db, worker.id):
        co_phep, bo_qua, them, loi = _con_hieu_luc(db, worker, cac_ngay), [], [], {}
        for ngay, n in _doc_ngay(db, worker, cac_ngay, att_cfg).items():
            ten_le, chu_ngay = n.lich.ten_le(ngay), f"{ngay:%d/%m/%Y}"
            if ten_le is not None or n.lich.nghi_tuan(worker, ngay, n.att):
                bo_qua.append((ngay, "ngày nghỉ hằng tuần" if ten_le is None else f"ngày lễ: {ten_le}"))
                continue
            p = _phep_moi(worker, ngay, noi_dung, user, now)
            them.append((p, n))
            if not n.lich.trong_dot(worker, ngay):
                loi.setdefault("Ngoài thời gian làm việc", []).append(chu_ngay)
                continue
            try:
                _kiem_tra_gio(p, n.ca)
            except ChamCongError as e:
                loi.setdefault(str(e), []).append(chu_ngay)
                continue
            trung = _phep_trung(p, n.ca, co_phep.get(ngay, []))
            if trung:
                loi.setdefault("Đã có phép trùng giờ", []).append(f"{chu_ngay} {'; '.join(trung)}")
        if loi:
            raise ChamCongError("Chưa tạo phép ngày nào. " + ". ".join(f"{cau}: {', '.join(ds)}" for cau, ds in loi.items()))
        if not them:
            raise ChamCongError("Khoảng ngày này chỉ có ngày nghỉ hằng tuần và ngày lễ, không cần phép")
        for p, n in them:
            _ghi_phep_moi(db, p, n, user, att_cfg, now)
        db.commit()
    return [p for p, _ in them], bo_qua


# --- duyet, tu choi, huy ---
def _loi_trang_thai(p: Phep, hanh_dong: str) -> str | None:
    """Vi sao phep o trang thai nay khong lam duoc hanh_dong (phan sau chu "Phép này"); None = lam duoc."""
    if hanh_dong == HUY_PHEP:
        return {HUY: "đã huỷ", TU_CHOI: "đã bị từ chối, không cần huỷ"}.get(p.trang_thai)
    if p.trang_thai != CHO_DUYET:
        return f"không ở trạng thái chờ duyệt (đang là: {TEN_TRANG_THAI.get(p.trang_thai, p.trang_thai)})"
    return None


def _doi_trang_thai(db: Session, p: Phep, n: _NgayCuaPhep, hanh_dong: str, ly_do: str, user: User, now: datetime) -> None:
    """Doi 1 phep da qua _loi_trang_thai va ghi nhat ky. Chua tinh lai ngay cong, chua commit."""
    chu = mo_ta(p, n.ca)
    cu = chu + (" (chờ duyệt)" if p.trang_thai == CHO_DUYET else "")
    if hanh_dong == HUY_PHEP:
        p.trang_thai, moi = HUY, "(huỷ)"
    else:
        p.nguoi_duyet, p.thoi_diem_duyet = user.id, now
        if hanh_dong == DUYET_PHEP:
            p.trang_thai, cu, moi = DA_DUYET, TEN_TRANG_THAI[CHO_DUYET], chu
        else:
            p.trang_thai, p.ly_do_tu_choi, moi = TU_CHOI, ly_do, "(từ chối)"
    ghi_nhat_ky(db, p.worker_id, p.ngay, hanh_dong, att=n.att, phep=p, cu=cu, moi=moi, ly_do=ly_do, user=user, now=now)


def xu_ly_phep(db: Session, cac_phep: list[Phep], hanh_dong: str, ly_do: str | None, user: User, att_cfg: dict,
               now: datetime | None = None) -> list[Phep]:
    """Duyet, tu choi hay huy (DUYET_PHEP / TU_CHOI_PHEP / HUY_PHEP) mot hoac nhieu phep cua CUNG mot cong nhan; tu choi, huy bat buoc ly do. Mot
    phep sai trang thai thi khong doi phep nao. Tra ve cac phep theo ngay."""
    now = now or utcnow()
    if hanh_dong == DUYET_PHEP:
        ly_do = "Duyệt phép"
    elif hanh_dong == HUY_PHEP:
        ly_do = _ly_do(ly_do)
    elif not (ly_do := (ly_do or "").strip()):
        raise ChamCongError("Bắt buộc ghi lý do khi từ chối phép")
    if len({p.worker_id for p in cac_phep}) != 1:
        raise ChamCongError("Các phép phải của cùng một công nhân")
    ids = [p.id for p in cac_phep]
    with khoa_cong_nhan(db, cac_phep[0].worker_id):
        cac_phep = db.scalars(select(Phep).where(Phep.id.in_(ids)).order_by(Phep.ngay, Phep.id)).all()
        loi = [(p, cau) for p in cac_phep if (cau := _loi_trang_thai(p, hanh_dong)) is not None]
        if loi and len(cac_phep) == 1:
            raise ChamCongError(f"Phép này {loi[0][1]}")
        if loi:
            raise ChamCongError("Chưa đổi phép nào. " + ". ".join(f"Phép ngày {p.ngay:%d/%m/%Y} {cau}" for p, cau in loi))
        cac_ngay = _doc_ngay(db, cac_phep[0].worker, [p.ngay for p in cac_phep], att_cfg)
        for p in cac_phep:
            _doi_trang_thai(db, p, cac_ngay[p.ngay], hanh_dong, ly_do, user, now)
        for n in cac_ngay.values():
            n.tinh_lai(db, att_cfg, now)
        db.commit()
    return cac_phep


def duyet_phep(db: Session, p: Phep, user: User, att_cfg: dict, now: datetime | None = None) -> Phep:
    """cho_duyet -> da_duyet: ngay cong tinh lai (vd vang -> nghi_phep)."""
    return xu_ly_phep(db, [p], DUYET_PHEP, None, user, att_cfg, now)[0]


def tu_choi_phep(db: Session, p: Phep, ly_do: str | None, user: User, att_cfg: dict,
                 now: datetime | None = None) -> Phep:
    """cho_duyet -> tu_choi, bat buoc ly do. Ngay cong khong doi (phep chua bao gio co tac dung)."""
    return xu_ly_phep(db, [p], TU_CHOI_PHEP, ly_do, user, att_cfg, now)[0]


def huy_phep(db: Session, p: Phep, ly_do: str, user: User, att_cfg: dict, now: datetime | None = None) -> Phep:
    """Huy phep cho_duyet hoac da_duyet (bat buoc ly do)."""
    return xu_ly_phep(db, [p], HUY_PHEP, ly_do, user, att_cfg, now)[0]


# --- doc ---
def khoa_dot(p: Phep) -> tuple:
    """"Mot dot": cac phep tao trong cung mot lenh va con cung trang thai. Khong co cot rieng: cac dong cua mot lenh co cung thoi_diem_tao."""
    return p.worker_id, p.nguoi_tao, p.thoi_diem_tao, p.loai, p.tu_gio, p.den_gio, p.trang_thai


def gom_dot(cac_phep: list[Phep]) -> list[list[Phep]]:
    """Cac dot theo thu tu gap dau tien; trong mot dot xep theo ngay."""
    dot: dict[tuple, list[Phep]] = {}
    for p in cac_phep:
        dot.setdefault(khoa_dot(p), []).append(p)
    return [sorted(ds, key=lambda p: (p.ngay, p.id)) for ds in dot.values()]


def gio_ca_cua_phep(db: Session, cac_phep: list[Phep], att_cfg: dict, lich: LichCa | None = None) -> dict[int, GioCa]:
    """id phep -> gio ca cua ngay do, de mo_ta ghi "(hôm sau)" voi ca dem. Chi phep co gio; khong phep nao co gio thi khong truy van. So truy van
    khong tang theo so phep. lich: phai doc du moi ngay cua cac_phep."""
    co_gio = [p for p in cac_phep if p.tu_gio is not None or p.den_gio is not None]
    if not co_gio:
        return {}
    lich = lich or LichCa(db, att_cfg, min(p.ngay for p in co_gio), max(p.ngay for p in co_gio), {p.worker_id for p in co_gio})
    dong = {(a.worker_id, a.work_date): a for a in db.scalars(select(Attendance).options(selectinload(Attendance.segments)).join(
        Phep, and_(Phep.worker_id == Attendance.worker_id, Phep.ngay == Attendance.work_date)).where(Phep.id.in_([p.id for p in co_gio])))}
    return {p.id: lich.gio_ca(p.worker, p.ngay, dong.get((p.worker_id, p.ngay))) for p in co_gio}


def liet_ke(db: Session, worker_id: int | None = None, ngay: date | None = None, tu: date | None = None,
            den: date | None = None, ca_huy: bool = False, trang_thai: str | None = None,
            team_id: int | None = None) -> list[Phep]:
    """Danh sach phep (moi nhat truoc). trang_thai: chi lay trang thai do; khong gui: moi trang thai tru huy (ca_huy:
    ca phep da huy). team_id: chi cong nhan cua to (to truong)."""
    q = select(Phep).options(selectinload(Phep.worker), selectinload(Phep.nguoi_tao_user), selectinload(Phep.nguoi_duyet_user))
    if team_id is not None:
        q = q.join(Worker, Phep.worker_id == Worker.id).where(Worker.team_id == team_id)
    if worker_id is not None:
        q = q.where(Phep.worker_id == worker_id)
    if ngay is not None:
        q = q.where(Phep.ngay == ngay)
    if tu is not None:
        q = q.where(Phep.ngay >= tu)
    if den is not None:
        q = q.where(Phep.ngay <= den)
    if trang_thai is not None:
        q = q.where(Phep.trang_thai == trang_thai)
    elif not ca_huy:
        q = q.where(Phep.trang_thai != HUY)
    return db.scalars(q.order_by(Phep.ngay.desc(), Phep.id)).all()
