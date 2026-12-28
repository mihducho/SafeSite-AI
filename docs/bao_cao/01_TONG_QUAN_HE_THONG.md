# Tổng quan hệ thống SafeGate

Tổng hợp từ code nhánh `main`, cấu hình và kết quả chạy thật ngày 02/11/2026. Tên file, lớp, hàm giữ đúng như trong code.

**SafeGate** (thư mục dự án `SafeSite-AI`): chấm công bằng khuôn mặt kết hợp kiểm tra trang bị bảo hộ tại cổng công trường.

## 1. Kiến trúc thực tế

### 1.1. Thành phần và tiến trình

| Thành phần | Chạy ở đâu | Việc làm |
|---|---|---|
| Camera | Điện thoại chạy DroidCam, nối Wi-Fi tới laptop. Cũng nhận webcam hoặc file video. | Phát hình. DroidCam chỉ cho **một** kết nối, nên chỉ `CameraReader` mở URL; mọi trang web lấy hình qua `/stream/gate`. |
| Ứng dụng web | **Một tiến trình** Python: `uvicorn app.main:app --port 8000` (`web.bat`). | API, WebSocket, luồng hình, vòng lặp cổng, AI, phục vụ giao diện đã build. |
| MariaDB | Tiến trình riêng, cổng 3307, CSDL `safegate`. | Lưu dữ liệu. |
| Trình duyệt | Máy quản lý, và màn hình đặt ở cổng (Edge kiosk mở bằng `cong.bat`). | Chạy React, gọi API, nhận sự kiện WebSocket. |

Bên trong tiến trình ứng dụng:

| Luồng | Tên trong code | Việc làm |
|---|---|---|
| Event loop asyncio | uvicorn | API bất đồng bộ, `/ws/events`, `/stream/gate`, `watch_gate_status` (0,2 giây một lần), `quet_dinh_ky` (`quet_thieu_gio_ra_phut` = 5 phút một lần). |
| Threadpool | starlette | Các API viết bằng `def`, `gate.render_frame`, tác vụ đánh dấu thiếu giờ ra. |
| Luồng khởi động cổng | `gate-boot` (`GateService._boot`) | Đọc bảng `gates`, nạp YOLO rồi YuNet, SFace, mở camera. Xong thì kết thúc. |
| Luồng đọc camera | `camera-<nhãn nguồn>` (`CameraReader._run`) | Đọc khung liên tục, chỉ giữ khung mới nhất. |
| Vòng lặp cổng | `gate-worker` (`GateWorker._loop`) | Máy trạng thái, chạy các lượt kiểm tra, gọi `GateService._on_result`. |

Nạp hai bộ YuNet + SFace riêng: một cho vòng lặp cổng (`load_gate_models`), một cho đăng ký khuôn mặt (`enroll_models`), vì hai luồng dùng chung một bộ OpenCV không an toàn. Vòng lặp cổng không chặn web: mô hình hoặc camera lỗi thì web vẫn chạy và cán bộ vẫn chấm tay được.

### 1.2. Sơ đồ thành phần

```mermaid
flowchart LR
  CAM["Camera điện thoại<br/>DroidCam / webcam / file video"]
  subgraph APP["Tiến trình uvicorn (app.main:app, cổng 8000)"]
    READER["CameraReader<br/>luồng đọc camera"]
    WORKER["GateWorker<br/>máy trạng thái"]
    ROUND["GateRound<br/>YOLO11s + YuNet + SFace"]
    SVC["GateService._on_result<br/>xu_ly_luot"]
    ND["NhanDien<br/>so khớp mẫu"]
    CC["cham_cong.py + tinh_cong.py<br/>vào / ra, phiên, công"]
    BC["Broadcaster<br/>sự kiện"]
    API["Router: /api, /ws/events, /stream/gate"]
    STATIC["frontend_router<br/>phục vụ frontend/dist"]
  end
  DB[("MariaDB 12.2.2<br/>CSDL safegate")]
  FILES[("data/anh_luot<br/>data/anh_mau_mat")]
  WEB["Trình duyệt<br/>React + Vite"]
  CAM --> READER --> WORKER --> ROUND --> SVC
  SVC --> ND --> DB
  SVC --> CC --> DB
  SVC --> FILES
  SVC --> BC --> API
  READER -->|khung mới nhất| API
  API <-->|JSON, MJPEG, WebSocket| WEB
  STATIC --> WEB
  API <--> DB
```

### 1.3. Luồng dữ liệu của một lượt

```mermaid
sequenceDiagram
  participant C as Camera
  participant W as GateWorker
  participant R as GateRound
  participant S as GateService
  participant L as xu_ly_luot
  participant D as MariaDB
  participant B as Trình duyệt
  C->>W: khung mới nhất (CameraReader)
  W->>W: CHO: YuNet trên ảnh thu nhỏ 640 px, 3 khung liền có mặt
  W->>R: bắt đầu lượt, ghi bat_dau_luc
  loop trong timeout_s = 1,5 giây
    C->>R: khung mới nhất
    R->>R: YOLO + classify_frame, YuNet, chọn mặt chính, SFace
  end
  R->>S: ket_qua, vectors (tối đa 5), anh_jpeg
  S->>L: LuotKiemTra
  L->>D: đọc mẫu, so khớp
  L->>D: ghi ppe_checks + phiên + attendance (dưới khoá công nhân), commit
  L->>L: sau commit mới ghi ảnh ra data/anh_luot
  L-->>S: sự kiện {"loai": "luot", ...}
  S-->>B: WebSocket /ws/events
  B->>B: đổi màu ô kết quả, đọc thông báo bằng giọng vi-VN
```

