"""API bien ban nhac nho (DA6 buoc 3; DE_TAI_DO_AN.md muc 6.8). Quy tac lap, chot, huy, dem lan nam o app/services/bien_ban.py.

Quyen: lap, sua, chot, tai ban ky, huy can vi_pham.xac_minh. Danh sach, chi tiet, PDF, ban ky can vi_pham.xem; to truong chi xem bien ban cua
cong nhan dang o to minh. Tep nam trong paths.bien_ban, chi lay duoc qua hai API pdf va ban-ky o cuoi tep nay.

phien_ban: dau cua ban nguoi dung dang xem, gui kem moi thao tac. Nguoi khac vua doi thi tra 409 chu khong lam tren ban ho chua xem.
"""
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.auth import current_user
from app.db import get_db, utcnow
from app.models import BienBan, SuKienViPham, User, Worker
from app.quyen import VI_PHAM_XAC_MINH, VI_PHAM_XEM, kiem_tra_cong_nhan, pham_vi_to, yeu_cau
from app.routers.api import _iso, _state, _tz
from app.routers.giam_sat import _su_kien, su_kien_json
from app.services import bien_ban as bb
from app.services import cham_cong
from app.services.vi_pham import tep_trong
from app.services.xu_ly_vi_pham import TOI_DA_MOT_LAN

router = APIRouter(prefix="/api/bien-ban", tags=["bien ban"], dependencies=[Depends(current_user)])

KHONG_THUOC_TO = "Biên bản này không thuộc tổ của bạn"
KIEU_TEP = {"pdf": "application/pdf", "jpg": "image/jpeg", "png": "image/png"}
KHONG_LUU = {"Cache-Control": "no-store"}
VAN_BAN = 4000  # so chu toi da cua noi dung nhac nho, y kien nguoi lao dong


def _bien_ban(db: Session, bien_ban_id: int, user: User) -> BienBan:
    b = db.get(BienBan, bien_ban_id)
    if b is None:
        raise HTTPException(404, f"Không có biên bản id={bien_ban_id}")
    to = pham_vi_to(user)
    if to is not None and (b.worker is None or b.worker.team_id != to):
        raise HTTPException(403, KHONG_THUOC_TO)
    return b


def _dong(b: BienBan, tt: dict, lan: int | None, so_vi_pham: int, tz) -> dict:
    """Phan chung cua danh sach va chi tiet. Bien ban da chot: ten, to la ten, to luc chot."""
    return {"id": b.id, "so": b.so, "trang_thai": b.trang_thai, "cong_nhan": {"id": b.worker_id, **tt["cong_nhan"]}, "so_vi_pham": so_vi_pham,
            "vi_pham_luc": _iso(b.vi_pham_luc, tz), "lan_thu": lan, "muc_xu_ly": None if lan is None else bb.muc_xu_ly(lan),
            "nguoi_lap": tt["nguoi_lap"]["ten"], "tao_luc": _iso(b.tao_luc, tz), "chot_luc": _iso(b.chot_luc, tz), "ky_luc": _iso(b.ky_luc, tz),
            "pdf": f"/api/bien-ban/{b.id}/pdf" if b.pdf or b.trang_thai == bb.NHAP else None,
            "ban_ky": f"/api/bien-ban/{b.id}/ban-ky" if b.ban_ky else None}


def _vi_pham_da_luu(v: dict) -> dict:
    """Vi pham da luu trong bien ban, cung ten truong voi su_kien_json de giao dien hien mot kieu."""
    ghi, xac_minh = v["ghi"] or {}, v["xac_minh"] or {}
    return {k: v[k] for k in ("id", "loai", "loai_ghi_tay", "mo_ta", "mon_thieu", "bat_dau_luc", "ket_thuc_luc")} | {
        "dang_mo": v["ket_thuc_luc"] is None, "camera": v["camera"] and {"ten": v["camera"]}, "nguoi_ghi": ghi.get("ten"), "ghi_luc": ghi.get("luc"),
        "nguoi_xac_minh": xac_minh.get("ten"), "xac_minh_luc": xac_minh.get("luc"), "da_sua_nguoi": v["sua_nguoi"] is not None}


