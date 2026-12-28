> **Đã đóng (28/12/2026).** Buổi A dừng ở 8 video, không quay theo kịch bản 21 video này nữa. 8 video đã đổi tên theo nội dung (`<cảnh>_<số>.mp4`, không có phần ánh sáng), danh sách ở `data/lab_video/danh_sach_video.csv`. Việc còn lại của tập lab theo `PROMPT_DA4_DOI_TAP_LAB.md`. Tệp này giữ để biết `quay_buoi.py` đã được viết thế nào.

**DA4 bổ sung: script quay cả buổi `scripts/quay_buoi.py` (người quay chỉ cần bấm Enter).**

Ngày mai mình quay buổi A (tập `lab_test`): 21 video theo tài liệu kịch bản. Người ngồi laptop (P1) vừa bấm quay, vừa nhắc giờ, vừa ghi nhật ký, nên rất dễ gõ sai tên tệp, mà `trich_anh_lab.py` và `so_sanh_yolo.py` đọc ánh sáng và cảnh từ chính tên tệp. Cần một script dẫn đi qua từng cảnh theo đúng thứ tự, tự đặt tên, tự ghi nhật ký, tự xếp lại cảnh hỏng, và **mọi lựa chọn mặc định đều chỉ cần bấm Enter**.

**Quy tắc làm việc (bắt buộc):**
- Dùng lại phần quay của `quay_video.py` và cầu nối đăng nhập RTSP trong `src/checkpoint/`: tách hàm dùng chung ra một module, không chép code. `quay_video.py` vẫn chạy như cũ, test cũ vẫn đạt.
- Nguồn hình là `GIAM_SAT_SOURCE` trong `.env`, đọc qua TCP. **Không bao giờ in, ghi log hay ghi vào tệp nào** URL, mật khẩu hay số SN của camera (chỉ in dạng `rtsp://admin:****@<IP>/...`, tên đăng nhập dài thì che bớt).
- Không thêm thư viện mới. Dùng thư viện chuẩn, OpenCV và PyYAML sẵn có (`winsound` cho tiếng bíp trên Windows; máy khác thì bỏ qua tiếng bíp).
- Video và nhật ký nằm trong `data/lab_video/`, phải bị git bỏ qua (kiểm tra bằng `git check-ignore`).
- **Video ghi ra không được có chữ hay khung vẽ lên.** Đồng hồ, dòng "ĐANG QUAY", lời nhắc chỉ hiện ở cửa sổ xem trước.
- Test cũ vẫn đạt trên SQLite và MariaDB. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. Tệp kịch bản `configs/kich_ban_quay.yaml`

Mọi thứ về cảnh, thứ tự, thời lượng, lời nhắc và phân vai nằm ở tệp này, không ghi cứng trong code. Nội dung (chép nguyên văn):

