# Cơ sở dữ liệu

- **Nguồn:** chạy trên MariaDB thật của máy demo, CSDL `safegate`. Chỉ đọc cấu trúc, không đổi dữ liệu.
- **Ngày chạy:** 2026-11-02 17:15.
- **Lệnh:** `SELECT VERSION()`, `SHOW TABLES`, `SHOW CREATE TABLE <bảng>`, truy vấn `information_schema.COLUMNS`, `STATISTICS`, `KEY_COLUMN_USAGE`, `REFERENTIAL_CONSTRAINTS`.
- **Phiên bản:** `12.2.2-MariaDB`. Bảng mã `utf8mb4`, đối chiếu `utf8mb4_unicode_ci`. Múi giờ máy chủ: `@@time_zone = SYSTEM`, `@@system_time_zone = Asia/Bangkok`.
- **Số bảng lúc đó:** 11, do `Base.metadata.create_all` tạo khi ứng dụng khởi động, định nghĩa ở `app/models.py`.
- **Mục 1 đến 6 là cấu trúc ngày 02/11/2026**, trước khi làm đồ án. Từ DA0, cấu trúc do Alembic quản lý (`migrations/`), nay là phiên bản `0006_xu_ly_vi_pham` với 23 bảng. Mục 7 có các bảng vi phạm, biên bản, thông báo. Các bảng của DA1 đến DA3 (véc tơ khuôn mặt, nhật ký hệ thống, nhà thầu, hồ sơ an toàn) và phần chạy lại toàn bộ làm ở DA8.

## 1. Sơ đồ quan hệ

Sinh từ khoá ngoại thật trong `information_schema`.

```mermaid
erDiagram
    users ||--o{ workers : "consent_by"
    teams ||--o{ workers : "team_id"
    workers ||--o{ face_samples : "worker_id"
    gates ||--o{ ppe_checks : "gate_id"
    workers ||--o{ ppe_checks : "worker_id"
    ppe_checks ||--o{ attendance : "ppe_check_id"
    shifts ||--o{ attendance : "shift_id"
    users ||--o{ attendance : "updated_by"
    workers ||--o{ attendance : "worker_id"
    attendance ||--o{ attendance_segments : "attendance_id"
    ppe_checks ||--o{ attendance_segments : "ra_check_id"
    ppe_checks ||--o{ attendance_segments : "vao_check_id"
    workers ||--o{ attendance_segments : "worker_id"
    users ||--o{ phep : "nguoi_tao"
    workers ||--o{ phep : "worker_id"
    attendance ||--o{ nhat_ky_cham_cong : "attendance_id"
    phep ||--o{ nhat_ky_cham_cong : "phep_id"
    attendance_segments ||--o{ nhat_ky_cham_cong : "segment_id"
    users ||--o{ nhat_ky_cham_cong : "user_id"
    workers ||--o{ nhat_ky_cham_cong : "worker_id"
```

## 2. Khoá ngoại

| Bảng | Cột | Tham chiếu | Khi xoá dòng cha | Tên ràng buộc |
|---|---|---|---|---|
| `workers` | `consent_by` | `users.id` | RESTRICT | `2` |
| `workers` | `team_id` | `teams.id` | RESTRICT | `1` |
| `face_samples` | `worker_id` | `workers.id` | CASCADE | `1` |
| `ppe_checks` | `gate_id` | `gates.id` | RESTRICT | `1` |
| `ppe_checks` | `worker_id` | `workers.id` | SET NULL | `2` |
| `attendance` | `ppe_check_id` | `ppe_checks.id` | SET NULL | `3` |
| `attendance` | `shift_id` | `shifts.id` | RESTRICT | `2` |
| `attendance` | `updated_by` | `users.id` | RESTRICT | `4` |
| `attendance` | `worker_id` | `workers.id` | CASCADE | `1` |
| `attendance_segments` | `attendance_id` | `attendance.id` | CASCADE | `1` |
| `attendance_segments` | `ra_check_id` | `ppe_checks.id` | SET NULL | `4` |
| `attendance_segments` | `vao_check_id` | `ppe_checks.id` | SET NULL | `3` |
| `attendance_segments` | `worker_id` | `workers.id` | CASCADE | `2` |
| `phep` | `nguoi_tao` | `users.id` | RESTRICT | `2` |
| `phep` | `worker_id` | `workers.id` | CASCADE | `1` |
| `nhat_ky_cham_cong` | `attendance_id` | `attendance.id` | SET NULL | `2` |
| `nhat_ky_cham_cong` | `phep_id` | `phep.id` | SET NULL | `4` |
| `nhat_ky_cham_cong` | `segment_id` | `attendance_segments.id` | SET NULL | `3` |
| `nhat_ky_cham_cong` | `user_id` | `users.id` | RESTRICT | `5` |
| `nhat_ky_cham_cong` | `worker_id` | `workers.id` | CASCADE | `1` |

## 3. Chỉ mục và ràng buộc quan trọng

