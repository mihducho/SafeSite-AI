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

### 3. Đo 20 lượt thật với w600k_r50 và tìm mặt trên khung thu nhỏ

- **Vì sao treo:** từ 23/12/2026 bộ nhận dạng mặc định là w600k_r50 + OpenVINO, và lượt tìm mặt trên khung thu nhỏ một
  nửa (`cong_nhanh.ty_le_tim_mat: 0.5`); cần người thật đứng trước camera.
- **Lệnh** (tắt ứng dụng web trước; cùng cách với lần đo SFace ở việc 2 để so được; script tự đọc
  `face.recognizer: w600k_r50` trong `settings.yaml`):

  ```powershell
  .venv\Scripts\python.exe scripts\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat
  ```

  Mỗi lượt: đứng vào vị trí, đợi dòng "[Luot n]", bước ra khỏi khung hình ít nhất 1 giây rồi đứng vào lại. Dòng đầu
  báo cáo phải ghi "nhận dạng `buffalo_l_w600k_r50` + lật ngang, … tìm mặt trên khung thu nhỏ tỷ lệ 0,5". Muốn đo lại
  không thu nhỏ để so: thêm `--ty-le-tim-mat 1`.
- **So với:** SFace, tỷ lệ 1: 660 ms (việc 2), trong đó YuNet 82 ms mỗi khung × 4 khung. Đo riêng (không camera, 23/12):
  YuNet trên khung 1280×720 giảm 78 → 20,5 ms mỗi khung ở tỷ lệ 0,5 (`do_ty_le_tim_mat_20261223.md`); nhận dạng có lật
  khoảng 100 ms mỗi mặt với w600k_r50 + OpenVINO, so với 45 ms của SFace. Dự tính khoảng 0,55–0,6 giây mỗi lượt,
  **chưa đo**. Mục tiêu: dưới 1 giây.
- **Kết quả:** `docs/bao_cao/do_truc_tiep/<thời gian>_do_truc_tiep.md`; bổ sung vào báo cáo C.5 mục 9.5.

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

## Test chập chờn (ghi khi đóng DA3, 24/12/2026)

Hai test cũ đôi khi không đạt mà không do thay đổi mới. Chưa sửa kỳ vọng của test cũ, chờ quyết.

### 7. K15 so khớp bằng VECTOR INDEX của MariaDB

- **Hiện tượng:** `K15HaiCachSoKhopTest` (`tests/test_mau_mat_v2.py`, chỉ chạy khi có `TEST_DATABASE_URL`) có lần không
  đạt: điểm người gần thứ hai, hoặc kết luận "đủ khoảng cách", hoặc người gần nhất (khi là người lạ) khác với cách so
  khớp trong bộ nhớ. Dữ liệu test cố định (seed 15). Nguyên nhân: VECTOR INDEX của MariaDB là chỉ mục tìm gần đúng, có
  lúc bỏ sót mẫu gần.
- **Đo 24/12/2026:** chạy riêng K15 trên bản `aaa5171` (trước các sửa đổi khi đóng DA3): 2/10 lần không đạt; trên bản đóng
  DA3: 1/6 lần chạy riêng và 1 lần trong lượt chạy toàn bộ. Chỉ gặp ở SFace 128 chiều.
- **Ảnh hưởng:** cổng mặc định `face.match_backend: bo_nho`, không dùng VECTOR INDEX; chỉ ảnh hưởng nếu bật
  `mariadb_vector`.
- **Cần quyết:** nới kỳ vọng của K15 (chỉ đòi người gần nhất trùng), hay tăng số mẫu chỉ mục xét mỗi lượt
  (`face.top_k_mau`) rồi đo lại, hay bỏ `mariadb_vector` khỏi các lựa chọn.

### 8. Q3 chạy ngay sau nửa đêm

- **Hiện tượng:** `test_q3_to_truong_chi_thay_to_minh` (`tests/test_phan_quyen.py`) tạo lượt cổng lúc "bây giờ trừ 3
  phút". Chạy trong vài phút đầu sau 00:00 thì lượt rơi vào ngày hôm trước, bảng công hôm nay thiếu người, test không đạt.
  Gặp một lần lúc 00:02 ngày 24/12/2026; chạy lại lúc 00:03 đạt.
- **Cần quyết:** cho test dùng giờ cố định giữa ngày (đổi phần chuẩn bị dữ liệu, không đổi kỳ vọng).
