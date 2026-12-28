"""Luong hinh truc tiep /stream/gate (DE_TAI.md muc 8): MJPEG (multipart/x-mixed-replace) - trinh duyet hien bang
the <img src="/stream/gate">. Khoang gate.stream_fps khung/giay; ve vung kiem tra, dang kiem tra thi ve them khung
nguoi va khung mat. Camera chua chay -> anh bao trang thai. Can dang nhap va quyen man_hinh_cong.xem (DA2).
Phien CSDL chi dung de kiem quyen, dong truoc khi phat hinh: nguoi xem lau khong giu ket noi (VIEC_TREO.md muc 16)."""
import asyncio

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db import get_db
from app.quyen import MAN_HINH_CONG, yeu_cau

router = APIRouter(dependencies=[Depends(yeu_cau(MAN_HINH_CONG))], tags=["cong"])
BOUNDARY = "frame"


def mjpeg_part(jpeg: bytes) -> bytes:
    return (f"--{BOUNDARY}\r\nContent-Type: image/jpeg\r\nContent-Length: {len(jpeg)}\r\n\r\n").encode() + jpeg + b"\r\n"


@router.get("/stream/gate")
async def stream_gate(request: Request, so_khung: int = Query(0, ge=0, description="0 = phát mãi (dùng để thử)"),
                      db: Session = Depends(get_db)):
    gate = request.app.state.gate
    period = 1.0 / request.app.state.settings["gate"]["stream_fps"]
    stopping = request.app.state.shutting_down

    async def frames():
        sent = 0
        while (not so_khung or sent < so_khung) and not stopping.is_set():  # ung dung dang tat -> dung
            if await request.is_disconnected():
                break
            jpeg = await run_in_threadpool(gate.render_frame)  # ve + nen JPEG ngoai event loop
            yield mjpeg_part(jpeg)
            sent += 1
            await asyncio.sleep(period)

    # Cung phien ma buoc kiem quyen da dung. FastAPI chi dong phien cua get_db khi tra loi XONG, ma luong hinh thi phat
    # mai: tu dong o day de tra ket noi ve kho.
    db.close()
    return StreamingResponse(frames(), media_type=f"multipart/x-mixed-replace; boundary={BOUNDARY}",
                             headers={"Cache-Control": "no-store"})
