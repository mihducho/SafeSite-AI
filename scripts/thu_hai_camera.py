"""Thu mo 2 camera cung luc tren 1 laptop (DE_TAI_DO_AN.md muc 3, DA0 muc 5): webcam laptop cho cong, webcam USB cho
giam sat. Moi nguon 1 CameraReader (1 thread doc rieng, nhu ung dung). Khong chay mo hinh, khong ghi CSDL, khong luu
anh (tru khi them --luu-anh de nhan biet camera nao la camera nao).

Do cho tung camera: thoi gian mo (tu luc mo toi khung dau tien), do phan giai xin / nhan duoc, backend OpenCV thuc te,
so khung/giay thuc, so lan doc loi (mat ket noi, phai mo lai), khoang trong giua 2 khung (lon nhat, so lan > nguong).

Chay (tat ung dung web truoc: ung dung dang giu webcam cong):
  .venv\\Scripts\\python.exe scripts\\thu_hai_camera.py --liet-ke
  .venv\\Scripts\\python.exe scripts\\thu_hai_camera.py --cong 0 --giay 10                       (chi 1 camera)
  .venv\\Scripts\\python.exe scripts\\thu_hai_camera.py --cong 0 --giam-sat 1 --giay 30
  .venv\\Scripts\\python.exe scripts\\thu_hai_camera.py --cong 0 --giam-sat 1 --giay 30 --backend dshow msmf ^
      --phan-giai-giam-sat 1280x720 1920x1080
Moi to hop (backend x do phan giai giam sat) chay 1 lan. Ket qua: <--out>/<thoi_gian>_thu_hai_camera.md va .json.
"""
import argparse
import json
import platform
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from src.checkpoint.camera import WEBCAM_BACKENDS, CameraError, CameraReader  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402


def liet_ke_thiet_bi() -> list[dict]:
    """Camera Windows dang cam (ten, ma VID/PID): de nhan biet webcam USB khi chi so doi sau khi rut / cam lai.
    OpenCV khong cho biet ten thiet bi theo chi so; thu tu DirectShow thuong theo thu tu Windows liet ke duoi day."""
    if sys.platform != "win32":
        return []
    cmd = ("Get-PnpDevice -PresentOnly -Class Camera,Image -ErrorAction SilentlyContinue | "
           "Select-Object FriendlyName, Status, InstanceId | ConvertTo-Json -Compress")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=30).stdout
        data = json.loads(out) if out.strip() else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []
    data = data if isinstance(data, list) else [data]
    ds = []
    for d in data:
        iid = d.get("InstanceId") or ""
        vid_pid = "/".join(p for p in iid.split("\\")[1].split("&")[:2]) if iid.count("\\") >= 1 else ""
        ds.append({"ten": d.get("FriendlyName"), "trang_thai": d.get("Status"), "vid_pid": vid_pid,
                   "loai": "USB" if iid.startswith("USB") else iid.split("\\")[0]})
    return ds


def parse_wh(s: str) -> tuple[int, int]:
    try:
        w, h = s.lower().split("x")
        return int(w), int(h)
    except ValueError:
        raise argparse.ArgumentTypeError(f"Do phan giai dang RONGxCAO, vd 1280x720 (nhan duoc {s!r})")


class DoMotCamera:
    """1 camera: mo bang CameraReader, 1 thread theo doi ghi thoi diem moi khung moi."""

    def __init__(self, ten: str, chi_so: int, cam_cfg: dict):
        self.ten, self.chi_so, self.cfg = ten, chi_so, cam_cfg
        self.reader: CameraReader | None = None
        self.loi: str | None = None
        self.mo_ms: float | None = None
        self.moc: list[float] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def mo(self) -> None:
        t0 = time.perf_counter()
        try:
            self.reader = CameraReader(self.chi_so, self.cfg).start()  # tra ve khi co khung dau tien
            self.mo_ms = round((time.perf_counter() - t0) * 1000)
        except CameraError as e:
            self.loi = str(e)

    def bat_dau_do(self) -> None:
        self._thread = threading.Thread(target=self._theo_doi, name=f"do-{self.ten}", daemon=True)
        self._thread.start()

    def _theo_doi(self) -> None:
        last = self.reader.latest_id
        while not self._stop.is_set():
            got = self.reader.wait_new(last, timeout=1.0)
            if got is not None:
                last = got[0]
                self.moc.append(time.perf_counter())

    def dung(self) -> dict:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
        kq = {"ten": self.ten, "chi_so": self.chi_so, "xin": f"{self.cfg['webcam_width']}x{self.cfg['webcam_height']}",
              "backend_cau_hinh": self.cfg.get("backend", "mac_dinh")}
        if self.reader is None:
            return {**kq, "loi": self.loi}
        got = self.reader.latest()
        cap = self.reader._cap
        kq["backend_opencv"] = cap.getBackendName() if cap is not None else "?"
        kq["nhan"] = f"{got[1].shape[1]}x{got[1].shape[0]}" if got else "?"
        kq["fps_bao_cao"] = round(self.reader.source_fps, 1)
        self.reader.stop()
        kq["mo_ms"] = self.mo_ms
        kq["so_lan_doc_loi"] = self.reader.read_errors
        kq.update(thong_ke_khung(self.moc))
        return kq


