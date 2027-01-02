# Việc còn treo

Những việc đã quyết là phải làm nhưng chưa làm được (thiếu dữ liệu, cần người thật đứng trước camera, hoặc thuộc giai
đoạn sau). Làm xong việc nào thì ghi kết quả và tệp số liệu vào đây, rồi ghi quyết định vào `DE_TAI_DO_AN.md` mục 13.

## DA1: cổng chỉ khuôn mặt (duyệt 23/12/2026)

### 1. Phần E: đo lại chống giả mạo

- **Vì sao treo:** cần người thật và các kiểu tấn công thật trước camera.
- **Cách đo:** ≥ 30 lượt người thật và ≥ 30 lần tấn công, chia theo 4 kiểu: ảnh điện thoại sát camera, ảnh điện thoại ở
  khoảng cách thường, ảnh in, video phát lại. Mỗi lượt gồm lần thử A, nghỉ 1 giây, lần thử B (như cổng: lần đầu vàng,
  lần hai mới đỏ).
- **Lệnh** (tắt ứng dụng web trước, vì camera điện thoại chỉ cho một kết nối):

  ```powershell
  .venv\Scripts\python.exe scripts\thu_chong_gia_mao.py
  ```

  Chỉ đo lại một số kiểu, ví dụ: `--nhom dt_sat video --so-lan-tan-cong 5`.
- **Kết quả:** `docs/bao_cao/ket_qua_goc/chong_gia_mao/<thời gian>_thu_chong_gia_mao.md`. Bảng gồm chặn nhầm người thật
  (lần đầu và sau thử lại) và tỷ lệ lọt theo từng kiểu, theo từng ngưỡng, cho bản ghép V2 + V1SE và V2 riêng.
- **Quyết định sau khi đo:** chỉ đặt `chong_gia_mao.bat: true` làm mặc định khi người thật bị chặn nhầm **≤ 5 % sau
  lần thử lại**, đồng thời chọn `chong_gia_mao.nguong_that` (hiện 0,7). Không đạt thì báo số để quyết.

### 2. Đo 20 lượt thật với số khung mới: **xong 23/12/2026** (SFace)

- **Kết quả** (`docs/bao_cao/do_truc_tiep/20261223_173957_do_truc_tiep.md`; webcam laptop 1280×720, SFace + lật ngang,
  chống giả mạo bật, 20 lượt, mỗi lượt 4 khung): từ lúc thấy mặt tới lúc có kết quả trung bình **660 ms** (549–773),
  riêng lượt kiểm tra 527 ms. Mỗi khung: YuNet 82 ms, chống giả mạo 6 ms; nhận dạng 45 ms mỗi mặt.
- **So với:** 22/12 (2 khung, chưa lật, chỉ V2): 319 ms. Mốc trước đại tu (DA0): 1816 ms. Dự tính 0,5 giây; thực tế
  chậm hơn chủ yếu vì YuNet chạy trên cả 4 khung (khoảng 330 ms mỗi lượt).

### 3. Đo 20 lượt thật với w600k_r50 và tìm mặt trên khung thu nhỏ: **đã có số chính thức (29/12/2026)**

- **Kết quả** (webcam laptop 1280×720, chống giả mạo bật, tìm mặt ở tỷ lệ 0,5, 20 lượt, mỗi lượt 4 khung). Thời gian từ lúc thấy mặt tới lúc có kết quả:

  | | Trung vị (ms) | Nhỏ nhất – lớn nhất | Lượt từ 1000 ms trở lên | Mức đạt: trung vị dưới 1000 ms |
  |---|---|---|---|---|
  | Chỉ cổng | **600** | 541–666 | 0/20 | **ĐẠT** |
  | Cổng + giám sát camera Imou thật | **997,5** | 863–1232 | 10/20 | **ĐẠT nhưng sát nút** |

  - **Kèm giám sát: trung vị đạt mức đã chốt, nhưng một nửa số lượt (10/20) từ 1000 ms trở lên.** Đo lại có thể ra không đạt: khoảng tin cậy 95% của trung vị
    (bootstrap trên 20 lượt) là 934–1029 ms.
  - Chậm hơn vì cổng và giám sát dùng chung CPU: nhận dạng mỗi mặt 97 → 212 ms, YuNet mỗi khung 22 → 30 ms (trung vị).
  - Giám sát trong 92 giây đó chạy 4,74 khung/giây, 0% thời gian có ít hơn 8 khung trong 3 giây (khung 2304×1296).
- **So với SFace, tỷ lệ 1 (việc 2):** trung vị 658,5 ms. Khi chạy một mình, cổng không chậm hơn: w600k_r50 chậm hơn SFace nhưng tìm mặt trên khung thu nhỏ bù lại.
- **Mức đạt chốt 29/12/2026 trước khi đo:** trung vị dưới 1000 ms, cả khi có và không có giám sát.
- **Tệp:** `docs/bao_cao/do_truc_tiep/20261229_235651_do_truc_tiep.md` (chỉ cổng), `20261230_000135_do_truc_tiep.md` (kèm Imou) và `.json` cùng tên. Đã bổ sung vào
  báo cáo C.5 mục 9.5.
- **Lệnh, nếu cần đo lại** (tắt ứng dụng web trước; lệnh sau cần camera Imou, `env` là `GIAM_SAT_SOURCE` trong `.env`):

  ```powershell
  .venv\Scripts\python.exe scripts\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat
  .venv\Scripts\python.exe scripts\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat --kem-giam-sat env
  ```

  Mỗi lượt: đứng vào vị trí, đợi dòng "[Luot n]", bước ra khỏi khung hình ít nhất 1 giây rồi đứng vào lại. Muốn đo không thu nhỏ để so: thêm `--ty-le-tim-mat 1`.

### 4. Hiệu chỉnh ngưỡng nhận dạng chính thức khi đủ người

- **Vì sao treo:** các lần hiệu chỉnh 23/12 chỉ có 4 công nhân, 24 mẫu, không có ảnh người lạ.
- **Hiện dùng:**
  - `face.nguong.w600k_r50` **0,31 / 0,10: TẠM** (mô hình mặc định). Script đề xuất 0,31 = cặp khác người cao nhất
    0,279 cộng biên 0,03; trên LFW, ngưỡng để không cặp khác người nào lọt là 0,25–0,27. Tệp:
    `docs/bao_cao/ket_qua_goc/hieu_chinh_nguong_w600k_r50_20261223.md`.
  - `face.nguong.sface` 0,40 / 0,05 (giữ khi đổi về SFace). Đề xuất cũ 0,43 / 0,10 chưa áp dụng
    (`hieu_chinh_nguong_sface_20261223.md`).
  - `dang_ky_mat.do_net_toi_thieu` chưa đặt (không chặn ảnh mờ); cả hai lần hiệu chỉnh đều đề xuất 282.
