# Kiểm thử

Mục 1 đến 6 là kết quả ngày 02 và 03/11/2026, giai đoạn TTTN (350 test). **Kết quả hiện nay, sau DA6, ở mục 7.**

## 1. Dòng tổng kết

Lệnh: `.venv\Scripts\python.exe -m unittest discover -s tests -v` (kèm `TEST_DATABASE_URL` khi chạy trên MariaDB). Dán nguyên từ đầu ra.

| CSDL | Ngày chạy | Dòng tổng kết | Kết quả |
|---|---|---|---|
| SQLite (mặc định của bộ test) | 2026-11-02 23:56:56 | `Ran 350 tests in 25.316s` | `OK` |
| MariaDB 12.2.2, CSDL riêng `test_safegate` | 2026-11-02 23:57:25 | `Ran 350 tests in 105.840s` | `OK` |
| Giao diện (Playwright 1.64.1) | 2026-11-03, máy chủ demo cổng 8013 | `1 passed (11.7s)` | `ok 1 tests\giao_dien.spec.js:34:1 › đăng nhập, mở từng trang, không lỗi (9.9s)` |

Ảnh cửa sổ terminal `anh/25_ket_qua_test.png` là một lần chạy riêng trên SQLite: `Ran 350 tests in 29.230s`, `OK`. Thời gian mỗi lần chạy khác nhau tuỳ tải của máy.
Trong 350 test có 6 test của công cụ đo `scripts/do_truc_tiep.py` và 20 test của loại việc Vắng chưa có phép (`tests/test_vang_chua_phep.py`). Trước khi thêm loại việc này là 330 test.
Đầu ra đầy đủ từng test: `ket_qua_goc/test_sqlite.txt`, `ket_qua_goc/test_mariadb.txt`. Không có test nào `FAIL`, `ERROR` hay `skipped`.

**Giới hạn lúc đó:** test giao diện mới có 1 kịch bản: đăng nhập, mở từng trang, kiểm tra có dữ liệu thật, không lỗi JavaScript, không còn emoji hay mã kỹ thuật trên giao diện. Thao tác chi tiết không có test Playwright; luồng Vắng chưa có phép được kiểm tra một lần trên trình duyệt thật, xem mục 6. Phần lớn test AI dùng box và vector giả, trừ `FaceDetectorRealTest` và `YoloDetectorTest`.

## 2. Số test theo nhóm

| Nhóm | Số test | Lớp test |
|---|---|---|
| Bảo hộ | 62 | `test_check.CheckTest` (9), `test_checkpoint.DauRaVaLoiTest` (7), `test_checkpoint.KetQuaTest` (10), `test_checkpoint.NguongVaBienTest` (8), `test_checkpoint.VungVaGanPPETest` (6), `test_compliance.AssignPPETest` (10), `test_detector.YoloDetectorTest` (2), `test_postprocess.GroupBoxTest` (4), `test_postprocess.SuppressContainedTest` (6) |
| Khuôn mặt | 44 | `test_camera_cong.RongMatTest` (1), `test_cham_cong.DangKyMatTest` (6), `test_face.CountFacesTest` (7), `test_face.EnrollTest` (2), `test_face.FaceDetectorRealTest` (3), `test_face.MainFaceTest` (6), `test_face.MatchTest` (7), `test_face.VectorTest` (4), `test_gate.CombineTest` (4), `test_gate.GateRoundTest` (4) |
| Máy trạng thái, vòng lặp cổng | 9 | `test_cham_cong_v2.ThoiDiemLuotT23Test` (2), `test_gate.GateWorkerTest` (1), `test_gate.StateTest` (6) |
| Chấm công | 55 | `test_cham_cong.BaoCaoTest` (2), `test_cham_cong.ChamThuCongTest` (5), `test_cham_cong.CongNhanTest` (1), `test_cham_cong.GioNghiTest` (4), `test_cham_cong.KhongGhiCongTest` (5), `test_cham_cong.ThongBaoTest` (2), `test_cham_cong.VaoRaTest` (9), `test_cham_cong_v2.BaoCaoV2Test` (2), `test_cham_cong_v2.ChamTayV2Test` (6), `test_cham_cong_v2.DongThoiT22Test` (2), `test_cham_cong_v2.ThieuGioRaV2Test` (3), `test_cham_cong_v2.VaoRaV2Test` (14) |
| Phép | 13 | `test_cham_cong_v2.PhepTest` (13) |
| Vắng chưa có phép | 20 | `test_vang_chua_phep.ApiVangTest` (4), `test_vang_chua_phep.VangChuaPhepTest` (16) |
| API và web | 34 | `test_app.AuthTest` (3), `test_app.CheckApiTest` (2), `test_app.GateInAppTest` (3), `test_app.RealtimeTest` (2), `test_app.WorkerApiTest` (3), `test_camera_cong.GateConfigApiTest` (3), `test_camera_cong.ShutdownTest` (1), `test_cham_cong_v2.ApiV2Test` (3), `test_frontend.FrontendTest` (3), `test_frontend.LuotTheoGioTest` (1), `test_frontend.WebConfigTest` (1), `test_pages.PagesTest` (4), `test_pages.UiApiTest` (5) |
| Camera, vùng kiểm tra | 44 | `test_camera.CameraReaderTest` (11), `test_camera.ParseSourceTest` (3), `test_camera.RotateFrameTest` (4), `test_camera_cong.GateCameraTest` (3), `test_camera_cong.OpenUrlTest` (2), `test_zone.ChooseRotateTest` (4), `test_zone.GateZoneFileTest` (9), `test_zone.ZoneTest` (4), `test_zone.ZoneToPixelsTest` (4) |
| Đánh giá trên video | 43 | `test_evaluation.AnswerFileTest` (10), `test_evaluation.FaceEvalTest` (5), `test_evaluation.GuessAnswerTest` (8), `test_evaluation.MeasureFpsTest` (1), `test_evaluation.MetricsTest` (6), `test_evaluation.NguoiColumnTest` (3), `test_evaluation.ReadSampledFramesTest` (4), `test_evaluation.ReportTest` (2), `test_evaluation.SamplingTest` (4) |
| Cấu hình và công cụ | 26 | `test_config.FindClassIdsTest` (3), `test_config.LoadSettingsTest` (4), `test_config.RulesFromConfigTest` (2), `test_demo.DemoTest` (5), `test_do_truc_tiep.AnNguonTest` (3), `test_do_truc_tiep.CpuTest` (1), `test_do_truc_tiep.ThongKeTest` (2), `test_run_checkpoint.ToJsonTest` (4), `test_seed.SeedTest` (2) |
| **Tổng unittest** | **350** | |
| Giao diện (Playwright) | 1 | `frontend/tests/giao_dien.spec.js` |

