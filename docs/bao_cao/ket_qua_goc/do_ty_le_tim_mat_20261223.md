# Tìm mặt trên khung thu nhỏ (`cong_nhanh.ty_le_tim_mat`) (2026-12-23 18:39:57)

- **Lệnh:** `python scripts\do_ty_le_tim_mat.py`
- **Máy:** 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz, 8 nhân logic, RAM 15.73 GB, Windows-11-10.0.26300-SP0; `face.opencv_threads` = 4.
- **Dữ liệu:** 215 khung của 43 video `cong_gia_v1` (480x854), 5 khung mỗi video, vùng cổng `cong_gia_v1`. Không lưu ảnh, không lưu vector.
- **Cách làm:** giống lượt ở cổng chỉ khuôn mặt: YuNet trên khung thu nhỏ, khung mặt và 5 điểm mốc nhân lại về khung gốc; mặt chính phải rộng ≥ `face.min_face_px` = 50 px **của khung gốc**; căn mặt, nhận dạng trên khung gốc. Tỷ lệ 1 = trước khi tối ưu.

## Tìm mặt: so với tỷ lệ 1 trên cùng khung

| Tỷ lệ | Khung có mặt chính | Mất mặt chính | Thêm mặt chính | Khung bị coi là nhiều người | Khác tỷ lệ 1 (nhiều người) | Lệch khung mặt TB (px) | Lệch điểm mốc TB / lớn nhất (px) | Lệch chiều rộng TB / lớn nhất | Rộng mặt trung vị (px) |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 200/215 | 0 | 0 | 26 | 0 | 0,00 | 0,00 / 0,00 | 0,0 % / 0,0 % | 66 |
| 0,75 | 200/215 | 0 | 0 | 30 | 4 | 2,11 | 2,14 / 8,18 | 2,4 % / 8,8 % | 65 |
| 0,5 | 200/215 | 0 | 0 | 29 | 3 | 2,41 | 2,74 / 5,63 | 3,7 % / 11,1 % | 68 |

Luật nhiều người theo từng video (như lượt ở cổng: tỷ lệ khung có ≥ 2 mặt trong vùng ≥ `checkpoint.multi_person_ratio`; đáp án: video `hai_nguoi_*` có hai người):

| Tỷ lệ | Video hai người nhận ra | Video một người bị coi là nhiều người | Video đổi kết luận so với tỷ lệ 1 |
|---|---|---|---|
| 1 | 5/6 | 0 | không |
| 0,75 | 6/6 | 0 | `hai_nguoi_dungsau_03.mp4` |
| 0,5 | 6/6 | 0 | `hai_nguoi_dungsau_03.mp4` |

## d' như ở cổng: ảnh của lượt so với mẫu đăng ký (24 ảnh mẫu đã lưu)

Cùng tập khung cho mọi tỷ lệ (170 khung có nhãn). Người trong video ứng với công nhân đã đăng ký: suy ra ở tỷ lệ 1 bằng bộ nhận dạng đang dùng (2/2 người rõ ràng). Vector của lượt lật một phía như ở cổng; điểm một công nhân = cosine lớn nhất với mẫu của người đó. "Nhận đúng": điểm người đúng ≥ ngưỡng và hơn người thứ hai ≥ khoảng cách (ngưỡng đang đặt). Khoảng tin cậy 95 % của chênh lệch d' so với tỷ lệ 1: bootstrap theo video, 1000 lần.

