import { useCallback } from 'react'
import { useSelector } from 'react-redux'
import { selectUser } from '../store/authSlice.js'

/**
 * Phân quyền phía giao diện (DA2). Danh sách mã quyền lấy từ /api/toi (trường `quyen`, sinh từ app/quyen.py).
 * Giao diện chỉ ẩn menu, nút cho gọn; backend vẫn kiểm tra và trả 403 nếu gọi thẳng.
 */
export const Q = {
  CONG_NHAN_XEM: 'cong_nhan.xem',
  CONG_NHAN_SUA: 'cong_nhan.sua',
  MAU_MAT: 'mau_mat.quan_ly',
  CHAM_CONG_XEM: 'cham_cong.xem',
  LUOT_HOM_NAY: 'luot.xem_hom_nay',
  CHAM_CONG_SUA: 'cham_cong.sua',
  PHEP_DE_NGHI: 'phep.de_nghi',
  PHEP_DUYET: 'phep.duyet',
  PHAN_CA: 'phan_ca.sua',                  // DA7: phân ca (tổ trưởng: tổ mình, từ hôm nay trở đi)
  CAU_HINH: 'cau_hinh.sua',
  TAI_KHOAN: 'tai_khoan.quan_ly',
  NHAT_KY_HE_THONG: 'nhat_ky_he_thong.xem',
  MAN_HINH_CONG: 'man_hinh_cong.xem',
  LUOT_DANH_GIA: 'luot.danh_gia',
  BAO_CAO: 'bao_cao.xem',
  CHUNG_CHI_XEM: 'chung_chi.xem',          // DA3: xem chứng chỉ (tổ trưởng: tổ mình)
  CHUNG_CHI_SUA: 'chung_chi.sua',          // DA3: thêm / sửa / thu hồi chứng chỉ, sửa danh mục
  SUC_KHOE: 'suc_khoe.chi_tiet',           // DA3: xem / sửa khám sức khoẻ (dữ liệu nhạy cảm)
  DIEU_KIEN_XEM: 'dieu_kien.xem',          // DA3: xem điều kiện vào làm (xanh / vàng / đỏ)
  GIAM_SAT_XEM: 'giam_sat.xem',            // DA5: hình trực tiếp và tình trạng camera phòng lab
  VI_PHAM_XEM: 'vi_pham.xem',              // DA5: sự kiện vi phạm (tổ trưởng: tổ mình)
  VI_PHAM_XAC_MINH: 'vi_pham.xac_minh',    // DA6: xác minh, ghi vi phạm bằng tay, lập biên bản
}

/** Có MỘT trong các mã (không truyền mã nào = chỉ cần đăng nhập) */
export function coQuyen(user, ...ma) {
  const q = user?.quyen ?? []
  return ma.length === 0 || ma.some((m) => q.includes(m))
}

/** Hook: const co = useQuyen(); co(Q.CONG_NHAN_SUA) */
export function useQuyen() {
  const user = useSelector(selectUser)
  return useCallback((...ma) => coQuyen(user, ...ma), [user])
}

/**
 * Quyền cần để mở từng trang (một trong các mã). Dùng chung cho menu (DashboardLayout) và chặn mở thẳng địa chỉ
 * (RequireQuyen trong App.jsx). Thứ tự = thứ tự ưu tiên khi chọn trang đầu tiên sau đăng nhập.
 */
export const QUYEN_TRANG = {
  '/': [Q.CHAM_CONG_XEM, Q.CHUNG_CHI_XEM],  // DA3: giám sát an toàn xem phần hồ sơ an toàn
  '/cong-nhan': [Q.CONG_NHAN_XEM],
  '/to-doi': [Q.CONG_NHAN_XEM],
  '/nha-thau': [Q.CONG_NHAN_XEM],
  '/lich-su': [Q.CHAM_CONG_XEM, Q.LUOT_HOM_NAY],
  '/bang-cong': [Q.CHAM_CONG_XEM],
  '/bang-cong-thang': [Q.CHAM_CONG_XEM],
  '/viec-can-xu-ly': [Q.CHAM_CONG_SUA, Q.PHEP_DE_NGHI, Q.PHEP_DUYET, Q.CHUNG_CHI_XEM],
  '/phan-ca': [Q.PHAN_CA, Q.CHAM_CONG_XEM],
  '/ngay-nghi': [Q.CHAM_CONG_SUA, Q.CAU_HINH],
  '/cau-hinh-ca': [Q.CAU_HINH],
  '/cau-hinh-cong': [Q.CAU_HINH],
  '/tai-khoan': [Q.TAI_KHOAN],
  '/nhat-ky': [Q.NHAT_KY_HE_THONG],
  '/danh-muc-chung-chi': [Q.CHUNG_CHI_XEM],
  '/giam-sat': [Q.GIAM_SAT_XEM],
  '/vi-pham': [Q.VI_PHAM_XEM],
  '/man-hinh-cong': [Q.MAN_HINH_CONG],
}

/** Trang mở đầu tiên sau đăng nhập: bảo vệ (chỉ xem lượt hôm nay) -> màn hình cổng; còn lại trang đầu có quyền. */
export function trangDauTien(user) {
  if (!coQuyen(user, Q.CHAM_CONG_XEM, Q.CONG_NHAN_XEM) && coQuyen(user, Q.MAN_HINH_CONG)) return '/man-hinh-cong'
  const trang = Object.entries(QUYEN_TRANG).find(([, ma]) => coQuyen(user, ...ma))
  return trang ? trang[0] : '/man-hinh-cong'
}

/** Trang quản lý đầu tiên có quyền, trừ Màn hình cổng (nút quay lại của Màn hình cổng; bảo vệ -> Lịch sử kiểm tra) */
export function trangQuanLy(user) {
  const trang = Object.entries(QUYEN_TRANG).find(([p, ma]) => p !== '/man-hinh-cong' && coQuyen(user, ...ma))
  return trang ? trang[0] : null
}

/** Quyền của một đường dẫn đang mở (trang con /cong-nhan/12 theo /cong-nhan) */
export function quyenCuaDuongDan(path) {
  if (QUYEN_TRANG[path]) return QUYEN_TRANG[path]
  const goc = Object.keys(QUYEN_TRANG).find((p) => p !== '/' && path.startsWith(`${p}/`))
  return goc ? QUYEN_TRANG[goc] : []
}