## 2. Công nghệ và phiên bản

**Cách lấy số liệu, chạy ngày 02/11/2026:** `.venv\Scripts\python.exe --version`, `pip freeze`, `requirements.txt`, `SELECT VERSION()`, đọc `node_modules/<gói>/package.json`, `node --version`.

### Backend và AI

| Công nghệ | Phiên bản | Vai trò |
|---|---|---|
| Python | 3.13.7 | Ngôn ngữ backend và AI |
| FastAPI | 0.162.0 | API, WebSocket |
| Starlette | 1.10.0 | Nền của FastAPI, `SessionMiddleware` |
| uvicorn | 0.54.0 | Máy chủ ASGI |
| websockets | 17.3 | WebSocket cho uvicorn |
| pydantic | 2.14.1 | Kiểm tra dữ liệu API |
| SQLAlchemy | 2.1.6 | ORM |
| PyMySQL | 1.2.3 | Driver MariaDB (`mysql+pymysql://`) |
| cryptography | 50.0.2 | Đi kèm PyMySQL khi dùng `caching_sha2_password` |
| psycopg | 3.3.6 | Driver PostgreSQL (tuỳ chọn, chỉ dùng khi đổi `DATABASE_URL`) |
| MariaDB | `12.2.2-MariaDB` | CSDL của máy demo, cổng 3307, `utf8mb4` / `utf8mb4_unicode_ci` |
| OpenCV (`opencv-python`) | 5.0.0.93 | Đọc camera, YuNet, SFace |
| ultralytics | 8.4.152 | Chạy YOLO11s |
| torch / torchvision | 2.14.0 / 0.29.0 | Nền của ultralytics, chạy CPU |
| numpy | 2.5.3 | Tính toán vector |
| openpyxl | 3.1.5 | Xuất Excel |
| PyYAML | 6.0.3 | Đọc `configs/settings.yaml` |
| python-multipart | 0.0.32 | Form, tải ảnh lên |
| itsdangerous | 2.2.0 | Ký cookie phiên |
| Jinja2 | 3.1.6 | Giao diện cũ ở `/cu` |
| tzdata | 2026.6 (theo `requirements.txt`) | Múi giờ trên Windows |
| httpx | 0.28.1 | `TestClient` khi kiểm thử |

### Mô hình AI

| Mô hình | Tệp | Vai trò |
|---|---|---|
| YOLO11s tự huấn luyện | `weights/ppe_s/weights/best.pt` (19 MB) | Phát hiện người, mũ, áo. Lớp dùng: `Person`, `Hardhat`, `Safety-Vest`. |
| YuNet | `weights/face/face_detection_yunet_2023mar.onnx` | Tìm mặt, qua `cv2.FaceDetectorYN`. Giấy phép MIT. |
| SFace | `weights/face/face_recognition_sface_2021dec.onnx` | Vector đặc trưng 128 chiều, qua `cv2.FaceRecognizerSF`. Giấy phép Apache 2.0. |

Có tệp `face_detection_yunet_2026may.onnx` đã tải nhưng không dùng. Thông tin huấn luyện YOLO: xem `ket_qua_goc/ket_qua_model_ppe.md`.

### Giao diện

| Công nghệ | Phiên bản | Vai trò |
|---|---|---|
| Node.js | 22.21.1 | Chỉ dùng khi build và kiểm thử, không cần khi chạy demo |
| React / react-dom | 18.3.1 | Khung giao diện |
| Vite | 6.4.5 | Công cụ build |
| @vitejs/plugin-react | 4.7.0 | Plugin React cho Vite |
| react-router-dom | 6.30.6 | Định tuyến |
| react-bootstrap / bootstrap | 2.10.10 / 5.3.8 | Thành phần giao diện |
| @tanstack/react-query | 5.105.0 | Lấy và làm mới dữ liệu API |
| @reduxjs/toolkit / react-redux | 2.13.0 / 9.3.1 | Trạng thái đăng nhập |
| axios | 1.21.0 | Gọi API |
| lucide-react | 1.57.0 | **Bộ icon** |
| @fontsource/be-vietnam-pro | 5.3.0 | **Font** Be Vietnam Pro (400, 500, 600, 700), nạp từ máy, không dùng CDN. Chữ số và mã dùng font monospace của hệ thống (`--font-mono`). |
| @playwright/test | 1.64.1 | Kiểm thử giao diện |

Giao diện cũ ở `/cu`: Jinja2 + Bootstrap 5.3.3 (trong `app/static/vendor`), giữ làm dự phòng.

## 3. Cây thư mục (2 cấp)