| Bộ nhận dạng | Ngưỡng | Tỷ lệ | Số ảnh | d' | Chênh d' so với tỷ lệ 1 (KTC 95 %) | TB / nhỏ nhất người đúng | TB / lớn nhất người khác | Hơn người thứ hai TB | Nhận đúng |
|---|---|---|---|---|---|---|---|---|---|
| buffalo_l_w600k_r50 (đang dùng) | 0,31 / 0,10 | 1 | 170 | **6,793** | — | 0,610 / 0,370 | 0,140 / 0,279 | 0,418 | 100,0 % |
| buffalo_l_w600k_r50 (đang dùng) | 0,31 / 0,10 | 0,75 | 170 | **6,906** | 0,113 [-0,05; 0,27] | 0,609 / 0,416 | 0,139 / 0,293 | 0,416 | 100,0 % |
| buffalo_l_w600k_r50 (đang dùng) | 0,31 / 0,10 | 0,5 | 170 | **6,738** | -0,055 [-0,18; 0,08] | 0,608 / 0,343 | 0,142 / 0,299 | 0,413 | 100,0 % |
| sface_2021dec | 0,40 / 0,05 | 1 | 170 | **5,798** | — | 0,588 / 0,246 | 0,201 / 0,397 | 0,312 | 99,4 % |
| sface_2021dec | 0,40 / 0,05 | 0,75 | 170 | **5,936** | 0,138 [-0,07; 0,31] | 0,585 / 0,303 | 0,200 / 0,392 | 0,312 | 99,4 % |
| sface_2021dec | 0,40 / 0,05 | 0,5 | 170 | **5,786** | -0,012 [-0,30; 0,27] | 0,578 / 0,276 | 0,199 / 0,403 | 0,309 | 99,4 % |

## d' giữa các ảnh cắt từ video (170 khung có nhãn, 2 người)

Cả hai ảnh của cặp đều qua bước tìm mặt ở cổng (khó hơn thực tế: ở cổng chỉ ảnh của lượt qua bước này). Cặp cùng người chỉ lấy hai video khác nhau. Lật một phía như `face.lat_ngang_cong`.

| Bộ nhận dạng | Tỷ lệ | Cặp cùng / khác người | d' không lật | d' lật một phía | Chênh d' lật một phía so với tỷ lệ 1 (KTC 95 %) | TB cùng người | TB khác người |
|---|---|---|---|---|---|---|---|
| buffalo_l_w600k_r50 (đang dùng) | 1 | 7025 / 7000 | 9,719 | **9,991** | — | 0,739 | 0,128 |
| buffalo_l_w600k_r50 (đang dùng) | 0,75 | 7025 / 7000 | 10,117 | **10,353** | 0,361 [-0,38; 1,04] | 0,736 | 0,129 |
| buffalo_l_w600k_r50 (đang dùng) | 0,5 | 7025 / 7000 | 9,687 | **9,886** | -0,106 [-0,36; 0,13] | 0,734 | 0,134 |
| sface_2021dec | 1 | 7025 / 7000 | 7,355 | **7,461** | — | 0,729 | 0,183 |
| sface_2021dec | 0,75 | 7025 / 7000 | 6,895 | **7,029** | -0,433 [-0,96; 0,04] | 0,718 | 0,178 |
| sface_2021dec | 0,5 | 7025 / 7000 | 6,999 | **7,072** | -0,389 [-0,89; -0,06] | 0,714 | 0,166 |

## Thời gian YuNet mỗi khung (ms)

Đo 5 vòng qua 100 khung mỗi tỷ lệ, cùng một tiến trình. "Cỡ webcam": cùng các khung phóng lên 1280×720 như webcam laptop (chỉ để đo thời gian).

| Khung | Tỷ lệ | Ảnh đưa vào YuNet | TB | Trung vị | P95 | So với tỷ lệ 1 |
|---|---|---|---|---|---|---|
| gốc của video | 1 | 480×854 | 34,5 | 31,8 | 48,4 | 100 % |
| gốc của video | 0,75 | 360×640 | 21,0 | 19,5 | 29,8 | 61 % |
| gốc của video | 0,5 | 240×427 | 10,4 | 9,7 | 15,0 | 30 % |
| cỡ webcam | 1 | 1280×720 | 78,0 | 74,3 | 104,5 | 100 % |
| cỡ webcam | 0,75 | 960×540 | 45,5 | 42,7 | 63,2 | 58 % |
| cỡ webcam | 0,5 | 640×360 | 20,5 | 19,0 | 29,8 | 26 % |
