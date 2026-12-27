# So phiên bản ultralytics với `ppe_26s_sh17` (28/12/2026 00:18)

- **Mốc (a):** ultralytics 8.4.262 mặc định, PyTorch; đầu ra không NMS: không (vẫn NMS).
- 50 khung lấy đều từ `data/raw/cong_gia_v1`, imgsz 640, conf 0.25. Khớp = cùng số box mỗi lớp, IoU ≥ 0,95, điểm lệch ≤ 0,02.

| So với (a) | Khung khớp | Cùng số box | Box (a) / bản này | IoU nhỏ nhất | Lệch điểm lớn nhất |
|---|---|---|---|---|---|
| (b) 8.4.152 PyTorch, `nms=False` | 5/50 | 47/50 | 105 / 102 | 0,964 | 0,4750 |
| (c) OpenVINO CPU của dự án | 5/50 | 47/50 | 105 / 102 | 0,964 | 0,4750 |
| (d) 8.4.152 PyTorch, mặc định (NMS) | 50/50 | 50/50 | 105 / 105 | 0,996 | 0,0000 |

## Khung không khớp

| Bản | Khung | Mốc (a) | Bản này |
|---|---|---|---|
| (b) | 0 | Person 0.92, Hardhat 0.88, Safety-Vest 0.56 | Person 0.95, Hardhat 0.41, Safety-Vest 0.38 |
| (b) | 1 | Person 0.94, Hardhat 0.87, Safety-Vest 0.44 | Person 0.96, Hardhat 0.90 |
| (b) | 2 | Person 0.83, Hardhat 0.84, Safety-Vest 0.51 | Person 0.91, Hardhat 0.86 |
| (b) | 3 | Person 0.86, Hardhat 0.88, Safety-Vest 0.57 | Person 0.92, Hardhat 0.92, Safety-Vest 0.46 |
| (b) | 4 | Person 0.93, Hardhat 0.80, Safety-Vest 0.91 | Person 0.95, Hardhat 0.85, Safety-Vest 0.95 |
| (b) | 5 | Person 0.87, Hardhat 0.38, Safety-Vest 0.91 | Person 0.91, Hardhat 0.34, Safety-Vest 0.94 |
| (b) | 6 | Person 0.85, Hardhat 0.88, Safety-Vest 0.93 | Person 0.93, Hardhat 0.93, Safety-Vest 0.95 |
| (b) | 7 | Person 0.84, Hardhat 0.89, Safety-Vest 0.91 | Person 0.91, Hardhat 0.93, Safety-Vest 0.95 |
| (b) | 8 | Person 0.89, Hardhat 0.92, Safety-Vest 0.92 | Person 0.94, Hardhat 0.94, Safety-Vest 0.94 |
| (b) | 9 | Person 0.93, Hardhat 0.90, Safety-Vest 0.93 | Person 0.95, Hardhat 0.93, Safety-Vest 0.95 |
| (b) | 10 | Person 0.94, Hardhat 0.86, Safety-Vest 0.93 | Person 0.97, Hardhat 0.92, Safety-Vest 0.96 |
| (b) | 11 | Person 0.95, Hardhat 0.89, Safety-Vest 0.93 | Person 0.97, Hardhat 0.93, Safety-Vest 0.95 |
| (b) | 12 | Person 0.93, Hardhat 0.88, Safety-Vest 0.85 | Person 0.96, Hardhat 0.90, Safety-Vest 0.84 |
| (b) | 13 | Person 0.91, Hardhat 0.88, Safety-Vest 0.80 | Person 0.95, Hardhat 0.91, Safety-Vest 0.81 |
| (b) | 14 | Person 0.91, Hardhat 0.91, Safety-Vest 0.88 | Person 0.94, Hardhat 0.92, Safety-Vest 0.89 |
| (b) | 15 | Person 0.92, Person 0.93 | Person 0.95, Person 0.96 |
| (b) | 16 | Person 0.91, Person 0.94 | Person 0.95, Person 0.96 |
| (b) | 17 | Person 0.91, Person 0.93 | Person 0.95, Person 0.96 |
| (b) | 18 | Person 0.87, Person 0.88 | Person 0.92, Person 0.92 |
| (b) | 19 | Person 0.89, Person 0.92 | Person 0.92, Person 0.93 |
| (b) | 20 | Person 0.87, Person 0.88 | Person 0.91, Person 0.92 |
| (b) | 21 | Person 0.90, Safety-Vest 0.92 | Person 0.92, Safety-Vest 0.96 |
| (b) | 22 | Person 0.88, Safety-Vest 0.92 | Person 0.91, Safety-Vest 0.96 |
| (b) | 23 | Person 0.92 | Person 0.94 |
| (b) | 24 | Person 0.93 | Person 0.96 |
| (b) | 25 | Person 0.87, Hardhat 0.85, Safety-Vest 0.90 | Person 0.90, Hardhat 0.89, Safety-Vest 0.92 |
| (b) | 26 | Person 0.90, Hardhat 0.76, Safety-Vest 0.88 | Person 0.93, Hardhat 0.70, Safety-Vest 0.90 |
| (b) | 27 | Person 0.89, Hardhat 0.83 | Person 0.92, Hardhat 0.86 |
| (b) | 28 | Person 0.89, Hardhat 0.39 | Person 0.92, Hardhat 0.31 |
| (b) | 29 | Person 0.90 | Person 0.93 |
| (b) | 30 | Person 0.92 | Person 0.94 |
| (b) | 31 | Person 0.93, Safety-Vest 0.91 | Person 0.95, Safety-Vest 0.95 |
| (b) | 32 | Person 0.93, Safety-Vest 0.91 | Person 0.96, Safety-Vest 0.95 |
| (b) | 33 | Person 0.92, Safety-Vest 0.89 | Person 0.94, Safety-Vest 0.93 |
| (b) | 34 | Person 0.92, Safety-Vest 0.85 | Person 0.94, Safety-Vest 0.92 |
| (b) | 35 | Person 0.91, Safety-Vest 0.40 | Person 0.94, Safety-Vest 0.46 |
| (b) | 36 | Person 0.94, Hardhat 0.90 | Person 0.96, Hardhat 0.93 |
| (b) | 37 | Person 0.90, Hardhat 0.66 | Person 0.93, Hardhat 0.64 |
| (b) | 38 | Person 0.90, Hardhat 0.27 | Person 0.93 |
| (b) | 39 | Person 0.90, Hardhat 0.84 | Person 0.93, Hardhat 0.87 |
| (b) | 41 | Person 0.94 | Person 0.97 |
| (b) | 44 | Person 0.91, Safety-Vest 0.90 | Person 0.94, Safety-Vest 0.93 |
| (b) | 45 | Person 0.90, Safety-Vest 0.92 | Person 0.95, Safety-Vest 0.95 |
| (b) | 46 | Person 0.93, Safety-Vest 0.65 | Person 0.95, Safety-Vest 0.66 |
| (b) | 48 | Person 0.32 | Person 0.35 |
| (c) | 0 | Person 0.92, Hardhat 0.88, Safety-Vest 0.56 | Person 0.95, Hardhat 0.41, Safety-Vest 0.38 |
| (c) | 1 | Person 0.94, Hardhat 0.87, Safety-Vest 0.44 | Person 0.96, Hardhat 0.90 |
| (c) | 2 | Person 0.83, Hardhat 0.84, Safety-Vest 0.51 | Person 0.91, Hardhat 0.86 |
| (c) | 3 | Person 0.86, Hardhat 0.88, Safety-Vest 0.57 | Person 0.92, Hardhat 0.92, Safety-Vest 0.46 |
| (c) | 4 | Person 0.93, Hardhat 0.80, Safety-Vest 0.91 | Person 0.95, Hardhat 0.85, Safety-Vest 0.95 |
| (c) | 5 | Person 0.87, Hardhat 0.38, Safety-Vest 0.91 | Person 0.91, Hardhat 0.34, Safety-Vest 0.94 |
| (c) | 6 | Person 0.85, Hardhat 0.88, Safety-Vest 0.93 | Person 0.93, Hardhat 0.93, Safety-Vest 0.95 |
| (c) | 7 | Person 0.84, Hardhat 0.89, Safety-Vest 0.91 | Person 0.91, Hardhat 0.93, Safety-Vest 0.95 |
| (c) | 8 | Person 0.89, Hardhat 0.92, Safety-Vest 0.92 | Person 0.94, Hardhat 0.94, Safety-Vest 0.94 |
| (c) | 9 | Person 0.93, Hardhat 0.90, Safety-Vest 0.93 | Person 0.95, Hardhat 0.93, Safety-Vest 0.95 |
| (c) | 10 | Person 0.94, Hardhat 0.86, Safety-Vest 0.93 | Person 0.97, Hardhat 0.92, Safety-Vest 0.96 |
| (c) | 11 | Person 0.95, Hardhat 0.89, Safety-Vest 0.93 | Person 0.97, Hardhat 0.93, Safety-Vest 0.95 |
| (c) | 12 | Person 0.93, Hardhat 0.88, Safety-Vest 0.85 | Person 0.96, Hardhat 0.90, Safety-Vest 0.84 |
| (c) | 13 | Person 0.91, Hardhat 0.88, Safety-Vest 0.80 | Person 0.95, Hardhat 0.91, Safety-Vest 0.81 |
| (c) | 14 | Person 0.91, Hardhat 0.91, Safety-Vest 0.88 | Person 0.94, Hardhat 0.92, Safety-Vest 0.89 |
| (c) | 15 | Person 0.92, Person 0.93 | Person 0.95, Person 0.96 |
| (c) | 16 | Person 0.91, Person 0.94 | Person 0.95, Person 0.96 |
| (c) | 17 | Person 0.91, Person 0.93 | Person 0.95, Person 0.96 |
| (c) | 18 | Person 0.87, Person 0.88 | Person 0.92, Person 0.92 |
| (c) | 19 | Person 0.89, Person 0.92 | Person 0.92, Person 0.93 |
| (c) | 20 | Person 0.87, Person 0.88 | Person 0.91, Person 0.92 |
| (c) | 21 | Person 0.90, Safety-Vest 0.92 | Person 0.92, Safety-Vest 0.96 |
| (c) | 22 | Person 0.88, Safety-Vest 0.92 | Person 0.91, Safety-Vest 0.96 |
| (c) | 23 | Person 0.92 | Person 0.94 |
| (c) | 24 | Person 0.93 | Person 0.96 |
| (c) | 25 | Person 0.87, Hardhat 0.85, Safety-Vest 0.90 | Person 0.90, Hardhat 0.89, Safety-Vest 0.92 |
| (c) | 26 | Person 0.90, Hardhat 0.76, Safety-Vest 0.88 | Person 0.93, Hardhat 0.70, Safety-Vest 0.90 |
| (c) | 27 | Person 0.89, Hardhat 0.83 | Person 0.92, Hardhat 0.86 |
| (c) | 28 | Person 0.89, Hardhat 0.39 | Person 0.92, Hardhat 0.31 |
| (c) | 29 | Person 0.90 | Person 0.93 |
| (c) | 30 | Person 0.92 | Person 0.94 |
| (c) | 31 | Person 0.93, Safety-Vest 0.91 | Person 0.95, Safety-Vest 0.95 |
| (c) | 32 | Person 0.93, Safety-Vest 0.91 | Person 0.96, Safety-Vest 0.95 |
| (c) | 33 | Person 0.92, Safety-Vest 0.89 | Person 0.94, Safety-Vest 0.93 |
| (c) | 34 | Person 0.92, Safety-Vest 0.85 | Person 0.94, Safety-Vest 0.92 |
| (c) | 35 | Person 0.91, Safety-Vest 0.40 | Person 0.94, Safety-Vest 0.46 |
| (c) | 36 | Person 0.94, Hardhat 0.90 | Person 0.96, Hardhat 0.93 |
| (c) | 37 | Person 0.90, Hardhat 0.66 | Person 0.93, Hardhat 0.64 |
| (c) | 38 | Person 0.90, Hardhat 0.27 | Person 0.93 |
| (c) | 39 | Person 0.90, Hardhat 0.84 | Person 0.93, Hardhat 0.87 |
| (c) | 41 | Person 0.94 | Person 0.97 |
| (c) | 44 | Person 0.91, Safety-Vest 0.90 | Person 0.94, Safety-Vest 0.93 |
| (c) | 45 | Person 0.90, Safety-Vest 0.92 | Person 0.95, Safety-Vest 0.95 |
| (c) | 46 | Person 0.93, Safety-Vest 0.65 | Person 0.95, Safety-Vest 0.66 |
| (c) | 48 | Person 0.32 | Person 0.35 |

