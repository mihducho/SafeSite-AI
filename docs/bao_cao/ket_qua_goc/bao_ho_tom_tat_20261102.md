# Kết quả đánh giá kiểm tra bảo hộ tại cổng

## Cấu hình

- **Thời điểm chạy:** 2026-11-02 17:11
- **Model:** weights\ppe_s\weights\best.pt
- **imgsz:** 640
- **conf / iou:** 0.35 / 0.7
- **Thời gian mỗi lượt (timeout):** 1.5 s
- **FPS mô phỏng:** 11.7 khung/giây, đặt bằng tham số
- **Số khung tối đa mỗi lượt:** 18
- **Vùng kiểm tra:** cổng cong_gia_v1 (xoay 0°)
- **Video:** data\raw\cong_gia_v1: 43 video được đánh giá
- **File đáp án:** data\annotations\cong_gia_v1.csv
- **Ngưỡng:** present_ratio 0.6, absent_ratio 0.2, min_valid_frames 3, multi_person_ratio 0.5

## Kết quả chung

| Chỉ số | Giá trị |
|---|---|
| Số lượt (video) | 43 |
| Tỷ lệ đúng | 38/43 (88.4%) |
| Tỷ lệ đúng khi hệ thống đã kết luận (bỏ KHONG_XAC_DINH) | 90.5% |
| Tỷ lệ KHONG_XAC_DINH (mời quét lại) | 1/43 (2.3%) |
| Thời gian trung bình mỗi lượt | 2523 ms |

## Phát hiện vi phạm (KHONG_DAT là dương tính)

Xét 34 lượt có đáp án DAT hoặc KHONG_DAT.

| Chỉ số | Giá trị |
|---|---|
| Precision (báo vi phạm thì đúng là vi phạm) | 100.0% |
| Recall (vi phạm bị phát hiện) | 90.9% |
| TP / FP / FN / TN | 20 / 0 / 2 / 12 |
| Bỏ lọt: vi phạm nhưng ra DAT | 1 |
| Vi phạm nhưng ra KHONG_XAC_DINH (mời quét lại) | 1 |
| Phát hiện vi phạm nhưng sai danh sách thiếu | 0 |

## Ma trận nhầm lẫn

Hàng: đáp án; cột: kết quả hệ thống.

| Đáp án \ Kết quả | DAT | KHONG_DAT | KHONG_XAC_DINH | NHIEU_NGUOI | KHONG_CO_NGUOI |
|---|---|---|---|---|---|
| DAT | 12 | 0 | 0 | 0 | 0 |
| KHONG_DAT | 1 | 20 | 1 | 0 | 0 |
| NHIEU_NGUOI | 0 | 3 | 0 | 3 | 0 |
| KHONG_CO_NGUOI | 0 | 0 | 0 | 0 | 3 |

## Theo điều kiện

| Điều kiện | Số lượt | Đúng | Sai | KHONG_XAC_DINH | Tỷ lệ đúng | Kết quả hệ thống |
|---|---|---|---|---|---|---|
| ao_cam | 2 | 2 | 0 | 0 | 100.0% | DAT 2 |
| ao_xanh | 2 | 2 | 0 | 0 | 100.0% | DAT 2 |
| du_do | 4 | 4 | 0 | 0 | 100.0% | DAT 4 |
| hai_nguoi_canhnhau | 3 | 3 | 0 | 0 | 100.0% | NHIEU_NGUOI 3 |
| hai_nguoi_dungsau | 3 | 0 | 3 | 0 | 0.0% | KHONG_DAT 3 |
| mu_luoi_trai | 4 | 4 | 0 | 0 | 100.0% | KHONG_DAT 4 |
| mu_trang | 4 | 4 | 0 | 0 | 100.0% | DAT 4 |
| mubaohiem | 4 | 4 | 0 | 0 | 100.0% | KHONG_DAT 4 |
| non_la | 3 | 1 | 2 | 1 | 33.3% | DAT 1, KHONG_DAT 1, KHONG_XAC_DINH 1 |
| thieu_ao | 4 | 4 | 0 | 0 | 100.0% | KHONG_DAT 4 |
| thieu_ca_hai | 3 | 3 | 0 | 0 | 100.0% | KHONG_DAT 3 |
| thieu_mu | 4 | 4 | 0 | 0 | 100.0% | KHONG_DAT 4 |
| trong | 3 | 3 | 0 | 0 | 100.0% | KHONG_CO_NGUOI 3 |

## Các lượt sai (5)

| Video | Điều kiện | Đáp án | Kết quả | Đếm khung | Ảnh |
|---|---|---|---|---|---|
| hai_nguoi_dungsau_01.mp4 | hai_nguoi_dungsau | NHIEU_NGUOI | KHONG_DAT thieu_mu thieu_ao | hop_le 18 | sai/hai_nguoi_dungsau_01__KHONG_DAT__dap_an_NHIEU_NGUOI.jpg |
| hai_nguoi_dungsau_02.mp4 | hai_nguoi_dungsau | NHIEU_NGUOI | KHONG_DAT thieu_mu thieu_ao | nhieu_nguoi 3, hop_le 15 | sai/hai_nguoi_dungsau_02__KHONG_DAT__dap_an_NHIEU_NGUOI.jpg |
| hai_nguoi_dungsau_03.mp4 | hai_nguoi_dungsau | NHIEU_NGUOI | KHONG_DAT thieu_mu thieu_ao | nhieu_nguoi 6, hop_le 12 | sai/hai_nguoi_dungsau_03__KHONG_DAT__dap_an_NHIEU_NGUOI.jpg |
| non_la_01.mp4 | non_la | KHONG_DAT thieu_mu | DAT | hop_le 18 | sai/non_la_01__DAT__dap_an_KHONG_DAT.jpg |
| non_la_03.mp4 | non_la | KHONG_DAT thieu_mu | KHONG_XAC_DINH | hop_le 18 | sai/non_la_03__KHONG_XAC_DINH__dap_an_KHONG_DAT.jpg |
