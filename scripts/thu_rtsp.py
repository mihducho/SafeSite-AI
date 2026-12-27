"""Thử lấy hình trực tiếp từ camera Imou qua RTSP, giống cách hệ thống SafeGate sẽ lấy.

Cách chạy (laptop phải cùng mạng Wi-Fi với camera):
    python thu_rtsp.py --ip 192.168.x.x
    python thu_rtsp.py --ip 192.168.x.x --luong-phu      # luồng phụ (nhẹ, độ phân giải thấp)

Mật khẩu thiết bị được hỏi lúc chạy (không hiện khi gõ), không lưu vào file nào.
Thêm --hien-mat-khau để thấy chữ khi gõ (nhớ chạy cls sau khi thử xong).
Đăng nhập qua cầu nối src/checkpoint/cau_noi_rtsp.py (docs/camera_rtsp.md): camera đòi MD5 hay SHA-256 đều được.
Phím: s = chụp ảnh vào thư mục anh_rtsp/, q hoặc Esc = thoát.
"""
import argparse
import getpass
import os
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

# Bắt FFmpeg đọc RTSP qua TCP: Wi-Fi điện thoại hay rớt gói UDP, ảnh sẽ bị nhòe xám.
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

import cv2  # noqa: E402  (phải nhập sau khi đặt biến môi trường)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.checkpoint.camera import CameraError, open_capture, parse_source  # noqa: E402
from src.checkpoint.cau_noi_rtsp import KHONG_TOI, KIEU_LA, SAI_MAT_KHAU  # noqa: E402


def tao_url(ip, port, user, mat_khau, luong_phu, duong_dan):
    if duong_dan is None:
        duong_dan = f"/cam/realmonitor?channel=1&subtype={1 if luong_phu else 0}"
    tai_khoan = f"{quote(user, safe='')}:{quote(mat_khau, safe='')}@" if mat_khau else ""
    return f"rtsp://{tai_khoan}{ip}:{port}{duong_dan}"


def che_mat_khau(url):
    if "@" not in url:
        return url
    dau, sau = url.split("@", 1)
    giao_thuc, tk = dau.split("://", 1)
    user = tk.split(":", 1)[0]
    return f"{giao_thuc}://{user}:****@{sau}"


def url_de_in(url):
    """Như che_mat_khau, và che bớt tên đăng nhập dài (ví dụ số SN)."""
    url = che_mat_khau(url)
    if "@" not in url:
        return url
    dau, sau = url.split("@", 1)
    giao_thuc, tk = dau.split("://", 1)
    user = tk.split(":", 1)[0]
    if len(user) > 8:
        user = user[:3] + "***"
    return f"{giao_thuc}://{user}:****@{sau}"


def mo_ta_mat_khau(mk):
    """Mô tả mật khẩu mà không lộ nó: độ dài, khoảng trắng, ký tự dễ nhầm, ký tự đặc biệt."""
    dong = [f"Mật khẩu vừa gõ dài {len(mk)} ký tự."]
    if mk != mk.strip():
        dong.append("Có khoảng trắng ở đầu hoặc cuối: thường là gõ thừa, hãy kiểm tra.")
    de_nham = sorted(set(c for c in mk if c in "0Oo1lI5S8B2Z"))
    if de_nham:
        dong.append("Có ký tự dễ nhầm (0/O, 1/l/I, 5/S, 8/B, 2/Z): kiểm tra lại trên tem.")
    if any(not c.isalnum() for c in mk):
        dong.append("Có ký tự đặc biệt: script tự mã hoá khi thử, nhưng trong .env phải tự mã hoá (vd @ thành %40).")
    return dong


def chan_doan(loi: CameraError, ip, port, co_mat_khau=True):
    """Nói đúng nguyên nhân, theo những gì cầu nối thấy khi đăng nhập thật."""
    kieu = ", ".join(loi.kieu) or "không rõ"
    if loi.ly_do == KHONG_TOI:
        print(f"  -> Không kết nối được {ip}:{port}.")
        print("     Laptop và camera chưa cùng mạng, sai IP (chạy tim_camera_rtsp.py), hoặc điểm phát chặn các máy nhìn thấy nhau.")
    elif loi.ly_do == SAI_MAT_KHAU:
        print(f"  -> Camera có trả lời (kiểu xác thực: {kieu}), script đã gửi mật khẩu đúng cách nhưng camera từ chối.")
        print("     Kiểm tra mật khẩu thiết bị (mã an toàn trên tem). Đừng thử liên tục: sai nhiều lần camera sẽ tạm khóa.")
    elif loi.ly_do == KIEU_LA:
        print(f"  -> Camera đòi kiểu xác thực script chưa hỗ trợ: {kieu}. Chưa gửi mật khẩu, nên chưa biết mật khẩu đúng hay không.")
    elif not co_mat_khau:
        print("  -> Bạn chưa gõ mật khẩu (để trống). Chạy lại và nhập mật khẩu thiết bị.")
    else:
        print("  -> Không lấy được hình, nhưng camera không từ chối mật khẩu. Thử --luong-phu, hoặc tắt bật lại camera;")
        print("     kiểm tra đã bật 'Ủy quyền ứng dụng khách bên thứ ba' trong ứng dụng Imou.")