def _chi_tiet(request: Request, db: Session, b: BienBan, user: User) -> dict:
    st, tz, cd = _state(request), _tz(request), _state(request).bien_ban
    tt, lan = bb.xem(db, b, cd)
    hanh_dong, nhap = bb.hanh_dong_duoc(b, user), b.trang_thai == bb.NHAP
    ra = {**_dong(b, tt, lan, len(tt["vi_pham"]), tz), "cua_so_ngay": tt["cua_so_ngay"], "noi_dung": b.noi_dung,
          "y_kien_nguoi_lao_dong": b.y_kien_nguoi_lao_dong, "nguoi_chung_kien": b.nguoi_chung_kien, "nguoi_chot": tt.get("nguoi_chot"),
          "nguoi_nhan_ban_ky": tt.get("nguoi_nhan_ban_ky"), "loai_ban_ky": b.ban_ky and b.ban_ky.rsplit(".", 1)[1], "ly_do_huy": b.ly_do_huy,
          "nguoi_huy": tt.get("huy", {}).get("ten"), "huy_luc": tt.get("huy", {}).get("luc"), "hanh_dong": hanh_dong,
          "phien_ban": bb.phien_ban(b, tt, lan)}
    if ra["pdf"]:
        ra["pdf"] += f"?v={bb.dau_ban_in(b, tt, lan)}"
    if not nhap:
        return {**ra, "vi_pham": [_vi_pham_da_luu(v) for v in tt["vi_pham"]], "co_the_them": [], "chua_chot_duoc": None}
    ds, them = bb.cac_vi_pham(db, b), bb.co_the_them(db, b) if bb.SUA in hanh_dong else []
    da_chot = bb.cac_luc_da_chot(db, {b.worker_id})[b.worker_id]
    vi_pham, co_the_them = ([_vi_pham_chon(e, da_chot, st, tz, user) for e in x] for x in (ds, them))
    return {**ra, "vi_pham": vi_pham, "co_the_them": co_the_them, "chua_chot_duoc": bb.chua_chot_duoc(ds)}


def _vi_pham_chon(e: SuKienViPham, da_chot: list, st, tz, user: User) -> dict:
    """lan_thu, muc_xu_ly: cua bien ban co e la vi pham moi nhat; giao dien lay cua vi pham moi nhat dang duoc chon."""
    lan = bb.dem_lan(da_chot, e.bat_dau_luc, st.bien_ban.cua_so_ngay)
    return {**su_kien_json(e, tz, user, st.settings["giam_sat"]["luu_anh_ngay"]), "lan_thu": lan, "muc_xu_ly": bb.muc_xu_ly(lan)}


def _xong(request: Request, db: Session, b: BienBan, user: User, them: set[int] = frozenset()) -> dict:
    """Bao cac man hinh dang mo tai lai, tra ve chi tiet moi. them: vi pham vua bi bo ra khoi bien ban."""
    ra = _chi_tiet(request, db, b, user)
    _state(request).events.publish_threadsafe({"loai": "vi_pham", "thay_doi": ["bien_ban"], "ids": sorted({v["id"] for v in ra["vi_pham"]} | them)},
                                              b.worker.team_id if b.worker else None)
    return ra


