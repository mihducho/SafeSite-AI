import client from './client.js'

// Mọi hàm gọi API của backend (DE_TAI.md mục 8, 9.1). Tên trường giữ nguyên như API trả về.
const data = (r) => r.data

// ─── ĐĂNG NHẬP ─────────────────────────────────────────────────────────────────
/** { username, password } -> người đăng nhập như /toi (đặt cookie phiên) */
export const dangNhap = (credentials) => client.post('/dang-nhap', credentials).then(data)
export const dangXuat = () => client.post('/dang-xuat').then(data)
/**
 * Người đang đăng nhập { id, username, full_name, vai_tro, ten_vai_tro, quyen: [mã quyền], to: { id, ten } | null,
 * phai_doi_mat_khau }; chưa đăng nhập -> 401
 */
export const layThongTinToi = () => client.get('/toi').then(data)
/** Tự đổi mật khẩu -> người đăng nhập (phai_doi_mat_khau = false) */
export const doiMatKhau = (matKhauCu, matKhauMoi) =>
  client.post('/toi/doi-mat-khau', { mat_khau_cu: matKhauCu, mat_khau_moi: matKhauMoi }).then(data)
/** Tham số giao diện từ settings.yaml: ngày hôm nay (giờ VN), số mẫu tối thiểu/tối đa, số giây hiện kết quả... */
export const layCauHinhWeb = () => client.get('/cau-hinh-web').then(data)

// ─── TỔNG QUAN ─────────────────────────────────────────────────────────────────
export const layTongQuan = () => client.get('/tong-quan').then(data)

// ─── CÔNG NHÂN ─────────────────────────────────────────────────────────────────
/** params: { q, to_doi, trang_thai, dieu_kien (xanh | vang | do), nha_thau } -> { tong, ds } (ds[i].dieu_kien: { mau, ly_do }) */
export const layDanhSachCongNhan = (params = {}) => client.get('/cong-nhan', { params }).then(data)
export const taoMoiCongNhan = (body) => client.post('/cong-nhan', body).then(data)
export const layChiTietCongNhan = (id) => client.get(`/cong-nhan/${id}`).then(data)
export const capNhatCongNhan = (id, body) => client.patch(`/cong-nhan/${id}`, body).then(data)
/** Cho nghỉ việc: backend xoá toàn bộ mẫu khuôn mặt -> { so_mau_da_xoa, ... } */
export const nghiViec = (id) => client.post(`/cong-nhan/${id}/nghi-viec`).then(data)
export const diLamLai = (id) => client.post(`/cong-nhan/${id}/di-lam-lai`).then(data)
/** Bảng công các ngày gần đây của một người -> { ds } */
export const layBangCongCongNhan = (id, soNgay = 14) =>
  client.get(`/cong-nhan/${id}/bang-cong`, { params: { so_ngay: soNgay } }).then(data)

// ─── ĐỒNG Ý + MẪU KHUÔN MẶT ───────────────────────────────────────────────────
export const layNoiDungDongY = () => client.get('/dong-y/noi-dung').then(data)
export const ghiNhanDongY = (id) => client.post(`/cong-nhan/${id}/dong-y`, { dong_y: true }).then(data)
/** -> { so_mau, toi_thieu, toi_da, du_mau, da_dong_y, ds: [{ id, quality, source, anh }] } */
export const layDanhSachMauMat = (id) => client.get(`/cong-nhan/${id}/mau-mat`).then(data)
/** Chụp 1 mẫu từ khung hình hiện tại của camera cổng (không mở camera riêng) */
export const chupMauMat = (id) => client.post(`/cong-nhan/${id}/mau-mat/chup`).then(data)
/** FormData nhiều ảnh (trường "files") -> { ket_qua: [{ ten, ok, ly_do }], so_mau } */
export const taiLenMauMat = (id, formData) => client.post(`/cong-nhan/${id}/mau-mat/tai-len`, formData).then(data)
export const xoaMauMat = (sampleId) => client.delete(`/mau-mat/${sampleId}`).then(data)
export const xoaTatCaMauMat = (id) => client.delete(`/cong-nhan/${id}/mau-mat`).then(data)
/** Tạo mẫu cho mô hình nhận dạng đang dùng từ ảnh mặt 112×112 của mẫu mô hình cũ -> { tao, da_co, loi, so_mau } */
export const taoLaiMauMat = (id) => client.post(`/cong-nhan/${id}/mau-mat/tao-lai`).then(data)

