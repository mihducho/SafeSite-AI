"""Phan quyen 6 vai tro (DE_TAI_DO_AN.md muc 5; PROMPT_DA2_PHAN_QUYEN.md muc 2). Ma tran quyen viet trong code, khong lam
bang vai tro rieng (quyet dinh 22/12/2026, DE_TAI_DO_AN.md muc 13).

- Moi tai khoan MOT vai tro (users.role). Gia tri cu "admin" (truoc DA2) duoc coi la quan_tri (VAI_TRO_CU), de test va
  du lieu cu chay duoc; migration 0003_phan_quyen doi "admin" -> "quan_tri" trong CSDL.
- MA_TRAN: moi dong 1 ma quyen, ghi muc cua tung vai tro: CO (moi to) hoac TO (chi to minh); vai tro khong co trong dong
  = khong co quyen. Dong nao cua DE_TAI_DO_AN.md muc 5 co hai muc (vd "Chung chi: Co / Xem") thi tach hai ma (.xem / .sua).
  Quyen cua module chua lam (chung chi, suc khoe, giam sat, vi pham, tang ca, phan ca) khai bao san cho DA3, DA5-DA7.
- co_quyen(user, ma): vai tro co ma do (CO hoac TO). Pham vi to: pham_vi_to(user) = None (moi to) hoac id to cua to
  truong. To truong: MOI du lieu deu chi trong to minh (cong nhan, bang cong, luot, phep...), tru man hinh cong.
- yeu_cau(*ma): dependency FastAPI. Chua dang nhap / tai khoan bi khoa -> 401 (app/auth.py current_user). Khong co ma
  nao trong cac ma da neu -> 403 {"detail": "Bạn không có quyền <mô tả quyền>"}. Tai khoan dang phai doi mat khau (sau
  khi quan tri tao hoac dat lai) -> 403, tru duong dan danh dau khi_phai_doi_mat_khau=True (/api/toi, doi mat khau...).
  Ham tao ra mang thuoc tinh ma_quyen: test Q1 duyet moi route /api, route nao khong co dependency mang thuoc tinh nay
  (va khong nam trong danh sach cong khai) thi test hong.
"""
from fastapi import Depends, HTTPException

from app.auth import current_user
from app.models import User

# --- vai tro (users.role) ---
QUAN_TRI, BAN_CHI_HUY, GIAM_SAT_AN_TOAN = "quan_tri", "ban_chi_huy", "giam_sat_an_toan"
TO_TRUONG, NHAN_SU, BAO_VE = "to_truong", "nhan_su", "bao_ve"
VAI_TRO = {  # thu tu = thu tu cot cua DE_TAI_DO_AN.md muc 5
    QUAN_TRI: "Quản trị",
    BAN_CHI_HUY: "Ban chỉ huy",
    GIAM_SAT_AN_TOAN: "Giám sát an toàn",
    TO_TRUONG: "Tổ trưởng",
    NHAN_SU: "Nhân sự",
    BAO_VE: "Bảo vệ",
}
VAI_TRO_CU = {"admin": QUAN_TRI}  # tai khoan tao truoc DA2

