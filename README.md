# SafeSite-AI

Đồ án tốt nghiệp: **hệ thống quản lý và chấm công công nhân tại công trường, tích hợp kiểm tra trang bị
bảo hộ lao động bằng thị giác máy tính**.

**SafeGate** (DE_TAI.md phiên bản 2): một camera tại cổng vừa **nhận diện khuôn mặt** để biết công nhân là ai
(YuNet + SFace của OpenCV), vừa kiểm tra **mũ bảo hộ và áo phản quang** (YOLO11s); đủ bảo hộ thì tự động ghi công.
Mô tả đầy đủ, phạm vi, các giai đoạn nước rút F1–F4 nằm ở [DE_TAI.md](DE_TAI.md).

## Trạng thái

- [x] Giai đoạn 0: rà soát code cũ
- [x] Giai đoạn 1a: dọn code hướng cũ (đã xoá hẳn ngày 01/11, còn trong lịch sử git), file cấu hình chung, tra lớp theo
      tên, ghim thư viện
- [ ] Giai đoạn 1b: dịch vụ AI chế độ cổng
  - [x] 1b-1: `evaluate_frames` (thuật toán mục 5) + test bằng box giả
  - [x] 1b-2: luồng đọc camera, `check`, vùng kiểm tra tỷ lệ 0–1, script chạy thử; chạy thật với webcam
  - [x] Đọc được camera điện thoại qua Wi-Fi (DroidCam 1280x720: ~18 khung/lượt, ~85 ms/khung)
  - [x] Chạy thử tại cổng với điện thoại dựng dọc (`--rotate 90`): đủ đồ, thiếu mũ, thiếu áo, 2 người, mũ két
  - [ ] Quay video các tình huống (dùng lại cho Giai đoạn 2); kéo mép vùng sát mép hình trong `define_zone.py` (để sau)
- [ ] Giai đoạn 2: script đánh giá trên video
  - [x] Bản rút gọn: tạo file đáp án từ tên video, đánh giá (tỷ lệ đúng, ma trận nhầm lẫn, precision/recall
        vi phạm, KHONG_XAC_DINH, thời gian), so sánh imgsz 640/960
  - [x] Chạy trên bộ video tự quay `cong_gia_v1` (43 video, imgsz 640: 38/43 đúng, precision vi phạm 100%,
        recall 90.9%), xem [docs/ket_qua_danh_gia_cong_v1.md](docs/ket_qua_danh_gia_cong_v1.md)
  - [ ] Mở rộng bộ video (ngược sáng, thiếu sáng, mũ vải...), hiệu chỉnh ngưỡng
- [x] **F1. Khuôn mặt + vòng lặp cổng (phần AI)**: `src/face/` (YuNet, SFace, gắn mặt với người trong vùng, đếm mặt,
      so khớp), `src/gate/` (kết hợp + luật `nhieu_mat`, máy trạng thái, một lượt, vòng lặp cổng), đăng ký mẫu,
      `run_gate.py`, `evaluate_faces.py`. Bộ `cong_gia_v1` (cùng 18 khung): bảo hộ 38/43 → 40/43 sau luật `nhieu_mat`
- [x] **F2. Backend + CSDL**: ứng dụng FastAPI `app/` (SQLAlchemy 2: **MySQL 8 / MariaDB**, chạy được cả SQLite, PostgreSQL),
      đăng nhập, API JSON (công nhân, tổ đội, mẫu mặt, lượt kiểm tra, bảng công, chấm công thủ công, tổng quan), WebSocket
      `/ws/events`, luồng hình `/stream/gate`, vòng lặp cổng chạy nền trong ứng dụng, `scripts/seed_demo.py`
- [x] **F3. Giao diện web** (Jinja2 + Bootstrap 5 + JavaScript thuần, chạy không cần mạng): Tổng quan, Màn hình cổng
      (toàn màn hình, đọc thông báo bằng giọng tiếng Việt), Công nhân + chi tiết (đồng ý, chụp/tải mẫu mặt), Tổ đội,
      Lịch sử kiểm tra, Bảng công ngày/tháng (xuất Excel), Ca làm. Nay là **giao diện dự phòng** ở `/cu/`
- [x] **Giao diện chính mới (React)** trong `frontend/`: cùng các chức năng trên + Cấu hình cổng, nối dữ liệu thật của backend
- [ ] F4. Đánh giá `cong_gia_v2` + hoàn thiện demo

## Cài đặt (Windows, Python 3.13)

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

