# Kiểm chứng tiền xử lý AuraFace (23/12/2026 13:17)

- Lệnh: `python scripts\kiem_tra_auraface.py --engine openvino --so-khung 3`
- Mô hình: `weights/face/auraface/glintr100.onnx`, chạy bằng openvino. Ảnh căn 112×112 bằng `FaceEmbedder.align` (alignCrop của OpenCV, 5 điểm mốc YuNet), trừ mục "Cách căn mặt".
- Ảnh mẫu đã lưu: 24 ảnh của 4 công nhân (mỗi người 5–8 mẫu, chụp bằng camera cổng).
- Video `cong_gia_v1`: 102 ảnh cắt từ 34 video, 2 người (A, B theo cột `nguoi` của tệp đáp án), 3 khung mỗi video. Cặp cùng người chỉ lấy hai ảnh ở **hai video khác nhau**.
- Không lưu ảnh, không lưu vector; bảng chỉ có số liệu.

| Cách | Bộ dữ liệu | Cặp cùng / khác người | TB cùng | Nhỏ nhất cùng | TB khác | Lớn nhất khác | Khoảng hở | d' | AUC |
|---|---|---|---|---|---|---|---|---|---|
| SFace (đối chiếu) | Ảnh mẫu đã lưu | 63 / 213 | 0,641 | 0,429 | 0,135 | 0,378 | 0,051 | 4,842 | 1,000 |
| SFace (đối chiếu) | Video cong_gia_v1 | 2529 / 2520 | 0,726 | 0,181 | 0,187 | 0,359 | -0,177 | 6,821 | 0,998 |
| AuraFace RGB, (x−127,5)/127,5 | Ảnh mẫu đã lưu | 63 / 213 | 0,614 | 0,304 | 0,217 | 0,452 | -0,148 | 3,664 | 0,991 |
| AuraFace RGB, (x−127,5)/127,5 | Video cong_gia_v1 | 2529 / 2520 | 0,676 | 0,147 | 0,295 | 0,491 | -0,344 | 4,434 | 0,986 |
| AuraFace BGR, (x−127,5)/127,5 | Ảnh mẫu đã lưu | 63 / 213 | 0,617 | 0,322 | 0,241 | 0,476 | -0,154 | 3,631 | 0,992 |
| AuraFace BGR, (x−127,5)/127,5 | Video cong_gia_v1 | 2529 / 2520 | 0,698 | 0,120 | 0,305 | 0,504 | -0,384 | 4,653 | 0,985 |
| AuraFace RGB, 0..255 | Ảnh mẫu đã lưu | 63 / 213 | 0,921 | 0,811 | 0,903 | 0,973 | -0,162 | 0,381 | 0,619 |
| AuraFace RGB, 0..255 | Video cong_gia_v1 | 2529 / 2520 | 0,914 | 0,759 | 0,894 | 0,989 | -0,229 | 0,325 | 0,613 |
| AuraFace BGR, 0..255 | Ảnh mẫu đã lưu | 63 / 213 | 0,927 | 0,846 | 0,905 | 0,978 | -0,132 | 0,711 | 0,688 |
| AuraFace BGR, 0..255 | Video cong_gia_v1 | 2529 / 2520 | 0,910 | 0,689 | 0,883 | 0,982 | -0,293 | 0,411 | 0,660 |

Cách đọc: điểm là cosine giữa hai vector (−1..1). Khoảng hở > 0 nghĩa là mọi cặp cùng người đều cao hơn mọi cặp khác người. d' càng lớn thì hai nhóm điểm càng tách xa nhau.

## Bảng gọn: d' theo cách tiền xử lý (căn bằng alignCrop)

| Cách | d' Ảnh mẫu đã lưu | d' Video cong_gia_v1 | d' trung bình | AUC trung bình |
|---|---|---|---|---|
| SFace (đối chiếu) | 4,84 | 6,82 | 5,83 | 0,999 |
| AuraFace RGB, (x−127,5)/127,5 | 3,66 | 4,43 | 4,05 | 0,989 |
| AuraFace BGR, (x−127,5)/127,5 | 3,63 | 4,65 | 4,14 | 0,989 |
| AuraFace RGB, 0..255 | 0,38 | 0,33 | 0,35 | 0,616 |
| AuraFace BGR, 0..255 | 0,71 | 0,41 | 0,56 | 0,674 |

## Cách căn mặt (bộ video cong_gia_v1, 102 ảnh)

Ảnh mẫu đã lưu là ảnh đã căn sẵn lúc đăng ký (alignCrop) nên không căn lại được; so cách căn chỉ trên bộ video. Mẫu đích: 5 điểm chuẩn ArcFace 112×112 (`src/face/can_mat.py`, cùng bộ số với InsightFace, UniFace và alignCrop).

| Cách căn | Lệch điểm ảnh so với alignCrop: TB / ảnh lệch nhất (mức sáng 0..255) |
|---|---|
| Umeyama (bình phương nhỏ nhất, như InsightFace / UniFace) | 0,000 / 0,001 |
| estimateAffinePartial2D, LMEDS | 0,664 / 13,651 |
| estimateAffinePartial2D, RANSAC (mặc định) | 5,562 / 19,276 |

