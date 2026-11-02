# API và giao diện

Danh sách đường dẫn trích trực tiếp từ các đối tượng router trong code (`app/routers/*.py`) ngày 02/11/2026. Giờ trả về theo giờ Việt Nam, ISO 8601, `+07:00`.

## 1. Quy ước chung

| Nội dung | Thực tế |
|---|---|
| Đăng nhập | Cookie phiên `safegate_session` có chữ ký (`SessionMiddleware`), chỉ chứa id người dùng, hết hạn sau `web.session_hours` = 12 giờ, `same_site=lax`. |
| Chưa đăng nhập | API: `401 {"detail": "Chưa đăng nhập"}`. WebSocket: đóng mã 1008. Trang giao diện cũ và `/docs`: chuyển hướng tới trang đăng nhập. |
| Lỗi nghiệp vụ | `400 {"detail": "<câu tiếng Việt>"}` với `DangKyMatError`, `ChamCongError`, `CongNhanError`. |
| Không tìm thấy | `404 {"detail": "Không có <tên> id=<id>"}`. |
| Dữ liệu trùng | `409 {"detail": "Dữ liệu bị trùng hoặc tham chiếu không hợp lệ"}` (`IntegrityError`). |
| Tài liệu API | `/docs`, `/openapi.json`, cần đăng nhập. |

## 2. Bảng API

Cột "Đăng nhập": Có = bị chặn nếu chưa đăng nhập.

### Đăng nhập, cấu hình

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| POST | `/api/dang-nhap` | Đăng nhập. Sai: `401 "Sai tên đăng nhập hoặc mật khẩu"`. | Không |
| POST | `/api/dang-xuat` | Đăng xuất | Không |
| GET | `/api/toi` | Người đang đăng nhập: id, username, full_name, role | Có |
| GET | `/api/cau-hinh-web` | Tham số cho giao diện: ngày hôm nay, múi giờ, số mẫu tối thiểu và tối đa, số giây hiện kết quả, phân trang, dung lượng tải lên, ngưỡng giải trình | Có |
| GET | `/api/tong-quan` | Số liệu trang Tổng quan | Có |

### Công nhân, tổ đội

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/api/cong-nhan` | Danh sách. Tham số: `q`, `to_doi`, `trang_thai` | Có |
| POST | `/api/cong-nhan` | Thêm công nhân | Có |
| GET | `/api/cong-nhan/{worker_id}` | Chi tiết | Có |
| PATCH | `/api/cong-nhan/{worker_id}` | Sửa thông tin | Có |
| POST | `/api/cong-nhan/{worker_id}/nghi-viec` | Cho nghỉ việc: lưu ngày nghỉ, đóng phiên đang mở, xoá toàn bộ mẫu mặt | Có |
| POST | `/api/cong-nhan/{worker_id}/di-lam-lai` | Nhận lại: phải ghi nhận đồng ý và đăng ký mặt lại | Có |
| GET | `/api/cong-nhan/{worker_id}/bang-cong` | Bảng công các ngày gần đây. Tham số: `so_ngay` | Có |
| GET | `/api/to-doi` | Danh sách tổ | Có |
| POST | `/api/to-doi` | Thêm tổ | Có |
| PATCH | `/api/to-doi/{team_id}` | Sửa tổ | Có |

### Đồng ý, mẫu khuôn mặt

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/api/dong-y/noi-dung` | Nội dung đồng ý | Có |
| POST | `/api/cong-nhan/{worker_id}/dong-y` | Ghi nhận đồng ý, lưu thời điểm và người thực hiện | Có |
| GET | `/api/cong-nhan/{worker_id}/mau-mat` | Danh sách mẫu | Có |
| POST | `/api/cong-nhan/{worker_id}/mau-mat/chup` | Chụp 1 mẫu từ khung hiện tại của camera cổng | Có |
| POST | `/api/cong-nhan/{worker_id}/mau-mat/tai-len` | Tải nhiều ảnh lên, trường `files`. Không lưu ảnh gốc | Có |
| GET | `/api/mau-mat/{sample_id}/anh` | Ảnh mặt 112×112 của mẫu | Có |
| DELETE | `/api/mau-mat/{sample_id}` | Xoá một mẫu | Có |
| DELETE | `/api/cong-nhan/{worker_id}/mau-mat` | Xoá toàn bộ mẫu của công nhân | Có |

