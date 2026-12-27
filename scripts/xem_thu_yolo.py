"""Xem thu mo hinh bao ho truc tiep tren camera (DA4 D0): de chinh vi tri camera truoc khi quay.

  .venv\\Scripts\\python.exe scripts\\xem_thu_yolo.py --nguon env --backend openvino        (camera Imou, GIAM_SAT_SOURCE trong .env)
  .venv\\Scripts\\python.exe scripts\\xem_thu_yolo.py --nguon 0                              (webcam so 0)
  .venv\\Scripts\\python.exe scripts\\xem_thu_yolo.py --nguon data\\raw\\cong_gia_v1\\du_do_01.mp4 --model weights\\ppe_s\\weights\\best.pt

Phim: s = chup anh vao runs\\xem_thu_yolo\\ (khong vao git), q = thoat. Bo trong --model / --backend / --conf: lay tu khoi
giam_sat trong configs\\settings.yaml. --model nhan tep .pt hoac thu muc OpenVINO.
URL camera va mat khau khong bao gio duoc in ra.
"""
import argparse
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, chon_nguon  # noqa: E402
from src.config import ROOT, load_settings, project_path  # noqa: E402

MAU = {"Person": (255, 160, 0), "Hardhat": (0, 220, 255), "Safety-Vest": (0, 200, 0)}  # BGR
CUA_SO = "Xem thu YOLO (s: chup, q: thoat)"
THU_MUC_ANH = ROOT / "runs" / "xem_thu_yolo"


def ve(khung, d, names, fps: float, ms: float):
    """Ban sao cua khung co box, ten lop, diem tin cay; goc tren trai: FPS va ms suy luan."""
    anh = khung.copy()
    k = max(anh.shape[:2]) / 1280
    net, co = max(1, round(2 * k)), max(0.5, 0.6 * k)
    for (x1, y1, x2, y2), lop, diem in zip(d.xyxy.astype(int), d.cls, d.conf):
        ten = names[int(lop)]
        mau = MAU.get(ten, (200, 200, 200))
        cv2.rectangle(anh, (x1, y1), (x2, y2), mau, net)
        cv2.putText(anh, f"{ten} {diem:.2f}", (x1, max(y1 - 4 * net, round(20 * k))), cv2.FONT_HERSHEY_SIMPLEX, co, mau, net)
    dong = f"{fps:.1f} FPS   suy luan {ms:.0f} ms   {anh.shape[1]}x{anh.shape[0]}"
    for mau, day in (((0, 0, 0), net * 3), ((255, 255, 255), net)):
        cv2.putText(anh, dong, (round(12 * k), round(32 * k)), cv2.FONT_HERSHEY_SIMPLEX, 0.9 * k + 0.1, mau, day)
    return anh


def main() -> None:
    in_duoc_tieng_viet()
    s = load_settings()
    gs = s["giam_sat"]
    ap = argparse.ArgumentParser(description="Xem thử mô hình bảo hộ trên camera")
    ap.add_argument("--nguon", required=True, help="env (GIAM_SAT_SOURCE trong .env) | số webcam | tệp video")
    ap.add_argument("--model", default=str(gs["model"]), help="Tệp .pt hoặc thư mục OpenVINO")
    ap.add_argument("--backend", choices=["pytorch", "openvino"], default=gs["backend"])
    ap.add_argument("--conf", type=float, default=gs["conf"])
    ap.add_argument("--giay", type=float, default=0, help="Tự thoát sau N giây (0: bấm q)")
    a = ap.parse_args()
    if not 0 < a.conf < 1:
        sys.exit("Lỗi: --conf phải trong khoảng (0; 1)")

    from src.checkpoint.detector import tao_detector_giam_sat
    s["giam_sat"] = {**gs, "model": project_path(a.model), "backend": a.backend, "conf": a.conf, "conf_theo_lop": {}}
    try:
        nguon = chon_nguon(a.nguon)
        print(f"Đang nạp mô hình {a.model} ({a.backend})...", flush=True)
        det = tao_detector_giam_sat(s)
        det.warmup()
    except (ValueError, FileNotFoundError) as e:
        sys.exit(f"Lỗi: {an_trong_chuoi(e)}")
    print(f"Đang mở {an_url(nguon)} ...", flush=True)
    try:
        doc = CameraReader(nguon, {**s["camera"], "rotate": 0}).start()
    except CameraError as e:
        sys.exit(f"Lỗi: {an_trong_chuoi(e, nguon)}\nKiểm tra: camera và laptop cùng mạng, đúng IP và mật khẩu trong .env, "
                 "không có chương trình khác đang giữ camera.")

    cu, moc, ms_ds, het, bao_mat = 0, deque(maxlen=30), [], time.monotonic() + a.giay if a.giay else None, False
    cv2.namedWindow(CUA_SO, cv2.WINDOW_NORMAL)
    try:
        while het is None or time.monotonic() < het:
            moi = doc.wait_new(cu, timeout=0.5)
            if moi is None:
                if not bao_mat:
                    print("Chưa có khung mới, đang chờ camera...", flush=True)
                    bao_mat = True
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
                continue
            bao_mat = False
            cu, khung = moi
            t = time.perf_counter()
            d = det(khung)
            ms_ds.append((time.perf_counter() - t) * 1000)
            moc.append(time.monotonic())
            fps = (len(moc) - 1) / (moc[-1] - moc[0]) if len(moc) > 1 and moc[-1] > moc[0] else 0.0
            anh = ve(khung, d, det.names, fps, ms_ds[-1])
            if len(ms_ds) == 1:
                k = min(1.0, 1280 / anh.shape[1], 720 / anh.shape[0])
                cv2.resizeWindow(CUA_SO, round(anh.shape[1] * k), round(anh.shape[0] * k))
            cv2.imshow(CUA_SO, anh)
            phim = cv2.waitKey(1) & 0xFF
            if phim == ord("q") or cv2.getWindowProperty(CUA_SO, cv2.WND_PROP_VISIBLE) < 1:
                break
            if phim == ord("s"):
                THU_MUC_ANH.mkdir(parents=True, exist_ok=True)
                tep = THU_MUC_ANH / f"{datetime.now():%Y%m%d_%H%M%S_%f}.jpg"
                tep.write_bytes(cv2.imencode(".jpg", anh)[1].tobytes())
                print("Đã chụp", tep.relative_to(ROOT), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        doc.stop()
        cv2.destroyAllWindows()
    if ms_ds:
        ms_ds.sort()
        print(f"Đã xử lý {len(ms_ds)} khung, suy luận trung vị {ms_ds[len(ms_ds) // 2]:.0f} ms, camera lỗi đọc {doc.read_errors} lần.")


if __name__ == "__main__":
    main()
