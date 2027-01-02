# Migration CSDL (Alembic) — quy ước

Từ giai đoạn đồ án (DA0, 22/12/2026), mọi thay đổi cấu trúc CSDL (thêm bảng, thêm cột, thêm chỉ mục…) đi qua
Alembic, **không** dùng `create_all` trên CSDL thật nữa, và **không** xoá dữ liệu để thêm cột.

- Mốc gốc `0001_moc_goc`: 11 bảng đang có (`app/models.py`), giống hệt `SHOW CREATE TABLE` của CSDL thật ngày 22/12/2026.
- CSDL thật `safegate` có dữ liệu từ trước nên đã được **đánh dấu** (`alembic stamp 0001_moc_goc`), không chạy `upgrade`.
- Các bản sau mốc gốc:
  - `0002_mau_mat_v2` (DA1): 4 cột mới của `face_samples`, bảng `mau_mat_vector` (chỉ MariaDB).
  - `0003_phan_quyen` (DA2): cột mới của `users` (tổ, Telegram, thời điểm đổi mật khẩu, phải đổi mật khẩu), đổi
    `admin` thành `quan_tri`; cột duyệt của `phep`; bảng `nhat_ky_he_thong`. `downgrade` từ chối khi còn tài khoản
    đang hoạt động với vai trò khác Quản trị (mã nguồn cũ không phân quyền, các tài khoản đó sẽ có toàn quyền).
  - `0004_ho_so_an_toan` (DA3): bảng `nha_thau` (mỗi giá trị khác rỗng của `teams.contractor`, đã bỏ khoảng trắng hai
    đầu, thành một nhà thầu loại `phu` và gắn lại cho tổ; **giữ** cột `contractor`); cột `teams.nha_thau_id`; cột
    `workers.ngay_sinh`, `nhom_huan_luyen` (mặc định 4), `kham_6_thang`; bảng `loai_chung_chi`, `chung_chi`,
    `kham_suc_khoe`, `hop_dong`. `downgrade` xoá bốn bảng mới, các cột mới và `nha_thau` (cột `contractor` vẫn còn
    nên tên nhà thầu không mất). Trên MariaDB xoá thẳng bảng có khoá ngoại, **không** xoá chỉ mục `worker_id` trước
    (lỗi 1553: chỉ mục đang dùng cho khoá ngoại). Danh mục chứng chỉ ban đầu không nằm trong migration: chạy
    `scripts/khoi_tao_danh_muc.py` (chạy lại không nhân đôi).
  - `0004b_cap_phat_bao_ho` (DA3 mục 5): bảng `cap_phat_bao_ho` (món, cỡ, số lượng, ngày cấp, hạn thay, đã ký nhận,
    ghi chú, người tạo). Không chuyển dữ liệu. `downgrade` xoá bảng (dữ liệu cấp phát mất: sao lưu trước).
  - `0005_giam_sat` (DA5): bảng `camera_giam_sat` (cột cấu hình NULL = theo `.env` / `settings.yaml`) và `su_kien_vi_pham`
    (chỉ mục `bat_dau_luc`, `worker_id`, `trang_thai`; xoá công nhân thì sự kiện còn, `worker_id` về NULL). Không đụng bảng cũ,
    không chuyển dữ liệu. `downgrade` xoá hai bảng (sự kiện vi phạm mất: sao lưu trước), tệp trong `data/giam_sat/` còn nguyên.
  - `0006_xu_ly_vi_pham` (DA6): bảng `bien_ban`, `thong_bao`; `su_kien_vi_pham` thêm `loai_ghi_tay`, `mo_ta`, `nguoi_ghi`,
    `ly_do_xac_minh`, `bien_ban_id` và cho `camera_id` rỗng; `users.telegram_chat_id` đổi tên thành `zalo_chat_id`, giá trị giữ
    nguyên. `downgrade` từ chối khi còn vi phạm ghi bằng tay hoặc biên bản, vì bản cũ không chứa được: khi đó quay lại bằng bản
    sao lưu. Hạ cấp được thì vi phạm và kết quả xác minh còn, lý do xác minh mất.
  - `0007_ca_lam` (DA7 bước 2): nhiều ca, ca qua đêm, ngày lễ, ngày ngừng việc, lịch sử tổ và đợt làm việc.
    - `attendance`: khoá duy nhất đổi từ (công nhân, ngày, ca) thành (công nhân, ngày), tức một người một ngày một dòng; thêm
      `phut_lam_dem` (0) và `ca_nghi_tuan` (dòng cũ chép từ ca). Bước này làm đầu tiên: nếu có người có hai dòng công trong
      một ngày thì **dừng, chưa đổi gì**, câu báo nêu mã công nhân và ngày. Gộp các dòng đó bằng tay rồi chạy lại.
    - `shifts` thêm `dang_dung` (ca cũ: đang dùng); `teams` thêm `ca_mac_dinh_id` (NULL = theo ca của hệ thống).
    - Năm bảng mới, để trống: `phan_ca`, `ngay_le`, `ngay_ngung_viec`, `lich_su_to`, `dot_lam_viec`. Hai bảng cuối chỉ giữ các
      đợt **đã qua**; tổ và đợt làm việc hiện tại vẫn ở `workers`, nên không phải điền dữ liệu cũ.
    - Ngày lễ không nằm trong migration: nâng cấp xong thì chạy `scripts/khoi_tao_ngay_le.py` (chạy lại không nhân đôi).
    - `downgrade` từ chối, chưa đổi gì, khi bảng mới nào đã có dòng (kể cả ngày lễ vừa thêm bằng script), có tổ đặt ca riêng,
      có từ hai ca trở lên, hoặc có ca qua đêm, vì bản cũ không chứa được: khi đó quay lại bằng bản sao lưu. Hạ cấp được thì
      `phut_lam_dem` và `ca_nghi_tuan` mất.
