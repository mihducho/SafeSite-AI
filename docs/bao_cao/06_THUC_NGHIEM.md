# Thực nghiệm

Mọi số liệu kèm lệnh và ngày chạy. Tệp kết quả gốc chép trong thư mục `ket_qua_goc/`. Mục chưa có số liệu ghi **CHƯA CÓ**.

## Tóm tắt trạng thái

| Mục | Trạng thái |
|---|---|
| Bảo hộ trên `cong_gia_v1`, kết quả cũ 38/43 | **Có.** Chạy lại 02/11/2026 ra đúng 38/43 |
| Thêm luật `nhieu_mat`, 40/43 | **Có.** Chạy lại 02/11/2026 ra đúng 40/43 |
| Nhận diện khuôn mặt trên `cong_gia_v1` với ảnh đăng ký riêng của A và B | **Có**, chạy 02/11/2026: 34/34 đúng, người lạ bị nhận nhầm 0/34. Chỉ có 2 người |
| Bộ `cong_gia_v2` | **Không quay**, theo quyết định ngày 02/11/2026; dùng `cong_gia_v1` thay thế (mục 5) |
| Đo trực tiếp với camera điện thoại | **Có**, chạy 02/11/2026, 12 lượt. Độ chính xác bảo hộ trong phiên này: **CHƯA CÓ** (không ghi đáp án từng lượt) |
| Cấu hình máy | **Có** |

## 1. Cấu hình máy chạy demo

Lệnh, ngày 02/11/2026: PowerShell `Get-CimInstance Win32_Processor`, `Win32_ComputerSystem`, `Win32_OperatingSystem`, `Win32_VideoController`; `python --version`; `torch.cuda.is_available()`.

| Mục | Giá trị |
|---|---|
| CPU | 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz, 4 nhân, 8 luồng |
| RAM | 15,73 GB |
| Hệ điều hành | Microsoft Windows 11 Home, 10.0.26200 |
| GPU | Intel(R) Iris(R) Xe Graphics. `torch.cuda.is_available()` = False, mô hình chạy trên CPU |
| Python | 3.13.7 |
| CSDL | MariaDB 12.2.2 trên cùng máy, cổng 3307 |

## 2. Dữ liệu `cong_gia_v1`

| Mục | Giá trị |
|---|---|
| Video | 43 video tự quay, thư mục `data/raw/cong_gia_v1`, khung 480×854 |
| Đáp án | `data/annotations/cong_gia_v1.csv`. Cột `nguoi` đang để trống |
| Vùng kiểm tra | `cong_gia_v1` trong `configs/gates.yaml`, gần trọn khung |
| Số người | 2 người. Phân cụm vector SFace ngày 02/11/2026, cosine giữa hai cụm 0,28 |

Mỗi video một lượt: lấy khung trong 1,5 giây đầu. Đáp án chia thành 13 điều kiện, xem bảng ở mục 3.3.

## 3. Bảo hộ trên `cong_gia_v1`

### 3.1. Kết quả

| Lần chạy | Lệnh | Ngày | FPS mô phỏng | Chỉ bảo hộ | Thêm luật `nhieu_mat` | Tệp kết quả |
|---|---|---|---|---|---|---|
| Chính thức | `scripts\evaluate_videos.py --videos data\raw\cong_gia_v1 --answers data\annotations\cong_gia_v1.csv --gate cong_gia_v1 --imgsz 640` | 21/10/2026 | 11,7 (đo tốc độ YOLO) | **38/43 (88,4%)** | | `runs/eval/20261021_224823_imgsz640/` |
| Kiểm tra lại | Như trên, thêm `--fps 11.7` | 02/11/2026 | 11,7 | **38/43 (88,4%)** | | `runs/eval/20261102_170942_imgsz640/`, chép ở `ket_qua_goc/bao_ho_tom_tat_20261102.md`, `bao_ho_ket_qua_20261102.csv` |
| Luật mặt | `scripts\evaluate_faces.py --videos data\raw\cong_gia_v1 --answers data\annotations\cong_gia_v1.csv --gate cong_gia_v1 --fps 11.7` | 02/11/2026 | 11,7 | 38/43 (88,4%) | **40/43 (93,0%)** | `runs/eval/20261102_171142_khuon_mat/`, chép ở `ket_qua_goc/khuon_mat_tom_tat_20261102.md`, `khuon_mat_ket_qua_20261102.csv` |
| Luật mặt, FPS đo cả luồng | `scripts\evaluate_faces.py --videos data\raw\cong_gia_v1 --answers data\annotations\cong_gia_v1.csv --gate cong_gia_v1` | 29/10/2026 | 6,5 (đo YOLO + YuNet + SFace) | 39/43 (90,7%) | 41/43 (95,3%) | `runs/eval/20261029_111830_khuon_mat/`, chép ở `ket_qua_goc/khuon_mat_tom_tat_20261029_fps6.5.md` |
| Kiểm tra lại, cùng lần đánh giá nhận diện | Mục 4.1, `--fps 6.5` | 02/11/2026 | 6,5 | **39/43 (90,7%)** | **41/43 (95,3%)** | `runs/eval/20261102_184745_khuon_mat/`, chép ở `ket_qua_goc/nhan_dien_AB_tom_tat_20261102.md` |

