"""Do w600k_r50 (InsightFace buffalo_l, CHI danh gia) tren du lieu du an: d' va ms moi mat, ONNX Runtime va OpenVINO,
co lat va khong lat ngang (quyet dinh duyet DA1, 23/12/2026; bo sung bao cao C.5 muc 9). Khong dua vao ung dung:
giay phep phi thuong mai, face.recognizer khong chon duoc w600k_r50.

Du lieu giong scripts/kiem_tra_auraface.py (dung lai ham doc du lieu va chi so cua script do):
  - Anh mau da luu: anh mat 112x112 cua cong nhan (paths.face_samples);
  - Video cong_gia_v1: --so-khung khung moi video, cat mat bang YuNet + alignCrop; cap cung nguoi chi lay 2 video khac nhau.
Cach lat:
  - khong lat;
  - lat hai phia: ca hai anh cua cap deu = chuan hoa(v(anh) + v(anh lat));
  - lat mot phia: nhu o cong (face.lat_ngang_cong): anh o cong lat, mau da dang ky giu vector cu; diem cap = trung binh
    hai chieu.
Thoi gian: 1 mat, do --so-lan lan (bo 3 lan dau), cung tien trinh voi SFace de so (may ban thi ca hai cung cham).
Khong luu anh, khong luu vector; tep ket qua chi co so.

Chay:  .venv\\Scripts\\python.exe scripts\\do_w600k.py
Ket qua: docs/bao_cao/ket_qua_goc/do_w600k_<ngay>.md va .json
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import load_settings, project_path  # noqa: E402
from src.face.face_detector import face_detector_from_settings, quiet_opencv_logs  # noqa: E402
from src.face.face_embedder import face_embedder_from_settings  # noqa: E402
from src.face.recognizers.lat_ngang import LatNgang  # noqa: E402
from src.face.recognizers.sface import SFaceRecognizer  # noqa: E402
from kiem_tra_auraface import cat_tu_video, chi_so, do_ms, doc_anh_mau, doc_nhan_video  # noqa: E402
from do_truc_tiep import thong_tin_may  # noqa: E402
from mo_hinh_danh_gia import GIAY_PHEP, W600K, co_w600k, tao_w600k  # noqa: E402

ENGINES = ["onnxruntime", "openvino"]
CACH_LAT = ["không lật", "lật hai phía", "lật một phía (như ở cổng)"]


def ba_cach(rec, anh: list[np.ndarray], nhan: list[str], nguon) -> dict:
    """d' (va chi so khac) cho 3 cach lat tren 1 bo anh."""
    p = rec.embed(anh)
    f = LatNgang(rec).embed(anh)
    return {"không lật": chi_so(p, nhan, nguon), "lật hai phía": chi_so(f, nhan, nguon),
            "lật một phía (như ở cổng)": chi_so(p, nhan, nguon, s=(f @ p.T + p @ f.T) / 2)}


