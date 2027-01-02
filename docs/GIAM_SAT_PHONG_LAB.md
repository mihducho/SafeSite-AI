# Giám sát phòng lab: theo dõi người, xét mũ và áo, gắn danh tính, tạo sự kiện

DA5a bước 2 đến 8 (28–31/12/2026), đã đóng ngày 31/12/2026. Chạy được bằng chương trình chạy thử và trong ứng dụng web (mặc định tắt, `giam_sat.bat: false`). Ứng dụng web có trang Giám sát và trang Vi phạm. Từ DA6 bước 2 (31/12/2026) xác minh được vi phạm và ghi được vi phạm bằng tay; từ bước 3 (02/01/2027) lập được biên bản nhắc nhở; từ bước 4 (02/01/2027) có chuông thông báo trên web và tin Zalo (mặc định tắt); từ bước 5 (02/01/2027) có tab Vi phạm ở chi tiết công nhân và biểu đồ 7 ngày ở Tổng quan.

Bốn loại sự kiện, lưu chung bảng `su_kien_vi_pham`, cột `loai`:

| `loai` | Là gì | Hiện ở đâu | Ảnh, clip, thông báo |
|---|---|---|---|
| `thieu_bao_ho` | Vi phạm: thiếu mũ, áo | Trang Giám sát, Vi phạm, Tổng quan | Có |
| `nguoi_la` | Vi phạm: khuôn mặt không khớp công nhân nào | Như trên | Có |
| `ghi_tay` | Vi phạm do người ghi, camera không thấy (DA6) | Như trên | Ảnh nếu người ghi kèm; không có clip, không có thông báo |
| `chua_cham_cong` | **Không phải vi phạm**, chỉ là lời nhắc: công nhân có mặt mà chưa có giờ vào | Chỉ trang Việc cần xử lý | Không |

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

- **Vùng đầu** (`src/giam_sat/vung_dau.py`): phần trên của box người, tới 35% chiều cao như ở cổng, nhưng dài ít nhất 0,7 lần chiều rộng box (`vung_dau_theo_rong`), vì người ngồi gần camera có box gần vuông và mặt nằm dưới mốc 35%. Dùng để tìm mặt và để làm mờ ảnh; cách xét mũ, áo không dùng vùng này.
- **Chọn mặt:** cắt vùng đầu của box người trên khung gốc, tìm mặt bằng YuNet. Chỉ dùng khi có đúng một mặt nằm trong vùng đầu của người đó, không nằm trong vùng đầu người khác, rộng từ `min_face_px`.
- **Gắn:** trong 5 lần so khớp gần nhất của mã đó (`so_khung_mat_xet`) có ít nhất 3 lần cùng chỉ một người (`so_khung_mat_toi_thieu`). Lần không khớp ai cũng chiếm một chỗ trong 5 lần. Một lần chỉ người khác thì đếm lại từ người mới. Áp dụng cho mọi mã chưa có tên, kể cả mã đã kết luận là người lạ.
- **Kiểm tra lại:** người đã có tên được xem lại mỗi `kiem_tra_lai_giay`; một lần tốt chỉ người khác là bỏ tên ngay.
- **Không thấy mặt:** giữ nguyên, không đoán theo vị trí hay quần áo.
- **Tiết kiệm CPU:** mỗi khung tạo tối đa 1 vector, ưu tiên người chưa có tên, chia đều. Người đã có tên mà quá hạn kiểm tra gấp đôi thì được lên đầu.

**Vì sao là 3 trong 5** (chủ dự án quyết định 30/12/2026; trước đó là 3 lần, không giới hạn bao lâu). Người lạ thỉnh thoảng bị khớp nhầm một công nhân. Cộng dồn không giới hạn thì đứng càng lâu càng dễ bị gắn nhầm tên. Căn cứ, đo trên buoi_B, người lạ giả lập bằng cách bỏ mẫu của chính họ:

- 4/387 lần quan sát người lạ khớp nhầm một công nhân khác, các lần đó hay đi liền nhau. 3 trong 4 lần nằm ở video 02.
- Mô phỏng người lạ đứng 15 phút: bị gắn nhầm tên trong khoảng 85% số lần với quy tắc cũ, còn khoảng 2% với 3 trong 5. Đứng lâu hơn thì tỉ lệ này tăng: 30 phút là 5%, 60 phút là 10%.
- Công nhân thật: 307/307 điểm bắt đầu vẫn gắn đúng tên, thời gian chờ được gắn tên (trung vị, p95) không đổi. Lần chờ lâu nhất tăng từ 5,4 lên 9,0 giây.
- Số 5 là **số tạm**: mới có 2 công nhân; người lạ thật mới có một người, hai buổi (khoảng 90 giây và gần 7 phút), không lần nào bị gắn nhầm tên (mục "Thử thật 30/12/2026" và "Thử thật lần hai").
- Tệp đo: `runs/giam_sat/do_3_trong_5/` (không vào git; đứng trong thư mục đó chạy `python -I ten3.py`). Phép đo dùng cả video 02 (`den_du_dong_nguoi_02.mp4`), nên **video 02 không còn là dữ liệu kiểm tra độc lập cho quy tắc này**. Phải thử thêm với người lạ khác mới kết luận được.

Lý do trong `doi_danh_tinh.csv`: `gắn`; `mâu thuẫn` (mặt chỉ người khác); `nghi ngờ` (hai người lại gần nhau); `trùng` (hai mã cùng một tên: cả hai về chưa rõ); `mất dấu` (mã biến mất quá `mat_dau_giay`).

## Đoạn nghi ngờ: chống nhầm khi hai người lại gần nhau

- **Bắt đầu:** hai box có IoU từ `iou_nghi_ngo`, hoặc một mã biến mất khi đang sát box người khác.
- **Kết thúc:** cả hai cùng hiện và IoU dưới một nửa `iou_nghi_ngo` liên tục `tach_ro_giay`; hoặc người biến mất không trở lại sau `cho_nguoi_lai_giay`.
- **Lúc bắt đầu và lúc kết thúc:** các mã liên quan bỏ tên, xoá quan sát mặt, mũ và áo về `CHUA_RO`. Trong đoạn này không gắn tên.

Chỉ chạy khi có `--nhan-ten`. Không có tham số đó thì kết quả giống hệt bước 2, kể cả lỗi đổi mã.

## Sự kiện thiếu mũ, áo (`src/giam_sat/su_kien.py`)

Chỉ chạy khi có `--su-kien` (cần kèm `--nhan-ten`).

- **Mở:** `THIEU` mới là "nghi thiếu". Kéo dài liên tục thêm `xac_nhan_thieu_giay` (3 giây) mới thành sự kiện. Về `DU` hoặc `CHUA_RO` trước đó thì đếm lại. Tính từ lúc tháo đồ tới lúc có sự kiện là khoảng 5–6 giây.
- **Một người đang vi phạm = một sự kiện.** Thiếu thêm món thứ hai (cũng đủ 3 giây) thì bổ sung vào sự kiện đang mở.
- **Đóng**, theo lý do trong `ly_do_dong`:

| Lý do | Khi nào | Thời điểm kết thúc |
|---|---|---|
| `du_do` | Mọi món thiếu đã về `DU` | Lúc về `DU` |
| `mat_dau` | Không thấy người quá `dong_sau_giay` | Lần cuối còn thấy thiếu |
| `chua_ro` | Vẫn thấy người nhưng không kết luận được quá `dong_sau_giay` | Lần cuối còn thấy thiếu |
| `doi_danh_tinh` | Mã đang mang tên A được nhận ra là B | Lần cuối còn thấy thiếu |
| `dung_chuong_trinh` | Hết video hoặc tắt chương trình | Lần cuối còn thấy thiếu |
| `mat_hinh` | Ứng dụng web: không có hình quá `dong_sau_giay`, hoặc camera, chương trình bị lỗi | Lần cuối còn thấy thiếu |
| `tat_dot_ngot` | Ứng dụng web: sự kiện còn mở từ lần chạy trước (mất điện, bị tắt ngang), đóng lúc khởi động | Lần cuối còn thấy thiếu **đã lưu** vào CSDL, nên có thể sớm hơn thật |

**Danh tính của sự kiện**

- Có tên: `da_xac_dinh`. Chưa có tên: `chua_ro`; có tên trong lúc sự kiện còn mở thì cập nhật.
- `mâu thuẫn` hoặc `trùng`: sự kiện về `chua_ro`, giữ `nguoi_ai_doan`. Nếu sau đó nhận lại đúng tên cũ thì khôi phục. Nếu ra tên khác thì đóng sự kiện cũ, **không** ghi nó cho người mới; người mới phải thiếu đủ 3 giây tính lại từ đầu.
- `trùng` nhưng mã cũ đã biến mất: tên chỉ chuyển sang mã mới của chính người đó, sự kiện giữ tên.
- `nghi ngờ`: sự kiện có tên giữ tên, nhưng không nhận dữ liệu từ mã này cho tới khi có mã được nhận lại đúng tên đó. Sự kiện `chua_ro` thì bị cắt hẳn khỏi mã, vì sau đó mã có thể là người khác.

**Chống lặp** (`chong_lap_phut`, tính từ lúc món đó hết thiếu)

