**DA4 (bản 3, 28/12/2026). Mô hình phát hiện bảo hộ cho giám sát phòng lab: nguồn gốc, OpenVINO, tốc độ, chấm bằng tập ảnh phòng lab.**

Bản 3 chỉ khác bản 2 ở mục D và E: tập ảnh phòng lab là **8 video đã quay ngày 28/12**, không xét ánh sáng, chấm theo từng video (chi tiết việc cần sửa ở `PROMPT_DA4_DOI_TAP_LAB.md`).

Bản 2 **thay hoàn toàn** bản DA4 cũ. Khác bản cũ ở ba điểm:
- Mình đã train 3 mô hình trên Colab. Mô hình chọn tạm là **YOLO26s 3 lớp train trên bộ ghép** (`ppe_26s_sh17`), không phải YOLO26s 10 lớp.
- Bộ Construction Site Safety (bộ cũ) bị **rò rỉ dữ liệu** giữa train và test, nên mAP trên test bộ cũ không được dùng làm độ chính xác thực tế.
- Camera giám sát là **camera IP Imou IPC-C32SP**, lấy hình qua **RTSP** trong mạng nội bộ, không phải webcam USB.

Module giám sát (DA5) chạy liên tục trên CPU laptop cùng lúc với cổng, nên mô hình phải đủ chính xác **trên ảnh của chính phòng lab** và đủ nhanh.

**Mình đưa vào dự án:**

| Thứ | Đặt vào |
|---|---|
| Thư mục `ppe_s` (YOLO11s 10 lớp, đã có) | `weights/ppe_s/` |
| Thư mục `ppe_26s` (YOLO26s 10 lớp, bộ cũ) | `weights/ppe_26s/` |
| Thư mục `ppe_26s_sh17` (YOLO26s 3 lớp, bộ ghép) | `weights/ppe_26s_sh17/` |
| `train_yolo26s_colab.ipynb`, `train_yolo26s_ghep_sh17_colab.ipynb` | `notebooks/` |
| `so_sanh_yolo11s_yolo26s.csv`, `so_sanh_tap_sach.csv`, `so_sanh_mo_hinh_sh17.csv` | `docs/bao_cao/ket_qua_goc/` |
| `tim_camera_rtsp.py`, `thu_rtsp.py` | `scripts/` |

`so_luong_du_lieu.csv` nằm sẵn trong `weights/ppe_26s_sh17/`: chép một bản sang `docs/bao_cao/ket_qua_goc/`.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 3, 4, 8, 10, 11, 13 (sau khi sửa theo Phụ lục A); code `src/checkpoint/detector.py` (`YoloDetector`, `get_detector`), `src/checkpoint/camera.py` (`CameraReader`), `src/detection/` (tra lớp theo tên), `configs/settings.yaml`, `configs/data_ppe.yaml`, kết quả kiểm kê DA0 mục 7.
- **Cổng chế độ cũ `khuon_mat_bao_ho` giữ nguyên YOLO11s** `weights/ppe_s/weights/best.pt`. Mô hình mới chỉ dùng cho giám sát (`giam_sat.model`).
- Không train lại trên máy, không đổi tham số train. Không đưa trọng số, ảnh, video, nhãn vào git.
- Lớp **tra theo tên** (`Person`, `Hardhat`, `Safety-Vest`), không ghi cứng số thứ tự: mô hình 10 lớp và mô hình 3 lớp đánh số khác nhau.
- Thư viện được thêm: `openvino` (ghim phiên bản). Được nâng `ultralytics` theo mục 0.2.
- Địa chỉ RTSP có mật khẩu chỉ nằm trong `.env` (`GIAM_SAT_SOURCE`). Không in ra màn hình, log, báo cáo; không đưa vào git, tài liệu.
- Test cũ vẫn đạt trên SQLite và MariaDB. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

**Thứ tự:** làm mục 0, A, B, C và **phần script** của D (thử trên một video ngắn bất kỳ), báo cáo giữa kỳ rồi dừng. Phần chấm trên tập lab thật (D3) và E làm khi mình báo đã gán nhãn xong.

## 0. Chuẩn bị

