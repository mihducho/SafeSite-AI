"""API giam sat phong lab va su kien vi pham, CHI DOC (DA5; DE_TAI_DO_AN.md muc 5, 6.7, 6.9).

Quyen: trang thai can giam_sat.xem; su kien, anh, clip can vi_pham.xem. To truong chi thay su kien cua cong nhan to minh (khong thay su kien chua ro
danh tinh, nguoi la), xem duoc anh nhung khong xem duoc clip: anh da lam mo mat nguoi khac, clip thi khong.
Su kien chua_cham_cong nam chung bang nhung KHONG phai vi pham: moi API vi pham coi nhu khong co (hien o Viec can xu ly).
"""
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy import String, cast, func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import current_user
from app.db import get_db, utcnow
from app.models import SuKienViPham, User, Worker
from app.quyen import GIAM_SAT_XEM, VI_PHAM_XEM, pham_vi_to, yeu_cau
from app.routers.api import _iso, _state, _tz
from app.services import cham_cong
from app.services.vi_pham import TAT_DOT_NGOT, tep_trong
from src.giam_sat.su_kien import CHUA_CHAM_CONG

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

LOAI = Literal["thieu_bao_ho", "nguoi_la"]
TRANG_THAI = Literal["cho_xac_minh", "dung", "bao_nham"]
DANH_TINH = Literal["da_xac_dinh", "chua_ro"]
MON = Literal["hardhat", "vest"]
KHONG_THUOC_TO = "Sự kiện này không thuộc tổ của bạn"
KHONG_XEM_CLIP = "Tổ trưởng chỉ xem được ảnh: clip không làm mờ mặt người khác"
DANG_GHI = timedelta(minutes=2)  # anh, clip ghi xong sau khi su kien vao CSDL khoang 10 giay; qua lau ma chua co thi coi la khong ghi duoc
ANH_NHO = 240                    # be ngang anh nho cua bang


def _nguoi(w: Worker | None) -> dict | None:
    return None if w is None else {"id": w.id, "ma": w.code, "ten": w.full_name}


def _luc(ct: dict, giay: float | None, tz) -> str | None:
    """Giay cua nguon hinh -> gio thuc, theo chi_tiet.moc_luc."""
    if giay is None or not ct.get("moc_luc"):
        return None
    return _iso(datetime.fromisoformat(ct["moc_luc"]) + timedelta(seconds=giay), tz)


def _vi_sao_khong_co(e: SuKienViPham, loai: str, luu_ngay: int) -> str | None:
    """Ma ly do khong co anh / clip, None = co. Giao dien doi ra cau de hieu."""
    nay = utcnow()
    if getattr(e, loai):
        return None
    if e.bat_dau_luc < nay - timedelta(days=luu_ngay):
        return "da_xoa"
    tat_ngang = (e.chi_tiet or {}).get("ly_do_dong") == TAT_DOT_NGOT  # tep chua ghi luc do da mat han
    return "dang_ghi" if nay - e.tao_luc < DANG_GHI and not tat_ngang else "khong_ghi_duoc"


def su_kien_json(e: SuKienViPham, tz, user: User, luu_ngay: int) -> dict:
    ct, gioi_han = e.chi_tiet or {}, pham_vi_to(user) is not None
    return {"id": e.id, "camera": {"id": e.camera_id, "ten": e.camera.ten}, "loai": e.loai, "cong_nhan": _nguoi(e.worker),
            "danh_tinh": e.danh_tinh, "diem": e.diem, "nguoi_ai_doan": None if gioi_han else _nguoi(e.ai_doan),
            "mon_thieu": e.mon_thieu, "bat_dau_luc": _iso(e.bat_dau_luc, tz), "ket_thuc_luc": _iso(e.ket_thuc_luc, tz),
            "dang_mo": e.ket_thuc_luc is None, "ly_do_dong": ct.get("ly_do_dong"), "trang_thai": e.trang_thai,
            "so_lan_lap": len(ct.get("lap_lai") or []),
            "anh": f"/api/vi-pham/{e.id}/anh" if e.anh else None,
            "clip": f"/api/vi-pham/{e.id}/clip" if e.clip and not gioi_han else None,
            "ly_do_khong_anh": _vi_sao_khong_co(e, "anh", luu_ngay),
            "ly_do_khong_clip": "khong_duoc_xem" if gioi_han else _vi_sao_khong_co(e, "clip", luu_ngay)}


def _su_kien(db: Session, su_kien_id: int, user: User) -> SuKienViPham:
    e = db.get(SuKienViPham, su_kien_id)
    if e is None or e.loai == CHUA_CHAM_CONG:
        raise HTTPException(404, f"Không có sự kiện vi phạm id={su_kien_id}")
    to = pham_vi_to(user)
    if to is not None and (e.worker is None or e.worker.team_id != to):
        raise HTTPException(403, KHONG_THUOC_TO)
    return e


