# Nghiệp vụ

Câu thông báo chép đúng từ code (`app/services/luot.py`, `cham_cong.py`, `dang_ky_mat.py`, `phep.py`, `app/routers/api.py`, các trang trong `frontend/src`). `{...}` là phần thay bằng giá trị thật.

## 1. Tác nhân

| Tác nhân | Vai trò | Có tài khoản? |
|---|---|---|
| Công nhân | Đứng trước camera ở cổng để vào, ra. | Không |
| Cán bộ quản lý | Quản lý công nhân, đăng ký mặt, xem và sửa bảng công, xử lý phép, cấu hình ca và cổng. | Có. Từ DA2 chia thành 6 vai trò, quyền từng vai trò: `03_API_VA_GIAO_DIEN.md` mục 6 |
| Giám sát an toàn (một trong 6 vai trò) | Xem camera giám sát, xác minh vi phạm, ghi vi phạm bằng tay, lập biên bản nhắc nhở. | Có |
| Hệ thống cổng | Camera, vòng lặp cổng, tác vụ nền đánh dấu thiếu giờ ra. | Không áp dụng |
| Hệ thống giám sát (DA5) | Camera phòng lab, phát hiện thiếu mũ, áo và người lạ, lưu ảnh và clip, gửi thông báo. | Không áp dụng |

## 2. Danh sách use case

"Đã làm" nghĩa là có code, có test hoặc đã chạy trên giao diện. "Mới thiết kế" nghĩa là chỉ có trong kế hoạch `DE_TAI.md` mục 9.2, code chưa có.

| Mã | Use case | Tác nhân | Trạng thái |
|---|---|---|---|
| UC01 | Chấm công tại cổng bằng khuôn mặt (vào, ra) | Công nhân, Hệ thống | Đã làm, đặc tả ở mục 3 |
| UC02 | Kiểm tra trang bị bảo hộ | Công nhân, Hệ thống | Đã làm, đặc tả ở mục 4 |
| UC03 | Đăng ký khuôn mặt, có ghi nhận đồng ý | Cán bộ | Đã làm, đặc tả ở mục 5 |
| UC04 | Xử lý Việc cần xử lý (chấm công thủ công, thêm phép, xác nhận không phép, gồm cả ngày vắng chưa có phép) | Cán bộ | Đã làm, đặc tả ở mục 6 |
| UC05 | Đăng nhập, đăng xuất | Cán bộ | Đã làm |
| UC06 | Quản lý công nhân: tìm kiếm, lọc, thêm, sửa | Cán bộ | Đã làm |
| UC07 | Cho nghỉ việc, đi làm lại | Cán bộ | Đã làm |
| UC08 | Quản lý tổ đội: thêm, sửa | Cán bộ | Đã làm |
| UC09 | Xem màn hình cổng: hình trực tiếp, kết quả, giọng đọc | Công nhân, Cán bộ | Đã làm |
| UC10 | Xem lịch sử lượt kiểm tra có ảnh, lọc | Cán bộ | Đã làm |
| UC11 | Đánh giá lượt Đúng / Báo nhầm | Cán bộ | Đã làm một phần: chỉ lưu `review_status`, chưa tác động tới công |
| UC12 | Xem bảng công ngày, mở rộng xem phiên | Cán bộ | Đã làm |
| UC13 | Xem bảng công tháng, xuất Excel | Cán bộ | Đã làm |
| UC14 | Quản lý phép: thêm, huỷ | Cán bộ | Đã làm |
| UC15 | Xem tổng quan hôm nay | Cán bộ | Đã làm |
| UC16 | Cấu hình ca, ngày nghỉ hằng tuần | Cán bộ | Đã làm (một ca) |
| UC17 | Cấu hình cổng: nguồn camera, xoay, đồ bảo hộ, vẽ vùng | Cán bộ | Đã làm (một cổng) |
| UC18 | Đánh dấu thiếu giờ ra tự động | Hệ thống | Đã làm |
| UC19 | Phân quyền nhiều vai trò (cán bộ an toàn, tổ trưởng) | Cán bộ | Đã làm (DA2): 6 vai trò, `03_API_VA_GIAO_DIEN.md` mục 6 |
| UC20 | Nhiều ca, phân ca, ca qua đêm, tăng ca | Cán bộ | Mới thiết kế |
| UC21 | Nhiều cổng | Cán bộ | Mới thiết kế |
| UC22 | Tự xoá ảnh quá hạn | Hệ thống | Đã làm một phần (DA5): ảnh, clip vi phạm quá 90 ngày. Ảnh lượt ở cổng chưa tự xoá |
| UC23 | Chống giả mạo khuôn mặt | Hệ thống | Đã làm (DA1), mặc định tắt vì chưa đo chính thức |
| UC24 | Thông báo vi phạm, biên bản: chuông trên web và tin Zalo | Hệ thống | Đã làm (DA6), mục 8.5 |
| UC25 | Giám sát phòng lab: phát hiện thiếu mũ, áo và người lạ, lưu ảnh và clip | Hệ thống | Đã làm (DA5), `docs/GIAM_SAT_PHONG_LAB.md` |
| UC26 | Xác minh vi phạm | Giám sát an toàn | Đã làm (DA6), đặc tả ở mục 8.2 |
| UC27 | Ghi vi phạm bằng tay | Giám sát an toàn | Đã làm (DA6), đặc tả ở mục 8.3 |
| UC28 | Lập biên bản nhắc nhở | Giám sát an toàn | Đã làm (DA6), đặc tả ở mục 8.4 |

## 3. UC01: Chấm công tại cổng bằng khuôn mặt