def thong_ke_khung(moc: list[float]) -> dict:
    if len(moc) < 2:
        return {"so_khung": len(moc), "fps_thuc": 0.0}
    giay = moc[-1] - moc[0]
    kc = [(b - a) * 1000 for a, b in zip(moc, moc[1:])]
    trung_vi = statistics.median(kc)
    nguong = max(250.0, 3 * trung_vi)  # khoang trong lon hon 3 lan binh thuong (it nhat 250 ms): camera bi khung
    return {"so_khung": len(moc), "fps_thuc": round((len(moc) - 1) / giay, 1) if giay > 0 else 0.0,
            "kc_trung_vi_ms": round(trung_vi, 1), "kc_lon_nhat_ms": round(max(kc), 1),
            "nguong_khoang_trong_ms": round(nguong), "so_khoang_trong": sum(1 for x in kc if x > nguong)}


def chay_mot_lan(args, base_cfg: dict, backend: str, wh_gs: tuple[int, int] | None) -> list[dict]:
    cams = [DoMotCamera("cong", args.cong, {**base_cfg, "backend": backend, "webcam_width": args.phan_giai_cong[0],
                                            "webcam_height": args.phan_giai_cong[1]})]
    if args.giam_sat is not None:
        cams.append(DoMotCamera("giam_sat", args.giam_sat, {**base_cfg, "backend": backend, "webcam_width": wh_gs[0],
                                                            "webcam_height": wh_gs[1]}))
    print(f"\n== backend {backend}" + (f", giam sat xin {wh_gs[0]}x{wh_gs[1]}" if wh_gs else "") + " ==", flush=True)
    for c in cams:  # mo lan luot (cong truoc), giong thu tu ung dung se mo
        c.mo()
        print(f"   mo {c.ten} (chi so {c.chi_so}): " + (f"{c.mo_ms} ms" if c.loi is None else f"LOI: {c.loi}"), flush=True)
    dang_chay = [c for c in cams if c.reader is not None]
    for c in dang_chay:
        c.bat_dau_do()
    if dang_chay:
        print(f"   do {args.giay:g} giay voi {len(dang_chay)} camera chay cung luc...", flush=True)
        time.sleep(args.giay)
    if args.luu_anh:
        out = ROOT / "runs" / "thu_hai_camera"
        out.mkdir(parents=True, exist_ok=True)
        for c in dang_chay:
            got = c.reader.latest()
            if got is not None:
                cv2.imwrite(str(out / f"{c.ten}_chi_so{c.chi_so}_{backend}.jpg"), got[1])
    kq = [c.dung() for c in cams]
    for r in kq:
        if r.get("loi"):
            continue
        print(f"   {r['ten']}: {r['backend_opencv']} | xin {r['xin']} -> nhan {r['nhan']} | {r['fps_thuc']} khung/giay "
              f"(camera bao {r['fps_bao_cao']}) | mo {r['mo_ms']} ms | doc loi {r['so_lan_doc_loi']} | khoang trong "
              f"> {r.get('nguong_khoang_trong_ms')} ms: {r.get('so_khoang_trong')} lan, lon nhat {r.get('kc_lon_nhat_ms')} ms",
              flush=True)
    time.sleep(args.nghi)  # cho driver nha camera truoc lan mo sau
    return [{**r, "backend_chay": backend} for r in kq]


