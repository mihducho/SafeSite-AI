"""Phep / giai trinh (Q21, docs/LOGIC_CHAM_CONG.md muc 12.2) va phep co duyet (DA2, DE_TAI_DO_AN.md muc 6.4).

Loai: ve_som (tu_gio = gio duoc phep ve), di_muon (den_gio = gio du kien den), ra_ngoai_cong_viec [tu_gio, den_gio]
(mac dinh tinh cong), nghi_ca_ngay. Ngay cua phep: qua khu hoac tuong lai toi da attendance.phep_toi_da_truoc_ngay ngay,
trong khoang lam viec.

Trang thai: cho_duyet -> da_duyet / tu_choi; cho_duyet hoac da_duyet -> huy. CHI da_duyet co tac dung voi trang thai
ngay, so phut, cong quy doi (cham_cong.phep_cua_ngay, bao_cao._phep).
  - them_phep: nguoi tao co quyen phep.duyet (quan tri, nhan su) -> da_duyet ngay (giu hanh vi cu, test P1-P9 khong
    doi); chi co phep.de_nghi (to truong) -> cho_duyet. Phan quyen va pham vi to kiem o API (app/routers/api.py).
  - duyet_phep / tu_choi_phep (bat buoc ly do) chi cho phep cho_duyet.
  - DA7: phep moi khong duoc chong gio len phep cho_duyet / da_duyet khac cua cung ngay (_kiem_tra_trung). Chi kiem khi them;
    phep cu da chong nhau thi giu nguyen, tinh_cong.py khong tinh hai lan phan giao.
Moi buoc 1 dong nhat_ky_cham_cong (them_phep / duyet_phep / tu_choi_phep / huy_phep) va tinh lai ngay cong do (neu da
co dong cong).
"""
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import Phep, User, Worker
from app.quyen import PHEP_DUYET, co_quyen
from app.services.cham_cong import (ChamCongError, _kiem_tra_ngay_lam, _ly_do, ca_mac_dinh, ghi_nhat_ky, khoa_cong_nhan,
                                    mui_gio, ngay_cong, tim_bang_cong, tinh_lai_ngay)
from app.services.tinh_cong import DI_MUON, LOAI_PHEP, NGHI_CA_NGAY, RA_NGOAI_CONG_VIEC, VE_SOM

CHO_DUYET, DA_DUYET, TU_CHOI, HUY = "cho_duyet", "da_duyet", "tu_choi", "huy"
TRANG_THAI = (CHO_DUYET, DA_DUYET, TU_CHOI, HUY)
TEN_TRANG_THAI = {CHO_DUYET: "Chờ duyệt", DA_DUYET: "Đã duyệt", TU_CHOI: "Từ chối", HUY: "Đã huỷ"}
THEM_PHEP, HUY_PHEP, DUYET_PHEP, TU_CHOI_PHEP = "them_phep", "huy_phep", "duyet_phep", "tu_choi_phep"
TEN_LOAI = {VE_SOM: "Về sớm", DI_MUON: "Đi muộn", RA_NGOAI_CONG_VIEC: "Ra ngoài công việc", NGHI_CA_NGAY: "Nghỉ cả ngày"}


def mo_ta(p: Phep) -> str:
    """Chu de doc cho nhat ky / danh sach, vd "Về sớm từ 15:00"."""
    ten = TEN_LOAI.get(p.loai, p.loai)
    if p.loai == VE_SOM:
        return f"{ten} từ {p.tu_gio:%H:%M}" + (" (tính công)" if p.tinh_cong else "")
    if p.loai == DI_MUON:
        return f"{ten} đến {p.den_gio:%H:%M}" + (" (tính công)" if p.tinh_cong else "")
    if p.loai == RA_NGOAI_CONG_VIEC:
        return f"{ten} {p.tu_gio:%H:%M}–{p.den_gio:%H:%M}" + ("" if p.tinh_cong else " (không tính công)")
    return ten


def _khoang_giay(p: Phep) -> tuple[int, int]:
    """Khoang [tu, den) cua phep trong ngay, tinh bang giay: nghi ca ngay = ca ngay; di muon = dau ngay den den_gio; ve som =
    tu_gio den het ngay; ra ngoai = tu_gio den den_gio."""
    tu, den = (None if g is None else g.hour * 3600 + g.minute * 60 + g.second for g in (p.tu_gio, p.den_gio))
    if p.loai == NGHI_CA_NGAY:
        tu = den = None
    return 0 if tu is None else tu, 86400 if den is None else den