File model **không nằm trong git**. Chép thư mục `ppe_s` (kết quả train trên Colab) vào `weights\`, sao cho có
`weights\ppe_s\weights\best.pt`. Cách train và kết quả model: [docs/huong_dan_train_ppe.md](docs/huong_dan_train_ppe.md),
[docs/ket_qua_model_ppe.md](docs/ket_qua_model_ppe.md).

## Ứng dụng web (F2, F3)

**CSDL MySQL 8 / MariaDB** (máy demo: MariaDB 12.2, cổng 3307). Tạo một lần bằng HeidiSQL (thay `MAT_KHAU`):
```sql
CREATE DATABASE safegate CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'safegate'@'localhost' IDENTIFIED BY 'MAT_KHAU';
GRANT ALL PRIVILEGES ON safegate.* TO 'safegate'@'localhost';
```

```
copy .env.example .env                                   # 1. điền DATABASE_URL (mật khẩu MySQL), SECRET_KEY, ADMIN_PASSWORD
.venv\Scripts\python.exe scripts\seed_demo.py --source 0 --zone ca_khung        # 2. tạo bảng (alembic upgrade head), tài khoản admin, cổng (webcam), ca, tổ đội
cd frontend; npm install; npm run build; cd ..                                   # 3. build giao diện React một lần (cần Node 18+)
.\web                                                                            # 4. chạy (web.bat); mở http://127.0.0.1:8000 (Ctrl+C: dừng)
```

### Giao diện React (`frontend/`): hai cách chạy

Công nghệ: React 18 + Vite 6, react-router 6, react-bootstrap (Bootstrap 5), TanStack Query, axios. Giao diện v2: trang quản lý
nền sáng, màn hình cổng nền tối; font Be Vietnam Pro 5.3.0 (`@fontsource/be-vietnam-pro`, OFL) và icon Lucide 1.57.0
(`lucide-react`, ISC) để trong bản build, không dùng CDN hay Google Fonts, không dùng emoji. Frontend chỉ gọi đường dẫn tương đối
(`/api/...`, `/ws/events`, `/stream/gate`), không mở thẳng URL camera (DroidCam chỉ nhận một kết nối).

| | Chế độ phát triển (sửa giao diện) | **Chế độ demo** (hôm thi) |
|---|---|---|
| Lệnh | cửa sổ 1: `.\web` · cửa sổ 2: `cd frontend; npm run dev` | `.\web` (đã `npm run build` trước) |
| Mở | `http://localhost:3000` (Vite chuyển `/api`, `/ws`, `/stream`, `/docs`, `/cu` sang cổng 8000) | `http://127.0.0.1:8000` |
| Cần Node | có | **không** (FastAPI phục vụ `frontend\dist`) |

- Sửa code giao diện xong muốn dùng ở chế độ demo thì chạy lại `npm run build` (FastAPI đọc `frontend\dist` lúc có yêu cầu,
  không cần khởi động lại). Chưa build thì `http://127.0.0.1:8000` tự chuyển sang giao diện dự phòng `/cu/`.
- Trang: `/` Tổng quan · `/man-hinh-cong` Màn hình cổng (loa luôn bật, xem dưới; nên mở bằng Microsoft Edge vì có sẵn
  giọng tiếng Việt "Microsoft An") · `/cong-nhan` (+ chi tiết: đồng ý, chụp / tải mẫu mặt) · `/to-doi` · `/lich-su` · `/bang-cong`
  (chấm công thủ công) · `/bang-cong-thang` (xuất Excel) · `/cau-hinh-ca` · `/cau-hinh-cong` (nguồn camera, góc xoay, vùng kiểm tra).
- **Màn hình cổng, loa luôn bật**: không có nút tắt loa. Trình duyệt chỉ cho trang phát tiếng khi đã có người chạm vào trang,
  nên ở máy đặt tại cổng hãy mở bằng **`.\cong`** (cong.bat, chạy sau `.\web`): Edge toàn màn hình (kiosk) với tham số cho phép
  tự phát tiếng, loa bật ngay khi mở. `cong.bat` dùng hồ sơ Edge riêng `data\edge_cong\` (không đưa lên git), lần đầu phải đăng
  nhập trong cửa sổ đó; thoát: Alt+F4. Cách khác: trong Edge vào `edge://settings/content/mediaAutoplay`, thêm
  `http://127.0.0.1:8000` vào mục Cho phép. Nếu trình duyệt vẫn chặn, màn hình hiện dòng chữ vàng "Chạm vào màn hình một lần
  để bật loa": chạm (hoặc bấm phím) bất kỳ đâu một lần là loa bật.
