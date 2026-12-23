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

### 2. Đo 20 lượt thật với số khung mới

- **Vì sao treo:** lần đo 23/12 chỉ đo từng bước, chưa đo cả lượt bằng camera sau khi đổi số khung (nhận dạng 3, chống
  giả mạo tối thiểu 4, tối đa 6) và bật lật ngang SFace.
- **Lệnh** (tắt ứng dụng web trước; cùng cách với lần đo 22/12 để so được):

  ```powershell
  .venv\Scripts\python.exe scripts\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat
  ```

  Mỗi lượt: đứng vào vị trí, đợi dòng "[Luot n]", bước ra khỏi khung hình ít nhất 1 giây rồi đứng vào lại. Lệnh này
  bật chống giả mạo để đo đủ thời gian (cài đặt của ứng dụng vẫn tắt). Muốn đo bằng camera điện thoại như ứng dụng web:
  bỏ `--source 0 --gate cong_gia_v1`.
- **So với:** 22/12 (2 khung, chưa lật, chỉ V2): 319 ms từ lúc thấy mặt tới lúc có kết quả. Mốc trước đại tu (DA0):
  1816 ms. Dự tính lần này khoảng 0,5 giây (báo cáo C.5 mục 9.5).
- **Kết quả:** `docs/bao_cao/do_truc_tiep/<thời gian>_do_truc_tiep.md`; bổ sung vào báo cáo C.5 mục 9.5.

### 3. Hiệu chỉnh lại ngưỡng nhận dạng khi đủ người

- **Vì sao treo:** lần hiệu chỉnh 23/12 chỉ có 4 công nhân, 24 mẫu, không có người lạ.
- **Hiện dùng:** `face.nguong.sface` 0,40 / 0,05; `dang_ky_mat.do_net_toi_thieu` chưa đặt (không chặn ảnh mờ).
- **Đề xuất cũ, chưa áp dụng:** ngưỡng 0,43, khoảng cách với người thứ hai 0,10, độ nét 282
  (`docs/bao_cao/ket_qua_goc/hieu_chinh_nguong_sface_20261223.md`).
- **Khi nào làm:** khi có **≥ 8–10 người đăng ký đủ 5 mẫu**. Nếu có ảnh người lạ thì để ở `data/eval_mat/` (thư mục bắt
  đầu bằng `LA`), script tự tính là người lạ.
- **Lệnh** (chỉ đọc CSDL):

  ```powershell
  .venv\Scripts\python.exe scripts\hieu_chinh_nguong.py --mo-hinh sface
  ```

### 4. Có dùng w600k_r50 không

- **Số đo:** trên dữ liệu dự án w600k_r50 tách "cùng người / khác người" rõ hơn hẳn SFace: d' 8,48 so với 5,90 (lật một
  phía như ở cổng). Trên LFW: 99,85 % so với 99,32 %. Thời gian một mặt có lật: OpenVINO 99,9 ms, ONNX Runtime 216,8 ms,
  SFace 31,8 ms. Một lượt chậm hơn SFace khoảng 0,2 giây (OpenVINO). Tệp: `docs/bao_cao/ket_qua_goc/do_w600k_20261223.md`,
  báo cáo C.5 mục 9.1 và 9.6.
- **Vướng:** giấy phép InsightFace `buffalo_l` chỉ cho nghiên cứu phi thương mại. Hiện chỉ có trong script đánh giá
  (`scripts/mo_hinh_danh_gia.py`); `face.recognizer` không chọn được.
- **Cần quyết:** giữ chỉ để so sánh trong báo cáo, hay đưa vào ứng dụng như một lựa chọn cho đồ án (phi thương mại), kèm
  ghi rõ giấy phép. Nếu đưa vào: thêm vào `factory.py`, hiệu chỉnh ngưỡng riêng, tạo lại vector từ ảnh mẫu
  (`scripts/tao_lai_vector.py`).

### 5. Ẩn điểm "thật" và độ nét của mẫu với người không có quyền dữ liệu khuôn mặt (làm ở DA2)

- **Vì sao treo:** phân quyền 6 vai trò làm ở DA2 (`DE_TAI_DO_AN.md` mục 5). Hiện mọi tài khoản đăng nhập đều thấy điểm
  "thật" và độ nét của từng mẫu ở tab Khuôn mặt.
- **Làm ở DA2:** API danh sách mẫu (`GET /api/cong-nhan/{id}/mau-mat`) chỉ trả `diem_that`, `do_net` cho vai trò có
  quyền dữ liệu khuôn mặt; giao diện ẩn dòng này khi không có. Thêm test cho cả hai phía.
