"""API JSON /api/... (DE_TAI.md muc 12, F2). Moi API tru /api/dang-nhap, /api/dang-xuat deu can dang nhap (cookie phien).
Thu bang trang /docs (dang nhap o /login truoc). Gio tra ve theo gio Viet Nam (ISO 8601, +07:00).
Loi nghiep vu (chua dong y, thieu ly do, anh khong dat...) -> 400 {"detail": "cau tieng Viet"} (xem main.py).

Phan quyen (DA2, app/quyen.py; DE_TAI_DO_AN.md muc 5): MOI duong dan co yeu_cau(<ma quyen>) (test Q1 kiem tra);
khong co quyen -> 403 {"detail": "Bạn không có quyền ..."}. To truong: danh sach chi gom cong nhan to minh, mo cong nhan
/ ngay cong / luot / phep cua to khac -> 403 "Công nhân này không thuộc tổ của bạn". Bao ve: chi luot hom nay.
"""
import re
from datetime import date, datetime, time
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.auth import authenticate, current_user, login_session
from app.db import get_db, utcnow
from app.config import mask_source
from app.models import DANG_LAM, Attendance, AttendanceSegment, FaceSample, Gate, NhatKyChamCong, NhatKyHeThong, Phep, \
    PpeCheck, Shift, Team, User, Worker
from app.quyen import (BAO_CAO, CAU_HINH, CHAM_CONG_SUA, CHAM_CONG_XEM, CHUNG_CHI_XEM, CONG_NHAN_SUA, CONG_NHAN_XEM,
                       DANG_NHAP, DIEU_KIEN_XEM, LUOT_DANH_GIA, LUOT_HOM_NAY, MAN_HINH_CONG, MAU_MAT, NHAT_KY_HE_THONG,
                       PHEP_DE_NGHI, PHEP_DUYET, SUC_KHOE, TAI_KHOAN, VAI_TRO, co_quyen, kiem_tra, kiem_tra_cong_nhan,
                       pham_vi_to, quyen_cua, ten_vai_tro, to_duoc_xem, vai_tro, yeu_cau)
from app.services import bao_cao, bao_ho, cham_cong, cong_nhan, dieu_kien, phep, quan_ly_ca, tai_khoan
from app.services.ca import LichCa, chu_gio_ca
from app.services.luot import anh_trung_luot
from app.services.tinh_cong import LOAI_PHEP, THU
from app.services.dang_ky_mat import CAMERA, NOI_DUNG_DONG_Y, UPLOAD, DangKyMatError
from src.zone.zone import zone_to_pixels

public = APIRouter(prefix="/api", tags=["dang nhap"])
router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

KET_QUA = Literal["DAT", "KHONG_DAT", "KHONG_XAC_DINH", "NHIEU_NGUOI", "KHONG_CO_NGUOI", "KHONG_KIEM_TRA"]
HANH_DONG = Literal["ghi_vao", "ghi_ra", "khong_ghi", "bo_qua_trung"]
VAI_TRO_IN = Literal[tuple(VAI_TRO)]
CHI_HOM_NAY = "Bạn chỉ được xem lượt kiểm tra hôm nay"
LUOT_KHONG_THUOC_TO = "Lượt kiểm tra này không thuộc tổ của bạn"


# ---------- tien ich ----------
def _state(request: Request):
    return request.app.state


def _tz(request: Request):
    return cham_cong.mui_gio(request.app.state.settings["attendance"])


def _iso(t: datetime | None, tz) -> str | None:
    return t.astimezone(tz).isoformat(timespec="seconds") if t else None


def _get(db: Session, model, obj_id: int, name: str):
    obj = db.get(model, obj_id)
    if obj is None:
        raise HTTPException(404, f"Không có {name} id={obj_id}")
    return obj


def _worker(db: Session, worker_id: int, user: User) -> Worker:
    """Cong nhan theo id; to truong mo cong nhan to khac -> 403."""
    w = _get(db, Worker, worker_id, "công nhân")
    kiem_tra_cong_nhan(user, w)
    return w


def _worker_ngay(db: Session, worker_id: int, ngay: date, user: User, att_cfg: dict) -> Worker:
    """Nhu _worker, nhung to truong con mo duoc ngay ma cong nhan (nay da chuyen di) con o to minh (DA7 buoc 2)."""
    w, to = _get(db, Worker, worker_id, "công nhân"), pham_vi_to(user)
    if to is None or LichCa(db, att_cfg, ngay, ngay, [w.id]).to_id(w, ngay) != to:
        kiem_tra_cong_nhan(user, w)
    return w


def _hom_nay(request: Request) -> date:
    return cham_cong.ngay_cong(utcnow(), _tz(request))


def toi_json(u: User) -> dict:
    """Nguoi dang dang nhap (/api/toi, /api/dang-nhap): vai tro, ten vai tro, danh sach ma quyen, to (to truong)."""
    vt = vai_tro(u)
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "role": u.role, "vai_tro": vt,
            "ten_vai_tro": ten_vai_tro(vt), "quyen": sorted(quyen_cua(u)),
            "to": {"id": u.team.id, "ten": u.team.name} if u.team is not None and pham_vi_to(u) is not None else None,
            "phai_doi_mat_khau": bool(u.phai_doi_mat_khau)}


def worker_json(w: Worker, tz, so_mau: int | None = None, xem_suc_khoe: bool = False) -> dict:
    """DA3 them: ngay_sinh, nhom_huan_luyen, nha thau (qua to doi); kham_6_thang chi tra cho nguoi xem duoc suc khoe
    (co nay goi y nghe doc hai / khuyet tat / tuoi: du lieu nhay cam), nguoi khac nhan null."""
    vao_lam = cham_cong.khoang_lam_viec(w, tz)[0]
    nt = w.team.nha_thau if w.team else None
    return {"id": w.id, "code": w.code, "full_name": w.full_name, "phone": w.phone, "trade": w.trade,
            "team_id": w.team_id, "team_name": w.team.name if w.team else None, "status": w.status,
            "consent_at": _iso(w.consent_at, tz), "consent_by": w.consent_by,
            "consent_by_name": (w.consent_user.full_name or w.consent_user.username) if w.consent_user else None,
            "created_at": _iso(w.created_at, tz), "so_mau": so_mau,
            "ngay_vao_lam": vao_lam.isoformat() if vao_lam else None,
            "ngay_nghi_viec": w.ngay_nghi_viec.isoformat() if w.ngay_nghi_viec else None,
            "ngay_sinh": w.ngay_sinh.isoformat() if w.ngay_sinh else None, "nhom_huan_luyen": w.nhom_huan_luyen,
            "kham_6_thang": bool(w.kham_6_thang) if xem_suc_khoe else None,
            "nha_thau_id": nt.id if nt else None, "ten_nha_thau": nt.ten if nt else None}


def _ca_cua_to(db: Session, cac_to: list[Team]) -> dict[int, Shift]:
    """Ca mac dinh cua cac to, doc mot lan (teams.ca_mac_dinh_id khong co relationship)."""
    ids = {t.ca_mac_dinh_id for t in cac_to} - {None}
    return {s.id: s for s in db.scalars(select(Shift).where(Shift.id.in_(ids)))} if ids else {}


def team_json(t: Team, so_cong_nhan: int | None = None, cac_ca: dict[int, Shift] | None = None) -> dict:
    """DA7: ca mac dinh cua to; null = theo ca chung. cac_ca: _ca_cua_to."""
    ca = (cac_ca or {}).get(t.ca_mac_dinh_id)
    return {"id": t.id, "name": t.name, "contractor": t.contractor, "leader_name": t.leader_name,
            "so_cong_nhan": so_cong_nhan, "nha_thau_id": t.nha_thau_id,
            "ten_nha_thau": t.nha_thau.ten if t.nha_thau else None,
            "ca_mac_dinh_id": t.ca_mac_dinh_id, "ten_ca_mac_dinh": ca.name if ca is not None else None,
            "gio_ca_mac_dinh": chu_gio_ca(ca.start_time, ca.end_time) if ca is not None else None}


def sample_json(s: FaceSample, tz, phien_ban: str | None = None) -> dict:
    """phien_ban: mo hinh dang dung -> them co mo_hinh_cu (mau cua mo hinh khac, khong dung de so khop).
    KHONG tra vector."""
    return {"id": s.id, "worker_id": s.worker_id, "quality": round(s.quality, 3), "source": s.source,
            "created_at": _iso(s.created_at, tz), "anh": f"/api/mau-mat/{s.id}/anh",
            "mo_hinh_cu": phien_ban is not None and s.model_version != phien_ban,
            "diem_that": None if s.spoof_score is None else round(s.spoof_score, 3),
            "do_net": None if s.do_net is None else round(s.do_net, 1)}