## 3. Số test theo tệp

| Tệp | Số test |
|---|---|
| `tests/test_app.py` | 13 |
| `tests/test_camera.py` | 18 |
| `tests/test_camera_cong.py` | 10 |
| `tests/test_cham_cong.py` | 34 |
| `tests/test_cham_cong_v2.py` | 45 |
| `tests/test_check.py` | 9 |
| `tests/test_checkpoint.py` | 31 |
| `tests/test_compliance.py` | 10 |
| `tests/test_config.py` | 9 |
| `tests/test_demo.py` | 5 |
| `tests/test_detector.py` | 2 |
| `tests/test_do_truc_tiep.py` | 6 |
| `tests/test_evaluation.py` | 43 |
| `tests/test_face.py` | 29 |
| `tests/test_frontend.py` | 5 |
| `tests/test_gate.py` | 15 |
| `tests/test_pages.py` | 9 |
| `tests/test_postprocess.py` | 10 |
| `tests/test_run_checkpoint.py` | 4 |
| `tests/test_seed.py` | 2 |
| `tests/test_vang_chua_phep.py` | 20 |
| `tests/test_zone.py` | 21 |
| **Tổng** | **350** |

## 4. Test case tiêu biểu

73 dòng. Kết quả thực tế đọc từ đầu ra `unittest -v` ngày 2026-11-02: **Đạt** = test báo `ok` trên cả SQLite và MariaDB, tức các giá trị ở cột mong đợi đã được so khớp bằng `assertEqual` trong test và đúng. T1–T25 là nghiệm thu chấm công v2, P1–P9 là phép, V1–V12 là Vắng chưa có phép. Ca mẫu trong test: 07:00–17:00, nghỉ 11:30–12:30, ân hạn 5, cho vào sớm 60, chống trùng 10 phút.

