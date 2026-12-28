# Giám sát phòng lab: theo dõi người, xét mũ và áo, gắn danh tính

DA5a bước 2 và 3 (28–29/12/2026). Mới có phần lõi và chương trình chạy thử; chưa nối vào ứng dụng web (`giam_sat.bat: false`).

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
- Khi nhận tên (`--nhan-ten`), `src/giam_sat/quy_trinh.py` thêm hai bước: xét đoạn nghi ngờ (`nghi_ngo.py`) trước khi xét mũ, áo; gắn danh tính (`danh_tinh.py`) sau cùng.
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

## Danh tính bằng khuôn mặt

`src/giam_sat` không đọc CSDL. Chương trình gọi đọc mẫu của công nhân **đang làm, đã đồng ý, đủ mẫu**, rồi truyền vào hàm so khớp. Ngưỡng và khoảng cách với người thứ hai dùng đúng của cổng.

- **Chọn mặt:** cắt vùng đầu của box người trên khung gốc, tìm mặt bằng YuNet. Chỉ dùng khi có đúng một mặt nằm trong vùng đầu của người đó, không nằm trong vùng đầu người khác, rộng từ `min_face_px`.
- **Gắn:** 3 lần quan sát tốt cùng chỉ một người (`so_khung_mat_toi_thieu`). Một lần tốt chỉ người khác thì đếm lại. Lần không đạt ngưỡng thì bỏ qua, không tính.
- **Kiểm tra lại:** người đã có tên được xem lại mỗi `kiem_tra_lai_giay`; một lần tốt chỉ người khác là bỏ tên ngay.
- **Không thấy mặt:** giữ nguyên, không đoán theo vị trí hay quần áo.
- **Tiết kiệm CPU:** mỗi khung tạo tối đa 1 vector, ưu tiên người chưa có tên, chia đều. Người đã có tên mà quá hạn kiểm tra gấp đôi thì được lên đầu.

Lý do trong `doi_danh_tinh.csv`: `gắn`; `mâu thuẫn` (mặt chỉ người khác); `nghi ngờ` (hai người lại gần nhau); `trùng` (hai mã cùng một tên: cả hai về chưa rõ); `mất dấu` (mã biến mất quá `mat_dau_giay`).

## Đoạn nghi ngờ: chống nhầm khi hai người lại gần nhau

- **Bắt đầu:** hai box có IoU từ `iou_nghi_ngo`, hoặc một mã biến mất khi đang sát box người khác.
- **Kết thúc:** cả hai cùng hiện và IoU dưới một nửa `iou_nghi_ngo` liên tục `tach_ro_giay`; hoặc người biến mất không trở lại sau `cho_nguoi_lai_giay`.
- **Lúc bắt đầu và lúc kết thúc:** các mã liên quan bỏ tên, xoá quan sát mặt, mũ và áo về `CHUA_RO`. Trong đoạn này không gắn tên.

Chỉ chạy khi có `--nhan-ten`. Không có tham số đó thì kết quả giống hệt bước 2, kể cả lỗi đổi mã.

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

Tham số của bước 3 (giá trị tạm, chỉ dùng khi nhận tên; ngưỡng nhận mặt không đổi):

| Khoá | Tạm | Ý nghĩa |
|---|---|---|
| `kiem_tra_lai_giay` | 2,0 | Chu kỳ xem lại mặt người đã có tên |
| `iou_nghi_ngo` | 0,1 | IoU bắt đầu đoạn nghi ngờ (`iou_cat_nhau` = 0,3 vẫn dùng cho mũ, áo) |
| `ty_le_sat_nhau` | 0,1 | Khe hở tối đa để coi là sát nhau, so với bề ngang box hẹp hơn |
| `tach_ro_giay` | 0,6 | Phải tách rõ liên tục bao lâu |
| `cho_nguoi_lai_giay` | 6,0 | Chờ người biến mất quay lại |
| `mat_dau_giay` | 1,0 | Mất mã lâu hơn thì bắt đầu lại từ chưa rõ |

- **Tốc độ xử lý:** cần 8 khung trong 3 giây, nên máy chạy dưới khoảng 3 khung/giây thì luôn ra `CHUA_RO`.
- **Ngưỡng Person cho ByteTrack:** ByteTrack có thể dùng box điểm 0,1–0,25 để giữ mã khi người bị mờ, nhưng `conf: 0.35` đã loại chúng từ trước. Muốn thử: `conf_theo_lop: {Person: 0.1}`. Lưu ý `bytetrack.yaml` cho tạo mã mới từ 0,25, nên hạ ngưỡng cũng làm người điểm 0,25–0,35 được tạo mã. Mặc định giữ 0,35 cho tới khi thử trên buoi_B.
- **Bộ theo dõi:** hiện chỉ hỗ trợ `bytetrack.yaml`; đặt `botsort.yaml` thì báo lỗi rõ ràng.

## Cách chạy

```powershell
# Tệp video, ghi kết quả
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --luu
# Thêm mã công nhân (cần MariaDB đang chạy; chỉ đọc CSDL)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --nhan-ten --luu
# Camera Imou (GIAM_SAT_SOURCE trong .env)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon env
```

