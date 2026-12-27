"""Thu ban OpenVINO kich thuoc co dinh 384x640 (cao x rong, khung 16:9) so voi ban dong (DA4, 28/12/2026 muc 5). Chi de
xuat: ghi ban co dinh vao thu muc tam, khong dung vao weights/.

  .venv\\Scripts\\python.exe scripts\\thu_openvino_co_dinh.py --video data\\raw\\cong_gia_v1

Khung 16:9 cat ngang tu video (video doc 480x854 -> vung 480x270 phia tren, noi co dau va than nguoi). Toc do: moi ban
mot tien trinh rieng, 2 vong dao thu tu. Ghi docs/bao_cao/ket_qua_goc/openvino_co_dinh_384x640_<ngay>.md
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from scripts.so_khop_openvino import lay_khung  # noqa: E402
from src.checkpoint.detector import THIET_BI_OPENVINO, YoloDetector, thu_muc_openvino  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.ghep_box import so_khop_hai_ban  # noqa: E402

PT = ROOT / "weights/ppe_26s_sh17/weights/best.pt"


def cat_16_9(khung: list) -> list:
    ra = []
    for f in khung:
        cao = round(f.shape[1] * 9 / 16)
        y = min(round(f.shape[0] * 0.2), max(f.shape[0] - cao, 0))
        ra.append(f[y:y + cao].copy())
    return ra


def tao(mo_hinh: Path, thiet_bi) -> YoloDetector:
    s = load_settings()
    return YoloDetector({**s, "model": {**s["model"], "weights": mo_hinh, "device": thiet_bi}})


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--con", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    khung = cat_16_9(lay_khung(a.video, 50))
    if a.con:
        det, ms = tao(a.con, THIET_BI_OPENVINO), []
        for i in range(110):
            t = time.perf_counter()
            det(khung[i % len(khung)])
            ms.append((time.perf_counter() - t) * 1000)
        print("KQ " + json.dumps(ms[10:]))
        return
    from ultralytics import YOLO
    with tempfile.TemporaryDirectory() as tam:
        shutil.copy(PT, Path(tam) / "best.pt")
        YOLO(str(Path(tam) / "best.pt")).export(format="openvino", imgsz=[384, 640], dynamic=False, nms=False)
        ban = {"Động (đang dùng)": thu_muc_openvino(PT), "Cố định 384×640": Path(tam) / "best_openvino_model"}
        ms = {k: [] for k in ban}
        for vong in (list(ban), list(ban)[::-1]):
            for k in vong:
                r = subprocess.run([sys.executable, __file__, "--video", str(a.video), "--con", str(ban[k])], capture_output=True,
                                   text=True, encoding="utf-8", errors="replace", timeout=120)
                dong = [x for x in r.stdout.splitlines() if x.startswith("KQ ")]
                if not dong:
                    sys.exit(r.stderr[-1500:])
                ms[k].append(json.loads(dong[-1][3:]))
        det = tao(PT, None)
        goc = [det(f) for f in khung]
        kq = [f"# OpenVINO cố định 384×640 so với bản động ({datetime.now():%d/%m/%Y %H:%M})", "",
              f"`ppe_26s_sh17`, {len(khung)} khung {khung[0].shape[1]}×{khung[0].shape[0]} (16:9) cắt ngang từ `{a.video.as_posix()}`, "
              f"{sum(len(d.cls) for d in goc)} box; khớp so với PyTorch theo tiêu chí B4; tốc độ 200 khung, 2 vòng, CPU.", "",
              "| Bản | Khung khớp | IoU nhỏ nhất | Lệch điểm lớn nhất | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng |",
              "|---" * 8 + "|"]
        for k, p in ban.items():
            d = tao(p, THIET_BI_OPENVINO)
            x = [so_khop_hai_ban(g, d(f)) for g, f in zip(goc, khung)]
            m, co = np.concatenate(ms[k]), [y for y in x if y["so_box"]]
            kq.append((f"| {k} | {sum(y['dat'] for y in x)}/{len(x)} | {min(y['iou_nho_nhat'] for y in co):.3f} | "
                       f"{max(y['lech_diem_lon_nhat'] for y in co):.4f} | {m.mean():.1f} | {np.median(m):.1f} | {np.percentile(m, 95):.1f} | "
                       + " / ".join(f"{np.median(v):.1f}" for v in ms[k]) + " |").replace(".", ","))
            del d
    ra = ROOT / "docs/bao_cao/ket_qua_goc" / f"openvino_co_dinh_384x640_{datetime.now():%Y%m%d}.md"
    ra.write_text("\n".join(kq) + "\n", encoding="utf-8")
    print("\n".join(kq), "\nĐã ghi", ra.relative_to(ROOT))


if __name__ == "__main__":
    main()
