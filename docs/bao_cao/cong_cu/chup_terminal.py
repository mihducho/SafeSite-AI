"""Chup anh 25_ket_qua_test: mo CUA SO CONSOLE THAT (conhost), chay that lenh unittest tren SQLite, chup rieng cua so do bang PrintWindow
(khong chup man hinh nguoi dung). Dat kich thuoc anh 1920x1080 bang nen toi quanh cua so."""
import ctypes, subprocess, sys, tempfile, time
from ctypes import wintypes
from pathlib import Path
import cv2, numpy as np
ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
OUT = ROOT / "docs/bao_cao/anh/25_ket_qua_test.png"
TITLE = "SafeGate_ket_qua_test"
flag = Path(tempfile.gettempdir()) / "safegate_test_xong.flag"
flag.unlink(missing_ok=True)
bat = Path(tempfile.gettempdir()) / "safegate_chay_test.bat"
bat.write_text(f"""@echo off
title {TITLE}
cd /d {ROOT}
echo ^> .venv\Scripts\python.exe -m unittest discover -s tests
.venv\Scripts\python.exe -m unittest discover -s tests
echo.> {flag}
""", encoding="ascii")
p = subprocess.Popen(["cmd.exe", "/k", str(bat)], creationflags=subprocess.CREATE_NEW_CONSOLE)
t0 = time.time()
while not flag.exists() and time.time() - t0 < 300:
    time.sleep(0.5)
time.sleep(1.5)
u, g = ctypes.windll.user32, ctypes.windll.gdi32
u.SetProcessDPIAware()
ds = []
def _cb(h, _):
    n = u.GetWindowTextLengthW(h)
    b = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(h, b, n + 1)
    if TITLE in b.value:
        rc = wintypes.RECT(); u.GetWindowRect(h, ctypes.byref(rc))
        ds.append((rc.right - rc.left, rc.bottom - rc.top, bool(u.IsWindowVisible(h)), bool(u.IsIconic(h)), h, u.GetWindowLongW(h, -16), b.value))
    return True
u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(_cb), 0)
print([d[:4] + (d[6],) for d in ds])
if not ds:
    sys.exit("khong thay cua so")
hwnd = max(ds)[4]
if u.IsIconic(hwnd):
    u.ShowWindow(hwnd, 4); time.sleep(1.0)
r = wintypes.RECT(); u.GetWindowRect(hwnd, ctypes.byref(r))
w, h = r.right - r.left, r.bottom - r.top
hdc = u.GetWindowDC(hwnd); mem = g.CreateCompatibleDC(hdc); bmp = g.CreateCompatibleBitmap(hdc, w, h); g.SelectObject(mem, bmp)
ok = u.PrintWindow(hwnd, mem, 2)
class BI(ctypes.Structure):
    _fields_ = [("s", ctypes.c_uint32), ("w", ctypes.c_int32), ("h", ctypes.c_int32), ("p", ctypes.c_uint16), ("b", ctypes.c_uint16), ("c", ctypes.c_uint32), ("i", ctypes.c_uint32), ("x", ctypes.c_int32), ("y", ctypes.c_int32), ("u", ctypes.c_uint32), ("n", ctypes.c_uint32)]
bi = BI(ctypes.sizeof(BI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
buf = ctypes.create_string_buffer(w * h * 4)
g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
img = np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, :3].copy()
g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(hwnd, hdc)
u.PostMessageW(hwnd, 0x0010, 0, 0)
print("PrintWindow", ok, "cua so", w, h, "do sang tb", round(float(img.mean()), 1))
canvas = np.full((1080, 1920, 3), 32, np.uint8)
sc = min(1, 1880 / w, 1040 / h)
im = cv2.resize(img, (round(w * sc), round(h * sc)), interpolation=cv2.INTER_AREA) if sc < 1 else img
y, x = (1080 - im.shape[0]) // 2, (1920 - im.shape[1]) // 2
canvas[y:y + im.shape[0], x:x + im.shape[1]] = im
cv2.imencode(".png", canvas)[1].tofile(str(OUT))
flag.unlink(missing_ok=True)
print("da luu", OUT.name, canvas.shape)