def check_json(c: PpeCheck, tz, anh_trung: dict[int, tuple[int, datetime]] | None = None) -> dict:
    """anh_trung (luot.anh_trung_luot): luot khong co anh vi trung mot luot vua co anh -> anh_trung_luot {id, gio} cua luot do."""
    trung = (anh_trung or {}).get(c.id)
    return {"id": c.id, "thoi_diem": _iso(c.checked_at, tz), "gio": cham_cong.gio_phut(c.checked_at, tz),
            "cong_id": c.gate_id,
            "cong_nhan": None if c.worker is None else {"id": c.worker.id, "ma": c.worker.code, "ten": c.worker.full_name},
            "trang_thai_mat": c.face_status, "diem": c.face_score, "ket_qua": c.result, "thieu": c.missing,
            "ty_le_co_mat": c.presence_ratio, "ly_do": c.reason, "thoi_gian_ms": c.duration_ms, "huong": c.direction,
            "hanh_dong": c.action, "ly_do_ghi": c.action_reason, "anh": f"/api/luot/{c.id}/anh" if c.image_path else None,
            "anh_trung_luot": {"id": trung[0], "gio": cham_cong.gio_phut(trung[1], tz)} if trung is not None else None,
            "danh_gia": c.review_status, "chi_tiet": c.detail}


def attendance_json(a: Attendance, tz) -> dict:
    return {"id": a.id, "worker_id": a.worker_id, "ngay": a.work_date.isoformat(), "shift_id": a.shift_id,
            "gio_vao": _iso(a.check_in, tz), "gio_ra": _iso(a.check_out, tz), "ppe_check_id": a.ppe_check_id,
            "di_muon_phut": a.late_minutes, "ve_som_phut": a.early_leave_minutes, "so_phut_lam": a.worked_minutes,
            "phut_lam_dem": a.phut_lam_dem, "trang_thai": a.status, "ghi_chu": a.note,
            "updated_by": a.updated_by, "updated_at": _iso(a.updated_at, tz),
            "so_lan_ra_ngoai": a.so_lan_ra_ngoai, "phut_ra_ngoai": a.phut_ra_ngoai, "phut_cong_tac": a.phut_cong_tac,
            "phien": [bao_cao.phien_json(s, tz, a.work_date) for s in sorted(a.segments, key=lambda s: s.vao_at)]}


def nhat_ky_json(n: NhatKyChamCong, tz) -> dict:
    return {"id": n.id, "worker_id": n.worker_id, "ngay": n.ngay.isoformat(), "attendance_id": n.attendance_id,
            "segment_id": n.segment_id, "phep_id": n.phep_id, "hanh_dong": n.hanh_dong, "gia_tri_cu": n.gia_tri_cu,
            "gia_tri_moi": n.gia_tri_moi, "ly_do": n.ly_do, "user_id": n.user_id,
            "nguoi_sua": (n.user.full_name or n.user.username) if n.user else None, "thoi_diem": _iso(n.thoi_diem, tz)}


def _phien_ban(request: Request) -> str:
    """Phien ban mo hinh nhan dang dang dung (face.recognizer): so mau chi tinh mau cua mo hinh nay."""
    return _state(request).nhan_dien.phien_ban


def _sample_count(db: Session, worker_id: int, phien_ban: str) -> int:
    return db.scalar(select(func.count(FaceSample.id)).where(FaceSample.worker_id == worker_id,
                                                             FaceSample.model_version == phien_ban)) or 0


# ---------- dang nhap ----------
class LoginIn(BaseModel):
    username: str
    password: str


@public.post("/dang-nhap")
def api_login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = authenticate(db, body.username, body.password)
    if user is None:
        raise HTTPException(401, "Sai tên đăng nhập hoặc mật khẩu")
    login_session(request, user)
    return toi_json(user)


@public.post("/dang-xuat")
def api_logout(request: Request):
    request.session.clear()
    return {"ok": True}


@router.get("/toi", tags=["dang nhap"])
def me(user: User = Depends(DANG_NHAP)):
    """Người đang đăng nhập: vai trò, danh sách mã quyền, tổ (tổ trưởng), có phải đổi mật khẩu không."""
    return toi_json(user)


class DoiMatKhauIn(BaseModel):
    mat_khau_cu: str = Field(max_length=200)
    mat_khau_moi: str = Field(max_length=200, description="Tối thiểu 8 ký tự, khác mật khẩu cũ")


@router.post("/toi/doi-mat-khau", tags=["dang nhap"])
def change_my_password(body: DoiMatKhauIn, db: Session = Depends(get_db), user: User = Depends(DANG_NHAP)):
    """Tự đổi mật khẩu (bắt buộc sau khi quản trị tạo tài khoản hoặc đặt lại mật khẩu)."""
    tai_khoan.doi_mat_khau(db, user, body.mat_khau_cu, body.mat_khau_moi)
    return toi_json(user)


@router.get("/cau-hinh-web", tags=["dang nhap"], dependencies=[Depends(DANG_NHAP)])
def web_config(request: Request):
    """Tham số cho giao diện web (React) lấy từ settings.yaml (giao diện Jinja2 cũ nhận qua template), và ngày hôm nay
    theo giờ Việt Nam (không phụ thuộc giờ máy của trình duyệt)."""
    s = _state(request).settings
    return {"ngay_hom_nay": cham_cong.ngay_cong(utcnow(), _tz(request)).isoformat(),
            "mui_gio": s["attendance"]["timezone"],
            "mau_toi_thieu": s["face"]["min_samples"], "mau_toi_da": s["face"]["max_samples"],
            "giay_hien_ket_qua": s["web"]["gate_result_seconds"],
            "so_dong_trang": s["web"]["page_size"], "so_dong_toi_da": s["web"]["max_page_size"],
            "tai_len_toi_da_mb": s["web"]["max_upload_mb"],
            "nguong_giai_trinh_phut": s["attendance"]["nguong_can_giai_trinh_phut"],
            "vang_xet_toi_da_ngay": s["attendance"]["vang_xet_toi_da_ngay"],
            # DA7: ngay cong = 1 tu bao nhieu phan cua ca; may phut cuoi ca cong khong tu ghi gio vao (0 = tat)
            "nguong_ngay_cong": s["attendance"]["nguong_ngay_cong"],
            "khong_vao_cuoi_ca_phut": s["attendance"]["khong_vao_cuoi_ca_phut"],
            # DA1: che do cong (khuon_mat_bao_ho / chi_khuon_mat) va so mau "du" khi dang ky
            "che_do_cong": s["gate"].get("che_do", "khuon_mat_bao_ho"),
            "mau_dang_ky_toi_thieu": (s.get("dang_ky_mat") or {}).get("so_mau_toi_thieu", s["face"]["min_samples"]),
            # DA3: dieu kien vao lam (canh_bao | chan), so ngay bao truoc, co xet kham / hop dong khong
            "dieu_kien": {k: (s.get("dieu_kien") or {}).get(k) for k in ("che_do", "bao_truoc_ngay",
                                                                         "bat_buoc_kham_suc_khoe", "bat_buoc_hop_dong")},
            # DA3 muc 5: co cap phat do bao ho (tat -> giao dien an tab Do bao ho)
            "cap_phat_bao_ho": {"bat": bao_ho.cau_hinh(s) is not None}}


# ---------- cong nhan ----------
class WorkerIn(BaseModel):
    code: str = Field(min_length=1, max_length=20, examples=["CN001"])
    full_name: str = Field(min_length=1, max_length=100, examples=["Nguyễn Văn An"])
    phone: str | None = Field(None, max_length=20)
    trade: str | None = Field(None, max_length=50, examples=["Thợ xây"])
    team_id: int | None = None
    ngay_vao_lam: date | None = Field(None, description="YYYY-MM-DD; bỏ trống = hôm nay")
    ngay_sinh: date | None = None
    nhom_huan_luyen: int | None = Field(None, description="Nhóm huấn luyện ATVSLĐ 1–6 (NĐ 44/2016), mặc định 4")
    kham_6_thang: bool | None = Field(None, description="Khám sức khoẻ 6 tháng một lần (nhân sự đặt)")


class WorkerPatch(BaseModel):
    code: str | None = Field(None, min_length=1, max_length=20)
    full_name: str | None = Field(None, min_length=1, max_length=100)
    phone: str | None = Field(None, max_length=20)
    trade: str | None = Field(None, max_length=50)
    team_id: int | None = None
    ngay_vao_lam: date | None = None
    ngay_sinh: date | None = None
    nhom_huan_luyen: int | None = None
    kham_6_thang: bool | None = None
    chuyen_to_tu_ngay: date | None = Field(None, description="DA7: ngày đầu ở tổ mới, chỉ dùng khi team_id đổi; bỏ trống = hôm nay")


class ConsentIn(BaseModel):
    dong_y: bool = Field(description="Ô xác nhận: công nhân đồng ý (xem GET /api/dong-y/noi-dung)")


