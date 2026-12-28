# So sánh mô hình bảo hộ trên tập ảnh phòng lab (28/12/2026 20:58)

Tên mô hình không ghi gì thêm = đầu ra **chính thức** (đang chạy thật). `(có NMS)` = đầu ra thứ hai của YOLO26, chỉ để so.

> **Đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào.**
> Cách tạo nhãn nháp: `DE_TAI_DO_AN.md` mục 13.

## Tập `lab_test`

115 ảnh từ 8 video; số box đáp án: Person 355, Hardhat 181, Safety-Vest 214.

### Bảng 1. mAP (model.val, 3 lớp dùng)

| Mô hình | Person mAP50 | Person mAP50-95 | Hardhat mAP50 | Hardhat mAP50-95 | Safety-Vest mAP50 | Safety-Vest mAP50-95 | TB mAP50 | TB mAP50-95 |
|---|---|---|---|---|---|---|---|---|
| ppe_s | 0,507 | 0,150 | 0,499 | 0,255 | 0,579 | 0,321 | 0,528 | 0,242 |
| ppe_26s | 0,632 | 0,303 | 0,535 | 0,362 | 0,326 | 0,207 | 0,498 | 0,291 |
| ppe_26s (có NMS) | 0,702 | 0,345 | 0,535 | 0,355 | 0,409 | 0,247 | 0,549 | 0,315 |
| ppe_26s_sh17 | 0,716 | 0,463 | 0,761 | 0,487 | 0,766 | 0,515 | 0,747 | 0,488 |
| ppe_26s_sh17 (có NMS) | 0,742 | 0,478 | 0,788 | 0,516 | 0,800 | 0,526 | 0,777 | 0,506 |

### Bảng 2. Tại conf = 0,35, IoU ≥ 0,5

KTC = khoảng tin cậy 95%, bootstrap 1.000 lần. **Bản chính là KTC theo video** (lấy lại cả video, ảnh của một video đi cùng nhau); KTC theo ảnh chỉ để so. Chỉ có 8 video nên khoảng rộng.

| Mô hình | Lớp | P | KTC P theo video | KTC P theo ảnh | R | KTC R theo video | KTC R theo ảnh | Đúng | Báo sai | Sót |
|---|---|---|---|---|---|---|---|---|---|---|
| ppe_s | Person | 0,710 | [0,688; 0,733] | [0,658; 0,758] | 0,414 | [0,349; 0,469] | [0,371; 0,455] | 147 | 60 | 208 |
| ppe_s | Hardhat | 0,808 | [0,644; 0,929] | [0,730; 0,876] | 0,464 | [0,230; 0,671] | [0,376; 0,544] | 84 | 20 | 97 |
| ppe_s | Safety-Vest | 0,874 | [0,789; 0,944] | [0,811; 0,930] | 0,421 | [0,339; 0,489] | [0,377; 0,459] | 90 | 13 | 124 |
| ppe_26s | Person | 0,867 | [0,803; 0,942] | [0,812; 0,919] | 0,532 | [0,438; 0,618] | [0,481; 0,579] | 189 | 29 | 166 |
| ppe_26s | Hardhat | 0,923 | [0,837; 0,976] | [0,872; 0,976] | 0,464 | [0,222; 0,667] | [0,380; 0,546] | 84 | 7 | 97 |
| ppe_26s | Safety-Vest | 0,960 | [0,900; 1,000] | [0,879; 1,000] | 0,112 | [0,070; 0,164] | [0,073; 0,154] | 24 | 1 | 190 |
| ppe_26s (có NMS) | Person | 0,812 | [0,746; 0,872] | [0,763; 0,860] | 0,561 | [0,457; 0,651] | [0,506; 0,613] | 199 | 46 | 156 |
| ppe_26s (có NMS) | Hardhat | 0,905 | [0,778; 0,960] | [0,849; 0,956] | 0,475 | [0,223; 0,689] | [0,390; 0,559] | 86 | 9 | 95 |
| ppe_26s (có NMS) | Safety-Vest | 1,000 | [1,000; 1,000] | [1,000; 1,000] | 0,126 | [0,084; 0,172] | [0,084; 0,171] | 27 | 0 | 187 |
| ppe_26s_sh17 | Person | 0,891 | [0,804; 0,948] | [0,846; 0,930] | 0,555 | [0,452; 0,655] | [0,505; 0,604] | 197 | 24 | 158 |
| ppe_26s_sh17 | Hardhat | 0,906 | [0,824; 0,968] | [0,862; 0,948] | 0,696 | [0,476; 0,875] | [0,618; 0,766] | 126 | 13 | 55 |
| ppe_26s_sh17 | Safety-Vest | 0,992 | [0,976; 1,000] | [0,975; 1,000] | 0,598 | [0,437; 0,743] | [0,528; 0,668] | 128 | 1 | 86 |
| ppe_26s_sh17 (có NMS) | Person | 0,901 | [0,828; 0,958] | [0,858; 0,937] | 0,563 | [0,461; 0,662] | [0,514; 0,612] | 200 | 22 | 155 |
| ppe_26s_sh17 (có NMS) | Hardhat | 0,915 | [0,828; 0,976] | [0,868; 0,957] | 0,713 | [0,506; 0,879] | [0,634; 0,782] | 129 | 12 | 52 |
| ppe_26s_sh17 (có NMS) | Safety-Vest | 0,978 | [0,952; 0,994] | [0,952; 1,000] | 0,621 | [0,442; 0,790] | [0,550; 0,689] | 133 | 3 | 81 |

