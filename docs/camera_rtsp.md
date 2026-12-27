# Camera giám sát qua RTSP: cách đăng nhập và nối lại

Áp dụng cho camera Imou IPC-C32SP và mọi nguồn `rtsp://` có mật khẩu (`GIAM_SAT_SOURCE` trong `.env`). Mã:
`src/checkpoint/cau_noi_rtsp.py`, được gọi trong `open_capture` của `src/checkpoint/camera.py`.

## Vì sao cần cầu nối

Camera Imou đưa ra hai kiểu xác thực: MD5, rồi SHA-256. FFmpeg đi kèm OpenCV chỉ giữ kiểu **sau cùng**, không hiểu SHA-256
nên **không gửi mật khẩu**. Kết quả luôn là `401 Unauthorized`, dù mật khẩu đúng.

## Cách hoạt động

```
OpenCV / FFmpeg  ──►  cầu nối (127.0.0.1, cổng ngẫu nhiên)  ──►  camera (cổng 554)
 không có mật khẩu      tự đăng nhập, chuyển nguyên gói hình
```

1. Mỗi lần mở camera, `open_capture` tạo một cầu nối trong chính tiến trình đó và cho OpenCV mở địa chỉ
   `rtsp://127.0.0.1:<cổng>/<mã ngẫu nhiên>`.
2. Cầu nối gửi yêu cầu tới camera. Camera hỏi mật khẩu thì cầu nối trả lời bằng kiểu đầu tiên nó hỗ trợ trong danh sách của camera:
   Digest MD5, Digest SHA-256; Basic chỉ dùng khi camera không có Digest. Với camera Imou là MD5.
3. Sau đó gói hình đi thẳng qua, không giải mã, không nén lại.
4. Mật khẩu sai thì chỉ thử **một** lần rồi báo lỗi, để camera không tự khoá.

Webcam, tệp video, `http://` và `rtsp://` không mật khẩu không qua cầu nối.

## An toàn

- Chỉ nghe ở `127.0.0.1`. Nhận đúng một kết nối có mã ngẫu nhiên rồi đóng cổng nghe, nên máy khác và chương trình khác không xem ké được.
- Mật khẩu không được in, không vào log, không vào câu lỗi. FFmpeg cũng không nhận mật khẩu và địa chỉ camera.

## Khi rớt mạng

`CameraReader` thấy đọc lỗi (tối đa `camera.url_read_timeout_s` giây) thì đóng cầu nối cũ, chờ `camera.reconnect_delay_s` giây,
mở cầu nối mới, lặp tới khi được. Mỗi nguồn hình có luồng riêng nên camera giám sát rớt không ảnh hưởng camera cổng.
Riêng `quay_video.py` không tự nối lại: nó dừng sớm và giữ phần đã quay. `thu_rtsp.py` cũng không tự nối lại.

IP camera đổi (thường gặp khi bật lại điểm phát của điện thoại) thì không tự tìm được: chạy `scripts\tim_camera_rtsp.py`, sửa `.env`.

## Báo lỗi

| Câu lỗi | Nghĩa |
|---|---|
| `khong ket noi duoc toi camera` | Sai IP, khác mạng, hoặc camera đang tắt |
| `camera tu choi ten dang nhap hoac mat khau` | Mật khẩu **đã được gửi** và camera từ chối (hoặc camera đang tạm khoá) |
| `camera doi kieu xac thuc chua ho tro` | Chưa gửi mật khẩu. `thu_rtsp.py` in ra tên kiểu |

## Chi phí

Đo bằng máy chủ RTSP giả 2304×1296, 20 khung/s (`scripts/do_cau_noi_rtsp.py`, số trong
`docs/bao_cao/ket_qua_goc/cau_noi_rtsp_20261228.md`): độ trễ trung vị 411,7 ms qua cầu nối, 410,8 ms khi mở thẳng; cầu nối dùng khoảng
0,9% của một nhân CPU. Khoảng 0,4 giây kia có cả khi mở thẳng, không phải do cầu nối.