| Bảng | Chỉ mục | Cột | Loại |
|---|---|---|---|
| `users` | `PRIMARY` | id | Khoá chính |
| `users` | `username` | username | UNIQUE |
| `teams` | `PRIMARY` | id | Khoá chính |
| `workers` | `code` | code | UNIQUE |
| `workers` | `consent_by` | consent_by | Thường |
| `workers` | `PRIMARY` | id | Khoá chính |
| `workers` | `team_id` | team_id | Thường |
| `face_samples` | `ix_face_samples_worker_id` | worker_id | Thường |
| `face_samples` | `PRIMARY` | id | Khoá chính |
| `gates` | `PRIMARY` | id | Khoá chính |
| `ppe_checks` | `gate_id` | gate_id | Thường |
| `ppe_checks` | `ix_ppe_checks_checked_at` | checked_at | Thường |
| `ppe_checks` | `ix_ppe_checks_worker_id` | worker_id | Thường |
| `ppe_checks` | `PRIMARY` | id | Khoá chính |
| `shifts` | `PRIMARY` | id | Khoá chính |
| `attendance` | `ix_attendance_worker_id` | worker_id | Thường |
| `attendance` | `ix_attendance_work_date` | work_date | Thường |
| `attendance` | `ppe_check_id` | ppe_check_id | Thường |
| `attendance` | `PRIMARY` | id | Khoá chính |
| `attendance` | `shift_id` | shift_id | Thường |
| `attendance` | `updated_by` | updated_by | Thường |
| `attendance` | `uq_attendance_worker_ngay_ca` | worker_id,work_date,shift_id | UNIQUE |
| `attendance_segments` | `ix_attendance_segments_attendance_id` | attendance_id | Thường |
| `attendance_segments` | `ix_attendance_segments_trang_thai` | trang_thai | Thường |
| `attendance_segments` | `ix_attendance_segments_worker_id` | worker_id | Thường |
| `attendance_segments` | `PRIMARY` | id | Khoá chính |
| `attendance_segments` | `ra_check_id` | ra_check_id | Thường |
| `attendance_segments` | `vao_check_id` | vao_check_id | Thường |
| `phep` | `ix_phep_ngay` | ngay | Thường |
| `phep` | `ix_phep_worker_id` | worker_id | Thường |
| `phep` | `nguoi_tao` | nguoi_tao | Thường |
| `phep` | `PRIMARY` | id | Khoá chính |
| `nhat_ky_cham_cong` | `ix_nhat_ky_cham_cong_attendance_id` | attendance_id | Thường |
| `nhat_ky_cham_cong` | `ix_nhat_ky_cham_cong_worker_id` | worker_id | Thường |
| `nhat_ky_cham_cong` | `phep_id` | phep_id | Thường |
| `nhat_ky_cham_cong` | `PRIMARY` | id | Khoá chính |
| `nhat_ky_cham_cong` | `segment_id` | segment_id | Thường |
| `nhat_ky_cham_cong` | `user_id` | user_id | Thường |

Các ràng buộc có ý nghĩa nghiệp vụ:

- `attendance`: `UNIQUE (worker_id, work_date, shift_id)`, tên `uq_attendance_worker_ngay_ca`. Mỗi công nhân chỉ có một dòng công cho một ngày và một ca.
- `users.username` và `workers.code` là `UNIQUE`.
- Cột JSON của MariaDB là `LONGTEXT` kèm `CHECK (json_valid(...))`, xem `SHOW CREATE TABLE` ở mục 6.

## 4. Cách lưu vector, ảnh và thời gian

| Dữ liệu | Cách lưu | Nguồn trong code |
|---|---|---|
| Vector khuôn mặt | Chỉ ở `face_samples.embedding`: 128 số float32 little-endian = 512 byte, kiểu `BLOB`. Không lưu vector của từng lượt; không ghi ra log hay `ppe_checks.detail`. | `app/models.py`, `app/services/nhan_dien.py` (`vector_to_embedding`, `embedding_to_vector`) |
| Ảnh mẫu mặt | Tệp JPEG 112×112 trong `data/anh_mau_mat/<worker_id>/<12 ký tự hex>.jpg`. CSDL chỉ giữ đường dẫn tương đối. Không lưu ảnh gốc. | `app/services/dang_ky_mat.py` (`luu_mau`) |
| Ảnh lượt kiểm tra | Tệp JPEG trong `data/anh_luot/<YYYY-MM-DD>/<HHMMSS>_<8 ký tự hex>.jpg`. Ghi sau khi commit CSDL, qua tệp tạm rồi đổi tên. | `app/services/luot.py` (`duong_dan_anh`, `ghi_anh`) |
| Thời điểm | Kiểu `UTCDateTime`: ghi về UTC, MariaDB lưu `DATETIME(6)` không kèm múi giờ, đọc ra gắn lại UTC. Thời điểm không có múi giờ thì báo lỗi. | `app/db.py` |
| Ngày công, giờ ca | `attendance.work_date` là ngày theo giờ Việt Nam (`attendance.timezone`). `shifts.*_time` và `attendance.ca_*` là giờ Việt Nam, kiểu `TIME`. | `app/services/cham_cong.py` (`ngay_cong`, `chep_gio_ca`) |
| Mật khẩu | PBKDF2-HMAC-SHA256, muối 16 byte, 600 000 vòng. | `app/auth.py` |

## 5. Mô tả từng bảng

Cột Ràng buộc: PK = khoá chính, FK = khoá ngoại, UNIQUE, NOT NULL, DEFAULT. Kiểu lấy từ `information_schema.COLUMNS.COLUMN_TYPE`.

### `users`

Tài khoản đăng nhập web. Lúc đó chỉ có vai trò `admin`; từ DA2 có 6 vai trò.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `username` | `varchar(50)` | UNIQUE, NOT NULL | Tên đăng nhập. |
| `password_hash` | `varchar(200)` | NOT NULL | Mật khẩu đã băm, dạng `pbkdf2_sha256$<số vòng>$<muối base64>$<kết quả base64>` (`app/auth.py`, 600 000 vòng). |
| `full_name` | `varchar(100)` | NOT NULL | Họ tên hiển thị. |
| `role` | `varchar(20)` | NOT NULL | Vai trò. Mặc định `admin`; chưa có vai trò khác. |
| `is_active` | `tinyint(1)` | NOT NULL | Tài khoản còn hoạt động. |

### `teams`

Tổ đội.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `name` | `varchar(100)` | NOT NULL | Tên tổ. |
| `contractor` | `varchar(100)` |  | Nhà thầu phụ. |
| `leader_name` | `varchar(100)` |  | Tên tổ trưởng. |