- Cùng người, cùng món, đã đội hoặc mặc lại rồi lại thiếu: không tạo sự kiện mới, chỉ ghi vào sự kiện cũ: thời điểm ở `lap_lai_giay`, thời điểm kèm **đúng món thiếu của lần đó** ở `lap_lai` (ví dụ sự kiện thiếu mũ và áo, sau đó chỉ tháo mũ thì lần lặp chỉ ghi mũ). Vẫn còn thiếu khi hết thời gian chống lặp thì tạo sự kiện mới.
- **Một lần lặp chỉ đếm một lần:** đã đếm một lần lặp của một món thì chỉ đếm lần tiếp theo khi lần thấy `DU` gần nhất nằm **sau** lần lặp trước và **trước** lúc bắt đầu đoạn thiếu hiện tại. `CHUA_RO`, mất dấu, đoạn nghi ngờ, đổi mã đều không tạo lần đếm mới. Nhờ vậy hai lần lặp của cùng sự kiện, cùng món luôn cách nhau hơn `xac_nhan_thieu_giay`.
  - Lần thấy `DU` gần nhất (`du_luc`) lưu theo sự kiện và món, không theo mã, vì hai mã có thể cùng trỏ tới một sự kiện: một mã từng mang tên đó, một mã đang mang tên đó. Mã này `DU` trong lúc mã kia `THIEU` thì không có nghĩa là người đó vừa đội lại.
  - Gộp sự kiện: giữ lần `DU` muộn hơn, và lọc lại danh sách lần lặp chung theo đúng quy tắc trên, vì một lần tháo có thể đã được đếm ở cả hai sự kiện.
- Vi phạm bị gián đoạn (mất dấu, chưa rõ): nối lại sự kiện cũ.
- Sự kiện `chua_ro` được nhận ra là người đang có sự kiện mở, hoặc vừa đóng cùng món: gộp vào sự kiện có trước, xoá tệp của sự kiện sau.
- `chua_ro` tính theo mã theo dõi, tối đa `gioi_han_chua_ro_moi_phut` sự kiện mỗi phút cho cả camera. Phần vượt được in ra và đếm ở cuối.

**Trường dữ liệu:** tên theo bảng `su_kien_vi_pham` (`DE_TAI_DO_AN.md` mục 7). `bat_dau_giay` là lúc trạng thái chuyển `THIEU`, trễ khoảng 2 giây so với lúc tháo đồ thật. `bat_dau_luc`, `ket_thuc_luc` (giờ thực) chỉ có khi chạy camera. `mon_thieu` dùng khoá `hardhat`, `vest`.

## Người lạ (`src/giam_sat/danh_tinh.py`, `src/giam_sat/su_kien_nguoi.py`)

Là vi phạm như thiếu mũ, áo: có ảnh (nhãn "Người lạ"), clip, thông báo nổi. `mon_thieu` luôn trống, danh tính luôn là `chua_ro`. Tắt bằng `bat_nguoi_la: false`.

**Kết luận một mã là người lạ** khi mã đó chưa có tên và trong `nguoi_la_cua_so_giay` (15 giây) gần nhất có đủ cả ba:

- thấy mặt **rõ** từ 10 lần (`nguoi_la_so_lan`). Mặt rõ là điểm YuNet từ 0,90 và gần như nhìn thẳng: mũi lệch khỏi giữa hai mắt không quá 0,25 khoảng cách hai mắt;
- lần đầu và lần cuối cách nhau từ 10 giây (`nguoi_la_toi_thieu_giay`);
- không quá 20% số lần đạt ngưỡng nhận diện (`nguoi_la_ty_le_dat_toi_da`).

Đã kết luận thì giữ tới khi mã đó mất dấu, vào đoạn nghi ngờ hoặc được gắn tên công nhân. Không thấy mặt rõ (quay lưng, che mặt, cúi đầu) thì không kết luận, người đó vẫn là "Chưa rõ". Lần so khớp không có điểm (chưa có mẫu, CSDL lỗi) không tính.

**Căn cứ của các số trên, đều là TẠM.** Đo trên buoi_B, 2 công nhân, người lạ giả lập bằng cách bỏ mẫu của chính họ:

| | Điểm so khớp (ngưỡng 0,31) |
|---|---|
| Đúng người | thường 0,38–0,58 |
| Đúng người nhưng cúi xem điện thoại | tụt còn khoảng 0,24 trong vài giây |
| Người lạ giả lập | trung vị 0,14–0,25, cao nhất 0,34 |

Với cửa sổ 15 giây, tỉ lệ đạt ngưỡng thấp nhất của công nhân là 79%, xa mức 20%.

**Sự kiện**

| Lý do đóng | Khi nào |
|---|---|
| `nhan_ra_cong_nhan` | Nhận ra người đó là công nhân đã đăng ký |
| `khong_ro_mat` | Vẫn thấy người nhưng quá `nguoi_la_dong_sau_giay` (20 giây) không kết luận lại được |
| `mat_dau` | Không thấy người quá 20 giây |
| `mat_hinh`, `dung_chuong_trinh`, `tat_dot_ngot` | Như sự kiện thiếu mũ, áo |

- **Thời điểm kết thúc** là lần cuối còn thấy người lạ.
- **Nối lại:** có người lạ trong vòng 60 giây sau khi sự kiện trước đóng (`nguoi_la_noi_lai_giay`) thì mở lại sự kiện đó, không tạo sự kiện mới. Bộ theo dõi hay cấp mã mới cho cùng một người, nên không dựa vào mã. Không nối khi hai mã từng cùng hiện trong hình, hoặc khi sự kiện trước đã đóng vì `nhan_ra_cong_nhan`.
- **Sau khi hai người đứng sát nhau** thì mã có thể đã chuyển sang người khác. Vì vậy mã đó được gắn tên công nhân cũng không đóng sự kiện người lạ; sự kiện tự đóng sau 20 giây nếu không còn thấy người lạ.
- **Tối đa 3 sự kiện mới mỗi phút** (`nguoi_la_moi_phut`). Phần vượt được in ra và đếm ở cuối.

## Có mặt nhưng chưa chấm công (`src/giam_sat/su_kien_nguoi.py`)

**Không phải vi phạm** (quyết định của chủ dự án, 30/12/2026): quên chấm công là việc của tổ trưởng và hành chính. Chỉ là lời nhắc ở trang Việc cần xử lý: không nằm trong trang Vi phạm, không tính vào thẻ Vi phạm hôm nay, không thông báo nổi, không ảnh, không clip, không biên bản, không tự cộng hay trừ công. Tắt bằng `bat_chua_cham_cong: false`.

- **Được phép có mặt:** công nhân có phiên công đang mở (kể cả mở từ hôm trước, vì có ca đêm), hoặc vừa chấm công ra trong `vua_ra_phut` (10 phút). Ứng dụng web đọc danh sách này mỗi 3 giây rồi đưa vào; `src/giam_sat` vẫn không đọc CSDL.
- **Ghi nhận:** công nhân đã có tên, không nằm trong danh sách trên, thấy liên tục từ `chua_cham_cong_giay` (30 giây). Mất dấu không quá `dong_sau_giay` vẫn tính là liên tục.
- **Đóng:** `da_cham_cong` khi đã có giờ vào; `mat_dau` khi không thấy quá `dong_sau_giay`. Thấy lại trong `chong_lap_phut` thì nối vào sự kiện cũ.
- **CSDL lỗi:** không biết ai đã chấm công thì không nhắc ai, 15 giây sau đọc lại.
- Mọi API vi phạm và thông báo tức thời coi như không có loại này. Mục hiện và mất khi nào: `docs/LOGIC_CHAM_CONG.md` mục 14.2.

## Ảnh và clip minh chứng (`src/giam_sat/minh_chung.py`)

- **Ảnh:** khung lúc xác nhận, khung đỏ, mã công nhân hoặc "Chưa rõ danh tính", món thiếu, thời gian. Mặt mọi người khác bị làm mờ; không tìm thấy mặt thì mờ cả vùng đầu. Danh tính đổi thì nhãn trên ảnh được viết lại.
- **Clip:** 5 giây trước và 5 giây sau lúc xác nhận, 5 khung/giây, rộng tối đa 1280. Lấy từ bộ đệm JPEG giới hạn theo giây và theo `bo_dem_mb`. Clip **không** làm mờ mặt ai và không vẽ khung.
- **Ghi ở luồng riêng.** Lỗi ghi hiện ở cột `loi_minh_chung`, sự kiện vẫn còn. Clip ghi xong được mở lại để kiểm tra mã hoá: không phải H.264 thì cảnh báo, vì Edge không phát được `mp4v`.

## Chạy trong ứng dụng web (`app/giam_sat_service.py`)

**Bật.** Đặt trong `.env` rồi khởi động lại ứng dụng:

```text
GIAM_SAT_ENABLED=1
GIAM_SAT_SOURCE=<số webcam, tệp video hoặc URL RTSP của camera>
```

- `GIAM_SAT_ENABLED` được ưu tiên hơn `giam_sat.bat`. Không đặt cả hai thì giám sát tắt.
- Nguồn hình lấy theo thứ tự: `GIAM_SAT_SOURCE`, cột `camera_giam_sat.nguon`, `giam_sat.nguon`. Mật khẩu camera chỉ đặt trong `.env`; bảng `camera_giam_sat` từ chối URL có mật khẩu, còn log và API chỉ hiện URL đã ẩn.
- Lần chạy đầu tự tạo một dòng `camera_giam_sat` để trống, tức là theo `.env` và `settings.yaml`. Cột `bat` = 0 thì tắt giám sát; cột này không bật được khi `.env` và `settings.yaml` đang tắt.

**Không ảnh hưởng cổng**