| Mã | Tình huống | Kết quả mong đợi | Thực tế | Test |
|---|---|---|---|---|
| T1 | Vào 06:55 đạt, ra 17:00 | 1 phiên; muộn 0, về sớm 0, làm 540 phút, `du_cong`, ngày công 1 | Đạt | `test_t1_vao_som_ra_dung_gio` |
| T2 | Vào 07:04 (trong ân hạn 5 phút), ra 17:00 | Muộn 0, làm 536 phút, `du_cong` | Đạt | `test_t2_trong_an_han` |
| T3 | Vào 07:05:59, ra 17:00 | Muộn 6 phút (làm tròn lên), `di_muon` | Đạt | `test_t3_qua_an_han_1_giay_lam_tron_len` |
| T3b | Vào đúng 07:05:00 | Muộn 0 | Đạt | `test_t3b_dung_bien_an_han_khong_muon` |
| T4 | Vào 07:06 | Muộn 6 phút | Đạt | `test_t4_muon_6_phut` |
| T5 | 07:02 thiếu mũ, 07:10 đạt | Giờ vào là lượt đạt 07:10, muộn 10 phút | Đạt | `test_t5_khong_dat_roi_dat` |
| T6 | Quét 05:30, rồi đúng 06:00:00 | 05:30: `khong_ghi`, `ngoai_gio_vao`, vàng, "Chưa đến giờ vào ca (từ 06:00)", không tạo dòng công. 06:00:00: `ghi_vao` | Đạt | `test_t6_ngoai_cua_so_vao` |
| T7 | Vào 07:00, ra 16:30 | Về sớm 30, làm 510, `ve_som` | Đạt | `test_t7_ve_som` |
| T8 | Vào 07:00, ra 19:30 | Làm 540 (ngoài giờ ca không tính) | Đạt | `test_t8_o_lai_muon_khong_tinh_ngoai_gio_ca` |
| T9 | 07:00, ra 11:30, vào 12:30, ra 17:00 | 2 phiên, lượt 12:30 là vào lại, làm 540, ra ngoài 0 | Đạt | `test_t9_ra_an_trua_dung_gio_nghi` |
| T10 | 07:00, ra 11:30, vào 14:00, ra 17:00 | Làm 450, ra ngoài 90, 1 lần | Đạt | `test_t10_nghi_trua_qua_gio` |
| T11 | 07:00, ra 07:30, vào 08:00, ra 17:00 | Làm 510, ra ngoài 30 | Đạt | `test_t11_ra_ngoai_buoi_sang` |
| T12 | Vào 07:00, quét 07:04, quét 07:11 | 07:04 `bo_qua_trung`; 07:11 `ghi_ra` | Đạt | `test_t12_chong_trung_sau_luot_vao` |
| T13 | Ra 17:00, quét 17:01, quét 17:20 | 17:01 `bo_qua_trung`, "Nguyễn Văn An: đã ghi giờ ra 17:00, không ghi lặp". 17:20 `khong_ghi`, "Đã hết giờ vào ca hôm nay". Giữ giờ ra 17:00 | Đạt | `test_t13_chong_trung_sau_luot_ra_va_het_gio_vao` |
| T14 | Vào 07:00, không ra; tác vụ nền lúc 21:00:00 và 21:00:01; hôm sau nhập giờ ra | 21:00:00 chưa đánh dấu; 21:00:01 đánh dấu 1 phiên, lưu CSDL, làm 0, ngày công 0, vào Việc cần xử lý. Hôm sau vào bình thường. Nhập giờ ra 17:00: `du_cong`, làm 540, 1 dòng nhật ký `sua_ra` | Đạt | `test_t14_thieu_gio_ra_luu_va_xu_ly` |
| T15 | Quét 22:00, 23:50, 00:20 | `khong_ghi`, không tạo dòng công nào | Đạt | `test_t15_ngoai_gio_khong_tao_dong` |
| T16 | Người lạ; nhiều người; người đang có mặt ra với `KHONG_CO_NGUOI` hoặc đã tháo mũ | Người lạ và nhiều người `khong_ghi`. Lượt ra vẫn `ghi_ra`, xanh, không xét bảo hộ | Đạt | `test_t16_cac_truong_hop_khong_ghi_va_ghi_ra` |
| T17 | Chấm tay phiên mở 07:00, 17:00 quét ở cổng | Lượt là `ghi_ra`, phiên đóng với `nguon_ra = tu_dong`, có nhật ký `them_phien`, `co_sua_tay` đúng | Đạt | `test_t17_them_phien_mo_roi_quet_ra` |
| T18 | Giờ chưa tới, ra = vào, chồng lấn, lý do rỗng, thêm phiên mở thứ 2, ngoài thời gian làm việc | Cả 6 trường hợp báo `ChamCongError`, không ghi nhật ký, phiên giữ nguyên | Đạt | `test_t18_cac_truong_hop_bi_tu_choi` |
| T19 | Vào 07:00, sửa giờ vào thành 06:50 có lý do | Nhật ký `sua_vao` 07:00:00 → 06:50:00, đúng người và lý do; lượt tự động sau đó không ghi đè thông tin sửa tay | Đạt | `test_t19_sua_gio_vao_co_nhat_ky` |
| T20 | Đang có mặt thì cho nghỉ việc lúc 10:00 | Phiên đóng 10:00, làm 180 phút, nhật ký `dong_khi_nghi_viec`, cổng không còn nhận ra, không vào Việc cần xử lý. Đi làm lại: `ngay_vao_lam` mới, xoá đồng ý | Đạt | `test_t20_nghi_viec_khi_dang_co_mat` |
| T21 | Công nhân có 3 mẫu nhưng chưa đồng ý | `KHONG_NHAN_RA` | Đạt | `test_t21_chua_dong_y_khong_so_khop` |
| T22 | 2 lượt cách 0,5 giây trên 2 luồng, lặp 5 lần | 1 `ghi_vao` + 1 `bo_qua_trung`, 1 dòng công, chỉ 1 phiên mở | Đạt | `test_t22_hai_luot_song_song` |
| T22b | Như T22 nhưng bỏ khoá trong tiến trình, chỉ còn khoá CSDL | Như T22 | Đạt | `test_t22b_chi_con_khoa_csdl` |
| T23a | `GateWorker` chạy một lượt | `bat_dau_luc` sớm hơn lúc có kết quả, ít nhất 0,25 giây | Đạt | `test_t23_worker_ghi_luc_bat_dau_luot` |
| T23b | `GateService._on_result` nhận kết quả | Thời điểm lượt = `bat_dau_luc` | Đạt | `test_t23_gate_service_dung_luc_bat_dau` |
| T24 | Không đạt lúc vào, người lạ không đạt, ra đã tháo mũ | Tổng quan: `luot_khong_dat` 1, `luot_dat` 1, `ty_le_dat` 0,5 | Đạt | `test_t24_luot_khong_dat_chi_tinh_man_hinh_do` |
| T25 | Công nhân vào làm 10/10, có công 12/10 | Đúng trạng thái từng ngày; 1 ngày công, 15 ngày vắng, 540 phút; tiêu đề Excel đúng | Đạt | `test_t25_trang_thai_tung_ngay_trong_thang` |
| P1 | Phép về sớm từ 15:00, ra 15:02 | "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 15:02 (về sớm có phép)", `ve_som_co_phep`, về sớm 118, làm 420, công quy đổi 0,78, không vào Việc cần xử lý | Đạt | `test_p1_ve_som_co_phep` |
| P2 | Phép từ 15:00, ra 13:00 | `ve_som`, vào Việc cần xử lý | Đạt | `test_p2_ve_som_qua_muc_phep` |
| P3 | Ra 16:30 không phép, sau đó thêm phép | Trước: dòng phụ "Về sớm chưa có phép, vui lòng báo tổ trưởng", vào Việc cần xử lý. Sau: `ve_som_co_phep`, rời danh sách, có nhật ký `them_phep` | Đạt | `test_p3_them_phep_sau` |
| P4 | Ra 16:50 không phép | Không có dòng phụ, `ve_som`, không vào Việc cần xử lý | Đạt | `test_p4_ve_som_duoi_nguong` |
| P5 | Phép ra ngoài 09:00–11:00, ra và vào đúng giờ | Làm 420, công tác 120, ra ngoài 0, công quy đổi 1,00, `du_cong` | Đạt | `test_p5_ra_ngoai_cong_viec_tinh_cong` |
| P6 | Phép nghỉ cả ngày 28/10 | `nghi_phep`, ngày công 0, bảng tháng đếm 1 ngày nghỉ phép | Đạt | `test_p6_nghi_ca_ngay` |
| P7 | Phép đến 09:00, vào 08:50 | `di_muon_co_phep`, muộn 110, không vào Việc cần xử lý | Đạt | `test_p7_di_muon_co_phep` |
| P8 | Phép về sớm 15:00 có tính công; An ra 15:00, Bình ra 14:50 | An: 420 + 120 phép tính công, công quy đổi 1,00. Bình: 410 + 120, 0,98 | Đạt | `test_p8_ve_som_co_phep_tinh_cong` |
| P9 | Phép đến 09:00 có tính công; An vào 08:50:30, Bình vào 09:10 | An: phiên còn mở thì 0; đóng: 429 + 111, 1,00. Bình: 410 + 120, 0,98 | Đạt | `test_p9_di_muon_co_phep_tinh_cong` |
| V1 | Có công 12/10, không có gì 13/10, hôm nay 14/10 | 13/10 có mục `vang_khong_phep`, mô tả `Vắng cả ngày, chưa có phép`; 12/10 không | Đạt | `test_v1_co_cong_ngay_truoc_vang_ngay_sau` |
| V2 | 11/10 là Chủ nhật, không đi làm | Không có mục, `nghi_tuan` | Đạt | `test_v2_chu_nhat_khong_co_muc` |
| V3 | 13/10 có phép nghỉ cả ngày | Không có mục, `nghi_phep` | Đạt | `test_v3_co_phep_nghi_ca_ngay_khong_co_muc` |
| V4 | Ngày trước `ngay_vao_lam` và sau `ngay_nghi_viec` | Không có mục, `ngoai_thoi_gian_lam_viec` | Đạt | `test_v4_ngoai_thoi_gian_lam_viec_khong_co_muc` |
| V5 | Hôm nay chưa có phiên | Không có mục, `chua_vao` | Đạt | `test_v5_hom_nay_chua_co_phien_khong_co_muc` |
| V6 | Xác nhận không phép cho 13/10 | Rời danh sách; vẫn `vang`, ngày công 0; bảng tháng đếm 1 ngày vắng; đúng 1 dòng nhật ký `xac_nhan_vang`; không tạo dòng `attendance` | Đạt | `test_v6_xac_nhan_roi_danh_sach_van_la_vang` |
| V7 | Xác nhận lần hai, ngày không phải vắng, ngày ngoài cửa sổ | Từ chối bằng câu tiếng Việt, không ghi nhật ký | Đạt | `test_v7_cac_truong_hop_tu_choi_khong_ghi_nhat_ky` |
| V7b | Các trường hợp trên, gọi qua API | Lỗi 400, đúng câu tiếng Việt | Đạt | `test_v7_api_tu_choi_400_bang_tieng_viet` |
| V8 | Thêm phiên thủ công 07:00–17:00 cho 13/10 | Rời danh sách, `du_cong` | Đạt | `test_v8_them_phien_thu_cong_roi_danh_sach` |
| V9 | Thêm rồi huỷ phép nghỉ cả ngày, chưa xác nhận | Mục hiện lại | Đạt | `test_v9_huy_phep_chua_xac_nhan_muc_hien_lai` |
| V9b | Đã xác nhận, thêm rồi huỷ phép nghỉ cả ngày | Mục không hiện lại | Đạt | `test_v9_huy_phep_da_xac_nhan_khong_hien_lai` |
| V10 | Hôm nay 16/10, xét 15/09 và 14/09 | 15/09 có mục; 14/09 cũ hơn 31 ngày nên không có, vẫn là `vang` trong bảng công | Đạt | `test_v10_ngay_cu_hon_cua_so_khong_co_muc` |
| V11 | Gọi API kiểu cũ `{attendance_id}` | Hoạt động như trước, nhật ký `xac_nhan_khong_phep` | Đạt | `test_v11_xac_nhan_kieu_cu_theo_attendance_id` |
| V12 | 20 công nhân × 31 ngày | Số truy vấn bằng với 2 công nhân × 7 ngày, tối đa 15 | Đạt | `test_v12_so_truy_van_khong_tang_theo_cong_nhan_va_ngay` |
| BH1 | Đủ mũ và áo các khung | `DAT` | Đạt | `test_dat` |
| BH2 | Có áo, không mũ | `KHONG_DAT`, `thieu_mu` | Đạt | `test_khong_dat_thieu_mu` |
| BH3 | Hai người trong vùng | `NHIEU_NGUOI` | Đạt | `test_nhieu_nguoi` |
| BH4 | Tỷ lệ thấy đồ nằm giữa hai ngưỡng | `KHONG_XAC_DINH` | Đạt | `test_khong_xac_dinh_ty_le_nam_giua` |
| BH5 | Mất mũ ở một khung | Vẫn `DAT` nhờ bỏ phiếu nhiều khung | Đạt | `test_mat_mu_mot_khung_van_dat` |
| BH6 | Mũ thuộc người đứng ngoài vùng | Không tính cho người trong vùng | Đạt | `test_mu_cua_nguoi_ngoai_vung_khong_tinh_cho_nguoi_trong_vung` |
| KM1 | Một mặt ở ngực, một mặt ở đầu | Chọn mặt ở vùng đầu | Đạt | `test_mat_trong_vung_dau_cua_nguoi_trong_vung` |
| KM2 | Chỉ có mặt ở ngực (giơ ảnh) | Không có mặt chính | Đạt | `test_loai_mat_ngoai_vung_dau` |
| KM3 | Người xếp hàng xa, mặt nhỏ | Không tính vào số mặt | Đạt | `test_nguoi_xep_hang_xa_khong_tinh` |
| KM4 | Vector giống hệt mẫu A | Nhận ra A, điểm 1,0 | Đạt | `test_nhan_ra` |
| KM5 | Cosine với A khoảng 0,29, ngưỡng 0,4 | Không nhận ra, vẫn ghi A là người gần nhất | Đạt | `test_duoi_nguong_khong_nhan_ra` |
| KM6 | Giống A và B gần bằng nhau | Không nhận ra (khoảng cách < 0,05) | Đạt | `test_hai_nguoi_qua_sat_nhau_khong_nhan_ra` |
| KM7 | Chạy mô hình thật trên hai khung cùng người | Hai vector giống nhau | Đạt | `test_cung_nguoi_hai_khung_giong_nhau` |
| KM8 | YOLO thấy 1 người, YuNet thấy 2 mặt | `NHIEU_NGUOI`, lý do `nhieu_mat` | Đạt | `test_nguoi_dung_sau_bi_che_than_van_bat_duoc` |
| TT1 | Mặt ở 3 khung liên tiếp | Khung thứ 3 mới sang `KIEM_TRA` | Đạt | `test_du_3_khung_lien_tiep_moi_bat_dau` |
| TT2 | Đã ghi công, người đứng thêm 6 giây rồi rời đi | Không có lượt mới khi người còn đứng; vùng trống 1 giây thì về `CHO` | Đạt | `test_da_ghi_cong_cho_nguoi_roi_di` |
| TT3 | Chưa ghi công, người đứng yên | Sau 4 giây về `CHO`, kiểm tra lại không cần rời đi | Đạt | `test_chua_ghi_cong_kiem_tra_lai_tai_cho_sau_cooldown` |
| DK1 | Thêm mẫu khi chưa đồng ý | Bị từ chối | Đạt | `test_chua_dong_y_khong_them_duoc_mau` |
| DK2 | Cho nghỉ việc | Không nhận diện nữa, mẫu bị xoá | Đạt | `test_nghi_viec_khong_nhan_dien_va_xoa_mau` |
| DK3 | Đọc sự kiện và lịch sử lượt | Không chứa vector khuôn mặt | Đạt | `test_su_kien_va_lich_su_khong_chua_vector` |
| API1 | Gọi API khi chưa đăng nhập | Bị chặn | Đạt | `test_chua_dang_nhap_bi_chan` |
| API2 | Luồng nền phát sự kiện | WebSocket nhận được | Đạt | `test_websocket_nhan_su_kien_tu_thread_khac` |

