"""Xu ly vi pham (DA6 buoc 2; DE_TAI_DO_AN.md muc 5, 6.8): xac minh va ghi vi pham bang tay.

Xac minh (CHUYEN: tu trang thai nao, sang trang thai nao):
  dung        cho_xac_minh -> dung
  bao_nham    cho_xac_minh, dung -> bao_nham; bat buoc ly do
  sua_nguoi   cho_xac_minh, dung -> dung, doi cong nhan vi pham; chi loai thieu_bao_ho. nguoi_ai_doan giu nguyen de dem so lan AI nhan nham
  mo_lai      dung, bao_nham -> cho_xac_minh, nguoi vi pham ve lai ket qua cua AI; chi quan tri, bat buoc ly do
Nhieu vi pham mot lan: lam duoc tat ca hoac khong lam gi. Vi pham nam trong bien ban chua huy thi khong doi duoc gi.

Khoa dong (SELECT ... FOR UPDATE) roi moi kiem tra: hai nguoi bam cung luc, nguoi sau nhan VuaDoiError (API tra 409). Luong ghi cua giam sat
cung khoa dong nhu vay (app/services/vi_pham.py). Moi vi pham mot dong nhat_ky_he_thong.
"""
import os
import uuid
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import SuKienViPham, User, Worker
from app.quyen import VI_PHAM_XAC_MINH, co_quyen, la_quan_tri
from app.services.ho_so import loai_tep
from app.services.tai_khoan import ghi_nhat_ky_he_thong
from app.services.vi_pham import CHO_XAC_MINH
from src.giam_sat.su_kien import CHUA_CHAM_CONG, CHUA_RO_TEN, DA_XAC_DINH, THIEU_BAO_HO

DUNG, BAO_NHAM = "dung", "bao_nham"
TEN_TRANG_THAI = {CHO_XAC_MINH: "Chờ xác minh", DUNG: "Đúng vi phạm", BAO_NHAM: "Báo nhầm"}
SUA_NGUOI, MO_LAI = "sua_nguoi", "mo_lai"
CHUYEN = {
    DUNG: ((CHO_XAC_MINH,), DUNG),
    BAO_NHAM: ((CHO_XAC_MINH, DUNG), BAO_NHAM),
    SUA_NGUOI: ((CHO_XAC_MINH, DUNG), DUNG),
    MO_LAI: ((DUNG, BAO_NHAM), CHO_XAC_MINH),
}
CAN_LY_DO = {BAO_NHAM: "Nhập lý do báo nhầm", MO_LAI: "Nhập lý do mở lại"}
TOI_DA_MOT_LAN = 50

GHI_TAY, KHAC = "ghi_tay", "khac"
LOAI_GHI_TAY = {  # giao dien: frontend/src/lib/labels.js, test so hai noi
    "hut_thuoc": "Hút thuốc sai nơi quy định",
    "khong_day_an_toan": "Không đeo dây an toàn khi làm trên cao",
    "vao_khu_vuc_cam": "Vào khu vực cấm hoặc nguy hiểm",
    "dung_may_sai": "Dùng máy, thiết bị khi chưa được phép hoặc sai cách",
    "ruou_bia": "Uống rượu bia trong giờ làm",
    "thieu_do_khac": "Thiếu đồ bảo hộ khác (giày, găng tay, kính)",
    KHAC: "Vi phạm khác",
}
ANH_CANH_DAI = 1920   # anh dien thoai 12 MP thu nho con khoang nay truoc khi luu
JPEG_ANH = 90
CHUA_DOI_GI = "Chưa thay đổi gì, hãy xem lại rồi làm lại."


class XuLyViPhamError(ValueError):
    """Yeu cau khong hop le -> 400."""


class VuaDoiError(XuLyViPhamError):
    """Vi pham khong con o trang thai nguoi dung dang thay -> 409."""


def ten_nguoi_dung(u: User | None) -> str | None:
    return None if u is None else u.full_name or u.username


def ai_nhan_ra(e: SuKienViPham) -> int | None:
    """worker_id theo ket qua cuoi cua AI. AI rut ten (mau thuan, trung) thi diem ve NULL, con nguoi_ai_doan van giu ten cu."""
    return None if e.diem is None else e.nguoi_ai_doan


def da_sua_nguoi(e: SuKienViPham) -> bool:
    """Nguoi vi pham do nguoi xac minh chon, khac ket qua cua AI: ten in tren anh la ten cu."""
    return e.loai == THIEU_BAO_HO and e.trang_thai == DUNG and e.worker_id != ai_nhan_ra(e)


def trong_bien_ban(e: SuKienViPham) -> bool:
    """Nam trong bien ban chua huy."""
    return e.bien_ban is not None and e.bien_ban.trang_thai != "huy"


def hanh_dong_duoc(e: SuKienViPham, user: User) -> list[str]:
    """Nguoi nay lam duoc gi voi vi pham nay; giao dien hien nut theo danh sach nay."""
    if not co_quyen(user, VI_PHAM_XAC_MINH) or trong_bien_ban(e):
        return []
    return [h for h, (tu, _) in CHUYEN.items()
            if e.trang_thai in tu and (h != SUA_NGUOI or e.loai == THIEU_BAO_HO) and (h != MO_LAI or la_quan_tri(user))]


