# Tốc độ suy luận YOLO (27/12/2026 23:52)

- **Máy:** 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz, RAM 15.73 GB. CPU cả máy lúc chưa đo: 33% (ứng dụng khác đang mở).
- **Video:** `data/raw/cong_gia_v1/du_do_02.mp4`, 200 khung mỗi tổ hợp (2 vòng, vòng 2 đảo thứ tự), bỏ 10 khung đầu mỗi vòng, imgsz 640.
- **ms/khung** gồm thu nhỏ ảnh, suy luận, lọc kết quả; không gồm đọc video. CPU: trung bình lúc đo.
- GPU Iris Xe chỉ để tham khảo: hệ thống ghim OpenVINO ở CPU.
- Chưa có video phòng lab nên dùng video cổng quay dọc 480×854 (vào mạng 384×640, bằng số điểm ảnh của khung ngang 16:9 640×384). Chạy lại khi có video lab.

## YOLO chạy một mình, YOLO chạy liên tục hết sức

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy |
|---|---|---|---|---|---|---|---|
| ppe_s | PyTorch | 102,7 | 95,5 | 141,4 | 94,5 / 97,9 | 5,4 | 100% |
| ppe_s | OpenVINO CPU | 72,1 | 66,6 | 102,9 | 68,9 / 64,8 | 3,3 | 70% |
| ppe_26s_sh17 | PyTorch | 105,2 | 98,4 | 137,7 | 98,2 / 99,0 | 5,8 | 100% |
| ppe_26s_sh17 | OpenVINO CPU | 68,0 | 63,8 | 95,1 | 63,6 / 64,1 | 3,4 | 69% |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 32,6 | 32,1 | 35,5 | 32,0 / 32,2 | 2,0 | 57% |

## Khi cổng `chi_khuon_mat` đang chạy, YOLO chạy liên tục hết sức

Cổng chạy cùng tiến trình với video `data/raw/cong_gia_v1/du_do_02.mp4` phát lặp lại (luôn có người: nặng hơn thực tế).

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Lượt cổng | Lượt cổng, trung vị (ms) |
|---|---|---|---|---|---|---|---|---|---|
| ppe_s | PyTorch | 125,7 | 117,0 | 168,0 | 116,1 / 118,2 | 5,9 | 100% | 6 | 1172 |
| ppe_s | OpenVINO CPU | 92,5 | 82,2 | 169,0 | 82,1 / 82,3 | 3,8 | 75% | 6 | 788 |
| ppe_26s_sh17 | PyTorch | 137,5 | 125,1 | 208,1 | 118,6 / 134,7 | 5,6 | 100% | 7 | 1069 |
| ppe_26s_sh17 | OpenVINO CPU | 87,7 | 79,2 | 150,9 | 79,8 / 78,4 | 3,8 | 74% | 4 | 794 |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 35,7 | 34,9 | 42,9 | 34,7 / 35,3 | 3,0 | 66% | 2 | 949 |

## Khi cổng `chi_khuon_mat` đang chạy, YOLO giữ nhịp 5 khung/giây (`giam_sat.fps`)

Cổng chạy cùng tiến trình với video `data/raw/cong_gia_v1/du_do_02.mp4` phát lặp lại (luôn có người: nặng hơn thực tế).

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Lượt cổng | Lượt cổng, trung vị (ms) |
|---|---|---|---|---|---|---|---|---|---|
| ppe_26s_sh17 | PyTorch | 151,1 | 141,6 | 239,0 | 141,6 | 5,3 | 99% | 4 | 1382 |
| ppe_26s_sh17 | OpenVINO CPU | 75,8 | 64,1 | 139,1 | 64,1 | 1,9 | 52% | 6 | 603 |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 34,5 | 33,6 | 39,7 | 33,6 | 1,9 | 57% | 5 | 698 |