Hiệu số tính ghép cặp: mỗi lần lấy lại, mọi mô hình dùng cùng một bộ video.

| Hiệu Recall Hardhat | Giá trị | KTC theo video | Chứa 0? | KTC theo ảnh |
|---|---|---|---|---|
| ppe_26s_sh17 − ppe_s | 0,232 | [0,138; 0,333] | không | [0,165; 0,299] |
| ppe_26s_sh17 − ppe_26s | 0,232 | [0,153; 0,333] | không | [0,168; 0,297] |

### Bảng 3. Theo từng video (conf 0,35)

| Video | Số ảnh | Box thật Person | Box thật Hardhat | Box thật Safety-Vest | Mô hình | R Person | R Hardhat | R Safety-Vest | Hardhat báo sai | Safety-Vest báo sai |
|---|---|---|---|---|---|---|---|---|---|---|
| de_nham_01 | 15 | 57 | 23 | 30 | ppe_s | 0,439 | 0,478 | 0,500 | 5 | 3 |
| de_nham_01 | 15 | 57 | 23 | 30 | ppe_26s | 0,456 | 0,478 | 0,133 | 3 | 0 |
| de_nham_01 | 15 | 57 | 23 | 30 | ppe_26s (có NMS) | 0,474 | 0,478 | 0,167 | 2 | 0 |
| de_nham_01 | 15 | 57 | 23 | 30 | ppe_26s_sh17 | 0,649 | 0,870 | 0,633 | 7 | 1 |
| de_nham_01 | 15 | 57 | 23 | 30 | ppe_26s_sh17 (có NMS) | 0,667 | 0,870 | 0,700 | 7 | 1 |
| de_nham_02 | 15 | 48 | 18 | 29 | ppe_s | 0,396 | 0,000 | 0,448 | 1 | 1 |
| de_nham_02 | 15 | 48 | 18 | 29 | ppe_26s | 0,646 | 0,056 | 0,207 | 0 | 0 |
| de_nham_02 | 15 | 48 | 18 | 29 | ppe_26s (có NMS) | 0,688 | 0,056 | 0,207 | 1 | 0 |
| de_nham_02 | 15 | 48 | 18 | 29 | ppe_26s_sh17 | 0,792 | 0,222 | 0,828 | 2 | 0 |
| de_nham_02 | 15 | 48 | 18 | 29 | ppe_26s_sh17 (có NMS) | 0,792 | 0,333 | 0,828 | 2 | 0 |
| dong_nguoi_01 | 15 | 59 | 29 | 30 | ppe_s | 0,492 | 0,931 | 0,300 | 1 | 5 |
| dong_nguoi_01 | 15 | 59 | 29 | 30 | ppe_26s | 0,525 | 0,828 | 0,033 | 0 | 0 |
| dong_nguoi_01 | 15 | 59 | 29 | 30 | ppe_26s (có NMS) | 0,559 | 0,862 | 0,033 | 0 | 0 |
| dong_nguoi_01 | 15 | 59 | 29 | 30 | ppe_26s_sh17 | 0,627 | 1,000 | 0,600 | 1 | 0 |
| dong_nguoi_01 | 15 | 59 | 29 | 30 | ppe_26s_sh17 (có NMS) | 0,644 | 1,000 | 0,633 | 1 | 1 |
| du_do_01 | 15 | 45 | 30 | 30 | ppe_s | 0,244 | 0,733 | 0,467 | 1 | 1 |
| du_do_01 | 15 | 45 | 30 | 30 | ppe_26s | 0,267 | 0,833 | 0,033 | 2 | 0 |
| du_do_01 | 15 | 45 | 30 | 30 | ppe_26s (có NMS) | 0,267 | 0,867 | 0,067 | 1 | 0 |
| du_do_01 | 15 | 45 | 30 | 30 | ppe_26s_sh17 | 0,356 | 1,000 | 0,867 | 1 | 0 |
| du_do_01 | 15 | 45 | 30 | 30 | ppe_26s_sh17 (có NMS) | 0,356 | 1,000 | 0,967 | 0 | 0 |
| khong_do_01 | 10 | 8 | 10 | 5 | ppe_s | 0,375 | 0,000 | 0,200 | 0 | 0 |
| khong_do_01 | 10 | 8 | 10 | 5 | ppe_26s | 0,625 | 0,000 | 0,400 | 0 | 0 |
| khong_do_01 | 10 | 8 | 10 | 5 | ppe_26s (có NMS) | 0,750 | 0,000 | 0,400 | 0 | 0 |
| khong_do_01 | 10 | 8 | 10 | 5 | ppe_26s_sh17 | 0,625 | 0,200 | 0,200 | 0 | 0 |
| khong_do_01 | 10 | 8 | 10 | 5 | ppe_26s_sh17 (có NMS) | 0,625 | 0,200 | 0,200 | 0 | 0 |
| quay_lung_01 | 15 | 48 | 28 | 30 | ppe_s | 0,438 | 0,536 | 0,500 | 8 | 0 |
| quay_lung_01 | 15 | 48 | 28 | 30 | ppe_26s | 0,688 | 0,607 | 0,100 | 1 | 0 |
| quay_lung_01 | 15 | 48 | 28 | 30 | ppe_26s (có NMS) | 0,667 | 0,607 | 0,133 | 2 | 0 |
| quay_lung_01 | 15 | 48 | 28 | 30 | ppe_26s_sh17 | 0,500 | 0,750 | 0,733 | 2 | 0 |
| quay_lung_01 | 15 | 48 | 28 | 30 | ppe_26s_sh17 (có NMS) | 0,500 | 0,750 | 0,733 | 1 | 0 |
| thao_ao_01 | 15 | 45 | 18 | 30 | ppe_s | 0,533 | 0,278 | 0,233 | 4 | 2 |
| thao_ao_01 | 15 | 45 | 18 | 30 | ppe_26s | 0,622 | 0,167 | 0,167 | 0 | 1 |
| thao_ao_01 | 15 | 45 | 18 | 30 | ppe_26s (có NMS) | 0,622 | 0,167 | 0,167 | 1 | 0 |
| thao_ao_01 | 15 | 45 | 18 | 30 | ppe_26s_sh17 | 0,556 | 0,278 | 0,333 | 0 | 0 |
| thao_ao_01 | 15 | 45 | 18 | 30 | ppe_26s_sh17 (có NMS) | 0,556 | 0,278 | 0,300 | 1 | 1 |
| thao_mu_01 | 15 | 45 | 25 | 30 | ppe_s | 0,333 | 0,160 | 0,533 | 0 | 1 |
| thao_mu_01 | 15 | 45 | 25 | 30 | ppe_26s | 0,511 | 0,120 | 0,067 | 1 | 0 |
| thao_mu_01 | 15 | 45 | 25 | 30 | ppe_26s (có NMS) | 0,622 | 0,120 | 0,067 | 2 | 0 |
| thao_mu_01 | 15 | 45 | 25 | 30 | ppe_26s_sh17 | 0,333 | 0,600 | 0,267 | 0 | 0 |
| thao_mu_01 | 15 | 45 | 25 | 30 | ppe_26s_sh17 (có NMS) | 0,356 | 0,640 | 0,267 | 0 | 0 |
| gộp cảnh de_nham | 30 | 105 | 41 | 59 | ppe_s | 0,419 | 0,268 | 0,475 | 6 | 4 |
| gộp cảnh de_nham | 30 | 105 | 41 | 59 | ppe_26s | 0,543 | 0,293 | 0,169 | 3 | 0 |
| gộp cảnh de_nham | 30 | 105 | 41 | 59 | ppe_26s (có NMS) | 0,571 | 0,293 | 0,186 | 3 | 0 |
| gộp cảnh de_nham | 30 | 105 | 41 | 59 | ppe_26s_sh17 | 0,714 | 0,585 | 0,729 | 9 | 1 |
| gộp cảnh de_nham | 30 | 105 | 41 | 59 | ppe_26s_sh17 (có NMS) | 0,724 | 0,634 | 0,763 | 9 | 1 |

