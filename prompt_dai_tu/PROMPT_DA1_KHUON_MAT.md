**DA1: lõi khuôn mặt mới và cổng chỉ nhận khuôn mặt.** Giảng viên nhận xét: kiểm tra bảo hộ ở cổng làm mất thời gian của công nhân; cổng chỉ cần **chấm công bằng khuôn mặt thật nhanh và thật chính xác**.
Giai đoạn này làm: chế độ cổng `chi_khuon_mat`, chống giả mạo (MiniFASNet), mô hình nhận dạng AuraFace, lưu và tìm vector bằng MariaDB Vector, đăng ký mẫu chặt hơn, hiệu chỉnh ngưỡng.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 4, 6.1, 6.2, 6.9, 7, 8, 11 và code: `src/face/*`, `src/gate/*`, `src/checkpoint/camera.py`, `app/gate_service.py`, `app/services/{nhan_dien,dang_ky_mat,luot,cham_cong}.py`, `scripts/download_face_models.py`, `scripts/do_truc_tiep.py`, các trang `GateScreen`, `WorkerDetailPage` (tab Khuôn mặt), `HistoryPage`, `CheckDetailModal`.
- **Chế độ cũ `khuon_mat_bao_ho` phải chạy y như trước**; 350 test cũ (và test của DA0) vẫn OK trên SQLite và MariaDB. Không sửa kỳ vọng của test cũ.
- Đổi CSDL bằng Alembic, có `downgrade`; **sao lưu CSDL thật** (`scripts/sao_luu_csdl.py`) trước khi `upgrade`.
- Không đưa trọng số mô hình, vector, ảnh mặt, `.env` vào git hay tài liệu. Vector không xuất hiện trong log, sự kiện WebSocket, chi tiết lượt.
- Không cài gói `insightface` vào dự án. Thư viện được thêm: `onnxruntime`, `openvino` (ghim phiên bản).
- Chỉ một mình bạn sửa `frontend/`. Giao diện theo hệ thống thiết kế v2, không emoji, không lộ mã kỹ thuật.
- Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.
- Làm theo thứ tự phần A → F. **Hết phần C thì dừng báo cáo số đo tốc độ** (mục C.5) để mình quyết dùng AuraFace hay giữ SFace, rồi mới làm tiếp.

## A. Tải mô hình

1. Mở rộng `scripts/download_face_models.py`:
   - **AuraFace v1** từ Hugging Face `fal/AuraFace-v1`. Xem danh sách tệp của repo, **chỉ tải mô hình nhận dạng** (ResNet100, tệp `.onnx`), không tải và không dùng bộ tìm mặt đi kèm repo. Lưu vào `weights/face/auraface/`.
   - **MiniFASNet V2** từ Hugging Face `yakhyo/uniface-weights` (xem danh sách tệp để lấy đúng tên tệp ONNX của MiniFASNetV2). Lưu vào `weights/face/minifasnet/`.
   - Kiểm tra SHA-256 sau khi tải; không tải lại nếu đã có tệp đúng.
2. Ghi `weights/NGUON_MO_HINH.md` (tệp này được commit): tên mô hình, đường dẫn nguồn, giấy phép (AuraFace: Apache-2.0; MiniFASNet: theo trang của repo trọng số), SHA-256, ngày tải. Ghi rõ: InsightFace `buffalo_l` chỉ dùng cho thực nghiệm so sánh vì giấy phép phi thương mại.
3. Không tải được (mạng, repo yêu cầu đăng nhập…) thì dừng lại báo mình, không tìm nguồn khác tự ý.

## B. Bộ nhận dạng và chống giả mạo (phần AI, `src/face/`, không đọc CSDL)

