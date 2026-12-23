"""API ho so an toan (DA3, PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 3; DE_TAI_DO_AN.md muc 5, 6.3, 6.9).

Quyen (app/quyen.py, ma tran DE_TAI_DO_AN.md muc 5):
- Nha thau: xem cong_nhan.xem (to truong: chi nha thau cua to minh); them, sua cong_nhan.sua.
- Danh muc chung chi: xem chung_chi.xem; them, sua chung_chi.sua.
- Chung chi cua cong nhan: xem chung_chi.xem (to truong: to minh); them, sua, thu hoi, tai tep chung_chi.sua.
- Kham suc khoe (DU LIEU SUC KHOE): moi API can suc_khoe.chi_tiet (quan tri, nhan su); vai tro khac 403.
- Hop dong: muc 5 chi co dong "Them, sua ... hop dong" -> xem va sua deu can cong_nhan.sua (quan tri, nhan su).
- Dieu kien vao lam: dieu_kien.xem; nguoi khong co suc_khoe.chi_tiet nhan ly do suc khoe dang chung.
- Cap phat do bao ho (DA3 muc 5, co cap_phat_bao_ho.bat; tat -> 404): xem chung_chi.xem (to truong: to minh); them,
  sua chung_chi.sua.
Tep scan: GET .../tep tra tep (khong cache) sau khi kiem tra quyen; POST .../tep (multipart, truong "file") thay tep.
Loi du lieu -> 400 cau tieng Viet (ho_so.HoSoError, main.py).
"""
from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.db import get_db
from app.models import (DANG_LAM, CapPhatBaoHo, ChungChi, HopDong, KhamSucKhoe, LoaiChungChi, NhaThau, Team, User,
                        Worker)
from app.quyen import (CHUNG_CHI_SUA, CHUNG_CHI_XEM, CONG_NHAN_SUA, CONG_NHAN_XEM, DIEU_KIEN_XEM, SUC_KHOE, co_quyen,
                       kiem_tra_cong_nhan, pham_vi_to, yeu_cau)
from app.routers.api import _get, _hom_nay, _iso, _state, _tz, _worker
from app.services import bao_ho, dieu_kien as dk, ho_so
from src.config import project_path

router = APIRouter(prefix="/api", dependencies=[Depends(current_user)])


# ---------- tien ich ----------
def thu_muc_ho_so(request: Request) -> Path:
    """paths.ho_so (mac dinh data/ho_so, khong dua vao git)."""
    return Path(_state(request).settings["paths"].get("ho_so") or project_path("data/ho_so"))


def _dk_cfg(request: Request) -> dict:
    return _state(request).settings.get("dieu_kien") or {}


def _con_ngay(han: date | None, hom_nay: date) -> int | None:
    return None if han is None else (han - hom_nay).days


def _d(x: date | None) -> str | None:
    return x.isoformat() if x else None


def _ten(u: User | None) -> str | None:
    return (u.full_name or u.username) if u is not None else None


def _tra_tep(request: Request, rel: str | None) -> FileResponse:
    if not rel:
        raise HTTPException(404, "Chưa có tệp scan")
    path = ho_so.duong_dan_tep(thu_muc_ho_so(request), rel)
    if not path.is_file():
        raise HTTPException(404, "Không thấy tệp scan")
    return FileResponse(path, media_type=ho_so.DUOI_TEP.get(path.suffix.lstrip("."), "application/octet-stream"),
                        headers={"Cache-Control": "no-store"})


def _doc_tep(request: Request, f: UploadFile) -> bytes:
    max_mb = _state(request).settings["web"]["max_upload_mb"]
    data = f.file.read(int(max_mb * 1024 * 1024) + 1)
    ho_so.kiem_tra_tep(data, f.filename, max_mb)  # sai loai / qua lon -> 400 truoc khi dung toi CSDL
    return data


# ---------- nha thau ----------
class NhaThauIn(BaseModel):
    ten: str = Field(min_length=1, max_length=150, examples=["Công ty TNHH Xây dựng An Phát"])
    ma_so_thue: str | None = Field(None, max_length=20, examples=["0312345678"])
    loai: Literal["chinh", "phu"] = "phu"
    nguoi_lien_he: str | None = Field(None, max_length=100)
    dien_thoai: str | None = Field(None, max_length=20)
    ghi_chu: str | None = Field(None, max_length=2000)
    dang_hoat_dong: bool = True


