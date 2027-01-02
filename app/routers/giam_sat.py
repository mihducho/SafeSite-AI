"""API giam sat phong lab va su kien vi pham (DA5, DA6; DE_TAI_DO_AN.md muc 5, 6.7, 6.8, 6.9).

Quyen: trang thai can giam_sat.xem; su kien, anh, clip can vi_pham.xem; xac minh, ghi bang tay can vi_pham.xac_minh (quy tac o
app/services/xu_ly_vi_pham.py). To truong chi thay su kien cua cong nhan to minh (khong thay su kien chua ro
danh tinh, nguoi la), xem duoc anh nhung khong xem duoc clip: anh da lam mo mat nguoi khac, clip thi khong.
Su kien chua_cham_cong nam chung bang nhung KHONG phai vi pham: moi API vi pham coi nhu khong co (hien o Viec can xu ly).
"""
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal, get_args

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import Select, String, case, cast, func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import current_user
from app.db import get_db, utcnow
from app.models import SuKienViPham, User, Worker
from app.quyen import GIAM_SAT_XEM, VI_PHAM_XAC_MINH, VI_PHAM_XEM, la_quan_tri, pham_vi_to, yeu_cau
from app.routers.api import _hom_nay, _iso, _state, _tz
from app.services import cham_cong, xu_ly_vi_pham
from app.services.vi_pham import CHO_XAC_MINH, TAT_DOT_NGOT, tep_trong
from app.services.xu_ly_vi_pham import (BAO_NHAM, DUNG, GHI_TAY, LOAI_GHI_TAY, MO_LAI, TOI_DA_MOT_LAN, da_sua_nguoi, hanh_dong_duoc,
                                        ten_nguoi_dung, trong_bien_ban)
from src.giam_sat.su_kien import CHUA_CHAM_CONG

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])

LOAI = Literal["thieu_bao_ho", "nguoi_la", "ghi_tay"]
TRANG_THAI = Literal["cho_xac_minh", "dung", "bao_nham"]
DANH_TINH = Literal["da_xac_dinh", "chua_ro"]
MON = Literal["hardhat", "vest"]
KHONG_THUOC_TO = "Sự kiện này không thuộc tổ của bạn"
KHONG_XEM_CLIP = "Tổ trưởng chỉ xem được ảnh: clip không làm mờ mặt người khác"
DANG_GHI = timedelta(minutes=2)  # anh, clip ghi xong sau khi su kien vao CSDL khoang 10 giay; qua lau ma chua co thi coi la khong ghi duoc
ANH_NHO = 240                    # be ngang anh nho cua bang
SO_NGAY_BIEU_DO = 7              # bieu do o Tong quan, ke ca hom nay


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
    if e.loai == GHI_TAY and not (loai == "anh" and (e.chi_tiet or {}).get("co_anh")):
        return "khong_kem"
    if e.bat_dau_luc < nay - timedelta(days=luu_ngay):
        return "da_xoa"
    tat_ngang = (e.chi_tiet or {}).get("ly_do_dong") == TAT_DOT_NGOT  # tep chua ghi luc do da mat han
    return "dang_ghi" if nay - e.tao_luc < DANG_GHI and not tat_ngang else "khong_ghi_duoc"


