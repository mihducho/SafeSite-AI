// Nhãn tiếng Việt + tông màu cho các mã trong CSDL (không bao giờ hiện mã kỹ thuật như KHONG_DAT ra giao diện).
// Tông màu (badge chữ đậm trên nền nhạt, styles/global.css .pill):
//   ok      xanh  : đạt, đã ghi giờ vào/ra, đang làm, đã đồng ý
//   bad     đỏ    : không đạt, nghi giả mạo khuôn mặt, thiếu giờ ra, nghỉ việc
//   warn    vàng  : không xác định, nhiều người, không nhận ra, chưa xác thực khuôn mặt, đi muộn, ngoài ca
//   info    xanh dương: chấm thủ công
//   neutral xám   : chưa vào, không có người, cổng chỉ nhận khuôn mặt, bỏ qua trùng, không ghi công

export const KET_QUA = {
  DAT: ['Đạt', 'ok'],
  KHONG_DAT: ['Không đạt', 'bad'],
  KHONG_XAC_DINH: ['Không xác định', 'warn'],
  NHIEU_NGUOI: ['Nhiều người', 'warn'],
  KHONG_CO_NGUOI: ['Không có người', 'neutral'],
  KHONG_KIEM_TRA: ['Cổng chỉ nhận khuôn mặt', 'neutral'],   // cổng chế độ chi_khuon_mat: không kiểm tra đồ bảo hộ
}

export const HANH_DONG = {
  ghi_vao: ['Đã ghi giờ vào', 'ok'],
  ghi_ra: ['Đã ghi giờ ra', 'ok'],
  bo_qua_trung: ['Bỏ qua trùng', 'neutral'],
  khong_ghi: ['Không ghi công', 'neutral'],
}

export const MAT = {
  DA_NHAN_RA: ['Đã nhận ra', 'ok'],
  KHONG_NHAN_RA: ['Không nhận ra', 'warn'],
  KHONG_THAY_MAT: ['Không thấy mặt', 'warn'],
  NGHI_GIA_MAO: ['Chưa xác thực khuôn mặt', 'warn'],   // lần đầu nghi giả mạo: mời thử lại, chưa kết luận
  GIA_MAO: ['Nghi giả mạo khuôn mặt', 'bad'],          // nghi giả mạo hai lượt liền nhau: không ghi công, lưu ảnh
}

/** Lý do không ghi công của lượt (ly_do_ghi). Mã khác: không hiện thêm gì. */
export const LY_DO_GHI = {
  ngoai_gio_vao: 'Ngoài giờ vào ca',
  sap_het_ca: 'Sắp hết ca, không ghi giờ vào',
  chua_xac_thuc: 'Chưa xác thực được khuôn mặt, chờ thử lại',
  gia_mao: 'Nghi giả mạo khuôn mặt',
  khong_du_dieu_kien: 'Hồ sơ an toàn chưa đủ',
}

/** Vì sao lượt kiểm tra không có ảnh (máy chủ trả anh_trung_luot khi người đó vừa có ảnh ở một lượt ngay trước, cùng lý do) */
export const viSaoKhongAnh = (c) => (c.anh_trung_luot ? `Trùng lượt ${c.anh_trung_luot.gio}, không lưu thêm ảnh` : 'Lượt này không có ảnh')

export const CHAM_CONG = {
  binh_thuong: ['Bình thường', 'ok'],
  ngoai_ca: ['Ngoài ca', 'warn'],
  cham_thu_cong: ['Chấm thủ công', 'info'],
  chua_vao: ['Chưa vào', 'neutral'],
}

export const CONG_NHAN = {
  dang_lam: ['Đang làm', 'ok'],
  nghi_viec: ['Nghỉ việc', 'bad'],
}

export const HUONG = { vao: 'Vào', ra: 'Ra' }

export const THIEU = { thieu_mu: 'thiếu mũ bảo hộ', thieu_ao: 'thiếu áo phản quang' }
export const THIEU_NGAN = { thieu_mu: 'Mũ bảo hộ', thieu_ao: 'Áo phản quang' }
export const DO_BAO_HO = { hardhat: 'mũ bảo hộ', vest: 'áo phản quang' }   // tên món trong ppe.items (settings.yaml)
export const DO_BAO_HO_TEN = { hardhat: 'Mũ bảo hộ', vest: 'Áo phản quang' }