```yaml
buoi_A:
  ten: "Buổi A - tập lab_test (chấm điểm, không bao giờ dùng để train)"
  thu_muc: data/lab_video/buoi_A
  nhat_ky: data/lab_video/nhat_ky_buoi_A.csv
  thong_tin: data/lab_video/thong_tin_buoi_A.json
  anh_sang:            # thứ tự quay
    - ma: den_du
      ten: "Đèn đủ"
      huong_dan: "Bật hết đèn trong phòng, rèm để như bình thường."
    - ma: cuaso
      ten: "Ánh sáng cửa sổ"
      huong_dan: "Tắt đèn, mở rèm, ánh sáng ban ngày chiếu từ bên hông. Mọi người đổi áo ngoài."
    - ma: den_yeu
      ten: "Đèn yếu"
      huong_dan: "Tắt bớt đèn hoặc kéo rèm. Xem màn hình: hình PHẢI còn màu. Mọi người đổi áo ngoài."
  canh:                # thứ tự quay trong mỗi kiểu ánh sáng
    - ma: du_do
      ten: "Đủ đồ"
      giay: 60
      nhac: "Ai cũng đủ mũ, áo. 0-15s đứng vạch 5 m rồi đi ngang; 15-30s tới vạch 2 m, lùi về 5 m; 30-45s đi chéo, đứng nói chuyện ở 3,5 m; 45-60s một người cúi xem bàn."
    - ma: thao_mu
      ten: "Tháo mũ"
      giay: 60
      nhac: "Bắt đầu đủ đồ ở vạch 3,5 m. 10s A tháo mũ cầm tay; 20s A đặt mũ lên bàn; 30s B tháo mũ kẹp nách, đi tới 2 m; 40s A đội lại; 50s đứng yên nhìn camera."
    - ma: thao_ao
      ten: "Tháo áo"
      giay: 60
      nhac: "10s A cởi áo vắt vai; 25s B cởi áo, vắt lên ghế; 35s A mặc áo khoác trùm kín áo phản quang, B mặc lại; 50s cả hai đi lại."
    - ma: quay_lung
      ten: "Quay lưng, khó nhìn"
      giay: 60
      nhac: "A đủ đồ, B thiếu mũ. 0-15s quay lưng đi ra 5 m; 15-30s đứng nghiêng; 30-45s cúi nhặt đồ; 45-60s ngồi xổm rồi đứng lên quay mặt lại."
    - ma: dong_nguoi
      ten: "Đông người"
      giay: 60
      nhac: "P1 bấm Enter rồi chạy vào. 2 đủ đồ, 1 thiếu mũ, 1 thiếu áo. 0-15s đứng sát vai ở 3,5 m; 15-35s đi chéo; 35-50s đứng trước sau che nhau; 50-60s tản ra."
    - ma: de_nham
      ten: "Đồ dễ nhầm"
      giay: 60
      nhac: "A: mũ xe máy + áo phản quang; B: mũ lưỡi trai + áo cam thường; C: đội mũ bảo hộ, tay cầm thêm 1 mũ. 0-20s đi lại; 20-40s lần lượt tới 2 m, quay đầu; 40-60s đứng hàng ở 3,5 m."
    - ma: trong
      ten: "Khu trống"
      giay: 30
      nhac: "Không ai trong hình. Bàn: 2 mũ bảo hộ + 1 mũ xe máy. Ghế: 1 áo vắt lưng ghế. Sàn: 1 áo gấp."
  phan_vai:            # người diễn gợi ý cho từng cảnh; P1 ngồi laptop
    den_du:  {du_do: "P2,P3", thao_mu: "P3,P4", thao_ao: "P4,P5", quay_lung: "P2,P5", dong_nguoi: "P1,P2,P3,P4,P5", de_nham: "P2,P3,P4", trong: ""}
    cuaso:   {du_do: "P4,P5", thao_mu: "P5,P2", thao_ao: "P2,P3", quay_lung: "P3,P4", dong_nguoi: "P1,P2,P3,P4,P5", de_nham: "P3,P4,P5", trong: ""}
    den_yeu: {du_do: "P3,P4", thao_mu: "P2,P5", thao_ao: "P5,P3", quay_lung: "P4,P2", dong_nguoi: "P1,P2,P3,P4,P5", de_nham: "P5,P2,P3", trong: ""}
```

Script kiểm tra tệp này khi khởi động: thiếu khoá, mã trùng, mã có dấu hoặc chữ hoa, `giay` không phải số dương → báo lỗi tiếng Việt chỉ đúng dòng sai.

## 2. Cách chạy

```
.venv\Scripts\python.exe scripts\quay_buoi.py --thu 20        # quay thử 20 giây, không ghi nhật ký buổi
.venv\Scripts\python.exe scripts\quay_buoi.py                 # quay buổi A (mặc định --buoi A)
.venv\Scripts\python.exe scripts\quay_buoi.py --chi-anh-sang cuaso   # chỉ quay các cảnh của một kiểu ánh sáng
```