def _kiem_tra_trung(db: Session, moi: Phep) -> None:
    """Goi DUOI khoa_cong_nhan, truoc khi them `moi` vao session. Hai phep chi cham nhau (den 09:00 va tu 09:00) thi duoc."""
    a1, a2 = _khoang_giay(moi)
    trung = []
    for p in db.scalars(select(Phep).where(Phep.worker_id == moi.worker_id, Phep.ngay == moi.ngay,
                                           Phep.trang_thai.in_((CHO_DUYET, DA_DUYET))).order_by(Phep.id)):
        b1, b2 = _khoang_giay(p)
        if a1 < b2 and b1 < a2:
            trung.append(f"{mo_ta(p)} ({TEN_TRANG_THAI[p.trang_thai].lower()})")
    if trung:
        raise ChamCongError(f"Ngày {moi.ngay:%d/%m/%Y} đã có phép trùng giờ: {'; '.join(trung)}. "
                            "Chọn giờ khác, hoặc huỷ phép đó trước")


def _tinh_lai(db: Session, worker: Worker, ngay: date, att_cfg: dict, now: datetime) -> None:
    att = tim_bang_cong(db, worker.id, ngay, ca_mac_dinh(db).id)
    if att is not None:
        tinh_lai_ngay(db, att, att_cfg, now)


def them_phep(db: Session, worker: Worker, ngay: date, loai: str, ly_do: str, user: User, att_cfg: dict, *,
              tu_gio: time | None = None, den_gio: time | None = None, tinh_cong: bool | None = None,
              now: datetime | None = None) -> Phep:
    ly_do, now, tz = _ly_do(ly_do), now or utcnow(), mui_gio(att_cfg)
    if loai not in LOAI_PHEP:
        raise ChamCongError(f"Loại phép không hợp lệ: {loai} (dùng {', '.join(LOAI_PHEP)})")
    han = ngay_cong(now, tz) + timedelta(days=att_cfg["phep_toi_da_truoc_ngay"])
    if ngay > han:
        raise ChamCongError(f"Chỉ tạo phép trước tối đa {att_cfg['phep_toi_da_truoc_ngay']} ngày (đến {han:%d/%m/%Y})")
    if loai == VE_SOM and tu_gio is None:
        raise ChamCongError("Phép về sớm cần giờ được phép về (từ giờ)")
    if loai == DI_MUON and den_gio is None:
        raise ChamCongError("Phép đi muộn cần giờ dự kiến đến (đến giờ)")
    if loai == RA_NGOAI_CONG_VIEC and (tu_gio is None or den_gio is None or den_gio <= tu_gio):
        raise ChamCongError("Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ")
    if loai == VE_SOM:
        den_gio = None
    elif loai == DI_MUON:
        tu_gio = None
    elif loai == NGHI_CA_NGAY:
        tu_gio = den_gio = None
    duyet_ngay = co_quyen(user, PHEP_DUYET)
    with khoa_cong_nhan(db, worker.id):
        _kiem_tra_ngay_lam(worker, ngay, tz)
        p = Phep(worker_id=worker.id, ngay=ngay, loai=loai, tu_gio=tu_gio, den_gio=den_gio,
                 tinh_cong=(loai == RA_NGOAI_CONG_VIEC) if tinh_cong is None else bool(tinh_cong), ly_do=ly_do,
                 trang_thai=DA_DUYET if duyet_ngay else CHO_DUYET, nguoi_tao=user.id, thoi_diem_tao=now,
                 nguoi_duyet=user.id if duyet_ngay else None, thoi_diem_duyet=now if duyet_ngay else None)
        _kiem_tra_trung(db, p)
        db.add(p)
        att = tim_bang_cong(db, worker.id, ngay, ca_mac_dinh(db).id)
        ghi_nhat_ky(db, worker.id, ngay, THEM_PHEP, att=att, phep=p,
                    moi=mo_ta(p) + ("" if duyet_ngay else " (chờ duyệt)"), ly_do=ly_do, user=user, now=now)
        if duyet_ngay:  # phep cho duyet chua co tac dung: ngay cong khong doi
            _tinh_lai(db, worker, ngay, att_cfg, now)
        db.commit()
    return p