class NhaThauPatch(BaseModel):
    ten: str | None = Field(None, min_length=1, max_length=150)
    ma_so_thue: str | None = Field(None, max_length=20)
    loai: Literal["chinh", "phu"] | None = None
    nguoi_lien_he: str | None = Field(None, max_length=100)
    dien_thoai: str | None = Field(None, max_length=20)
    ghi_chu: str | None = Field(None, max_length=2000)
    dang_hoat_dong: bool | None = None


def nha_thau_json(nt: NhaThau, so_to: int = 0, so_cong_nhan: int = 0) -> dict:
    return {"id": nt.id, "ten": nt.ten, "ma_so_thue": nt.ma_so_thue, "loai": nt.loai,
            "ten_loai": ho_so.TEN_LOAI_NHA_THAU.get(nt.loai, nt.loai), "nguoi_lien_he": nt.nguoi_lien_he,
            "dien_thoai": nt.dien_thoai, "ghi_chu": nt.ghi_chu, "dang_hoat_dong": bool(nt.dang_hoat_dong),
            "so_to": so_to, "so_cong_nhan": so_cong_nhan}


@router.get("/nha-thau", tags=["ho so an toan"])
def list_contractors(db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_XEM))):
    """Nhà thầu kèm số tổ và số công nhân đang làm. Tổ trưởng: chỉ nhà thầu của tổ mình."""
    so_to = dict(db.execute(select(Team.nha_thau_id, func.count(Team.id)).group_by(Team.nha_thau_id)).all())
    so_cn = dict(db.execute(select(Team.nha_thau_id, func.count(Worker.id)).join(Worker, Worker.team_id == Team.id)
                            .where(Worker.status == DANG_LAM).group_by(Team.nha_thau_id)).all())
    q, to = select(NhaThau).order_by(NhaThau.ten, NhaThau.id), pham_vi_to(user)
    if to is not None:
        q = q.where(NhaThau.id.in_(select(Team.nha_thau_id).where(Team.id == to)))
    return {"ds": [nha_thau_json(nt, so_to.get(nt.id, 0), so_cn.get(nt.id, 0)) for nt in db.scalars(q)]}


