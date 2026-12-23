**DA2: phân quyền 6 vai trò, quản lý tài khoản, duyệt phép, nhật ký hệ thống.** Hiện nay ai đăng nhập cũng làm được mọi thứ (`docs/bao_cao/03_API_VA_GIAO_DIEN.md` mục 6). Công trường thật có nhiều người với trách nhiệm khác nhau; giảng viên muốn quản lý chuyên sâu hơn.
Làm phân quyền **trước** các module quản lý mới (DA3, DA6, DA7) để các trang mới có quyền ngay từ đầu.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 5 (ma trận quyền), 6.4 (phép có duyệt), 7, 11; code `app/auth.py`, `app/routers/*.py`, `app/services/phep.py`, `app/services/bao_cao.py` (`viec_can_xu_ly`), `app/services/cham_cong.py` (`tinh_tu_du_lieu`), `frontend/src/store`, `components/layout/`, `api/endpoints.js`.
- 350 test cũ và test DA0, DA1 vẫn OK trên SQLite và MariaDB. **Không sửa kỳ vọng của test cũ.** Test cũ đăng nhập bằng tài khoản quản trị nên phải vẫn chạy được mọi thao tác.
- Đổi CSDL bằng Alembic, có `downgrade`; sao lưu CSDL thật trước khi `upgrade`.
- Không đưa mật khẩu vào git, tài liệu, log. Không in mật khẩu ra log ứng dụng.
- Chỉ một mình bạn sửa `frontend/`. Giao diện theo hệ thống thiết kế v2.
- Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. CSDL (migration `0003_phan_quyen`)

- `users`: thêm `team_id` (khoá ngoại `teams`, NULL được; bắt buộc khi vai trò là `to_truong`), `telegram_chat_id` (chuỗi, NULL được; dùng ở DA6), `doi_mat_khau_luc` (thời điểm UTC). Dữ liệu cũ: `role = 'admin'` → `quan_tri`. Code **vẫn coi `admin` là `quan_tri`** để test cũ và phần chuẩn bị dữ liệu của chúng không phải đổi. `teams.leader_name` giữ nguyên làm tên hiển thị; quyền tổ trưởng chỉ dựa vào `users.team_id`.
- `phep`: thêm `nguoi_duyet` (khoá ngoại `users`), `thoi_diem_duyet`, `ly_do_tu_choi`. `trang_thai` thêm `cho_duyet`, `tu_choi`; dòng cũ giữ `da_duyet` / `huy`.
- Bảng mới `nhat_ky_he_thong`: `id`, `user_id`, `hanh_dong` (chuỗi ngắn, ví dụ `tao_tai_khoan`, `doi_vai_tro`, `khoa_tai_khoan`, `dat_lai_mat_khau`, `sua_cau_hinh_cong`, `sua_ca`), `doi_tuong` (tên bảng), `doi_tuong_id`, `gia_tri_cu`, `gia_tri_moi` (chữ để đọc, **không chứa mật khẩu hay vector**), `thoi_diem`. Chỉ mục theo `thoi_diem`, `doi_tuong`.

## 2. Ma trận quyền ở backend

1. `app/quyen.py`:
   - hằng số 6 vai trò và tên tiếng Việt (Quản trị, Ban chỉ huy, Giám sát an toàn, Tổ trưởng, Nhân sự, Bảo vệ);
   - danh sách mã quyền (ví dụ `cong_nhan.xem`, `cong_nhan.sua`, `mau_mat.quan_ly`, `cham_cong.xem`, `cham_cong.sua`, `phep.de_nghi`, `phep.duyet`, `tai_khoan.quan_ly`, `cau_hinh.sua`, `luot.danh_gia`, `bao_cao.xem`…) và **ma trận đúng như `DE_TAI_DO_AN.md` mục 5**. Quyền của các module chưa có (chứng chỉ, sức khoẻ, giám sát, vi phạm, tăng ca, phân ca) khai báo luôn để các giai đoạn sau dùng;
   - `co_quyen(user, ma)`, dependency FastAPI `yeu_cau(ma)` trả 403 `{"detail": "Bạn không có quyền <mô tả quyền>"}`;
   - phạm vi tổ: `pham_vi_to(user)` trả `None` (mọi tổ) hoặc id tổ; hàm lọc truy vấn công nhân, bảng công, lượt, phép theo tổ. Tổ trưởng mở công nhân tổ khác → 403 "Công nhân này không thuộc tổ của bạn".