def _chi_khi_cho_duyet(p: Phep) -> None:
    if p.trang_thai != CHO_DUYET:
        raise ChamCongError(f"Phép này không ở trạng thái chờ duyệt (đang là: {TEN_TRANG_THAI.get(p.trang_thai, p.trang_thai)})")


def duyet_phep(db: Session, p: Phep, user: User, att_cfg: dict, now: datetime | None = None) -> Phep:
    """cho_duyet -> da_duyet: ngay cong tinh lai (vd vang -> nghi_phep)."""
    now = now or utcnow()
    with khoa_cong_nhan(db, p.worker_id):
        _chi_khi_cho_duyet(p)
        p.trang_thai, p.nguoi_duyet, p.thoi_diem_duyet = DA_DUYET, user.id, now
        att = tim_bang_cong(db, p.worker_id, p.ngay, ca_mac_dinh(db).id)
        ghi_nhat_ky(db, p.worker_id, p.ngay, DUYET_PHEP, att=att, phep=p, cu=TEN_TRANG_THAI[CHO_DUYET], moi=mo_ta(p),
                    ly_do="Duyệt phép", user=user, now=now)
        _tinh_lai(db, p.worker, p.ngay, att_cfg, now)
        db.commit()
    return p


def tu_choi_phep(db: Session, p: Phep, ly_do: str | None, user: User, att_cfg: dict,
                 now: datetime | None = None) -> Phep:
    """cho_duyet -> tu_choi, bat buoc ly do. Ngay cong khong doi (phep chua bao gio co tac dung)."""
    ly_do, now = (ly_do or "").strip(), now or utcnow()
    if not ly_do:
        raise ChamCongError("Bắt buộc ghi lý do khi từ chối phép")
    with khoa_cong_nhan(db, p.worker_id):
        _chi_khi_cho_duyet(p)
        p.trang_thai, p.nguoi_duyet, p.thoi_diem_duyet, p.ly_do_tu_choi = TU_CHOI, user.id, now, ly_do
        att = tim_bang_cong(db, p.worker_id, p.ngay, ca_mac_dinh(db).id)
        ghi_nhat_ky(db, p.worker_id, p.ngay, TU_CHOI_PHEP, att=att, phep=p, cu=mo_ta(p) + " (chờ duyệt)",
                    moi="(từ chối)", ly_do=ly_do, user=user, now=now)
        _tinh_lai(db, p.worker, p.ngay, att_cfg, now)
        db.commit()
    return p


def huy_phep(db: Session, p: Phep, ly_do: str, user: User, att_cfg: dict, now: datetime | None = None) -> Phep:
    """Huy phep cho_duyet hoac da_duyet (bat buoc ly do)."""
    ly_do, now = _ly_do(ly_do), now or utcnow()
    with khoa_cong_nhan(db, p.worker_id):
        if p.trang_thai == HUY:
            raise ChamCongError("Phép này đã huỷ")
        if p.trang_thai == TU_CHOI:
            raise ChamCongError("Phép này đã bị từ chối, không cần huỷ")
        cu = mo_ta(p) + (" (chờ duyệt)" if p.trang_thai == CHO_DUYET else "")
        p.trang_thai = HUY
        att = tim_bang_cong(db, p.worker_id, p.ngay, ca_mac_dinh(db).id)
        ghi_nhat_ky(db, p.worker_id, p.ngay, HUY_PHEP, att=att, phep=p, cu=cu, moi="(huỷ)", ly_do=ly_do,
                    user=user, now=now)
        _tinh_lai(db, p.worker, p.ngay, att_cfg, now)
        db.commit()
    return p


def liet_ke(db: Session, worker_id: int | None = None, ngay: date | None = None, tu: date | None = None,
            den: date | None = None, ca_huy: bool = False, trang_thai: str | None = None,
            team_id: int | None = None) -> list[Phep]:
    """Danh sach phep (moi nhat truoc). trang_thai: chi lay trang thai do; khong gui: moi trang thai tru huy (ca_huy:
    ca phep da huy). team_id: chi cong nhan cua to (to truong)."""
    q = select(Phep)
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