### Lượt kiểm tra

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/api/luot` | Lịch sử. Tham số: `ngay`, `cong_nhan_id`, `ket_qua`, `hanh_dong`, `trang`, `so_dong` | Có |
| GET | `/api/luot/{check_id}` | Chi tiết lượt | Có |
| GET | `/api/luot/{check_id}/anh` | Ảnh minh chứng | Có |
| PATCH | `/api/luot/{check_id}/danh-gia` | Cán bộ đánh giá `dung` hoặc `bao_nham`. Chỉ lưu lại, chưa tác động tới công | Có |

### Bảng công, phiên, phép

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/api/bang-cong` | Bảng công ngày. Tham số: `ngay`, `to_doi` | Có |
| GET | `/api/bang-cong/thang` | Bảng công tháng. Tham số: `thang`, `to_doi` | Có |
| GET | `/api/bang-cong/thang/excel` | Xuất tệp `.xlsx` | Có |
| GET | `/api/bang-cong/cong-nhan/{worker_id}/{ngay}` | Một ngày của một công nhân: trạng thái, phiên, phép, nhật ký | Có |
| GET | `/api/bang-cong/{attendance_id}/nhat-ky` | Nhật ký thao tác tay của một ngày công | Có |
| POST | `/api/cham-cong-thu-cong` | Thêm hoặc sửa giờ vào, ra của ngày (giữ cho giao diện cũ) | Có |
| POST | `/api/phien` | Thêm một phiên | Có |
| PATCH | `/api/phien/{segment_id}` | Sửa giờ, hoặc đóng phiên thiếu giờ ra | Có |
| POST | `/api/phien/{segment_id}/huy` | Huỷ phiên | Có |
| GET | `/api/phep` | Liệt kê phép. Tham số: `worker_id`, `ngay`, `tu`, `den`, `ca_huy` | Có |
| POST | `/api/phep` | Thêm phép | Có |
| POST | `/api/phep/{phep_id}/huy` | Huỷ phép | Có |
| GET | `/api/viec-can-xu-ly` | Ngày thiếu giờ ra; ngày đi muộn, về sớm không phép quá ngưỡng | Có |
| POST | `/api/viec-can-xu-ly/xac-nhan-khong-phep` | Xác nhận không phép, ghi nhật ký, rời danh sách. Thân: `{attendance_id, ly_do?}` cho ngày đi muộn / về sớm, `{worker_id, ngay, ly_do?}` cho ngày vắng (ngày vẫn tính vắng). Lỗi 400 bằng câu tiếng Việt | Có |