- **Giao diện dự phòng** (Jinja2, F3) vẫn giữ ở `http://127.0.0.1:8000/cu/` (đăng nhập `/cu/login`), dùng khi giao diện React gặp sự cố.
  Bootstrap và file tĩnh của nó nằm trong `app\static\`.
- Kiểm thử giao diện tự động (Playwright, chạy trên Edge có sẵn trong máy, cần backend đang chạy ở chế độ demo):
  ```
  cd frontend
  $env:SAFEGATE_PASSWORD = "<ADMIN_PASSWORD trong .env>"; npm run test:ui; Remove-Item Env:SAFEGATE_PASSWORD
  ```
- **Trước buổi demo**: `seed_demo.py --reset` (xoá sạch CSDL, ảnh lượt, ảnh mẫu mặt rồi tạo lại dữ liệu ban đầu; hỏi xác nhận).
  Chỉ chạy được với CSDL có chữ `test` hoặc `demo` trong tên (SQLite: tên tệp). CSDL thật `safegate` bị chặn hẳn, không xoá gì.
  Muốn demo trên CSDL sạch: tạo CSDL riêng, ví dụ `test_demo` (tài khoản `safegate` đã có quyền trên các CSDL `test_...`), rồi trỏ
  `DATABASE_URL` tới đó.
  và chỉnh giờ ca cho hợp giờ thi: `seed_demo.py --ca 13:00-17:00` (hoặc trang Ca làm). Chống quét trùng mặc định 10 phút; khi
  demo nên đặt 1 phút ở trang Cấu hình ca (`PATCH /api/ca-lam` `phut_chong_trung`).
- **Xem thử vi phạm, biên bản, thông báo với dữ liệu mẫu** (DA6), không đụng CSDL và thư mục thật:
  ```
  .venv\Scripts\python.exe scripts\seed_demo.py --csdl-demo --vi-pham-demo --reset   # tạo lại CSDL test_baocao_demo và data\demo\, hỏi xác nhận
  .venv\Scripts\python.exe docs\bao_cao\cong_cu\demo_server.py                       # http://127.0.0.1:8013, Ctrl+C: dừng
  ```
  Có 6 tài khoản: `quantri`, `chihuy`, `giamsat`, `totruong`, `nhansu`, `baove`; mật khẩu là `DEMO_PASSWORD` trong `.env`, không có thì lệnh đầu in ra một
  lần. Máy chủ này không mở camera, không gửi Zalo. Nên mở bằng cửa sổ InPrivate để không lẫn phiên đăng nhập với cổng 8000. Ngày của dữ liệu tính
  từ lúc tạo, để quá vài ngày thì chạy lại lệnh đầu cho biểu đồ 7 ngày có đủ cột.
- **Mở Edge sớm khi trình diễn**: mở Edge và các trang cần dùng trước ít nhất 10 phút, hoặc xem trang Giám sát bằng Chrome.
  Hồ sơ Edge mới làm một dịch vụ của Windows bận khoảng 3 phút, bắt đầu hơn 1 phút sau khi mở; trong lúc đó giám sát chậm hẳn
  (`docs/VIEC_TREO.md` việc 12).
- **Trước ngày bảo vệ**: chạy `.\cong` một lần (sau `.\web`), đăng nhập và để mở ít nhất 10 phút, vì cửa sổ này dùng hồ sơ Edge riêng,
  lần đầu là hồ sơ mới.
- **Chấm công v2** (phiên vào-ra, phép, nhật ký, Việc cần xử lý): quy tắc trong `docs/LOGIC_CHAM_CONG.md`; thử bằng
  `.venv\Scripts\python.exe scripts\kich_ban_cham_cong.py`.
- **Cấu trúc CSDL đổi bằng Alembic** (từ DA0, 22/12/2026; quy ước trong `migrations/README.md`). CSDL ở phiên bản cũ thì ứng
  dụng không khởi động, báo "CSDL đang ở phiên bản X, cần chạy alembic upgrade head (nhớ sao lưu trước)". Cách làm: sao lưu,
  rồi `.venv\Scripts\alembic.exe upgrade head`, không cần xoá dữ liệu. CSDL tạo trước 22/12/2026 (chưa có bảng
  `alembic_version`): lời báo lỗi in kèm cách làm (sao lưu rồi `alembic stamp 0001_moc_goc`).
- **Sao lưu / khôi phục CSDL** (MariaDB / MySQL): `.venv\Scripts\python.exe scripts\sao_luu_csdl.py` ghi
  `backups\<tên CSDL>_<ngày_giờ>.sql` (thư mục `backups\` không đưa lên git vì có dữ liệu công nhân). Thử khôi phục:
  `scripts\khoi_phuc_csdl.py --tep backups\<tệp>.sql --csdl test_khoi_phuc` (chỉ cho CSDL có chữ `test` hoặc `khoi_phuc`
  trong tên, không bao giờ ghi đè `safegate`; in bảng so số dòng từng bảng với CSDL gốc). Lệnh này chỉ sao lưu CSDL: biên bản
  (PDF, ảnh, bản đã ký) nằm trong `data\bien_ban\`, chép thư mục này cùng lúc.
- Thử API ở `http://127.0.0.1:8000/docs` (đăng nhập trước). Luồng hình: `/stream/gate`. Sự kiện từng lượt: WebSocket `/ws/events`.
- Đổi nguồn hình của cổng: `seed_demo.py --source <0 | URL điện thoại | file video> [--zone <tên vùng trong configs\gates.yaml>]`
  rồi gọi `POST /api/cong/khoi-dong-lai` (hoặc khởi động lại ứng dụng). Nhanh hơn: đặt `GATE_SOURCE=...` trong `.env`.
  Demo dự phòng: `--source data\raw\cong_gia_v1\du_do_01.mp4 --zone cong_gia_v1` (video tự lặp lại).