- Ứng dụng kiểm tra phiên bản lúc khởi động (`app/phien_ban_csdl.py`, C11 trong `docs/LOGIC_CHAM_CONG.md`): CSDL
  khác bản mới nhất (head) thì **không khởi động**, báo "CSDL đang ở phiên bản X, cần chạy alembic upgrade head
  (nhớ sao lưu trước)".
- Test dùng SQLite trong bộ nhớ vẫn tạo bảng bằng `create_all` (nhanh). Test trên tệp SQLite / MariaDB tạo bảng rồi
  đánh dấu head (`tests/app_helpers.py`). `tests/test_migrations.py` (M1–M5) kiểm tra migration tạo ra đúng cấu trúc
  như `app/models.py`.

Test không ghi cứng số bảng hay mã bản mới nhất (DA2): bảng, cột mong đợi lấy từ `Base.metadata`, bản mới nhất
lấy từ Alembic (M5 kiểm chỉ có một head). Thêm migration mới không phải sửa test cũ; test kiểm riêng một bước thì ghi
rõ mã hai đầu của bước đó (ví dụ K19: `0001_moc_goc` → `0002_mau_mat_v2`), không dùng `head`.

## Lệnh thường dùng

Chạy từ thư mục gốc dự án. URL CSDL lấy từ `DATABASE_URL` (tệp `.env`, biến môi trường cùng tên ghi đè `.env`),
không ghi trong `alembic.ini`.

```powershell
.venv\Scripts\alembic.exe current          # CSDL đang ở phiên bản nào
.venv\Scripts\alembic.exe heads            # bản mới nhất trong migrations/versions
.venv\Scripts\alembic.exe history          # danh sách các bản
.venv\Scripts\alembic.exe upgrade 0001_moc_goc:head --sql   # chỉ in lệnh SQL từ bản 0001 lên head, không đụng CSDL
.venv\Scripts\python.exe scripts\sao_luu_csdl.py   # SAO LƯU trước khi nâng cấp
.venv\Scripts\alembic.exe upgrade head     # nâng cấp
```

## Quy ước

1. **Tên:** mỗi giai đoạn một hoặc vài migration, tên `00NN_<noi_dung>` (chữ thường, không dấu, gạch dưới), số
   tăng dần, ví dụ `0002_phan_quyen`, `0003_vector_khuon_mat`. Mã phiên bản dài tối đa 32 ký tự (cột
   `alembic_version.version_num`). Tạo tệp mới:

   ```powershell
   .venv\Scripts\alembic.exe revision --rev-id 0002_phan_quyen -m "phan quyen 6 vai tro"
   ```

   Tệp sinh ra là `migrations/versions/0002_phan_quyen.py`. Có thể thêm `--autogenerate` để Alembic so
   `app/models.py` với CSDL đang trỏ tới và gợi ý lệnh, nhưng **luôn đọc và sửa tay** kết quả (nó không biết đổi tên
   cột, không biết dữ liệu cũ cần điền gì).

2. **Sửa `app/models.py` và viết migration trong cùng một lần thay đổi.** Hai bên phải khớp: M1 so bảng, cột,
   nullable, chỉ mục, khoá ngoại sau `upgrade head` với `Base.metadata`.