| Mục | Nội dung |
|---|---|
| **Mã** | UC01 |
| **Tên** | Chấm công tại cổng bằng khuôn mặt (vào / ra) |
| **Tác nhân** | Công nhân; Hệ thống cổng |
| **Mô tả** | Công nhân đứng trước camera. Hệ thống nhận diện khuôn mặt, kiểm tra bảo hộ, tự xác định vào hay ra, ghi phiên làm việc, hiện kết quả và đọc thành tiếng. |
| **Tiền điều kiện** | Cổng ở trạng thái `dang_chay`. Có ca trong bảng `shifts`. Công nhân `dang_lam`, đã ghi nhận đồng ý (`consent_at`), có ≥ 3 mẫu khuôn mặt. |
| **Luồng chính: VÀO** | 1. Công nhân đứng vào vùng. Màn hình chờ hiện "Mời đứng vào vị trí, nhìn vào camera".<br>2. Mặt đủ lớn (≥ 50 px) trong vùng ở 3 khung liên tiếp thì bắt đầu lượt; thời điểm của lượt lấy lúc này.<br>3. Màn hình hiện "Đang kiểm tra…", "Mời đứng yên, nhìn thẳng camera".<br>4. Trong 1,5 giây: mỗi khung chạy YOLO, YuNet, SFace.<br>5. So khớp, nhận ra công nhân.<br>6. Ngày đó công nhân không có phiên đang mở nên hướng là **vào**.<br>7. Thời điểm trong khung `[bắt đầu ca − cho vào sớm, kết thúc ca]`, kết quả `DAT`: mở phiên `mo`, nguồn `tu_dong`.<br>8. Màn hình xanh, đọc: `Xin chào {tên}. Đã ghi giờ vào {HH:MM}`. |
| **Luồng chính: VÀO LẠI** | Như trên nhưng ngày đó đã có phiên: mở phiên mới, giữ nguyên các phiên cũ. Câu: `Chào mừng trở lại {tên}. Đã ghi giờ vào {HH:MM}`. |
| **Luồng chính: RA** | 1–5 như trên.<br>6. Có phiên đang mở nên hướng là **ra**.<br>7. Đóng phiên, nguồn `tu_dong`, **không xét bảo hộ**.<br>8. Màn hình xanh: `Tạm biệt {tên}. Đã ghi giờ ra {HH:MM}`. |
| **Luồng thay thế và ngoại lệ** | Xem bảng dưới. |
| **Hậu điều kiện** | Có một dòng `ppe_checks` cho mọi lượt, không có vector. Có ảnh trong `data/anh_luot/`. Nếu ghi công: phiên trong `attendance_segments`, `attendance` được tính lại. Trình duyệt nhận sự kiện `luot`. |
| **Quy tắc nghiệp vụ** | Xem bảng dưới. |

**Luồng thay thế và ngoại lệ**

| Tình huống | Màu | Câu trên màn hình | Ghi công |
|---|---|---|---|
| Không nhận ra, hoặc không thấy mặt người đang kiểm tra | Vàng | `Chưa nhận diện được, mời nhìn thẳng camera` | Không |
| Hai người trở lên (`NHIEU_NGUOI`) | Vàng | `Mời từng người một` | Không, kể cả khi khớp mặt và đang có phiên mở |
| Không có người (`KHONG_CO_NGUOI`) | Vàng | `Mời đứng vào vị trí, nhìn vào camera` | Không; riêng người đang có phiên mở thì được ghi ra |
| Vào sớm hơn khung cho phép | Vàng | `Chưa đến giờ vào ca (từ {HH:MM})`, nhãn "Không ghi công" | Không, không tạo dòng công |
| Vào sau giờ kết thúc ca | Vàng | `Đã hết giờ vào ca hôm nay`, nhãn "Không ghi công" | Không |
| Lượt vào thiếu đồ | Đỏ | `{tên}: thiếu mũ bảo hộ. Chưa ghi công` (xem UC02) | Không |
| Lượt vào `KHONG_XAC_DINH` | Vàng | `{tên}: mời đứng yên để kiểm tra lại` | Không |
| Quét lại trong khoảng chống trùng | Xanh | `{tên}: đã ghi giờ vào {HH:MM}, không ghi lặp` hoặc `{tên}: đã ghi giờ ra {HH:MM}, không ghi lặp` | Không (`bo_qua_trung`) |
| Ra sớm, không phép, quá 15 phút (không phải giờ nghỉ, không có phép ra ngoài) | Xanh | Câu tạm biệt + dòng phụ `Về sớm chưa có phép, vui lòng báo tổ trưởng` | Có |
| Ra sớm có phép | Xanh | `Tạm biệt {tên}. Đã ghi giờ ra {HH:MM} (về sớm có phép)` | Có |
| Mất camera | Đỏ | `Mất kết nối camera, đang thử lại` / `Kiểm tra điện thoại: mở ứng dụng camera, bật màn hình, cùng wifi` | Không có lượt |
| Mất kết nối tới máy chủ | Đỏ | `Hệ thống kiểm tra tạm gián đoạn` / `Vui lòng gặp cán bộ` / `Mất kết nối tới máy chủ, đang thử kết nối lại…` | Không có lượt |
| Quên phiên mở quá hạn | Không hiện | Tác vụ nền lưu `thieu_gio_ra` khi quá giờ kết thúc ca + 4 giờ | Ngày công 0 cho tới khi cán bộ xử lý |

**Quy tắc nghiệp vụ**

