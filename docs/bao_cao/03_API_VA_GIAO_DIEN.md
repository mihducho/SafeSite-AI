# API và giao diện

Danh sách đường dẫn trích trực tiếp từ các đối tượng router trong code (`app/routers/*.py`) ngày 02/11/2026, cập nhật phân quyền ngày 23/12/2026 (DA2), xử lý vi phạm ngày 02/01/2027 (DA6). Giờ trả về theo giờ Việt Nam, ISO 8601, `+07:00`.

## 1. Quy ước chung

| Nội dung | Thực tế |
|---|---|
| Đăng nhập | Cookie phiên `safegate_session` có chữ ký (`SessionMiddleware`), chỉ chứa id người dùng, hết hạn sau `web.session_hours` = 12 giờ, `same_site=lax`. |
| Chưa đăng nhập | API: `401 {"detail": "Chưa đăng nhập"}`. WebSocket: đóng mã 1008. Trang giao diện cũ và `/docs`: chuyển hướng tới trang đăng nhập. Tài khoản bị khoá được coi như chưa đăng nhập, kể cả phiên đang mở (yêu cầu kế tiếp trả 401; WebSocket và luồng hình đang mở bị ngắt trong khoảng 5 giây). |
| Không có quyền | `403 {"detail": "Bạn không có quyền <mô tả quyền>"}`. Tổ trưởng gọi tới công nhân tổ khác: `403 "Công nhân này không thuộc tổ của bạn"`. WebSocket: đóng mã 1008. Luồng hình: 403. Bảng quyền: mục 6. |
| Phải đổi mật khẩu | Tài khoản vừa được tạo hoặc đặt lại mật khẩu: mọi API trả `403 "Bạn cần đổi mật khẩu trước khi tiếp tục"`, trừ `/api/toi`, `/api/toi/doi-mat-khau`, `/api/cau-hinh-web`, `/api/dang-xuat`. |
| Lỗi nghiệp vụ | `400 {"detail": "<câu tiếng Việt>"}` với `DangKyMatError`, `ChamCongError`, `CongNhanError`, `TaiKhoanError`. |
| Không tìm thấy | `404 {"detail": "Không có <tên> id=<id>"}`. |
| Dữ liệu trùng | `409 {"detail": "Dữ liệu bị trùng hoặc tham chiếu không hợp lệ"}` (`IntegrityError`). |
| Tài liệu API | `/docs`, `/openapi.json`, chỉ Quản trị (mã `cau_hinh.sua`). |

## 2. Bảng API

Cột "Quyền": mã quyền cần có, đọc từ dependency `yeu_cau(...)` của từng đường dẫn (`app/quyen.py`); nhiều mã nối bằng "hoặc" = có một trong các mã là được. "Chỉ đăng nhập" = mọi vai trò. Mã có mức "Tổ mình" (tổ trưởng): danh sách chỉ trả dữ liệu tổ mình, đường dẫn tới công nhân tổ khác trả 403. Test Q1 (`tests/test_phan_quyen.py`) hỏng nếu một đường dẫn `/api` mới không gắn `yeu_cau`.

### Đăng nhập, cấu hình

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| POST | `/api/dang-nhap` | Đăng nhập. Sai: `401 "Sai tên đăng nhập hoặc mật khẩu"`. | Không |
| POST | `/api/dang-xuat` | Đăng xuất | Không |
| GET | `/api/toi` | Người đang đăng nhập: id, username, full_name, role, vai_tro, ten_vai_tro, quyen (danh sách mã quyền), to (tổ của tổ trưởng), phai_doi_mat_khau | Chỉ đăng nhập (dùng được cả khi phải đổi mật khẩu) |
| POST | `/api/toi/doi-mat-khau` | Đổi mật khẩu của chính mình. Thân `{mat_khau_cu, mat_khau_moi}`; mật khẩu mới tối thiểu 8 ký tự, khác mật khẩu cũ. Ghi nhật ký hệ thống (không ghi mật khẩu) | Chỉ đăng nhập (dùng được cả khi phải đổi mật khẩu) |
| GET | `/api/cau-hinh-web` | Tham số cho giao diện: ngày hôm nay, múi giờ, số mẫu tối thiểu và tối đa, số giây hiện kết quả, phân trang, dung lượng tải lên, ngưỡng giải trình | Chỉ đăng nhập (dùng được cả khi phải đổi mật khẩu) |
| GET | `/api/tong-quan` | Số liệu trang Tổng quan (tổ trưởng: tổ mình). DA3: thêm `dieu_kien_hom_nay`, `sap_het_han` (người có `dieu_kien.xem`). Người không có `cham_cong.xem` (giám sát an toàn) chỉ nhận ngày, số công nhân, số Việc cần xử lý và phần điều kiện, không có số liệu chấm công, lượt cổng | `cham_cong.xem` hoặc `chung_chi.xem` |

### Công nhân, tổ đội

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/cong-nhan` | Danh sách. Tham số: `q`, `to_doi`, `trang_thai` | `cong_nhan.xem` |
| POST | `/api/cong-nhan` | Thêm công nhân | `cong_nhan.sua` |
| GET | `/api/cong-nhan/{worker_id}` | Chi tiết. Không có điểm thật giả, độ nét của mẫu mặt (chỉ ở API mẫu mặt) | `cong_nhan.xem` |
| PATCH | `/api/cong-nhan/{worker_id}` | Sửa thông tin | `cong_nhan.sua` |
| POST | `/api/cong-nhan/{worker_id}/nghi-viec` | Cho nghỉ việc: lưu ngày nghỉ, đóng phiên đang mở, xoá toàn bộ mẫu mặt | `cong_nhan.sua` |
| POST | `/api/cong-nhan/{worker_id}/di-lam-lai` | Nhận lại: phải ghi nhận đồng ý và đăng ký mặt lại | `cong_nhan.sua` |
| GET | `/api/cong-nhan/{worker_id}/bang-cong` | Bảng công các ngày gần đây. Tham số: `so_ngay` | `cham_cong.xem` |
| GET | `/api/to-doi` | Danh sách tổ | `cong_nhan.xem` |
| POST | `/api/to-doi` | Thêm tổ | `cong_nhan.sua` |
| PATCH | `/api/to-doi/{team_id}` | Sửa tổ | `cong_nhan.sua` |

### Đồng ý, mẫu khuôn mặt

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/dong-y/noi-dung` | Nội dung đồng ý | `mau_mat.quan_ly` |
| POST | `/api/cong-nhan/{worker_id}/dong-y` | Ghi nhận đồng ý, lưu thời điểm và người thực hiện | `mau_mat.quan_ly` |
| GET | `/api/cong-nhan/{worker_id}/mau-mat` | Danh sách mẫu | `mau_mat.quan_ly` |
| POST | `/api/cong-nhan/{worker_id}/mau-mat/chup` | Chụp 1 mẫu từ khung hiện tại của camera cổng | `mau_mat.quan_ly` |
| POST | `/api/cong-nhan/{worker_id}/mau-mat/tai-len` | Tải nhiều ảnh lên, trường `files`. Không lưu ảnh gốc | `mau_mat.quan_ly` |
| GET | `/api/mau-mat/{sample_id}/anh` | Ảnh mặt 112×112 của mẫu | `mau_mat.quan_ly` |
| POST | `/api/cong-nhan/{worker_id}/mau-mat/tao-lai` | Tạo mẫu cho mô hình nhận dạng đang dùng từ ảnh mặt 112×112 của mẫu mô hình cũ | `mau_mat.quan_ly` |
| DELETE | `/api/mau-mat/{sample_id}` | Xoá một mẫu | `mau_mat.quan_ly` |
| DELETE | `/api/cong-nhan/{worker_id}/mau-mat` | Xoá toàn bộ mẫu của công nhân | `mau_mat.quan_ly` |