## 5. Kết quả `scripts/kich_ban_cham_cong.py`

- **Lệnh:** `.venv\Scripts\python.exe scripts\kich_ban_cham_cong.py`
- **Ngày chạy:** 2026-11-03.
- **Từ 23/12/2026 (DA1) lệnh này dừng vì lỗi khi chạy riêng, đã sửa ngày 02/01/2027:** kịch bản dùng vector giả 128 số của SFace, còn mặc định đã đổi sang `w600k_r50` 512 số, nên nay kịch bản tự đặt SFace. Ứng dụng không bị ảnh hưởng. Chạy lại đủ 36 kịch bản, chỉ khác tệp kết quả đầy đủ ở hai chỗ: các lượt ghi giờ vào có thêm câu "Hồ sơ an toàn chưa đủ, mời gặp cán bộ" (có từ DA3), và số lần thắng của luồng A và B trong kịch bản 23.
- **Cách chạy:** gọi đúng hàm nghiệp vụ với lượt giả và thời điểm giả lập, mỗi kịch bản một CSDL SQLite trong bộ nhớ, không đụng CSDL thật.
- **Kết quả đầy đủ:** `ket_qua_goc/kich_ban_cham_cong_ket_qua.txt` (36 kịch bản, 545 dòng). Trong phụ lục của `LOGIC_CHAM_CONG.md`, kịch bản 1–35 là bản chạy ngày 31/10, kịch bản 36 chạy ngày 03/11.
- **Tham số:** kịch bản 1–35 đặt `vang_xet_toi_da_ngay = 0` để danh sách chỉ hiện việc của ngày đang minh hoạ; kịch bản 36 dùng giá trị của `settings.yaml`.
- **So với phụ lục:** kịch bản 1–35 giống hệt, trừ số lần thắng của luồng A và B trong kịch bản 23 (2 luồng song song, ngẫu nhiên theo thiết kế; lần này A `bo_qua_trung` 6 lần, phụ lục ghi 2 lần). Cả hai lần đều 1 dòng công, 1 phiên.

