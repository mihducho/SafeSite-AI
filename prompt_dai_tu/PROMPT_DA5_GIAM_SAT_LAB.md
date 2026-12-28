> Bản cũ, chỉ dùng để tham khảo yêu cầu. DA5 được làm theo từng bước nhỏ, bắt đầu từ DA5a bước 1.
**DA5: giám sát bảo hộ trong phòng lab bằng camera AI.** Giảng viên yêu cầu: giám sát đặt trong **phạm vi phòng lab** để giảm nhận nhầm, và phải biết **chính xác ai vi phạm**.
Một webcam USB gắn trên gậy cao khoảng 2–2,5 m nhìn về khu phòng lab. Hệ thống theo dõi từng người, biết người đó đang thiếu mũ hay áo, gắn tên bằng khuôn mặt (ưu tiên những người đã chấm công vào ở cổng), và tạo **sự kiện vi phạm** có ảnh, clip. Giai đoạn này dừng ở việc **tạo và hiển thị sự kiện**; xác minh, thông báo, biên bản là DA6.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 4, 5, 6.6, 6.7, 6.9, 7, 8, 10, 11; code `src/checkpoint/camera.py` (`CameraReader`), `src/checkpoint/detector.py`, `src/ppe/compliance.py` (`assign_ppe`, `rules_from_config`), `src/utils/postprocess.py`, `src/utils/visualize.py`, `src/face/*` (sau DA1), `src/tracking/tracker.py` nếu còn (kết quả kiểm kê DA0), `app/gate_service.py`, `app/events.py`, `app/routers/stream.py`, `app/services/nhan_dien.py` (`tim_gan_nhat`), kết quả DA4.
- Tham khảo thêm `_tham_khao/ppe_monitor.py` (mình sẽ chép vào; script cũ dùng ByteTrack và lớp `TrackState` có **trễ bật / tắt** theo cửa sổ thời gian). Chỉ lấy ý tưởng; luật gán mũ, áo vẫn dùng `assign_ppe` của `src/ppe/compliance.py` (bản chính thức).
- **Phần AI (`src/giam_sat/`) không đọc CSDL**: so khớp khuôn mặt do backend làm, truyền vào qua hàm gọi lại.
- Mọi thứ sau cờ `giam_sat.bat` (mặc định `false`). Tắt cờ: không mở camera thứ hai, không nạp mô hình giám sát, hệ thống như trước.
- Test cũ (350 + DA0–DA4) vẫn OK trên SQLite và MariaDB. Đổi CSDL bằng Alembic, có `downgrade`; sao lưu CSDL thật trước khi `upgrade`.
- Không đưa ảnh, clip, vector, địa chỉ camera vào git hay tài liệu. Vector không vào log, sự kiện, `chi_tiet`.
- Chỉ một mình bạn sửa `frontend/`. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. CSDL (migration `0005_giam_sat`)

- `camera_giam_sat`: `id`, `ten`, `nguon` (số webcam, tệp video; URL có mật khẩu không lưu ở đây mà đặt `GIAM_SAT_SOURCE` trong `.env`, như cách cổng đang làm), `xoay` (0/90/180/270), `vung` (đa giác tỷ lệ 0–1, NULL = cả khung), `do_bat_buoc` (JSON, NULL = `ppe.required`), `bat`.
- `su_kien_vi_pham` đúng các cột ở `DE_TAI_DO_AN.md` mục 7, gồm: `camera_id`, `loai` (`thieu_bao_ho` / `chua_cham_cong` / `nguoi_la`), `worker_id` (NULL được), `danh_tinh` (`da_xac_dinh` / `chua_ro`), `diem_danh_tinh`, `worker_id_ai` (người AI đoán, giữ lại khi cán bộ sửa ở DA6), `thieu` (JSON), `bat_dau_luc`, `ket_thuc_luc` (NULL khi đang diễn ra), `anh_path`, `clip_path`, `trang_thai` (`cho_xac_minh` / `dung` / `bao_nham`), `nguoi_xac_minh`, `xac_minh_luc`, `ly_do_xac_minh`, `chi_tiet` (JSON: track id, số khung, tỷ lệ thiếu, kích thước mặt, thời gian xử lý; **không có vector**). Chỉ mục theo `bat_dau_luc`, `worker_id`, `trang_thai`.
- Dữ liệu ban đầu: một camera "Camera phòng lab" từ `configs/settings.yaml` (khối `giam_sat`), như `seed_demo.py` đang tạo cổng.

## 2. Phần AI: `src/giam_sat/` (hàm thuần, test được không cần camera)