1. Sửa `DE_TAI_DO_AN.md` theo **Phụ lục A**: thay đúng các dòng nêu, thêm khối nhật ký nguyên văn. Không sửa chỗ khác.
2. Phiên bản ultralytics. Ba mô hình được train bằng 8.4.177 (`ppe_s`), 8.4.260 (`ppe_26s`), 8.4.262 (`ppe_26s_sh17`). Xem bản đang cài (`pip show ultralytics`):
   - nạp thử `YOLO('weights/ppe_26s_sh17/weights/best.pt')` và `YOLO('weights/ppe_26s/weights/best.pt')`, chạy trên một ảnh. Được thì giữ nguyên phiên bản;
   - không nạp được YOLO26 thì: **trước khi nâng**, lưu kết quả YOLO11s (`ppe_s`) trên 20 khung cố định (box, lớp, điểm) làm mẫu đối chiếu; nâng lên đúng 8.4.262, ghim trong `requirements`; chạy Y5 và toàn bộ test.
3. Tính SHA-256 của ba `best.pt`, so với Phụ lục B. Sai thì dừng, báo mình.

## A. Nguồn gốc mô hình

1. Hai notebook trong `notebooks/`: kiểm tra **không có API key, token, mật khẩu** trong mã và trong đầu ra đã lưu (Roboflow, Kaggle đều nhập bằng `getpass`).
2. Viết `weights/NGUON_MO_HINH.md` cho cả 3 mô hình, lấy số từ `args.yaml`, `results.csv`, `so_luong_du_lieu.csv` và Phụ lục B: mô hình gốc, phiên bản ultralytics, dữ liệu (nguồn, giấy phép, trích dẫn, số ảnh, số box từng lớp), tham số train, **thuật toán tối ưu thật sự** (Phụ lục B; với `ppe_s` ghi rõ là suy ra), epoch tốt nhất, thời gian train, các lần chạy tiếp, SHA-256, ghi chú rò rỉ dữ liệu của bộ cũ, ghi chú bộ Ultralytics có ảnh do máy tạo.
   - Giấy phép: YOLO11, YOLO26 của Ultralytics theo AGPL-3.0 (dùng thương mại cần giấy phép Enterprise). SH17 theo CC BY-NC-SA 4.0, nên `ppe_26s_sh17` **chỉ dùng cho học tập, nghiên cứu**; ghi rõ điều này.
3. Kiểm tra tên lớp: `ppe_s`, `ppe_26s` đủ 10 lớp, giống nhau; `ppe_26s_sh17` đúng `{0: Person, 1: Hardhat, 2: Safety-Vest}`.
4. Chép biểu đồ của 3 mô hình (`results`, `confusion_matrix_normalized`, `BoxPR_curve`, `BoxF1_curve`; tệp .png hoặc .svg có sẵn) vào `docs/bao_cao/hinh/da4/<tên mô hình>/` để đưa vào báo cáo. **Không chép** `train_batch*`, `val_batch*`, `labels.jpg` (ảnh có người).

## B. Chạy bằng OpenVINO

1. `scripts/xuat_openvino.py --weights <best.pt> --imgsz 640`: gọi `model.export(format="openvino", imgsz=640)`, ra thư mục `<tên>_openvino_model/` cạnh tệp `.pt`. FP32 mặc định; `--int8` chỉ thử nếu kịp. Xuất `ppe_26s_sh17` và `ppe_s` (để so tốc độ); `ppe_26s` tuỳ chọn.
2. `YoloDetector` nhận cả tệp `.pt` lẫn thư mục OpenVINO. Tên lớp sau khi nạp bản OpenVINO phải **giống hệt** bản `.pt`. YOLO26 trả kết quả đã lọc sẵn, không qua NMS (`end2end`): kiểm tra bản OpenVINO vẫn như vậy, và code không phụ thuộc tham số `iou` của NMS.
3. Cấu hình (Phụ lục A, mục 4): `giam_sat.model` mặc định `weights/ppe_26s_sh17/weights/best.pt`; `giam_sat.backend` (`pytorch` | `openvino`); `giam_sat.conf: 0.35`; `giam_sat.conf_theo_lop` (ghi đè theo tên lớp, mặc định trống). Chọn `openvino` mà thiếu thư mục xuất thì báo rõ lệnh chạy `xuat_openvino.py`.
4. Đối chiếu: trên 50 khung, box của bản OpenVINO FP32 và bản PyTorch phải gần như trùng (cùng số box mỗi lớp, IoU ≥ 0,95 sau khi ghép, điểm lệch ≤ 0,02). Ghi tỷ lệ khớp cho từng mô hình.

## C. Đo tốc độ

