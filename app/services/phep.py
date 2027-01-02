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
  - DA7 buoc 2: gio cua phep chi co gio:phut; ca qua dem thi ca.thoi_diem quyet dinh la cua ngay cong hay cua sang hom sau.
Moi buoc 1 dong nhat_ky_cham_cong (them_phep / duyet_phep / tu_choi_phep / huy_phep) va tinh lai ngay cong do (neu da
co dong cong).
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import Attendance, Phep, User, Worker
from app.quyen import PHEP_DUYET, co_quyen
from app.services.ca import LichCa, khung_nhap_gio, kiem_tra_thu_tu, thoi_diem
from app.services.cham_cong import (ChamCongError, _kiem_tra_ngay_lam, _ly_do, ghi_nhat_ky, khoa_cong_nhan, mui_gio, ngay_cong,
                                    phep_ngay, tim_bang_cong, tinh_lai_ngay)
from app.services.tinh_cong import DI_MUON, LOAI_PHEP, NGHI_CA_NGAY, RA_NGOAI_CONG_VIEC, VE_SOM, GioCa

CHO_DUYET, DA_DUYET, TU_CHOI, HUY = "cho_duyet", "da_duyet", "tu_choi", "huy"
TRANG_THAI = (CHO_DUYET, DA_DUYET, TU_CHOI, HUY)
TEN_TRANG_THAI = {CHO_DUYET: "Chờ duyệt", DA_DUYET: "Đã duyệt", TU_CHOI: "Từ chối", HUY: "Đã huỷ"}
THEM_PHEP, HUY_PHEP, DUYET_PHEP, TU_CHOI_PHEP = "them_phep", "huy_phep", "duyet_phep", "tu_choi_phep"
TEN_LOAI = {VE_SOM: "Về sớm", DI_MUON: "Đi muộn", RA_NGOAI_CONG_VIEC: "Ra ngoài công việc", NGHI_CA_NGAY: "Nghỉ cả ngày"}


def mo_ta(p: Phep, ca: GioCa | None = None) -> str:
    """Chu de doc cho nhat ky / danh sach, vd "Về sớm từ 15:00". Co ca (nhat ky, cau loi): gio cua sang hom sau ghi them "(hôm sau)"."""
    def gio(g: time) -> str:
        return f"{g:%H:%M}" + (" (hôm sau)" if ca is not None and thoi_diem(g, ca).date() > ca.bat_dau.date() else "")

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


def _kiem_tra_trung(db: Session, moi: Phep, ca: GioCa) -> None:
    """Goi DUOI khoa_cong_nhan, truoc khi them `moi` vao session. Hai phep chi cham nhau (den 09:00 va tu 09:00) thi duoc."""
    a1, a2 = _khoang(moi, ca)
    trung = []
    for p in db.scalars(select(Phep).where(Phep.worker_id == moi.worker_id, Phep.ngay == moi.ngay,
                                           Phep.trang_thai.in_((CHO_DUYET, DA_DUYET))).order_by(Phep.id)):
        b1, b2 = _khoang(p, ca)
        if a1 < b2 and b1 < a2:
            trung.append(f"{mo_ta(p, ca)} ({TEN_TRANG_THAI[p.trang_thai].lower()})")
    if trung:
        raise ChamCongError(f"Ngày {moi.ngay:%d/%m/%Y} đã có phép trùng giờ: {'; '.join(trung)}. "
                            "Chọn giờ khác, hoặc huỷ phép đó trước")


@dataclass(frozen=True)
class _NgayCuaPhep:
    """Dong cong (neu co) va gio ca cua ngay cua mot phep. Doc DUOI khoa_cong_nhan."""
    lich: LichCa
    att: Attendance | None
    ca: GioCa

    def tinh_lai(self, db: Session, att_cfg: dict, now: datetime) -> None:
        if self.att is not None:
            tinh_lai_ngay(db, self.att, att_cfg, now, self.lich)


def _doc_ngay(db: Session, worker: Worker, ngay: date, att_cfg: dict) -> _NgayCuaPhep:
    lich, att = LichCa(db, att_cfg, ngay, ngay, [worker.id]), tim_bang_cong(db, worker.id, ngay)
    return _NgayCuaPhep(lich, att, lich.gio_ca(worker, ngay, att))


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
    loi_thu_tu = "Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ"
    if loai == RA_NGOAI_CONG_VIEC and (tu_gio is None or den_gio is None):
        raise ChamCongError(loi_thu_tu)
    if loai == VE_SOM:
        den_gio = None
    elif loai == DI_MUON:
        tu_gio = None
    elif loai == NGHI_CA_NGAY:
        tu_gio = den_gio = None
    duyet_ngay = co_quyen(user, PHEP_DUYET)
    with khoa_cong_nhan(db, worker.id):
        n = _doc_ngay(db, worker, ngay, att_cfg)
        if loai == RA_NGOAI_CONG_VIEC:
            kiem_tra_thu_tu(thoi_diem(tu_gio, n.ca), thoi_diem(den_gio, n.ca), n.ca, loi_thu_tu)
        _kiem_tra_ngay_lam(worker, ngay, n.lich)
        p = Phep(worker_id=worker.id, ngay=ngay, loai=loai, tu_gio=tu_gio, den_gio=den_gio,
                 tinh_cong=(loai == RA_NGOAI_CONG_VIEC) if tinh_cong is None else bool(tinh_cong), ly_do=ly_do,
                 trang_thai=DA_DUYET if duyet_ngay else CHO_DUYET, nguoi_tao=user.id, thoi_diem_tao=now,
                 nguoi_duyet=user.id if duyet_ngay else None, thoi_diem_duyet=now if duyet_ngay else None)
        _kiem_tra_trung(db, p, n.ca)
        db.add(p)
        ghi_nhat_ky(db, worker.id, ngay, THEM_PHEP, att=n.att, phep=p,
                    moi=mo_ta(p, n.ca) + ("" if duyet_ngay else " (chờ duyệt)"), ly_do=ly_do, user=user, now=now)
        if duyet_ngay:  # phep cho duyet chua co tac dung: ngay cong khong doi
            n.tinh_lai(db, att_cfg, now)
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
        n = _doc_ngay(db, p.worker, p.ngay, att_cfg)
        ghi_nhat_ky(db, p.worker_id, p.ngay, DUYET_PHEP, att=n.att, phep=p, cu=TEN_TRANG_THAI[CHO_DUYET], moi=mo_ta(p, n.ca),
                    ly_do="Duyệt phép", user=user, now=now)
        n.tinh_lai(db, att_cfg, now)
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
        n = _doc_ngay(db, p.worker, p.ngay, att_cfg)
        ghi_nhat_ky(db, p.worker_id, p.ngay, TU_CHOI_PHEP, att=n.att, phep=p, cu=mo_ta(p, n.ca) + " (chờ duyệt)",
                    moi="(từ chối)", ly_do=ly_do, user=user, now=now)
        n.tinh_lai(db, att_cfg, now)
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
        n = _doc_ngay(db, p.worker, p.ngay, att_cfg)
        cu = mo_ta(p, n.ca) + (" (chờ duyệt)" if p.trang_thai == CHO_DUYET else "")
        p.trang_thai = HUY
        ghi_nhat_ky(db, p.worker_id, p.ngay, HUY_PHEP, att=n.att, phep=p, cu=cu, moi="(huỷ)", ly_do=ly_do,
                    user=user, now=now)
        n.tinh_lai(db, att_cfg, now)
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
