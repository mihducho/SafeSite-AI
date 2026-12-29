"""Do toc do suy luan YOLO: {ppe_s, ppe_26s_sh17} x {PyTorch, OpenVINO CPU, OpenVINO GPU Iris Xe (tham khao)} (DA4 muc C).

Chay:  .venv\\Scripts\\python.exe scripts\\do_toc_do_yolo.py --video <tep> --so-khung 200
       them --kem-cong <video co mat>: do them mot lan khi cong chi_khuon_mat chay cung tien trinh (nhu ung dung that).
Moi to hop chay trong tien trinh rieng (PyTorch va OpenVINO chung tien trinh thi tranh luong nhau, so sai). So khung chia
2 vong, vong 2 dao thu tu, de bu viec may nong dan. Bo 10 khung dau moi vong. ms = ca YoloDetector(khung), gom thu nho anh
va loc ket qua, khong gom doc video. Tat ung dung nang truoc khi do; tai nen luc bat dau duoc ghi vao bao cao.
Ghi docs/bao_cao/ket_qua_goc/toc_do_yolo_<ngay>_<gio>.md (moi lan chay mot tep moi)
"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from importlib import metadata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

from src.config import ROOT, load_settings  # noqa: E402

TO_HOP = [("ppe_s", "pytorch", None), ("ppe_s", "openvino", "intel:cpu"), ("ppe_26s_sh17", "pytorch", None),
          ("ppe_26s_sh17", "openvino", "intel:cpu"), ("ppe_26s_sh17", "openvino", "intel:gpu")]
BO_DAU = 10


def chay_cong(video: str):
    """Cong chi_khuon_mat that (GateWorker, YuNet + w600k_r50, khong ghi CSDL). Tra ve (dem_luot, ham_dung)."""
    from app.gate_service import load_gate_models
    from src.checkpoint.camera import CameraReader
    from src.gate.worker import GateWorker
    from src.zone.zone import load_gate
    s = load_settings()
    s["gate"]["che_do"] = "chi_khuon_mat"
    det, fd, emb, rec, spoof = load_gate_models(s)
    gate = load_gate(s["paths"]["gates_file"], "cong_gia_v1")
    luot = []
    doc = CameraReader(video, {**s["camera"], "rotate": gate.get("rotate", 0)}).start()
    cong = GateWorker(doc, gate.get("zone"), s, det, fd, emb, recognizer=rec, anti_spoof=spoof,
                      on_result=lambda r: luot.append(r.get("tu_luc_thay_mat_ms")) and False)
    cong.start()
    return luot, lambda: (cong.stop(), doc.stop())


def con(a) -> None:
    """Tien trinh con: do 1 to hop, in 1 dong JSON."""
    import cv2
    import psutil

    from scripts.so_khop_openvino import tao
    ten, backend, device = a.con.split("|")
    det = tao(load_settings(), ten, backend, None if device == "-" else device)
    cap = cv2.VideoCapture(a.video)
    khung = []
    while len(khung) < min(a.so_khung, 60):  # giu toi da 60 khung trong bo nho roi quay vong
        ok, f = cap.read()
        if not ok:
            break
        khung.append(f)
    if not khung:
        sys.exit(f"Lỗi: không đọc được video {a.video}")
    det.warmup()
    luot, dung = chay_cong(a.kem_cong) if a.kem_cong else ([], lambda: None)
    if a.kem_cong:
        time.sleep(2)
    p, ms = psutil.Process(), []
    for i in range(a.so_khung + BO_DAU):
        if i == BO_DAU:
            psutil.cpu_percent()
            c0, t0 = sum(p.cpu_times()[:2]), time.perf_counter()
            n0 = len(luot)
        if a.nhip and i >= BO_DAU:  # giu nhip nhu giam sat that: nghi toi luot khung tiep theo
            time.sleep(max(0.0, t0 + (i - BO_DAU) / a.nhip - time.perf_counter()))
        t = time.perf_counter()
        det(khung[i % len(khung)])
        if i >= BO_DAU:
            ms.append((time.perf_counter() - t) * 1000)
    wall = time.perf_counter() - t0
    kq = {"ms": ms, "nhan": (sum(p.cpu_times()[:2]) - c0) / wall, "ca_may": psutil.cpu_percent(), "giay": wall,
          "luot_cong": luot[n0:], "khung": f"{khung[0].shape[1]}x{khung[0].shape[0]}"}
    dung()
    print("KQ " + json.dumps(kq), flush=True)


def do(a, to_hop, so_khung: int, kem_cong: str | None, nhip: float = 0) -> dict:
    lenh = [sys.executable, __file__, "--video", a.video, "--so-khung", str(so_khung), "--nhip", str(nhip), "--con", "|".join(x or "-" for x in to_hop)]
    r = subprocess.run(lenh + (["--kem-cong", kem_cong] if kem_cong else []), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300)
    dong = [x for x in r.stdout.splitlines() if x.startswith("KQ ")]
    if not dong:
        sys.exit(f"Lỗi khi đo {to_hop}:\n{(r.stderr or r.stdout)[-1500:]}")
    return json.loads(dong[-1][3:])


def main() -> None:
    from scripts.mariadb_cli import in_duoc_tieng_viet
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--so-khung", type=int, default=200)
    ap.add_argument("--kem-cong", metavar="VIDEO_CO_MAT", help="Đo thêm khi cổng chi_khuon_mat đang chạy với video này")
    ap.add_argument("--nhip", type=float, default=0, help=argparse.SUPPRESS)
    ap.add_argument("--ghi-chu", default="", help="Một dòng ghi chú đưa vào báo cáo")
    ap.add_argument("--con", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.con:
        return con(a)
    import psutil

    from scripts.do_truc_tiep import thong_tin_may
    nen, may = psutil.cpu_percent(interval=3), thong_tin_may()
    dong = [f"# Tốc độ suy luận YOLO ({datetime.now():%d/%m/%Y %H:%M})", "",
            f"- **Máy:** {may.get('cpu')}, RAM {may.get('ram_gb', '?')} GB. CPU cả máy lúc chưa đo: {nen:.0f}% (ứng dụng khác đang mở).",
            f"- **Phiên bản:** ultralytics {metadata.version('ultralytics')}, openvino {metadata.version('openvino')}.",
            f"- **Video:** `{Path(a.video).as_posix()}`, {a.so_khung} khung mỗi tổ hợp (2 vòng, vòng 2 đảo thứ tự), "
            f"bỏ {BO_DAU} khung đầu mỗi vòng, imgsz 640.",
            "- **ms/khung** gồm thu nhỏ ảnh, suy luận, lọc kết quả; không gồm đọc video. CPU: trung bình lúc đo.",
            "- **Ứng dụng khác** = CPU cả máy trừ tiến trình đo. Cao hơn hẳn giữa các dòng thì dòng đó bị nhiễu, cần đo lại.",
            "- GPU Iris Xe chỉ để tham khảo: hệ thống ghim OpenVINO ở CPU."] + ([f"- {a.ghi_chu}"] if a.ghi_chu else [])
    fps = load_settings()["giam_sat"]["fps"]
    phan = [(None, 0)] + ([(a.kem_cong, 0), (a.kem_cong, fps)] if a.kem_cong else [])
    for cong, nhip in phan:
        cac = TO_HOP[2:] if nhip else TO_HOP  # nhip that: chi mo hinh ung vien, 1 vong
        kq = {t: [] for t in cac}
        for vong in ((cac,) if nhip else (cac, cac[::-1])):
            for t in vong:
                kq[t].append(do(a, t, a.so_khung // 2, cong, nhip))
                print(t, "kèm cổng" if cong else "một mình", f"{np.median(kq[t][-1]['ms']):.1f} ms", flush=True)
        dong += ["", f"## {'Khi cổng `chi_khuon_mat` đang chạy' if cong else 'YOLO chạy một mình'}"
                 + (f", YOLO giữ nhịp {nhip} khung/giây (`giam_sat.fps`)" if nhip else ", YOLO chạy liên tục hết sức"), ""]
        if cong:
            dong += [f"Cổng chạy cùng tiến trình với video `{Path(cong).as_posix()}` phát lặp lại (luôn có người: nặng hơn thực tế).", ""]
        dong += ["| Mô hình | Backend | Trung bình (ms) | Trung vị (ms) | Phân vị 95 (ms) | Trung vị từng vòng | Tiến trình (nhân) | CPU cả máy | Ứng dụng khác |"
                 + (" Lượt cổng | Lượt cổng, trung vị (ms) |" if cong else ""), "|---" * (11 if cong else 9) + "|"]
        for (ten, be, dev), v in kq.items():
            ms, giay = np.concatenate([x["ms"] for x in v]), [x["giay"] for x in v]
            l = [y for x in v for y in x["luot_cong"] if y]
            nhan = "PyTorch" if be == "pytorch" else "OpenVINO " + ("GPU Iris Xe" if "gpu" in dev else "CPU")
            dong.append((f"| {ten} | {nhan} | {ms.mean():.1f} | {np.median(ms):.1f} | {np.percentile(ms, 95):.1f} | "
                         + " / ".join(f"{np.median(x['ms']):.1f}" for x in v)
                         + f" | {(rieng := np.average([x['nhan'] for x in v], weights=giay)):.1f} | "
                         + f"{(tong := np.average([x['ca_may'] for x in v], weights=giay)):.0f}% | "
                         + f"{max(tong - 100 * rieng / psutil.cpu_count(), 0):.0f}% |"
                         + (f" {len(l)} | {np.median(l) if l else float('nan'):.0f} |" if cong else "")).replace(".", ","))
    ra = ROOT / "docs/bao_cao/ket_qua_goc" / f"toc_do_yolo_{datetime.now():%Y%m%d_%H%M%S}.md"
    ra.write_text("\n".join(dong) + "\n", encoding="utf-8")
    print("\n".join(dong), "\nĐã ghi", ra.relative_to(ROOT))


if __name__ == "__main__":
    main()