- Giám sát chạy ở luồng riêng, mô hình và bộ tìm mặt riêng, nạp sau khi cổng khởi động xong (chờ tối đa 60 giây).
- Nguồn trùng camera của cổng thì báo lỗi và không mở. Cổng đổi sang camera giám sát đang dùng thì giám sát nhường.
- Nạp YOLO làm OpenCV và torch của cả tiến trình về 1 luồng, nên sau khi nạp phải đặt lại số luồng như lúc giám sát tắt.

**Khi có lỗi.** Lỗi hiện ở `GET /api/giam-sat/trang-thai`, rồi tự thử lại:

| Lỗi | Xử lý |
|---|---|
| Camera | Đọc lại theo `camera.reconnect_delay_s`. Không có khung nào trong 60 giây thì đóng và mở lại từ đầu |
| Mô hình, cấu hình, CSDL lúc khởi động | Thử lại sau 15 giây |
| CSDL lúc đang chạy | Giữ thay đổi trong bộ nhớ, thử lại theo thứ tự; tối đa 500 sự kiện, quá thì bỏ và đếm ở `so_bi_bo` |
| Ổ đĩa | Giữ ảnh, clip của tối đa 10 sự kiện để thử ghi lại; không ghi được thì đếm ở `so_tep_mat`, sự kiện vẫn còn |

- Mất hình quá `dong_sau_giay` thì đóng sự kiện đang mở với lý do `mat_hinh`. Có hình lại thì mọi người phải được nhận tên lại bằng khuôn mặt.
- Tắt bằng Ctrl+C: đóng sự kiện, ghi nốt ảnh, clip và CSDL rồi mới thoát.
- **Nên khởi động bằng `.\web`.** Nếu tự gõ lệnh `uvicorn` thì phải kèm `--timeout-graceful-shutdown 3` như trong `web.bat`. Thiếu tham số này, sau khi có người xem clip bằng Edge, Ctrl+C không tắt được ứng dụng (lỗi của Python 3.13 trên Windows khi trình duyệt ngắt kết nối giữa chừng). Sự kiện vẫn được đóng và lưu.
- Thêm công nhân hoặc mẫu khuôn mặt thì giám sát nhận được ngay, không phải khởi động lại.

**Lưu sự kiện** (`app/services/vi_pham.py`, bảng `su_kien_vi_pham`)

- Lưu lúc mở, khi đổi danh tính hoặc món, và lúc đóng. Mỗi sự kiện có `khoa` ngẫu nhiên, nên ghi lại sau lỗi không tạo dòng trùng.
- Thứ tự: lưu dòng sự kiện, ghi tệp qua tệp tạm, rồi mới lưu đường dẫn. `anh`, `clip` là đường dẫn tương đối, để trống khi tệp chưa ghi xong.
- Tệp: `data/giam_sat/<YYYY-MM-DD>/<HHMMSS>_<12 ký tự đầu của khoa>.jpg` hoặc `.mp4`, không đưa lên git.
- Sự kiện bị gộp: xoá dòng và tệp của sự kiện sau, ghi vào `chi_tiet.da_gop` của sự kiện được giữ. Đã có người xác minh thì không xoá (mục "Xác minh và ghi vi phạm bằng tay").
- `chi_tiet.moc_luc` là giờ thực của giây 0, dùng để đổi các mốc giây trong `chi_tiet` ra giờ.

**Trang Giám sát (`/giam-sat`)**

- Hình trực tiếp `/stream/giam-sat`: khung xanh, đỏ, xám, tên hoặc "Chưa rõ", món thiếu; rộng tối đa 1280. Vẽ và nén ở luồng của người xem, không nằm trong vòng xử lý của giám sát. Không có ai xem thì không vẽ; nhiều người xem dùng chung một ảnh đã nén.
- Giám sát tắt, đang khởi động, mất camera, lỗi: hình đổi thành ảnh thông báo. Mất kết nối tới máy chủ thì trang gỡ hình, có lại thì tự mở luồng mới.
- Tình trạng bằng câu tiếng Việt, khung/giây, số người, vi phạm hôm nay (tự cập nhật). Dưới 3 khung/giây thì trang cảnh báo.

**Trang Vi phạm (`/vi-pham`)**

- Bảng có bộ lọc nằm trên địa chỉ trang, gồm cả loại vi phạm (tổ trưởng không có, vì không thấy người lạ). `/vi-pham/<số>` mở thẳng một vi phạm: ảnh, clip; thiếu đồ thì thêm thời gian từng món, các lần lặp. Clip chỉ tải khi chọn xem; đóng chi tiết thì dừng tải.
- Người lạ có ghi chú "Không có trong danh sách nhận diện. Có thể là công nhân chưa đăng ký khuôn mặt." Kết thúc vì `nhan_ra_cong_nhan` thì thay bằng "Nhận ra là công nhân đã đăng ký".
- Vi phạm được nối lại khi trang đang mở: vẫn là một dòng, trở về "Đang diễn ra".
- Không có ảnh hoặc clip thì trang nêu lý do: đã xoá theo thời hạn, đang ghi (sự kiện mới lưu dưới 2 phút), không ghi được, hoặc tổ trưởng không được xem clip.
- Dòng đầu trang nói rõ có bao nhiêu báo nhầm trong danh sách, vì thẻ ở Tổng quan không đếm báo nhầm.

**Thẻ "Vi phạm hôm nay" ở Tổng quan.** Số vi phạm bắt đầu trong hôm nay, gồm thiếu đồ, người lạ và ghi bằng tay; không gồm báo nhầm và chưa chấm công. Tự cập nhật khi có vi phạm mới, bấm vào mở trang Vi phạm. Chỉ hiện với người xem được vi phạm; tổ trưởng chỉ đếm tổ mình.

**Biểu đồ "Vi phạm đã xác minh, 7 ngày qua" ở Tổng quan** (DA6 bước 5, 02/01/2027). Chỉ đếm vi phạm Đúng, theo ngày Việt Nam của lúc bắt đầu. Luôn đủ 7 cột, hôm nay ở cuối; ba màu: thiếu mũ hoặc áo, người lạ, ghi bằng tay. Ai thấy và tổ trưởng đếm gì: như thẻ trên. Người xác minh được thấy thêm dòng "Còn N vi phạm chờ xác minh, chưa tính ở đây"; N đếm mọi ngày, bấm vào mở đúng danh sách đó.

**Tab Vi phạm ở chi tiết công nhân** (DA6 bước 5, 02/01/2027). Dòng đầu: số biên bản đã chốt trong `vi_pham.cua_so_ngay` (30) ngày qua, và nếu hôm nay vi phạm tiếp thì là lần thứ mấy (cùng cách đếm với biên bản). Bên dưới là danh sách vi phạm và danh sách biên bản của người đó. Không hiện báo nhầm và lời nhắc chưa chấm công. Tổ trưởng chỉ xem được tổ mình.

**Thông báo tức thời.** Tin `vi_pham` gửi qua WebSocket sau khi đã lưu CSDL, nên bấm vào là xem được ngay. Chuông thông báo cũng tải lại khi có tin này (mục "Thông báo"):

- Gửi khi mở, đổi danh tính, đóng, mở lại, thêm món, lặp, có ảnh, có clip, gộp. Nội dung chỉ có số vi phạm, loại vi phạm, loại thay đổi, mã và tên công nhân, món thiếu, giờ bắt đầu và kết thúc.
- Tổ trưởng chỉ nhận tin của tổ mình, không nhận tin chưa rõ danh tính và người lạ.
- Xác minh, ghi bằng tay, lập hay đổi biên bản: tin `xac_minh`, `ghi_tay`, `bien_ban` chỉ có số vi phạm, để các trang đang mở tự làm mới.
- Các trang quản lý hiện thông báo nổi, mỗi vi phạm một lần trong mỗi tab. Màn hình cổng không hiện, vì nhiều người nhìn thấy màn hình đó.
- Tin gửi lỗi thì sự kiện vẫn được lưu và giám sát vẫn chạy.

**Kiểm lại tài khoản của kết nối đang mở** (`app/ket_noi.py`). WebSocket và luồng hình được kiểm lại 5 giây một lần:

| Việc xảy ra | Kết quả |
|---|---|
| Tài khoản bị khoá, bị xoá, phải đổi mật khẩu, hoặc mất quyền xem | Ngắt kết nối |
| Đổi vai trò, đổi tổ | Lọc tin theo quyền và tổ mới |
| CSDL lỗi hoặc trả lời chậm | Tạm ngừng tin vi phạm và hình giám sát; màn hình cổng vẫn chạy |
| Đăng xuất | Giao diện tự đóng WebSocket và luồng hình ở mọi tab của trình duyệt đó |

**Máy chủ không biết được hai việc**, vì phiên đăng nhập nằm trong cookie của trình duyệt:

- Người dùng đã đăng xuất. Nếu giao diện không chạy được lệnh đóng (ví dụ kết nối do chương trình khác mở bằng cookie đó) thì kết nối vẫn sống. Muốn ngắt chắc chắn thì khoá tài khoản.
- Phiên hết hạn sau `web.session_hours` (12 giờ). Kết nối đang mở vẫn nhận tin tới khi tải lại trang hoặc đóng tab.

**Xoá theo thời hạn.** Lúc khởi động và mỗi ngày một lần, kể cả khi giám sát tắt:

- Xoá ảnh, clip của sự kiện bắt đầu quá `luu_anh_ngay` (90 ngày). Dòng sự kiện vẫn còn, đường dẫn về trống.
- Xoá tệp minh chứng không còn sự kiện nào trỏ tới trong các thư mục ngày đã quá hạn, và tệp tạm ghi dở.
- Chỉ xoá tệp nằm trong `data/giam_sat/`.
- Xoá thông báo cũ hơn `luu_anh_ngay` ngày, cả trên web lẫn hàng chờ Zalo.

**Ai xem được** (API: `docs/bao_cao/03_API_VA_GIAO_DIEN.md`, mục "Giám sát, vi phạm")

| Vai trò | Trang Giám sát, hình trực tiếp | Trang Vi phạm: sự kiện, ảnh, thông báo | Clip |
|---|---|---|---|
| Quản trị, ban chỉ huy, giám sát an toàn | Có | Có | Có |
| Tổ trưởng | Không | Chỉ công nhân tổ mình, không có sự kiện chưa rõ danh tính và người lạ | Không, vì clip không làm mờ mặt |
| Nhân sự, bảo vệ | Không | Không | Không |

## Xác minh và ghi vi phạm bằng tay (`app/services/xu_ly_vi_pham.py`)

DA6 bước 2, 31/12/2026. Cần quyền `vi_pham.xac_minh` (quản trị, giám sát an toàn). Mỗi thao tác trên một vi phạm ghi một dòng nhật ký hệ thống.

| Thao tác | Từ trạng thái | Thành | Điều kiện |
|---|---|---|---|
| Đúng | Chờ xác minh | Đúng vi phạm | |
| Báo nhầm | Chờ xác minh, Đúng vi phạm | Báo nhầm | Bắt buộc lý do |
| Sửa người | Chờ xác minh, Đúng vi phạm | Đúng vi phạm, tính cho công nhân được chọn | Chỉ vi phạm thiếu đồ; giữ `nguoi_ai_doan` để đếm số lần nhận nhầm |
| Mở lại | Đúng vi phạm, Báo nhầm | Chờ xác minh, tên về lại như camera nhận | Chỉ quản trị, bắt buộc lý do |

- **Nhiều vi phạm một lần:** tối đa 50, làm được tất cả hoặc không làm gì. Trang Vi phạm chỉ cho chọn vi phạm đang chờ có trên trang đang xem.
- **Hai người cùng xử lý:** người sau thấy câu báo ai đã xử lý, lúc nào, thành gì. Không ghi đè.
- **Vi phạm nằm trong biên bản chưa huỷ:** không đổi được gì.
- **Nút "Chờ xác minh (N)" và số trên menu** đếm mọi ngày, chỉ hiện với người xác minh được.

**Đã xác minh thì giám sát không đổi lại** (`app/services/vi_pham.py`). Camera vẫn đang theo dõi người đó, nên sau khi xác minh vẫn có thể có thay đổi:

- Người vi phạm, danh tính, điểm, người AI đoán: giữ nguyên. Giờ kết thúc, món thiếu, ảnh, clip: vẫn cập nhật.
- Sự kiện bị gộp vào sự kiện khác của cùng người: dòng đã xác minh ở lại và được đóng ("Đã gộp vào vi phạm khác của cùng người"), kèm một bản giữ của ảnh và clip. Sự kiện kia vẫn là một dòng riêng, chờ xác minh như thường.
- **Chủ dự án đã thử trên web với camera thật đang chạy** (sau commit `5e16616` ngày 01/01/2027, CSDL thật ở phiên bản 0006): xác minh xong camera vẫn theo dõi tiếp mà kết quả xác minh giữ nguyên.

**Ghi bằng tay** cho lỗi camera không thấy, ghi xong là đúng vi phạm:

- Bảy loại, bắt buộc chọn công nhân. Chọn "Vi phạm khác" thì bắt buộc mô tả. Thời điểm không ở tương lai và trong `luu_anh_ngay` ngày gần đây.
- Ảnh JPG hoặc PNG, không bắt buộc. Ảnh được lưu lại thành JPG, cạnh dài tối đa 1920, nên vị trí chụp và tên máy trong tệp gốc không còn. Ảnh để chung chỗ với ảnh của camera, hết hạn cũng bị xoá.
- Bấm hai lần thì chỉ ghi một vi phạm.

**Hạn chế:**

- Tên in trên ảnh là tên camera nhận lúc chụp. Sửa người không viết lại tên đó; trang có ghi chú.
- Vi phạm đã xác minh mà bị gộp trước khi ghi xong clip thì không có clip.

## Biên bản nhắc nhở (`app/services/bien_ban.py`, `app/services/bien_ban_pdf.py`)

DA6 bước 3, 02/01/2027. Một biên bản gồm các vi phạm Đúng của **một** công nhân. Lập, sửa, chốt, tải bản ký, huỷ cần quyền `vi_pham.xac_minh`; xem (cả tệp PDF, bản ký) cần `vi_pham.xem`, tổ trưởng chỉ xem được của công nhân đang ở tổ mình. Lập, chốt, tải bản ký, huỷ ghi nhật ký hệ thống; sửa bản nháp thì không.

| Trạng thái | Làm được gì | Tệp PDF |
|---|---|---|
| Bản nháp | Sửa, chốt, huỷ. Mỗi người tối đa một bản nháp | Vẽ lúc xem, có chữ BẢN NHÁP |
| Chờ ký | Tải bản đã ký lên (PDF, JPG, PNG), huỷ | Lưu lúc chốt, không đổi nữa |
| Đã ký | Chỉ xem. Không huỷ, không đổi tệp | Bản in và bản đã ký |
| Đã huỷ | Chỉ xem. Vi phạm được lập biên bản khác | Huỷ sau khi chốt: có chữ ĐÃ HUỶ. Huỷ bản nháp: không có |

- **Đưa vào được:** vi phạm Đúng, đã rõ là ai, chưa nằm trong biên bản chưa huỷ; tối đa 50 một biên bản. Kiểm tra lại các điều này lúc chốt. Còn vi phạm đang diễn ra thì chưa cho chốt.
- **Lần thứ** = 1 + số biên bản đã chốt của người đó có thời điểm vi phạm trong `vi_pham.cua_so_ngay` (30) ngày trước thời điểm vi phạm của biên bản này, tính cả hai đầu. Thời điểm vi phạm của biên bản là lúc bắt đầu của vi phạm mới nhất trong đó. Chín vi phạm trong một biên bản vẫn là một lần; bản nháp, bản huỷ không tính. Bản nháp tính lại mỗi lần xem, chốt rồi thì giữ cố định. Lập biên bản cho vi phạm cũ hơn một biên bản đã chốt thì biên bản đã chốt đó không được đếm.
- **Mức xử lý:** lần 1 nhắc nhở; lần 2 báo tổ trưởng; từ lần 3 báo ban chỉ huy và đề xuất xử lý theo nội quy lao động. Đây là chữ in trong biên bản. Từ lần 2, lúc chốt ứng dụng báo luôn cho những người đó (mục "Thông báo").
- **Số** `BB-<năm>-<4 chữ số>`, năm theo giờ Việt Nam, số sau bằng số lớn nhất của năm cộng 1, kể cả số đã huỷ. Khoá dòng, cấp số, lưu PDF nằm trong một giao dịch: ghi tệp lỗi thì bản nháp còn nguyên và chưa mất số. Hai người chốt cùng lúc thì mỗi người một số.
- **Giữ như lúc chốt:** tên, tổ, nhà thầu, danh sách vi phạm được lưu lại trong biên bản; sau đó đổi tên hay chuyển tổ thì biên bản và PDF không đổi.
- **Hai người cùng mở:** mỗi thao tác gửi kèm dấu của bản đang xem. Người khác vừa đổi thì báo để xem lại, không ghi đè.
- **Ảnh:** chép sang thư mục biên bản nên vẫn còn khi ảnh gốc hết hạn. Ảnh đã xoá trước khi lập thì in "Không còn ảnh". Vi phạm đã sửa người: giữ nguyên ảnh, dưới ảnh in camera ban đầu nhận là ai, ai xác định lại, lúc nào.
- **Tệp:** `data/bien_ban/<id biên bản>/` (`paths.bien_ban`), không đưa lên git. **`scripts/sao_luu_csdl.py` chỉ sao lưu CSDL, nên khi sao lưu phải chép thêm thư mục này.**
- **PDF:** `reportlab` 4.5.1, font Be Vietnam Pro trong `assets/fonts/` (giấy phép OFL). Chữ được chuẩn hoá NFC trước khi in. Tên đơn vị và địa điểm: `vi_pham.don_vi`, `vi_pham.dia_diem`.
- **Chủ dự án đã thử trên dữ liệu thật** (sau commit `f11d4dc`, 02/01/2027): lập, chốt, huỷ, lập lại, tải bản ký đều đúng.

**Hạn chế:**

- Font không có biểu tượng cảm xúc và ký hiệu "№": gõ vào thì bản in ra ô trống.
- Tải nhầm bản đã ký thì không đổi lại được trong ứng dụng. Trước khi lưu, trang có hỏi lại kèm ảnh xem trước (tệp PDF thì chỉ hiện tên tệp).
- Điện thoại không xem được PDF ngay trong trang, phải bấm mở riêng.

## Thông báo: chuông trên web và Zalo (`app/services/thong_bao.py`, `app/zalo_service.py`)

DA6 bước 4, 02/01/2027. Web là kênh chính. Zalo là kênh phụ, mặc định tắt. Mỗi dòng bảng `thong_bao` là một thông báo cho một người nhận.