- **Lưu ý từ lần đo 23/12** (`do_ty_le_tim_mat_20261223.md`, 170 ảnh cắt từ video 480×854 so với mẫu đăng ký): điểm cao
  nhất của **người khác** trên một ảnh là 0,28–0,30, chỉ thấp hơn ngưỡng tạm 0,31 một chút. Ở cổng điểm là trung bình 3
  vector nên ít cực trị hơn, nhưng cần ảnh người lạ thật (`data/eval_mat/LA*`) trước khi chốt ngưỡng.
- **Khi nào làm:** khi có **≥ 8–10 người đăng ký đủ 5 mẫu**. Nếu có ảnh người lạ thì để ở `data/eval_mat/` (thư mục bắt
  đầu bằng `LA`), script tự tính là người lạ.
- **Lệnh** (chỉ đọc CSDL):

  ```powershell
  .venv\Scripts\python.exe scripts\hieu_chinh_nguong.py --mo-hinh w600k_r50
  ```

  Người đăng ký mới chỉ có mẫu w600k_r50. Muốn hiệu chỉnh cả SFace thì tạo mẫu SFace từ ảnh mẫu trước (sao lưu CSDL
  trước): `scripts\tao_lai_vector.py --mo-hinh sface`, rồi `scripts\hieu_chinh_nguong.py --mo-hinh sface`.

### 5. Có dùng w600k_r50 không: **đã quyết 23/12/2026**

- **Quyết định:** dùng w600k_r50 + OpenVINO làm bộ nhận dạng mặc định của đồ án (`DE_TAI_DO_AN.md` mục 4, 13). Giấy
  phép InsightFace `buffalo_l` chỉ cho nghiên cứu phi thương mại; đồ án là mục đích học tập. **Triển khai thương mại:
  đổi `face.recognizer` về `sface` hoặc mua giấy phép** (`weights/NGUON_MO_HINH.md`, `README.md`).
- **Đã làm:** sao lưu CSDL thật (`backups/safegate_20261223_175446.sql`), tạo 24 mẫu w600k_r50 từ ảnh mẫu đã lưu
  (giữ 24 mẫu SFace), ngưỡng tạm (việc 4). Còn đo cả lượt bằng camera (việc 3).

### 6. Ẩn điểm "thật" và độ nét của mẫu với người không có quyền dữ liệu khuôn mặt: **xong 23/12/2026 (DA2)**

- **Vì sao treo:** phân quyền 6 vai trò làm ở DA2 (`DE_TAI_DO_AN.md` mục 5). Hiện mọi tài khoản đăng nhập đều thấy điểm
  "thật" và độ nét của từng mẫu ở tab Khuôn mặt.
- **Làm ở DA2:** API danh sách mẫu (`GET /api/cong-nhan/{id}/mau-mat`) chỉ trả `diem_that`, `do_net` cho vai trò có
  quyền dữ liệu khuôn mặt; giao diện ẩn dòng này khi không có. Thêm test cho cả hai phía.
- **Kết quả DA2:** cả nhóm API mẫu mặt (`/api/cong-nhan/{id}/mau-mat*`, `/api/mau-mat/*`, `/api/dong-y/noi-dung`) cần
  quyền `mau_mat.quan_ly` (Quản trị, Nhân sự); vai trò khác nhận 403, không có `diem_that`, `do_net` trong câu trả lời.
  Chi tiết công nhân (`GET /api/cong-nhan/{id}`) không chứa hai trường này. Giao diện: tab Khuôn mặt chỉ hiện khi có
  quyền; vai trò khác thấy ảnh đại diện chữ cái thay ảnh mặt. Test: `test_q6_chi_tiet_mau_mat_nhan_su_duoc_ban_chi_huy_khong`
  (`tests/test_phan_quyen.py`): Nhân sự thấy hai trường, Ban chỉ huy nhận 403.

## Test chập chờn (ghi khi đóng DA3, 24/12/2026; **đã sửa 27/12/2026**)

Hai test cũ đôi khi không đạt. Ngày 27/12/2026 tìm nguyên nhân gốc rồi sửa theo quyết định duyệt DA3 (lỗi mã thì sửa
mã, lỗi ở test thì sửa phần chuẩn bị); không đổi kỳ vọng của test cũ.

### 7. K15 so khớp bằng VECTOR INDEX của MariaDB: **đã sửa 27/12/2026 (lỗi mã)**

- **Hiện tượng:** `K15HaiCachSoKhopTest` (`tests/test_mau_mat_v2.py`, chỉ chạy khi có `TEST_DATABASE_URL`) có lần không
  đạt: điểm người gần thứ hai, kết luận "đủ khoảng cách", hoặc người gần nhất (khi là người lạ) khác với cách so khớp
  trong bộ nhớ. Đo 24/12/2026: bản `aaa5171` 2/10 lần, bản đóng DA3 1/6 lần.
- **Nguyên nhân** (chạy lại đúng luồng và dữ liệu của K15 30 lần, mỗi lần dựng lại CSDL test):
  - SFace: 5 trong 30 **lần chạy** có lệch, cộng lại 6 **lượt** so khớp lệch (một lần chạy có 40 lượt, có lần lệch 2
    lượt); AuraFace 0/30 lần chạy. Cả 6 lượt lệch đều là người lạ (vector ngẫu nhiên).
  - Ở cả 6 lượt lệch đó, người đúng (gần nhất hoặc gần thứ hai) **không có trong tập ứng viên** do chỉ mục trả về; điểm không
    bằng nhau (vd người đúng 0,1274, người bị nhận thay 0,1204), nên không phải do dữ liệu test.
  - Truy vấn có dùng chỉ mục (EXPLAIN: `key = vec`, `type = index`). MariaDB 12.2 mặc định `mhnsw_ef_search = 20`,
    `mhnsw_default_m = 6`: chỉ mục xét max(20, LIMIT 50) = 50 ứng viên. Lần tìm đầu tiên trên chỉ mục mới dựng tìm được
    0,91 của top 50 thật, các lần sau chỉ 0,55 (SFace) / 0,96 (AuraFace) với cùng thiết lập, nên test lúc đạt lúc không.
  - Một lượt cho kết luận khoảng cách khác: bỏ sót người gần thứ hai thì khoảng cách trông lớn hơn thật. Ở cổng, nếu bật
    `mariadb_vector`, có thể nhận một người khi lẽ ra phải từ chối vì không đủ khoảng cách với người thứ hai.
