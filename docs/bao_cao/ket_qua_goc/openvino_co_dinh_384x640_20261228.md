# OpenVINO cố định 384×640 so với bản động (28/12/2026 00:25)

`ppe_26s_sh17`, 50 khung 480×270 (16:9) cắt ngang từ `data/raw/cong_gia_v1`, 102 box; khớp so với PyTorch theo tiêu chí B4; tốc độ 200 khung, 2 vòng, CPU.

| Bản | Khung khớp | IoU nhỏ nhất | Lệch điểm lớn nhất | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng |
|---|---|---|---|---|---|---|---|
| Động (đang dùng) | 50/50 | 1,000 | 0,0000 | 87,3 | 76,7 | 141,2 | 74,2 / 78,4 |
| Cố định 384×640 | 50/50 | 1,000 | 0,0000 | 78,7 | 71,1 | 120,7 | 68,5 / 74,3 |
