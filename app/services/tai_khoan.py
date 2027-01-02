"""Tai khoan va nhat ky he thong (DA2, PROMPT_DA2_PHAN_QUYEN.md muc 3; DE_TAI_DO_AN.md muc 5, 7).

- Quan tri tao tai khoan / dat lai mat khau: he thong SINH mat khau tam ngau nhien, tra ve MOT lan (khong luu ban ro, khong
  ghi log, khong ghi nhat ky), dat phai_doi_mat_khau -> nguoi dung phai doi mat khau truoc khi dung tiep (app/quyen.py).
- Tu doi mat khau: >= 8 ky tu, khac mat khau cu; cap nhat doi_mat_khau_luc, bo co phai_doi_mat_khau.
- Tu choi (TaiKhoanError -> 400): trung ten dang nhap; to truong thieu to; tu khoa chinh minh; khoa hoac ha vai tro
  quan tri cuoi cung con hoat dong.
- Moi thao tac 1 dong nhat_ky_he_thong (chu de doc, KHONG co mat khau). Sua cau hinh cong / ca cung ghi o day
  (ghi_nhat_ky_he_thong, goi tu app/routers/api.py).
"""
import re
import secrets
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import hash_password, verify_password
from app.db import utcnow
from app.models import NhatKyHeThong, Team, User
from app.quyen import QUAN_TRI, TO_TRUONG, VAI_TRO, VAI_TRO_CU, ten_vai_tro, vai_tro

MAT_KHAU_TOI_THIEU = 8
MAT_KHAU_TOI_DA = 128
_KY_TU_MAT_KHAU = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # bo 0 O o 1 l I de doc / go khong nham
_TEN_DANG_NHAP = re.compile(r"[A-Za-z0-9._-]{3,50}")
_ZALO = re.compile(r"[A-Za-z0-9]{1,50}")

# hanh dong (nhat_ky_he_thong.hanh_dong)
TAO_TAI_KHOAN, SUA_TAI_KHOAN, DOI_VAI_TRO = "tao_tai_khoan", "sua_tai_khoan", "doi_vai_tro"
KHOA_TAI_KHOAN, MO_KHOA_TAI_KHOAN = "khoa_tai_khoan", "mo_khoa_tai_khoan"
DAT_LAI_MAT_KHAU, DOI_MAT_KHAU = "dat_lai_mat_khau", "doi_mat_khau"
SUA_CAU_HINH_CONG, SUA_CA = "sua_cau_hinh_cong", "sua_ca"
TEN_HANH_DONG = {
    TAO_TAI_KHOAN: "Tạo tài khoản", SUA_TAI_KHOAN: "Sửa tài khoản", DOI_VAI_TRO: "Đổi vai trò",
    KHOA_TAI_KHOAN: "Khoá tài khoản", MO_KHOA_TAI_KHOAN: "Mở khoá tài khoản", DAT_LAI_MAT_KHAU: "Đặt lại mật khẩu",
    DOI_MAT_KHAU: "Đổi mật khẩu", SUA_CAU_HINH_CONG: "Sửa cấu hình cổng", SUA_CA: "Sửa ca làm",
    # DA3 (app/services/ho_so.py, cong_nhan.py)
    "tao_nha_thau": "Tạo nhà thầu", "sua_nha_thau": "Sửa nhà thầu", "tao_loai_chung_chi": "Thêm loại chứng chỉ",
    "sua_loai_chung_chi": "Sửa loại chứng chỉ", "them_chung_chi": "Thêm chứng chỉ", "sua_chung_chi": "Sửa chứng chỉ",
    "thu_hoi_chung_chi": "Thu hồi chứng chỉ", "them_kham_suc_khoe": "Thêm bản ghi khám",
    "sua_kham_suc_khoe": "Sửa bản ghi khám", "them_hop_dong": "Thêm hợp đồng", "sua_hop_dong": "Sửa hợp đồng",
    "tai_tep_scan": "Tải tệp scan", "sua_ho_so_cong_nhan": "Sửa hồ sơ an toàn công nhân",
    # DA3 muc 5 (app/services/bao_ho.py)
    "them_cap_phat_bao_ho": "Cấp phát đồ bảo hộ", "sua_cap_phat_bao_ho": "Sửa lần cấp phát đồ bảo hộ",
    # DA6 (app/services/xu_ly_vi_pham.py)
    "vi_pham_dung": "Xác nhận vi phạm đúng", "vi_pham_bao_nham": "Đánh dấu vi phạm báo nhầm", "vi_pham_sua_nguoi": "Sửa người vi phạm",
    "vi_pham_mo_lai": "Mở lại vi phạm", "vi_pham_ghi_tay": "Ghi vi phạm bằng tay",
    # DA6 (app/services/bien_ban.py)
    "bien_ban_lap": "Lập bản nháp biên bản", "bien_ban_chot": "Chốt biên bản", "bien_ban_ky": "Tải lên biên bản đã ký",
    "bien_ban_huy": "Huỷ biên bản",
    # DA7 (app/services/cong_nhan.py, quan_ly_ca.py)
    "doi_to_cong_nhan": "Đổi tổ của công nhân", "tao_ca": "Thêm ca làm", "ngung_ca": "Ngưng dùng ca làm", "dung_lai_ca": "Dùng lại ca làm",
    "ca_mac_dinh_to": "Đặt ca mặc định của tổ", "phan_ca": "Phân ca", "xoa_phan_ca": "Xoá phân ca",
    "them_ngay_le": "Thêm ngày lễ", "xoa_ngay_le": "Xoá ngày lễ",
    "them_ngung_viec": "Thêm ngày ngừng việc", "xoa_ngung_viec": "Xoá ngày ngừng việc",
}
TEN_DOI_TUONG = {"users": "Tài khoản", "gates": "Cổng", "shifts": "Ca làm",
                 "nha_thau": "Nhà thầu", "loai_chung_chi": "Danh mục chứng chỉ", "chung_chi": "Chứng chỉ",
                 "kham_suc_khoe": "Khám sức khoẻ", "hop_dong": "Hợp đồng", "workers": "Công nhân",
                 "cap_phat_bao_ho": "Cấp phát đồ bảo hộ", "su_kien_vi_pham": "Vi phạm", "bien_ban": "Biên bản",
                 "teams": "Tổ đội", "phan_ca": "Phân ca", "ngay_le": "Ngày lễ", "ngay_ngung_viec": "Ngày ngừng việc"}