- **Sửa:** `kho_vector.tim_gan` đặt `mhnsw_ef_search = max(face.ef_search, top_k)` cho từng truy vấn bằng
  `SET STATEMENT ... FOR` (chỉ ảnh hưởng câu đó). Khoá mới `face.ef_search: 200`: thiếu khoá cũng là 200, `null` = mặc
  định MariaDB; chỉ nhận số nguyên 1–10000 vì được ghép vào SQL (test `test_ef_search_chi_nhan_so_nguyen_1_10000_hoac_null`).
  Độ phủ với 150 / 200 / 400: 0,998–1,00 cho cả hai mô hình.
- **Kết quả:** K15 chạy riêng 30/30 lần đạt, điểm người thứ hai trùng 40/40 lượt ở mọi lần. Thời gian `mariadb_vector`
  trung bình 48 ms/lượt (SFace) và 112 ms/lượt (AuraFace); trước khi sửa các lần chạy ghi được khoảng 41 ms và 94–99 ms.
  `bo_nho` khoảng 2,3 ms/lượt; cổng mặc định vẫn `bo_nho`.
- **Còn lại:** mới đo trên 150 mẫu. Trước khi bật `mariadb_vector` với kho mẫu lớn (hàng nghìn mẫu), đo lại độ phủ với
  dữ liệu thật để chọn `face.ef_search`.

### 8. Q3 (và Q5) chạy sát nửa đêm: **đã sửa 27/12/2026 (lỗi ở test)**

- **Hiện tượng:** `test_q3_to_truong_chi_thay_to_minh` (`tests/test_phan_quyen.py`) không đạt lúc 00:02 ngày 24/12/2026
  (Tổng quan của tổ trưởng `(1, 0, 0)` thay vì `(1, 1, 1)`); chạy lại lúc 00:03 đạt.
- **Nguyên nhân** (tái hiện bằng đồng hồ giả: thay `app.db.utcnow` trước khi nạp mã, nên test và ứng dụng cùng thấy một
  giờ): bắt đầu lúc 00:01:00 và 00:02:30 ra đúng `(1, 0, 0)`; lúc 12:00:00 và 23:59:30 đạt. Test tạo lượt của Bình (tổ của
  tổ trưởng) lúc "giờ thật trừ 3 phút": chạy trong 00:00–00:03 thì lượt rơi vào 23:5x hôm trước, ngày công hôm trước, nên
  Tổng quan hôm nay đúng là không tính. **Mã đúng:** mỗi lần gọi API lấy "hôm nay" một lần, cùng múi giờ
  `Asia/Ho_Chi_Minh` với giờ lượt và ngày công; cả ứng dụng chỉ đọc đồng hồ qua `app.db.utcnow`. Vì không phải lỗi mã nên
  không thêm test mã ở 00:01 / 23:59.
- **Quét cả bộ test** với đồng hồ giả bắt đầu 00:00:30 và 23:59:50: tìm thêm Q5 (`test_q5_bao_ve_chi_luot_hom_nay`, lượt
  "giờ thật trừ 1 phút", không đạt khi chạy trong 00:00–00:01), cùng loại. Các test khác chỉ có thể lệch nếu chạy qua đúng
  00:00:00 trong một phần nhỏ của giây.
- **Sửa:** hàm `co_dinh_gio` (`tests/app_helpers.py`) cố định đồng hồ của cả ứng dụng ở 10:00 của `hom_nay` trong một
  test (tự trả lại khi xong). Q3, Q5 dùng hàm này trong phần chuẩn bị; kỳ vọng giữ nguyên. Kiểm bằng đồng hồ giả: Q3 đạt
  ở 00:00:20, 00:01:00, 00:02:30, 12:00:00, 23:59:30, 23:59:59; Q5 đạt ở 00:00:20, 12:00:00, 23:59:59.
- **Ca qua đêm: đã làm ở DA7 bước 2 (02/01/2027).** Ngày công là ngày bắt đầu ca, quy tắc ở `docs/LOGIC_CHAM_CONG.md` mục 3
  và 4. Test của bước 2 truyền giờ cố định vào từng lệnh (hoặc dùng `co_dinh_gio`), nên không phụ thuộc giờ chạy.

## DA4: mô hình bảo hộ cho phòng lab (28/12/2026)

### 9. Tệp còn thiếu trong dự án: **đã đủ 28/12/2026**

### 10. Chấm 3 mô hình trên tập ảnh phòng lab: **xong 28/12/2026, chốt `ppe_26s_sh17`**

- Kết quả: `docs/bao_cao/ket_qua_goc/so_sanh_yolo_20261228.md`; quyết định: `DE_TAI_DO_AN.md` mục 13. Đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào.
- **Còn treo:** `quay_video.py`, `xem_thu_yolo.py` chưa có lần chạy với camera Imou thật được ghi nhận (mới thử bằng tệp video và máy
  chủ RTSP giả). `quay_buoi.py` đã quay thật 8 video qua cầu nối RTSP (`docs/camera_rtsp.md`).

### 11. Chọn đầu ra của YOLO26: **đã quyết 28/12/2026, dùng không NMS**

- Hai đầu ra cho điểm tin cậy khác nhau (`so_phien_ban_yolo_20261228.md`). Chấm chính thức,
  chỉnh ngưỡng và chạy thật đều dùng đầu ra không NMS. `so_sanh_yolo.py` chấm cả hai (bảng 6); chỉ xem lại nếu có NMS hơn rõ trên tập lab.

### 12. Đo tốc độ giám sát và YOLO: **đã có số chính thức (29/12/2026); trường hợp D CHƯA KẾT LUẬN, quyết định không đo lại (30/12/2026)**

- **Kết quả** (`docs/bao_cao/ket_qua_goc/toc_do_giam_sat_20261229_2303.md` và `.json`; mã nguồn `a419569`; 14 lần đo, từ 23:04). "Thiếu khung" là % thời gian có ít hơn
  8 khung trong 3 giây gần nhất:

  | Trường hợp | Lần đo hợp lệ | Giám sát: trung vị; thấp nhất (khung/giây) | Thiếu khung | Cổng (khung/giây) | Thấy mặt → kết quả, trung vị | Kết luận |
  |---|---|---|---|---|---|---|
  | A: chỉ cổng | 2 | – | – | 29,8 | 440 ms | – |
  | B: chỉ giám sát | 2 | 5,04; 4,44 | 0% | – | – | – |
  | C: cổng + giám sát, không ai xem | 2 | **4,84**; 4,03 | **0%** | 29,8 | 648 ms | **ĐẠT cả hai vòng** |
  | D: như C, thêm Edge xem trang Giám sát trên cùng máy | **0** (6 lần đều nhiễu) | số thô 4,23–4,44; 1,81 | số thô 9,9–14,9% | 29,8 | số thô 735–821 ms | **CHƯA KẾT LUẬN** |