// ─── TỔ ĐỘI ────────────────────────────────────────────────────────────────────
export const layDanhSachToDoi = () => client.get('/to-doi').then(data)
export const taoMoiToDoi = (body) => client.post('/to-doi', body).then(data)
export const capNhatToDoi = (id, body) => client.patch(`/to-doi/${id}`, body).then(data)

// ─── NHÀ THẦU, HỒ SƠ AN TOÀN (DA3) ─────────────────────────────────────────────
/** -> { ds: [{ id, ten, ma_so_thue, loai, ten_loai, nguoi_lien_he, dien_thoai, ghi_chu, dang_hoat_dong, so_to, so_cong_nhan }] } */
export const layDanhSachNhaThau = () => client.get('/nha-thau').then(data)
export const taoNhaThau = (body) => client.post('/nha-thau', body).then(data)
export const suaNhaThau = (id, body) => client.patch(`/nha-thau/${id}`, body).then(data)
/** Danh mục chứng chỉ -> { ds: [{ id, ten, ten_ngan, ten_hien_thi, nhom_ap_dung, thoi_han_thang, mo_ta, dang_dung }], ghi_chu } */
export const layDanhMucChungChi = () => client.get('/loai-chung-chi').then(data)
export const taoLoaiChungChi = (body) => client.post('/loai-chung-chi', body).then(data)
export const suaLoaiChungChi = (id, body) => client.patch(`/loai-chung-chi/${id}`, body).then(data)
/** Chứng chỉ của 1 công nhân (kể cả đã thu hồi) -> { ds } */
export const layChungChi = (workerId) => client.get(`/cong-nhan/${workerId}/chung-chi`).then(data)
/** { loai_id, so_hieu, noi_cap, ngay_cap, ngay_het_han? (trống = ngày cấp + thời hạn của loại), ghi_chu } */
export const themChungChi = (workerId, body) => client.post(`/cong-nhan/${workerId}/chung-chi`, body).then(data)
export const suaChungChi = (id, body) => client.patch(`/chung-chi/${id}`, body).then(data)
export const thuHoiChungChi = (id, lyDo) => client.post(`/chung-chi/${id}/thu-hoi`, { ly_do: lyDo }).then(data)
/** Khám sức khoẻ (chỉ quản trị, nhân sự) -> { ds, kham_6_thang, ngay_kham_tiep, con_ngay } */
export const laySucKhoe = (workerId) => client.get(`/cong-nhan/${workerId}/suc-khoe`).then(data)
export const themKham = (workerId, body) => client.post(`/cong-nhan/${workerId}/suc-khoe`, body).then(data)
export const suaKham = (id, body) => client.patch(`/suc-khoe/${id}`, body).then(data)
export const layHopDong = (workerId) => client.get(`/cong-nhan/${workerId}/hop-dong`).then(data)
export const themHopDong = (workerId, body) => client.post(`/cong-nhan/${workerId}/hop-dong`, body).then(data)
export const suaHopDong = (id, body) => client.patch(`/hop-dong/${id}`, body).then(data)
// DA3 mục 5: cấp phát đồ bảo hộ (cờ cap_phat_bao_ho.bat; tắt -> 404)
export const layBaoHo = (workerId) => client.get(`/cong-nhan/${workerId}/bao-ho`).then(data)
export const themBaoHo = (workerId, body) => client.post(`/cong-nhan/${workerId}/bao-ho`, body).then(data)
export const suaBaoHo = (id, body) => client.patch(`/bao-ho/${id}`, body).then(data)
/** Tệp scan (JPG, PNG, PDF): loai = 'chung-chi' | 'suc-khoe' | 'hop-dong'; FormData trường "file" */
export const taiTepScan = (loai, id, formData) => client.post(`/${loai}/${id}/tep`, formData).then(data)
/** Điều kiện vào làm -> { mau, ly_do: [{ ma, cau, muc, han }], han_gan_nhat, che_do, dang_lam } */
export const layDieuKien = (workerId, ngay) =>
  client.get(`/cong-nhan/${workerId}/dieu-kien`, { params: ngay ? { ngay } : {} }).then(data)