@router.get("/goi-y")
def suggest_violations(request: Request, vi_pham_id: int = Query(description="Vi phạm đang xem"), db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Trước khi lập: các vi phạm đúng của người đó trong cùng ngày, chưa nằm trong biên bản nào; bản nháp người đó đang có."""
    st, tz = _state(request), _tz(request)
    ds, ban_nhap = bb.goi_y(db, e := _su_kien(db, vi_pham_id, user), st.bien_ban)
    da_chot = bb.cac_luc_da_chot(db, {e.worker_id})[e.worker_id]
    return {"cong_nhan": {"id": e.worker_id, "ma": e.worker.code, "ten": e.worker.full_name}, "cua_so_ngay": st.bien_ban.cua_so_ngay,
            "ban_nhap_id": ban_nhap and ban_nhap.id, "ds": [_vi_pham_chon(x, da_chot, st, tz, user) for x in ds]}


@router.get("/lan-thu")
def count_minutes(cong_nhan_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Số biên bản đã chốt của một người trong cua_so_ngay ngày qua; hôm nay vi phạm tiếp thì biên bản là lần thứ mấy, mức xử lý nào."""
    w, cua_so = db.get(Worker, cong_nhan_id), _state(request).bien_ban.cua_so_ngay
    kiem_tra_cong_nhan(user, w)
    if w is None:
        raise HTTPException(404, f"Không có công nhân id={cong_nhan_id}")
    lan = bb.dem_lan(bb.cac_luc_da_chot(db, {w.id})[w.id], utcnow(), cua_so)
    return {"cua_so_ngay": cua_so, "so_da_chot": lan - 1, "lan_toi": lan, "muc_xu_ly": bb.muc_xu_ly(lan)}


@router.get("")
def list_minutes(request: Request, trang_thai: Literal["nhap", "cho_ky", "da_ky", "huy"] | None = None, cong_nhan_id: int | None = None,
                 so: str | None = Query(None, max_length=20, description="Một phần của số biên bản"),
                 tu: date | None = Query(None, description="Ngày vi phạm, từ"), den: date | None = Query(None, description="Ngày vi phạm, đến hết"),
                 trang: int = Query(1, ge=1), so_dong: int | None = Query(None, ge=1), db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Biên bản, mới lập trước. Tổ trưởng: biên bản của công nhân tổ mình."""
    st, tz = _state(request), _tz(request)
    so_dong = min(so_dong or st.settings["web"]["page_size"], st.settings["web"]["max_page_size"])
    loc, to = [], pham_vi_to(user)
    if to is not None:
        loc.append(BienBan.worker_id.in_(select(Worker.id).where(Worker.team_id == to)))
    if trang_thai:
        loc.append(BienBan.trang_thai == trang_thai)
    if cong_nhan_id is not None:
        loc.append(BienBan.worker_id == cong_nhan_id)
    if so and so.strip():
        loc.append(BienBan.so.contains(so.strip(), autoescape=True))
    if tu:
        loc.append(BienBan.vi_pham_luc >= cham_cong.khoang_ngay(tu, tz)[0])
    if den:
        loc.append(BienBan.vi_pham_luc < cham_cong.khoang_ngay(den, tz)[1])
    tong = db.scalar(select(func.count(BienBan.id)).where(*loc))
    ds = db.scalars(select(BienBan).where(*loc).options(selectinload(BienBan.worker), selectinload(BienBan.nguoi_lap_user))
                    .order_by(BienBan.id.desc()).offset((trang - 1) * so_dong).limit(so_dong)).all()
    return {"tong": tong, "trang": trang, "so_dong": so_dong, "so_trang": (tong + so_dong - 1) // so_dong,
            "ds": [_dong(*x, tz) for x in bb.tom_tat(db, ds, st.bien_ban)]}


class LapIn(BaseModel):
    vi_pham_ids: list[int] = Field(min_length=1, max_length=TOI_DA_MOT_LAN, description="Vi phạm đúng của cùng một người")


@router.post("", status_code=201)
def create_minutes(body: LapIn, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Lập bản nháp. Mỗi người tối đa một bản nháp."""
    return _xong(request, db, bb.tao(db, user, body.vi_pham_ids, _state(request).bien_ban), user)


@router.get("/{bien_ban_id}")
def get_minutes(bien_ban_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    return _chi_tiet(request, db, _bien_ban(db, bien_ban_id, user), user)


class PhienBanIn(BaseModel):
    phien_ban: str = Field(max_length=40, description="phien_ban của bản đang xem; đã khác đi thì trả 409")


class SuaIn(PhienBanIn):
    vi_pham_ids: list[int] | None = Field(None, min_length=1, max_length=TOI_DA_MOT_LAN, description="Cả danh sách mới; không gửi = giữ nguyên")
    noi_dung: str | None = Field(None, max_length=VAN_BAN)
    y_kien_nguoi_lao_dong: str | None = Field(None, max_length=VAN_BAN)
    nguoi_chung_kien: str | None = Field(None, max_length=200)


class HuyIn(PhienBanIn):
    ly_do: str = Field(max_length=500)


@router.patch("/{bien_ban_id}")
def update_minutes(bien_ban_id: int, body: SuaIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Sửa bản nháp: thêm, bỏ vi phạm; nội dung nhắc nhở, ý kiến người lao động, người chứng kiến."""
    b = _bien_ban(db, bien_ban_id, user)
    cu = {e.id for e in bb.cac_vi_pham(db, b)}
    return _xong(request, db, bb.sua(db, user, b.id, body.model_dump(exclude_unset=True, exclude={"phien_ban"}), body.phien_ban,
                                     _state(request).bien_ban), user, cu)


@router.post("/{bien_ban_id}/chot")
def finalize_minutes(bien_ban_id: int, body: PhienBanIn, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Chốt để in: cấp số, lưu PDF, khoá nội dung."""
    return _xong(request, db, bb.chot(db, user, _bien_ban(db, bien_ban_id, user).id, body.phien_ban, _state(request).bien_ban), user)


@router.post("/{bien_ban_id}/ban-ky")
def upload_signed_minutes(bien_ban_id: int, request: Request, file: UploadFile = File(description="PDF, JPG hoặc PNG"),
                          phien_ban: str = Form(max_length=40), db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Tải lên bản đã ký. Sau đó biên bản không huỷ được nữa."""
    max_mb = _state(request).settings["web"]["max_upload_mb"]
    b, du_lieu = _bien_ban(db, bien_ban_id, user), file.file.read(int(max_mb * 1024 * 1024) + 1)
    return _xong(request, db, bb.nhan_ban_ky(db, user, b.id, du_lieu, file.filename, max_mb, phien_ban, _state(request).bien_ban), user)


@router.post("/{bien_ban_id}/huy")
def cancel_minutes(bien_ban_id: int, body: HuyIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(VI_PHAM_XAC_MINH))):
    """Huỷ bản nháp hoặc biên bản chờ ký. Số đã cấp không dùng lại; các vi phạm lập biên bản khác được."""
    return _xong(request, db, bb.huy(db, user, _bien_ban(db, bien_ban_id, user).id, body.ly_do, body.phien_ban, _state(request).bien_ban), user)


# ---------- tep ----------
def _gui_tep(request: Request, db: Session, rel: str | None, ten: str) -> Response:
    db.close()  # tra ket noi CSDL truoc khi gui tep, nhu _tra_tep cua giam_sat.py
    tep = tep_trong(_state(request).bien_ban.thu_muc, rel) if rel else None
    if tep is None or not tep.is_file():
        raise HTTPException(404, "Không thấy tệp này của biên bản")
    return FileResponse(tep, media_type=KIEU_TEP[tep.suffix[1:]], filename=f"{ten}{tep.suffix}", content_disposition_type="inline", headers=KHONG_LUU)


@router.get("/{bien_ban_id}/pdf")
def minutes_pdf(bien_ban_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    """Đã chốt: đúng tệp đã lưu lúc chốt. Bản nháp: vẽ lúc xem, có chữ BẢN NHÁP. Huỷ sau khi chốt: có chữ ĐÃ HUỶ."""
    b = _bien_ban(db, bien_ban_id, user)
    if b.trang_thai in bb.DA_CHOT or b.trang_thai == bb.HUY and not b.pdf:
        return _gui_tep(request, db, b.pdf, b.so or "")
    ten = b.so or f"ban-nhap-{b.id}"
    return Response(bb.pdf_ve_lai(db, b, _state(request).bien_ban), media_type=KIEU_TEP["pdf"],
                    headers={**KHONG_LUU, "Content-Disposition": f'inline; filename="{ten}.pdf"'})


@router.get("/{bien_ban_id}/ban-ky")
def signed_minutes(bien_ban_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(yeu_cau(VI_PHAM_XEM))):
    b = _bien_ban(db, bien_ban_id, user)
    return _gui_tep(request, db, b.ban_ky, f"{b.so}-da-ky")
