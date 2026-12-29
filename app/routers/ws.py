"""WebSocket /ws/events (DE_TAI.md muc 8): moi luot kiem tra xong -> 1 su kien {"loai": "luot", ...};
trang thai cong doi (khoi dong, loi, CHO/KIEM_TRA) -> {"loai": "trang_thai", ...}. Can dang nhap (cookie phien) va
quyen man_hinh_cong.xem (DA2: kiem tra trong ham vi WebSocket khong dung dependency HTTP; khong du -> dong 1008).
DA5: "vi_pham" (app/services/vi_pham.py gui sau khi luu CSDL) va "giam_sat_trang_thai".
Su kien nao toi nguoi nao: app/events.py loc theo quyen va to, kiem lai moi vai giay (app/ket_noi.py)."""
import asyncio

from fastapi import APIRouter, WebSocket
from starlette.concurrency import run_in_threadpool

from app.auth import session_user
from app.events import NguoiNhan
from app.quyen import MAN_HINH_CONG, duoc_dung

router = APIRouter()


def status_event(gate) -> dict:
    return {"loai": "trang_thai", **gate.status()}


def su_kien_giam_sat(giam_sat) -> dict:
    """Chi nhung gi trang Giam sat hien: khong co cau loi goc, khong co nguon hinh."""
    st = giam_sat.trang_thai()
    return {"loai": "giam_sat_trang_thai", **{k: st[k] for k in ("trang_thai", "mat_camera", "van_de", "khung_giay", "so_nguoi")}}


def nguoi_ket_noi(websocket: WebSocket) -> tuple[int, NguoiNhan] | None:
    """(id tai khoan, quyen va to) cua nguoi dang ket noi; None = khong duoc xem. Phien CSDL va User khong ra khoi ham nay."""
    with websocket.app.state.db.session() as db:
        user = session_user(websocket.session, db)
        return (user.id, NguoiNhan.tu_tai_khoan(user)) if duoc_dung(user, MAN_HINH_CONG) else None


@router.websocket("/ws/events")
async def events_ws(websocket: WebSocket):
    state = websocket.app.state
    ai = await run_in_threadpool(nguoi_ket_noi, websocket)
    if ai is None:
        await websocket.close(code=1008, reason="Chua dang nhap hoac khong co quyen")  # 1008: vi pham chinh sach
        return
    user_id, nguoi = ai
    await websocket.accept()
    q = state.events.subscribe(nguoi)

    async def send_events():
        await websocket.send_json(status_event(state.gate))  # trang thai hien tai ngay khi ket noi
        while True:
            await websocket.send_json(await q.get())

    async def wait_close():  # trinh duyet dong tab -> receive bao WebSocketDisconnect
        while True:
            await websocket.receive_text()

    ma_dong = None
    with state.ket_noi.mo(user_id, nguoi, MAN_HINH_CONG, lambda moi: state.events.doi_nguoi(q, moi)) as kn:
        tasks = [asyncio.create_task(viec) for viec in (send_events(), wait_close(), state.shutting_down.wait(), kn.bi_ngat.wait())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in done:
                t.exception()  # doc loi cua task da xong (thuong la WebSocketDisconnect) de asyncio khong canh bao
            if tasks[2] in done:    # ung dung dang tat: bao trinh duyet "may chu tat"; trinh duyet se tu ket noi lai
                ma_dong = 1001
            elif tasks[3] in done:  # tai khoan vua bi khoa: nhu luc chua dang nhap
                ma_dong = 1008
        finally:
            for t in tasks:
                t.cancel()
            state.events.unsubscribe(q)
    if ma_dong is not None:  # dong SAU khi da ngung gui: trinh duyet khong doc nua thi lenh dong co the phai cho
        await websocket.close(code=ma_dong)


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


async def theo_doi_giam_sat(giam_sat, events, interval: float = 1.0) -> None:
    """Nhu watch_gate_status, cho trang Giam sat: khung/giay va so nguoi doi lien tuc nen chi xet moi giay mot lan."""
    cu = None
    while True:
        moi = su_kien_giam_sat(giam_sat)
        if moi != cu:
            cu = moi
            await events.publish(moi)
        await asyncio.sleep(interval)
