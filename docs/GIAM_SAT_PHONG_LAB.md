# Giám sát phòng lab: theo dõi người, xét mũ và áo

DA5a bước 2 (28/12/2026). Mới có phần lõi và chương trình chạy thử; chưa nối vào ứng dụng web (`giam_sat.bat: false`).

## Luồng xử lý

```text
khung hình (5 khung/giây)
  └─ YOLO, đúng 1 lần ───────────────┬─ box người                    src/giam_sat/theo_doi.py
                                     │    └─ bỏ box trùng → ByteTrack (mã người)
                                     │         └─ lọc vùng theo điểm chân → tối đa 5 người lớn nhất
                                     └─ box mũ, áo
                                          └─ gán cho đúng người (assign_ppe, như ở cổng)
                                               └─ cửa sổ 3 giây → trạng thái    src/giam_sat/trang_thai_nguoi.py
                                                    └─ vẽ khung, nhãn            src/giam_sat/ve.py
```

- Mã người (`#1`, `#2`...) chỉ là số của bộ theo dõi, **không phải danh tính**. Mất dấu lâu rồi hiện lại thì có mã mới.
- Người ngoài vùng vẫn được theo dõi và vẫn được gán mũ, áo của họ, chỉ không bị xét. Nhờ vậy mũ của họ không bị tính cho người trong vùng.

## Ba trạng thái (riêng cho từng món của từng người)

| Trạng thái | Ý nghĩa |
|---|---|
| `CHUA_RO` | Chưa đủ khung hợp lệ để kết luận. Mã mới luôn bắt đầu ở đây. |
| `DU` | Tỷ lệ khung thiếu dưới `ty_le_thieu_tat`. |
| `THIEU` | Tỷ lệ khung thiếu từ `ty_le_thieu_bat` trở lên. |

Tỷ lệ nằm giữa hai ngưỡng thì giữ trạng thái cũ, để không nhấp nháy.

**Khung hợp lệ.** Thấy món đồ gán đúng người thì luôn tính là có. Không thấy thì chỉ tính là thiếu khi nhìn được chỗ đeo món đó, tức là không rơi vào các trường hợp:

- người quá nhỏ (cả hai món);
- box chạm mép trên khung (mũ);
- box chạm mép dưới và thấp so với bề ngang, tức là khung cắt ngang thân (áo). Chỉ bị cắt ở chân thì vẫn xét áo;
- box chồng lên người khác từ `iou_cat_nhau` trở lên (cả hai món).

**Thời gian.** Người mới xuất hiện mà thiếu đồ: `THIEU` sau ít nhất `cua_so_giay` (3 giây). Người đang `DU` rồi tháo đồ: chuyển `THIEU` khi 70% cửa sổ là thiếu, tức là sau khoảng 2,1 giây.

**Màu khung.** Xanh: đủ mọi món. Đỏ: có món `THIEU`. Xám: còn lại.

## Tham số (`configs/settings.yaml`, khối `giam_sat`)

Tham số có sẵn đang dùng: `model`, `backend`, `imgsz`, `conf` (0,35), `conf_theo_lop`, `fps` (5), `tracker`, `cua_so_giay` (3), `ty_le_thieu_bat` (0,7), `ty_le_thieu_tat` (0,4), `iou_cat_nhau` (0,3), `so_nguoi_toi_da` (5).

Tham số mới, giá trị **tạm, chỉnh trên buoi_B**:

| Khoá | Tạm | Ý nghĩa |
|---|---|---|
| `vung` | `null` | Đa giác vùng giám sát, tỷ lệ 0–1. `null` = cả khung |
| `cao_nguoi_toi_thieu` | 0,2 | Box thấp hơn 20% chiều cao khung là quá nhỏ |
| `mep_khung` | 0,005 | Cách mép trên hoặc mép dưới từ 0,5% chiều cao khung trở xuống là chạm mép |
| `cao_rong_thay_than` | 1,5 | Box chạm mép dưới có cao/rộng nhỏ hơn số này là khuất thân |
| `so_khung_hop_le_toi_thieu` | 8 | Số khung hợp lệ tối thiểu trong cửa sổ |
| `phu_cua_so` | 0,8 | Khung hợp lệ phải trải trên ít nhất 80% cửa sổ |
| `xoa_ma_sau_giay` | 10 | Mất mã quá lâu thì xoá dữ liệu |

- **Tốc độ xử lý:** cần 8 khung trong 3 giây, nên máy chạy dưới khoảng 3 khung/giây thì luôn ra `CHUA_RO`.
- **Ngưỡng Person cho ByteTrack:** ByteTrack có thể dùng box điểm 0,1–0,25 để giữ mã khi người bị mờ, nhưng `conf: 0.35` đã loại chúng từ trước. Muốn thử: `conf_theo_lop: {Person: 0.1}`. Lưu ý `bytetrack.yaml` cho tạo mã mới từ 0,25, nên hạ ngưỡng cũng làm người điểm 0,25–0,35 được tạo mã. Mặc định giữ 0,35 cho tới khi thử trên buoi_B.
- **Bộ theo dõi:** hiện chỉ hỗ trợ `bytetrack.yaml`; đặt `botsort.yaml` thì báo lỗi rõ ràng.

## Cách chạy

```powershell
# Tệp video, ghi kết quả
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --luu
# Camera Imou (GIAM_SAT_SOURCE trong .env)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon env
```

Phím `q` để thoát. `--khong-hien`: không mở cửa sổ. `--luu` ghi vào `runs/giam_sat/<giờ>_<nguồn>/`: `ket_qua.mp4` và `doi_trang_thai.csv` (giây, mã người, món, trạng thái; `hardhat` là mũ, `vest` là áo).

`data/lab_video/buoi_A` và `data/lab_test` là dữ liệu đánh giá: **không dùng để chỉnh tham số**.

## Hạn chế đã thấy

Chạy `thao_mu_01.mp4` (buoi_A) để tìm lỗi chương trình: khi 3 người đứng sát nhau, YOLO hay vẽ **một box ôm hai, ba người** hoặc bỏ sót người. Khi đó mũ, áo bị gán lẫn, có lúc báo thiếu áo cho người đang mặc áo. Đây là box thô của mô hình, không phải do bước bỏ box trùng. DA4 cũng đo recall Person chỉ 0,555 trên tập lab. Góc camera (việc 14 trong `VIEC_TREO.md`) ảnh hưởng trực tiếp tới điểm này.

## Chạy thử buoi_B 28/12/2026

1 video, 2 người, chưa chỉnh ngưỡng.

- Bắt đúng 1 lần tháo mũ và 1 lần cởi áo, trễ khoảng 2–3 giây.
- 1 báo oan thiếu áo, giây 17,0–19,2, lúc người đó giơ tay chỉnh mũ.
- Mã người bị đổi khi đi chéo: giây 98 (`#2` thành mã mới `#6`) và khoảng giây 107 (`#1` và `#6` đổi cho nhau). IoU đo được ngay trước và sau chỉ khoảng 0,22–0,24, nên `iou_cat_nhau` = 0,3 không bắt được.

Hai lỗi này là việc 18, 19 trong `VIEC_TREO.md`.

## Chưa làm

Nhận khuôn mặt và gắn tên; sự kiện vi phạm; ảnh và clip minh chứng; bảng CSDL, API, WebSocket, trang web; đo tốc độ chính thức khi chạy cùng cổng (việc 12 trong `VIEC_TREO.md`).