### `workers`

Công nhân.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `code` | `varchar(20)` | UNIQUE, NOT NULL | Mã công nhân, ví dụ CN001. |
| `full_name` | `varchar(100)` | NOT NULL | Họ tên. |
| `phone` | `varchar(20)` |  | Điện thoại. |
| `trade` | `varchar(50)` |  | Nghề. |
| `team_id` | `int(11)` | FK → `teams.id` | Tổ đội. |
| `status` | `varchar(20)` | NOT NULL | `dang_lam` hoặc `nghi_viec`. |
| `consent_at` | `datetime(6)` |  | Lúc ghi nhận đồng ý đăng ký khuôn mặt (UTC). NULL = chưa đồng ý. |
| `consent_by` | `int(11)` | FK → `users.id` | Người ghi nhận đồng ý. |
| `created_at` | `datetime(6)` | NOT NULL | Lúc tạo (UTC). |
| `ngay_vao_lam` | `date` |  | Ngày vào làm. NULL = ngày tạo theo giờ Việt Nam. |
| `ngay_nghi_viec` | `date` |  | Đặt khi cho nghỉ việc, xoá khi đi làm lại. |

### `face_samples`

Mẫu khuôn mặt. Bảng duy nhất chứa vector khuôn mặt.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `worker_id` | `int(11)` | FK → `workers.id`, NOT NULL | Công nhân. Xoá công nhân thì xoá mẫu. |
| `embedding` | `blob` | NOT NULL | Vector SFace: 128 số float32 little-endian = 512 byte (`vector_to_embedding` trong `app/services/nhan_dien.py`). |
| `quality` | `float` | NOT NULL | Điểm chất lượng = score YuNet × min(1, rộng mặt / `quality_full_width_px`). |
| `thumb_path` | `varchar(255)` | NOT NULL | Đường dẫn ảnh mặt 112×112, tính từ `paths.face_samples`, ví dụ `1/5c881026ab7f.jpg`. |
| `source` | `varchar(10)` | NOT NULL | `camera` hoặc `upload`. |
| `created_at` | `datetime(6)` | NOT NULL | Lúc tạo (UTC). |

### `gates`

Cổng kiểm tra. Ứng dụng dùng cổng có id nhỏ nhất.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `name` | `varchar(50)` | NOT NULL | Tên cổng. |
| `camera_source` | `varchar(500)` | NOT NULL | Nguồn hình: số webcam, URL, file video. URL có mật khẩu không được lưu ở đây mà đặt `GATE_SOURCE` trong `.env`. |
| `zone` | `longtext` | NOT NULL | Đa giác vùng kiểm tra, toạ độ tỷ lệ 0–1 (JSON). |
| `required_ppe` | `longtext` |  | Đồ bảo hộ bắt buộc (JSON). NULL = `ppe.required` trong `settings.yaml`. |
| `rotate` | `int(11)` | NOT NULL | Góc xoay hình: 0, 90, 180, 270. |

### `ppe_checks`

Một lượt kiểm tra tại cổng. Không chứa vector khuôn mặt.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `gate_id` | `int(11)` | FK → `gates.id` | Cổng. |
| `worker_id` | `int(11)` | FK → `workers.id` | Công nhân nhận ra. NULL = không nhận ra hoặc không thấy mặt. |
| `checked_at` | `datetime(6)` | NOT NULL | Thời điểm lượt (UTC) = lúc bắt đầu lượt, khi mặt ổn định đủ `trigger_frames` khung. |
| `face_status` | `varchar(20)` | NOT NULL | `DA_NHAN_RA`, `KHONG_NHAN_RA`, `KHONG_THAY_MAT`. |
| `face_score` | `float` |  | Điểm của người giống nhất, kể cả khi không nhận ra. |
| `result` | `varchar(20)` | NOT NULL | `DAT`, `KHONG_DAT`, `KHONG_XAC_DINH`, `NHIEU_NGUOI`, `KHONG_CO_NGUOI` (sau luật `nhieu_mat`). |
| `missing` | `longtext` | NOT NULL | Danh sách món thiếu, ví dụ `["thieu_mu"]` (JSON). |
| `presence_ratio` | `longtext` | NOT NULL | Tỷ lệ khung hợp lệ thấy từng món (JSON). |
| `reason` | `varchar(30)` |  | Lý do kèm kết quả: `nhieu_mat`, `it_khung_hop_le`, `khong_chac`. |
| `duration_ms` | `float` |  | Thời gian của lượt (ms). |
| `direction` | `varchar(5)` |  | `vao`, `ra`, hoặc NULL. |
| `action` | `varchar(20)` | NOT NULL | `ghi_vao`, `ghi_ra`, `khong_ghi`, `bo_qua_trung`. |
| `action_reason` | `varchar(30)` |  | Lý do không ghi: `ngoai_gio_vao`, `chua_du_dieu_kien`. |
| `image_path` | `varchar(255)` |  | Đường dẫn ảnh minh chứng, tính từ `paths.check_images`. |
| `review_status` | `varchar(20)` |  | Cán bộ đánh giá: `dung`, `bao_nham`. |
| `detail` | `longtext` | NOT NULL | Số liệu xem lại (JSON): số khung, tỷ lệ nhiều mặt, người giống nhất, điểm người thứ hai, `rong_mat_px`, `ms_tb`, `tu_luc_thay_mat_ms`. Không có vector. |

### `shifts`