/** ["thieu_mu", "thieu_ao"] -> "Thiếu mũ bảo hộ, thiếu áo phản quang" (viết hoa chữ đầu) */
export function thieuText(list) {
  const s = (list ?? []).map((t) => THIEU[t] ?? t).join(', ')
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : ''
}

/**
 * Trạng thái ngày công DO BACKEND TÍNH (trường trang_thai_ngay + ten_trang_thai, docs/LOGIC_CHAM_CONG.md mục 10).
 * Giao diện chỉ chọn tông màu theo mã, không tự suy ra trạng thái. kind = lớp màu ô ở bảng công tháng.
 */
export const TRANG_THAI_NGAY = {
  dang_lam: ['Đang làm', 'info', 'dang'],
  thieu_gio_ra: ['Thiếu giờ ra', 'bad', 'thieu'],
  du_cong: ['Đủ công', 'ok', 'du'],
  di_muon: ['Đi muộn', 'warn', 'muon'],
  ve_som: ['Về sớm', 'warn', 'muon'],
  di_muon_ve_som: ['Đi muộn, về sớm', 'warn', 'muon'],
  di_muon_co_phep: ['Đi muộn có phép', 'info', 'phep'],
  ve_som_co_phep: ['Về sớm có phép', 'info', 'phep'],
  chua_vao: ['Chưa vào', 'neutral', 'trong'],
  vang: ['Vắng', 'bad', 'vang'],
  nghi_tuan: ['Nghỉ tuần', 'neutral', 'nghi'],
  nghi_phep: ['Nghỉ phép', 'info', 'nghiphep'],
  cong_tac: ['Công tác', 'ok', 'congtac'],   // DA7: đi công tác có phép, không qua cổng
  nghi_le: ['Nghỉ lễ', 'neutral', 'nghile'],   // DA7 bước 2: ba trạng thái này ngày công 0, không phải vắng
  ngung_viec: ['Ngừng việc', 'neutral', 'ngungviec'],
  khac_to: ['Ở tổ khác', 'neutral', 'khacto'],   // chỉ có ở bảng công tháng xem theo một tổ
  chua_den: ['Chưa đến', 'neutral', 'trong'],
  ngoai_thoi_gian_lam_viec: ['Ngoài thời gian làm việc', 'neutral', 'ngoai'],
}

/** Dòng bảng công (API) -> [chữ, tông] theo trạng thái backend */
export function trangThaiNgay(r) {
  const [text, tone] = TRANG_THAI_NGAY[r.trang_thai_ngay] ?? [r.ten_trang_thai ?? '', 'neutral']
  return [r.ten_trang_thai ?? text, tone]
}

/** Chú thích của trạng thái ngày: tên ngày lễ, lý do ngừng việc (rê chuột mới hiện); không có gì thì undefined */
export const chuThichNgay = (r) => [
  r.ten_ngay_le && `Ngày lễ: ${r.ten_ngay_le}`, r.ngung_viec && `Ngừng việc: ${r.ngung_viec}`,
].filter(Boolean).join('\n') || undefined

/** Ca của một người trong một ngày lấy từ đâu (máy chủ trả mã nguon) */
export const NGUON_CA = { phan_ca: 'phân ca riêng', to: 'ca của tổ', ca_chung: 'ca chung', gio_cong: 'theo giờ công đã có' }

export const TRANG_THAI_PHIEN = {
  mo: ['Đang mở', 'info'],
  dong: ['Đã đóng', 'ok'],
  thieu_gio_ra: ['Thiếu giờ ra', 'bad'],
  huy: ['Đã huỷ', 'neutral'],
}
export const NGUON = { tu_dong: 'Tự động', thu_cong: 'Thủ công' }
// co_sua_tay (backend): ngày có phiên thêm / sửa tay hoặc có phiên bị huỷ; dấu này giữ luôn, kể cả khi đã huỷ phiên tay
export const SUA_TAY_TIP = 'Có can thiệp thủ công: thêm, sửa hoặc huỷ phiên. Xem Nhật ký sửa để biết ai sửa, lúc nào, lý do.'

export const LOAI_PHEP = {
  ve_som: 'Về sớm',
  di_muon: 'Đi muộn',
  ra_ngoai_cong_viec: 'Ra ngoài vì công việc',
  nghi_ca_ngay: 'Nghỉ cả ngày',
}

