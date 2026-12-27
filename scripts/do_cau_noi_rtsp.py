"""Do do tre va CPU cua cau noi dang nhap RTSP (src/checkpoint/cau_noi_rtsp.py) bang may chu RTSP gia o tien trinh rieng.

  .venv\\Scripts\\python.exe scripts\\do_cau_noi_rtsp.py            (khoang 1 phut)

So hai cach mo cung mot camera gia chi doi MD5 (FFmpeg tu dang nhap duoc): thang, va qua cau noi. Xen ke, vong sau dao thu tu.
Do tre: tu luc may chu gui khung toi luc cap.read() tra khung (gom giai ma); so thu tu khung ghi ngay trong hinh.
Ghi docs/bao_cao/ket_qua_goc/cau_noi_rtsp_<ngay>.md
"""
import multiprocessing as mp
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import psutil  # noqa: E402

from may_rtsp_gia import MAT_KHAU, NGUOI, MayRtspGia, doc_so, goi_hinh  # noqa: E402
from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import open_capture, parse_source  # noqa: E402
from src.checkpoint.nguon_rtsp import dat_rtsp_tcp  # noqa: E402

RONG, CAO, FPS, SO_KHUNG = 2304, 1296, 20.0, 60
GIAY, BO_DAU, VONG = 9, 2.0, 3


def may_chu(ong, luc_gui) -> None:
    hinh = goi_hinh(RONG, CAO, SO_KHUNG, nhieu=12)
    may = MayRtspGia(["MD5"], hinh=hinh, fps=FPS)
    may.luc_gui = luc_gui
    ong.send((may.cong, sum(map(len, hinh[0])) * 8 * FPS / SO_KHUNG / 1e6))
    ong.recv()


def cpu_cau_noi() -> float:
    so = {t.native_id for t in threading.enumerate() if t.name.startswith("cau-noi-rtsp")}
    return sum(t.user_time + t.system_time for t in psutil.Process().threads() if t.id in so)


def do(cap, luc_gui) -> tuple[list[float], float, float]:
    """(do tre ms, CPU ca tien trinh, CPU rieng cau noi), CPU tinh theo % cua mot nhan."""
    tre, bat_dau, dem = [], time.perf_counter(), None
    while (nay := time.perf_counter()) - bat_dau < GIAY:
        ok, khung = cap.read()
        xong = time.perf_counter()
        if not ok:
            sys.exit("Lỗi: mất hình khi đang đo")
        if nay - bat_dau < BO_DAU:
            continue
        dem = dem or (xong, time.process_time(), cpu_cau_noi())
        tre.append((xong - luc_gui[doc_so(khung)]) * 1000)
    dai = time.perf_counter() - dem[0]
    return tre, 100 * (time.process_time() - dem[1]) / dai, 100 * (cpu_cau_noi() - dem[2]) / dai


def main() -> None:
    in_duoc_tieng_viet()
    dat_rtsp_tcp()
    luc_gui, (ong, dau_kia) = mp.Array("d", SO_KHUNG, lock=False), mp.Pipe()
    p = mp.Process(target=may_chu, args=(dau_kia, luc_gui), daemon=True)
    p.start()
    cong, mbps = ong.recv()
    url = f"rtsp://{NGUOI}:{quote(MAT_KHAU, safe='')}@127.0.0.1:{cong}/cam"
    cach = {"Thẳng (FFmpeg đăng nhập MD5)": lambda: cv2.VideoCapture(url, cv2.CAP_FFMPEG),
            "Qua cầu nối": lambda: open_capture(parse_source(url), {})}
    kq = {k: ([], [], []) for k in cach}
    psutil.cpu_percent()
    for v in range(VONG):
        for ten in list(cach)[:: -1 if v % 2 else 1]:
            cap = cach[ten]()
            tre, ca, rieng = do(cap, luc_gui)
            cap.release()
            for ds, x in zip(kq[ten], (tre, ca, rieng)):
                ds.append(x)
    may = psutil.cpu_percent()
    ong.send("xong")
    p.join(5)
    so = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731
    md = [f"# Độ trễ và CPU của cầu nối RTSP ({datetime.now():%d/%m/%Y %H:%M})", "",
          f"- Máy chủ RTSP giả ở tiến trình riêng, {RONG}×{CAO}, {FPS:.0f} khung/s, MPEG-4 {so(mbps)} Mbit/s, chỉ đòi MD5 để FFmpeg cũng tự đăng nhập được.",
          f"- {VONG} vòng xen kẽ, mỗi lần {GIAY} giây, bỏ {BO_DAU:.0f} giây đầu. Độ trễ = từ lúc gửi khung tới lúc `cap.read()` trả khung, gồm giải mã.",
          f"- CPU cả máy trong lúc đo: {may:.0f}%. CPU trong bảng tính theo % của **một** nhân.",
          "- Chạy trong máy: không gồm Wi-Fi và mã hoá trong camera. Camera thật dùng H.264 / H.265 nên phần giải mã khác, phần cầu nối như nhau.", "",
          "| Cách mở | Số khung | Trễ trung vị (ms) | Trễ phân vị 95 (ms) | Trung vị từng vòng | CPU tiến trình | Riêng cầu nối |", "|---" * 7 + "|"]
    for ten, (tre, ca, rieng) in kq.items():
        het = np.concatenate(tre)
        md.append(f"| {ten} | {len(het)} | {so(np.median(het))} | {so(np.percentile(het, 95))} | " + " / ".join(so(np.median(t)) for t in tre)
                  + f" | {so(np.mean(ca))}% | {so(np.mean(rieng))}% |")
    tep = ROOT / "docs/bao_cao/ket_qua_goc" / f"cau_noi_rtsp_{datetime.now():%Y%m%d}.md"
    tep.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md), f"\nĐã ghi {tep.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
