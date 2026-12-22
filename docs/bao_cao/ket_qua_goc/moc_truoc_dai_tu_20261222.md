# Mốc trước đại tu (DA0, 22/12/2026)

Số liệu của hệ thống **trước khi** làm các giai đoạn đồ án DA1–DA8 (DE_TAI_DO_AN.md mục 9), để so sánh về sau.
Mọi số dưới đây đo thật trên máy ghi ở mục 1, ngày 22/12/2026. Chỗ nào chưa làm thì ghi "chưa làm".

- Nhánh `do-an`, tách từ `main` tại `ccdebe2`. Cổng chạy chế độ cũ `gate.che_do: khuon_mat_bao_ho` (YOLO bảo hộ + YuNet + SFace).
- Tệp gốc: [đo cổng](do_truc_tiep/20261222_182709_do_truc_tiep.md) (`.json` cùng tên), log test trong
  [moc_truoc_dai_tu_20261222/](moc_truoc_dai_tu_20261222/).

## 1. Máy và phần mềm

| Mục | Giá trị |
|---|---|
| CPU | 11th Gen Intel Core i5-1135G7 @ 2.40 GHz, 4 nhân, 8 nhân logic, không dùng GPU |
| RAM | 15,73 GB |
| Hệ điều hành | Windows 11 Home 10.0.26300 |
| Python | 3.13.7 (`.venv`) |
| CSDL | MariaDB 12.2.2 (`SELECT VERSION()` = `12.2.2-MariaDB`); test: SQLite trong bộ nhớ |
| Webcam laptop | Integrated Webcam (USB VID_0C45/PID_671E), chỉ số 0 |

| Thư viện | Phiên bản | Thư viện | Phiên bản |
|---|---|---|---|
| ultralytics | 8.4.152 | fastapi | 0.162.0 |
| torch | 2.14.0 (+cpu) | starlette | 1.10.0 |
| torchvision | 0.29.0 | uvicorn | 0.54.0 |
| opencv-python | 5.0.0.93 | SQLAlchemy | 2.1.6 |
| numpy | 2.5.3 | PyMySQL | 1.2.3 |
| Pillow | 12.3.0 | alembic (mới, DA0) | 1.20.1 |
| PyYAML | 6.0.3 | Mako (mới, DA0) | 1.4.3 |
| openpyxl | 3.1.5 | httpx | 0.28.1 |

| Mô hình đang dùng | Tệp (thư mục `weights/`, không nằm trong git) |
|---|---|
| Phát hiện bảo hộ | `ppe_s/weights/best.pt` (YOLO11s tự huấn luyện, 18,3 MB) |
| Tìm khuôn mặt | `face/face_detection_yunet_2023mar.onnx` (YuNet) |
| Nhận dạng khuôn mặt | `face/face_recognition_sface_2021dec.onnx` (SFace, ngưỡng cosine 0,40, cách biệt 0,05) |

## 2. Test tự động

Chạy toàn bộ `python -m unittest discover -s tests`. MariaDB: `TEST_DATABASE_URL` trỏ tới CSDL `test_safegate`.

| Lần chạy | SQLite | MariaDB |
|---|---|---|
| Trước DA0 (17:51) | `Ran 350 tests in 34.254s` — `OK` | `Ran 350 tests in 131.915s` — `OK` |
| Sau DA0 (18:09) | `Ran 373 tests in 26.921s` — `OK (skipped=4)` | `Ran 373 tests in 161.001s` — `OK` |
| Kết thúc DA0 (19:49) | `Ran 376 tests in 27.045s` — `OK (skipped=4)` | `Ran 376 tests in 113.697s` — `OK` |

- 26 test mới: 12 trong `tests/test_migrations.py` (M1–M4), 11 trong `tests/test_cau_hinh_do_an.py`, 3 trong
  `tests/test_seed.py` (chặn `seed_demo.py --reset` với CSDL không có chữ `test` / `demo` trong tên). 4 test bị
  bỏ qua trên SQLite là test M4 / M1 / M2 chạy trên MariaDB. Không sửa kỳ vọng của test cũ.