export const NHAT_KY = {
  them_phien: 'Thêm phiên',
  sua_vao: 'Sửa giờ vào',
  sua_ra: 'Sửa giờ ra',
  huy_phien: 'Huỷ phiên',
  dong_khi_nghi_viec: 'Đóng phiên khi nghỉ việc',
  them_phep: 'Thêm phép',
  huy_phep: 'Huỷ phép',
  duyet_phep: 'Duyệt phép',
  tu_choi_phep: 'Từ chối phép',
  xac_nhan_khong_phep: 'Xác nhận không phép',
  xac_nhan_vang: 'Xác nhận vắng không phép',
  bo_qua_chua_cham_cong: 'Bỏ qua lời nhắc chưa chấm công',
  bao_nham: 'Báo nhầm',
}

/** Loại mục trong Việc cần xử lý -> [chữ, tông] */
export const VIEC = {
  thieu_gio_ra: ['Thiếu giờ ra', 'bad'],
  di_muon_khong_phep: ['Đi muộn chưa có phép', 'warn'],
  ve_som_khong_phep: ['Về sớm chưa có phép', 'warn'],
  vang_khong_phep: ['Vắng chưa có phép', 'bad'],
  // lời nhắc, KHÔNG phải vi phạm: camera phòng lab thấy (DA5), hoặc quét ở cổng lúc cuối ca / sau giờ làm (DA7)
  co_mat_chua_cham_cong: ['Có mặt nhưng chưa chấm công', 'info'],
  nghi_phep_van_di_lam: ['Có phép nghỉ nhưng vẫn đi làm', 'warn'],   // DA7
  phep_cho_duyet: ['Phép chờ duyệt', 'info'],
  // DA3: hồ sơ an toàn (backend chỉ trả mục người xem xử lý được; mục sức khoẻ chỉ người xem được sức khoẻ)
  chung_chi_het_han: ['Chứng chỉ hết hạn', 'bad'],
  thieu_chung_chi: ['Thiếu chứng chỉ', 'bad'],
  chung_chi_sap_het_han: ['Chứng chỉ sắp hết hạn', 'warn'],
  kham_qua_han: ['Khám sức khoẻ quá hạn', 'bad'],
  kham_khong_du: ['Không đủ sức khoẻ', 'bad'],
  kham_sap_den_han: ['Sắp đến hạn khám', 'warn'],
  hop_dong_het_han: ['Hợp đồng hết hạn', 'bad'],
  hop_dong_sap_het_han: ['Hợp đồng sắp hết hạn', 'warn'],
  bao_ho_den_han_thay: ['Đồ bảo hộ đến hạn thay', 'warn'],  // DA3 mục 5
}

/** Điều kiện vào làm hôm nay (DA3, backend tính): màu -> [chữ, tông] */
export const DIEU_KIEN = {
  xanh: ['Đủ điều kiện', 'ok'],
  vang: ['Sắp hết hạn', 'warn'],
  do: ['Chưa đủ điều kiện', 'bad'],
}

/**
 * Nhóm huấn luyện an toàn, vệ sinh lao động (NĐ 44/2016/NĐ-CP Điều 17; theo quy định hiện hành, cần đối chiếu văn bản
 * gốc): [số, mô tả]
 */
export const NHOM_HUAN_LUYEN = [
  [1, 'Người quản lý phụ trách công tác an toàn, vệ sinh lao động'],
  [2, 'Người làm công tác an toàn, vệ sinh lao động'],
  [3, 'Người làm công việc có yêu cầu nghiêm ngặt về an toàn, vệ sinh lao động'],
  [4, 'Người lao động không thuộc các nhóm 1, 2, 3, 5, 6'],
  [5, 'Người làm công tác y tế'],
  [6, 'An toàn, vệ sinh viên'],
]

export const LOAI_NHA_THAU = { chinh: 'Nhà thầu chính', phu: 'Nhà thầu phụ' }
export const KET_LUAN_KHAM = { du: ['Đủ sức khoẻ', 'ok'], khong_du: ['Không đủ sức khoẻ', 'bad'] }
export const LOAI_HOP_DONG = {
  xac_dinh_thoi_han: 'Xác định thời hạn',
  khong_xac_dinh_thoi_han: 'Không xác định thời hạn',
}
export const CAN_DOI_CHIEU = 'Theo quy định hiện hành, cần đối chiếu văn bản gốc.'
/** DA3 mục 5: món đồ bảo hộ cấp phát (giống app/services/bao_ho.py MON) */
export const MON_BAO_HO = {
  mu: 'Mũ bảo hộ', ao_phan_quang: 'Áo phản quang', giay: 'Giày bảo hộ', gang_tay: 'Găng tay bảo hộ',
  day_dai_an_toan: 'Dây đai an toàn', khac: 'Đồ bảo hộ khác',
}