| Mã | Quy tắc | Tham số |
|---|---|---|
| R1 | Hướng vào hay ra suy từ việc **có phiên đang mở trong ngày** hay không. Không có nút chọn hướng. | |
| R2 | Ghi vào cần đủ: nhận ra mặt, `DAT`, công nhân đang làm và đã đồng ý, trong khung `[bắt đầu − cho vào sớm, kết thúc]`, tính cả hai biên, tới giây. | ca mặc định 06:00–17:00 |
| R3 | Ghi ra không xét bảo hộ. | |
| R4 | Chống trùng hai chiều: thời điểm lượt − mốc gần nhất < `phut_chong_trung` thì `bo_qua_trung`. Mốc = lần vào hoặc ra gần nhất của phiên chưa huỷ, kể cả chấm tay. | 10 phút, sửa được 1–120 |
| R5 | Ngày công theo giờ Việt Nam của thời điểm lượt. Ca qua đêm chưa hỗ trợ. | `Asia/Ho_Chi_Minh` |
| R6 | Đi muộn: giờ vào phiên đầu > bắt đầu + ân hạn; số phút làm tròn lên, tính từ giờ bắt đầu ca, không trừ ân hạn. | ân hạn 5 |
| R7 | Về sớm: phiên cuối đã đóng và giờ ra < kết thúc ca; làm tròn lên. | |
| R8 | Phút làm: cộng các phiên đã đóng, chỉ phần trong giờ ca và ngoài giờ nghỉ; làm tròn xuống. | |
| R9 | Ra ngoài: khoảng trống giữa 2 phiên trong giờ ca, ngoài giờ nghỉ. Không phải vi phạm, không vào Việc cần xử lý, nhưng không được tính vào giờ làm. | |
| R10 | Công quy đổi = (phút làm + phút công tác + phút phép tính công) / phút chuẩn của ca, làm tròn 2 chữ số. Phút chuẩn = giờ ca − giờ nghỉ. | 540 |
| R11 | Ngày công = 1 khi trạng thái ngày thuộc nhóm có công, kể cả về sớm chỉ làm ít phút; công quy đổi mới phản ánh thời gian thực. | |
| R12 | Giờ ca được chép vào dòng công khi tạo; sửa ca chỉ tính lại hôm nay, ngày cũ giữ nguyên. | |
| R13 | Thời điểm của lượt là lúc bắt đầu lượt, không phải lúc có kết quả. | |
| R14 | Ghi đồng thời an toàn: khoá theo công nhân trong tiến trình và `SELECT ... FOR UPDATE` trên `workers`, thử lại 1 lần khi lỗi trùng. | |

## 4. UC02: Kiểm tra trang bị bảo hộ

| Mục | Nội dung |
|---|---|
| **Mã** | UC02 |
| **Tên** | Kiểm tra trang bị bảo hộ |
| **Tác nhân** | Công nhân; Hệ thống cổng |
| **Mô tả** | Trong cùng lượt với nhận diện, hệ thống phát hiện người, mũ bảo hộ, áo phản quang trên nhiều khung và bỏ phiếu ra một kết luận. |
| **Tiền điều kiện** | Cổng `dang_chay`, có vùng kiểm tra, mô hình YOLO đã nạp. Đồ bắt buộc: `gates.required_ppe`, NULL thì theo `ppe.required` = mũ, áo. |
| **Luồng chính** | 1. Mỗi khung: YOLO phát hiện (`imgsz` 640, `conf` 0,35).<br>2. Lọc box trùng, lấy người có điểm chân trong vùng.<br>3. `classify_frame` xếp loại khung.<br>4. Khung hợp lệ: gán mũ vào vùng đầu, áo vào vùng thân của đúng người.<br>5. `aggregate`: tính tỷ lệ khung hợp lệ thấy từng món. Món nào ≥ 0,6 là có. Đủ cả thì `DAT`.<br>6. `combine`: xét thêm luật `nhieu_mat`.<br>7. Vẽ ảnh minh chứng: vùng, khung người, khung mặt, dòng kết quả.<br>8. Kết quả chuyển sang UC01. |
| **Luồng thay thế và ngoại lệ** | Xem bảng dưới. |
| **Hậu điều kiện** | `ppe_checks` lưu `result`, `missing`, `presence_ratio`, `reason`, `duration_ms`, `image_path`, `detail`. |
| **Quy tắc nghiệp vụ** | Xem bảng dưới. |

**Kết quả và câu thông báo** (`{tên}` khi đã nhận ra công nhân)

| Kết quả | Điều kiện | Màu | Câu |
|---|---|---|---|
| `DAT` | Mọi món bắt buộc có tỷ lệ ≥ 0,6 | Xanh | Theo UC01 |
| `KHONG_DAT`, thiếu mũ | Tỷ lệ mũ ≤ 0,2 | Đỏ | `{tên}: thiếu mũ bảo hộ. Chưa ghi công` |
| `KHONG_DAT`, thiếu áo | Tỷ lệ áo ≤ 0,2 | Đỏ | `{tên}: thiếu áo phản quang. Chưa ghi công` |
| `KHONG_DAT`, thiếu cả hai | | Đỏ | `{tên}: thiếu mũ bảo hộ, thiếu áo phản quang. Chưa ghi công` |
| `KHONG_XAC_DINH` (`khong_chac`) | Có món trong khoảng (0,2; 0,6) | Vàng | `{tên}: mời đứng yên để kiểm tra lại` |
| `KHONG_XAC_DINH` (`it_khung_hop_le`) | Dưới 3 khung hợp lệ, không phần lớn trống | Vàng | `{tên}: mời đứng yên để kiểm tra lại` |
| `NHIEU_NGUOI` | Tỷ lệ khung ≥ 2 người ≥ 0,5, hoặc tỷ lệ khung ≥ 2 mặt ≥ 0,5 (`nhieu_mat`) | Vàng | `Mời từng người một` |
| `KHONG_CO_NGUOI` | Dưới 3 khung hợp lệ và hơn nửa số khung trống | Vàng | `Mời đứng vào vị trí, nhìn vào camera` |

Màu đỏ chỉ dùng cho lượt **vào** của người **đã nhận ra** bị `KHONG_DAT` trong giờ vào ca (`phan_loai_luot`). Trang Tổng quan đếm "Lượt không đạt" theo đúng định nghĩa này. Người lạ không đạt: vàng. Lượt ra đã tháo mũ: xanh.

**Quy tắc nghiệp vụ**

| Mã | Quy tắc | Tham số |
|---|---|---|
| R1 | Không dùng lớp `NO-Hardhat`, `NO-Safety-Vest`: không gán được box đồ thì tính là thiếu. | |
| R2 | Mũ phải nằm trong vùng đầu, áo trong vùng thân; ít nhất 50% diện tích box đồ trong vùng. | `[-0.1, 0.35]`, `[0.15, 0.7]`, `min_inside` 0,5 |
| R3 | Người cúi, ngồi xổm (cao/rộng < 1) xét cả box. | `upright_min_ratio` 1,0 |
| R4 | Gán đồ với cả người ngoài vùng, để mũ của người đứng sát bên ngoài không tính nhầm cho người trong vùng. | |
| R5 | Bỏ phiếu nhiều khung: một khung mất mũ vẫn `DAT`. | `present_ratio` 0,6; `absent_ratio` 0,2; `min_valid_frames` 3 |
| R6 | Người chưa đạt được kiểm tra lại tại chỗ sau 4 giây, không cần rời đi. | `cooldown_seconds` 4 |
| R7 | Kết quả bảo hộ gốc trước luật `nhieu_mat` vẫn được lưu trong `detail.ket_qua_bao_ho`. | |

