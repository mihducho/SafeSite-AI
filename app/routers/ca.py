"""API ca lam, ca mac dinh cua to, phan ca, ngay le, ngay ngung viec (DA7 buoc 3; DE_TAI_DO_AN.md muc 6.5, docs/LOGIC_CHAM_CONG.md muc 5).
Kiem tra va ghi nam o app/services/quan_ly_ca.py, luoi phan ca o app/services/bao_cao.py.

Quyen: sua ca, sua ngay le can cau_hinh.sua; ca mac dinh cua to can cong_nhan.sua; ngay ngung viec can cham_cong.sua; phan ca can phan_ca.sua, to
truong chi phan cho nguoi dang o to minh va tu hom nay tro di. Xem: cham_cong.xem, hoac quyen sua tuong ung.
Gioi han ma nguoi dung cham toi duoc (so ngay, so phut...) kiem o service de tra cau tieng Viet, khong dat vao cac lop Pydantic duoi day.
GET / PATCH /api/ca-lam (chi ca he thong, khong nhan ca qua dem) van o app/routers/api.py cho giao dien cu.
"""
import calendar
from datetime import date, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db
from app.models import NgayLe, NgayNgungViec, Shift, Team, User, Worker
from app.quyen import (CAU_HINH, CHAM_CONG_SUA, CHAM_CONG_XEM, CONG_NHAN_SUA, KHONG_THUOC_TO, PHAN_CA, pham_vi_to, to_duoc_xem, yeu_cau)
from app.routers.api import _ca_cua_to, _get, _hom_nay, _iso, _month, _state, _tz, team_json
from app.services import bao_cao, quan_ly_ca

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

CHI_TU_HOM_NAY = "Tổ trưởng chỉ phân ca từ hôm nay trở đi. Ngày đã qua do nhân sự hoặc quản trị sửa"


def _att_cfg(request: Request) -> dict:
    return _state(request).settings["attendance"]


# ---------- ca lam ----------
class CaIn(BaseModel):
    """Them ca: bat buoc ten, gio vao ca, gio het ca. Sua ca: chi gui truong can doi."""
    name: str | None = None
    start_time: time | None = Field(None, examples=["22:00"])
    end_time: time | None = Field(None, examples=["06:00"], description="<= giờ vào ca: ca qua đêm, hết ca sáng hôm sau")
    break_start: time | None = None
    break_minutes: int | None = None
    grace_minutes: int | None = None
    early_checkin_minutes: int | None = None
    phut_chong_trung: int | None = None
    ngay_nghi_tuan: list[str] | None = Field(None, examples=[["chu_nhat"]], description="[] = không nghỉ ngày nào")


def _mot_ca(db: Session, shift_id: int, request: Request) -> dict:
    return next(c for c in quan_ly_ca.ds_ca(db, _att_cfg(request))["ds"] if c["id"] == shift_id)


@router.get("/ca", tags=["ca lam"])
def list_shifts(request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM, CAU_HINH, PHAN_CA))):
    """Mọi ca, kể cả ca đã ngưng dùng. la_ca_he_thong: ca chung (ai không được phân ca, tổ không có ca riêng thì theo ca này).
    ca_thay_khi_ngung: ca sẽ thay vào nếu ngưng ca chung; null = chỉ còn một ca đang dùng."""
    return quan_ly_ca.ds_ca(db, _att_cfg(request), pham_vi_to(user))


