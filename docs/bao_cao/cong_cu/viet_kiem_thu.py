"""Sinh docs/bao_cao/05_KIEM_THU.md tu dau ra THAT cua unittest -v (test_sqlite.txt, test_mariadb.txt), kich_ban.txt, playwright.txt.
Moi dong test case phai tim thay trong ca 2 log, khong thay hoac khong ok thi dung lai (khong tu dien ket qua)."""
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")


def doc_log(name):
    txt = (HERE / f"test_{name}.txt").read_text(encoding="utf-8")
    lines = txt.splitlines()
    kq, truoc = {}, None
    for ln in lines:
        m = re.match(r"^(test_\w+) \((\w+)\.(\w+)\.\w+\)(?: \.\.\. (.+))?$", ln)
        if m:
            truoc = m
            if m.group(4):
                kq[f"{m.group(2)}.{m.group(3)}.{m.group(1)}"] = m.group(4)
        elif truoc is not None and ln.endswith(" ... ok") and not truoc.group(4):
            kq[f"{truoc.group(2)}.{truoc.group(3)}.{truoc.group(1)}"] = "ok"
            truoc = None
    ran = next(ln for ln in reversed(lines) if ln.startswith("Ran "))
    end = lines[-1].strip() or lines[-2].strip()
    bat_dau = re.match(r"# bat dau (.+), exit (\d+)", lines[0])
    return kq, ran, end, bat_dau.group(1), bat_dau.group(2)


sq, sq_ran, sq_end, sq_t, sq_x = doc_log("sqlite")
ma, ma_ran, ma_end, ma_t, ma_x = doc_log("mariadb")
assert len(sq) == 350 and len(ma) == 350, (len(sq), len(ma))
assert set(sq.values()) == {"ok"} and set(ma.values()) == {"ok"}

NHOM = [
    ("Bảo hộ", ["test_checkpoint.", "test_check.", "test_compliance.", "test_postprocess.", "test_detector."]),
    ("Khuôn mặt", ["test_face.", "test_gate.CombineTest", "test_gate.GateRoundTest", "test_camera_cong.RongMatTest", "test_cham_cong.DangKyMatTest"]),
    ("Máy trạng thái, vòng lặp cổng", ["test_gate.StateTest", "test_gate.GateWorkerTest", "test_cham_cong_v2.ThoiDiemLuotT23Test"]),
    ("Chấm công", ["test_cham_cong.VaoRaTest", "test_cham_cong.KhongGhiCongTest", "test_cham_cong.ThongBaoTest", "test_cham_cong.ChamThuCongTest",
                   "test_cham_cong.GioNghiTest", "test_cham_cong.BaoCaoTest", "test_cham_cong.CongNhanTest", "test_cham_cong_v2.VaoRaV2Test",
                   "test_cham_cong_v2.ThieuGioRaV2Test", "test_cham_cong_v2.ChamTayV2Test", "test_cham_cong_v2.DongThoiT22Test", "test_cham_cong_v2.BaoCaoV2Test"]),
    ("Phép", ["test_cham_cong_v2.PhepTest"]),
    ("Vắng chưa có phép", ["test_vang_chua_phep."]),
    ("API và web", ["test_app.", "test_pages.", "test_frontend.", "test_cham_cong_v2.ApiV2Test", "test_camera_cong.GateConfigApiTest", "test_camera_cong.ShutdownTest"]),
    ("Camera, vùng kiểm tra", ["test_camera.", "test_zone.", "test_camera_cong.OpenUrlTest", "test_camera_cong.GateCameraTest"]),
    ("Đánh giá trên video", ["test_evaluation."]),
    ("Cấu hình và công cụ", ["test_config.", "test_demo.", "test_run_checkpoint.", "test_seed.", "test_do_truc_tiep."]),
]


def nhom_cua(t):
    for ten, pre in NHOM:
        if any(t.startswith(p) for p in pre):
            return ten
    raise SystemExit(f"chua phan nhom: {t}")


dem_nhom, dem_tep = Counter(), Counter()
tep_lop = Counter()
for t in sq:
    dem_nhom[nhom_cua(t)] += 1
    mod, lop, _ = t.split(".")
    dem_tep[mod] += 1
    tep_lop[(nhom_cua(t), mod, lop)] += 1
assert sum(dem_nhom.values()) == 350