@router.get("/cong-nhan", tags=["cong nhan"])
def list_workers(request: Request, q: str | None = Query(None, description="Tìm theo mã, họ tên, số điện thoại"),
                 to_doi: int | None = None, trang_thai: Literal["dang_lam", "nghi_viec"] | None = None,
                 dieu_kien_mau: Literal["xanh", "vang", "do"] | None = Query(None, alias="dieu_kien",
                                                                            description="Lọc theo điều kiện hôm nay"),
                 nha_thau: int | None = Query(None, description="id nhà thầu (qua tổ đội)"),
                 db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_XEM))):
    """DA3: mỗi công nhân đang làm có thêm dieu_kien {mau, ly_do} hôm nay (người không có quyền xem sức khoẻ: lý do
    sức khoẻ ở dạng chung "Hồ sơ sức khoẻ cần cập nhật"); người đã nghỉ việc: null."""
    to_doi = to_duoc_xem(user, to_doi)
    counts = (select(FaceSample.worker_id, func.count(FaceSample.id).label("n"))
              .where(FaceSample.model_version == _phien_ban(request)).group_by(FaceSample.worker_id).subquery())
    stmt = select(Worker, func.coalesce(counts.c.n, 0)).outerjoin(counts, counts.c.worker_id == Worker.id)
    if q and q.strip():
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Worker.code.ilike(like), Worker.full_name.ilike(like), Worker.phone.ilike(like)))
    if to_doi is not None:
        stmt = stmt.where(Worker.team_id == to_doi)
    if trang_thai:
        stmt = stmt.where(Worker.status == trang_thai)
    if nha_thau is not None:
        stmt = stmt.where(Worker.team_id.in_(select(Team.id).where(Team.nha_thau_id == nha_thau)))
    rows = db.execute(stmt.order_by(Worker.code)).all()
    tz, xem_sk = _tz(request), co_quyen(user, SUC_KHOE)
    dks = dieu_kien.danh_gia_nhieu(db, [w.id for w, _ in rows if w.status == DANG_LAM], _hom_nay(request),
                                   _state(request).settings.get("dieu_kien") or {}) if co_quyen(user, DIEU_KIEN_XEM) else {}
    if dieu_kien_mau:
        rows = [(w, n) for w, n in rows if w.id in dks and dks[w.id].mau == dieu_kien_mau]
    return {"tong": len(rows), "ds": [{**worker_json(w, tz, n, xem_sk),
                                       "dieu_kien": dieu_kien.dieu_kien_json(dks[w.id], xem_sk) if w.id in dks else None}
                                      for w, n in rows]}


@router.post("/cong-nhan", status_code=201, tags=["cong nhan"], dependencies=[Depends(yeu_cau(CONG_NHAN_SUA))])
def create_worker(body: WorkerIn, request: Request, db: Session = Depends(get_db)):
    data = body.model_dump()
    data["ngay_vao_lam"] = data["ngay_vao_lam"] or cham_cong.ngay_cong(utcnow(), _tz(request))
    w = cong_nhan.tao_cong_nhan(db, data)
    return worker_json(w, _tz(request), 0, True)


@router.get("/cong-nhan/{worker_id}", tags=["cong nhan"])
def get_worker(worker_id: int, request: Request, db: Session = Depends(get_db),
               user: User = Depends(yeu_cau(CONG_NHAN_XEM))):
    """DA7: ca_hom_nay {id, name, start_time, end_time, qua_dem, nguon: phan_ca | to | ca_chung | gio_cong}; null = hôm nay ngoài thời gian
    làm việc."""
    w = _worker(db, worker_id, user)
    return {**worker_json(w, _tz(request), _sample_count(db, w.id, _phien_ban(request)), co_quyen(user, SUC_KHOE)),
            "ca_hom_nay": bao_cao.ca_hom_nay(db, w, _state(request).settings["attendance"], utcnow())}


@router.patch("/cong-nhan/{worker_id}", tags=["cong nhan"])
def update_worker(worker_id: int, body: WorkerPatch, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    """DA3: đổi nhóm huấn luyện / khám 6 tháng -> điều kiện vào làm tính lại, ghi nhật ký hệ thống. Đặt "khám 6
    tháng" cần quyền xem sức khoẻ. DA7: đổi tổ tính từ chuyen_to_tu_ngay (mặc định hôm nay), các ngày trước vẫn thuộc tổ cũ."""
    data = body.model_dump(exclude_unset=True)
    tu_ngay = data.pop("chuyen_to_tu_ngay", None)
    if "kham_6_thang" in data and not co_quyen(user, SUC_KHOE):
        raise HTTPException(403, "Bạn không có quyền xem, sửa chi tiết khám sức khoẻ (dữ liệu sức khoẻ)")
    w = cong_nhan.sua_cong_nhan(db, _get(db, Worker, worker_id, "công nhân"), data, user, _state(request).settings["attendance"], tu_ngay)
    return worker_json(w, _tz(request), _sample_count(db, w.id, _phien_ban(request)), co_quyen(user, SUC_KHOE))


@router.post("/cong-nhan/{worker_id}/nghi-viec", tags=["cong nhan"])
def worker_quit(worker_id: int, request: Request, db: Session = Depends(get_db),
                user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    """Cho nghỉ việc: lưu ngày nghỉ việc, đóng phiên đang mở (nếu có) tại lúc này, không còn được nhận diện,
    XOÁ toàn bộ mẫu khuôn mặt (vector + ảnh)."""
    w = _get(db, Worker, worker_id, "công nhân")
    n = cong_nhan.cho_nghi_viec(db, w, _state(request).dang_ky, user)
    return {"cong_nhan": worker_json(w, _tz(request), 0), "so_mau_da_xoa": n}


@router.post("/cong-nhan/{worker_id}/di-lam-lai", tags=["cong nhan"], dependencies=[Depends(yeu_cau(CONG_NHAN_SUA))])
def worker_rejoin(worker_id: int, request: Request, db: Session = Depends(get_db)):
    """Nhận lại công nhân đã nghỉ: phải ghi nhận đồng ý và đăng ký khuôn mặt lại."""
    w = cong_nhan.di_lam_lai(db, _get(db, Worker, worker_id, "công nhân"), _state(request).dang_ky)
    return worker_json(w, _tz(request), 0)


@router.get("/cong-nhan/{worker_id}/bang-cong", tags=["cong nhan"])
def worker_recent_attendance(worker_id: int, request: Request, so_ngay: int = Query(14, ge=1, le=366),
                             db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM))):
    """Bảng công các ngày gần đây của 1 công nhân (mới nhất trước)."""
    w = _worker(db, worker_id, user)
    return {"ds": bao_cao.bang_cong_gan_day(db, w, _state(request).settings["attendance"], utcnow(), so_ngay)}


@router.get("/dong-y/noi-dung", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def consent_text():
    return {"noi_dung": NOI_DUNG_DONG_Y}


@router.post("/cong-nhan/{worker_id}/dong-y", tags=["mau mat"])
def record_consent(worker_id: int, body: ConsentIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(MAU_MAT))):
    """Ghi nhận đồng ý đăng ký khuôn mặt (lưu thời điểm và người thực hiện). Bắt buộc trước khi thêm mẫu."""
    if not body.dong_y:
        raise HTTPException(400, "Phải tích ô đồng ý mới ghi nhận được")
    w = _state(request).dang_ky.ghi_nhan_dong_y(db, _get(db, Worker, worker_id, "công nhân"), user)
    return worker_json(w, _tz(request), _sample_count(db, w.id, _phien_ban(request)))


# ---------- to doi ----------
class TeamIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    contractor: str | None = Field(None, max_length=100)
    leader_name: str | None = Field(None, max_length=100)
    nha_thau_id: int | None = Field(None, description="DA3: nhà thầu (ghi đè contractor bằng tên nhà thầu)")


class TeamPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    contractor: str | None = Field(None, max_length=100)
    leader_name: str | None = Field(None, max_length=100)
    nha_thau_id: int | None = Field(None, description="DA3: null = bỏ nhà thầu")


@router.get("/to-doi", tags=["to doi"])
def list_teams(db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_XEM))):
    """Tổ trưởng: chỉ tổ của mình."""
    counts = dict(db.execute(select(Worker.team_id, func.count(Worker.id)).where(Worker.status == DANG_LAM)
                             .group_by(Worker.team_id)).all())
    q, to = select(Team).order_by(Team.name), pham_vi_to(user)
    if to is not None:
        q = q.where(Team.id == to)
    cac_to = db.scalars(q).all()
    cac_ca = _ca_cua_to(db, cac_to)
    return {"ds": [team_json(t, counts.get(t.id, 0), cac_ca) for t in cac_to]}


@router.post("/to-doi", status_code=201, tags=["to doi"], dependencies=[Depends(yeu_cau(CONG_NHAN_SUA))])
def create_team(body: TeamIn, db: Session = Depends(get_db)):
    return team_json(cong_nhan.tao_to_doi(db, body.model_dump()), 0)


@router.patch("/to-doi/{team_id}", tags=["to doi"], dependencies=[Depends(yeu_cau(CONG_NHAN_SUA))])
def update_team(team_id: int, body: TeamPatch, db: Session = Depends(get_db)):
    t = cong_nhan.sua_to_doi(db, _get(db, Team, team_id, "tổ đội"), body.model_dump(exclude_unset=True))
    return team_json(t, cac_ca=_ca_cua_to(db, [t]))


# ---------- mau khuon mat ----------
def _samples_json(db: Session, w: Worker, request: Request) -> dict:
    """so_mau / du_mau: mau cua mo hinh dang dung (nhan dien can >= face.min_samples); du_mau_dang_ky: dat
    dang_ky_mat.so_mau_toi_thieu (giao dien nhac bo sung); so_mau_cu: mau cua mo hinh khac (tao lai duoc tu anh mau)."""
    st, tz, pb = _state(request), _tz(request), _phien_ban(request)
    face_cfg = st.settings["face"]
    samples = db.scalars(select(FaceSample).where(FaceSample.worker_id == w.id).order_by(FaceSample.id)).all()
    moi = [s for s in samples if s.model_version == pb]
    dk = st.settings.get("dang_ky_mat", {}).get("so_mau_toi_thieu", face_cfg["min_samples"])
    return {"worker_id": w.id, "so_mau": len(moi), "toi_thieu": face_cfg["min_samples"],
            "toi_da": face_cfg["max_samples"], "du_mau": len(moi) >= face_cfg["min_samples"],
            "toi_thieu_dang_ky": dk, "du_mau_dang_ky": len(moi) >= dk, "so_mau_cu": len(samples) - len(moi),
            "da_dong_y": w.consent_at is not None, "ds": [sample_json(s, tz, pb) for s in samples]}


