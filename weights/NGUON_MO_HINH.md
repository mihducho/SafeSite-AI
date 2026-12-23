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

| Mô hình | Tệp | Nguồn | Giấy phép |
|---|---|---|---|
| YOLO11s tự huấn luyện | `ppe_s/weights/best.pt` | Huấn luyện trên Colab (Giai đoạn 1), dataset Roboflow `007-kd2zw/construction-site-safety-rmep1` phiên bản 3 (CC BY 4.0, theo `ppe_s/data.yaml`) | Ultralytics AGPL-3.0 |

YOLO26s (DA4) sẽ được ghi thêm vào đây khi huấn luyện xong.