1. **Giao diện chung** `src/face/recognizers/base.py`: `ten`, `phien_ban` (ghi vào `face_samples.model_version`, ví dụ `sface_2021dec`, `auraface_v1`), `dim`, `embed(anh_can: list[np.ndarray]) -> np.ndarray` (N × dim, đã chuẩn hoá L2).
   - Đầu vào **luôn là ảnh mặt 112×112 đã căn** bằng `FaceEmbedder.align` hiện có (`alignCrop` của OpenCV, căn theo 5 điểm mốc). Một lần căn dùng cho mọi bộ nhận dạng.
   - `sface.py`: bọc SFace hiện có, kết quả phải **giống hệt** code cũ (test).
   - `auraface.py`: chạy ONNX bằng `face.engine`: `onnxruntime` (`InferenceSession`, số luồng `face.threads`; `face.opencv_threads` vẫn dành cho YuNet, SFace) hoặc `openvino` (`Core().compile_model(<tệp onnx>, "CPU")`). Đọc tên và kích thước đầu vào từ mô hình. Chạy theo lô.
   - **Tiền xử lý AuraFace** (thứ tự kênh, chuẩn hoá) phải kiểm chứng, không đoán: viết `scripts/kiem_tra_auraface.py` thử các cách (RGB/BGR; `(x−127.5)/127.5` hoặc không chuẩn hoá) trên ảnh mẫu đã lưu của các công nhân hiện có và ảnh cắt từ video `cong_gia_v1`: cách đúng là cách cho **cùng người điểm cao, khác người điểm thấp, tách nhau rõ nhất**. Ghi kết quả và cách đã chọn vào báo cáo.
   - `factory.py`: tạo bộ nhận dạng theo `face.recognizer`. Chọn `auraface` mà `face.nguong.auraface.match_threshold` còn `null` → ứng dụng không khởi động, báo rõ cần hiệu chỉnh ngưỡng (mục E).
2. **Chống giả mạo** `src/face/anti_spoof.py`, lớp `AntiSpoof`: nhận khung hình và hộp mặt YuNet, trả `p_that` (xác suất mặt thật).
   - Cắt vùng quanh mặt phóng to theo `chong_gia_mao.ty_le_cat` (2,7 cho V2), giữ tâm, cắt phần tràn mép ảnh; đổi về kích thước đầu vào đọc từ mô hình; thứ tự kênh, chuẩn hoá, chỉ số lớp "thật" **lấy theo cài đặt tham chiếu của MiniFASNet / UniFace** (đọc mã nguồn tham chiếu, ghi lại nguồn trong docstring). Softmax rồi lấy xác suất lớp thật.
   - Thử nhanh: 5 lần mặt thật trước webcam laptop và 5 lần đưa ảnh khuôn mặt trên điện thoại vào camera; in `p_that` từng lần vào báo cáo. Mình sẽ làm theo hướng dẫn của bạn.
3. Mô hình nạp một lần; ultralytics đặt OpenCV về 1 luồng nên giữ cách đặt lại `face.opencv_threads` như hiện nay.

## C. Cổng chỉ khuôn mặt (`gate.che_do: chi_khuon_mat`)

Quy tắc: `DE_TAI_DO_AN.md` mục 6.1. Tham số: khối `cong_nhanh`, `chong_gia_mao`.

1. `src/face/analyze.py`: thêm `chon_mat_chinh_khong_yolo(faces, khoang_x_vung, min_face_px)` = mặt rộng nhất có tâm trong khoảng x của vùng cổng và rộng ≥ `min_face_px`. **Giữ nguyên** `main_face_index` cho chế độ cũ.
2. `src/gate/round_face.py`, lớp `FaceOnlyRound` (cùng kiểu `add(frame)` / `finish()` như `GateRound`):
   - mỗi khung: YuNet khung đầy đủ → mặt chính → điểm chất lượng (`face_quality`) → `AntiSpoof` trên mặt chính → đếm mặt (`count_faces_in_zone` giữ nguyên);
   - giữ các khung tốt nhất theo chất lượng; khi đủ `so_khung_nhan_dang` khung tốt **và** chống giả mạo đã có đủ `so_khung_toi_thieu` khung thì báo xong sớm (nếu `dung_som`);
   - `finish()`: chỉ căn + lấy vector cho `so_khung_nhan_dang` khung tốt nhất; trả kết quả cùng dạng chế độ cũ để `xu_ly_luot` dùng lại: `ket_qua` = `KHONG_KIEM_TRA` hoặc `NHIEU_NGUOI` (luật nhiều mặt như cũ), `khuon_mat` = {`vectors`, `trang_thai`, `so_khung_co_mat`, `ty_le_khung_nhieu_mat`, `chong_gia_mao` = {`p_that_tb`, `so_khung`, `ket_luan`}}, `anh_jpeg` (vẽ khung mặt), và **thời gian từng bước** (ms): tìm mặt, chống giả mạo, căn, nhận dạng, tổng.
   - không có mặt hợp lệ nào → `KHONG_THAY_MAT` như cũ.