2. Gắn `yeu_cau(...)` cho **mọi** đường dẫn trong `app/routers/api.py`, `/stream/gate`, `/ws/events` (kiểm tra trong hàm như hiện nay), `/docs`. Trang giao diện cũ `/cu/...`: chỉ `quan_tri`.
3. **Test bao phủ đường dẫn:** duyệt mọi route bắt đầu bằng `/api` của ứng dụng; route nào không có `yeu_cau(...)` và không nằm trong danh sách công khai (`/api/dang-nhap`, `/api/dang-xuat`) thì test hỏng. Cách nhận biết dependency: gắn thuộc tính đánh dấu vào hàm do `yeu_cau` tạo ra.
4. Mỗi request kiểm tra `is_active` của tài khoản: khoá tài khoản thì phiên đang mở mất hiệu lực ngay (401).
5. `/api/toi` trả thêm `vai_tro`, `ten_vai_tro`, `quyen` (danh sách mã), `to` ({id, tên} hoặc null).

## 3. Tài khoản

1. API (quyền `tai_khoan.quan_ly`): `GET/POST /api/tai-khoan`, `PATCH /api/tai-khoan/{id}` (họ tên, vai trò, tổ, Telegram chat id), `POST /api/tai-khoan/{id}/khoa`, `POST /api/tai-khoan/{id}/mo-khoa`, `POST /api/tai-khoan/{id}/dat-lai-mat-khau` (sinh mật khẩu tạm ngẫu nhiên, **trả về một lần** trong phản hồi, bắt đổi khi đăng nhập lần sau).
2. `POST /api/toi/doi-mat-khau` {mat_khau_cu, mat_khau_moi}: tối thiểu 8 ký tự, khác mật khẩu cũ; cập nhật `doi_mat_khau_luc`.
3. Từ chối (400, câu tiếng Việt): trùng tên đăng nhập; vai trò `to_truong` thiếu tổ; tự khoá chính mình; khoá hoặc hạ vai trò **quản trị cuối cùng** còn hoạt động.
4. Mọi thao tác ghi `nhat_ky_he_thong` (không ghi mật khẩu). Sửa cấu hình cổng và ca làm hiện có cũng ghi nhật ký này.
5. `scripts/seed_demo.py --tai-khoan-demo`: tạo 6 tài khoản mẫu (mỗi vai trò một, tổ trưởng gắn tổ mẫu) **chỉ trên CSDL demo/test**; mật khẩu lấy từ biến `DEMO_PASSWORD` trong `.env`, không có thì sinh ngẫu nhiên và in ra màn hình **một lần**.

## 4. Phép có duyệt (`DE_TAI_DO_AN.md` mục 6.4)

1. `them_phep`: người tạo có `phep.duyet` → `da_duyet` ngay (giữ hành vi cũ, test P1–P9 không đổi); chỉ có `phep.de_nghi` (tổ trưởng) → `cho_duyet`, chỉ cho công nhân tổ mình.
2. Hàm mới `duyet_phep`, `tu_choi_phep` (bắt buộc lý do); `huy_phep` áp dụng cho `cho_duyet` và `da_duyet`. Mỗi bước một dòng `nhat_ky_cham_cong` (`duyet_phep`, `tu_choi_phep`) và tính lại ngày.
3. **Chỉ phép `da_duyet` có tác dụng** với trạng thái ngày, phút, công quy đổi. Kiểm tra mọi chỗ đang đọc bảng `phep` (`tinh_tu_du_lieu`, `viec_can_xu_ly`, báo cáo, Excel, API ngày công): chỗ nào đang lọc "khác `huy`" thì đổi thành "bằng `da_duyet`". Liệt kê các chỗ đã sửa trong báo cáo.
4. API: `POST /api/phep/{id}/duyet`, `POST /api/phep/{id}/tu-choi` {ly_do}. `GET /api/phep` thêm lọc `trang_thai`.
5. Việc cần xử lý: loại mới `phep_cho_duyet` (chỉ hiện với người có `phep.duyet`). Ngày vắng có phép đang chờ duyệt: vẫn là `vang`, mô tả thêm "có phép đang chờ duyệt".
6. Việc cần xử lý và số trên menu **lọc theo quyền và tổ** của người xem. Giữ yêu cầu hiệu năng cũ (truy vấn gộp, không tăng theo số công nhân × số ngày).

## 5. Giao diện

