**DA4 sửa kế hoạch tập ảnh phòng lab (28/12): chấm 3 mô hình trên 8 video đã quay, không xét ánh sáng.**

Prompt này thay phần D0–D3, E của `PROMPT_DA4_YOLO26.md` bản 2 ở những điểm dưới đây; chỗ nào không nhắc thì giữ như cũ. `PROMPT_DA4_YOLO26.md` đã sửa thành **bản 3** theo đúng nội dung này. `PROMPT_DA4_QUAY_BUOI.md` (kịch bản 21 video) đã đóng: không quay thêm.

**Quy tắc làm việc:** như mọi giai đoạn. Không in, không ghi log URL, mật khẩu, SN camera. Video, ảnh, nhãn nằm trong `data/` (git bỏ qua). Test cũ đạt trên SQLite và MariaDB. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. Hiện trạng (đã làm xong, không làm lại)

- Buổi A ngày 28/12 quay được **8 video** (kế hoạch cũ: 21 video = 7 cảnh × 3 kiểu ánh sáng). Mình đã xem từng video và **đổi tên theo nội dung**, bỏ phần ánh sáng khỏi tên. Không đổi tên lại.
- Nguồn chuẩn từ nay: `data/lab_video/danh_sach_video.csv` (utf-8-sig), cột:
  `stt, ten_tep, canh, so_nguoi_toi_da, ma_nguoi_luc_quay, gio_bat_dau, thoi_luong_giay, so_khung, mo_ta, luu_y, ten_luc_quay, ten_truoc_khi_doi`.
- `nhat_ky_buoi_A.csv` và `tong_ket_buoi_A.txt` giữ làm lịch sử (tên trong đó là tên cũ). Không xoá, không sửa, script không đọc hai tệp này nữa.

| stt | Tệp | Cảnh | Người | Nội dung chính |
|---|---|---|---|---|
| 1 | `du_do_01.mp4` | `du_do` | 3 | 2 người đủ mũ và áo, 1 người không đồ |
| 2 | `thao_mu_01.mp4` | `thao_mu` | 3 | tháo mũ, đặt mũ lên kệ |
| 3 | `thao_ao_01.mp4` | `thao_ao` | 3 | cởi áo vắt vai, cầm tay, mặc lại |
| 4 | `quay_lung_01.mp4` | `quay_lung` | 3–4 | quay lưng, đứng nghiêng; cuối video có áo khoác cam |
| 5 | `dong_nguoi_01.mp4` | `dong_nguoi` | 4 | đứng sát, che nhau một phần |
| 6 | `de_nham_01.mp4` | `de_nham` | 4 | mũ xe máy (đội và cầm), áo khoác cam, người sát camera |
| 7 | `de_nham_02.mp4` (30 giây) | `de_nham` | 4 | không ai đội mũ bảo hộ; mũ xe máy, mũ trắng cầm tay |
| 8 | `khong_do_01.mp4` | `khong_do` | 0–1 | 25 giây đầu phòng trống (mũ trên kệ), sau đó 1 người không đồ, áo để dưới sàn |

## 2. Quyết định

1. `lab_test` = 8 video này, một buổi, **không xét ánh sáng**: không có cột, bảng, test hay kết luận nào theo ánh sáng. Ánh sáng thay đổi trong `thao_mu_01`, `thao_ao_01` chỉ ghi ở cột `luu_y`.
2. Bỏ `buoi_B` / `lab_tinh_chinh` và `buoi_C` / `lab_test_phong_hoc`. Không quay thêm.
3. **Đơn vị phân tích là video.** Các khung trong một video rất giống nhau, nên khoảng tin cậy phải lấy lại theo video, và bảng chi tiết làm theo từng video.
4. **Góc camera là giới hạn của tập lab**, không phải lỗi của một mô hình: camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo; cả 3 mô hình train với `degrees=0`, `shear=0`, `perspective=0` (kiểm lại trong `args.yaml` của từng thư mục `weights/`, ghi số thật vào báo cáo).

## 3. Việc cần làm

### 3.1. `scripts/trich_anh_lab.py`

- Đọc danh sách từ `--danh-sach` (mặc định `data/lab_video/danh_sach_video.csv`). Thiếu tệp video có trong danh sách, hoặc trong `buoi_A/` có `.mp4` không có trong danh sách → dừng, báo lỗi tiếng Việt nêu tên tệp.
- Mỗi video là một đơn vị riêng; bỏ bước chọn "bản tốt nhất theo ánh sáng + cảnh". Cắt cả 8 video.
- **Tối đa 15 ảnh mỗi video, rải đều trên toàn bộ thời lượng** (60 giây → khoảng mỗi 4 giây, 30 giây → mỗi 2 giây), **không** lấy 15 khung đầu. Vẫn bỏ khung gần giống khung trước; bị bỏ thì lấy khung kế tiếp cùng khoảng, không dồn về cuối.
- Tên ảnh `<tên video không đuôi>_<giây, 3 chữ số>.jpg`, ví dụ `de_nham_02_014.jpg`. Cảnh lấy từ CSV, không đoán từ tên.
- Ghi `data/lab_test/danh_sach_anh.csv`: `anh, video, canh, giay`. In số ảnh từng video và tổng.

