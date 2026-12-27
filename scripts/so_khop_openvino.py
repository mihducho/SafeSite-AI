"""Doi chieu ban OpenVINO voi ban PyTorch tren 50 khung (DA4 muc B4): cung so box moi lop, IoU >= 0,95, diem lech <= 0,02.

Chay:  .venv\\Scripts\\python.exe scripts\\so_khop_openvino.py --video data\\raw\\cong_gia_v1
Khung lay deu tu moi video trong thu muc. Do ca CPU (dung trong he thong) va GPU Iris Xe (tham khao).
Ghi docs/bao_cao/ket_qua_goc/khop_openvino_<ngay>.md
"""
import argparse
import sys
from datetime import datetime
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.detector import YoloDetector, chon_tep_mo_hinh  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.ghep_box import so_khop_hai_ban  # noqa: E402

MO_HINH = ["ppe_26s_sh17", "ppe_26s", "ppe_s"]


def lay_khung(nguon: Path, so_khung: int) -> list:
    """so_khung khung cach deu, chia vong tron cho cac video (thu muc) hoac trong 1 video."""
    tep = sorted(p for p in nguon.iterdir() if p.suffix.lower() in (".mp4", ".avi", ".mkv", ".mov")) if nguon.is_dir() else [nguon]
    if not tep:
        sys.exit(f"Lỗi: không có video trong {nguon}")
    khung = []
    for k, p in enumerate(tep):
        can = so_khung // len(tep) + (k < so_khung % len(tep))
        cap = cv2.VideoCapture(str(p))
        tong = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for i in range(can):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(tong * (i + 1) / (can + 1)))
            ok, f = cap.read()
            if ok:
                khung.append(f)
        cap.release()
    return khung


def tao(settings: dict, ten: str, backend: str, device=None) -> YoloDetector:
    gs = settings["giam_sat"]
    pt = ROOT / "weights" / ten / "weights" / "best.pt"
    return YoloDetector({**settings, "model": {**settings["model"], "weights": chon_tep_mo_hinh(pt, backend),
                                               "imgsz": gs["imgsz"], "conf": gs["conf"], "device": device}})


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True, help="Tệp video hoặc thư mục video")
    ap.add_argument("--so-khung", type=int, default=50)
    ap.add_argument("--mo-hinh", nargs="+", default=MO_HINH, choices=MO_HINH)
    a = ap.parse_args()
    settings, khung = load_settings(), lay_khung(a.video, a.so_khung)
    dong = [f"# Đối chiếu OpenVINO với PyTorch ({datetime.now():%d/%m/%Y %H:%M})", "",
            f"- **Phiên bản:** ultralytics {metadata.version('ultralytics')}, openvino {metadata.version('openvino')}.",
            f"- **Khung:** {len(khung)} khung lấy đều từ `{a.video.as_posix()}` (video sẵn có của cổng, chưa phải phòng lab).",
            f"- **Đạt** = cùng số box mỗi lớp (3 lớp dùng), IoU ≥ 0,95, điểm lệch ≤ 0,02; conf {settings['giam_sat']['conf']}, "
            "imgsz 640, OpenVINO FP32, kích thước vào động.",
            "- GPU Iris Xe chỉ để tham khảo: hệ thống ghim OpenVINO ở CPU.", "",
            "| Mô hình | Thiết bị | Khung đạt | Khung cùng số box | Số box ghép | IoU nhỏ nhất | Lệch điểm lớn nhất |",
            "|---|---|---|---|---|---|---|"]
    for ten in a.mo_hinh:
        d_pt = tao(settings, ten, "pytorch")
        goc = [d_pt(f) for f in khung]
        for nhan, dev in (("CPU", "intel:cpu"), ("GPU Iris Xe", "intel:gpu")):
            d_ov = tao(settings, ten, "openvino", dev)
            assert dict(d_ov.names) == dict(d_pt.names)
            kq = [so_khop_hai_ban(x, d_ov(f)) for x, f in zip(goc, khung)]
            iou = min((k["iou_nho_nhat"] for k in kq if k["iou_nho_nhat"] is not None), default=float("nan"))
            lech = max((k["lech_diem_lon_nhat"] for k in kq if k["lech_diem_lon_nhat"] is not None), default=float("nan"))
            dong.append(f"| {ten} | {nhan} | {sum(k['dat'] for k in kq)}/{len(kq)} | {sum(k['cung_so_box'] for k in kq)}/{len(kq)} | "
                        f"{sum(k['so_box'] for k in kq)} | {iou:.3f} | {lech:.4f} |".replace(".", ","))
            print(dong[-1], flush=True)
    ra = ROOT / "docs/bao_cao/ket_qua_goc" / f"khop_openvino_{datetime.now():%Y%m%d}.md"
    ra.write_text("\n".join(dong) + "\n", encoding="utf-8")
    print("Đã ghi", ra.relative_to(ROOT))


if __name__ == "__main__":
    main()