def _anh_nho(tep: Path) -> bytes | None:
    """Anh goc khoang 500 KB, bang 20 dong: thu nho con vai KB. None = khong doc duoc anh."""
    du_lieu = np.fromfile(tep, np.uint8)
    anh = cv2.imdecode(du_lieu, cv2.IMREAD_REDUCED_COLOR_4) if du_lieu.size else None  # tep rong (mat dien luc ghi): imdecode bao loi
    if anh is None:
        return None
    cao = max(1, round(anh.shape[0] * ANH_NHO / anh.shape[1]))
    return cv2.imencode(".jpg", cv2.resize(anh, (ANH_NHO, cao), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def _tra_tep(request: Request, db: Session, rel: str | None, loai: str, kieu: str, nho: bool = False) -> Response:
    db.close()  # tra ket noi CSDL truoc khi gui tep: trinh duyet co the tai clip rat cham (VIEC_TREO.md muc 16)
    if not rel:
        raise HTTPException(404, f"Sự kiện này không có {loai}")
    tep = tep_trong(_state(request).thu_muc_giam_sat, rel)
    if tep is None:
        raise HTTPException(400, "Đường dẫn tệp không hợp lệ")
    if not tep.is_file():
        raise HTTPException(404, f"Không thấy tệp {loai}")
    if nho and (anh := _anh_nho(tep)) is not None:
        return Response(anh, media_type=kieu, headers={"Cache-Control": "no-store"})
    return FileResponse(tep, media_type=kieu, headers={"Cache-Control": "no-store"})  # FileResponse tra loi duoc Range: clip tua duoc


@router.get("/giam-sat/trang-thai", tags=["giam sat"], dependencies=[Depends(yeu_cau(GIAM_SAT_XEM))])
def monitoring_status(request: Request):
    """Giám sát đang tắt, khởi động, chạy hay lỗi; mất camera; khung/giây xử lý được; số người; số sự kiện chờ lưu vào CSDL.
    van_de: mat_camera, trung_camera, loi, csdl, ghi_tep."""
    return _state(request).giam_sat.trang_thai()


@router.get("/vi-pham", tags=["vi pham"])
def list_violations(request: Request, ngay: date | None = Query(None, description="YYYY-MM-DD, giờ Việt Nam"),
                    loai: LOAI | None = None, trang_thai: TRANG_THAI | None = None, cong_nhan_id: int | None = None,
                    danh_tinh: DANH_TINH | None = None,
                    mon: MON | None = Query(None, description="Sự kiện có thiếu món này"),
                    trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                    user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Sự kiện vi phạm, mới nhất trước. Tổ trưởng: sự kiện của công nhân tổ mình."""
    st, tz = _state(request), _tz(request)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    stmt = select(SuKienViPham).where(SuKienViPham.loai != CHUA_CHAM_CONG)
    to = pham_vi_to(user)
    if to is not None:
        stmt = stmt.where(SuKienViPham.worker_id.in_(select(Worker.id).where(Worker.team_id == to)))
    if ngay is not None:
        dau, cuoi = cham_cong.khoang_ngay(ngay, tz)
        stmt = stmt.where(SuKienViPham.bat_dau_luc >= dau, SuKienViPham.bat_dau_luc < cuoi)
    if loai:
        stmt = stmt.where(SuKienViPham.loai == loai)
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
            "ds": [su_kien_json(e, tz, user, st.settings["giam_sat"]["luu_anh_ngay"]) for e in ds]}


@router.get("/vi-pham/{su_kien_id}", tags=["vi pham"])
def get_violation(su_kien_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Chi tiết: thời gian từng món, các lần lặp lại (thiếu lại trong giam_sat.chong_lap_phut)."""
    e, tz = _su_kien(db, su_kien_id, user), _tz(request)
    ct = e.chi_tiet or {}
    return {**su_kien_json(e, tz, user, _state(request).settings["giam_sat"]["luu_anh_ngay"]),
            "mon": {k: {"bat_dau_luc": _luc(ct, m.get("bat_dau_giay"), tz), "ket_thuc_luc": _luc(ct, m.get("ket_thuc_giay"), tz),
                        "ly_do": m.get("ly_do")} for k, m in (ct.get("mon") or {}).items()},
            "lap_lai": [{"luc": _luc(ct, x["giay"], tz), "mon": x["mon"]} for x in ct.get("lap_lai") or []],
            "so_lan_noi_lai": ct.get("so_lan_noi_lai", 0), "so_su_kien_da_gop": len(ct.get("da_gop") or [])}


@router.get("/vi-pham/{su_kien_id}/anh", tags=["vi pham"])
def violation_image(su_kien_id: int, request: Request, nho: bool = Query(False, description="Ảnh nhỏ cho bảng"),
                    db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    return _tra_tep(request, db, _su_kien(db, su_kien_id, user).anh, "ảnh", "image/jpeg", nho)


@router.get("/vi-pham/{su_kien_id}/clip", tags=["vi pham"])
def violation_clip(su_kien_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    e = _su_kien(db, su_kien_id, user)
    if pham_vi_to(user) is not None:
        raise HTTPException(403, KHONG_XEM_CLIP)
    return _tra_tep(request, db, e.clip, "clip", "video/mp4")
