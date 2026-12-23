"""Quan ly cong nhan va to doi (DE_TAI.md muc 9.1): them, sua, cho nghi viec.

Cho nghi viec (DE_TAI muc 7, Q12): luu ngay_nghi_viec; dang co phien mo thi DONG phien tai thoi diem thao tac (nguon tay,
nhat ky dong_khi_nghi_viec); trang thai nghi_viec -> khong con duoc nhan dien (nhan_dien chi doc cong nhan dang_lam)
va XOA TOAN BO mau khuon mat (vector + anh mau). Di lam lai: xoa ngay_nghi_viec, ngay_vao_lam = hom nay, phai ghi nhan
dong y lai. Doi trang thai thi xoa bo nho dem nhan dien.

DA3: cong nhan them ngay_sinh, nhom_huan_luyen (1-6, mac dinh 4), kham_6_thang; doi nhom / co kham 6 thang -> xoa dem
dieu kien vao lam cua nguoi do va ghi nhat ky he thong. To doi them nha_thau_id (ho_so.gan_nha_thau dong bo cot chu
contractor). Doi co kham_6_thang (quyet dinh duyet DA3): tinh lai ngay_kham_tiep cua LAN KHAM MOI NHAT (ngay khám +
6 hoac 12 thang, ke ca khi ngay do tung sua tay), ghi them 1 dong nhat ky "sửa bản ghi khám" (khong ghi ngay, khong
ghi ket luan). Cac lan kham cu hon giu nguyen.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import DANG_LAM, NGHI_VIEC, KhamSucKhoe, Team, User, Worker
from app.services.cham_cong import dong_phien_khi_nghi_viec, khoa_cong_nhan, mui_gio, ngay_cong
from app.services.dang_ky_mat import DangKyMat
from app.services.dieu_kien import NHOM_HUAN_LUYEN, xoa_dem
from app.services.ho_so import SUA_KHAM, han_kham_tiep
from app.services.tai_khoan import ghi_nhat_ky_he_thong, mo_ta_thay_doi

WORKER_FIELDS = ("code", "full_name", "phone", "trade", "team_id", "ngay_vao_lam", "ngay_sinh", "nhom_huan_luyen",
                 "kham_6_thang")
TEAM_FIELDS = ("name", "contractor", "leader_name")
HO_SO_FIELDS = {"nhom_huan_luyen": "Nhóm huấn luyện", "kham_6_thang": "Khám 6 tháng một lần"}  # anh huong dieu kien


class CongNhanError(ValueError):
    pass


def _clean(data: dict, fields) -> dict:
    out = {}
    for k in fields:
        if k in data:
            v = data[k]
            out[k] = (v.strip() or None) if isinstance(v, str) else v  # chuoi rong -> None
    return out


def _check_worker(db: Session, values: dict, worker_id: int | None = None) -> None:
    if "code" in values:
        if not values["code"]:
            raise CongNhanError("Mã công nhân không được để trống")
        other = db.scalar(select(Worker).where(Worker.code == values["code"]))
        if other is not None and other.id != worker_id:
            raise CongNhanError(f"Mã công nhân {values['code']} đã có")
    if "full_name" in values and not values["full_name"]:
        raise CongNhanError("Họ tên không được để trống")
    if values.get("team_id") is not None and db.get(Team, values["team_id"]) is None:
        raise CongNhanError(f"Không có tổ đội id={values['team_id']}")
    nhom = values.get("nhom_huan_luyen")
    if nhom is not None and (isinstance(nhom, bool) or not isinstance(nhom, int) or nhom not in NHOM_HUAN_LUYEN):
        raise CongNhanError(f"Nhóm huấn luyện phải từ 1 đến 6 (nhận được {nhom})")
    for k in ("nhom_huan_luyen", "kham_6_thang"):  # cot NOT NULL: null = giu nguyen
        if k in values and values[k] is None:
            values.pop(k)


def tao_cong_nhan(db: Session, data: dict) -> Worker:
    values = _clean(data, WORKER_FIELDS)
    for k in ("code", "full_name"):
        values.setdefault(k, None)
    _check_worker(db, values)
    worker = Worker(**values, status=DANG_LAM)
    db.add(worker)
    db.commit()
    return worker


def sua_cong_nhan(db: Session, worker: Worker, data: dict, user: User | None = None) -> Worker:
    values = _clean(data, WORKER_FIELDS)
    _check_worker(db, values, worker.id)
    cu = {k: getattr(worker, k) for k in HO_SO_FIELDS}
    for k, v in values.items():
        setattr(worker, k, v)
    c, m = mo_ta_thay_doi(cu, {k: getattr(worker, k) for k in HO_SO_FIELDS}, HO_SO_FIELDS)
    if c is not None:  # nhom huan luyen / kham 6 thang doi: dieu kien vao lam doi
        ghi_nhat_ky_he_thong(db, user, "sua_ho_so_cong_nhan", "workers", worker.id, cu=f"{worker.code}: {c}",
                             moi=f"{worker.code}: {m}")
    if cu["kham_6_thang"] != worker.kham_6_thang:
        tinh_lai_kham_tiep(db, worker, user)
    db.commit()
    if c is not None:
        xoa_dem(db, worker.id)
    return worker


def tinh_lai_kham_tiep(db: Session, worker: Worker, user: User | None = None) -> KhamSucKhoe | None:
    """Doi co kham_6_thang: ngay_kham_tiep cua lan kham moi nhat (ngay_kham lon nhat, cung ngay thi id lon nhat) =
    han_kham_tiep theo co moi. Khong co lan kham, hoac ngay khong doi -> khong ghi gi. Chua commit."""
    k = db.scalars(select(KhamSucKhoe).where(KhamSucKhoe.worker_id == worker.id)
                   .order_by(KhamSucKhoe.ngay_kham.desc(), KhamSucKhoe.id.desc()).limit(1)).first()
    if k is None:
        return None
    moi = han_kham_tiep(worker, k.ngay_kham)
    if moi != k.ngay_kham_tiep:
        k.ngay_kham_tiep = moi
        ghi_nhat_ky_he_thong(db, user, SUA_KHAM, "kham_suc_khoe", k.id,
                             moi=f"{worker.code}: đổi chu kỳ khám, tính lại ngày khám tiếp theo của lần khám mới nhất")
    return k


def cho_nghi_viec(db: Session, worker: Worker, dang_ky: DangKyMat, user: User | None = None,
                  now: datetime | None = None) -> int:
    """Tra ve so mau khuon mat da xoa."""
    att_cfg, now = dang_ky.settings["attendance"], now or utcnow()
    with khoa_cong_nhan(db, worker.id):
        worker.status, worker.ngay_nghi_viec = NGHI_VIEC, ngay_cong(now, mui_gio(att_cfg))
        dong_phien_khi_nghi_viec(db, worker, user, att_cfg, now)
        n = dang_ky.xoa_tat_ca(db, worker, commit=False)
        db.commit()
    dang_ky.nhan_dien.xoa_bo_nho_dem()
    return n


def di_lam_lai(db: Session, worker: Worker, dang_ky: DangKyMat, now: datetime | None = None) -> Worker:
    """Nhan lai cong nhan da nghi: ngay vao lam moi = hom nay; phai ghi nhan dong y va dang ky khuon mat lai tu dau."""
    tz = mui_gio(dang_ky.settings["attendance"])
    worker.status, worker.consent_at, worker.consent_by = DANG_LAM, None, None
    worker.ngay_nghi_viec, worker.ngay_vao_lam = None, ngay_cong(now or utcnow(), tz)
    db.commit()
    dang_ky.nhan_dien.xoa_bo_nho_dem()
    return worker


def tao_to_doi(db: Session, data: dict) -> Team:
    """data["nha_thau_id"] (DA3): gan nha thau, ghi de cot chu contractor bang ten nha thau."""
    from app.services.ho_so import gan_nha_thau
    values = _clean(data, TEAM_FIELDS)
    if not values.get("name"):
        raise CongNhanError("Tên tổ đội không được để trống")
    team = Team(**values)
    if data.get("nha_thau_id") is not None:
        gan_nha_thau(db, team, data["nha_thau_id"])
    db.add(team)
    db.commit()
    return team


def sua_to_doi(db: Session, team: Team, data: dict) -> Team:
    """Gui nha_thau_id (ke ca null = bo nha thau) -> gan lai nha thau va cot chu contractor."""
    from app.services.ho_so import gan_nha_thau
    values = _clean(data, TEAM_FIELDS)
    if "name" in values and not values["name"]:
        raise CongNhanError("Tên tổ đội không được để trống")
    for k, v in values.items():
        setattr(team, k, v)
    if "nha_thau_id" in data:
        gan_nha_thau(db, team, data["nha_thau_id"])
    db.commit()
    return team
