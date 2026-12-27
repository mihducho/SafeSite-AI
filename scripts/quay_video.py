"""Quay video phong lab tu camera Imou (RTSP) hoac webcam (DA4 D0).

  .venv\\Scripts\\python.exe scripts\\quay_video.py --nguon env --buoi buoi_A --anh-sang den_du --canh thao_mu --giay 20
  .venv\\Scripts\\python.exe scripts\\quay_video.py --nguon 1 --buoi buoi_B --anh-sang cuaso --canh de_nham --giay 20

Ra data\\lab_video\\<buoi>\\<anh sang>_<canh>_<so>.mp4 (thu muc bi git bo qua), so tu tang. Xem truoc: Enter / dau cach = dem
nguoc 3 giay roi quay, q = thoat. Giu do phan giai goc cua luong. In so khung/giay thuc nhan duoc.
buoi_A -> lab_test, buoi_B -> lab_tinh_chinh, buoi_C -> lab_test_phong_hoc (xem scripts\\trich_anh_lab.py).
URL camera va mat khau khong bao gio duoc in ra.
"""
import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import CameraError, open_capture, parse_source  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, chon_nguon  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.tap_lab import ANH_SANG, BUOI_TAP, CANH  # noqa: E402

CUA_SO = "Quay video (Enter: quay, q: thoat)"


def tep_tiep_theo(thu_muc: Path, anh_sang: str, canh: str) -> Path:
    """<anh sang>_<canh>_<so lon nhat + 1>.mp4: khong bao gio ghi de video cu."""
    mau = re.compile(rf"{anh_sang}_{canh}_(\d+)\.mp4")
    so = [int(m.group(1)) for p in thu_muc.glob("*.mp4") if (m := mau.fullmatch(p.name))]
    return thu_muc / f"{anh_sang}_{canh}_{max(so, default=0) + 1:02d}.mp4"


def mo_ghi(tep: Path, fps: float, co: tuple[int, int]) -> cv2.VideoWriter:
    """MP4 H.264 bang Media Foundation cua Windows (Windows mo duoc ngay); khong co thi dung mp4v."""
    for api, ma in ((cv2.CAP_MSMF, "H264"), (cv2.CAP_FFMPEG, "mp4v")):
        g = cv2.VideoWriter(str(tep), api, cv2.VideoWriter_fourcc(*ma), fps, co)
        if g.isOpened():
            return g
    sys.exit(f"Lỗi: không tạo được tệp video {tep}")


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Quay video phòng lab")
    ap.add_argument("--nguon", required=True, help="env (GIAM_SAT_SOURCE trong .env) | số webcam | tệp video (chạy thử)")
    ap.add_argument("--buoi", required=True, choices=list(BUOI_TAP))
    ap.add_argument("--anh-sang", required=True, choices=ANH_SANG)
    ap.add_argument("--canh", required=True, choices=CANH)
    ap.add_argument("--giay", type=float, default=20)
    ap.add_argument("--thu-muc", type=Path, default=ROOT / "data" / "lab_video")
    ap.add_argument("--khong-xem", action="store_true", help="Không mở cửa sổ, quay ngay sau khi đo khung/giây")
    a = ap.parse_args()
    if a.giay <= 0:
        sys.exit("Lỗi: --giay phải lớn hơn 0")
    try:
        nguon = chon_nguon(a.nguon)
        src = parse_source(nguon)
        print(f"Đang mở {an_url(nguon)} ...", flush=True)
        cap = open_capture(src, load_settings()["camera"])
    except (ValueError, CameraError) as e:
        sys.exit(f"Lỗi: {an_trong_chuoi(e)}")
    nhip_tep = 1 / (cap.get(cv2.CAP_PROP_FPS) or 25) if src.kind == "file" else 0  # tep video: doc dung toc do that

    def doc():
        t = time.perf_counter()
        ok, f = cap.read()
        if ok and nhip_tep:
            time.sleep(max(0.0, nhip_tep - (time.perf_counter() - t)))
        return f if ok else None

    def hien(khung, chu, mau=(255, 255, 255)) -> int:
        if a.khong_xem:
            return -1
        k = min(1.0, 1280 / khung.shape[1], 720 / khung.shape[0])
        nho = cv2.resize(khung, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        for m, day in (((0, 0, 0), 5), (mau, 2)):
            cv2.putText(nho, chu, (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, m, day)
        cv2.imshow(CUA_SO, nho)
        return cv2.waitKey(1) & 0xFF

    ghi, tep, so, t0, t_cuoi = None, None, 0, 0.0, 0.0
    try:
        khung = doc()
        if khung is None:
            sys.exit("Lỗi: camera không gửi khung hình nào")
        print(f"Khung hình {khung.shape[1]}x{khung.shape[0]}. " + ("" if a.khong_xem else "Enter = quay, q = thoát."), flush=True)
        # xem truoc: do khung/giay thuc trong 2 giay gan nhat (bo giay dau: luong RTSP day khung dem ra don)
        moc, bat_dau, bam = [], time.perf_counter(), a.khong_xem
        while True:
            khung = doc()
            if khung is None:
                sys.exit("Lỗi: mất hình khi đang xem trước")
            nay = time.perf_counter()
            moc = [t for t in moc if nay - t < 2] + [nay]
            fps = (len(moc) - 1) / (moc[-1] - moc[0]) if len(moc) > 1 else 0
            phim = hien(khung, f"{a.anh_sang}_{a.canh}  {fps:.1f} FPS")
            if phim == ord("q"):
                return
            bam = bam or phim in (13, 32)
            if bam and nay - bat_dau > 3:
                break
        het = time.perf_counter() + (0 if a.khong_xem else 3)
        while (con := het - time.perf_counter()) > 0:  # van doc lien tuc de khong don khung cu
            khung = doc()
            if khung is None:
                sys.exit("Lỗi: mất hình khi đang đếm ngược")
            hien(khung, f"Quay sau {int(con) + 1}", (0, 220, 255))

        thu_muc = a.thu_muc / a.buoi
        thu_muc.mkdir(parents=True, exist_ok=True)
        tep = tep_tiep_theo(thu_muc, a.anh_sang, a.canh)
        co = khung.shape[1::-1]
        ghi = mo_ghi(tep, round(fps, 2), co)
        t0 = time.perf_counter()
        while (da := time.perf_counter() - t0) < a.giay:
            khung = doc()
            if khung is None or khung.shape[1::-1] != co:
                print("Cảnh báo: mất hình giữa chừng, dừng quay sớm.")
                break
            ghi.write(khung)
            so, t_cuoi = so + 1, time.perf_counter()
            if hien(khung, f"DANG QUAY {da:.0f}/{a.giay:g} s", (0, 0, 255)) == ord("q"):
                break
    except KeyboardInterrupt:
        print("Dừng sớm.")
    finally:
        cap.release()
        if ghi is not None:
            ghi.release()
        cv2.destroyAllWindows()
    if so:
        thuc = so / (t_cuoi - t0)
        print(f"Đã lưu {tep}: {so} khung trong {t_cuoi - t0:.1f} giây, nhận được {thuc:.1f} khung/giây.")
        if abs(thuc - fps) > 0.1 * fps:
            print(f"Lưu ý: tệp ghi ở {fps:.1f} khung/giây (đo lúc xem trước) nên phát nhanh hoặc chậm hơn thật.")


if __name__ == "__main__":
    main()
