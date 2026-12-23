"""Do toc do cong CHI KHUON MAT (PROMPT DA1 C.5), KHONG qua CSDL, KHONG so khop, KHONG luu anh, KHONG ghi vector.

Hai phan:
  1. Do tung buoc (khong can camera), moi buoc --so-lan-do lan (mac dinh 50): nhan dang 1 mat va lo 2 mat cho moi to
     hop SFace / AuraFace + ONNX Runtime / AuraFace + OpenVINO (anh mat 112x112 lay tu anh mau da luu; chua co thi anh
     ngau nhien), chong gia mao MiniFASNet 1 mat, YuNet tren khung day du: khung doc 480x854 cua video cong_gia_v1 va
     khung 1280x720 (co webcam laptop; anh video thu nho dat giua khung den).
  2. Cac luot that voi camera (bo qua neu --chi-do-buoc): vong lap cong cua ung dung (GateWorker, che do chi_khuon_mat:
     cho -> FaceOnlyRound) cho moi to hop, --so-luot luot (mac dinh 20). Moi luot: thoi gian tu luc thay mat toi luc
     co vector, chia theo buoc: cho (CHO, du cong_nhanh.trigger_frames khung), tim mat, chong gia mao, can, nhan dang;
     so khung xu ly; % CPU theo pha. Chua co mau AuraFace nen chua so khop (buoc so khop chi ton vai ms).

Chong gia mao: BAT (weights/face/minifasnet/minifasnet_v2.onnx, them minifasnet_v1se.onnx neu da tai: ghep 2 mo hinh
nhu ung dung) cho du chong_gia_mao.bat trong settings.yaml dang tat, vi cong moi se chay cung no; --khong-chong-gia-mao
de tat. To hop "sface_lat" = SFace + lat ngang anh o cong (face.lat_ngang_cong, quyet dinh sau DA1 C.5).

Truoc khi chay: TAT ung dung web (.\\web): camera chi cho 1 chuong trinh mo.
Chay:
  .venv\\Scripts\\python.exe scripts\\do_cong_nhanh.py --chi-do-buoc                           (khong can camera)
  .venv\\Scripts\\python.exe scripts\\do_cong_nhanh.py --tat-ca --dung-yen                     (4 to hop, 20 luot moi to hop)
  .venv\\Scripts\\python.exe scripts\\do_cong_nhanh.py --recognizer auraface --engine openvino (1 to hop)
--dung-yen: ngoi yen truoc camera; luot sau tu bat dau sau cong_nhanh.cooldown_seconds giay (luot khong "ghi cong").
Khong co --dung-yen: moi luot buoc ra khoi khung hinh it nhat 1 giay roi vao lai (giong do_truc_tiep.py).
Ket qua: <--out>/<thoi_gian>_do_cong_nhanh.md va .json.
"""
import argparse
import copy
import json
import socket
import statistics
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from do_truc_tiep import DoCpu, an_nguon, thong_ke, thong_tin_may, tong_hop_cpu  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader  # noqa: E402
from src.config import load_settings, project_path  # noqa: E402
from src.face.anti_spoof import AntiSpoof  # noqa: E402
from src.face.face_detector import face_detector_from_settings, quiet_opencv_logs  # noqa: E402
from src.face.face_embedder import face_embedder_from_settings  # noqa: E402
from src.face.recognizers.factory import tao_auraface  # noqa: E402
from src.face.recognizers.lat_ngang import LatNgang  # noqa: E402
from src.face.recognizers.sface import SFaceRecognizer  # noqa: E402
from src.gate.round_face import CHI_KHUON_MAT  # noqa: E402
from src.gate.state import KIEM_TRA  # noqa: E402
from src.gate.worker import GateWorker  # noqa: E402
from src.zone.zone import load_gate  # noqa: E402

MINIFASNET = "weights/face/minifasnet/minifasnet_v2.onnx"
MINIFASNET_V1SE = "weights/face/minifasnet/minifasnet_v1se.onnx"
AURAFACE = "weights/face/auraface/glintr100.onnx"
TO_HOP = [("sface", None), ("sface_lat", None), ("auraface", "onnxruntime"), ("auraface", "openvino")]


def ten_to_hop(rec: str, engine: str | None) -> str:
    if rec in ("sface", "sface_lat"):
        return "SFace (OpenCV)" + (" + lật ngang" if rec == "sface_lat" else "")
    return f"AuraFace + {'ONNX Runtime' if engine == 'onnxruntime' else 'OpenVINO'}"


