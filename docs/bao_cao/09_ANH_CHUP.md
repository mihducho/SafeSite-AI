# Ảnh chụp màn hình

Ảnh nằm trong thư mục `anh/`. Kích thước 1920×1080 (trừ hai ảnh HeidiSQL 1536×864), PNG, giao diện bản cuối (`frontend/dist` build ngày 02/11/2026 từ commit `84496c0`). Chụp bằng Edge chạy ngầm ngày 02/11/2026.

**Khi ghi vào báo cáo:** đây là **dữ liệu chạy thử**, tên công nhân là tên giả. Ảnh cổng và ảnh lượt có **mặt người thật** trong video thử nên không đưa lên git; cân nhắc làm mờ nếu báo cáo công khai.

## 1. Cách tạo dữ liệu

| Bước | Việc làm | Công cụ |
|---|---|---|
| 1 | Tạo CSDL riêng `test_baocao_demo` trên cùng máy chủ MariaDB. **Không dùng CSDL `safegate`.** Ảnh ghi vào thư mục riêng, không dùng `data/anh_luot`, `data/anh_mau_mat` thật. Cấu hình `settings.yaml` giữ nguyên. | `cong_cu/tao_du_lieu_demo.py`, `cong_cu/demo_server.py` (cổng 8013) |
| 2 | Sinh dữ liệu tháng 10/2026 cho 3 công nhân bằng lớp `San` của `scripts/kich_ban_cham_cong.py`: mọi lượt đi qua đúng hàm nghiệp vụ (`xu_ly_luot`, `cham_thu_cong`, `them_phien`, `huy_phien`, `them_phep`, `danh_dau_thieu_gio_ra`) với thời điểm giả lập. Kết quả: 287 lượt, không có ảnh; 6 phép; 11 dòng nhật ký. Vector giả của kịch bản bị xoá sau bước này. | `cong_cu/tao_du_lieu_demo.py` |
| 3 | Đăng ký thật bằng ảnh qua API `POST /api/cong-nhan/{id}/mau-mat/tai-len`: CN001 (người A) 5 ảnh, CN002 (người B) 5 ảnh, tất cả đạt. Ảnh là các khung lấy từ video `cong_gia_v1`, nên **không dùng để tính độ chính xác**. CN003 không có mẫu. | `cong_cu/chup_anh_bao_cao.py` |
| 4 | Cho cổng chạy thật với nguồn hình là các video `cong_gia_v1`, đổi nguồn qua `PATCH /api/cong`. Sinh 16 lượt có ảnh trong ngày 02/11/2026. | `cong_cu/chup_anh_bao_cao.py` |
| 5 | Lúc chụp cổng đã sau 17:00, nên đặt **ca tạm** bao quanh giờ hiện tại, chống quét trùng 1 phút, cho các ảnh `04`, `05`, `06`, `08` và các lượt của ngày 02/11. Ảnh `09` chụp với ca mặc định 07:00–17:00. Cuối cùng trả lại ca mặc định rồi mới chụp `11`, `12`, `22`, `23`. | `cong_cu/chup_anh_bao_cao.py`, `cong_cu/chup_lai.py` |

Dữ liệu cuối trong CSDL demo: 3 công nhân, 2 tổ, 10 mẫu mặt, 303 lượt (16 lượt có ảnh), 76 dòng công, 148 phiên, 6 phép, 11 dòng nhật ký.

Ngày 03/11/2026, khi chụp ảnh `18`, `18b`, `19b` và kiểm tra Vắng chưa có phép, CSDL demo có thêm 1 phép (đã huỷ) và 4 dòng nhật ký: `them_phep`, `huy_phep`, 2 dòng `xac_nhan_vang`. Hiện có 7 phép, 15 dòng nhật ký. Ảnh chụp lúc 00:00 ngày 03/11, nên 02/11 đã là ngày qua và CN003 có mục vắng ngày đó. Hai dòng đi muộn hơn 600 phút ngày 02/11 của CN001, CN002 là do các lượt ở bước 5 chạy lúc khoảng 17:20 dưới ca tạm; sau khi trả về ca mặc định, ngày đó được tính lại theo giờ vào 07:00.