`scripts/do_toc_do_yolo.py --video <tệp> --so-khung 200`, imgsz 640, chỉ suy luận (không vẽ), bỏ 10 khung đầu để khởi động:
- 4 tổ hợp {`ppe_s`, `ppe_26s_sh17`} × {PyTorch, OpenVINO}: ms mỗi khung (trung bình, trung vị, phân vị 95), CPU trung bình.
- Chạy thêm một lần **khi cổng đang chạy** (`gate.che_do: chi_khuon_mat`).
- Video: video phòng lab nếu đã có. Chưa có thì dùng video sẵn trong dự án, ghi rõ, và chạy lại khi có video lab.
- Ngân sách tham khảo: `giam_sat.fps: 5` nghĩa là 200 ms mỗi khung cho cả YOLO, theo dõi và tìm mặt. YOLO nên dưới khoảng 100 ms khi cổng đang chạy. Vượt thì ghi rõ và đề xuất (giảm fps, imgsz 512, INT8), không tự đổi.

Ghi `docs/bao_cao/ket_qua_goc/toc_do_yolo_<ngày>.md`.

## D. Tập ảnh phòng lab (trọng tài chính)

Dữ liệu công khai khác hẳn phòng lab (trong nhà, camera Imou đặt cao), và một phần ảnh của bộ Ultralytics do máy tạo. Tập `lab_test` là **8 video quay ngày 28/12** (buổi A, đã đóng), danh sách chuẩn ở `data/lab_video/danh_sach_video.csv`. **Không xét ánh sáng**; không có buổi B (`lab_tinh_chinh`) hay buổi C (`lab_test_phong_hoc`).

| Tệp | Cảnh | Nội dung chính |
|---|---|---|
| `du_do_01.mp4` | `du_do` | 3 người, 2 đủ mũ và áo, 1 không đồ |
| `thao_mu_01.mp4` | `thao_mu` | tháo mũ, đặt mũ lên kệ |
| `thao_ao_01.mp4` | `thao_ao` | cởi áo vắt vai, cầm tay, mặc lại |
| `quay_lung_01.mp4` | `quay_lung` | quay lưng, đứng nghiêng; có áo khoác cam |
| `dong_nguoi_01.mp4` | `dong_nguoi` | 4 người đứng sát, che nhau |
| `de_nham_01.mp4` | `de_nham` | mũ xe máy, áo khoác cam, người sát camera |
| `de_nham_02.mp4` (30 giây) | `de_nham` | không ai đội mũ bảo hộ; mũ xe máy, mũ cầm tay |
| `khong_do_01.mp4` | `khong_do` | 25 giây phòng trống, sau đó 1 người không đồ, áo dưới sàn |

Giới hạn của tập: 1 buổi, 1 vị trí camera, 1 nhóm 4–5 người cùng quần áo, không có đèn yếu, không có mũ lưỡi trai. Camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo; 3 mô hình train không xoay ảnh (`degrees=0`, `perspective=0`).

### D0. Quay từ camera Imou qua RTSP

1. Đặt `tim_camera_rtsp.py` (tìm IP camera trong mạng) và `thu_rtsp.py` (thử lấy hình) vào `scripts/`. Giữ nguyên cách nhập mật khẩu (`getpass`).
2. `scripts/quay_video.py` (mở rộng, hoặc viết mới nếu chưa có):
   - `--nguon env` đọc `GIAM_SAT_SOURCE` từ `.env`; vẫn nhận số webcam như cũ;
   - với nguồn RTSP: đặt `OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp` **trước khi** mở `VideoCapture` (Wi-Fi điện thoại hay rớt gói UDP), mở bằng `cv2.CAP_FFMPEG`, giữ độ phân giải gốc của luồng chính (`subtype=0`, 2304×1296);
   - xem trước, đếm ngược 3 giây, quay `--giay N`, lưu MP4 xem được trên Windows, tự tăng số thứ tự trong tên tệp; ghi FPS thực nhận được;
   - **không bao giờ in URL hay mật khẩu**, chỉ in dạng `rtsp://admin:****@<IP>/...`.
3. Tên tệp `data/lab_video/buoi_A/<cảnh>_<số>.mp4`, không có phần ánh sáng. Cảnh của 8 video đã quay: `du_do`, `thao_mu`, `thao_ao`, `quay_lung`, `dong_nguoi`, `de_nham`, `khong_do`. Buổi A đã đóng: `quay_buoi.py` từ chối quay thêm vào `buoi_A`.
4. Kiểm tra bằng `git check-ignore` rằng `data/lab_video/` và các thư mục `data/lab_*` bị git bỏ qua.

### D1. Cắt ảnh

`scripts/trich_anh_lab.py --danh-sach data/lab_video/danh_sach_video.csv`: cắt cả 8 video, **tối đa 15 ảnh mỗi video rải đều trên toàn bộ thời lượng** (không lấy 15 khung đầu), bỏ khung gần giống khung trước (so ảnh thu nhỏ); tên ảnh `<tên video>_<giây 3 chữ số>.jpg`; ghi `data/lab_test/danh_sach_anh.csv` (`anh, video, canh, giay`), cảnh lấy từ CSV.