| Mô hình | Cách căn | Cặp cùng / khác người | TB cùng | Nhỏ nhất cùng | TB khác | Lớn nhất khác | Khoảng hở | d' | AUC |
|---|---|---|---|---|---|---|---|---|---|
| SFace (đối chiếu) | alignCrop (OpenCV, cổng đang dùng) | 2529 / 2520 | 0,726 | 0,181 | 0,187 | 0,359 | -0,177 | 6,821 | 0,998 |
| SFace (đối chiếu) | estimateAffinePartial2D, LMEDS | 2529 / 2520 | 0,726 | 0,181 | 0,186 | 0,368 | -0,187 | 6,821 | 0,998 |
| SFace (đối chiếu) | estimateAffinePartial2D, RANSAC (mặc định) | 2529 / 2520 | 0,723 | 0,177 | 0,178 | 0,359 | -0,181 | 6,776 | 0,998 |
| AuraFace RGB, (x−127,5)/127,5 | alignCrop (OpenCV, cổng đang dùng) | 2529 / 2520 | 0,676 | 0,147 | 0,295 | 0,491 | -0,344 | 4,434 | 0,986 |
| AuraFace RGB, (x−127,5)/127,5 | estimateAffinePartial2D, LMEDS | 2529 / 2520 | 0,676 | 0,147 | 0,296 | 0,491 | -0,344 | 4,416 | 0,987 |
| AuraFace RGB, (x−127,5)/127,5 | estimateAffinePartial2D, RANSAC (mặc định) | 2529 / 2520 | 0,673 | 0,128 | 0,292 | 0,491 | -0,364 | 4,500 | 0,987 |

## Thêm sau quyết định C.5: SFace lật ngang, w600k_r50

Lật hai phía: cả hai ảnh của cặp đều lật (vector = chuẩn hoá(v(ảnh) + v(ảnh lật))). Lật một phía: chỉ ảnh ở cổng lật, mẫu đã đăng ký giữ vector cũ (`face.lat_ngang_cong`); điểm của cặp = trung bình hai chiều. w600k_r50 (InsightFace buffalo_l): giấy phép phi thương mại, **chỉ để đánh giá**, ứng dụng không chọn được.

| Cách | d' Ảnh mẫu đã lưu | d' Video cong_gia_v1 | d' trung bình | AUC trung bình |
|---|---|---|---|---|
| SFace (đối chiếu) | 4,84 | 6,82 | 5,83 | 0,999 |
| SFace, lật hai phía | 4,87 | 6,95 | 5,91 | 1,000 |
| SFace, lật một phía (chỉ ảnh ở cổng) | 4,87 | 6,93 | 5,90 | 0,999 |
| w600k_r50 RGB, (x−127,5)/127,5 (chỉ đánh giá) | 7,52 | 9,04 | 8,28 | 1,000 |
| w600k_r50 RGB, 0..255 (chỉ đánh giá) | 0,90 | 1,14 | 1,02 | 0,754 |

Thời gian nhận dạng 1 mặt, đo 50 lần: SFace 33,7 ms (trung vị 32,2), SFace lật ngang 66,0 ms (trung vị 64,6): tăng 32,3 ms mỗi mặt.

## Kết luận

1. **Chuẩn hoá:** (x−127,5)/127,5. d' trung bình hai bộ: có chuẩn hoá 4,14, không chuẩn hoá 0,56.
2. **Thứ tự kênh:** d' trung bình RGB 4,05, BGR 4,14 (chênh 2,2 %); điểm khác người lớn nhất (trung bình hai bộ) RGB 0,472, BGR 0,490; điểm khác người trung bình RGB 0,256, BGR 0,273. Chênh d' dưới 10%: dữ liệu này **không phân biệt rõ** hai cách, nên giữ RGB như cài đặt tham chiếu (InsightFace `ArcFaceONNX` và UniFace đều đổi BGR sang RGB, `swapRB=True`).
3. **Chọn:** AuraFace RGB, (x−127,5)/127,5. Trong code: `KENH = "rgb"`, `CHUAN_HOA = True` ở `src/face/recognizers/auraface.py`.
4. **So với SFace trên cùng dữ liệu:** d' trung bình SFace 5,83, AuraFace (cách đã chọn) 4,05; AUC SFace 0,999, AuraFace 0,989. Đây chỉ là bộ dữ liệu nhỏ dùng để kiểm chứng tiền xử lý; đánh giá nhận dạng chính thức ở DA8.
5. **Căn mặt:** alignCrop lệch cách Umeyama trung bình 0,000 mức sáng (ảnh lệch nhất 0,001): alignCrop chính là nghiệm bình phương nhỏ nhất theo mẫu 5 điểm ArcFace, giống InsightFace / UniFace. d' trên bộ video: SFace alignCrop 6,82, LMEDS 6,82, RANSAC 6,78; AuraFace alignCrop 4,43, LMEDS 4,42, RANSAC 4,50. Đánh giá trên tập lớn (LFW, 6.000 cặp): `scripts/danh_gia_lfw.py`, kết quả ở `docs/bao_cao/ket_qua_goc/lfw/`.
