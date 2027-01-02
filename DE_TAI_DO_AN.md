# MÔ TẢ ĐỒ ÁN: SafeGate (bản đại tu sau góp ý của giảng viên)

> **Nguồn thông tin chính của giai đoạn đồ án tốt nghiệp, từ 22/12/2026.**
> Đặt ở gốc dự án, cạnh `DE_TAI.md`. Chỗ nào hai file khác nhau thì **theo file này**. Phần nào file này không nói tới
> thì vẫn theo `DE_TAI.md`, `docs/LOGIC_CHAM_CONG.md` và code đang chạy.
> Trợ lý AI phải đọc file này trước mỗi giai đoạn. Điểm nào mâu thuẫn với code hoặc chưa rõ thì dừng lại hỏi, không tự đoán.

## 1. Vì sao đại tu

Góp ý của giảng viên hướng dẫn sau buổi kiểm tra tiến độ:

1. Hệ thống chưa giải quyết bài toán thực tế; **quản lý công nhân chưa chuyên sâu**.
2. Kiểm tra bảo hộ ở cổng **làm mất thời gian của công nhân**. Cổng chỉ cần **chấm công bằng khuôn mặt thật nhanh, thật chính xác**.
3. **Giám sát bảo hộ bằng camera AI** đặt trong **phạm vi phòng lab** để giảm nhận nhầm người.
4. Giám sát phải biết **chính xác ai vi phạm** và **báo về tổ giám sát** để **lập biên bản nhắc nhở**.
5. Nâng cấp nghiệp vụ, **đổi công nghệ lõi tiên tiến hơn**.

Ba trụ cột của bản đại tu:

| Trụ cột | Nội dung | Giai đoạn |
|---|---|---|
| Cổng chấm công nhanh và chính xác | Chỉ nhận khuôn mặt, không kiểm tra bảo hộ ở cổng; chống giả mạo; mô hình nhận dạng mạnh hơn; đăng ký mẫu chặt hơn; "không chắc thì không ghi công" | DA1 |
| Quản lý công nhân chuyên sâu | Phân quyền 6 vai trò; nhà thầu; chứng chỉ và huấn luyện an toàn; khám sức khoẻ; hợp đồng; điều kiện được vào làm; nhiều ca, ca qua đêm, ngày lễ, tăng ca theo giới hạn luật | DA2, DA3, DA7 |
| Giám sát bảo hộ trong phòng lab | Webcam giám sát, theo dõi từng người, biết đúng tên người vi phạm (hoặc ghi "chưa rõ danh tính"), báo tổ giám sát, xác minh, biên bản PDF, đếm lần tái phạm | DA4, DA5, DA6 |

## 2. Phạm vi

### 2.1. Bắt buộc
- Cổng chế độ **chỉ khuôn mặt** (mục 6.1), chống giả mạo bằng MiniFASNet, nhận dạng w600k_r50 của InsightFace `buffalo_l` (SFace, AuraFace là bộ nhận dạng tuỳ chọn; chọn theo số đo DA1, mục 13 ngày 2026-12-23), so khớp có ngưỡng và khoảng cách với người thứ hai, đo được thời gian từ lúc thấy mặt đến lúc có kết quả.
- Phân quyền 6 vai trò (mục 5), quản lý tài khoản, **duyệt phép**.
- Hồ sơ an toàn: nhà thầu, chứng chỉ / huấn luyện, khám sức khoẻ, hợp đồng; **điều kiện vào làm** xanh / vàng / đỏ dùng ở cổng.
- Nhiều ca, phân ca theo tổ và cá nhân, ca qua đêm, ngày lễ, **đăng ký và duyệt tăng ca** có kiểm tra giới hạn luật.
- Giám sát phòng lab: YOLO (YOLO26s hoặc YOLO11s, chọn theo số đo) qua OpenVINO, tracking, trạng thái bảo hộ theo từng người, danh tính bằng khuôn mặt.
- Quy trình vi phạm: sự kiện có ảnh và clip ngắn → thông báo (web, Zalo nếu có mạng) → tổ giám sát xác minh → biên bản PDF → đếm lần trong 30 ngày. Lỗi camera không thấy thì giám sát an toàn ghi bằng tay.
- Đánh giá có số liệu thật (mục 10) và cập nhật bộ tài liệu báo cáo.

### 2.2. Nếu kịp
Cấp phát đồ bảo hộ; báo cáo tổng hợp theo nhà thầu; tinh chỉnh YOLO bằng ảnh phòng lab; Excel có tô màu ô; báo nhầm lượt cổng có tác dụng (Q17).

### 2.3. Không làm
Thẻ QR, kiosk, vân tay; **tính lương, thuế, bảo hiểm** (chỉ xuất số phút / số giờ); **phạt tiền** (cấm theo Điều 127 BLLĐ 2019);
**tự động kỷ luật** (kỷ luật phải theo trình tự Điều 122, hệ thống chỉ lập biên bản nhắc nhở và đề xuất); giám sát toàn công trường;
camera IP qua Internet; lưu video liên tục.

## 3. Phần cứng và môi trường demo

| Thành phần | Thực tế |
|---|---|
| Máy | Laptop Intel Core i5-1135G7, Iris Xe, **không có CUDA**, Windows. Python 3.13.7, MariaDB 12.2.2 cổng 3307. |
| Camera cổng | **Webcam của laptop** (chấm công khuôn mặt). Đăng ký mẫu mặt bằng chính camera này. |
| Camera giám sát | **Camera IP Imou IPC-C32SP** (Cue 2E): 3MP 2304×1296, ống kính 2,8 mm (góc 112°), lấy nét cố định, Wi-Fi 2,4 GHz. Lấy hình qua **RTSP trong mạng nội bộ** (đã bật "Ủy quyền ứng dụng khách bên thứ ba" trong app Imou cho riêng camera này). Gắn cao khoảng 2–2,5 m, nhìn về khu "phòng lab" (khoảng trống trước bục khi bảo vệ). Dự phòng: webcam USB Rapoo C260 hoặc video quay sẵn. |
| Mạng | **Không cần Internet.** Camera giám sát và laptop cùng một mạng Wi-Fi 2,4 GHz (ví dụ điểm phát của điện thoại) để lấy hình RTSP; mọi xử lý chạy trên laptop. Zalo chỉ là kênh phụ và cần Internet để gửi; mất mạng thì xếp hàng gửi sau, không làm treo hệ thống. |
| Dự phòng | Cả hai nguồn hình đều chạy được từ **file video quay sẵn**. |

## 4. Quyết định kỹ thuật (thay mục 4 của `DE_TAI.md` cho giai đoạn đồ án)

**Kiến trúc giữ nguyên:** một tiến trình `uvicorn app.main:app`, React + Vite, MariaDB qua SQLAlchemy 2. Phần AI ở `src/` **không đọc CSDL**,
chỉ trả vector và kết quả; backend mới so khớp. Thêm dịch vụ chạy nền `GiamSatService` song song với `GateService`.

| Thành phần | Trước | Đồ án | Ghi chú |
|---|---|---|---|
| Cổng | YOLO11s + YuNet + SFace mỗi lượt 1,5 giây | `gate.che_do: chi_khuon_mat`: **không chạy YOLO ở cổng** | Chế độ cũ `khuon_mat_bao_ho` giữ nguyên để so sánh, test cũ vẫn chạy |
| Tìm mặt | YuNet | **Giữ YuNet** | MIT, nhanh trên CPU |
| Nhận dạng | SFace 128 chiều | **w600k_r50** (InsightFace `buffalo_l`: ResNet50 huấn luyện trên WebFace600K, 512 chiều) làm mặc định (`face.recognizer: w600k_r50`), chạy bằng **OpenVINO** (`face.engine: openvino`); ở cổng lật ngang ảnh của lượt (`face.lat_ngang_cong`). **SFace 128 chiều** (Apache-2.0) và **AuraFace v1** (ResNet100, 512 chiều, Apache-2.0) là bộ nhận dạng tuỳ chọn | Chọn theo số đo DA1 (mục 13, 2026-12-23): d' trên dữ liệu dự án 8,48 so với 5,90 của SFace, LFW 99,85 %; mỗi lượt chậm hơn SFace khoảng 0,2 giây, vẫn dưới 1 giây. **Giấy phép `buffalo_l` chỉ cho nghiên cứu phi thương mại:** đồ án là mục đích học tập nên được dùng; **triển khai thương mại thì đổi `face.recognizer` về `sface` hoặc mua giấy phép** của InsightFace. Ứng dụng ghi một dòng log nhắc giấy phép mỗi lần khởi động với mô hình này. Đầu vào là ảnh 112×112 đã căn bằng `alignCrop` hiện có |
| InsightFace `buffalo_l` | — | Chỉ lấy tệp nhận dạng `w600k_r50.onnx` (dòng trên); **không cài gói `insightface`**, không dùng các mô hình khác của gói (tìm mặt, mốc mặt, tuổi / giới tính) | Tải bằng `scripts/download_face_models.py`; nguồn, SHA-256, giấy phép ở `weights/NGUON_MO_HINH.md` |
| Chống giả mạo | Không có | **MiniFASNet V2 + V1SE** (Apache-2.0), ONNX: cộng xác suất hai mô hình rồi chia 2, như repo gốc. **Xử lý hai bước** (mục 6.1 điểm 4) | Bắt ảnh in, màn hình, video phát lại; mặt nạ 3D cao cấp có thể lọt (ghi là hạn chế). `chong_gia_mao.bat` **chỉ bật mặc định khi người thật bị chặn nhầm ≤ 5 % sau lần thử lại** (đo ở DA1 phần E) |
| Lưu vector | `face_samples.embedding` BLOB | Giữ BLOB làm **nguồn chính**, thêm cột phiên bản mô hình; **trên MariaDB** thêm bảng `mau_mat_vector` cột `VECTOR(512)` + `VECTOR INDEX` (cosine) | Hai cách so khớp `bo_nho` / `mariadb_vector`, test chứng minh cho cùng kết quả |
| Phát hiện bảo hộ | YOLO11s, chỉ dùng ở cổng | Chỉ dùng ở phòng lab. **YOLO26s 3 lớp** (`Person`, `Hardhat`, `Safety-Vest`) train trên bộ ghép: bộ cũ + Ultralytics Construction-PPE + SH17 (`weights/ppe_26s_sh17`). Đối chứng: YOLO26s và YOLO11s 10 lớp train trên bộ cũ. **Đã chốt `ppe_26s_sh17` ngày 28/12/2026** bằng số đo trên tập ảnh phòng lab (đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào) | Suy luận qua **OpenVINO** (CPU Intel). Lớp vẫn tra theo tên |
| Theo dõi người | Không (cổng) | **ByteTrack / BoT-SORT** của Ultralytics, chỉ theo dõi lớp người | Khác `DE_TAI.md` cũ vì phòng lab có nhiều người đi lại |
| Thông báo | WebSocket | WebSocket (kênh chính) + **Zalo Bot API** (kênh phụ, gọi bằng `httpx`) | Token và chat id trong `.env` |
| Biên bản | — | **ReportLab** + font TTF Be Vietnam Pro (giấy phép OFL) để có tiếng Việt | Font đặt ở `assets/fonts/` kèm tệp giấy phép |
| Đổi cấu trúc CSDL | `create_all` + chặn khởi động khi thiếu cột | **Alembic**: mốc gốc khớp 11 bảng hiện có, mỗi giai đoạn một bản migration có bước quay lại | Sao lưu CSDL thật trước mỗi lần `upgrade` |

**Thư viện được phép thêm** (đã được duyệt, không cần hỏi lại): `onnxruntime`, `openvino`, `alembic`, `reportlab`, `httpx` (đã có khi test, nay thành phụ thuộc chạy).
Thư viện khác: hỏi trước. Ghim phiên bản trong `requirements.txt`.

**Mô hình mới** đặt ở `weights/` (không đưa vào git), có script tải, ghi nguồn và giấy phép trong `weights/NGUON_MO_HINH.md` (tệp duy nhất trong `weights/` được đưa vào git: `.gitignore` dùng `weights/*` và `!weights/NGUON_MO_HINH.md`).

## 5. Vai trò và quyền

Mỗi tài khoản **một vai trò** (`users.role`). Tổ trưởng gắn với **một tổ** (`users.team_id`) và chỉ thấy, chỉ thao tác trên công nhân của tổ mình.
Quyền kiểm tra ở **backend** (lỗi 403, câu tiếng Việt); giao diện chỉ ẩn nút và menu cho gọn. Tài khoản `admin` hiện có chuyển thành `quan_tri`; code vẫn coi giá trị cũ `admin` là `quan_tri` (để test và dữ liệu cũ chạy được).
`teams.leader_name` giữ nguyên làm tên hiển thị; quyền của tổ trưởng **chỉ** dựa vào tài khoản có `users.team_id`.