/** Trạng thái phép (DA2: phép do tổ trưởng đề nghị chờ ban chỉ huy / nhân sự duyệt; chỉ phép đã duyệt có tác dụng) */
export const TRANG_THAI_PHEP = {
  cho_duyet: ['Chờ duyệt', 'warn'],
  da_duyet: ['Đã duyệt', 'ok'],
  tu_choi: ['Từ chối', 'bad'],
  huy: ['Đã huỷ', 'neutral'],
}

/** Vai trò tài khoản (app/quyen.py VAI_TRO), theo thứ tự hiện trong danh sách chọn */
export const VAI_TRO = {
  quan_tri: 'Quản trị',
  ban_chi_huy: 'Ban chỉ huy',
  giam_sat_an_toan: 'Giám sát an toàn',
  to_truong: 'Tổ trưởng',
  nhan_su: 'Nhân sự',
  bao_ve: 'Bảo vệ',
}

/** Ngày nghỉ hằng tuần (Cấu hình ca): [mã, chữ ngắn, chữ đủ] */
export const THU_TUAN = [
  ['thu_hai', 'T2', 'Thứ Hai'], ['thu_ba', 'T3', 'Thứ Ba'], ['thu_tu', 'T4', 'Thứ Tư'], ['thu_nam', 'T5', 'Thứ Năm'],
  ['thu_sau', 'T6', 'Thứ Sáu'], ['thu_bay', 'T7', 'Thứ Bảy'], ['chu_nhat', 'CN', 'Chủ nhật'],
]

// ─── DA5: giám sát phòng lab, vi phạm ───
export const CHUA_RO = 'Chưa rõ danh tính'
export const DANH_TINH = { da_xac_dinh: 'Đã rõ danh tính', chua_ro: CHUA_RO }

export const LOAI_VI_PHAM = { thieu_bao_ho: 'Thiếu đồ bảo hộ', nguoi_la: 'Người lạ', ghi_tay: 'Ghi bằng tay' }   // hai loại đầu do camera phát hiện

/** Vi phạm ghi bằng tay, camera không thấy (giống app/services/xu_ly_vi_pham.py LOAI_GHI_TAY, có test so hai nơi) */
export const LOAI_GHI_TAY = {
  hut_thuoc: 'Hút thuốc sai nơi quy định',
  khong_day_an_toan: 'Không đeo dây an toàn khi làm trên cao',
  vao_khu_vuc_cam: 'Vào khu vực cấm hoặc nguy hiểm',
  dung_may_sai: 'Dùng máy, thiết bị khi chưa được phép hoặc sai cách',
  ruou_bia: 'Uống rượu bia trong giờ làm',
  thieu_do_khac: 'Thiếu đồ bảo hộ khác (giày, găng tay, kính)',
  khac: 'Vi phạm khác',
}
export const laGhiTay = (e) => e.loai === 'ghi_tay'

/** Trạng thái xác minh vi phạm */
export const XAC_MINH = {
  cho_xac_minh: ['Chờ xác minh', 'warn'],
  dung: ['Đúng vi phạm', 'bad'],
  bao_nham: ['Báo nhầm', 'neutral'],
}

/** DA6: biên bản nhắc nhở. Chữ của hai bảng này giống app/services/bien_ban.py (có test so hai nơi) */
export const TRANG_THAI_BIEN_BAN = {
  nhap: ['Bản nháp', 'info'],
  cho_ky: ['Chờ ký', 'warn'],
  da_ky: ['Đã ký', 'ok'],
  huy: ['Đã huỷ', 'neutral'],
}
export const MUC_XU_LY = {
  nhac_nho: 'Nhắc nhở',
  bao_to_truong: 'Nhắc nhở và báo tổ trưởng',
  de_xuat_xu_ly: 'Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động',
}

