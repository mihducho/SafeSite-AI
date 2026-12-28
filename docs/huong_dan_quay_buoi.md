# Quay cả buổi: hướng dẫn cho người ngồi laptop (P1)

> **Buổi A đã đóng ngày 28/12/2026 với 8 video.** `scripts\quay_buoi.py` từ chối quay thêm (`dong: true` trong kịch bản). Phần dưới giữ
> làm hướng dẫn cho một buổi mới, nếu sau này có: thêm buổi đó vào `configs/kich_ban_quay.yaml` và chạy kèm `--buoi <chữ cái>`.

Script dẫn đi từng cảnh theo `configs/kich_ban_quay.yaml`, tự đặt tên tệp, tự ghi nhật ký. Phần lớn chỉ cần bấm **Enter**.

## Lệnh

```powershell
.venv\Scripts\python.exe scripts\quay_buoi.py --thu 20               # quay thử 20 giây, không tính vào buổi
.venv\Scripts\python.exe scripts\quay_buoi.py                        # quay buổi A
.venv\Scripts\python.exe scripts\quay_buoi.py --chi-anh-sang cuaso   # chỉ quay một kiểu ánh sáng
```

Trước buổi quay: chạy `--thu 20`, mở tệp trong `data\lab_video\thu\` xem hình có rõ, có màu, có đủ người từ đầu đến chân không.
Đóng ứng dụng Imou trên laptop, cắm sạc, tắt chế độ tự ngủ.

## Phím ở thẻ cảnh

| Phím | Việc |
|---|---|
| Enter | Đếm ngược 3 giây rồi quay |
| `b` | Bỏ qua, để cảnh này xuống cuối |
| `l` | Quay lại cảnh vừa quay (bản mới có số tiếp theo, bản cũ không bị xoá) |
| `q` | Thoát an toàn, chạy lại lệnh cũ để quay tiếp |

Lúc đang quay: số to trên cửa sổ là số giây đã quay, đọc to cho người diễn. Nghe hai tiếng bíp ngắn là còn 5 giây.
Bấm `q` để dừng sớm; bản đó tự ghi là hỏng.

## Câu hỏi sau mỗi cảnh

| Câu hỏi | Enter nghĩa là | Gõ khác |
|---|---|---|
| Người trong cảnh | Đúng như gợi ý | `P2,P4` nếu đổi người, `0` nếu không ai. Không gõ tên thật |
| Tốt hay hỏng? | Tốt (hoặc hỏng, nếu script thấy tệp có vấn đề và nói rõ lý do) | `h` = hỏng; khi mặc định là hỏng thì `t` = tốt |
| Ghi chú | Không có | Vài chữ, ví dụ `B quên cởi áo` |
| Quay lại ngay? (chỉ khi hỏng) | Có | `n` = để cuối buổi |

## Khi có sự cố

- **Mất hình khi đang quay:** sau 3 giây script tự dừng, ghi bản đó là hỏng và tự nối lại. Chờ dòng "Đã có hình lại" rồi quay lại cảnh.
- **Không nối lại được:** kiểm tra điện của camera và điểm phát Wi-Fi. Bật lại điểm phát thì IP camera có thể đổi: bấm `q`, chạy
  `.venv\Scripts\python.exe scripts\tim_camera_rtsp.py`, sửa IP trong `.env`, chạy lại lệnh cũ.
- **Hình đen trắng:** camera đã chuyển sang chế độ ban đêm. **Đừng quay**, vì mất màu mũ và áo. Bật thêm chút đèn, hoặc vào ứng dụng
  Imou chỉnh chế độ ban đêm sang có màu, rồi đóng ứng dụng.
- **Tắt máy, hết pin giữa chừng:** chạy lại lệnh cũ, script tiếp tục từ cảnh chưa xong. Đoạn đang quay dở lúc tắt máy phải quay lại.
- **"Nhật ký đang mở ở chương trình khác":** đóng Excel rồi bấm Enter. Trong lúc quay, đừng mở rồi lưu nhật ký bằng Excel.
- **Gõ phím không ăn:** bấm chuột vào cửa sổ terminal.

## Hết buổi

Script in và lưu `data\lab_video\tong_ket_buoi_A.txt`. Sao lưu thư mục `buoi_A` và tệp nhật ký sang ổ ngoài, chạy `git status` (không được
thấy video).

Cắt ảnh buổi A không dùng nhật ký mà dùng `data\lab_video\danh_sach_video.csv`, xem `docs/huong_dan_gan_nhan_lab.md` mục 3.