Tuỳ chọn khác chỉ thêm khi thật cần (ví dụ `--nguon <tệp video>` để thử không cần camera).

## 3. Kiểm tra khi khởi động (theo thứ tự, lỗi thì dừng với câu tiếng Việt chỉ cách sửa)

1. `.env` có `GIAM_SAT_SOURCE`. Thiếu → in cách thêm, nhắc chạy `tim_camera_rtsp.py`.
2. Kết nối camera qua cầu nối, đọc được khung đầu trong 10 giây. Không được → nhắc: IP có thể đã đổi sau khi bật lại điểm phát, chạy `tim_camera_rtsp.py` rồi sửa `.env`.
3. Đo 3 giây: in độ phân giải và số khung/giây thực nhận. Dưới 15 khung/giây → cảnh báo, hỏi có tiếp tục không (Enter = tiếp tục).
4. Ổ đĩa: còn dưới 10 GB → cảnh báo; dưới 2 GB → dừng.
5. Thư mục buổi và nhật ký: tạo nếu chưa có; `git check-ignore` báo không bị bỏ qua → cảnh báo rõ.
6. Lần đầu (chưa có `thong_tin_buoi_A.json`): hỏi một lần chiều cao camera (m), chế độ ban đêm, HDR, ghi chú bố trí; Enter để bỏ qua từng câu. Ngày quay tự điền. Không hỏi và không ghi IP hay mật khẩu.
7. Đọc nhật ký để chạy tiếp (mục 6), in tóm tắt: "Đã xong X/21, còn Y cảnh. Cảnh tiếp theo: ...".

**Giữ kết nối camera suốt buổi** (luồng đọc riêng, chỉ giữ khung mới nhất), không mở lại cho từng cảnh. Mất kết nối giữa hai cảnh thì tự nối lại trước cảnh sau.

## 4. Vòng lặp mỗi cảnh

**a. Thẻ cảnh** (xoá màn hình rồi in):

```
Cảnh 3/21  ·  Ánh sáng: den_du (Đèn đủ)  ·  Cảnh: thao_ao (Tháo áo)
Tệp: data\lab_video\buoi_A\den_du_thao_ao_01.mp4   ·   60 giây
Người diễn gợi ý: P4, P5
Nhắc: 10s A cởi áo vắt vai; 25s B cởi áo, vắt lên ghế; ...
[Enter] quay   [b] bỏ qua cảnh này   [l] quay lại cảnh trước   [q] thoát
```

Cảnh đầu tiên của một kiểu ánh sáng mới: in thêm một băng nổi bật `ĐỔI ÁNH SÁNG: <tên> — <huong_dan>` và bắt bấm Enter xác nhận trước khi hiện thẻ cảnh.

**b. Quay** (khi bấm Enter):
- Cửa sổ xem trước (tiêu đề không dấu, ví dụ `SafeGate - quay buoi A`) hiện hình trực tiếp. Đếm ngược 3, 2, 1 to trên cửa sổ xem trước và trong terminal, kèm tiếng bíp; bíp khi bắt đầu ghi, bíp 2 tiếng ngắn khi còn 5 giây, bíp khi dừng.
- Cửa sổ xem trước hiện **số giây đã quay thật to** (để P1 đọc mốc giây cho người diễn), dòng "ĐANG QUAY", tên cảnh. **Không vẽ gì vào khung được ghi.**
- Ghi đúng độ phân giải gốc của camera, mỗi khung mới ghi đúng một lần (không lặp khung cũ), ghi ở luồng riêng có hàng đợi để cửa sổ xem trước không làm chậm việc ghi.
- Tự dừng khi đủ số giây. Dừng sớm: phím `q` trên cửa sổ xem trước hoặc Ctrl+C → giữ tệp, tự đánh dấu hỏng với ghi chú "dừng giữa chừng".
- Không có khung mới trong 3 giây (mất hình) → dừng, giữ tệp, tự đánh dấu hỏng với ghi chú "mất kết nối", thử nối lại.
- Quay xong đóng cửa sổ xem trước để con trỏ về terminal; nếu Windows không tự trả về thì in dòng nhắc "Bấm vào cửa sổ terminal".