```
SafeSite-AI/
├── app/               Ứng dụng web FastAPI
│   ├── main.py        Tạo ứng dụng, nối các router, khởi động cổng và tác vụ nền
│   ├── config.py      Đọc settings.yaml + .env
│   ├── db.py          Kết nối CSDL, kiểu UTCDateTime
│   ├── models.py      11 bảng CSDL
│   ├── auth.py        Băm mật khẩu, phiên đăng nhập
│   ├── events.py      Phát sự kiện tới WebSocket
│   ├── gate_service.py Cổng chạy nền trong ứng dụng
│   ├── routers/       api, ws, stream, frontend, pages (giao diện cũ)
│   ├── services/      Nghiệp vụ: cham_cong, tinh_cong, luot, nhan_dien, dang_ky_mat, phep, bao_cao, cong_nhan
│   ├── static/        Tệp tĩnh của giao diện cũ
│   └── templates/     Trang Jinja2 của giao diện cũ
├── src/               Phần AI, không đọc CSDL
│   ├── checkpoint/    Kiểm tra bảo hộ: camera, detector, evaluate, check
│   ├── face/          YuNet, SFace, chọn mặt, so khớp, đăng ký
│   ├── gate/          Máy trạng thái, một lượt, vòng lặp cổng, kết hợp kết quả
│   ├── detection/     Nạp YOLO, tra lớp theo tên
│   ├── ppe/           Luật vùng đầu / thân
│   ├── zone/          Vùng kiểm tra tỷ lệ 0–1
│   ├── evaluation/    Chỉ số và báo cáo đánh giá
│   └── utils/         Lọc box trùng, vẽ ảnh
├── frontend/          Giao diện chính React + Vite
│   ├── src/           pages, components, api, lib, hooks, store, styles
│   ├── tests/         Playwright
│   └── dist/          Bản build (không commit)
├── configs/           settings.yaml, gates.yaml (vùng theo tên), data_ppe.yaml (dataset)
├── scripts/           Công cụ: seed_demo, kich_ban_cham_cong, evaluate_*, run_gate, do_truc_tiep...
├── tests/             Kiểm thử tự động unittest
├── data/              anh_luot, anh_mau_mat, raw (video), annotations (đáp án), eval, processed
├── weights/           Mô hình (không commit): ppe_s, face
├── runs/              eval: kết quả đánh giá (không commit)
├── docs/              Tài liệu; bao_cao = bộ tài liệu này
├── web.bat            Bật ứng dụng web
├── cong.bat           Mở màn hình cổng bằng Edge kiosk, cho phép tự phát tiếng
└── demo.bat           Menu chạy đánh giá trên video
```

## 4. Module, lớp, hàm chính

### 4.1. AI: `src/checkpoint`, `src/ppe`, `src/zone`, `src/utils`

| Tên | Tệp | Vai trò |
|---|---|---|
| `CameraReader` | `src/checkpoint/camera.py` | Đọc nguồn hình trong luồng riêng, chỉ giữ khung mới nhất, tự mở lại khi mất kết nối. |
| `parse_source`, `open_capture` | `src/checkpoint/camera.py` | Nhận diện loại nguồn (webcam, URL, tệp) và mở, có thời gian chờ cho URL. |
| `YoloDetector`, `get_detector` | `src/checkpoint/detector.py` | Bọc YOLO, nhận một khung và trả về các box. |
| `classify_frame` | `src/checkpoint/evaluate.py` | Xếp một khung vào `trong`, `nhieu_nguoi`, `khong_hop_le`, `hop_le`. |
| `aggregate` | `src/checkpoint/evaluate.py` | Bỏ phiếu nhiều khung ra `DAT`, `KHONG_DAT`, `KHONG_XAC_DINH`, `NHIEU_NGUOI`, `KHONG_CO_NGUOI`. |
| `FrameEvaluator` | `src/checkpoint/evaluate.py` | Phần dùng chung: `add` xử lý từng khung, `finish` tổng hợp và tạo ảnh. |
| `SnapshotPicker` | `src/checkpoint/evaluate.py` | Chọn khung làm ảnh minh chứng. |
| `evaluate_frames`, `check` | `evaluate.py`, `check.py` | Chạy một lượt trên danh sách khung, hoặc trên camera. |
| `assign_ppe`, `rules_from_config` | `src/ppe/compliance.py` | Gán mũ vào vùng đầu, áo vào vùng thân của đúng người. |
| `zone_to_pixels`, `point_in_zone`, `person_feet_point` | `src/zone/zone.py` | Đổi vùng tỷ lệ ra pixel, xét điểm chân có trong vùng không. |
| `suppress_contained` | `src/utils/postprocess.py` | Bỏ box người trùng và box gộp nhiều người. |
| `draw_zone`, `draw_person`, `draw_faces`, `draw_header` | `src/utils/visualize.py` | Vẽ vùng, người, mặt, dòng kết quả lên ảnh. |

### 4.2. AI: `src/face`

| Tên | Tệp | Vai trò |
|---|---|---|
| `FaceDetector`, `Faces`, `face_detector_from_settings` | `face_detector.py` | Bọc YuNet; `detect` có thể thu nhỏ ảnh rồi quy toạ độ về ảnh gốc. |
| `FaceEmbedder`, `face_embedder_from_settings` | `face_embedder.py` | Bọc SFace; `align` cắt và xoay mặt về 112×112, `embed_aligned` trả vector 128 số đã chuẩn hoá L2. |
| `main_face_index` | `analyze.py` | Chọn mặt của người đang kiểm tra. |
| `count_faces_in_zone` | `analyze.py` | Đếm mặt cho luật nhiều người. |
| `idle_face_present` | `analyze.py` | Ở chế độ chờ: có mặt đủ lớn trong khoảng x của vùng không. |
| `face_quality`, `select_vectors` | `analyze.py` | Tính điểm chất lượng, chọn vector tốt nhất. |
| `FaceAccumulator` | `analyze.py` | Gom kết quả mặt của cả lượt. |
| `l2_normalize`, `score_workers`, `match`, `MatchResult` | `match.py` | So khớp vector của lượt với mẫu từng công nhân. |
| `check_enroll_face`, `sample_from_image`, `Sample` | `enroll.py` | Kiểm tra ảnh đăng ký và tạo mẫu. |

### 4.3. AI: `src/gate`