| Quyền | Quản trị `quan_tri` | Ban chỉ huy `ban_chi_huy` | Giám sát an toàn `giam_sat_an_toan` | Tổ trưởng `to_truong` | Nhân sự `nhan_su` | Bảo vệ `bao_ve` |
|---|---|---|---|---|---|---|
| Xem công nhân, tổ đội | Có | Có | Có | Tổ mình | Có | Không |
| Thêm, sửa công nhân, nhà thầu, tổ đội, hợp đồng | Có | Không | Không | Không | Có | Không |
| Đồng ý và mẫu khuôn mặt (dữ liệu sinh trắc) | Có | Không | Không | Không | Có | Không |
| Chứng chỉ, huấn luyện an toàn | Có | Xem | Có | Xem tổ mình | Có | Không |
| Cấp phát đồ bảo hộ: theo quyền Chứng chỉ, huấn luyện an toàn | Có | Xem | Có | Xem tổ mình | Có | Không |
| Khám sức khoẻ: **chi tiết** (dữ liệu sức khoẻ) | Có | Không | Không | Không | Có | Không |
| Điều kiện vào làm (chỉ màu và lý do chung) | Có | Có | Có | Tổ mình | Có | Có |
| Xem bảng công, lịch sử lượt cổng | Có | Có | Không | Tổ mình | Có | Lượt hôm nay |
| Chấm công tay (thêm, sửa, huỷ phiên), xác nhận không phép | Có | Không | Không | Không | Có | Không |
| Đề nghị phép, đề nghị tăng ca | Có | Không | Không | Tổ mình | Có | Không |
| Duyệt phép | Có | Có | Không | Không | Có | Không |
| Duyệt tăng ca | Có | Có | Không | Không | Không | Không |
| Phân ca | Có | Không | Không | Tổ mình | Có | Không |
| Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản | Có | Không | Không | Không | Không | Không |
| Màn hình cổng | Có | Có | Có | Có | Có | Có |
| Xem giám sát trực tiếp | Có | Có | Có | Không | Không | Không |
| Xem sự kiện vi phạm | Có | Có | Có | Tổ mình | Không | Không |
| Xác minh vi phạm, lập biên bản | Có | Không | Có | Không | Không | Không |
| Đánh giá lượt cổng đúng / báo nhầm | Có | Không | Không | Không | Có | Có |
| Báo cáo, xuất Excel | Có | Có | Có (an toàn) | Tổ mình | Có | Không |

Người tạo phép có quyền duyệt thì phép được duyệt ngay (giữ hành vi cũ và các test cũ).

## 6. Quy tắc nghiệp vụ mới

### 6.1. Cổng chỉ khuôn mặt (`gate.che_do: chi_khuon_mat`)
1. **Chờ:** YuNet trên ảnh thu nhỏ; có mặt đủ lớn trong khoảng x của vùng cổng `cong_nhanh.trigger_frames` khung liên tiếp → bắt đầu lượt.
2. **Lượt:** trong tối đa `cong_nhanh.thoi_gian_toi_da_s`, lấy tối đa `cong_nhanh.so_khung_toi_da` khung. Mỗi khung: YuNet khung đầy đủ; **mặt chính** = mặt rộng nhất có tâm trong khoảng x của vùng và rộng ≥ `face.min_face_px`; đếm mặt cho luật nhiều người (giữ `count_faces_in_zone`); điểm chất lượng; **chống giả mạo** trên mặt chính.
   Đủ `cong_nhanh.so_khung_nhan_dang` khung tốt và chống giả mạo đã kết luận → **kết thúc sớm**.
3. **Nhận dạng** chỉ trên `so_khung_nhan_dang` khung tốt nhất (AuraFace tốn thời gian nhất).
4. **Kết quả lượt:** `ppe_checks.result = KHONG_KIEM_TRA` (mới), hoặc `NHIEU_NGUOI` theo luật nhiều mặt. Chống giả mạo **hai bước** khi điểm "thật" trung bình < `chong_gia_mao.nguong_that`:
   - **Lần đầu:** `face_status = NGHI_GIA_MAO` (mới), **không ghi công**, màn hình **vàng** "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera"; chưa coi là giả mạo.
   - **Hai lượt nghi giả mạo liên tiếp ở cùng cổng trong `chong_gia_mao.thu_lai_giay` (30 giây):** `face_status = GIA_MAO` (mới), **không ghi công**, màn hình **đỏ** "Không xác thực được khuôn mặt. Mời gặp cán bộ", ảnh lưu để xem lại. Một lượt bình thường xen giữa hoặc quá 30 giây thì tính lại từ lần đầu.
5. **Ghi VÀO** cần: đã nhận ra; không `NGHI_GIA_MAO` / `GIA_MAO`; `result` là `DAT` **hoặc** `KHONG_KIEM_TRA`; đang làm và đã đồng ý; trong cửa sổ vào (theo ca của ngày, mục 6.5);
   **điều kiện vào làm** không đỏ, hoặc đỏ nhưng `dieu_kien.che_do = canh_bao` (mục 6.3). Ghi RA giữ quy tắc cũ, thêm: `NGHI_GIA_MAO` / `GIA_MAO` không ghi ra.
6. Màn hình cổng: tên, mã, giờ, câu ngắn, đọc bằng giọng `vi-VN`; **không hiện ảnh mặt mẫu đăng ký** (dữ liệu sinh trắc); ảnh chụp của lượt vừa xong được hiện trong lúc hiện kết quả. Không còn hướng dẫn đội mũ, mặc áo.
7. **Mục tiêu:** từ lúc thấy mặt đến lúc có kết quả **khoảng 1 giây** trên laptop; đo bằng `detail.tu_luc_thay_mat_ms` như hiện nay.

### 6.2. Đăng ký khuôn mặt chặt hơn
- Tối thiểu `dang_ky_mat.so_mau_toi_thieu` = 5 mẫu, chụp bằng **camera cổng**, nhìn thẳng và hơi nghiêng hai bên.
- Mỗi mẫu phải đạt: điểm YuNet ≥ `face.enroll_min_score`; rộng mặt ≥ `dang_ky_mat.rong_mat_toi_thieu_px`; đủ nét (độ nét Laplacian ≥ `dang_ky_mat.do_net_toi_thieu`);
  **chống giả mạo kết luận là mặt thật**.
- **Một người hai hồ sơ:** mẫu mới giống một công nhân **khác** ≥ ngưỡng nhận ra → từ chối, nêu mã người giống.
- **Mẫu lạc:** mẫu mới không giống các mẫu đã có của chính người đó (dưới ngưỡng) → từ chối.
- Không tự cập nhật mẫu từ các lượt ở cổng.
- Đổi mô hình nhận dạng: vector của mô hình cũ không so được với mô hình mới. Thử **tạo lại vector từ ảnh mẫu 112×112 đã lưu**; đánh giá lại; không đạt thì đăng ký lại.

### 6.3. Điều kiện vào làm
Một hàm duy nhất ở backend trả về `mau` (`xanh` / `vang` / `do`) và danh sách lý do tiếng Việt cho một công nhân ở một ngày:
- **Đỏ:** thiếu hoặc hết hạn chứng chỉ bắt buộc với nhóm huấn luyện của người đó; khám sức khoẻ quá hạn hoặc kết luận không đủ sức khoẻ
  (khi `dieu_kien.bat_buoc_kham_suc_khoe`); hợp đồng đã hết hạn (khi `dieu_kien.bat_buoc_hop_dong`).
- **Vàng:** không đỏ, nhưng có mục hết hạn trong `dieu_kien.bao_truoc_ngay` ngày tới.
- **Xanh:** còn lại.
- `dieu_kien.che_do`: `canh_bao` (mặc định: vẫn ghi công, màn hình thêm dòng nhắc) hoặc `chan` (đỏ thì không ghi VÀO, `action_reason = khong_du_dieu_kien`).
- Ở cổng **không nêu chi tiết sức khoẻ** (dữ liệu nhạy cảm): chỉ nói "Hồ sơ an toàn chưa đủ, mời gặp cán bộ". Chứng chỉ thì nêu được tên và ngày hết hạn.

Căn cứ để đặt dữ liệu mẫu (cán bộ vẫn sửa được trên web):
- NĐ 44/2016/NĐ-CP (sửa bởi NĐ 140/2018): 6 nhóm huấn luyện; nhóm 3 là công việc có yêu cầu nghiêm ngặt về an toàn, được cấp **thẻ an toàn**;
  giấy chứng nhận và thẻ an toàn có hạn **2 năm**; nhóm 4 huấn luyện định kỳ **hằng năm**.
- Luật ATVSLĐ 2015 Điều 21: khám sức khoẻ ít nhất **mỗi năm một lần**; nghề nặng nhọc, độc hại, nguy hiểm, người khuyết tật, chưa thành niên, cao tuổi: **6 tháng một lần**.
  Hệ thống dùng cờ `workers.kham_6_thang` do nhân sự đặt, không tự suy ra từ tuổi.

### 6.4. Phép có duyệt
`phep.trang_thai`: `cho_duyet`, `da_duyet`, `tu_choi`, `huy`. **Chỉ phép `da_duyet` có tác dụng** với trạng thái ngày và công.
Tổ trưởng đề nghị → ban chỉ huy / nhân sự / quản trị duyệt hoặc từ chối (bắt buộc lý do khi từ chối). Mỗi bước ghi `nhat_ky_cham_cong`.
Việc cần xử lý có thêm loại `phep_cho_duyet` cho người có quyền duyệt.

### 6.5. Ca, phân ca, ca qua đêm, ngày lễ, tăng ca
- **Ca của một công nhân trong một ngày:** `phan_ca` cá nhân của ngày đó → ca mặc định của tổ mà người đó thuộc **ngày đó** (`teams.ca_mac_dinh_id`) → ca mặc định hệ thống (ca `dang_dung` có id nhỏ nhất).
- **Ca qua đêm:** giờ kết thúc nhỏ hơn giờ bắt đầu; **ngày công là ngày bắt đầu ca**. Mọi phép tính dùng mốc ngày-giờ tuyệt đối, suy từ giờ của ca; cờ `is_overnight` do hệ thống tự đặt, không dùng khi tính.
- **Làm đêm:** phút làm trong khung 22:00–06:00 (Điều 106 BLLĐ 2019) tính riêng thành `phut_lam_dem` để xuất cho kế toán.
- **Ngày lễ** (`ngay_le`): không có phiên → `nghi_le`; có phiên → tính bình thường, cờ `lam_ngay_le`.
- **Tăng ca:** tổ trưởng đăng ký theo khoảng giờ tuyệt đối → duyệt. Chỉ thời gian **nằm trong khoảng tăng ca đã duyệt** mới thành `phut_tang_ca`;
  ngoài ca mà không có tăng ca được duyệt thì vẫn không tính như hiện nay. Có tăng ca được duyệt bắt đầu trước giờ ca thì cửa sổ VÀO mở từ đầu khoảng tăng ca.
- **Giới hạn khi duyệt** (Điều 107 BLLĐ 2019; số giờ đặt trong cấu hình `tang_ca`):
  - một ngày: tăng ca ≤ 50% số giờ làm bình thường của ca, và giờ ca + tăng ca ≤ 12 giờ;
  - một tháng ≤ 40 giờ; một năm ≤ 200 giờ, hoặc ≤ 300 giờ khi bật `tang_ca.cho_phep_300_gio` (một số ngành và trường hợp theo luật, doanh nghiệp phải thông báo bằng văn bản cho cơ quan lao động cấp tỉnh — hệ thống chỉ nhắc, không thay thủ tục này);
  - đạt `tang_ca.canh_bao_ty_le` (80%) giới hạn → cảnh báo; vượt → **không cho duyệt**, nêu rõ số giờ đã dùng và giới hạn.
- Hệ thống **không tính tiền** tăng ca, làm đêm, ngày lễ; chỉ xuất số phút trong bảng công và Excel.

Quy tắc thêm ở DA7 bước 1 (02/01/2027), chi tiết: `docs/LOGIC_CHAM_CONG.md`:
- **Cuối ca:** trong `attendance.khong_vao_cuoi_ca_phut` (30) phút cuối ca, cổng không tự ghi giờ VÀO (lý do `sap_het_ca`). Người quét lúc đó hoặc sau giờ làm mà chưa có giờ công thì được nhắc ở Việc cần xử lý, cán bộ thêm giờ bằng tay.
- **Ngày công từ nửa ca:** ngày công là 1 khi ngày có công và phút làm + phút công tác + phút phép tính công ≥ `attendance.nguong_ngay_cong` (0,5) × phút chuẩn của ca; không thì 0. Công quy đổi vẫn theo phút thực tế.
- **Công tác không qua cổng:** phép ra ngoài công việc có tính công, đã duyệt, phần trong giờ ca đạt ngưỡng trên → trạng thái `cong_tac`; hết ca mới tính công. Công tác ở đầu ca, cuối ca cũng tính vào phút công tác; đi muộn, về sớm vì công tác là có phép.
- **Phép trùng giờ:** phép mới chồng lên phép đang chờ duyệt hoặc đã duyệt cùng ngày thì bị từ chối. Có phép nghỉ cả ngày mà vẫn đi làm thì người duyệt phép thấy việc `nghi_phep_van_di_lam`; công của ngày không đổi.

