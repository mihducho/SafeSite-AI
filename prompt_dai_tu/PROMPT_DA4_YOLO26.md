**DA4: YOLO26s cho giám sát phòng lab, chạy bằng OpenVINO, so sánh với YOLO11s.** Module giám sát (DA5) chạy liên tục trên CPU của laptop, cùng lúc với cổng, nên cần mô hình phát hiện **nhanh hơn mà không kém chính xác**.
Mình đã train YOLO26s trên Colab bằng `notebooks/train_yolo26s_colab.ipynb` (cùng dataset, cùng tham số với YOLO11s) và tải thư mục `ppe_26s` về `weights/ppe_26s/`, kèm tệp `so_sanh_yolo11s_yolo26s.csv`.
Nếu mình **chưa** có kết quả train thì làm phần A, B, C trên YOLO11s trước, YOLO26s bổ sung sau.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 4, 8, 10, 11; code `src/checkpoint/detector.py` (`YoloDetector`, `get_detector`), `src/detection/` (tra lớp theo tên), `configs/settings.yaml`, `configs/data_ppe.yaml`, kết quả kiểm kê ở DA0 mục 7.
- **Cổng chế độ cũ `khuon_mat_bao_ho` giữ nguyên YOLO11s** `weights/ppe_s/weights/best.pt` và kết quả đánh giá cũ. Mô hình mới chỉ dùng cho giám sát (`giam_sat.model`).
- Không train lại hay đổi tham số train trên máy. Không đưa trọng số, ảnh, nhãn vào git.
- Thư viện được thêm: `openvino` (ghim phiên bản). Lớp vẫn **tra theo tên** (`Person`, `Hardhat`, `Safety-Vest`), không ghi cứng số thứ tự.
- Test cũ vẫn OK trên SQLite và MariaDB. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## A. Notebook và nguồn gốc mô hình

1. Đặt `notebooks/train_yolo26s_colab.ipynb` (mình gửi kèm) vào dự án; kiểm tra **không có API key** trong tệp và trong đầu ra đã lưu.
2. Ghi vào `weights/NGUON_MO_HINH.md`: YOLO26s (Ultralytics, giấy phép AGPL-3.0; dùng thương mại cần giấy phép Enterprise), dataset, tham số train, **thuật toán tối ưu thật sự đã dùng** (đọc `weights/ppe_26s/args.yaml` và log; với `optimizer=auto` thì Ultralytics tự chọn, không ghi theo cấu hình), epoch tốt nhất (đọc `results.csv`).
3. Kiểm tra `YOLO('weights/ppe_26s/weights/best.pt').names` có đủ 10 lớp cùng tên như YOLO11s.

## B. Chạy bằng OpenVINO

1. `scripts/xuat_openvino.py --weights <best.pt> --imgsz 640`: gọi `model.export(format="openvino", imgsz=640)`, ra thư mục `<tên>_openvino_model/` cạnh tệp `.pt`. FP32 mặc định; tuỳ chọn `--int8` (cần dữ liệu hiệu chuẩn, chỉ thử nếu kịp).
2. `YoloDetector` nhận được cả tệp `.pt` lẫn thư mục OpenVINO (Ultralytics nạp được thư mục `*_openvino_model`). Kiểm tra tên lớp sau khi nạp bản OpenVINO **giống hệt** bản `.pt`.
3. Cấu hình `giam_sat.model` và `giam_sat.backend` (`pytorch` | `openvino`); chọn `openvino` mà chưa có thư mục xuất thì báo rõ cách chạy `xuat_openvino.py`.
4. **Đối chiếu kết quả:** trên 50 khung, box của bản OpenVINO FP32 và bản PyTorch phải gần như trùng (cùng số box mỗi lớp, IoU ≥ 0,95 sau khi ghép). Ghi tỷ lệ khớp.

## C. Đo tốc độ

