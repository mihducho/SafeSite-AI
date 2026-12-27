# Đối chiếu OpenVINO với PyTorch (27/12/2026 23:59)

- **Khung:** 50 khung lấy đều từ `data/raw/cong_gia_v1` (video sẵn có của cổng, chưa phải phòng lab).
- **Đạt** = cùng số box mỗi lớp (3 lớp dùng), IoU ≥ 0,95, điểm lệch ≤ 0,02; conf 0.35, imgsz 640, OpenVINO FP32, kích thước vào động.
- GPU Iris Xe chỉ để tham khảo: hệ thống ghim OpenVINO ở CPU.

| Mô hình | Thiết bị | Khung đạt | Khung cùng số box | Số box ghép | IoU nhỏ nhất | Lệch điểm lớn nhất |
|---|---|---|---|---|---|---|
| ppe_26s_sh17 | CPU | 50/50 | 50/50 | 100 | 1,000 | 0,0000 |
| ppe_26s_sh17 | GPU Iris Xe | 49/50 | 50/50 | 100 | 0,993 | 0,2313 |
| ppe_26s | CPU | 50/50 | 50/50 | 136 | 1,000 | 0,0000 |
| ppe_26s | GPU Iris Xe | 41/50 | 47/50 | 135 | 0,989 | 0,3654 |
| ppe_s | CPU | 50/50 | 50/50 | 130 | 1,000 | 0,0000 |
| ppe_s | GPU Iris Xe | 42/50 | 48/50 | 129 | 0,933 | 0,0336 |