## 5. UC03: Đăng ký khuôn mặt công nhân

| Mục | Nội dung |
|---|---|
| **Mã** | UC03 |
| **Tên** | Đăng ký khuôn mặt công nhân (có ghi nhận đồng ý) |
| **Tác nhân** | Cán bộ quản lý |
| **Mô tả** | Cán bộ ghi nhận đồng ý của công nhân, rồi chụp từ camera cổng hoặc tải ảnh lên để tạo mẫu khuôn mặt. |
| **Tiền điều kiện** | Đã đăng nhập. Công nhân `dang_lam`. Chụp từ camera thì cổng phải đang có hình. |
| **Luồng chính** | 1. Mở Chi tiết công nhân, tab **Khuôn mặt**.<br>2. Đọc nội dung đồng ý cho công nhân (xem dưới).<br>3. Tích `Công nhân đã đọc và đồng ý với nội dung trên`, bấm **Ghi nhận đồng ý**. Thông báo: `Đã ghi nhận đồng ý đăng ký khuôn mặt`. Lưu `consent_at`, `consent_by`.<br>4. Công nhân đứng trước camera, cán bộ bấm **Chụp mẫu** (hoặc **Tải ảnh lên** nhiều ảnh).<br>5. Hệ thống kiểm tra ảnh, cắt mặt 112×112, lấy vector.<br>6. Lưu vector vào `face_samples`, ảnh mặt vào `data/anh_mau_mat/<worker_id>/`, xoá bộ nhớ đệm so khớp.<br>7. Hiện: `Đã chụp mẫu, chất lượng {q}. Hiện có {n} mẫu.`<br>8. Lặp lại tới khi đủ ≥ 3 mẫu. Danh sách công nhân hiện **Sẵn sàng**. |
| **Luồng thay thế và ngoại lệ** | Xem bảng dưới. |
| **Hậu điều kiện** | Công nhân được so khớp ở cổng từ lượt kế tiếp. Không lưu ảnh gốc. |
| **Quy tắc nghiệp vụ** | Xem bảng dưới. |

**Nội dung đồng ý** (`NOI_DUNG_DONG_Y`):

> Tôi đồng ý để đơn vị thi công thu thập và lưu ảnh khuôn mặt của tôi (dữ liệu sinh trắc học, là dữ liệu cá nhân nhạy cảm) dưới dạng vector đặc trưng và ảnh mặt thu nhỏ, chỉ dùng để chấm công và kiểm tra trang bị bảo hộ tại cổng. Dữ liệu được xoá khi tôi nghỉ việc hoặc khi tôi yêu cầu.

**Luồng thay thế và ngoại lệ**

| Tình huống | Câu thông báo |
|---|---|
| Gọi API đồng ý mà chưa tích | `Phải tích ô đồng ý mới ghi nhận được` |
| Chưa đồng ý mà thêm mẫu | `Chưa ghi nhận đồng ý của công nhân: phải tích ô đồng ý trước khi đăng ký khuôn mặt` |
| Công nhân đã nghỉ việc | `Công nhân đã nghỉ việc, không đăng ký khuôn mặt`; ghi nhận đồng ý: `Công nhân đã nghỉ việc` |
| Đủ số mẫu tối đa | `Đã đủ 10 mẫu, xoá bớt mẫu cũ trước khi thêm` |
| Ảnh không có mặt | `Không thấy khuôn mặt trong ảnh` (có ảnh: `anh/12_dang_ky_mat_loi.png`) |
| Ảnh nhiều mặt | `Ảnh có {n} khuôn mặt, cần đúng 1 người` |
| Mặt không rõ | `Khuôn mặt không rõ (điểm {d} < 0.85): nhìn thẳng camera, đủ sáng` |
| Mặt quá nhỏ | `Khuôn mặt quá nhỏ ({r} px < 50 px): đứng gần camera hơn` |
| Không đọc được ảnh | `Không đọc được ảnh` |
| Ảnh quá lớn | `Ảnh lớn hơn 10 MB` |
| Camera chưa chạy | `Camera cổng chưa chạy, chưa chụp được (xem GET /api/cong/trang-thai)` |
| Xoá một mẫu | Hộp xác nhận, rồi `Đã xoá mẫu` |
| Xoá tất cả mẫu | Hộp xác nhận, rồi `Đã xoá {n} mẫu khuôn mặt` |
| Cho nghỉ việc | Xoá toàn bộ vector và ảnh mẫu; `Đã cho nghỉ việc, xoá {n} mẫu khuôn mặt` |

**Quy tắc nghiệp vụ**

| Mã | Quy tắc | Tham số |
|---|---|---|
| R1 | Bắt buộc ghi nhận đồng ý trước khi thêm mẫu; căn cứ ghi trong code: Luật 91/2025/QH15, Nghị định 356/2025/NĐ-CP. | |
| R2 | Ảnh mẫu: đúng 1 mặt, điểm YuNet ≥ 0,85, rộng ≥ 50 px. | `enroll_min_score`, `min_face_px` |
| R3 | Chỉ công nhân có ≥ 3 mẫu mới được so khớp. Tối đa 10 mẫu. | `min_samples`, `max_samples` |
| R4 | Chỉ lưu vector 128 số và ảnh mặt 112×112. Ảnh tải lên chỉ nằm trong bộ nhớ, không ghi ra đĩa. | |
| R5 | Ảnh lớn được thu nhỏ cạnh dài về 1280 px trước khi tìm mặt; ảnh mặt 112×112 vẫn cắt từ ảnh gốc. | `enroll_long_side` |
| R6 | Dùng bộ YuNet + SFace riêng với vòng lặp cổng, có khoá. | |
| R7 | Đi làm lại phải ghi nhận đồng ý và đăng ký lại từ đầu. | |

## 6. UC04: Xử lý Việc cần xử lý