- Thời gian chạy **không dùng để so sánh**: lần "trước" chạy cùng lúc với việc tải gói pip và thử tracker. Trên
  MariaDB ba lần chạy lần lượt mất 131,9 / 161,0 / 113,7 giây, tức dao động theo tải của máy, không phải do thay đổi
  của DA0.

## 3. Thời gian một lượt ở cổng (webcam laptop)

Lệnh: `python scripts\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 10 --out docs/bao_cao/ket_qua_goc/do_truc_tiep`
(vùng `cong_gia_v1` = cả khung hình, không xoay; không ghi CSDL, không lưu ảnh).

- Khung hình 1280×720, nhận **30,0 khung/giây** (đo 10 giây).
- 10 lượt tính được, không bỏ lượt nào. Cả 10 lượt ra `KHONG_DAT`; lần đo này chỉ đo thời gian, không đánh giá
  đúng / sai.

| Chỉ số | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |
|---|---|---|---|---|
| **Từ lúc thấy mặt tới lúc có kết quả (ms)** | **1816,0** | **1764** | **1881** | **1818,5** |
| Riêng 1 lượt kiểm tra (ms) | 1582,3 | 1531,9 | 1644,8 | 1580,5 |
| Số khung xử lý trong 1 lượt | 9,7 | 8 | 10 | 10 |
| Chiều rộng khuôn mặt (px) | 164,7 | 128 | 282 | 142 |
| YOLO + phân loại khung (ms/khung) | 91,1 | 84,3 | 114,1 | 88,8 |
| YuNet (ms/khung) | 57,2 | 55,5 | 61,4 | 56,5 |
| SFace (ms/khuôn mặt) | 17,7 | 16,2 | 20,3 | 17,1 |

CPU theo pha của cổng:

| Pha | Thời gian đo (giây) | Tiến trình, % cả máy | Tiến trình, % của 1 nhân logic | Cả máy, % |
|---|---|---|---|---|
| Chờ (CHO) | 75,7 | 6,3 | 50,4 | 30,7 |
| Kiểm tra (KIEM_TRA) | 16,2 | 65,0 | 520,3 | 94,0 |
| Chờ người rời đi (CHO_ROI_DI) | 117,8 | 8,0 | 63,9 | 33,9 |

Cách đọc: lúc kiểm tra, chương trình dùng khoảng 5,2 nhân logic (520 %), cả máy gần đầy (94 %). Lúc chờ chỉ dùng
khoảng nửa nhân. Cột "Cả máy" gồm cả các chương trình khác đang mở (VS Code, trình duyệt).

So với lần đo F4 ngày 02/11/2026 (camera điện thoại DroidCam 720×1280, 12 lượt,
[docs/bao_cao/do_truc_tiep/20261102_182858_do_truc_tiep.md](../do_truc_tiep/20261102_182858_do_truc_tiep.md)):
từ lúc thấy mặt tới lúc có kết quả trung bình 1829,1 ms (1760–2008). Hai lần đo gần như nhau, nên thời gian
chủ yếu do phần xử lý (khoảng 10 khung × YOLO + YuNet + SFace), không do loại camera.

## 4. Camera

**Thử hai camera cùng lúc: chưa làm, sẽ làm khi có webcam USB.** Script đã sẵn sàng: `scripts/thu_hai_camera.py`.
Lệnh sẽ chạy:

```powershell
.\.venv\Scripts\python.exe scripts\thu_hai_camera.py --liet-ke
.\.venv\Scripts\python.exe scripts\thu_hai_camera.py --cong 0 --giam-sat 1 --giay 30 --backend dshow msmf --phan-giai-giam-sat 1280x720 1920x1080 --luu-anh
```

Kiểm tra script với riêng webcam laptop (5 giây mỗi cách mở, xin 1280×720):

| Cách mở (`camera.backend`) | OpenCV dùng | Nhận | Khung/giây thực | Camera báo | Mở camera (ms) | Đọc lỗi | Khoảng trống |
|---|---|---|---|---|---|---|---|
| `mac_dinh` (như hiện nay) | MSMF | 1280×720 | 30,6 | 30,0 | 2949 | 0 | 0 |
| `dshow` | DSHOW | 1280×720 | 10,0 | -1 | 1739 | 0 | 0 |
| `msmf` | MSMF | 1280×720 | 30,3 | 30,0 | 2385 | 0 | 0 |