### Lượt kiểm tra

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/luot` | Lịch sử. Tham số: `ngay`, `cong_nhan_id`, `ket_qua`, `hanh_dong`, `trang`, `so_dong`. Bảo vệ (`luot.xem_hom_nay`): chỉ hôm nay, ngày khác 403 | `cham_cong.xem` hoặc `luot.xem_hom_nay` |
| GET | `/api/luot/{check_id}` | Chi tiết lượt. Bảo vệ: lượt ngày khác 403 | `cham_cong.xem` hoặc `luot.xem_hom_nay` |
| GET | `/api/luot/{check_id}/anh` | Ảnh minh chứng | `cham_cong.xem` hoặc `luot.xem_hom_nay` |
| PATCH | `/api/luot/{check_id}/danh-gia` | Cán bộ đánh giá `dung` hoặc `bao_nham`. Chỉ lưu lại, chưa tác động tới công | `luot.danh_gia` |

### Bảng công, phiên, phép

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/bang-cong` | Bảng công ngày. Tham số: `ngay`, `to_doi` | `cham_cong.xem` |
| GET | `/api/bang-cong/thang` | Bảng công tháng. Tham số: `thang`, `to_doi` | `cham_cong.xem` |
| GET | `/api/bang-cong/thang/excel` | Xuất tệp `.xlsx` | `bao_cao.xem` |
| GET | `/api/bang-cong/cong-nhan/{worker_id}/{ngay}` | Một ngày của một công nhân: trạng thái, phiên, phép, nhật ký | `cham_cong.xem` |
| GET | `/api/bang-cong/{attendance_id}/nhat-ky` | Nhật ký thao tác tay của một ngày công | `cham_cong.xem` |
| POST | `/api/cham-cong-thu-cong` | Thêm hoặc sửa giờ vào, ra của ngày (giữ cho giao diện cũ) | `cham_cong.sua` |
| POST | `/api/phien` | Thêm một phiên | `cham_cong.sua` |
| PATCH | `/api/phien/{segment_id}` | Sửa giờ, hoặc đóng phiên thiếu giờ ra | `cham_cong.sua` |
| POST | `/api/phien/{segment_id}/huy` | Huỷ phiên | `cham_cong.sua` |
| GET | `/api/phep` | Liệt kê phép. Tham số: `worker_id`, `ngay`, `tu`, `den`, `ca_huy`, `trang_thai` (`cho_duyet`, `da_duyet`, `tu_choi`, `huy`). Không gửi `trang_thai`: mọi trạng thái trừ đã huỷ | `cham_cong.xem` hoặc `phep.duyet` |
| POST | `/api/phep` | Thêm phép. Người có `phep.duyet` tạo: đã duyệt ngay. Tổ trưởng tạo: chờ duyệt, chưa tính vào công | `phep.de_nghi` |
| POST | `/api/phep/{phep_id}/huy` | Huỷ phép. Không có `phep.duyet`: chỉ huỷ được phép đang chờ duyệt (403 với phép đã duyệt) | `phep.de_nghi` hoặc `phep.duyet` |
| POST | `/api/phep/{phep_id}/duyet` | Duyệt phép đang chờ duyệt; ngày công tính lại. Lưu người duyệt, thời điểm duyệt, ghi nhật ký ngày công | `phep.duyet` |
| POST | `/api/phep/{phep_id}/tu-choi` | Từ chối phép đang chờ duyệt. Thân `{ly_do}` bắt buộc (thiếu: 400). Ngày công không đổi | `phep.duyet` |
| GET | `/api/viec-can-xu-ly` | Ngày thiếu giờ ra; ngày đi muộn, về sớm không phép quá ngưỡng; ngày vắng chưa có phép; phép chờ duyệt. DA5: có mặt nhưng chưa chấm công (camera phòng lab thấy, chưa có giờ vào; chỉ là lời nhắc). DA3: mục hồ sơ an toàn (chứng chỉ: `chung_chi.xem`; khám: `suc_khoe.chi_tiet`; hợp đồng: `cong_nhan.sua`) và đồ bảo hộ đến hạn thay (`chung_chi.xem`). Mỗi loại chỉ trả cho người có quyền tương ứng, tổ trưởng chỉ tổ mình | `cham_cong.sua` hoặc `phep.de_nghi` hoặc `phep.duyet` hoặc `chung_chi.xem` |
| POST | `/api/viec-can-xu-ly/xac-nhan-khong-phep` | Xác nhận không phép, ghi nhật ký, rời danh sách. Thân: `{attendance_id, ly_do?}` cho ngày đi muộn / về sớm, `{worker_id, ngay, ly_do?}` cho ngày vắng (ngày vẫn tính vắng). Lỗi 400 bằng câu tiếng Việt | `cham_cong.sua` |
| POST | `/api/viec-can-xu-ly/bo-qua-chua-cham-cong` | DA5: bỏ qua lời nhắc có mặt nhưng chưa chấm công của một ngày. Thân `{worker_id, ngay, ly_do}`, bắt buộc lý do. Chỉ ghi nhật ký, bảng công không đổi. Thiếu lý do, không có gì để nhắc, đã bỏ qua: 400 | `cham_cong.sua` |

### Ca làm, cổng

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/ca-lam` | Đọc ca | `cham_cong.xem` hoặc `cau_hinh.sua` |
| PATCH | `/api/ca-lam` | Sửa ca. Bảng công hôm nay được tính lại, ngày trước giữ nguyên. Ghi nhật ký hệ thống (giá trị cũ, mới) | `cau_hinh.sua` |
| GET | `/api/cong` | Cấu hình cổng | `cau_hinh.sua` |
| PATCH | `/api/cong` | Sửa nguồn camera, góc xoay, vùng, rồi khởi động lại cổng. URL có mật khẩu bị từ chối. Ghi nhật ký hệ thống | `cau_hinh.sua` |
| GET | `/api/cong/anh-hien-tai` | Khung hình hiện tại, không vẽ gì, để vẽ vùng | `cau_hinh.sua` |
| GET | `/api/cong/trang-thai` | Trạng thái cổng | `man_hinh_cong.xem` |
| POST | `/api/cong/khoi-dong-lai` | Mở lại camera và vòng lặp cổng | `cau_hinh.sua` |

### Tài khoản, nhật ký hệ thống

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/tai-khoan` | Danh sách tài khoản: tên đăng nhập, họ tên, vai trò, tổ, Zalo chat id, hoạt động, phải đổi mật khẩu. Không trả mật khẩu hay mã băm | `tai_khoan.quan_ly` |
| POST | `/api/tai-khoan` | Tạo tài khoản: `{username, full_name, vai_tro, team_id?, zalo_chat_id?}`; tổ trưởng bắt buộc có tổ. Trả `201 {tai_khoan, mat_khau_tam}`: mật khẩu tạm ngẫu nhiên, chỉ trả một lần, người dùng phải đổi khi đăng nhập | `tai_khoan.quan_ly` |
| PATCH | `/api/tai-khoan/{user_id}` | Sửa họ tên, vai trò, tổ, Zalo chat id | `tai_khoan.quan_ly` |
| POST | `/api/tai-khoan/{user_id}/khoa` | Khoá. Không tự khoá chính mình, không khoá quản trị cuối cùng còn hoạt động | `tai_khoan.quan_ly` |
| POST | `/api/tai-khoan/{user_id}/mo-khoa` | Mở khoá | `tai_khoan.quan_ly` |
| POST | `/api/tai-khoan/{user_id}/dat-lai-mat-khau` | Sinh mật khẩu tạm mới, trả một lần; người dùng phải đổi trước khi dùng tiếp | `tai_khoan.quan_ly` |
| GET | `/api/nhat-ky-he-thong` | Nhật ký thao tác hệ thống (tài khoản, cấu hình cổng, ca làm, hồ sơ an toàn, vi phạm, biên bản), mới nhất trước. Tham số: `tu`, `den`, `user_id`, `hanh_dong`, `doi_tuong`, `trang`, `so_dong` | `nhat_ky_he_thong.xem` |

### Hồ sơ an toàn (DA3)