CA = [  # (ma, test, tinh huong, mong doi)
    ("T1", "test_cham_cong_v2.VaoRaV2Test.test_t1_vao_som_ra_dung_gio", "Vào 06:55 đạt, ra 17:00", "1 phiên; muộn 0, về sớm 0, làm 540 phút, `du_cong`, ngày công 1"),
    ("T2", "test_cham_cong_v2.VaoRaV2Test.test_t2_trong_an_han", "Vào 07:04 (trong ân hạn 5 phút), ra 17:00", "Muộn 0, làm 536 phút, `du_cong`"),
    ("T3", "test_cham_cong_v2.VaoRaV2Test.test_t3_qua_an_han_1_giay_lam_tron_len", "Vào 07:05:59, ra 17:00", "Muộn 6 phút (làm tròn lên), `di_muon`"),
    ("T3b", "test_cham_cong_v2.VaoRaV2Test.test_t3b_dung_bien_an_han_khong_muon", "Vào đúng 07:05:00", "Muộn 0"),
    ("T4", "test_cham_cong_v2.VaoRaV2Test.test_t4_muon_6_phut", "Vào 07:06", "Muộn 6 phút"),
    ("T5", "test_cham_cong_v2.VaoRaV2Test.test_t5_khong_dat_roi_dat", "07:02 thiếu mũ, 07:10 đạt", "Giờ vào là lượt đạt 07:10, muộn 10 phút"),
    ("T6", "test_cham_cong_v2.VaoRaV2Test.test_t6_ngoai_cua_so_vao", "Quét 05:30, rồi đúng 06:00:00", "05:30: `khong_ghi`, `ngoai_gio_vao`, vàng, \"Chưa đến giờ vào ca (từ 06:00)\", không tạo dòng công. 06:00:00: `ghi_vao`"),
    ("T7", "test_cham_cong_v2.VaoRaV2Test.test_t7_ve_som", "Vào 07:00, ra 16:30", "Về sớm 30, làm 510, `ve_som`"),
    ("T8", "test_cham_cong_v2.VaoRaV2Test.test_t8_o_lai_muon_khong_tinh_ngoai_gio_ca", "Vào 07:00, ra 19:30", "Làm 540 (ngoài giờ ca không tính)"),
    ("T9", "test_cham_cong_v2.VaoRaV2Test.test_t9_ra_an_trua_dung_gio_nghi", "07:00, ra 11:30, vào 12:30, ra 17:00", "2 phiên, lượt 12:30 là vào lại, làm 540, ra ngoài 0"),
    ("T10", "test_cham_cong_v2.VaoRaV2Test.test_t10_nghi_trua_qua_gio", "07:00, ra 11:30, vào 14:00, ra 17:00", "Làm 450, ra ngoài 90, 1 lần"),
    ("T11", "test_cham_cong_v2.VaoRaV2Test.test_t11_ra_ngoai_buoi_sang", "07:00, ra 07:30, vào 08:00, ra 17:00", "Làm 510, ra ngoài 30"),
    ("T12", "test_cham_cong_v2.VaoRaV2Test.test_t12_chong_trung_sau_luot_vao", "Vào 07:00, quét 07:04, quét 07:11", "07:04 `bo_qua_trung`; 07:11 `ghi_ra`"),
    ("T13", "test_cham_cong_v2.VaoRaV2Test.test_t13_chong_trung_sau_luot_ra_va_het_gio_vao", "Ra 17:00, quét 17:01, quét 17:20", "17:01 `bo_qua_trung`, \"Nguyễn Văn An: đã ghi giờ ra 17:00, không ghi lặp\". 17:20 `khong_ghi`, \"Đã hết giờ vào ca hôm nay\". Giữ giờ ra 17:00"),
    ("T14", "test_cham_cong_v2.ThieuGioRaV2Test.test_t14_thieu_gio_ra_luu_va_xu_ly", "Vào 07:00, không ra; tác vụ nền lúc 21:00:00 và 21:00:01; hôm sau nhập giờ ra", "21:00:00 chưa đánh dấu; 21:00:01 đánh dấu 1 phiên, lưu CSDL, làm 0, ngày công 0, vào Việc cần xử lý. Hôm sau vào bình thường. Nhập giờ ra 17:00: `du_cong`, làm 540, 1 dòng nhật ký `sua_ra`"),
    ("T15", "test_cham_cong_v2.ThieuGioRaV2Test.test_t15_ngoai_gio_khong_tao_dong", "Quét 22:00, 23:50, 00:20", "`khong_ghi`, không tạo dòng công nào"),
    ("T16", "test_cham_cong_v2.ThieuGioRaV2Test.test_t16_cac_truong_hop_khong_ghi_va_ghi_ra", "Người lạ; nhiều người; người đang có mặt ra với `KHONG_CO_NGUOI` hoặc đã tháo mũ", "Người lạ và nhiều người `khong_ghi`. Lượt ra vẫn `ghi_ra`, xanh, không xét bảo hộ"),
    ("T17", "test_cham_cong_v2.ChamTayV2Test.test_t17_them_phien_mo_roi_quet_ra", "Chấm tay phiên mở 07:00, 17:00 quét ở cổng", "Lượt là `ghi_ra`, phiên đóng với `nguon_ra = tu_dong`, có nhật ký `them_phien`, `co_sua_tay` đúng"),
    ("T18", "test_cham_cong_v2.ChamTayV2Test.test_t18_cac_truong_hop_bi_tu_choi", "Giờ chưa tới, ra = vào, chồng lấn, lý do rỗng, thêm phiên mở thứ 2, ngoài thời gian làm việc", "Cả 6 trường hợp báo `ChamCongError`, không ghi nhật ký, phiên giữ nguyên"),
    ("T19", "test_cham_cong_v2.ChamTayV2Test.test_t19_sua_gio_vao_co_nhat_ky", "Vào 07:00, sửa giờ vào thành 06:50 có lý do", "Nhật ký `sua_vao` 07:00:00 → 06:50:00, đúng người và lý do; lượt tự động sau đó không ghi đè thông tin sửa tay"),
    ("T20", "test_cham_cong_v2.ChamTayV2Test.test_t20_nghi_viec_khi_dang_co_mat", "Đang có mặt thì cho nghỉ việc lúc 10:00", "Phiên đóng 10:00, làm 180 phút, nhật ký `dong_khi_nghi_viec`, cổng không còn nhận ra, không vào Việc cần xử lý. Đi làm lại: `ngay_vao_lam` mới, xoá đồng ý"),
    ("T21", "test_cham_cong_v2.ChamTayV2Test.test_t21_chua_dong_y_khong_so_khop", "Công nhân có 3 mẫu nhưng chưa đồng ý", "`KHONG_NHAN_RA`"),
    ("T22", "test_cham_cong_v2.DongThoiT22Test.test_t22_hai_luot_song_song", "2 lượt cách 0,5 giây trên 2 luồng, lặp 5 lần", "1 `ghi_vao` + 1 `bo_qua_trung`, 1 dòng công, chỉ 1 phiên mở"),
    ("T22b", "test_cham_cong_v2.DongThoiT22Test.test_t22b_chi_con_khoa_csdl", "Như T22 nhưng bỏ khoá trong tiến trình, chỉ còn khoá CSDL", "Như T22"),
    ("T23a", "test_cham_cong_v2.ThoiDiemLuotT23Test.test_t23_worker_ghi_luc_bat_dau_luot", "`GateWorker` chạy một lượt", "`bat_dau_luc` sớm hơn lúc có kết quả, ít nhất 0,25 giây"),
    ("T23b", "test_cham_cong_v2.ThoiDiemLuotT23Test.test_t23_gate_service_dung_luc_bat_dau", "`GateService._on_result` nhận kết quả", "Thời điểm lượt = `bat_dau_luc`"),
    ("T24", "test_cham_cong_v2.BaoCaoV2Test.test_t24_luot_khong_dat_chi_tinh_man_hinh_do", "Không đạt lúc vào, người lạ không đạt, ra đã tháo mũ", "Tổng quan: `luot_khong_dat` 1, `luot_dat` 1, `ty_le_dat` 0,5"),
    ("T25", "test_cham_cong_v2.BaoCaoV2Test.test_t25_trang_thai_tung_ngay_trong_thang", "Công nhân vào làm 10/10, có công 12/10", "Đúng trạng thái từng ngày; 1 ngày công, 15 ngày vắng, 540 phút; tiêu đề Excel đúng"),
    ("P1", "test_cham_cong_v2.PhepTest.test_p1_ve_som_co_phep", "Phép về sớm từ 15:00, ra 15:02", "\"Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 15:02 (về sớm có phép)\", `ve_som_co_phep`, về sớm 118, làm 420, công quy đổi 0,78, không vào Việc cần xử lý"),
    ("P2", "test_cham_cong_v2.PhepTest.test_p2_ve_som_qua_muc_phep", "Phép từ 15:00, ra 13:00", "`ve_som`, vào Việc cần xử lý"),
    ("P3", "test_cham_cong_v2.PhepTest.test_p3_them_phep_sau", "Ra 16:30 không phép, sau đó thêm phép", "Trước: dòng phụ \"Về sớm chưa có phép, vui lòng báo tổ trưởng\", vào Việc cần xử lý. Sau: `ve_som_co_phep`, rời danh sách, có nhật ký `them_phep`"),
    ("P4", "test_cham_cong_v2.PhepTest.test_p4_ve_som_duoi_nguong", "Ra 16:50 không phép", "Không có dòng phụ, `ve_som`, không vào Việc cần xử lý"),
    ("P5", "test_cham_cong_v2.PhepTest.test_p5_ra_ngoai_cong_viec_tinh_cong", "Phép ra ngoài 09:00–11:00, ra và vào đúng giờ", "Làm 420, công tác 120, ra ngoài 0, công quy đổi 1,00, `du_cong`"),
    ("P6", "test_cham_cong_v2.PhepTest.test_p6_nghi_ca_ngay", "Phép nghỉ cả ngày 28/10", "`nghi_phep`, ngày công 0, bảng tháng đếm 1 ngày nghỉ phép"),
    ("P7", "test_cham_cong_v2.PhepTest.test_p7_di_muon_co_phep", "Phép đến 09:00, vào 08:50", "`di_muon_co_phep`, muộn 110, không vào Việc cần xử lý"),
    ("P8", "test_cham_cong_v2.PhepTest.test_p8_ve_som_co_phep_tinh_cong", "Phép về sớm 15:00 có tính công; An ra 15:00, Bình ra 14:50", "An: 420 + 120 phép tính công, công quy đổi 1,00. Bình: 410 + 120, 0,98"),
    ("P9", "test_cham_cong_v2.PhepTest.test_p9_di_muon_co_phep_tinh_cong", "Phép đến 09:00 có tính công; An vào 08:50:30, Bình vào 09:10", "An: phiên còn mở thì 0; đóng: 429 + 111, 1,00. Bình: 410 + 120, 0,98"),
    ("V1", "test_vang_chua_phep.VangChuaPhepTest.test_v1_co_cong_ngay_truoc_vang_ngay_sau", "Có công 12/10, không có gì 13/10, hôm nay 14/10", "13/10 có mục `vang_khong_phep`, mô tả `Vắng cả ngày, chưa có phép`; 12/10 không"),
    ("V2", "test_vang_chua_phep.VangChuaPhepTest.test_v2_chu_nhat_khong_co_muc", "11/10 là Chủ nhật, không đi làm", "Không có mục, `nghi_tuan`"),
    ("V3", "test_vang_chua_phep.VangChuaPhepTest.test_v3_co_phep_nghi_ca_ngay_khong_co_muc", "13/10 có phép nghỉ cả ngày", "Không có mục, `nghi_phep`"),
    ("V4", "test_vang_chua_phep.VangChuaPhepTest.test_v4_ngoai_thoi_gian_lam_viec_khong_co_muc", "Ngày trước `ngay_vao_lam` và sau `ngay_nghi_viec`", "Không có mục, `ngoai_thoi_gian_lam_viec`"),
    ("V5", "test_vang_chua_phep.VangChuaPhepTest.test_v5_hom_nay_chua_co_phien_khong_co_muc", "Hôm nay chưa có phiên", "Không có mục, `chua_vao`"),
    ("V6", "test_vang_chua_phep.VangChuaPhepTest.test_v6_xac_nhan_roi_danh_sach_van_la_vang", "Xác nhận không phép cho 13/10", "Rời danh sách; vẫn `vang`, ngày công 0; bảng tháng đếm 1 ngày vắng; đúng 1 dòng nhật ký `xac_nhan_vang`; không tạo dòng `attendance`"),
    ("V7", "test_vang_chua_phep.VangChuaPhepTest.test_v7_cac_truong_hop_tu_choi_khong_ghi_nhat_ky", "Xác nhận lần hai, ngày không phải vắng, ngày ngoài cửa sổ", "Từ chối bằng câu tiếng Việt, không ghi nhật ký"),
    ("V7b", "test_vang_chua_phep.ApiVangTest.test_v7_api_tu_choi_400_bang_tieng_viet", "Các trường hợp trên, gọi qua API", "Lỗi 400, đúng câu tiếng Việt"),
    ("V8", "test_vang_chua_phep.VangChuaPhepTest.test_v8_them_phien_thu_cong_roi_danh_sach", "Thêm phiên thủ công 07:00–17:00 cho 13/10", "Rời danh sách, `du_cong`"),
    ("V9", "test_vang_chua_phep.VangChuaPhepTest.test_v9_huy_phep_chua_xac_nhan_muc_hien_lai", "Thêm rồi huỷ phép nghỉ cả ngày, chưa xác nhận", "Mục hiện lại"),
    ("V9b", "test_vang_chua_phep.VangChuaPhepTest.test_v9_huy_phep_da_xac_nhan_khong_hien_lai", "Đã xác nhận, thêm rồi huỷ phép nghỉ cả ngày", "Mục không hiện lại"),
    ("V10", "test_vang_chua_phep.VangChuaPhepTest.test_v10_ngay_cu_hon_cua_so_khong_co_muc", "Hôm nay 16/10, xét 15/09 và 14/09", "15/09 có mục; 14/09 cũ hơn 31 ngày nên không có, vẫn là `vang` trong bảng công"),
    ("V11", "test_vang_chua_phep.ApiVangTest.test_v11_xac_nhan_kieu_cu_theo_attendance_id", "Gọi API kiểu cũ `{attendance_id}`", "Hoạt động như trước, nhật ký `xac_nhan_khong_phep`"),
    ("V12", "test_vang_chua_phep.VangChuaPhepTest.test_v12_so_truy_van_khong_tang_theo_cong_nhan_va_ngay", "20 công nhân × 31 ngày", "Số truy vấn bằng với 2 công nhân × 7 ngày, tối đa 15"),
    ("BH1", "test_checkpoint.KetQuaTest.test_dat", "Đủ mũ và áo các khung", "`DAT`"),
    ("BH2", "test_checkpoint.KetQuaTest.test_khong_dat_thieu_mu", "Có áo, không mũ", "`KHONG_DAT`, `thieu_mu`"),
    ("BH3", "test_checkpoint.KetQuaTest.test_nhieu_nguoi", "Hai người trong vùng", "`NHIEU_NGUOI`"),
    ("BH4", "test_checkpoint.KetQuaTest.test_khong_xac_dinh_ty_le_nam_giua", "Tỷ lệ thấy đồ nằm giữa hai ngưỡng", "`KHONG_XAC_DINH`"),
    ("BH5", "test_checkpoint.NguongVaBienTest.test_mat_mu_mot_khung_van_dat", "Mất mũ ở một khung", "Vẫn `DAT` nhờ bỏ phiếu nhiều khung"),
    ("BH6", "test_checkpoint.VungVaGanPPETest.test_mu_cua_nguoi_ngoai_vung_khong_tinh_cho_nguoi_trong_vung", "Mũ thuộc người đứng ngoài vùng", "Không tính cho người trong vùng"),
    ("KM1", "test_face.MainFaceTest.test_mat_trong_vung_dau_cua_nguoi_trong_vung", "Một mặt ở ngực, một mặt ở đầu", "Chọn mặt ở vùng đầu"),
    ("KM2", "test_face.MainFaceTest.test_loai_mat_ngoai_vung_dau", "Chỉ có mặt ở ngực (giơ ảnh)", "Không có mặt chính"),
    ("KM3", "test_face.CountFacesTest.test_nguoi_xep_hang_xa_khong_tinh", "Người xếp hàng xa, mặt nhỏ", "Không tính vào số mặt"),
    ("KM4", "test_face.MatchTest.test_nhan_ra", "Vector giống hệt mẫu A", "Nhận ra A, điểm 1,0"),
    ("KM5", "test_face.MatchTest.test_duoi_nguong_khong_nhan_ra", "Cosine với A khoảng 0,29, ngưỡng 0,4", "Không nhận ra, vẫn ghi A là người gần nhất"),
    ("KM6", "test_face.MatchTest.test_hai_nguoi_qua_sat_nhau_khong_nhan_ra", "Giống A và B gần bằng nhau", "Không nhận ra (khoảng cách < 0,05)"),
    ("KM7", "test_face.FaceDetectorRealTest.test_cung_nguoi_hai_khung_giong_nhau", "Chạy mô hình thật trên hai khung cùng người", "Hai vector giống nhau"),
    ("KM8", "test_gate.GateRoundTest.test_nguoi_dung_sau_bi_che_than_van_bat_duoc", "YOLO thấy 1 người, YuNet thấy 2 mặt", "`NHIEU_NGUOI`, lý do `nhieu_mat`"),
    ("TT1", "test_gate.StateTest.test_du_3_khung_lien_tiep_moi_bat_dau", "Mặt ở 3 khung liên tiếp", "Khung thứ 3 mới sang `KIEM_TRA`"),
    ("TT2", "test_gate.StateTest.test_da_ghi_cong_cho_nguoi_roi_di", "Đã ghi công, người đứng thêm 6 giây rồi rời đi", "Không có lượt mới khi người còn đứng; vùng trống 1 giây thì về `CHO`"),
    ("TT3", "test_gate.StateTest.test_chua_ghi_cong_kiem_tra_lai_tai_cho_sau_cooldown", "Chưa ghi công, người đứng yên", "Sau 4 giây về `CHO`, kiểm tra lại không cần rời đi"),
    ("DK1", "test_cham_cong.DangKyMatTest.test_chua_dong_y_khong_them_duoc_mau", "Thêm mẫu khi chưa đồng ý", "Bị từ chối"),
    ("DK2", "test_cham_cong.DangKyMatTest.test_nghi_viec_khong_nhan_dien_va_xoa_mau", "Cho nghỉ việc", "Không nhận diện nữa, mẫu bị xoá"),
    ("DK3", "test_cham_cong.ThongBaoTest.test_su_kien_va_lich_su_khong_chua_vector", "Đọc sự kiện và lịch sử lượt", "Không chứa vector khuôn mặt"),
    ("API1", "test_app.AuthTest.test_chua_dang_nhap_bi_chan", "Gọi API khi chưa đăng nhập", "Bị chặn"),
    ("API2", "test_app.RealtimeTest.test_websocket_nhan_su_kien_tu_thread_khac", "Luồng nền phát sự kiện", "WebSocket nhận được"),
]
for _, t, _, _ in CA:
    assert sq.get(t) == "ok" and ma.get(t) == "ok", t

