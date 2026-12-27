# Tốc độ suy luận YOLO (28/12/2026 00:44)

- **Máy:** 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz, RAM 15.73 GB. CPU cả máy lúc chưa đo: 29% (ứng dụng khác đang mở).
- **Phiên bản:** ultralytics 8.4.262, openvino 2026.5.1.
- **Video:** `data/raw/cong_gia_v1/du_do_02.mp4`, 200 khung mỗi tổ hợp (2 vòng, vòng 2 đảo thứ tự), bỏ 10 khung đầu mỗi vòng, imgsz 640.
- **ms/khung** gồm thu nhỏ ảnh, suy luận, lọc kết quả; không gồm đọc video. CPU: trung bình lúc đo.
- **Ứng dụng khác** = CPU cả máy trừ tiến trình đo. Cao hơn hẳn giữa các dòng thì dòng đó bị nhiễu, cần đo lại.
- GPU Iris Xe chỉ để tham khảo: hệ thống ghim OpenVINO ở CPU.
- Chưa có video phòng lab nên dùng video cổng quay dọc 480×854 (vào mạng 384×640, bằng số điểm ảnh của khung ngang 16:9 640×384). Chạy lại khi có video lab.

> **SỐ NHIỄU, không dùng làm số chính thức.** Ứng dụng khác (phần mềm diệt virus, Imou) chiếm 50–85% máy suốt lúc đo. Chỉ
> dùng được để so thứ tự: OpenVINO CPU nhanh hơn PyTorch ở mọi bảng. Số lúc máy ít nhiễu hơn, bản ultralytics 8.4.152:
> `toc_do_yolo_20261227.md`.

## YOLO chạy một mình, YOLO chạy liên tục hết sức

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Ứng dụng khác |
|---|---|---|---|---|---|---|---|---|
| ppe_s | PyTorch | 162,9 | 169,5 | 235,5 | 126,6 / 179,3 | 3,4 | 92% | 50% |
| ppe_s | OpenVINO CPU | 139,2 | 121,5 | 253,9 | 93,7 / 147,6 | 2,3 | 88% | 60% |
| ppe_26s_sh17 | PyTorch | 192,4 | 177,9 | 292,9 | 158,2 / 214,5 | 3,2 | 93% | 53% |
| ppe_26s_sh17 | OpenVINO CPU | 113,3 | 102,8 | 206,6 | 87,6 / 119,4 | 2,6 | 86% | 53% |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 38,0 | 35,5 | 50,0 | 34,7 / 36,2 | 0,8 | 94% | 85% |

## Khi cổng `chi_khuon_mat` đang chạy, YOLO chạy liên tục hết sức

Cổng chạy cùng tiến trình với video `data/raw/cong_gia_v1/du_do_02.mp4` phát lặp lại (luôn có người: nặng hơn thực tế).

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Ứng dụng khác | Lượt cổng | Lượt cổng, trung vị (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| ppe_s | PyTorch | 393,2 | 323,5 | 923,4 | 315,8 / 341,8 | 2,8 | 99% | 64% | 16 | 2000 |
| ppe_s | OpenVINO CPU | 255,7 | 213,6 | 488,0 | 189,4 / 248,5 | 2,3 | 95% | 67% | 12 | 1348 |
| ppe_26s_sh17 | PyTorch | 453,9 | 362,1 | 1017,9 | 328,8 / 437,8 | 2,7 | 99% | 66% | 18 | 2001 |
| ppe_26s_sh17 | OpenVINO CPU | 280,9 | 219,6 | 683,4 | 173,8 / 288,2 | 2,1 | 97% | 70% | 13 | 1262 |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 77,6 | 47,7 | 216,1 | 61,3 / 45,9 | 1,2 | 100% | 85% | 3 | 3321 |

## Khi cổng `chi_khuon_mat` đang chạy, YOLO giữ nhịp 5 khung/giây (`giam_sat.fps`)

Cổng chạy cùng tiến trình với video `data/raw/cong_gia_v1/du_do_02.mp4` phát lặp lại (luôn có người: nặng hơn thực tế).

| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Ứng dụng khác | Lượt cổng | Lượt cổng, trung vị (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| ppe_26s_sh17 | PyTorch | 428,6 | 324,9 | 1040,6 | 324,9 | 2,7 | 99% | 65% | 9 | 1971 |
| ppe_26s_sh17 | OpenVINO CPU | 173,1 | 147,5 | 299,6 | 147,5 | 2,4 | 89% | 60% | 5 | 1049 |
| ppe_26s_sh17 | OpenVINO GPU Iris Xe | 43,3 | 36,6 | 74,9 | 36,6 | 1,2 | 79% | 64% | 5 | 807 |