- **D chưa kết luận, không được ghi là đạt.** Cả 6 lần đo, ứng dụng khác chiếm 27,3–28,3% cả máy (ngưỡng nhiễu 25%). Số thô cũng không đạt: trung vị trên
  4 khung/giây, nhưng 9,9–14,9% thời gian thiếu khung, vượt mức 5%.
- **Trong mỗi lần đo D, giám sát tụt từ khoảng giây 69, cả 6 lần đều như vậy** (tính lại từ `.json`; mỗi ô là khoảng của 6 lần):

  | Đoạn | Giám sát (khung/giây) | Thiếu khung | `svchost.exe` (% cả máy) | YOLO mỗi khung, trung vị | CPU cả máy | Xung CPU |
  |---|---|---|---|---|---|---|
  | Giây 0–64 | 4,61–4,67 | 0% | khoảng 2 | 100–104 ms | khoảng 70% | 2,7 GHz |
  | Giây 69–124 | 2,66–2,82 | 22–34% | 14–25 | 193–205 ms | 87–89% | 2,2–2,3 GHz |

  C đo cùng cách không có hiện tượng này (`svchost.exe` nhiều nhất 4,4%).
- **Nguyên nhân tụt ở giây 69** (chẩn đoán 30/12/2026, Edge 159.0.4402.78). Số trong mục này **chỉ để tham khảo**: phần lớn điều kiện mới đo một lần,
  lúc VS Code, Chrome và Claude đang mở. Tệp thô: `runs/chan_doan_d/` (không đưa lên git).
  - **Đã đo:**
    - Phần `svchost.exe` bận lên là dịch vụ DPS (Diagnostic Policy Service) của Windows. Edge mở bằng hồ sơ mới thì 81–83 giây sau DPS bắt đầu bận, chiếm khoảng
      12–23% cả máy; giám sát từ 4,34–4,65 còn 2,53–2,91 khung/giây (5 lần đo).
    - Không phải do SafeGate: chỉ mở Edge với trang trắng, không chạy SafeGate, DPS vẫn bận lên ở giây 79. Hồ sơ đã mở một lần nhưng đóng khi DPS chưa xong
      thì lần sau vẫn bị (thử một lần).
    - Để Edge mở 6 phút (một lần đo): DPS bận 3 phút 12 giây, xong khoảng 4 phút 35 giây sau khi mở Edge; giám sát về 4,45 khung/giây dù trang Giám sát vẫn mở.
    - Không bị: xem bằng Chrome (4,38 khung/giây) và Edge tắt nhóm tính năng phân nhóm người dùng (4,42 khung/giây), mỗi cách một lần đo.
    - Mở lại hồ sơ mà DPS đã làm xong: lần thử cùng SafeGate (lần d2) **bị lỗi ở kịch bản chẩn đoán, không có số**. Việc "mở lại hồ sơ cũ không bị nữa" mới
      thử một lần với trang trắng, không chạy SafeGate: 200 giây không thấy DPS bận lên.
  - **Suy ra, chưa thấy trực tiếp** (xem bên trong DPS cần quyền quản trị):
    - Edge hỏi Windows mỗi ứng dụng đã dùng mạng bao nhiêu để phân nhóm người dùng; DPS phải đọc kho SRUM (nơi Windows ghi mức dùng tài nguyên của từng
      ứng dụng) để trả lời. Căn cứ: tắt nhóm tính năng đó thì hết bị; rút thời gian chờ của nó còn 20 giây thì DPS bận ngay ở giây 24; lúc bận DPS đọc tệp
      20–39 MB/giây; trong `msedge.dll` có tên hàm `GetAttributedNetworkUsageAsync`, trong `chrome.dll` không có.
    - Cả 6 lần đo chính thức đều bị, vì mỗi lần dùng một hồ sơ Edge mới và đóng Edge trước khi DPS xong.
  - **Chưa biết:** Edge có hỏi lại định kỳ không; hồ sơ Edge dùng hằng ngày và cửa sổ `.\cong` có bị không (chưa đo).
- **B vòng 2 phải đo 3 lần** vì Windows tự chạy việc nền: lần 11 `svchost.exe` lên tới 29% cùng lúc với `MoUsoCoreWorker.exe` (Windows Update), lần 12 `CompatTelRunner.exe`
  khoảng 10%. Hai lần đó bị tính là nhiễu, không vào kết quả.
- **YOLO** (`toc_do_yolo_20261229_235020.md`; `ppe_26s_sh17`, OpenVINO CPU, trung vị mỗi khung): 57,1 ms một mình, 69,6 ms khi cổng chạy cùng, đều dưới mốc tham khảo 100 ms.
  Giữ nhịp 5 khung/giây như khi chạy thật: 59,2 ms. Iris Xe 28,1–30,5 ms, chỉ để tham khảo vì hệ thống ghim OpenVINO ở CPU.
- **Cổng với webcam thật và camera Imou thật:** xem việc 3.
- **Giới hạn của các số trên:** phần mềm diệt virus RAV chiếm đều khoảng 12% cả máy; cổng ở A, C, D dùng video lúc nào cũng có người đứng, nặng hơn thực tế.
- **Quyết định 30/12/2026: không đo lại D, không sửa công cụ đo. D vẫn CHƯA KẾT LUẬN.** Khi trình diễn: mở Edge và các trang cần dùng trước ít nhất 10 phút,
  hoặc xem trang Giám sát bằng Chrome (`README.md`).
- **Số cũ không dùng được:** `toc_do_yolo_20261228.md` bị nhiễu (ứng dụng khác chiếm 50–85% máy); `toc_do_yolo_20261227.md` đo bằng
  bản ultralytics cũ 8.4.152 và video cổng. Các số ghi là chạy thử trong `GIAM_SAT_PHONG_LAB.md` cũng không dùng.
- **Cách đo** (`scripts/do_toc_do_giam_sat.py`): chạy ứng dụng web thật trên CSDL tạm; nguồn giám sát là video 01 của `buoi_B`, nguồn cổng là
  `du_do_01.mp4`. Bốn trường hợp, mỗi lần đo một tiến trình riêng:
  - A: chỉ cổng. B: chỉ giám sát. C: cổng + giám sát, không ai xem. D: như C, thêm một cửa sổ Edge mở trang Giám sát trên cùng máy.
  - Vòng 1 đo A B C D, vòng 2 đo D C B A, nghỉ 30 giây giữa các lần. Mỗi lần bỏ 10 giây đầu rồi đo 124 giây (trọn một vòng video 01).
