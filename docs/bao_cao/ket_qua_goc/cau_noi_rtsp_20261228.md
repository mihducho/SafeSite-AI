# Độ trễ và CPU của cầu nối RTSP (28/12/2026 01:26)

- Máy chủ RTSP giả ở tiến trình riêng, 2304×1296, 20 khung/s, MPEG-4 12,5 Mbit/s, chỉ đòi MD5 để FFmpeg cũng tự đăng nhập được.
- 3 vòng xen kẽ, mỗi lần 9 giây, bỏ 2 giây đầu. Độ trễ = từ lúc gửi khung tới lúc `cap.read()` trả khung, gồm giải mã.
- CPU cả máy trong lúc đo: 61%. CPU trong bảng tính theo % của **một** nhân.
- Chạy trong máy: không gồm Wi-Fi và mã hoá trong camera. Camera thật dùng H.264 / H.265 nên phần giải mã khác, phần cầu nối như nhau.

| Cách mở | Số khung | Trễ trung vị (ms) | Trễ phân vị 95 (ms) | Trung vị từng vòng | CPU tiến trình | Riêng cầu nối |
|---|---|---|---|---|---|---|
| Thẳng (FFmpeg đăng nhập MD5) | 420 | 410,8 | 417,0 | 410,1 / 412,5 / 411,6 | 65,3% | 0,0% |
| Qua cầu nối | 420 | 411,7 | 418,3 | 408,0 / 414,6 / 411,6 | 54,8% | 0,9% |
