"""Kiem lai tai khoan cua cac ket noi dang mo: WebSocket /ws/events, luong hinh /stream/... (docs/VIEC_TREO.md muc 17).

API thuong kiem quyen o moi lan goi. Ket noi dang mo chi kiem luc mo, roi co the mo ca ngay. Nen mot tac vu nen doc lai cac tai khoan dang co
ket noi moi KIEM_LAI_GIAY giay (mot cau SQL, phien CSDL ngan, chay o luong khac):
- bi khoa, bi xoa, phai doi mat khau, khong con quyen mo ket noi do: ngat;
- doi vai tro, doi to: loc theo quyen moi;
- CSDL loi hoac tra loi cham: chi giu quyen man hinh cong toi khi kiem lai duoc. Tin vi pham va hinh giam sat tam ngung, man hinh cong van chay.
May chu khong biet nguoi dung dang xuat hay het phien, vi phien nam trong cookie cua trinh duyet: giao dien tu dong ket noi khi dang xuat.
"""
import asyncio
import logging
from contextlib import contextmanager

from sqlalchemy import select

from app.db import Database
from app.events import NguoiNhan
from app.models import User
from app.quyen import MAN_HINH_CONG, duoc_dung

log = logging.getLogger("uvicorn.error")
KIEM_LAI_GIAY = 5.0  # tam


class KetNoi:
    """Mot ket noi dang mo. nguoi: quyen va to hien tai; bi_ngat: da toi luc phai dong."""

    def __init__(self, user_id: int, nguoi: NguoiNhan, can: str, khi_doi):
        self.user_id, self.nguoi, self.can, self.khi_doi = user_id, nguoi, can, khi_doi
        self.bi_ngat = asyncio.Event()

    def duoc(self, ma_quyen: str) -> bool:
        return ma_quyen in self.nguoi.quyen

    def dat(self, nguoi: NguoiNhan) -> None:
        if nguoi != self.nguoi:
            self.nguoi = nguoi
            self.khi_doi(nguoi)


class SoKetNoi:
    """Cac ket noi dang mo cua ung dung. Moi ham (tru _doc) chay trong event loop."""

    def __init__(self, db: Database):
        self.db = db
        self._ds: set[KetNoi] = set()
        self._loi = False

    @contextmanager
    def mo(self, user_id: int, nguoi: NguoiNhan, can: str, khi_doi=lambda nguoi: None):
        """can: ma quyen phai co thi moi duoc giu ket noi. khi_doi(nguoi): goi khi quyen hoac to doi."""
        k = KetNoi(user_id, nguoi, can, khi_doi)
        self._ds.add(k)
        try:
            yield k
        finally:
            self._ds.discard(k)

    def _doc(self, ids: set[int]) -> dict[int, NguoiNhan]:
        """Nhung tai khoan con dung duoc trong `ids`."""
        with self.db.session() as s:
            ds = s.scalars(select(User).where(User.id.in_(ids), User.is_active)).all()
            return {u.id: NguoiNhan.tu_tai_khoan(u) for u in ds if duoc_dung(u)}

    async def kiem_lai(self) -> None:
        ds = list(self._ds)
        if not ds:
            return
        try:  # to_thread: kho luong rieng, CSDL treo cung khong chiem luong cua cac yeu cau khac
            con = await asyncio.wait_for(asyncio.to_thread(self._doc, {k.user_id for k in ds}), KIEM_LAI_GIAY)
        except Exception as e:
            if not self._loi:
                log.warning("SafeGate: chua kiem lai duoc tai khoan dang ket noi (%s), tam ngung tin vi pham", type(e).__name__)
            self._loi = True
            for k in ds:
                k.dat(k.nguoi.chi(MAN_HINH_CONG))
            return
        self._loi = False
        for k in ds:
            nguoi = con.get(k.user_id)
            if nguoi is None or k.can not in nguoi.quyen:
                k.bi_ngat.set()
            else:
                k.dat(nguoi)

    async def chay(self) -> None:
        while True:
            await asyncio.sleep(KIEM_LAI_GIAY)
            await self.kiem_lai()