- **Quy tắc, chốt trước khi đo:**
  - Lần đo bị coi là **nhiễu** khi ứng dụng khác (gồm diệt virus, không gồm Edge ở D) chiếm trung bình trên 25% cả máy, hoặc máy không cắm sạc. Đo lại
    tối đa 2 lần. Lần nhiễu vẫn nằm trong báo cáo nhưng không tính vào kết quả.
  - Hai vòng lệch nhau trên 15% về khung/giây thì báo cáo ghi cảnh báo.
  - **Mức đạt cho C và D:** trung vị (theo cửa sổ 5 giây) từ 4 khung/giây trở lên, và không quá 5% thời gian có ít hơn 8 khung trong 3 giây gần nhất.
    Cả hai vòng đều phải đạt.
  - YOLO chỉ so với mốc tham khảo 100 ms mỗi khung. Không đạt thì ghi là không đạt, không chỉnh tham số.
- **Trước khi đo:** cắm sạc, tắt `.\web`, đóng Imou, trình duyệt, Label Studio, VS Code, chờ phần mềm diệt virus quét xong. Không dùng máy trong lúc đo.
- **Lệnh** (chạy lần lượt, không chạy cùng lúc):

  ```powershell
  .venv\Scripts\python.exe scripts\do_toc_do_giam_sat.py --chinh-thuc
  .venv\Scripts\python.exe scripts\do_toc_do_yolo.py --video data\lab_video\buoi_B\den_du_dong_nguoi_01.mp4 --so-khung 200 --kem-cong data\raw\cong_gia_v1\du_do_01.mp4
  ```

  Lệnh đầu mất khoảng 25 phút, thêm khoảng 3 phút cho mỗi lần nhiễu phải đo lại; lệnh sau khoảng 6 phút. Muốn dừng thì bấm Ctrl+C, đừng đóng cửa sổ lệnh.
  Muốn xem công cụ chạy trước: `--thu` thay cho `--chinh-thuc` (khoảng 5 phút, ghi vào `runs/`, không dùng cho báo cáo).
- **Nơi ghi kết quả:** `docs/bao_cao/ket_qua_goc/toc_do_giam_sat_<ngày>_<giờ>.md`, `.json` và `toc_do_yolo_<ngày>_<giờ>.md`. Ở tệp YOLO, cột "Ứng dụng khác"
  phải thấp và đều giữa các dòng. Nếu lần D có dòng lỗi `ConnectionResetError` thì đó là lúc Edge ngắt kết nối (lỗi sẵn của Python 3.13 trên Windows),
  không phải lỗi giám sát.

### 13. Soát 115 ảnh `lab_test`: **xong 28/12/2026**

- Đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào. Nhãn không đổi nên không chấm lại.

### 14. Chỉnh góc camera Imou, quay 2–3 video thử (trước DA5)

- Đặt ở cạnh phòng, chúc nhẹ để người đứng thẳng trong hình. Buổi A đã đóng: không quay thêm vào `buoi_A`.

### 15. Lọc sự kiện WebSocket theo quyền và tổ: **xong 28/12/2026 (DA5a bước 1)**

- **Trước đây:** `app/routers/ws.py` chỉ kiểm quyền `man_hinh_cong.xem` một lần lúc kết nối; `app/events.py` gửi mọi sự kiện cho mọi kết nối.
- **Đã làm:** `QUYEN_SU_KIEN` trong `app/events.py` là nơi duy nhất khai báo loại sự kiện → mã quyền. Loại chưa khai báo không gửi cho ai và
  ghi log cảnh báo. Quyền mức "tổ mình" chỉ nhận tin đúng tổ; tin thiếu mã tổ thì không nhận.
- **Khi thêm loại sự kiện mới:** khai báo vào `QUYEN_SU_KIEN`, và truyền mã tổ qua tham số `to` của `publish` / `publish_threadsafe`
  (không đặt vào nội dung sự kiện).
- Test: `tests/test_su_kien.py`.

### 16. `/stream/gate` giữ 1 kết nối CSDL suốt thời gian xem: **xong 28/12/2026 (DA5a bước 1)**

- **Nguyên nhân:** phiên của `get_db` chỉ đóng khi luồng hình kết thúc. Giới hạn mặc định 5 + 10 kết nối.
- **Đã làm:** `stream_gate` đóng phiên ngay sau khi kiểm quyền, trước khi phát hình. Đo với 3 luồng đang phát (SQLite dạng tệp): code cũ giữ 3
  kết nối, code mới 0. Luồng hình của camera giám sát sau này cũng phải làm như vậy.
- Test: `tests/test_su_kien.py`.

### 17. Khoá tài khoản hoặc đổi quyền khi WebSocket đang mở: vẫn nhận tin: **xong 29/12/2026 (DA5a bước 6)**

- **Trước đây** (phát hiện 28/12/2026): quyền và tổ chỉ lấy một lần lúc kết nối. Khoá tài khoản thì API trả 401 ngay, nhưng WebSocket và luồng
  hình đang mở vẫn chạy; đổi vai trò hoặc đổi tổ thì vẫn lọc theo quyền và tổ cũ.
- **Đã làm:** một tác vụ nền đọc lại tài khoản của mọi kết nối đang mở, 5 giây một lần (`app/ket_noi.py`): bị khoá thì ngắt, đổi vai trò hoặc
  tổ thì lọc theo quyền mới, CSDL lỗi thì tạm ngừng tin vi phạm nhưng màn hình cổng vẫn chạy. Đăng xuất thì mọi tab của trình duyệt đó tự đóng
  WebSocket và luồng hình (`frontend/src/lib/phien.js`).
- **Còn lại:** máy chủ không biết người dùng đã đăng xuất hay phiên đã hết hạn 12 giờ, vì phiên nằm trong cookie. Kết nối mở từ trước vẫn sống
  tới khi tải lại trang, đóng tab hoặc tài khoản bị khoá. Muốn máy chủ biết thì phải lưu phiên ở CSDL.
- Test: `tests/test_ket_noi.py`, `frontend/tests/giam_sat.spec.js`.

### 18. Giám sát: báo oan thiếu áo khi giơ tay chỉnh mũ: **không còn thành sự kiện (DA5a bước 4, 29/12/2026)**