@router.get("/cong-nhan/{worker_id}/mau-mat", tags=["mau mat"])
def list_samples(worker_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(MAU_MAT))):
    """Ảnh mẫu, điểm "thật" (chống giả mạo), độ nét: dữ liệu sinh trắc, chỉ quản trị và nhân sự (DA2)."""
    return _samples_json(db, _worker(db, worker_id, user), request)


@router.post("/cong-nhan/{worker_id}/mau-mat/chup", status_code=201, tags=["mau mat"],
             dependencies=[Depends(yeu_cau(MAU_MAT))])
def capture_sample(worker_id: int, request: Request, db: Session = Depends(get_db)):
    """Chụp 1 mẫu từ khung hình hiện tại của camera cổng (cần đúng 1 khuôn mặt đủ lớn, rõ)."""
    st = _state(request)
    w = _get(db, Worker, worker_id, "công nhân")
    st.dang_ky.kiem_tra(db, w)  # chua dong y / du mau: bao ngay, khong can chup
    frame = st.gate.latest_frame()
    if frame is None:
        raise HTTPException(503, "Camera cổng chưa chạy, chưa chụp được (xem GET /api/cong/trang-thai)")
    s = st.dang_ky.them_mau(db, w, frame, CAMERA)
    return {"mau": sample_json(s, _tz(request)), "so_mau": _sample_count(db, w.id, _phien_ban(request))}


@router.post("/cong-nhan/{worker_id}/mau-mat/tai-len", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def upload_samples(worker_id: int, request: Request, files: list[UploadFile] = File(..., description="Một hoặc nhiều ảnh"),
                   db: Session = Depends(get_db)):
    """Tải ảnh lên (nhiều ảnh). Mỗi ảnh cần đúng 1 khuôn mặt. Chỉ lưu vector + ảnh mặt 112×112, KHÔNG lưu ảnh gốc."""
    st = _state(request)
    w = _get(db, Worker, worker_id, "công nhân")
    st.dang_ky.kiem_tra(db, w)
    max_bytes = int(st.settings["web"]["max_upload_mb"] * 1024 * 1024)
    tz, results = _tz(request), []
    for f in files:
        data = f.file.read(max_bytes + 1)
        try:
            if len(data) > max_bytes:
                raise DangKyMatError(f"Ảnh lớn hơn {st.settings['web']['max_upload_mb']} MB")
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
            s = st.dang_ky.them_mau(db, w, image, UPLOAD)
            results.append({"ten": f.filename, "ok": True, "ly_do": None, "mau": sample_json(s, tz)})
        except DangKyMatError as e:
            results.append({"ten": f.filename, "ok": False, "ly_do": str(e), "mau": None})
        finally:
            del data  # anh goc chi nam trong bo nho, khong ghi ra dia
    return {"ket_qua": results, "so_mau": _sample_count(db, w.id, _phien_ban(request))}


@router.post("/cong-nhan/{worker_id}/mau-mat/tao-lai", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def regenerate_samples(worker_id: int, request: Request, db: Session = Depends(get_db)):
    """Tạo mẫu cho mô hình nhận dạng đang dùng từ ảnh mặt 112×112 của các mẫu mô hình cũ (giữ mẫu cũ; chạy lại không
    tạo trùng)."""
    w = _get(db, Worker, worker_id, "công nhân")
    kq = _state(request).dang_ky.tao_lai_tu_anh_mau(db, w)
    return {"tao": kq.tao, "da_co": kq.da_co, "loi": kq.loi, "so_mau": _sample_count(db, w.id, _phien_ban(request))}


@router.get("/mau-mat/{sample_id}/anh", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def sample_image(sample_id: int, request: Request, db: Session = Depends(get_db)):
    path = _state(request).dang_ky.thumb_file(_get(db, FaceSample, sample_id, "mẫu khuôn mặt"))
    if not path.is_file():
        raise HTTPException(404, "Không thấy file ảnh mẫu")
    return FileResponse(path, media_type="image/jpeg")


@router.delete("/mau-mat/{sample_id}", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def delete_sample(sample_id: int, request: Request, db: Session = Depends(get_db)):
    s = _get(db, FaceSample, sample_id, "mẫu khuôn mặt")
    worker_id = s.worker_id
    _state(request).dang_ky.xoa_mau(db, s)
    return {"ok": True, "so_mau": _sample_count(db, worker_id, _phien_ban(request))}


@router.delete("/cong-nhan/{worker_id}/mau-mat", tags=["mau mat"], dependencies=[Depends(yeu_cau(MAU_MAT))])
def delete_all_samples(worker_id: int, request: Request, db: Session = Depends(get_db)):
    """Xoá dữ liệu khuôn mặt (toàn bộ vector + ảnh mẫu) của 1 công nhân."""
    n = _state(request).dang_ky.xoa_tat_ca(db, _get(db, Worker, worker_id, "công nhân"))
    return {"so_mau_da_xoa": n}


# ---------- luot kiem tra ----------
def _check(db: Session, check_id: int, user: User, request: Request) -> PpeCheck:
    """Luot theo id, kiem pham vi: chi co quyen xem luot hom nay (bao ve) -> luot ngay khac 403; to truong -> luot cua
    cong nhan to minh (luot khong nhan ra ai: 403)."""
    c = _get(db, PpeCheck, check_id, "lượt kiểm tra")
    if not co_quyen(user, CHAM_CONG_XEM) and cham_cong.ngay_cong(c.checked_at, _tz(request)) != _hom_nay(request):
        raise HTTPException(403, CHI_HOM_NAY)
    to = pham_vi_to(user)
    if to is not None and (c.worker is None or c.worker.team_id != to):
        raise HTTPException(403, LUOT_KHONG_THUOC_TO)
    return c


@router.get("/luot", tags=["luot kiem tra"])
def list_checks(request: Request, ngay: date | None = Query(None, description="YYYY-MM-DD, giờ Việt Nam"),
                cong_nhan_id: int | None = None, ket_qua: KET_QUA | None = None, hanh_dong: HANH_DONG | None = None,
                trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                user: User = Depends(yeu_cau(CHAM_CONG_XEM, LUOT_HOM_NAY))):
    """Bảo vệ (chỉ quyền xem lượt hôm nay): không gửi ngày = hôm nay, ngày khác -> 403. Tổ trưởng: lượt của công nhân
    tổ mình."""
    st, tz = _state(request), _tz(request)
    if not co_quyen(user, CHAM_CONG_XEM):
        if ngay is None:
            ngay = _hom_nay(request)
        elif ngay != _hom_nay(request):
            raise HTTPException(403, CHI_HOM_NAY)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    stmt = select(PpeCheck)
    to = pham_vi_to(user)
    if to is not None:
        stmt = stmt.where(PpeCheck.worker_id.in_(select(Worker.id).where(Worker.team_id == to)))
    if ngay is not None:
        start, end = cham_cong.khoang_ngay(ngay, tz)
        stmt = stmt.where(PpeCheck.checked_at >= start, PpeCheck.checked_at < end)
    if cong_nhan_id is not None:
        stmt = stmt.where(PpeCheck.worker_id == cong_nhan_id)
    if ket_qua:
        stmt = stmt.where(PpeCheck.result == ket_qua)
    if hanh_dong:
        stmt = stmt.where(PpeCheck.action == hanh_dong)
    tong = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.options(selectinload(PpeCheck.worker)).order_by(PpeCheck.checked_at.desc(), PpeCheck.id.desc())
                      .offset((trang - 1) * so_dong).limit(so_dong)).all()
    return {"tong": tong, "trang": trang, "so_dong": so_dong, "so_trang": (tong + so_dong - 1) // so_dong,
            "ds": _cac_luot_json(db, rows, tz)}


def _cac_luot_json(db: Session, rows: list[PpeCheck], tz) -> list[dict]:
    trung = anh_trung_luot(db, rows)
    return [check_json(c, tz, trung) for c in rows]


@router.get("/luot/{check_id}", tags=["luot kiem tra"])
def get_check(check_id: int, request: Request, db: Session = Depends(get_db),
              user: User = Depends(yeu_cau(CHAM_CONG_XEM, LUOT_HOM_NAY))):
    """anh_trung_luot {id, gio}: lượt này không có ảnh vì cùng người, cùng lý do vừa có ảnh ở lượt đó trong 10 phút (DA7)."""
    return _cac_luot_json(db, [_check(db, check_id, user, request)], _tz(request))[0]


class ReviewIn(BaseModel):
    danh_gia: Literal["dung", "bao_nham"] | None = Field(description="dung / bao_nham; null = bỏ đánh giá")


@router.patch("/luot/{check_id}/danh-gia", tags=["luot kiem tra"])
def review_check(check_id: int, body: ReviewIn, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(LUOT_DANH_GIA))):
    """Cán bộ xác nhận kết quả lượt kiểm tra đúng hay báo nhầm (số liệu để đánh giá hệ thống)."""
    c = _check(db, check_id, user, request)
    c.review_status = body.danh_gia
    db.commit()
    return _cac_luot_json(db, [c], _tz(request))[0]


@router.get("/luot/{check_id}/anh", tags=["luot kiem tra"])
def check_image(check_id: int, request: Request, db: Session = Depends(get_db),
                user: User = Depends(yeu_cau(CHAM_CONG_XEM, LUOT_HOM_NAY))):
    c = _check(db, check_id, user, request)
    path = _state(request).image_dir / c.image_path if c.image_path else None
    if path is None or not path.is_file():
        raise HTTPException(404, "Lượt này không có ảnh")
    return FileResponse(path, media_type="image/jpeg")


# ---------- cham cong ----------
class ManualIn(BaseModel):
    worker_id: int
    ngay: date = Field(description="YYYY-MM-DD")
    gio_vao: time | None = Field(None, description="HH:MM giờ Việt Nam", examples=["07:00"])
    gio_ra: time | None = Field(None, description="HH:MM giờ Việt Nam", examples=["17:00"])
    ly_do: str = Field(description="Bắt buộc", examples=["Camera cổng hỏng, cán bộ xác nhận có mặt"])


@router.get("/bang-cong", tags=["cham cong"])
def daily_sheet(request: Request, ngay: date | None = Query(None, description="YYYY-MM-DD, mặc định hôm nay"),
                to_doi: int | None = None, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM))):
    att_cfg, now, to_doi = _state(request).settings["attendance"], utcnow(), to_duoc_xem(user, to_doi)
    ngay = ngay or cham_cong.ngay_cong(now, cham_cong.mui_gio(att_cfg))
    return {"ngay": ngay.isoformat(), "ds": bao_cao.bang_cong_ngay(db, ngay, att_cfg, now, to_doi)}