Webcam laptop mở bằng DirectShow chỉ được 10 khung/giây ở 1280×720, MSMF được 30. Sau DA0 đã chốt
`camera.backend: msmf` trong `configs/settings.yaml` (DE_TAI_DO_AN.md mục 13). Mở lại bằng cấu hình đó: MSMF, 1280×720,
30,0 khung/giây, đọc lỗi 0.

## 5. Kiểm kê cho các giai đoạn sau (chỉ đọc và thử, chưa cài vào dự án)

| Mục | Kết quả |
|---|---|
| PersonTracker | Không còn trong dự án (chuyển vào `_old/` ở `0d2a191`, xoá cùng `_old/` ở `07944cd`). Lấy bản cũ ra thư mục tạm: 4 test cũ đạt với ultralytics 8.4.152 cho `botsort_tracking.yaml`, `bytetrack.yaml`, `botsort.yaml` (hộp giả lập). `lap` 0.5.13 đã có sẵn |
| yolo26n.pt | Tải bản chính thức (5,5 MB) vào thư mục tạm, nạp được: detect, 80 lớp. Ảnh mẫu `bus.jpg` ra 1 bus + 4 person. Suy luận CPU ảnh 640: trung vị 51 ms (48–99, 10 lần) |
| Xuất OpenVINO | `export_formats()` có `openvino`. `model.export(format="openvino")` báo `No module named 'openvino'` (đã tắt tự cài; không cài gì) |
| onnxruntime | `pip download` được `onnxruntime-1.32.0-cp313-cp313-win_amd64.whl` (15,9 MB, MIT). Kéo thêm `protobuf` 7.37.1, `flatbuffers` 26.12.11 (máy chưa có) |
| openvino | `pip download` được `openvino-2026.5.1-23908-cp313-cp313-win_amd64.whl` (83,5 MB, Apache-2.0). Cần `numpy<2.6.0` (đang có 2.5.3, hợp), kéo thêm `openvino-telemetry` |
| reportlab | Bản mới nhất 5.1.3 cần **Pillow >= 13.0.0** và `charset-normalizer`; máy đang có Pillow 12.3.0, cài sẽ nâng Pillow. Bản 4.5.1 chỉ cần Pillow >= 9.0.0 |
| MariaDB VECTOR | Chạy được trên 12.2.2 (CSDL `test_safegate`, bảng thử đã xoá), cú pháp bên dưới |

Cú pháp VECTOR đã chạy được:

```sql
CREATE TABLE t (id INT PRIMARY KEY, v VECTOR(4) NOT NULL, VECTOR INDEX (v) DISTANCE=cosine);
INSERT INTO t VALUES (1, VEC_FromText('[1,0,0,0]')), (2, VEC_FromText('[0.9,0.1,0,0]')), (3, VEC_FromText('[0,0,1,0]'));
SELECT id, VEC_DISTANCE_COSINE(v, VEC_FromText('[1,0,0,0]')) d FROM t ORDER BY d LIMIT 2;
-- id 1, d = 0.0 ; id 2, d = 0.00612
```

- `SHOW CREATE TABLE` ghi lại thành `` VECTOR KEY `v` (`v`) `DISTANCE`=cosine ``.
- `EXPLAIN` của câu `SELECT` trên: `type = index`, `key = v`, tức là dùng chỉ mục vector.
- Có thêm `VEC_ToText(v)` (đọc ra `[0.9,0.1,0,0]`) và `VEC_DISTANCE(v, ...)`, hàm này tự chọn khoảng cách theo chỉ mục.
- Chèn vector sai số chiều (3 thay vì 4) bị từ chối: lỗi 1292 `Incorrect vector value`.
- Biến hệ thống: `mhnsw_default_distance = euclidean`, `mhnsw_default_m = 6`, `mhnsw_ef_search = 20`. Muốn
  khoảng cách cosine thì phải ghi `DISTANCE=cosine` trong chỉ mục như trên.