### D2. Nhãn gợi ý và gán nhãn

- **Tập chấm điểm `lab_test`: nhãn gợi ý chỉ có `Person`** (lấy từ mô hình nào cũng được). `Hardhat`, `Safety-Vest` mình vẽ tay. Lý do: nếu gợi ý mũ, áo bằng một mô hình thì người gán dễ giữ nguyên lỗi của mô hình đó, và điểm của chính mô hình đó sẽ cao giả.
- Nhãn **gán theo vật**: mũ bảo hộ, áo phản quang thấy được thì gán dù đang đội, mặc, cầm tay, vắt vai hay để trên kệ, dưới sàn. Mũ bảo hiểm xe máy, mũ lưỡi trai, nón **không** gán `Hardhat`; áo thường, áo khoác màu cam hoặc vàng **không** gán `Safety-Vest`.
- Hướng dẫn mình gán nhãn bằng Label Studio chạy trên máy (ưu tiên, không tải ảnh lên mạng) hoặc Roboflow (dự án công khai thì tải bản đã làm mờ mặt). Xuất định dạng YOLO vào `data/lab_test/`.
- `lab_test` **không bao giờ** dùng để train hay chỉnh tham số.

### D3. So sánh mô hình: `scripts/so_sanh_yolo.py`

- Ba mô hình `ppe_s`, `ppe_26s`, `ppe_26s_sh17`. Đổi số lớp trong nhãn lab sang số lớp **của từng mô hình theo tên**, ghi ra thư mục tạm cùng `data.yaml` tạm, rồi `model.val(...)` chỉ trên 3 lớp.
- **Bảng 1:** mAP50, mAP50-95 từng lớp và trung bình 3 lớp, từng mô hình, trên `lab_test`.
- **Bảng 2:** tại `conf = 0,35`, IoU ≥ 0,5 (tự viết phần ghép box): P, R từng lớp kèm **khoảng tin cậy 95%** bằng **bootstrap theo video** (lấy lại 8 video có hoàn lại, ảnh của một video đi cùng nhau, 1.000 lần, cố định hạt giống); hiệu số Recall `Hardhat` giữa `ppe_26s_sh17` và từng mô hình kia tính ghép cặp (cùng bộ video lấy lại cho mọi mô hình), kèm khoảng tin cậy. Thêm cột bootstrap theo ảnh để so; bản theo video là bản chính.
- **Bảng 3:** theo **từng video** (8 dòng, video và cảnh lấy từ `danh_sach_anh.csv`): số ảnh, số box thật từng lớp, Recall `Person`, `Hardhat`, `Safety-Vest`, số box `Hardhat`, `Safety-Vest` báo sai; thêm một dòng gộp cảnh `de_nham`.
- **Bảng 4:** ngưỡng đề xuất từng lớp cho `ppe_26s_sh17`: quét `conf` 0,10–0,70 bước 0,05, chọn ngưỡng có F1 lớn nhất từng lớp, ghi P, R tại đó. **Chỉ đề xuất**, không tự đổi cấu hình.
- **Bảng 5 (tham khảo):** kết quả 4 tập test công khai lấy nguyên từ `so_sanh_mo_hinh_sh17.csv`, ghi chú tập nào rò rỉ, tập nào cùng nguồn với dữ liệu train của mô hình nào.
- Ghi `docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngày>.md` và CSV gốc; ghi số ảnh, số box từng lớp của tập lab và mục "Giới hạn của tập lab".

## E. Quyết định (chỉ đề xuất, không tự đổi khi mình chưa đồng ý)

Mô hình đang chọn tạm: `ppe_26s_sh17`.
- **Giữ** nếu trên `lab_test`: mAP50 trung bình 3 lớp không thấp hơn mô hình tốt nhất quá 0,01, **và** Recall `Hardhat` (conf 0,35) không thấp hơn mô hình tốt nhất quá 0,03.
- Mô hình khác hơn rõ (vượt cả hai mức trên, khoảng tin cậy theo video của hiệu số không chứa 0): đề xuất đổi, nêu số.
- Backend: OpenVINO nếu nhanh hơn PyTorch và tỷ lệ khớp ở B4 đạt.
- Mọi mô hình đều kém trên `lab_test` (mAP50 `Hardhat` dưới 0,6, Recall `Person` thấp ở nhiều video, hoặc nhiều box `Hardhat` sai ở cảnh `de_nham`): ghi rõ, đề xuất theo thứ tự (1) chỉnh góc camera (đặt ở cạnh phòng, chúc nhẹ) rồi quay vài video kiểm tra, (2) tinh chỉnh mô hình như việc "nếu kịp"; không tự làm.