3. `GateWorker` / `GateService`: chọn `FaceOnlyRound` hay `GateRound` theo `gate.che_do`. Máy trạng thái giữ nguyên các hàm thuần, chỉ đổi tham số (`cong_nhanh.trigger_frames`, `thoi_gian_toi_da_s`, `cooldown_seconds`). **Chế độ `chi_khuon_mat` không nạp YOLO** (khởi động nhanh hơn, nhẹ CPU cho giám sát ở DA5).
4. Backend (`app/services/luot.py`, `cham_cong.py`):
   - giá trị mới `ppe_checks.result = KHONG_KIEM_TRA`, `face_status = GIA_MAO`, `action_reason = gia_mao`;
   - `p_that_tb` < `chong_gia_mao.nguong_that` → `GIA_MAO`: **không so khớp để ghi công**, `worker_id` để trống; người giống nhất và điểm chỉ ghi vào `detail` để cán bộ xem lại; không ghi VÀO, **không ghi RA**;
   - `cham_cong_tu_dong`: điều kiện "bảo hộ `DAT`" của lượt VÀO thành "`DAT` hoặc `KHONG_KIEM_TRA`". Mọi điều kiện khác giữ nguyên;
   - thêm **điểm nối** `kiem_tra_dieu_kien_vao_lam(db, worker, ngay)` gọi trước khi ghi VÀO, tạm thời luôn trả "xanh, không lý do" (DA3 sẽ cài thật);
   - `phan_loai_luot`: `GIA_MAO` → đỏ. `thong_bao_cong`: `GIA_MAO` → "Không xác thực được khuôn mặt. Mời gặp cán bộ"; câu chào, tạm biệt giữ như cũ; bỏ mọi câu về mũ, áo ở chế độ mới;
   - `detail` của lượt thêm: thời gian từng bước, `p_that_tb`, số khung đã xử lý, mô hình nhận dạng. **Không có vector.**
5. **Đo tốc độ rồi dừng báo cáo** (trước khi làm phần D–F), trên laptop với webcam laptop, cho mỗi tổ hợp SFace, AuraFace + ONNX Runtime, AuraFace + OpenVINO:
   - ms mỗi mặt của bước nhận dạng (đo 50 lần: trung bình, trung vị, lớn nhất);
   - `scripts/do_cong_nhanh.py --recognizer <tên> --engine <tên>`: chạy chế độ chờ + `FaceOnlyRound` **không qua CSDL** (lúc này chưa có mẫu AuraFace nên chưa so khớp; bước so khớp chỉ tốn vài ms), 20 lượt mỗi tổ hợp: thời gian từ lúc thấy mặt đến lúc có vector, chia theo từng bước;
   - 20 lượt thật qua ứng dụng với SFace bằng `scripts/do_truc_tiep.py`, so với số đo "trước đại tu" của DA0.
   Đề xuất: dùng tổ hợp nào, `so_khung_nhan_dang` bao nhiêu để đạt khoảng 1 giây.

## D. Lưu vector và so khớp