- Chạy thử buoi_B 28/12/2026 (`docs/GIAM_SAT_PHONG_LAB.md`): báo thiếu áo ở giây 17,0–19,2 trong khi người đó vẫn mặc áo.
- **Đã làm:** `THIEU` phải kéo dài liên tục thêm `xac_nhan_thieu_giay` = 3 giây mới thành sự kiện. Chạy lại cùng video: 2 sự kiện đều đúng,
  không có sự kiện ở đoạn này.
- **Còn lại:** trạng thái và khung đỏ trên video vẫn báo oan ở giây 17,0–19,2; mô hình không được sửa. Đoạn báo oan nào dài từ 3 giây trở lên
  thì vẫn thành sự kiện sai. Số 3 giây chọn theo chính video này, cần kiểm tra trên video khác.

### 19. Giám sát: mã người bị đổi khi hai người đi chéo: **đã xử lý ở DA5a bước 3 (29/12/2026)**

- Cùng video: giây 98 `#2` thành mã mới `#6`; khoảng giây 107 `#1` và `#6` đổi cho nhau. IoU ngay trước và sau chỉ khoảng 0,22–0,24, dưới
  `iou_cat_nhau` = 0,3 nên không bắt được.
- **Đã làm:** bộ theo dõi vẫn có thể đổi mã, nhưng khi hai người lại gần nhau (`iou_nghi_ngo` = 0,1, hoặc một người biến mất sát người kia) thì cả hai
  bỏ tên, mũ và áo về `CHUA_RO`, tách rõ rồi mới nhận lại bằng khuôn mặt. Chạy lại cùng video: không khung nào sai tên.
- **Kiểm tra độc lập 29/12/2026** trên video 02 (2 người, đi chéo nhiều lần): sai tên 0, chưa rõ 54% (`docs/GIAM_SAT_PHONG_LAB.md`).
- **Còn lại:** chưa thử từ 3 người trở lên và người lạ. Quy tắc chỉ chạy khi có nhận tên (`--nhan-ten`).

### 20. Clip vi phạm không làm mờ mặt: giới hạn người xem và thời hạn lưu: **đã xử lý ở DA5a bước 5 (29/12/2026)**

- **Quyết định 29/12/2026 (chủ dự án):** clip minh chứng giữ nguyên hình, không làm mờ mặt người không liên quan. Ảnh minh chứng vẫn làm mờ.
- **Đã làm, người xem:** cần quyền `vi_pham.xem`. Tổ trưởng chỉ xem được ảnh của công nhân tổ mình, không xem được clip. Nhân sự, bảo vệ không
  xem được. Test đủ 6 vai trò: `tests/test_vi_pham_api.py`.
- **Đã làm, thời hạn:** lúc khởi động và mỗi ngày một lần, kể cả khi giám sát tắt, xoá ảnh, clip của sự kiện quá `giam_sat.luu_anh_ngay` (90 ngày);
  dòng sự kiện vẫn còn. Test bằng giờ giả và thư mục tạm; chưa chạy đủ 90 ngày thật.
- **Còn lại:** chỉ áp dụng cho `data/giam_sat/`. Ảnh, clip do `scripts/xem_giam_sat.py --luu` ghi vào `runs/giam_sat/` không tự xoá, phải xoá tay.
- **Ảnh trong biên bản, đã làm ở DA6 bước 3 (02/01/2027):** lúc lập biên bản thì chép ảnh sang `data/bien_ban/`, nên không phải sửa quy tắc xoá.
  Ảnh gốc hết hạn bị xoá, bản chép vẫn còn (test: `tests/test_bien_ban.py`).

### 21. Giám sát: một lần tháo mũ bị đếm thành nhiều lần lặp: **đã sửa ở DA5a bước 6 (29/12/2026)**

- **Lỗi thật ngày 29/12/2026:** chủ dự án bỏ mũ 1 lần, sự kiện ghi 3 lần lặp (giây 197,72; 228,73; 233,11).
- **Nguyên nhân:** dấu "đã đếm" đi theo mã theo dõi và bị xoá mỗi khi món đó khác `THIEU`. Chỉ cần một khung `CHUA_RO`, hoặc mã đổi, là bị đếm thêm.
- **Lỗi thứ hai, kiểm tra độc lập tìm thấy ở bản sửa đầu tiên, cùng ngày:** hai mã cùng trỏ tới một sự kiện (mã 1 từng bị nhận nhầm là CN008,
  mã 2 là CN008 thật). Mã 2 đội mũ, mã 1 thiếu mũ thì mỗi khung đếm một lần: 160 lần từ giây 28 đến 60, đúng ra là 1. Nguyên nhân: mã 2 `DU`
  làm mất dấu "đã đếm" của sự kiện chung.
- **Đã làm:** lưu lần thấy `DU` gần nhất theo sự kiện và món. Đã đếm một lần lặp thì chỉ đếm lần tiếp theo khi lần `DU` đó nằm sau lần lặp trước
  và trước lúc bắt đầu đoạn thiếu hiện tại. Gộp sự kiện thì giữ lần `DU` muộn hơn và lọc lại danh sách lần lặp chung theo đúng quy tắc này, vì
  một lần tháo có thể đã được đếm ở cả hai sự kiện. Tháo 3 lần thật, có đội lại giữa các lần, vẫn đếm 3.
- Sự kiện số 1 trong CSDL thật được lưu trước khi sửa, hiện có 8 mốc lặp: 3 mốc trên và 5 mốc nữa ghi tiếp trong cùng phiên chạy (giây 250,30
  đến 275,55). Không sửa dữ liệu cũ.
- **Đã chạy đúng với camera Imou thật:** 21:18 ngày 29/12/2026, sự kiện số 3, CN008 thiếu mũ, tháo lại 1 lần, ghi đúng 1 lần lặp.
- Test: `LapLaiTest`, `HaiMaMotSuKienTest` trong `tests/test_su_kien_giam_sat.py`.

### 22. Giám sát: thử thêm người lạ khác rồi chốt các số tạm (DA5a bước 8; cập nhật 31/12/2026, không chặn DA6)

- **Đã làm ở bước 8:** sự kiện người lạ; nhắc "Có mặt nhưng chưa chấm công" ở trang Việc cần xử lý; gắn tên khi 3 trong 5 lần so khớp gần nhất cùng chỉ một người.
  Quy tắc, căn cứ của từng số, hạn chế: `docs/GIAM_SAT_PHONG_LAB.md`.
- **Đã thử lần đầu, 30/12/2026, 23:20-23:30:** camera Imou, một người lạ thật ở trong hình khoảng 90 giây. Báo người lạ sau khoảng 10,5 giây, không bị
  gắn nhầm tên; điểm so với các công nhân trung vị 0,16, cao nhất 0,22 (ngưỡng 0,31). Nhắc chưa chấm công ghi sau 30 giây kể từ lúc có tên.