// ─── LƯỢT KIỂM TRA ─────────────────────────────────────────────────────────────
/** params: { ngay, cong_nhan_id, ket_qua, hanh_dong, trang, so_dong } -> { tong, trang, so_trang, ds } */
export const layLichSuLuot = (params = {}) => client.get('/luot', { params }).then(data)
export const layChiTietLuot = (id) => client.get(`/luot/${id}`).then(data)
/** danhGia: 'dung' | 'bao_nham' | null */
export const danhGiaLuot = (id, danhGia) => client.patch(`/luot/${id}/danh-gia`, { danh_gia: danhGia }).then(data)

// ─── CHẤM CÔNG ─────────────────────────────────────────────────────────────────
/** { worker_id, ngay, gio_vao, gio_ra, ly_do } (lý do bắt buộc) */
export const chamCongThuCong = (body) => client.post('/cham-cong-thu-cong', body).then(data)
export const layBangCongNgay = (params = {}) => client.get('/bang-cong', { params }).then(data)
export const layBangCongThang = (params = {}) => client.get('/bang-cong/thang', { params }).then(data)
export const taiExcelThang = (params = {}) =>
  client.get('/bang-cong/thang/excel', { params, responseType: 'blob' }).then(data)

// ─── CHẤM CÔNG V2: PHIÊN, PHÉP, NHẬT KÝ, VIỆC CẦN XỬ LÝ ───────────────────────
/** Bảng công 1 ngày của 1 công nhân: trạng thái, các phiên, các phép, nhật ký sửa */
export const layNgayCong = (workerId, ngay) => client.get(`/bang-cong/cong-nhan/${workerId}/${ngay}`).then(data)
/** { worker_id, ngay, gio_vao, gio_ra?, ly_do } -> { phien, ngay } */
export const themPhien = (body) => client.post('/phien', body).then(data)
/** { gio_vao?, gio_ra?, ly_do } (giờ ra cho phiên mở / thiếu giờ ra = đóng phiên) */
export const suaPhien = (id, body) => client.patch(`/phien/${id}`, body).then(data)
export const huyPhien = (id, lyDo) => client.post(`/phien/${id}/huy`, { ly_do: lyDo }).then(data)
/** { worker_ids, ngay, gio_vao, gio_ra, ly_do } -> { so_nguoi }. Có giờ vào: thêm một phiên cho từng người; chỉ có giờ ra: đóng phiên chưa có giờ ra của
 *  từng người. Một người sai thì không ghi cho ai */
export const chamBuNhieuNguoi = (body) => client.post('/phien/nhieu-nguoi', body).then(data)
/** params: { worker_id, ngay, tu, den, ca_huy, trang_thai } -> { ds } */
export const layDanhSachPhep = (params = {}) => client.get('/phep', { params }).then(data)
/** { worker_id, ngay, loai, tu_gio?, den_gio?, tinh_cong?, ly_do } */
export const themPhep = (body) => client.post('/phep', body).then(data)
/** Như themPhep, tu_ngay và den_ngay thay cho ngay; mỗi ngày một phép, tự bỏ ngày nghỉ hằng tuần và ngày lễ -> { so_ngay, phep, bo_qua: [{ ngay, ly_do }] } */
export const themPhepNhieuNgay = (body) => client.post('/phep/nhieu-ngay', body).then(data)
/** hanhDong: duyet | tu_choi | huy; ids: các phép của CÙNG một công nhân. Một phép không làm được thì không đổi phép nào -> { so_phep, ds } */
export const xuLyNhieuPhep = (hanhDong, ids, lyDo = null) => client.post('/phep/nhieu', { hanh_dong: hanhDong, ids, ly_do: lyDo }).then(data)
export const huyPhep = (id, lyDo) => client.post(`/phep/${id}/huy`, { ly_do: lyDo }).then(data)
/** Duyệt phép đang chờ duyệt (ngày công tính lại) */
export const duyetPhep = (id) => client.post(`/phep/${id}/duyet`).then(data)
/** Từ chối phép đang chờ duyệt, bắt buộc lý do */
export const tuChoiPhep = (id, lyDo) => client.post(`/phep/${id}/tu-choi`, { ly_do: lyDo }).then(data)
/** -> { tong, ds: [{ loai, ten_loai, attendance_id, worker_id, ma, ho_ten, ngay, mo_ta, phut, segment_id, ... }] } */
export const layViecCanXuLy = () => client.get('/viec-can-xu-ly').then(data)
export const xacNhanKhongPhep = (attendanceId, lyDo) =>
  client.post('/viec-can-xu-ly/xac-nhan-khong-phep', { attendance_id: attendanceId, ly_do: lyDo || null }).then(data)