class DocMoiNhat:
    """Đọc khung ở luồng riêng, chỉ giữ khung mới nhất (như CameraReader của hệ thống)."""

    def __init__(self, cap):
        self.cap = cap
        self.khung = None
        self.so_khung = 0
        self.lan_cuoi = 0.0
        self.dang_chay = True
        self.khoa = threading.Lock()
        self.luong = threading.Thread(target=self._chay, daemon=True)
        self.luong.start()

    def _chay(self):
        while self.dang_chay:
            ok, khung = self.cap.read()
            if not ok:
                time.sleep(0.05)
                continue
            with self.khoa:
                self.khung = khung
                self.so_khung += 1
                self.lan_cuoi = time.time()

    def lay(self):
        with self.khoa:
            return (None if self.khung is None else self.khung.copy()), self.so_khung, self.lan_cuoi

    def dung(self):
        self.dang_chay = False
        self.luong.join(timeout=2)


def main():
    ap = argparse.ArgumentParser(description="Thử lấy hình camera Imou qua RTSP")
    ap.add_argument("--ip", required=True, help="IP của camera (lấy từ tim_camera_rtsp.py)")
    ap.add_argument("--port", type=int, default=554)
    ap.add_argument("--user", default="admin")
    ap.add_argument("--luong-phu", action="store_true", help="dùng luồng phụ subtype=1")
    ap.add_argument("--duong-dan", default=None, help="đường dẫn RTSP khác, nếu camera không dùng /cam/realmonitor")
    ap.add_argument("--khong-hien", type=float, default=0,
                    help="không mở cửa sổ, chỉ đọc N giây rồi lưu 1 ảnh (để chạy thử)")
    ap.add_argument("--hien-mat-khau", action="store_true",
                    help="hiện chữ khi gõ mật khẩu (chỉ dùng khi không ai nhìn màn hình; chạy cls sau khi xong)")
    ap.add_argument("--mat-khau-env", default=None, help=argparse.SUPPRESS)  # chỉ dùng khi tự kiểm thử
    a = ap.parse_args()

    if a.mat_khau_env:
        mat_khau = os.environ.get(a.mat_khau_env, "")
    elif a.hien_mat_khau:
        mat_khau = input("Mật khẩu thiết bị camera (SẼ HIỆN trên màn hình): ")
    else:
        mat_khau = getpass.getpass("Mật khẩu thiết bị camera (không hiện khi gõ): ")
    for dong in mo_ta_mat_khau(mat_khau):
        print("  " + dong)
    url = tao_url(a.ip, a.port, a.user, mat_khau, a.luong_phu, a.duong_dan)
    print("Đang mở:", url_de_in(url))

    t0 = time.time()
    try:
        cap = open_capture(parse_source(url), {"url_open_timeout_s": 10, "url_read_timeout_s": 10})
    except CameraError as e:
        print(f"KHÔNG mở được luồng sau {time.time() - t0:.1f} s.")
        chan_doan(e, a.ip, a.port, bool(mat_khau))
        return 1
    print(f"Đã mở luồng sau {time.time() - t0:.1f} s.")

    doc = DocMoiNhat(cap)
    os.makedirs("anh_rtsp", exist_ok=True)
    bat_dau = time.time()
    khung_dau = None
    hien = a.khong_hien <= 0
    ten_cua_so = "RTSP Imou - s: chup, q: thoat"
    try:
        while True:
            khung, n, lan_cuoi = doc.lay()
            da_chay = time.time() - bat_dau
            if khung is not None and khung_dau is None:
                khung_dau = time.time() - t0
                h, w = khung.shape[:2]
                print(f"Khung đầu tiên sau {khung_dau:.1f} s, kích thước {w}x{h}.")
            if not hien:
                if da_chay >= a.khong_hien:
                    break
                time.sleep(0.05)
                continue
            if khung is None:
                if da_chay > 15:
                    print("Mở được luồng nhưng 15 s không nhận được khung nào.")
                    break
                cv2.waitKey(50)
                continue
            fps = n / max(da_chay, 1e-6)
            tre = time.time() - lan_cuoi
            h, w = khung.shape[:2]
            ty_le = min(1.0, 1280 / w)
            xem = cv2.resize(khung, None, fx=ty_le, fy=ty_le, interpolation=cv2.INTER_AREA) if ty_le < 1 else khung.copy()
            chu = f"{w}x{h}  {fps:.1f} khung/s  khung cuoi cach {tre:.1f} s"
            cv2.putText(xem, chu, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
            cv2.putText(xem, chu, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
            cv2.imshow(ten_cua_so, xem)
            phim = cv2.waitKey(30) & 0xFF
            if phim in (ord("q"), 27):
                break
            if phim == ord("s"):
                ten = os.path.join("anh_rtsp", time.strftime("rtsp_%Y%m%d_%H%M%S.jpg"))
                cv2.imwrite(ten, khung)
                print("Đã lưu", ten)
            if cv2.getWindowProperty(ten_cua_so, cv2.WND_PROP_VISIBLE) < 1:
                break
    finally:
        khung, n, _ = doc.lay()
        da_chay = time.time() - bat_dau
        doc.dung()
        cap.release()
        cv2.destroyAllWindows()

    if khung is None:
        print("Không nhận được khung nào.")
        return 1
    if not hien:
        ten = os.path.join("anh_rtsp", time.strftime("rtsp_%Y%m%d_%H%M%S.jpg"))
        cv2.imwrite(ten, khung)
        print("Đã lưu", ten)
    h, w = khung.shape[:2]
    print(f"KẾT QUẢ: lấy hình OK. {w}x{h}, {n} khung trong {da_chay:.1f} s (~{n / max(da_chay, 1e-6):.1f} khung/s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())