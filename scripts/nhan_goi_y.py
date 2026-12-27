"""Nhan goi y cho tap anh phong lab, dang Label Studio (DA4 D2).

  .venv\\Scripts\\python.exe scripts\\nhan_goi_y.py --tap data\\lab_test          (tap cham diem: CHI goi y Person)
  .venv\\Scripts\\python.exe scripts\\nhan_goi_y.py --tap data\\lab_tinh_chinh    (tap tinh chinh: goi y du 3 lop)

Tap cham diem khong bao gio goi y Hardhat, Safety-Vest: nguoi gan de giu nguyen loi cua mo hinh goi y, lam diem cua chinh
mo hinh do cao gia. Ra <tap>\\label_studio.json de nap vao Label Studio (docs/huong_dan_gan_nhan_lab.md). KHONG ghi vao
<tap>\\labels: thu muc do chi chua nhan nguoi da duyet.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.config import ROOT  # noqa: E402
from src.evaluation.tap_lab import DUOI_ANH, LOP, TAP_CHAM_DIEM  # noqa: E402


def lop_goi_y(ten_tap: str) -> tuple[str, ...]:
    """Chi tap tinh chinh duoc goi y du 3 lop; ten khac deu coi la tap cham diem cho an toan."""
    return LOP if ten_tap == "lab_tinh_chinh" else ("Person",)


def nhiem_vu(duong_dan: str, rong: int, cao: int, box: list[tuple[str, float, tuple]], phien_ban: str) -> dict:
    """1 anh -> 1 task Label Studio. box: [(ten lop, diem, (x1, y1, x2, y2) pixel)]; Label Studio dung don vi phan tram."""
    kq = []
    for i, (ten, diem, (x1, y1, x2, y2)) in enumerate(box):
        x1, x2, y1, y2 = max(x1, 0), min(x2, rong), max(y1, 0), min(y2, cao)
        kq.append({"id": f"b{i}", "type": "rectanglelabels", "from_name": "label", "to_name": "image", "score": diem,
                   "original_width": rong, "original_height": cao, "image_rotation": 0,
                   "value": {"x": 100 * x1 / rong, "y": 100 * y1 / cao, "width": 100 * (x2 - x1) / rong,
                             "height": 100 * (y2 - y1) / cao, "rotation": 0, "rectanglelabels": [ten]}})
    return {"data": {"image": "/data/local-files/?d=" + quote(duong_dan)}, "predictions": [{"model_version": phien_ban, "result": kq}]}


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Nhãn gợi ý cho tập ảnh phòng lab")
    ap.add_argument("--tap", type=Path, required=True)
    ap.add_argument("--mo-hinh", default="ppe_26s_sh17", choices=["ppe_26s_sh17", "ppe_26s", "ppe_s"])
    ap.add_argument("--conf", type=float, default=0.35)
    a = ap.parse_args()
    tap = a.tap.resolve()
    anh = sorted(p for p in (tap / "images").glob("*") if p.suffix.lower() in DUOI_ANH)
    if not anh:
        sys.exit(f"Lỗi: không có ảnh trong {a.tap / 'images'}. Chạy scripts\\trich_anh_lab.py trước")
    from scripts.so_khop_openvino import tao
    from src.config import load_settings
    s = load_settings()
    s["giam_sat"]["conf"] = a.conf
    det, lop = tao(s, a.mo_hinh, "pytorch"), lop_goi_y(tap.name)
    ds, dem = [], dict.fromkeys(lop, 0)
    for p in anh:
        khung = cv2.imread(str(p))
        d = det(khung)
        box = [(det.names[int(k)], round(float(c), 4), tuple(float(v) for v in x))
               for x, k, c in zip(d.xyxy, d.cls, d.conf) if det.names[int(k)] in lop]
        for ten, *_ in box:
            dem[ten] += 1
        ds.append(nhiem_vu(f"{tap.name}/images/{p.name}", khung.shape[1], khung.shape[0], box, a.mo_hinh))
    ra = tap / "label_studio.json"
    ra.write_text(json.dumps(ds, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(ds)} ảnh, gợi ý {dem}. " + ("" if len(lop) == 3 else "Tập chấm điểm: mũ và áo phải vẽ tay. ") +
          f"Đã ghi {ra.relative_to(ROOT) if ra.is_relative_to(ROOT) else ra}")


if __name__ == "__main__":
    main()
