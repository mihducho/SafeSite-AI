# Hạn chế và hướng phát triển

Ghi theo code và kết quả chạy thật đến 03/11/2026. Nguồn: kết quả đánh giá ở `06_THUC_NGHIEM.md`, ghi chú của `scripts/kich_ban_cham_cong.py`, mục 18 của `LOGIC_CHAM_CONG.md`, đọc code.

## 1. Việc trong kế hoạch TTTN chưa xong

Giai đoạn F4 theo `DE_TAI.md` mục 12 chưa hoàn thành:

| Việc | Hiện trạng |
|---|---|
| Quay bộ `cong_gia_v2` | **Không làm**, theo quyết định ngày 02/11/2026; dùng `cong_gia_v1` thay thế |
| Chạy `evaluate_faces.py`, chọn ngưỡng | Đã chạy trên `cong_gia_v1` với 2 người; giữ ngưỡng 0,40 |
| `docs/ket_qua_danh_gia_khuon_mat.md` | Không có tệp này; kết quả ghi ở `06_THUC_NGHIEM.md` mục 4 |
| Đánh giá nhận diện trên `cong_gia_v1` bằng ảnh đăng ký riêng | Đã làm 02/11/2026: 34/34 đúng, người lạ giả lập bị nhận nhầm 0/34 |
| Đo thời gian thực tế theo mục 11.4 | Đã đo 02/11/2026, 12 lượt: trung bình 1829,1 ms (`06_THUC_NGHIEM.md` mục 6) |

## 2. Nhận diện khuôn mặt

| Hạn chế | Căn cứ |
|---|---|
| **Số liệu nhận diện chỉ từ 2 người.** 34/34 đúng và người lạ bị nhận nhầm 0/34 không đại diện cho nhiều người; người lạ là giả lập bằng cách bỏ đăng ký một người. Không quay bộ v2 với 5–8 người. | `06_THUC_NGHIEM.md` mục 4, 5 |
| **Ngưỡng 0,40 chưa kiểm chứng với nhiều người.** Trên 2 người, 0,40 nằm giữa khoảng trống điểm (khác người cao nhất 0,350; cùng người thấp nhất 0,432), nhưng chỉ cách điểm thấp nhất 0,032. | `06_THUC_NGHIEM.md` mục 4.3, 4.4 |
| **Điểm thật sát ngưỡng.** Lượt thật ngày 31/10 đạt 0,43–0,44; ảnh hoặc góc mặt thay đổi có thể thành không nhận ra. | CSDL thật |
| **Chưa chống giả mạo.** Không có kiểm tra người thật. Quy tắc mặt phải nằm trong vùng đầu chỉ chặn ảnh giơ ở ngang ngực; ảnh in đặt đúng chỗ đầu thì chưa phân biệt được. | `src/face/analyze.py`, không có code liveness |
| **Mặt đội mũ che, khẩu trang:** chưa đánh giá riêng. | Chưa có dữ liệu |

## 3. Kiểm tra bảo hộ

| Hạn chế | Căn cứ |
|---|---|
| **Nón lá:** 1/3 đúng. `non_la_01` ra `DAT`, tức bỏ lọt vi phạm. | Đánh giá 02/11/2026 |
| **Hai người đứng trước–sau:** 3/3 ở 6,5 khung/giây, 2/3 ở 11,7 khung/giây (`hai_nguoi_dungsau_03` ra `KHONG_DAT`). Kết quả phụ thuộc số khung xét được. | Đánh giá 02/11/2026 |
| Đánh giá chỉ trên 43 video của 2 người, cùng bối cảnh trong nhà. Chưa thử ở công trường thật. | `06_THUC_NGHIEM.md` |
| `imgsz` 960 kém hơn hẳn (12/43) vì mô hình tách một người thành hai khung; đã chốt 640. | Đánh giá 21/10/2026 |
| Mô hình không train lại trong giai đoạn nước rút. Trên tập test: mAP50 0,833, recall 0,752. | `ket_qua_goc/ket_qua_model_ppe.md` |
| Trên CPU, chạy đủ 3 mô hình chỉ xử lý 5–11 khung mỗi lượt (trung bình 8,6), ít hơn 18 khung trong kết quả 38/43. | Lượt thật 31/10/2026 |
| **Nhạy với vị trí đứng.** Đứng gần hơn khuyến nghị (mặt rộng trên 130 px) thì nhiều khung không hợp lệ, có lượt báo `KHONG_CO_NGUOI` dù có người. Phiên đo camera: 4/13 lượt `KHONG_CO_NGUOI`. Tỷ lệ khung hợp lệ giảm từ khoảng 75% xuống 19% khi mặt rộng trên 160 px. Chưa xác nhận nguyên nhân cho từng lượt. | `06_THUC_NGHIEM.md` mục 6.1 |
| CPU gần hết công suất trong lúc kiểm tra (cả máy 93%, tiến trình 69,4%). Đủ cho một cổng, chưa thử chạy nhiều cổng. | `06_THUC_NGHIEM.md` mục 6.1 |