Ca làm. Hiện dùng một ca (`ca_mac_dinh`: dòng id nhỏ nhất). Giờ theo giờ Việt Nam.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `name` | `varchar(50)` | NOT NULL | Tên ca. |
| `start_time` | `time` | NOT NULL | Giờ bắt đầu. |
| `end_time` | `time` | NOT NULL | Giờ kết thúc. |
| `break_start` | `time` | NOT NULL | Giờ bắt đầu nghỉ giữa ca. |
| `break_minutes` | `int(11)` | NOT NULL | Số phút nghỉ. |
| `grace_minutes` | `int(11)` | NOT NULL | Ân hạn đi muộn (phút). |
| `early_checkin_minutes` | `int(11)` | NOT NULL | Cho vào sớm (phút). |
| `phut_chong_trung` | `int(11)` | NOT NULL | Hai lần ghi công cách nhau ít hơn số phút này thì lần sau bị bỏ qua. |
| `is_overnight` | `tinyint(1)` | NOT NULL | Chưa dùng. |
| `is_overtime` | `tinyint(1)` | NOT NULL | Chưa dùng. |
| `ngay_nghi_tuan` | `varchar(60)` |  | Ngày nghỉ hằng tuần, ví dụ `chu_nhat`. NULL = `attendance.ngay_nghi_tuan` trong `settings.yaml`. |

### `attendance`

Bảng công: 1 dòng cho 1 công nhân / ngày / ca. Là bảng tổng hợp, tính lại từ các phiên và phép mỗi khi chúng đổi (`tinh_lai_ngay`).

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `worker_id` | `int(11)` | FK → `workers.id`, NOT NULL | Công nhân. |
| `work_date` | `date` | NOT NULL | Ngày công theo giờ Việt Nam. |
| `shift_id` | `int(11)` | FK → `shifts.id`, NOT NULL | Ca. |
| `check_in` | `datetime(6)` |  | Giờ vào của phiên đầu (UTC). |
| `check_out` | `datetime(6)` |  | Giờ ra của phiên cuối nếu phiên cuối đã đóng (UTC). |
| `ppe_check_id` | `int(11)` | FK → `ppe_checks.id` | Lượt vào đầu tiên. |
| `late_minutes` | `int(11)` | NOT NULL | Số phút đi muộn. |
| `early_leave_minutes` | `int(11)` | NOT NULL | Số phút về sớm. |
| `worked_minutes` | `int(11)` | NOT NULL | Số phút làm. |
| `so_lan_ra_ngoai` | `int(11)` | NOT NULL | Số lần ra ngoài có phút ra ngoài > 0. |
| `phut_ra_ngoai` | `int(11)` | NOT NULL | Số phút ra ngoài. |
| `phut_cong_tac` | `int(11)` | NOT NULL | Số phút ra ngoài có phép công việc và có tính công. |
| `da_xac_nhan_khong_phep` | `tinyint(1)` | NOT NULL | Đã bấm "Xác nhận không phép" ở Việc cần xử lý. |
| `ca_bat_dau` | `time` |  | Giờ bắt đầu ca đã chép cho ngày này. |
| `ca_ket_thuc` | `time` |  | Giờ kết thúc ca đã chép. |
| `ca_nghi_tu` | `time` |  | Giờ nghỉ đã chép. |
| `ca_nghi_phut` | `int(11)` |  | Số phút nghỉ đã chép. |
| `ca_an_han` | `int(11)` |  | Ân hạn đã chép. |
| `ca_vao_som` | `int(11)` |  | Cho vào sớm đã chép. |
| `status` | `varchar(20)` | NOT NULL | `binh_thuong` hoặc `cham_thu_cong`. |
| `note` | `text` |  | Lý do chấm tay gần nhất. Lịch sử đầy đủ ở `nhat_ky_cham_cong`. |
| `updated_by` | `int(11)` | FK → `users.id` | Người sửa tay gần nhất. |
| `updated_at` | `datetime(6)` |  | Lúc sửa tay gần nhất (UTC). |

### `attendance_segments`

Một phiên làm việc: vào → ra.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `attendance_id` | `int(11)` | FK → `attendance.id`, NOT NULL | Dòng công của ngày. |
| `worker_id` | `int(11)` | FK → `workers.id`, NOT NULL | Công nhân. |
| `vao_at` | `datetime(6)` | NOT NULL | Giờ vào (UTC). |
| `ra_at` | `datetime(6)` |  | Giờ ra (UTC). |
| `vao_check_id` | `int(11)` | FK → `ppe_checks.id` | Lượt vào. NULL nếu chấm tay. |
| `ra_check_id` | `int(11)` | FK → `ppe_checks.id` | Lượt ra. NULL nếu chấm tay. |
| `nguon_vao` | `varchar(10)` | NOT NULL | `tu_dong` hoặc `thu_cong`. |
| `nguon_ra` | `varchar(10)` |  | `tu_dong` hoặc `thu_cong`. |
| `trang_thai` | `varchar(15)` | NOT NULL | `mo`, `dong`, `thieu_gio_ra`, `huy`. |
| `ghi_chu` | `text` |  | Ghi chú. |

### `phep`

Phép / giải trình của một ngày. Tạo là duyệt luôn vì chỉ có admin.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `worker_id` | `int(11)` | FK → `workers.id`, NOT NULL | Công nhân. |
| `ngay` | `date` | NOT NULL | Ngày áp dụng. |
| `loai` | `varchar(25)` | NOT NULL | `ve_som`, `di_muon`, `ra_ngoai_cong_viec`, `nghi_ca_ngay`. |
| `tu_gio` | `time` |  | `ve_som`: giờ được phép về. `ra_ngoai_cong_viec`: từ giờ. |
| `den_gio` | `time` |  | `di_muon`: giờ dự kiến đến. `ra_ngoai_cong_viec`: đến giờ. |
| `tinh_cong` | `tinyint(1)` | NOT NULL | Phần vắng trong phép được cộng vào công quy đổi. |
| `ly_do` | `text` | NOT NULL | Lý do (bắt buộc). |
| `trang_thai` | `varchar(10)` | NOT NULL | `da_duyet` hoặc `huy`. |
| `nguoi_tao` | `int(11)` | FK → `users.id` | Người tạo. |
| `thoi_diem_tao` | `datetime(6)` | NOT NULL | Lúc tạo (UTC). |