def _month(thang: str | None, request: Request) -> tuple[int, int]:
    if thang is None:
        today = cham_cong.ngay_cong(utcnow(), _tz(request))
        return today.year, today.month
    m = re.fullmatch(r"(\d{4})-(\d{2})", thang)
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise HTTPException(422, "Tháng phải có dạng YYYY-MM, vd 2026-10")
    return int(m.group(1)), int(m.group(2))


@router.get("/bang-cong/thang", tags=["cham cong"])
def monthly_sheet(request: Request, thang: str | None = Query(None, description="YYYY-MM, mặc định tháng này"),
                  to_doi: int | None = None, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM))):
    nam, th = _month(thang, request)
    to_doi = to_duoc_xem(user, to_doi)
    return bao_cao.bang_cong_thang(db, nam, th, _state(request).settings["attendance"], utcnow(), to_doi)


@router.get("/bang-cong/thang/excel", tags=["cham cong"])
def monthly_excel(request: Request, thang: str | None = Query(None, description="YYYY-MM"), to_doi: int | None = None,
                  db: Session = Depends(get_db), user: User = Depends(yeu_cau(BAO_CAO))):
    """Xuất bảng công tháng ra file Excel (.xlsx)."""
    nam, th = _month(thang, request)
    to_doi = to_duoc_xem(user, to_doi)
    data = bao_cao.bang_cong_thang(db, nam, th, _state(request).settings["attendance"], utcnow(), to_doi)
    return Response(bao_cao.excel_bang_cong_thang(data),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="bang_cong_{nam:04d}_{th:02d}.xlsx"'})


@router.post("/cham-cong-thu-cong", tags=["cham cong"])
def manual_attendance(body: ManualIn, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Thêm hoặc sửa giờ vào/ra CỦA NGÀY (giữ cho giao diện cũ). Ngày chưa có phiên: thêm 1 phiên; đã có: giờ vào sửa
    phiên đầu, giờ ra sửa (hoặc đóng) phiên cuối. Bắt buộc có lý do; mỗi thay đổi 1 dòng nhật ký."""
    w = _worker(db, body.worker_id, user)
    a = cham_cong.cham_thu_cong(db, w, body.ngay, body.gio_vao, body.gio_ra, body.ly_do, user,
                                _state(request).settings["attendance"])
    return attendance_json(a, _tz(request))


@router.get("/bang-cong/cong-nhan/{worker_id}/{ngay}", tags=["cham cong"])
def day_detail(worker_id: int, ngay: date, request: Request, db: Session = Depends(get_db),
               user: User = Depends(yeu_cau(CHAM_CONG_XEM))):
    """Bảng công 1 ngày của 1 công nhân: trạng thái, các phiên, các phép (đã duyệt; phép chờ duyệt ở phep_cho_duyet),
    nhật ký sửa. Tổ trưởng xem được công nhân tổ mình, và ngày mà công nhân đã chuyển đi còn ở tổ mình."""
    st, tz = _state(request), _tz(request)
    w = _worker_ngay(db, worker_id, ngay, user, st.settings["attendance"])
    row = bao_cao.chi_tiet_ngay(db, w, ngay, st.settings["attendance"], utcnow())
    logs = db.scalars(select(NhatKyChamCong).where(NhatKyChamCong.worker_id == w.id, NhatKyChamCong.ngay == ngay)
                      .order_by(NhatKyChamCong.thoi_diem, NhatKyChamCong.id)).all()
    return {**row, "nhat_ky": [nhat_ky_json(n, tz) for n in logs]}


@router.get("/bang-cong/{attendance_id}/nhat-ky", tags=["cham cong"])
def attendance_log(attendance_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(CHAM_CONG_XEM))):
    """Nhật ký mọi thao tác tay của 1 ngày công (giá trị cũ, mới, người sửa, lý do), cũ trước."""
    a = _get(db, Attendance, attendance_id, "dòng bảng công")
    kiem_tra_cong_nhan(user, a.worker)
    logs = db.scalars(select(NhatKyChamCong).where(or_(NhatKyChamCong.attendance_id == a.id, (
        NhatKyChamCong.worker_id == a.worker_id) & (NhatKyChamCong.ngay == a.work_date)))
                      .order_by(NhatKyChamCong.thoi_diem, NhatKyChamCong.id)).all()
    return {"attendance_id": a.id, "ds": [nhat_ky_json(n, _tz(request)) for n in logs]}


class SegmentIn(BaseModel):
    worker_id: int
    ngay: date = Field(description="YYYY-MM-DD (ngày công)")
    gio_vao: time = Field(description="HH:MM[:SS] giờ Việt Nam", examples=["07:00"])
    gio_ra: time | None = Field(None, description="bỏ trống = phiên đang mở", examples=["17:00"])
    ly_do: str = Field(description="Bắt buộc")


class SegmentPatch(BaseModel):
    gio_vao: time | None = None
    gio_ra: time | None = Field(None, description="nhập giờ ra cho phiên đang mở / thiếu giờ ra = đóng phiên")
    ly_do: str = Field(description="Bắt buộc")


class ReasonIn(BaseModel):
    ly_do: str = Field(description="Bắt buộc")


def _day_json(db: Session, a: Attendance, request: Request) -> dict:
    return bao_cao.chi_tiet_ngay(db, a.worker, a.work_date, _state(request).settings["attendance"], utcnow())


def _phien_va_ngay(db: Session, s: AttendanceSegment, request: Request) -> dict:
    return {"phien": bao_cao.phien_json(s, _tz(request), s.attendance.work_date), "ngay": _day_json(db, s.attendance, request)}


@router.post("/phien", status_code=201, tags=["cham cong"])
def add_segment(body: SegmentIn, request: Request, db: Session = Depends(get_db),
                user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Chấm tay: thêm 1 phiên. Từ chối: thời điểm chưa tới, giờ ra ≤ giờ vào, chồng lấn phiên khác, ngoài thời gian
    làm việc của công nhân, đã có phiên mở mà thêm phiên mở nữa."""
    w = _worker(db, body.worker_id, user)
    s = cham_cong.them_phien(db, w, body.ngay, body.gio_vao, body.gio_ra, body.ly_do, user,
                             _state(request).settings["attendance"])
    return _phien_va_ngay(db, s, request)


class ManySegmentsIn(BaseModel):
    worker_ids: list[int] = Field(description="1 đến 100 người")
    ngay: date = Field(description="YYYY-MM-DD (ngày công)")
    gio_vao: time | None = Field(None, description="Có: thêm một phiên cho từng người")
    gio_ra: time | None = Field(None, description="Có giờ vào: bỏ trống = phiên đang mở. Không có giờ vào: đóng phiên chưa có giờ ra")
    ly_do: str = Field(description="Bắt buộc")


@router.post("/phien/nhieu-nguoi", status_code=201, tags=["cham cong"])
def add_many_segments(body: ManySegmentsIn, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Chấm bù cùng một giờ cho nhiều người (DA7). Một người sai thì không ghi cho ai; câu lỗi nêu đủ mã và tên những người sai."""
    segs = cham_cong.cham_bu_nhieu_nguoi(db, body.worker_ids, body.ngay, body.gio_vao, body.gio_ra, body.ly_do, user,
                                         _state(request).settings["attendance"])
    return {"so_nguoi": len(segs)}


@router.patch("/phien/{segment_id}", tags=["cham cong"])
def edit_segment(segment_id: int, body: SegmentPatch, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Chấm tay: sửa giờ vào / giờ ra của 1 phiên (kể cả đóng phiên thiếu giờ ra). Mỗi thay đổi 1 dòng nhật ký."""
    s = cham_cong.sua_phien(db, _get(db, AttendanceSegment, segment_id, "phiên"), body.gio_vao, body.gio_ra,
                            body.ly_do, user, _state(request).settings["attendance"])
    return _phien_va_ngay(db, s, request)


@router.post("/phien/{segment_id}/huy", tags=["cham cong"])
def cancel_segment(segment_id: int, body: ReasonIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    s = cham_cong.huy_phien(db, _get(db, AttendanceSegment, segment_id, "phiên"), body.ly_do, user,
                            _state(request).settings["attendance"])
    return _phien_va_ngay(db, s, request)


# ---------- phep / giai trinh ----------
class NoiDungPhepIn(BaseModel):
    worker_id: int
    loai: Literal[LOAI_PHEP] = Field(description="ve_som | di_muon | ra_ngoai_cong_viec | nghi_ca_ngay")
    tu_gio: time | None = Field(None, description="về sớm: giờ được về; ra ngoài: từ giờ")
    den_gio: time | None = Field(None, description="đi muộn: giờ dự kiến đến; ra ngoài: đến giờ")
    tinh_cong: bool | None = Field(None, description="mặc định: có cho ra_ngoai_cong_viec, không cho loại khác")
    ly_do: str = Field(description="Bắt buộc")


class PhepIn(NoiDungPhepIn):
    ngay: date = Field(description="YYYY-MM-DD (ngày công)")


class PhepNhieuNgayIn(NoiDungPhepIn):
    tu_ngay: date = Field(description="YYYY-MM-DD")
    den_ngay: date = Field(description="YYYY-MM-DD, cả ngày này; tối đa 31 ngày")


def _cac_phep_json(db: Session, ds: list[Phep], request: Request) -> list[dict]:
    """mo_ta ghi "(hôm sau)" theo ca cua tung ngay: doc ca mot luot cho ca danh sach."""
    tz, gio = _tz(request), phep.gio_ca_cua_phep(db, ds, _state(request).settings["attendance"])
    return [bao_cao.phep_json(p, tz, gio.get(p.id)) for p in ds]


@router.get("/phep", tags=["phep"])
def list_leaves(request: Request, worker_id: int | None = None, ngay: date | None = None, tu: date | None = None,
                den: date | None = None, ca_huy: bool = False,
                trang_thai: Literal[phep.TRANG_THAI] | None = Query(None, description="cho_duyet / da_duyet / tu_choi / huy"),
                db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHAM_CONG_XEM, PHEP_DUYET))):
    """Liệt kê phép theo công nhân và / hoặc theo ngày (mới nhất trước). Không gửi trang_thai: mọi trạng thái trừ đã
    huỷ (ca_huy=true: cả đã huỷ). Tổ trưởng: chỉ công nhân tổ mình. dot (DA7): các phép tạo trong một lệnh từ ngày đến ngày và còn cùng
    trạng thái có cùng giá trị này (id phép đầu của đợt)."""
    if worker_id is not None:
        _worker(db, worker_id, user)
    ds = phep.liet_ke(db, worker_id, ngay, tu, den, ca_huy, trang_thai, team_id=pham_vi_to(user))
    dot = {p.id: cac[0].id for cac in phep.gom_dot(ds) for p in cac}
    return {"ds": [{**x, "dot": dot[x["id"]]} for x in _cac_phep_json(db, ds, request)]}


@router.post("/phep", status_code=201, tags=["phep"])
def add_leave(body: PhepIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(PHEP_DE_NGHI))):
    """Người có quyền duyệt phép (quản trị, nhân sự) tạo -> đã duyệt ngay; tổ trưởng tạo -> chờ duyệt (chỉ công nhân
    tổ mình)."""
    w = _worker(db, body.worker_id, user)
    p = phep.them_phep(db, w, body.ngay, body.loai, body.ly_do, user, _state(request).settings["attendance"],
                       tu_gio=body.tu_gio, den_gio=body.den_gio, tinh_cong=body.tinh_cong)
    return _cac_phep_json(db, [p], request)[0]


@router.post("/phep/nhieu-ngay", status_code=201, tags=["phep"])
def add_leave_range(body: PhepNhieuNgayIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(PHEP_DE_NGHI))):
    """Phép từ ngày đến ngày (DA7): mỗi ngày một dòng phép, bỏ ngày nghỉ hằng tuần và ngày lễ (bo_qua). Một ngày trùng phép khác hoặc ngoài
    thời gian làm việc thì không tạo ngày nào. Quyền và trạng thái chờ duyệt như thêm một phép."""
    w = _worker(db, body.worker_id, user)
    ds, bo_qua = phep.them_phep_nhieu_ngay(db, w, body.tu_ngay, body.den_ngay, body.loai, body.ly_do, user,
                                           _state(request).settings["attendance"], tu_gio=body.tu_gio, den_gio=body.den_gio,
                                           tinh_cong=body.tinh_cong)
    return {"so_ngay": len(ds), "phep": _cac_phep_json(db, ds, request),
            "bo_qua": [{"ngay": d.isoformat(), "ly_do": vi_sao} for d, vi_sao in bo_qua]}


