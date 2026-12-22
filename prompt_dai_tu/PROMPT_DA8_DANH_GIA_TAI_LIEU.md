**DA8: đánh giá có số liệu thật, cập nhật tài liệu báo cáo, chuẩn bị demo.** Hội đồng sẽ hỏi "chính xác đến đâu, nhanh đến đâu, nhầm người bao nhiêu". Mọi câu trả lời phải có số đo và tệp kết quả gốc.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 10, 12; `docs/bao_cao/00_MUC_LUC.md` … `09_ANH_CHUP.md`, các công cụ trong `docs/bao_cao/cong_cu/`, `scripts/evaluate_*.py`, `scripts/do_truc_tiep.py`, `scripts/danh_gia_giam_sat.py` (DA5), `scripts/so_sanh_yolo.py` (DA4), `scripts/hieu_chinh_nguong.py` (DA1).
- **Không bịa số.** Số chưa đo ghi "chưa đo". Mọi bảng số trong tài liệu ghi rõ tệp gốc trong `docs/bao_cao/ket_qua_goc/`, ngày chạy, lệnh chạy.
- **Không chỉnh tham số theo đúng bộ dữ liệu đánh giá cuối.** Tham số đã chốt ở DA1–DA7 giữ nguyên khi chạy đánh giá; có đề xuất chỉnh thì ghi riêng thành "nếu chỉnh thì…", không sửa rồi đo lại trên cùng bộ.
- Dữ liệu người thật: chỉ người đã ký đồng ý (mục 1). Không đưa ảnh, video, vector, mẫu mặt vào git hay vào bộ tài liệu nén. Ảnh chụp màn hình trong tài liệu dùng **CSDL demo** với người giả.
- Không đưa `.env`, mật khẩu, token, địa chỉ camera vào tài liệu.
- Test cũ vẫn OK. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. Chuẩn bị thu dữ liệu

1. `docs/mau_dong_y_tham_gia.md`: mẫu giấy đồng ý cho người đóng vai (mục đích: đánh giá đồ án; dữ liệu: ảnh, video khuôn mặt; lưu trên máy cá nhân, không công bố; xoá sau khi bảo vệ; được rút lại bất cứ lúc nào). Mình in và xin chữ ký.
2. `docs/huong_dan_quay_du_lieu.md`: kịch bản quay cụ thể cho từng bộ ở mục 2, cách đặt tên tệp, số lượt mỗi người, điều kiện ánh sáng, cách đặt hai camera. Viết sao cho mình làm theo được một mình cùng bạn bè.

## 2. Các bộ dữ liệu và script đánh giá

| Bộ | Nội dung | Tên tệp | Script |
|---|---|---|---|
| `cong_v3` | 10–15 người đã đăng ký (đăng ký bằng ảnh chụp **riêng**, không lấy từ video thử), mỗi người khoảng 10 lượt đi tới camera laptop: nhìn thẳng, hơi nghiêng, có / không đội mũ, sáng / tối; ≥ 10 người lạ × 5 lượt | `<mã>_<tình huống>_<số>.mp4`; người lạ `LA<n>_…` | `scripts/danh_gia_cong_v3.py` (mới) |
| `gia_mao_v1` | ≥ 50 lần tấn công: ảnh in, ảnh trên điện thoại, video phát lại trên điện thoại / máy tính bảng, của người đã đăng ký; ≥ 50 lượt người thật | `GM_<kiểu>_<mã>_<số>.mp4`, `THAT_<mã>_<số>.mp4` | trong `danh_gia_cong_v3.py` |
| LFW | Cặp ảnh công khai (6.000 cặp, 10 phần) | tải từ nguồn chính thức; không tải được thì ghi rõ và bỏ qua | `scripts/danh_gia_lfw.py` (mới) |
| `lab_test` | Ảnh phòng lab có nhãn (DA4) | | `scripts/so_sanh_yolo.py` |
| `giam_sat_v1` | 2–3 video 10–20 phút ở chỗ demo, 3–5 người đã chấm công, theo kịch bản: tháo / đội lại mũ, cởi áo, đi chéo nhau, quay lưng, đứng sát nhau, một người chưa chấm công đi vào, một người lạ đi vào, đoạn dài mọi người đủ đồ | video + `dap_an.csv` | `scripts/danh_gia_giam_sat.py` |

