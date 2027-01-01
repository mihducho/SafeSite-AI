"""API thong bao cua nguoi dang dang nhap: chuong tren thanh tren (DA6 buoc 4). Ai duoc bao viec gi: app/services/thong_bao.py.

Quyen vi_pham.xem, dung bang cac vai tro co the nhan thong bao. Moi nguoi chi thay va danh dau thong bao cua minh. Khong co loai tin WebSocket
rieng: tin "vi_pham" gui sau moi lan luu vi pham, chot hay huy bien ban da du de giao dien tai lai.
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db
from app.models import User
from app.quyen import VI_PHAM_XEM, yeu_cau
from app.routers.api import _iso, _state, _tz
from app.services import thong_bao as tb

router = APIRouter(prefix="/api/thong-bao", tags=["thong bao"], dependencies=[Depends(current_user)])


@router.get("")
def list_notifications(request: Request, so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Thông báo của người đang đăng nhập, mới nhất trước. da_huy: biên bản đã huỷ sau khi báo."""
    web = _state(request).settings["web"]
    chua_doc, tong, ds = tb.danh_sach(db, user, min(so_dong or web["page_size"], web["max_page_size"]))
    return {"chua_doc": chua_doc, "tong": tong, "ds": [_dong(x, _tz(request)) for x in ds]}


def _dong(x, tz) -> dict:
    tieu_de, noi_dung = tb.chu_web(x)
    return {"id": x.id, "loai": tb.BIEN_BAN if x.loai == tb.BIEN_BAN else tb.VI_PHAM, "tieu_de": tieu_de, "noi_dung": noi_dung, "duong_dan": x.duong_dan,
            "luc": _iso(x.tao_luc, tz), "da_doc": x.trang_thai == tb.DA_DOC, "da_huy": tb.da_huy(x)}


@router.post("/{thong_bao_id}/da-doc")
def mark_read(thong_bao_id: int, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Đánh dấu một thông báo là đã đọc."""
    if not tb.danh_dau_da_doc(db, user, thong_bao_id):
        raise HTTPException(404, "Không có thông báo này")
    return {"ok": True}


class DaDocHetIn(BaseModel):
    den_id: int = Field(description="id của thông báo mới nhất đang hiện: thông báo đến sau đó vẫn là chưa đọc")


@router.post("/da-doc-het")
def mark_all_read(body: DaDocHetIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Đánh dấu mọi thông báo của mình là đã đọc."""
    tb.danh_dau_het(db, user, body.den_id)
    return {"ok": True}