| Việc | Ai thấy trên chuông | Ai nhận tin Zalo (khi bật) |
|---|---|---|
| Camera phát hiện thiếu đồ bảo hộ, người lạ | Quản trị, giám sát an toàn | Các chat id trong `ZALO_CHAT_ID` |
| Chốt biên bản lần 2 | Tổ trưởng của người đó | Tổ trưởng đó, nếu tài khoản có Zalo chat id |
| Chốt biên bản từ lần 3 | Tổ trưởng của người đó và ban chỉ huy | Những người đó, nếu tài khoản có Zalo chat id |

- **Không báo:** vi phạm ghi bằng tay, lời nhắc chưa chấm công, biên bản lần 1, vi phạm có từ trước bước này. Tài khoản bị khoá không nhận. Không có ai để báo thì vi phạm vẫn được lưu, biên bản vẫn chốt được.
- **Mỗi vi phạm báo tối đa một lần cho mỗi người.** Nhiều người chung một chat id thì mỗi việc chỉ có một tin.
- **Người chưa rõ tên và người lạ:** mỗi camera tối đa một thông báo trong `vi_pham.zalo.gian_cach_chua_ro_phut` (5) phút, tính từ thông báo trước, chung cho hai loại và cho cả web lẫn Zalo. Tính từ CSDL nên khởi động lại vẫn đúng. Vi phạm chưa được báo vì vậy, sau đó có tên thì báo một lần.
- **Vi phạm bị gộp:** thông báo chuyển sang vi phạm được giữ. Vi phạm được giữ đã báo rồi thì bỏ thông báo thừa.
- **Lưu cùng giao dịch với vi phạm** (`HangChoGhi._ghi`) nên ghi lại sau khi mất kết nối không tạo trùng. Lỗi ở phần thông báo không làm mất vi phạm; mất kết nối đúng lúc đó 3 lần liền thì lưu vi phạm không kèm thông báo. Thông báo biên bản lưu cùng giao dịch chốt.
- **Chữ của vi phạm lấy từ CSDL lúc xem, lúc gửi**, nên theo tên hiện tại. Chữ của biên bản giữ như lúc chốt; huỷ sau khi đã báo thì chuông ghi thêm "Đã huỷ".

**Chuông** chỉ hiện với quản trị, ban chỉ huy, giám sát an toàn, tổ trưởng; không hiện ở Màn hình cổng. Mỗi người chỉ xem và đánh dấu được thông báo của mình; tổ trưởng chỉ thấy thông báo về công nhân đang ở tổ mình. Mất WebSocket thì tự hỏi lại mỗi phút. Thông báo nổi vẫn như cũ.

**Tin Zalo**

- Vi phạm: số vi phạm, lỗi, tên hoặc "Chưa rõ danh tính", camera, giờ, ảnh đã làm mờ người khác. Biên bản: số, mã và tên, tổ, lần thứ, mức xử lý; không kèm ảnh, PDF. Cả hai có đường dẫn khi đặt địa chỉ web.
- Một luồng riêng đọc hàng chờ trong CSDL, không giữ kết nối CSDL lúc chờ mạng, nên không làm chậm giám sát, cổng, web. Chờ `cho_anh_giay` (10) giây cho có ảnh; không có ảnh hoặc Zalo không nhận ảnh thì gửi chữ.
- Ngay trước khi gửi, đọc lại CSDL: vi phạm đã Báo nhầm hoặc đã đóng vì gộp, biên bản đã huỷ thì bỏ tin.

| Chưa gửi được vì | Làm gì |
|---|---|
| Mất mạng, máy chủ Zalo lỗi | Gửi lại sau 1, 5, 30, rồi 120 phút, tối đa `so_lan_thu` (5) lần |
| Token sai, chat id sai, hết hạn mức tháng, Zalo từ chối nội dung | Không gửi lại |
| Tin đã chờ quá 24 giờ | Không gửi nữa |

**Bật Zalo:** đặt trong `.env` rồi khởi động lại ứng dụng, không sửa `settings.yaml`.

| Biến | Ý nghĩa |
|---|---|
| `ZALO_ENABLED` | `1` bật, `0` tắt. Không đặt: theo `vi_pham.zalo.bat` (tắt) |
| `ZALO_BOT_TOKEN` | Token của bot |
| `ZALO_CHAT_ID` | Nơi nhận tin vi phạm, nhiều chat id thì cách nhau dấu phẩy. Lấy bằng `scripts\thu_zalo.py --lay-chat-id` |
| `ZALO_DIA_CHI_WEB` | Tuỳ chọn: địa chỉ web mà điện thoại mở được, ví dụ `http://192.168.1.10:8000`. Không đặt: tin không có đường dẫn |

- Tin biên bản gửi tới Zalo chat id điền ở trang Tài khoản của tổ trưởng, ban chỉ huy.
- Lúc khởi động, log có một dòng cho biết Zalo đang bật hay tắt, và thiếu gì. Bật mà thiếu token thì web vẫn chạy, không tạo tin Zalo nào.
- `.\web` chỉ nhận kết nối từ chính máy này. Muốn điện thoại cùng Wi-Fi mở được đường dẫn thì chạy `.\web --host 0.0.0.0` và cho phép Python qua tường lửa Windows (mạng riêng).

**Xem tin chưa gửi được:** cột `trang_thai` của bảng `thong_bao`, dòng `kenh = 'zalo'`: `cho_gui`, `da_gui`, `loi` (lý do ở `loi_cuoi`), `bo` (không cần gửi nữa). `loi_cuoi` và log không có token, chat id.

**Hạn chế:**

- Mất mạng đúng lúc chờ Zalo trả lời, hoặc tắt máy giữa lúc gửi, thì một tin có thể tới hai lần.
- Gói Zalo miễn phí có 3.000 tin mỗi tháng, mỗi người nhận tính một tin (`DE_TAI_DO_AN.md` mục 13). Hết hạn mức thì các tin sau bị lỗi, chuông trên web vẫn đủ.
- Vi phạm đã xác minh Đúng trước khi kịp gửi thì tin Zalo vẫn được gửi.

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
| `so_khung_mat_xet` | 5 | Thêm ở bước 8: gắn tên khi `so_khung_mat_toi_thieu` (3) lần khớp cùng một người trong bấy nhiêu lần so khớp gần nhất. Không được nhỏ hơn `so_khung_mat_toi_thieu` |
| `vung_dau_theo_rong` | 0,7 | Thêm sau buổi thử thật 30/12/2026: vùng đầu dài ít nhất bấy nhiêu lần chiều rộng box. Nhận số lớn hơn 0, không quá 1 |

Tham số của bước 4 (giá trị tạm). Dùng thêm các khoá có sẵn `chong_lap_phut` (5), `clip_truoc_giay` (5), `clip_sau_giay` (5):

| Khoá | Tạm | Ý nghĩa |
|---|---|---|
| `xac_nhan_thieu_giay` | 3,0 | `THIEU` kéo dài thêm bao lâu mới thành sự kiện |
| `dong_sau_giay` | 10,0 | Mất dấu hoặc chưa rõ quá lâu thì đóng |
| `gioi_han_chua_ro_moi_phut` | 5 | Số sự kiện `chua_ro` tối đa mỗi phút, cả camera |
| `bo_dem_mb` | 32 | Bộ nhớ tối đa của bộ đệm khung |

Tham số của bước 8 (giá trị tạm, **mới thử với một người lạ thật, hai buổi, tổng cộng khoảng 8 phút**; không đổi ngưỡng nhận mặt):

| Khoá | Tạm | Ý nghĩa |
|---|---|---|
| `bat_nguoi_la` | `true` | Bật sự kiện người lạ |
| `nguoi_la_cua_so_giay` | 15 | Chỉ nhìn lại bấy nhiêu giây gần nhất |
| `nguoi_la_toi_thieu_giay` | 10 | Lần thấy mặt rõ đầu và cuối phải cách nhau từ bấy nhiêu giây |
| `nguoi_la_so_lan` | 10 | Số lần thấy mặt rõ tối thiểu |
| `nguoi_la_ty_le_dat_toi_da` | 0,2 | Quá tỉ lệ này số lần đạt ngưỡng nhận diện thì không kết luận |
| `nguoi_la_diem_mat` | 0,90 | Mặt rõ: điểm YuNet tối thiểu |
| `nguoi_la_lech_mui` | 0,25 | Mặt rõ: mũi lệch tối đa khỏi giữa hai mắt, so với khoảng cách hai mắt |
| `nguoi_la_dong_sau_giay` | 20 | Không còn kết luận là người lạ quá lâu thì đóng |
| `nguoi_la_noi_lai_giay` | 60 | Người lạ mới trong bấy nhiêu giây sau khi đóng thì nối lại |
| `nguoi_la_moi_phut` | 3 | Số sự kiện người lạ mới tối đa mỗi phút |
| `bat_chua_cham_cong` | `true` | Bật nhắc chưa chấm công |
| `chua_cham_cong_giay` | 30 | Thấy liên tục bao lâu mà chưa có giờ vào thì nhắc |
| `vua_ra_phut` | 10 | Vừa chấm công ra trong bấy nhiêu phút vẫn được phép có mặt |