Quy tắc màu điều kiện: `docs/NGHIEP_VU_HO_SO_AN_TOAN.md`. Lỗi dữ liệu: 400, câu tiếng Việt. Tệp scan chỉ nhận JPG, PNG, PDF, không lớn hơn `web.max_upload_mb`, chỉ tải về qua API có kiểm tra quyền.

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/nha-thau` | Nhà thầu, số tổ, số công nhân đang làm (tổ trưởng: nhà thầu của tổ mình) | `cong_nhan.xem` |
| POST, PATCH | `/api/nha-thau`, `/api/nha-thau/{id}` | Thêm, sửa nhà thầu; tổ đội nhận `nha_thau_id` | `cong_nhan.sua` |
| GET | `/api/loai-chung-chi` | Danh mục chứng chỉ, kèm ghi chú "Theo quy định hiện hành, cần đối chiếu văn bản gốc." | `chung_chi.xem` |
| POST, PATCH | `/api/loai-chung-chi`, `/api/loai-chung-chi/{id}` | Thêm, sửa loại (tên, tên ngắn, nhóm áp dụng 1–6, thời hạn tháng) | `chung_chi.sua` |
| GET | `/api/cong-nhan/{id}/chung-chi` | Chứng chỉ của công nhân, kể cả đã thu hồi | `chung_chi.xem` |
| POST, PATCH | `/api/cong-nhan/{id}/chung-chi`, `/api/chung-chi/{id}` | Thêm, sửa chứng chỉ (ngày hết hạn mặc định = ngày cấp + thời hạn của loại) | `chung_chi.sua` |
| POST | `/api/chung-chi/{id}/thu-hoi` | Thu hồi, bắt buộc lý do | `chung_chi.sua` |
| GET, POST | `/api/chung-chi/{id}/tep` | Xem, tải lên tệp scan | xem: `chung_chi.xem`; tải lên: `chung_chi.sua` |
| GET, POST, PATCH | `/api/cong-nhan/{id}/suc-khoe`, `/api/suc-khoe/{id}`, `/api/suc-khoe/{id}/tep` | Khám sức khoẻ (dữ liệu nhạy cảm; nhật ký không ghi kết luận) | `suc_khoe.chi_tiet` |
| GET, POST, PATCH | `/api/cong-nhan/{id}/hop-dong`, `/api/hop-dong/{id}`, `/api/hop-dong/{id}/tep` | Hợp đồng; hai hợp đồng không được chồng thời gian | `cong_nhan.sua` |
| GET | `/api/cong-nhan/{id}/dieu-kien?ngay=` | Màu điều kiện và lý do; người không có `suc_khoe.chi_tiet` nhận lý do sức khoẻ dạng chung | `dieu_kien.xem` |
| GET | `/api/cong-nhan/{id}/bao-ho` | Các lần cấp phát đồ bảo hộ (mục 5), trạng thái theo hạn thay; lần cũ của cùng món: đã thay. Cờ `cap_phat_bao_ho.bat` tắt: 404 | `chung_chi.xem` |
| POST, PATCH | `/api/cong-nhan/{id}/bao-ho`, `/api/bao-ho/{id}` | Cấp phát, sửa lần cấp phát | `chung_chi.sua` |

`PATCH /api/cong-nhan/{id}` nhận thêm `ngay_sinh`, `nhom_huan_luyen` (1–6), `kham_6_thang` (cần `suc_khoe.chi_tiet`). Đổi `kham_6_thang` tính lại ngày khám tiếp của lần khám mới nhất. `GET /api/cong-nhan` trả thêm `dieu_kien` {mau, ly_do} hôm nay, lọc `dieu_kien`, `nha_thau`.

### Giám sát, vi phạm (DA5, DA6)

Ba loại vi phạm (`loai`): `thieu_bao_ho` (thiếu mũ, áo), `nguoi_la` (người lạ: `mon_thieu` và `lap_lai` là `[]`, `mon` là `{}`, danh tính luôn `chua_ro`) và `ghi_tay` (người ghi, camera không thấy: `camera` và `clip` là `null`, `mon_thieu` là `[]`, có `loai_ghi_tay`, `mo_ta`, `nguoi_ghi`, `ghi_luc`). Có mặt nhưng chưa chấm công không phải vi phạm: các API dưới đây không trả, mở bằng `id` thì 404.

Mỗi vi phạm kèm kết quả xác minh: `trang_thai` (`cho_xac_minh`, `dung`, `bao_nham`), `nguoi_xac_minh`, `xac_minh_luc`, `ly_do_xac_minh`, `da_sua_nguoi`; `bien_ban` `{id, so, trang_thai}` khi đang nằm trong biên bản chưa huỷ; `hanh_dong` là các thao tác người đang xem được làm, giao diện dựa vào đó để hiện nút.

Ảnh, clip trả kèm `Cache-Control: no-store`; clip trả từng đoạn theo `Range` nên tua được. Tổ trưởng chỉ thấy sự kiện của công nhân tổ mình (tổ khác, chưa rõ danh tính, người lạ: 403), `nguoi_ai_doan` và `clip` luôn `null`.

`anh`, `clip` là `null` thì có lý do kèm theo ở `ly_do_khong_anh`, `ly_do_khong_clip`: `da_xoa` (quá thời hạn lưu), `dang_ghi` (sự kiện mới lưu dưới 2 phút), `khong_ghi_duoc`, `khong_duoc_xem` (clip, với tổ trưởng), `khong_kem` (vi phạm ghi bằng tay không kèm ảnh, không có clip).

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/giam-sat/trang-thai` | `trang_thai` (`tat`, `dang_khoi_dong`, `dang_chay`, `loi`), `loi`, `van_de` (danh sách mã để giao diện hiện câu dễ hiểu: `mat_camera`, `trung_camera`, `loi`, `csdl`, `ghi_tep`), `mat_camera`, `khung_giay`, `so_nguoi`, `so_cho_luu` (sự kiện có thay đổi chờ lưu), `so_bi_bo` (thay đổi không lưu được), `so_tep_mat` (ảnh, clip không ghi được), `camera_id`, `nguon` (đã ẩn mật khẩu) | `giam_sat.xem` |
| GET | `/api/vi-pham` | Danh sách, mới nhất trước. Tham số: `ngay`, `loai` (`thieu_bao_ho`, `nguoi_la`, `ghi_tay`), `trang_thai` (`cho_xac_minh`, `dung`, `bao_nham`), `cong_nhan_id`, `danh_tinh` (`da_xac_dinh`, `chua_ro`), `mon` (`hardhat`, `vest`), `bo_bao_nham=1` (không lấy báo nhầm), `trang`, `so_dong`. Trả thêm `so_bao_nham`: số báo nhầm nằm trong `tong` | `vi_pham.xem` |
| GET | `/api/vi-pham/cho-xac-minh` | `{so}`: số vi phạm chờ xác minh của mọi ngày | `vi_pham.xac_minh` |
| GET | `/api/vi-pham/theo-ngay` | Cho biểu đồ ở Tổng quan: `{ds: [{ngay, thieu_bao_ho, nguoi_la, ghi_tay}]}`, đúng 7 ngày, hôm nay ở cuối, ngày không có thì 0. Chỉ đếm vi phạm `dung`, theo ngày Việt Nam của lúc bắt đầu | `vi_pham.xem` |
| POST | `/api/vi-pham/xac-minh` | Xác minh tối đa 50 vi phạm một lần: `{ids, hanh_dong, worker_id?, ly_do?, dang_thay?}`. `hanh_dong`: `dung`, `bao_nham` (bắt buộc `ly_do`), `sua_nguoi` (bắt buộc `worker_id`), `mo_lai` (chỉ quản trị, bắt buộc `ly_do`). Làm được tất cả hoặc không làm gì. `dang_thay` là trạng thái người dùng đang nhìn thấy; người khác vừa xử lý trước thì 409. Trả `{so}` | `vi_pham.xac_minh` |
| POST | `/api/vi-pham/ghi-tay` | Ghi vi phạm camera không thấy, ghi xong là vi phạm đúng. Form: `loai` (7 loại), `worker_id`, `luc` (giờ Việt Nam), `mo_ta?`, `anh?` (JPG, PNG). Trả `201` và vi phạm vừa ghi | `vi_pham.xac_minh` |
| GET | `/api/vi-pham/{id}` | Chi tiết: thêm thời gian từng món `mon`, các lần lặp `lap_lai` {luc, mon}, `so_lan_noi_lai`, `so_su_kien_da_gop` | `vi_pham.xem` |
| GET | `/api/vi-pham/{id}/anh` | Ảnh minh chứng, đã làm mờ mặt người khác. `nho=1`: ảnh rộng 240 px cho bảng. Hết thời hạn lưu hoặc chưa ghi xong: 404 | `vi_pham.xem` |
| GET | `/api/vi-pham/{id}/clip` | Clip minh chứng, **không** làm mờ mặt | `vi_pham.xem`; tổ trưởng: 403 |

### Biên bản nhắc nhở (DA6)