def main():
    parser = argparse.ArgumentParser(description="Do w600k_r50 tren du lieu du an (chi danh gia).")
    parser.add_argument("--so-khung", type=int, default=3, help="So khung lay moi video cong_gia_v1.")
    parser.add_argument("--so-lan", type=int, default=50, help="So lan do thoi gian moi cach.")
    parser.add_argument("--out", default="docs/bao_cao/ket_qua_goc")
    args = parser.parse_args()
    if not co_w600k():
        sys.exit(f"Chua co {W600K}. Chay: .venv\\Scripts\\python.exe scripts\\download_face_models.py --buffalo-l")
    quiet_opencv_logs()

    s = load_settings()
    face = s["face"]
    threads = face.get("threads", 4)
    fd, emb = face_detector_from_settings(face), face_embedder_from_settings(face)
    anh, nhan = doc_anh_mau(s["paths"]["face_samples"])
    va_can, vn, vs, _ = cat_tu_video(project_path(s["demo"]["videos_dir"]), doc_nhan_video(project_path(s["demo"]["answers"])),
                                     fd, emb, face["min_face_px"], args.so_khung)
    bo = {"Ảnh mẫu đã lưu": (anh, nhan, None), "Video cong_gia_v1": (va_can["alignCrop"], vn, vs)}
    for ten, (a, n, _) in bo.items():
        print(f"{ten}: {len(a)} anh, {len(set(n))} nguoi", flush=True)
    mau = (anh or va_can["alignCrop"])[:1]

    sface = SFaceRecognizer(emb)
    ket_qua = {"SFace (đối chiếu, OpenCV)": {b: ba_cach(sface, a, n, src) for b, (a, n, src) in bo.items()}}
    ms = {"SFace (đối chiếu, OpenCV)": {"không lật": do_ms(lambda: sface.embed(mau), args.so_lan),
                                        "có lật": do_ms(lambda: LatNgang(sface).embed(mau), args.so_lan)}}
    vec_engine = {}
    for engine in ENGINES:
        ten = f"w600k_r50 + {'ONNX Runtime' if engine == 'onnxruntime' else 'OpenVINO'}"
        w = tao_w600k(engine, threads)
        ket_qua[ten] = {b: ba_cach(w, a, n, src) for b, (a, n, src) in bo.items()}
        ms[ten] = {"không lật": do_ms(lambda: w.embed(mau), args.so_lan),
                   "có lật": do_ms(lambda: LatNgang(w).embed(mau), args.so_lan)}
        vec_engine[engine] = w.embed(va_can["alignCrop"][:20] or anh[:20])
        print(ten, {b: {c: round(v[c].get("d", float("nan")), 3) for c in CACH_LAT} for b, v in ket_qua[ten].items()},
              {k: round(v["tb"], 1) for k, v in ms[ten].items()}, flush=True)
        del w
    cos_engine = float(np.mean(np.sum(vec_engine["onnxruntime"] * vec_engine["openvino"], axis=1)))

    now, may = datetime.now(), thong_tin_may()
    out = project_path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"do_w600k_{now:%Y%m%d}"
    f2 = lambda v: f"{v:.2f}".replace(".", ",")
    f1 = lambda v: f"{v:.1f}".replace(".", ",")

    def d_tb(ten, cach):
        ds = [ket_qua[ten][b][cach].get("d") for b in bo]
        return float(np.mean(ds)) if all(d is not None for d in ds) else None

    rows = [f"# w600k_r50 trên dữ liệu dự án: d' và thời gian ({now:%d/%m/%Y %H:%M})", "",
            "- Lệnh: `python scripts\\do_w600k.py" + (f" --so-khung {args.so_khung}" if args.so_khung != 3 else "") + "`",
            f"- Máy: {may['cpu']}, {may['so_nhan_logic']} nhân logic, RAM {may.get('ram_gb', '?')} GB, "
            f"{may['he_dieu_hanh']}; `face.threads` = {threads}.",
            f"- {GIAY_PHEP}. **Không đưa vào ứng dụng** (`face.recognizer` chỉ nhận `sface` hoặc `auraface`).",
            f"- Dữ liệu: ảnh mẫu đã lưu {len(anh)} ảnh của {len(set(nhan))} công nhân; video `cong_gia_v1` "
            f"{len(va_can['alignCrop'])} ảnh cắt ({args.so_khung} khung mỗi video), {len(set(vn))} người. Cặp cùng người "
            "của bộ video chỉ lấy hai video khác nhau. Không lưu ảnh, không lưu vector.",
            "- Tiền xử lý w600k_r50: RGB, (x−127,5)/127,5 (đã kiểm chứng: LFW 99,85 %, công bố 99,83 %).",
            "- Lật một phía: ảnh ở cổng = chuẩn hoá(v(ảnh) + v(ảnh lật)), mẫu đăng ký giữ vector không lật (như "
            "`face.lat_ngang_cong`).", "",
            "## d' (càng lớn càng tách cùng người / khác người)", "",
            "| Mô hình | Cách lật | d' ảnh mẫu | d' video | d' trung bình | AUC trung bình |", "|---|---|---|---|---|---|"]
    for ten in ket_qua:
        for cach in CACH_LAT:
            c = [ket_qua[ten][b][cach] for b in bo]
            if not all("d" in x for x in c):
                rows.append(f"| {ten} | {cach} | thiếu dữ liệu | | | |")
                continue
            rows.append(f"| {ten} | {cach} | {f2(c[0]['d'])} | {f2(c[1]['d'])} | **{f2(d_tb(ten, cach))}** | "
                        f"{np.mean([x['auc'] for x in c]):.3f} |".replace(".", ","))
    cos_txt = f"{cos_engine:.5f}".replace(".", ",")
    rows += ["", f"Vector của cùng một ảnh từ ONNX Runtime và OpenVINO: cosine trung bình {cos_txt} (20 ảnh).", "",
             f"## Thời gian nhận dạng 1 mặt (ms, đo {args.so_lan} lần, cùng một tiến trình)", "",
             "| Mô hình | Không lật: TB | Không lật: trung vị | Có lật: TB | Có lật: trung vị | Lật tốn thêm |",
             "|---|---|---|---|---|---|"]
    for ten, m in ms.items():
        rows.append(f"| {ten} | {f1(m['không lật']['tb'])} | {f1(m['không lật']['trung_vi'])} | {f1(m['có lật']['tb'])} | "
                    f"{f1(m['có lật']['trung_vi'])} | +{f1(m['có lật']['tb'] - m['không lật']['tb'])} |")
    sf = ms["SFace (đối chiếu, OpenCV)"]["không lật"]["tb"]
    rows += ["", "So với SFace không lật (cùng lần đo): " + "; ".join(
        f"{ten} không lật gấp {f1(m['không lật']['tb'] / sf)} lần, có lật gấp {f1(m['có lật']['tb'] / sf)} lần"
        for ten, m in ms.items() if not ten.startswith("SFace")) + "."]
    stem.with_suffix(".md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    stem.with_suffix(".json").write_text(json.dumps(
        {"thoi_diem": now.isoformat(timespec="seconds"), "may": may, "so_khung": args.so_khung, "so_lan": args.so_lan,
         "chi_so": ket_qua, "ms": ms, "cos_giua_engine": cos_engine}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Da ghi {stem.with_suffix('.md')}")


if __name__ == "__main__":
    main()