- **Lỗi thấy trong buổi thử, đã sửa 31/12/2026:** mặt người ngồi gần camera nằm ngoài vùng đầu, nên gắn tên chậm và ảnh vi phạm che sai mặt.
- **Đã thử lần hai, 31/12/2026, 00:31-00:41, sau khi sửa lỗi trên:** camera Imou, tắt cổng, cùng người lạ như lần đầu, ở trong hình gần 7 phút
  (00:33:22-00:40:08), có đứng, có ngồi gần camera. Báo người lạ sau khoảng 11 giây, một sự kiện, nối lại 3 lần, không lần nào bị gắn tên. Đo lại 7 clip
  chỉ có người đó, 338 lần so khớp: cao nhất 0,23 (ngưỡng 0,31). Ảnh che đúng mặt, nhắc chưa chấm công đúng.
- **Vì sao còn treo:** cả hai buổi chỉ có một người lạ. Các số mới vẫn dựa trên buoi_B, 2 công nhân, người lạ giả lập bằng cách bỏ mẫu của
  chính họ. Hệ số vùng đầu `vung_dau_theo_rong` = 0,7 cũng là số tạm. Phần này không chặn DA6.
- **Cần thử với camera Imou, ít nhất 3 người chưa đăng ký (mới thử 1 người), mỗi người ở trong hình 5–10 phút:**
  - có bị báo là người lạ không, sau bao lâu;
  - có bị gắn nhầm tên công nhân không (chỗ cần xem nhất, khoá `so_khung_mat_xet`);
  - công nhân đã đăng ký đứng cùng có bị báo nhầm là người lạ không, nhất là lúc cúi đầu hoặc đứng xa;
  - công nhân ngồi gần camera có được gắn tên nhanh không, ảnh vi phạm có che đúng mặt người khác không.
- **Làm cùng việc 4:** đổi ngưỡng nhận diện thì phải xem lại `nguoi_la_ty_le_dat_toi_da` và `so_khung_mat_xet`, vì hai số này dựa trên ngưỡng 0,31.
- **Hạn chế đã biết:** một sự kiện người lạ có thể nối hai người khác nhau đến cách nhau dưới 60 giây; công nhân chưa đủ mẫu hoặc đã nghỉ việc hiện là người lạ;
  một người chưa rõ danh tính quay lưng rồi được cấp mã mới thì thành thêm vi phạm (30/12: 90 giây ra 3 vi phạm, gồm 2 thiếu đồ và 1 người lạ;
  31/12: 9 vi phạm thiếu đồ trong 7 phút). Không sửa phần giám sát; DA6 gộp thông báo và cho xác minh nhiều vi phạm một lần.
- Test: `tests/test_su_kien_nguoi.py`, `tests/test_co_mat_chua_cham_cong.py`, `tests/test_vung_dau_giam_sat.py`, `frontend/tests/giam_sat.spec.js`.

### 23. Cổng: ngoài giờ cho vào, người ngồi trước webcam sinh một lượt kèm ảnh khoảng mỗi 4 giây: **đã sửa ở DA7 bước 1 (02/01/2027); còn treo việc tự xoá ảnh lượt**

- **Thấy ngày 30/12/2026:** CN008 ngồi trước webcam cổng từ 23:20 đến 23:40. CSDL có 291 lượt trong 20 phút đó, lý do `ngoai_gio_vao`, lượt nào cũng có ảnh
  (47 MB). Không lượt nào ghi công.
- **Đã sửa ở DA7 bước 1:**
  - lượt bị từ chối vì giờ (`ngoai_gio_vao`, `sap_het_ca`): cổng chờ người đó rời khỏi vùng rồi mới kiểm tra lượt mới, nên ngồi yên trước camera thì
    không sinh thêm lượt;
  - cùng người, cùng lý do, trong 10 phút đã có lượt kèm ảnh: vẫn ghi dòng lượt, nhưng không lưu ảnh.
- **Quy tắc:** `docs/LOGIC_CHAM_CONG.md` mục 3.6. Test: `CongKhongLuuAnhTest` trong `tests/test_da7_buoc1.py`.
- **Chủ dự án đã thử trên webcam thật ngày 02/01/2027:** lượt đầu có ảnh, 3 lượt sau trong 10 phút không có ảnh, đúng quy tắc.
- **Web nay nói rõ lý do (DA7 bước 3, 02/01/2027).** Trước đó ô ảnh của các lượt này chỉ để trống, người xem tưởng hỏng. Nay rê chuột vào ô ảnh ở
  Lịch sử kiểm tra và Tổng quan thì thấy "Trùng lượt 19:26, không lưu thêm ảnh"; hộp chi tiết lượt có nút mở lượt có ảnh. Máy chủ tính lúc đọc
  (`anh_trung_luot`) nên lượt cũ cũng có; cách lưu ảnh ở cổng không đổi. Test: `LuotTest` trong `tests/test_da7_buoc3.py`.
- **Còn treo: ảnh lượt cổng (`data/anh_luot/`) chưa tự xoá theo hạn.** Việc xoá theo `giam_sat.luu_anh_ngay` chỉ áp dụng cho `data/giam_sat/`. Bước 1
  không xoá ảnh cũ nào. Cần chốt giữ ảnh bao nhiêu ngày rồi mới làm.

### 24. Trang cấu hình camera, làm sau DA7 và sau một ngày dùng thử cả web (đổi thứ tự ngày 02/01/2027)

- **Thứ tự đã chốt:** xong DA7 → chủ dự án dùng thử cả web một ngày → họp sắp xếp lại giao diện, làm trang cấu hình camera cùng lúc → DA8.
- **Hiện nay:** cổng có trang Cấu hình cổng, camera giám sát chưa có trang nào. Nguồn hình đặt ở `GIAM_SAT_SOURCE` trong `.env`, vùng và tham số ở
  `configs/settings.yaml`; đổi xong phải khởi động lại ứng dụng.
- **Hướng làm:** một trang chung cho cả hai camera: nguồn hình, xoay, vùng; giám sát có thêm đồ bắt buộc và bật, tắt. Bảng `camera_giam_sat` đã có
  các cột này. Địa chỉ camera có mật khẩu vẫn chỉ nằm trong `.env`, trang không hiện.
- **Chưa có prompt.**

### 25. Sao lưu phải chép kèm `data/bien_ban` (02/01/2027)

