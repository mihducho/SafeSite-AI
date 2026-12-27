"""Xuat mo hinh YOLO (.pt) sang OpenVINO de chay nhanh hon tren CPU Intel (DA4 muc B).

Chay:  .venv\\Scripts\\python.exe scripts\\xuat_openvino.py --weights weights\\ppe_26s_sh17\\weights\\best.pt
Ra thu muc <ten>_openvino_model\\ canh tep .pt (khong vao git). Dat giam_sat.backend: openvino de dung.

- FP32. Kich thuoc vao DONG (mac dinh): khung 16:9 chay 640x384 nhu ban .pt nen box trung khop. --tinh: co dinh 640x640,
  them vien xam nen diem tin cay lech voi ban .pt (do 27/12/2026, docs/bao_cao/ket_qua_goc/khop_openvino_*.md).
- YOLO26: xuat dau ra da loc san, khong NMS (nms=False). YOLO11: dau ra thuong, NMS chay sau nhu cu.
"""
import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("YOLO_AUTOINSTALL", "false")  # thieu goi thi bao loi, khong tu pip install
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.detector import thu_muc_openvino  # noqa: E402
from src.detection.detect import co_dau_khong_nms, load_model  # noqa: E402


def xuat(weights: Path, imgsz: int = 640, dong: bool = True) -> Path:
    """Xuat roi kiem tra ten lop va kieu dau ra cua ban OpenVINO; tra ve thu muc."""
    import yaml
    model = load_model(weights)
    ten, khong_nms = dict(model.names), co_dau_khong_nms(model)
    model.export(format="openvino", imgsz=imgsz, dynamic=dong, **({"nms": False} if khong_nms else {}))
    ra = thu_muc_openvino(weights)
    meta = yaml.safe_load((ra / "metadata.yaml").read_text(encoding="utf-8"))
    if meta["names"] != ten:
        raise RuntimeError(f"Tên lớp bản OpenVINO {meta['names']} khác bản .pt {ten}")
    if bool(meta.get("end2end")) != khong_nms:
        raise RuntimeError(f"Kiểu đầu ra khác nhau: .pt không NMS = {khong_nms}, OpenVINO end2end = {meta.get('end2end')}")
    return ra


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Xuất YOLO .pt sang OpenVINO")
    ap.add_argument("--weights", required=True, type=Path)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--tinh", action="store_true", help="Kích thước vào cố định imgsz x imgsz")
    a = ap.parse_args()
    if a.weights.suffix != ".pt" or not a.weights.is_file():
        sys.exit(f"Lỗi: không có tệp .pt: {a.weights}")
    ra = xuat(a.weights, a.imgsz, not a.tinh)
    print(f"Đã xuất: {ra} ({'cố định' if a.tinh else 'động'}, tên lớp khớp bản .pt)")


if __name__ == "__main__":
    main()
