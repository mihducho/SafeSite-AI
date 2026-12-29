"""Do truc tiep voi camera that tren may chay demo (DE_TAI.md muc 11.4, docs/bao_cao/06_THUC_NGHIEM.md).

Chay dung vong lap cong cua ung dung (GateWorker; che do cu: YOLO + YuNet + SFace; --che-do chi_khuon_mat: YuNet + chong
gia mao + bo nhan dang theo face.recognizer, KHONG YOLO) nhung KHONG ghi CSDL, KHONG so khop, KHONG luu anh va KHONG ghi
vector. Do: so khung/giay nhan duoc, chieu rong mat, thoi gian tu luc thay mat toi luc co ket qua,
thoi gian moi buoc tren 1 khung, % CPU khi cho va khi kiem tra.

Truoc khi chay: TAT ung dung web (.\\web). Camera dien thoai (DroidCam) chi cho MOT ket noi.
Chay:
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py                 (nguon hinh, vung, goc xoay lay tu bang gates / GATE_SOURCE)
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py --so-luot 12
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py --source http://<IP>:4747/video/force/1280x720 --so-luot 12   (IP doi; vung, goc xoay nhu tren)
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py --source data\\raw\\cong_gia_v1\\du_do_01.mp4 --gate cong_gia_v1 --so-luot 3 --thu
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat   (DA1)
  .venv\\Scripts\\python.exe scripts\\do_truc_tiep.py --source 0 --gate cong_gia_v1 --so-luot 20 --che-do chi_khuon_mat --kem-giam-sat env   (DA5)
--kem-giam-sat <nguon>: chay them giam sat phong lab that (GiamSatService) trong cung tien trinh, nhu ung dung web; nguon la tep video, hoac env =
GIAM_SAT_SOURCE trong .env. Mau khuon mat chi doc tu CSDL; su kien, anh, clip ghi vao CSDL va thu muc tam trong runs/, xoa khi xong.
--che-do chi_khuon_mat bat chong gia mao (weights/face/minifasnet/minifasnet_v2.onnx) du settings.yaml dang tat;
--khong-chong-gia-mao de tat.
Moi luot: dung vao vi tri, doi dong "[Luot n]", buoc ra khoi khung hinh it nhat 1 giay, roi dung vao lai.
--thu: chay thu voi file video (khong doi nguoi roi di); ket qua ghi ro la CHAY THU, khong dung cho bao cao.
Ket qua: <--out>/<thoi_gian>_do_truc_tiep.md va .json. URL camera duoc an dia chi, khong ghi vao file.
"""
import argparse
import contextlib
import ctypes
import json
import platform
import re
import socket
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.checkpoint.camera import CameraError, CameraReader
from src.config import load_settings
from src.gate.state import CHO, KIEM_TRA
from src.gate.worker import GateWorker
from src.zone.zone import load_gate

ROOT = Path(__file__).resolve().parents[1]
DAT_MS = 1000  # muc dat: trung vi tu luc thay mat toi luc co ket qua, ca khi co va khong co giam sat


def an_nguon(source: str) -> str:
    """Bo dia chi may va tai khoan trong URL camera: http://1.2.3.4:4747/video -> http://<an>:4747/video."""
    return re.sub(r"(://)(?:[^/@]*@)?[^/:]+", r"\1<an>", str(source))


def thong_ke(values: list[float]) -> dict:
    """So luong, trung binh, nho nhat, lon nhat, trung vi. Khong co so lieu -> chi co n = 0."""
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return {"n": 0}
    return {"n": len(vals), "tb": round(statistics.fmean(vals), 1), "nho_nhat": round(min(vals), 1),
            "lon_nhat": round(max(vals), 1), "trung_vi": round(statistics.median(vals), 1)}