## Sau khi nâng lên 8.4.262

**Y5, YOLO11s (`ppe_s`) trước và sau khi nâng**, 20 khung cố định từ `data/raw/cong_gia_v1` (mẫu lưu bằng 8.4.152: `tests/du_lieu/y5_yolo11s_20_khung.json`):

| | 8.4.152 | 8.4.262 |
|---|---|---|
| Box Person | 31 | 31 |
| Box Hardhat | 10 | 10 |
| Box Safety-Vest | 14 | 14 |

20/20 khung đạt. IoU nhỏ nhất 0,996; điểm lệch lớn nhất 0,000005 (ngưỡng: IoU ≥ 0,95, lệch ≤ 0,02).

**Đã xuất lại OpenVINO sau khi nâng**, cả ba mô hình (`metadata.yaml` trong từng thư mục xuất):

| Mô hình | Lúc xuất | ultralytics | Đầu ra | Khớp PyTorch (CPU) |
|---|---|---|---|---|
| ppe_26s_sh17 | 28/12/2026 00:20:40 | 8.4.262 | không NMS | 50/50 |
| ppe_s | 28/12/2026 00:20:55 | 8.4.262 | thường (YOLO11 chỉ có một đầu ra) | 50/50 |
| ppe_26s | 28/12/2026 00:21:11 | 8.4.262 | không NMS | 50/50 |