Quy tắc lập, đếm lần, chốt, huỷ: `04_NGHIEP_VU.md` mục "Xử lý vi phạm". Tổ trưởng chỉ xem được biên bản của công nhân đang ở tổ mình, tổ khác: 403.

Chi tiết biên bản có `phien_ban`, là dấu của bản đang xem. Mọi thao tác trên biên bản phải gửi kèm dấu này; người khác vừa đổi thì trả 409, không ghi đè.

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/bien-ban` | Danh sách, mới lập trước. Tham số: `trang_thai` (`nhap`, `cho_ky`, `da_ky`, `huy`), `cong_nhan_id`, `so` (một phần của số), `tu`, `den` (ngày vi phạm), `trang`, `so_dong` | `vi_pham.xem` |
| GET | `/api/bien-ban/goi-y?vi_pham_id=` | Trước khi lập: các vi phạm đúng của người đó trong cùng ngày, chưa nằm trong biên bản nào; bản nháp người đó đang có | `vi_pham.xac_minh` |
| GET | `/api/bien-ban/lan-thu?cong_nhan_id=` | Cho tab Vi phạm của công nhân: `{cua_so_ngay, so_da_chot, lan_toi, muc_xu_ly}`. Người của tổ khác: 403; không có công nhân này: 404 | `vi_pham.xem` |
| POST | `/api/bien-ban` | Lập bản nháp: `{vi_pham_ids}`, tối đa 50, cùng một người. Mỗi người tối đa một bản nháp | `vi_pham.xac_minh` |
| GET | `/api/bien-ban/{id}` | Chi tiết: vi phạm trong biên bản, lần thứ, mức xử lý, nội dung, người lập, người chốt, `hanh_dong` (thao tác được làm), `phien_ban` | `vi_pham.xem` |
| PATCH | `/api/bien-ban/{id}` | Sửa bản nháp: `{phien_ban, vi_pham_ids?, noi_dung?, y_kien_nguoi_lao_dong?, nguoi_chung_kien?}` | `vi_pham.xac_minh` |
| POST | `/api/bien-ban/{id}/chot` | Chốt: cấp số, lưu PDF, khoá nội dung, báo người liên quan từ lần 2 | `vi_pham.xac_minh` |
| POST | `/api/bien-ban/{id}/ban-ky` | Tải bản đã ký lên (PDF, JPG, PNG). Sau đó không huỷ được nữa | `vi_pham.xac_minh` |
| POST | `/api/bien-ban/{id}/huy` | Huỷ bản nháp hoặc biên bản chờ ký: `{phien_ban, ly_do}`. Số đã cấp không dùng lại | `vi_pham.xac_minh` |
| GET | `/api/bien-ban/{id}/pdf`, `/api/bien-ban/{id}/ban-ky` | Bản in (bản nháp: vẽ lúc xem, có chữ BẢN NHÁP) và bản đã ký. `Cache-Control: no-store` | `vi_pham.xem` |

### Thông báo (DA6)

Chuông trên thanh trên cùng. Mỗi người chỉ xem và đánh dấu được thông báo của mình. Tin Zalo không có API: một luồng riêng trong ứng dụng đọc hàng chờ rồi gửi (`docs/GIAM_SAT_PHONG_LAB.md` mục "Thông báo").

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/api/thong-bao` | `{chua_doc, tong, ds}`, mới nhất trước; mỗi dòng có `loai` (`vi_pham`, `bien_ban`), `tieu_de`, `noi_dung`, `duong_dan`, `luc`, `da_doc`, `da_huy`. Tham số: `so_dong` | `vi_pham.xem` |
| POST | `/api/thong-bao/{id}/da-doc` | Đánh dấu một thông báo đã đọc. Không phải của mình: 404 | `vi_pham.xem` |
| POST | `/api/thong-bao/da-doc-het` | `{den_id}`: đánh dấu đã đọc tới thông báo này; thông báo đến sau vẫn là chưa đọc | `vi_pham.xem` |

### Luồng thời gian thực

| Phương thức | Đường dẫn | Chức năng | Quyền |
|---|---|---|---|
| GET | `/stream/gate` | Luồng hình MJPEG. Tham số: `so_khung` (0 = phát mãi) | `man_hinh_cong.xem` |
| GET | `/stream/giam-sat` | Luồng hình MJPEG của camera giám sát (DA5). Tham số: `so_khung` | `giam_sat.xem` |
| WS | `/ws/events` | Sự kiện lượt, trạng thái cổng; DA5: vi phạm, tình trạng giám sát | `man_hinh_cong.xem`, kiểm tra trong hàm (thiếu: đóng 1008). Từng loại sự kiện cần thêm quyền: mục 3 |

### Giao diện cũ và tệp tĩnh

| Đường dẫn | Chức năng | Quyền |
|---|---|---|
| `/cu`, `/cu/login` (GET, POST), `/cu/logout` | Đăng nhập, đăng xuất của giao diện cũ | Không |
| `/cu/`, `/cu/cong`, `/cu/cong-nhan`, `/cu/cong-nhan/{worker_id}`, `/cu/to-doi`, `/cu/lich-su`, `/cu/bang-cong`, `/cu/bang-cong/thang`, `/cu/ca-lam`, `/cu/cau-hinh-cong` | Trang Jinja2, giữ làm dự phòng | Chỉ Quản trị; vai trò khác: 403 "Bạn không có quyền dùng giao diện cũ (chỉ quản trị)" |
| `/docs`, `/openapi.json` | Tài liệu API | `cau_hinh.sua` (chỉ Quản trị) |
| `/static/...` | Bootstrap, CSS, JavaScript của giao diện cũ | Không |
| Đường dẫn còn lại | `frontend_router`: tệp trong `frontend/dist`, hoặc `index.html` để React tự định tuyến. Chưa build thì chuyển sang `/cu/` | Không |

## 3. Sự kiện WebSocket `/ws/events`

Khi kết nối, máy chủ gửi ngay một sự kiện `trang_thai`. Mỗi trình duyệt có một hàng đợi tối đa 100 sự kiện; đầy thì bỏ sự kiện cũ nhất (`Broadcaster`).

Loại sự kiện nào cần quyền gì khai báo ở `QUYEN_SU_KIEN` (`app/events.py`): `luot`, `trang_thai` cần `man_hinh_cong.xem`; `vi_pham` cần `vi_pham.xem`; `giam_sat_trang_thai` cần `giam_sat.xem`. Quyền mức "Tổ mình" chỉ nhận tin của tổ đó.

Kết nối đang mở được kiểm lại 5 giây một lần (`app/ket_noi.py`): tài khoản bị khoá hoặc mất quyền thì đóng mã 1008; đổi vai trò, đổi tổ thì lọc theo quyền mới; CSDL lỗi thì tạm ngừng `vi_pham` và `giam_sat_trang_thai`. Ứng dụng đang tắt: đóng mã 1001, giao diện tự kết nối lại sau 2 giây. Máy chủ không biết người dùng đã đăng xuất hay hết phiên (phiên nằm trong cookie); khi đăng xuất, giao diện tự đóng kết nối ở mọi tab.

### 3.1. `{"loai": "luot", ...}`: mỗi lượt kiểm tra xong

Tạo ở `xu_ly_luot` (`app/services/luot.py`), phát bằng `Broadcaster.publish_threadsafe`.

| Trường | Ý nghĩa | Ví dụ từ lần chạy demo 02/11/2026 |
|---|---|---|
| `loai` | Luôn `"luot"` | `"luot"` |
| `id` | `ppe_checks.id` | |
| `mau` | `xanh`, `do`, `vang` | `"xanh"` |
| `thong_bao` | Câu chính | `"Xin chào Nguyễn Văn An. Đã ghi giờ vào 17:20"` |
| `thong_bao_phu` | Dòng phụ, hoặc `null` | `"Về sớm chưa có phép, vui lòng báo tổ trưởng"` |
| `cong_nhan` | `{id, ma, ten}` hoặc `null` | `{"ma": "CN001", ...}` |
| `hanh_dong` | `ghi_vao`, `ghi_ra`, `khong_ghi`, `bo_qua_trung` | `"ghi_vao"` |
| `huong` | `vao`, `ra`, `null` | `"vao"` |
| `ly_do_ghi` | `ngoai_gio_vao`, `chua_du_dieu_kien`, `null` | `null` |
| `gio` | `HH:MM` | `"17:20"` |
| `thoi_diem` | ISO 8601 | |
| `ket_qua` | `DAT`, `KHONG_DAT`, `KHONG_XAC_DINH`, `NHIEU_NGUOI`, `KHONG_CO_NGUOI` | `"DAT"` |
| `thieu` | Danh sách món thiếu | `[]` |
| `trang_thai_mat` | `DA_NHAN_RA`, `KHONG_NHAN_RA`, `KHONG_THAY_MAT` | `"DA_NHAN_RA"` |
| `diem` | Điểm người giống nhất | `0.8877` |
| `anh` | `/api/luot/{id}/anh` hoặc `null` | |
| `ghi_cong` | Đúng khi `ghi_vao` hoặc `ghi_ra` | `true` |
| `vao_lai` | `ghi_vao` từ phiên thứ 2 trong ngày | `false` |
| `som_co_phep` | `ghi_ra` về sớm có phép | `false` |