3. **Mỗi migration phải có `downgrade()`** chạy được (M2: `downgrade base` rồi `upgrade head` không lỗi).

4. **Đối tượng chỉ có ở MariaDB** (cột `VECTOR`, `VECTOR INDEX`, hàm `VEC_*`): kiểm tra loại CSDL và bỏ qua trên
   SQLite, vì test chạy trên SQLite:

   ```python
   def upgrade() -> None:
       if op.get_bind().dialect.name in ("mysql", "mariadb"):
           op.execute("ALTER TABLE face_samples ADD COLUMN ...")
   ```

   SQLAlchemy với PyMySQL thường báo tên `mysql` cả khi nối MariaDB, nên kiểm tra cả hai tên.

5. **SQLite không sửa được cột / khoá ngoại tại chỗ.** `env.py` bật `render_as_batch` cho SQLite; khi sửa bảng đã
   có, dùng `with op.batch_alter_table("ten_bang") as batch: ...` (Alembic chép bảng sang bảng mới). Cẩn thận với
   khoá ngoại trỏ vào bảng đó.

6. **Cột mới trên bảng đã có dữ liệu:** hoặc cho phép NULL, hoặc đặt `server_default` / điền giá trị trong
   migration (`op.execute("UPDATE ...")`) rồi mới đặt NOT NULL. Không được để `upgrade` hỏng vì dòng cũ.

7. **Không xoá cột, xoá bảng hay đổi tên** trên CSDL thật khi chưa được duyệt (ghi vào DE_TAI_DO_AN.md mục 13).

## Trước khi chạy `upgrade` trên CSDL thật

1. **Sao lưu:** `.venv\Scripts\python.exe scripts\sao_luu_csdl.py` → tệp `backups/safegate_<ngày_giờ>.sql`
   (thư mục `backups/` không đưa vào git).
2. **Thử trên CSDL test trước**, không thử trên `safegate`:
   - chạy test: `$env:TEST_DATABASE_URL = "mysql+pymysql://.../test_safegate"` rồi
     `.venv\Scripts\python.exe -m unittest discover -s tests -p "test_migrations.py"`;
   - thử với dữ liệu thật: khôi phục bản sao lưu vào CSDL tên có `test` / `khoi_phuc`
     (`scripts\khoi_phuc_csdl.py --tep backups\... --csdl test_khoi_phuc`), rồi đặt `$env:DATABASE_URL` trỏ tới
     CSDL đó và chạy `alembic upgrade head`, mở ứng dụng xem dữ liệu cũ còn đúng không.
3. Xem trước lệnh SQL: `alembic upgrade <bản đang có>:head --sql` (bản đang có lấy từ `alembic current`; chế độ
   `--sql` không đọc CSDL nên phải ghi rõ bản bắt đầu).
4. Mới chạy `alembic upgrade head` trên CSDL thật, rồi `alembic current` phải ra `(head)`.

**Vì sao phải sao lưu:** MariaDB tự lưu (commit) từng lệnh đổi cấu trúc (`CREATE`, `ALTER`, `DROP`), không gói
được cả migration vào một giao dịch. Migration hỏng giữa chừng sẽ để CSDL ở trạng thái nửa cũ nửa mới. Khi đó lấy
lại từ bản sao lưu. `scripts\khoi_phuc_csdl.py` cố ý **không** cho ghi đè `safegate`; khôi phục CSDL thật phải làm
tay bằng `mariadb.exe` sau khi đã kiểm tra bản sao lưu trên `test_khoi_phuc`:

```powershell
# Tắt ứng dụng web trước. Lệnh thứ hai XOÁ CSDL thật rồi tạo lại trống: chỉ chạy khi chắc chắn có tệp sao lưu dùng được.
$m = "C:\Program Files\MariaDB 12.2\bin\mariadb.exe"
& $m -h 127.0.0.1 -P 3307 -u safegate -p -e "DROP DATABASE safegate; CREATE DATABASE safegate CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
& $m -h 127.0.0.1 -P 3307 -u safegate -p --default-character-set=utf8mb4 safegate -e "source backups/<tệp>.sql"
.venv\Scripts\alembic.exe current          # phải ra đúng phiên bản lúc sao lưu
```

Đường dẫn sau `source` dùng dấu `/`. Phải xoá rồi tạo lại CSDL: nạp đè thì các bảng mới của migration hỏng vẫn còn, lần nâng cấp sau báo
bảng đã tồn tại.
