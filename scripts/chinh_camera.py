"""Chỉnh và đo webcam trước khi quay dữ liệu / chạy giám sát.

Chạy:  .venv\\Scripts\\python scripts\\chinh_camera.py          (hiện danh sách camera rồi hỏi chọn; Enter = số 0)
       .venv\\Scripts\\python scripts\\chinh_camera.py 1        (camera số 1)
       .venv\\Scripts\\python scripts\\chinh_camera.py rapoo    (camera có tên chứa "rapoo": webcam USB Rapoo C260)
Xem số và tên các camera: .venv\\Scripts\\python scripts\\ds_camera.py

Phím:
  s  mở bảng chỉnh của driver (Focus, Exposure, Gain, Brightness...)
  f  bật / tắt tự lấy nét
  [  ]  lấy nét gần hơn / xa hơn (khi đã tắt tự lấy nét)
  e  bật / tắt tự phơi sáng
  -  =  giảm / tăng phơi sáng (khi đã tắt tự phơi sáng)
  c  chụp ảnh (lưu anh_thu_<giờ>.jpg)
  q  thoát và lưu thông số vào camera_thong_so.json

Trên màn hình: độ phân giải thật, FPS thật, độ sáng trung bình, % điểm ảnh cháy sáng,
độ nét vùng giữa khung (càng cao càng nét: đặt một tờ giấy có chữ ở khoảng cách cần nhìn rồi chỉnh cho số này lớn nhất).
"""
import json
import sys
import time

from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.ds_camera import ds_camera, tim_so_camera  # noqa: E402
from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402

in_duoc_tieng_viet()
TEN = ds_camera()  # vị trí trong danh sách = số camera (DirectShow, cùng cách mở bên dưới)
if len(sys.argv) > 1:
    chon = sys.argv[1]
else:
    print('Các camera đang cắm:')
    for i, t in enumerate(TEN):
        print(f'  {i}. {t or "(không tên)"}')
    chon = input('Gõ số camera hoặc một phần tên (Enter = 0): ').strip() or '0'
try:
    CHI_SO = tim_so_camera(chon, TEN)
except ValueError as e:
    sys.exit(str(e))
TEN_CAM = TEN[CHI_SO] if CHI_SO < len(TEN) and TEN[CHI_SO] else f'camera {CHI_SO}'
print(f'Mở camera số {CHI_SO}: {TEN_CAM}')
cap = cv2.VideoCapture(CHI_SO, cv2.CAP_DSHOW)
# Thứ tự quan trọng với DirectShow: đặt MJPG trước rồi mới đặt độ phân giải.
# USB 2.0 không đủ băng thông cho 1080p dạng YUY2 (chỉ được vài khung/giây), nên phải dùng MJPG.
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
cap.set(cv2.CAP_PROP_FPS, 30)
if not cap.isOpened():
    sys.exit(f'Không mở được camera số {CHI_SO} ({TEN_CAM}). Camera đang bị chương trình khác dùng (Zoom, Teams, '
             f'ứng dụng Camera, web SafeGate), hoặc là camera ảo chưa bật. Xem danh sách: python scripts\\ds_camera.py')
_fcc = int(cap.get(cv2.CAP_PROP_FOURCC))
if ''.join(chr((_fcc >> 8 * i) & 0xFF) for i in range(4)) != 'MJPG':
    # Vd Rapoo C260 (27/12/2026): DirectShow chỉ cho YUY2, 1080p 5 khung/giây, 720p 10; cùng camera mở bằng
    # Media Foundation (web SafeGate, camera.backend: msmf) được khoảng 30 khung/giây ở cả 1080p và 720p.
    print('Lưu ý: camera không nhận MJPG qua DirectShow nên số khung/giây hiện ở đây thấp hơn thật. '
          'Web SafeGate mở camera bằng Media Foundation, thường được nhiều khung/giây hơn.')

THUOC_TINH = {
    'rong': cv2.CAP_PROP_FRAME_WIDTH, 'cao': cv2.CAP_PROP_FRAME_HEIGHT, 'fps_khai_bao': cv2.CAP_PROP_FPS,
    'tu_lay_net': cv2.CAP_PROP_AUTOFOCUS, 'lay_net': cv2.CAP_PROP_FOCUS,
    'tu_phoi_sang': cv2.CAP_PROP_AUTO_EXPOSURE, 'phoi_sang': cv2.CAP_PROP_EXPOSURE, 'gain': cv2.CAP_PROP_GAIN,
    'do_sang': cv2.CAP_PROP_BRIGHTNESS, 'tuong_phan': cv2.CAP_PROP_CONTRAST, 'bao_hoa': cv2.CAP_PROP_SATURATION,
    'do_sac_net': cv2.CAP_PROP_SHARPNESS, 'bu_nguoc_sang': cv2.CAP_PROP_BACKLIGHT,
    'tu_can_trang': cv2.CAP_PROP_AUTO_WB, 'nhiet_do_mau': cv2.CAP_PROP_WB_TEMPERATURE,
}