Không có vector khuôn mặt trong sự kiện (có test `test_su_kien_va_lich_su_khong_chua_vector`).

### 3.2. `{"loai": "trang_thai", ...}`: trạng thái cổng đổi

`watch_gate_status` kiểm tra 0,2 giây một lần; phát khi `trang_thai`, `loi` hoặc `pha` đổi. Nội dung từ `GateService.status()`.

| Trường | Ý nghĩa |
|---|---|
| `trang_thai` | `tat`, `dang_khoi_dong`, `dang_chay`, `loi` |
| `loi` | Câu lỗi, hoặc `null` |
| `mat_camera` | Đang thử mở camera, hoặc quá `NO_FRAME_SECONDS` = 3 giây không có khung mới |
| `gian_doan` | Đúng khi không chạy hoặc có lỗi |
| `pha` | `CHO`, `KIEM_TRA`, `CHO_ROI_DI` |
| `so_luot` | Số lượt đã chạy |
| `nguon` | Nguồn hình, đã ẩn mật khẩu (`mask_source`) |
| `cong_id`, `xoay` | Cổng và góc xoay |
| `do_phan_giai` | Ví dụ `480x854` |
| `khung_giay` | Số khung/giây thực nhận trong 5 giây gần nhất |

### 3.3. `{"loai": "vi_pham", ...}`: vi phạm mới hoặc vừa đổi (DA5, DA6)

Gửi sau khi đã lưu CSDL. Ảnh, clip lấy qua API. Không có điểm nhận mặt, vector, mã tổ, đường dẫn tệp.

| Trường | Ý nghĩa |
|---|---|
| `id` | `su_kien_vi_pham.id` |
| `thay_doi` | Danh sách, một hoặc nhiều mã: `mo`, `danh_tinh`, `dong`, `mo_lai`, `mon_thieu`, `lap`, `anh`, `clip`, `gop` (đã gộp vào vi phạm khác, không còn xem được) |
| `loai_vi_pham` | `thieu_bao_ho` hoặc `nguoi_la`. Tên khác `loai` vì `loai` là loại tin. Có mặt nhưng chưa chấm công không phát tin |
| `cong_nhan` | `{ma, ten}`, `null` khi chưa rõ danh tính hoặc người lạ |
| `mon_thieu` | Danh sách món thiếu: `hardhat`, `vest`; người lạ: `[]` |
| `bat_dau_luc`, `ket_thuc_luc` | ISO 8601; `ket_thuc_luc` là `null` khi đang diễn ra |

Khi người dùng xác minh, ghi bằng tay, lập hoặc đổi biên bản thì tin chỉ có `thay_doi` (`["xac_minh"]`, `["ghi_tay"]`, `["bien_ban"]`) và `ids` (số các vi phạm), để các trang đang mở tự tải lại. Loại tin này không hiện thông báo nổi.

### 3.4. `{"loai": "giam_sat_trang_thai", ...}`: tình trạng giám sát (DA5)

`theo_doi_giam_sat` kiểm tra mỗi giây; phát khi có gì đổi. Gồm `trang_thai`, `mat_camera`, `van_de`, `khung_giay`, `so_nguoi`, nghĩa như ở `/api/giam-sat/trang-thai`. Không có câu lỗi gốc và nguồn hình.

## 4. Luồng hình `/stream/gate`

1. Trình duyệt hiển thị bằng `<img src="/stream/gate">` (thành phần `LiveStream`).
2. Trả về `multipart/x-mixed-replace; boundary=frame`, `Cache-Control: no-store`.
3. Khoảng `gate.stream_fps` = 10 khung/giây, `stream_gate` gọi `GateService.render_frame` trong threadpool.
4. `render_frame` lấy khung mới nhất của `CameraReader`, vẽ vùng kiểm tra; khi đang kiểm tra thì vẽ thêm khung người và khung mặt; thu nhỏ cạnh dài về 960 px; nén JPEG chất lượng 70.
5. Nhiều trình duyệt xem cùng lúc không vẽ lại cùng một khung (`_render_key`).
6. Camera chưa chạy hoặc mất kết nối: trả ảnh báo trạng thái (`_placeholder`).
7. Trình duyệt ngắt, ứng dụng đang tắt (`shutting_down`), hoặc tài khoản bị khoá trong lúc xem: dừng phát.

`/stream/giam-sat` (DA5) cũng là MJPEG, khác ở các điểm:

- Vẽ khung người, tên hoặc "Chưa rõ", món thiếu (`src/giam_sat/ve.py`), rộng tối đa 1280. Chỉ vẽ khi có người xem; nhiều người xem dùng chung một ảnh đã nén.
- Có khung mới thì gửi; không có thì gửi lại ảnh cũ mỗi giây, vì trình duyệt chỉ hiện một ảnh khi nhận phần đầu của ảnh kế tiếp.
- Giám sát tắt, đang khởi động, mất camera, lỗi: gửi ảnh thông báo.
- Phiên CSDL đóng trước khi phát, như `/stream/gate`.

Không trang nào mở thẳng URL camera, vì DroidCam chỉ cho một kết nối (có test `test_khong_noi_nao_trong_app_mo_thang_camera`).

## 5. Các trang giao diện

Tất cả trang cùng gọi: `/api/toi` khi mở ứng dụng, `/api/cau-hinh-web`, và `/ws/events`. Các trang trong khung quản lý còn gọi `/api/viec-can-xu-ly` để hiện số trên menu (chỉ khi có quyền mở Việc cần xử lý), `/api/vi-pham/cho-xac-minh` để hiện số trên menu Vi phạm (`vi_pham.xac_minh`) và `/api/thong-bao` cho chuông (`vi_pham.xem`). Ảnh chụp: thư mục `anh/`.

Từ DA2, menu, nút và tab chỉ hiện khi tài khoản có quyền (danh sách mã `quyen` của `/api/toi`, `frontend/src/lib/quyen.js`); quyền mở từng trang: mục 6.2. Giao diện ẩn cho gọn, backend vẫn kiểm tra. Thanh trên cùng hiện họ tên, vai trò và tổ (tổ trưởng); menu người dùng có Đổi mật khẩu, Đăng xuất. Chuông thông báo (DA6) nằm trên thanh này, chỉ hiện với người có `vi_pham.xem`.