| Tên | Tệp | Vai trò |
|---|---|---|
| `GateState`, `on_idle_frame`, `on_round_done` | `state.py` | Máy trạng thái viết bằng hàm thuần. |
| `GateWorker` | `worker.py` | Vòng lặp cổng chạy trong luồng riêng. |
| `GateRound`, `run_round`, `evaluate_round` | `round.py` | Một lượt: bảo hộ + khuôn mặt trên cùng các khung. |
| `combine` | `combine.py` | Luật `nhieu_mat`: ghi đè kết quả thành `NHIEU_NGUOI`. |

### 4.4. Backend: `app/services`

| Tên | Tệp | Vai trò |
|---|---|---|
| `xu_ly_luot`, `LuotKiemTra` | `luot.py` | Xử lý một lượt: nhận diện, ghi `ppe_checks`, chấm công, ghi ảnh, trả sự kiện. |
| `phan_loai_luot`, `thong_bao_cong` | `luot.py` | Quyết định màu và câu thông báo ở cổng. |
| `NhanDien`, `load_gallery` | `nhan_dien.py` | Nạp mẫu từ CSDL vào bộ nhớ đệm, gọi `match`. |
| `DangKyMat` | `dang_ky_mat.py` | Đồng ý, kiểm tra, lưu và xoá mẫu khuôn mặt. |
| `cham_cong_tu_dong` | `cham_cong.py` | Quyết định vào, ra, không ghi, bỏ qua trùng cho một lượt. |
| `tinh_lai_ngay`, `tinh_tu_du_lieu` | `cham_cong.py` | Tính lại dòng tổng hợp của ngày từ phiên và phép. |
| `them_phien`, `sua_phien`, `huy_phien`, `cham_thu_cong` | `cham_cong.py` | Chấm công tay, mỗi thao tác ghi nhật ký. |
| `danh_dau_thieu_gio_ra` | `cham_cong.py` | Tác vụ nền: lưu phiên mở quá hạn thành `thieu_gio_ra`. |
| `xac_nhan_khong_phep`, `xac_nhan_vang`, `sua_ca`, `khoa_cong_nhan` | `cham_cong.py` | Xác nhận không phép (ngày đi muộn, về sớm; ngày vắng), sửa ca, khoá theo công nhân khi ghi. |
| `tong_hop`, `trang_thai_ngay`, `thoi_gian_lam` | `tinh_cong.py` | Hàm thuần tính muộn, về sớm, phút làm, công quy đổi, trạng thái ngày. |
| `them_phep`, `huy_phep`, `liet_ke`, `mo_ta` | `phep.py` | Quản lý phép. |
| `bang_cong_ngay`, `bang_cong_thang`, `excel_bang_cong_thang`, `viec_can_xu_ly`, `tong_quan` | `bao_cao.py` | Số liệu cho các trang và tệp Excel. |
| `tao_cong_nhan`, `sua_cong_nhan`, `cho_nghi_viec`, `di_lam_lai`, `tao_to_doi`, `sua_to_doi` | `cong_nhan.py` | Quản lý công nhân và tổ đội. |

### 4.5. Backend: `app/` và `app/routers`

| Tên | Tệp | Vai trò |
|---|---|---|
| `create_app` | `app/main.py` | Tạo ứng dụng, nối router, bật cổng và tác vụ nền trong `lifespan`. |
| `GateService` | `app/gate_service.py` | Bật tắt cổng, nhận kết quả lượt, báo trạng thái, vẽ khung cho luồng hình. |
| `Broadcaster` | `app/events.py` | Phát sự kiện từ luồng nền sang event loop rồi tới các WebSocket. |
| `load_app_config`, `AppConfig`, `mask_source` | `app/config.py` | Đọc cấu hình, ẩn mật khẩu trong URL camera. |
| `Database`, `UTCDateTime` | `app/db.py` | Kết nối CSDL, lưu giờ UTC. |
| `hash_password`, `verify_password`, `authenticate`, `current_user`, `page_user` | `app/auth.py` | Mật khẩu PBKDF2 và phiên đăng nhập. |
| `public`, `router` | `app/routers/api.py` | API JSON, xem `03_API_VA_GIAO_DIEN.md`. |
| `events_ws`, `watch_gate_status` | `app/routers/ws.py` | WebSocket `/ws/events`, theo dõi trạng thái cổng. |
| `stream_gate` | `app/routers/stream.py` | Luồng hình MJPEG `/stream/gate`. |
| `frontend_router` | `app/routers/frontend.py` | Phục vụ `frontend/dist`, đăng ký sau cùng. |
| `router`, `docs_router` | `app/routers/pages.py` | Giao diện cũ `/cu/...`, `/docs`, `/openapi.json`. |

### 4.6. Giao diện: `frontend/src`