1. **Migration `0002_mau_mat_v2`:**
   - `face_samples`: thêm `model_version` (NOT NULL, dòng cũ = `sface_2021dec`), `dim` (dòng cũ = 128), `spoof_score` (NULL được), `do_net` (NULL được).
   - **Chỉ trên MariaDB:** bảng `mau_mat_vector` (`sample_id` khoá chính và khoá ngoại tới `face_samples` xoá dây chuyền, `worker_id`, `vec VECTOR(512) NOT NULL`, `VECTOR INDEX (vec) DISTANCE=cosine`) theo cú pháp đã thử ở DA0. Trên SQLite bỏ qua.
2. `NhanDien` (`app/services/nhan_dien.py`):
   - chỉ nạp mẫu có `model_version` = mô hình đang dùng; điều kiện được so khớp giữ như cũ, số mẫu tối thiểu đếm **theo mô hình đang dùng**;
   - ngưỡng lấy từ `face.nguong.<recognizer>`; thiếu khối `face.nguong` thì dùng `face.match_threshold` / `face.match_margin` cũ (giữ tương thích với test cũ);
   - hai cách so khớp theo `face.match_backend`, **cùng một giao diện, cùng kết quả**:
     - `bo_nho`: như hiện nay (`score_workers`, `match` trong `src/face/match.py`);
     - `mariadb_vector`: với mỗi vector của lượt, `SELECT sample_id, worker_id, VEC_DISTANCE_COSINE(vec, VEC_FromText(:v)) AS d FROM mau_mat_vector ORDER BY d LIMIT :k` (giữ đúng dạng `ORDER BY … LIMIT` để dùng được chỉ mục; `k = face.top_k_mau`); độ tương đồng = 1 − d; gom theo công nhân đúng như `score_workers` (lấy lớn nhất theo mẫu, trung bình qua các vector của lượt); lọc công nhân không đủ điều kiện bằng tập đã nạp sẵn; rồi gọi `match` để áp ngưỡng và khoảng cách;
     - không phải MariaDB mà chọn `mariadb_vector` → dùng `bo_nho`, ghi cảnh báo một lần lúc khởi động.
   - Thêm hàm `tim_gan_nhat(vectors, chi_trong=None)` trả top công nhân kèm điểm, dùng cho kiểm tra trùng khi đăng ký (mục E) và cho giám sát (DA5, giới hạn ứng viên bằng `chi_trong`).
3. Ghi mẫu: `face_samples.embedding` (BLOB) vẫn là **nguồn chính**; trên MariaDB với mẫu 512 chiều ghi thêm dòng `mau_mat_vector` **trong cùng giao dịch**. Xoá mẫu, xoá hết mẫu, cho nghỉ việc: xoá cả dòng vector.
4. `scripts/tao_lai_vector.py --mo-hinh auraface [--thu]`: đọc ảnh mẫu 112×112 đã lưu, tạo mẫu mới với `model_version` mới (giữ mẫu cũ), bỏ qua mẫu đã tạo (chạy lại không nhân đôi), in số mẫu tạo được và số lỗi. Có API cho từng công nhân (dùng ở giao diện, mục F).

## E. Đăng ký chặt hơn và hiệu chỉnh ngưỡng

1. `DangKyMat` (quy tắc `DE_TAI_DO_AN.md` mục 6.2), mỗi lần từ chối một câu tiếng Việt cụ thể:
   - điểm YuNet < `face.enroll_min_score`; mặt rộng < `dang_ky_mat.rong_mat_toi_thieu_px`;
   - độ nét (phương sai Laplacian trên ảnh mặt 112×112 xám) < `dang_ky_mat.do_net_toi_thieu`;
   - chống giả mạo kết luận không phải mặt thật;
   - **giống công nhân khác**: `tim_gan_nhat` trên mọi công nhân trừ người đang đăng ký cho điểm ≥ ngưỡng nhận ra → "Khuôn mặt này giống công nhân {mã} {tên} (điểm 0,62). Mỗi người chỉ được một hồ sơ, kiểm tra lại.";
   - **không giống mẫu cũ của chính người đó** (đã có ≥ 1 mẫu cùng mô hình, điểm lớn nhất < ngưỡng nhận ra) → "Mẫu này không giống các mẫu trước của {tên}. Chụp lại.";
   - `dang_ky_mat.so_mau_toi_thieu` (5) chỉ dùng để báo "đã đủ mẫu" khi đăng ký; **nhận diện vẫn chỉ cần `face.min_samples` (3)**, nên công nhân cũ có 3–4 mẫu vẫn được nhận, giao diện nhắc bổ sung cho đủ 5. Không tự thêm mẫu từ lượt ở cổng.