- Nhập mẫu khuôn mặt từ thư mục ảnh `<thư_mục>\<mã_công_nhân>\*.jpg`: `seed_demo.py --faces <thư_mục>` (công nhân phải có sẵn
  và đã ghi nhận đồng ý; thêm `--dong-y` nếu đã có giấy đồng ý).
- Đổi hệ CSDL chỉ cần sửa `DATABASE_URL`: SQLite `sqlite:///data/safegate.db`, PostgreSQL
  `postgresql+psycopg://user:MAT_KHAU@localhost:5432/safegate`. Bảng tạo tự động khi khởi động.
- **Chạy toàn bộ test trên MySQL / MariaDB thật** (mặc định test dùng SQLite trong bộ nhớ). Dùng CSDL **riêng** có chữ `test`
  trong tên, vì test xoá sạch các bảng (MariaDB mặc định cho mọi tài khoản tạo CSDL tên `test_...`):
  ```
  $env:TEST_DATABASE_URL = "mysql+pymysql://safegate:MAT_KHAU@127.0.0.1:3307/test_safegate?charset=utf8mb4"
  .venv\Scripts\python.exe -m unittest discover -s tests
  Remove-Item Env:TEST_DATABASE_URL
  ```

## Cấu hình

Mọi tham số nằm trong [configs/settings.yaml](configs/settings.yaml): đường dẫn model, `imgsz`, `conf`, `iou`,
vùng đầu/thân, các ngưỡng của thuật toán kiểm tra tại cổng, thư mục lưu ảnh. Lớp của model được tra **theo tên**
(`Person`, `Hardhat`, `Safety-Vest`). Model thiếu tên lớp nào thì chương trình báo lỗi và dừng.

## Giấy phép mô hình nhận dạng khuôn mặt

Giai đoạn đồ án (từ 23/12/2026) dùng **w600k_r50** của InsightFace `buffalo_l` làm bộ nhận dạng mặc định
(`face.recognizer: w600k_r50`, chạy bằng OpenVINO). Mô hình này có **giấy phép chỉ cho nghiên cứu phi thương mại**.
Đồ án là mục đích học tập nên được dùng.

**Triển khai thương mại:** đổi `face.recognizer` về `sface` trong `configs/settings.yaml` (SFace của OpenCV,
Apache-2.0), rồi tạo lại vector từ ảnh mẫu đã lưu
(`.venv\Scripts\python.exe scripts\tao_lai_vector.py --mo-hinh sface`); hoặc mua giấy phép của InsightFace. Ứng
dụng ghi một dòng log nhắc giấy phép mỗi lần khởi động với w600k_r50. Nguồn, SHA-256 và giấy phép của từng mô hình:
[weights/NGUON_MO_HINH.md](weights/NGUON_MO_HINH.md).

## Chạy