**c. Kiểm tra tệp vừa ghi:** mở lại bằng OpenCV, đếm khung, tính thời lượng thật, khung/giây, dung lượng MB. Đọc không được, 0 khung, hoặc thời lượng lệch quá 10% so với kịch bản → gợi ý hỏng (mặc định của câu hỏi tốt/hỏng chuyển thành "hỏng" và nói rõ lý do).

**d. Ba câu hỏi, Enter là chấp nhận mặc định:**
1. `Người trong cảnh [Enter = P4,P5]:` (mặc định lấy từ `phan_vai`; gõ mã khác nếu đổi người. Chỉ nhận mã dạng P1–P9, không nhận tên.)
2. `Tốt hay hỏng? [Enter = tốt / h = hỏng]:`
3. `Ghi chú [Enter = bỏ qua]:`

**e. Ghi nhật ký ngay** (mở tệp, thêm một dòng, đóng tệp) rồi mới sang cảnh sau, để tắt máy đột ngột cũng không mất dòng nào.

**f. Cảnh hỏng:** hỏi `Quay lại ngay? [Enter = có / n = để cuối buổi]`. Quay lại thì dùng số tiếp theo (`_02`, `_03`), **không ghi đè, không xoá tệp hỏng**.

**g. Phím khác ở thẻ cảnh:**
- `b`: bỏ qua, cảnh vẫn chưa xong, đưa xuống cuối hàng đợi.
- `l`: quay lại cảnh vừa quay (số tiếp theo); hỏi `Đánh dấu bản trước là hỏng? [Enter = có / n = không]`, có thì thêm một dòng nhật ký ghi bản trước là hỏng (không sửa dòng cũ).
- `q`: thoát an toàn (nhật ký đã ghi đủ), in lệnh để chạy tiếp.

## 5. Đặt tên tệp

- Mẫu `<ánh sáng>_<cảnh>_<số 2 chữ số>.mp4` trong `thu_muc` của buổi, ví dụ `den_du_thao_ao_01.mp4`. Chỉ chữ thường không dấu, số và dấu gạch dưới.
- Số = lớn nhất đang có của cùng `<ánh sáng>_<cảnh>` (xét cả tệp trên đĩa và nhật ký) cộng 1. Không bao giờ ghi đè tệp đã có.
- Định dạng, codec, cách ghi MP4 giống `quay_video.py` (mở được bằng trình phát video của Windows).

## 6. Nhật ký và chạy tiếp

`nhat_ky_buoi_A.csv`, mã hoá `utf-8-sig` (Excel đọc được tiếng Việt), cột đúng thứ tự:

```
ten_tep,anh_sang,canh,nguoi,gio_bat_dau,thoi_luong_giay,so_khung,khung_moi_giay,dung_luong_mb,hong,ghi_chu
```

- `gio_bat_dau` dạng `2026-12-28 09:32:10` (giờ máy); `hong` là `co` hoặc `khong`; số thập phân dùng dấu chấm.
- Mỗi lần quay một dòng, kể cả bản hỏng. Chỉ thêm dòng, không sửa dòng cũ.
- Một cảnh (`anh_sang` + `canh`) coi là **xong** khi có ít nhất một dòng `hong = khong` mà dòng sau đó không đánh dấu nó là hỏng.
- Khởi động lại: hàng đợi = các cảnh chưa xong, theo đúng thứ tự kịch bản.

## 7. Quay thử `--thu N`

Quay N giây vào `data/lab_video/thu/thu_<giờphútgiây>.mp4` với đúng cách quay của buổi. In: độ phân giải, khung/giây, dung lượng, **ước tính dung lượng một video 60 giây và cả 21 video**, đã mở lại được tệp hay chưa. Không ghi vào nhật ký buổi.

