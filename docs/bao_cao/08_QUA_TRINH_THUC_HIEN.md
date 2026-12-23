# Quá trình thực hiện

Tóm tắt từ `git log` nhánh `main` ngày 03/11/2026. Lệnh: `git log --reverse --date=format:"%Y-%m-%d %H:%M" --format="%h|%ad|%s"` và phần thân commit. Số test lấy từ thân commit, chỉ ghi khi commit có nêu. Tổng 36 commit, chưa tính commit chứa chính bộ tài liệu này.

| Giai đoạn | Ngày | Commit | Làm gì | Kết quả |
|---|---|---|---|---|
| Khởi tạo, đề tài trước | 15–16/09/2026 | `655a208`, `fda8b85` | Khởi tạo cấu trúc dự án LostLens, phát hiện và tracking cơ bản. | Hướng này đã bỏ. |
| Đổi hướng SafeSite AI | 05–16/10/2026 | `52b4c87`, `7a9a353`, `1a459e4`, `790d6fc`, `d1e9342` | Đổi sang giám sát an toàn: kiểm tra PPE theo vùng đầu, thân; train YOLO11s trên Colab; sửa lỗi báo nhầm trên video công trường. | Có model `ppe_s`. |
| 1a | 17/10/2026 | `ec32df5` | Dọn code hướng cũ, tạo tệp cấu hình chung, tra lớp theo tên, ghim phiên bản thư viện. | 33 test OK (theo `requirements.txt`). |
| 1b | 17–20/10/2026 | `873a358`, `fafc7da`, `3239b45` | `evaluate_frames` (thuật toán tại cổng), luồng đọc camera, `check()`, vùng tỷ lệ 0–1, xoay hình, xử lý box gộp nhiều người, ngưỡng `NHIEU_NGUOI`. | 62, rồi 90, rồi 118 test OK theo từng commit. Chạy được với webcam và camera điện thoại. |
| Đánh giá v1 (Giai đoạn 2 rút gọn) | 23/10/2026 (chạy đánh giá 21/10) | `c4718da` | Script tạo đáp án, đánh giá trên video, kết quả bộ `cong_gia_v1`. | 153 test OK. 38/43 đúng, precision vi phạm 100%, recall 90,9%. |
| `DE_TAI` v2 | 29/10/2026 | `8124b88` | Đổi đề tài sang chấm công bằng khuôn mặt kết hợp kiểm tra bảo hộ tại cổng. | Có kế hoạch F1–F4. |
| F1 | 29/10/2026 | `73107d0` | Nhận diện khuôn mặt (YuNet, SFace), máy trạng thái, vòng lặp cổng, luật `nhieu_mat`. | Thêm luật đưa `cong_gia_v1` lên 40/43. |
| F2 | 29/10/2026 | `3352ac0` | Backend FastAPI, CSDL, chấm công, đăng ký mặt, WebSocket. | 253 test OK. |
| F3 | 29/10/2026 | `f4d79fe`, `68f520e`, `22538d9`, `0d2a191` | Giao diện web Jinja2, chuyển CSDL sang MariaDB, tính giờ nghỉ trưa, camera DroidCam tự kết nối lại, cấu hình cổng, tắt ngay khi Ctrl+C, dọn code. | 268 (`f4d79fe`), 277 (`68f520e`), 274 test OK (`0d2a191`, chuyển bớt 4 test của code cũ). |
| F4 | 02/11/2026 | Commit sau `60e0711` | Đo thực tế với camera điện thoại; đánh giá nhận diện A, B trên `cong_gia_v1`. Không quay `cong_gia_v2`, theo quyết định của người làm đề tài. | 34/34 đúng, người lạ giả lập bị nhận nhầm 0/34, thời gian 1829,1 ms. Xem `06_THUC_NGHIEM.md`. |
| Giao diện React | 30/10/2026 | `b2e5474` | Giao diện chính React nối dữ liệu thật; giao diện Jinja2 chuyển sang `/cu`. | 279 test OK, Playwright đạt. |
| Giao diện v2 | 30/10/2026 | `fb7ace0`, `17777c1`, `e5487d2`, `7b3c1ff` | Làm lại trình bày: nền sáng, màu trạng thái thống nhất, màn hình cổng tối, loa luôn bật, `cong.bat` mở Edge kiosk. Gộp nhánh `giao-dien-v2`. | Đã gộp. |
| Tài liệu logic chấm công | 30/10/2026 | `7f5d983`, `4f4697f` | `docs/LOGIC_CHAM_CONG.md` viết theo code và script kịch bản, không sửa logic. | Có script kịch bản. |
| Chấm công v2 | 30/10/2026 | `a31f230`, `3968c9e`, `bd95952`, `089bb37` | Phiên vào–ra, chống trùng 2 chiều, thiếu giờ ra lưu CSDL, chấm tay theo phiên + nhật ký, Việc cần xử lý, chép giờ ca vào dòng công. Gộp nhánh `logic-v2`. | 41 test nghiệm thu T1–T25, P1–P7, API. 320–322 test OK trên SQLite và MariaDB. |
| Giao diện chấm công v2 | 31/10/2026 | `147f117` | Giao diện phiên vào–ra, phép, Việc cần xử lý, màn hình cổng. | Đã gộp. |
| Phép | 30–31/10/2026 | `a31f230` (phép), `3638aac` | Phép về sớm, đi muộn, ra ngoài công việc, nghỉ cả ngày; ô "Có tính công" của đi muộn, về sớm có tác dụng. | Thêm P8, P9. 324 test OK trên SQLite và MariaDB. |
| Chỉnh chữ giao diện | 31/10/2026 | `9b0762f` | Chấm đen và nhãn "Sửa tay" ghi đúng nghĩa có can thiệp thủ công. | Chỉ đổi giao diện, quy tắc backend giữ nguyên. |
| Dọn trước khi bảo vệ | 01/11/2026 | `07944cd`, `84496c0` | Xoá hướng cũ và tài liệu cũ, chỉ giữ tài liệu khớp hệ thống hiện tại. | 324 test OK. |
| Vắng chưa có phép | 02–03/11/2026 | `60e0711` | Thêm loại việc Vắng chưa có phép vào Việc cần xử lý, API xác nhận theo công nhân và ngày, ô lọc và các nút xử lý trên giao diện, kịch bản 36. Không đổi cấu trúc CSDL. | Thêm 20 test (V1–V12). 350 test OK trên SQLite và MariaDB (trước đó 330), Playwright đạt. |
| Bộ tài liệu báo cáo | 02–03/11/2026 | Commit sau `60e0711` | Bộ tài liệu này; script đo trực tiếp `scripts/do_truc_tiep.py` và 6 test; đo với camera điện thoại; điền cột `nguoi` trong tệp đáp án. Không đổi logic hệ thống. | 330 test OK trên SQLite và MariaDB. Từ lúc thấy mặt tới lúc có kết quả: trung bình 1829,1 ms (12 lượt). |

Ghi chú: hai commit `7f5d983`, `4f4697f` cùng nội dung, nằm trên hai nhánh trước khi gộp. Ngày F1–F3 trong git đều là 29/10/2026, sớm hơn lịch dự kiến ở `DE_TAI.md` mục 12.