| Mục | Nội dung |
|---|---|
| **Mã** | UC04 |
| **Tên** | Xử lý "Việc cần xử lý" (chấm công thủ công, thêm phép) |
| **Tác nhân** | Cán bộ quản lý |
| **Mô tả** | Danh sách các ngày có vấn đề: thiếu giờ ra, đi muộn hoặc về sớm chưa có phép, vắng cả ngày chưa có phép. Cán bộ nhập giờ ra, thêm phép, thêm phiên, hoặc xác nhận không phép. Xử lý xong thì mục tự biến mất. |
| **Tiền điều kiện** | Đã đăng nhập. Có mục trong danh sách (`viec_can_xu_ly`). |
| **Luồng chính: thiếu giờ ra** | 1. Mở **Việc cần xử lý**, thấy `Phiên vào {HH:MM} chưa có giờ ra`.<br>2. Bấm **Nhập giờ ra**. Hộp **Ngày công** mở, sẵn biểu mẫu `Đóng phiên (nhập giờ ra)`.<br>3. Nhập giờ ra và **Lý do (bắt buộc)**, bấm **Lưu**.<br>4. Thông báo `Đã đóng phiên`. Phiên chuyển `dong`, nguồn ra `thu_cong`, ghi nhật ký `sua_ra`, tính lại ngày công. Mục biến mất. |
| **Luồng chính: đi muộn, về sớm chưa có phép** | 1. Thấy `Đi muộn {n} phút, chưa có phép` hoặc `Về sớm {n} phút, chưa có phép`.<br>2. Bấm **Thêm phép**. Hộp **Thêm phép** mở, điền sẵn loại, ngày, giờ.<br>3. Nhập lý do; tuỳ chọn tích **Có tính công**; bấm **Thêm phép**.<br>4. Thông báo `Đã thêm phép: {mô tả}`. Trạng thái ngày thành có phép, tính lại công, ghi nhật ký `them_phep`. Mục biến mất. |
| **Luồng chính: vắng chưa có phép** | 1. Thấy mục loại **Vắng chưa có phép**, nội dung `Vắng cả ngày, chưa có phép`. Có ô lọc `Vắng chưa có phép ({n})`.<br>2. Bấm **Thêm phép**. Hộp **Thêm phép** mở, điền sẵn loại **Nghỉ cả ngày** và ngày.<br>3. Nhập lý do, bấm **Thêm phép**.<br>4. Thông báo `Đã thêm phép: Nghỉ cả ngày`. Ngày thành `nghi_phep`, ghi nhật ký `them_phep`. Mục biến mất. Huỷ phép khi ngày chưa được xác nhận thì mục hiện lại. |
| **Luồng thay thế: xác nhận không phép** | Bấm **Xác nhận không phép**, hộp `Xác nhận {tên} không có phép?`, lý do không bắt buộc. Thông báo `Đã xác nhận không phép`. Ngày rời danh sách, vẫn tính đi muộn / về sớm, ghi nhật ký `xac_nhan_khong_phep`. |
| **Luồng thay thế: xác nhận vắng không phép** | Ở mục vắng, bấm **Xác nhận không phép**, hộp `Xác nhận {tên} vắng không phép ngày {dd/mm/yyyy}?`, lý do không bắt buộc. Thông báo `Đã xác nhận vắng không phép`. Ngày **vẫn là** `vang`, ngày công 0, bảng tháng vẫn đếm vắng; ô ngày ở Bảng công tháng có chú thích `Đã xác nhận không phép`, không đổi màu. Ghi nhật ký `xac_nhan_vang`, không tạo dòng `attendance`. Mục biến mất. |
| **Luồng thay thế: mở ngày công** | Bấm biểu tượng **Mở ngày công** để sang Bảng công ngày, dòng người đó mở sẵn. Trong hộp Ngày công có thể: **Thêm phiên** (`Đã thêm phiên`), sửa giờ (`Đã sửa giờ của phiên`), huỷ phiên (`Đã huỷ phiên`). Ngày vắng được thêm phiên thì có phiên nên tự rời danh sách. |
| **Ngoại lệ** | Xem bảng dưới. |
| **Hậu điều kiện** | Mọi thao tác ghi một dòng `nhat_ky_cham_cong` (giá trị cũ, mới, người sửa, lý do). Ngày có thao tác trên phiên hiện nhãn **Sửa tay**, chấm đen ở Bảng công tháng. |
| **Quy tắc nghiệp vụ** | Xem bảng dưới. |

**Ngoại lệ** (`{...}` là giá trị thật)

| Tình huống | Câu thông báo |
|---|---|
| Thiếu lý do | `Bắt buộc ghi lý do khi chấm công thủ công` (giao diện: `Bắt buộc ghi lý do khi chấm công thủ công.`) |
| Thời điểm chưa tới | `Không chấm công cho thời điểm chưa tới ({HH:MM dd/mm/yyyy})` |
| Giờ ra ≤ giờ vào | `Giờ ra phải sau giờ vào` |
| Chồng lấn | `Phiên {khoảng} chồng lên phiên {khoảng}` |
| Đã có phiên mở | `Đã có phiên đang mở (vào {HH:MM}): đóng phiên đó trước` |
| Ngoài thời gian làm việc | `Ngày {dd/mm/yyyy} nằm ngoài thời gian làm việc của công nhân ({khoảng})` |
| Phiên đã huỷ | `Phiên này đã huỷ, không sửa được`; `Phiên này đã huỷ` |
| Không nhập giờ | `Cần nhập giờ vào hoặc giờ ra`; `Nhập giờ ra để đóng phiên.`; `Nhập giờ vào của phiên.` |
| Giờ không đổi | `Giờ nhập giống giờ đang có, không có gì để sửa` |
| Chưa có giờ vào | `Chưa có giờ vào: nhập giờ vào trước` |
| Phép: chưa chọn ngày | `Chọn ngày của phép.` |
| Phép: quá xa | `Chỉ tạo phép trước tối đa 30 ngày (đến {dd/mm/yyyy})` |
| Phép về sớm thiếu giờ | `Phép về sớm cần giờ được phép về (từ giờ)` |
| Phép đi muộn thiếu giờ | `Phép đi muộn cần giờ dự kiến đến (đến giờ)` |
| Phép ra ngoài sai giờ | `Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ` |
| Phép đã huỷ | `Phép này đã huỷ` |
| Xác nhận vắng: ngày không phải vắng | `Ngày {dd/mm/yyyy} không phải ngày vắng (đang là: {trạng thái}), không xác nhận được` |
| Xác nhận vắng: đã xác nhận rồi | `Ngày {dd/mm/yyyy} đã được xác nhận vắng không phép` |
| Xác nhận vắng: ngoài cửa sổ xét | `Ngày {dd/mm/yyyy} nằm ngoài khoảng xét vắng ({dd/mm/yyyy} – {dd/mm/yyyy})` |
| API xác nhận thiếu tham số | `Cần gửi attendance_id, hoặc worker_id và ngay` |