export const xacNhanVang = (workerId, ngay, lyDo) =>
  client.post('/viec-can-xu-ly/xac-nhan-khong-phep', { worker_id: workerId, ngay, ly_do: lyDo || null }).then(data)
/** Bỏ qua lời nhắc "Có mặt nhưng chưa chấm công" của một ngày (bắt buộc lý do); bảng công không đổi */
export const boQuaChuaChamCong = (workerId, ngay, lyDo) =>
  client.post('/viec-can-xu-ly/bo-qua-chua-cham-cong', { worker_id: workerId, ngay, ly_do: lyDo }).then(data)

// ─── CA LÀM, PHÂN CA, NGÀY LỄ, NGỪNG VIỆC (DA7) ────────────────────────────────
// Ca: { id, name, start_time, end_time, qua_dem }; qua_dem: hết ca vào sáng hôm sau.
/** Mọi ca, kể cả ca đã ngưng -> { ds: [{ ...ca, break_start, break_minutes, grace_minutes, early_checkin_minutes, phut_chong_trung, ngay_nghi_tuan,
 *  phut_chuan, dang_dung, la_ca_he_thong, se_la_ca_chung, cac_to: [tên tổ] }], ca_thay_khi_ngung: ca thay vào nếu ngưng ca chung | null } */
export const layDanhSachCa = () => client.get('/ca').then(data)
export const themCa = (body) => client.post('/ca', body).then(data)
/** -> { ...ca, so_dong_tinh_lai } (bảng công hôm nay được tính lại) */
export const suaCa = (id, body) => client.patch(`/ca/${id}`, body).then(data)
/** caThayId: bắt buộc khi ngưng ca chung, là id của ca_thay_khi_ngung đang hiện cho người bấm */
export const ngungCa = (id, caThayId = null) => client.post(`/ca/${id}/ngung`, { ca_thay_id: caThayId }).then(data)
export const dungLaiCa = (id) => client.post(`/ca/${id}/dung-lai`).then(data)
/** Ca mặc định của tổ; caId null = theo ca chung */
export const datCaCuaTo = (toId, caId) => client.post(`/to-doi/${toId}/ca-mac-dinh`, { shift_id: caId }).then(data)
/** params: { tu, den, to_doi } -> { tu, den, cac_ca, ca_da_ngung, ds: [{ worker_id, ma, ho_ten, to_doi, ngay: { 'YYYY-MM-DD': { ca_id, ca, bat_dau, ket_thuc,
 *  nguon: phan_ca | to | ca_chung | gio_cong, neu_bo_phan_ca, da_co_cong, nghi_tuan, ten_ngay_le, ngung_viec, ngoai_thoi_gian, khac_to } } }] } */
export const layLuoiPhanCa = (params) => client.get('/phan-ca', { params }).then(data)
/** { worker_ids, tu, den, shift_id, bo_ngay_nghi_tuan, chi_xem_truoc } -> { da_ghi, so_ngay_cong, canh_bao: [{ loai, so, cau }] } (cảnh báo chỉ có khi xem trước) */
export const phanCa = (body) => client.post('/phan-ca', body).then(data)
/** { worker_ids, tu, den } -> { so_ngay_cong }: các ngày đó theo lại ca của tổ hoặc ca chung */
export const boPhanCa = (body) => client.post('/phan-ca/xoa', body).then(data)
/** -> { nam, ds: [{ id, ngay, ten }], goi_y_nghi_bu: [{ ngay_le, ten_le, ngay, ten }], con_thieu: [tên ngày phải nhập tay mà chưa có] } */
export const layNgayLe = (nam) => client.get('/ngay-le', { params: { nam } }).then(data)
/** { tu_ngay, den_ngay (trống = một ngày), ten } -> { ds: các ngày vừa thêm } */
export const themNgayLe = (body) => client.post('/ngay-le', body).then(data)
/** Thêm các ngày lễ dương lịch còn thiếu của một năm -> { ds: các ngày vừa thêm } */
export const taoNgayLeCoDinh = (nam) => client.post('/ngay-le/tao-san', { nam }).then(data)
export const xoaNgayLe = (id) => client.delete(`/ngay-le/${id}`).then(data)
/** thang YYYY-MM -> { thang, ds: [{ id, ngay, team_id, ten_to, ly_do, nguoi_tao, tao_luc }] }; team_id null = cả công trường */
export const layNgayNgungViec = (thang) => client.get('/ngay-ngung-viec', { params: { thang } }).then(data)
/** { ngay, team_id (null = cả công trường), ly_do } */
export const themNgayNgungViec = (body) => client.post('/ngay-ngung-viec', body).then(data)
export const xoaNgayNgungViec = (id) => client.delete(`/ngay-ngung-viec/${id}`).then(data)

