# Nguồn và giấy phép các mô hình

Thư mục `weights/` không đưa vào git (`.gitignore`: `weights/*`), trừ tệp này. Tải lại bằng
`.venv\Scripts\python.exe scripts\download_face_models.py` (kiểm SHA-256, tệp đã đúng thì không tải lại).

## Mô hình khuôn mặt (`weights/face/`)

| Mô hình | Tệp | Nguồn | Giấy phép | SHA-256 | Ngày tải |
|---|---|---|---|---|---|
| YuNet (tìm mặt) | `face/face_detection_yunet_2023mar.onnx` | [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet) | MIT | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` | trước DA0 |
| YuNet 2026may (tuỳ chọn, chưa dùng) | `face/face_detection_yunet_2026may.onnx` | như trên | MIT | `ebafce4e3c118d6554634be5c27ab333b4c047a9a8c3faf1d7cf93101c22f0f0` | trước DA0 |
| SFace (nhận dạng, vector 128 chiều) | `face/face_recognition_sface_2021dec.onnx` | [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface) | Apache-2.0 | `0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79` | trước DA0 |
| **AuraFace v1** (nhận dạng ResNet100, vector 512 chiều) | `face/auraface/glintr100.onnx` (260,7 MB) | Hugging Face [`fal/AuraFace-v1`](https://huggingface.co/fal/AuraFace-v1), commit `af6d057c9b0ec4071d4c49c80e3539258798b609` | **Apache-2.0** (thẻ mô hình và tệp `LICENSE.md` của repo) | `a7933ea5330113b01c9b60351d8f4c33003f145d8470ac5f0e52ee2effe25c60` | 22/12/2026 |
| **MiniFASNet V2** (chống giả mạo, 3 lớp, đầu vào 80×80) | `face/minifasnet/minifasnet_v2.onnx` (1,7 MB) | Hugging Face [`yakhyo/uniface-weights`](https://huggingface.co/yakhyo/uniface-weights) (bản sao trọng số của thư viện UniFace), commit `ec6221554255eb07731c5428e599b7f21dc169ec` | **Apache-2.0**: bảng giấy phép trong README của repo trọng số ghi `minifasnet_v2` lấy từ [minivision-ai/Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing), giấy phép Apache-2.0 | `b32929adc2d9c34b9486f8c4c7bc97c1b69bc0ea9befefc380e4faae4e463907` | 22/12/2026 |
| **MiniFASNet V1SE** (chống giả mạo, ghép với V2, đầu vào 80×80, vùng cắt 4,0 lần khung mặt) | `face/minifasnet/minifasnet_v1se.onnx` (1,7 MB) | như MiniFASNet V2: [`yakhyo/uniface-weights`](https://huggingface.co/yakhyo/uniface-weights), commit `ec6221554255eb07731c5428e599b7f21dc169ec` | **Apache-2.0**: README của repo trọng số ghi `minifasnet_v1se` lấy từ [minivision-ai/Silent-Face-Anti-Spoofing](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing), giấy phép Apache-2.0 | `ebab7f90c7833fbccd46d3a555410e78d969db5438e169b6524be444862b3676` | 23/12/2026 |

Ghi chú:

- Repo `fal/AuraFace-v1` còn có bộ tìm mặt (`scrfd_10g_bnkps.onnx`), mốc khuôn mặt (`1k3d68.onnx`, `2d106det.onnx`)
  và tuổi / giới tính (`genderage.onnx`). **Không tải, không dùng**: hệ thống chỉ lấy mô hình nhận dạng `glintr100.onnx`,
  còn tìm mặt vẫn bằng YuNet.
- SHA-256 của AuraFace và MiniFASNet lấy từ API của Hugging Face (trường `lfs.oid`) và kiểm lại sau khi tải.
- Repo `yakhyo/uniface-weights` ghi rõ giấy phép **khác nhau theo từng mô hình**; nhiều tệp khác trong repo (SCRFD,
  ArcFace của InsightFace, SegFormer…) chỉ được dùng cho nghiên cứu phi thương mại. Hệ thống chỉ dùng `minifasnet_v2.onnx`
  và `minifasnet_v1se.onnx`.
- Ghép hai mô hình chống giả mạo như repo gốc Silent-Face-Anti-Spoofing (`test.py`): V2 nhận vùng cắt 2,7 lần khung mặt,
  V1SE nhận vùng cắt 4,0 lần, mỗi mô hình cho xác suất 3 lớp sau softmax; cộng hai xác suất rồi chia 2, lớp 1 là "mặt
  thật" (`src/face/anti_spoof.py`, `chong_gia_mao.model_v1se`). Chưa tải V1SE thì chỉ chạy V2.
- Thông tin giấy phép là căn cứ để chọn mô hình, không phải tư vấn pháp lý; cần đối chiếu văn bản gốc của từng repo.

## InsightFace `buffalo_l`: bộ nhận dạng mặc định của đồ án (giấy phép phi thương mại)

| Mô hình | Tệp | Nguồn | Giấy phép | SHA-256 | Ngày tải |
|---|---|---|---|---|---|
| **w600k_r50** (nhận dạng ResNet50 huấn luyện trên WebFace600K, vector 512 chiều; mô hình nhận dạng của gói `buffalo_l`) | `face/buffalo_l/w600k_r50.onnx` (174,4 MB) | Tệp `w600k_r50.onnx` trong `buffalo_l.zip`, bản phát hành [`deepinsight/insightface` v0.7](https://github.com/deepinsight/insightface/releases/tag/v0.7) | **Chỉ dùng cho nghiên cứu phi thương mại** (InsightFace: "ALL models are available for non-commercial research purposes only") | `4c06341c33c2ca1f86781dab0e829f88ad5b64be9fba56e56bc9ebdefc619e43` (đo khi tải lần đầu; bản phát hành không công bố SHA-256) | 23/12/2026 |

> **Giấy phép:** InsightFace ghi "ALL models are available for non-commercial research purposes only". Đồ án dùng
> `w600k_r50` cho **mục đích học tập** (phi thương mại). **Triển khai thương mại thì đổi `face.recognizer` về `sface`
> (Apache-2.0) hoặc mua giấy phép của InsightFace.** Ứng dụng ghi một dòng log nhắc điều này mỗi lần khởi động với
> `face.recognizer: w600k_r50`.

Cách dùng (quyết định ngày 23/12/2026, `DE_TAI_DO_AN.md` mục 4 và 13):

- **Bộ nhận dạng mặc định của đồ án:** `face.recognizer: w600k_r50`, `face.engine: openvino`, tệp ở
  `face.w600k_r50_model` (`src/face/recognizers/w600k.py`). Lý do: trên dữ liệu dự án d' 8,48 so với 5,90 của SFace,
  LFW 99,85 %; mỗi lượt chậm hơn SFace khoảng 0,2 giây. Ngưỡng 0,31 / 0,10 là **tạm** (4 người), hiệu chỉnh chính thức
  khi có ≥ 8–10 người đăng ký (`docs/VIEC_TREO.md`).
- Trước ngày 23/12/2026 chỉ dùng trong script đánh giá (`scripts/danh_gia_lfw.py`, `scripts/kiem_tra_auraface.py`,
  `scripts/do_w600k.py`); các script này vẫn chạy được.
- **Không cài gói `insightface`**, không đưa vào `requirements.txt`. Chỉ lấy một tệp mô hình nhận dạng và chạy bằng bộ
  bọc ONNX dùng chung với AuraFace (`src/face/recognizers/onnx_arcface.py`, ONNX Runtime hoặc OpenVINO đã có sẵn trong
  dự án). Các tệp khác của gói (`det_10g.onnx`, `1k3d68.onnx`, `2d106det.onnx`, `genderage.onnx`) không tải; tìm mặt và
  căn mặt vẫn bằng YuNet.
- `scripts\download_face_models.py` tải tệp này cùng các mô hình khác: script đọc mục lục của tệp zip (288,6 MB) rồi chỉ
  tải phần dữ liệu của `w600k_r50.onnx` (khoảng 160 MB) bằng yêu cầu HTTP Range, giải nén, kiểm CRC32 và kích thước ghi
  trong zip, rồi kiểm SHA-256 ở bảng trên.
- Đổi mô hình thì mẫu cũ không so khớp được nữa: tạo lại vector từ ảnh mẫu đã lưu bằng
  `scripts\tao_lai_vector.py --mo-hinh <tên>` (giữ mẫu của mô hình cũ), hoặc nút "Tạo lại từ ảnh mẫu" ở tab Khuôn mặt.

## Phát hiện bảo hộ

Ba mô hình do chủ dự án huấn luyện trên Google Colab (GPU T4). `ppe_s` dùng ở cổng chế độ cũ (`model.weights`);
`ppe_26s_sh17` **đã chốt 28/12/2026** cho giám sát phòng lab (`giam_sat.model`), chấm trên tập ảnh phòng lab (đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào);
`ppe_26s` làm đối chứng. Số lấy từ `args.yaml`, `results.csv`, `so_luong_du_lieu.csv` trong thư mục từng mô hình.

| | `ppe_s` | `ppe_26s` | `ppe_26s_sh17` |
|---|---|---|---|
| Tệp | `ppe_s/weights/best.pt` | `ppe_26s/weights/best.pt` | `ppe_26s_sh17/weights/best.pt` |
| Mô hình gốc | `yolo11s.pt` | `yolo26s.pt` | `yolo26s.pt` |
| Ultralytics khi train | 8.4.177 | 8.4.260 | 8.4.262 |
| Lớp | 10 lớp (thứ tự bên dưới) | 10 lớp, giống `ppe_s` | `0 Person, 1 Hardhat, 2 Safety-Vest` |
| Dữ liệu | Construction Site Safety v3: train 5.518, valid 555, test 278 ảnh | như `ppe_s` | Bộ ghép: train 12.697, val 1.565 ảnh |
| Tham số train | 100 epoch, imgsz 640, batch 16, patience 20, seed 0, `close_mosaic` 10, `optimizer=auto` | như `ppe_s` | như `ppe_s` |
| Thuật toán tối ưu thật sự | AdamW(lr=0,000714, momentum=0,9), **suy ra** từ quy tắc của Ultralytics vì không còn log: 8.700 bước ≤ 10.000 | AdamW(lr=0,000714, momentum=0,9), theo log | MuSGD(lr=0,01, momentum=0,9), theo log (19.900 bước > 10.000) |
| Epoch tốt nhất | 99 | 89 | 93 |
| Thời gian train | 2,48 giờ | 3,04 giờ | 7,36 giờ, 3 phiên: epoch 1–40, 41–93, 94–100 (chạy tiếp bằng `resume`) |
| Val tại `best.pt` (tập val khác nhau, **không so chéo**) | mAP50 0,828, mAP50-95 0,591 | 0,844, 0,605 | 0,867, 0,656 |
| Giấy phép mô hình | AGPL-3.0 | AGPL-3.0 | AGPL-3.0; dữ liệu SH17: **chỉ học tập, nghiên cứu** |
| SHA-256 (kiểm lại 27/12/2026, khớp) | `4af80ade15d827ca51a36f0102ef6a0a1708bf253b8b8e011ec97056f5cc7633` | `7f4f0002b1629c73cdd9f02fd795dd0143abd67b6266287cc43936f8b551e6e4` | `cdb33073e0195e0846ca66f2a2cfbaf91a354510e95baa43496fa70d170ca14c` |

Thứ tự 10 lớp của `ppe_s`, `ppe_26s` (đọc từ `best.pt`): `0 Mask, 1 Safety-Vest, 2 NO-Safety-Vest, 3 Person, 4 machinery,
5 Safety-Cone, 6 vehicle, 7 Hardhat, 8 NO-Mask, 9 NO-Hardhat`. Code luôn tra lớp theo tên.

> **Giấy phép:** YOLO11, YOLO26 của Ultralytics theo AGPL-3.0; dùng thương mại mà không mở mã nguồn thì cần giấy phép
> Enterprise. SH17 theo CC BY-NC-SA 4.0 nên **`ppe_26s_sh17` chỉ dùng cho học tập, nghiên cứu**. Triển khai thương mại
> phải train lại bằng dữ liệu cho phép.

### Số ảnh và số box của bộ ghép (`ppe_26s_sh17`)

| Tập | Nguồn | Ảnh | Person | Hardhat | Safety-Vest |
|---|---|---|---|---|---|
| train | css | 5.518 | 19.316 | 6.493 | 6.034 |
| train | cppe | 700 | 1.754 | 1.144 | 1.320 |
| train | sh17 | 6.479 | 11.068 | 773 | 433 |
| val | css | 555 | 2.005 | 704 | 681 |
| val | cppe | 200 | 481 | 294 | 340 |
| val | sh17 | 810 | 1.392 | 71 | 40 |
| test_css | css | 278 | 1.065 | 345 | 343 |
| test_css_sach | css | 60 | 162 | 77 | 65 |
| test_cppe | cppe | 100 | 208 | 138 | 156 |
| test_sh17 | sh17 | 810 | 1.342 | 83 | 57 |

### Nguồn dữ liệu

- **`css`: Construction Site Safety v3** (Roboflow Universe, workspace `007-kd2zw`, project
  `construction-site-safety-rmep1`, version 3), CC BY 4.0. Tên lớp trong bản tải về bị sai, thứ tự đúng đã xác minh
  (`DE_TAI_DO_AN.md` mục 13, 27/12/2026).
  **Rò rỉ dữ liệu:** 5.518 ảnh train chỉ từ 632 ảnh gốc; 92 % ảnh valid và 94 % ảnh test trùng ảnh gốc với train. Không
  dùng mAP trên test của bộ này làm độ chính xác thực tế.
- **`cppe`: Ultralytics Construction-PPE**, bản tháng 11/2026, 1.000 ảnh, CC BY 4.0. **Gồm cả ảnh chụp và ảnh do máy
  tạo.** Trong bộ ghép: 700 train, 200 val, 100 ảnh giữ riêng làm `test_cppe`. Trích dẫn: Ultralytics team, "Ultralytics
  Construction-PPE Dataset", 2026, https://docs.ultralytics.com/datasets/detect/construction-ppe.
- **`sh17`: SH17** (Kaggle `mugheesahmad/sh17-dataset-for-ppe-detection`), 8.099 ảnh lấy từ Pexels, CC BY-NC-SA 4.0.
  Lớp dùng: `person` 0, `helmet` 10, `safety-vest` 16. Trong bộ ghép: 6.479 train, 810 val, 810 `test_sh17`. Trích dẫn:
  H. M. Ahmad, A. Rahimi, "SH17: A dataset for human safety and personal protective equipment detection in manufacturing
  industry", *Journal of Safety Science and Resilience*, 6(2), 175–185, 2025, doi:10.1016/j.jnlssr.2024.09.002.
- Ảnh test gần trùng ảnh train (dHash 256 bit, ngưỡng 25) đã bị loại khỏi các tập test của bộ ghép.

### Phiên bản ultralytics và hai đầu ra của YOLO26

Dự án dùng ultralytics **8.4.262** từ 28/12/2026 (trước đó 8.4.152). Kiểm trên 50 khung với `ppe_26s_sh17`, imgsz 640, conf
0,25, tiêu chí khớp như B4 (`docs/bao_cao/ket_qua_goc/so_phien_ban_yolo_20261228.md`):

| So với 8.4.262 mặc định (có NMS) | Khung khớp |
|---|---|
| 8.4.152 mặc định (có NMS) | 50/50 |
| 8.4.152 PyTorch, `nms=False` | 5/50 |
| OpenVINO CPU của dự án (xuất với `nms=False`) | 5/50 |

Hai phiên bản cho kết quả như nhau trên cùng một đầu ra. Khác biệt là do YOLO26 có hai đầu ra (có NMS và không NMS) cho điểm
tin cậy khác nhau. Mặc định của ultralytics là đầu ra có NMS; dự án đang dùng đầu ra không NMS.

### Bản OpenVINO

`<mô hình>/weights/best_openvino_model/` tạo từ `best.pt` bằng `scripts\xuat_openvino.py` (FP32, kích thước vào động;
YOLO26 xuất đầu ra không NMS). Không vào git, xuất lại lúc nào cũng được. Đối chiếu với bản `.pt`:
`docs/bao_cao/ket_qua_goc/khop_openvino_20261228.md`.