Báo sai = box không khớp nhãn nào cùng lớp (IoU ≥ 0,5). Nhãn gán theo vật: mũ bảo hộ cầm tay, áo phản quang vắt vai hay để trên bàn đều có nhãn, nên phát hiện chúng là đúng; mũ bảo hiểm xe máy, mũ lưỡi trai, nón, áo cam / vàng thường không có nhãn, nên nhận nhầm chúng là báo sai. Quan trọng nhất ở cảnh `de_nham`. Recall `Person` theo từng video cho biết góc camera ảnh hưởng tới đâu.

### Bảng 4. Ngưỡng đề xuất cho `ppe_26s_sh17` (F1 lớn nhất, quét 0,10–0,70 bước 0,05; chỉ đề xuất)

| Lớp | conf | F1 | P | R |
|---|---|---|---|---|
| Person | 0,15 | 0,695 | 0,814 | 0,606 |
| Hardhat | 0,35 | 0,787 | 0,906 | 0,696 |
| Safety-Vest | 0,10 | 0,787 | 0,930 | 0,682 |

Ngưỡng này chọn trên chính tập chấm điểm nên lạc quan; không dùng để báo cáo độ chính xác. Chỉ tính trên đầu ra chính thức (cùng đầu ra lúc chạy thật): không dùng ngưỡng này cho đầu ra kia.

