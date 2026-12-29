"""Phat su kien toi cac WebSocket dang ket noi (/ws/events, DE_TAI.md muc 8).

Moi trinh duyet ket noi co 1 hang doi (asyncio.Queue). FastAPI chay trong 1 event loop (asyncio), con GateWorker chay
trong thread nen: thread khong duoc dung truc tiep vao hang doi cua event loop, nen publish_threadsafe() gui coroutine
publish() sang event loop bang asyncio.run_coroutine_threadsafe (loop lay luc ung dung khoi dong).

Loc nguoi nhan (docs/VIEC_TREO.md muc 15): moi loai su kien can 1 ma quyen, khai bao o QUYEN_SU_KIEN. Muc quyen "to_minh"
(to truong) chi nhan su kien cua to minh. Ma to la tham so rieng cua publish(), KHONG nam trong noi dung gui trinh duyet.
"""
import asyncio
import logging
from dataclasses import dataclass

from app.models import User
from app.quyen import CO, GIAM_SAT_XEM, MAN_HINH_CONG, TO, VI_PHAM_XEM, pham_vi_to, quyen_cua

log = logging.getLogger("uvicorn.error")

# Noi DUY NHAT khai bao: loai su kien -> ma quyen can co (app/quyen.py). Loai khong co o day -> khong gui cho ai.
QUYEN_SU_KIEN = {
    "luot": MAN_HINH_CONG,
    "trang_thai": MAN_HINH_CONG,
    "vi_pham": VI_PHAM_XEM,
    "giam_sat_trang_thai": GIAM_SAT_XEM,
}


@dataclass(frozen=True)
class NguoiNhan:
    """Thong tin toi thieu de loc, chep ra luc ket noi va moi lan kiem lai (app/ket_noi.py); khong giu User hay phien CSDL."""
    quyen: dict[str, str]  # {ma quyen: muc CO / TO}
    to: int | None         # pham_vi_to: None = moi to

    @classmethod
    def tu_tai_khoan(cls, user: User) -> "NguoiNhan":
        return cls(quyen=quyen_cua(user), to=pham_vi_to(user))

    def duoc_nhan(self, ma_quyen: str, to: int | None) -> bool:
        muc = self.quyen.get(ma_quyen)
        if muc == TO:
            return to is not None and to == self.to
        return muc == CO

    def chi(self, ma_quyen: str) -> "NguoiNhan":
        """Van nguoi nay nhung chi con mot quyen."""
        return NguoiNhan({k: v for k, v in self.quyen.items() if k == ma_quyen}, self.to)


class Broadcaster:
    def __init__(self, queue_size: int = 100):
        self.queue_size = queue_size
        self.loop: asyncio.AbstractEventLoop | None = None
        self._queues: dict[asyncio.Queue, NguoiNhan] = {}

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def subscribe(self, nguoi: NguoiNhan) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=self.queue_size)
        self._queues[q] = nguoi
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._queues.pop(q, None)

    def doi_nguoi(self, q: asyncio.Queue, nguoi: NguoiNhan) -> None:
        """Quyen hoac to cua ket noi dang mo da doi. Tin dang cho trong hang cung loc lai; hang khong ghi to cua tin nen nguoi bi gioi han
        theo to thi bo het tin theo to dang cho."""
        if q not in self._queues:
            return
        self._queues[q] = nguoi
        for _ in range(q.qsize()):
            event = q.get_nowait()
            if nguoi.duoc_nhan(QUYEN_SU_KIEN.get(event.get("loai")), None):
                q.put_nowait(event)

    @property
    def clients(self) -> int:
        return len(self._queues)

    async def publish(self, event: dict, to: int | None = None) -> None:
        """Chay trong event loop. to: id to cua su kien, chi de loc (None = khong ro to: nguoi bi gioi han theo to khong
        nhan). Trinh duyet doc cham, hang doi day -> bo su kien cu nhat."""
        ma_quyen = QUYEN_SU_KIEN.get(event.get("loai"))
        if ma_quyen is None:
            log.warning("SafeGate: loai su kien %r chua khai bao trong QUYEN_SU_KIEN (app/events.py), khong gui cho ai",
                        event.get("loai"))
            return
        for q, nguoi in list(self._queues.items()):
            if not nguoi.duoc_nhan(ma_quyen, to):
                continue
            if q.full():
                q.get_nowait()
            q.put_nowait(event)

    def publish_threadsafe(self, event: dict, to: int | None = None):
        """Goi tu thread khac (GateWorker). Tra ve Future (test cho duoc), loop chua chay thi bo qua."""
        if self.loop is None or self.loop.is_closed():
            return None
        return asyncio.run_coroutine_threadsafe(self.publish(event, to), self.loop)