**Quy tắc nghiệp vụ**

| Mã | Quy tắc | Tham số |
|---|---|---|
| R1 | Vào danh sách khi: có phiên `thieu_gio_ra`; hoặc đi muộn không phép > ngưỡng; hoặc về sớm không phép > ngưỡng **và** ca của ngày đó đã kết thúc, cả hai đều chưa "xác nhận không phép"; hoặc ngày có trạng thái `vang` (do hàm `trang_thai_ngay` tính), nằm trong cửa sổ từ hôm nay − `vang_xet_toi_da_ngay` đến hôm qua, chưa có nhật ký `xac_nhan_vang`. | `nguong_can_giai_trinh_phut` 15, `vang_xet_toi_da_ngay` 31 |
| R2 | Đang làm hoặc đang thiếu giờ ra thì chưa xét đi muộn, về sớm. Về sớm trong ngày cho nghỉ việc không tính. | |
| R3 | Chấm tay bắt buộc có lý do. Không chấm cho thời điểm chưa tới. Không chồng lấn. Mỗi lúc chỉ một phiên mở. | |
| R4 | Phiên không xoá khỏi CSDL: huỷ chuyển `trang_thai = huy`, không còn tính công. | |
| R5 | Nhãn "Sửa tay" (`co_sua_tay`): có phiên nguồn thủ công hoặc có phiên bị huỷ. Giữ luôn, kể cả khi đã huỷ phiên chấm tay. | |
| R6 | Người có quyền `phep.duyet` tạo phép thì được duyệt luôn (`da_duyet`). Tổ trưởng tạo thì chờ duyệt (DA2). | |
| R7 | Có phép thì không tính vi phạm; ngày công vẫn 1 như ngày không phép. | |
| R8 | Dung sai: ra trước giờ được về, hoặc vào sau giờ dự kiến đến, tối đa 15 phút vẫn là có phép. | `dung_sai_phep_phut` 15 |
| R9 | "Có tính công": đi muộn, về sớm mặc định không tích; phép ra ngoài công việc mặc định tích. Chỉ phần **nằm trong phép** được cộng vào công quy đổi. | |
| R10 | Loại phép: `ve_som`, `di_muon`, `ra_ngoai_cong_viec`, `nghi_ca_ngay`. | |
| R11 | Phiên mở quá kết thúc ca + 4 giờ được tác vụ nền lưu `thieu_gio_ra`; chạy lúc khởi động và 5 phút một lần. Ngày đó ngày công 0, phút làm không tính phiên này. | `missing_checkout_hours` 4 |
| R12 | Xác nhận vắng không phép chỉ ghi một dòng `nhat_ky_cham_cong` (`hanh_dong = xac_nhan_vang`, `attendance_id` NULL), không đổi cấu trúc CSDL, không đổi công. Giữ lại khi ngày đổi trạng thái rồi quay về: đã xác nhận, thêm phép nghỉ cả ngày rồi huỷ phép thì mục không hiện lại. | |
| R13 | Công nhân chưa đăng ký khuôn mặt vẫn xét vắng bình thường. Hôm nay (`chua_vao`), ngày nghỉ tuần, ngày có phép nghỉ cả ngày, ngày ngoài thời gian làm việc không phải ngày vắng. | |

## 7. Logic chấm công chi tiết

Bản đầy đủ, đúng với chấm công v2 và phép: **`LOGIC_CHAM_CONG.md`** trong cùng thư mục, chép từ `docs/LOGIC_CHAM_CONG.md` (cập nhật lần cuối 31/10/2026, commit `3638aac`).

Đã đối chiếu ngày 02/11/2026: phụ lục kết quả của tệp đó giống hệt lần chạy lại `scripts/kich_ban_cham_cong.py`, trừ kịch bản 23 (song song, ngẫu nhiên theo thiết kế). Sau `3638aac`, mã backend không đổi. Tệp đó ghi "324 test"; tổng hiện tại là 330 vì có thêm 6 test của công cụ đo.

## 8. Xử lý vi phạm (DA5, DA6)

Camera chỉ phát hiện; con người xem ảnh, clip rồi mới kết luận. Chi tiết kỹ thuật: `docs/GIAM_SAT_PHONG_LAB.md`. API: `03_API_VA_GIAO_DIEN.md` mục 2. Bảng dữ liệu: `02_CSDL.md` mục 7. Câu thông báo trong mục này chép từ `app/services/xu_ly_vi_pham.py`, `bien_ban.py`, `thong_bao.py`.

### 8.1. Quy trình

```mermaid
flowchart TD
    A["Camera thấy thiếu mũ, áo hoặc người lạ"] --> B["Lưu vi phạm: Chờ xác minh"]
    B --> C["Báo giám sát an toàn: chuông trên web, tin Zalo"]
    C --> D{"Giám sát an toàn xem ảnh, clip"}
    D -->|"Báo nhầm, kèm lý do"| E["Không tính, vẫn giữ lại để xem"]
    D -->|"Đúng, hoặc Sửa người"| F["Đúng vi phạm"]
    G["Giám sát an toàn ghi vi phạm bằng tay"] --> F
    F --> H["Lập bản nháp biên bản cho một người"]
    H --> I["Chốt: cấp số, lưu PDF, tính lần thứ mấy"]
    I -->|"Lần 1"| J["In, ký"]
    I -->|"Lần 2"| K["Báo tổ trưởng"]
    I -->|"Từ lần 3"| L["Báo tổ trưởng và ban chỉ huy"]
    K --> J
    L --> J
    J --> M["Tải bản đã ký lên: Đã ký"]
```