pw = (HERE / "playwright.txt").read_text(encoding="utf-8")
pw_lines = [ln.strip() for ln in pw.splitlines() if ln.strip()]
pw_ok = next(ln for ln in pw_lines if ln.startswith("ok 1"))
pw_sum = next(ln for ln in pw_lines if "passed" in ln)
assert "1 passed" in pw_sum

kb = (HERE / "kich_ban.txt").read_text(encoding="utf-8")
tieu_de = re.findall(r"^=== #(\d+)\. (.+?) ===$", kb, re.M)
ghi_chu = [(ln.split("GHI CHÚ: ", 1)[1]) for ln in kb.splitlines() if "GHI CHÚ:" in ln]
assert len(tieu_de) == 36

o = ["# Kiểm thử\n",
     "## 1. Dòng tổng kết\n",
     "Lệnh: `.venv\\Scripts\\python.exe -m unittest discover -s tests -v` (kèm `TEST_DATABASE_URL` khi chạy trên MariaDB). Dán nguyên từ đầu ra.\n",
     "| CSDL | Ngày chạy | Dòng tổng kết | Kết quả |", "|---|---|---|---|",
     f"| SQLite (mặc định của bộ test) | {sq_t} | `{sq_ran}` | `{sq_end}` |",
     f"| MariaDB 12.2.2, CSDL riêng `test_safegate` | {ma_t} | `{ma_ran}` | `{ma_end}` |",
     f"| Giao diện (Playwright 1.64.1) | 2026-11-03, máy chủ demo cổng 8013 | `{pw_sum}` | `{pw_ok}` |", "",
     "Ảnh cửa sổ terminal `anh/25_ket_qua_test.png` là một lần chạy riêng trên SQLite: `Ran 350 tests in 29.230s`, `OK`. Thời gian mỗi lần chạy khác nhau tuỳ tải của máy.",
     "Trong 350 test có 6 test của công cụ đo `scripts/do_truc_tiep.py` và 20 test của loại việc Vắng chưa có phép (`tests/test_vang_chua_phep.py`). Trước khi thêm loại việc này là 330 test.",
     "Đầu ra đầy đủ từng test: `ket_qua_goc/test_sqlite.txt`, `ket_qua_goc/test_mariadb.txt`. Không có test nào `FAIL`, `ERROR` hay `skipped`.\n",
     "**Giới hạn:** test giao diện chỉ có 1 kịch bản: đăng nhập, mở từng trang, kiểm tra có dữ liệu thật, không lỗi JavaScript, không còn emoji hay mã kỹ thuật trên giao diện. Thao tác chi tiết không có test Playwright; luồng Vắng chưa có phép được kiểm tra một lần trên trình duyệt thật, xem mục 6. Phần lớn test AI dùng box và vector giả, trừ `FaceDetectorRealTest` và `YoloDetectorTest`.\n",
     "## 2. Số test theo nhóm\n", "| Nhóm | Số test | Lớp test |", "|---|---|---|"]
