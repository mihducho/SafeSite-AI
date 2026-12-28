"""API giam sat phong lab va su kien vi pham, CHI DOC (DA5; DE_TAI_DO_AN.md muc 5, 6.7, 6.9).

Quyen: trang thai can giam_sat.xem; su kien, anh, clip can vi_pham.xem. To truong chi thay su kien cua cong nhan to minh (khong thay su kien chua ro
danh tinh), xem duoc anh nhung khong xem duoc clip: anh da lam mo mat nguoi khac, clip thi khong.
"""
from datetime import date, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import current_user
from app.db import get_db
from app.models import SuKienViPham, User, Worker
from app.quyen import GIAM_SAT_XEM, VI_PHAM_XEM, pham_vi_to, yeu_cau
from app.routers.api import _get, _iso, _state, _tz
from app.services import cham_cong
from app.services.vi_pham import tep_trong

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

TRANG_THAI = Literal["cho_xac_minh", "dung", "bao_nham"]
DANH_TINH = Literal["da_xac_dinh", "chua_ro"]
MON = Literal["hardhat", "vest"]
KHONG_THUOC_TO = "Sự kiện này không thuộc tổ của bạn"
KHONG_XEM_CLIP = "Tổ trưởng chỉ xem được ảnh: clip không làm mờ mặt người khác"


def _nguoi(w: Worker | None) -> dict | None:
    return None if w is None else {"id": w.id, "ma": w.code, "ten": w.full_name}


def _luc(ct: dict, giay: float | None, tz) -> str | None:
    """Giay cua nguon hinh -> gio thuc, theo chi_tiet.moc_luc."""
    if giay is None or not ct.get("moc_luc"):
        return None
    return _iso(datetime.fromisoformat(ct["moc_luc"]) + timedelta(seconds=giay), tz)


def su_kien_json(e: SuKienViPham, tz, user: User) -> dict:
    ct, gioi_han = e.chi_tiet or {}, pham_vi_to(user) is not None
    return {"id": e.id, "camera": {"id": e.camera_id, "ten": e.camera.ten}, "loai": e.loai, "cong_nhan": _nguoi(e.worker),
            "danh_tinh": e.danh_tinh, "diem": e.diem, "nguoi_ai_doan": None if gioi_han else _nguoi(e.ai_doan),
            "mon_thieu": e.mon_thieu, "bat_dau_luc": _iso(e.bat_dau_luc, tz), "ket_thuc_luc": _iso(e.ket_thuc_luc, tz),
            "dang_mo": e.ket_thuc_luc is None, "ly_do_dong": ct.get("ly_do_dong"), "trang_thai": e.trang_thai,
            "so_lan_lap": len(ct.get("lap_lai") or []),
            "anh": f"/api/vi-pham/{e.id}/anh" if e.anh else None,
            "clip": f"/api/vi-pham/{e.id}/clip" if e.clip and not gioi_han else None}


def _su_kien(db: Session, su_kien_id: int, user: User) -> SuKienViPham:
    e = _get(db, SuKienViPham, su_kien_id, "sự kiện vi phạm")
    to = pham_vi_to(user)
    if to is not None and (e.worker is None or e.worker.team_id != to):
        raise HTTPException(403, KHONG_THUOC_TO)
    return e


def _tra_tep(request: Request, rel: str | None, loai: str, kieu: str) -> FileResponse:
    if not rel:
        raise HTTPException(404, f"Sự kiện này không có {loai}")
    tep = tep_trong(_state(request).thu_muc_giam_sat, rel)
    if tep is None:
        raise HTTPException(400, "Đường dẫn tệp không hợp lệ")
    if not tep.is_file():
        raise HTTPException(404, f"Không thấy tệp {loai}")
    return FileResponse(tep, media_type=kieu, headers={"Cache-Control": "no-store"})  # FileResponse tra loi duoc Range: clip tua duoc