Quy tắc thêm ở DA7 bước 2 (02/01/2027), chi tiết: `docs/LOGIC_CHAM_CONG.md`:
- **Giờ ra và giờ vào ở cổng:** lượt là giờ ra của phiên đang mở nếu còn trong ngày công đó, hoặc chưa quá hết ca + `missing_checkout_hours`, kể cả khi đã sang ngày khác. Không có phiên mở thì xét giờ vào của ca hôm nay và ca hôm qua; cả hai cùng nhận thì lấy ca có giờ vào gần lượt quét hơn.
- **Giờ nhập tay và giờ của phép** chỉ có giờ và phút. Với ca đêm, giờ trước điểm giữa của khoảng trống giữa hai ca là của sáng hôm sau (ca 22:00–06:00: trước 14:00).
- **Ca chưa hết thì chưa tính vắng**, kể cả khi đã qua nửa đêm.
- **Ngày ngừng việc** (`ngay_ngung_viec`: mưa bão…, cho một tổ hoặc cả công trường): không có phiên → `ngung_viec`; có phiên → đi muộn, về sớm coi là có phép, công vẫn theo phút làm thật.
- **Nghỉ lễ và ngừng việc** có ngày công 0, không thành vắng, không vào Việc cần xử lý.
- **Đổi tổ** tính từ ngày đổi. Bảng công lọc theo tổ dùng tổ của từng ngày: ngày ở tổ khác hiện `khac_to` ("Ở tổ khác") và không cộng vào tổng.
- **Nghỉ việc rồi đi làm lại:** ngày vắng của đợt cũ vẫn là vắng và vẫn chấm bù được.
- **Kiểm khi lưu ca:** giờ vào khác giờ hết ca, ca dài tối đa 16 giờ, giờ nghỉ nằm trong ca, giờ được vào sớm không lùi sang hôm trước.
- **Ngày lễ dương lịch cố định** thêm bằng `scripts/khoi_tao_ngay_le.py`: 01/01, 30/04, 01/05, 02/09, 24/11 (từ 2026), 27/07 (từ 2027). Tết Âm lịch, Giỗ Tổ, ngày nghỉ thứ hai của Quốc khánh và ngày nghỉ bù thì nhập tay. **24/11 và 27/07 là ngày mới, phải đối chiếu văn bản luật trước khi đưa vào báo cáo.**

Quy tắc thêm ở DA7 bước 3 (02/01/2027), chi tiết: `docs/LOGIC_CHAM_CONG.md`:
- **API và trang web của các phần trên đã có:** Ca làm, Phân ca, Lễ ngừng việc, ca mặc định của tổ, phép từ ngày đến ngày, chấm bù nhiều người, cột Excel. Không đổi CSDL, không đổi quy tắc tính công của bước 2.
- **Ngưng ca mặc định hệ thống** (trên web gọi là "Ca chung"): phải xác nhận đúng ca sẽ thay vào; thiếu hoặc sai thì từ chối.
- **Tổ trưởng phân ca từ hôm nay trở đi**, chỉ cho người đang thuộc tổ mình. Ngày đã qua do nhân sự hoặc quản trị sửa.
- **Xem trước khi phân ca:** cảnh báo khi ghi đè phân ca cũ, khi nghỉ giữa hai ca khác nhau dưới 12 giờ, khi ngày đó có phép theo giờ. Cảnh báo không chặn.
- **Ngày ngừng việc** do người có quyền chấm công tay (`cham_cong.sua`: nhân sự, quản trị) nhập. **Ngày lễ** do quản trị nhập (`cau_hinh.sua`).
- **Phép từ ngày đến ngày** (tối đa 31 ngày): mỗi ngày một dòng phép, tự bỏ ngày nghỉ hằng tuần và ngày lễ; duyệt, từ chối, huỷ được cả đợt.
- **Chấm bù nhiều người:** có một người không ghi được thì không ghi cho ai, câu báo nêu đủ mã và tên.

### 6.6. Giám sát phòng lab: danh tính
1. Chỉ theo dõi lớp người (`Person`). Mỗi track có trạng thái bảo hộ riêng.
2. **Ứng viên** để gắn tên: trước hết là công nhân **đang có phiên mở** (đã chấm công vào ở cổng). Phòng lab giới hạn tối đa 5 người cùng lúc.
3. Gắn tên khi có **≥ `giam_sat.so_khung_mat_toi_thieu` khung mặt tốt** cùng chỉ một người, đạt ngưỡng và khoảng cách với người thứ hai. Tên đã gắn giữ theo track.
4. **Bỏ tên** khi mất track, hoặc khi hai track cắt nhau mạnh (IoU ≥ `giam_sat.iou_cat_nhau`) — tránh đổi tên khi hai người đi chéo nhau.
5. Không đủ điều kiện gắn tên → **"chưa rõ danh tính"**. Thà ghi "chưa rõ" còn hơn gắn sai tên: tổ giám sát sẽ "Sửa người" khi xác minh.
6. Mặt rõ, không khớp ai đang có mặt: tìm trong toàn bộ mẫu. Khớp một công nhân → sự kiện `chua_cham_cong` (có mặt trong lab mà chưa chấm công);
   không khớp ai → sự kiện `nguoi_la`.

> **Quyết định của chủ dự án, 30/12/2026 (DA5a bước 8).** Chỗ nào khác các ý trên thì theo ghi chú này:
> - **`chua_cham_cong` không phải vi phạm an toàn.** Quên chấm công là việc của tổ trưởng và hành chính, nên chỉ nhắc ở trang Việc cần xử lý: không nằm trong
>   trang Vi phạm, không tính vào số vi phạm, không thông báo nổi, không ảnh, không clip, không tự cộng hay trừ công. DA6 không xác minh và không lập biên bản cho loại này.
> - **`nguoi_la` vẫn là vi phạm** như `thieu_bao_ho`, danh tính luôn là `chua_ro`.
> - **Gắn tên khi 3 trong 5 lần so khớp gần nhất cùng chỉ một người** (`so_khung_mat_toi_thieu`, `so_khung_mat_xet`), thay cho 3 lần không giới hạn. Người lạ giả lập
>   đứng 15 phút bị gắn nhầm tên trong khoảng 2% số lần mô phỏng, trước đó khoảng 85%. Số tạm; đã thử với một người lạ thật, hai buổi
>   30 và 31/12/2026, không lần nào bị gắn nhầm tên.
> - Quy tắc đầy đủ: `docs/GIAM_SAT_PHONG_LAB.md`.

### 6.7. Giám sát phòng lab: vi phạm
- Trong cửa sổ `giam_sat.cua_so_giay` (khoảng 3 giây), tỷ lệ khung thiếu một món ≥ `ty_le_thieu_bat` → bật vi phạm; chỉ tắt khi < `ty_le_thieu_tat` (có trễ để không nhấp nháy).
- Một vi phạm đang diễn ra của một track là **một sự kiện**; cùng người, cùng món, trong `giam_sat.chong_lap_phut` phút không tạo sự kiện mới.
- Mỗi sự kiện: ảnh minh chứng có vẽ khung, clip khoảng 10 giây (5 giây trước, 5 giây sau), món thiếu, danh tính và điểm.

### 6.8. Vi phạm → biên bản nhắc nhở
1. Phát hiện → sự kiện `cho_xac_minh` → thông báo web cho người có quyền xác minh, Zalo cho các chat id trong `.env` (`ZALO_CHAT_ID`).
2. Tổ giám sát xem ảnh, clip: **Đúng** / **Báo nhầm** (bắt buộc lý do) / **Sửa người** (chọn đúng công nhân; giữ lại người AI đoán để thống kê sai số).
3. Sự kiện **đúng** và đã có tên → lập **biên bản nhắc nhở** PDF (số biên bản, thời gian, địa điểm, người vi phạm, nội dung, ảnh, lần thứ mấy trong 30 ngày,
   mức xử lý, ý kiến người lao động, chữ ký người lập, người vi phạm, người chứng kiến).
4. In → ký → tải bản đã ký lên → `da_ky`.
5. **Mức theo số lần trong `vi_pham.cua_so_ngay` ngày** (tính sự kiện đúng): lần 1 `nhac_nho`; lần 2 `bao_to_truong` (báo tổ trưởng); từ lần 3 `de_xuat_xu_ly` (báo ban chỉ huy, đề xuất xử lý theo nội quy lao động).
6. Ghi rõ trên biên bản và trong báo cáo: đây là **biên bản nhắc nhở**, không phải quyết định kỷ luật. Kỷ luật (Điều 124: khiển trách; kéo dài thời hạn nâng lương ≤ 6 tháng; cách chức; sa thải)
   phải theo trình tự Điều 122 (chứng minh lỗi, có tổ chức đại diện người lao động, lập biên bản họp), thời hiệu Điều 123. **Không phạt tiền, không trừ lương** (Điều 127).

> **Quyết định của chủ dự án, 31/12/2026 (DA6).** Chỗ nào khác các ý trên thì theo ghi chú này; đầy đủ ở mục 13:
> - **Đếm lần tái phạm theo biên bản đã chốt, không theo số vi phạm** (thay điểm 5): lần thứ = 1 + số biên bản đã chốt của người đó có thời điểm vi phạm
>   trong `vi_pham.cua_so_ngay` ngày trước thời điểm vi phạm của biên bản này. Mức xử lý theo lần giữ như điểm 5.
> - **Một biên bản gồm được nhiều vi phạm của cùng một người** (thay điểm 3). Xác minh được nhiều vi phạm một lần.
> - **Giám sát an toàn ghi được vi phạm bằng tay** cho lỗi camera không thấy.
> - `chua_cham_cong` không xác minh, không lập biên bản, không thông báo, không đếm.

### 6.9. Dữ liệu cá nhân
- Dữ liệu sinh trắc học (vector, ảnh mặt) và dữ liệu sức khoẻ là **dữ liệu cá nhân nhạy cảm** (Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15, Nghị định 356/2025/NĐ-CP).
  Chỉ vai trò có quyền mới xem; không đưa vào log, sự kiện WebSocket, tin Zalo, tài liệu, git.
- Tin Zalo chỉ gồm: giờ, camera, lỗi vi phạm, tên (hoặc "Chưa rõ danh tính"), ảnh minh chứng đã làm mờ người khác, số vi phạm, đường dẫn tới trang xác minh
  (khi có `vi_pham.zalo.dia_chi_web`). Không gửi vector, điểm so khớp, clip, số điện thoại, dữ liệu sức khoẻ.
- Bật Zalo nghĩa là tên và ảnh vi phạm đi qua máy chủ của Zalo, ngoài máy của công trường. Mặc định tắt (`vi_pham.zalo.bat: false`); không muốn gửi ảnh thì đặt `kem_anh: false`.
- Ảnh và clip vi phạm có thời hạn lưu `giam_sat.luu_anh_ngay`; ảnh trong biên bản đã lập thì giữ cùng biên bản.
- Người đóng vai trong video thử nghiệm phải đồng ý bằng văn bản; xoá mẫu mặt của họ sau khi đánh giá xong.

## 7. Cơ sở dữ liệu: thay đổi

Mọi thay đổi qua Alembic. Không xoá cột cũ (chỉ thêm), trừ khi được duyệt. Mã trạng thái lưu bằng chữ không dấu như hiện nay; giao diện luôn hiện câu tiếng Việt.