## 4. Chấm công

| Hạn chế | Cách biểu hiện | Căn cứ |
|---|---|---|
| Hướng vào, ra suy từ việc có phiên mở. Quên quét một lần thì các lượt sau trong ngày bị đảo. | 07:00 vào, không quét lúc ra; lượt quay về 09:00 thành RA | `cham_cong_tu_dong` |
| Lượt lúc 17:00 của người chưa có phiên vẫn được ghi VÀO (17:00 còn trong khung vào), phiên này không bao giờ đóng, ngày thành Thiếu giờ ra. | Ghi chú kịch bản 5 | `kich_ban_cham_cong.py` |
| Đi ngang camera sau khi đã chấm tay giờ ra sẽ mở thêm phiên mới, ngày thành Thiếu giờ ra. | Ghi chú kịch bản 25 | `kich_ban_cham_cong.py` |
| Không có tăng ca: thời gian ở lại sau giờ ca không được ghi nhận. | Ra 19:30 vẫn chỉ tính 540 phút; ghi chú kịch bản 8 | Test T8 |
| Về sớm vẫn có ngày công = 1 dù chỉ làm 11 phút; công quy đổi 0,02 mới phản ánh đúng. | Ghi chú kịch bản 30 | Quy tắc Q10 |
| Quay lại trong khoảng chống trùng (mặc định 10 phút) thì lượt vào bị bỏ qua. | `bo_qua_trung` | Test T12 |
| Không có ngày lễ. 02/09 tính như ngày thường, nên cả công trường nghỉ lễ thì mỗi người có một mục Vắng chưa có phép. | Ghi chú kịch bản 21 | `LOGIC_CHAM_CONG.md` mục 11 |
| Báo nhầm chưa có tác dụng: chỉ lưu `review_status`, không đổi công. | Q17 | `LOGIC_CHAM_CONG.md` |
| Sửa ca chưa có lựa chọn "áp dụng từ ngày mai": sửa là tính lại hôm nay ngay. | Q19 | `sua_ca` |
| Một ca, không qua đêm. `is_overnight`, `is_overtime` có cột nhưng chưa dùng. | `sua_ca` từ chối kết thúc ≤ bắt đầu | `app/services/cham_cong.py` |
| Không có loại phép cho ra ngoài việc riêng: chỉ ghi nhận thời gian ra ngoài và trừ công quy đổi. | Bốn loại phép cố định | `tinh_cong.py` |
| Ra ngoài không phép không vào Việc cần xử lý. | Chỉ hiện ở cột Ra ngoài | `viec_can_xu_ly` |
| Ngày vắng cũ hơn `vang_xet_toi_da_ngay` không còn vào Việc cần xử lý. | Quá 31 ngày chỉ còn thấy ở bảng công | Test V10 |
| Trang Việc cần xử lý không phân trang. | Giả lập 20 công nhân × 31 ngày hiện 340 dòng; có ô lọc theo loại, chưa lọc theo người | `TodoPage`, `05_KIEM_THU.md` mục 6 |
| Đọc nhật ký xác nhận vắng phải quét bảng: hai cột `hanh_dong`, `ngay` chưa có chỉ mục. Chưa thêm vì không đổi cấu trúc CSDL. | Bảng còn nhỏ, chưa thấy chậm; số đo ở `05_KIEM_THU.md` mục 6 | `app/models.py` |

Số thứ tự kịch bản xem `ket_qua_goc/kich_ban_cham_cong_ket_qua.txt`.

## 5. Hệ thống và bảo mật