## F. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| Y1 | `YoloDetector` với `.pt` và với thư mục OpenVINO, cho mô hình 3 lớp và mô hình 10 lớp (cần tệp thật; thiếu thì bỏ qua có thông báo) | Tên lớp hai bản giống nhau; tra được `Person`, `Hardhat`, `Safety-Vest` theo tên ở cả hai loại mô hình |
| Y2 | `giam_sat.backend = openvino` mà thiếu thư mục xuất | Lỗi tiếng Việt chỉ lệnh chạy `xuat_openvino.py` |
| Y3 | Đổi số lớp nhãn lab theo tên sang mô hình 10 lớp (Safety-Vest 1, Person 3, Hardhat 7) và mô hình 3 lớp | Đúng số lớp; lớp lạ trong nhãn → báo lỗi |
| Y4 | Cổng chế độ cũ | Vẫn dùng YOLO11s `ppe_s`; test bảo hộ cũ không đổi |
| Y5 | Nếu đã nâng ultralytics: YOLO11s trên 20 khung mẫu, trước và sau khi nâng | Cùng số box mỗi lớp, IoU ≥ 0,95, điểm lệch ≤ 0,02 |
| Y6 | `quay_video.py`, `thu_rtsp.py` với URL có mật khẩu | Mật khẩu không xuất hiện trong bất kỳ dòng in ra hay log nào (thay bằng `****`) |
| Y7 | Phần ghép box và bootstrap của `so_sanh_yolo.py` trên dữ liệu giả biết trước đáp án | P, R đúng; cùng hạt giống thì cùng khoảng tin cậy |
| Y8–Y10 | Cắt ảnh theo danh sách, bootstrap theo video, chặn quay vào buổi đã đóng | Theo `PROMPT_DA4_DOI_TAP_LAB.md` mục 4 |

## G. Báo cáo

**Giữa kỳ** (sau mục 0, A, B, C và các script của D): phiên bản ultralytics trước và sau, SHA-256 đã khớp chưa, tên lớp, tỷ lệ khớp OpenVINO / PyTorch, bảng tốc độ (ghi rõ video đã dùng), các script D đã thử trên video nào, số test trước / sau, commit. **Dừng chờ mình.**

**Cuối kỳ** (sau khi mình gán nhãn xong): bảng 1–5, đề xuất mô hình, ngưỡng, backend theo mục E, số test, commit. **Dừng chờ mình xác nhận.**

## Phụ lục A. Sửa `DE_TAI_DO_AN.md`

Thay nguyên dòng (tìm theo phần đầu dòng), giữ mọi chỗ khác.