| Bảng | Thay đổi | Giai đoạn |
|---|---|---|
| `face_samples` | thêm `model_version`, `dim`, `spoof_score`, `do_net` | DA1 |
| `mau_mat_vector` (chỉ MariaDB) | `sample_id` (PK, FK), `worker_id`, `vec VECTOR(512) NOT NULL`, `VECTOR INDEX (vec) DISTANCE=cosine` | DA1 |
| `ppe_checks` | giá trị mới: `result = KHONG_KIEM_TRA`, `face_status = GIA_MAO`, `action_reason = gia_mao / khong_du_dieu_kien`; số liệu chống giả mạo ghi vào `detail` | DA1, DA3 |
| `users` | `role` dùng 6 giá trị mục 5; thêm `team_id`, `telegram_chat_id` (DA6 đổi tên thành `zalo_chat_id`), `doi_mat_khau_luc` | DA2, DA6 |
| `phep` | `trang_thai` thêm `cho_duyet`, `tu_choi`; thêm `nguoi_duyet`, `thoi_diem_duyet`, `ly_do_tu_choi` | DA2 |
| `nhat_ky_he_thong` (mới) | nhật ký thao tác ngoài bảng công: tài khoản, hồ sơ, chứng chỉ, sức khoẻ, cấu hình, xác minh vi phạm, biên bản | DA2 |
| `nha_thau` (mới) | tên, mã số thuế, loại `chinh` / `phu`, người liên hệ, điện thoại, đang hoạt động | DA3 |
| `teams` | thêm `nha_thau_id` (DA3, chuyển dữ liệu từ cột chữ `contractor`, giữ cột cũ); `ca_mac_dinh_id` (DA7) | DA3, DA7 |
| `workers` | thêm `ngay_sinh`, `nhom_huan_luyen` (mặc định 4), `kham_6_thang` | DA3 |
| `loai_chung_chi`, `chung_chi` (mới) | loại: tên, nhóm áp dụng, thời hạn tháng; chứng chỉ: công nhân, loại, số hiệu, nơi cấp, ngày cấp, ngày hết hạn, ảnh scan, trạng thái | DA3 |
| `kham_suc_khoe` (mới) | ngày khám, nơi khám, kết luận `du` / `khong_du`, ghi chú, ngày khám tiếp | DA3 |
| `hop_dong` (mới) | số, loại `xac_dinh_thoi_han` / `khong_xac_dinh_thoi_han`, ngày bắt đầu, ngày kết thúc | DA3 |
| `cap_phat_bao_ho` (mới, nếu kịp) | món, cỡ, số lượng, ngày cấp, hạn thay, đã ký nhận | DA3 |
| `camera_giam_sat` (mới) | tên, nguồn, xoay, vùng (tỷ lệ 0–1), đồ bắt buộc, bật | DA5 |
| `su_kien_vi_pham` (mới) | camera (rỗng khi ghi bằng tay), loại (`thieu_bao_ho` / `nguoi_la` / `chua_cham_cong` / `ghi_tay`), công nhân (có thể rỗng), danh tính (`da_xac_dinh` / `chua_ro`), điểm, người AI đoán, món thiếu, bắt đầu, kết thúc, ảnh, clip, trạng thái (`cho_xac_minh` / `dung` / `bao_nham`), người và lúc xác minh, chi tiết JSON. DA6 thêm: `loai_ghi_tay`, `mo_ta`, `nguoi_ghi`, `ly_do_xac_minh`, `bien_ban_id` | DA5, DA6 |
| `bien_ban` (mới) | số (duy nhất, rỗng khi còn nháp), công nhân (xoá công nhân thì về rỗng), thời điểm vi phạm, lần thứ, mức xử lý, nội dung, ý kiến người lao động, người chứng kiến, trạng thái (`nhap` / `cho_ky` / `da_ky` / `huy`), lý do huỷ, người lập, lúc tạo, lúc chốt, lúc ký, `thong_tin` (JSON chụp mã, tên, tổ, nhà thầu, danh sách vi phạm lúc chốt), ảnh, tệp PDF, bản đã ký. Một biên bản gồm nhiều vi phạm qua `su_kien_vi_pham.bien_ban_id` | DA6 |
| `thong_bao` (mới) | kênh (`web` / `zalo`), người nhận (`user_id` hoặc `chat_id`), loại, tiêu đề, nội dung, đường dẫn, sự kiện và biên bản (xoá theo), trạng thái, số lần thử, lúc thử lại, lỗi cuối, lúc tạo, lúc xong | DA6 |
| `shifts` | thêm `dang_dung`; `is_overnight` do hệ thống tự đặt theo giờ | DA7 bước 2 |
| `phan_ca` (mới) | công nhân, ngày, ca, người tạo, lúc tạo; duy nhất (công nhân, ngày) | DA7 bước 2 |
| `ngay_le` (mới) | ngày (duy nhất), tên | DA7 bước 2 |
| `ngay_ngung_viec` (mới) | ngày, tổ (rỗng = cả công trường), lý do, người tạo, lúc tạo | DA7 bước 2 |
| `lich_su_to` (mới) | công nhân, tổ (có thể rỗng), từ ngày, đến ngày, người đổi, lúc tạo. Chỉ giữ các đợt đã qua; tổ hiện tại vẫn ở `workers.team_id` | DA7 bước 2 |
| `dot_lam_viec` (mới) | công nhân, ngày vào làm, ngày nghỉ việc. Chỉ giữ các đợt đã qua; đợt hiện tại vẫn ở `workers` | DA7 bước 2 |
| `attendance` | thêm `phut_lam_dem`, `ca_nghi_tuan` (ngày nghỉ tuần chép từ ca); khoá duy nhất đổi thành (công nhân, ngày), một người một ngày một dòng. Bước 4 thêm `phut_tang_ca` | DA7 bước 2, 4 |
| `dang_ky_tang_ca` (mới) | công nhân, ngày công, từ, đến (ngày-giờ), lý do, trạng thái duyệt, người đề nghị, người duyệt | DA7 bước 4 |

## 8. Tham số cấu hình mới (`configs/settings.yaml`, giá trị ban đầu)

Giá trị có ghi "hiệu chỉnh" phải đo rồi mới chốt; ghi kết quả đo vào nhật ký quyết định. Số khung (`cong_nhanh`,
`chong_gia_mao.so_khung_toi_thieu`) và khối `face` đã sửa theo giá trị hiện tại ngày 2026-12-23 (mục 13).

```yaml
camera:
  backend: msmf                    # thêm ở DA0; webcam laptop: MSMF 30 khung/giây, DSHOW 10
gate:
  che_do: chi_khuon_mat            # chi_khuon_mat | khuon_mat_bao_ho (chế độ cũ). DA0 tạm đặt khuon_mat_bao_ho; đổi sau khi DA1 được duyệt
cong_nhanh:                        # chỉ dùng khi che_do = chi_khuon_mat
  trigger_frames: 2
  thoi_gian_toi_da_s: 0.8
  so_khung_toi_da: 6                # 2026-12-23 (mục 13): ban đầu 5
  so_khung_nhan_dang: 3             # 2026-12-23 (mục 13): ban đầu 2
  dung_som: true
  cooldown_seconds: 3
face:
  recognizer: w600k_r50            # sface | auraface | w600k_r50 (2026-12-23, mục 13); triển khai thương mại: sface
  engine: openvino                 # onnxruntime | openvino (cho mô hình ONNX: w600k_r50, AuraFace)
  auraface_model: null              # tuỳ chọn
  w600k_r50_model: weights/face/buffalo_l/w600k_r50.onnx
  threads: 4                       # số luồng cho ONNX Runtime / OpenVINO (w600k_r50, AuraFace, MiniFASNet); khác face.opencv_threads (YuNet, SFace)
  match_backend: bo_nho            # bo_nho | mariadb_vector
  top_k_mau: 50
  nguong:                          # mỗi mô hình một bộ ngưỡng
    sface: {match_threshold: 0.40, match_margin: 0.05}
    auraface: {match_threshold: null, match_margin: null}   # hiệu chỉnh ở DA1; null thì không cho chạy auraface
    w600k_r50: {match_threshold: 0.31, match_margin: 0.10}  # tạm (4 người); hiệu chỉnh chính thức khi ≥ 8–10 người
chong_gia_mao:
  bat: false                       # DA1 bật sau khi cài xong và được duyệt
  model: null                      # DA1 điền đường dẫn tệp sau khi tải
  ty_le_cat: 2.7
  nguong_that: 0.7                 # hiệu chỉnh
  so_khung_toi_thieu: 4            # 2026-12-23 (mục 13): ban đầu 2
dang_ky_mat:
  so_mau_toi_thieu: 5              # chỉ áp cho đăng ký ("đủ mẫu"); nhận diện vẫn cần tối thiểu face.min_samples = 3
  rong_mat_toi_thieu_px: 80        # hiệu chỉnh theo camera laptop
  do_net_toi_thieu: null           # hiệu chỉnh: phương sai Laplacian của ảnh mặt 112×112
dieu_kien:
  che_do: canh_bao                 # canh_bao | chan
  bao_truoc_ngay: 30
  bat_buoc_kham_suc_khoe: true
  bat_buoc_hop_dong: false
tang_ca:
  ty_le_toi_da_ngay: 0.5
  gio_toi_da_ngay_gom_ca: 12
  gio_toi_da_thang: 40
  gio_toi_da_nam: 200
  gio_toi_da_nam_dac_biet: 300
  cho_phep_300_gio: false
  canh_bao_ty_le: 0.8
lam_dem: {tu: "22:00", den: "06:00"}
giam_sat:
  bat: false
  nguon: "1"                      # số webcam hoặc tệp video; camera IP: URL RTSP có mật khẩu đặt GIAM_SAT_SOURCE trong .env
  model: weights/ppe_26s_sh17/weights/best.pt   # đã chốt 28/12/2026 bằng tập ảnh phòng lab (DA4)
  backend: openvino                # pytorch | openvino (2026-12-28, mục 13); openvino ghim CPU, đặt torch 1 luồng cho cả
                                   # tiến trình: cổng chế độ cũ khuon_mat_bao_ho (YOLO PyTorch) chạy cùng lúc sẽ chậm hơn
  imgsz: 640
  conf: 0.35
  conf_theo_lop: {}                # ghi đè theo tên lớp, ví dụ {Hardhat: 0.30}; DA4 đề xuất
  fps: 5
  tracker: bytetrack.yaml          # bytetrack.yaml | botsort.yaml
  cua_so_giay: 3.0
  ty_le_thieu_bat: 0.7
  ty_le_thieu_tat: 0.4
  min_face_px: 36                  # hiệu chỉnh theo webcam giám sát
  so_khung_mat_toi_thieu: 3
  iou_cat_nhau: 0.3
  chong_lap_phut: 5
  clip_truoc_giay: 5
  clip_sau_giay: 5
  luu_anh_ngay: 90
  so_nguoi_toi_da: 5
vi_pham:
  cua_so_ngay: 30
  dia_diem: "Phòng lab"
  don_vi: "Ban chỉ huy công trường"
  zalo:                            # 2026-12-31 (mục 13), thay telegram. ZALO_BOT_TOKEN, ZALO_CHAT_ID đặt trong .env
    bat: false
    so_lan_thu: 5
    cho_anh_giay: 10               # chờ ảnh minh chứng bấy nhiêu giây rồi mới gửi; không có ảnh thì gửi chữ
    gian_cach_chua_ro_phut: 5      # người chưa rõ tên, người lạ: mỗi camera tối đa một thông báo trong bấy nhiêu phút
    kem_anh: true
    dia_chi_web: null              # địa chỉ web mà điện thoại mở được; null thì tin không có đường dẫn
```

## 9. Giai đoạn

Làm lần lượt. **Hết mỗi giai đoạn: chạy toàn bộ test, báo cáo, commit, dừng chờ xác nhận.**

| Mã | Nội dung | Prompt |
|---|---|---|
| DA0 | Chuẩn bị: nhánh, sao lưu, Alembic, đo mốc, thử hai camera cùng lúc | `PROMPT_DA0_CHUAN_BI.md` |
| DA1 | Lõi khuôn mặt mới, cổng chỉ khuôn mặt, chống giả mạo, MariaDB Vector | `PROMPT_DA1_KHUON_MAT.md` |
| DA2 | Phân quyền 6 vai trò, tài khoản, duyệt phép, nhật ký hệ thống | `PROMPT_DA2_PHAN_QUYEN.md` |
| DA3 | Nhà thầu, hồ sơ an toàn, sức khoẻ, hợp đồng, điều kiện vào làm | `PROMPT_DA3_HO_SO_DIEU_KIEN.md` |
| DA4 | Mô hình phát hiện bảo hộ cho phòng lab: nguồn gốc 3 mô hình, OpenVINO, tốc độ, tập ảnh phòng lab 8 video, chọn mô hình | `PROMPT_DA4_YOLO26.md` (bản 3) + `PROMPT_DA4_DOI_TAP_LAB.md` + `train_yolo26s_colab.ipynb` + `train_yolo26s_ghep_sh17_colab.ipynb` |
| DA5 | Giám sát phòng lab: camera, tracking, bảo hộ theo người, danh tính | `PROMPT_DA5_GIAM_SAT_LAB.md` |
| DA6 | Vi phạm, thông báo, xác minh, biên bản PDF, mức tái phạm | `PROMPT_DA6_VI_PHAM_BIEN_BAN.md` |
| DA7 | Nhiều ca, phân ca, ca qua đêm, ngày lễ, tăng ca | `PROMPT_DA7_CA_TANG_CA.md` |
| DA8 | Đánh giá, tài liệu báo cáo, kịch bản demo | `PROMPT_DA8_DANH_GIA_TAI_LIEU.md` |