**Lưu ý khi trích dẫn:** 38/43 và 40/43 dùng tối đa 18 khung mỗi lượt (11,7 khung/giây). Khi chạy cả ba mô hình, máy chỉ xử lý được ít khung hơn: hàng 4 dùng tối đa 10 khung; lượt thật ngày 31/10 trung bình 8,6 khung (mục 6.3). Số 39/43 → 41/43 gần với điều kiện chạy thật hơn về số khung: phiên đo camera xử lý trung bình 9,8 khung (mục 6.1).

### 3.2. Chỉ số (lần chạy 02/11/2026)

| Chỉ số | Chỉ bảo hộ | Thêm `nhieu_mat` |
|---|---|---|
| Tỷ lệ đúng | 38/43 (88,4%) | 40/43 (93,0%) |
| Tỷ lệ đúng khi đã kết luận (bỏ `KHONG_XAC_DINH`) | 90,5% | |
| `KHONG_XAC_DINH` | 1/43 (2,3%) | 1/43 (2,3%) |
| Precision vi phạm | 100,0% | 100,0% |
| Recall vi phạm | 90,9% | 90,9% |
| TP / FP / FN / TN (34 lượt có đáp án `DAT` hoặc `KHONG_DAT`) | 20 / 0 / 2 / 12 | |
| Bỏ lọt: vi phạm nhưng ra `DAT` | 1 | 1 |

Ma trận nhầm lẫn, chỉ bảo hộ:

| Đáp án \ Kết quả | DAT | KHONG_DAT | KHONG_XAC_DINH | NHIEU_NGUOI | KHONG_CO_NGUOI |
|---|---|---|---|---|---|
| DAT | 12 | 0 | 0 | 0 | 0 |
| KHONG_DAT | 1 | 20 | 1 | 0 | 0 |
| NHIEU_NGUOI | 0 | 3 | 0 | 3 | 0 |
| KHONG_CO_NGUOI | 0 | 0 | 0 | 0 | 3 |

### 3.3. Theo điều kiện

| Điều kiện | Chỉ bảo hộ | Thêm `nhieu_mat` | Kết quả sau cùng |
|---|---|---|---|
| `ao_cam` | 2/2 | 2/2 | DAT 2 |
| `ao_xanh` | 2/2 | 2/2 | DAT 2 |
| `du_do` | 4/4 | 4/4 | DAT 4 |
| `hai_nguoi_canhnhau` | 3/3 | 3/3 | NHIEU_NGUOI 3 |
| `hai_nguoi_dungsau` | 0/3 | **2/3** | KHONG_DAT 1, NHIEU_NGUOI 2 |
| `mu_luoi_trai` | 4/4 | 4/4 | KHONG_DAT 4 |
| `mu_trang` | 4/4 | 4/4 | DAT 4 |
| `mubaohiem` | 4/4 | 4/4 | KHONG_DAT 4 |
| `non_la` | 1/3 | 1/3 | DAT 1, KHONG_DAT 1, KHONG_XAC_DINH 1 |
| `thieu_ao` | 4/4 | 4/4 | KHONG_DAT 4 |
| `thieu_ca_hai` | 3/3 | 3/3 | KHONG_DAT 3 |
| `thieu_mu` | 4/4 | 4/4 | KHONG_DAT 4 |
| `trong` | 3/3 | 3/3 | KHONG_CO_NGUOI 3 |