### `nhat_ky_cham_cong`

Nhật ký mọi thao tác tay trên bảng công.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `worker_id` | `int(11)` | FK → `workers.id`, NOT NULL | Công nhân. |
| `ngay` | `date` | NOT NULL | Ngày công. |
| `attendance_id` | `int(11)` | FK → `attendance.id` | Dòng công. |
| `segment_id` | `int(11)` | FK → `attendance_segments.id` | Phiên liên quan. |
| `phep_id` | `int(11)` | FK → `phep.id` | Phép liên quan. |
| `hanh_dong` | `varchar(25)` | NOT NULL | `them_phien`, `sua_vao`, `sua_ra`, `huy_phien`, `dong_khi_nghi_viec`, `them_phep`, `huy_phep`, `xac_nhan_khong_phep`, `xac_nhan_vang` (cách lưu duy nhất của xác nhận vắng không phép: `attendance_id` NULL). |
| `gia_tri_cu` | `varchar(200)` |  | Giá trị cũ, chữ để đọc. |
| `gia_tri_moi` | `varchar(200)` |  | Giá trị mới, chữ để đọc. |
| `ly_do` | `text` |  | Lý do. |
| `user_id` | `int(11)` | FK → `users.id` | Người thao tác. |
| `thoi_diem` | `datetime(6)` | NOT NULL | Lúc thao tác (UTC). |

## 6. Kết quả `SHOW CREATE TABLE`

Chép nguyên kết quả chạy thật, không sửa.

### `users`

```sql
CREATE TABLE `users` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `username` varchar(50) NOT NULL,
  `password_hash` varchar(200) NOT NULL,
  `full_name` varchar(100) NOT NULL,
  `role` varchar(20) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `teams`

```sql
CREATE TABLE `teams` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `name` varchar(100) NOT NULL,
  `contractor` varchar(100) DEFAULT NULL,
  `leader_name` varchar(100) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `workers`

```sql
CREATE TABLE `workers` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `code` varchar(20) NOT NULL,
  `full_name` varchar(100) NOT NULL,
  `phone` varchar(20) DEFAULT NULL,
  `trade` varchar(50) DEFAULT NULL,
  `team_id` int(11) DEFAULT NULL,
  `status` varchar(20) NOT NULL,
  `consent_at` datetime(6) DEFAULT NULL,
  `consent_by` int(11) DEFAULT NULL,
  `created_at` datetime(6) NOT NULL,
  `ngay_vao_lam` date DEFAULT NULL,
  `ngay_nghi_viec` date DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `code` (`code`),
  KEY `team_id` (`team_id`),
  KEY `consent_by` (`consent_by`),
  CONSTRAINT `1` FOREIGN KEY (`team_id`) REFERENCES `teams` (`id`),
  CONSTRAINT `2` FOREIGN KEY (`consent_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `face_samples`

```sql
CREATE TABLE `face_samples` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `worker_id` int(11) NOT NULL,
  `embedding` blob NOT NULL,
  `quality` float NOT NULL,
  `thumb_path` varchar(255) NOT NULL,
  `source` varchar(10) NOT NULL,
  `created_at` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_face_samples_worker_id` (`worker_id`),
  CONSTRAINT `1` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=15 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `gates`

```sql
CREATE TABLE `gates` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `camera_source` varchar(500) NOT NULL,
  `zone` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL CHECK (json_valid(`zone`)),
  `required_ppe` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin DEFAULT NULL CHECK (json_valid(`required_ppe`)),
  `rotate` int(11) NOT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `ppe_checks`

```sql
CREATE TABLE `ppe_checks` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `gate_id` int(11) DEFAULT NULL,
  `worker_id` int(11) DEFAULT NULL,
  `checked_at` datetime(6) NOT NULL,
  `face_status` varchar(20) NOT NULL,
  `face_score` float DEFAULT NULL,
  `result` varchar(20) NOT NULL,
  `missing` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL CHECK (json_valid(`missing`)),
  `presence_ratio` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL CHECK (json_valid(`presence_ratio`)),
  `reason` varchar(30) DEFAULT NULL,
  `duration_ms` float DEFAULT NULL,
  `direction` varchar(5) DEFAULT NULL,
  `action` varchar(20) NOT NULL,
  `action_reason` varchar(30) DEFAULT NULL,
  `image_path` varchar(255) DEFAULT NULL,
  `review_status` varchar(20) DEFAULT NULL,
  `detail` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL CHECK (json_valid(`detail`)),
  PRIMARY KEY (`id`),
  KEY `gate_id` (`gate_id`),
  KEY `ix_ppe_checks_checked_at` (`checked_at`),
  KEY `ix_ppe_checks_worker_id` (`worker_id`),
  CONSTRAINT `1` FOREIGN KEY (`gate_id`) REFERENCES `gates` (`id`),
  CONSTRAINT `2` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=159 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `shifts`