`scripts/do_toc_do_yolo.py --video <video phòng lab> --so-khung 200`: với 4 tổ hợp {YOLO11s, YOLO26s} × {PyTorch, OpenVINO}, imgsz 640, chỉ suy luận (không vẽ): ms mỗi khung (trung bình, trung vị, phân vị 95), CPU trung bình. Chạy thêm một lần **khi cổng đang chạy** (`gate.che_do: chi_khuon_mat`) để thấy ảnh hưởng lên nhau. Ghi `docs/bao_cao/ket_qua_goc/toc_do_yolo_<ngày>.md`.

## D. Tập test ảnh phòng lab

Dataset công khai chụp công trường ngoài trời; phòng lab khác hẳn (trong nhà, góc cao, đèn huỳnh quang). Cần một **tập test riêng** quay ở chính chỗ demo.

1. `scripts/trich_anh_lab.py --video <thư mục video> --moi-giay 1 --toi-da 300`: lấy khung theo khoảng thời gian, bỏ khung gần giống khung trước (so ảnh thu nhỏ), lưu vào `data/lab_test/images/` với tên `<video>_<giây>.jpg`.
2. Hướng dẫn mình gán nhãn (Roboflow hoặc Label Studio) với **đúng 3 lớp `Person`, `Hardhat`, `Safety-Vest`**, xuất định dạng YOLO vào `data/lab_test/`. Ghi quy ước: người bị che quá nửa vẫn gán `Person`; mũ, áo chỉ gán khi đang đội, đang mặc (cầm trên tay thì không gán).
3. `scripts/so_sanh_yolo.py`:
   - đổi số lớp trong nhãn của `data/lab_test` sang số lớp **của từng mô hình** theo tên (YOLO11s và YOLO26s đều 10 lớp; nhãn lab chỉ có 3), ghi ra thư mục tạm và tệp `data.yaml` tạm, rồi `model.val(...)` chỉ trên 3 lớp đó;
   - in và lưu bảng: mAP50, mAP50-95 từng lớp và trung bình 3 lớp, cho từng mô hình, trên (a) tập test lab và (b) kết quả tập test Construction Site Safety lấy từ `so_sanh_yolo11s_yolo26s.csv`;
   - ghi `docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngày>.md` và CSV gốc.

## E. Quyết định

Đề xuất mô hình cho `giam_sat.model` theo quy tắc, **không tự đổi khi mình chưa đồng ý**:
- dùng YOLO26s nếu mAP50 trung bình 3 lớp trên **tập test lab** không thấp hơn YOLO11s quá 0,01 **và** bản OpenVINO nhanh hơn;
- ngược lại giữ YOLO11s (vẫn chạy bằng OpenVINO nếu nhanh hơn PyTorch).
Nếu cả hai kém trên tập lab (ví dụ mAP50 của `Hardhat` dưới 0,6), ghi rõ và đề xuất **tinh chỉnh bằng ảnh phòng lab** (tập train lab riêng, không trùng tập test lab) như một việc "nếu kịp"; không tự làm.

## F. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| Y1 | `YoloDetector` với `.pt` và với thư mục OpenVINO (cần tệp thật, bỏ qua có thông báo nếu thiếu) | Cùng tên lớp, tra được `Person`, `Hardhat`, `Safety-Vest` |
| Y2 | `giam_sat.backend = openvino` mà thiếu thư mục xuất | Lỗi tiếng Việt chỉ cách chạy `xuat_openvino.py` |
| Y3 | Đổi số lớp nhãn lab theo tên sang mô hình 10 lớp | Đúng số lớp từng tên; lớp lạ trong nhãn → báo lỗi |
| Y4 | Cổng chế độ cũ | Vẫn dùng YOLO11s cũ; test bảo hộ cũ không đổi |

## G. Báo cáo cuối DA4 (rồi dừng chờ mình xác nhận)

Bảng mAP (Construction Site Safety và tập lab), bảng tốc độ 4 tổ hợp, tỷ lệ khớp OpenVINO / PyTorch, thuật toán tối ưu thật sự của lần train YOLO26s, đề xuất mô hình. Số test trước / sau. Commit.
