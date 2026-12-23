# Hiệu chỉnh ngưỡng nhận dạng: sface (2026-12-23 13:53:35)

- **Lệnh:** `python scripts/hieu_chinh_nguong.py --mo-hinh sface`
- **Mô hình:** `sface_2021dec` (128 chiều). Ngưỡng đang đặt: `match_threshold` 0,40, `match_margin` 0,05
- **Dữ liệu (chỉ đọc CSDL):** 4 công nhân, 24 mẫu; 63 cặp mẫu cùng người, 213 cặp khác người; 24 lượt "bỏ 1 mẫu".
- **Ảnh thử** (`data/eval_mat`): **chưa có** thư mục: chưa đo được người lạ (tỉ lệ nhận nhầm người lạ: chưa đo).
- Không ghi tên, mã công nhân, vector hay ảnh. Thời gian chạy 0,1 giây.

![Biểu đồ](hieu_chinh_nguong_sface_20261223.png)

## Đề xuất (người duyệt quyết, script không sửa `settings.yaml`)

- Điểm cao nhất của một cặp khác người (kể cả người lạ): **0,392**.
- **Ngưỡng đề xuất: 0,43** = ngưỡng nhỏ nhất (lưới 0,01) mà không cặp khác người nào vượt qua, cộng biên an toàn 0,03. Ở ngưỡng này, tỉ lệ lượt cùng người không nhận ra: **0,0 %**.
- **`match_margin` đề xuất: 0,10** = khoảng cách lớn nhất (0,02 → 0,10) mà tỉ lệ lượt cùng người bị chặn vì khoảng cách ≤ 1 %. Tỉ lệ bị chặn: 0,02 → 0,0 %, 0,03 → 0,0 %, 0,04 → 0,0 %, 0,05 → 0,0 %, 0,06 → 0,0 %, 0,07 → 0,0 %, 0,08 → 0,0 %, 0,09 → 0,0 %, 0,10 → 0,0 %.

## Quét ngưỡng (bước 0,05; đủ bước 0,01 trong tệp .json)

| Ngưỡng | Không nhận ra (cùng người) | Cặp mẫu khác người vượt ngưỡng | Lượt có người khác vượt ngưỡng | Người lạ vượt ngưỡng |
|---|---|---|---|---|
| 0,20 | 0,0 % | 29,6 % | 95,8 % | chưa đo |
| 0,25 | 0,0 % | 14,1 % | 91,7 % | chưa đo |
| 0,30 | 0,0 % | 5,2 % | 58,3 % | chưa đo |
| 0,35 | 0,0 % | 1,9 % | 20,8 % | chưa đo |
| 0,40 | 0,0 % | 0,0 % | 0,0 % | chưa đo |
| **0,43** | 0,0 % | 0,0 % | 0,0 % | chưa đo |
| 0,45 | 0,0 % | 0,0 % | 0,0 % | chưa đo |
| 0,50 | 4,2 % | 0,0 % | 0,0 % | chưa đo |
| 0,55 | 8,3 % | 0,0 % | 0,0 % | chưa đo |
| 0,60 | 16,7 % | 0,0 % | 0,0 % | chưa đo |
| 0,65 | 20,8 % | 0,0 % | 0,0 % | chưa đo |
| 0,70 | 25,0 % | 0,0 % | 0,0 % | chưa đo |
| 0,75 | 62,5 % | 0,0 % | 0,0 % | chưa đo |
| 0,80 | 87,5 % | 0,0 % | 0,0 % | chưa đo |

## Độ nét (`dang_ky_mat.do_net_toi_thieu`)

Ảnh mẫu đã lưu (24 ảnh, đã qua kiểm tra khi đăng ký): P1 282, P5 379, trung vị 741.

| Làm mờ nhân tạo (lắc tay) | Trung vị | P95 | Tỉ lệ dưới mức đề xuất |
|---|---|---|---|
| đường thẳng 5 px | 78 | 191 | 100,0 % |
| đường thẳng 9 px | 43 | 89 | 100,0 % |
| đường thẳng 13 px | 41 | 84 | 100,0 % |

**Đề xuất `do_net_toi_thieu`: 282** (P1 của ảnh mẫu đã lưu, làm tròn xuống: gần như không từ chối ảnh rõ). Ảnh mờ ở đây là làm mờ nhân tạo từ chính các ảnh mẫu; cần thử thêm ảnh mờ thật (chụp khi lắc tay) trước khi chốt.

## Giới hạn

- Chỉ 4 công nhân: số cặp khác người ít, ngưỡng đề xuất chỉ để tham khảo; cần thêm người đăng ký và ảnh thử (`data/eval_mat/<mã>/*.jpg`, người lạ `LA*`) theo DE_TAI_DO_AN.md mục 11.
- Lượt "bỏ 1 mẫu" dùng vector mẫu (không lật ngang), còn ở cổng vector được lật ngang (`face.lat_ngang_cong`): điểm ở cổng thường cao hơn một chút (LFW: d' 5,53 → 5,59 với SFace).