- **Vì sao:** `scripts/sao_luu_csdl.py` chỉ sao lưu CSDL. PDF lúc chốt, ảnh chép từ vi phạm và bản đã ký nằm trong `data/bien_ban/`. Mất thư mục này thì
  mất bản đã ký, dù CSDL còn.
- **Hiện nay làm tay:** sao lưu CSDL xong thì chép thư mục này ngay, để hai bên khớp nhau:

  ```powershell
  .venv\Scripts\python.exe scripts\sao_luu_csdl.py
  Copy-Item data\bien_ban "backups\bien_ban_$(Get-Date -Format yyyyMMdd_HHmmss)" -Recurse
  ```

- **Còn lại:** cho script sao lưu tự chép. Tệp hồ sơ công nhân trong `data/ho_so/` cũng chưa được sao lưu, làm cùng lúc.

### 26. Hai script còn dùng thư mục thật (02/01/2027)

- **`scripts/seed_demo.py --reset` không kèm `--csdl-demo`:** khi `DATABASE_URL` đang trỏ tới CSDL demo hoặc test, lệnh vẫn xoá `data/anh_luot` và
  `data/anh_mau_mat` thật. Script chỉ kiểm tra tên CSDL, không kiểm tra thư mục. Lệnh có hỏi trước khi xoá, trừ khi thêm `--yes`.
  Tạm thời luôn kèm `--csdl-demo`.
- **`scripts/do_toc_do_giam_sat.py`:** chưa chuyển `bien_ban` sang thư mục riêng; các thư mục khác đã chuyển (hàm `cau_hinh_tam`).
- **Chưa sửa code, chỉ ghi lại.**

### 27. Màn hình vàng ở cuối ca chưa thử trên webcam thật (ghi 02/01/2027)

- **Là gì:** từ DA7 bước 1, người chưa có giờ vào mà quét trong 30 phút cuối ca thì cổng không tự ghi giờ vào. Màn hình hiện màu vàng,
  câu "… sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ", và lượt đó thành lời nhắc ở Việc cần xử lý.
- **Mới kiểm bằng test tự động**, chưa đứng trước webcam ở cổng để xem màu, câu chữ và giọng đọc.
- **Để ngày dùng thử cả web** (việc 24). Khi thử: dùng một công nhân chưa có giờ vào hôm đó, quét trong 30 phút cuối ca. Ca hết lúc 17:00 thì quét từ
  16:30 đến 17:00; sau 17:00 màn hình lại báo "Đã hết giờ vào ca hôm nay". Xem cả việc đứng yên trước camera thì không sinh thêm lượt (việc 23).

### 28. Đổi ngày nghỉ tuần hoặc ca của tổ làm đổi trạng thái ngày cũ không có dòng công (giới hạn đã biết, 02/01/2027)

- **Vì sao:** ngày đã có dòng công thì giữ ca, giờ ca và ngày nghỉ tuần đã chép vào dòng đó. Ngày không có dòng công (vắng, nghỉ tuần, nghỉ phép…)
  không có gì để chép, nên mỗi lần xem lại tính theo ca và ngày nghỉ tuần hiện tại.
- **Ví dụ:** đang nghỉ Chủ nhật, hôm nay đổi sang nghỉ thứ Bảy. Các Chủ nhật tháng trước đang là "Nghỉ tuần" sẽ thành vắng; thứ Bảy
  tháng trước ai vắng thì thành "Nghỉ tuần". Ngày có đi làm không đổi.
- **Tạm thời:** xuất Excel bảng công các tháng trước rồi mới đổi ngày nghỉ tuần hoặc ca mặc định của tổ. Chỉ cần đổi ca cho một số ngày thì phân ca
  cho đúng các ngày đó, ngày cũ không bị ảnh hưởng.
- **Web có nhắc (DA7 bước 3):** trang Ca làm nhắc khi đổi ngày nghỉ hằng tuần, hộp đổi ca của tổ nhắc và chỉ sang trang Phân ca khi chỉ đổi vài ngày.
- **Hết khi có chốt tháng ở DA7 bước 5:** tháng đã chốt giữ bản sao số liệu. Quy tắc: `docs/LOGIC_CHAM_CONG.md` mục 5.2.

### 29. Chấm thủ công mở từ Lịch sử kiểm tra chưa đúng ngày cho người làm ca đêm (giới hạn đã biết, ghi 02/01/2027)

- **Là gì:** nút "Chấm thủ công" ở Lịch sử kiểm tra và ở hộp chi tiết lượt mở ngày công theo **ngày lịch** của lượt. Người làm ca đêm quét lúc 05:40
  sáng ngày 11 thì hộp mở ngày 11, trong khi lượt đó thuộc ngày công 10.
- **Tạm thời:** với ca đêm thì mở ngày công từ Bảng công ngày (chọn ngày hôm trước) hoặc từ lời nhắc ở Việc cần xử lý; hai chỗ này đã đúng ngày.
- **Hướng sửa:** máy chủ trả thêm ngày công của lượt để hộp mở đúng ngày. Chưa làm, vì nằm ngoài phạm vi DA7 bước 3.

### 30. Bài test viết chưa chặt (có từ trước DA7 bước 3, sửa đầu bước 4, không đổi assert)

- **a) Ba bài luôn hỏng khi chạy trong khoảng 23:30–24:00**, trên `b25d10e` cũng vậy. Ca thử kết thúc 23:59:59, mà từ DA7 bước 1 thì 30 phút cuối ca
  không mở phiên. Hướng sửa: cố định giờ bằng `co_dinh_gio` trong `tests/app_helpers.py`.
  - `test_co_mat_chua_cham_cong.DichVuTest.test_nhac_roi_cham_cong_o_cong_thi_dong`
  - `test_pages.UiApiTest.test_tong_quan_co_ty_le_dat_va_nguoi_dang_co_mat`
  - `test_pages.UiApiTest.test_cong_nhan_co_ten_nguoi_ghi_nhan_dong_y_va_bang_cong_gan_day`
- **b) `frontend/tests/giao_dien.spec.js`, đoạn Bảng công ngày:** bảng chưa tải xong thì bài bỏ qua cả đoạn; tải xong mà có từ 2 công nhân thì hỏng,
  vì `.dropdown-item` khớp menu của mọi dòng. Hướng sửa: chờ dòng đầu hiện ra, rồi chỉ chọn trong `.dropdown-menu.show`.
- **c) `POST /api/phien` và `/api/phien/nhieu-nguoi` với ngày 9999-12-31 trả lỗi 500** (`OverflowError` trong `thanh_gio_ca`). Dùng bình thường không
  gặp; nên trả 400.