# --- ma quyen ---
CONG_NHAN_XEM = "cong_nhan.xem"
CONG_NHAN_SUA = "cong_nhan.sua"
MAU_MAT = "mau_mat.quan_ly"
CHUNG_CHI_XEM = "chung_chi.xem"
CHUNG_CHI_SUA = "chung_chi.sua"
SUC_KHOE = "suc_khoe.chi_tiet"
DIEU_KIEN_XEM = "dieu_kien.xem"
CHAM_CONG_XEM = "cham_cong.xem"
LUOT_HOM_NAY = "luot.xem_hom_nay"
CHAM_CONG_SUA = "cham_cong.sua"
PHEP_DE_NGHI = "phep.de_nghi"
TANG_CA_DE_NGHI = "tang_ca.de_nghi"
PHEP_DUYET = "phep.duyet"
TANG_CA_DUYET = "tang_ca.duyet"
PHAN_CA = "phan_ca.sua"
CAU_HINH = "cau_hinh.sua"
TAI_KHOAN = "tai_khoan.quan_ly"
NHAT_KY_HE_THONG = "nhat_ky_he_thong.xem"
MAN_HINH_CONG = "man_hinh_cong.xem"
GIAM_SAT_XEM = "giam_sat.xem"
VI_PHAM_XEM = "vi_pham.xem"
VI_PHAM_XAC_MINH = "vi_pham.xac_minh"
LUOT_DANH_GIA = "luot.danh_gia"
BAO_CAO = "bao_cao.xem"
BAO_CAO_AN_TOAN = "bao_cao.an_toan"

CO, TO = "co", "to_minh"
_QT, _BCH, _GS, _TT, _NS, _BV = QUAN_TRI, BAN_CHI_HUY, GIAM_SAT_AN_TOAN, TO_TRUONG, NHAN_SU, BAO_VE

# (ma, mo ta dung trong cau 403 "Bạn không có quyền <mô tả>", dong cua DE_TAI_DO_AN.md muc 5, {vai tro: muc})
MA_TRAN = [
    (CONG_NHAN_XEM, "xem công nhân, tổ đội", "Xem công nhân, tổ đội",
     {_QT: CO, _BCH: CO, _GS: CO, _TT: TO, _NS: CO}),
    (CONG_NHAN_SUA, "thêm, sửa công nhân, nhà thầu, tổ đội, hợp đồng",
     "Thêm, sửa công nhân, nhà thầu, tổ đội, hợp đồng", {_QT: CO, _NS: CO}),
    (MAU_MAT, "xem, ghi nhận đồng ý và quản lý mẫu khuôn mặt (dữ liệu sinh trắc)",
     "Đồng ý và mẫu khuôn mặt (dữ liệu sinh trắc)", {_QT: CO, _NS: CO}),
    (CHUNG_CHI_XEM, "xem chứng chỉ, huấn luyện an toàn", "Chứng chỉ, huấn luyện an toàn",
     {_QT: CO, _BCH: CO, _GS: CO, _TT: TO, _NS: CO}),
    (CHUNG_CHI_SUA, "thêm, sửa chứng chỉ, huấn luyện an toàn", "Chứng chỉ, huấn luyện an toàn",
     {_QT: CO, _GS: CO, _NS: CO}),
    (SUC_KHOE, "xem, sửa chi tiết khám sức khoẻ (dữ liệu sức khoẻ)", "Khám sức khoẻ: chi tiết (dữ liệu sức khoẻ)",
     {_QT: CO, _NS: CO}),
    (DIEU_KIEN_XEM, "xem điều kiện vào làm", "Điều kiện vào làm (chỉ màu và lý do chung)",
     {_QT: CO, _BCH: CO, _GS: CO, _TT: TO, _NS: CO, _BV: CO}),
    (CHAM_CONG_XEM, "xem bảng công, lịch sử lượt cổng", "Xem bảng công, lịch sử lượt cổng",
     {_QT: CO, _BCH: CO, _TT: TO, _NS: CO}),
    (LUOT_HOM_NAY, "xem lượt cổng hôm nay", "Xem bảng công, lịch sử lượt cổng", {_BV: CO}),
    (CHAM_CONG_SUA, "chấm công tay (thêm, sửa, huỷ phiên), xác nhận không phép",
     "Chấm công tay (thêm, sửa, huỷ phiên), xác nhận không phép", {_QT: CO, _NS: CO}),
    (PHEP_DE_NGHI, "đề nghị phép", "Đề nghị phép, đề nghị tăng ca", {_QT: CO, _TT: TO, _NS: CO}),
    (TANG_CA_DE_NGHI, "đề nghị tăng ca", "Đề nghị phép, đề nghị tăng ca", {_QT: CO, _TT: TO, _NS: CO}),
    (PHEP_DUYET, "duyệt phép", "Duyệt phép", {_QT: CO, _BCH: CO, _NS: CO}),
    (TANG_CA_DUYET, "duyệt tăng ca", "Duyệt tăng ca", {_QT: CO, _BCH: CO}),
    (PHAN_CA, "phân ca", "Phân ca", {_QT: CO, _TT: TO, _NS: CO}),
    (CAU_HINH, "sửa cấu hình ca, ngày lễ, cổng, camera giám sát",
     "Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản", {_QT: CO}),
    (TAI_KHOAN, "quản lý tài khoản", "Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản", {_QT: CO}),
    (NHAT_KY_HE_THONG, "xem nhật ký hệ thống", "Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản", {_QT: CO}),
    (MAN_HINH_CONG, "xem màn hình cổng", "Màn hình cổng",
     {_QT: CO, _BCH: CO, _GS: CO, _TT: CO, _NS: CO, _BV: CO}),
    (GIAM_SAT_XEM, "xem giám sát trực tiếp", "Xem giám sát trực tiếp", {_QT: CO, _BCH: CO, _GS: CO}),
    (VI_PHAM_XEM, "xem sự kiện vi phạm", "Xem sự kiện vi phạm", {_QT: CO, _BCH: CO, _GS: CO, _TT: TO}),
    (VI_PHAM_XAC_MINH, "xác minh vi phạm, lập biên bản", "Xác minh vi phạm, lập biên bản", {_QT: CO, _GS: CO}),
    (LUOT_DANH_GIA, "đánh giá lượt cổng đúng / báo nhầm", "Đánh giá lượt cổng đúng / báo nhầm",
     {_QT: CO, _NS: CO, _BV: CO}),
    (BAO_CAO, "xem báo cáo chấm công, xuất Excel", "Báo cáo, xuất Excel", {_QT: CO, _BCH: CO, _TT: TO, _NS: CO}),
    (BAO_CAO_AN_TOAN, "xem báo cáo an toàn, xuất Excel", "Báo cáo, xuất Excel",
     {_QT: CO, _BCH: CO, _GS: CO, _TT: TO, _NS: CO}),
]
QUYEN = {ma: mo_ta for ma, mo_ta, _, _ in MA_TRAN}
_CUA_VAI_TRO = {vt: {ma: muc[vt] for ma, _, _, muc in MA_TRAN if vt in muc} for vt in VAI_TRO}