- Hai video đổi từ sai sang đúng nhờ luật `nhieu_mat`: `hai_nguoi_dungsau_01`, `hai_nguoi_dungsau_02`. Luật không làm hỏng nhóm nào khác.
- Ba lượt còn sai: `hai_nguoi_dungsau_03` (`KHONG_DAT`), `non_la_01` (`DAT`, nón lá bị nhận là mũ bảo hộ), `non_la_03` (`KHONG_XAC_DINH`).
- Bảng trên là mức 11,7 khung/giây. Ở mức 6,5 khung/giây (41/43): `hai_nguoi_dungsau` đúng 3/3; hai lượt còn sai là `non_la_01` (`DAT`) và `non_la_03` (`KHONG_XAC_DINH`).

### 3.4. So sánh `imgsz` và mô hình

Chạy ngày 21/10/2026, chi tiết ở `ket_qua_goc/ket_qua_danh_gia_cong_v1.md`.

| Chỉ số | `imgsz` 640 | `imgsz` 960 |
|---|---|---|
| Tỷ lệ đúng | 38/43 (88,4%) | 12/43 (27,9%) |
| Recall vi phạm | 90,9% | 22,7% |
| Thời gian một khung (trung vị, CPU) | 117 ms | 230 ms |

Mô hình YOLO11s trên tập test của dataset (278 ảnh, 4 046 đối tượng): precision 0,913, recall 0,752, mAP50 0,833, mAP50-95 0,586. Chi tiết và cách train: `ket_qua_goc/ket_qua_model_ppe.md`, `ket_qua_goc/huong_dan_train_ppe.md`.

## 4. Nhận diện khuôn mặt trên `cong_gia_v1`

Chạy ngày 02/11/2026. Bản tóm tắt của cả ba lần chạy chép nguyên ở `ket_qua_goc/nhan_dien_*_tom_tat_20261102.md`; số tổng hợp ở `ket_qua_goc/nhan_dien_tong_hop_20261102.json`.

### 4.1. Cách làm

| Mục | Giá trị |
|---|---|
| Người | 2 người. **A** = `data/anh_mau_mat/2` (CN008 trong CSDL thật), **B** = `data/anh_mau_mat/1` (CN007). Người dùng xác nhận; đối chiếu bằng vector ngày 02/11: cả 34 video một người đều khớp đúng phép gán này |
| Mẫu đăng ký | A 8 mẫu, B 6 mẫu, chụp từ camera cổng ngày 31/10/2026 (`face_samples.source = camera`), chất lượng 0,87–0,95. **Không lấy từ video test.** Vector đọc trực tiếp từ bảng `face_samples` vào bộ nhớ, không ghi ra tệp |
| Đáp án | Cột `nguoi` trong `data/annotations/cong_gia_v1.csv` (bản chép: `ket_qua_goc/dap_an_cong_gia_v1.csv`): A 20 video, B 14 video. 9 video để trống vì có 2 người hoặc không có người, không tính |
| Tốc độ mô phỏng | `--fps 6.5`, tối đa 10 khung mỗi lượt; thực tế trung bình 10,0 khung. Gần với phiên đo camera (9,8 khung) |
| Video | Khung 480×854, mặt rộng khoảng 60–70 px |
| Người lạ | Bộ video không có người thứ ba, nên đo bằng cách **chỉ đăng ký một người** và coi video của người kia là người lạ, làm cả hai chiều |

| Lần chạy | Đăng ký | Lệnh | Thư mục kết quả |
|---|---|---|---|
| 1 | A và B | `python cong_cu\danh_gia_ab.py AB` | `runs/eval/20261102_184745_khuon_mat/` |
| 2 | Chỉ A; video của B là người lạ | `python cong_cu\danh_gia_ab.py A` | `runs/eval/20261102_184916_khuon_mat/` |
| 3 | Chỉ B; video của A là người lạ | `python cong_cu\danh_gia_ab.py B` | `runs/eval/20261102_185045_khuon_mat/` |

`danh_gia_ab.py` gọi đúng `scripts/evaluate_faces.py` với `--videos data/raw/cong_gia_v1 --answers data/annotations/cong_gia_v1.csv --gate cong_gia_v1 --fps 6.5 --gallery ...`; chỉ thay chỗ đọc mẫu từ tệp `.npz` bằng đọc từ CSDL. `evaluate_faces.py` không bị sửa.

