# Đánh giá khuôn mặt + bảo hộ trên bộ video (DE_TAI.md mục 11.1)

## Cấu hình

- **Thời điểm chạy:** 2026-11-02 17:14
- **Video:** data\raw\cong_gia_v1: 43 video
- **File đáp án:** data\annotations\cong_gia_v1.csv
- **Vùng kiểm tra:** cổng cong_gia_v1 (xoay 0°)
- **FPS mô phỏng (cả luồng cổng):** 11.7 khung/giây, đặt bằng tham số → tối đa 18 khung trong 1.5 s
- **Mô hình mặt:** face_detection_yunet_2023mar.onnx, face_recognition_sface_2021dec.onnx
- **Ngưỡng mặt:** score ≥ 0.7, mặt nhận dạng ≥ 50 px, đếm nhiều mặt: ≥ 40 px và ≥ 0.7 × mặt lớn nhất
- **Mẫu khuôn mặt:** không có (chỉ đánh giá bảo hộ + đếm mặt)

## Kết quả bảo hộ trước và sau luật `nhieu_mat`

Cùng các khung hình của mỗi video: *trước* = chỉ kiểm tra bảo hộ (`aggregate`, giữ nguyên); *sau* = thêm luật đếm khuôn mặt (≥ 50% số khung có ≥ 2 mặt trong vùng → NHIEU_NGUOI).

| Chỉ số | Trước | Sau |
|---|---|---|
| Tỷ lệ đúng | 38/43 (88.4%) | 40/43 (93.0%) |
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
| hai_nguoi_dungsau | 0/3 | 2/3 | KHONG_DAT 1, NHIEU_NGUOI 2 |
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
| hai_nguoi_dungsau | 3 | 3/3 | 100% | 67% |
| mu_luoi_trai | 4 | 4/4 | 100% | 0% |
| mu_trang | 4 | 4/4 | 100% | 0% |
| mubaohiem | 4 | 4/4 | 100% | 0% |
| non_la | 3 | 3/3 | 100% | 0% |
| thieu_ao | 4 | 4/4 | 100% | 0% |
| thieu_ca_hai | 3 | 3/3 | 100% | 0% |
| thieu_mu | 4 | 4/4 | 100% | 0% |
| trong | 3 | 0/3 | 0% | 0% |

## Nhận diện người

Chưa chạy: cần ảnh đăng ký riêng (`--enroll-dir`) hoặc file mẫu (`--gallery`), và cột `nguoi` trong file đáp án.

## Thời gian xử lý (trung vị mỗi khung)

| Bước | ms |
|---|---|
| Bảo hộ (YOLO + phân loại khung) | 152 |
| YuNet (tìm mặt, khung đầy đủ) | 38 |
| SFace (vector, mỗi mặt) | 28 |
| Một lượt (mô phỏng, cả luồng) | 4034 |