| Đối tượng | Trạng thái |
|---|---|
| Vi phạm | `cho_xac_minh` (Chờ xác minh), `dung` (Đúng vi phạm), `bao_nham` (Báo nhầm) |
| Biên bản | `nhap` (Bản nháp), `cho_ky` (Chờ ký), `da_ky` (Đã ký), `huy` (Đã huỷ) |

### 8.2. UC26: Xác minh vi phạm

| Mục | Nội dung |
|---|---|
| **Mã** | UC26 |
| **Tên** | Xác minh vi phạm do camera phát hiện |
| **Tác nhân** | Giám sát an toàn, Quản trị (quyền `vi_pham.xac_minh`) |
| **Mô tả** | Xem ảnh, clip của vi phạm rồi kết luận Đúng, Báo nhầm, hoặc chọn lại đúng công nhân. Làm được cho nhiều vi phạm một lần. |
| **Tiền điều kiện** | Có vi phạm Chờ xác minh. |
| **Luồng chính** | 1. Mở vi phạm từ chuông, tin Zalo, hoặc nút **Chờ xác minh (N)** ở trang Vi phạm.<br>2. Xem ảnh, clip, thời gian thiếu từng món.<br>3. Bấm **Đúng**. Vi phạm thành Đúng vi phạm. |
| **Luồng thay thế: báo nhầm** | Bấm **Báo nhầm**, nhập lý do (bắt buộc). Vi phạm không được tính nhưng vẫn giữ lại để xem. |
| **Luồng thay thế: sai người** | Bấm **Sửa người**, chọn công nhân. Vi phạm tính cho người được chọn và là Đúng vi phạm. Chỉ với vi phạm thiếu đồ; người camera nhận lúc đầu vẫn được giữ lại để biết camera nhận nhầm bao nhiêu lần. |
| **Luồng thay thế: nhiều vi phạm** | Tích chọn các vi phạm đang chờ trên một trang (tối đa 50) rồi bấm một trong ba nút trên. |
| **Luồng thay thế: mở lại** | Chỉ quản trị: bấm **Mở lại**, nhập lý do. Vi phạm về Chờ xác minh, tên về lại như camera nhận. |
| **Hậu điều kiện** | Mỗi vi phạm một dòng `nhat_ky_he_thong` (cũ, mới, lý do, người làm). Camera vẫn đang theo dõi người đó cũng không đổi lại kết quả xác minh. |

### 8.3. UC27: Ghi vi phạm bằng tay

| Mục | Nội dung |
|---|---|
| **Mã** | UC27 |
| **Tên** | Ghi vi phạm camera không thấy |
| **Tác nhân** | Giám sát an toàn, Quản trị |
| **Luồng chính** | 1. Ở trang Vi phạm bấm **Ghi vi phạm**.<br>2. Chọn loại, công nhân, thời điểm; tuỳ chọn mô tả và ảnh JPG, PNG.<br>3. Lưu. Vi phạm là Đúng vi phạm ngay, không phải xác minh lại. |
| **Bảy loại** | Hút thuốc sai nơi quy định; Không đeo dây an toàn khi làm trên cao; Vào khu vực cấm hoặc nguy hiểm; Dùng máy, thiết bị khi chưa được phép hoặc sai cách; Uống rượu bia trong giờ làm; Thiếu đồ bảo hộ khác (giày, găng tay, kính); Vi phạm khác (bắt buộc mô tả). |
| **Hậu điều kiện** | Một dòng `su_kien_vi_pham` loại `ghi_tay`, không có camera. Không gửi thông báo. Ghi nhật ký hệ thống. |

### 8.4. UC28: Lập biên bản nhắc nhở

| Mục | Nội dung |
|---|---|
| **Mã** | UC28 |
| **Tên** | Lập, chốt, ký, huỷ biên bản nhắc nhở |
| **Tác nhân** | Giám sát an toàn, Quản trị. Ban chỉ huy chỉ xem; tổ trưởng chỉ xem biên bản của tổ mình |
| **Tiền điều kiện** | Có vi phạm Đúng, đã rõ là ai, chưa nằm trong biên bản nào. |
| **Luồng chính** | 1. Ở một vi phạm đúng bấm **Lập biên bản**. Hệ thống chọn sẵn các vi phạm đúng cùng ngày của người đó và cho biết trước là lần thứ mấy.<br>2. Bấm **Tạo bản nháp**; thêm, bỏ vi phạm; điền nội dung nhắc nhở, ý kiến người lao động, người chứng kiến (đều không bắt buộc).<br>3. Bấm **Chốt để in**: cấp số, lưu PDF, khoá nội dung, báo người liên quan từ lần 2.<br>4. In, ký, rồi tải bản đã ký lên (PDF, JPG, PNG). Biên bản thành Đã ký. |
| **Luồng thay thế: huỷ** | Huỷ bản nháp hoặc biên bản chờ ký, bắt buộc lý do. Số đã cấp không dùng lại. Các vi phạm được lập biên bản khác. |
| **Hậu điều kiện** | PDF, bản đã ký và ảnh chép từ vi phạm nằm trong `data/bien_ban/`. Lập, chốt, ký, huỷ đều ghi nhật ký hệ thống. Tên, tổ, nhà thầu, danh sách vi phạm giữ như lúc chốt. |

### 8.5. UC24: Thông báo

| Việc | Chuông trên web | Tin Zalo (khi bật) |
|---|---|---|
| Camera phát hiện thiếu đồ bảo hộ, người lạ | Quản trị, giám sát an toàn | Các chat id đặt trong `.env` |
| Chốt biên bản lần 2 | Tổ trưởng của người đó | Tổ trưởng đó, nếu tài khoản có Zalo chat id |
| Chốt biên bản từ lần 3 | Tổ trưởng của người đó và ban chỉ huy | Những người đó, nếu tài khoản có Zalo chat id |