Tình trạng ngày 02/01/2027: **DA0 đến DA6 đã đóng**. Thứ tự làm tiếp: DA7 → dùng thử cả web một ngày → họp sắp xếp lại giao diện, làm trang cấu hình camera (`docs/VIEC_TREO.md` việc 24) → DA8.

## 10. Đánh giá (số liệu cho báo cáo)

Không bịa số. Mọi con số trong báo cáo phải có tệp kết quả gốc trong `docs/bao_cao/ket_qua_goc/`.

| Hạng mục | Dữ liệu | Chỉ số |
|---|---|---|
| Nhận dạng ở cổng | 10–15 người đăng ký, mỗi người ~10 lượt (ánh sáng, đội/không đội mũ); ≥ 10 người lạ × 5 lượt | Nhận đúng, không nhận ra, **người lạ bị nhận nhầm (mục tiêu 0)**; so SFace, AuraFace, buffalo_l |
| Kiểm tra cài đặt mô hình | LFW (cặp ảnh công khai) | Độ chính xác xác minh, đối chiếu số công bố |
| Chống giả mạo | ≥ 50 lần tấn công (ảnh in, ảnh trên điện thoại, video phát lại) + ≥ 50 lượt người thật | Tỷ lệ tấn công lọt, tỷ lệ người thật bị từ chối |
| Tốc độ cổng | 100 lượt trên laptop | Thời gian thấy mặt → kết quả (trung bình, trung vị, lớn nhất), CPU |
| Phát hiện bảo hộ | **Tập ảnh phòng lab `lab_test` (trọng tài chính, không dùng khi huấn luyện)**: 8 video quay ngày 28/12 bằng camera Imou ở vị trí giám sát, tối đa 15 ảnh mỗi video, không xét ánh sáng; phụ: test bộ cũ (trùng ảnh gốc với train, chỉ để so), phần sạch của bộ cũ, test Ultralytics, test SH17 | mAP50, mAP50-95, recall 3 lớp `Person`/`Hardhat`/`Safety-Vest`, khoảng tin cậy lấy lại theo video, bảng theo từng video; ms/khung PyTorch / OpenVINO |
| Giám sát vi phạm | Video kịch bản 30–60 phút, 3–5 người, có đáp án từng lần vi phạm | Tỷ lệ bắt được, giây đến khi cảnh báo, % gắn đúng tên / chưa rõ / **gắn sai (mục tiêu 0)**, báo nhầm mỗi giờ, FPS, CPU khi chạy cùng cổng |
| Nghiệp vụ | Test tự động | Điều kiện vào làm, tăng ca, phân quyền, biên bản; **350 test cũ vẫn qua** trên SQLite và MariaDB |

## 11. Quy tắc làm việc cho trợ lý AI

1. Đọc `DE_TAI_DO_AN.md`, `DE_TAI.md`, `docs/LOGIC_CHAM_CONG.md` và **code hiện có** trước khi viết. Tái sử dụng hàm đã chạy được; không viết lại.
2. Làm **đúng một giai đoạn** mỗi lần. Hết giai đoạn: tóm tắt, cách chạy thử, kết quả đo, quyết định nhỏ đã tự chọn, **dừng chờ xác nhận**.
3. **Mọi test cũ phải vẫn qua** trên SQLite và MariaDB (`TEST_DATABASE_URL`). **Không sửa kỳ vọng (phần `assert`) của test cũ.** Phần chuẩn bị dữ liệu của test chỉ sửa khi bắt buộc, và liệt kê trong báo cáo. Đổi giá trị mặc định làm test cũ hỏng
   vì test đọc `settings.yaml` → cho test đó dùng cấu hình cố định với giá trị cũ, ghi rõ trong báo cáo. Code mới phải có test.