def tao_nhan_dang(settings: dict, emb, rec: str, engine: str | None):
    if rec == "sface":
        return SFaceRecognizer(emb)
    if rec == "sface_lat":
        return LatNgang(SFaceRecognizer(emb))
    face = {**settings["face"], "auraface_model": settings["face"].get("auraface_model") or project_path(AURAFACE)}
    return tao_auraface(face, engine)


def do_ms(fn, so_lan: int) -> dict:
    """Chay fn so_lan lan (sau 3 lan chay thu), tra thong ke ms: tb, trung vi, lon nhat."""
    for _ in range(3):
        fn()
    ms = []
    for _ in range(so_lan):
        t = time.perf_counter()
        fn()
        ms.append((time.perf_counter() - t) * 1000)
    return {"n": so_lan, "tb": round(statistics.fmean(ms), 1), "trung_vi": round(statistics.median(ms), 1),
            "lon_nhat": round(max(ms), 1), "nho_nhat": round(min(ms), 1)}


def anh_mat_mau(settings: dict, n: int = 2) -> tuple[list[np.ndarray], str]:
    files = sorted(Path(settings["paths"]["face_samples"]).glob("*/*.jpg"))[:n]
    anh = [cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR) for f in files]
    anh = [a for a in anh if a is not None and a.shape == (112, 112, 3)]
    if len(anh) >= n:
        return anh, "ảnh mẫu đã lưu"
    rng = np.random.default_rng(0)
    return [rng.integers(0, 255, (112, 112, 3), np.uint8) for _ in range(n)], "ảnh ngẫu nhiên (chưa có ảnh mẫu)"


def khung_1280x720(frame: np.ndarray) -> np.ndarray:
    """Dat khung (thu nho theo chieu cao) vao giua 1 khung den 1280x720: thoi gian YuNet theo dung co webcam laptop."""
    h, w = frame.shape[:2]
    s = min(720 / h, 1280 / w)
    small = cv2.resize(frame, (round(w * s), round(h * s)))
    out = np.zeros((720, 1280, 3), np.uint8)
    y, x = (720 - small.shape[0]) // 2, (1280 - small.shape[1]) // 2
    out[y:y + small.shape[0], x:x + small.shape[1]] = small
    return out


def khung_video(settings: dict):
    """1 khung co dung 1 mat tu video cong_gia_v1 (de do YuNet, chong gia mao); khong co -> None."""
    path = project_path(settings["demo"]["videos_dir"]) / "du_do_01.mp4"
    if not path.exists():
        return None
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, 30)
    ok, frame = cap.read()
    cap.release()
    return frame if ok else None


def do_tung_buoc(settings: dict, fd, emb, to_hop, anti_spoof, so_lan: int) -> dict:
    anh, nguon_anh = anh_mat_mau(settings)
    out = {"nguon_anh": nguon_anh, "nhan_dang": {}, "so_lan": so_lan}
    for rec, engine in to_hop:
        ten = ten_to_hop(rec, engine)
        print(f"Do nhan dang {ten} ({so_lan} lan)...", flush=True)
        r = tao_nhan_dang(settings, emb, rec, engine)
        out["nhan_dang"][ten] = {"mot_mat": do_ms(lambda: r.embed(anh[:1]), so_lan),
                                 "lo_2_mat": do_ms(lambda: r.embed(anh[:2]), so_lan)}
        del r
    frame = khung_video(settings)
    if frame is not None:
        rows = fd.detect(frame).rows
        out["khung"] = f"{frame.shape[1]}x{frame.shape[0]}"
        out["yunet_khung_day_du"] = do_ms(lambda: fd.detect(frame), so_lan)
        lon = khung_1280x720(frame)
        out["yunet_1280x720"] = do_ms(lambda: fd.detect(lon), so_lan)
        if len(rows):
            out["can_1_mat"] = do_ms(lambda: emb.align(frame, rows[0]), so_lan)
            if anti_spoof is not None:
                out["chong_gia_mao_1_mat"] = do_ms(lambda: anti_spoof.p_that(frame, rows[0]), so_lan)
    return out