### 4.2. Kết quả ở ngưỡng đang dùng `match_threshold` = 0,40, `match_margin` = 0,05

| Chỉ số | Kết quả |
|---|---|
| Nhận đúng người | **34/34 (100%)** |
| Nhận nhầm sang người khác | **0** |
| Không nhận ra | **0** |
| Người lạ bị nhận nhầm thành công nhân | **0/34** (chỉ đăng ký A: 0/14; chỉ đăng ký B: 0/20) |

### 4.3. Quét ngưỡng

| Ngưỡng | Đúng | Nhầm | Không nhận ra | Người lạ bị nhận nhầm (chỉ A + chỉ B) |
|---|---|---|---|---|
| 0,30 | 34 | 0 | 0 | 6/34 (1 + 5) |
| 0,35 | 34 | 0 | 0 | 1/34 (0 + 1) |
| **0,40** | **34** | **0** | **0** | **0/34** |
| 0,45 | 33 | 0 | 1 | 0/34 |
| 0,50 | 27 | 0 | 7 | 0/34 |
| 0,55 | 20 | 0 | 14 | 0/34 |
| 0,60 | 10 | 0 | 24 | 0/34 |

Trong bảng, 0,40 là mức duy nhất vừa nhận đúng hết vừa không nhận nhầm người lạ. **Giữ nguyên ngưỡng 0,40, không đổi cấu hình.**

### 4.4. Phân bố điểm cùng người / khác người

Điểm của mỗi lượt theo `score_workers`, lần chạy 1 (34 lượt).

| Nhóm | Số lượt | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |
|---|---|---|---|---|---|
| Cùng người | 34 | 0,558 | **0,432** | 0,647 | 0,555 |
| Cùng người, A | 20 | 0,600 | 0,525 | 0,647 | 0,604 |
| Cùng người, B | 14 | 0,497 | 0,432 | 0,553 | 0,497 |
| Khác người | 34 | 0,270 | 0,178 | **0,350** | 0,268 |

| Khoảng điểm | Cùng người | Khác người |
|---|---|---|
| 0,1–0,2 | 0 | 2 |
| 0,2–0,3 | 0 | 26 |
| 0,3–0,4 | 0 | 6 |
| 0,4–0,5 | 7 | 0 |
| 0,5–0,6 | 17 | 0 |
| 0,6–0,7 | 10 | 0 |

Hai nhóm không chồng lên nhau: khác người cao nhất 0,350, cùng người thấp nhất 0,432. Ngưỡng 0,40 nằm trong khoảng trống đó, nhưng chỉ cách điểm thấp nhất của cùng người 0,032. Điểm của người lạ ở lần chạy 2 và 3 trùng với cột khác người vì cùng là các mẫu đó.

### 4.5. Kết quả theo loại mũ (ngưỡng 0,40, cả A và B đăng ký)

| Nhóm | Điều kiện | Số lượt | Nhận đúng | Điểm trung bình | Điểm thấp nhất |
|---|---|---|---|---|---|
| Có mũ bảo hộ | `du_do`, `mu_trang`, `ao_cam`, `ao_xanh`, `thieu_ao` | 16 | 16 | 0,537 | 0,432 |
| Không mũ | `thieu_mu`, `thieu_ca_hai` | 7 | 7 | 0,602 | 0,514 |
| Mũ lưỡi trai | `mu_luoi_trai` | 4 | 4 | 0,589 | 0,554 |
| Mũ bảo hiểm xe máy | `mubaohiem` | 4 | 4 | 0,571 | 0,549 |
| Nón lá | `non_la` | 3 | 3 | 0,506 | 0,454 |

Mỗi nhóm trộn hai người theo tỷ lệ khác nhau (B có điểm thấp hơn A), nên chênh lệch giữa các nhóm chưa đủ để kết luận loại mũ nào làm giảm điểm.

### 4.6. Giới hạn khi trích dẫn