| Tên | Tệp | Vai trò |
|---|---|---|
| `App` | `App.jsx` | Khai báo các đường dẫn. |
| `LoginPage` | `pages/LoginPage.jsx` | Đăng nhập. |
| `DashboardPage` | `pages/DashboardPage.jsx` | Tổng quan hôm nay. |
| `GateScreen` | `pages/GateScreen.jsx` | Màn hình cổng nền tối, hình trực tiếp, ô kết quả, loa. |
| `WorkerListPage` | `pages/WorkerListPage.jsx` | Danh sách, tìm kiếm, lọc, thêm công nhân. |
| `WorkerDetailPage` | `pages/WorkerDetailPage.jsx` | Chi tiết công nhân; 4 tab: Khuôn mặt, Lịch sử kiểm tra, Bảng công, Phép. |
| `TeamPage` | `pages/TeamPage.jsx` | Tổ đội. |
| `HistoryPage` | `pages/HistoryPage.jsx` | Lịch sử kiểm tra. |
| `AttendancePage` | `pages/AttendancePage.jsx` | Bảng công ngày, mở rộng dòng để xem phiên. |
| `MonthlyAttendancePage` | `pages/MonthlyAttendancePage.jsx` | Bảng công tháng, xuất Excel. |
| `TodoPage` | `pages/TodoPage.jsx` | Việc cần xử lý. |
| `ShiftConfigPage` | `pages/ShiftConfigPage.jsx` | Sửa ca làm, ngày nghỉ hằng tuần. |
| `GateConfigPage` | `pages/GateConfigPage.jsx` | Sửa nguồn camera, góc xoay, đồ bảo hộ, vẽ vùng kiểm tra. |
| `DashboardLayout`, `ProtectedRoute` | `components/layout/` | Khung menu và thanh trên; chặn trang khi chưa đăng nhập. |
| `ManualAttendanceModal` | `components/common/` | Hộp "Ngày công": phiên, phép, nhật ký sửa. |
| `LeaveModal`, `LeaveForm` | `components/common/LeaveModal.jsx` | Thêm phép. |
| `CheckDetailModal`, `CheckTable` | `components/common/` | Chi tiết lượt và bảng lượt kiểm tra. |
| `SessionList`, `DayStatus` | `components/common/` | Danh sách phiên; nhãn trạng thái ngày, "Có phép", "Sửa tay". |
| `ReasonModal`, `ConfirmModal`, `Toast` | `components/common/` | Hộp có lý do, hộp xác nhận, thông báo góc màn hình. |
| `Pill`, `RowMenu`, `Card`, `PageHead`, `Person`, `LiveStream`, `Tabs`, `Segmented`, `StatCard`, `Meter`... | `components/common/ui.jsx` | Thành phần giao diện dùng chung. |
| `useGateEvents`, `useGateStatus`, `useWsState` | `lib/events.js` | Một kết nối WebSocket dùng chung cho cả tab. |
| Hàm gọi API | `api/endpoints.js`, `api/client.js` | Mọi lời gọi backend. |

## 5. Máy trạng thái của cổng

Viết bằng hàm thuần trong `src/gate/state.py`, các bước khác trong `src/gate/worker.py`.

```mermaid
stateDiagram-v2
  [*] --> CHO
  CHO --> KIEM_TRA: mặt trong vùng đủ trigger_frames = 3 khung liên tiếp
  CHO --> CHO: mất mặt 1 khung, đếm lại từ đầu
  KIEM_TRA --> CHO_ROI_DI: xong lượt (on_round_done)
  KIEM_TRA --> CHO: mất hình giữa lượt (CameraError)
  CHO_ROI_DI --> CHO: qua cooldown_seconds = 4 giây VÀ (vùng trống liên tục empty_seconds = 1 giây HOẶC lượt trước không ghi công)
```

| Trạng thái | Việc làm | Điều kiện chuyển |
|---|---|---|
| `CHO` | Lấy khung mới nhất, tối đa `idle_max_fps` = 10 lần/giây. YuNet trên ảnh thu nhỏ cạnh dài `idle_long_side` = 640 px. `idle_face_present`: mặt rộng ≥ `min_face_px` = 50 px và tâm nằm trong khoảng x của vùng. | Đủ `trigger_frames` = 3 khung liên tiếp có mặt → `KIEM_TRA`. Thời điểm ghi công của lượt (`bat_dau_luc`) lấy lúc này. |
| `KIEM_TRA` | `run_round`: trong `checkpoint.timeout_s` = 1,5 giây xử lý từng khung mới nhất bằng `GateRound.add`. | Xong → `CHO_ROI_DI`. Không có khung nào → `CameraError` → về `CHO`. |
| `CHO_ROI_DI` | Vẫn tìm mặt để biết vùng đã trống chưa. | Phải qua `cooldown_seconds` = 4 giây **và** một trong hai: vùng trống liên tục `empty_seconds` = 1 giây, hoặc lượt trước chưa được ghi. |

"Được ghi" (`recorded`): `event["hanh_dong"]` thuộc `DA_XONG` = `ghi_vao`, `ghi_ra`, `bo_qua_trung` (`app/gate_service.py`). Nhờ vậy người chưa đạt có thể chỉnh mũ áo và được kiểm tra lại ngay tại chỗ, còn người đã ghi công thì không bị ghi lặp. Lỗi bất ngờ trong vòng lặp cũng đưa cổng về `CHO`, màn hình báo gián đoạn.

## 6. Kiểm tra bảo hộ trong một lượt

| Bước | Quy tắc | Tham số |
|---|---|---|
| Lọc người trong vùng | Điểm chân của người nằm trong đa giác vùng. Lọc box trùng và box gộp. | `contain_thresh` 0,8; `group_max_x_overlap` 0,5 |
| Loại khung | 0 người: `trong`. Từ 2 người: `nhieu_nguoi`. Cao dưới 150 px: `khong_hop_le` (`qua_nho`). Mép trên cách mép khung ≤ 2 px: `khong_hop_le` (`cat_dau`). Còn lại: `hop_le`. | `min_person_height_px`, `top_edge_margin_px` |
| Gán đồ bảo hộ | Mũ trong vùng đầu `[-0.1, 0.35]`, áo trong vùng thân `[0.15, 0.7]`, tính theo chiều cao box người; tối thiểu 50% diện tích box đồ nằm trong vùng. Người cúi (cao/rộng < 1) xét cả box. Không dùng lớp `NO-*`. | `items.*.region`, `min_inside`, `upright_min_ratio` |
| Bỏ phiếu (`aggregate`) | Tỷ lệ khung `nhieu_nguoi` ≥ 0,5: `NHIEU_NGUOI`. Dưới 3 khung hợp lệ: `KHONG_CO_NGUOI` nếu hơn nửa số khung trống, không thì `KHONG_XAC_DINH`. Tỷ lệ thấy món đồ trong khoảng (0,2; 0,6): `KHONG_XAC_DINH`. Tỷ lệ ≤ 0,2: `KHONG_DAT`. Còn lại: `DAT`. | `multi_person_ratio`, `min_valid_frames`, `absent_ratio`, `present_ratio` |
| Luật khuôn mặt (`combine`) | Tỷ lệ khung có ≥ 2 mặt trong vùng ≥ 0,5: ghi đè thành `NHIEU_NGUOI`, `ly_do = "nhieu_mat"`. Bắt người đứng sau bị che thân mà YOLO chỉ thấy một người. | `multi_person_ratio` |