### 2.1. Phát hiện và theo dõi (`theo_doi.py`)
- Mỗi khung chạy YOLO **một lần** (mô hình, backend theo DA4) lấy người, mũ, áo; lọc người trong `vung` theo điểm chân (`point_in_zone`); bỏ box trùng (`suppress_contained`).
- **Chỉ theo dõi box người**: đưa box người vào bộ theo dõi ByteTrack hoặc BoT-SORT của Ultralytics (`giam_sat.tracker`), không chạy YOLO lần thứ hai. Cách ưu tiên: dùng lại `PersonTracker` nếu còn chạy được; nếu không, tạo bộ theo dõi của Ultralytics từ tệp cấu hình tracker và gọi `update` với các box người của khung. Kiểm tra với phiên bản ultralytics đang cài, ghi lại cách đã dùng. Cách cuối cùng: `model.track(persist=True)` với mọi lớp rồi chỉ lấy id của box người.
- Giới hạn `giam_sat.so_nguoi_toi_da` người được xử lý mỗi khung (lấy người lớn nhất); quá số này thì ghi vào trạng thái "đông người".

### 2.2. Trạng thái bảo hộ theo từng người (`trang_thai_nguoi.py`)
- Mỗi khung: `assign_ppe` gán mũ vào vùng đầu, áo vào vùng thân của từng người (giữ tham số vùng như cổng). Khung mà người quá nhỏ, bị cắt đầu, hoặc quay lưng (nếu biết được) thì **không tính** cho món liên quan — giống khái niệm "khung không hợp lệ" ở cổng.
- Mỗi track, mỗi món đồ bắt buộc: cửa sổ trượt `giam_sat.cua_so_giay`; tỷ lệ khung thiếu ≥ `ty_le_thieu_bat` → **bật** vi phạm; chỉ **tắt** khi < `ty_le_thieu_tat`; cần tối thiểu số khung hợp lệ trong cửa sổ mới kết luận (tránh kết luận từ 1–2 khung).

### 2.3. Danh tính (`danh_tinh.py`), quy tắc `DE_TAI_DO_AN.md` mục 6.6
- Với track **chưa có tên**: cắt vùng đầu của box người (nới rộng), phóng to nếu nhỏ, chạy YuNet trên vùng cắt; mặt rộng ≥ `giam_sat.min_face_px` và điểm YuNet đủ thì căn + lấy vector (bộ nhận dạng đang dùng ở cổng).
- Gọi hàm so khớp do backend truyền vào: `so_khop(vectors, ung_vien_ids) -> (worker_id | None, diem, diem_nguoi_thu_hai)`.
- Mỗi track giữ các lần quan sát; gắn tên khi có ≥ `so_khung_mat_toi_thieu` lần quan sát tốt **cùng chỉ một người**, mỗi lần đạt ngưỡng và khoảng cách; có một lần chỉ người khác thì đếm lại.
- **Bỏ tên** khi track mất quá vài giây, hoặc hai track có IoU ≥ `iou_cat_nhau` (đi chéo nhau): cả hai track về "chưa rõ" và phải nhận lại từ đầu.
- Tiết kiệm CPU: chỉ tìm mặt cho track chưa có tên, mỗi track tối đa vài lần mỗi giây, mỗi khung tối đa 2 track.
- Không thấy được mặt (quay lưng, cúi) thì giữ "chưa rõ danh tính"; **không đoán theo vị trí hay quần áo**.

### 2.4. Sự kiện (`su_kien.py`)
- Vi phạm bật → mở **một** sự kiện cho track đó (món thiếu, danh tính lúc đó); vi phạm tắt hoặc mất track → đóng (`ket_thuc_luc`). Trong lúc sự kiện mở, track được gắn tên thì cập nhật danh tính của sự kiện.
- Chống lặp: cùng công nhân, cùng món, trong `chong_lap_phut` phút không mở sự kiện mới (với "chưa rõ" thì chống lặp theo track).
- **Ảnh minh chứng**: khung lúc bật vi phạm, vẽ khung người vi phạm (đỏ), tên hoặc "Chưa rõ danh tính", món thiếu, thời gian; làm mờ nhẹ khuôn mặt những người **không liên quan** trong ảnh.
- **Clip**: bộ đệm vòng các khung đã thu nhỏ; ghi `clip_truoc_giay` trước và `clip_sau_giay` sau thời điểm bật. Định dạng phải **phát được trên Edge**: thử MP4 H.264 (`avc1`) → nếu không ghi được thì WebM VP8 (`VP80`) → nếu vẫn không được thì chuỗi JPEG kèm trình phát đơn giản ở giao diện. Ghi lại cách chạy được trên máy.
- Sự kiện `chua_cham_cong` / `nguoi_la` (mục 6.6 ý 6): tạo khi mặt rõ (đủ lần quan sát) mà không khớp ai đang có mặt; chống lặp như trên. Không cần món thiếu.

