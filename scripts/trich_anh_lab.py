"""Cat anh tu video phong lab (DA4 D1): moi video toi da N anh, rai deu ca thoi luong, bo khung gan giong anh da giu.

  .venv\\Scripts\\python.exe scripts\\trich_anh_lab.py

Video va canh lay tu data\\lab_video\\danh_sach_video.csv; tep video nam o thu muc buoi_A canh tep do. Danh sach va dia lech nhau thi
dung. Ra data\\lab_test\\images\\<ten video>_<giay, 3 chu so>.jpg va data\\lab_test\\danh_sach_anh.csv. Da co anh thi dung, khong ghi de.
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.config import ROOT  # noqa: E402
from src.evaluation.tap_lab import COT_ANH, DUOI_ANH, doc_danh_sach_video  # noqa: E402

BUOC_THU = 0.5  # giay: khung bi bo vi gan giong thi thu khung cach do chung nay, van trong cung khoang


def anh_nho(khung: np.ndarray) -> np.ndarray:
    return cv2.resize(cv2.cvtColor(khung, cv2.COLOR_BGR2GRAY), (32, 18), interpolation=cv2.INTER_AREA).astype(float)


def trich(video: Path, toi_da: int, khac_min: float) -> list[tuple[int, bytes]]:
    """[(giay, jpeg)]. Chia thoi luong thanh toi_da khoang bang nhau, moi khoang lay khung DAU TIEN khac anh da giu gan nhat it nhat
    khac_min (chenh lech trung binh 0-255 cua anh 32x18). Ca khoang deu gan giong thi khoang do khong co anh, khong lay bu cho khac."""
    cap = cv2.VideoCapture(str(video))
    try:
        fps, so_khung = cap.get(cv2.CAP_PROP_FPS), cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not cap.isOpened() or fps <= 0 or so_khung <= 0:
            raise ValueError(f"Không đọc được video {video.name}")
        khoang = max(so_khung / fps / toi_da, 1.0)  # ten anh chi co giay nguyen
        giu, truoc, i, tiep = [], None, 0, 0.0
        while cap.grab():
            giay = i / fps
            i += 1
            if giay + 1e-6 < tiep or (giu and int(giay + 1e-6) == giu[-1][0]):
                continue
            tiep = giay + BUOC_THU
            ok, khung = cap.retrieve()
            if not ok:
                continue
            nho = anh_nho(khung)
            if truoc is not None and np.abs(nho - truoc).mean() < khac_min:
                continue
            truoc = nho
            giu.append((int(giay + 1e-6), cv2.imencode(".jpg", khung, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()))
            tiep = (int((giay + 1e-6) / khoang) + 1) * khoang
            if len(giu) == toi_da:
                break
    finally:
        cap.release()
    if not giu:
        raise ValueError(f"Không đọc được khung nào từ {video.name}")
    return giu


def main(argv=None) -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Cắt ảnh từ video phòng lab")
    ap.add_argument("--danh-sach", type=Path, default=ROOT / "data/lab_video/danh_sach_video.csv")
    ap.add_argument("--toi-da-moi-video", type=int, default=15)
    ap.add_argument("--khac-min", type=float, default=2.0, help="Ngưỡng 'gần giống' (0-255); nhỏ hơn thì giữ nhiều khung hơn")
    ap.add_argument("--ra", type=Path, default=ROOT / "data/lab_test", help="Thư mục tập ảnh")
    a = ap.parse_args(argv)
    if a.toi_da_moi_video < 1:
        sys.exit("Lỗi: --toi-da-moi-video phải từ 1 trở lên")
    thu_muc = a.ra / "images"
    if any(p.suffix.lower() in DUOI_ANH for p in thu_muc.glob("*")):
        sys.exit(f"Lỗi: {thu_muc} đã có ảnh. Script không ghi đè, vì có thể đã gán nhãn. Muốn cắt lại thì chuyển thư mục {a.ra} đi chỗ khác.")
    try:
        video = doc_danh_sach_video(a.danh_sach, a.danh_sach.parent / "buoi_A")
        # cat het vao bo nho roi moi ghi: hong giua chung thi khong de lai tap anh thieu
        cat = []
        for tep, canh in video:
            cat.append((tep.stem, canh, trich(tep, a.toi_da_moi_video, a.khac_min)))
            print(f"  {tep.name} ({canh}): {len(cat[-1][2])} ảnh", flush=True)
    except (OSError, ValueError) as e:
        sys.exit(f"Lỗi: {e}")
    thu_muc.mkdir(parents=True, exist_ok=True)
    dong = []
    for ten, canh, anh in cat:
        for giay, jpg in anh:
            dong.append({"anh": f"{ten}_{giay:03d}.jpg", "video": ten, "canh": canh, "giay": giay})
            (thu_muc / dong[-1]["anh"]).write_bytes(jpg)
    with open(a.ra / "danh_sach_anh.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, COT_ANH)
        w.writeheader()
        w.writerows(dong)
    print(f"Tổng: {len(dong)} ảnh từ {len(cat)} video, ghi vào {thu_muc}")


if __name__ == "__main__":
    main()