// ─── CỔNG ──────────────────────────────────────────────────────────────────────
export const layCauHinhCong = () => client.get('/cong').then(data)
/** { name, camera_source, rotate, zone, khoi_dong_lai } -> { ...cổng, ghi_chu } */
export const capNhatCauHinhCong = (body) => client.patch('/cong', body).then(data)
export const layTrangThaiCong = () => client.get('/cong/trang-thai').then(data)
export const khoiDongLaiCong = () => client.post('/cong/khoi-dong-lai').then(data)

// ─── GIÁM SÁT PHÒNG LAB, VI PHẠM (DA5, DA6) ───────────────────────────────────
/** -> { trang_thai: tat | dang_khoi_dong | dang_chay | loi, mat_camera, van_de: [mã], khung_giay, so_nguoi, ... } */
export const layTrangThaiGiamSat = () => client.get('/giam-sat/trang-thai').then(data)
/** params: { ngay, loai, trang_thai, cong_nhan_id, danh_tinh, mon, bo_bao_nham, trang, so_dong } -> { tong (gồm so_bao_nham), so_bao_nham, trang, so_trang, ds }
 *  (tổ trưởng: tổ mình). ds[i].hanh_dong: người đang xem làm được gì với vi phạm này */
export const layDanhSachViPham = (params = {}) => client.get('/vi-pham', { params }).then(data)
/** Như ds[i], thêm { mon: { <món>: { bat_dau_luc, ket_thuc_luc } }, lap_lai: [{ luc, mon }] } */
export const layChiTietViPham = (id) => client.get(`/vi-pham/${id}`).then(data)
/** -> { so }: số vi phạm chờ xác minh của mọi ngày */
export const laySoChoXacMinh = () => client.get('/vi-pham/cho-xac-minh').then(data)
/** -> { ds: [{ ngay, thieu_bao_ho, nguoi_la, ghi_tay }] }: số vi phạm Đúng của 7 ngày gần nhất, hôm nay ở cuối (tổ trưởng: tổ mình) */
export const layViPhamTheoNgay = () => client.get('/vi-pham/theo-ngay').then(data)
/** { ids: [tối đa 50], hanh_dong: dung | bao_nham | sua_nguoi | mo_lai, worker_id?, ly_do?, dang_thay? } -> { so }. Làm được tất cả hoặc không
 *  làm gì. dang_thay: trạng thái đang hiện trên màn hình; người khác vừa xử lý trước thì lỗi 409 */
export const xacMinhViPham = (body) => client.post('/vi-pham/xac-minh', body).then(data)
/** FormData { loai, worker_id, luc: "2026-12-31T09:15" (giờ Việt Nam), mo_ta?, anh? } -> vi phạm vừa ghi */
export const ghiViPham = (formData) => client.post('/vi-pham/ghi-tay', formData).then(data)