/** Vì sao vi phạm kết thúc (ly_do_dong) */
export const VI_SAO_KET_THUC = {
  du_do: 'Đã mang đủ đồ bảo hộ',
  mat_dau: 'Người đó không còn trong hình',
  chua_ro: 'Không còn nhìn rõ mũ, áo',
  doi_danh_tinh: 'Nhận ra là người khác',
  nhan_ra_cong_nhan: 'Nhận ra là công nhân đã đăng ký',
  khong_ro_mat: 'Không còn nhìn rõ mặt',
  dung_chuong_trinh: 'Giám sát được tắt',
  mat_hinh: 'Mất hình từ camera',
  tat_dot_ngot: 'Hệ thống bị tắt đột ngột',
  da_gop: 'Đã gộp vào vi phạm khác của cùng người',
}

/** Vì sao không có ảnh, clip (ly_do_khong_anh, ly_do_khong_clip) */
export const KHONG_CO_ANH = {
  dang_ghi: 'Ảnh đang được ghi, thường xong sau vài giây.',
  da_xoa: 'Ảnh đã được xoá vì quá thời hạn lưu.',
  khong_ghi_duoc: 'Không ghi được ảnh của vi phạm này.',
  khong_kem: 'Người ghi không kèm ảnh.',
}
export const KHONG_CO_CLIP = {
  dang_ghi: 'Clip đang được ghi, thường xong sau khoảng 10 giây.',
  da_xoa: 'Clip đã được xoá vì quá thời hạn lưu.',
  khong_ghi_duoc: 'Không ghi được clip của vi phạm này.',
  khong_duoc_xem: 'Tổ trưởng chỉ xem được ảnh, vì clip không làm mờ mặt người khác.',
  khong_kem: 'Vi phạm ghi bằng tay nên không có clip.',
}

/** Một câu cho mọi loại vi phạm: "Thiếu mũ bảo hộ, áo phản quang"; loại không có món nào thì là tên loại: "Người lạ", "Hút thuốc sai nơi quy định" */
export const moTaViPham = (loai, monThieu, loaiGhiTay) => (
  monThieu.length ? `Thiếu ${monThieu.map((k) => DO_BAO_HO[k] ?? k).join(', ')}` : LOAI_GHI_TAY[loaiGhiTay] ?? LOAI_VI_PHAM[loai])

/** Tình trạng giám sát phòng lab (API hoặc sự kiện giam_sat_trang_thai) + tình trạng WebSocket -> [câu, tông] */
export function trangThaiGiamSat(st, ws) {
  if (ws === 'mat') return ['Mất kết nối tới máy chủ, đang kết nối lại', 'bad']
  if (!st) return ['Đang hỏi tình trạng giám sát', 'neutral']
  if (st.van_de?.includes('trung_camera')) return ['Camera giám sát trùng với camera của cổng nên không mở được. Quản trị cần chọn camera khác.', 'bad']
  if (st.mat_camera) return ['Mất kết nối camera, đang tự thử lại', 'bad']
  if (st.trang_thai === 'dang_chay') return ['Giám sát đang chạy', 'ok']
  if (st.trang_thai === 'dang_khoi_dong') return ['Giám sát đang khởi động, chờ một lát', 'warn']
  if (st.trang_thai === 'tat') return ['Giám sát đang tắt', 'neutral']
  return ['Giám sát gặp lỗi, đang tự thử lại', 'bad']
}

/** Trạng thái cổng (sự kiện trang_thai + tình trạng WebSocket) bằng câu dễ hiểu -> [câu ngắn, câu dài, tông] */
export function trangThaiCong(st, ws) {
  if (ws === 'mat') return ['Mất kết nối máy chủ', 'Mất kết nối tới máy chủ, đang kết nối lại', 'bad']
  if (ws !== 'mo' || !st) return ['Đang kết nối', 'Đang kết nối tới cổng', 'warn']
  if (st.mat_camera) return ['Mất kết nối camera', 'Mất kết nối camera, đang thử lại', 'bad']
  if (st.trang_thai === 'dang_khoi_dong') return ['Đang khởi động', 'Cổng đang khởi động camera', 'warn']
  if (st.trang_thai === 'tat') return ['Cổng đang tắt', 'Cổng đang tắt', 'bad']
  if (st.trang_thai === 'dang_chay' && !st.loi) {
    return st.pha === 'KIEM_TRA'
      ? ['Đang kiểm tra', 'Đang kiểm tra một người tại cổng', 'warn']
      : ['Cổng đang chạy', 'Cổng đang hoạt động, sẵn sàng kiểm tra', 'ok']
  }
  return ['Cổng gặp lỗi', 'Hệ thống kiểm tra tạm gián đoạn', 'bad']
}