### 2.1. `danh_gia_cong_v3.py`
- Chạy đúng luồng cổng `chi_khuon_mat` (không qua CSDL) trên từng video, giả lập tốc độ bằng thời gian đo trên máy như `evaluate_videos.py`.
- Gallery nạp từ thư mục ảnh đăng ký, qua **đúng các bước kiểm tra đăng ký** của DA1.
- Chạy lần lượt với bộ nhận dạng **SFace**, **AuraFace**, và nếu có môi trường riêng đã cài InsightFace thì **buffalo_l** (chỉ để so sánh, chạy bằng tham số `--buffalo-python <đường dẫn python của môi trường riêng>`; không cài vào môi trường dự án).
- Báo cáo từng mô hình, ở ngưỡng đã chốt: nhận đúng, không nhận ra, **nhận nhầm sang người khác**, **người lạ bị nhận nhầm** (mục tiêu 0), thời gian thấy mặt → kết quả (trung bình, trung vị, phân vị 95, lớn nhất); quét ngưỡng để vẽ đường đánh đổi (chỉ để minh hoạ, không đổi ngưỡng đã chốt); ảnh hưởng của mũ, ánh sáng.
- Chống giả mạo: tỷ lệ tấn công lọt (theo từng kiểu), tỷ lệ người thật bị từ chối, ở `nguong_that` đã chốt; đường đánh đổi theo ngưỡng.

### 2.2. `danh_gia_lfw.py`
Tìm mặt bằng YuNet, căn bằng `alignCrop`, lấy vector bằng từng bộ nhận dạng; độ chính xác xác minh theo giao thức 10 phần chuẩn của LFW (chọn ngưỡng trên 9 phần, đo trên phần còn lại). Ghi số ảnh không tìm được mặt. So với số công bố của từng mô hình, giải thích chênh lệch nếu có (cách tìm mặt, căn khác với bài công bố).

### 2.3. Giám sát
Chạy `danh_gia_giam_sat.py` trên `giam_sat_v1` với tham số đã chốt: tỷ lệ bắt được vi phạm, sự kiện thừa, độ trễ, **danh tính đúng / chưa rõ / sai**, báo nhầm mỗi giờ, FPS; thêm một lần chạy **trực tiếp** trên laptop (cổng và giám sát cùng chạy) 15 phút để đo CPU, FPS thật.

### 2.4. Đo trực tiếp ở cổng
`scripts/do_truc_tiep.py`: 100 lượt thật ở chế độ mới; so với số đo "trước đại tu" của DA0.

## 3. Tài liệu báo cáo (`docs/bao_cao/`)

Người viết báo cáo **không xem được code**, nên tài liệu phải đủ để viết luận văn. Cập nhật theo code thật, chạy lại các công cụ trong `docs/bao_cao/cong_cu/`:

| Tệp | Cập nhật |
|---|---|
| `01_TONG_QUAN_HE_THONG.md` | Kiến trúc mới (mermaid): hai camera, hai dịch vụ, luồng danh tính từ cổng vào phòng lab; công nghệ và phiên bản; cây thư mục; module mới; tham số mới |
| `02_CSDL.md` | Chạy lại trên MariaDB: sơ đồ quan hệ, `SHOW CREATE TABLE` mọi bảng (kể cả `VECTOR`), cách lưu vector 512 chiều; lịch sử migration |
| `03_API_VA_GIAO_DIEN.md` | Bảng API sinh từ router (`dump_api.py`), cột quyền; sự kiện WebSocket mới; các trang mới; **ma trận quyền sinh từ `app/quyen.py`** |
| `04_NGHIEP_VU.md` | Use case **theo từng vai trò**; điều kiện vào làm; phép có duyệt; ca, tăng ca, giới hạn luật; quy trình vi phạm → biên bản; câu thông báo đúng như code; căn cứ pháp lý (kèm "cần đối chiếu văn bản gốc") |
| `05_KIEM_THU.md` | Dòng tổng kết SQLite, MariaDB, Playwright (ngày chạy); số test theo nhóm và theo tệp; bảng test case các mã K, Q, H, Y, G, VP, CA, TC |
| `06_THUC_NGHIEM.md` | Mọi kết quả mục 2 (bảng, biểu đồ), ghi tệp gốc; so sánh trước / sau đại tu |
| `07_HAN_CHE_VA_HUONG_PHAT_TRIEN.md` | Hạn chế thật đã quan sát (mặt nạ 3D, mặt nhỏ ở xa, quay lưng, đông người, CPU…); hướng phát triển (nhiều camera, máy chủ GPU, ứng dụng di động cho tổ giám sát, Zalo, Docker, tách dịch vụ AI, mở rộng ra công trường bằng camera IP) |
| `08_QUA_TRINH_THUC_HIEN.md` | Thêm các giai đoạn DA0–DA8: việc đã làm, quyết định, commit |
| `09_ANH_CHUP.md` | Danh sách ảnh mới |
| `LOGIC_CHAM_CONG.md`, `DE_TAI_DO_AN.md`, `GIAM_SAT_PHONG_LAB.md`, `NGHIEP_VU_HO_SO_AN_TOAN.md` | Chép bản mới nhất |