1. Menu và nút hiện theo `quyen` từ `/api/toi`; backend vẫn là nơi chặn. Gặp 403 thì hiện thông báo góc màn hình bằng câu của backend.
2. Thanh trên: tên, **nhãn vai trò**, tổ (nếu là tổ trưởng); menu tài khoản có "Đổi mật khẩu". Phải đổi mật khẩu (sau khi đặt lại) thì mở hộp đổi mật khẩu trước khi vào trang khác.
3. Trang mới **Tài khoản** (`/tai-khoan`, chỉ quản trị): bảng tài khoản (tên, vai trò, tổ, trạng thái, lần đổi mật khẩu), thêm, sửa, khoá / mở khoá, đặt lại mật khẩu (hiện mật khẩu tạm một lần, có nút sao chép).
4. Trang mới **Nhật ký hệ thống** (`/nhat-ky`, chỉ quản trị): lọc theo ngày, người, loại thao tác.
5. Phép: nhãn "Chờ duyệt", "Đã duyệt", "Từ chối", "Đã huỷ"; nút Duyệt / Từ chối ở Việc cần xử lý (lọc "Phép chờ duyệt") và tab Phép của công nhân. Tổ trưởng mở `LeaveModal` thì có dòng "Phép sẽ chờ ban chỉ huy hoặc nhân sự duyệt".
6. Bảo vệ đăng nhập thì vào thẳng Màn hình cổng.
7. `npm run build`; thêm kịch bản Playwright: đăng nhập lần lượt 6 vai trò (CSDL demo), kiểm tra các mục menu đúng ma trận, mở một trang bị cấm bằng đường dẫn trực tiếp thì thấy thông báo không có quyền.

## 6. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| Q1 | Test bao phủ đường dẫn (mục 2.3) | Mọi route `/api` có quyền hoặc là công khai |
| Q2 | Bảng kiểm tra theo ma trận: với mỗi vai trò gọi một API đại diện cho từng quyền | 200 / 403 đúng ma trận mục 5 |
| Q3 | Tổ trưởng: danh sách công nhân, bảng công ngày, lượt, phép | Chỉ thấy tổ mình |
| Q4 | Tổ trưởng mở chi tiết công nhân tổ khác | 403 đúng câu |
| Q5 | Bảo vệ: xem lượt hôm nay được, lượt hôm qua và bảng công thì 403 | Đúng |
| Q6 | Nhân sự xem chi tiết khuôn mặt được; ban chỉ huy bị 403 | Đúng |
| Q7 | Khoá tài khoản khi đang đăng nhập | Request kế tiếp 401 |
| Q8 | Khoá / hạ vai trò quản trị cuối cùng; tự khoá mình | 400, không đổi dữ liệu |
| Q9 | Đặt lại mật khẩu | Mật khẩu tạm dùng được một lần, bắt đổi; nhật ký không chứa mật khẩu |
| Q10 | Tổ trưởng thêm phép | `cho_duyet`; trạng thái ngày chưa đổi |
| Q11 | Nhân sự duyệt phép đó | `da_duyet`; ngày tính lại (ví dụ `vang` → `nghi_phep`); 1 dòng nhật ký `duyet_phep` |
| Q12 | Từ chối không lý do / có lý do | 400 / `tu_choi`, ngày không đổi |
| Q13 | Quản trị thêm phép | `da_duyet` ngay (như cũ); P1–P9 không đổi |
| Q14 | Việc cần xử lý theo vai trò | Người không có `phep.duyet` không thấy `phep_cho_duyet`; tổ trưởng chỉ thấy tổ mình |
| Q15 | Migration `0003` upgrade / downgrade, `admin` → `quan_tri` | Đúng trên SQLite và MariaDB |
| Q16 | `/api/toi` | Có vai trò, danh sách quyền, tổ |

## 7. Báo cáo cuối DA2 (rồi dừng chờ mình xác nhận)

- Các tệp đã đổi; migration; đã sao lưu và `upgrade` CSDL thật chưa.
- Bảng ma trận quyền **sinh ra từ `app/quyen.py`** (để mình so với `DE_TAI_DO_AN.md`), dán vào `docs/bao_cao/03_API_VA_GIAO_DIEN.md` mục 6.
- Danh sách chỗ đã đổi điều kiện lọc phép (mục 4.3).
- Số test trước / sau; Playwright; ảnh trang Tài khoản, menu của 3 vai trò khác nhau.
- Cập nhật `docs/LOGIC_CHAM_CONG.md` mục 12.2 (phép có duyệt) và 14.2 (loại việc mới). Commit.