4. **Mọi chức năng mới nằm sau cờ cấu hình**; tắt cờ thì hệ thống chạy như trước.
5. Đổi cấu trúc CSDL chỉ bằng **Alembic**, có `downgrade`. **Sao lưu CSDL thật** (`mysqldump`/`mariadb-dump`) trước khi `upgrade`. Test migration trên CSDL test riêng trước.
6. Không đưa `.env`, mật khẩu, token, vector khuôn mặt, dữ liệu sức khoẻ, địa chỉ camera, trọng số mô hình, ảnh, video vào git hay tài liệu.
7. **Không** dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`. Làm trên nhánh `do-an`. Commit sau mỗi giai đoạn, thông điệp rõ ràng.
8. Chỉ một trợ lý sửa `frontend/` tại một thời điểm. Giao diện theo **hệ thống thiết kế v2** đã có; không emoji; không lộ mã kỹ thuật (`KHONG_KIEM_TRA`, `cho_xac_minh`…) trên giao diện.
9. Chạy thử thật trước khi báo xong. Không chạy được thì nói rõ lỗi. **Không bịa số liệu**; số chưa đo thì ghi "chưa đo".
10. Không xoá file cũ; cần bỏ thì chuyển vào `_old/` (tạo lại thư mục nếu chưa có) và báo.
11. Giải thích ngắn gọn bằng tiếng Việt, đủ để chủ dự án hiểu và bảo vệ được.
12. Thông tin pháp lý trong file này là căn cứ để thiết kế, không phải tư vấn pháp lý; giao diện và báo cáo ghi "theo quy định hiện hành, cần đối chiếu văn bản gốc".

## 12. Kịch bản demo (khoảng 7 phút)

1. Đăng nhập **Nhân sự**: thêm công nhân, ghi nhận đồng ý, chụp 5 mẫu (một mẫu bị từ chối vì mờ hoặc vì giống người khác). Nhập thẻ an toàn nhóm 3 còn 10 ngày hết hạn.
2. **Cổng**: người đó nhìn camera laptop → xanh trong khoảng 1 giây, có dòng nhắc "thẻ an toàn hết hạn sau 10 ngày". Người lạ → vàng. Giơ ảnh trên điện thoại → đỏ "không xác thực được khuôn mặt".
3. Đổi `dieu_kien.che_do = chan`, một công nhân có thẻ đã hết hạn → đỏ, không ghi công.
4. **Phòng lab**: hai người đã chấm công đi vào vùng webcam giám sát, tên hiện trên khung. Một người tháo mũ → sau khoảng 3 giây có cảnh báo trên web, và tin Zalo nếu có Internet.
5. Đăng nhập **Giám sát an toàn**: xem ảnh, clip → Đúng → lập biên bản PDF (lần 2 trong 30 ngày → "báo tổ trưởng") → in.
6. Đăng nhập **Tổ trưởng**: chỉ thấy tổ mình; đăng ký tăng ca vượt giới hạn tháng → ban chỉ huy không duyệt được, hệ thống nêu số giờ.
7. Bảng công tháng có cột tăng ca, làm đêm; tổng quan có thẻ vi phạm hôm nay, chứng chỉ sắp hết hạn.
Dự phòng: cả hai camera chạy từ file video quay sẵn.

## 13. Nhật ký quyết định

**2026-12-22 (sau góp ý của giảng viên ở buổi kiểm tra tiến độ):**
- Cổng chỉ chấm công bằng khuôn mặt; kiểm tra bảo hộ chuyển sang giám sát trong phòng lab.
- Đổi lõi: AuraFace (nhận dạng), MiniFASNet (chống giả mạo), MariaDB Vector (lưu và tìm vector), YOLO26s + OpenVINO (phòng lab), ByteTrack/BoT-SORT (theo dõi).
- Phân quyền: một vai trò mỗi tài khoản, ma trận quyền viết trong code (`app/quyen.py`), không làm bảng vai trò riêng — đủ cho 6 vai trò, dễ test, dễ giải thích.
- Không tính lương, không phạt tiền, không tự kỷ luật; hệ thống dừng ở biên bản nhắc nhở và đề xuất.

**2026-12-22 (sau DA0, trả lời 17 điểm trong báo cáo DA0):**
1. Ngưỡng nhận dạng: từ DA1, `face.nguong.<mô hình>` là nguồn chính; thiếu khối này thì đọc `face.match_threshold` / `match_margin` cũ.
2. `face.threads` là số luồng cho ONNX Runtime / OpenVINO; `face.opencv_threads` giữ cho YuNet, SFace.
3–4. Đồng ý: `chong_gia_mao.bat = false`, đường dẫn mô hình `null` cho tới DA1.
5. `dang_ky_mat.so_mau_toi_thieu = 5` chỉ áp cho đăng ký mới; nhận diện vẫn cần tối thiểu 3 mẫu (`face.min_samples`). Công nhân có 3–4 mẫu vẫn được nhận, giao diện nhắc bổ sung cho đủ 5.
6. `.gitignore`: `weights/*` và `!weights/NGUON_MO_HINH.md`.
7. Bộ prompt đưa vào repo ở `prompt_dai_tu/`.
8. Giữ quy tắc chuyển vào `_old/`; tạo lại thư mục khi cần.
9. Giữ cột `teams.leader_name` làm tên hiển thị; quyền tổ trưởng chỉ dựa vào `users.team_id`.
10. Code coi `admin` là `quan_tri`, để test cũ không phải đổi. Nếu buộc phải sửa phần chuẩn bị dữ liệu của test thì được, **không sửa `assert`**, liệt kê trong báo cáo.
11. "Không hiện ảnh mặt mẫu" chỉ áp cho ảnh mẫu đăng ký. Màn hình cổng được hiện **ảnh chụp của lượt vừa xong** trong lúc hiện kết quả; danh sách hoạt động gần nhất ở cổng không hiện ảnh.
12. `seed_demo.py --reset` **chặn hẳn** với CSDL không có chữ `test` hoặc `demo` trong tên.
13–17. Đồng ý như đề xuất trong báo cáo DA0 (tên bảng theo mục 7; thêm `camera.backend`, mặc định MSMF; 10 lượt chỉ là mốc, đánh giá chính thức ở DA8; thứ tự cột theo CSDL thật; bộ báo cáo 02/11 để nguyên tới DA8).
- `reportlab`: dùng bản không đòi nâng Pillow (4.5.1 theo kiểm kê DA0).
- Mốc trước đại tu: chế độ cổng cũ, 10 lượt bằng webcam laptop, thấy mặt → kết quả trung bình 1816 ms; lúc kiểm tra dùng khoảng 5,2 nhân CPU (94% cả máy). Đây là lý do phải bỏ YOLO ở cổng để còn CPU cho giám sát.

**2026-12-23 (DA1, quyết định sau báo cáo C.5; số liệu gốc ở `docs/bao_cao/ket_qua_goc/`):**
1. **Nhận dạng: giữ SFace làm mặc định**, thay dòng "Đổi lõi: AuraFace" ngày 2026-12-22. AuraFace v1 là bộ nhận dạng tuỳ chọn (`face.recognizer: auraface`), chạy bằng **OpenVINO** nếu được chọn. Lý do (báo cáo `bao_cao_c5_da1_20261222.md`):
   - LFW 6.000 cặp, tìm mặt YuNet và căn `alignCrop` như ở cổng, không lật: SFace 99,32 %, AuraFace 99,18 %; có lật: 99,42 % và 99,40 % (công bố 99,40 % và 99,65 %). Ở ngưỡng không nhận nhầm người lạ (TAR @ FAR 0): 97,5 % và 96,6 %. d' trên LFW: 5,53 và 5,34. Tệp: `lfw/20261223_004452_danh_gia_lfw.md`; thử kênh BGR: `lfw/20261223_010045_danh_gia_lfw.md`.
   - Dữ liệu dự án (24 ảnh mẫu của 4 công nhân, 102 ảnh cắt từ video `cong_gia_v1`): d' SFace 5,83, AuraFace 4,05. Tệp: `kiem_tra_auraface_20261222.md`, `kiem_tra_auraface_20261223.md`.
   - Thời gian nhận dạng 1 mặt: SFace 13,2 ms, AuraFace + OpenVINO 74,7 ms, AuraFace + ONNX Runtime 106,5 ms. Từ lúc thấy mặt tới lúc có vector (20 lượt mỗi tổ hợp): 285, 440, 466 ms; CPU khi kiểm tra 17 % và 33 % cả máy. Tệp: `do_cong_nhanh/20261222_233142_do_cong_nhanh.md`, `../do_truc_tiep/20261222_233445_do_truc_tiep.md`.
2. **w600k_r50 (InsightFace `buffalo_l`) chỉ để đánh giá:** tải riêng tệp nhận dạng, dùng chung bộ bọc ONNX với AuraFace, không cài gói `insightface`; cấu hình ứng dụng không chọn được (giấy phép phi thương mại). LFW 99,85 % (công bố 99,83 %), d' LFW 7,76, d' dữ liệu dự án 8,28. Tệp: `lfw/20261223_133735_danh_gia_lfw.md`, `kiem_tra_auraface_20261223.md`.
3. **Lật ngang ảnh của lượt cho SFace ở cổng: giữ** (`face.lat_ngang_cong: true`). Vector của lượt = chuẩn hoá(v(ảnh) + v(ảnh lật)); mẫu đăng ký giữ vector cũ. d' dữ liệu dự án 5,83 → 5,90; LFW 99,32 % → 99,45 %. Thời gian tăng 21,5 ms mỗi mặt (`do_cong_nhanh/20261223_134011_do_cong_nhanh.md`; lần đo khác lúc máy bận hơn: 32,3 ms), khoảng 65–97 ms mỗi lượt 3 mặt.
4. **Số khung:** `cong_nhanh.so_khung_nhan_dang` 3, `chong_gia_mao.so_khung_toi_thieu` 4, `cong_nhanh.so_khung_toi_da` 6.
5. **Chống giả mạo:**
   - Ghép MiniFASNet V2 (cắt 2,7) và V1SE (cắt 4,0) như repo gốc: cộng xác suất hai mô hình rồi chia 2. Tốn thêm khoảng 3 ms mỗi khung. Nguồn, giấy phép: `weights/NGUON_MO_HINH.md`.
   - Xử lý hai bước. Lượt đầu nghi giả mạo: màu vàng "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera", không ghi công, `face_status = NGHI_GIA_MAO`, lý do `chua_xac_thuc`. Lượt nghi giả mạo ngay sau một lượt nghi giả mạo **ở cùng cổng** trong `chong_gia_mao.thu_lai_giay` (30 giây): đỏ, `GIA_MAO`, lưu ảnh, không ghi công. Thay mục 6.1 điểm 4 (một bước).
   - Phần E đo lại: ≥ 30 lượt thật và ≥ 30 lần tấn công chia theo kiểu (ảnh điện thoại sát camera, ảnh điện thoại ở khoảng cách thường, ảnh in, video phát lại); báo chặn nhầm người thật (lần đầu và sau thử lại) và tỷ lệ lọt theo từng kiểu, theo ngưỡng. **Chỉ bật mặc định khi người thật bị chặn nhầm ≤ 5 % sau lần thử lại**; không đạt thì báo số để quyết.
6. **Thẻ Tổng quan:** "Nghi giả mạo" và "Không đủ điều kiện" là số riêng, không gộp vào "lượt không đạt"; "Không đạt bảo hộ" chỉ tính ở chế độ cổng cũ.
7. **Bảng `mau_mat_vector` (MariaDB):** một cột `VECTOR(512)` cho mọi mô hình; vector SFace 128 chiều thêm số 0 cho đủ 512 (cosine không đổi), cột `model_version` để chỉ so trong cùng mô hình. Mặc định `face.match_backend: bo_nho`: đo K15 (30 người × 5 mẫu) `bo_nho` khoảng 3 ms, `mariadb_vector` 38–88 ms mỗi lượt. `mariadb_vector` lấy ứng viên bằng `VECTOR INDEX` (HNSW, gần đúng) rồi tính lại điểm chính xác.
8. Mục 4 dòng "Chống giả mạo" và mục 6.1 điểm 4 đã sửa theo điểm 5 (sau khi DA1 được duyệt).

**2026-12-23 (DA1 được duyệt):**
1. `gate.che_do: chi_khuon_mat` là mặc định trong `configs/settings.yaml`; thiếu khoá thì vẫn chạy chế độ cũ. `chong_gia_mao.bat` vẫn `false` cho tới khi phần E đạt.
2. Ngưỡng SFace giữ 0,40 / 0,05. Đề xuất 0,43 / 0,10 / độ nét 282 (`hieu_chinh_nguong_sface_20261223.md`, 4 người, 24 mẫu) **chưa áp dụng**; hiệu chỉnh lại khi có ≥ 8–10 người đăng ký đủ 5 mẫu.
3. w600k_r50: đo thêm trên dữ liệu dự án (bổ sung báo cáo C.5), **chưa đưa vào ứng dụng**.
4. Việc còn treo của DA1 ghi ở `docs/VIEC_TREO.md`.

**2026-12-23 (DA1, chọn bộ nhận dạng w600k_r50):**
1. **Nhận dạng: w600k_r50 + OpenVINO là mặc định** (`face.recognizer: w600k_r50`, `face.engine: openvino`). Thay điểm 1–2 của mục "DA1, quyết định sau báo cáo C.5" và điểm 3 của mục "DA1 được duyệt"; SFace và AuraFace là bộ nhận dạng tuỳ chọn. Lý do: d' trên dữ liệu dự án 8,48 so với 5,90 của SFace (lật một phía như ở cổng), LFW 99,85 %; mỗi lượt chậm hơn SFace khoảng 0,2 giây, vẫn dưới 1 giây (`do_w600k_20261223.md`, báo cáo C.5 mục 9.6).
2. **Giấy phép:** InsightFace `buffalo_l` chỉ cho nghiên cứu phi thương mại. Đồ án là mục đích học tập nên được dùng. **Triển khai thương mại: đổi `face.recognizer` về `sface` hoặc mua giấy phép.** Ghi ở `weights/NGUON_MO_HINH.md`, `README.md`, `configs/settings.yaml`. Ứng dụng ghi một dòng log nhắc giấy phép mỗi lần khởi động với mô hình này.
3. `scripts/download_face_models.py` tải cả `w600k_r50.onnx` (không cần cờ `--buffalo-l` nữa); vẫn không cài gói `insightface`. Test cũ cố định `sface` trong `tests/fakes.py`, giống cách đã làm với chế độ cổng.
4. CSDL thật: sao lưu (`backups/safegate_20261223_175446.sql`) rồi tạo vector w600k_r50 từ 24 ảnh mẫu đã lưu của 4 công nhân (`scripts/tao_lai_vector.py --mo-hinh w600k_r50`); mẫu SFace giữ nguyên.
5. **Ngưỡng w600k_r50 tạm: 0,31 / 0,10** (`hieu_chinh_nguong_w600k_r50_20261223.md`: 4 người, 24 mẫu, chưa có ảnh người lạ; cặp khác người cao nhất 0,279; trên LFW, ngưỡng để không cặp khác người nào lọt là 0,25–0,27). Hiệu chỉnh chính thức khi có ≥ 8–10 người đăng ký đủ 5 mẫu (`docs/VIEC_TREO.md`).
6. Mục 8 sửa số khung theo giá trị hiện tại (3 / 4 / 6) và khối `face`. Đo 20 lượt thật với số khung mới (SFace, chống giả mạo bật, webcam laptop): từ lúc thấy mặt tới lúc có kết quả trung bình 660 ms, riêng lượt kiểm tra 527 ms (`../do_truc_tiep/20261223_173957_do_truc_tiep.md`).

**2026-12-23 (DA2 được duyệt):**
1. **Bảng quyền chính thức là bảng sinh từ `app/quyen.py` bằng `scripts/ma_tran_quyen.py`** (in ra màn hình; `--ghi` chép vào `docs/bao_cao/03_API_VA_GIAO_DIEN.md` mục 6.1, không sửa tay bảng đó). Mục 5 của tài liệu này là bảng gốc để đối chiếu; test Q2 (`tests/test_phan_quyen.py`) so hai bảng. Muốn đổi quyền: sửa `app/quyen.py`, chạy lại script, sửa test Q2 nếu mục 5 cũng đổi.
2. Dòng nào ở mục 5 có hai mức (ví dụ "Chứng chỉ: Có / Xem") tách thành hai mã `.xem` / `.sua`: `cong_nhan.xem` / `cong_nhan.sua`, `chung_chi.xem` / `chung_chi.sua`. Dòng gộp hai việc tách thành hai mã: `phep.de_nghi` / `tang_ca.de_nghi`.
3. Mã quyền tách thêm:
   - `luot.xem_hom_nay`: chỉ bảo vệ, xem lượt kiểm tra hôm nay; vai trò có `cham_cong.xem` xem được mọi ngày;
   - `tai_khoan.quan_ly` và `nhat_ky_he_thong.xem`: tách từ dòng "Cấu hình ca, ngày lễ, cổng, camera giám sát, tài khoản" (`cau_hinh.sua`); cả ba hiện chỉ Quản trị có;
   - `bao_cao.xem` (báo cáo chấm công, xuất Excel) và `bao_cao.an_toan` (báo cáo an toàn): tách từ dòng "Báo cáo, xuất Excel".
4. **Cột `users.phai_doi_mat_khau`** (NOT NULL, mặc định 0, migration `0003_phan_quyen`): bật khi quản trị tạo tài khoản hoặc đặt lại mật khẩu (mật khẩu tạm sinh ngẫu nhiên, trả về một lần). Khi bật, mọi API trả 403 "Bạn cần đổi mật khẩu trước khi tiếp tục", trừ `/api/toi`, `/api/toi/doi-mat-khau`, `/api/cau-hinh-web`, `/api/dang-xuat`. Tài khoản có từ trước DA2 không bị bắt đổi.
5. **Bảo vệ đăng nhập xong vào thẳng Màn hình cổng**; nút quay lại của Màn hình cổng dẫn tới Lịch sử kiểm tra (chỉ hôm nay).
6. Test migration không ghi cứng số bảng hay mã bản mới nhất: tên bảng, cột so với `Base.metadata`; bản mới nhất đọc từ Alembic (M5: chỉ một head, bản nào cũng có `downgrade`). Test kiểm riêng một bước ghi rõ mã hai đầu (K19: 0001 → 0002, Q15: 0002 → 0003). Thử thêm một bản rỗng `0004` thì các test này vẫn qua. Hai `assert` cũ phải sửa trong DA2 (`test_migrations` số bảng, K19) đã được duyệt.
7. Test giao diện Playwright (`giao_dien.spec.js`, `phan_quyen.spec.js`) chạy với cổng bật, nguồn hình là một video trong `data/raw/cong_gia_v1/`, ảnh lượt ghi ra thư mục tạm trong `runs/`; không còn bỏ qua lỗi 503 của ảnh camera.
8. `docs/VIEC_TREO.md` việc 6 xong: API mẫu mặt cần `mau_mat.quan_ly` (Quản trị, Nhân sự); vai trò khác không thấy điểm "thật", độ nét.
9. CSDL thật nâng lên `0003_phan_quyen` ngày 23/12/2026, sau khi sao lưu (`backups/safegate_20261223_200732.sql`) và thử nâng, hạ, nâng lại trên bản khôi phục.

**2026-12-24 (DA3 được duyệt, đóng DA3; báo cáo DA3 ngày 23/12/2026):**
1. **Giám sát an toàn mở được Việc cần xử lý và Tổng quan.** Mỗi thẻ và mỗi loại việc hiện theo quyền tương ứng; thẻ chấm công vẫn ẩn (backend không trả số liệu chấm công, lượt cổng cho người không có `cham_cong.xem`). `/api/tong-quan` cần `cham_cong.xem` hoặc `chung_chi.xem`; `/api/viec-can-xu-ly` thêm `chung_chi.xem`. Bảo vệ vẫn 403 ở cả hai. Sửa theo: test Q2 (bảng API đại diện) và Q14 (Giám sát an toàn: 403 → danh sách rỗng) trong `tests/test_phan_quyen.py`; menu Giám sát an toàn trong `frontend/tests/phan_quyen.spec.js` có thêm Tổng quan, Việc cần xử lý, trang mở đầu là Tổng quan.
2. **Mục chứng chỉ ở Việc cần xử lý** hiện cho người có `chung_chi.xem` (tổ trưởng: tổ mình); nút sửa chỉ có với `chung_chi.sua` (người chỉ xem thấy nút "Xem hồ sơ an toàn", tab không có nút thêm, sửa, thu hồi). Loại việc về khám chỉ hiện với `suc_khoe.chi_tiet`.
3. Đồng ý như báo cáo DA3: hợp đồng chỉ Quản trị và Nhân sự (xem và sửa cần `cong_nhan.sua`); cột `loai_chung_chi.ten_ngan`; loại việc `kham_khong_du`; Danh mục chứng chỉ là mục menu riêng; chứng chỉ có ngày cấp sau ngày xét chưa tính; kết quả điều kiện vào làm giữ tạm tối đa 600 giây. Sửa danh sách menu mong đợi trong `phan_quyen.spec.js` (thêm Nhà thầu, Danh mục chứng chỉ) được duyệt.
4. **Đổi cờ `kham_6_thang`**: tính lại `ngay_kham_tiep` của lần khám mới nhất theo cờ mới (kể cả khi ngày đó từng sửa tay; các lần cũ hơn giữ nguyên), xoá kết quả giữ tạm, ghi `nhat_ky_he_thong` (không ghi ngày, không ghi kết luận). Test H22.
5. `scripts/khoi_phuc_csdl.py` in được tiếng Việt khi cửa sổ lệnh hoặc ống dẫn không dùng UTF-8 (đổi luồng ra sang UTF-8, `scripts/mariadb_cli.in_duoc_tieng_viet`). Test `tests/test_sao_luu_csdl.py`.
6. **Cấp phát đồ bảo hộ** (mục 5 của prompt DA3) làm trong DA3: bảng `cap_phat_bao_ho` (migration `0004b_cap_phat_bao_ho`, thêm `nguoi_tao`, `tao_luc` như các bảng hồ sơ khác), tab Đồ bảo hộ, loại việc `bao_ho_den_han_thay`, cờ `cap_phat_bao_ho.bat` (mặc định bật). Lần cấp mới nhất của cùng món thay cho các lần trước; ngưỡng sắp đến hạn dùng `dieu_kien.bao_truoc_ngay`; không ảnh hưởng màu điều kiện vào làm. Quyền tạm dùng `chung_chi.xem` / `chung_chi.sua` vì mục 5 chưa có dòng riêng (**chờ xác nhận**). Test B1–B7.
7. CSDL thật: nâng lên `0004_ho_so_an_toan` ngày 23/12/2026 (sao lưu `backups/safegate_20261223_232033.sql`), chạy `scripts/khoi_tao_danh_muc.py` (2 loại chứng chỉ); nâng lên `0004b_cap_phat_bao_ho` ngày 24/12/2026 (sao lưu `backups/safegate_20261224_000353.sql`). Mỗi lần đều thử nâng, hạ, nâng lại trên bản khôi phục `test_khoi_phuc` rồi xoá bản đó. 4 công nhân đang làm hiện đỏ vì chưa nhập chứng chỉ, hồ sơ khám; chế độ `canh_bao` nên vẫn ghi công, màn hình cổng có dải nhắc.

**2026-12-27 (train lại mô hình bảo hộ trên Colab):**
- Bản 3 của bộ Construction Site Safety trên Roboflow lưu **tên lớp sai** (các dòng README), số lớp vẫn đúng. Thứ tự đúng `Mask, Safety-Vest, NO-Safety-Vest, Person, machinery, Safety-Cone, vehicle, Hardhat, NO-Mask, NO-Hardhat` đã xác minh bằng YOLO11s cũ (khớp 96–100% từng lớp) và lưới ảnh cắt.
- YOLO26s bộ cũ (`ppe_26s`, 100 epoch, AdamW lr 0,000714 tự chọn, 3,04 giờ T4). Trên test bộ cũ: mAP50 10 lớp 0,852 so với 0,829 của YOLO11s; TB 3 lớp dùng 0,870 so với 0,854; YOLO26s hơn ở cả 10 lớp, chủ yếu nhờ recall.
- **Rò rỉ dữ liệu:** 5.518 ảnh train chỉ từ 632 ảnh gốc (ảnh ghép 4 ô, tăng cường trước khi chia); 92% ảnh valid và 94% ảnh test trùng ảnh gốc với train. Trên 62 ảnh không trùng: mAP50 10 lớp YOLO26s 0,765, YOLO11s 0,746; TB 3 lớp 0,902 so với 0,864. Báo cáo không được dùng mAP test bộ cũ làm độ chính xác thực tế.
- Quyết định: thêm hai nguồn ảnh khác bộ cũ, train YOLO26s trên **bộ cũ + Ultralytics Construction-PPE (CC BY 4.0) + SH17 (CC BY-NC-SA 4.0, chỉ dùng học thuật, phải trích dẫn)**, giữ 3 lớp, notebook `train_yolo26s_ghep_sh17_colab.ipynb`, kết quả `ppe_26s_sh17`. Bỏ qua lần train chỉ ghép Ultralytics. Chọn mô hình cuối bằng tập ảnh phòng lab.
- Kết quả `ppe_26s_sh17` (100 epoch, MuSGD lr 0,01 tự chọn, T4; bị ngắt ở epoch 41 và giữa epoch 94, chạy tiếp bằng `resume`; tắt mosaic 10 epoch cuối). Val ghép 1.565 ảnh, `best.pt`: tất cả P 0,930 / R 0,816 / mAP50 0,867 / mAP50-95 0,656; Person 0,928 / 0,867 / 0,913 / 0,734; Hardhat 0,924 / 0,790 / 0,838 / 0,600; Safety-Vest 0,939 / 0,791 / 0,850 / 0,635. Recall tối đa khi hạ ngưỡng gần 0 (IoU 0,5): Person 0,955, Hardhat 0,882, Safety-Vest 0,893. Suy luận 3,1 ms/ảnh trên T4 (9,47 triệu tham số, 20,8 GFLOPs, file 20,3 MB). Không so trực tiếp với `ppe_26s` vì khác tập val; so sánh công bằng ở Bước 13 và tập phòng lab.
- Bước 13 (`so_sanh_mo_hinh_sh17.csv`, mAP50 / mAP50-95 trung bình 3 lớp): test_css (278 ảnh, rò rỉ với bộ cũ) YOLO11s 0,854/0,618, YOLO26s bộ cũ 0,870/0,634, YOLO26s SH17 0,874/0,637; test_css_sach (60 ảnh) 0,861/0,632, 0,902/0,662, 0,896/0,660; test_cppe (100 ảnh) 0,759/0,461, 0,818/0,530, 0,934/0,780; test_sh17 (810 ảnh) 0,490/0,282, 0,520/0,310, 0,789/0,591. Recall Hardhat trên test_sh17: 0,61 / 0,66 / 0,72. Kết luận: chọn `ppe_26s_sh17` làm mô hình ứng viên — ngang bộ cũ trên ảnh bộ cũ (chênh trên tập sạch nằm trong sai số của 60 ảnh), vượt xa trên hai nguồn ảnh mà mô hình bộ cũ chưa từng thấy. Lưu ý: test_cppe và test_sh17 cùng nguồn với dữ liệu train của mô hình SH17, nên phần thắng này thiên vị nó; trọng tài cuối là tập phòng lab.
- Kiểm tra 3 thư mục kết quả (27/12, 22:20): cả 3 hội tụ, không quá khớp; tên lớp trong cả 3 `best.pt` đúng; đã bỏ optimizer (khoảng 20 MB). `ppe_26s_sh17`: best = epoch 93, tổng 7,36 giờ T4 qua 3 phiên (1–40, 41–93, 94–100), chỗ nối khi chạy tiếp không bị tụt; 10 epoch tắt mosaic gần như không thêm điểm. Ma trận nhầm lẫn: các lớp hầu như không nhầm với nhau (≤3%), lỗi chủ yếu là sót (mũ 12%, áo 10%, người 4%); 66% báo nhầm là Person. F1 trung bình cao nhất 0,869 ở ngưỡng 0,355, phẳng trong khoảng 0,2–0,6 → ngưỡng khởi điểm 0,35. Lưu ý: 66% mũ và 64% áo trong tập val đến từ val bộ cũ (rò rỉ); test_sh17 chỉ có 83 mũ, 57 áo nên số từng lớp ở đó dao động lớn. SHA-256 `ppe_26s_sh17/weights/best.pt`: cdb33073e0195e0846ca66f2a2cfbaf91a354510e95baa43496fa70d170ca14c. **Chốt dùng mô hình này cho hệ thống**; `ppe_26s` giữ làm đối chứng. Tập phòng lab phải có ca âm: mũ bảo hiểm xe máy, mũ lưỡi trai, áo cam/vàng thường.
- Camera giám sát đổi sang camera IP **Imou IPC-C32SP** (mua 26/12), lấy hình qua RTSP trong mạng nội bộ (luồng chính `subtype=0` 2304×1296, luồng phụ `subtype=1`), đọc bằng FFmpeg qua TCP (`OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp`). Mật khẩu chỉ ở `.env` (`GIAM_SAT_SOURCE`). Webcam laptop vẫn dùng cho cổng; Rapoo C260 làm dự phòng.
- DA4 viết lại thành bản 2: chấm 3 mô hình trên tập ảnh phòng lab; nhãn gợi ý cho tập chấm điểm chỉ có `Person` (mũ, áo vẽ tay để không thiên vị mô hình nào); tập lab có cảnh `de_nham` (mũ bảo hiểm xe máy, mũ lưỡi trai, áo cam thường, cầm mũ trên tay). Bộ Ultralytics Construction-PPE bản 11/2026 gồm cả ảnh do máy tạo, thêm một lý do để lấy tập lab làm trọng tài.

**2026-12-28 (duyệt giữa kỳ DA4):**
1. **Nâng ultralytics 8.4.152 → 8.4.262** (bản đã train `ppe_26s_sh17`). So 50 khung, conf 0,25 (`so_phien_ban_yolo_20261228.md`): 8.4.262 mặc định **vẫn dùng NMS**, và 8.4.152 mặc định khớp nó 50/50; hai bản chạy `nms=False` cũng khớp nhau 50/50. Vậy phiên bản không làm đổi kết quả. Bản dự án (`nms=False`, PyTorch và OpenVINO) chỉ khớp mặc định 5/50 vì dùng **đầu ra khác** của YOLO26. Sau khi nâng: Y5 đạt 20/20 khung, B4 đạt 50/50 cả ba mô hình. Chọn đầu ra có NMS hay không NMS: **chờ quyết định**.
2. **`giam_sat.backend: openvino`**, ghim CPU.
3. torch 1 luồng chỉ đặt khi giám sát chạy backend openvino. Tác dụng cả tiến trình: cổng chế độ cũ `khuon_mat_bao_ho` (YOLO PyTorch) chạy cùng lúc sẽ chậm hơn; cổng `chi_khuon_mat` không dùng torch.
4. **Nhãn tập phòng lab gán theo vật:** mũ bảo hộ, áo phản quang nhìn thấy được thì gán `Hardhat` / `Safety-Vest`, dù đang đội, mặc, cầm tay, vắt vai hay để trên bàn. Có đội, có mặc hay không do DA5 xét theo vị trí trên người. Mũ bảo hiểm xe máy, mũ lưỡi trai, nón, áo thường màu cam hoặc vàng không gán. Bảng 3 của `so_sanh_yolo.py`: báo sai là box không khớp nhãn nào.
5. **Đầu ra YOLO26: không NMS** cho cả chấm chính thức, chỉnh ngưỡng và chạy thật (chốt mục 1). `so_sanh_yolo.py` vẫn chấm cả hai để đối chiếu; chỉ xem lại nếu tập phòng lab cho thấy đầu ra có NMS tốt hơn rõ.
6. **Đăng nhập camera RTSP qua cầu nối trong tiến trình** (`src/checkpoint/cau_noi_rtsp.py`): camera Imou đưa ra MD5 và SHA-256, FFmpeg của OpenCV không trả lời được nên luôn báo 401. Cầu nối chỉ nghe `127.0.0.1`, dùng thư viện chuẩn. Chi tiết: `docs/camera_rtsp.md`.

**2026-12-28 (đổi kế hoạch tập ảnh phòng lab):**
- Buổi A chỉ quay 8 video thay vì 21 (7 cảnh × 3 kiểu ánh sáng). Bỏ chiều ánh sáng: không đủ video cho từng kiểu, và tên tệp có tiền tố ánh sáng làm bảng so sánh trông như có so ánh sáng. Bỏ buổi B (`lab_tinh_chinh`) và buổi C (`lab_test_phong_hoc`).
- 8 video được xem lại từng đoạn và đặt tên theo nội dung: `du_do_01`, `thao_mu_01`, `thao_ao_01`, `quay_lung_01`, `dong_nguoi_01`, `de_nham_01`, `de_nham_02`, `khong_do_01`. Danh sách, mô tả, tên cũ ở `data/lab_video/danh_sach_video.csv`; `nhat_ky_buoi_A.csv` giữ làm lịch sử.
- Cắt tối đa 15 ảnh mỗi video, rải đều cả video. Khoảng tin cậy tính bằng bootstrap theo video, bảng chi tiết theo từng video.
- Giới hạn của tập lab: 1 buổi, 1 vị trí camera, 1 nhóm 4–5 người cùng quần áo; không có đèn yếu, không có mũ lưỡi trai. Camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo, trong khi 3 mô hình train không xoay ảnh (`degrees=0`, `perspective=0`). Nếu điểm thấp, ưu tiên chỉnh góc camera trước khi tinh chỉnh mô hình.

**2026-12-28 (chốt mô hình bảo hộ, DA4 mục E):**
- **Chốt `ppe_26s_sh17`** cho giám sát phòng lab. Chấm trên `lab_test` 115 ảnh, 8 video (`docs/bao_cao/ket_qua_goc/so_sanh_yolo_20261228.md`), đầu ra không NMS; Recall tính ở conf 0,35, IoU ≥ 0,5:

| Mô hình | mAP50 TB 3 lớp | Recall Person | Recall Hardhat | Recall Safety-Vest |
|---|---|---|---|---|
| `ppe_s` | 0,528 | 0,414 | 0,464 | 0,421 |
| `ppe_26s` | 0,498 | 0,532 | 0,464 | 0,112 |
| **`ppe_26s_sh17`** | **0,747** | **0,555** | **0,696** | **0,598** |

- Đạt cả hai điều kiện giữ mô hình (mAP50 trung bình và Recall `Hardhat` đều cao nhất). Hiệu Recall `Hardhat`, khoảng tin cậy 95% theo video: so với `ppe_s` 0,232 [0,138; 0,333], so với `ppe_26s` 0,232 [0,153; 0,333]; đều không chứa 0.
- **Tình trạng đáp án: nhãn do công cụ AI tạo, chưa có người soát.** Khung `Person` từ YOLO11x (COCO); mũ, áo từ YOLOE và dò màu; trợ lý AI xem ảnh rồi chọn, sửa. Không dùng 3 mô hình được chấm để tạo nhãn. Cả 115 ảnh được Submit trong Label Studio mà không sửa khung nào. Vì vậy không được ghi là "đáp án do người kiểm tra"; các con số có thể đổi khi soát lại. Khi soát xong phải chạy lại `scripts/xuat_nhan_lab.py` và `scripts/so_sanh_yolo.py`.
- Hạn chế: `ppe_26s_sh17` vẫn sót khoảng 45% người, 30% mũ, 40% áo ở conf 0,35. Sót áo hoặc mũ có thể thành báo oan ở DA5. Báo sai ít: 13 mũ (9 ở cảnh `de_nham`), 1 áo.
- Đề xuất, **chưa làm**: chỉnh góc camera (đặt ở cạnh phòng, chúc nhẹ) rồi quay vài video kiểm tra trước DA5.
- **Giữ đầu ra không NMS và conf 0,35.** Có NMS nhỉnh hơn ở `Hardhat` (hiệu F1 0,023, khoảng tin cậy [0,001; 0,061]) nhưng sát 0 và đáp án chưa soát; xem lại sau khi chỉnh camera.

**2026-12-28 (đóng DA4):**
- **Đáp án `lab_test`:** nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào. Nhãn không đổi nên không chấm lại; các con số và lựa chọn `ppe_26s_sh17` ở khối trên giữ nguyên. Tình trạng này thay câu "chưa có người soát" ở khối trên. Cách tạo nhãn nháp và giới hạn của tập lab vẫn như đã ghi.
- **Không đo tốc độ ở DA4, chuyển sang DA5:** đo khi module giám sát hoàn chỉnh và chạy cùng cổng, bằng video phòng lab, lúc máy rảnh. Mốc tham khảo: YOLO dưới khoảng 100 ms mỗi khung. Hiện **chưa có số tốc độ chính thức** (`docs/VIEC_TREO.md` việc 12).

**2026-12-30 (DA5a bước 7: kết quả đo tốc độ chính thức):**
- Duyệt công cụ đo (`a419569`). Chủ dự án tự đo tối 29/12/2026; quy tắc nhiễu và mức đạt đã chốt trước khi đo (`docs/VIEC_TREO.md` việc 12 và 3). Khối này thay câu "chưa có số tốc độ chính thức" ở khối "đóng DA4".
- **Cổng + giám sát, không ai xem (trường hợp C): ĐẠT cả hai vòng.** Giám sát trung vị 4,84 khung/giây, 0% thời gian thiếu khung (ít hơn 8 khung trong 3 giây gần nhất); cổng nhận 29,8 khung/giây.
- **Thêm một cửa sổ Edge xem trang Giám sát trên cùng máy (trường hợp D): CHƯA KẾT LUẬN, không ghi là đạt.** Cả 6 lần đo đều nhiễu (ứng dụng khác chiếm 27,3–28,3% cả máy, ngưỡng 25%). Số thô: trung vị 4,23–4,44 khung/giây nhưng 9,9–14,9% thời gian thiếu khung, vượt mức 5%.
  - Cả 6 lần, khoảng 65 giây đầu chạy 4,6 khung/giây và 0% thiếu khung. Từ khoảng giây 69, `svchost.exe` tăng từ khoảng 2% lên 14–25% cả máy, giám sát còn khoảng 2,75 khung/giây. C không có hiện tượng này.
  - **Nguyên nhân, đã đo** (chẩn đoán 30/12/2026, phần lớn chỉ đo một lần, số chỉ để tham khảo): phần `svchost.exe` bận lên là dịch vụ DPS của Windows, bắt đầu 81–83 giây sau khi mở Edge bằng hồ sơ mới. Chỉ mở Edge với trang trắng, không chạy SafeGate, cũng bị. Để Edge mở 6 phút thì DPS bận 3 phút 12 giây rồi hết, giám sát về 4,45 khung/giây dù trang vẫn mở. Xem bằng Chrome thì không bị. Việc "mở lại hồ sơ cũ không bị nữa" mới thử một lần với trang trắng; lần thử cùng SafeGate (lần d2) bị lỗi, không có số.
  - **Suy ra, chưa thấy trực tiếp:** Edge hỏi Windows mỗi ứng dụng đã dùng mạng bao nhiêu, DPS phải đọc kho SRUM (nơi Windows ghi mức dùng tài nguyên của từng ứng dụng) để trả lời.
  - **Quyết định 30/12/2026: không đo lại D, không sửa công cụ đo; D vẫn CHƯA KẾT LUẬN.** Khi trình diễn thì mở Edge trước ít nhất 10 phút hoặc xem bằng Chrome (`README.md`).
- **Cổng với webcam thật, w600k_r50, 20 lượt:** trung vị 600 ms khi chạy một mình (SFace trước đây 658,5 ms). Kèm giám sát camera Imou thật: 997,5 ms, **đạt mức dưới 1000 ms nhưng sát nút: 10/20 lượt từ 1000 ms trở lên**.
- **YOLO `ppe_26s_sh17`, OpenVINO CPU:** trung vị 57,1 ms một mình, 69,6 ms khi cổng chạy cùng, dưới mốc tham khảo 100 ms. Iris Xe 28,1–30,5 ms, chỉ để tham khảo.
- **Giới hạn:** phần mềm diệt virus RAV chiếm khoảng 12% cả máy trong lúc đo; cổng ở A, C, D dùng video luôn có người, nặng hơn thực tế.
- Số gốc: `docs/bao_cao/ket_qua_goc/toc_do_giam_sat_20261229_2303.md`, `toc_do_yolo_20261229_235020.md`; `docs/bao_cao/do_truc_tiep/20261229_235651_do_truc_tiep.md`, `20261230_000135_do_truc_tiep.md`.

**2026-12-31 (đóng DA5):**
- **DA5 đã đóng.** Đã có: giám sát trong ứng dụng web, theo dõi từng người, danh tính bằng khuôn mặt, sự kiện thiếu mũ áo và người lạ, nhắc chưa chấm công, ảnh và clip minh chứng, trang Giám sát, trang Vi phạm.
- **Thử thật lần hai, 00:31-00:41, camera Imou, cùng người lạ như buổi 30/12:** ở trong hình gần 7 phút, báo sau khoảng 11 giây, một sự kiện người lạ, không lần nào bị gắn tên. 338 lần so khớp, cao nhất 0,23 (ngưỡng 0,31). Chi tiết: `docs/GIAM_SAT_PHONG_LAB.md`.
- **Còn mở, không chặn DA6:** thử thêm người lạ khác (`docs/VIEC_TREO.md` việc 22), vì cả hai buổi chỉ có một người.
- **Chưa làm trong DA5:** trang cấu hình camera giám sát; `scripts/danh_gia_giam_sat.py` để chấm bằng video có đáp án (cần cho mục 10 ở DA8).

**2026-12-31 (DA6, xử lý vi phạm; chỗ nào khác mục 6.8 và mục 7 thì theo khối này):**
1. **AI chỉ phát hiện, con người xác minh** rồi mới lập biên bản.
2. **Zalo Bot thay Telegram.** Web là kênh chính, Zalo là kênh phụ. Token và chat id chỉ nằm trong `.env`; tham số ở `vi_pham.zalo` (mục 8).
3. **Ghi vi phạm bằng tay:** giám sát an toàn ghi được lỗi camera không thấy, ví dụ hút thuốc sai nơi quy định, không đeo dây an toàn khi làm trên cao, vào khu vực cấm, dùng máy khi chưa được phép, uống rượu bia trong giờ làm. Bắt buộc chọn công nhân; ghi xong là vi phạm đúng, không phải xác minh lại. Đi muộn, về sớm thuộc chấm công, không ghi ở đây.
4. **Một biên bản gồm được nhiều vi phạm của cùng một người.** Xác minh được nhiều vi phạm một lần.
5. **Cách đếm lần tái phạm mới**, thay mục 6.8 điểm 5: lần thứ = 1 + số biên bản đã chốt (`cho_ky`, `da_ky`) của người đó có thời điểm vi phạm trong `vi_pham.cua_so_ngay` ngày trước thời điểm vi phạm của biên bản này. Không đếm theo số vi phạm: 9 vi phạm trong một biên bản là một lần. Bản nháp, bản huỷ không tính. Lần 1 `nhac_nho`, lần 2 `bao_to_truong`, từ lần 3 `de_xuat_xu_ly`. Tính lại lúc chốt rồi giữ cố định.
6. **`chua_cham_cong` chỉ là lời nhắc:** không xác minh, không lập biên bản, không thông báo, không đếm.
7. **Không phạt tiền, không trừ lương, không tự kỷ luật.**
8. **Người chưa rõ tên có thể sinh nhiều vi phạm liền nhau** (9 vi phạm trong 7 phút ngày 31/12/2026). Không sửa phần AI; xử lý bằng gộp thông báo (`gian_cach_chua_ro_phut`) và xác minh nhiều.
9. **Ảnh trong biên bản** được chép sang `data/bien_ban` lúc lập biên bản. Việc tự xoá ảnh quá hạn trong `data/giam_sat` giữ nguyên.
10. **Giới hạn của Zalo Bot** (trang https://bot.zaloplatforms.com/ và tài liệu `/docs/`, đọc ngày 31/12/2026):
    - Gói Basic miễn phí: tối đa 3 bot, mỗi bot 50 người dùng, 3.000 tin mỗi tháng, 3 nhóm chat (Beta). Hết hạn mức thì Zalo báo lỗi 429. Mỗi người nhận tính một tin.
    - Trang tài liệu về nhóm ghi "đang trong giai đoạn thử nghiệm nội bộ", nên trước mắt dùng chat riêng với bot. `scripts/thu_zalo.py` cho biết bot có vào nhóm được không.
    - Bot đã đặt webhook thì `getUpdates` (dùng để lấy chat id) không chạy.
11. **Một migration cho cả DA6, `0006_xu_ly_vi_pham`** (cấu trúc ở mục 7). Đã duyệt đổi tên cột `users.telegram_chat_id` thành `zalo_chat_id` (CSDL thật chưa có giá trị nào) và cho `su_kien_vi_pham.camera_id` được rỗng. Hạ cấp bị từ chối khi đã có vi phạm ghi bằng tay hoặc biên bản.

Đủ 5 bước của DA6: `prompt_dai_tu/PROMPT_DA6_VI_PHAM_BIEN_BAN.md`.

**2027-01-02 (đóng DA6):**
- **DA6 đã đóng**, đủ 5 bước. Đã có: xác minh vi phạm, ghi vi phạm bằng tay, biên bản nhắc nhở PDF, chuông trên web, tin Zalo, tab Vi phạm ở chi tiết công nhân, biểu đồ 7 ngày ở Tổng quan, dữ liệu demo. Quy trình: `docs/bao_cao/04_NGHIEP_VU.md` mục 8.
- **Thử thật 02/01/2027, camera Imou và Zalo thật, đạt:** CN008 thiếu mũ lúc 04:33:08, tới 04:33:24 gửi xong tin Zalo kèm ảnh, đúng tên. Chốt biên bản lần 2 lúc 04:40:10, khoảng 1 giây sau gửi xong tin Zalo, chuông của tổ trưởng cũng có. Chi tiết: `docs/GIAM_SAT_PHONG_LAB.md`.
- **Chưa thử thật:** biên bản lần 3 và tin cho ban chỉ huy; mất mạng; mở đường dẫn trong tin từ điện thoại.
- **Căn cứ pháp lý** ở mục 6.8: cần đối chiếu văn bản gốc.
- **Để lại:** trang cấu hình camera, làm sau DA7 và sau một ngày dùng thử cả web (`docs/VIEC_TREO.md` việc 24); sao lưu phải chép kèm `data/bien_ban` (việc 25).