```
# Kiểm thử tự động
.venv\Scripts\python.exe -m unittest discover -s tests -v

# Chế độ cổng. Nguồn hình (--source): file video, số webcam (0) hoặc URL điện thoại (http://.../video)
.venv\Scripts\python.exe scripts\define_zone.py --source 0 --gate cong_1                  # 1. vẽ vùng kiểm tra (tỷ lệ 0–1) -> configs\gates.yaml
.venv\Scripts\python.exe scripts\run_checkpoint.py --source 0 --gate cong_1 --rounds 3    # 2. chạy check(), ảnh + JSON -> runs\checkpoint\
# Hình bị nằm ngang (điện thoại dựng dọc): thêm --rotate 90 khi vẽ vùng; góc lưu cùng vùng, --gate tự xoay theo

# Đánh giá trên video (Giai đoạn 2). Tên file theo quy ước: du_do_01.mp4, thieu_mu_01.mp4, hai_nguoi_01.mp4,
# nguoc_sang_du_do_01.mp4... (danh sách đầy đủ trong configs\settings.yaml, mục evaluation)
.venv\Scripts\python.exe scripts\make_answers.py --videos <thu_muc_video>                 # 1. tạo dap_an.csv, kiểm tra và sửa tay
.venv\Scripts\python.exe scripts\define_zone.py --source <thu_muc_video>\du_do_01.mp4 --gate cong_video   # 2. vẽ vùng
.venv\Scripts\python.exe scripts\evaluate_videos.py --videos <thu_muc_video> --gate cong_video --imgsz 640   # 3. -> runs\eval\
.venv\Scripts\python.exe scripts\evaluate_videos.py --videos <thu_muc_video> --gate cong_video --imgsz 960

# Khuôn mặt + cổng (F1). Mô hình khuôn mặt (YuNet, SFace, w600k_r50, MiniFASNet...) tải 1 lần vào weights\face\
# (không commit). w600k_r50: giấy phép phi thương mại, xem mục "Giấy phép mô hình nhận dạng khuôn mặt"
.venv\Scripts\python.exe scripts\download_face_models.py
.venv\Scripts\python.exe scripts\enroll_from_images.py --camera 0 --code ME --count 5     # đăng ký mặt từ webcam (hoặc --images <thu_muc>\<ma>\*.jpg)
.venv\Scripts\python.exe scripts\run_gate.py --source 0                                   # vòng lặp cổng, cửa sổ OpenCV (q: thoát)
.venv\Scripts\python.exe scripts\run_gate.py --source data\raw\cong_gia_v1\du_do_01.mp4 --gate cong_gia_v1
.venv\Scripts\python.exe scripts\evaluate_faces.py --videos data\raw\cong_gia_v1 --answers data\annotations\cong_gia_v1.csv --gate cong_gia_v1
# Dữ liệu khuôn mặt (data\face\, data\anh_dang_ky\) là dữ liệu sinh trắc học: chỉ để trên máy, không đưa lên git

# Menu demo (báo cáo tiến độ): chọn số thay vì gõ lệnh dài. Cấu hình ở mục demo trong configs\settings.yaml
.\demo
```

Dùng điện thoại làm camera: cài DroidCam (hoặc IP Webcam), điện thoại và máy tính chung một mạng Wi-Fi, rồi nhập URL
dạng `http://<IP điện thoại>:4747/video` vào ô "Nguồn camera" ở trang Cấu hình cổng. URL có mật khẩu thì đặt
`GATE_SOURCE` trong `.env`.

## Cấu trúc

```
configs/   settings.yaml (cấu hình chung), gates.yaml (vùng kiểm tra, tạo bởi define_zone), data_ppe.yaml (dataset)
app/       ứng dụng web FastAPI: main.py, config.py (.env), db.py, models.py (các bảng), auth.py, gate_service.py (cổng chạy nền),
           events.py (WebSocket), services/ (nhan_dien, dang_ky_mat, cham_cong, luot, cong_nhan, bao_cao),
           routers/ (api, pages = giao diện cũ /cu, frontend = phục vụ bản build React, ws, stream),
           templates/ + static/ (giao diện cũ Jinja2, Bootstrap 5.3.3)
frontend/  giao diện chính React + Vite: src/api (gọi API), src/lib (WebSocket, định dạng ngày giờ, nhãn), src/pages (từng trang),
           tests/ (Playwright). node_modules/, dist/ không commit
src/       config.py, checkpoint/ (kiểm tra bảo hộ: camera, evaluate, check), face/ (YuNet, SFace, phân tích mặt,
           so khớp, đăng ký), gate/ (kết hợp, máy trạng thái, một lượt, vòng lặp cổng), detection/, ppe/ (luật vùng
           đầu/thân), zone/, evaluation/, utils/
scripts/   công cụ chạy thử, vẽ vùng, đánh giá, tạo dữ liệu demo, train
tests/     kiểm thử tự động (unittest)
docs/      logic chấm công (LOGIC_CHAM_CONG.md), hướng dẫn train, kết quả model, kết quả đánh giá tại cổng
weights/   model đã train (không commit)
data/      video, ảnh lượt (anh_luot), ảnh mẫu mặt (anh_mau_mat), CSDL SQLite nếu dùng: không commit
```