KHONG_THUOC_TO = "Công nhân này không thuộc tổ của bạn"
PHAI_DOI_MAT_KHAU = "Bạn cần đổi mật khẩu trước khi tiếp tục"
KHONG_CO_TO = -1  # to truong chua gan to (du lieu sai): khong thay cong nhan nao


def vai_tro(user: User | None) -> str | None:
    """Vai tro da chuan hoa ("admin" -> quan_tri). Vai tro la -> tra nguyen (khong co quyen nao)."""
    if user is None:
        return None
    return VAI_TRO_CU.get(user.role, user.role)


def ten_vai_tro(vt: str | None) -> str:
    """Ten tieng Viet cua ma vai tro ("admin" -> "Quản trị")."""
    vt = VAI_TRO_CU.get(vt, vt)
    return VAI_TRO.get(vt, vt or "")


def quyen_cua(user: User | None) -> dict[str, str]:
    """{ma quyen: muc (co / to_minh)} cua tai khoan."""
    return dict(_CUA_VAI_TRO.get(vai_tro(user), {}))


def co_quyen(user: User | None, ma: str) -> bool:
    if ma not in QUYEN:
        raise KeyError(f"Mã quyền không có trong app/quyen.py: {ma}")
    return ma in _CUA_VAI_TRO.get(vai_tro(user), {})


