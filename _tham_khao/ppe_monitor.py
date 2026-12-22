#!/usr/bin/env python3
"""
PPE monitor: YOLO11 + ByteTrack + luật kiểm tra mũ/áo theo vùng cơ thể.

- KHÔNG dùng các lớp NO-* của model (hay báo nhầm).
- Với mỗi người được track: mũ phải nằm ở vùng đầu, áo phải nằm ở vùng thân.
- Chỉ cảnh báo khi thiếu PPE liên tục trong một cửa sổ thời gian (mặc định 2.5 giây).
- Ghi log CSV + ảnh chụp vi phạm, tùy chọn lưu video kết quả.

Ví dụ:
  python ppe_monitor.py --model best.pt --source video.mp4 --show --save
  python ppe_monitor.py --model best.pt --source rtsp://user:pass@192.168.1.10:554/stream --show
  python ppe_monitor.py --model best.pt --source 0 --show          # webcam
"""
import argparse
import csv
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO

# Tên lớp được tìm theo model.names nên dùng được cho cả model cũ (10 lớp) và model train lại (3 lớp)
PERSON_NAMES = {"person"}
HELMET_NAMES = {"hardhat", "helmet"}
VEST_NAMES = {"safety-vest", "safety vest", "vest"}

GREEN, RED, GRAY, YELLOW = (0, 200, 0), (0, 0, 230), (160, 160, 160), (0, 200, 255)