# ---------- xac minh ----------
def _da_doi(ds: list[SuKienViPham], user: User, tz) -> VuaDoiError:
    if len(ds) > 1:
        return VuaDoiError(f"{len(ds)} vi phạm đã chọn vừa đổi trạng thái (số {', '.join(str(e.id) for e in ds)}). {CHUA_DOI_GI}")
    e = ds[0]
    if e.trang_thai == CHO_XAC_MINH:
        return VuaDoiError(f"Vi phạm số {e.id} đang chờ xác minh. {CHUA_DOI_GI}")
    ai = "bạn" if e.nguoi_xac_minh == user.id else ten_nguoi_dung(e.nguoi_xac_minh_user) or "người khác"
    luc = f" lúc {e.xac_minh_luc.astimezone(tz):%H:%M ngày %d/%m/%Y}" if e.xac_minh_luc else ""
    return VuaDoiError(f"Vi phạm số {e.id} đã được {ai} xử lý{luc}: {TEN_TRANG_THAI[e.trang_thai]}. {CHUA_DOI_GI}")


def _mo_ta(e: SuKienViPham, trang_thai: str, w: Worker | None) -> str:
    return f"Số {e.id}: {TEN_TRANG_THAI[trang_thai]}, {'chưa rõ danh tính' if w is None else f'{w.code} {w.full_name}'}"


def xac_minh(db: Session, user: User, ids: list[int], hanh_dong: str, tz, worker_id: int | None = None, ly_do: str | None = None,
             dang_thay: str | None = None, now: datetime | None = None) -> dict[int | None, list[int]]:
    """dang_thay: trang thai nguoi dung dang nhin thay; CSDL khac di tuc la nguoi khac vua xu ly truoc -> VuaDoiError.
    Tra ve {to: [id vi pham]} de bao cho giao dien, gom ca to cua nguoi vi pham cu lan moi (None = khong ro to)."""
    now, ly_do, ids = now or utcnow(), (ly_do or "").strip() or None, set(ids)
    tu, sang = CHUYEN[hanh_dong]
    if hanh_dong in CAN_LY_DO and ly_do is None:
        raise XuLyViPhamError(CAN_LY_DO[hanh_dong])
    db.commit()  # giao dich moi, lenh dau tien la lenh khoa: MariaDB bao loi 1020 neu dong da doi sau khi giao dich bat dau doc
    ds = db.scalars(select(SuKienViPham).where(SuKienViPham.id.in_(ids), SuKienViPham.loai != CHUA_CHAM_CONG).order_by(SuKienViPham.id)
                    .with_for_update().execution_options(populate_existing=True)).all()
    if thieu := ids - {e.id for e in ds}:
        raise VuaDoiError(f"Không còn vi phạm số {', '.join(map(str, sorted(thieu)))}, có thể vừa được gộp vào vi phạm khác của cùng người. "
                          f"{CHUA_DOI_GI}")
    if trong := [e for e in ds if trong_bien_ban(e)]:
        raise VuaDoiError(f"Vi phạm số {', '.join(str(e.id) for e in trong)} đã nằm trong biên bản nên không đổi được. Muốn đổi thì huỷ biên bản trước.")
    if khac := [e for e in ds if e.trang_thai not in tu or dang_thay not in (None, e.trang_thai)]:
        raise _da_doi(khac, user, tz)
    moi = None
    if hanh_dong == SUA_NGUOI:
        if khong := [e for e in ds if e.loai != THIEU_BAO_HO]:
            raise XuLyViPhamError(f"Vi phạm số {', '.join(str(e.id) for e in khong)} không sửa người được, chỉ sửa được vi phạm thiếu đồ bảo hộ "
                                  "do camera phát hiện.")
        moi = None if worker_id is None else db.get(Worker, worker_id)
        if moi is None:
            raise XuLyViPhamError("Chọn công nhân vi phạm")
        if xong := [e for e in ds if e.trang_thai == DUNG and e.worker_id == moi.id]:  # bam hai lan
            raise _da_doi(xong, user, tz)
    ra: dict[int | None, list[int]] = defaultdict(list)
    for e in ds:
        cu, w = e.worker, e.worker
        if hanh_dong == SUA_NGUOI or hanh_dong == MO_LAI and e.loai == THIEU_BAO_HO:
            w = moi if hanh_dong == SUA_NGUOI else None if ai_nhan_ra(e) is None else e.ai_doan
            e.worker_id, e.danh_tinh = (None, CHUA_RO_TEN) if w is None else (w.id, DA_XAC_DINH)
        ghi_nhat_ky_he_thong(db, user, f"vi_pham_{hanh_dong}", "su_kien_vi_pham", e.id, cu=_mo_ta(e, e.trang_thai, cu),
                             moi=_mo_ta(e, sang, w) + (f", lý do: {ly_do}" if ly_do else ""), now=now)
        e.trang_thai, e.ly_do_xac_minh = sang, ly_do
        e.nguoi_xac_minh, e.xac_minh_luc = (None, None) if hanh_dong == MO_LAI else (user.id, now)
        for to in {x.team_id for x in (cu, w) if x is not None and x.team_id is not None} or {None}:
            ra[to].append(e.id)
    db.commit()
    return dict(ra)