def chay_luot(reader, zone, settings, fd, emb, recognizer, anti_spoof, so_luot: int, dung_yen: bool) -> tuple[list, dict]:
    luot: list[dict] = []
    bo = [0]
    xong = threading.Event()

    def on_result(r: dict) -> bool:
        km = r["khuon_mat"]
        if not km["vectors"]:
            bo[0] += 1
            print(f"   (bo qua 1 luot: khong thay mat / chong gia mao chua du khung: {km['chong_gia_mao']['ket_luan']})",
                  flush=True)
            return not dung_yen
        b, tong = r["ms_buoc"], r.get("tu_luc_thay_mat_ms")
        x = {"tu_luc_thay_mat_ms": tong, "luot_ms": r["thoi_gian_ms"], "cho_ms": None if tong is None else round(tong - r["thoi_gian_ms"], 1),
             "so_khung": r["so_khung"], "tim_mat_ms": b["tim_mat"], "chong_gia_mao_ms": b["chong_gia_mao"],
             "can_ms": b["can"], "nhan_dang_ms": b["nhan_dang"], "so_vector": len(km["vectors"]),
             "rong_mat_px": km["rong_mat_px"], "p_that_tb": km["chong_gia_mao"]["p_that_tb"],
             "chong_gia_mao": km["chong_gia_mao"]["ket_luan"], "ket_qua": r["ket_qua"]}
        luot.append(x)
        print(f"[Luot {len(luot)}/{so_luot}] thay mat -> vector {x['tu_luc_thay_mat_ms']} ms (cho {x['cho_ms']}, luot {x['luot_ms']}: "
              f"tim mat {x['tim_mat_ms']}, chong gia mao {x['chong_gia_mao_ms']}, can {x['can_ms']}, nhan dang {x['nhan_dang_ms']}) | "
              f"{x['so_khung']} khung | rong mat {x['rong_mat_px']} px | that {x['p_that_tb']}"
              + ("" if dung_yen else " -> buoc ra roi vao lai"), flush=True)
        if len(luot) >= so_luot:
            xong.set()
        return not dung_yen

    worker = GateWorker(reader, zone, settings, None, fd, emb, on_result=on_result, recognizer=recognizer,
                        anti_spoof=anti_spoof)
    cpu = DoCpu(lambda: worker.state.phase if worker.round is None else KIEM_TRA).start()
    worker.start()
    try:
        while not xong.wait(0.5):
            pass
    except KeyboardInterrupt:
        print("Dung som.", flush=True)
    worker.stop()
    cpu.stop()
    return luot, {"so_luot_bo": bo[0], "cpu": tong_hop_cpu(cpu.mau, __import__("os").cpu_count() or 1)}


def _so(v) -> str:
    return "" if v is None else f"{v}".replace(".", ",")