def tong_hop_cpu(mau: list[tuple[str, float, float, float]], so_nhan: int) -> dict:
    """mau: cac (pha, giay thuc, giay CPU cua tien trinh, % CPU ca may). Tra ve theo pha: % tien trinh (100% = ca may),
    % cua 1 nhan logic, % ca may (trung binh theo thoi gian)."""
    out = {}
    for pha in sorted({m[0] for m in mau}):
        ds = [m for m in mau if m[0] == pha]
        wall = sum(m[1] for m in ds)
        if wall <= 0:
            continue
        cpu = sum(m[2] for m in ds)
        out[pha] = {"giay": round(wall, 1), "tien_trinh_phan_tram_ca_may": round(100 * cpu / wall / so_nhan, 1),
                    "tien_trinh_phan_tram_1_nhan": round(100 * cpu / wall, 1),
                    "ca_may_phan_tram": round(sum(m[1] * m[3] for m in ds) / wall, 1)}
    return out


def _system_times() -> tuple[int, int] | None:
    """(thoi gian ranh, tong thoi gian) cua ca may (Windows, don vi 100 ns); he khac -> None."""
    if not hasattr(ctypes, "windll"):
        return None
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        return None
    return idle.value, kernel.value + user.value  # kernel da gom ca thoi gian ranh


class DoCpu:
    """Thread lay mau moi `chu_ky` giay: pha hien tai cua cong + thoi gian CPU cua tien trinh + % CPU ca may."""

    def __init__(self, lay_pha, chu_ky: float = 0.25):
        self.lay_pha, self.chu_ky = lay_pha, chu_ky
        self.mau: list[tuple[str, float, float, float]] = []
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="do-cpu", daemon=True)

    def _run(self) -> None:
        t0, c0, s0 = time.perf_counter(), time.process_time(), _system_times()
        while not self._stop.wait(self.chu_ky):
            t1, c1, s1 = time.perf_counter(), time.process_time(), _system_times()
            may = 0.0
            if s0 and s1 and s1[1] > s0[1]:
                may = 100 * (1 - (s1[0] - s0[0]) / (s1[1] - s0[1]))
            self.mau.append((self.lay_pha(), t1 - t0, c1 - c0, may))
            t0, c0, s0 = t1, c1, s1

    def start(self) -> "DoCpu":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