### 2.5. Vẽ luồng hình (`ve.py`)
Khung người: xanh (đủ), đỏ (đang vi phạm), xám (chưa đủ khung để kết luận). Nhãn: tên hoặc "Chưa rõ", các món thiếu. Vùng giám sát. Chữ tiếng Việt có dấu (dùng cách vẽ chữ có dấu đang dùng ở dự án; chưa có thì vẽ bằng Pillow với font Be Vietnam Pro).

## 3. Backend: `app/giam_sat_service.py`

Giống `GateService`:
1. Luồng khởi động nạp YOLO (theo DA4), YuNet và bộ nhận dạng **riêng** (không dùng chung đối tượng OpenCV với luồng cổng), mở camera của dòng `camera_giam_sat` đang bật bằng `CameraReader`.
2. Vòng lặp chạy khoảng `giam_sat.fps` khung/giây trên khung mới nhất; đo FPS thực, thời gian từng bước, CPU.
3. **Danh sách ứng viên**: công nhân có phiên `mo` hôm nay (đang có mặt), làm mới vài giây một lần hoặc khi có sự kiện lượt cổng. Hàm `so_khop` dùng `NhanDien.tim_gan_nhat(..., chi_trong=ung_vien)` với ngưỡng của mô hình đang dùng; không khớp thì tìm trong toàn bộ mẫu để phân biệt `chua_cham_cong` / `nguoi_la`.
4. Ghi `su_kien_vi_pham` (phiên CSDL riêng), ghi ảnh và clip ra `data/giam_sat/<YYYY-MM-DD>/` **sau khi commit**; phát sự kiện WebSocket `{"loai": "vi_pham", ...}` (id, loại, tên hoặc null, món thiếu, thời gian, đường dẫn ảnh API) và `{"loai": "giam_sat_trang_thai", ...}` (đang chạy, lỗi, FPS, số người trong khung).
5. Lỗi camera hoặc mô hình: dịch vụ báo trạng thái lỗi, tự thử mở lại; **không ảnh hưởng cổng và web**.
6. Tác vụ nền xoá ảnh, clip quá `giam_sat.luu_anh_ngay` ngày (để sẵn chỗ cho DA6 giữ lại tệp gắn với biên bản).

## 4. API và luồng hình

| Phương thức | Đường dẫn | Quyền |
|---|---|---|
| GET | `/stream/giam-sat` (MJPEG, vẽ như mục 2.5, thu nhỏ như `/stream/gate`) | xem giám sát trực tiếp |
| GET | `/api/giam-sat/trang-thai` | xem giám sát trực tiếp |
| GET, PATCH | `/api/giam-sat/camera` (nguồn, xoay, vùng, đồ bắt buộc, bật), `POST /api/giam-sat/khoi-dong-lai`, `GET /api/giam-sat/anh-hien-tai` | cấu hình |
| GET | `/api/vi-pham` (lọc ngày, loại, trạng thái, công nhân, tổ; phân trang), `/api/vi-pham/{id}`, `/api/vi-pham/{id}/anh`, `/api/vi-pham/{id}/clip` | xem sự kiện vi phạm (tổ trưởng: tổ mình) |

Mọi đường dẫn có `yeu_cau(...)` của DA2 (test bao phủ đường dẫn phải vẫn qua).

## 5. Giao diện

1. Trang **Giám sát** (`/giam-sat`): luồng hình lớn; bên cạnh là danh sách người đang trong khung (tên hoặc "Chưa rõ danh tính", nhãn từng món: Đủ / Thiếu / Chưa rõ), trạng thái camera (FPS, số người), các sự kiện mới nhất cập nhật qua WebSocket.
2. Trang **Vi phạm** (`/vi-pham`): bảng sự kiện (thời gian, ảnh nhỏ, người, món thiếu, loại, trạng thái), lọc, mở chi tiết xem ảnh lớn, phát clip, điểm danh tính, người AI đoán. Nút xác minh để DA6 làm.
3. **Cấu hình → Camera giám sát**: nguồn, xoay, đồ bắt buộc, vẽ vùng (dùng lại thành phần vẽ vùng của trang Cấu hình cổng).
4. Tổng quan: thẻ "Vi phạm hôm nay" (số sự kiện, số chờ xác minh).
5. `npm run build`; Playwright mở các trang mới không lỗi console.

## 6. Công cụ đánh giá (dùng cho chỉnh tham số và cho DA8)