```sql
CREATE TABLE `shifts` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `name` varchar(50) NOT NULL,
  `start_time` time NOT NULL,
  `end_time` time NOT NULL,
  `break_start` time NOT NULL,
  `break_minutes` int(11) NOT NULL,
  `grace_minutes` int(11) NOT NULL,
  `early_checkin_minutes` int(11) NOT NULL,
  `phut_chong_trung` int(11) NOT NULL,
  `is_overnight` tinyint(1) NOT NULL,
  `is_overtime` tinyint(1) NOT NULL,
  `ngay_nghi_tuan` varchar(60) DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=2 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `attendance`

```sql
CREATE TABLE `attendance` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `worker_id` int(11) NOT NULL,
  `work_date` date NOT NULL,
  `shift_id` int(11) NOT NULL,
  `check_in` datetime(6) DEFAULT NULL,
  `check_out` datetime(6) DEFAULT NULL,
  `ppe_check_id` int(11) DEFAULT NULL,
  `late_minutes` int(11) NOT NULL,
  `early_leave_minutes` int(11) NOT NULL,
  `worked_minutes` int(11) NOT NULL,
  `so_lan_ra_ngoai` int(11) NOT NULL,
  `phut_ra_ngoai` int(11) NOT NULL,
  `phut_cong_tac` int(11) NOT NULL,
  `da_xac_nhan_khong_phep` tinyint(1) NOT NULL,
  `ca_bat_dau` time DEFAULT NULL,
  `ca_ket_thuc` time DEFAULT NULL,
  `ca_nghi_tu` time DEFAULT NULL,
  `ca_nghi_phut` int(11) DEFAULT NULL,
  `ca_an_han` int(11) DEFAULT NULL,
  `ca_vao_som` int(11) DEFAULT NULL,
  `status` varchar(20) NOT NULL,
  `note` text DEFAULT NULL,
  `updated_by` int(11) DEFAULT NULL,
  `updated_at` datetime(6) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_attendance_worker_ngay_ca` (`worker_id`,`work_date`,`shift_id`),
  KEY `shift_id` (`shift_id`),
  KEY `ppe_check_id` (`ppe_check_id`),
  KEY `updated_by` (`updated_by`),
  KEY `ix_attendance_worker_id` (`worker_id`),
  KEY `ix_attendance_work_date` (`work_date`),
  CONSTRAINT `1` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `2` FOREIGN KEY (`shift_id`) REFERENCES `shifts` (`id`),
  CONSTRAINT `3` FOREIGN KEY (`ppe_check_id`) REFERENCES `ppe_checks` (`id`) ON DELETE SET NULL,
  CONSTRAINT `4` FOREIGN KEY (`updated_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `attendance_segments`