def su_kien_json(e: SuKienViPham, tz, user: User, luu_ngay: int) -> dict:
    ct, gioi_han = e.chi_tiet or {}, pham_vi_to(user) is not None
    return {"id": e.id, "camera": None if e.camera is None else {"id": e.camera_id, "ten": e.camera.ten}, "loai": e.loai,
            "cong_nhan": _nguoi(e.worker),
            "danh_tinh": e.danh_tinh, "diem": e.diem, "nguoi_ai_doan": None if gioi_han else _nguoi(e.ai_doan),
            "mon_thieu": e.mon_thieu, "bat_dau_luc": _iso(e.bat_dau_luc, tz), "ket_thuc_luc": _iso(e.ket_thuc_luc, tz),
            "dang_mo": e.ket_thuc_luc is None, "ly_do_dong": ct.get("ly_do_dong"), "trang_thai": e.trang_thai,
            "so_lan_lap": len(ct.get("lap_lai") or []),
            "anh": f"/api/vi-pham/{e.id}/anh" if e.anh else None,
            "clip": f"/api/vi-pham/{e.id}/clip" if e.clip and not gioi_han else None,
            "ly_do_khong_anh": _vi_sao_khong_co(e, "anh", luu_ngay),
            "ly_do_khong_clip": "khong_duoc_xem" if gioi_han and e.loai != GHI_TAY else _vi_sao_khong_co(e, "clip", luu_ngay),
            "loai_ghi_tay": e.loai_ghi_tay, "mo_ta": e.mo_ta, "nguoi_ghi": ten_nguoi_dung(e.nguoi_ghi_user),
            "ghi_luc": _iso(e.tao_luc, tz) if e.loai == GHI_TAY else None, "nguoi_xac_minh": ten_nguoi_dung(e.nguoi_xac_minh_user),
            "xac_minh_luc": _iso(e.xac_minh_luc, tz), "ly_do_xac_minh": e.ly_do_xac_minh, "da_sua_nguoi": da_sua_nguoi(e),
            "bien_ban": {"id": e.bien_ban.id, "so": e.bien_ban.so, "trang_thai": e.bien_ban.trang_thai} if trong_bien_ban(e) else None,
            "hanh_dong": hanh_dong_duoc(e, user)}


def _su_kien(db: Session, su_kien_id: int, user: User) -> SuKienViPham:
    e = db.get(SuKienViPham, su_kien_id)
    if e is None or e.loai == CHUA_CHAM_CONG:
        raise HTTPException(404, f"Không có sự kiện vi phạm id={su_kien_id}")
    to = pham_vi_to(user)
    if to is not None and (e.worker is None or e.worker.team_id != to):
        raise HTTPException(403, KHONG_THUOC_TO)
    return e


def _cua_to(stmt: Select, user: User) -> Select:
    to = pham_vi_to(user)
    return stmt if to is None else stmt.where(SuKienViPham.worker_id.in_(select(Worker.id).where(Worker.team_id == to)))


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
                    bo_bao_nham: bool = Query(False, description="Không lấy vi phạm báo nhầm"),
                    trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                    user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Sự kiện vi phạm, mới nhất trước. Tổ trưởng: sự kiện của công nhân tổ mình. so_bao_nham: số báo nhầm nằm trong tong."""
    st, tz = _state(request), _tz(request)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    stmt = _cua_to(select(SuKienViPham).where(SuKienViPham.loai != CHUA_CHAM_CONG), user)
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
    if bo_bao_nham:
        stmt = stmt.where(SuKienViPham.trang_thai != BAO_NHAM)
    s = stmt.subquery()
    tong, bao_nham = db.execute(select(func.count(), func.count(case((s.c.trang_thai == BAO_NHAM, 1)))).select_from(s)).one()
    E = SuKienViPham
    ds = db.scalars(stmt.options(*map(selectinload, (E.camera, E.worker, E.ai_doan, E.nguoi_ghi_user, E.nguoi_xac_minh_user, E.bien_ban)))
                    .order_by(SuKienViPham.bat_dau_luc.desc(), SuKienViPham.id.desc())
                    .offset((trang - 1) * so_dong).limit(so_dong)).all()
    return {"tong": tong, "so_bao_nham": bao_nham, "trang": trang, "so_dong": so_dong, "so_trang": (tong + so_dong - 1) // so_dong,
            "ds": [su_kien_json(e, tz, user, st.settings["giam_sat"]["luu_anh_ngay"]) for e in ds]}


@router.get("/vi-pham/cho-xac-minh", tags=["vi pham"], dependencies=[Depends(yeu_cau(VI_PHAM_XAC_MINH))])
def count_waiting_violations(db: Session = Depends(get_db)):
    """Số vi phạm chờ xác minh của mọi ngày."""
    return {"so": db.scalar(select(func.count(SuKienViPham.id)).where(SuKienViPham.trang_thai == CHO_XAC_MINH,
                                                                      SuKienViPham.loai != CHUA_CHAM_CONG))}


@router.get("/vi-pham/theo-ngay", tags=["vi pham"])
def count_violations_by_day(request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Số vi phạm Đúng theo từng loại của 7 ngày gần nhất, hôm nay ở cuối, ngày không có vi phạm thì bằng 0. Ngày tính theo giờ Việt Nam lúc vi
    phạm bắt đầu. Tổ trưởng: vi phạm của công nhân tổ mình."""
    E, tz, nay = SuKienViPham, _tz(request), _hom_nay(request)
    cac_ngay = [nay - timedelta(days=i) for i in reversed(range(SO_NGAY_BIEU_DO))]
    dau, cuoi = cham_cong.khoang_ngay(cac_ngay[0], tz)[0], cham_cong.khoang_ngay(nay, tz)[1]
    # dem theo ngay o day, khong bang ham ngay gio cua CSDL: cot luu gio UTC, moi CSDL doi mui gio mot kieu
    dem = Counter((luc.astimezone(tz).date(), loai) for loai, luc in db.execute(
        _cua_to(select(E.loai, E.bat_dau_luc).where(E.trang_thai == DUNG, E.bat_dau_luc >= dau, E.bat_dau_luc < cuoi), user)))
    return {"ds": [{"ngay": ngay.isoformat(), **{loai: dem[ngay, loai] for loai in get_args(LOAI)}} for ngay in cac_ngay]}


class XacMinhIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=TOI_DA_MOT_LAN, description="Số của các vi phạm")
    hanh_dong: Literal["dung", "bao_nham", "sua_nguoi", "mo_lai"]
    worker_id: int | None = Field(None, description="Công nhân vi phạm, bắt buộc khi sửa người")
    ly_do: str | None = Field(None, max_length=500, description="Bắt buộc khi báo nhầm, mở lại")
    dang_thay: TRANG_THAI | None = Field(None, description="Trạng thái người dùng đang nhìn thấy; đã khác đi thì trả 409")


@router.post("/vi-pham/xac-minh", tags=["vi pham"])
def verify_violations(body: XacMinhIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Xác nhận đúng, báo nhầm, sửa người (đồng thời xác nhận đúng), mở lại (chỉ quản trị). Làm được tất cả hoặc không làm gì; người khác
    vừa xử lý trước thì trả 409."""
    if body.hanh_dong == MO_LAI and not la_quan_tri(user):
        raise HTTPException(403, "Chỉ quản trị mở lại được vi phạm đã xử lý")
    theo_to = xu_ly_vi_pham.xac_minh(db, user, body.ids, body.hanh_dong, _tz(request), body.worker_id, body.ly_do, body.dang_thay)
    for to, ids in theo_to.items():
        _state(request).events.publish_threadsafe({"loai": "vi_pham", "thay_doi": ["xac_minh"], "ids": ids}, to)
    return {"so": len(set(body.ids))}


@router.post("/vi-pham/ghi-tay", status_code=201, tags=["vi pham"])
def record_violation(request: Request, loai: Literal[tuple(LOAI_GHI_TAY)] = Form(), worker_id: int = Form(),
                     luc: datetime = Form(description="Giờ Việt Nam, ví dụ 2026-12-31T09:15"), mo_ta: str | None = Form(None, max_length=1000),
                     anh: UploadFile | None = File(None, description="JPG, PNG; chỉ chụp người vi phạm"), db: Session = Depends(get_db),
                     user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Ghi vi phạm camera không thấy. Ghi xong là vi phạm đúng, không phải xác minh lại. Ảnh được lưu lại thành JPG, không giữ vị trí chụp."""
    st, tz = _state(request), _tz(request)
    max_mb, luu_ngay = st.settings["web"]["max_upload_mb"], st.settings["giam_sat"]["luu_anh_ngay"]
    hinh = None if anh is None else xu_ly_vi_pham.doc_anh(anh.file.read(int(max_mb * 1024 * 1024) + 1), max_mb)
    e = xu_ly_vi_pham.ghi_tay(db, user, loai, worker_id, luc, mo_ta, hinh, st.thu_muc_giam_sat, luu_ngay, tz)
    st.events.publish_threadsafe({"loai": "vi_pham", "thay_doi": ["ghi_tay"], "ids": [e.id]}, e.worker.team_id)
    return su_kien_json(e, tz, user, luu_ngay)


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