| Đường dẫn | Thành phần | Chức năng | Thành phần chính trên trang | API |
|---|---|---|---|---|
| `/login` | `LoginPage` | Đăng nhập | Ảnh công trường, ô Tên đăng nhập, Mật khẩu | `POST /api/dang-nhap` |
| `/` | `DashboardPage` | Tổng quan hôm nay (tổ trưởng: tổ mình) | Thẻ số: Công nhân đang làm, Đã vào hôm nay, Đang có mặt, Lượt không đạt hôm nay, Việc cần xử lý. DA5: Vi phạm hôm nay (`vi_pham.xem`), bấm vào mở trang Vi phạm. DA3: Điều kiện vào làm hôm nay (số theo màu), Sắp hết hạn. Biểu đồ Lượt kiểm tra theo giờ hôm nay. DA6: biểu đồ Vi phạm đã xác minh, 7 ngày qua (`vi_pham.xem`), người xác minh được thấy thêm số vi phạm chờ xác minh. Trạng thái cổng, Lượt gần nhất, Lượt kiểm tra mới nhất, Đang có mặt. Giám sát an toàn (không có `cham_cong.xem`): chỉ Công nhân đang làm, Vi phạm hôm nay, Việc cần xử lý, biểu đồ vi phạm 7 ngày, Trạng thái cổng, Điều kiện vào làm, Sắp hết hạn | `GET /api/tong-quan`, `GET /api/vi-pham`, `/api/vi-pham/theo-ngay`, `/api/vi-pham/cho-xac-minh` |
| `/man-hinh-cong` | `GateScreen` | Đặt ở cổng: nền tối, không có menu. Trang mở đầu tiên của bảo vệ; nút quay lại dẫn tới trang quản lý đầu tiên có quyền | Trái: hình trực tiếp khung dọc. Phải: đồng hồ, ô kết quả đổi màu, 3 bước hướng dẫn (Đội mũ bảo hộ, Mặc áo phản quang, Đứng yên 2 giây), thẻ Hoạt động cổng gần nhất. Giọng đọc `vi-VN`, tiếng bíp nếu không có giọng | `/stream/gate`, `/ws/events` |
| `/cong-nhan` | `WorkerListPage` | Danh sách công nhân | Tìm kiếm, lọc tổ, lọc trạng thái, cột Khuôn mặt (Sẵn sàng, Chưa đồng ý, Thiếu mẫu), hộp Thêm công nhân | `GET`, `POST /api/cong-nhan`; `GET /api/to-doi` |
| `/cong-nhan/:id` | `WorkerDetailPage` | Chi tiết công nhân | Hồ sơ, Sửa thông tin, Cho nghỉ việc. Tab Khuôn mặt: khối đồng ý, khung xem trước, Chụp mẫu, Tải ảnh lên, lưới mẫu. Tab Lịch sử kiểm tra, Bảng công, Phép (trạng thái Chờ duyệt, Đã duyệt, Từ chối, Đã huỷ; nút Duyệt, Từ chối, Huỷ theo quyền). Tab và nút hiện theo quyền: tab Khuôn mặt chỉ với `mau_mat.quan_ly`; vai trò khác thấy ảnh đại diện chữ cái thay ảnh mặt. DA3: thẻ Điều kiện vào làm; hồ sơ thêm Nhà thầu, Ngày sinh, Nhóm huấn luyện, Chu kỳ khám; tab Hồ sơ an toàn (`chung_chi.xem`), Sức khoẻ (`suc_khoe.chi_tiet`), Hợp đồng (`cong_nhan.sua`), Đồ bảo hộ (`chung_chi.xem`, cờ `cap_phat_bao_ho.bat`). DA6: tab Vi phạm (`vi_pham.xem`): số biên bản đã chốt trong 30 ngày qua, hôm nay vi phạm tiếp thì là lần thứ mấy, danh sách vi phạm (không có báo nhầm) và danh sách biên bản. `?tab=` mở thẳng tab | `/api/cong-nhan/{id}` và các API con, `/api/bien-ban/lan-thu`, `GET /api/vi-pham`, `/api/bien-ban`, `/api/dong-y/noi-dung`, `/api/mau-mat/*`, `/api/luot`, `/api/phep`, `/api/ca-lam`, `/stream/gate` |
| `/to-doi` | `TeamPage` | Tổ đội | Thẻ từng tổ, hộp thêm và sửa (DA3: chọn nhà thầu) | `/api/to-doi`, `GET /api/nha-thau` |
| `/nha-thau` | `NhaThauPage` | Nhà thầu (DA3) | Bảng tên, loại, mã số thuế, người liên hệ, số tổ, số công nhân đang làm; hộp thêm và sửa | `/api/nha-thau` |
| `/danh-muc-chung-chi` | `DanhMucChungChiPage` | Danh mục chứng chỉ (DA3) | Ghi chú "cần đối chiếu văn bản gốc", bảng loại, nhóm áp dụng, thời hạn; hộp thêm và sửa (`chung_chi.sua`) | `/api/loai-chung-chi` |
| `/lich-su` | `HistoryPage` | Lịch sử kiểm tra. Bảo vệ: chỉ hôm nay, không có ô chọn ngày và công nhân | Lọc ngày, công nhân, kết quả, kiểu chấm công; bảng lượt (`CheckTable`); hộp chi tiết (`CheckDetailModal`): ảnh, số liệu, nút Đúng, Báo nhầm, Chấm thủ công | `GET /api/luot`, `/api/luot/{id}`, `PATCH /api/luot/{id}/danh-gia`, `GET /api/cong-nhan` |
| `/giam-sat` | `GiamSatPage` | Giám sát phòng lab (DA5) | Hình trực tiếp có khung và tên; thẻ Tình trạng (câu tình trạng, khung/giây, số người, cảnh báo khi dưới 3 khung/giây); danh sách Vi phạm hôm nay tự cập nhật, bấm vào mở chi tiết | `/stream/giam-sat`, `GET /api/giam-sat/trang-thai`, `GET /api/vi-pham`, `/ws/events` |
| `/vi-pham`, `/vi-pham/:id` | `ViPhamPage` | Vi phạm (DA5, DA6) | Lọc ngày, loại vi phạm và danh tính (tổ trưởng không có hai ô này), công nhân, món thiếu, trạng thái; bộ lọc nằm trên địa chỉ trang. Bảng: ảnh nhỏ, giờ, công nhân, loại vi phạm kèm món thiếu, kéo dài, lặp lại, trạng thái; trên điện thoại là danh sách. `/vi-pham/:id` mở thẳng chi tiết. DA6, người có `vi_pham.xac_minh`: nút Chờ xác minh (N), chọn nhiều vi phạm để xác minh một lần, nút Ghi vi phạm | `GET /api/vi-pham`, `/api/vi-pham/{id}`, `/anh`, `/clip`, `POST /api/vi-pham/xac-minh`, `/ghi-tay`, `GET /api/cong-nhan` |
| `/vi-pham/bien-ban` | `BienBanPage` | Biên bản (DA6), thẻ thứ hai của trang Vi phạm | Tìm theo số, lọc trạng thái, công nhân, khoảng ngày vi phạm. Bảng: số, công nhân, số vi phạm, lần thứ và mức xử lý, người lập, trạng thái; trên điện thoại là danh sách | `GET /api/bien-ban`, `GET /api/cong-nhan` |
| `/vi-pham/bien-ban/:id` | `BienBanChiTietPage` | Chi tiết biên bản (DA6) | Bản nháp: chọn vi phạm, xem trước là lần thứ mấy, ô nội dung nhắc nhở, ý kiến người lao động, người chứng kiến; nút Lưu, Chốt để in, Huỷ. Chờ ký: nút Tải bản đã ký lên, Huỷ. Xem PDF và bản đã ký ngay trong trang (điện thoại: nút mở riêng) | `/api/bien-ban/{id}` và các API con |
| `/bang-cong` | `AttendancePage` | Bảng công ngày | Chọn ngày, lọc tổ, thẻ tóm tắt bấm để lọc, bảng có dòng mở rộng xem phiên (`SessionList`), menu "⋯": Chấm công thủ công, Thêm phép, Nhật ký sửa, Xem lịch sử kiểm tra | `GET /api/bang-cong`, `/api/to-doi` + API của hộp Ngày công |
| `/bang-cong-thang` | `MonthlyAttendancePage` | Bảng công tháng | Đổi tháng, lọc tổ, chú giải màu, ô từng ngày có chữ khi rê chuột, chấm đen ở góc = có can thiệp thủ công, các cột tổng, Xuất Excel | `GET /api/bang-cong/thang`, `/excel`, `/api/to-doi` |
| `/viec-can-xu-ly` | `TodoPage` | Việc cần xử lý | Lọc theo loại (Thiếu giờ ra, Đi muộn, Về sớm, Vắng chưa có phép, Phép chờ duyệt; DA5: Có mặt nhưng chưa chấm công, chỉ hiện khi có mục; DA3: các loại hồ sơ an toàn, Đồ bảo hộ đến hạn thay; chỉ các loại người xem có quyền), bảng việc, nút Nhập giờ ra, Thêm phép, Xác nhận không phép, Mở ngày công, Duyệt, Từ chối; DA5: Thêm giờ công, Bỏ qua (`cham_cong.sua`; tổ trưởng chỉ xem để nhắc); DA3: Mở hồ sơ an toàn, Mở hồ sơ sức khoẻ, Mở hợp đồng, Mở đồ bảo hộ (người chỉ xem chứng chỉ: Xem hồ sơ an toàn, Xem đồ bảo hộ) | `GET /api/viec-can-xu-ly`, `POST .../xac-nhan-khong-phep`, `POST .../bo-qua-chua-cham-cong`, `POST /api/phep/{id}/duyet`, `/tu-choi` |
| `/cau-hinh-ca` | `ShiftConfigPage` | Ca làm | Thanh minh hoạ ca, giờ ca, nghỉ, ân hạn, cho vào sớm, chống quét trùng, ngày nghỉ hằng tuần | `GET`, `PATCH /api/ca-lam` |
| `/tai-khoan` | `AccountsPage` | Tài khoản (chỉ quản trị) | Bảng Người dùng, Vai trò, Tổ, Trạng thái, Đổi mật khẩu lần cuối; nút Thêm tài khoản; menu từng dòng: Sửa thông tin (có ô Zalo chat id, DA6), Đặt lại mật khẩu, Khoá tài khoản hoặc Mở khoá. Hộp Mật khẩu tạm hiện mật khẩu một lần, nút Sao chép | `/api/tai-khoan/*`, `GET /api/to-doi` |
| `/nhat-ky` | `SystemLogPage` | Nhật ký hệ thống (chỉ quản trị) | Lọc Từ ngày, Đến ngày, Người làm, Loại thao tác; bảng Thời điểm, Người làm, Thao tác, Đối tượng, Trước, Sau; phân trang | `GET /api/nhat-ky-he-thong`, `GET /api/tai-khoan` |
| `/cau-hinh-cong` | `GateConfigPage` | Cấu hình cổng | Tên cổng, nguồn camera, xoay hình, đồ bảo hộ bắt buộc, xem trước, vẽ vùng kiểm tra trên ảnh | `GET`, `PATCH /api/cong`, `/api/cong/trang-thai`, `/api/cong/anh-hien-tai`, `/api/cong/khoi-dong-lai`, `/stream/gate` |