- **Tốc độ xử lý:** cần 8 khung trong 3 giây, nên máy chạy dưới khoảng 3 khung/giây thì luôn ra `CHUA_RO`.
- **Ngưỡng Person cho ByteTrack:** ByteTrack có thể dùng box điểm 0,1–0,25 để giữ mã khi người bị mờ, nhưng `conf: 0.35` đã loại chúng từ trước. Muốn thử: `conf_theo_lop: {Person: 0.1}`. Lưu ý `bytetrack.yaml` cho tạo mã mới từ 0,25, nên hạ ngưỡng cũng làm người điểm 0,25–0,35 được tạo mã. Mặc định giữ 0,35 cho tới khi thử trên buoi_B.
- **Bộ theo dõi:** hiện chỉ hỗ trợ `bytetrack.yaml`; đặt `botsort.yaml` thì báo lỗi rõ ràng.

## Cách chạy

```powershell
# Tệp video, ghi kết quả
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --luu
# Thêm mã công nhân (cần MariaDB đang chạy; chỉ đọc CSDL)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --nhan-ten --luu
# Thêm sự kiện thiếu mũ, áo kèm ảnh và clip
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --nhan-ten --su-kien --luu
# Thử người lạ khi chưa có người lạ thật: bỏ mẫu của CN007 để người này đóng vai người lạ
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --nhan-ten --su-kien --bo-mau CN007 --luu
# Thử nhắc chưa chấm công: coi như chỉ CN008 đã chấm công (không đọc bảng công)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon data\lab_video\buoi_B\TEN_VIDEO.mp4 --nhan-ten --su-kien --co-mat CN008 --luu
# Camera Imou (GIAM_SAT_SOURCE trong .env)
.venv\Scripts\python.exe scripts\xem_giam_sat.py --nguon env
```

Phím `q` để thoát. `--khong-hien`: không mở cửa sổ. `--luu` ghi vào `runs/giam_sat/<giờ>_<nguồn>/`: `ket_qua.mp4` và `doi_trang_thai.csv` (giây, mã người, món, trạng thái; `hardhat` là mũ, `vest` là áo). Có `--nhan-ten` thì thêm `doi_danh_tinh.csv` (giây, mã người, mã công nhân hoặc rỗng, lý do). Nhãn hiện mã công nhân, không hiện họ tên; vector khuôn mặt không được ghi ra đâu cả. Có `--su-kien` thì thêm thư mục `su_kien/`: `danh_sach.csv`, mỗi sự kiện một `.json`, một `.jpg`, một `.mp4`.

`data/lab_video/buoi_A` và `data/lab_test` là dữ liệu đánh giá: **không dùng để chỉnh tham số**.

## Hạn chế đã thấy

Chạy `thao_mu_01.mp4` (buoi_A) để tìm lỗi chương trình: khi 3 người đứng sát nhau, YOLO hay vẽ **một box ôm hai, ba người** hoặc bỏ sót người. Khi đó mũ, áo bị gán lẫn, có lúc báo thiếu áo cho người đang mặc áo. Đây là box thô của mô hình, không phải do bước bỏ box trùng. DA4 cũng đo recall Person chỉ 0,555 trên tập lab. Góc camera (việc 14 trong `VIEC_TREO.md`) ảnh hưởng trực tiếp tới điểm này.

**Người lạ và chưa chấm công (bước 8):**

- **Người lạ giống một công nhân vẫn có thể bị gắn nhầm tên.** Quy tắc 3 trong 5 chỉ làm việc này hiếm đi. Vì vậy giám sát an toàn phải xem ảnh trước khi xác minh.
- **Công nhân chưa đủ mẫu khuôn mặt hoặc đã nghỉ việc sẽ hiện là người lạ**, vì không có trong danh sách nhận diện.
- **Người quay lưng hoặc che mặt vẫn là "Chưa rõ danh tính"**, không bị báo là người lạ.
- **Một sự kiện người lạ có thể nối hai người khác nhau** nếu người sau đến cách người trước dưới 60 giây.
- **Tắt đột ngột:** giờ kết thúc là lần cuối đã lưu vào CSDL, có thể sớm hơn thật.
- **Mất kết nối CSDL lâu:** lần không khớp ai không chiếm chỗ trong 5 lần (không biết là người lạ hay chưa đọc được mẫu), nên các lần khớp nhầm rải rác lại có thể cộng dồn. Lúc này cũng không kết luận thêm người lạ mới.
- **Mới thử với một người lạ thật, hai buổi** (mục "Thử thật 30/12/2026" và "Thử thật lần hai"). Phần còn lại là giả lập trên buoi_B, hai công nhân.
- **Một người chưa rõ tên có thể sinh nhiều vi phạm thiếu đồ liền nhau:** 9 vi phạm trong 7 phút ở buổi 31/12/2026. Không sửa phần giám sát; DA6 xử lý bằng gộp thông báo và xác minh nhiều vi phạm một lần.

## Chạy thử buoi_B 28/12/2026

1 video, 2 người, chưa chỉnh ngưỡng.

- Bắt đúng 1 lần tháo mũ và 1 lần cởi áo, trễ khoảng 2–3 giây.
- 1 báo oan thiếu áo, giây 17,0–19,2, lúc người đó giơ tay chỉnh mũ.
- Mã người bị đổi khi đi chéo: giây 98 (`#2` thành mã mới `#6`) và khoảng giây 107 (`#1` và `#6` đổi cho nhau). IoU đo được ngay trước và sau chỉ khoảng 0,22–0,24, nên `iou_cat_nhau` = 0,3 không bắt được.

Hai lỗi này là việc 18, 19 trong `VIEC_TREO.md`. Số liệu trên là của bước 2.

**Chạy lại với bước 3 (`--nhan-ten`), cùng video.** Người áo xanh là CN008, người áo cam là CN007.

> buoi_B đã được dùng để **thiết kế** quy tắc nghi ngờ, nên kết quả dưới đây **không phải đánh giá độc lập**. Kết quả trên video độc lập: mục "Kiểm tra độc lập 29/12/2026".

- **Không khung nào sai tên.** So từng khung với màu áo: 965 lượt người–khung có tên đúng, 162 lượt chưa rõ, 107 lượt có tên nhưng không so được bằng màu áo (chủ yếu lúc CN007 cởi áo).
- **Gắn tên:** CN007 ở giây 4,2, CN008 ở giây 4,4. Hai người đứng sát nhau từ đầu video nên phải chờ tách ra.
- **Đoạn chưa rõ:** CN007 giây 0–4,2; 7,8–10,8; 97,6–108,8. CN008 giây 0–4,4; 7,8–11,0; 97,6–100,6; 102,4–104,6; 106,6–109,0.
- **Lần đổi mã ở giây 107:** cả hai mã đều không mang tên lúc đổi, sau đó được gắn lại đúng người.
- **Cái giá:** mũ, áo ở trạng thái chưa rõ lâu hơn bước 2, dài nhất là giây 97,6–111,2.
- Báo oan thiếu áo ở giây 17,0–19,2 vẫn còn ở mức trạng thái (việc 18), nhưng không thành sự kiện từ bước 4.

**Chạy lại với bước 4 (`--su-kien`), cùng video.** Đúng 2 sự kiện như đáp án, không có sự kiện ở giây 17–19:

| Sự kiện | Người | Thiếu | Bắt đầu – kết thúc (giây) | Lúc xác nhận | Đáp án (giây) |
|---|---|---|---|---|---|
| 1 | CN008 | mũ | 25,6–48,0 | 28,8 | khoảng 23–46 |
| 2 | CN007 | áo | 58,6–88,6 | 61,8 | khoảng 56–86 |

- Ảnh đúng người, đúng món, mặt người kia bị làm mờ. Hai clip 10,2 giây, H.264, đã phát hết trên Edge.
- `xac_nhan_thieu_giay` = 3 được chọn vì đoạn báo oan trong **chính video này** dài 2,2 giây, nên đây cũng không phải đánh giá độc lập.

**Giới hạn của việc gắn tên.** Nếu YOLO chỉ vẽ một box cho hai người ngay từ đầu, và chỉ một người quay mặt về camera, thì box chung đó có thể mang tên người ấy. Nếu hai người dính một box quá `cho_nguoi_lai_giay`, đoạn nghi ngờ cũng hết và gặp đúng trường hợp này. Chỉ thử với hai người, bốn công nhân có mẫu, chưa có người lạ.

## Kiểm tra độc lập 29/12/2026

- **Video:** `den_du_dong_nguoi_02.mp4` (60 giây, 2 người, đi chéo nhiều lần). Không dùng khi viết code và không chỉnh tham số theo nó. Hai người đã đổi áo so với video 01: áo cam là CN008, áo xanh là CN007.
- **Kết quả:** 305 khung, 558 lượt người: đúng tên 256, sai tên 0, chưa rõ 302 (54%). Không báo thiếu mũ hay áo lần nào; cả hai mặc đủ đồ.
- **Cách kiểm:** đối chiếu tự động theo màu áo, xem lại bằng mắt 15 khung.
- **Giới hạn:** 2 người, 1 phòng, đều đã đăng ký; chưa thử người lạ, từ 3 người, camera trực tiếp.

## Kiểm tra độc lập bước 4, 29/12/2026

Video `den_du_dong_nguoi_02.mp4`, không dùng khi viết code, không chỉnh tham số theo nó.

- **Nguyên bản, cả hai đủ đồ:** 0 sự kiện.
- **Giả lập CN008 không đội mũ** bằng cách bỏ box mũ cam từ giây 5: đúng 1 sự kiện, CN008 thiếu mũ, có 1 lần nối lại; không ghi nhầm CN007.
- **Hạn chế:** trong lần giả lập, sự kiện ghi kết thúc ở giây 39,6 dù mũ bị bỏ tới hết video. Đi chéo nhiều làm thời lượng ghi ngắn hơn thật.
- Đây là giả lập trên kết quả phát hiện, chưa phải cảnh quay thật.