# ---------------------------------------------------------------- hình học
def ioa(inner, outer):
    """Tỷ lệ diện tích của box `inner` nằm trong box `outer` (0..1)."""
    x1, y1 = max(inner[0], outer[0]), max(inner[1], outer[1])
    x2, y2 = min(inner[2], outer[2]), min(inner[3], outer[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    area = max(1e-6, (inner[2] - inner[0]) * (inner[3] - inner[1]))
    return inter / area


def head_region(p, ratio):
    """Vùng đầu: phần trên cùng của box người, nới rộng một chút (mũ hay nhô ra ngoài box)."""
    x1, y1, x2, y2 = p
    w, h = x2 - x1, y2 - y1
    return (x1 - 0.15 * w, y1 - 0.15 * h, x2 + 0.15 * w, y1 + ratio * h)


def torso_region(p, top, bottom):
    """Vùng thân: từ `top` đến `bottom` (tỷ lệ theo chiều cao box người)."""
    x1, y1, x2, y2 = p
    w, h = x2 - x1, y2 - y1
    return (x1 - 0.10 * w, y1 + top * h, x2 + 0.10 * w, y1 + bottom * h)


def has_item(region, items, thr):
    return any(ioa(b, region) >= thr for b in items)


# ---------------------------------------------------------------- trạng thái theo người
class TrackState:
    def __init__(self, n):
        self.hist = {"helmet": deque(maxlen=n), "vest": deque(maxlen=n)}
        self.violating = {"helmet": False, "vest": False}
        self.last_alert = {"helmet": -1e9, "vest": -1e9}
        self.last_seen = 0

    def update(self, item, present, ratio, min_frames):
        h = self.hist[item]
        h.append(1 if present else 0)
        if len(h) < min_frames:
            return self.violating[item]
        missing = 1.0 - sum(h) / len(h)
        # trễ (hysteresis): bật khi thiếu >= ratio, chỉ tắt khi thiếu < ratio - 0.2
        if missing >= ratio:
            self.violating[item] = True
        elif missing < ratio - 0.2:
            self.violating[item] = False
        return self.violating[item]


# ---------------------------------------------------------------- tiện ích
def find_ids(names, wanted):
    return [i for i, n in names.items() if str(n).lower().strip() in wanted]


def parse_source(s):
    return int(s) if s.isdigit() else s


def is_live(src):
    return isinstance(src, int) or str(src).lower().startswith(("rtsp://", "rtmp://", "http://", "https://"))


def get_fps(src):
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) if cap.isOpened() else 0
    cap.release()
    return fps if 1 < fps < 121 else 25.0


def draw_label(img, text, x, y, color):
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
    y = max(th + 4, y)
    cv2.rectangle(img, (x, y - th - 4), (x + tw + 4, y), color, -1)
    cv2.putText(img, text, (x + 2, y - 3), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description="Giám sát PPE bằng luật vùng cơ thể + tracking")
    ap.add_argument("--model", required=True, help="đường dẫn best.pt")
    ap.add_argument("--source", required=True, help="video, thư mục ảnh, RTSP url, hoặc 0 cho webcam")
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--device", default=None, help="vd: 0 (GPU) hoặc cpu")
    ap.add_argument("--vid-stride", type=int, default=1, help="xử lý 1 trên N khung hình để chạy nhanh hơn")
    ap.add_argument("--tracker", default="bytetrack.yaml")
    ap.add_argument("--conf-person", type=float, default=0.40)
    ap.add_argument("--conf-helmet", type=float, default=0.30)
    ap.add_argument("--conf-vest", type=float, default=0.30)
    ap.add_argument("--head-ratio", type=float, default=0.30, help="vùng đầu = 30%% phía trên box người")
    ap.add_argument("--torso-top", type=float, default=0.15)
    ap.add_argument("--torso-bottom", type=float, default=0.75)
    ap.add_argument("--ioa", type=float, default=0.5, help="tỷ lệ box mũ/áo phải nằm trong vùng")
    ap.add_argument("--min-person-px", type=int, default=60, help="người thấp hơn ngưỡng này: bỏ qua (quá nhỏ)")
    ap.add_argument("--window", type=float, default=2.5, help="cửa sổ thời gian (giây)")
    ap.add_argument("--ratio", type=float, default=0.7, help="tỷ lệ khung hình thiếu PPE để tính vi phạm")
    ap.add_argument("--cooldown", type=float, default=30.0, help="giây giữa 2 cảnh báo của cùng 1 người")
    ap.add_argument("--no-vest", action="store_true", help="tắt kiểm tra áo")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--save", action="store_true", help="lưu video kết quả")
    ap.add_argument("--out", default="runs_ppe")
    args = ap.parse_args()

    src = parse_source(args.source)
    live = is_live(src)
    model = YOLO(args.model)
    names = model.names
    pid, hid, vid = find_ids(names, PERSON_NAMES), find_ids(names, HELMET_NAMES), find_ids(names, VEST_NAMES)
    if not pid or not hid or (not vid and not args.no_vest):
        raise SystemExit(f"Không tìm thấy đủ lớp person/hardhat/vest trong model. Lớp hiện có: {names}")

    fps = get_fps(src) / args.vid_stride
    window_n = max(3, int(round(fps * args.window)))
    min_frames = max(3, window_n // 2)

    out_dir = Path(args.out) / datetime.now().strftime("%Y%m%d_%H%M%S")
    snap_dir = out_dir / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    log_f = open(out_dir / "violations.csv", "w", newline="", encoding="utf-8")
    log = csv.writer(log_f)
    log.writerow(["thoi_gian", "giay_trong_video", "track_id", "loai_vi_pham", "anh"])

    states, writer, t0 = {}, None, time.time()
    conf_min = min(args.conf_person, args.conf_helmet, args.conf_vest)
    stats = {"frames": 0, "alerts": 0}

    results = model.track(
        source=src, stream=True, persist=True, tracker=args.tracker,
        classes=pid + hid + vid, conf=conf_min, imgsz=args.imgsz,
        vid_stride=args.vid_stride, device=args.device, verbose=False,
    )

    try:
        for fi, r in enumerate(results):
            frame = r.orig_img.copy()
            t = (time.time() - t0) if live else fi / fps
            b = r.boxes
            n = 0 if b is None else len(b)
            xyxy = b.xyxy.cpu().numpy().tolist() if n else []
            cls = b.cls.int().tolist() if n else []
            conf = b.conf.tolist() if n else []
            ids = b.id.int().tolist() if (n and b.id is not None) else [None] * n

            persons, helmets, vests = [], [], []
            for box, c, s, tid in zip(xyxy, cls, conf, ids):
                if c in pid and s >= args.conf_person:
                    persons.append((box, tid))
                elif c in hid and s >= args.conf_helmet:
                    helmets.append(box)
                elif c in vid and s >= args.conf_vest:
                    vests.append(box)

            for box, tid in persons:
                x1, y1, x2, y2 = map(int, box)
                if (y2 - y1) < args.min_person_px:
                    cv2.rectangle(frame, (x1, y1), (x2, y2), GRAY, 1)
                    draw_label(frame, "qua nho", x1, y1, GRAY)
                    continue

                has_h = has_item(head_region(box, args.head_ratio), helmets, args.ioa)
                has_v = True if args.no_vest else has_item(
                    torso_region(box, args.torso_top, args.torso_bottom), vests, args.ioa)

                if tid is None:  # chưa có track id -> chỉ xét theo khung hình hiện tại, không cảnh báo
                    v_h, v_v, pending = not has_h, not has_v, True
                else:
                    st = states.setdefault(tid, TrackState(window_n))
                    st.last_seen = fi
                    v_h = st.update("helmet", has_h, args.ratio, min_frames)
                    v_v = False if args.no_vest else st.update("vest", has_v, args.ratio, min_frames)
                    pending = False

                    for item, viol in (("helmet", v_h), ("vest", v_v)):
                        if viol and t - st.last_alert[item] >= args.cooldown:
                            st.last_alert[item] = t
                            crop = r.orig_img[max(0, y1):y2, max(0, x1):x2]
                            fname = f"id{tid}_{item}_{int(t * 1000)}.jpg"
                            if crop.size:
                                cv2.imwrite(str(snap_dir / fname), crop)
                            log.writerow([datetime.now().isoformat(timespec="seconds"),
                                          f"{t:.1f}", tid, "khong_mu" if item == "helmet" else "khong_ao", fname])
                            log_f.flush()
                            stats["alerts"] += 1
                            print(f"[CANH BAO] t={t:.1f}s ID={tid} {'khong mu' if item == 'helmet' else 'khong ao'}")

                color = YELLOW if pending else (RED if (v_h or v_v) else GREEN)
                tag = f"ID{tid}" if tid is not None else "ID?"
                text = f"{tag} mu:{'X' if v_h else 'OK'}" + ("" if args.no_vest else f" ao:{'X' if v_v else 'OK'}")
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                draw_label(frame, text, x1, y1, color)

            for hb in helmets:
                cv2.rectangle(frame, tuple(map(int, hb[:2])), tuple(map(int, hb[2:])), (255, 200, 0), 1)
            for vb in vests:
                cv2.rectangle(frame, tuple(map(int, vb[:2])), tuple(map(int, vb[2:])), (255, 0, 200), 1)

            # dọn track đã biến mất quá 10 giây
            for k in [k for k, s in states.items() if fi - s.last_seen > fps * 10]:
                del states[k]

            stats["frames"] += 1
            if args.save:
                if writer is None:
                    h, w = frame.shape[:2]
                    writer = cv2.VideoWriter(str(out_dir / "output.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
                writer.write(frame)
            if args.show:
                cv2.imshow("PPE monitor (q de thoat)", frame)
                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break
    finally:
        log_f.close()
        if writer is not None:
            writer.release()
        if args.show:
            cv2.destroyAllWindows()

    print(f"Xong: {stats['frames']} khung hinh, {stats['alerts']} canh bao. Ket qua: {out_dir}")


if __name__ == "__main__":
    main()