@router.post("/nha-thau", status_code=201, tags=["ho so an toan"])
def create_contractor(body: NhaThauIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    return nha_thau_json(ho_so.tao_nha_thau(db, body.model_dump(), user))


@router.patch("/nha-thau/{nha_thau_id}", tags=["ho so an toan"])
def update_contractor(nha_thau_id: int, body: NhaThauPatch, db: Session = Depends(get_db),
                      user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    nt = ho_so.sua_nha_thau(db, _get(db, NhaThau, nha_thau_id, "nhà thầu"), body.model_dump(exclude_unset=True), user)
    return nha_thau_json(nt)


# ---------- danh muc chung chi ----------
class LoaiIn(BaseModel):
    ten: str = Field(min_length=1, max_length=200)
    ten_ngan: str | None = Field(None, max_length=60, description="Tên ngắn trên màn hình cổng, vd Thẻ an toàn nhóm 3")
    nhom_ap_dung: list[int] = Field(default_factory=list, description="Nhóm huấn luyện bắt buộc có (1–6); [] = không bắt buộc")
    thoi_han_thang: int | None = Field(None, description="Bỏ trống = không hết hạn")
    mo_ta: str | None = Field(None, max_length=2000)
    dang_dung: bool = True


class LoaiPatch(BaseModel):
    ten: str | None = Field(None, min_length=1, max_length=200)
    ten_ngan: str | None = Field(None, max_length=60)
    nhom_ap_dung: list[int] | None = None
    thoi_han_thang: int | None = None
    mo_ta: str | None = Field(None, max_length=2000)
    dang_dung: bool | None = None


def loai_json(lo: LoaiChungChi) -> dict:
    return {"id": lo.id, "ten": lo.ten, "ten_ngan": lo.ten_ngan, "ten_hien_thi": dk.ten_loai(lo),
            "nhom_ap_dung": lo.nhom_ap_dung or [], "thoi_han_thang": lo.thoi_han_thang, "mo_ta": lo.mo_ta,
            "dang_dung": bool(lo.dang_dung)}


@router.get("/loai-chung-chi", tags=["ho so an toan"], dependencies=[Depends(yeu_cau(CHUNG_CHI_XEM))])
def list_certificate_types(db: Session = Depends(get_db)):
    """Danh mục chứng chỉ (kể cả loại đã ngừng dùng: dang_dung = false)."""
    return {"ds": [loai_json(lo) for lo in db.scalars(select(LoaiChungChi).order_by(LoaiChungChi.id))],
            "ghi_chu": "Theo quy định hiện hành, cần đối chiếu văn bản gốc."}


@router.post("/loai-chung-chi", status_code=201, tags=["ho so an toan"])
def create_certificate_type(body: LoaiIn, db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    return loai_json(ho_so.tao_loai(db, body.model_dump(), user))


@router.patch("/loai-chung-chi/{loai_id}", tags=["ho so an toan"])
def update_certificate_type(loai_id: int, body: LoaiPatch, db: Session = Depends(get_db),
                            user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    lo = ho_so.sua_loai(db, _get(db, LoaiChungChi, loai_id, "loại chứng chỉ"), body.model_dump(exclude_unset=True), user)
    return loai_json(lo)


# ---------- chung chi ----------
class ChungChiIn(BaseModel):
    loai_id: int
    so_hieu: str | None = Field(None, max_length=50)
    noi_cap: str | None = Field(None, max_length=150)
    ngay_cap: date = Field(description="YYYY-MM-DD")
    ngay_het_han: date | None = Field(None, description="Bỏ trống = ngày cấp + thời hạn của loại")
    ghi_chu: str | None = Field(None, max_length=2000)


class ChungChiPatch(BaseModel):
    loai_id: int | None = None
    so_hieu: str | None = Field(None, max_length=50)
    noi_cap: str | None = Field(None, max_length=150)
    ngay_cap: date | None = None
    ngay_het_han: date | None = None
    ghi_chu: str | None = Field(None, max_length=2000)


class ThuHoiIn(BaseModel):
    ly_do: str | None = Field(None, description="Bắt buộc")


def chung_chi_json(c: ChungChi, hom_nay: date, tz) -> dict:
    con = c.trang_thai == dk.HIEU_LUC and c.ngay_cap <= hom_nay and (c.ngay_het_han is None or c.ngay_het_han >= hom_nay)
    return {"id": c.id, "worker_id": c.worker_id, "loai_id": c.loai_id, "ten_loai": c.loai.ten if c.loai else None,
            "ten_hien_thi": dk.ten_loai(c.loai) if c.loai else None, "so_hieu": c.so_hieu, "noi_cap": c.noi_cap,
            "ngay_cap": _d(c.ngay_cap), "ngay_het_han": _d(c.ngay_het_han), "con_ngay": _con_ngay(c.ngay_het_han, hom_nay),
            "trang_thai": c.trang_thai, "ten_trang_thai": ho_so.TEN_TRANG_THAI_CC.get(c.trang_thai, c.trang_thai),
            "con_hieu_luc": con, "ghi_chu": c.ghi_chu, "tep": f"/api/chung-chi/{c.id}/tep" if c.tep_scan else None,
            "tao_luc": _iso(c.tao_luc, tz)}


def _chung_chi(db: Session, cc_id: int, user: User) -> ChungChi:
    c = _get(db, ChungChi, cc_id, "chứng chỉ")
    kiem_tra_cong_nhan(user, db.get(Worker, c.worker_id))
    return c


@router.get("/cong-nhan/{worker_id}/chung-chi", tags=["ho so an toan"])
def list_certificates(worker_id: int, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(yeu_cau(CHUNG_CHI_XEM))):
    """Chứng chỉ của 1 công nhân (còn hiệu lực trước, hết hạn muộn trước), kể cả đã thu hồi."""
    w, hom_nay, tz = _worker(db, worker_id, user), _hom_nay(request), _tz(request)
    ds = db.scalars(select(ChungChi).where(ChungChi.worker_id == w.id).order_by(ChungChi.ngay_cap.desc(),
                                                                                  ChungChi.id.desc())).all()
    out = [chung_chi_json(c, hom_nay, tz) for c in ds]
    out.sort(key=lambda r: (not r["con_hieu_luc"], r["trang_thai"] != dk.HIEU_LUC))
    return {"ds": out}


@router.post("/cong-nhan/{worker_id}/chung-chi", status_code=201, tags=["ho so an toan"])
def add_certificate(worker_id: int, body: ChungChiIn, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    w = _worker(db, worker_id, user)
    c = ho_so.them_chung_chi(db, w, body.model_dump(), user, _hom_nay(request))
    return chung_chi_json(c, _hom_nay(request), _tz(request))


@router.patch("/chung-chi/{cc_id}", tags=["ho so an toan"])
def update_certificate(cc_id: int, body: ChungChiPatch, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    c = ho_so.sua_chung_chi(db, _chung_chi(db, cc_id, user), body.model_dump(exclude_unset=True), user,
                            _hom_nay(request))
    return chung_chi_json(c, _hom_nay(request), _tz(request))


@router.post("/chung-chi/{cc_id}/thu-hoi", tags=["ho so an toan"])
def revoke_certificate(cc_id: int, request: Request, body: ThuHoiIn | None = None, db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    """Thu hồi (bắt buộc lý do): chứng chỉ coi như không có khi xét điều kiện vào làm."""
    c = ho_so.thu_hoi_chung_chi(db, _chung_chi(db, cc_id, user), body.ly_do if body else None, user)
    return chung_chi_json(c, _hom_nay(request), _tz(request))


@router.get("/chung-chi/{cc_id}/tep", tags=["ho so an toan"])
def certificate_file(cc_id: int, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(yeu_cau(CHUNG_CHI_XEM))):
    return _tra_tep(request, _chung_chi(db, cc_id, user).tep_scan)


@router.post("/chung-chi/{cc_id}/tep", tags=["ho so an toan"])
def upload_certificate_file(cc_id: int, request: Request, file: UploadFile = File(..., description="JPG, PNG hoặc PDF"),
                            db: Session = Depends(get_db), user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    c = _chung_chi(db, cc_id, user)
    ho_so.luu_tep(db, c, thu_muc_ho_so(request), _doc_tep(request, file), file.filename,
                  _state(request).settings["web"]["max_upload_mb"], user, f"Chứng chỉ id={c.id}")
    return chung_chi_json(c, _hom_nay(request), _tz(request))


# ---------- kham suc khoe (du lieu nhay cam) ----------
class KhamIn(BaseModel):
    ngay_kham: date
    noi_kham: str | None = Field(None, max_length=150)
    ket_luan: Literal["du", "khong_du"]
    ghi_chu: str | None = Field(None, max_length=2000)
    ngay_kham_tiep: date | None = Field(None, description="Bỏ trống = ngày khám + 6 tháng (khám 6 tháng) hoặc 12 tháng")


class KhamPatch(BaseModel):
    ngay_kham: date | None = None
    noi_kham: str | None = Field(None, max_length=150)
    ket_luan: Literal["du", "khong_du"] | None = None
    ghi_chu: str | None = Field(None, max_length=2000)
    ngay_kham_tiep: date | None = None


def kham_json(k: KhamSucKhoe, hom_nay: date, tz) -> dict:
    return {"id": k.id, "worker_id": k.worker_id, "ngay_kham": _d(k.ngay_kham), "noi_kham": k.noi_kham,
            "ket_luan": k.ket_luan, "ten_ket_luan": ho_so.TEN_KET_LUAN.get(k.ket_luan, k.ket_luan), "ghi_chu": k.ghi_chu,
            "ngay_kham_tiep": _d(k.ngay_kham_tiep), "con_ngay": _con_ngay(k.ngay_kham_tiep, hom_nay),
            "tep": f"/api/suc-khoe/{k.id}/tep" if k.tep_scan else None, "tao_luc": _iso(k.tao_luc, tz)}


def _kham(db: Session, kham_id: int, user: User) -> KhamSucKhoe:
    k = _get(db, KhamSucKhoe, kham_id, "bản ghi khám")
    kiem_tra_cong_nhan(user, db.get(Worker, k.worker_id))
    return k


@router.get("/cong-nhan/{worker_id}/suc-khoe", tags=["ho so an toan"])
def list_health_checks(worker_id: int, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(yeu_cau(SUC_KHOE))):
    """Các lần khám (mới nhất trước) và lần khám tiếp theo. Chỉ quản trị, nhân sự (dữ liệu sức khoẻ)."""
    w, hom_nay, tz = _worker(db, worker_id, user), _hom_nay(request), _tz(request)
    ds = db.scalars(select(KhamSucKhoe).where(KhamSucKhoe.worker_id == w.id)
                    .order_by(KhamSucKhoe.ngay_kham.desc(), KhamSucKhoe.id.desc())).all()
    moi = next((k for k in ds if k.ngay_kham <= hom_nay), None)
    return {"ds": [kham_json(k, hom_nay, tz) for k in ds], "kham_6_thang": bool(w.kham_6_thang),
            "ngay_kham_tiep": _d(moi.ngay_kham_tiep) if moi else None,
            "con_ngay": _con_ngay(moi.ngay_kham_tiep, hom_nay) if moi else None}


@router.post("/cong-nhan/{worker_id}/suc-khoe", status_code=201, tags=["ho so an toan"])
def add_health_check(worker_id: int, body: KhamIn, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(yeu_cau(SUC_KHOE))):
    k = ho_so.them_kham(db, _worker(db, worker_id, user), body.model_dump(), user, _hom_nay(request))
    return kham_json(k, _hom_nay(request), _tz(request))


@router.patch("/suc-khoe/{kham_id}", tags=["ho so an toan"])
def update_health_check(kham_id: int, body: KhamPatch, request: Request, db: Session = Depends(get_db),
                        user: User = Depends(yeu_cau(SUC_KHOE))):
    k = ho_so.sua_kham(db, _kham(db, kham_id, user), body.model_dump(exclude_unset=True), user, _hom_nay(request))
    return kham_json(k, _hom_nay(request), _tz(request))


@router.get("/suc-khoe/{kham_id}/tep", tags=["ho so an toan"])
def health_check_file(kham_id: int, request: Request, db: Session = Depends(get_db),
                      user: User = Depends(yeu_cau(SUC_KHOE))):
    return _tra_tep(request, _kham(db, kham_id, user).tep_scan)


@router.post("/suc-khoe/{kham_id}/tep", tags=["ho so an toan"])
def upload_health_check_file(kham_id: int, request: Request, file: UploadFile = File(..., description="JPG, PNG hoặc PDF"),
                             db: Session = Depends(get_db), user: User = Depends(yeu_cau(SUC_KHOE))):
    k = _kham(db, kham_id, user)
    ho_so.luu_tep(db, k, thu_muc_ho_so(request), _doc_tep(request, file), file.filename,
                  _state(request).settings["web"]["max_upload_mb"], user, f"Bản ghi khám id={k.id}")
    return kham_json(k, _hom_nay(request), _tz(request))


# ---------- hop dong ----------
class HopDongIn(BaseModel):
    so_hop_dong: str | None = Field(None, max_length=50)
    loai: Literal["xac_dinh_thoi_han", "khong_xac_dinh_thoi_han"]
    ngay_bat_dau: date
    ngay_ket_thuc: date | None = None
    ghi_chu: str | None = Field(None, max_length=2000)


class HopDongPatch(BaseModel):
    so_hop_dong: str | None = Field(None, max_length=50)
    loai: Literal["xac_dinh_thoi_han", "khong_xac_dinh_thoi_han"] | None = None
    ngay_bat_dau: date | None = None
    ngay_ket_thuc: date | None = None
    ghi_chu: str | None = Field(None, max_length=2000)


def hop_dong_json(h: HopDong, hom_nay: date) -> dict:
    return {"id": h.id, "worker_id": h.worker_id, "so_hop_dong": h.so_hop_dong, "loai": h.loai,
            "ten_loai": ho_so.TEN_LOAI_HOP_DONG.get(h.loai, h.loai), "ngay_bat_dau": _d(h.ngay_bat_dau),
            "ngay_ket_thuc": _d(h.ngay_ket_thuc), "con_ngay": _con_ngay(h.ngay_ket_thuc, hom_nay),
            "hieu_luc_hom_nay": h.ngay_bat_dau <= hom_nay and (h.ngay_ket_thuc is None or h.ngay_ket_thuc >= hom_nay),
            "ghi_chu": h.ghi_chu, "tep": f"/api/hop-dong/{h.id}/tep" if h.tep_scan else None}


def _hop_dong(db: Session, hd_id: int, user: User) -> HopDong:
    h = _get(db, HopDong, hd_id, "hợp đồng")
    kiem_tra_cong_nhan(user, db.get(Worker, h.worker_id))
    return h


@router.get("/cong-nhan/{worker_id}/hop-dong", tags=["ho so an toan"])
def list_contracts(worker_id: int, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    w, hom_nay = _worker(db, worker_id, user), _hom_nay(request)
    ds = db.scalars(select(HopDong).where(HopDong.worker_id == w.id).order_by(HopDong.ngay_bat_dau.desc())).all()
    return {"ds": [hop_dong_json(h, hom_nay) for h in ds]}


@router.post("/cong-nhan/{worker_id}/hop-dong", status_code=201, tags=["ho so an toan"])
def add_contract(worker_id: int, body: HopDongIn, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    return hop_dong_json(ho_so.them_hop_dong(db, _worker(db, worker_id, user), body.model_dump(), user),
                         _hom_nay(request))


@router.patch("/hop-dong/{hd_id}", tags=["ho so an toan"])
def update_contract(hd_id: int, body: HopDongPatch, request: Request, db: Session = Depends(get_db),
                    user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    h = ho_so.sua_hop_dong(db, _hop_dong(db, hd_id, user), body.model_dump(exclude_unset=True), user)
    return hop_dong_json(h, _hom_nay(request))


@router.get("/hop-dong/{hd_id}/tep", tags=["ho so an toan"])
def contract_file(hd_id: int, request: Request, db: Session = Depends(get_db),
                  user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    return _tra_tep(request, _hop_dong(db, hd_id, user).tep_scan)


@router.post("/hop-dong/{hd_id}/tep", tags=["ho so an toan"])
def upload_contract_file(hd_id: int, request: Request, file: UploadFile = File(..., description="JPG, PNG hoặc PDF"),
                         db: Session = Depends(get_db), user: User = Depends(yeu_cau(CONG_NHAN_SUA))):
    h = _hop_dong(db, hd_id, user)
    ho_so.luu_tep(db, h, thu_muc_ho_so(request), _doc_tep(request, file), file.filename,
                  _state(request).settings["web"]["max_upload_mb"], user, f"Hợp đồng id={h.id}")
    return hop_dong_json(h, _hom_nay(request))


# ---------- cap phat do bao ho (DA3 muc 5) ----------
MonBaoHo = Literal[tuple(bao_ho.MON)]


class BaoHoIn(BaseModel):
    mon: MonBaoHo = Field(examples=["mu"])
    co: str | None = Field(None, max_length=20, examples=["L"])
    so_luong: int | None = Field(1, description="1-100, mặc định 1")
    ngay_cap: date | None = Field(None, description="YYYY-MM-DD, bỏ trống = hôm nay")
    han_thay: date | None = Field(None, description="Bỏ trống = không theo dõi hạn thay")
    da_ky_nhan: bool = False
    ghi_chu: str | None = Field(None, max_length=2000)


class BaoHoPatch(BaseModel):
    mon: MonBaoHo | None = None
    co: str | None = Field(None, max_length=20)
    so_luong: int | None = None
    ngay_cap: date | None = None
    han_thay: date | None = None
    da_ky_nhan: bool | None = None
    ghi_chu: str | None = Field(None, max_length=2000)


def _bh_cfg(request: Request) -> dict:
    cfg = bao_ho.cau_hinh(_state(request).settings)
    if cfg is None:
        raise HTTPException(404, "Chức năng cấp phát đồ bảo hộ đang tắt")
    return cfg


def bao_ho_json(b: CapPhatBaoHo, la_moi_nhat: bool, hom_nay: date, cfg: dict, tz) -> dict:
    tt = bao_ho.trang_thai(b, la_moi_nhat, hom_nay, cfg["bao_truoc_ngay"])
    return {"id": b.id, "worker_id": b.worker_id, "mon": b.mon, "ten_mon": bao_ho.MON.get(b.mon, b.mon), "co": b.co,
            "so_luong": b.so_luong, "ngay_cap": _d(b.ngay_cap), "han_thay": _d(b.han_thay),
            "con_ngay": _con_ngay(b.han_thay, hom_nay) if la_moi_nhat else None, "trang_thai": tt,
            "la_moi_nhat": la_moi_nhat, "da_ky_nhan": b.da_ky_nhan, "ghi_chu": b.ghi_chu, "tao_luc": _iso(b.tao_luc, tz)}


def _bao_ho_cua(db: Session, worker_id: int) -> list[CapPhatBaoHo]:
    return db.scalars(select(CapPhatBaoHo).where(CapPhatBaoHo.worker_id == worker_id)
                      .order_by(CapPhatBaoHo.ngay_cap.desc(), CapPhatBaoHo.id.desc())).all()


def _mot_bao_ho(db: Session, b: CapPhatBaoHo, request: Request, cfg: dict) -> dict:
    return bao_ho_json(b, b.id in bao_ho.moi_nhat(_bao_ho_cua(db, b.worker_id)), _hom_nay(request), cfg, _tz(request))


@router.get("/cong-nhan/{worker_id}/bao-ho", tags=["ho so an toan"])
def list_ppe(worker_id: int, request: Request, db: Session = Depends(get_db),
             user: User = Depends(yeu_cau(CHUNG_CHI_XEM))):
    """Các lần cấp phát đồ bảo hộ (mới trước). Lần mới nhất của mỗi món có trạng thái theo hạn thay; lần cũ: đã thay."""
    cfg = _bh_cfg(request)
    w, hom_nay, tz = _worker(db, worker_id, user), _hom_nay(request), _tz(request)
    ds = _bao_ho_cua(db, w.id)
    moi = bao_ho.moi_nhat(ds)
    return {"ds": [bao_ho_json(b, b.id in moi, hom_nay, cfg, tz) for b in ds],
            "mon": [{"ma": k, "ten": v} for k, v in bao_ho.MON.items()]}


@router.post("/cong-nhan/{worker_id}/bao-ho", status_code=201, tags=["ho so an toan"])
def add_ppe(worker_id: int, body: BaoHoIn, request: Request, db: Session = Depends(get_db),
            user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    cfg = _bh_cfg(request)
    data = body.model_dump()
    data["ngay_cap"] = data["ngay_cap"] or _hom_nay(request)
    b = bao_ho.them(db, _worker(db, worker_id, user), data, user, _hom_nay(request))
    return _mot_bao_ho(db, b, request, cfg)


@router.patch("/bao-ho/{bh_id}", tags=["ho so an toan"])
def update_ppe(bh_id: int, body: BaoHoPatch, request: Request, db: Session = Depends(get_db),
               user: User = Depends(yeu_cau(CHUNG_CHI_SUA))):
    cfg = _bh_cfg(request)
    b = _get(db, CapPhatBaoHo, bh_id, "lần cấp phát")
    kiem_tra_cong_nhan(user, db.get(Worker, b.worker_id))
    b = bao_ho.sua(db, b, body.model_dump(exclude_unset=True), user, _hom_nay(request))
    return _mot_bao_ho(db, b, request, cfg)


# ---------- dieu kien vao lam ----------
@router.get("/cong-nhan/{worker_id}/dieu-kien", tags=["ho so an toan"])
def worker_condition(worker_id: int, request: Request,
                     ngay: date | None = Query(None, description="YYYY-MM-DD, mặc định hôm nay"),
                     db: Session = Depends(get_db), user: User = Depends(yeu_cau(DIEU_KIEN_XEM))):
    """Màu (xanh / vàng / đỏ) và lý do. Không có quyền xem sức khoẻ: lý do sức khoẻ ở dạng chung."""
    w = _worker(db, worker_id, user)
    ngay, cfg = ngay or _hom_nay(request), _dk_cfg(request)
    kq, xem = dk.danh_gia_nhieu(db, [w.id], ngay, cfg)[w.id], co_quyen(user, SUC_KHOE)
    han = min((x.han for x in kq.ly_do if x.muc == dk.VANG and x.han and (xem or not x.nhay_cam)), default=None)
    return {"worker_id": w.id, "ngay": ngay.isoformat(), **dk.dieu_kien_json(kq, xem), "han_gan_nhat": _d(han),
            "che_do": cfg.get("che_do", dk.CANH_BAO), "dang_lam": w.status == DANG_LAM}