def viet_bao_cao(path: Path, kq: dict) -> None:
    rows = [f"# Đo tốc độ cổng chỉ khuôn mặt ({kq['bat_dau']})", "",
            f"- **Lệnh:** `{kq['lenh']}`",
            f"- **Máy:** {kq['may'].get('cpu')}, {kq['may'].get('so_nhan_logic')} nhân logic, RAM {kq['may'].get('ram_gb', '?')} GB, "
            f"{kq['may'].get('he_dieu_hanh')}",
            f"- **Tham số:** `cong_nhanh` = {kq['cong_nhanh']}; chống giả mạo {'bật' if kq['chong_gia_mao'] else 'tắt'}; "
            f"`face.threads` = {kq['threads']} (ONNX Runtime, OpenVINO), `face.opencv_threads` = {kq['opencv_threads']} (YuNet, SFace)",
            "- Không qua CSDL, không so khớp, không lưu ảnh, không ghi vector.", "",
            f"## 1. Từng bước, đo {kq['buoc']['so_lan']} lần (ms)", "",
            f"Ảnh mặt 112×112: {kq['buoc']['nguon_anh']}.", "",
            "| Bước | Trung bình | Trung vị | Lớn nhất | Nhỏ nhất |", "|---|---|---|---|---|"]
    b = kq["buoc"]
    for ten, v in b["nhan_dang"].items():
        for k, nhan in (("mot_mat", "1 mặt"), ("lo_2_mat", "lô 2 mặt")):
            t = v[k]
            rows.append(f"| Nhận dạng {ten}, {nhan} | {_so(t['tb'])} | {_so(t['trung_vi'])} | {_so(t['lon_nhat'])} | {_so(t['nho_nhat'])} |")
    for k, nhan in (("yunet_khung_day_du", f"YuNet, khung đầy đủ {b.get('khung', '')} (video)"),
                    ("yunet_1280x720", "YuNet, khung đầy đủ 1280x720 (cỡ webcam laptop)"), ("can_1_mat", "Căn 1 mặt (alignCrop)"),
                    ("chong_gia_mao_1_mat", f"Chống giả mạo MiniFASNet ({kq.get('chong_gia_mao_mo_hinh', 'V2')}), 1 mặt")):
        if k in b:
            t = b[k]
            rows.append(f"| {nhan} | {_so(t['tb'])} | {_so(t['trung_vi'])} | {_so(t['lon_nhat'])} | {_so(t['nho_nhat'])} |")
    if not kq["luot"]:
        rows += ["", "Phần lượt thật với camera: chưa chạy (`--chi-do-buoc`)."]
    for ten, d in kq["luot"].items():
        th = d["thong_ke"]
        rows += ["", f"## 2. {ten}: {len(d['luot'])} lượt thật" + (" (ngồi yên, `--dung-yen`)" if kq["dung_yen"] else ""), "",
                 f"Bỏ {d['so_luot_bo']} lượt không có vector (không thấy mặt hoặc chống giả mạo chưa đủ khung).", "",
                 "| Chỉ số (ms) | Số lượt | Trung bình | Nhỏ nhất | Lớn nhất | Trung vị |", "|---|---|---|---|---|---|"]
        for k, nhan in (("tu_luc_thay_mat_ms", "**Từ lúc thấy mặt tới lúc có vector**"), ("cho_ms", "Chờ (đủ khung liên tiếp ở CHO)"),
                        ("luot_ms", "Riêng lượt"), ("tim_mat_ms", "Tìm mặt (cả lượt)"), ("chong_gia_mao_ms", "Chống giả mạo (cả lượt)"),
                        ("can_ms", "Căn"), ("nhan_dang_ms", "Nhận dạng"), ("so_khung", "Số khung xử lý (khung)"),
                        ("rong_mat_px", "Rộng mặt (px)")):
            t = th[k]
            rows.append(f"| {nhan} | {t.get('n', 0)} | {_so(t.get('tb'))} | {_so(t.get('nho_nhat'))} | {_so(t.get('lon_nhat'))} | {_so(t.get('trung_vi'))} |"
                        if t.get("n") else f"| {nhan} | 0 | chưa có | | | |")
        rows += ["", "| Pha | Thời gian đo (giây) | Tiến trình, % cả máy | Tiến trình, % của 1 nhân logic | Cả máy, % |", "|---|---|---|---|---|"]
        for pha, c in d["cpu"].items():
            rows.append(f"| {pha} | {_so(c['giay'])} | {_so(c['tien_trinh_phan_tram_ca_may'])} | {_so(c['tien_trinh_phan_tram_1_nhan'])} | "
                        f"{_so(c['ca_may_phan_tram'])} |")
        rows += ["", "| Lượt | Thấy mặt → vector | Chờ | Lượt | Tìm mặt | Chống giả mạo | Căn | Nhận dạng | Số khung | Rộng mặt | Điểm thật |",
                 "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, x in enumerate(d["luot"], 1):
            rows.append(f"| {i} | {_so(x['tu_luc_thay_mat_ms'])} | {_so(x['cho_ms'])} | {_so(x['luot_ms'])} | {_so(x['tim_mat_ms'])} | "
                        f"{_so(x['chong_gia_mao_ms'])} | {_so(x['can_ms'])} | {_so(x['nhan_dang_ms'])} | {x['so_khung']} | "
                        f"{_so(x['rong_mat_px'])} | {_so(x['p_that_tb'])} |")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Do toc do cong chi khuon mat (khong qua CSDL).")
    parser.add_argument("--recognizer", choices=["sface", "sface_lat", "auraface"], default="sface")
    parser.add_argument("--engine", choices=["onnxruntime", "openvino"], default="onnxruntime", help="Chi dung cho auraface.")
    parser.add_argument("--tat-ca", action="store_true",
                        help="Ca 4 to hop: SFace, SFace + lat ngang, AuraFace + ONNX Runtime, AuraFace + OpenVINO.")
    parser.add_argument("--so-luot", type=int, default=20)
    parser.add_argument("--so-lan-do", type=int, default=50)
    parser.add_argument("--chi-do-buoc", action="store_true", help="Chi do tung buoc, khong mo camera.")
    parser.add_argument("--source", default="0", help="So webcam / URL / file video.")
    parser.add_argument("--gate", default="cong_gia_v1", help="Ten vung trong paths.gates_file.")
    parser.add_argument("--rotate", type=int, default=None)
    parser.add_argument("--dung-yen", action="store_true", help="Ngoi yen: luot sau tu bat dau sau cooldown.")
    parser.add_argument("--khong-chong-gia-mao", action="store_true")
    parser.add_argument("--out", default="docs/bao_cao/ket_qua_goc/do_cong_nhanh")
    args = parser.parse_args()
    quiet_opencv_logs()

    s = copy.deepcopy(load_settings())
    s["gate"]["che_do"] = CHI_KHUON_MAT
    cgm_path = project_path(s["chong_gia_mao"].get("model") or MINIFASNET)
    s["chong_gia_mao"].update(bat=not args.khong_chong_gia_mao and cgm_path.exists(), model=cgm_path)
    to_hop = TO_HOP if args.tat_ca else [(args.recognizer, args.engine if args.recognizer == "auraface" else None)]

    if not args.chi_do_buoc:
        with socket.socket() as so:
            so.settimeout(0.3)
            if so.connect_ex(("127.0.0.1", 8000)) == 0:
                sys.exit("Loi: ung dung web dang chay o cong 8000. Tat .\\web truoc (camera chi cho 1 chuong trinh mo).")
    print("Dang nap YuNet, SFace, chong gia mao...", flush=True)
    fd, emb = face_detector_from_settings(s["face"]), face_embedder_from_settings(s["face"])
    v1se = project_path(s["chong_gia_mao"].get("model_v1se") or MINIFASNET_V1SE)
    anti_spoof = AntiSpoof(cgm_path, ty_le_cat=s["chong_gia_mao"]["ty_le_cat"], threads=s["face"]["threads"],
                           model_phu=v1se if v1se.exists() else None,
                           ty_le_cat_phu=s["chong_gia_mao"].get("ty_le_cat_v1se", 4.0)) \
        if s["chong_gia_mao"]["bat"] else None
    bat_dau = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    kq = {"bat_dau": bat_dau, "lenh": "python " + " ".join(an_nguon(a) for a in sys.argv), "may": thong_tin_may(),
          "cong_nhanh": s["cong_nhanh"], "chong_gia_mao": anti_spoof is not None, "threads": s["face"]["threads"],
          "chong_gia_mao_mo_hinh": "V2 + V1SE" if anti_spoof is not None and anti_spoof.so_mo_hinh == 2 else "V2",
          "opencv_threads": s["face"]["opencv_threads"], "dung_yen": args.dung_yen,
          "buoc": do_tung_buoc(s, fd, emb, to_hop, anti_spoof, args.so_lan_do), "luot": {}}

    if not args.chi_do_buoc:
        gate = load_gate(s["paths"]["gates_file"], args.gate)
        rotate = args.rotate if args.rotate is not None else gate.get("rotate", 0)
        try:
            reader = CameraReader(args.source, {**s["camera"], "rotate": rotate}).start()
        except CameraError as e:
            sys.exit(f"Loi: khong mo duoc camera: {an_nguon(e)}")
        try:
            for rec, engine in to_hop:
                ten = ten_to_hop(rec, engine)
                print(f"\n=== {ten}: dang nap...", flush=True)
                r = tao_nhan_dang(s, emb, rec, engine)
                print(f"=== {ten}: bat dau {args.so_luot} luot "
                      + ("(ngoi yen truoc camera)" if args.dung_yen else "(moi luot buoc ra roi vao lai)"), flush=True)
                luot, them = chay_luot(reader, gate["zone"], s, fd, emb, r, anti_spoof, args.so_luot, args.dung_yen)
                kq["luot"][ten] = {"luot": luot, **them, "thong_ke": {k: thong_ke([x[k] for x in luot]) for k in (
                    "tu_luc_thay_mat_ms", "cho_ms", "luot_ms", "tim_mat_ms", "chong_gia_mao_ms", "can_ms", "nhan_dang_ms",
                    "so_khung", "rong_mat_px")}}
                print(f"=== {ten}: thay mat -> vector {kq['luot'][ten]['thong_ke']['tu_luc_thay_mat_ms']}", flush=True)
                del r
        finally:
            reader.stop()

    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d_%H%M%S')}_do_cong_nhanh"
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    viet_bao_cao(stem.with_suffix(".md"), kq)
    print(f"Xong. Ket qua: {stem.with_suffix('.md')}")


if __name__ == "__main__":
    main()