CHI_HUY_PHEP_CHO_DUYET = "Bạn chỉ được huỷ phép đang chờ duyệt; phép đã duyệt do ban chỉ huy hoặc nhân sự huỷ"


def _kiem_tra_huy_phep(user: User, p: Phep) -> None:
    """Khong co quyen duyet (to truong): chi huy duoc phep dang cho duyet."""
    if not co_quyen(user, PHEP_DUYET) and p.trang_thai != phep.CHO_DUYET:
        raise HTTPException(403, CHI_HUY_PHEP_CHO_DUYET)


class NhieuPhepIn(BaseModel):
    hanh_dong: Literal["duyet", "tu_choi", "huy"]
    ids: list[int] = Field(max_length=100, description="các phép của CÙNG một công nhân")
    ly_do: str | None = Field(None, description="Bắt buộc khi từ chối, huỷ")


@router.post("/phep/nhieu", tags=["phep"])
def change_many_leaves(body: NhieuPhepIn, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(PHEP_DE_NGHI, PHEP_DUYET))):
    """Duyệt, từ chối hoặc huỷ nhiều phép của một công nhân trong một lệnh (DA7: cả đợt phép từ ngày đến ngày). Quyền như từng API một phép. Một
    phép sai trạng thái thì không đổi phép nào."""
    if body.hanh_dong != "huy":
        kiem_tra(user, PHEP_DUYET)
    ds = db.scalars(select(Phep).options(selectinload(Phep.worker)).where(Phep.id.in_(body.ids))).all()
    thieu = sorted(set(body.ids) - {p.id for p in ds})
    if thieu:
        raise HTTPException(404, f"Không có phép id={', '.join(map(str, thieu))}")
    for p in ds:
        kiem_tra_cong_nhan(user, p.worker)
        if body.hanh_dong == "huy":
            _kiem_tra_huy_phep(user, p)
    hanh_dong = {"duyet": phep.DUYET_PHEP, "tu_choi": phep.TU_CHOI_PHEP, "huy": phep.HUY_PHEP}[body.hanh_dong]
    ds = phep.xu_ly_phep(db, ds, hanh_dong, body.ly_do, user, _state(request).settings["attendance"])
    return {"so_phep": len(ds), "ds": _cac_phep_json(db, ds, request)}


@router.post("/phep/{phep_id}/huy", tags=["phep"])
def cancel_leave(phep_id: int, body: ReasonIn, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(PHEP_DE_NGHI, PHEP_DUYET))):
    """Huỷ phép chờ duyệt hoặc đã duyệt. Không có quyền duyệt (tổ trưởng): chỉ huỷ được phép đang chờ duyệt của tổ mình."""
    p = _get(db, Phep, phep_id, "phép")
    kiem_tra_cong_nhan(user, p.worker)
    _kiem_tra_huy_phep(user, p)
    p = phep.huy_phep(db, p, body.ly_do, user, _state(request).settings["attendance"])
    return _cac_phep_json(db, [p], request)[0]


class TuChoiIn(BaseModel):
    ly_do: str | None = Field(None, description="Bắt buộc (thiếu -> 400)")


@router.post("/phep/{phep_id}/duyet", tags=["phep"])
def approve_leave(phep_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(yeu_cau(PHEP_DUYET))):
    """Duyệt phép đang chờ duyệt: ngày công tính lại (ví dụ vắng -> nghỉ phép)."""
    p = _get(db, Phep, phep_id, "phép")
    kiem_tra_cong_nhan(user, p.worker)
    p = phep.duyet_phep(db, p, user, _state(request).settings["attendance"])
    return _cac_phep_json(db, [p], request)[0]


@router.post("/phep/{phep_id}/tu-choi", tags=["phep"])
def reject_leave(phep_id: int, request: Request, body: TuChoiIn | None = None, db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(PHEP_DUYET))):
    """Từ chối phép đang chờ duyệt (bắt buộc lý do). Ngày công không đổi."""
    p = _get(db, Phep, phep_id, "phép")
    kiem_tra_cong_nhan(user, p.worker)
    p = phep.tu_choi_phep(db, p, body.ly_do if body else None, user, _state(request).settings["attendance"])
    return _cac_phep_json(db, [p], request)[0]


