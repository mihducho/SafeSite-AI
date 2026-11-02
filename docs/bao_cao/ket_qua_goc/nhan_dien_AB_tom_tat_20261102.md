# Đánh giá khuôn mặt + bảo hộ trên bộ video (DE_TAI.md mục 11.1)

## Cấu hình

- **Thời điểm chạy:** 2026-11-02 18:49
- **Video:** data\raw\cong_gia_v1: 43 video
- **File đáp án:** data\annotations\cong_gia_v1.csv
- **Vùng kiểm tra:** cổng cong_gia_v1 (xoay 0°)
- **FPS mô phỏng (cả luồng cổng):** 6.5 khung/giây, đặt bằng tham số → tối đa 10 khung trong 1.5 s
- **Mô hình mặt:** face_detection_yunet_2023mar.onnx, face_recognition_sface_2021dec.onnx
- **Ngưỡng mặt:** score ≥ 0.7, mặt nhận dạng ≥ 50 px, đếm nhiều mặt: ≥ 40 px và ≥ 0.7 × mặt lớn nhất
- **Mẫu khuôn mặt:** 2 người từ bang face_samples, dang ky AB, 14 mau chup tu camera 31-10

## Kết quả bảo hộ trước và sau luật `nhieu_mat`

Cùng các khung hình của mỗi video: *trước* = chỉ kiểm tra bảo hộ (`aggregate`, giữ nguyên); *sau* = thêm luật đếm khuôn mặt (≥ 50% số khung có ≥ 2 mặt trong vùng → NHIEU_NGUOI).

| Chỉ số | Trước | Sau |
|---|---|---|
| Tỷ lệ đúng | 39/43 (90.7%) | 41/43 (95.3%) |
| KHONG_XAC_DINH | 1/43 (2.3%) | 1/43 (2.3%) |
| Precision vi phạm | 100.0% | 100.0% |
| Recall vi phạm | 90.9% | 90.9% |
| Bỏ lọt (vi phạm ra DAT) | 1 | 1 |

**Video đổi kết quả (2):**

| Video | Điều kiện | Đáp án | Trước | Sau | Đúng trước → sau |
|---|---|---|---|---|---|
| hai_nguoi_dungsau_01.mp4 | hai_nguoi_dungsau | NHIEU_NGUOI | KHONG_DAT | NHIEU_NGUOI | sai → đúng |
| hai_nguoi_dungsau_02.mp4 | hai_nguoi_dungsau | NHIEU_NGUOI | KHONG_DAT | NHIEU_NGUOI | sai → đúng |

**Theo điều kiện (đúng / số lượt):**

| Điều kiện | Trước | Sau | Kết quả sau |
|---|---|---|---|
| ao_cam | 2/2 | 2/2 | DAT 2 |
| ao_xanh | 2/2 | 2/2 | DAT 2 |
| du_do | 4/4 | 4/4 | DAT 4 |
| hai_nguoi_canhnhau | 3/3 | 3/3 | NHIEU_NGUOI 3 |
| hai_nguoi_dungsau | 1/3 | 3/3 | NHIEU_NGUOI 3 |
| mu_luoi_trai | 4/4 | 4/4 | KHONG_DAT 4 |
| mu_trang | 4/4 | 4/4 | DAT 4 |
| mubaohiem | 4/4 | 4/4 | KHONG_DAT 4 |
| non_la | 1/3 | 1/3 | DAT 1, KHONG_DAT 1, KHONG_XAC_DINH 1 |
| thieu_ao | 4/4 | 4/4 | KHONG_DAT 4 |
| thieu_ca_hai | 3/3 | 3/3 | KHONG_DAT 3 |
| thieu_mu | 4/4 | 4/4 | KHONG_DAT 4 |
| trong | 3/3 | 3/3 | KHONG_CO_NGUOI 3 |

## Khuôn mặt theo điều kiện

| Điều kiện | Số lượt | Lượt có mặt người kiểm tra | Khung có mặt (TB) | Tỷ lệ khung ≥ 2 mặt (TB) |
|---|---|---|---|---|
| ao_cam | 2 | 2/2 | 100% | 0% |
| ao_xanh | 2 | 2/2 | 100% | 0% |
| du_do | 4 | 4/4 | 100% | 0% |
| hai_nguoi_canhnhau | 3 | 3/3 | 100% | 100% |
| hai_nguoi_dungsau | 3 | 3/3 | 93% | 67% |
| mu_luoi_trai | 4 | 4/4 | 100% | 0% |
| mu_trang | 4 | 4/4 | 100% | 0% |
| mubaohiem | 4 | 4/4 | 100% | 0% |
| non_la | 3 | 3/3 | 100% | 0% |
| thieu_ao | 4 | 4/4 | 100% | 0% |
| thieu_ca_hai | 3 | 3/3 | 100% | 0% |
| thieu_mu | 4 | 4/4 | 100% | 0% |
| trong | 3 | 0/3 | 0% | 0% |

## Nhận diện người

Ngưỡng đang dùng `match_threshold` = 0.4.

| Kết quả | Số lượt |
|---|---|
| Nhận đúng người | 34/34 (100.0%) |
| Nhận nhầm sang người khác | 0 |
| Không nhận ra | 0 |
| Người lạ bị nhận nhầm thành công nhân | 0/0 |

**Quét ngưỡng:**

| Ngưỡng | Đúng | Nhầm | Không nhận ra | Người lạ bị nhận nhầm |
|---|---|---|---|---|
| 0.30 | 34 | 0 | 0 | 0 |
| 0.35 | 34 | 0 | 0 | 0 |
| 0.40 | 34 | 0 | 0 | 0 |
| 0.45 | 33 | 0 | 1 | 0 |
| 0.50 | 27 | 0 | 7 | 0 |
| 0.55 | 20 | 0 | 14 | 0 |
| 0.60 | 10 | 0 | 24 | 0 |

## Thời gian xử lý (trung vị mỗi khung)

| Bước | ms |
|---|---|
| Bảo hộ (YOLO + phân loại khung) | 123 |
| YuNet (tìm mặt, khung đầy đủ) | 31 |
| SFace (vector, mỗi mặt) | 22 |
| Một lượt (mô phỏng, cả luồng) | 1736 |