```sql
CREATE TABLE `attendance_segments` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `attendance_id` int(11) NOT NULL,
  `worker_id` int(11) NOT NULL,
  `vao_at` datetime(6) NOT NULL,
  `ra_at` datetime(6) DEFAULT NULL,
  `vao_check_id` int(11) DEFAULT NULL,
  `ra_check_id` int(11) DEFAULT NULL,
  `nguon_vao` varchar(10) NOT NULL,
  `nguon_ra` varchar(10) DEFAULT NULL,
  `trang_thai` varchar(15) NOT NULL,
  `ghi_chu` text DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `vao_check_id` (`vao_check_id`),
  KEY `ra_check_id` (`ra_check_id`),
  KEY `ix_attendance_segments_attendance_id` (`attendance_id`),
  KEY `ix_attendance_segments_worker_id` (`worker_id`),
  KEY `ix_attendance_segments_trang_thai` (`trang_thai`),
  CONSTRAINT `1` FOREIGN KEY (`attendance_id`) REFERENCES `attendance` (`id`) ON DELETE CASCADE,
  CONSTRAINT `2` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `3` FOREIGN KEY (`vao_check_id`) REFERENCES `ppe_checks` (`id`) ON DELETE SET NULL,
  CONSTRAINT `4` FOREIGN KEY (`ra_check_id`) REFERENCES `ppe_checks` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `phep`

```sql
CREATE TABLE `phep` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `worker_id` int(11) NOT NULL,
  `ngay` date NOT NULL,
  `loai` varchar(25) NOT NULL,
  `tu_gio` time DEFAULT NULL,
  `den_gio` time DEFAULT NULL,
  `tinh_cong` tinyint(1) NOT NULL,
  `ly_do` text NOT NULL,
  `trang_thai` varchar(10) NOT NULL,
  `nguoi_tao` int(11) DEFAULT NULL,
  `thoi_diem_tao` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `nguoi_tao` (`nguoi_tao`),
  KEY `ix_phep_ngay` (`ngay`),
  KEY `ix_phep_worker_id` (`worker_id`),
  CONSTRAINT `1` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `2` FOREIGN KEY (`nguoi_tao`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=6 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

### `nhat_ky_cham_cong`

```sql
CREATE TABLE `nhat_ky_cham_cong` (
  `id` int(11) NOT NULL AUTO_INCREMENT,
  `worker_id` int(11) NOT NULL,
  `ngay` date NOT NULL,
  `attendance_id` int(11) DEFAULT NULL,
  `segment_id` int(11) DEFAULT NULL,
  `phep_id` int(11) DEFAULT NULL,
  `hanh_dong` varchar(25) NOT NULL,
  `gia_tri_cu` varchar(200) DEFAULT NULL,
  `gia_tri_moi` varchar(200) DEFAULT NULL,
  `ly_do` text DEFAULT NULL,
  `user_id` int(11) DEFAULT NULL,
  `thoi_diem` datetime(6) NOT NULL,
  PRIMARY KEY (`id`),
  KEY `segment_id` (`segment_id`),
  KEY `phep_id` (`phep_id`),
  KEY `user_id` (`user_id`),
  KEY `ix_nhat_ky_cham_cong_worker_id` (`worker_id`),
  KEY `ix_nhat_ky_cham_cong_attendance_id` (`attendance_id`),
  CONSTRAINT `1` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE,
  CONSTRAINT `2` FOREIGN KEY (`attendance_id`) REFERENCES `attendance` (`id`) ON DELETE SET NULL,
  CONSTRAINT `3` FOREIGN KEY (`segment_id`) REFERENCES `attendance_segments` (`id`) ON DELETE SET NULL,
  CONSTRAINT `4` FOREIGN KEY (`phep_id`) REFERENCES `phep` (`id`) ON DELETE SET NULL,
  CONSTRAINT `5` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
```

## 7. Bảng vi phạm, biên bản, thông báo (DA5, DA6)

- **Nguồn:** `SHOW CREATE TABLE` ngày 2027-01-02 trên một CSDL thử của MariaDB `12.2.2`, tạo bằng `alembic upgrade head` (phiên bản `0006_xu_ly_vi_pham`). Không đọc CSDL `safegate`.
- Định nghĩa: `app/models.py`. Migration: `0005_giam_sat` (camera, vi phạm), `0006_xu_ly_vi_pham` (biên bản, thông báo, các cột xác minh), xem `migrations/README.md`.
- Mọi khoá ngoại ở đây đều được rỗng.

```mermaid
erDiagram
    camera_giam_sat |o--o{ su_kien_vi_pham : "camera_id"
    workers |o--o{ su_kien_vi_pham : "worker_id, nguoi_ai_doan"
    users |o--o{ su_kien_vi_pham : "nguoi_ghi, nguoi_xac_minh"
    bien_ban |o--o{ su_kien_vi_pham : "bien_ban_id"
    workers |o--o{ bien_ban : "worker_id"
    users |o--o{ bien_ban : "nguoi_lap"
    users |o--o{ thong_bao : "user_id"
    su_kien_vi_pham |o--o{ thong_bao : "su_kien_id"
    bien_ban |o--o{ thong_bao : "bien_ban_id"
```

| Bảng | Cột | Tham chiếu | Khi xoá dòng cha |
|---|---|---|---|
| `su_kien_vi_pham` | `camera_id` | `camera_giam_sat.id` | RESTRICT |
| `su_kien_vi_pham` | `worker_id`, `nguoi_ai_doan` | `workers.id` | SET NULL |
| `su_kien_vi_pham` | `nguoi_ghi`, `nguoi_xac_minh` | `users.id` | RESTRICT |
| `su_kien_vi_pham` | `bien_ban_id` | `bien_ban.id` | RESTRICT |
| `bien_ban` | `worker_id` | `workers.id` | SET NULL |
| `bien_ban` | `nguoi_lap` | `users.id` | RESTRICT |
| `thong_bao` | `user_id` | `users.id` | RESTRICT |
| `thong_bao` | `su_kien_id` | `su_kien_vi_pham.id` | CASCADE |
| `thong_bao` | `bien_ban_id` | `bien_ban.id` | CASCADE |

Ràng buộc có ý nghĩa nghiệp vụ:

- `su_kien_vi_pham.khoa` là UNIQUE (`uq_su_kien_vi_pham_khoa`): ghi lại sau khi mất kết nối CSDL không tạo dòng trùng.
- `bien_ban.so` là UNIQUE (`uq_bien_ban_so`): hai người chốt cùng lúc không thể trùng số.
- Một biên bản gồm nhiều vi phạm: nối bằng `su_kien_vi_pham.bien_ban_id`, không có bảng trung gian, nên một vi phạm chỉ nằm trong một biên bản.

### `camera_giam_sat`

Camera giám sát. Cột cấu hình để rỗng thì lấy theo `.env` hoặc `settings.yaml`.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `ten` | `varchar(50)` | NOT NULL | Tên camera. |
| `nguon` | `varchar(500)` |  | Số webcam, tệp video hoặc URL không có mật khẩu. `GIAM_SAT_SOURCE` trong `.env` luôn được ưu tiên. |
| `xoay` | `int(11)` |  | Góc xoay. NULL = 0. |
| `vung` | `longtext` (JSON) |  | Vùng giám sát. NULL = `giam_sat.vung`. |
| `do_bat_buoc` | `longtext` (JSON) |  | Đồ bảo hộ bắt buộc. NULL = `ppe.required`. |
| `bat` | `tinyint(1)` |  | 0 = tắt riêng camera này. |

### `su_kien_vi_pham`

Một vi phạm do camera thấy hoặc do người ghi; gồm cả lời nhắc chưa chấm công.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Số của vi phạm, dùng trên giao diện. |
| `khoa` | `varchar(32)` | UNIQUE, NOT NULL | Chuỗi ngẫu nhiên sinh lúc mở sự kiện. |
| `camera_id` | `int(11)` | FK | Camera. NULL khi ghi bằng tay. |
| `loai` | `varchar(20)` | NOT NULL | `thieu_bao_ho`, `nguoi_la`, `ghi_tay`; `chua_cham_cong` là lời nhắc, không phải vi phạm. |
| `loai_ghi_tay` | `varchar(20)` |  | Một trong 7 loại ghi bằng tay (`04_NGHIEP_VU.md` mục 8.3). |
| `mo_ta` | `text` |  | Mô tả của người ghi. |
| `nguoi_ghi` | `int(11)` | FK | Người ghi bằng tay. |
| `worker_id` | `int(11)` | FK, chỉ mục | Công nhân vi phạm. NULL = chưa rõ danh tính hoặc người lạ. |
| `danh_tinh` | `varchar(15)` | NOT NULL | `da_xac_dinh` hoặc `chua_ro`. |
| `diem` | `float` |  | Điểm so khớp khuôn mặt của camera. |
| `nguoi_ai_doan` | `int(11)` | FK | Người camera nhận ra lúc đầu, giữ lại khi người xác minh sửa người. |
| `mon_thieu` | `longtext` (JSON) | NOT NULL | Danh sách món thiếu: `hardhat`, `vest`. |
| `bat_dau_luc` | `datetime(6)` | NOT NULL, chỉ mục | Lúc bắt đầu (UTC). |
| `ket_thuc_luc` | `datetime(6)` |  | Lúc kết thúc (UTC). NULL = đang diễn ra. |
| `anh`, `clip` | `varchar(255)` |  | Đường dẫn tương đối trong `data/giam_sat/`. NULL = chưa ghi xong, không có, hoặc đã xoá vì quá hạn. |
| `trang_thai` | `varchar(20)` | NOT NULL, chỉ mục | `cho_xac_minh`, `dung`, `bao_nham`. |
| `nguoi_xac_minh` | `int(11)` | FK | Người xác minh. |
| `xac_minh_luc` | `datetime(6)` |  | Lúc xác minh (UTC). |
| `ly_do_xac_minh` | `text` |  | Lý do báo nhầm, hoặc lý do mở lại. |
| `bien_ban_id` | `int(11)` | FK | Biên bản đang chứa vi phạm này. |
| `chi_tiet` | `longtext` (JSON) | NOT NULL | Thời gian từng món, các lần lặp, lý do kết thúc. |
| `tao_luc` | `datetime(6)` | NOT NULL | Lúc lưu (UTC). |

### `bien_ban`

Biên bản nhắc nhở cho một người. Bản nháp thì `so`, `lan_thu`, `muc_xu_ly`, `thong_tin` còn rỗng; lúc chốt đặt một lần rồi giữ cố định.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `so` | `varchar(20)` | UNIQUE | Số biên bản, ví dụ `BB-2026-0001`. |
| `worker_id` | `int(11)` | FK, chỉ mục | Người vi phạm. |
| `vi_pham_luc` | `datetime(6)` | NOT NULL | Lúc bắt đầu của vi phạm mới nhất trong biên bản (UTC), dùng để đếm lần thứ. |
| `lan_thu` | `int(11)` |  | Lần thứ mấy. |
| `muc_xu_ly` | `varchar(20)` |  | `nhac_nho`, `bao_to_truong`, `de_xuat_xu_ly`. |
| `noi_dung` | `text` |  | Nội dung nhắc nhở. |
| `y_kien_nguoi_lao_dong` | `text` |  | Ý kiến của người lao động. |
| `nguoi_chung_kien` | `varchar(200)` |  | Người chứng kiến. |
| `trang_thai` | `varchar(10)` | NOT NULL, chỉ mục | `nhap`, `cho_ky`, `da_ky`, `huy`. |
| `ly_do_huy` | `text` |  | Lý do huỷ. |
| `nguoi_lap` | `int(11)` | FK | Người lập. |
| `tao_luc`, `chot_luc`, `ky_luc` | `datetime(6)` | `tao_luc` NOT NULL | Lúc lập, lúc chốt, lúc nhận bản đã ký (UTC). |
| `thong_tin` | `longtext` (JSON) |  | Mã, tên, tổ, nhà thầu, danh sách vi phạm như lúc chốt. |
| `anh` | `longtext` (JSON) | NOT NULL | Ảnh chép từ vi phạm: `[{"vi_pham": id, "tep": đường dẫn}]`. |
| `pdf`, `ban_ky` | `varchar(255)` |  | Đường dẫn tương đối trong `data/bien_ban/`. |

### `thong_bao`

Mỗi dòng là một thông báo cho một người nhận. Dòng kênh `zalo` cũng là hàng chờ gửi.

| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |
|---|---|---|---|
| `id` | `int(11)` | PK, AUTO_INCREMENT | Khoá chính. |
| `kenh` | `varchar(5)` | NOT NULL | `web` hoặc `zalo`. |
| `user_id` | `int(11)` | FK, chỉ mục | Người nhận trên web. |
| `chat_id` | `varchar(50)` |  | Nơi nhận tin Zalo. |
| `loai` | `varchar(30)` | NOT NULL | `vi_pham`, `chua_ro` (lúc báo chưa rõ tên hoặc là người lạ), `bien_ban`. |
| `tieu_de` | `varchar(200)` | NOT NULL | Dòng đầu. |
| `noi_dung` | `text` |  | Chữ của biên bản, giữ như lúc chốt. Vi phạm: NULL, chữ lấy từ vi phạm lúc đọc. |
| `duong_dan` | `varchar(255)` |  | Trang mở khi bấm. |
| `su_kien_id`, `bien_ban_id` | `int(11)` | FK | Vi phạm hoặc biên bản được báo. |
| `trang_thai` | `varchar(10)` | NOT NULL, chỉ mục | Web: `chua_doc`, `da_doc`. Zalo: `cho_gui`, `da_gui`, `loi`. Cả hai: `bo` (không cần báo nữa). |
| `so_lan_thu` | `int(11)` | NOT NULL | Số lần đã thử gửi Zalo. |
| `thu_lai_luc` | `datetime(6)` |  | Từ lúc này mới gửi (UTC). |
| `loi_cuoi` | `text` |  | Lỗi lần gửi gần nhất, không có token và chat id. |
| `tao_luc`, `xong_luc` | `datetime(6)` | `tao_luc` NOT NULL | Lúc tạo; lúc đã đọc, đã gửi hoặc thôi không gửi (UTC). |

### `users`, cột liên quan DA6

`zalo_chat_id` `varchar(50)`, được rỗng: nơi nhận tin biên bản của tổ trưởng, ban chỉ huy. Không phải số điện thoại.

### Tệp của vi phạm và biên bản

| Thư mục | Nội dung | Thời hạn |
|---|---|---|
| `data/giam_sat/<ngày>/` | Ảnh, clip minh chứng; ảnh của vi phạm ghi bằng tay | Tự xoá sau `giam_sat.luu_anh_ngay` = 90 ngày |
| `data/bien_ban/<id biên bản>/` | PDF, bản đã ký, ảnh chép từ vi phạm | Không tự xoá. `scripts/sao_luu_csdl.py` chỉ sao lưu CSDL, nên phải chép thêm thư mục này |