# ---------- viec can xu ly ----------
@router.get("/viec-can-xu-ly", tags=["cham cong"])
def todo_list(request: Request, db: Session = Depends(get_db),
              user: User = Depends(yeu_cau(CHAM_CONG_SUA, PHEP_DE_NGHI, PHEP_DUYET, CHUNG_CHI_XEM))):
    """Ngày thiếu giờ ra; ngày đi muộn / về sớm KHÔNG phép quá ngưỡng (attendance.nguong_can_giai_trinh_phut); ngày vắng
    chưa có phép trong attendance.vang_xet_toi_da_ngay ngày gần nhất; có mặt nhưng chưa chấm công (camera phòng lab, DA5;
    quét ở cổng lúc cuối ca hoặc sau giờ làm, DA7); phép chờ duyệt; có phép nghỉ nhưng vẫn đi làm (DA7); hồ sơ an toàn
    (DA3). Mỗi loại chỉ hiện với người có quyền tương ứng, trong tổ của họ (tổ trưởng)."""
    st = _state(request)
    ds = bao_cao.viec_can_xu_ly(db, st.settings["attendance"], utcnow(), nguoi_xem=user,
                                dk_cfg=st.settings.get("dieu_kien"), bh_cfg=bao_ho.cau_hinh(st.settings))
    return {"tong": len(ds), "ds": ds}


class ConfirmIn(BaseModel):
    attendance_id: int | None = None  # ngay di muon / ve som
    worker_id: int | None = None      # ngay vang (thuong khong co dong bang cong): worker_id + ngay
    ngay: date | None = None
    ly_do: str | None = None