## 7. Luồng nhận diện khuôn mặt

| Nội dung | Giá trị thật |
|---|---|
| Tìm mặt | YuNet qua `cv2.FaceDetectorYN.create(model, "", (320, 320), 0.7, 0.3, 5000)`. Kích thước vào đặt lại bằng `setInputSize` theo ảnh thực tế. Đầu ra mỗi mặt 15 số: x, y, rộng, cao, 5 điểm mốc (2 mắt, mũi, 2 mép miệng), điểm tin cậy. |
| Kích thước ảnh vào YuNet | Khi kiểm tra: khung đầy đủ. Khi chờ: thu nhỏ cạnh dài về 640 px. Khi đăng ký: thu nhỏ cạnh dài về `enroll_long_side` = 1280 px, toạ độ quy về ảnh gốc. |
| Ngưỡng tìm mặt | `score_threshold` 0,7; `nms_threshold` 0,3; riêng ảnh đăng ký `enroll_min_score` 0,85. |
| Nhận dạng | SFace qua `cv2.FaceRecognizerSF`. `alignCrop` dùng 5 điểm mốc cắt mặt về **112×112**. `feature` trả **128 số float32**, chuẩn hoá L2. |
| Gắn mặt vào vùng đầu (`main_face_index`) | Lấy người **lớn nhất** (theo diện tích) trong vùng kiểm tra do YOLO tìm ra. Mặt hợp lệ khi tâm mặt nằm trong vùng đầu của người đó (dùng đúng tham số `ppe.items.hardhat.region`; người cúi xét cả box) và rộng ≥ `min_face_px` = 50 px. Nhiều mặt hợp lệ thì lấy mặt rộng nhất. Mặt không gắn được với ai thì không dùng để nhận dạng. |
| Đếm nhiều mặt (`count_faces_in_zone`) | Tâm mặt trong khoảng x của vùng, rộng ≥ `multi_min_px` = 40 px và ≥ `multi_min_ratio` = 0,7 × mặt lớn nhất. Người xếp hàng xa phía sau có mặt nhỏ hơn hẳn nên không bị tính. |
| Chất lượng | `face_quality` = điểm YuNet × min(1, rộng / `quality_full_width_px`), `quality_full_width_px` = 100. |
| Vector của lượt | `FaceAccumulator` giữ tối đa `max_vectors` = 5 vector chất lượng cao nhất. |
| Điểm một công nhân (`score_workers`) | Với mỗi vector của lượt, lấy cosine lớn nhất với các mẫu của người đó; rồi lấy trung bình. |
| Quyết định (`match`) | Người điểm cao nhất được nhận ra khi điểm ≥ `match_threshold` = **0,40** **và** hơn người thứ hai ít nhất `match_margin` = **0,05**. Chỉ có một công nhân có mẫu thì không xét khoảng cách. |
| Điều kiện được so khớp (`load_gallery`) | Công nhân `status = dang_lam`, `consent_at` khác NULL, có ≥ `min_samples` = **3** mẫu. Tối đa `max_samples` = 10 mẫu mỗi người. |
| Bộ nhớ đệm | `NhanDien` giữ mẫu trong bộ nhớ, có khoá. Thêm hoặc xoá mẫu, đồng ý, đổi trạng thái công nhân thì xoá đệm. |
| Kết quả | `DA_NHAN_RA`, `KHONG_NHAN_RA`, `KHONG_THAY_MAT` (lượt không có vector). Lưu `face_score`, người gần nhất, điểm người thứ hai trong `ppe_checks`. |

Phần AI (`src/`) chỉ trả vector, không biết công nhân là ai. Việc so khớp nằm ở backend vì chỉ backend đọc CSDL.

## 8. Tham số cấu hình

### 8.1. `configs/settings.yaml`

Giá trị đọc từ tệp ngày 02/11/2026.