def viet_bao_cao(path: Path, kq: dict) -> None:
    rows = ["# Thử mở hai camera cùng lúc", "", f"- **Ngày chạy:** {kq['bat_dau']}", f"- **Lệnh:** `{kq['lenh']}`",
            f"- **Máy:** {kq['may']}", f"- **OpenCV:** {kq['opencv']}",
            f"- **Mỗi lần đo:** {kq['giay']} giây, hai camera chạy cùng lúc (mỗi camera một `CameraReader`)", "",
            "## Thiết bị Windows thấy", "", "| Tên | Loại | VID/PID | Trạng thái |", "|---|---|---|---|"]
    rows += [f"| {d['ten']} | {d['loai']} | {d['vid_pid']} | {d['trang_thai']} |" for d in kq["thiet_bi"]] or ["| (không lấy được) | | | |"]
    rows += ["", "## Kết quả", "",
             "| Backend | Camera | Chỉ số | Xin | Nhận | Backend thực | FPS thực | FPS camera báo | Mở (ms) | Đọc lỗi | Khoảng trống (lần) | Lớn nhất (ms) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in kq["ket_qua"]:
        if r.get("loi"):
            rows.append(f"| {r['backend_chay']} | {r['ten']} | {r['chi_so']} | {r['xin']} | LỖI: {r['loi']} | | | | | | | |")
        else:
            rows.append(f"| {r['backend_chay']} | {r['ten']} | {r['chi_so']} | {r['xin']} | {r['nhan']} | {r['backend_opencv']} | "
                        f"{r['fps_thuc']} | {r['fps_bao_cao']} | {r['mo_ms']} | {r['so_lan_doc_loi']} | {r.get('so_khoang_trong')} | "
                        f"{r.get('kc_lon_nhat_ms')} |")
    rows += ["", "Khoảng trống: hai khung liên tiếp cách nhau hơn max(250 ms, 3 × trung vị). Đọc lỗi: số lần `read()` thất bại "
             "phải mở lại camera (`CameraReader.read_errors`)."]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="Thu mo 2 webcam cung luc (cong + giam sat).")
    ap.add_argument("--liet-ke", action="store_true", help="Chi liet ke camera Windows dang cam roi thoat.")
    ap.add_argument("--cong", type=int, default=0, help="Chi so webcam cong (mac dinh 0 = webcam laptop).")
    ap.add_argument("--giam-sat", type=int, default=None, help="Chi so webcam giam sat (USB). Bo trong = chi thu camera cong.")
    ap.add_argument("--giay", type=float, default=30, help="So giay do moi lan.")
    ap.add_argument("--backend", nargs="+", default=["mac_dinh"], choices=list(WEBCAM_BACKENDS))
    ap.add_argument("--phan-giai-cong", type=parse_wh, default=None, help="Mac dinh: camera.webcam_width x webcam_height.")
    ap.add_argument("--phan-giai-giam-sat", type=parse_wh, nargs="+", default=None, help="Vd 1280x720 1920x1080.")
    ap.add_argument("--nghi", type=float, default=2.0, help="So giay nghi giua 2 lan do.")
    ap.add_argument("--luu-anh", action="store_true", help="Luu 1 khung moi camera vao runs/thu_hai_camera/ (khong vao git).")
    ap.add_argument("--out", default="docs/bao_cao/ket_qua_goc/thu_hai_camera")
    args = ap.parse_args()

    thiet_bi = liet_ke_thiet_bi()
    print("Camera Windows dang cam:" if thiet_bi else "Khong lay duoc danh sach camera tu Windows")
    for d in thiet_bi:
        print(f"   {d['ten']} | {d['loai']} {d['vid_pid']} | {d['trang_thai']}")
    if args.liet_ke:
        return
    base = load_settings()["camera"]
    args.phan_giai_cong = args.phan_giai_cong or (base["webcam_width"], base["webcam_height"])
    ds_gs = args.phan_giai_giam_sat or [(base["webcam_width"], base["webcam_height"])]
    if args.giam_sat is None:
        ds_gs = [None]
    bat_dau = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ket_qua = []
    for backend in args.backend:
        for wh in ds_gs:
            ket_qua += chay_mot_lan(args, base, backend, wh)
    kq = {"bat_dau": bat_dau, "lenh": "python " + " ".join(sys.argv), "may": f"{platform.platform()}, Python {platform.python_version()}",
          "opencv": cv2.__version__, "giay": args.giay, "thiet_bi": thiet_bi, "ket_qua": ket_qua}
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d_%H%M%S')}_thu_hai_camera"
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    viet_bao_cao(stem.with_suffix(".md"), kq)
    print(f"\nKet qua: {stem.with_suffix('.md')}")


if __name__ == "__main__":
    main()