@router.get("/giam-sat/trang-thai", tags=["giam sat"], dependencies=[Depends(yeu_cau(GIAM_SAT_XEM))])
def monitoring_status(request: Request):
    """Giám sát đang tắt, khởi động, chạy hay lỗi; mất camera; khung/giây xử lý được; số người; số sự kiện chờ lưu vào CSDL."""
    return _state(request).giam_sat.trang_thai()


@router.get("/vi-pham", tags=["vi pham"])
def list_violations(request: Request, ngay: date | None = Query(None, description="YYYY-MM-DD, giờ Việt Nam"),
                    trang_thai: TRANG_THAI | None = None, cong_nhan_id: int | None = None, danh_tinh: DANH_TINH | None = None,
                    mon: MON | None = Query(None, description="Sự kiện có thiếu món này"),
                    trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                    user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Sự kiện vi phạm, mới nhất trước. Tổ trưởng: sự kiện của công nhân tổ mình."""
    st, tz = _state(request), _tz(request)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    stmt = select(SuKienViPham)
    to = pham_vi_to(user)
    if to is not None:
        stmt = stmt.where(SuKienViPham.worker_id.in_(select(Worker.id).where(Worker.team_id == to)))
    if ngay is not None:
        dau, cuoi = cham_cong.khoang_ngay(ngay, tz)
        stmt = stmt.where(SuKienViPham.bat_dau_luc >= dau, SuKienViPham.bat_dau_luc < cuoi)
    if trang_thai:
        stmt = stmt.where(SuKienViPham.trang_thai == trang_thai)
    if cong_nhan_id is not None:
        stmt = stmt.where(SuKienViPham.worker_id == cong_nhan_id)
    if danh_tinh:
        stmt = stmt.where(SuKienViPham.danh_tinh == danh_tinh)
    if mon:
        stmt = stmt.where(cast(SuKienViPham.mon_thieu, String).like(f'%"{mon}"%'))
    tong = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    ds = db.scalars(stmt.options(selectinload(SuKienViPham.camera), selectinload(SuKienViPham.worker), selectinload(SuKienViPham.ai_doan))
                    .order_by(SuKienViPham.bat_dau_luc.desc(), SuKienViPham.id.desc())
                    .offset((trang - 1) * so_dong).limit(so_dong)).all()
    return {"tong": tong, "trang": trang, "so_dong": so_dong, "so_trang": (tong + so_dong - 1) // so_dong,
            "ds": [su_kien_json(e, tz, user) for e in ds]}


@router.get("/vi-pham/{su_kien_id}", tags=["vi pham"])
def get_violation(su_kien_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Chi tiết: thời gian từng món, các lần lặp lại (thiếu lại trong giam_sat.chong_lap_phut)."""
    e, tz = _su_kien(db, su_kien_id, user), _tz(request)
    ct = e.chi_tiet or {}
    return {**su_kien_json(e, tz, user),
            "mon": {k: {"bat_dau_luc": _luc(ct, m.get("bat_dau_giay"), tz), "ket_thuc_luc": _luc(ct, m.get("ket_thuc_giay"), tz),
                        "ly_do": m.get("ly_do")} for k, m in (ct.get("mon") or {}).items()},
            "lap_lai": [{"luc": _luc(ct, x["giay"], tz), "mon": x["mon"]} for x in ct.get("lap_lai") or []],
            "so_lan_noi_lai": ct.get("so_lan_noi_lai", 0), "so_su_kien_da_gop": len(ct.get("da_gop") or [])}


@router.get("/vi-pham/{su_kien_id}/anh", tags=["vi pham"])
def violation_image(su_kien_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    return _tra_tep(request, _su_kien(db, su_kien_id, user).anh, "ảnh", "image/jpeg")


@router.get("/vi-pham/{su_kien_id}/clip", tags=["vi pham"])
def violation_clip(su_kien_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    e = _su_kien(db, su_kien_id, user)
    if pham_vi_to(user) is not None:
        raise HTTPException(403, KHONG_XEM_CLIP)
    return _tra_tep(request, e.clip, "clip", "video/mp4")