Dữ liệu tháng 10 có chủ ý gồm: đủ công, đi muộn dưới và trên ngưỡng, về sớm, có phép, phép tính công, nghỉ phép, vắng, ra ngoài 08:15–09:00 có và không có phép, ra trưa quá giờ, thiếu giờ ra, chấm tay, huỷ phiên.

## 2. Danh sách ảnh

Lượt thật: chạy qua cổng ngày 02/11/2026. Kết quả cổng lấy từ sự kiện thật, lưu ở `ket_qua_goc/su_kien_cong.json` (không có vector).

| Tệp | Nội dung | Cách có | Trạng thái |
|---|---|---|---|
| `01_dang_nhap.png` | Trang đăng nhập | Chụp giao diện | Có |
| `02_tong_quan.png` | Tổng quan hôm nay | Sau các lượt thật | Có |
| `03_cong_cho.png` | Cổng chờ, video `trong_01` | Lượt thật | Có |
| `04_cong_dang_kiem_tra.png` | "Đang kiểm tra…", video `du_do_01` | Lượt thật | Có |
| `05_cong_dat_xanh.png` | Xanh, `Xin chào Nguyễn Văn An. Đã ghi giờ vào 17:20`, `du_do_01` | Lượt thật | Có |
| `06_cong_khong_dat_do.png` | Đỏ, `Nguyễn Văn An: thiếu mũ bảo hộ. Chưa ghi công`, `thieu_mu_01` | Lượt thật | Có |
| `07_cong_chua_nhan_dien_vang.png` | Vàng, `Chưa nhận diện được, mời nhìn thẳng camera`. Video `ao_cam_01` của người B, chụp lúc B **chưa đăng ký**, điểm 0,2071 | Lượt thật | Có |
| `08_cong_nhieu_nguoi.png` | Vàng, `Mời từng người một`, `hai_nguoi_canhnhau_01` | Lượt thật | Có |
| `09_cong_ngoai_gio.png` | Vàng, `Đã hết giờ vào ca hôm nay`, `du_do_02` | Lượt thật | Có |
| `10_cong_nhan_danh_sach.png` | Danh sách công nhân | Chụp giao diện | Có |
| `11_chi_tiet_cong_nhan_khuon_mat.png` | CN001: khối đồng ý, khung xem trước, lưới 5 mẫu | Chụp giao diện | Có |
| `12_dang_ky_mat_loi.png` | CN003: `Không thấy khuôn mặt trong ảnh`, nguồn `trong_01` | Thao tác thật | Có |
| `13_lich_su_kiem_tra.png` | Lịch sử lượt ngày 02/11 | Chụp giao diện | Có |
| `14_chi_tiet_luot.png` | Hộp chi tiết lượt mới nhất lúc chụp: CN001, video `thieu_ca_hai_01`, thiếu mũ và áo | Lượt thật | Có |
| `15_bang_cong_ngay_mo_rong_phien.png` | Ngày 22/10, CN001 mở rộng 2 phiên, ra ngoài 45 phút | Dữ liệu giả lập qua nghiệp vụ | Có |
| `16_cham_cong_thu_cong.png` | Ngày 30/10, CN002: biểu mẫu nhập giờ ra cho phiên thiếu giờ ra, **chưa bấm Lưu** | Thao tác thật | Có |
| `17_nhat_ky_sua.png` | Ngày 06/10, CN003: sửa giờ vào, thêm phiên, huỷ phiên | Dữ liệu giả lập qua nghiệp vụ | Có |
| `18_viec_can_xu_ly.png` | Danh sách việc, có ô lọc `Vắng chưa có phép (6)`. Chụp lại 03/11/2026 | Chụp giao diện | Có |
| `18b_sau_xac_nhan_vang.png` | Sau khi xác nhận vắng không phép: mục đã biến mất, số trên menu giảm, có thông báo | Thao tác thật trên CSDL demo | Có |
| `19_them_phep.png` | Hộp Thêm phép mở từ Việc cần xử lý, **chưa bấm Lưu** | Thao tác thật | Có |
| `19b_them_phep_nghi_ca_ngay.png` | Hộp Thêm phép mở từ mục vắng: điền sẵn **Nghỉ cả ngày** và ngày, **chưa bấm Lưu** | Thao tác thật | Có |
| `20_bang_cong_thang.png` | Tháng 10/2026 | Chụp giao diện | Có |
| `21_file_excel.png`, `21_file_excel_chi_tiet.png` | Hai sheet `Bang cong`, `Chi tiet` | **Dựng lại** từ tệp thật `21_file_excel.xlsx`: đọc giá trị và màu ô bằng openpyxl, hiện bằng HTML. Excel trên máy chưa kích hoạt (cửa sổ báo "Product Activation Failed", thử ngày 02/11/2026) nên không dùng ảnh cửa sổ Excel. Ảnh có dòng ghi rõ điều này. | Có, không phải cửa sổ Excel |
| `21_file_excel.xlsx` | Tệp thật do nút Xuất Excel trả về | API `/api/bang-cong/thang/excel?thang=2026-10` | Có |
| `22_cau_hinh_ca.png` | Trang Ca làm, ca mặc định | Chụp giao diện | Có |
| `23_cau_hinh_cong.png` | Trang Cấu hình cổng | Chụp giao diện, phần đầu trang | Có |
| `24_csdl_heidisql_1.png` | HeidiSQL 12.8, CSDL demo `test_baocao_demo`, bảng `attendance`: 76 dòng | Người dùng tự chụp toàn màn hình, 1536×864 | Có |
| `24_csdl_heidisql_2.png` | HeidiSQL 12.8, CSDL demo `test_baocao_demo`, bảng `attendance_segments`: 148 dòng | Người dùng tự chụp toàn màn hình, 1536×864 | Có |
| `25_ket_qua_test.png` | Cửa sổ terminal thật: `Ran 350 tests in 29.230s`, `OK` (SQLite) | Chụp riêng cửa sổ, đặt giữa nền tối cho đủ 1920×1080 | Có |