@router.post("/viec-can-xu-ly/xac-nhan-khong-phep", tags=["cham cong"])
def confirm_no_leave(body: ConfirmIn, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Xác nhận KHÔNG có phép: ngày đi muộn / về sớm ({attendance_id}) hoặc ngày vắng ({worker_id, ngay}). Ghi nhật ký,
    rời khỏi danh sách Việc cần xử lý; ngày vắng vẫn tính là vắng."""
    att_cfg = _state(request).settings["attendance"]
    if body.attendance_id is not None:
        a = cham_cong.xac_nhan_khong_phep(db, _get(db, Attendance, body.attendance_id, "dòng bảng công"), body.ly_do, user,
                                          att_cfg)
        return _day_json(db, a, request)
    if body.worker_id is None or body.ngay is None:
        raise cham_cong.ChamCongError("Cần gửi attendance_id, hoặc worker_id và ngay")
    w, now = _get(db, Worker, body.worker_id, "công nhân"), utcnow()
    cham_cong.xac_nhan_vang(db, w, body.ngay, body.ly_do, user, att_cfg, now)
    return bao_cao.chi_tiet_ngay(db, w, body.ngay, att_cfg, now)


class BoQuaIn(BaseModel):
    worker_id: int
    ngay: date = Field(description="YYYY-MM-DD")
    ly_do: str = Field(description="Bắt buộc")


@router.post("/viec-can-xu-ly/bo-qua-chua-cham-cong", tags=["cham cong"])
def ignore_present_reminder(body: BoQuaIn, request: Request, db: Session = Depends(get_db),
                            user: User = Depends(yeu_cau(CHAM_CONG_SUA))):
    """Bỏ qua lời nhắc "Có mặt nhưng chưa chấm công" của một công nhân trong một ngày. Chỉ ghi nhật ký; bảng công không đổi."""
    att_cfg, now = _state(request).settings["attendance"], utcnow()
    w = _get(db, Worker, body.worker_id, "công nhân")
    cham_cong.bo_qua_chua_cham_cong(db, w, body.ngay, body.ly_do, user, att_cfg, now)
    return bao_cao.chi_tiet_ngay(db, w, body.ngay, att_cfg, now)


@router.get("/tong-quan", tags=["cham cong"])
def overview(request: Request, db: Session = Depends(get_db),
             user: User = Depends(yeu_cau(CHAM_CONG_XEM, CHUNG_CHI_XEM))):
    """Tổ trưởng: số liệu của tổ mình. Không có quyền xem bảng công (Giám sát an toàn): không có số liệu chấm công,
    lượt cổng; chỉ số công nhân, Việc cần xử lý và điều kiện vào làm."""
    st, tz = _state(request), _tz(request)
    data = bao_cao.tong_quan(db, st.settings["attendance"], utcnow(),
                             che_do=st.settings["gate"].get("che_do", "khuon_mat_bao_ho"), nguoi_xem=user,
                             dk_cfg=st.settings.get("dieu_kien"), bh_cfg=bao_ho.cau_hinh(st.settings))
    if "luot_moi_nhat" in data:
        data["luot_moi_nhat"] = _cac_luot_json(db, data["luot_moi_nhat"], tz)
    data["cong"] = st.gate.status()
    return data


# ---------- ca lam ----------
class ShiftPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=50)
    start_time: time | None = Field(None, examples=["07:00"])
    end_time: time | None = Field(None, examples=["17:00"])
    break_start: time | None = Field(None, examples=["11:30"])
    break_minutes: int | None = Field(None, ge=0, le=240)
    grace_minutes: int | None = Field(None, ge=0, le=120)
    early_checkin_minutes: int | None = Field(None, ge=0, le=240)
    phut_chong_trung: int | None = Field(None, ge=1, le=120, description="2 lần ghi công cách nhau dưới chừng này phút "
                                                                       "-> bỏ qua trùng")
    ngay_nghi_tuan: list[Literal[tuple(THU)]] | None = Field(None, examples=[["chu_nhat"]],
                                                             description="ngày nghỉ hằng tuần; [] = không nghỉ ngày nào")


@router.get("/ca-lam", tags=["ca lam"], dependencies=[Depends(yeu_cau(CHAM_CONG_XEM, CAU_HINH))])
def get_shift(request: Request, db: Session = Depends(get_db)):
    return quan_ly_ca.ca_json(cham_cong.ca_mac_dinh(db), _state(request).settings["attendance"])


@router.patch("/ca-lam", tags=["ca lam"])
def update_shift(body: ShiftPatch, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    """Sửa ca mặc định. Bảng công HÔM NAY được tính lại theo ca mới; các ngày trước giữ nguyên. Ghi nhật ký hệ thống."""
    att_cfg = _state(request).settings["attendance"]
    shift = cham_cong.ca_mac_dinh(db)
    n = quan_ly_ca.sua_ca(db, shift, body.model_dump(exclude_unset=True), att_cfg, user, cho_qua_dem=False)
    return {**quan_ly_ca.ca_json(shift, att_cfg), "so_dong_tinh_lai": n}


# ---------- cong ----------
FULL_FRAME = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]


class GatePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=50)
    camera_source: str | None = Field(None, min_length=1, max_length=500,
                                      examples=["0", "http://192.168.1.10:4747/video/force/1280x720"])
    rotate: Literal[0, 90, 180, 270] | None = Field(None, description="Xoay hình theo chiều kim đồng hồ (độ)")
    zone: list[list[float]] | None = Field(None, description="Vùng kiểm tra: các điểm [x, y] tỷ lệ 0–1 trên hình ĐÃ xoay")
    khoi_dong_lai: bool = Field(True, description="Khởi động lại cổng để áp dụng ngay")


def gate_json(g: Gate, request: Request) -> dict:
    cfg = _state(request).cfg
    return {"id": g.id, "name": g.name, "camera_source": mask_source(g.camera_source), "rotate": g.rotate, "zone": g.zone,
            "required_ppe": g.required_ppe, "ghi_de_boi_env": cfg.gate_source is not None,
            "nguon_env": mask_source(cfg.gate_source)}


def _gate_row(db: Session) -> Gate:
    g = db.scalar(select(Gate).order_by(Gate.id).limit(1))
    if g is None:
        raise HTTPException(404, "Chưa có cổng trong CSDL: chạy scripts\\seed_demo.py")
    return g


@router.get("/cong", tags=["cong"], dependencies=[Depends(yeu_cau(CAU_HINH))])
def get_gate(request: Request, db: Session = Depends(get_db)):
    """Cấu hình cổng: nguồn camera, góc xoay, vùng kiểm tra."""
    return gate_json(_gate_row(db), request)


def _gate_log(g: Gate) -> dict:
    """Gia tri cua cong de ghi nhat ky he thong: nguon camera da an mat khau, vung chi ghi so diem."""
    return {"name": g.name, "camera_source": mask_source(g.camera_source), "rotate": g.rotate,
            "zone": f"{len(g.zone or [])} điểm {g.zone}"}


@router.patch("/cong", tags=["cong"])
def update_gate(body: GatePatch, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CAU_HINH))):
    """Sửa nguồn camera / góc xoay / vùng kiểm tra rồi khởi động lại cổng. Đổi góc xoay mà không gửi vùng mới thì vùng
    đặt lại thành cả khung hình (vùng cũ vẽ trên hình xoay khác). URL có mật khẩu: đặt GATE_SOURCE trong .env.
    Ghi nhật ký hệ thống (nguồn camera đã che mật khẩu)."""
    g = _gate_row(db)
    cu = _gate_log(g)
    note = None
    if body.camera_source is not None:
        src = body.camera_source.strip()
        if "://" in src and "@" in src:
            raise HTTPException(400, "URL camera có mật khẩu: đặt GATE_SOURCE trong file .env, không lưu vào CSDL")
        g.camera_source = src
    if body.zone is not None:
        try:
            zone_to_pixels(body.zone, 1, 1)  # >= 3 diem, trong khoang 0-1
        except ValueError as e:
            raise HTTPException(400, f"Vùng kiểm tra không hợp lệ: {e}")
        g.zone = [[round(float(x), 4), round(float(y), 4)] for x, y in body.zone]
    if body.rotate is not None and body.rotate != g.rotate:
        g.rotate = body.rotate
        if body.zone is None:
            g.zone, note = FULL_FRAME, "Đã đổi góc xoay: vùng kiểm tra đặt lại thành cả khung hình, cần vẽ lại vùng"
    if body.name is not None:
        g.name = body.name.strip()
    c, m = tai_khoan.mo_ta_thay_doi(cu, _gate_log(g), {"name": "Tên cổng", "camera_source": "Nguồn camera",
                                                       "rotate": "Xoay (độ)", "zone": "Vùng kiểm tra"})
    if c is not None:
        tai_khoan.ghi_nhat_ky_he_thong(db, user, tai_khoan.SUA_CAU_HINH_CONG, "gates", g.id, cu=c, moi=m)
    db.commit()
    gate = _state(request).gate
    if body.khoi_dong_lai:
        gate.restart()
    return {**gate_json(g, request), "ghi_chu": note, "trang_thai": gate.status()}


@router.get("/cong/anh-hien-tai", tags=["cong"], dependencies=[Depends(yeu_cau(CAU_HINH))])
def gate_snapshot(request: Request):
    """Khung hình hiện tại của camera cổng (đã xoay, không vẽ gì), để vẽ vùng kiểm tra. Lấy từ luồng đọc camera dùng
    chung, không mở thêm kết nối tới camera (DroidCam chỉ cho 1 kết nối)."""
    frame = _state(request).gate.latest_frame()
    if frame is None:
        raise HTTPException(503, "Chưa có hình từ camera cổng")
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return Response(buf.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/cong/trang-thai", tags=["cong"], dependencies=[Depends(yeu_cau(MAN_HINH_CONG))])
def gate_status(request: Request):
    return _state(request).gate.status()


@router.post("/cong/khoi-dong-lai", tags=["cong"], dependencies=[Depends(yeu_cau(CAU_HINH))])
def gate_restart(request: Request):
    """Mở lại camera + vòng lặp cổng (vd sau khi cắm lại camera). Mô hình đã nạp thì không nạp lại."""
    gate = _state(request).gate
    gate.restart()
    return gate.status()


# ---------- tai khoan (DA2, chi quan tri) ----------
class TaiKhoanIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, examples=["totruong1"])
    full_name: str = Field(min_length=1, max_length=100)
    vai_tro: VAI_TRO_IN
    team_id: int | None = Field(None, description="Bắt buộc với tổ trưởng")
    zalo_chat_id: str | None = Field(None, max_length=50)


class TaiKhoanPatch(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=100)
    vai_tro: VAI_TRO_IN | None = None
    team_id: int | None = None
    zalo_chat_id: str | None = Field(None, max_length=50)


def tai_khoan_json(u: User, tz) -> dict:
    """KHONG tra mat khau / bam mat khau."""
    vt = vai_tro(u)
    return {"id": u.id, "username": u.username, "full_name": u.full_name, "vai_tro": vt, "ten_vai_tro": ten_vai_tro(vt),
            "team_id": u.team_id, "ten_to": u.team.name if u.team else None, "zalo_chat_id": u.zalo_chat_id,
            "hoat_dong": bool(u.is_active), "phai_doi_mat_khau": bool(u.phai_doi_mat_khau),
            "doi_mat_khau_luc": _iso(u.doi_mat_khau_luc, tz)}


@router.get("/tai-khoan", tags=["tai khoan"], dependencies=[Depends(yeu_cau(TAI_KHOAN))])
def list_accounts(request: Request, db: Session = Depends(get_db)):
    tz = _tz(request)
    return {"ds": [tai_khoan_json(u, tz) for u in db.scalars(select(User).order_by(User.username))]}


@router.post("/tai-khoan", status_code=201, tags=["tai khoan"])
def create_account(body: TaiKhoanIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(TAI_KHOAN))):
    """Tạo tài khoản với mật khẩu tạm ngẫu nhiên (trả về MỘT lần ở mat_khau_tam); người dùng phải đổi khi đăng nhập."""
    u, mk = tai_khoan.tao_tai_khoan(db, user, body.username, body.full_name, body.vai_tro, body.team_id,
                                    body.zalo_chat_id)
    return {"tai_khoan": tai_khoan_json(u, _tz(request)), "mat_khau_tam": mk}


@router.patch("/tai-khoan/{user_id}", tags=["tai khoan"])
def update_account(user_id: int, body: TaiKhoanPatch, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(TAI_KHOAN))):
    u = tai_khoan.sua_tai_khoan(db, user, _get(db, User, user_id, "tài khoản"), body.model_dump(exclude_unset=True))
    return tai_khoan_json(u, _tz(request))


@router.post("/tai-khoan/{user_id}/khoa", tags=["tai khoan"])
def lock_account(user_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(TAI_KHOAN))):
    """Khoá: phiên đăng nhập đang mở của tài khoản đó bị từ chối (401) ngay ở yêu cầu kế tiếp."""
    u = tai_khoan.khoa_tai_khoan(db, user, _get(db, User, user_id, "tài khoản"))
    return tai_khoan_json(u, _tz(request))


@router.post("/tai-khoan/{user_id}/mo-khoa", tags=["tai khoan"])
def unlock_account(user_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(TAI_KHOAN))):
    u = tai_khoan.mo_khoa_tai_khoan(db, user, _get(db, User, user_id, "tài khoản"))
    return tai_khoan_json(u, _tz(request))


@router.post("/tai-khoan/{user_id}/dat-lai-mat-khau", tags=["tai khoan"])
def reset_account_password(user_id: int, request: Request, db: Session = Depends(get_db),
                           user: User = Depends(yeu_cau(TAI_KHOAN))):
    """Sinh mật khẩu tạm mới (trả về MỘT lần); người dùng phải đổi trước khi dùng tiếp."""
    u = _get(db, User, user_id, "tài khoản")
    mk = tai_khoan.dat_lai_mat_khau(db, user, u)
    return {"tai_khoan": tai_khoan_json(u, _tz(request)), "mat_khau_tam": mk}


# ---------- nhat ky he thong (DA2, chi quan tri) ----------
def nhat_ky_he_thong_json(n: NhatKyHeThong, tz) -> dict:
    return {"id": n.id, "thoi_diem": _iso(n.thoi_diem, tz), "user_id": n.user_id,
            "nguoi_lam": (n.user.full_name or n.user.username) if n.user else None,
            "hanh_dong": n.hanh_dong, "ten_hanh_dong": tai_khoan.TEN_HANH_DONG.get(n.hanh_dong, n.hanh_dong),
            "doi_tuong": n.doi_tuong, "ten_doi_tuong": tai_khoan.TEN_DOI_TUONG.get(n.doi_tuong, n.doi_tuong),
            "doi_tuong_id": n.doi_tuong_id, "gia_tri_cu": n.gia_tri_cu, "gia_tri_moi": n.gia_tri_moi}


@router.get("/nhat-ky-he-thong", tags=["tai khoan"], dependencies=[Depends(yeu_cau(NHAT_KY_HE_THONG))])
def system_log(request: Request, tu: date | None = Query(None, description="YYYY-MM-DD, giờ Việt Nam"),
               den: date | None = Query(None, description="YYYY-MM-DD, giờ Việt Nam"), user_id: int | None = None,
               hanh_dong: str | None = Query(None, max_length=40), doi_tuong: str | None = Query(None, max_length=40),
               trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db)):
    """Nhật ký thao tác hệ thống (tài khoản, cấu hình cổng, ca làm), mới nhất trước. Không chứa mật khẩu."""
    st, tz = _state(request), _tz(request)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    stmt = select(NhatKyHeThong)
    if tu is not None:
        stmt = stmt.where(NhatKyHeThong.thoi_diem >= cham_cong.khoang_ngay(tu, tz)[0])
    if den is not None:
        stmt = stmt.where(NhatKyHeThong.thoi_diem < cham_cong.khoang_ngay(den, tz)[1])
    if user_id is not None:
        stmt = stmt.where(NhatKyHeThong.user_id == user_id)
    if hanh_dong:
        stmt = stmt.where(NhatKyHeThong.hanh_dong == hanh_dong)
    if doi_tuong:
        stmt = stmt.where(NhatKyHeThong.doi_tuong == doi_tuong)
    tong = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(NhatKyHeThong.thoi_diem.desc(), NhatKyHeThong.id.desc())
                      .offset((trang - 1) * so_dong).limit(so_dong)).all()
    return {"tong": tong, "trang": trang, "so_dong": so_dong, "ds": [nhat_ky_he_thong_json(n, tz) for n in rows],
            "hanh_dong": tai_khoan.TEN_HANH_DONG, "doi_tuong": tai_khoan.TEN_DOI_TUONG}