Ảnh chụp màn hình (1920×1080, CSDL demo `test_baocao_demo`, bằng công cụ chụp hiện có): đăng nhập; tổng quan của 3 vai trò; màn hình cổng (xanh, vàng có dải nhắc, đỏ giả mạo, đỏ thiếu điều kiện); tab Khuôn mặt; tab Hồ sơ an toàn; danh sách công nhân có cột Điều kiện; Phân ca; Tăng ca (có cảnh báo, có bị chặn); Bảng công tháng có cột ca, tăng ca, làm đêm; Giám sát (khung có tên); Vi phạm (chi tiết, xác minh); biên bản PDF; Tài khoản; Nhật ký hệ thống; Việc cần xử lý với các loại mới.

Nén `bao_cao_tai_lieu_do_an.zip`. **Trước khi nén**, chạy kiểm tra tự động: không có `.env`, không có chuỗi giống mật khẩu / token, không có tệp vector (`.npz`, `.npy`), không có ảnh mặt mẫu, không có địa chỉ IP camera. In kết quả kiểm tra.

## 4. Chuẩn bị demo

1. `README.md`: cài đặt từ đầu trên máy Windows mới (Python, MariaDB, Node chỉ để build), tải mô hình, `alembic upgrade head`, tạo dữ liệu demo, cắm hai camera, chạy.
2. `demo_do_an.bat`: bật ứng dụng; mở Edge kiosk màn hình cổng và một cửa sổ trang Giám sát; kiểm tra MariaDB đang chạy, hai camera mở được, mô hình có đủ, báo rõ nếu thiếu.
3. **Chế độ dự phòng:** cấu hình sẵn `configs/settings.demo_video.yaml` (hoặc biến môi trường) cho cả cổng và giám sát chạy từ **video quay sẵn**, chuyển bằng một lệnh. Tập chạy cả hai chế độ.
4. `docs/kich_ban_demo_do_an.md`: kịch bản demo ở `DE_TAI_DO_AN.md` mục 12, từng bước bấm gì, nói gì, kết quả mong đợi; dữ liệu demo cần có trước (tài khoản 6 vai trò, công nhân có thẻ sắp hết hạn / đã hết hạn, sự kiện vi phạm cũ để có "lần 2", tăng ca gần chạm giới hạn tháng); **danh sách kiểm tra trước giờ bảo vệ** (sạc pin, tắt cập nhật Windows, chế độ máy bay nếu không cần Telegram, độ sáng phòng, vị trí đứng, mũ và áo phản quang mang theo).
5. `scripts/tao_du_lieu_demo_do_an.py`: tạo đúng dữ liệu demo trên CSDL **demo**, chạy lại được.
6. Chạy thử toàn bộ kịch bản demo **hai lần** (camera thật và video dự phòng), ghi thời gian từng bước, lỗi gặp phải.

## 5. Báo cáo cuối DA8

- Bảng tổng hợp số đo chính (một trang) kèm tệp gốc.
- Kết quả kiểm tra bộ tài liệu nén; số test cuối (SQLite, MariaDB, Playwright).
- Kết quả hai lần chạy thử demo; danh sách rủi ro còn lại khi demo và cách xử lý.
- Những gì chưa làm được so với `DE_TAI_DO_AN.md` mục 2.
- Commit; tạo thẻ `do-an-v1`. Chưa gộp vào `main` cho tới khi mình đồng ý.