2. `scripts/hieu_chinh_nguong.py --mo-hinh <tên>`:
   - dữ liệu: các mẫu đã đăng ký (cặp cùng người / khác người), và nếu có thư mục `data/eval_mat/<mã>/*.jpg` (ảnh thử không dùng khi đăng ký, `LA*` là người lạ) thì dùng thêm;
   - quét ngưỡng 0,20 → 0,80 bước 0,01: tỷ lệ nhận nhầm người lạ / người khác, tỷ lệ không nhận ra; vẽ biểu đồ phân bố điểm cùng người / khác người (PNG);
   - **đề xuất ngưỡng** = ngưỡng nhỏ nhất mà **không có cặp khác người nào vượt qua**, cộng biên an toàn 0,03; đề xuất `match_margin` từ khoảng cách quan sát được;
   - ghi `docs/bao_cao/ket_qua_goc/hieu_chinh_nguong_<mô hình>_<ngày>.md`. **Mình quyết ngưỡng**, bạn điền vào `face.nguong.<mô hình>` sau khi mình đồng ý.
3. Hiệu chỉnh tương tự cho `dang_ky_mat.do_net_toi_thieu` (ảnh mờ do lắc tay so với ảnh rõ) và `chong_gia_mao.nguong_that` (từ lần thử ở mục B.2). Ghi số đo, không tự chốt.

## F. Giao diện

1. **Màn hình cổng** ở chế độ `chi_khuon_mat`: bỏ 3 bước "Đội mũ bảo hộ, Mặc áo phản quang, Đứng yên 2 giây", thay bằng "Nhìn vào camera" và "Đứng yên khoảng 1 giây". Ô kết quả: tên, mã, giờ, câu thông báo; hiện `thong_bao_phu` (đang thiếu, điểm N7 trong `LOGIC_CHAM_CONG.md`). **Không hiện ảnh mặt mẫu đăng ký**; ảnh chụp của lượt vừa xong được hiện trong lúc hiện kết quả, danh sách hoạt động gần nhất không hiện ảnh. Đỏ cho `GIA_MAO`.
2. **Chi tiết công nhân, tab Khuôn mặt:** tiến độ "x/5 mẫu cho mô hình đang dùng"; số mẫu của mô hình cũ (nếu có) kèm nút "Tạo lại từ ảnh mẫu"; câu từ chối hiện rõ dưới khung chụp; điểm chống giả mạo và độ nét của từng mẫu (chỉ người có quyền dữ liệu khuôn mặt thấy).
3. **Lịch sử kiểm tra, chi tiết lượt:** nhãn tiếng Việt cho kết quả mới ("Cổng chỉ nhận khuôn mặt", "Nghi giả mạo khuôn mặt"); thời gian từng bước; với lượt `GIA_MAO` hiện người giống nhất kèm ghi chú "chỉ để tham khảo, không ghi công".
4. **Cấu hình cổng:** hiện chế độ cổng đang chạy; ở chế độ `chi_khuon_mat` ẩn ô "đồ bảo hộ bắt buộc".
5. `npm run build`; Playwright chạy qua; mở các trang ở `http://127.0.0.1:8000`, không lỗi console.