1. Mục 3, dòng bắt đầu `| Camera giám sát |`:
```
| Camera giám sát | **Camera IP Imou IPC-C32SP** (Cue 2E): 3MP 2304×1296, ống kính 2,8 mm (góc 112°), lấy nét cố định, Wi-Fi 2,4 GHz. Lấy hình qua **RTSP trong mạng nội bộ** (đã bật "Ủy quyền ứng dụng khách bên thứ ba" trong app Imou cho riêng camera này). Gắn cao khoảng 2–2,5 m, nhìn về khu "phòng lab" (khoảng trống trước bục khi bảo vệ). Dự phòng: webcam USB Rapoo C260 hoặc video quay sẵn. |
```
2. Mục 3, dòng bắt đầu `| Mạng |`:
```
| Mạng | **Không cần Internet.** Camera giám sát và laptop cùng một mạng Wi-Fi 2,4 GHz (ví dụ điểm phát của điện thoại) để lấy hình RTSP; mọi xử lý chạy trên laptop. Telegram chỉ là kênh phụ, mất mạng thì xếp hàng gửi sau, không làm treo hệ thống. |
```
3. Mục 4, dòng bắt đầu `| Phát hiện bảo hộ | YOLO11s`:
```
| Phát hiện bảo hộ | YOLO11s, chỉ dùng ở cổng | Chỉ dùng ở phòng lab. **YOLO26s 3 lớp** (`Person`, `Hardhat`, `Safety-Vest`) train trên bộ ghép: bộ cũ + Ultralytics Construction-PPE + SH17 (`weights/ppe_26s_sh17`). Đối chứng: YOLO26s và YOLO11s 10 lớp train trên bộ cũ. Chốt bằng số đo trên tập ảnh phòng lab | Suy luận qua **OpenVINO** (CPU Intel). Lớp vẫn tra theo tên |
```
4. Mục 8, khối `giam_sat:`: thay đoạn từ dòng `nguon` tới dòng `conf` (sửa `nguon`, `model`, `backend`, thêm `conf_theo_lop`) bằng:
```
  nguon: "1"                      # số webcam hoặc tệp video; camera IP: URL RTSP có mật khẩu đặt GIAM_SAT_SOURCE trong .env
  model: weights/ppe_26s_sh17/weights/best.pt   # tạm chọn; DA4 chốt bằng tập ảnh phòng lab
  backend: pytorch                 # pytorch | openvino; DA4 đo, dùng openvino nếu nhanh hơn
  imgsz: 640
  conf: 0.35
  conf_theo_lop: {}                # ghi đè theo tên lớp, ví dụ {Hardhat: 0.30}; DA4 đề xuất
```
5. Mục 9, dòng bắt đầu `| DA4 |`:
```
| DA4 | Mô hình phát hiện bảo hộ cho phòng lab: nguồn gốc 3 mô hình, OpenVINO, tốc độ, tập ảnh phòng lab 8 video, chọn mô hình | `PROMPT_DA4_YOLO26.md` (bản 3) + `PROMPT_DA4_DOI_TAP_LAB.md` + `train_yolo26s_colab.ipynb` + `train_yolo26s_ghep_sh17_colab.ipynb` |
```
6. Mục 10, dòng bắt đầu `| Phát hiện bảo hộ |`:
```
| Phát hiện bảo hộ | **Tập ảnh phòng lab `lab_test` (trọng tài chính, không dùng khi huấn luyện)**: 8 video quay ngày 28/12 bằng camera Imou ở vị trí giám sát, tối đa 15 ảnh mỗi video, không xét ánh sáng; phụ: test bộ cũ (trùng ảnh gốc với train, chỉ để so), phần sạch của bộ cũ, test Ultralytics, test SH17 | mAP50, mAP50-95, recall 3 lớp `Person`/`Hardhat`/`Safety-Vest`, khoảng tin cậy lấy lại theo video, bảng theo từng video; ms/khung PyTorch / OpenVINO |
```
7. Mục 13: thêm nguyên văn khối dưới đây vào cuối (sau khối "2026-12-24 (DA3 được duyệt)"):