| Tham số | Giá trị | Ý nghĩa |
|---|---|---|
| `model.weights` | `weights/ppe_s/weights/best.pt` | Trọng số YOLO |
| `model.imgsz` | 640 | Kích thước ảnh vào YOLO |
| `model.conf` | 0.35 | Ngưỡng tin cậy chung |
| `model.iou` | 0.7 | Ngưỡng IoU của NMS |
| `model.person_class` | `Person` | Lớp người, tra theo tên |
| `ppe.items.hardhat` | `Hardhat`, vùng `[-0.1, 0.35]`, mã `thieu_mu` | Mũ: lớp, vùng đầu, mã khi thiếu |
| `ppe.items.vest` | `Safety-Vest`, vùng `[0.15, 0.7]`, mã `thieu_ao` | Áo: lớp, vùng thân, mã khi thiếu |
| `ppe.required` | `[hardhat, vest]` | Đồ bắt buộc mặc định |
| `ppe.min_inside` | 0.5 | Tỷ lệ diện tích box đồ tối thiểu nằm trong vùng |
| `ppe.upright_min_ratio` | 1.0 | Box cao/rộng nhỏ hơn thì coi là cúi, xét cả box |
| `ppe.whole_box_region` | `[-0.1, 1.0]` | Vùng xét khi người cúi |
| `ppe.contain_thresh` | 0.8 | Bỏ box người nằm ≥ 80% trong box lớn hơn |
| `ppe.group_max_x_overlap` | 0.5 | Nhận biết box gộp nhiều người |
| `checkpoint.timeout_s` | 1.5 | Thời gian lấy khung mỗi lượt (giây) |
| `checkpoint.min_person_height_px` | 150 | Người thấp hơn: khung không hợp lệ |
| `checkpoint.top_edge_margin_px` | 2 | Mép trên sát khung: đầu bị cắt |
| `checkpoint.multi_person_ratio` | 0.5 | Ngưỡng tỷ lệ khung nhiều người; dùng chung cho luật `nhieu_mat` |
| `checkpoint.min_valid_frames` | 3 | Số khung hợp lệ tối thiểu |
| `checkpoint.present_ratio` | 0.6 | Tỷ lệ từ mức này trở lên: có đồ |
| `checkpoint.absent_ratio` | 0.2 | Tỷ lệ từ mức này trở xuống: thiếu đồ |
| `checkpoint.snapshot_jpeg_quality` | 90 | Chất lượng ảnh minh chứng |
| `camera.webcam_width` / `webcam_height` | 1280 / 720 | Độ phân giải xin webcam |
| `camera.first_frame_timeout_s` | 10 | Chờ khung đầu tiên |
| `camera.reconnect_delay_s` | 2.0 | Chờ trước khi mở lại |
| `camera.url_open_timeout_s` / `url_read_timeout_s` | 5 / 5 | Thời gian chờ URL |
| `camera.loop_video` | true | Tệp video phát lặp |
| `camera.rotate` | 0 | Góc xoay mặc định |
| `face.detector_model` | `weights/face/face_detection_yunet_2023mar.onnx` | Mô hình YuNet |
| `face.recognizer_model` | `weights/face/face_recognition_sface_2021dec.onnx` | Mô hình SFace |
| `face.score_threshold` | 0.7 | Điểm tin cậy tối thiểu của mặt |
| `face.nms_threshold` | 0.3 | Bỏ khung mặt trùng |
| `face.opencv_threads` | 4 | Số luồng cho YuNet, SFace. ultralytics tự đặt OpenCV về 1 luồng nên phải đặt lại. |
| `face.enroll_min_score` | 0.85 | Điểm tối thiểu của ảnh đăng ký |
| `face.min_face_px` | 50 | Mặt rộng tối thiểu để nhận dạng |
| `face.multi_min_px` | 40 | Mặt rộng tối thiểu khi đếm nhiều mặt |
| `face.multi_min_ratio` | 0.7 | So với mặt lớn nhất khi đếm nhiều mặt |
| `face.quality_full_width_px` | 100 | Dùng tính điểm chất lượng |
| `face.max_vectors` | 5 | Số vector giữ lại mỗi lượt |
| `face.match_threshold` | 0.40 | Cosine tối thiểu để nhận ra. Đã thử trên `cong_gia_v1` với 2 người, chưa thử với nhiều người, xem `06_THUC_NGHIEM.md` mục 4. |
| `face.match_margin` | 0.05 | Khoảng cách tối thiểu với người thứ hai |
| `face.min_samples` / `max_samples` | 3 / 10 | Số mẫu tối thiểu, tối đa |
| `face.enroll_long_side` | 1280 | Thu nhỏ ảnh đăng ký trước khi tìm mặt |
| `gate.idle_long_side` | 640 | Thu nhỏ khung khi chờ |
| `gate.idle_max_fps` | 10 | Số lần tìm mặt tối đa mỗi giây khi chờ |
| `gate.trigger_frames` | 3 | Số khung liên tiếp để bắt đầu lượt |
| `gate.cooldown_seconds` | 4 | Thời gian tối thiểu trước lượt mới |
| `gate.empty_seconds` | 1.0 | Thời gian vùng phải trống |
| `gate.result_display_seconds` | 4 | Chỉ dùng cho `scripts/run_gate.py` |
| `gate.source` | `"0"` | Nguồn mặc định khi tạo cổng bằng `seed_demo.py` |
| `gate.zone_name` | null | Tên vùng mặc định |
| `gate.stream_fps` | 10 | Số khung/giây của `/stream/gate` |
| `gate.stream_long_side` | 960 | Thu nhỏ khung trước khi gửi |
| `gate.stream_jpeg_quality` | 70 | Chất lượng JPEG của luồng hình |
| `attendance.missing_checkout_hours` | 4 | Phiên mở quá giờ kết thúc ca hơn 4 giờ: lưu thành thiếu giờ ra |
| `attendance.quet_thieu_gio_ra_phut` | 5 | Chu kỳ tác vụ nền |
| `attendance.timezone` | `Asia/Ho_Chi_Minh` | Múi giờ tính ngày công và hiển thị |
| `attendance.ngay_nghi_tuan` | `[chu_nhat]` | Ngày nghỉ mặc định khi ca chưa đặt |
| `attendance.dung_sai_phep_phut` | 15 | Dung sai giờ của phép |
| `attendance.nguong_can_giai_trinh_phut` | 15 | Muộn, sớm không phép hơn mức này thì vào Việc cần xử lý |
| `attendance.vang_xet_toi_da_ngay` | 31 | Ngày vắng trong số ngày gần nhất này (đến hôm qua) thì vào Việc cần xử lý; 0 là tắt |
| `attendance.phep_toi_da_truoc_ngay` | 30 | Tạo phép trước tối đa bao nhiêu ngày |
| `attendance.default_shift` | `Ca hành chính`, 07:00–17:00, nghỉ 11:30 trong 60 phút, ân hạn 5, vào sớm 60, chống trùng 10 | Ca tạo bởi `seed_demo.py` |
| `web.session_hours` | 12 | Đăng nhập hết hạn sau |
| `web.page_size` / `max_page_size` | 20 / 200 | Phân trang lịch sử |
| `web.max_upload_mb` | 10 | Dung lượng ảnh tải lên |
| `web.gate_result_seconds` | 5 | Thời gian hiện kết quả ở màn hình cổng |
| `evaluation.sample_fps` | null | Số khung/giây mô phỏng; null = đo trên máy |
| `evaluation.fps_probe_frames` | 10 | Số lần chạy để đo tốc độ |
| `evaluation.video_exts` | `.mp4 .mov .avi .mkv .m4v .3gp` | Đuôi tệp video |
| `evaluation.answer_prefixes` | 12 tiền tố, ví dụ `du_do` → `DAT`, `thieu_mu` → `KHONG_DAT` | Quy ước tên tệp ra đáp án |
| `evaluation.condition_prefixes` | `[nguoc_sang, thieu_sang]` | Tiền tố điều kiện ánh sáng |
| `demo.*` | thư mục video, đáp án, cổng `cong_gia_v1`, imgsz 640, `sample_fps` 11.7, 6 video | Cấu hình `demo.bat` |
| `paths.check_images` | `data/anh_luot` | Ảnh lượt kiểm tra |
| `paths.face_samples` | `data/anh_mau_mat` | Ảnh mặt của mẫu |
| `paths.giam_sat` | `data/giam_sat` | DA5: ảnh, clip minh chứng vi phạm |
| `paths.frontend_dist` | `frontend/dist` | Giao diện đã build |
| `paths.eval_videos` / `eval_answers` / `eval_runs` | `data/eval`, `data/eval/dap_an.csv`, `runs/eval` | Đánh giá |
| `paths.enroll_images`, `face_gallery`, `face_thumbs` | `data/anh_dang_ky`, `data/face/mau_mat.npz`, `data/face/anh_mau` | Chỉ dùng cho script dòng lệnh, không dùng trong ứng dụng web |
| `paths.gate_runs`, `checkpoint_runs` | `runs/gate`, `runs/checkpoint` | Kết quả script dòng lệnh |
| `paths.gates_file` | `configs/gates.yaml` | Vùng kiểm tra theo tên |