- **Chỉ có 2 người, cùng một bối cảnh.** 100% và 0/34 chỉ đúng với bộ dữ liệu này, không phải tỷ lệ cho nhiều người. 34 lượt không độc lập vì lặp lại của 2 người.
- **Người lạ là giả lập** bằng cách bỏ đăng ký một người, không có người lạ thật.
- Chưa thử ngược sáng, thiếu sáng, khẩu trang, người giống nhau. Ngưỡng cần kiểm tra lại khi có thêm người.
- Lượt thật ở cổng ngày 31/10 có điểm 0,4309 (CN007) và 0,4404 (CN008), cũng thấp như nhóm thấp nhất ở trên, tức khá sát ngưỡng 0,40. Lượt không nhận ra lúc 23:41 có điểm 0,2855.
- Trong CSDL thật tới 31/10/2026 có 158 lượt: `DA_NHAN_RA` 52, `KHONG_NHAN_RA` 19, `KHONG_THAY_MAT` 87. Không rõ các lượt này có đáp án gì nên **không suy ra tỷ lệ** từ đây.
- Ảnh chụp giao diện ở `anh/` dùng mẫu lấy từ khung của chính bộ video, điểm cao hơn (0,68–0,89), **không dùng** cho đánh giá này.

### 4.7. Video của từng người

| Người | Video |
|---|---|
| A | `du_do_01–04`, `mu_luoi_trai_01–04`, `mubaohiem_01–04`, `thieu_ao_01–02`, `thieu_ca_hai_01`, `thieu_ca_hai_03`, `thieu_mu_01–04` |
| B | `ao_cam_01–02`, `ao_xanh_01–02`, `mu_trang_01–04`, `non_la_01–03`, `thieu_ao_03–04`, `thieu_ca_hai_02` |
| Cả A và B, không tính | `hai_nguoi_canhnhau_01–03`, `hai_nguoi_dungsau_01–03` |
| Không có người, không tính | `trong_01–03` |

## 5. Bộ `cong_gia_v2`

**Không quay.** Quyết định của người làm đề tài ngày 02/11/2026: dùng `cong_gia_v1` thay cho bộ v2 (ghi ở `DE_TAI.md` mục 16). Không có số liệu nào mang tên `cong_gia_v2`; khi viết báo cáo cần ghi là `cong_gia_v1`.

| Chỉ số yêu cầu | Giá trị lấy từ `cong_gia_v1` | Ở đâu |
|---|---|---|
| Tỷ lệ nhận đúng | 34/34 | Mục 4.2 |
| Người lạ bị nhận nhầm | 0/34 ở ngưỡng 0,40, người lạ giả lập | Mục 4.2 |
| Kết quả theo loại mũ | Có | Mục 4.5 |
| Phân bố điểm cùng người / khác người | Có | Mục 4.4 |
| Bảng quét ngưỡng | Có | Mục 4.3 |

Khác biệt so với yêu cầu của bộ v2 (`DE_TAI.md` mục 11.2):

| Nội dung | Yêu cầu v2 | `cong_gia_v1` |
|---|---|---|
| Số người đã đăng ký | 5–8 | 2 |
| Số người chưa đăng ký | 2–3 | 0, giả lập bằng cách bỏ đăng ký |
| Độ phân giải video | 720×1280 | 480×854 |
| Tình huống mũ, áo | Đội mũ, không mũ, mũ lưỡi trai hoặc nón lá, thiếu áo | Có đủ, thêm mũ bảo hiểm xe máy |

## 6. Đo trực tiếp với camera điện thoại

### 6.1. Kết quả phiên đo chính thức

- **Ngày chạy:** 2026-11-02, bắt đầu 18:25:10.
- **Lệnh:** `.venv\Scripts\python.exe scripts\do_truc_tiep.py --source http://<ẩn>:4747/video/force/1280x720 --so-luot 12`
- **Điều kiện:** DroidCam trên điện thoại đặt dọc, hình 720×1280 sau khi xoay 90°, cùng Wi-Fi với laptop; vùng kiểm tra lấy từ bảng `gates`; một người đứng trước camera; máy ở mục 1, ứng dụng web đã tắt.
- **Tệp gốc:** `do_truc_tiep/20261102_182858_do_truc_tiep.md`, `.json`.

Số khung/giây nhận được từ camera: **30,1** (đo 10 giây).