def doc_thong_so():
    return {k: cap.get(v) for k, v in THUOC_TINH.items()}


def in_thong_so(tieu_de):
    print(f'\n--- {tieu_de} ---')
    for k, v in doc_thong_so().items():
        print(f'  {k:<14} {v:g}')
    fcc = int(cap.get(cv2.CAP_PROP_FOURCC))
    print('  dinh_dang     ', ''.join(chr((fcc >> 8 * i) & 0xFF) for i in range(4)))


def chinh(ten, thuoc_tinh, gia_tri):
    ok = cap.set(thuoc_tinh, gia_tri)
    print(f'{ten} = {gia_tri:g} -> {"đã đặt" if ok else "camera KHÔNG hỗ trợ"} (đọc lại: {cap.get(thuoc_tinh):g})')


in_thong_so('Thông số lúc mở camera')
TEN_CAM_ASCII = TEN_CAM.encode('ascii', 'replace').decode()  # cv2.putText chỉ vẽ được chữ không dấu
dem, t0, fps = 0, time.time(), 0.0
while True:
    ok, khung = cap.read()
    if not ok:
        print('Không đọc được khung hình.')
        break
    dem += 1
    if time.time() - t0 >= 1:
        fps, dem, t0 = dem / (time.time() - t0), 0, time.time()
    h, w = khung.shape[:2]
    xam = cv2.cvtColor(khung, cv2.COLOR_BGR2GRAY)
    giua = xam[h // 3: 2 * h // 3, w // 3: 2 * w // 3]
    do_net = cv2.Laplacian(giua, cv2.CV_64F).var()
    chay = (xam >= 250).mean() * 100
    xem = cv2.resize(khung, (960, int(960 * h / w)))
    s = 960 / w
    cv2.rectangle(xem, (int(w // 3 * s), int(h // 3 * s)), (int(2 * w // 3 * s), int(2 * h // 3 * s)), (0, 255, 255), 1)
    for i, dong in enumerate([f'{TEN_CAM_ASCII}  {w}x{h}  {fps:.1f} fps',
                              f'do sang TB {xam.mean():.0f}/255   chay sang {chay:.1f}%',
                              f'do net vung giua {do_net:.0f}']):
        cv2.putText(xem, dong, (10, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
        cv2.putText(xem, dong, (10, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
    cv2.imshow('Chinh camera (q de thoat)', xem)
    phim = cv2.waitKey(1) & 0xFF
    if phim == ord('q'):
        break
    if phim == ord('s'):
        cap.set(cv2.CAP_PROP_SETTINGS, 1)
    elif phim == ord('f'):
        chinh('tu_lay_net', cv2.CAP_PROP_AUTOFOCUS, 0 if cap.get(cv2.CAP_PROP_AUTOFOCUS) else 1)
    elif phim in (ord('['), ord(']')):
        chinh('lay_net', cv2.CAP_PROP_FOCUS, cap.get(cv2.CAP_PROP_FOCUS) + (5 if phim == ord('[') else -5))
    elif phim == ord('e'):
        # DirectShow: 0.75 = tự phơi sáng, 0.25 = chỉnh tay
        chinh('tu_phoi_sang', cv2.CAP_PROP_AUTO_EXPOSURE, 0.25 if cap.get(cv2.CAP_PROP_AUTO_EXPOSURE) > 0.5 else 0.75)
    elif phim in (ord('-'), ord('=')):
        chinh('phoi_sang', cv2.CAP_PROP_EXPOSURE, cap.get(cv2.CAP_PROP_EXPOSURE) + (-1 if phim == ord('-') else 1))
    elif phim == ord('c'):
        ten = f'anh_thu_{time.strftime("%H%M%S")}.jpg'
        cv2.imwrite(ten, khung)
        print('Đã lưu', ten, f'(độ nét vùng giữa {do_net:.0f})')

in_thong_so('Thông số lúc thoát')
with open('camera_thong_so.json', 'w', encoding='utf-8') as f:
    json.dump(doc_thong_so(), f, ensure_ascii=False, indent=2)
print('\nĐã lưu camera_thong_so.json')
cap.release()
cv2.destroyAllWindows()