## G. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| K1 | `gate.che_do = khuon_mat_bao_ho` | Toàn bộ test cũ OK, luồng như trước |
| K2 | `FaceOnlyRound`: 3 khung, 1 mặt hợp lệ, `p_that` cao | `KHONG_KIEM_TRA`, số vector ≤ `so_khung_nhan_dang` |
| K3 | Đủ khung tốt trước hết giờ | Kết thúc sớm, số khung xử lý < `so_khung_toi_da` |
| K4 | Hết giờ, không có mặt hợp lệ | `KHONG_THAY_MAT` |
| K5 | ≥ 50% khung có 2 mặt cùng cỡ | `NHIEU_NGUOI`, không ghi công |
| K6 | Người phía sau có mặt nhỏ hơn 0,7 mặt chính | Không tính là nhiều người |
| K7 | `p_that_tb` < ngưỡng | `GIA_MAO`, `worker_id` rỗng, `khong_ghi`, lý do `gia_mao`, màu đỏ; có phiên mở cũng không ghi RA |
| K8 | `KHONG_KIEM_TRA` + nhận ra + trong cửa sổ vào | `ghi_vao` |
| K9 | `KHONG_KIEM_TRA` + ngoài cửa sổ vào | `khong_ghi`, `ngoai_gio_vao` như cũ |
| K10 | Câu thông báo các trường hợp mới | Đúng câu tiếng Việt, không có chữ về mũ, áo |
| K11 | `AntiSpoof` với mô hình giả: mặt sát mép ảnh, mặt rất nhỏ | Cắt đúng tỷ lệ, không lỗi |
| K12 | `SFaceRecognizer` qua giao diện mới | Vector giống hệt cách cũ |
| K13 | `auraface` khi ngưỡng `null` | Không khởi động, câu báo rõ |
| K14 | Kho mẫu chỉ nạp đúng `model_version`; số mẫu tối thiểu tính theo mô hình đang dùng | Đúng |
| K15 | `bo_nho` và `mariadb_vector` (vector ngẫu nhiên, 30 người × 5 mẫu, chạy trên MariaDB) | Cùng người đứng đầu, điểm lệch < 1e-4; ghi thời gian truy vấn |
| K16 | Đăng ký: mờ, nhỏ, giả mạo, giống người khác, không giống mẫu cũ, mẫu tốt | 5 lần từ chối đúng câu, 1 lần nhận |
| K17 | Xoá mẫu, xoá hết, cho nghỉ việc | Mất cả dòng `mau_mat_vector` (MariaDB) |
| K18 | `tao_lai_vector` chạy hai lần | Lần hai không tạo thêm; mẫu cũ còn nguyên |
| K19 | Migration `0002` upgrade / downgrade trên SQLite và MariaDB | Không lỗi, dữ liệu cũ giữ nguyên |
| K20 | Chế độ `chi_khuon_mat` khởi động | Không nạp YOLO |
| K21 | Sự kiện WebSocket, API lượt, `detail` | Không chứa vector (giữ test cũ, thêm kiểm tra cho chế độ mới) |

Test cần mô hình thật (AuraFace, MiniFASNet) thì bỏ qua có thông báo rõ khi thiếu tệp trọng số; còn lại dùng mô hình giả.

## H. Báo cáo cuối DA1 (rồi dừng chờ mình xác nhận)

- Số đo mục C.5 (bảng), kết quả `kiem_tra_auraface.py`, kết quả thử chống giả mạo.
- Kết quả hiệu chỉnh ngưỡng (tệp ở `docs/bao_cao/ket_qua_goc/`), đề xuất giá trị; **chưa** tự đổi `face.recognizer` hay ngưỡng nếu mình chưa đồng ý.
- Số test trước / sau (SQLite, MariaDB), Playwright, ảnh chụp màn hình cổng mới và tab Khuôn mặt.
- Có đổi cấu trúc CSDL: liệt kê; đã sao lưu và `upgrade` CSDL thật chưa.
- Các quyết định nhỏ đã tự chọn; những gì chưa làm được.
- Sau khi mình duyệt: đặt `gate.che_do: chi_khuon_mat` và `chong_gia_mao.bat: true` làm mặc định, cập nhật `docs/LOGIC_CHAM_CONG.md` mục 2 (điều kiện ghi công, câu thông báo), commit.