### Bảng 6. Hai đầu ra của YOLO26

| Mô hình | Lớp | mAP50 không NMS | mAP50 có NMS | F1 lớn nhất không NMS (conf) | F1 lớn nhất có NMS (conf) | Hiệu F1 (có − không) | KTC theo video |
|---|---|---|---|---|---|---|---|
| ppe_26s | Person | 0,632 | 0,702 | 0,686 (0,10) | 0,698 (0,20) | 0,012 | [-0,009; 0,033] |
| ppe_26s | Hardhat | 0,535 | 0,535 | 0,633 (0,25) | 0,627 (0,30) | -0,007 | [-0,021; 0,011] |
| ppe_26s | Safety-Vest | 0,326 | 0,409 | 0,272 (0,10) | 0,271 (0,10) | -0,001 | [-0,029; 0,037] |
| ppe_26s_sh17 | Person | 0,716 | 0,742 | 0,695 (0,15) | 0,724 (0,10) | 0,030 | [0,016; 0,046] |
| ppe_26s_sh17 | Hardhat | 0,761 | 0,788 | 0,787 (0,35) | 0,811 (0,15) | 0,023 | [0,001; 0,061] |
| ppe_26s_sh17 | Safety-Vest | 0,766 | 0,800 | 0,787 (0,10) | 0,784 (0,10) | -0,003 | [-0,030; 0,022] |

