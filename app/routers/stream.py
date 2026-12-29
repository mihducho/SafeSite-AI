"""Luong hinh truc tiep /stream/gate (DE_TAI.md muc 8): MJPEG (multipart/x-mixed-replace) - trinh duyet hien bang
the <img src="/stream/gate">. Khoang gate.stream_fps khung/giay; ve vung kiem tra, dang kiem tra thi ve them khung
nguoi va khung mat. Camera chua chay -> anh bao trang thai. Can dang nhap va quyen man_hinh_cong.xem (DA2).
/stream/giam-sat (DA5, quyen giam_sat.xem): camera phong lab, ve khung va ten nguoi, do bao ho; chi gui khi co khung moi.
Phien CSDL chi dung de kiem quyen, dong truoc khi phat hinh: nguoi xem lau khong giu ket noi (VIEC_TREO.md muc 16).
Tai khoan bi khoa hay mat quyen trong luc xem: luong hinh ket thuc sau vai giay (app/ket_noi.py)."""
import asyncio
import time

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import get_db
from app.events import NguoiNhan
from app.models import User
from app.quyen import GIAM_SAT_XEM, MAN_HINH_CONG, yeu_cau

XEM_CONG, XEM_GIAM_SAT = yeu_cau(MAN_HINH_CONG), yeu_cau(GIAM_SAT_XEM)
router = APIRouter(dependencies=[Depends(XEM_CONG)], tags=["cong"])
giam_sat_router = APIRouter(dependencies=[Depends(XEM_GIAM_SAT)], tags=["giam sat"])
BOUNDARY = "frame"
NHIP_GIAM_SAT = 0.1     # bao lau xem da co khung giam sat moi chua (giam sat chay khoang 5 khung/giay)
GUI_LAI_GIAY = 1.0      # khong co khung moi (anh thong bao): gui lai, vi trinh duyet chi hien mot anh khi nhan phan dau cua anh sau
CHUA_KIEM_LAI = "Tạm dừng hình: chưa kiểm tra lại được tài khoản"
HET_QUYEN = "Tài khoản này không còn được xem giám sát"


def mjpeg_part(jpeg: bytes) -> bytes:
    return (f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n").encode() + jpeg + b"\r\n"


def _phat(request: Request, user: User, db: Session, can: str, lay_anh, period: float, so_khung: int, het_quyen=None) -> StreamingResponse:
    """lay_anh(ket noi) -> JPEG, None = chua co anh moi. can: ma quyen de duoc xem tiep. het_quyen(): anh cuoi khi bi ngat."""
    state, user_id, nguoi = request.app.state, user.id, NguoiNhan.tu_tai_khoan(user)

    async def frames():
        sent = 0
        with state.ket_noi.mo(user_id, nguoi, can) as kn:
            # ung dung dang tat, tai khoan bi khoa -> dung
            while (not so_khung or sent < so_khung) and not state.shutting_down.is_set() and not kn.bi_ngat.is_set():
                if await request.is_disconnected():
                    return
                jpeg = await lay_anh(kn)
                if jpeg is not None:
                    yield mjpeg_part(jpeg)
                    sent += 1
                await asyncio.sleep(period)
            if kn.bi_ngat.is_set() and het_quyen is not None:
                yield mjpeg_part(await run_in_threadpool(het_quyen))

    # Cung phien ma buoc kiem quyen da dung. FastAPI chi dong phien cua get_db khi tra loi XONG, ma luong hinh thi phat
    # mai: tu dong o day de tra ket noi ve kho.
    db.close()
    return StreamingResponse(frames(), media_type=f"multipart/x-mixed-replace; boundary={BOUNDARY}",
                             headers={"Cache-Control": "no-store"})


@router.get("/stream/gate")
async def stream_gate(request: Request, so_khung: int = Query(0, ge=0, description="0 = phát mãi (dùng để thử)"),
                      user: User = Depends(XEM_CONG), db: Session = Depends(get_db)):
    gate = request.app.state.gate

    async def lay_anh(_):
        return await run_in_threadpool(gate.render_frame)  # ve + nen JPEG ngoai event loop
    return _phat(request, user, db, MAN_HINH_CONG, lay_anh, 1.0 / request.app.state.settings["gate"]["stream_fps"], so_khung)


@giam_sat_router.get("/stream/giam-sat")
async def stream_giam_sat(request: Request, so_khung: int = Query(0, ge=0, description="0 = phát mãi (dùng để thử)"),
                          user: User = Depends(XEM_GIAM_SAT), db: Session = Depends(get_db)):
    giam_sat, cu, luc = request.app.state.giam_sat, None, 0.0

    async def lay_anh(kn):
        nonlocal cu, luc
        jpeg = await (run_in_threadpool(giam_sat.hinh) if kn.duoc(GIAM_SAT_XEM) else run_in_threadpool(giam_sat.anh_bao, CHUA_KIEM_LAI))
        if jpeg is cu and time.monotonic() - luc < GUI_LAI_GIAY:
            return None
        cu, luc = jpeg, time.monotonic()
        return jpeg
    return _phat(request, user, db, GIAM_SAT_XEM, lay_anh, NHIP_GIAM_SAT, so_khung, lambda: giam_sat.anh_bao(HET_QUYEN))