| # | Kịch bản |
|---|---|
| 1 | Vào 06:55 đạt, ra 17:00 (T1) |
| 2 | Vào 07:04 (trong ân hạn), ra 17:00 (T2) — thêm: người thứ hai vào 07:05:59 (T3) |
| 3 | Vào 07:06, ra 17:00 (T4) |
| 4 | 07:02 không đạt (thiếu mũ), 07:10 đạt, ra 17:00 (T5) |
| 5 | Vào 05:30 (sớm hơn cửa sổ cho vào sớm), ra 17:00 (T6) |
| 6 | Vào 06:10 (trong cửa sổ cho vào sớm), ra 17:00 |
| 7 | Vào 07:00, ra 16:30 (về sớm) (T7) |
| 8 | Vào 07:00, ra 19:30 (ở lại muộn, không có ca tăng ca) (T8) |
| 9 | Vào 07:00, ra 11:30, vào lại 12:30 (đạt), ra 17:00 (T9) |
| 10 | Như #9 nhưng vào lại 12:30 KHÔNG ĐẠT, 12:35 đạt |
| 11 | Vào 07:00, quét lại 07:01, quét 07:04 |
| 12 | Vào 07:00, không quét ra; tác vụ nền lúc 20:00, 21:00, 21:00:01, 21:30, sáng hôm sau; hôm sau vào 07:00 |
| 13 | Vào 22:00, ra 23:30 (ngoài khung ca) (T15) |
| 14 | Vào 07:00, ra 07:30, vào 08:00, ra 17:00 (T11) |
| 15 | Người lạ (không nhận ra) đạt bảo hộ (T16) |
| 16 | Nhận ra đúng người nhưng NHIEU_NGUOI, rồi KHONG_XAC_DINH (T16) |
| 17 | Lượt ra với kết quả KHONG_CO_NGUOI (T16) |
| 18 | Chấm tay giờ vào 07:00 khi chưa có bản ghi, sau đó quét tự động ra 17:00 (T17) |
| 19 | Đã quét vào 07:00, chấm tay sửa giờ vào 06:50; rồi sửa giờ ra trước giờ vào / bằng giờ vào (T18, T19) |
| 20 | Cho nghỉ việc lúc 10:00 khi đang có mặt, rồi quét ra 17:00 (T20) |
| 21 | Quét vào ngày Chủ nhật và ngày 02/09 (Quốc khánh) |
| 22 | Vào 23:50, ra 00:20 hôm sau (qua nửa đêm) (T15) |
| 23 | Hai lượt của cùng một người cách nhau 0,5 giây, gọi song song từ 2 thread (T22) |
| 24 | Chấm tay giờ ra 17:00 lúc 09:00 cùng ngày (T18) |
| 25 | Chấm tay giờ ra 16:30, sau đó công nhân đi ngang camera 16:35 và 16:40 |
| 26 | Ra 17:00 rồi 17:01 quay lại đứng trước camera |
| 27 | Sửa giờ bắt đầu ca giữa ngày (07:00 → 07:30) |
| 28 | Báo cáo: tổng quan, Việc cần xử lý, bảng công tháng, Excel trên 3 ngày dữ liệu (T24, T25) |
| 29 | Ra ăn trưa 11:30, 14:00 mới vào lại (T10) |
| 30 | (v2) Vào 07:00, quét lại 07:04 và 07:11 (T12) |
| 31 | (v2) Ra 17:00, quét lại 17:01 và 17:20 (T13) |
| 32 | (v2) Thiếu giờ ra được lưu, hôm sau cán bộ sửa (T14) |
| 33 | (v2) Phép về sớm có trước / thêm sau (P1, P3) |
| 34 | (v2) Phép ra ngoài công việc 09:00–11:00 tính công (P5) |
| 35 | Phép về sớm / đi muộn có tính công và không tính công (P8, P9) |
| 36 | Nghỉ không báo 1 ngày → Việc cần xử lý → xác nhận không phép → biến mất, bảng tháng vẫn đếm vắng (V1, V6, V7) |

