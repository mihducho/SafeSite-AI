Mình bắt đầu giai đoạn **đồ án tốt nghiệp** của SafeGate: đại tu theo góp ý của giảng viên. Toàn bộ định hướng nằm trong `DE_TAI_DO_AN.md` (mình đã đặt ở gốc dự án).
Đây là **DA0: chuẩn bị**. Mục tiêu: có nhánh riêng, sao lưu được CSDL thật, đổi cấu trúc CSDL an toàn bằng Alembic, có số đo "trước đại tu" để so sánh, và chắc chắn laptop mở được **hai camera cùng lúc**. **Chưa thêm chức năng nào** ở giai đoạn này.

**Quy tắc làm việc (bắt buộc):**
- Đọc hết `DE_TAI_DO_AN.md` (nhất là mục 4, 7, 8, 11), `DE_TAI.md`, `docs/LOGIC_CHAM_CONG.md`, và code liên quan trước khi viết.
- Mọi test hiện có (350 test) phải vẫn OK trên **SQLite** và **MariaDB** (`TEST_DATABASE_URL`). Không sửa kỳ vọng của test cũ.
- Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`. Không đưa `.env`, mật khẩu, vector khuôn mặt, địa chỉ camera, bản sao lưu CSDL vào git hay vào tài liệu.
- Chỉ một mình bạn sửa `frontend/` trong lúc làm việc này (DA0 gần như không đụng `frontend/`).
- Chạy thử thật trước khi báo xong. Không bịa số liệu.

## 1. Nhánh và tài liệu

1. Kiểm tra `git status`. Có thay đổi chưa commit thì **dừng lại báo mình**, không tự bỏ.
2. Tạo nhánh `do-an` từ `main`.
3. Thêm vào đầu `DE_TAI.md` một đoạn: "Từ 22/12/2026, giai đoạn đồ án theo `DE_TAI_DO_AN.md`. Chỗ nào khác nhau thì theo `DE_TAI_DO_AN.md`."
4. Đọc `DE_TAI_DO_AN.md` và đối chiếu với code. Liệt kê cho mình **mọi chỗ mâu thuẫn hoặc chưa rõ** (tên bảng, tên cột, tên hàm, luồng đang chạy khác với mô tả). Không tự sửa `DE_TAI_DO_AN.md`; mình sẽ quyết.
5. Commit `DE_TAI_DO_AN.md` cùng đoạn sửa ở `DE_TAI.md`.

## 2. Sao lưu và khôi phục CSDL

1. `scripts/sao_luu_csdl.py`: đọc `DATABASE_URL` từ `.env` (dùng lại bộ đọc cấu hình hiện có), gọi `mariadb-dump` (hoặc `mysqldump` nếu chỉ có lệnh đó) với `--single-transaction --routines --triggers`, ghi ra `backups/safegate_<YYYYmmdd_HHMMSS>.sql`.
   - **Không in mật khẩu** ra màn hình hay log; truyền mật khẩu qua biến môi trường `MYSQL_PWD` hoặc tệp tuỳ chọn tạm rồi xoá.
   - Tìm đường dẫn lệnh dump trên Windows (thư mục cài MariaDB), cho phép ghi đè bằng tham số `--dump-exe`.
2. `scripts/khoi_phuc_csdl.py --tep <file> --csdl <tên>`: chỉ cho khôi phục vào CSDL **có chữ `test` hoặc `khoi_phuc` trong tên**, không bao giờ ghi đè `safegate`.
3. Chạy thử: sao lưu CSDL thật → khôi phục vào `test_khoi_phuc` → so **số dòng từng bảng** hai bên phải bằng nhau. Dán bảng so sánh vào báo cáo.
4. Thêm `backups/` vào `.gitignore`.

## 3. Alembic

1. Cài `alembic` (đã được duyệt), ghim phiên bản trong `requirements.txt`.
2. Khởi tạo thư mục `migrations/`. `env.py` lấy `DATABASE_URL` bằng đúng bộ đọc cấu hình của ứng dụng (cho phép ghi đè bằng biến môi trường khi chạy test), `target_metadata = Base.metadata`.
3. Bản migration gốc `0001_moc_goc`: tạo đúng **11 bảng hiện có** như `app/models.py` (tên ràng buộc, chỉ mục, kiểu JSON của MariaDB giữ như `SHOW CREATE TABLE` hiện tại trong `docs/bao_cao/02_CSDL.md`). Có `downgrade`.
4. CSDL thật đã có dữ liệu: **không chạy `upgrade` lên nó**, chỉ `alembic stamp 0001_moc_goc` (sau khi đã sao lưu ở mục 2).
5. Kiểm tra khi khởi động (lựa chọn C11 trong `LOGIC_CHAM_CONG.md`): đổi thành so phiên bản Alembic của CSDL với `head`. Khác nhau thì ứng dụng **không khởi động**, báo rõ: "CSDL đang ở phiên bản X, cần chạy `alembic upgrade head` (nhớ sao lưu trước)". CSDL SQLite trong bộ nhớ của test vẫn dùng `create_all` như cũ.
6. `scripts/seed_demo.py --reset`: tạo lại bảng bằng `alembic upgrade head` (hoặc `create_all` rồi `stamp head`), chỉ chạy trên CSDL demo/test như hiện nay.
7. Quy ước cho các giai đoạn sau, ghi vào `migrations/README.md`:
   - mỗi giai đoạn một hoặc vài bản migration, tên dạng `00NN_<noi_dung>`;
   - đối tượng chỉ MariaDB có (ví dụ cột `VECTOR`) phải kiểm tra `op.get_bind().dialect.name` và bỏ qua trên SQLite;
   - **luôn sao lưu CSDL thật trước khi `upgrade`**;
   - test migration trên CSDL test trước.

**Test bắt buộc** (tệp mới `tests/test_migrations.py`):

| Mã | Tình huống | Mong đợi |
|---|---|---|
| M1 | `upgrade head` trên tệp SQLite tạm | Có đủ bảng và cột như `Base.metadata` (so tên bảng, tên cột, cột nào cho phép NULL) |
| M2 | `downgrade base` rồi `upgrade head` | Không lỗi |
| M3 | CSDL thiếu phiên bản Alembic hoặc khác `head` | Ứng dụng từ chối khởi động với câu tiếng Việt ở trên |
| M4 | Chạy M1, M2 trên MariaDB khi có `TEST_DATABASE_URL` | Như M1, M2 |

## 4. Cờ cấu hình

1. Thêm các khối tham số mới ở `DE_TAI_DO_AN.md` mục 8 vào `configs/settings.yaml`, với giá trị **giữ nguyên hành vi hiện tại**:
   - `gate.che_do: khuon_mat_bao_ho` (DA1 mới đổi sang `chi_khuon_mat`);
   - `giam_sat.bat: false`; `vi_pham.telegram.bat: false`; `face.recognizer: sface`; `face.match_backend: bo_nho`; `dieu_kien.che_do: canh_bao`.
2. Bộ đọc cấu hình kiểm tra giá trị liệt kê (`che_do`, `recognizer`, `engine`, `match_backend`, `backend`, `tracker`…). Sai thì báo lỗi tiếng Việt nêu khoá và các giá trị hợp lệ.
3. Test: đọc được cấu hình mới; giá trị sai bị từ chối; thiếu khối mới thì dùng mặc định giữ hành vi cũ.

## 5. Hai camera cùng lúc

Đồ án dùng **webcam laptop cho cổng** và **webcam USB cho giám sát**, trên cùng một laptop Windows.

1. `scripts/thu_hai_camera.py --cong 0 --giam-sat 1 --giay 30`: mở hai nguồn bằng `CameraReader` hiện có, mỗi nguồn một luồng; in độ phân giải thực, FPS thực, số lần mất khung, thời gian mở.
2. Thử cả backend `CAP_DSHOW` và `CAP_MSMF` của OpenCV (nếu `open_capture` chưa cho chọn thì thêm tham số `camera.backend` trong cấu hình, mặc định giữ như cũ). Ghi lại backend nào ổn định khi mở **cùng lúc** hai webcam.
3. Thử xin 1280×720 và 1920×1080 cho webcam USB; ghi lại độ phân giải thực nhận được.
4. Nếu chỉ số camera đổi sau khi rút cắm, ghi lại cách nhận biết (tên thiết bị nếu lấy được).
5. Mình sẽ cắm webcam USB khi bạn yêu cầu. Bạn hướng dẫn mình chạy lệnh và đọc kết quả.

## 6. Số đo "trước đại tu"

1. Chạy toàn bộ test trên SQLite và MariaDB, dán nguyên dòng tổng kết.
2. Dùng `scripts/do_truc_tiep.py` (công cụ đo hiện có) đo **10 lượt** ở chế độ cổng hiện tại, nguồn là webcam laptop: thời gian từ lúc thấy mặt đến lúc có kết quả (trung bình, nhỏ nhất, lớn nhất) và CPU. Mình sẽ đứng trước camera khi bạn yêu cầu.
3. Ghi `docs/bao_cao/ket_qua_goc/moc_truoc_dai_tu_<ngày>.md`: số test, thời gian lượt, CPU, cấu hình máy, phiên bản thư viện. Đây là mốc để so sánh trong báo cáo đồ án.

## 7. Kiểm kê cho các giai đoạn sau (chỉ đọc và thử, chưa cài vào dự án)

1. `src/tracking/tracker.py` (`PersonTracker`) còn trong dự án hay đã chuyển vào `_old/`? Còn chạy được với ultralytics hiện tại không?
2. ultralytics đang cài có nạp được `yolo26n.pt` không (thử trong thư mục tạm, không đưa tệp vào git)? Có `export(format="openvino")` không?
3. Với Python 3.13.7 trên Windows: `pip download` thử (không cài) `onnxruntime`, `openvino`, `reportlab` để biết có bản phù hợp. Ghi phiên bản sẽ dùng.
4. MariaDB thật: `SELECT VERSION()`, và thử trên CSDL `test_...`:
   `CREATE TABLE t (id INT PRIMARY KEY, v VECTOR(4) NOT NULL, VECTOR INDEX (v) DISTANCE=cosine);` chèn vài dòng bằng `VEC_FromText('[...]')`,
   chạy `SELECT id, VEC_DISTANCE_COSINE(v, VEC_FromText('[...]')) d FROM t ORDER BY d LIMIT 2;`. Ghi lại cú pháp chạy được, rồi xoá bảng thử.

## 8. Báo cáo cuối DA0 (rồi dừng chờ mình xác nhận)

- Danh sách mâu thuẫn giữa `DE_TAI_DO_AN.md` và code (mục 1.4).
- Bảng so số dòng khi sao lưu / khôi phục.
- Kết quả M1–M4; số test trước và sau (SQLite, MariaDB).
- Kết quả thử hai camera (backend, độ phân giải, FPS).
- Số đo trước đại tu.
- Kết quả kiểm kê mục 7.
- Các tệp đã thêm / sửa; commit trên nhánh `do-an`.