Hộp dùng chung:

| Thành phần | Mở từ | API |
|---|---|---|
| `ManualAttendanceModal` (hộp "Ngày công": tab Phiên làm việc, Phép, Nhật ký sửa) | Bảng công ngày, Việc cần xử lý, tab Bảng công của công nhân, chi tiết lượt | `GET /api/bang-cong/cong-nhan/{id}/{ngay}`, `POST /api/phien`, `PATCH /api/phien/{id}`, `POST /api/phien/{id}/huy`, `POST /api/phep/{id}/huy`, `/duyet`, `/tu-choi`. Không có `cham_cong.sua`: chỉ xem. Tab Phép hiện cả phép chờ duyệt |
| `LeaveModal` (Thêm phép) | Bảng công ngày, Việc cần xử lý, tab Phép. Người không có `phep.duyet` (tổ trưởng) thấy ghi chú "Phép sẽ chờ ban chỉ huy hoặc nhân sự duyệt" | `POST /api/phep` |
| `ViPhamDetailModal` (chi tiết vi phạm, DA5, DA6) | Trang Giám sát, trang Vi phạm, tab Vi phạm của công nhân, thông báo nổi, chuông. Ảnh, clip (chỉ tải khi chọn); thiếu đồ: thời gian từng món, các lần lặp; người lạ: ghi chú có thể là công nhân chưa đăng ký khuôn mặt; nêu lý do khi không có ảnh hoặc clip. Người xác minh được: nút Đúng vi phạm, Báo nhầm, Sửa người, Mở lại (quản trị), Lập biên bản | `GET /api/vi-pham/{id}`, `/anh`, `/clip`, `POST /api/vi-pham/xac-minh` |
| `GhiViPhamModal` (Ghi vi phạm, DA6) | Trang Vi phạm. Loại vi phạm, công nhân, thời điểm, mô tả, ảnh | `POST /api/vi-pham/ghi-tay` |
| `LapBienBanModal` (Lập biên bản, DA6) | Chi tiết một vi phạm đúng. Chọn sẵn các vi phạm đúng cùng ngày của người đó, cho biết trước là lần thứ mấy | `GET /api/bien-ban/goi-y`, `POST /api/bien-ban` |
| `ChuongThongBao` (chuông thông báo, DA6) | Thanh trên cùng của mọi trang quản lý, không có ở Màn hình cổng. Bấm một dòng thì mở đúng vi phạm, đúng biên bản | `GET /api/thong-bao`, `POST .../da-doc`, `/da-doc-het` |
| `ThongBaoViPham` (thông báo nổi vi phạm mới, DA5) | Mọi trang quản lý, không có ở Màn hình cổng. Mỗi vi phạm một lần trong mỗi tab, bấm vào mở chi tiết | `/ws/events` |
| `DoiMatKhauModal` (Đổi mật khẩu) | Menu người dùng; tự mở và không đóng được khi tài khoản phải đổi mật khẩu | `POST /api/toi/doi-mat-khau` |

## 6. Phân quyền (DA2)

| Nội dung | Thực tế |
|---|---|
| Vai trò | 6 vai trò, mỗi tài khoản một vai trò (`users.role`): Quản trị `quan_tri`, Ban chỉ huy `ban_chi_huy`, Giám sát an toàn `giam_sat_an_toan`, Tổ trưởng `to_truong`, Nhân sự `nhan_su`, Bảo vệ `bao_ve`. Giá trị cũ `admin` được migration `0003_phan_quyen` đổi thành `quan_tri`; code vẫn coi `admin` là quản trị. |
| Nơi định nghĩa | Ma trận viết trong code (`app/quyen.py`, `MA_TRAN`), không có bảng vai trò trong CSDL. Mỗi đường dẫn khai báo mã quyền bằng `yeu_cau(...)` (cột "Quyền" ở mục 2). Giao diện đọc danh sách mã từ `/api/toi` để ẩn menu, nút; backend vẫn kiểm tra. |
| Tổ trưởng | Gắn với một tổ (`users.team_id`, bắt buộc khi tạo). Công nhân, bảng công, lượt, phép, việc cần xử lý, tổng quan: chỉ tổ mình. Gọi tới công nhân tổ khác: 403. |
| Bảo vệ | Xem lượt kiểm tra hôm nay (`luot.xem_hom_nay`), đánh giá lượt, màn hình cổng. Sau đăng nhập mở thẳng Màn hình cổng. |
| Tài khoản | Quản trị tạo, sửa, khoá, mở khoá, đặt lại mật khẩu ở trang Tài khoản. Mật khẩu tạm sinh ngẫu nhiên, hiện một lần; người dùng phải đổi trước khi dùng tiếp (`users.phai_doi_mat_khau`). Không khoá được chính mình hay quản trị cuối cùng còn hoạt động. Khoá tài khoản: phiên đang mở bị từ chối ở yêu cầu kế tiếp. |
| Nhật ký hệ thống | Bảng `nhat_ky_he_thong`: tạo, sửa, khoá, mở khoá tài khoản, đặt lại và đổi mật khẩu, sửa ca, sửa cấu hình cổng, hồ sơ an toàn (DA3), xác minh và ghi vi phạm, lập, chốt, ký, huỷ biên bản (DA6); lưu người làm, thời điểm, giá trị cũ và mới. Không lưu mật khẩu. Xem ở trang Nhật ký hệ thống. |
| Giao diện cũ, tài liệu API | `/cu/...` và `/docs`, `/openapi.json`: chỉ quản trị. |
| Công nhân | Không có tài khoản, chỉ đứng trước camera. |
| Tài khoản demo | `scripts/seed_demo.py --tai-khoan-demo`: 6 tài khoản, mỗi vai trò một, chỉ chạy với CSDL có chữ `test` hoặc `demo` trong tên. Mật khẩu chung lấy từ biến `DEMO_PASSWORD`, không có thì sinh ngẫu nhiên và in một lần; không ghi vào tài liệu. Thêm `--csdl-demo --vi-pham-demo` (DA6): dùng CSDL demo riêng và tạo sẵn vi phạm, biên bản, thông báo mẫu; mở bằng `docs/bao_cao/cong_cu/demo_server.py`. |

### 6.1. Ma trận quyền