## Thử trực tiếp camera Imou, 29/12/2026

Chủ dự án chạy `xem_giam_sat.py` với camera Imou, 1 người.

- 356 khung, đúng 1 sự kiện: CN008 thiếu mũ và áo. Áo cầm trên tay không bị tính là đang mặc. Clip H.264.
- Có 3 lần lặp. Chủ dự án xác nhận đúng là 3 lần tháo đồ thật.
- Không phải số đo tốc độ chính thức.

## Chạy thử trong ứng dụng web, 29/12/2026

Ứng dụng thật, CSDL SQLite tạm, không mở webcam hay camera. Nguồn giám sát là video 01 của buoi_B, nguồn cổng là video `du_do_01.mp4`, chạy cùng lúc. Chỉ chấm vòng đầu của video.

- **Đúng 2 sự kiện:** CN008 thiếu mũ, CN007 thiếu áo. Cả hai có ảnh và clip 10 giây; Edge mở được ảnh, phát hết và tua được clip qua API.
- **Tắt khi sự kiện đang mở:** ứng dụng thoát sau 1,2 giây, sự kiện đóng với lý do `dung_chuong_trinh`, clip ghi phần đã có (6,8 giây).
- **Bị tắt ngang khi sự kiện đang mở:** lần khởi động sau đóng sự kiện với lý do `tat_dot_ngot`; ảnh còn, clip chưa kịp ghi thì mất.

| Đo được | Giám sát tắt | Giám sát bật |
|---|---|---|
| Cổng, khung/giây (trung vị) | 29,8 | 29,8 |
| Giám sát, khung/giây (trung vị; thấp nhất) | – | 4,3; 3,1 (đặt 5) |
| Số luồng OpenCV; torch | 4; 1 | 4; 1 |

- **Máy chưa kịp 5 khung/giây khi chạy cùng cổng.** Lúc thấp nhất 3,1 khung/giây đã sát mức khoảng 3 khung/giây mà dưới đó mũ, áo luôn ra `CHUA_RO` (xem mục Tham số).
- Đây là một lần chạy bằng video, không phải số đo tốc độ chính thức (việc 12).
- Video này đã dùng để chỉnh quy tắc, nên đây không phải đánh giá độc lập.

## Kiểm tra độc lập bước 5, 29/12/2026

Chạy `GiamSatService` cùng `GateService` trên video `den_du_dong_nguoi_02.mp4`, CSDL tạm. Giả lập CN008 không đội mũ từ giây 5.

- **Kết quả:** đúng 1 sự kiện của CN008, 1 lần nối lại, đủ ảnh và clip.
- **Tốc độ:** cổng 29,7 khung/giây; giám sát giữa 4,5, thấp nhất 3,3. Không phải số đo tốc độ chính thức.

## Chạy thật trong ứng dụng web, 29/12/2026

Chủ dự án chạy ứng dụng web với camera Imou, 1 người.

- **Sự kiện:** CN008 thiếu mũ từ 02:22:08 đến 02:24:07, đóng đúng khi đội mũ, đủ ảnh và clip.
- **Tốc độ:** khoảng 4 khung/giây, không phải số đo tốc độ chính thức.
- **Lỗi thấy được:** số lần lặp ghi 3 nhưng thật là 1; phiên chạy tiếp tới giây 275,55 thì thành 8. Đã sửa ở bước 6 (xem "Một lần lặp chỉ đếm một lần"). Không sửa dữ liệu cũ.
- **Chạy lại sau khi sửa, 21:18 cùng ngày, camera Imou thật:** sự kiện số 3, CN008 thiếu mũ, tháo lại 1 lần, ghi đúng 1 lần lặp.

## Chạy thử bước 6, 29/12/2026

Ứng dụng thật ở cổng khác 8000, CSDL SQLite tạm, không mở webcam hay camera. Nguồn giám sát là video 01 của buoi_B, nguồn cổng là video `du_do_01.mp4`, chạy cùng lúc, xem bằng Edge chạy ẩn.

- **Vòng đầu của video, chạy hai lần:** lần nào cũng đúng 2 sự kiện (CN008 thiếu mũ, CN007 thiếu áo). Bấm thông báo hoặc bấm trong danh sách đều mở đúng chi tiết; ảnh và clip xem được; đóng chi tiết thì clip dừng tải.
- **Thông báo nổi:** quản trị thấy 2, tổ trưởng của CN008 thấy 1, nhân sự không thấy, màn hình cổng không hiện. Mỗi sự kiện chỉ báo một lần, dù sau đó còn tin có ảnh, có clip, kết thúc.
- **Các vòng sau:** mỗi lần tháo đồ trong video chỉ thêm 1 lần lặp; quá `chong_lap_phut` thì thành sự kiện mới.

| Đo trọn một vòng video (124 giây) | Không ai xem | 2 người xem, chỉ nhận luồng hình | 2 trang Edge trên cùng máy |
|---|---|---|---|
| Giám sát, khung/giây (trung vị; thấp nhất) | 4,8; 3,9 | 4,7; 3,5 | 4,2; 3,0 |
| Cổng, khung/giây (trung vị) | 29,8 | 29,8 | 29,8 |

- **Vẽ hình cho người xem làm giám sát chậm đi rất ít** (4,8 còn 4,7). Mở Edge trên cùng máy thì chậm hơn (4,2), vì Edge cũng dùng CPU. Nên hạn chế mở hình trực tiếp trên chính máy đang chạy giám sát.
- **Máy bận thì giám sát chậm theo.** Ở lần chạy đầu có lúc còn 1,5 khung/giây khi CPU lên 100%, chưa rõ do chương trình nào; chạy lại cùng thao tác thì thấp nhất 3,3. Ở lần chạy lại, phần mềm diệt virus RAV (`rsEngineSvc`) chiếm đều khoảng 11–12% CPU.
- Mỗi cột là một lần chạy, không phải số đo tốc độ chính thức (việc 12). Video này đã dùng để chỉnh quy tắc, nên đây không phải đánh giá độc lập.

## Kiểm tra độc lập bước 6, 29/12/2026

- **Lỗi tìm thấy:** ở bản đầu của bước 6, hai mã cùng trỏ tới một sự kiện thì mỗi khung đếm một lần lặp. Mã 1 từng bị nhận nhầm là CN008 và đang thiếu mũ, mã 2 là CN008 thật và đang đội mũ: 160 lần lặp từ giây 28 đến giây 60, đúng ra là 1.
- **Nguyên nhân:** thấy `DU` ở mã 2 thì dấu "đã đếm" của sự kiện chung bị xoá, nên mã 1 lại được đếm ở khung sau.
- **Đã sửa:** quy tắc mới ở mục "Chống lặp". Tình huống trên còn 1 lần, cả khi mất tên vì `trùng` lẫn vì `mâu thuẫn`.
- **Kiểm thêm khi sửa:** 4.200 kịch bản ngẫu nhiên (3 mã, nhận nhầm mặt, ra vào khung hình, đoạn nghi ngờ) không còn cặp lần lặp nào sai quy tắc. Cũng nhờ kịch bản ngẫu nhiên mà thấy trường hợp gộp sự kiện làm một lần tháo bị đếm hai lần, đã sửa cùng lúc. So với code bước 5 trên 1.000 kịch bản, các lần mở, đóng, nối lại, gộp không khác gì.
- **Video 01 của buoi_B:** vẫn đúng 2 sự kiện, cùng thời điểm như trước. Chạy liền 3 vòng: mỗi vòng sau thêm đúng 1 lần lặp cho mỗi lần tháo đồ.

## Đo tốc độ chính thức, 29/12/2026

Chủ dự án tự đo bằng `do_toc_do_giam_sat.py --chinh-thuc`, lúc không dùng máy vào việc khác. Quy tắc, mức đạt và số từng trường hợp: việc 12 trong `VIEC_TREO.md`. Số gốc: `bao_cao/ket_qua_goc/toc_do_giam_sat_20261229_2303.md`.

- **Cổng và giám sát chạy cùng lúc, không ai xem hình: ĐẠT cả hai vòng.** Giám sát trung vị 4,84 khung/giây (đặt 5), thấp nhất 4,03; không lúc nào có ít hơn 8 khung trong 3 giây. Cổng vẫn nhận 29,8 khung/giây.
- **Thêm một cửa sổ Edge xem trang Giám sát trên cùng máy: CHƯA KẾT LUẬN**, vì cả 6 lần đo đều nhiễu.
  - Khoảng 65 giây đầu: 4,6 khung/giây, không thiếu khung.
  - Từ khoảng giây 69, lần nào cũng vậy: `svchost.exe` của Windows tăng từ khoảng 2% lên 14–25% cả máy, giám sát còn khoảng 2,75 khung/giây. Dưới khoảng 3 khung/giây thì mũ, áo dễ ra `CHUA_RO`.
  - Tính cả lần đo, 9,9–14,9% thời gian thiếu khung, vượt mức 5%.
  - **Nguyên nhân, đã đo** (30/12/2026, phần lớn chỉ đo một lần, số chỉ để tham khảo): phần `svchost.exe` bận lên là dịch vụ DPS của Windows, bắt đầu 81–83 giây sau khi mở Edge bằng hồ sơ mới. Chỉ mở Edge với trang trắng, không chạy SafeGate, cũng bị. Để Edge mở 6 phút thì DPS bận 3 phút 12 giây rồi hết, giám sát về 4,45 khung/giây dù trang Giám sát vẫn mở. Xem bằng Chrome thì không bị.
  - Việc "mở lại hồ sơ cũ không bị nữa" mới thử một lần với trang trắng, không chạy SafeGate; lần thử cùng SafeGate (lần d2) bị lỗi, không có số.
  - **Suy ra, chưa thấy trực tiếp:** Edge hỏi Windows mỗi ứng dụng đã dùng mạng bao nhiêu, DPS phải đọc kho SRUM (nơi Windows ghi mức dùng tài nguyên của từng ứng dụng) để trả lời.
  - **Quyết định 30/12/2026:** không đo lại, trường hợp này vẫn CHƯA KẾT LUẬN. Khi trình diễn thì mở Edge trước ít nhất 10 phút hoặc xem bằng Chrome (`README.md`).