@router.post("/ca", status_code=201, tags=["ca lam"])
def create_shift(body: CaIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    s = quan_ly_ca.tao_ca(db, body.model_dump(exclude_unset=True), _att_cfg(request), user)
    return _mot_ca(db, s.id, request)


@router.patch("/ca/{shift_id}", tags=["ca lam"])
def update_any_shift(shift_id: int, body: CaIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    """Sửa một ca, nhận cả ca qua đêm. Bảng công hôm nay (và ca đêm hôm qua chưa hết) tính lại theo ca mới; ngày trước giữ nguyên."""
    n = quan_ly_ca.sua_ca(db, _get(db, Shift, shift_id, "ca làm"), body.model_dump(exclude_unset=True), _att_cfg(request), user)
    return {**_mot_ca(db, shift_id, request), "so_dong_tinh_lai": n}


class NgungCaIn(BaseModel):
    ca_thay_id: int | None = Field(None, description="Bắt buộc khi ngưng ca chung: id của ca sẽ thay vào (ca_thay_khi_ngung)")


@router.post("/ca/{shift_id}/ngung", tags=["ca lam"])
def stop_shift(shift_id: int, request: Request, body: NgungCaIn | None = None, db: Session = Depends(get_db),
               user: User = Depends(yeu_cau(CAU_HINH))):
    """Ngưng dùng (không xoá: công và phân ca cũ vẫn giữ ca đó). Từ chối: ca cuối cùng, ca đang là ca mặc định của tổ, ca đã phân cho
    hôm nay hoặc ngày tới. Ca chung: phải gửi đúng id ca sẽ thay vào."""
    quan_ly_ca.ngung_ca(db, _get(db, Shift, shift_id, "ca làm"), _att_cfg(request), user, hoi_ca_thay=True,
                        ca_thay_id=body.ca_thay_id if body is not None else None)
    return _mot_ca(db, shift_id, request)


@router.post("/ca/{shift_id}/dung-lai", tags=["ca lam"])
def restart_shift(shift_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    quan_ly_ca.dung_lai_ca(db, _get(db, Shift, shift_id, "ca làm"), user)
    return _mot_ca(db, shift_id, request)


class CaCuaToIn(BaseModel):
    shift_id: int | None = Field(description="Bắt buộc gửi; null = tổ theo ca chung")


@router.post("/to-doi/{team_id}/ca-mac-dinh", tags=["to doi"])
def set_team_shift(team_id: int, body: CaCuaToIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    """Ca mặc định của tổ. Có hiệu lực cho mọi ngày chưa có giờ công, kể cả ngày đã qua."""
    team = _get(db, Team, team_id, "tổ đội")
    shift = _get(db, Shift, body.shift_id, "ca làm") if body.shift_id is not None else None
    quan_ly_ca.dat_ca_mac_dinh_to(db, team, shift, user)
    return team_json(team, cac_ca=_ca_cua_to(db, [team]))


# ---------- phan ca ----------
class KhoangPhanCa(BaseModel):
    worker_ids: list[int] = Field(max_length=2000)
    tu: date = Field(description="YYYY-MM-DD")
    den: date = Field(description="YYYY-MM-DD, cả ngày này")


class PhanCaIn(KhoangPhanCa):
    shift_id: int
    bo_ngay_nghi_tuan: bool = Field(False, description="Bỏ ngày nghỉ hằng tuần của ca được phân")
    chi_xem_truoc: bool = Field(False, description="Chạy đủ mọi kiểm tra, trả số ngày công và cảnh báo, không ghi gì")


def _kiem_tra_to_truong(db: Session, user: User, body: KhoangPhanCa, hom_nay: date) -> None:
    """To truong: moi nguoi trong lenh dang o to minh, va chi tu hom nay tro di."""
    to = pham_vi_to(user)
    if to is None:
        return
    if set(body.worker_ids) - set(db.scalars(select(Worker.id).where(Worker.id.in_(body.worker_ids), Worker.team_id == to))):
        raise HTTPException(403, KHONG_THUOC_TO)
    if body.tu < hom_nay:
        raise HTTPException(403, CHI_TU_HOM_NAY)


@router.get("/phan-ca", tags=["phan ca"])
def shift_grid(request: Request, tu: date | None = Query(None, description="YYYY-MM-DD; bỏ trống cả hai = tuần này, thứ Hai đến Chủ nhật"),
               den: date | None = Query(None, description="YYYY-MM-DD; tối đa 62 ngày"), to_doi: int | None = None,
               db: Session = Depends(get_db), user: User = Depends(yeu_cau(PHAN_CA, CHAM_CONG_XEM))):
    """Ca của từng người từng ngày, kèm nguồn (phân ca riêng / ca của tổ / ca chung), ngày đã có giờ công, nghỉ tuần, lễ, ngừng việc. Lọc tổ theo
    tổ của TỪNG NGÀY: ngày ở tổ khác chỉ ghi khac_to, không có ca. Tổ trưởng: chỉ tổ mình."""
    hom_nay, tuan = _hom_nay(request), timedelta(days=6)
    for d in (tu, den):
        if d is not None:
            quan_ly_ca.kiem_tra_nam(d.year)
    if tu is None:
        tu = den - tuan if den is not None else hom_nay - timedelta(days=hom_nay.weekday())
    return bao_cao.luoi_phan_ca(db, tu, den or tu + tuan, _att_cfg(request), to_duoc_xem(user, to_doi))


@router.post("/phan-ca", tags=["phan ca"])
def assign_shift(body: PhanCaIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(PHAN_CA))):
    """Phân một ca cho nhiều người trong một khoảng ngày, ghi đè phân ca cũ. Một ngày sai (đã có giờ công theo ca khác, ngoài thời gian làm
    việc) thì không phân cho ai. canh_bao (chỉ khi chi_xem_truoc): ghi đè, nghỉ giữa hai ca dưới 12 giờ, phép theo giờ; không chặn."""
    _kiem_tra_to_truong(db, user, body, _hom_nay(request))
    shift, att_cfg = _get(db, Shift, body.shift_id, "ca làm"), _att_cfg(request)
    lenh = db, body.worker_ids, body.tu, body.den, shift, att_cfg
    if body.chi_xem_truoc:
        return {"da_ghi": False, **quan_ly_ca.xem_truoc_phan_ca(*lenh, bo_ngay_nghi_tuan=body.bo_ngay_nghi_tuan)}
    return {"da_ghi": True, "so_ngay_cong": quan_ly_ca.phan_ca(*lenh, user, body.bo_ngay_nghi_tuan), "canh_bao": []}


@router.post("/phan-ca/xoa", tags=["phan ca"])
def unassign_shift(body: KhoangPhanCa, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(PHAN_CA))):
    """Bỏ phân ca: các ngày đó theo lại ca của tổ hoặc ca chung."""
    _kiem_tra_to_truong(db, user, body, _hom_nay(request))
    return {"so_ngay_cong": quan_ly_ca.xoa_phan_ca(db, body.worker_ids, body.tu, body.den, _att_cfg(request), user)}


# ---------- ngay le ----------
class NgayLeIn(BaseModel):
    tu_ngay: date = Field(description="YYYY-MM-DD")
    den_ngay: date | None = Field(None, description="Bỏ trống = một ngày; tối đa 15 ngày")
    ten: str


class NamIn(BaseModel):
    nam: int


def ngay_le_json(x: NgayLe) -> dict:
    return {"id": x.id, "ngay": x.ngay.isoformat(), "ten": x.ten}


@router.get("/ngay-le", tags=["ngay le"], dependencies=[Depends(yeu_cau(CHAM_CONG_XEM, CAU_HINH))])
def list_holidays(request: Request, nam: int | None = Query(None, description="Mặc định năm nay"), db: Session = Depends(get_db)):
    """goi_y_nghi_bu: ngày lễ trùng ngày nghỉ hằng tuần của ca chung mà chưa thêm ngày nghỉ bù. con_thieu: các ngày phải nhập tay (đổi theo
    năm) mà danh sách chưa có."""
    nam = nam if nam is not None else _hom_nay(request).year
    ds, goi_y, con_thieu = quan_ly_ca.ngay_le_cua_nam(db, nam, _att_cfg(request))
    return {"nam": nam, "ds": [ngay_le_json(x) for x in ds], "goi_y_nghi_bu": goi_y, "con_thieu": con_thieu}


@router.post("/ngay-le", status_code=201, tags=["ngay le"])
def add_holidays(body: NgayLeIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    """Thêm một ngày hoặc một khoảng ngày cùng tên. Một ngày đã có trong danh sách thì không thêm ngày nào."""
    return {"ds": [ngay_le_json(x) for x in quan_ly_ca.them_khoang_ngay_le(db, body.tu_ngay, body.den_ngay or body.tu_ngay, body.ten, user)]}


@router.post("/ngay-le/tao-san", tags=["ngay le"])
def add_fixed_holidays(body: NamIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    """Thêm các ngày lễ dương lịch cố định còn thiếu của một năm. Chạy lại không thêm trùng. Trả về các ngày vừa thêm."""
    return {"ds": [ngay_le_json(x) for x in quan_ly_ca.khoi_tao_ngay_le(db, (body.nam,), user)]}


@router.delete("/ngay-le/{ngay_le_id}", tags=["ngay le"])
def delete_holiday(ngay_le_id: int, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    quan_ly_ca.xoa_ngay_le(db, _get(db, NgayLe, ngay_le_id, "ngày lễ"), user)
    return {"ok": True}


# ---------- ngay ngung viec ----------
class NgungViecIn(BaseModel):
    ngay: date = Field(description="YYYY-MM-DD")
    team_id: int | None = Field(description="Bắt buộc gửi; null = cả công trường")
    ly_do: str


def ngung_viec_json(x: NgayNgungViec, ten_to: str | None, nguoi: User | None, tz) -> dict:
    return {"id": x.id, "ngay": x.ngay.isoformat(), "team_id": x.team_id, "ten_to": ten_to, "ly_do": x.ly_do,
            "nguoi_tao": (nguoi.full_name or nguoi.username) if nguoi is not None else None, "tao_luc": _iso(x.tao_luc, tz)}


@router.get("/ngay-ngung-viec", tags=["ngung viec"])
def list_stop_days(request: Request, thang: str | None = Query(None, description="YYYY-MM, mặc định tháng này"),
                   db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM, CAU_HINH))):
    """Tổ trưởng: ngày của cả công trường và của tổ mình."""
    nam, th = _month(thang, request)
    quan_ly_ca.kiem_tra_nam(nam)
    X, to, tz = NgayNgungViec, pham_vi_to(user), _tz(request)
    q = select(X, Team.name, User).outerjoin(Team, X.team_id == Team.id).outerjoin(User, X.nguoi_tao == User.id).where(
        X.ngay.between(date(nam, th, 1), date(nam, th, calendar.monthrange(nam, th)[1])))
    if to is not None:
        q = q.where(or_(X.team_id.is_(None), X.team_id == to))
    return {"thang": f"{nam:04d}-{th:02d}", "ds": [ngung_viec_json(*r, tz) for r in db.execute(q.order_by(X.ngay, X.id))]}


@router.post("/ngay-ngung-viec", status_code=201, tags=["ngung viec"])
def add_stop_day(body: NgungViecIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Ngày ngừng việc của cả công trường hoặc một tổ (mưa bão, chờ vật tư): người không đi làm không tính vắng, ngày công 0."""
    team = _get(db, Team, body.team_id, "tổ đội") if body.team_id is not None else None
    x = quan_ly_ca.them_ngay_ngung_viec(db, body.ngay, body.ly_do, user, team)
    return ngung_viec_json(x, team.name if team is not None else None, user, _tz(request))


@router.delete("/ngay-ngung-viec/{ngung_viec_id}", tags=["ngung viec"])
def delete_stop_day(ngung_viec_id: int, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    quan_ly_ca.xoa_ngay_ngung_viec(db, _get(db, NgayNgungViec, ngung_viec_id, "ngày ngừng việc"), user)
    return {"ok": True}