for ten, _ in NHOM:
    lop = [f"`{m}.{l}` ({n})" for (g, m, l), n in sorted(tep_lop.items()) if g == ten]
    o.append(f"| {ten} | {dem_nhom[ten]} | {', '.join(lop)} |")
o += [f"| **Tổng unittest** | **{sum(dem_nhom.values())}** | |", "| Giao diện (Playwright) | 1 | `frontend/tests/giao_dien.spec.js` |", "",
      "## 3. Số test theo tệp\n", "| Tệp | Số test |", "|---|---|"]
for m, n in sorted(dem_tep.items()):
    o.append(f"| `tests/{m}.py` | {n} |")
o += [f"| **Tổng** | **{sum(dem_tep.values())}** |", "",
      "## 4. Test case tiêu biểu\n",
      f"{len(CA)} dòng. Kết quả thực tế đọc từ đầu ra `unittest -v` ngày {sq_t[:10]}: **Đạt** = test báo `ok` trên cả SQLite và MariaDB, tức các giá trị ở cột mong đợi đã được so khớp bằng `assertEqual` trong test và đúng. "
      "T1–T25 là nghiệm thu chấm công v2, P1–P9 là phép, V1–V12 là Vắng chưa có phép. Ca mẫu trong test: 07:00–17:00, nghỉ 11:30–12:30, ân hạn 5, cho vào sớm 60, chống trùng 10 phút.\n",
      "| Mã | Tình huống | Kết quả mong đợi | Thực tế | Test |", "|---|---|---|---|---|"]