class TaiKhoanError(ValueError):
    pass


# --- nhat ky he thong ---
def ghi_nhat_ky_he_thong(db: Session, user: User | None, hanh_dong: str, doi_tuong: str, doi_tuong_id: int | None = None,
                         cu: str | None = None, moi: str | None = None, now: datetime | None = None) -> NhatKyHeThong:
    """Them 1 dong (chua commit). cu / moi: chu de doc; KHONG truyen mat khau, vector, du lieu suc khoe vao day."""
    nk = NhatKyHeThong(user_id=user.id if user else None, hanh_dong=hanh_dong, doi_tuong=doi_tuong,
                       doi_tuong_id=doi_tuong_id, gia_tri_cu=cu, gia_tri_moi=moi, thoi_diem=now or utcnow())
    db.add(nk)
    return nk


def mo_ta_thay_doi(cu: dict, moi: dict, nhan: dict[str, str]) -> tuple[str | None, str | None]:
    """{truong: gia tri} cu / moi -> ("Tên: A; Vai trò: B", "Tên: C; ...") chi gom truong co doi. Khong doi -> (None, None)."""
    doi = [k for k in nhan if k in moi and moi[k] != cu.get(k)]
    if not doi:
        return None, None
    fmt = lambda v: "(trống)" if v in (None, "", []) else str(v)  # noqa: E731
    return "; ".join(f"{nhan[k]}: {fmt(cu.get(k))}" for k in doi), "; ".join(f"{nhan[k]}: {fmt(moi[k])}" for k in doi)


# --- tien ich ---
def mat_khau_tam(do_dai: int = 12) -> str:
    return "".join(secrets.choice(_KY_TU_MAT_KHAU) for _ in range(do_dai))


def _vai_tro_hop_le(vt: str) -> str:
    vt = VAI_TRO_CU.get(vt, vt)
    if vt not in VAI_TRO:
        raise TaiKhoanError(f"Vai trò không hợp lệ: {vt} (dùng {', '.join(VAI_TRO)})")
    return vt


def _ten_to(db: Session, team_id: int | None) -> str | None:
    if team_id is None:
        return None
    t = db.get(Team, team_id)
    return t.name if t else f"id={team_id}"


