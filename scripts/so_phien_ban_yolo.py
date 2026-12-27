"""So ket qua ppe_26s_sh17 giua hai phien ban ultralytics tren cung 50 khung (DA4, quyet dinh 28/12/2026 muc 1).

Chay 2 buoc, buoc a bang venv tam co ultralytics 8.4.262, buoc so bang venv du an:
  <venv tam>\\Scripts\\python.exe scripts\\so_phien_ban_yolo.py --ghi runs\\ban_moi.pkl
  .venv\\Scripts\\python.exe scripts\\so_phien_ban_yolo.py --so runs\\ban_moi.pkl
Tieu chi nhu B4: cung so box moi lop, IoU >= 0,95, diem lech <= 0,02. Ghi docs/bao_cao/ket_qua_goc/so_phien_ban_yolo_<ngay>.md
"""
import argparse
import pickle
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ultralytics  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from scripts.so_khop_openvino import lay_khung, tao  # noqa: E402
from src.checkpoint.detector import THIET_BI_OPENVINO, Detections  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.ghep_box import so_khop_hai_ban  # noqa: E402

MO_HINH, CONF = "ppe_26s_sh17", 0.25


def mac_dinh(khung: list, **them) -> tuple[list, bool]:
    """YOLO(best.pt).predict(...) khong qua YoloDetector: dung mac dinh cua phien ban ultralytics dang chay."""
    y, kq = ultralytics.YOLO(str(ROOT / "weights" / MO_HINH / "weights" / "best.pt")), []
    for f in khung:
        b = y.predict(f, imgsz=640, conf=CONF, verbose=False, **them)[0].boxes
        kq.append(Detections(b.xyxy.cpu().numpy(), b.cls.cpu().numpy().astype(int), b.conf.cpu().numpy()))
    return kq, bool(y.predictor.model.end2end)


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, default=ROOT / "data/raw/cong_gia_v1")
    ap.add_argument("--so-khung", type=int, default=50)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--ghi", type=Path)
    g.add_argument("--so", type=Path)
    a = ap.parse_args()
    khung = lay_khung(a.video, a.so_khung)
    if a.ghi:
        kq, e2e = mac_dinh(khung)
        # chi ghi kieu co san cua Python / numpy, de venv kia doc duoc
        a.ghi.write_bytes(pickle.dumps({"ban": ultralytics.__version__, "khong_nms": e2e,
                                        "kq": [(d.xyxy, d.cls, d.conf) for d in kq]}))
        print(f"ultralytics {ultralytics.__version__}, đầu ra không NMS: {e2e}, {len(kq)} khung, {sum(len(d.cls) for d in kq)} box")
        return
    moc = pickle.loads(a.so.read_bytes())
    goc, ban = [Detections(*x) for x in moc["kq"]], ultralytics.__version__
    s = load_settings()
    s["giam_sat"]["conf"] = CONF
    b, c = tao(s, MO_HINH, "pytorch"), None
    ket = [(f"(b) {ban} PyTorch, `nms=False`", [b(f) for f in khung])]
    ket.append((f"(d) {ban} PyTorch, mặc định (NMS)", mac_dinh(khung)[0]))
    c = tao(s, MO_HINH, "openvino", THIET_BI_OPENVINO)
    ket.insert(1, ("(c) OpenVINO CPU của dự án", [c(f) for f in khung]))
    dong = [f"# So phiên bản ultralytics với `{MO_HINH}` ({datetime.now():%d/%m/%Y %H:%M})", "",
            f"- **Mốc (a):** ultralytics {moc['ban']} mặc định, PyTorch; đầu ra không NMS: {'có' if moc['khong_nms'] else 'không (vẫn NMS)'}.",
            f"- {len(khung)} khung lấy đều từ `{Path(a.video).resolve().relative_to(ROOT).as_posix()}`, imgsz 640, conf {CONF}. "
            "Khớp = cùng số box mỗi lớp, IoU ≥ 0,95, điểm lệch ≤ 0,02.", "",
            "| So với (a) | Khung khớp | Cùng số box | Box (a) / bản này | IoU nhỏ nhất | Lệch điểm lớn nhất |", "|---|---|---|---|---|---|"]
    chi_tiet = []
    for ten, kq in ket:
        k = [so_khop_hai_ban(x, y) for x, y in zip(goc, kq)]
        iou, lech = min(x["iou_nho_nhat"] for x in k if x["so_box"]), max(x["lech_diem_lon_nhat"] for x in k if x["so_box"])
        dong.append((f"| {ten} | {sum(x['dat'] for x in k)}/{len(k)} | {sum(x['cung_so_box'] for x in k)}/{len(k)} | "
                     f"{sum(len(x.cls) for x in goc)} / {sum(len(x.cls) for x in kq)} | ") + f"{iou:.3f} | {lech:.4f} |".replace(".", ","))
        for i, x in enumerate(k):
            if not x["dat"]:
                so = lambda d: ", ".join(f"{b.names[int(l)]} {p:.2f}" for l, p in sorted(zip(d.cls, d.conf)))  # noqa: E731, E741
                chi_tiet.append(f"| {ten[:3]} | {i} | {so(goc[i])} | {so(kq[i])} |")
    if chi_tiet:
        dong += ["", "## Khung không khớp", "", "| Bản | Khung | Mốc (a) | Bản này |", "|---|---|---|---|", *chi_tiet]
    ra = ROOT / "docs/bao_cao/ket_qua_goc" / f"so_phien_ban_yolo_{datetime.now():%Y%m%d}.md"
    ra.write_text("\n".join(dong) + "\n", encoding="utf-8")
    print("\n".join(dong), "\nĐã ghi", ra.relative_to(ROOT))


if __name__ == "__main__":
    main()