### Ca làm, cổng

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/api/ca-lam` | Đọc ca | Có |
| PATCH | `/api/ca-lam` | Sửa ca. Bảng công hôm nay được tính lại, ngày trước giữ nguyên | Có |
| GET | `/api/cong` | Cấu hình cổng | Có |
| PATCH | `/api/cong` | Sửa nguồn camera, góc xoay, vùng, rồi khởi động lại cổng. URL có mật khẩu bị từ chối | Có |
| GET | `/api/cong/anh-hien-tai` | Khung hình hiện tại, không vẽ gì, để vẽ vùng | Có |
| GET | `/api/cong/trang-thai` | Trạng thái cổng | Có |
| POST | `/api/cong/khoi-dong-lai` | Mở lại camera và vòng lặp cổng | Có |

### Luồng thời gian thực

| Phương thức | Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|---|
| GET | `/stream/gate` | Luồng hình MJPEG. Tham số: `so_khung` (0 = phát mãi) | Có |
| WS | `/ws/events` | Sự kiện lượt và trạng thái cổng | Có, kiểm tra trong hàm |

### Giao diện cũ và tệp tĩnh

| Đường dẫn | Chức năng | Đăng nhập |
|---|---|---|
| `/cu`, `/cu/login` (GET, POST), `/cu/logout` | Đăng nhập, đăng xuất của giao diện cũ | Không |
| `/cu/`, `/cu/cong`, `/cu/cong-nhan`, `/cu/cong-nhan/{worker_id}`, `/cu/to-doi`, `/cu/lich-su`, `/cu/bang-cong`, `/cu/bang-cong/thang`, `/cu/ca-lam`, `/cu/cau-hinh-cong` | Trang Jinja2, giữ làm dự phòng | Có (trang) |
| `/docs`, `/openapi.json` | Tài liệu API | Có (trang) |
| `/static/...` | Bootstrap, CSS, JavaScript của giao diện cũ | Không |
| Đường dẫn còn lại | `frontend_router`: tệp trong `frontend/dist`, hoặc `index.html` để React tự định tuyến. Chưa build thì chuyển sang `/cu/` | Không |

## 3. Sự kiện WebSocket `/ws/events`

Khi kết nối, máy chủ gửi ngay một sự kiện `trang_thai`. Mỗi trình duyệt có một hàng đợi tối đa 100 sự kiện; đầy thì bỏ sự kiện cũ nhất (`Broadcaster`).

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

## 4. Luồng hình `/stream/gate`

1. Trình duyệt hiển thị bằng `<img src="/stream/gate">` (thành phần `LiveStream`).
2. Trả về `multipart/x-mixed-replace; boundary=frame`, `Cache-Control: no-store`.
3. Khoảng `gate.stream_fps` = 10 khung/giây, `stream_gate` gọi `GateService.render_frame` trong threadpool.
4. `render_frame` lấy khung mới nhất của `CameraReader`, vẽ vùng kiểm tra; khi đang kiểm tra thì vẽ thêm khung người và khung mặt; thu nhỏ cạnh dài về 960 px; nén JPEG chất lượng 70.
5. Nhiều trình duyệt xem cùng lúc không vẽ lại cùng một khung (`_render_key`).
6. Camera chưa chạy hoặc mất kết nối: trả ảnh báo trạng thái (`_placeholder`).
7. Trình duyệt ngắt, hoặc ứng dụng đang tắt (`shutting_down`): dừng phát.

Không trang nào mở thẳng URL camera, vì DroidCam chỉ cho một kết nối (có test `test_khong_noi_nao_trong_app_mo_thang_camera`).

## 5. Các trang giao diện

Tất cả trang cùng gọi: `/api/toi` khi mở ứng dụng, `/api/cau-hinh-web`, và `/ws/events`. Các trang trong khung quản lý còn gọi `/api/viec-can-xu-ly` để hiện số trên menu. Ảnh chụp: thư mục `anh/`.

| Đường dẫn | Thành phần | Chức năng | Thành phần chính trên trang | API |
|---|---|---|---|---|
| `/login` | `LoginPage` | Đăng nhập | Ảnh công trường, ô Tên đăng nhập, Mật khẩu | `POST /api/dang-nhap` |
| `/` | `DashboardPage` | Tổng quan hôm nay | Thẻ số: Công nhân đang làm, Đã vào hôm nay, Đang có mặt, Lượt không đạt hôm nay, Việc cần xử lý. Biểu đồ Lượt kiểm tra theo giờ hôm nay. Trạng thái cổng, Lượt gần nhất, Lượt kiểm tra mới nhất, Đang có mặt | `GET /api/tong-quan` |
| `/man-hinh-cong` | `GateScreen` | Đặt ở cổng: nền tối, không có menu | Trái: hình trực tiếp khung dọc. Phải: đồng hồ, ô kết quả đổi màu, 3 bước hướng dẫn (Đội mũ bảo hộ, Mặc áo phản quang, Đứng yên 2 giây), thẻ Hoạt động cổng gần nhất. Giọng đọc `vi-VN`, tiếng bíp nếu không có giọng | `/stream/gate`, `/ws/events` |
| `/cong-nhan` | `WorkerListPage` | Danh sách công nhân | Tìm kiếm, lọc tổ, lọc trạng thái, cột Khuôn mặt (Sẵn sàng, Chưa đồng ý, Thiếu mẫu), hộp Thêm công nhân | `GET`, `POST /api/cong-nhan`; `GET /api/to-doi` |
| `/cong-nhan/:id` | `WorkerDetailPage` | Chi tiết công nhân | Hồ sơ, Sửa thông tin, Cho nghỉ việc. Tab Khuôn mặt: khối đồng ý, khung xem trước, Chụp mẫu, Tải ảnh lên, lưới mẫu. Tab Lịch sử kiểm tra, Bảng công, Phép | `/api/cong-nhan/{id}` và các API con, `/api/dong-y/noi-dung`, `/api/mau-mat/*`, `/api/luot`, `/api/phep`, `/api/ca-lam`, `/stream/gate` |
| `/to-doi` | `TeamPage` | Tổ đội | Thẻ từng tổ, hộp thêm và sửa | `/api/to-doi` |
| `/lich-su` | `HistoryPage` | Lịch sử kiểm tra | Lọc ngày, công nhân, kết quả, kiểu chấm công; bảng lượt (`CheckTable`); hộp chi tiết (`CheckDetailModal`): ảnh, số liệu, nút Đúng, Báo nhầm, Chấm thủ công | `GET /api/luot`, `/api/luot/{id}`, `PATCH /api/luot/{id}/danh-gia`, `GET /api/cong-nhan` |
| `/bang-cong` | `AttendancePage` | Bảng công ngày | Chọn ngày, lọc tổ, thẻ tóm tắt bấm để lọc, bảng có dòng mở rộng xem phiên (`SessionList`), menu "⋯": Chấm công thủ công, Thêm phép, Nhật ký sửa, Xem lịch sử kiểm tra | `GET /api/bang-cong`, `/api/to-doi` + API của hộp Ngày công |
| `/bang-cong-thang` | `MonthlyAttendancePage` | Bảng công tháng | Đổi tháng, lọc tổ, chú giải màu, ô từng ngày có chữ khi rê chuột, chấm đen ở góc = có can thiệp thủ công, các cột tổng, Xuất Excel | `GET /api/bang-cong/thang`, `/excel`, `/api/to-doi` |
| `/viec-can-xu-ly` | `TodoPage` | Việc cần xử lý | Lọc theo loại (Thiếu giờ ra, Đi muộn, Về sớm, Vắng chưa có phép), bảng việc, nút Nhập giờ ra, Thêm phép, Xác nhận không phép, Mở ngày công | `GET /api/viec-can-xu-ly`, `POST .../xac-nhan-khong-phep` |
| `/cau-hinh-ca` | `ShiftConfigPage` | Ca làm | Thanh minh hoạ ca, giờ ca, nghỉ, ân hạn, cho vào sớm, chống quét trùng, ngày nghỉ hằng tuần | `GET`, `PATCH /api/ca-lam` |
| `/cau-hinh-cong` | `GateConfigPage` | Cấu hình cổng | Tên cổng, nguồn camera, xoay hình, đồ bảo hộ bắt buộc, xem trước, vẽ vùng kiểm tra trên ảnh | `GET`, `PATCH /api/cong`, `/api/cong/trang-thai`, `/api/cong/anh-hien-tai`, `/api/cong/khoi-dong-lai`, `/stream/gate` |

Hộp dùng chung:

| Thành phần | Mở từ | API |
|---|---|---|
| `ManualAttendanceModal` (hộp "Ngày công": tab Phiên làm việc, Phép, Nhật ký sửa) | Bảng công ngày, Việc cần xử lý, tab Bảng công của công nhân, chi tiết lượt | `GET /api/bang-cong/cong-nhan/{id}/{ngay}`, `POST /api/phien`, `PATCH /api/phien/{id}`, `POST /api/phien/{id}/huy`, `POST /api/phep/{id}/huy` |
| `LeaveModal` (Thêm phép) | Bảng công ngày, Việc cần xử lý, tab Phép | `POST /api/phep` |

## 6. Phân quyền hiện tại

| Nội dung | Thực tế |
|---|---|
| Vai trò | Chỉ có một vai trò `admin`. Cột `users.role` có lưu nhưng code **không** dùng để phân quyền: chỉ trả về ở `/api/toi`. |
| Số tài khoản | CSDL thật có 1 tài khoản, tạo bằng `scripts/seed_demo.py` từ `.env`. Không có trang quản lý tài khoản, không có chức năng đổi mật khẩu trên web. |
| Kiểm soát | Chỉ phân biệt đã đăng nhập hay chưa. Ai đăng nhập đều làm được mọi thao tác. |
| Công nhân | Không có tài khoản, chỉ đứng trước camera. |
| Phân quyền nhiều vai trò | CHƯA CÓ, thuộc phạm vi đồ án (`DE_TAI.md` mục 9.2). |
