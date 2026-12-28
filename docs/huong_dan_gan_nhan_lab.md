# Quay, cắt ảnh và gán nhãn tập ảnh phòng lab

Tập ảnh phòng lab là **trọng tài chính** để chọn mô hình bảo hộ (`DE_TAI_DO_AN.md` mục 10). Ảnh, video và nhãn chỉ nằm
trên máy: git bỏ qua mọi thư mục `data/lab_*`.

Tập chấm điểm là `data/lab_test`: **8 video** của buổi A ngày 28/12/2026, không xét ánh sáng. Tên, cảnh, mô tả từng video ở
`data/lab_video/danh_sach_video.csv`. Buổi A đã đóng, không quay thêm.

> **Tình trạng 28/12/2026:** đáp án là nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào. Đã xuất nhãn và
> chấm điểm. Chỉ cần làm lại mục 4–6 nếu sau này sửa nhãn.

`lab_test` **không bao giờ** dùng để train hay chỉnh tham số. Nhãn gợi ý chỉ có `Person`; mũ và áo phải vẽ tay: nếu gợi ý bằng một
mô hình, người gán dễ giữ nguyên lỗi của nó và điểm của chính mô hình đó cao giả.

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

## 2. Quay (đã xong 28/12/2026)

8 video nằm ở `data\lab_video\buoi_A`. Không thêm, bớt hay đổi tên: script cắt ảnh sẽ dừng nếu thư mục khác danh sách.
Cách đã quay: `docs/huong_dan_quay_buoi.md`. Người trong video phải đồng ý bằng văn bản (`DE_TAI_DO_AN.md` mục 6.9).

## 3. Cắt ảnh và tạo nhãn gợi ý

```powershell
.venv\Scripts\python.exe scripts\trich_anh_lab.py
.venv\Scripts\python.exe scripts\nhan_goi_y.py --tap data\lab_test
```

Mỗi video tối đa 15 ảnh, rải đều cả video, bỏ ảnh gần giống ảnh trước. `data\lab_test\danh_sach_anh.csv` ghi ảnh nào thuộc video và
cảnh nào; phần chấm điểm cần tệp này, đừng xoá. Đã có ảnh thì script dừng, không ghi đè.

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
   **Đếm người trong từng ảnh:** gợi ý `Person` sót nhiều người và hay gộp hai người vào một box (camera nghiêng). Box gộp thì xoá,
   vẽ lại mỗi người một box; người bị sót thì vẽ thêm.
6. Xuất nhãn ra `data\lab_test\labels` và `data\lab_test\classes.txt`:

   ```powershell
   .venv\Scripts\python.exe scripts\xuat_nhan_lab.py
   ```

   - Script chỉ **đọc** dữ liệu của Label Studio, không cần bấm Export. Mặc định lấy project `lab_test_115` trong
     `C:\label_studio\du_lieu\label_studio.sqlite3`; khác thì thêm `--du-an <tên project>` hoặc `--csdl <đường dẫn>`.
   - **Ghi đè** tệp nhãn cũ. Muốn giữ bản cũ để so thì chép thư mục `labels` sang chỗ khác trước.
   - Dừng và nêu tên ảnh nếu: còn ảnh chưa Submit, một ảnh có hai đáp án, khung chưa chọn nhãn, khung bị xoay hoặc khung rỗng.
   - Đọc dòng cuối: "Ảnh đã sửa khung" và "Ảnh giữ y nguyên khung nháp máy tạo". Giữ y nguyên không chứng tỏ đã soát: chỉ ghi "đáp
     án do người kiểm tra" khi đã thật sự xem từng ảnh.

## 5. Quy ước nhãn (chốt 28/12/2026: gán theo VẬT)

Thấy vật thì gán, **không xét có đang đội, đang mặc hay không**. Người có đủ bảo hộ hay không do phần giám sát (DA5) xét
theo vị trí của mũ, áo trên người.

| Nhãn | Gán | Không gán |
|---|---|---|
| `Person` | Mọi người nhìn thấy được, kể cả bị che một phần hoặc quay lưng; box ôm phần thấy được | |
| `Hardhat` | Mọi mũ bảo hộ nhìn thấy được: đang đội, cầm tay, để trên bàn; box ôm sát mũ | Mũ bảo hiểm xe máy, mũ lưỡi trai, nón |
| `Safety-Vest` | Mọi áo phản quang nhìn thấy được: đang mặc, cầm tay, vắt vai, để trên bàn; box ôm phần áo thấy được | Áo thường màu cam hoặc vàng |

- `khong_do_01`: mũ bảo hộ trên kệ và áo phản quang dưới sàn **vẫn vẽ** `Hardhat`, `Safety-Vest`, kể cả lúc phòng trống.
- `de_nham_01`, `de_nham_02`: mũ bảo hiểm xe máy **không vẽ**, dù đang đội hay cầm.
- `de_nham_02`: mũ trắng cầm trước bụng **vẽ** `Hardhat`; mũ vàng trên kệ cũng vẽ.
- Áo khoác cam (`quay_lung_01`, `dong_nguoi_01`, `de_nham_01`, `de_nham_02`) **không vẽ** `Safety-Vest`.
- Món đồ mà mắt người không chắc chắn nhận ra: không gán, và làm giống nhau ở mọi ảnh.

## 6. Chấm điểm

```powershell
.venv\Scripts\python.exe scripts\so_sanh_yolo.py --tap data\lab_test
```

Kết quả: `docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngày>.md` và `.csv`. Trích điểm ở đâu cũng phải ghi rõ tình trạng đáp án:
nhãn nháp do AI tạo, chủ dự án đã soát 115 ảnh ngày 28/12/2026 và không sửa khung nào.
