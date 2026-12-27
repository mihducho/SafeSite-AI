"""Tìm camera có RTSP (cổng 554) trong mạng Wi-Fi đang dùng và hỏi thử xem RTSP có trả lời không.

Chạy (laptop phải đang bắt CÙNG Wi-Fi với camera):
    .venv\\Scripts\\python scripts\\tim_camera_rtsp.py

Không cần mật khẩu, không đọc hình: chỉ gõ cửa cổng 554 và hỏi "OPTIONS".
"""
import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor


def ip_cua_may():
    ips = set()
    try:  # đường ra mạng chính (không gửi gói nào thật)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        ips.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith('127.') and not ip.startswith('169.254.'))


def mo_cong(ip, cong=554, cho=0.4):
    try:
        with socket.create_connection((str(ip), cong), timeout=cho):
            return True
    except OSError:
        return False


def hoi_rtsp(ip):
    """Gửi OPTIONS không mật khẩu, trả về dòng đầu câu trả lời (vd 'RTSP/1.0 200 OK')."""
    try:
        with socket.create_connection((str(ip), 554), timeout=2) as s:
            s.sendall(f'OPTIONS rtsp://{ip}:554/ RTSP/1.0\r\nCSeq: 1\r\n\r\n'.encode())
            tl = s.recv(1024).decode(errors='replace')
            return tl.splitlines()[0] if tl else '(không trả lời)'
    except OSError as e:
        return f'(lỗi: {e})'


may = ip_cua_may()
if not may:
    raise SystemExit('Không tìm được IP của laptop. Laptop đã bắt Wi-Fi chưa?')
print('IP của laptop:', ', '.join(may))
tim_thay = []
for ip_may in may:
    mang = ipaddress.ip_network(f'{ip_may}/24', strict=False)
    print(f'Đang dò {mang} (khoảng 10–20 giây)...')
    hosts = [h for h in mang.hosts() if str(h) != ip_may]
    with ThreadPoolExecutor(max_workers=64) as ex:
        for h, ok in zip(hosts, ex.map(mo_cong, hosts)):
            if ok:
                tim_thay.append(str(h))

if not tim_thay:
    print('\nKhông thấy máy nào mở cổng 554. Kiểm tra: camera và laptop có CÙNG Wi-Fi không; '
          'camera đã bật RTSP/ONVIF chưa; Wi-Fi có chặn các máy nói chuyện với nhau không (Wi-Fi trường/quán cà phê).')
else:
    print('\nMáy mở cổng 554 (RTSP):')
    for ip in tim_thay:
        print(f'  {ip:<16} -> {hoi_rtsp(ip)}')
    print('\nDòng trả lời bắt đầu bằng "RTSP/1.0" là camera đã bật RTSP.')
    print('Địa chỉ thử trong VLC (thay MAT_KHAU):')
    for ip in tim_thay:
        print(f'  rtsp://admin:MAT_KHAU@{ip}:554/cam/realmonitor?channel=1&subtype=0')