## 8. Cuối buổi

Khi hàng đợi hết (hoặc bấm `q`), in và lưu `data/lab_video/tong_ket_buoi_A.txt`:
- bảng 3 kiểu ánh sáng × 7 cảnh: xong / hỏng chưa quay bù / bỏ qua;
- tổng số tệp tốt, tổng phút, tổng dung lượng;
- nhắc: sao lưu thư mục `buoi_A` và nhật ký sang ổ ngoài, chạy `git status` không được thấy video;
- lệnh cắt ảnh cho bước tiếp theo.

## 9. Sửa `trich_anh_lab.py`

Đọc nhật ký của buổi: **bỏ qua tệp ghi `hong = co`**, cảnh báo tệp có trên đĩa mà không có trong nhật ký. Nếu một cảnh có nhiều bản tốt, chỉ lấy bản tốt có số lớn nhất (in rõ bản nào được lấy).

## 10. Test bắt buộc (không cần camera thật: nguồn giả là tệp video hoặc khung tự sinh; các câu hỏi Enter truyền qua hàm nhập giả)

| Mã | Tình huống | Mong đợi |
|---|---|---|
| QB1 | Đọc `kich_ban_quay.yaml` | Đúng 21 cảnh, đúng thứ tự, `trong` 30 giây, gợi ý người đúng từng ô |
| QB2 | YAML sai (thiếu khoá, mã có dấu, giây âm) | Lỗi tiếng Việt chỉ đúng chỗ sai |
| QB3 | Đặt tên khi đã có `_01` trên đĩa hoặc trong nhật ký | Tạo `_02`, không ghi đè |
| QB4 | Toàn bộ câu hỏi đều Enter | Dòng nhật ký: người = gợi ý, `hong = khong`, ghi chú rỗng |
| QB5 | Nhật ký có 5 cảnh tốt, 1 cảnh hỏng | Hàng đợi còn 16 cảnh, có cảnh hỏng, đúng thứ tự kịch bản |
| QB6 | Nguồn giả ngừng trả khung giữa lúc quay | Dừng sau khoảng 3 giây, giữ tệp, dòng nhật ký `hong = co`, ghi chú "mất kết nối" |
| QB7 | Dừng sớm bằng `q` | Giữ tệp, `hong = co`, ghi chú "dừng giữa chừng" |
| QB8 | URL có mật khẩu và tên đăng nhập là SN | Không xuất hiện trong bất kỳ dòng in ra, nhật ký, tệp thông tin, tệp tổng kết |
| QB9 | Khung đầu của video ghi ra so với khung nguồn giả | Giống nhau (không có chữ vẽ lên) |
| QB10 | Nhật ký mở bằng `utf-8-sig`, có tiếng Việt trong ghi chú | Đọc lại đúng từng ký tự |
| QB11 | `--thu 5` | Tạo tệp trong `thu/`, không đụng nhật ký buổi |
| QB12 | `trich_anh_lab.py` với nhật ký có tệp hỏng và hai bản tốt của một cảnh | Bỏ tệp hỏng, chỉ lấy bản tốt số lớn nhất |

## 11. Tài liệu

Thêm `docs/huong_dan_quay_buoi.md` (ngắn, cho người ngồi laptop): lệnh chạy, ý nghĩa từng phím, câu hỏi nào Enter là gì, làm gì khi mất hình, khi hình đen trắng (chế độ ban đêm của camera), khi tắt máy giữa chừng.

## 12. Báo cáo rồi dừng

Báo ngắn: các tệp đã thêm hoặc sửa, lệnh chạy, một ảnh chụp thẻ cảnh và cửa sổ xem trước **chạy bằng nguồn giả** (không có mặt người), số test trước / sau trên SQLite và MariaDB, commit. Chưa push.