// ─── BIÊN BẢN NHẮC NHỞ (DA6) ───────────────────────────────────────────────────
// phien_ban: dấu của bản đang xem, gửi kèm mỗi thao tác; người khác vừa đổi thì lỗi 409. Mỗi thao tác trả về chi tiết mới của biên bản.
/** Trước khi lập, từ một vi phạm -> { cong_nhan, cua_so_ngay, ban_nhap_id, ds: [vi phạm cùng ngày, thêm lan_thu, muc_xu_ly] } */
export const layGoiYBienBan = (viPhamId) => client.get('/bien-ban/goi-y', { params: { vi_pham_id: viPhamId } }).then(data)
/** -> { cua_so_ngay, so_da_chot, lan_toi, muc_xu_ly }: số biên bản đã chốt của một người, hôm nay vi phạm tiếp thì là lần thứ mấy */
export const layLanThu = (congNhanId) => client.get('/bien-ban/lan-thu', { params: { cong_nhan_id: congNhanId } }).then(data)
/** params: { trang_thai, cong_nhan_id, so, tu, den, trang, so_dong } -> { tong, trang, so_trang, ds } */
export const layDanhSachBienBan = (params = {}) => client.get('/bien-ban', { params }).then(data)
/** Như ds[i], thêm { vi_pham, co_the_them, noi_dung, y_kien_nguoi_lao_dong, nguoi_chung_kien, chua_chot_duoc, hanh_dong, phien_ban, ... } */
export const layBienBan = (id) => client.get(`/bien-ban/${id}`).then(data)
export const lapBienBan = (viPhamIds) => client.post('/bien-ban', { vi_pham_ids: viPhamIds }).then(data)
/** { phien_ban, vi_pham_ids?, noi_dung?, y_kien_nguoi_lao_dong?, nguoi_chung_kien? }: trường không gửi thì giữ nguyên */
export const suaBienBan = (id, body) => client.patch(`/bien-ban/${id}`, body).then(data)
export const chotBienBan = (id, phienBan) => client.post(`/bien-ban/${id}/chot`, { phien_ban: phienBan }).then(data)
/** FormData { file: JPG | PNG | PDF, phien_ban } */
export const taiBanKy = (id, formData) => client.post(`/bien-ban/${id}/ban-ky`, formData).then(data)
export const huyBienBan = (id, phienBan, lyDo) => client.post(`/bien-ban/${id}/huy`, { phien_ban: phienBan, ly_do: lyDo }).then(data)

// ─── THÔNG BÁO CỦA NGƯỜI ĐANG ĐĂNG NHẬP (DA6) ─────────────────────────────────
/** soDong thông báo mới nhất -> { chua_doc, tong, ds: [{ id, loai: vi_pham | bien_ban, tieu_de, noi_dung, duong_dan, luc, da_doc, da_huy }] } */
export const layThongBao = (soDong) => client.get('/thong-bao', { params: { so_dong: soDong } }).then(data)
export const docThongBao = (id) => client.post(`/thong-bao/${id}/da-doc`).then(data)
/** denId: thông báo mới nhất đang hiện. Thông báo đến sau đó vẫn là chưa đọc */
export const docHetThongBao = (denId) => client.post('/thong-bao/da-doc-het', { den_id: denId }).then(data)

// ─── TÀI KHOẢN, NHẬT KÝ HỆ THỐNG (chỉ quản trị) ───────────────────────────────
export const layDanhSachTaiKhoan = () => client.get('/tai-khoan').then(data)
/** { username, full_name, vai_tro, team_id?, zalo_chat_id? } -> { tai_khoan, mat_khau_tam } (mật khẩu tạm 1 lần) */
export const taoTaiKhoan = (body) => client.post('/tai-khoan', body).then(data)
export const suaTaiKhoan = (id, body) => client.patch(`/tai-khoan/${id}`, body).then(data)
export const khoaTaiKhoan = (id) => client.post(`/tai-khoan/${id}/khoa`).then(data)
export const moKhoaTaiKhoan = (id) => client.post(`/tai-khoan/${id}/mo-khoa`).then(data)
/** -> { tai_khoan, mat_khau_tam } */
export const datLaiMatKhau = (id) => client.post(`/tai-khoan/${id}/dat-lai-mat-khau`).then(data)
/** params: { tu, den, user_id, hanh_dong, doi_tuong, trang, so_dong } -> { tong, ds, hanh_dong, doi_tuong } */
export const layNhatKyHeThong = (params = {}) => client.get('/nhat-ky-he-thong', { params }).then(data)

// ─── ĐƯỜNG DẪN ẢNH / LUỒNG HÌNH (dùng làm src của <img>) ───────────────────────
export const STREAM_URL = '/stream/gate'      // luồng hình qua backend, KHÔNG mở thẳng URL DroidCam (chỉ 1 kết nối)
export const STREAM_GIAM_SAT_URL = '/stream/giam-sat'   // camera phòng lab: máy chủ vẽ sẵn khung, tên, món thiếu
export const getUrlAnhMauMat = (sampleId) => `/api/mau-mat/${sampleId}/anh`
export const getUrlAnhLuot = (luotId) => `/api/luot/${luotId}/anh`
export const getUrlAnhHienTai = () => `/api/cong/anh-hien-tai?t=${Date.now()}`