`scripts/danh_gia_giam_sat.py --video <tệp> --dap-an <csv> --mau-mat <thư mục ảnh đăng ký>`:
- chạy đúng luồng `src/giam_sat` trên video, **giả lập tốc độ** bằng `giam_sat.fps` đo trên máy (như `evaluate_videos.py` đang làm), không cần CSDL (so khớp với mẫu nạp từ thư mục ảnh);
- tệp đáp án mỗi dòng một lần vi phạm: `bat_dau,ket_thuc,nguoi,mon` (giây tính từ đầu video; `nguoi` là mã, ví dụ `A`; `mon` là `mu` / `ao`), thêm dòng `co_mat` cho biết người nào có mặt (để giả lập danh sách ứng viên);
- ghép sự kiện với đáp án theo món và thời gian chồng nhau; báo: tỷ lệ bắt được, sự kiện thừa, **số giây từ lúc bắt đầu vi phạm đến lúc có sự kiện**, danh tính đúng / chưa rõ / **sai**, báo nhầm mỗi giờ trên đoạn không có vi phạm, FPS;
- ghi CSV chi tiết và `tom_tat.md` vào `runs/giam_sat/<ngày>/`.

Chạy thử trên một video ngắn mình quay (2–3 người, có tháo mũ, đi chéo nhau, quay lưng) và dùng kết quả để chỉnh `min_face_px`, `cua_so_giay`, `ty_le_thieu_*`. **Ghi lại mọi lần chỉnh và lý do**; không chỉnh theo đúng video dùng để đánh giá cuối ở DA8.

## 7. Test bắt buộc (dùng box, mặt, vector giả)

| Mã | Tình huống | Mong đợi |
|---|---|---|
| G1 | Một người đủ mũ áo 5 giây | Không sự kiện |
| G2 | Thiếu mũ liên tục 3,5 giây | Đúng 1 sự kiện `thieu_bao_ho`, món `mu`, bật sau khoảng `cua_so_giay` |
| G3 | Thiếu mũ chập chờn (vài khung lẻ) | Không sự kiện |
| G4 | Vi phạm rồi đội lại mũ | Sự kiện đóng, có `ket_thuc_luc`; tỷ lệ thiếu nằm giữa hai ngưỡng thì giữ nguyên trạng thái (có trễ) |
| G5 | Cùng người tháo mũ lần hai trong `chong_lap_phut` | Không sự kiện mới |
| G6 | Ba quan sát mặt tốt cùng chỉ người A (có trong ứng viên) | Track mang tên A |
| G7 | Hai quan sát chỉ A, một chỉ B | Chưa gắn tên |
| G8 | Điểm đạt ngưỡng nhưng khoảng cách với người thứ hai nhỏ | Không tính là quan sát tốt |
| G9 | Hai track cắt nhau IoU ≥ ngưỡng | Cả hai về "chưa rõ" |
| G10 | Mất track rồi xuất hiện track mới cùng chỗ | Track mới "chưa rõ" (không thừa kế tên) |
| G11 | Vi phạm khi chưa có tên | Sự kiện `danh_tinh = chua_ro`, `worker_id` rỗng; gắn tên sau đó trong lúc sự kiện còn mở thì cập nhật |
| G12 | Mặt rõ, không khớp ứng viên, khớp công nhân khác trong toàn bộ mẫu | Sự kiện `chua_cham_cong` |
| G13 | Mặt rõ, không khớp ai | Sự kiện `nguoi_la` |
| G14 | Người ngoài `vung` | Bỏ qua |
| G15 | Quá `so_nguoi_toi_da` người | Chỉ xử lý những người lớn nhất, trạng thái ghi "đông người" |
| G16 | Bộ đệm clip: vi phạm ở giây 2 (chưa đủ 5 giây trước) | Clip bắt đầu từ khung đầu tiên có, không lỗi |
| G17 | `giam_sat.bat = false` | Không mở camera thứ hai, không nạp mô hình |
| G18 | Sự kiện WebSocket, `chi_tiet`, log | Không có vector |
| G19 | API vi phạm theo vai trò | Đúng quyền; tổ trưởng chỉ thấy tổ mình |
| G20 | `danh_gia_giam_sat` với sự kiện và đáp án giả | Tính đúng tỷ lệ bắt được, độ trễ, danh tính sai |
| G21 | Migration `0005` | Upgrade / downgrade trên SQLite và MariaDB |

## 8. Báo cáo cuối DA5 (rồi dừng chờ mình xác nhận)

- Cách theo dõi đã dùng (mục 2.1), định dạng clip chạy được trên Edge.
- **Số đo trên laptop khi chạy cùng cổng**: FPS giám sát, CPU, thời gian từng bước; thời gian ở cổng có bị chậm đi không (so với DA1).
- Kết quả `danh_gia_giam_sat.py` trên video thử; các tham số đã chỉnh và lý do.
- Số test trước / sau; Playwright; ảnh trang Giám sát (có khung tên), trang Vi phạm, một ảnh minh chứng.
- Tạo `docs/GIAM_SAT_PHONG_LAB.md`: sơ đồ luồng (mermaid), quy tắc danh tính và vi phạm, tham số, cách đặt camera. Commit.