def _to_cho_vai_tro(db: Session, vt: str, team_id: int | None) -> int | None:
    """To truong bat buoc co to (to phai ton tai); vai tro khac khong gan to (quyen chi dua vao to cua to truong)."""
    if vt != TO_TRUONG:
        return None
    if team_id is None:
        raise TaiKhoanError("Tài khoản tổ trưởng phải gắn với một tổ")
    if db.get(Team, team_id) is None:
        raise TaiKhoanError(f"Không có tổ đội id={team_id}")
    return team_id


def _zalo(chat_id: str | None) -> str | None:
    chat_id = (chat_id or "").strip()
    if not chat_id:
        return None
    if not _ZALO.fullmatch(chat_id):
        raise TaiKhoanError("Zalo chat id chỉ gồm chữ không dấu và số, tối đa 50 ký tự")
    return chat_id


def so_quan_tri_hoat_dong(db: Session, tru: User | None = None) -> int:
    q = select(func.count(User.id)).where(User.is_active.is_(True), User.role.in_([QUAN_TRI, *VAI_TRO_CU]))
    if tru is not None:
        q = q.where(User.id != tru.id)
    return db.scalar(q) or 0


def _la_quan_tri_cuoi_cung(db: Session, u: User) -> bool:
    return vai_tro(u) == QUAN_TRI and u.is_active and so_quan_tri_hoat_dong(db, tru=u) == 0


def _ten_hien_thi(u: User) -> str:
    return f"{u.username} · {u.full_name or u.username} · {ten_vai_tro(u.role)}"


# --- thao tac cua quan tri ---
def tao_tai_khoan(db: Session, nguoi_lam: User, username: str, full_name: str, vt: str, team_id: int | None = None,
                  zalo_chat_id: str | None = None, now: datetime | None = None) -> tuple[User, str]:
    """Tra ve (tai khoan, mat khau tam). Mat khau tam chi tra ve o day, khong luu ban ro."""
    username, full_name, now = (username or "").strip(), (full_name or "").strip(), now or utcnow()
    if not _TEN_DANG_NHAP.fullmatch(username):
        raise TaiKhoanError("Tên đăng nhập dài 3–50 ký tự, chỉ gồm chữ không dấu, số và . _ -")
    if not full_name:
        raise TaiKhoanError("Họ tên không được để trống")
    if db.scalar(select(User.id).where(func.lower(User.username) == username.lower())) is not None:
        raise TaiKhoanError(f"Tên đăng nhập {username} đã có")
    vt = _vai_tro_hop_le(vt)
    mk = mat_khau_tam()
    u = User(username=username, password_hash=hash_password(mk), full_name=full_name, role=vt, is_active=True,
             team_id=_to_cho_vai_tro(db, vt, team_id), zalo_chat_id=_zalo(zalo_chat_id),
             phai_doi_mat_khau=True)
    db.add(u)
    db.flush()
    moi = _ten_hien_thi(u) + (f" · tổ {_ten_to(db, u.team_id)}" if u.team_id else "")
    ghi_nhat_ky_he_thong(db, nguoi_lam, TAO_TAI_KHOAN, "users", u.id, moi=moi, now=now)
    db.commit()
    return u, mk


def sua_tai_khoan(db: Session, nguoi_lam: User, u: User, data: dict, now: datetime | None = None) -> User:
    """data: full_name, vai_tro, team_id, zalo_chat_id (chi cac khoa gui len). Doi vai tro ghi rieng doi_vai_tro.
    Nhat ky chi ghi co hay khong co Zalo chat id, khong ghi gia tri."""
    now = now or utcnow()
    vt_cu, vt_moi = vai_tro(u), _vai_tro_hop_le(data["vai_tro"]) if data.get("vai_tro") is not None else vai_tro(u)
    if "full_name" in data:
        ten = (data["full_name"] or "").strip()
        if not ten:
            raise TaiKhoanError("Họ tên không được để trống")
    if vt_cu == QUAN_TRI and vt_moi != QUAN_TRI and _la_quan_tri_cuoi_cung(db, u):
        raise TaiKhoanError("Không hạ vai trò được: đây là tài khoản quản trị cuối cùng còn hoạt động")
    team_id = data.get("team_id", u.team_id) if vt_moi == TO_TRUONG else None
    team_id = _to_cho_vai_tro(db, vt_moi, team_id)
    zalo = _zalo(data["zalo_chat_id"]) if "zalo_chat_id" in data else u.zalo_chat_id
    cu = {"full_name": u.full_name, "team": _ten_to(db, u.team_id), "zalo": "đã có" if u.zalo_chat_id else None}
    moi = {"full_name": (data["full_name"] or "").strip() if "full_name" in data else u.full_name,
           "team": _ten_to(db, team_id),
           "zalo": None if zalo is None else "đã có" if u.zalo_chat_id in (None, zalo) else "đổi sang mã khác"}
    if vt_moi != vt_cu:
        ghi_nhat_ky_he_thong(db, nguoi_lam, DOI_VAI_TRO, "users", u.id, cu=f"{u.username}: {ten_vai_tro(vt_cu)}",
                             moi=f"{u.username}: {ten_vai_tro(vt_moi)}", now=now)
    c, m = mo_ta_thay_doi(cu, moi, {"full_name": "Họ tên", "team": "Tổ", "zalo": "Zalo chat id"})
    if c is not None:
        ghi_nhat_ky_he_thong(db, nguoi_lam, SUA_TAI_KHOAN, "users", u.id, cu=f"{u.username}: {c}", moi=f"{u.username}: {m}",
                             now=now)
    u.full_name, u.role, u.team_id, u.zalo_chat_id = moi["full_name"], vt_moi, team_id, zalo
    db.commit()
    return u