### 3.2. Nhãn gợi ý, gán nhãn

- Như bản 2: nhãn gợi ý **chỉ có `Person`** vào `data/lab_test/`; `Hardhat`, `Safety-Vest` mình vẽ tay bằng Label Studio trên máy.
- Quy ước **gán theo vật** (nhật ký 28/12). Nhắc riêng trong hướng dẫn gán nhãn: `khong_do_01` có mũ trên kệ, áo dưới sàn → vẫn vẽ `Hardhat`, `Safety-Vest`; mũ bảo hiểm xe máy trong `de_nham_01`, `de_nham_02` không vẽ; áo khoác cam không vẽ `Safety-Vest`; mũ trắng cầm tay trong `de_nham_02` vẽ `Hardhat`.

### 3.3. `scripts/so_sanh_yolo.py`

- Bỏ mọi chỗ đọc ánh sáng hay cảnh từ tên tệp; video và cảnh lấy từ `danh_sach_anh.csv`.
- **Bảng 1:** như cũ, chỉ trên `lab_test`.
- **Bảng 2:** P, R từng lớp ở `conf = 0,35`, IoU ≥ 0,5, kèm khoảng tin cậy 95% bằng **bootstrap theo video**: mỗi lần lấy lại 8 video có hoàn lại (toàn bộ ảnh của video đi cùng nhau), 1.000 lần, cố định hạt giống. Hiệu số Recall `Hardhat` giữa `ppe_26s_sh17` và từng mô hình kia tính **ghép cặp**: cùng bộ video lấy lại cho mọi mô hình trong mỗi lần. Thêm cột khoảng tin cậy theo ảnh để so, ghi rõ bản theo video là bản chính. Ghi chú trong báo cáo: chỉ có 8 cụm nên khoảng tin cậy rộng; không thu hẹp bằng cách dùng bản theo ảnh.
- **Bảng 3: theo từng video (8 dòng)**, mỗi mô hình: số ảnh; số box thật `Person`, `Hardhat`, `Safety-Vest`; Recall `Person`, `Hardhat`, `Safety-Vest`; số box `Hardhat` và `Safety-Vest` báo sai (không khớp nhãn nào). Thêm một dòng gộp cảnh `de_nham` (2 video). Recall `Person` cho biết góc camera ảnh hưởng tới đâu.
- **Bảng 4, Bảng 5:** như bản 2.
- Ghi `docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngày>.md` và CSV gốc; ghi số ảnh, số box từng lớp của tập lab, và mục "Giới hạn của tập lab": 1 buổi, 1 vị trí camera, 1 nhóm 4–5 người cùng quần áo, không có đèn yếu, không có mũ lưỡi trai, góc camera như mục 2.4.

### 3.4. Quyết định mô hình (mục E)

- Điều kiện **Giữ** / **đổi** như bản 2, trên `lab_test` 8 video; hiệu số chỉ coi là rõ khi khoảng tin cậy theo video không chứa 0.
- Mọi mô hình đều kém (mAP50 `Hardhat` dưới 0,6, hoặc Recall `Person` thấp ở nhiều video): ghi rõ, đề xuất theo thứ tự **(1) chỉnh lại góc camera** (đặt ở cạnh phòng, chúc nhẹ để người đứng thẳng trong hình) rồi quay vài video kiểm tra, **(2) tinh chỉnh mô hình** như việc "nếu kịp". Không tự làm.

### 3.5. `scripts/quay_buoi.py`, `configs/kich_ban_quay.yaml`

Không sửa phần quay. Thêm `dong: true` cho `buoi_A` trong YAML; script gặp buổi đã đóng thì từ chối (thông báo tiếng Việt, không tạo tệp), để không có video mới mang tên kiểu cũ lẫn vào tập chấm điểm.

### 3.6. `data/lab_video/thong_tin_buoi_A.json`

Giữ nguyên các khóa cũ, thêm: `"trang_thai": "đã đóng 28/12, 8 video"`, `"anh_sang": "không xét"`, `"goc_camera": "đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo"`, `"danh_sach": "danh_sach_video.csv"`.

### 3.7. Tài liệu