- **Camera Imou thật, cùng lúc cổng chạy bằng webcam thật:** giám sát 4,74 khung/giây, không thiếu khung trong 92 giây. Cổng thì chậm lại: 600 ms khi chạy một mình, 997,5 ms khi kèm giám sát, đạt mức dưới 1000 ms nhưng sát nút (việc 3).
- **YOLO chiếm khoảng 62% thời gian xử lý mỗi khung** ở trường hợp cổng + giám sát (trung bình 73,8 trong 118,9 ms).
- **Giới hạn:** phần mềm diệt virus RAV chiếm khoảng 12% cả máy; video cổng lúc nào cũng có người đứng, nặng hơn thực tế.

## Chạy thử bước 8, 30/12/2026

`xem_giam_sat.py` trên video 01 của buoi_B, bốn lần. Video này đã dùng để chỉnh quy tắc, nên đây không phải đánh giá độc lập.

| Lần chạy | Thiếu đồ | Người lạ | Chưa chấm công |
|---|---|---|---|
| Không thêm tham số | CN008 thiếu mũ 25,6–48,0; CN007 thiếu áo 58,6–88,6 | 0 | 0 |
| `--bo-mau CN007` | Hai lần như trên, lần thiếu áo là "Chưa rõ" | 1, từ giây 10,2, mở lúc 20,4 | 0 |
| `--bo-mau CN008` | Hai lần như trên, lần thiếu mũ là "Chưa rõ" | 1, từ giây 10,2, mở lúc 20,4 | 0 |
| `--co-mat CN008` | Như lần đầu | 0 | 1: CN007, từ giây 4,2, ghi nhận lúc 34,2 |

- Lần đầu cho đúng hai sự kiện như trước bước 8: cùng danh sách, thời gian, ảnh, clip. Quy tắc 3 trong 5 không làm đổi kết quả nào ở cả bốn lần.
- Ở hai lần bỏ mẫu, sau đoạn hai người đi chéo ở cuối video, sự kiện người lạ đóng ở giây 117,4 rồi nối lại khoảng 1 giây sau, vẫn là một sự kiện.
- Không lần nào công nhân còn mẫu bị báo là người lạ.
- **Tối 30/12/2026 CN007 chuyển nghỉ việc nên mẫu khuôn mặt đã bị xoá.** Từ đó chạy không thêm tham số cho đúng kết quả của dòng `--bo-mau CN007`, còn lệnh có mã `CN007` thì báo lỗi.

## Thử thật 30/12/2026, 23:20-23:30

Ứng dụng web, camera Imou. Có CN008 và một người không có trong danh sách nhận diện; người này ở trong hình khoảng 90 giây.

- **Nhắc chưa chấm công:** ghi sau 30 giây kể từ lúc CN008 có tên.
- **Người lạ:** báo sau khoảng 10,5 giây, không bị gắn nhầm tên. Điểm so với các công nhân: trung vị 0,16, cao nhất 0,19 (24 lần quan sát, ngưỡng 0,31). Đo lại trên mọi khung thấy mặt của 3 clip (109 lần, một phần trùng giờ nhau): trung vị 0,16, cao nhất 0,22.
- **Chưa đủ để kết luận về gắn nhầm tên.** Đã thử lại gần 7 phút ngày 31/12/2026 (mục "Thử thật lần hai").
- **Hạn chế:** một người chưa rõ danh tính quay lưng rồi được cấp mã mới, nên 90 giây sinh ra 3 vi phạm (2 thiếu đồ, 1 người lạ).

**Lỗi tìm thấy: mặt người ngồi gần camera nằm ngoài vùng đầu.** Lúc đó giám sát dùng vùng đầu của cổng, chỉ tới 35% chiều cao box. Người ngồi gần camera có box cao gần bằng rộng, tâm mặt ở 37–46% chiều cao. Hậu quả (tên ảnh, clip bắt đầu bằng giờ ghi nhận):

- CN008 mất khoảng 20 giây mới được gắn tên.
- Ảnh `232015`, CN008 thiếu đồ: làm mờ chính mặt người vi phạm.
- Ảnh `233023`, người lạ thiếu đồ: không che mặt người ngồi, dù người này không phải người vi phạm.

**Đã sửa 31/12/2026:** giám sát có vùng đầu riêng (mục "Danh tính bằng khuôn mặt"). Box cao từ 2 lần rộng trở lên không đổi. Cổng và cách xét mũ, áo không đổi.

Chạy `xem_giam_sat.py --nhan-ten --su-kien` trên 4 clip của buổi thử và video 01 của buoi_B, trước và sau khi sửa:

| | Trước | Sau |
|---|---|---|
| Clip `232015`: tâm mặt CN008 nằm trong vùng đầu | 0/50 khung | 50/50 khung |
| Clip `232015`: gắn tên CN008 | Không được, cả 10 giây | Ở giây 0,6 |
| Clip `232015`: mặt CN008 trên ảnh vi phạm | Bị mờ | Rõ |
| Clip `233023`: mặt người ngồi trên ảnh vi phạm | Lộ | Bị che hết |
| Clip `232902`, `232906` và video 01: sự kiện, ảnh, clip | | Giống hệt trước khi sửa |

- Ở clip `232015` CN008 cúi mặt nên chỉ 20/50 khung khớp, không khung nào khớp người khác. Bắt đầu từ khung nào trong 6,8 giây đầu thì cũng có tên sau tối đa 2,4 giây.
- Số 0,7 chọn từ chính các clip này, nên là **số tạm** và bảng trên không phải đánh giá độc lập.
- **Đổi lại:** vùng đầu của người ngồi dài hơn, nên hai người ngồi sát nhau thì mặt một người dễ nằm trong vùng đầu của cả hai. Khi đó mặt này không được dùng để gắn tên và bị làm mờ trên ảnh.
- Ảnh đã lưu trước khi sửa vẫn giữ nguyên, không tự làm lại.

## Thử thật lần hai, 31/12/2026, 00:31-00:41

Ứng dụng web, camera Imou, tắt cổng, chạy với vùng đầu đã sửa. Có CN008 và **cùng người chưa đăng ký như buổi 30/12**. Người này ở trong hình từ 00:33:22 đến 00:40:08 (gần 7 phút), có lúc đứng, có lúc ngồi gần camera.

- **Người lạ:** báo sau khoảng 11 giây. Cả buổi chỉ có một sự kiện người lạ, nối lại 3 lần. Không lần nào bị gắn tên.
- **Điểm so với các công nhân:** đo lại 7 clip chỉ có người đó, 338 lần so khớp, cao nhất 0,23 (ngưỡng 0,31).
- **Ảnh che đúng mặt.** Nhắc chưa chấm công đúng.
- **Hạn chế:** cả hai buổi chỉ có một người lạ nên chưa biết kết quả với người khác. Người đó còn sinh ra 9 vi phạm thiếu đồ trong 7 phút.

Sau buổi này chủ dự án đóng DA5. Phần "thử thêm người khác" vẫn mở (việc 22 trong `VIEC_TREO.md`), không chặn DA6.

## Thử thật vi phạm, Zalo và biên bản, 02/01/2027, 04:33-04:40

Chủ dự án tự thử trên ứng dụng web, với camera Imou và Zalo thật. Đạt.

- **Vi phạm:** 04:33:08 CN008 thiếu mũ; 04:33:24 gửi xong tin Zalo kèm ảnh. Lúc lưu chưa rõ tên, lúc gửi đã đúng tên, vì chữ của tin lấy từ CSDL ngay trước khi gửi.
- **Biên bản:** 04:40:10 chốt BB-2027-0003, lần 2; khoảng 1 giây sau gửi xong tin Zalo. Chuông của tổ trưởng cũng có thông báo.
- **Không báo thiếu áo là đúng quy tắc:** người thử ngồi gần camera, khung người chạm mép dưới và có cao/rộng 0,91, nhỏ hơn `cao_rong_thay_than` (1,5), nên coi là khuất thân, không xét áo. **Khi demo phải đứng lùi ra** để camera thấy cả thân người.
- **Chưa thử thật:** biên bản lần 3 và tin cho ban chỉ huy; mất mạng lúc gửi; mở đường dẫn trong tin từ điện thoại.

## Chưa làm

Thử thêm với người lạ khác (việc 22 trong `VIEC_TREO.md`); trang cấu hình camera (việc 24, làm sau DA7 và sau một ngày dùng thử cả web); `scripts/danh_gia_giam_sat.py` để chấm bằng video có đáp án (cần cho DA8). Tốc độ khi có người xem trang Giám sát trên cùng máy vẫn chưa kết luận, đã quyết định không đo lại (việc 12 trong `VIEC_TREO.md`).