Web là kênh chính. Zalo là kênh phụ, mặc định tắt; bật thì tên và ảnh vi phạm đi qua máy chủ của Zalo. Không báo: vi phạm ghi bằng tay, lời nhắc chưa chấm công, biên bản lần 1.

### 8.6. Câu thông báo

`{...}` là giá trị thật.

| Tình huống | Câu thông báo |
|---|---|
| Xác minh: thiếu lý do | `Nhập lý do báo nhầm`; `Nhập lý do mở lại` |
| Xác minh: người khác vừa xử lý trước | `Vi phạm số {số} đã được {ai} xử lý lúc {HH:MM} ngày {dd/mm/yyyy}: {trạng thái}. Chưa thay đổi gì, hãy xem lại rồi làm lại.` |
| Xác minh: vi phạm đã nằm trong biên bản | `Vi phạm số {số} đã nằm trong biên bản nên không đổi được. Muốn đổi thì huỷ biên bản trước.` |
| Xác minh: sửa người cho người lạ, vi phạm ghi tay | `Vi phạm số {số} không sửa người được, chỉ sửa được vi phạm thiếu đồ bảo hộ do camera phát hiện.` |
| Xác minh: mở lại mà không phải quản trị | `Chỉ quản trị mở lại được vi phạm đã xử lý` |
| Ghi tay: thời điểm chưa tới | `Thời điểm vi phạm không được ở tương lai` |
| Ghi tay: quá cũ | `Chỉ ghi được vi phạm trong {n} ngày gần đây` |
| Ghi tay: bấm hai lần | `Vi phạm này đã được ghi rồi (số {số})` |
| Ghi tay: vi phạm khác mà không mô tả | `Chọn vi phạm khác thì phải ghi mô tả` |
| Biên bản: vi phạm chưa xác minh | `Vi phạm số {số} chưa được xác nhận là đúng nên không đưa vào biên bản được.` |
| Biên bản: chưa rõ danh tính | `Vi phạm số {số} chưa rõ là ai nên không lập biên bản được.` |
| Biên bản: nhiều người | `Một biên bản chỉ gồm vi phạm của cùng một người.` |
| Biên bản: đang có bản nháp | `{mã} {tên} đang có một bản nháp chưa chốt. Mở bản nháp đó để thêm vi phạm, hoặc huỷ nó trước.` |
| Biên bản: người khác vừa đổi | `Biên bản vừa thay đổi so với bản bạn đang xem. Hãy xem lại rồi làm lại.` |
| Chốt: còn vi phạm đang diễn ra | `Vi phạm số {số} còn đang diễn ra nên chưa chốt được. Chờ camera ghi nhận xong, hoặc bỏ vi phạm đó ra khỏi biên bản.` |
| Huỷ: đã ký | `Biên bản {số} đã ký nên không huỷ được.` |

### 8.7. Quy tắc nghiệp vụ

| Mã | Quy tắc | Tham số |
|---|---|---|
| R1 | Camera chỉ phát hiện, con người xác minh. Chỉ vi phạm Đúng được đưa vào biên bản và biểu đồ 7 ngày. | |
| R2 | Có mặt mà chưa chấm công (`chua_cham_cong`) chỉ là lời nhắc: không xác minh, không lập biên bản, không thông báo, không đếm. Đi muộn, về sớm thuộc chấm công, không ghi là vi phạm. | |
| R3 | Xử lý nhiều vi phạm một lần: làm được tất cả hoặc không làm gì. Hai người cùng xử lý thì người sau được báo, không ghi đè. | tối đa 50 |
| R4 | Vi phạm nằm trong biên bản chưa huỷ thì không đổi được. | |
| R5 | Một biên bản gồm được nhiều vi phạm của **cùng một** người. Mỗi người tối đa một bản nháp. | tối đa 50 |
| R6 | **Lần thứ** = 1 + số biên bản đã chốt (chờ ký, đã ký) của người đó có thời điểm vi phạm trong 30 ngày trước thời điểm vi phạm của biên bản này. Không đếm theo số vi phạm: 9 vi phạm trong một biên bản là một lần. Bản nháp, bản huỷ không tính. Tính lại lúc chốt rồi giữ cố định. | `vi_pham.cua_so_ngay` 30 |
| R7 | **Mức xử lý** in trong biên bản. Lần 1: `Nhắc nhở`. Lần 2: `Nhắc nhở và báo tổ trưởng`. Từ lần 3: `Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động`. | |
| R8 | **Không phạt tiền, không trừ lương, không tự kỷ luật.** Biên bản nhắc nhở không phải quyết định kỷ luật. | |
| R9 | Số `BB-<năm>-<4 chữ số>`, năm theo giờ Việt Nam. Số đã cấp không dùng lại, kể cả khi huỷ. | |
| R10 | Biên bản đã ký thì không huỷ, không thay tệp được. | |
| R11 | Ảnh, clip vi phạm tự xoá khi quá hạn lưu. Ảnh trong biên bản là bản chép riêng nên vẫn còn. | `giam_sat.luu_anh_ngay` 90 |
| R12 | Mỗi vi phạm báo tối đa một lần cho mỗi người. Người chưa rõ tên và người lạ: mỗi camera tối đa một thông báo trong 5 phút. | `vi_pham.zalo.gian_cach_chua_ro_phut` 5 |
| R13 | Tin Zalo gửi không được vì mất mạng thì gửi lại sau 1, 5, 30, rồi 120 phút; chờ quá 24 giờ thì thôi. | `vi_pham.zalo.so_lan_thu` 5 |

**Căn cứ pháp lý (cần đối chiếu văn bản gốc).** Theo `DE_TAI_DO_AN.md` mục 6.8: Bộ luật Lao động 2019, Điều 122 (trình tự xử lý kỷ luật), Điều 123 (thời hiệu), Điều 124 (hình thức kỷ luật), Điều 127 (không được phạt tiền, cắt lương thay cho kỷ luật). Vì vậy hệ thống dừng ở nhắc nhở và đề xuất. Mẫu biên bản và các mức xử lý là quy ước của đồ án, không phải mẫu do nhà nước ban hành.