Phím `q` để thoát. `--khong-hien`: không mở cửa sổ. `--luu` ghi vào `runs/giam_sat/<giờ>_<nguồn>/`: `ket_qua.mp4` và `doi_trang_thai.csv` (giây, mã người, món, trạng thái; `hardhat` là mũ, `vest` là áo). Có `--nhan-ten` thì thêm `doi_danh_tinh.csv` (giây, mã người, mã công nhân hoặc rỗng, lý do). Nhãn hiện mã công nhân, không hiện họ tên; vector khuôn mặt không được ghi ra đâu cả.

`data/lab_video/buoi_A` và `data/lab_test` là dữ liệu đánh giá: **không dùng để chỉnh tham số**.

## Hạn chế đã thấy

Chạy `thao_mu_01.mp4` (buoi_A) để tìm lỗi chương trình: khi 3 người đứng sát nhau, YOLO hay vẽ **một box ôm hai, ba người** hoặc bỏ sót người. Khi đó mũ, áo bị gán lẫn, có lúc báo thiếu áo cho người đang mặc áo. Đây là box thô của mô hình, không phải do bước bỏ box trùng. DA4 cũng đo recall Person chỉ 0,555 trên tập lab. Góc camera (việc 14 trong `VIEC_TREO.md`) ảnh hưởng trực tiếp tới điểm này.

## Chạy thử buoi_B 28/12/2026

1 video, 2 người, chưa chỉnh ngưỡng.

- Bắt đúng 1 lần tháo mũ và 1 lần cởi áo, trễ khoảng 2–3 giây.
- 1 báo oan thiếu áo, giây 17,0–19,2, lúc người đó giơ tay chỉnh mũ.
- Mã người bị đổi khi đi chéo: giây 98 (`#2` thành mã mới `#6`) và khoảng giây 107 (`#1` và `#6` đổi cho nhau). IoU đo được ngay trước và sau chỉ khoảng 0,22–0,24, nên `iou_cat_nhau` = 0,3 không bắt được.

Hai lỗi này là việc 18, 19 trong `VIEC_TREO.md`. Số liệu trên là của bước 2.

**Chạy lại với bước 3 (`--nhan-ten`), cùng video.** Người áo xanh là CN008, người áo cam là CN007.

> buoi_B đã được dùng để **thiết kế** quy tắc nghi ngờ, nên kết quả dưới đây **không phải đánh giá độc lập**. Cần video mới để đánh giá.

- **Không khung nào sai tên.** So từng khung với màu áo: 965 lượt người–khung có tên đúng, 162 lượt chưa rõ, 107 lượt có tên nhưng không so được bằng màu áo (chủ yếu lúc CN007 cởi áo).
- **Gắn tên:** CN007 ở giây 4,2, CN008 ở giây 4,4. Hai người đứng sát nhau từ đầu video nên phải chờ tách ra.
- **Đoạn chưa rõ:** CN007 giây 0–4,2; 7,8–10,8; 97,6–108,8. CN008 giây 0–4,4; 7,8–11,0; 97,6–100,6; 102,4–104,6; 106,6–109,0.
- **Lần đổi mã ở giây 107:** cả hai mã đều không mang tên lúc đổi, sau đó được gắn lại đúng người.
- **Cái giá:** mũ, áo ở trạng thái chưa rõ lâu hơn bước 2, dài nhất là giây 97,6–111,2.
- Báo oan thiếu áo ở giây 17,0–19,2 vẫn còn (việc 18, để bước 4).

**Giới hạn của việc gắn tên.** Nếu YOLO chỉ vẽ một box cho hai người ngay từ đầu, và chỉ một người quay mặt về camera, thì box chung đó có thể mang tên người ấy. Nếu hai người dính một box quá `cho_nguoi_lai_giay`, đoạn nghi ngờ cũng hết và gặp đúng trường hợp này. Chỉ thử với hai người, bốn công nhân có mẫu, chưa có người lạ.

## Kiểm tra độc lập 29/12/2026

- **Video:** `den_du_dong_nguoi_02.mp4` (60 giây, 2 người, đi chéo nhiều lần). Không dùng khi viết code và không chỉnh tham số theo nó. Hai người đã đổi áo so với video 01: áo cam là CN008, áo xanh là CN007.
- **Kết quả:** 305 khung, 558 lượt người: đúng tên 256, sai tên 0, chưa rõ 302 (54%). Không báo thiếu mũ hay áo lần nào; cả hai mặc đủ đồ.
- **Cách kiểm:** đối chiếu tự động theo màu áo, xem lại bằng mắt 15 khung.
- **Giới hạn:** 2 người, 1 phòng, đều đã đăng ký; chưa thử người lạ, từ 3 người, camera trực tiếp.

## Chưa làm

Nhận người lạ, người chưa chấm công; sự kiện vi phạm; ảnh và clip minh chứng; bảng CSDL, API, WebSocket, trang web; đo tốc độ chính thức khi chạy cùng cổng (việc 12 trong `VIEC_TREO.md`).