Đây là bảng quyền chính thức (`DE_TAI_DO_AN.md` mục 13, 23/12/2026): sinh từ `app/quyen.py` bằng `python scripts/ma_tran_quyen.py --ghi`, không sửa tay. "Có": mọi tổ; "Tổ mình": chỉ tổ của tổ trưởng; "Không": không có quyền. Cột "Dòng mục 5": dòng tương ứng của bảng quyền trong `DE_TAI_DO_AN.md` mục 5; dòng nào ở mục 5 có hai mức (xem / sửa) được tách thành hai mã. `luot.xem_hom_nay` chỉ dành cho bảo vệ, vai trò có `cham_cong.xem` đã xem được mọi ngày. Mã của phần chưa làm (báo cáo an toàn, tăng ca, phân ca) khai báo sẵn, chưa có đường dẫn dùng. Test Q2 so bảng này với một bản chép độc lập của mục 5.

<!-- MA_TRAN_QUYEN: bat dau -->
| Mã quyền | Quyền | Dòng mục 5 | Quản trị `quan_tri` | Ban chỉ huy `ban_chi_huy` | Giám sát an toàn `giam_sat_an_toan` | Tổ trưởng `to_truong` | Nhân sự `nhan_su` | Bảo vệ `bao_ve` |
|---|---|---|---|---|---|---|---|---|
| `cong_nhan.xem` | Xem công nhân, tổ đội | Xem công nhân, tổ đội | Có | Có | Có | Tổ mình | Có | Không |
| `cong_nhan.sua` | Thêm, sửa công nhân, nhà thầu, tổ đội, hợp đồng | Thêm, sửa công nhân, nhà thầu, tổ đội, hợp đồng | Có | Không | Không | Không | Có | Không |
| `mau_mat.quan_ly` | Xem, ghi nhận đồng ý và quản lý mẫu khuôn mặt (dữ liệu sinh trắc) | Đồng ý và mẫu khuôn mặt (dữ liệu sinh trắc) | Có | Không | Không | Không | Có | Không |
| `chung_chi.xem` | Xem chứng chỉ, huấn luyện an toàn | Chứng chỉ, huấn luyện an toàn | Có | Có | Có | Tổ mình | Có | Không |
| `chung_chi.sua` | Thêm, sửa chứng chỉ, huấn luyện an toàn | Chứng chỉ, huấn luyện an toàn | Có | Không | Có | Không | Có | Không |
| `suc_khoe.chi_tiet` | Xem, sửa chi tiết khám sức khoẻ (dữ liệu sức khoẻ) | Khám sức khoẻ: chi tiết (dữ liệu sức khoẻ) | Có | Không | Không | Không | Có | Không |
| `dieu_kien.xem` | Xem điều kiện vào làm | Điều kiện vào làm (chỉ màu và lý do chung) | Có | Có | Có | Tổ mình | Có | Có |
| `cham_cong.xem` | Xem bảng công, lịch sử lượt cổng | Xem bảng công, lịch sử lượt cổng | Có | Có | Không | Tổ mình | Có | Không |
| `luot.xem_hom_nay` | Xem lượt cổng hôm nay | Xem bảng công, lịch sử lượt cổng | Không | Không | Không | Không | Không | Có |
| `cham_cong.sua` | Chấm công tay (thêm, sửa, huỷ phiên), xác nhận không phép | Chấm công tay (thêm, sửa, huỷ phiên), xác nhận không phép | Có | Không | Không | Không | Có | Không |
| `phep.de_nghi` | Đề nghị phép | Đề nghị phép, đề nghị tăng ca | Có | Không | Không | Tổ mình | Có | Không |
| `tang_ca.de_nghi` | Đề nghị tăng ca | Đề nghị phép, đề nghị tăng ca | Có | Không | Không | Tổ mình | Có | Không |
| `phep.duyet` | Duyệt phép | Duyệt phép | Có | Có | Không | Không | Có | Không |
| `tang_ca.duyet` | Duyệt tăng ca | Duyệt tăng ca | Có | Có | Không | Không | Không | Không |
| `phan_ca.sua` | Phân ca | Phân ca | Có | Không | Không | Tổ mình | Có | Không |
| `cau_hinh.sua` | Sửa cấu hình ca, ngày lễ, cổng, camera giám sát | Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản | Có | Không | Không | Không | Không | Không |
| `tai_khoan.quan_ly` | Quản lý tài khoản | Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản | Có | Không | Không | Không | Không | Không |
| `nhat_ky_he_thong.xem` | Xem nhật ký hệ thống | Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản | Có | Không | Không | Không | Không | Không |
| `man_hinh_cong.xem` | Xem màn hình cổng | Màn hình cổng | Có | Có | Có | Có | Có | Có |
| `giam_sat.xem` | Xem giám sát trực tiếp | Xem giám sát trực tiếp | Có | Có | Có | Không | Không | Không |
| `vi_pham.xem` | Xem sự kiện vi phạm | Xem sự kiện vi phạm | Có | Có | Có | Tổ mình | Không | Không |
| `vi_pham.xac_minh` | Xác minh vi phạm, lập biên bản | Xác minh vi phạm, lập biên bản | Có | Không | Có | Không | Không | Không |
| `luot.danh_gia` | Đánh giá lượt cổng đúng / báo nhầm | Đánh giá lượt cổng đúng / báo nhầm | Có | Không | Không | Không | Có | Có |
| `bao_cao.xem` | Xem báo cáo chấm công, xuất Excel | Báo cáo, xuất Excel | Có | Có | Không | Tổ mình | Có | Không |
| `bao_cao.an_toan` | Xem báo cáo an toàn, xuất Excel | Báo cáo, xuất Excel | Có | Có | Có | Tổ mình | Có | Không |
<!-- MA_TRAN_QUYEN: ket thuc -->

### 6.2. Trang giao diện theo quyền

Trích `QUYEN_TRANG` trong `frontend/src/lib/quyen.js`: có một trong các mã thì trang hiện trên menu và mở được. Mở thẳng địa chỉ trang không có quyền: trang báo "Bạn không có quyền xem trang này". API trả 403: thông báo nổi với câu của backend.

| Trang | Đường dẫn | Quyền để mở | Vai trò mở được |
|---|---|---|---|
| Tổng quan | `/` | `cham_cong.xem` hoặc `chung_chi.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Công nhân | `/cong-nhan` | `cong_nhan.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Tổ đội | `/to-doi` | `cong_nhan.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Nhà thầu (DA3) | `/nha-thau` | `cong_nhan.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Lịch sử kiểm tra | `/lich-su` | `cham_cong.xem` hoặc `luot.xem_hom_nay` | Quản trị, Ban chỉ huy, Tổ trưởng, Nhân sự, Bảo vệ |
| Giám sát (DA5) | `/giam-sat` | `giam_sat.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn |
| Vi phạm (DA5) | `/vi-pham` | `vi_pham.xem` (xác minh, ghi vi phạm: `vi_pham.xac_minh`) | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng (tổ mình) |
| Biên bản (DA6) | `/vi-pham/bien-ban`, `/vi-pham/bien-ban/:id` | `vi_pham.xem` (lập, chốt, ký, huỷ: `vi_pham.xac_minh`) | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng (tổ mình) |
| Bảng công ngày | `/bang-cong` | `cham_cong.xem` | Quản trị, Ban chỉ huy, Tổ trưởng, Nhân sự |
| Bảng công tháng | `/bang-cong-thang` | `cham_cong.xem` | Quản trị, Ban chỉ huy, Tổ trưởng, Nhân sự |
| Việc cần xử lý | `/viec-can-xu-ly` | `cham_cong.sua` hoặc `phep.de_nghi` hoặc `phep.duyet` hoặc `chung_chi.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Ca làm | `/cau-hinh-ca` | `cau_hinh.sua` | Quản trị |
| Cấu hình cổng | `/cau-hinh-cong` | `cau_hinh.sua` | Quản trị |
| Tài khoản | `/tai-khoan` | `tai_khoan.quan_ly` | Quản trị |
| Nhật ký hệ thống | `/nhat-ky` | `nhat_ky_he_thong.xem` | Quản trị |
| Danh mục chứng chỉ (DA3) | `/danh-muc-chung-chi` | `chung_chi.xem` (sửa: `chung_chi.sua`) | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự |
| Màn hình cổng | `/man-hinh-cong` | `man_hinh_cong.xem` | Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự, Bảo vệ |