def khoa_tai_khoan(db: Session, nguoi_lam: User, u: User, now: datetime | None = None) -> User:
    """Khoa: phien dang mo cua tai khoan mat hieu luc ngay o request ke tiep (app/auth.py session_user doc is_active)."""
    if u.id == nguoi_lam.id:
        raise TaiKhoanError("Không tự khoá tài khoản của chính mình")
    if not u.is_active:
        raise TaiKhoanError("Tài khoản này đang bị khoá")
    if _la_quan_tri_cuoi_cung(db, u):
        raise TaiKhoanError("Không khoá được: đây là tài khoản quản trị cuối cùng còn hoạt động")
    u.is_active = False
    ghi_nhat_ky_he_thong(db, nguoi_lam, KHOA_TAI_KHOAN, "users", u.id, cu=f"{u.username}: đang hoạt động",
                         moi=f"{u.username}: bị khoá", now=now)
    db.commit()
    return u


def mo_khoa_tai_khoan(db: Session, nguoi_lam: User, u: User, now: datetime | None = None) -> User:
    if u.is_active:
        raise TaiKhoanError("Tài khoản này đang hoạt động")
    u.is_active = True
    ghi_nhat_ky_he_thong(db, nguoi_lam, MO_KHOA_TAI_KHOAN, "users", u.id, cu=f"{u.username}: bị khoá",
                         moi=f"{u.username}: đang hoạt động", now=now)
    db.commit()
    return u


def dat_lai_mat_khau(db: Session, nguoi_lam: User, u: User, now: datetime | None = None) -> str:
    """Sinh mat khau tam (tra ve 1 lan), bat doi khi dang nhap: moi API khac cua tai khoan nay tra 403 cho toi khi doi.
    Nhat ky chi ghi "da dat lai", khong ghi mat khau."""
    mk = mat_khau_tam()
    u.password_hash, u.phai_doi_mat_khau = hash_password(mk), True
    ghi_nhat_ky_he_thong(db, nguoi_lam, DAT_LAI_MAT_KHAU, "users", u.id,
                         moi=f"{u.username}: đặt mật khẩu tạm, bắt đổi khi đăng nhập", now=now)
    db.commit()
    return mk


def doi_mat_khau(db: Session, u: User, mat_khau_cu: str, mat_khau_moi: str, now: datetime | None = None) -> User:
    now = now or utcnow()
    if not verify_password(mat_khau_cu or "", u.password_hash):
        raise TaiKhoanError("Mật khẩu hiện tại không đúng")
    if len(mat_khau_moi or "") < MAT_KHAU_TOI_THIEU:
        raise TaiKhoanError(f"Mật khẩu mới phải có ít nhất {MAT_KHAU_TOI_THIEU} ký tự")
    if len(mat_khau_moi) > MAT_KHAU_TOI_DA:
        raise TaiKhoanError(f"Mật khẩu mới dài tối đa {MAT_KHAU_TOI_DA} ký tự")
    if mat_khau_moi == mat_khau_cu:
        raise TaiKhoanError("Mật khẩu mới phải khác mật khẩu hiện tại")
    u.password_hash, u.phai_doi_mat_khau, u.doi_mat_khau_luc = hash_password(mat_khau_moi), False, now
    ghi_nhat_ky_he_thong(db, u, DOI_MAT_KHAU, "users", u.id, moi=f"{u.username}: tự đổi mật khẩu", now=now)
    db.commit()
    return u