Kịch bản in 5 ghi chú khi kết quả đáng lưu ý. Đây là hạn chế đã biết, không phải lỗi chạy:

1. 05:30 bị từ chối (chưa đến giờ vào) là đúng, nhưng lượt lúc 17:00 (người đó ra về) lại được ghi là VÀO (17:00 vẫn trong cửa sổ vào) → phiên mới không bao giờ đóng → 'Thiếu giờ ra', ngày công 0, phải chờ cán bộ xử lý.
2. 2 giờ 30 phút ở lại sau 17:00 vẫn không được ghi nhận ở đâu (chưa có tăng ca); chỉ còn giờ ra 19:30.
3. 02/09 (Quốc khánh) vẫn tính như ngày thường: chưa có bảng ngày lễ (Q18, đợt 2). Chủ nhật có cờ 'làm ngày nghỉ'.
4. Giờ ra chấm tay 16:30 được giữ (không bị xoá như trước), nhưng lượt đi ngang camera lúc 16:40 (đủ 10 phút, còn trong cửa sổ vào) mở 1 phiên mới → ngày thành 'Thiếu giờ ra', ngày công 0 cho tới khi cán bộ huỷ phiên đó.
5. Quét lại lúc 07:11 (đã quá 10 phút) là RA (đúng quy tắc). Ngày đó 'Về sớm' vẫn được tính ngày công = 1 dù chỉ làm 11 phút (Q10); công quy đổi 0.02 phản ánh đúng hơn. Có trong Việc cần xử lý sau khi hết ca.

## 6. Thời gian chạy `GET /api/viec-can-xu-ly`

