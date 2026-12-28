"""WebSocket /ws/events (DE_TAI.md muc 8): moi luot kiem tra xong -> 1 su kien {"loai": "luot", ...};
trang thai cong doi (khoi dong, loi, CHO/KIEM_TRA) -> {"loai": "trang_thai", ...}. Can dang nhap (cookie phien) va
quyen man_hinh_cong.xem (DA2: kiem tra trong ham vi WebSocket khong dung dependency HTTP; khong du -> dong 1008).
Su kien nao toi nguoi nao: app/events.py loc theo quyen va to, lay MOT LAN luc ket noi."""
import asyncio

from fastapi import APIRouter, WebSocket

from app.auth import session_user
from app.events import NguoiNhan
from app.quyen import MAN_HINH_CONG, duoc_dung

router = APIRouter()


def status_event(gate) -> dict:
    return {"loai": "trang_thai", **gate.status()}


def nguoi_ket_noi(websocket: WebSocket) -> NguoiNhan | None:
    """Quyen va to cua nguoi dang ket noi; None = khong duoc xem. Phien CSDL va User khong ra khoi ham nay."""
    with websocket.app.state.db.session() as db:
        user = session_user(websocket.session, db)
        return NguoiNhan.tu_tai_khoan(user) if duoc_dung(user, MAN_HINH_CONG) else None


@router.websocket("/ws/events")
async def events_ws(websocket: WebSocket):
    state = websocket.app.state
    nguoi = nguoi_ket_noi(websocket)
    if nguoi is None:
        await websocket.close(code=1008, reason="Chua dang nhap hoac khong co quyen")  # 1008: vi pham chinh sach
        return
    await websocket.accept()
    q = state.events.subscribe(nguoi)

    async def send_events():
        await websocket.send_json(status_event(state.gate))  # trang thai hien tai ngay khi ket noi
        while True:
            await websocket.send_json(await q.get())

    async def wait_close():  # trinh duyet dong tab -> receive bao WebSocketDisconnect
        while True:
            await websocket.receive_text()

    tasks = [asyncio.create_task(send_events()), asyncio.create_task(wait_close()),
             asyncio.create_task(state.shutting_down.wait())]  # ung dung dang tat -> dong ket noi
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in done:
            t.exception()  # doc loi cua task da xong (thuong la WebSocketDisconnect) de asyncio khong canh bao
        if tasks[2] in done:  # ung dung dang tat: bao trinh duyet "may chu tat" (1001); trinh duyet se tu ket noi lai
            await websocket.close(code=1001)
    finally:
        for t in tasks:
            t.cancel()
        state.events.unsubscribe(q)


async def watch_gate_status(gate, events, interval: float = 0.2) -> None:
    """Chay nen trong event loop: trang thai cong doi thi phat su kien (man hinh cong hien 'tam gian doan')."""
    last = None
    while True:
        st = gate.status()
        key = (st["trang_thai"], st["loi"], st["pha"])
        if key != last:
            last = key
            await events.publish({"loai": "trang_thai", **st})
        await asyncio.sleep(interval)