Đầu ra **chính thức là không NMS**: chấm, chọn ngưỡng và chạy thật đều dùng nó. Chỉ đề xuất đổi khi có NMS hơn rõ: KTC của hiệu F1 nằm hẳn trên 0 ở `Hardhat` hoặc `Safety-Vest`, và không lớp nào kém rõ. Đổi thì phải đổi cả ba chỗ: `YoloDetector`, bản xuất OpenVINO, và chọn lại ngưỡng. Không so hai đầu ra tại cùng conf 0,35 (bảng 2, 3) để kết luận, vì điểm tin cậy của chúng khác thang đo.

## Giới hạn của tập lab

- 1 buổi (28/12/2026), 1 vị trí camera, 1 nhóm 4–5 người mặc cùng quần áo. Không có đèn yếu, không có mũ lưỡi trai.
- Chỉ có 8 video nên khoảng tin cậy theo video rộng. Không thu hẹp bằng cách dùng khoảng theo ảnh: các ảnh trong một video rất giống nhau, coi chúng là độc lập thì khoảng hẹp giả.
- Camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo. Đây là giới hạn của tập lab, không phải lỗi của một mô hình. Tham số tăng cường ảnh khi train (`args.yaml`):

  - `ppe_s`: `degrees=0.0`, `shear=0.0`, `perspective=0.0`
  - `ppe_26s`: `degrees=0.0`, `shear=0.0`, `perspective=0.0`
  - `ppe_26s_sh17`: `degrees=0.0`, `shear=0.0`, `perspective=0.0`

## Bảng 5 (tham khảo). Bốn tập test công khai