**2026-12-27 (train lại mô hình bảo hộ trên Colab):**
- Bản 3 của bộ Construction Site Safety trên Roboflow lưu **tên lớp sai** (các dòng README), số lớp vẫn đúng. Thứ tự đúng `Mask, Safety-Vest, NO-Safety-Vest, Person, machinery, Safety-Cone, vehicle, Hardhat, NO-Mask, NO-Hardhat` đã xác minh bằng YOLO11s cũ (khớp 96–100% từng lớp) và lưới ảnh cắt.
- YOLO26s bộ cũ (`ppe_26s`, 100 epoch, AdamW lr 0,000714 tự chọn, 3,04 giờ T4). Trên test bộ cũ: mAP50 10 lớp 0,852 so với 0,829 của YOLO11s; TB 3 lớp dùng 0,870 so với 0,854; YOLO26s hơn ở cả 10 lớp, chủ yếu nhờ recall.
- **Rò rỉ dữ liệu:** 5.518 ảnh train chỉ từ 632 ảnh gốc (ảnh ghép 4 ô, tăng cường trước khi chia); 92% ảnh valid và 94% ảnh test trùng ảnh gốc với train. Trên 62 ảnh không trùng: mAP50 10 lớp YOLO26s 0,765, YOLO11s 0,746; TB 3 lớp 0,902 so với 0,864. Báo cáo không được dùng mAP test bộ cũ làm độ chính xác thực tế.
- Quyết định: thêm hai nguồn ảnh khác bộ cũ, train YOLO26s trên **bộ cũ + Ultralytics Construction-PPE (CC BY 4.0) + SH17 (CC BY-NC-SA 4.0, chỉ dùng học thuật, phải trích dẫn)**, giữ 3 lớp, notebook `train_yolo26s_ghep_sh17_colab.ipynb`, kết quả `ppe_26s_sh17`. Bỏ qua lần train chỉ ghép Ultralytics. Chọn mô hình cuối bằng tập ảnh phòng lab.
- Kết quả `ppe_26s_sh17` (100 epoch, MuSGD lr 0,01 tự chọn, T4; bị ngắt ở epoch 41 và giữa epoch 94, chạy tiếp bằng `resume`; tắt mosaic 10 epoch cuối). Val ghép 1.565 ảnh, `best.pt`: tất cả P 0,930 / R 0,816 / mAP50 0,867 / mAP50-95 0,656; Person 0,928 / 0,867 / 0,913 / 0,734; Hardhat 0,924 / 0,790 / 0,838 / 0,600; Safety-Vest 0,939 / 0,791 / 0,850 / 0,635. Recall tối đa khi hạ ngưỡng gần 0 (IoU 0,5): Person 0,955, Hardhat 0,882, Safety-Vest 0,893. Suy luận 3,1 ms/ảnh trên T4 (9,47 triệu tham số, 20,8 GFLOPs, file 20,3 MB). Không so trực tiếp với `ppe_26s` vì khác tập val; so sánh công bằng ở Bước 13 và tập phòng lab.
- Bước 13 (`so_sanh_mo_hinh_sh17.csv`, mAP50 / mAP50-95 trung bình 3 lớp): test_css (278 ảnh, rò rỉ với bộ cũ) YOLO11s 0,854/0,618, YOLO26s bộ cũ 0,870/0,634, YOLO26s SH17 0,874/0,637; test_css_sach (60 ảnh) 0,861/0,632, 0,902/0,662, 0,896/0,660; test_cppe (100 ảnh) 0,759/0,461, 0,818/0,530, 0,934/0,780; test_sh17 (810 ảnh) 0,490/0,282, 0,520/0,310, 0,789/0,591. Recall Hardhat trên test_sh17: 0,61 / 0,66 / 0,72. Kết luận: chọn `ppe_26s_sh17` làm mô hình ứng viên — ngang bộ cũ trên ảnh bộ cũ (chênh trên tập sạch nằm trong sai số của 60 ảnh), vượt xa trên hai nguồn ảnh mà mô hình bộ cũ chưa từng thấy. Lưu ý: test_cppe và test_sh17 cùng nguồn với dữ liệu train của mô hình SH17, nên phần thắng này thiên vị nó; trọng tài cuối là tập phòng lab.
- Kiểm tra 3 thư mục kết quả (27/12, 22:20): cả 3 hội tụ, không quá khớp; tên lớp trong cả 3 `best.pt` đúng; đã bỏ optimizer (khoảng 20 MB). `ppe_26s_sh17`: best = epoch 93, tổng 7,36 giờ T4 qua 3 phiên (1–40, 41–93, 94–100), chỗ nối khi chạy tiếp không bị tụt; 10 epoch tắt mosaic gần như không thêm điểm. Ma trận nhầm lẫn: các lớp hầu như không nhầm với nhau (≤3%), lỗi chủ yếu là sót (mũ 12%, áo 10%, người 4%); 66% báo nhầm là Person. F1 trung bình cao nhất 0,869 ở ngưỡng 0,355, phẳng trong khoảng 0,2–0,6 → ngưỡng khởi điểm 0,35. Lưu ý: 66% mũ và 64% áo trong tập val đến từ val bộ cũ (rò rỉ); test_sh17 chỉ có 83 mũ, 57 áo nên số từng lớp ở đó dao động lớn. SHA-256 `ppe_26s_sh17/weights/best.pt`: cdb33073e0195e0846ca66f2a2cfbaf91a354510e95baa43496fa70d170ca14c. **Chốt dùng mô hình này cho hệ thống**; `ppe_26s` giữ làm đối chứng. Tập phòng lab phải có ca âm: mũ bảo hiểm xe máy, mũ lưỡi trai, áo cam/vàng thường.
- Camera giám sát đổi sang camera IP **Imou IPC-C32SP** (mua 26/12), lấy hình qua RTSP trong mạng nội bộ (luồng chính `subtype=0` 2304×1296, luồng phụ `subtype=1`), đọc bằng FFmpeg qua TCP (`OPENCV_FFMPEG_CAPTURE_OPTIONS=rtsp_transport;tcp`). Mật khẩu chỉ ở `.env` (`GIAM_SAT_SOURCE`). Webcam laptop vẫn dùng cho cổng; Rapoo C260 làm dự phòng.
- DA4 viết lại thành bản 2: chấm 3 mô hình trên tập ảnh phòng lab; nhãn gợi ý cho tập chấm điểm chỉ có `Person` (mũ, áo vẽ tay để không thiên vị mô hình nào); tập lab có cảnh `de_nham` (mũ bảo hiểm xe máy, mũ lưỡi trai, áo cam thường, cầm mũ trên tay). Bộ Ultralytics Construction-PPE bản 11/2026 gồm cả ảnh do máy tạo, thêm một lý do để lấy tập lab làm trọng tài.

## Phụ lục B. Số liệu 3 mô hình (đã kiểm tra trên các thư mục tải về)