| Chỉ số | Số lượt | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |
|---|---|---|---|---|---|
| Từ lúc thấy mặt tới lúc có kết quả (ms) | 12 | **1829,1** | 1760 | 2008 | 1819,5 |
| Riêng một lượt kiểm tra (ms) | 12 | 1589,4 | 1527,8 | 1759,1 | 1574,4 |
| Số khung xử lý trong một lượt | 12 | 9,8 | 8 | 11 | 10 |
| Chiều rộng khuôn mặt (px, trung vị mỗi lượt) | 12 | 126,8 | 91 | 141 | 128 |
| YOLO + phân loại khung (ms/khung) | 12 | 88,9 | 83,2 | 98,9 | 87,2 |
| YuNet (ms/khung) | 12 | 55,7 | 53,7 | 59,9 | 55,2 |
| SFace (ms/mặt) | 12 | 17,5 | 16,6 | 21,4 | 17,1 |

| Pha của cổng | Thời gian đo (giây) | Tiến trình, % cả máy | Tiến trình, % của 1 nhân logic | Cả máy, % |
|---|---|---|---|---|
| Chờ (`CHO`) | 74,7 | 7,4 | 59,4 | 30,9 |
| Kiểm tra (`KIEM_TRA`) | 20,5 | 69,4 | 554,9 | 93,0 |
| Chờ người rời đi (`CHO_ROI_DI`) | 120,9 | 9,3 | 74,3 | 30,9 |

"Tiến trình" chỉ tính script đo. "Cả máy" gồm cả phần mềm khác đang mở trên laptop lúc đó. 100% của 1 nhân logic tương ứng 12,5% cả máy (8 nhân logic).

Diễn giải rút từ các số trên:

- Tổng thời gian 1 khung khoảng 162 ms (88,9 + 55,7 + 17,5), tức khoảng 6 khung/giây. Camera gửi 30 khung/giây nhưng cổng chỉ lấy khung mới nhất, nên 1,5 giây xử lý khoảng 10 khung, khớp với số đo 9,8.
- 1829 ms gồm khoảng 240 ms để đủ 3 khung thấy mặt ở chế độ chờ, cộng 1589 ms của lượt kiểm tra.
- Số đo dừng lúc có kết quả từ AI, chưa gồm thời gian ghi CSDL và gửi sự kiện tới màn hình.

Kết quả 13 lượt trong phiên đo:

| Kết quả | Số lượt | Lượt |
|---|---|---|
| `DAT` | 5 | 5, 6, 10, 11, 12 |
| `KHONG_DAT` | 2 | 1, 2 |
| `KHONG_XAC_DINH` | 2 | 7, 8 |
| `KHONG_CO_NGUOI` có thấy mặt | 3 | 3, 4, 9 |
| `KHONG_CO_NGUOI` không thấy mặt | 1 | Lượt bỏ, giữa lượt 1 và 2; không tính vào bảng trên |

**Không dùng bảng này làm độ chính xác bảo hộ:** phiên đo nhằm lấy thời gian và CPU, không ghi người đứng mặc gì ở từng lượt, nên không có đáp án để so.

**Hiện tượng cần lưu ý:** có 4 lượt báo `KHONG_CO_NGUOI` và 2 lượt `KHONG_XAC_DINH` dù có người đứng. Rộng mặt trong phiên đo là 91–141 px, trung vị 128 px, lớn hơn mức khoảng 105 px ở khoảng cách khuyến nghị 2,5–3 m (`DE_TAI.md` mục 4), tức là đứng gần hơn khuyến nghị. Nguyên nhân nhiều khả năng là đứng quá gần: chân ra ngoài vùng kiểm tra thì khung bị tính là `trong` (vùng xét **điểm chân**, cạnh dưới của vùng ở 0,989 chiều cao khung), đầu sát mép trên thì khung là `cat_dau`. Script đo không ghi loại từng khung nên **chưa khẳng định được cho 13 lượt này**. Căn cứ gián tiếp là 71 lượt thật ngày 31/10:

| Rộng mặt (px) | Khung hợp lệ | `trong` | `cat_dau` | Khác | Tỷ lệ khung hợp lệ |
|---|---|---|---|---|---|
| 80–110 | 221 | 61 | 2 | 11 | 74,9% |
| 110–130 | 41 | 5 | 7 | 3 | 73,2% |
| 130–160 | 26 | 22 | 6 | 0 | 48,1% |
| 160–400 | 25 | 55 | 52 | 0 | 18,9% |

### 6.2. Cách đo