def thong_tin_may() -> dict:
    info = {"he_dieu_hanh": platform.platform(), "python": platform.python_version(), "cpu": platform.processor(),
            "so_nhan_logic": __import__("os").cpu_count()}
    if sys.platform == "win32":
        try:
            cmd = "(Get-CimInstance Win32_Processor).Name; [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,2)"
            lines = subprocess.run(["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=30).stdout.split("\n")
            info["cpu"], info["ram_gb"] = lines[0].strip(), lines[1].strip()
        except (OSError, subprocess.SubprocessError, IndexError):
            pass
    return info


def nguon_tu_csdl() -> dict:
    """Nguon hinh, vung, goc xoay nhu ung dung web: GATE_SOURCE trong .env, khong thi cong dau tien trong bang gates."""
    from sqlalchemy import select

    from app.config import load_app_config
    from app.db import Database
    from app.models import Gate
    cfg = load_app_config()
    with Database(cfg.database_url).session() as s:
        gate = s.scalar(select(Gate).order_by(Gate.id).limit(1))
        if gate is None:
            sys.exit("Loi: chua co cong trong CSDL, dung --source va --gate")
        return {"source": cfg.gate_source or gate.camera_source, "zone": gate.zone, "rotate": gate.rotate}


def _dong_giam_sat(g: dict, trung_vi_ms: float | None) -> list[str]:
    """Phan them vao bao cao khi co --kem-giam-sat."""
    so = lambda x: f"{x:.2f}".replace(".", ",")  # noqa: E731
    return [f"**Giám sát phòng lab chạy cùng tiến trình** (nguồn: {g['nguon']}, khung {g['khung_hinh']}), tính trong {g['giay']:.0f} giây đo lượt: "
            f"{so(g['khung_giay'])} khung/giây; theo cửa sổ 5 giây trung vị {so(g['trung_vi'])}, thấp nhất {so(g['thap_nhat'])}; khoảng trống dài nhất "
            f"{so(g['khoang_trong'])} giây; {so(g['thieu_khung'])}% thời gian có ít hơn {g['so_khung_toi_thieu']} khung trong {g['cua_so_giay']:g} giây gần nhất. "
            "CPU của tiến trình trong bảng dưới gồm cả giám sát.", "",
            f"**Mức đạt chốt trước khi đo:** trung vị từ lúc thấy mặt tới lúc có kết quả dưới {DAT_MS} ms. Kết quả: "
            + ("chưa có lượt nào." if trung_vi_ms is None else f"{'ĐẠT' if trung_vi_ms < DAT_MS else 'KHÔNG ĐẠT'} ({trung_vi_ms:.0f} ms)."), ""]


def viet_bao_cao(path: Path, kq: dict) -> None:
    def dong(ten, tk, dv=""):
        if not tk.get("n"):
            return f"| {ten} | 0 | CHƯA CÓ | | | |"
        return f"| {ten} | {tk['n']} | {tk['tb']}{dv} | {tk['nho_nhat']}{dv} | {tk['lon_nhat']}{dv} | {tk['trung_vi']}{dv} |"

    th, cpu = kq["thong_ke"], kq["cpu"]
    rows = [
        f"# Đo trực tiếp với camera{' (CHẠY THỬ bằng file video, KHÔNG dùng cho báo cáo)' if kq['chay_thu'] else ''}", "",
        f"- **Ngày chạy:** {kq['bat_dau']}", f"- **Lệnh:** `{kq['lenh']}`", f"- **Nguồn hình:** {kq['nguon']}",
        f"- **Khung hình (sau khi xoay):** {kq['khung_hinh']}, xoay {kq['xoay']}°",
        f"- **Chế độ cổng:** `{kq.get('che_do', 'khuon_mat_bao_ho')}`"
        + (f", nhận dạng `{kq['nhan_dang']}`, chống giả mạo {'bật' if kq['chong_gia_mao'] else 'tắt'}"
           + (f", tìm mặt trên khung thu nhỏ tỷ lệ {kq['ty_le_tim_mat']:g}".replace(".", ",")
              if kq.get("ty_le_tim_mat") is not None else "")
           if kq.get("che_do") == "chi_khuon_mat" else ""),
        f"- **Máy:** {kq['may'].get('cpu')}, {kq['may'].get('so_nhan_logic')} nhân logic, RAM {kq['may'].get('ram_gb', '?')} GB, "
        f"{kq['may'].get('he_dieu_hanh')}", "",
        f"**Số khung/giây nhận được từ camera:** {kq['fps_nhan']} (đo {kq['fps_giay']} giây)", "",
        f"**Số lượt tính:** {len(kq['luot'])} (bỏ {kq['so_luot_bo']} lượt không thấy mặt)", "",
        *(_dong_giam_sat(kq["giam_sat"], th["tu_luc_thay_mat_ms"].get("trung_vi")) if "giam_sat" in kq else []),
        "| Chỉ số | Số lượt | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |", "|---|---|---|---|---|---|",
        dong("Từ lúc thấy mặt tới lúc có kết quả (ms)", th["tu_luc_thay_mat_ms"]),
        dong("Riêng 1 lượt kiểm tra (ms)", th["thoi_gian_luot_ms"]),
        dong("Số khung xử lý trong 1 lượt", th["so_khung"]),
        dong("Chiều rộng khuôn mặt (px, trung vị mỗi lượt)", th["rong_mat_px"]),
        dong("YOLO + phân loại khung (ms/khung)", th["bao_ho_ms"]),
        dong("YuNet (ms/khung)", th["yunet_ms"]),
        dong("SFace (ms/khuôn mặt)" if kq.get("che_do") != "chi_khuon_mat" else f"Nhận dạng {kq['nhan_dang']} (ms/khuôn mặt)",
             th["sface_ms"]),
        *([dong("Chống giả mạo (ms/khung)", th["chong_gia_mao_ms"])] if "chong_gia_mao_ms" in th else []), "",
        "| Pha của cổng | Thời gian đo (giây) | Tiến trình, % cả máy | Tiến trình, % của 1 nhân logic | Cả máy, % |",
        "|---|---|---|---|---|",
    ]
    for pha, ten in ((CHO, "Chờ (CHO)"), (KIEM_TRA, "Kiểm tra (KIEM_TRA)"), ("CHO_ROI_DI", "Chờ người rời đi (CHO_ROI_DI)")):
        c = cpu.get(pha)
        rows.append(f"| {ten} | {c['giay']} | {c['tien_trinh_phan_tram_ca_may']} | {c['tien_trinh_phan_tram_1_nhan']} | "
                    f"{c['ca_may_phan_tram']} |" if c else f"| {ten} | 0 | CHƯA CÓ | | |")
    rows += ["", "## Từng lượt", "", "| Lượt | Kết quả | Từ lúc thấy mặt (ms) | Lượt (ms) | Số khung | Rộng mặt (px) | YOLO | YuNet | "
             + ("Nhận dạng (ms) |" if kq.get("che_do") == "chi_khuon_mat" else "SFace (ms) |"),
             "|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(kq["luot"], 1):
        rows.append(f"| {i} | {r['ket_qua']} | {r['tu_luc_thay_mat_ms']} | {r['thoi_gian_ms']} | {r['so_khung']} | {r['rong_mat_px']} | "
                    f"{r['bao_ho_ms']} | {r['yunet_ms']} | {r['sface_ms']} |")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Do truc tiep voi camera (khong ghi CSDL, khong luu anh).")
    parser.add_argument("--source", default=None, help="So webcam, URL camera, file video. Bo trong = nhu ung dung web.")
    parser.add_argument("--gate", default=None, help="Ten vung trong paths.gates_file (dung voi --source). Bo trong = vung trong bang gates.")
    parser.add_argument("--rotate", type=int, default=None)
    parser.add_argument("--so-luot", type=int, default=10)
    parser.add_argument("--giay-fps", type=float, default=10, help="So giay do so khung nhan duoc, truoc khi bat dau cac luot.")
    parser.add_argument("--giay-cho", type=float, default=20, help="So giay do CPU khi cong dang cho (khong dung vao camera).")
    parser.add_argument("--thu", action="store_true", help="Chay thu voi file video: khong doi nguoi roi di.")
    parser.add_argument("--che-do", choices=["khuon_mat_bao_ho", "chi_khuon_mat"], default=None,
                        help="Che do cong; bo trong = gate.che_do trong settings.yaml.")
    parser.add_argument("--khong-chong-gia-mao", action="store_true", help="Che do chi_khuon_mat: tat chong gia mao.")
    parser.add_argument("--ty-le-tim-mat", type=float, default=None,
                        help="Che do chi_khuon_mat: ti le thu nho khung truoc khi tim mat; bo trong = cong_nhanh.ty_le_tim_mat "
                             "(1 = khung day du, de so voi truoc khi toi uu).")
    parser.add_argument("--kem-giam-sat", metavar="NGUON", default=None,
                        help="Chay them giam sat phong lab trong cung tien trinh: tep video, hoac env = GIAM_SAT_SOURCE trong .env. "
                             "Bo trong = chi do cong, nhu truoc.")
    parser.add_argument("--out", default="docs/bao_cao/do_truc_tiep")
    args = parser.parse_args()
    settings = load_settings()
    if args.che_do:
        settings["gate"]["che_do"] = args.che_do
    if args.ty_le_tim_mat is not None:
        if not 0 < args.ty_le_tim_mat <= 1:
            sys.exit("Loi: --ty-le-tim-mat phai trong khoang (0; 1]")
        settings["cong_nhanh"]["ty_le_tim_mat"] = args.ty_le_tim_mat
    che_do = settings["gate"]["che_do"]
    if che_do == "chi_khuon_mat":
        from src.config import project_path
        model = project_path(settings["chong_gia_mao"].get("model") or "weights/face/minifasnet/minifasnet_v2.onnx")
        settings["chong_gia_mao"].update(bat=not args.khong_chong_gia_mao and model.exists(), model=model)

    with socket.socket() as s:
        s.settimeout(0.3)
        if s.connect_ex(("127.0.0.1", 8000)) == 0 and not args.thu:
            sys.exit("Loi: ung dung web dang chay o cong 8000. Tat .\\web truoc (camera DroidCam chi cho 1 ket noi).")
    if args.source is not None and args.gate:
        gate = load_gate(settings["paths"]["gates_file"], args.gate)
        nguon = {"source": args.source, "zone": gate.get("zone"), "rotate": args.rotate if args.rotate is not None else gate.get("rotate", 0)}
    else:  # --source khong kem --gate: chi doi nguon hinh (IP dien thoai doi), vung va goc xoay van nhu ung dung web
        nguon = nguon_tu_csdl()
        nguon["source"] = args.source if args.source is not None else nguon["source"]
        nguon["rotate"] = args.rotate if args.rotate is not None else nguon["rotate"]

    from app.gate_service import load_gate_models  # nap YOLO truoc, model mat sau (dung nhu ung dung web)
    print("Dang nap mo hinh...", flush=True)
    detector, fd, emb, *rest = load_gate_models(settings)  # chi_khuon_mat: them bo nhan dang, chong gia mao
    recognizer, anti_spoof = (list(rest) + [None, None])[:2]
    luot: list[dict] = []
    so_luot_bo = [0]
    xong = threading.Event()

    def on_result(r: dict) -> bool:
        km = r["khuon_mat"]
        if not km["vectors"]:
            so_luot_bo[0] += 1
            print(f"   (bo qua 1 luot: {r['ket_qua']}, khong thay mat nguoi dang kiem tra)", flush=True)
            return not args.thu
        ms = r["ms_tb"]
        luot.append({"ket_qua": r["ket_qua"], "tu_luc_thay_mat_ms": r.get("tu_luc_thay_mat_ms"), "thoi_gian_ms": r["thoi_gian_ms"],
                     "so_khung": r["so_khung"], "rong_mat_px": km.get("rong_mat_px"), "bao_ho_ms": ms.get("bao_ho"),
                     "yunet_ms": ms.get("yunet"), "sface_ms": ms.get("sface", ms.get("nhan_dang_moi_mat")),
                     **({"chong_gia_mao_ms": ms.get("chong_gia_mao"),
                         "p_that_tb": km["chong_gia_mao"]["p_that_tb"]} if "chong_gia_mao" in km else {})})
        x = luot[-1]
        print(f"[Luot {len(luot)}/{args.so_luot}] {x['ket_qua']} | tu luc thay mat {x['tu_luc_thay_mat_ms']} ms | {x['so_khung']} khung | "
              f"rong mat {x['rong_mat_px']} px | YOLO {x['bao_ho_ms']}, YuNet {x['yunet_ms']}, nhan dang {x['sface_ms']} ms"
              + ("" if args.thu else " -> buoc ra khoi khung hinh roi dung vao lai"), flush=True)
        if len(luot) >= args.so_luot:
            xong.set()
        return not args.thu

    cam_cfg = {**settings["camera"], "rotate": nguon["rotate"] or 0}
    try:
        reader = CameraReader(nguon["source"], cam_cfg).start()
    except CameraError as e:
        sys.exit(f"Loi: khong mo duoc camera: {an_nguon(e)}\nIP dien thoai co the da doi: xem IP trong ung dung DroidCam roi chay lai "
                 "voi --source http://<IP>:4747/video/force/1280x720")
    bat_dau = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kem = contextlib.ExitStack()
    try:
        if args.kem_giam_sat:
            from scripts.do_toc_do_giam_sat import giam_sat_kem
            print("Dang khoi dong giam sat, doi chay on dinh...", flush=True)
            do_gs = kem.enter_context(giam_sat_kem(args.kem_giam_sat, nguon["source"]))
        print(f"Do so khung/giay nhan duoc trong {args.giay_fps:g} giay...", flush=True)
        id0, t0 = reader.latest_id, time.perf_counter()
        time.sleep(args.giay_fps)
        fps = round((reader.latest_id - id0) / (time.perf_counter() - t0), 1)
        got = reader.latest()
        size = f"{got[1].shape[1]}x{got[1].shape[0]}" if got else "?"
        print(f"   {fps} khung/giay, khung {size}", flush=True)

        worker = GateWorker(reader, nguon["zone"], settings, detector, fd, emb, on_result=on_result, recognizer=recognizer,
                            anti_spoof=anti_spoof)
        cpu = DoCpu(lambda: worker.state.phase if worker.round is None else KIEM_TRA).start()
        worker.start()
        print(f"Do CPU khi CHO trong {args.giay_cho:g} giay: CHUA dung vao camera..." if not args.thu else "Bat dau cac luot...", flush=True)
        time.sleep(0 if args.thu else args.giay_cho)
        print(f"Bat dau. Dung vao vi tri, lam {args.so_luot} luot (Ctrl+C de dung som).", flush=True)
        luot_tu = time.perf_counter()
        try:
            while not xong.wait(0.5):
                pass
        except KeyboardInterrupt:
            print("Dung som.", flush=True)
        luot_den = time.perf_counter()
        worker.stop()
        cpu.stop()
    finally:
        reader.stop()
        kem.close()

    so_nhan = __import__("os").cpu_count() or 1
    kq = {"bat_dau": bat_dau, "lenh": "python " + " ".join(an_nguon(a) for a in sys.argv), "nguon": an_nguon(nguon["source"]),
          "khung_hinh": size, "xoay": nguon["rotate"] or 0, "chay_thu": args.thu, "may": thong_tin_may(), "fps_nhan": fps,
          "fps_giay": args.giay_fps, "luot": luot, "so_luot_bo": so_luot_bo[0], "cpu": tong_hop_cpu(cpu.mau, so_nhan),
          "che_do": che_do, "ty_le_tim_mat": settings["cong_nhanh"].get("ty_le_tim_mat") if che_do == "chi_khuon_mat" else None,
          "nhan_dang": getattr(recognizer, "phien_ban", "sface_2021dec")
          + (" + lật ngang" if type(recognizer).__name__ == "LatNgang" else ""), "chong_gia_mao": anti_spoof is not None,
          "thong_ke": {"tu_luc_thay_mat_ms": thong_ke([r["tu_luc_thay_mat_ms"] for r in luot]),
                       "thoi_gian_luot_ms": thong_ke([r["thoi_gian_ms"] for r in luot]),
                       "so_khung": thong_ke([r["so_khung"] for r in luot]),
                       "rong_mat_px": thong_ke([r["rong_mat_px"] for r in luot]),
                       "bao_ho_ms": thong_ke([r["bao_ho_ms"] for r in luot]),
                       "yunet_ms": thong_ke([r["yunet_ms"] for r in luot]),
                       "sface_ms": thong_ke([r["sface_ms"] for r in luot]),
                       **({"chong_gia_mao_ms": thong_ke([r.get("chong_gia_mao_ms") for r in luot])} if che_do == "chi_khuon_mat" else {})}}
    if args.kem_giam_sat:
        from scripts.do_toc_do_giam_sat import nhip
        gs = settings["giam_sat"]
        kq["giam_sat"] = {"nguon": "GIAM_SAT_SOURCE trong .env" if args.kem_giam_sat.strip().lower() == "env" else an_nguon(args.kem_giam_sat),
                          "khung_hinh": "x".join(map(str, do_gs.co_khung)), "giay": round(luot_den - luot_tu, 1),
                          "so_khung_toi_thieu": gs["so_khung_hop_le_toi_thieu"], "cua_so_giay": gs["cua_so_giay"],
                          **{k: round(v, 2) for k, v in nhip([k[0] for k in do_gs.khung], luot_tu, luot_den, gs).items() if k != "cua_so"}}
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d_%H%M%S')}_do_truc_tiep"
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    viet_bao_cao(stem.with_suffix(".md"), kq)
    print(f"Xong. Ket qua: {stem.with_suffix('.md')}")
    print(f"Tu luc thay mat toi luc co ket qua (ms): {kq['thong_ke']['tu_luc_thay_mat_ms']}")
    print(f"CPU: {kq['cpu']}")
    if args.kem_giam_sat:
        print(f"Giam sat: {kq['giam_sat']['khung_giay']} khung/giay, thieu khung {kq['giam_sat']['thieu_khung']}% thoi gian")


if __name__ == "__main__":
    main()