def co_mot_trong(user: User | None, *ma: str) -> bool:
    return any(co_quyen(user, m) for m in ma)


def la_quan_tri(user: User | None) -> bool:
    return vai_tro(user) == QUAN_TRI


def pham_vi_to(user: User | None) -> int | None:
    """None: xem moi to. To truong: id to cua minh (chua gan to -> KHONG_CO_TO, khong thay ai)."""
    if vai_tro(user) != TO_TRUONG:
        return None
    return user.team_id if user.team_id is not None else KHONG_CO_TO


def kiem_tra_cong_nhan(user: User, worker) -> None:
    """To truong mo cong nhan to khac -> 403 "Công nhân này không thuộc tổ của bạn"."""
    to = pham_vi_to(user)
    if to is not None and (worker is None or worker.team_id != to):
        raise HTTPException(403, KHONG_THUOC_TO)


def to_duoc_xem(user: User, to_doi: int | None) -> int | None:
    """Bo loc to cua cac danh sach: to truong luon bi gioi han vao to minh (bo qua to_doi gui len)."""
    to = pham_vi_to(user)
    return to_doi if to is None else to


def loi_khong_co_quyen(*ma: str) -> HTTPException:
    return HTTPException(403, f"Bạn không có quyền {QUYEN[ma[0]]}")


def kiem_tra(user: User, *ma: str) -> None:
    """Kiem tra trong than ham (vd phan quyen phu thuoc du lieu): khong co ma nao -> 403."""
    if not co_mot_trong(user, *ma):
        raise loi_khong_co_quyen(*ma)


def duoc_dung(user: User | None, *ma: str) -> bool:
    """Cho WebSocket (khong dung dependency): da dang nhap, khong phai doi mat khau, co mot trong cac ma."""
    return user is not None and not user.phai_doi_mat_khau and (not ma or co_mot_trong(user, *ma))


def yeu_cau(*ma: str, khi_phai_doi_mat_khau: bool = False):
    """Dependency: can MOT trong cac ma quyen (khong ma nao = chi can dang nhap). Tra ve User de dung lam tham so."""
    for m in ma:
        if m not in QUYEN:
            raise KeyError(f"Mã quyền không có trong app/quyen.py: {m}")

    def kiem_tra_quyen(user: User = Depends(current_user)) -> User:
        if user.phai_doi_mat_khau and not khi_phai_doi_mat_khau:
            raise HTTPException(403, PHAI_DOI_MAT_KHAU)
        if ma and not co_mot_trong(user, *ma):
            raise loi_khong_co_quyen(*ma)
        return user

    kiem_tra_quyen.ma_quyen = tuple(ma)  # danh dau cho test bao phu duong dan (Q1)
    kiem_tra_quyen.khi_phai_doi_mat_khau = khi_phai_doi_mat_khau
    return kiem_tra_quyen


DANG_NHAP = yeu_cau(khi_phai_doi_mat_khau=True)  # chi can dang nhap: /api/toi, doi mat khau, cau hinh web


def bang_ma_tran_markdown() -> str:
    """Bang ma tran quyen sinh tu MA_TRAN (docs/bao_cao/03_API_VA_GIAO_DIEN.md muc 6; scripts/ma_tran_quyen.py)."""
    chu = {CO: "Có", TO: "Tổ mình"}
    dau = "| Mã quyền | Quyền | Dòng mục 5 | " + " | ".join(f"{t} `{k}`" for k, t in VAI_TRO.items()) + " |"
    dong = [dau, "|" + "---|" * (3 + len(VAI_TRO))]
    for ma, mo_ta, goc, muc in MA_TRAN:
        o = [chu.get(muc.get(vt), "Không") for vt in VAI_TRO]
        dong.append(f"| `{ma}` | {mo_ta[0].upper() + mo_ta[1:]} | {goc} | " + " | ".join(o) + " |")
    return "\n".join(dong)