- `DE_TAI_DO_AN.md`: sửa theo phụ lục dưới.
- `prompt_dai_tu/` trong repo: thay `PROMPT_DA4_YOLO26.md`, `PROMPT_DA4_QUAY_BUOI.md`, `00_HUONG_DAN_SU_DUNG.md` bằng bản mình gửi kèm, thêm tệp này.
- Trong `docs/`, chỗ nào nói 21 video, 3 kiểu ánh sáng, buổi B, buổi C cho tập lab thì sửa theo prompt này.

## 4. Test

| Mã | Tình huống | Mong đợi |
|---|---|---|
| Y8 | `trich_anh_lab.py` trên thư mục giả 3 video (60 s, 30 s, 60 s) + CSV | Mỗi video ≤ 15 ảnh; ảnh rải cả video (có ảnh ở 1/4 cuối); tên đúng mẫu; `danh_sach_anh.csv` đúng; thiếu video trong CSV hoặc thừa video ngoài CSV → lỗi tiếng Việt |
| Y9 | Bootstrap theo video trên dữ liệu giả 4 video biết trước đáp án | Cùng hạt giống thì cùng khoảng; ảnh của một video luôn đi cùng nhau; hiệu số ghép cặp đúng; khi mọi video giống nhau thì khoảng theo video và theo ảnh gần nhau |
| Y10 | `quay_buoi.py` với buổi `dong: true` | Từ chối, không tạo tệp |

Test cũ của `trich_anh_lab.py` được sửa theo cách đặt tên mới; liệt kê test đã sửa trong báo cáo.

## 5. Báo cáo rồi dừng

Commit, số test trước / sau, số ảnh từng video và tổng, `git status` không có ảnh hay video, lệnh mở Label Studio và đường dẫn thư mục để mình gán nhãn. **Dừng chờ mình gán nhãn xong** rồi mới chạy mục 3.3 trên nhãn thật và mục 3.4.

## Phụ lục. Sửa `DE_TAI_DO_AN.md`

Thay nguyên dòng (tìm theo phần đầu dòng), giữ mọi chỗ khác.

1. Mục 9, dòng bắt đầu `| DA4 |`:
```
| DA4 | Mô hình phát hiện bảo hộ cho phòng lab: nguồn gốc 3 mô hình, OpenVINO, tốc độ, tập ảnh phòng lab 8 video, chọn mô hình | `PROMPT_DA4_YOLO26.md` (bản 3) + `PROMPT_DA4_DOI_TAP_LAB.md` + `train_yolo26s_colab.ipynb` + `train_yolo26s_ghep_sh17_colab.ipynb` |
```
2. Mục 10, dòng bắt đầu `| Phát hiện bảo hộ |`:
```
| Phát hiện bảo hộ | **Tập ảnh phòng lab `lab_test` (trọng tài chính, không dùng khi huấn luyện)**: 8 video quay ngày 28/12 bằng camera Imou ở vị trí giám sát, tối đa 15 ảnh mỗi video, không xét ánh sáng; phụ: test bộ cũ (trùng ảnh gốc với train, chỉ để so), phần sạch của bộ cũ, test Ultralytics, test SH17 | mAP50, mAP50-95, recall 3 lớp `Person`/`Hardhat`/`Safety-Vest`, khoảng tin cậy lấy lại theo video, bảng theo từng video; ms/khung PyTorch / OpenVINO |
```
3. Mục 13: thêm nguyên văn khối dưới đây vào cuối:

**2026-12-28 (đổi kế hoạch tập ảnh phòng lab):**
- Buổi A chỉ quay 8 video thay vì 21 (7 cảnh × 3 kiểu ánh sáng). Bỏ chiều ánh sáng: không đủ video cho từng kiểu, và tên tệp có tiền tố ánh sáng làm bảng so sánh trông như có so ánh sáng. Bỏ buổi B (`lab_tinh_chinh`) và buổi C (`lab_test_phong_hoc`).
- 8 video được xem lại từng đoạn và đặt tên theo nội dung: `du_do_01`, `thao_mu_01`, `thao_ao_01`, `quay_lung_01`, `dong_nguoi_01`, `de_nham_01`, `de_nham_02`, `khong_do_01`. Danh sách, mô tả, tên cũ ở `data/lab_video/danh_sach_video.csv`; `nhat_ky_buoi_A.csv` giữ làm lịch sử.
- Cắt tối đa 15 ảnh mỗi video, rải đều cả video. Khoảng tin cậy tính bằng bootstrap theo video, bảng chi tiết theo từng video.
- Giới hạn của tập lab: 1 buổi, 1 vị trí camera, 1 nhóm 4–5 người cùng quần áo; không có đèn yếu, không có mũ lưỡi trai. Camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo, trong khi 3 mô hình train không xoay ảnh (`degrees=0`, `perspective=0`). Nếu điểm thấp, ưu tiên chỉnh góc camera trước khi tinh chỉnh mô hình.