**Lưu ý:** các ảnh khác chụp ngày 02/11/2026, trước khi có loại việc Vắng chưa có phép, nên số trên menu và thẻ `Việc cần xử lý` ở Tổng quan của các ảnh đó chưa tính mục vắng.

## 3. Sáu ảnh lượt kiểm tra gốc

Thư mục `anh/luot_goc/`. JPEG 480×854, đúng ảnh hệ thống lưu cho mỗi lượt, có vẽ vùng, khung người, khung mặt, dòng kết quả. Lấy qua API `/api/luot/{id}/anh` của CSDL demo (không phải `data/anh_luot` thật).

| Tệp | Video | Kết quả hệ thống | Mặt | Ghi chú |
|---|---|---|---|---|
| `luot_01_du_do.jpg` | `du_do_01` | `DAT`, `ghi_vao` | CN001, 0,8877 | Đúng |
| `luot_02_thieu_mu.jpg` | `thieu_mu_01` | `KHONG_DAT`, `thieu_mu` | CN001, 0,8248 | Đúng |
| `luot_03_non_la.jpg` | `non_la_01` | `DAT`, `ghi_vao` | CN002, 0,6802 | **Hệ thống sai**: nón lá bị nhận là mũ bảo hộ. Đúng với kết quả đánh giá |
| `luot_04_mu_luoi_trai.jpg` | `mu_luoi_trai_01` | `KHONG_DAT`, `thieu_mu` | CN001, 0,7965 | Đúng |
| `luot_05_hai_nguoi_truoc_sau.jpg` | `hai_nguoi_dungsau_01` | `NHIEU_NGUOI`, lý do `nhieu_mat`, tỷ lệ khung nhiều mặt 100% | CN001, 0,8330 | Đúng, nhờ luật đếm mặt |
| `luot_06_nguoi_la.jpg` | `ao_cam_01` | `DAT`, `khong_ghi` | `KHONG_NHAN_RA`, 0,2071 | Người B lúc chưa đăng ký |

## 4. Tệp kết quả gốc đi kèm

| Thư mục | Nội dung |
|---|---|
| `ket_qua_goc/` | `tom_tat.md`, `ket_qua.csv` của các lần đánh giá; tài liệu đánh giá và train model; đầu ra đầy đủ của test và kịch bản; sự kiện cổng khi chụp ảnh |
| `cong_cu/` | Script tạo dữ liệu demo, chụp ảnh, dựng ảnh Excel, thống kê lượt thật |