# ---------- ghi bang tay ----------
def doc_anh(data: bytes, max_mb: float) -> np.ndarray:
    """Giai ma anh JPG, PNG (tu xoay theo huong chup) va thu nho. Luu lai tu diem anh nen vi tri, ten may trong tep goc khong con."""
    if len(data) > max_mb * 1024 * 1024:
        raise XuLyViPhamError(f"Ảnh lớn hơn {max_mb:g} MB")
    if loai_tep(data) not in ("jpg", "png"):
        raise XuLyViPhamError("Ảnh phải là tệp JPG hoặc PNG")
    try:
        anh = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:  # vd kich thuoc qua lon
        anh = None
    if anh is None:
        raise XuLyViPhamError("Không đọc được ảnh này, hãy chọn ảnh khác")
    k = ANH_CANH_DAI / max(anh.shape[:2])
    return anh if k >= 1 else cv2.resize(anh, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)


def _luu_anh(tep: Path, anh: np.ndarray) -> None:
    tep.parent.mkdir(parents=True, exist_ok=True)
    tam = tep.with_suffix(".tam.jpg")  # tep tam ghi do: don_minh_chung don
    try:
        tam.write_bytes(cv2.imencode(".jpg", anh, [cv2.IMWRITE_JPEG_QUALITY, JPEG_ANH])[1].tobytes())
        os.replace(tam, tep)
    finally:
        tam.unlink(missing_ok=True)


def ghi_tay(db: Session, user: User, loai: str, worker_id: int, luc: datetime, mo_ta: str | None, anh: np.ndarray | None,
            thu_muc: str | Path, luu_ngay: int, tz, now: datetime | None = None) -> SuKienViPham:
    """luc khong co mui gio = gio Viet Nam. Anh luu cung cho, cung kieu ten voi anh cua camera, nen het luu_ngay ngay cung duoc don."""
    now, mo_ta = now or utcnow(), (mo_ta or "").strip() or None
    luc = luc if luc.tzinfo else luc.replace(tzinfo=tz)
    if loai == KHAC and mo_ta is None:
        raise XuLyViPhamError("Chọn vi phạm khác thì phải ghi mô tả")
    if luc > now:
        raise XuLyViPhamError("Thời điểm vi phạm không được ở tương lai")
    if luc < now - timedelta(days=luu_ngay):
        raise XuLyViPhamError(f"Chỉ ghi được vi phạm trong {luu_ngay} ngày gần đây")
    db.commit()  # nhu xac_minh
    w = db.scalar(select(Worker).where(Worker.id == worker_id).with_for_update())  # khoa cong nhan: bam hai lan khong thanh hai vi pham
    if w is None:
        raise XuLyViPhamError("Không có công nhân này, hãy chọn lại")
    E = SuKienViPham
    for cu in db.scalars(select(E).where(E.worker_id == w.id, E.loai_ghi_tay == loai, E.bat_dau_luc == luc, E.trang_thai != BAO_NHAM)):
        if cu.mo_ta == mo_ta:
            raise VuaDoiError(f"Vi phạm này đã được ghi rồi (số {cu.id})")
    khoa, vn = uuid.uuid4().hex, luc.astimezone(tz)
    rel = None if anh is None else f"{vn:%Y-%m-%d/%H%M%S}_{khoa[:12]}.jpg"
    e = E(khoa=khoa, loai=GHI_TAY, loai_ghi_tay=loai, mo_ta=mo_ta, worker_id=w.id, danh_tinh=DA_XAC_DINH, mon_thieu=[], bat_dau_luc=luc,
          ket_thuc_luc=luc, anh=rel, trang_thai=DUNG, nguoi_ghi=user.id, nguoi_xac_minh=user.id, xac_minh_luc=now, tao_luc=now,
          chi_tiet={"co_anh": anh is not None})
    db.add(e)
    db.flush()
    ghi_nhat_ky_he_thong(db, user, "vi_pham_ghi_tay", "su_kien_vi_pham", e.id,
                         moi=f"{_mo_ta(e, DUNG, w)}, {LOAI_GHI_TAY[loai]}, lúc {vn:%H:%M ngày %d/%m/%Y}", now=now)
    if rel is not None:
        try:
            _luu_anh(Path(thu_muc) / rel, anh)
        except OSError:
            raise XuLyViPhamError("Chưa lưu được ảnh vào ổ đĩa nên chưa ghi vi phạm. Thử lại, hoặc ghi không kèm ảnh.") from None
    try:
        db.commit()
    except Exception:
        if rel is not None:
            (Path(thu_muc) / rel).unlink(missing_ok=True)
        raise
    return e