API này được gọi ở mọi trang (số trên menu), nên phải nhanh. Đo sau khi có loại việc Vắng chưa có phép.

| Dữ liệu | CSDL | Cách đo | Số mục | Số truy vấn | Trung vị | Nhỏ nhất | Lớn nhất |
|---|---|---|---|---|---|---|---|
| Demo `test_baocao_demo`: 3 công nhân, 76 dòng công | MariaDB | 30 lần gọi HTTP qua máy chủ demo cổng 8013, có cổng đang chạy | 12 | không đếm | 50,2 ms | 36,3 ms | 204,1 ms |
| Giả lập 20 công nhân × 31 ngày, 260 dòng công | SQLite trong bộ nhớ | 20 lần gọi trực tiếp hàm `viec_can_xu_ly` | 340 (260 vắng) | 12 | 39,0 ms | 34,2 ms | 113,3 ms |
| Giả lập 20 công nhân × 31 ngày, 260 dòng công | MariaDB `test_safegate` | 20 lần gọi trực tiếp hàm `viec_can_xu_ly` | 340 (260 vắng) | 12 | 56,1 ms | 50,1 ms | 140,3 ms |

- **Ngày đo:** 03/11/2026, máy demo ở `06_THUC_NGHIEM.md`. Lần gọi đầu tiên thường chậm nhất.
- **Công cụ:** `cong_cu/chup_vang.py` (dữ liệu demo), `cong_cu/do_viec.py` (giả lập).
- **Số truy vấn** không tăng theo số công nhân và số ngày (test V12). `selectinload` của SQLAlchemy gộp 500 khoá một lần, nên trên 500 dòng công mỗi 500 dòng thêm một truy vấn nạp phiên.
- **Hai dòng giả lập** không tính thời gian HTTP và đăng nhập, nên không so trực tiếp được với dòng demo.

### Kiểm tra trên trình duyệt thật

Chạy một lần ngày 03/11/2026 bằng `cong_cu/chup_vang.py` trên máy chủ demo cổng 8013, Edge 1920×1080. Tất cả đạt, không lỗi console. Đây không phải test tự động trong bộ `unittest` hay Playwright.

- Ô lọc `Vắng chưa có phép (6)`; lọc xong chỉ còn dòng vắng, đúng mô tả.
- **Thêm phép:** hộp điền sẵn **Nghỉ cả ngày** và đúng ngày; lưu thì dòng biến mất, ngày thành `nghi_phep`; huỷ phép thì mục hiện lại.
- **Xác nhận không phép:** đúng tiêu đề hộp, lý do không bắt buộc; dòng biến mất; số trên menu và thẻ Tổng quan giảm; ngày vẫn `vang`, ngày công 0; có 1 dòng nhật ký.
- **Lỗi từ backend:** ngày vừa được xác nhận ở nơi khác thì trong hộp hiện đúng câu `Ngày {dd/mm/yyyy} đã được xác nhận vắng không phép`.
- **Bảng công tháng:** ô ngày đã xác nhận có chú thích `Đã xác nhận không phép`, cùng lớp màu với ô vắng chưa xác nhận.
- **Mở ngày công:** sang Bảng công ngày đúng ngày, đúng người, dòng mở sẵn; hộp Ngày công có nút **Thêm phiên**.

## 7. Kết quả sau DA6 (02/01/2027)

Lệnh như mục 1. Để chạy nhanh, bộ test Python được chia thành nhiều tiến trình cùng lúc, trên MariaDB mỗi tiến trình một CSDL test riêng, nên không có một dòng `Ran … tests` chung. Số dưới đây là tổng các tiến trình, đầu ra gộp ở `ket_qua_goc/test_da6_20270102.txt`.

| Bộ test | Số test | Bỏ qua | Lỗi |
|---|---|---|---|
| Python, SQLite (mặc định) | 1096 | 21 | 0 |
| Python, MariaDB 12.2, CSDL có chữ `test` trong tên | 1096 | 1 | 0 |
| Giao diện, Playwright 1.64.1 trên Microsoft Edge | 93 | 0 | 0 |

- **Bỏ qua trên SQLite:** các test chỉ chạy được trên MariaDB (hai kết nối thật cùng lúc, khoá dòng, cột vector, cấu trúc bảng). Một test bỏ qua trên MariaDB là test chỉ dành cho SQLite.
- **Không có test nào gọi Zalo thật hay mở camera thật.** Zalo là máy chủ giả trong bộ nhớ; thư viện dùng để gọi Zalo bị chặn ra mạng trong lúc test, kể cả khi `.env` của máy đang bật Zalo.
- **Thử lại chính các test của bước 5:** cố ý làm sai từng chỗ trên bản sao của mã, 42 kiểu ở phần Python và 25 kiểu ở giao diện. Lần đầu có 2 kiểu không test nào bắt được nên đã thêm test; nay cả 67 kiểu đều làm ít nhất một test báo lỗi.

### Test của DA6