### 8.2. `.env` (đã ẩn bí mật)

| Biến | Giá trị trên máy demo | Ý nghĩa |
|---|---|---|
| `DATABASE_URL` | `mysql+pymysql://<ẩn>:<ẩn>@127.0.0.1:3307/safegate?charset=utf8mb4` | Kết nối CSDL |
| `SECRET_KEY` | có đặt, `<ẩn>` | Khoá ký cookie đăng nhập |
| `ADMIN_USERNAME` | `<ẩn>` | Tài khoản quản trị |
| `ADMIN_PASSWORD` | `<ẩn>` | Mật khẩu quản trị. Chỉ có tác dụng khi chạy `scripts/seed_demo.py`; đăng nhập so với `users.password_hash`. |
| `GATE_SOURCE` | không đặt | Tuỳ chọn: ghi đè nguồn camera, dùng cho URL có mật khẩu |
| `GATE_ENABLED` | không đặt (mặc định bật) | Tuỳ chọn: `0` để không chạy vòng lặp cổng |
| `GIAM_SAT_SOURCE` | `<ẩn>` | DA5: nguồn hình giám sát phòng lab, có mật khẩu camera |
| `GIAM_SAT_ENABLED` | không đặt (mặc định tắt) | DA5: `1` để chạy giám sát trong ứng dụng web; được ưu tiên hơn `giam_sat.bat` |

### 8.3. Tham số lưu trong CSDL

Đọc từ MariaDB thật ngày 02/11/2026. **Lưu ý:** người dùng đang đổi ca để dùng thử, nên đây là giá trị tại lúc đọc, khác ca mặc định ở mục 8.1.

| Bảng.cột | Giá trị hiện tại | Ý nghĩa |
|---|---|---|
| `shifts.name` | Ca hành chính | Tên ca |
| `shifts.start_time` / `end_time` | 07:00 / 17:00 | Giờ ca |
| `shifts.break_start` / `break_minutes` | 11:30 / **120** | Nghỉ giữa ca (mặc định 60 phút) |
| `shifts.grace_minutes` | 5 | Ân hạn đi muộn |
| `shifts.early_checkin_minutes` | 60 | Cho vào sớm |
| `shifts.phut_chong_trung` | **3** | Chống quét trùng (mặc định 10 phút) |
| `shifts.ngay_nghi_tuan` | `chu_nhat` | Ngày nghỉ hằng tuần |
| `shifts.is_overnight`, `is_overtime` | 0, 0 | Chưa dùng |
| `gates.name` | Cổng chính | Tên cổng |
| `gates.camera_source` | URL camera, `<ẩn địa chỉ>` | Nguồn hình |
| `gates.rotate` | 90 | Xoay hình |
| `gates.zone` | Đa giác 4 điểm gần trọn khung | Vùng kiểm tra |
| `gates.required_ppe` | NULL | NULL = theo `ppe.required` |