for mid, t, th, md in CA:
    o.append(f"| {mid} | {th} | {md} | Đạt | `{t.split('.')[-1]}` |")
ten_kb = "\n".join(f"| {a} | {b} |" for a, b in tieu_de)
o += ["", "## 5. Kết quả `scripts/kich_ban_cham_cong.py`\n",
      "- **Lệnh:** `.venv\\Scripts\\python.exe scripts\\kich_ban_cham_cong.py`", "- **Ngày chạy:** 2026-11-03.",
      "- **Cách chạy:** gọi đúng hàm nghiệp vụ với lượt giả và thời điểm giả lập, mỗi kịch bản một CSDL SQLite trong bộ nhớ, không đụng CSDL thật.",
      f"- **Kết quả đầy đủ:** `ket_qua_goc/kich_ban_cham_cong_ket_qua.txt` ({len(tieu_de)} kịch bản, {len(kb.splitlines())} dòng). Trong phụ lục của `LOGIC_CHAM_CONG.md`, kịch bản 1–35 là bản chạy ngày 31/10, kịch bản 36 chạy ngày 03/11.",
      "- **Tham số:** kịch bản 1–35 đặt `vang_xet_toi_da_ngay = 0` để danh sách chỉ hiện việc của ngày đang minh hoạ; kịch bản 36 dùng giá trị của `settings.yaml`.",
      f"- **So với phụ lục:** kịch bản 1–35 giống hệt, trừ số lần thắng của luồng A và B trong kịch bản 23 (2 luồng song song, ngẫu nhiên theo thiết kế; lần này A `bo_qua_trung` {re.search(chr(40) + r"\d+" + chr(41) + r" lần: A → bo_qua_trung", kb).group(1)} lần, phụ lục ghi 2 lần). Cả hai lần đều 1 dòng công, 1 phiên.\n",
      "| # | Kịch bản |", "|---|---|", ten_kb, "",
      f"Kịch bản in {len(ghi_chu)} ghi chú khi kết quả đáng lưu ý. Đây là hạn chế đã biết, không phải lỗi chạy:\n"]