| | `ppe_s` | `ppe_26s` | `ppe_26s_sh17` |
|---|---|---|---|
| Mô hình gốc | `yolo11s.pt` | `yolo26s.pt` | `yolo26s.pt` |
| Ultralytics khi train | 8.4.177 | 8.4.260 | 8.4.262 |
| Dữ liệu | Construction Site Safety v3, 10 lớp: train 5.518, valid 555, test 278 ảnh | Như `ppe_s` | Bộ ghép 3 lớp: train 12.697, val 1.565 ảnh (chi tiết trong `so_luong_du_lieu.csv`) |
| Tham số chung | 100 epoch, imgsz 640, batch 16, patience 20, seed 0, `close_mosaic` 10, `optimizer=auto` | Như `ppe_s` | Như `ppe_s` |
| Thuật toán tối ưu thật sự | Không có log. Theo quy tắc của Ultralytics: số bước = ⌈5.518 / max(16, 64)⌉ × 100 = 8.700 ≤ 10.000 → AdamW, lr = 0,002 × 5 / (4 + 10) ≈ 0,000714. Ghi là **suy ra**: AdamW(lr=0,000714, momentum=0,9) | AdamW(lr=0,000714, momentum=0,9), theo log | MuSGD(lr=0,01, momentum=0,9), theo log (số bước ⌈12.697 / 64⌉ × 100 = 19.900 > 10.000) |
| Epoch tốt nhất (`best.pt`) | 99 | 89 | 93 |
| Thời gian train (GPU T4) | 2,48 giờ | 3,04 giờ | 7,36 giờ, 3 phiên: epoch 1–40, 41–93, 94–100 (chạy tiếp bằng `resume`) |
| Val tại `best.pt` (không so chéo được vì khác tập val) | mAP50 0,828, mAP50-95 0,591 (10 lớp, val bộ cũ) | 0,844, 0,605 (10 lớp, val bộ cũ) | 0,867, 0,656 (3 lớp, val ghép) |
| SHA-256 `best.pt` | `4af80ade15d827ca51a36f0102ef6a0a1708bf253b8b8e011ec97056f5cc7633` | `7f4f0002b1629c73cdd9f02fd795dd0143abd67b6266287cc43936f8b551e6e4` | `cdb33073e0195e0846ca66f2a2cfbaf91a354510e95baa43496fa70d170ca14c` |

**Nguồn dữ liệu, giấy phép, trích dẫn:**
- **Construction Site Safety v3** (Roboflow Universe, workspace `007-kd2zw`, project `construction-site-safety-rmep1`, version 3), CC BY 4.0. Tên lớp trong `data.yaml` của bản tải về bị sai; thứ tự đúng đã xác minh (Phụ lục A, nhật ký). Rò rỉ: 5.518 ảnh train chỉ từ 632 ảnh gốc; 92% ảnh valid, 94% ảnh test trùng ảnh gốc với train.
- **Ultralytics Construction-PPE**, bản tháng 11/2026: 1.000 ảnh (800 train, 200 val), CC BY 4.0, gồm cả ảnh chụp và ảnh do máy tạo. Trích dẫn: Ultralytics team, "Ultralytics Construction-PPE Dataset", 2026, https://docs.ultralytics.com/datasets/detect/construction-ppe. Trong bộ ghép: 700 ảnh train, 200 val, 100 ảnh giữ riêng làm `test_cppe` (lấy từ phần train gốc).
- **SH17** (Kaggle `mugheesahmad/sh17-dataset-for-ppe-detection`), 8.099 ảnh lấy từ Pexels, CC BY-NC-SA 4.0, chỉ cho giáo dục và nghiên cứu. Trích dẫn: H. M. Ahmad, A. Rahimi, "SH17: A dataset for human safety and personal protective equipment detection in manufacturing industry", *Journal of Safety Science and Resilience*, 6(2), 175–185, 2025, doi:10.1016/j.jnlssr.2024.09.002. Thứ tự lớp YOLO thật (đã kiểm theo nhãn VOC): `person` 0, `helmet` 10, `safety-vest` 16. Trong bộ ghép: 6.479 ảnh train; 1.620 ảnh val chia đôi thành 810 val và 810 `test_sh17`.
- Ảnh test gần trùng với ảnh train (dHash 256 bit, ngưỡng 25) đã bị loại khỏi các tập test của bộ ghép.
- Ngưỡng khởi điểm 0,35: trên val ghép, F1 trung bình cao nhất 0,869 tại conf 0,355, đường F1 gần như phẳng trong khoảng 0,2–0,6.