Script: `scripts/do_truc_tiep.py`. Script chạy đúng vòng lặp cổng (`GateWorker`, YOLO + YuNet + SFace), **không ghi CSDL, không lưu ảnh, không ghi vector, không ghi địa chỉ IP camera**. CPU đo bằng thời gian CPU của tiến trình và `GetSystemTimes` của Windows, không cài thêm thư viện.

1. Tắt ứng dụng web (`Ctrl+C` ở cửa sổ `.\web`). DroidCam chỉ cho một kết nối; script báo lỗi nếu cổng 8000 đang chạy.
2. Mở DroidCam trên điện thoại, đặt dọc ở vị trí cổng, cùng Wi-Fi với laptop.
3. Chạy (nguồn hình, vùng, góc xoay lấy từ bảng `gates` như ứng dụng web):
   ```
   .venv\Scripts\python.exe scripts\do_truc_tiep.py --so-luot 12
   ```
   Điện thoại đổi IP thì báo không mở được camera. Khi đó xem IP trong ứng dụng DroidCam rồi chạy với nguồn mới; vùng và góc xoay vẫn lấy từ bảng `gates`:
   ```
   .venv\Scripts\python.exe scripts\do_truc_tiep.py --source http://<IP>:4747/video/force/1280x720 --so-luot 12
   ```
4. 10 giây đầu đo số khung/giây; 20 giây tiếp theo đo CPU khi chờ: **chưa đứng vào camera**.
5. Khi hiện `Bat dau`: đứng vào vị trí, đợi dòng `[Luot n/12]`, bước ra khỏi khung hình ít nhất 1 giây, rồi đứng vào lại. Lặp 12 lần.
6. Kết quả ghi vào `docs/bao_cao/do_truc_tiep/<thời gian>_do_truc_tiep.md` và `.json`, gồm lệnh, ngày chạy, máy, từng lượt.

Đã chạy thử script bằng tệp video ngày 02/11/2026 (tuỳ chọn `--thu`): hoạt động đúng. Số liệu chạy thử không ghi vào tài liệu này vì không phải camera thật.

### 6.3. Số liệu tham khảo đã có trong CSDL

Mỗi lượt của ứng dụng đều lưu số đo vào `ppe_checks.detail`. Lấy từ CSDL thật, 71 lượt có mặt, trong khoảng 31/10/2026 01:17 – 23:43 giờ Việt Nam. Lệnh chỉ đọc: `cong_cu/tk_luot_that.py`, chạy ngày 02/11/2026.

| Chỉ số | Số lượt | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |
|---|---|---|---|---|---|
| Từ lúc thấy mặt tới lúc có kết quả (ms) | 71 | 1856,6 | 1739 | 2159 | 1839 |
| Thời gian một lượt, `duration_ms` (ms) | 71 | 1595,3 | 1510,8 | 1713,5 | 1589,8 |
| Số khung xử lý trong một lượt | 71 | 8,6 | 5 | 11 | 9 |
| Rộng mặt (px, trung vị mỗi lượt) | 71 | 123,2 | 54 | 308 | 95 |
| YOLO + phân loại (ms/khung, trung bình mỗi lượt) | 71 | 104,3 | 85,9 | 170,2 | 99,5 |
| YuNet (ms/khung) | 71 | 61,0 | 53,7 | 103,2 | 59,0 |
| SFace (ms/mặt) | 71 | 19,8 | 16,3 | 50,6 | 17,7 |

**Giới hạn của bảng này:** đây là các lượt người dùng thử, khoảng cách đứng thay đổi nhiều (rộng mặt 54–308 px), CSDL không lưu nguồn hình theo từng lượt nên không chắc mọi lượt đều từ camera điện thoại. Không có số khung/giây và % CPU. Chỉ để đối chiếu với phiên đo chính thức ở mục 6.1; số thời gian của hai nguồn gần nhau (1856,6 ms và 1829,1 ms).

Hai lần chạy `evaluate_faces.py` cũng ghi thời gian trung vị mỗi khung: ngày 29/10 (`--fps` đo trên máy) YOLO 132, YuNet 33, SFace 23 ms; ngày 02/11 YOLO 152, YuNet 38, SFace 28 ms. Lần 02/11 chạy khi máy đang làm việc khác nên không dùng để so tốc độ.

## 7. Dữ liệu chạy thử trong ảnh chụp

Xem `09_ANH_CHUP.md`. Các lượt ở đó dùng để minh hoạ giao diện, không tính vào kết quả đánh giá.
