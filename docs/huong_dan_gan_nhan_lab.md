# Quay, cắt ảnh và gán nhãn tập ảnh phòng lab

Tập ảnh phòng lab là **trọng tài chính** để chọn mô hình bảo hộ (`DE_TAI_DO_AN.md` mục 10). Ảnh, video và nhãn chỉ nằm
trên máy: git bỏ qua mọi thư mục `data/lab_*`.

| Buổi | Tập | Dùng để | Nhãn gợi ý |
|---|---|---|---|
| `buoi_A` | `data/lab_test` | Chấm điểm | Chỉ `Person` |
| `buoi_B` (khác ngày với buổi A) | `data/lab_tinh_chinh` | Tinh chỉnh, nếu cần | Đủ 3 lớp |
| `buoi_C` | `data/lab_test_phong_hoc` | Chấm điểm ở phòng khác | Chỉ `Person` |

Hai tập chấm điểm **không bao giờ** dùng để train hay chỉnh tham số. Mũ và áo ở đó phải vẽ tay: nếu gợi ý bằng một mô
hình, người gán dễ giữ nguyên lỗi của nó và điểm của chính mô hình đó cao giả.

## 1. Chuẩn bị camera

Thêm vào `.env` (thay phần trong ngoặc nhọn, **bỏ cả dấu `<` và `>`**; ký tự đặc biệt trong mật khẩu viết dạng mã hoá URL, ví dụ `@` thành `%40`):

```
GIAM_SAT_SOURCE=rtsp://admin:<mật khẩu>@<IP camera>:554/cam/realmonitor?channel=1&subtype=0
```

Không kết nối được thì xem `docs/camera_rtsp.md`.

Xem thử mô hình để chỉnh vị trí camera (`s` chụp ảnh, `q` thoát):

```powershell
.venv\Scripts\python.exe scripts\xem_thu_yolo.py --nguon env --backend openvino
```

## 2. Quay

Quay cả buổi A: dùng `scripts\quay_buoi.py`, xem `docs/huong_dan_quay_buoi.md`. Quay lẻ một đoạn:

```powershell
.venv\Scripts\python.exe scripts\quay_video.py --nguon env --buoi buoi_A --anh-sang den_du --canh thao_mu --giay 20
```

- `--anh-sang`: `den_du`, `den_yeu`, `cuaso`, `phong_hoc`.
- `--canh`: `du_do`, `thao_mu`, `thao_ao`, `quay_lung`, `dong_nguoi`, `trong`, `mau_khac`, và **bắt buộc có** `de_nham`: đội
  mũ bảo hiểm xe máy, đội mũ lưỡi trai hoặc nón, mặc áo cam hoặc vàng thường (không phản quang), cầm mũ bảo hộ trên tay.

Người trong video phải đồng ý bằng văn bản (`DE_TAI_DO_AN.md` mục 6.9).

## 3. Cắt ảnh và tạo nhãn gợi ý

```powershell
.venv\Scripts\python.exe scripts\trich_anh_lab.py --buoi data\lab_video\buoi_A --moi-giay 0.5 --toi-da-moi-video 8
.venv\Scripts\python.exe scripts\nhan_goi_y.py --tap data\lab_test
```

## 4. Gán nhãn bằng Label Studio (chạy trên máy, không tải ảnh lên mạng)

Cài vào môi trường **riêng** để không đụng thư viện của dự án (làm một lần):

```powershell
py -m venv C:\label_studio
C:\label_studio\Scripts\pip install label-studio
```

Mỗi lần dùng, chạy ở thư mục gốc dự án:

```powershell
$env:LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED = "true"
$env:LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT = "$PWD\data"
C:\label_studio\Scripts\label-studio start
```

1. Mở `http://localhost:8080`, tạo tài khoản (chỉ nằm trên máy), **Create Project**.
2. **Settings → Labeling Interface → Code**, dán:

   ```xml
   <View>
     <Image name="image" value="$image" zoom="true"/>
     <RectangleLabels name="label" toName="image">
       <Label value="Person" background="#00a0ff"/>
       <Label value="Hardhat" background="#ffdc00"/>
       <Label value="Safety-Vest" background="#00c800"/>
     </RectangleLabels>
   </View>
   ```

3. **Settings → Cloud Storage → Add Source Storage → Local files**, đường dẫn tuyệt đối tới `data\lab_test\images`, bấm
   **Add Storage** nhưng **không bấm Sync** (nếu bấm, mỗi ảnh bị nạp hai lần).
4. **Import** tệp `data\lab_test\label_studio.json`.
5. Mở từng ảnh, sửa box `Person` gợi ý, vẽ mũ và áo, bấm **Submit**. Ảnh không có ai vẫn bấm **Submit** để có tệp nhãn rỗng.
6. **Export → YOLO**, giải nén: chép thư mục `labels` và tệp `classes.txt` vào `data\lab_test\`. Thứ tự lớp trong
   `classes.txt` khác mô hình cũng không sao, script tra theo tên.

## 5. Quy ước nhãn (chốt 28/12/2026: gán theo VẬT)

Thấy vật thì gán, **không xét có đang đội, đang mặc hay không**. Người có đủ bảo hộ hay không do phần giám sát (DA5) xét
theo vị trí của mũ, áo trên người.

| Nhãn | Gán | Không gán |
|---|---|---|
| `Person` | Mọi người nhìn thấy được, kể cả bị che một phần hoặc quay lưng; box ôm phần thấy được | |
| `Hardhat` | Mọi mũ bảo hộ nhìn thấy được: đang đội, cầm tay, để trên bàn; box ôm sát mũ | Mũ bảo hiểm xe máy, mũ lưỡi trai, nón |
| `Safety-Vest` | Mọi áo phản quang nhìn thấy được: đang mặc, cầm tay, vắt vai, để trên bàn; box ôm phần áo thấy được | Áo thường màu cam hoặc vàng |

- Ví dụ cảnh `de_nham`: cầm mũ bảo hộ trên tay thì **có** gán `Hardhat`; đội mũ bảo hiểm xe máy thì **không**.
- Cảnh `trong` (không có người) mà có mũ bảo hộ, áo phản quang để trên bàn thì vẫn gán.
- Món đồ mà mắt người không chắc chắn nhận ra: không gán, và làm giống nhau ở mọi ảnh.

## 6. Chấm điểm

```powershell
.venv\Scripts\python.exe scripts\so_sanh_yolo.py --tap data\lab_test data\lab_test_phong_hoc
```

Kết quả: `docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngày>.md` và `.csv`.