| Tệp | Số test | Kiểm tra gì |
|---|---|---|
| `tests/test_zalo.py` | 26 | Gọi Zalo Bot, lỗi nào được thử lại, không lộ token và chat id, `scripts/thu_zalo.py` |
| `tests/test_xu_ly_vi_pham.py` | 30 | Xác minh một hoặc nhiều vi phạm, sửa người, mở lại, ghi bằng tay, hai người bấm cùng lúc, migration 0006 |
| `tests/test_bien_ban.py` | 36 | Lập, sửa, chốt, huỷ biên bản, đếm lần, cấp số, nội dung PDF, bản đã ký, quyền |
| `tests/test_thong_bao.py` | 38 | Ai nhận thông báo, gộp người chưa rõ tên, chuông, dọn thông báo cũ |
| `tests/test_gui_zalo.py` | 28 | Hàng chờ gửi Zalo, thử lại, quá hạn, khởi động lại, không làm chậm phần khác |
| `tests/test_bieu_do_vi_pham.py` | 12 | Số liệu biểu đồ 7 ngày, lần thứ mấy, danh sách vi phạm của một người |
| `tests/test_du_lieu_demo.py` | 16 | Máy chủ demo, dữ liệu demo, chặn CSDL thật |

| Tệp Playwright | Số bài | Kiểm tra gì |
|---|---|---|
| `xu_ly_vi_pham.spec.js` | 17 | Xác minh, chọn nhiều, sửa người, ghi vi phạm bằng tay |
| `bien_ban.spec.js` | 14 | Lập, sửa, chốt, huỷ biên bản, tải bản đã ký, hai người cùng mở |
| `thong_bao.spec.js` | 9 | Chuông, đánh dấu đã đọc, đúng người nhận |
| `bieu_do_vi_pham.spec.js` | 14 | Biểu đồ 7 ngày theo vai trò, tab Vi phạm ở chi tiết công nhân |
| `giam_sat.spec.js` | 28 | Trang Giám sát, danh sách vi phạm, ảnh và clip (DA5) |
| `phan_quyen.spec.js` | 6 | Menu và trang cấm của 6 vai trò (DA2) |
| `ho_so.spec.js` | 4 | Hồ sơ an toàn (DA3) |
| `giao_dien.spec.js` | 1 | Đăng nhập, mở từng trang |

Các trang của DA6 được kiểm tra cả ở cỡ điện thoại (rộng 390 điểm ảnh, biểu đồ, tab Vi phạm và chuông thêm cỡ 360): không tràn ngang.

### Test case tiêu biểu của DA6

| Mã | Tình huống | Kết quả mong đợi | Test |
|---|---|---|---|
| VP1 | Xác minh nhiều vi phạm, trong đó một vi phạm không hợp lệ | Không vi phạm nào bị đổi | `test_tat_ca_hoac_khong_lam_gi` |
| VP2 | Hai người xử lý cùng vi phạm đúng một lúc, lặp 10 lần | Mỗi lần chỉ một người được, người kia được báo vi phạm vừa đổi | `test_bam_cung_luc_chi_mot_nguoi_duoc` |
| VP3 | 9 vi phạm trong một biên bản | Vẫn là lần 1; biên bản sau là lần 2 | `test_chin_vi_pham_mot_bien_ban_la_mot_lan` |
| VP4 | Vi phạm mới xảy ra sau vi phạm của biên bản trước đúng 30 ngày; sau 30 ngày 1 giây | Lần 2; lần 1 | `test_moc_30_ngay` |
| VP5 | Biên bản nháp, biên bản đã huỷ | Không tính vào lần thứ | `test_ban_nhap_ban_huy_khong_tinh` |
| VP6 | Ba biên bản chốt cùng lúc | Ba số liền nhau, không trùng | `test_chot_cung_luc_khong_trung_so` |
| VP7 | Lỗi lúc ghi PDF khi chốt | Bản nháp còn nguyên, chưa mất số | `test_ghi_tep_loi_thi_chua_chot` |
| VP8 | Ảnh gốc hết hạn lưu và bị xoá | Ảnh trong biên bản vẫn còn | `test_anh_con_sau_khi_don_anh_qua_han` |
| VP9 | Người chưa rõ tên vi phạm liên tục | Mỗi camera tối đa một thông báo trong 5 phút | `test_moi_camera_mot_thong_bao_trong_gian_cach` |
| VP10 | Chốt biên bản lần 1, lần 2, lần 3 | Lần 1 không báo; lần 2 báo tổ trưởng; lần 3 báo thêm ban chỉ huy | `test_lan_2_bao_to_truong_tu_lan_3_them_ban_chi_huy` |
| VP11 | Mất mạng lúc gửi Zalo | Gửi lại sau 1, 5, 30, 120 phút; sau 5 lần thì thôi | `test_mat_mang_thu_lai_thua_dan_roi_thoi` |
| VP12 | Zalo báo lỗi | Log và câu lỗi không có token, không có chat id | `test_log_khi_gui_loi_khong_co_token_chat_id` |
| VP13 | Vi phạm lúc 23:59:59 và 00:00 giờ Việt Nam | Vào đúng cột của ngày đó trên biểu đồ | `test_quanh_nua_dem` |
| VP14 | Vi phạm Báo nhầm, Chờ xác minh, lời nhắc chưa chấm công | Không tính vào biểu đồ | `test_chi_tinh_dung_va_tach_ba_loai` |
| VP15 | 6 vai trò hỏi số liệu biểu đồ | Quản trị, ban chỉ huy, giám sát an toàn thấy tất cả; tổ trưởng chỉ thấy tổ mình; nhân sự, bảo vệ bị từ chối | `test_sau_vai_tro` |
| VP16 | Tạo dữ liệu demo khi đang trỏ tới CSDL thật | Bị chặn, không ghi gì | `test_vi_pham_demo_bi_chan_tren_csdl_that` |
| VP17 | Bật máy chủ demo khi `.env` đang bật Zalo và giám sát | Không gửi Zalo, không mở camera, không đụng thư mục thật | `test_khoi_dong` |