o += [f"{i}. {g}" for i, g in enumerate(ghi_chu, 1)]

o += ["", "## 6. Thời gian chạy `GET /api/viec-can-xu-ly`\n",
      "API này được gọi ở mọi trang (số trên menu), nên phải nhanh. Đo sau khi có loại việc Vắng chưa có phép.\n",
      "| Dữ liệu | CSDL | Cách đo | Số mục | Số truy vấn | Trung vị | Nhỏ nhất | Lớn nhất |", "|---|---|---|---|---|---|---|---|",
      "| Demo `test_baocao_demo`: 3 công nhân, 76 dòng công | MariaDB | 30 lần gọi HTTP qua máy chủ demo cổng 8013, có cổng đang chạy | 12 | không đếm | 50,2 ms | 36,3 ms | 204,1 ms |",
      "| Giả lập 20 công nhân × 31 ngày, 260 dòng công | SQLite trong bộ nhớ | 20 lần gọi trực tiếp hàm `viec_can_xu_ly` | 340 (260 vắng) | 12 | 39,0 ms | 34,2 ms | 113,3 ms |",
      "| Giả lập 20 công nhân × 31 ngày, 260 dòng công | MariaDB `test_safegate` | 20 lần gọi trực tiếp hàm `viec_can_xu_ly` | 340 (260 vắng) | 12 | 56,1 ms | 50,1 ms | 140,3 ms |", "",
      "- **Ngày đo:** 03/11/2026, máy demo ở `06_THUC_NGHIEM.md`. Lần gọi đầu tiên thường chậm nhất.",
      "- **Công cụ:** `cong_cu/chup_vang.py` (dữ liệu demo), `cong_cu/do_viec.py` (giả lập).",
      "- **Số truy vấn** không tăng theo số công nhân và số ngày (test V12). `selectinload` của SQLAlchemy gộp 500 khoá một lần, nên trên 500 dòng công mỗi 500 dòng thêm một truy vấn nạp phiên.",
      "- **Hai dòng giả lập** không tính thời gian HTTP và đăng nhập, nên không so trực tiếp được với dòng demo.\n",
      "### Kiểm tra trên trình duyệt thật\n",
      "Chạy một lần ngày 03/11/2026 bằng `cong_cu/chup_vang.py` trên máy chủ demo cổng 8013, Edge 1920×1080. Tất cả đạt, không lỗi console. Đây không phải test tự động trong bộ `unittest` hay Playwright.\n",
      "- Ô lọc `Vắng chưa có phép (6)`; lọc xong chỉ còn dòng vắng, đúng mô tả.",
      "- **Thêm phép:** hộp điền sẵn **Nghỉ cả ngày** và đúng ngày; lưu thì dòng biến mất, ngày thành `nghi_phep`; huỷ phép thì mục hiện lại.",
      "- **Xác nhận không phép:** đúng tiêu đề hộp, lý do không bắt buộc; dòng biến mất; số trên menu và thẻ Tổng quan giảm; ngày vẫn `vang`, ngày công 0; có 1 dòng nhật ký.",
      "- **Lỗi từ backend:** ngày vừa được xác nhận ở nơi khác thì trong hộp hiện đúng câu `Ngày {dd/mm/yyyy} đã được xác nhận vắng không phép`.",
      "- **Bảng công tháng:** ô ngày đã xác nhận có chú thích `Đã xác nhận không phép`, cùng lớp màu với ô vắng chưa xác nhận.",
      "- **Mở ngày công:** sang Bảng công ngày đúng ngày, đúng người, dòng mở sẵn; hộp Ngày công có nút **Thêm phiên**."]
(ROOT / "docs/bao_cao/05_KIEM_THU.md").write_text("\n".join(o) + "\n", encoding="utf-8")
print("Da viet 05:", dict(dem_nhom), len(CA), "dong test case;", sq_ran, "|", ma_ran, "|", pw_sum, pw_ok[:60])