| Hạn chế | Căn cứ |
|---|---|
| Chỉ một vai trò `admin`, không phân quyền; `users.role` không được kiểm tra. | `03_API_VA_GIAO_DIEN.md` mục 6 |
| Không đổi mật khẩu trên web. Phải sửa `.env` rồi chạy `scripts/seed_demo.py`. | `scripts/seed_demo.py` |
| Không có HTTPS. Chạy trên `127.0.0.1:8000`. URL camera DroidCam là HTTP trên Wi-Fi nội bộ. | `web.bat` |
| Ảnh nền trang đăng nhập tải từ `images.unsplash.com`. Không có Internet thì mất ảnh nền, chỉ còn nền tối; vẫn đăng nhập được. Đây là chỗ duy nhất giao diện lấy tài nguyên từ Internet. | `frontend/src/styles/global.css` |
| Giọng đọc ở cổng ưu tiên giọng tiếng Việt có sẵn trong máy. Nếu chỉ có giọng trực tuyến mà mất mạng, hoặc không có giọng tiếng Việt, thì phát tiếng bíp thay cho câu đọc. | `frontend/src/pages/GateScreen.jsx` |
| Một cổng duy nhất: `GateService` đọc cổng có id nhỏ nhất. | `app/gate_service.py` |
| Không tự xoá ảnh quá hạn. Ảnh lượt và ảnh mẫu lưu dạng JPEG không mã hoá trong `data/`. | `app/services/luot.py` |
| Vector khuôn mặt lưu dạng `BLOB` không mã hoá. | `app/models.py` |
| Chưa dùng công cụ migration; đổi cấu trúc CSDL phải `ALTER TABLE` tay hoặc `seed_demo.py --reset`. | `app/main.py`, `Database.cot_con_thieu` |
| Mất mạng tới camera thì không có lượt, cán bộ phải chấm tay. Không có lưu tạm offline. | `DE_TAI.md` mục 9.3 |
| Một tiến trình chứa cả web và AI; lỗi nặng của tiến trình ảnh hưởng cả hai. | Mục 1 của `01_TONG_QUAN_HE_THONG.md` |

## 6. Kiểm thử

| Hạn chế | Căn cứ |
|---|---|
| Giao diện chỉ có 1 kịch bản Playwright, đọc dữ liệu, không thao tác chi tiết. Kịch bản này báo lỗi khi camera chưa kết nối vì `/api/cong/anh-hien-tai` trả 503 (`Chưa có hình từ camera cổng`). | `frontend/tests/giao_dien.spec.js` |
| Phần lớn test AI dùng box và vector giả. | `tests/fakes.py` |
| Giao diện cũ `/cu` giữ làm dự phòng, không có trang Việc cần xử lý. | `app/routers/pages.py` |

## 7. Lỗi đã biết khi chạy thử

| Lỗi | Trạng thái |
|---|---|
| Không có test nào đang lỗi: 350/350 trên SQLite và MariaDB, Playwright đạt trên máy chủ demo. | 02–03/11/2026 |
| Trong lúc dùng thử, các tham số ca của CSDL thật đang bị đổi (nghỉ 120 phút, chống trùng 3 phút). | Không phải lỗi; cần đặt lại trước khi demo nếu muốn dùng ca mặc định |

## 8. Để dành cho đồ án

Lấy danh sách từ `DE_TAI.md` mục 9.2; cột hiện trạng đối chiếu với code ngày 02/11/2026. **Tất cả đều chưa có code.**

| Việc | Hiện trạng trong code |
|---|---|
| Phân quyền cán bộ an toàn, tổ trưởng | Có cột `users.role`, chưa dùng |
| Nhiều ca, phân ca, ca qua đêm, tăng ca | Có cột `is_overnight`, `is_overtime`, chưa dùng; `sua_ca` chặn ca qua đêm |
| Nhiều cổng | Bảng `gates` có thể nhiều dòng, nhưng ứng dụng chỉ đọc dòng đầu |
| Tự xoá ảnh quá hạn | Chưa có |
| Chống giả mạo khuôn mặt (ví dụ MiniFASNet) | Chưa có |
| Train thêm cho nón lá, áo cam | Chưa có. Áo cam hiện đạt 2/2 trên `cong_gia_v1` |
| So sánh SFace với ArcFace | Chưa có |
| Thông báo Zalo, Telegram | Chưa có |
| Tách dịch vụ AI riêng, Docker | Chưa có. Code đã tách `src/` (AI) và `app/` (backend) |
| Đợt 2 của chấm công: báo nhầm có tác dụng (Q17), ngày lễ (Q18), sửa ca từ ngày mai (Q19), Excel có màu đầy đủ (Q20) | Chưa làm, ghi ở `LOGIC_CHAM_CONG.md` |