| mo_hinh | tap_test | lop | map50 | map50_95 | recall |
|---|---|---|---|---|---|
| YOLO11s (bộ cũ) | test_css | Person | 0.9061 | 0.7049 | 0.8441 |
| YOLO11s (bộ cũ) | test_css | Hardhat | 0.8067 | 0.527 | 0.7652 |
| YOLO11s (bộ cũ) | test_css | Safety-Vest | 0.8489 | 0.6209 | 0.7781 |
| YOLO11s (bộ cũ) | test_css | TB_3_LOP | 0.8539 | 0.6176 |  |
| YOLO11s (bộ cũ) | test_css_sach | Person | 0.8199 | 0.6179 | 0.7593 |
| YOLO11s (bộ cũ) | test_css_sach | Hardhat | 0.8841 | 0.6128 | 0.8571 |
| YOLO11s (bộ cũ) | test_css_sach | Safety-Vest | 0.8787 | 0.6651 | 0.8466 |
| YOLO11s (bộ cũ) | test_css_sach | TB_3_LOP | 0.8609 | 0.6319 |  |
| YOLO11s (bộ cũ) | test_cppe | Person | 0.7497 | 0.388 | 0.7263 |
| YOLO11s (bộ cũ) | test_cppe | Hardhat | 0.7939 | 0.5774 | 0.7246 |
| YOLO11s (bộ cũ) | test_cppe | Safety-Vest | 0.7329 | 0.4169 | 0.6168 |
| YOLO11s (bộ cũ) | test_cppe | TB_3_LOP | 0.7588 | 0.4607 |  |
| YOLO11s (bộ cũ) | test_sh17 | Person | 0.6377 | 0.3295 | 0.579 |
| YOLO11s (bộ cũ) | test_sh17 | Hardhat | 0.4371 | 0.2852 | 0.6145 |
| YOLO11s (bộ cũ) | test_sh17 | Safety-Vest | 0.3946 | 0.2311 | 0.5263 |
| YOLO11s (bộ cũ) | test_sh17 | TB_3_LOP | 0.4898 | 0.2819 |  |
| YOLO26s (bộ cũ) | test_css | Person | 0.917 | 0.7168 | 0.8685 |
| YOLO26s (bộ cũ) | test_css | Hardhat | 0.8383 | 0.5501 | 0.7827 |
| YOLO26s (bộ cũ) | test_css | Safety-Vest | 0.855 | 0.6355 | 0.7901 |
| YOLO26s (bộ cũ) | test_css | TB_3_LOP | 0.8701 | 0.6341 |  |
| YOLO26s (bộ cũ) | test_css_sach | Person | 0.8848 | 0.6817 | 0.821 |
| YOLO26s (bộ cũ) | test_css_sach | Hardhat | 0.9189 | 0.6268 | 0.8711 |
| YOLO26s (bộ cũ) | test_css_sach | Safety-Vest | 0.9008 | 0.6762 | 0.8923 |
| YOLO26s (bộ cũ) | test_css_sach | TB_3_LOP | 0.9015 | 0.6615 |  |
| YOLO26s (bộ cũ) | test_cppe | Person | 0.82 | 0.4952 | 0.8269 |
| YOLO26s (bộ cũ) | test_cppe | Hardhat | 0.8617 | 0.6224 | 0.7863 |
| YOLO26s (bộ cũ) | test_cppe | Safety-Vest | 0.771 | 0.4732 | 0.6611 |
| YOLO26s (bộ cũ) | test_cppe | TB_3_LOP | 0.8176 | 0.5303 |  |
| YOLO26s (bộ cũ) | test_sh17 | Person | 0.692 | 0.3887 | 0.5417 |
| YOLO26s (bộ cũ) | test_sh17 | Hardhat | 0.4411 | 0.2767 | 0.6627 |
| YOLO26s (bộ cũ) | test_sh17 | Safety-Vest | 0.4276 | 0.2658 | 0.4191 |
| YOLO26s (bộ cũ) | test_sh17 | TB_3_LOP | 0.5202 | 0.3104 |  |
| YOLO26s (cũ + Ultralytics + SH17) | test_css | Person | 0.9195 | 0.7216 | 0.8545 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css | Hardhat | 0.8393 | 0.5561 | 0.7652 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css | Safety-Vest | 0.8618 | 0.6335 | 0.7885 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css | TB_3_LOP | 0.8735 | 0.637 |  |
| YOLO26s (cũ + Ultralytics + SH17) | test_css_sach | Person | 0.8684 | 0.6927 | 0.8086 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css_sach | Hardhat | 0.9299 | 0.6277 | 0.8652 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css_sach | Safety-Vest | 0.89 | 0.6593 | 0.8736 |
| YOLO26s (cũ + Ultralytics + SH17) | test_css_sach | TB_3_LOP | 0.8961 | 0.6599 |  |
| YOLO26s (cũ + Ultralytics + SH17) | test_cppe | Person | 0.9593 | 0.8309 | 0.9231 |
| YOLO26s (cũ + Ultralytics + SH17) | test_cppe | Hardhat | 0.9153 | 0.7597 | 0.8478 |
| YOLO26s (cũ + Ultralytics + SH17) | test_cppe | Safety-Vest | 0.927 | 0.7504 | 0.8462 |
| YOLO26s (cũ + Ultralytics + SH17) | test_cppe | TB_3_LOP | 0.9338 | 0.7803 |  |
| YOLO26s (cũ + Ultralytics + SH17) | test_sh17 | Person | 0.8993 | 0.738 | 0.8756 |
| YOLO26s (cũ + Ultralytics + SH17) | test_sh17 | Hardhat | 0.7519 | 0.5359 | 0.7229 |
| YOLO26s (cũ + Ultralytics + SH17) | test_sh17 | Safety-Vest | 0.7161 | 0.4977 | 0.6726 |
| YOLO26s (cũ + Ultralytics + SH17) | test_sh17 | TB_3_LOP | 0.7891 | 0.5905 |  |

- `test_css`: rò rỉ (94% ảnh trùng ảnh gốc với train của `ppe_s`, `ppe_26s`, và phần bộ cũ trong train của `ppe_26s_sh17`).
- `test_css_sach`: phần không trùng, chỉ 60 ảnh nên sai số lớn.
- `test_cppe`, `test_sh17`: cùng nguồn với dữ liệu train của `ppe_26s_sh17` nên thiên vị mô hình này.

