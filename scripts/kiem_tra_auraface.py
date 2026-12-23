"""Kiem chung tien xu ly cua AuraFace (PROMPT DA1 B.1): thu tu kenh RGB / BGR, chuan hoa (x - 127.5) / 127.5 hay giu
0..255. Cach dung = cach cho CUNG NGUOI diem cao, KHAC NGUOI diem thap, tach nhau ro nhat.

Hai bo du lieu (khong luu anh, khong luu vector; bao cao chi co so lieu):
  1. Anh mau 112x112 da luu cua cong nhan (paths.face_samples/<worker_id>/*.jpg; anh da can bang alignCrop luc dang ky).
     Nhan = worker_id. Cap cung nguoi: 2 mau cua cung 1 cong nhan.
  2. Anh cat tu video cong_gia_v1 (demo.videos_dir), nhan nguoi A / B lay tu cot `nguoi` cua demo.answers. Moi video lay
     --so-khung khung deu nhau trong khoang 20%-80% do dai, YuNet tren khung day du, mat rong nhat (rong >= face.min_face_px),
     can bang FaceEmbedder.align. Cap cung nguoi CHI lay 2 anh o 2 video KHAC nhau (2 khung cung 1 video gan nhu giong het).
Hai bo tinh rieng (khong biet nguoi A / B la cong nhan nao).

Them (theo yeu cau sau C.5): bang gon d' cua du 4 cach tien xu ly; so cach can mat tren bo video (anh mau da luu la anh
da can san luc dang ky nen khong can lai duoc): alignCrop (cong dang dung) va mau 5 diem ArcFace tu viet bang
cv2.estimateAffinePartial2D (LMEDS, RANSAC mac dinh) - src/face/can_mat.py; kiem tra alignCrop co trung nghiem binh
phuong nho nhat Umeyama (cach cua InsightFace / UniFace) khong, bang chenh lech diem anh. Danh gia lon: danh_gia_lfw.py.

Them sau quyet dinh C.5 (23/12/2026): SFace lat ngang (lat ca hai phia; lat MOT phia = chi anh o cong lat, mau giu
nguyen, nhu face.lat_ngang_cong) va thoi gian tang them; w600k_r50 cua InsightFace buffalo_l (giay phep phi
thuong mai; tu 23/12/2026 la bo nhan dang mac dinh cua do an; co tep weights/face/buffalo_l/w600k_r50.onnx moi chay).

Chi so moi bo: so cap, trung binh / nho nhat diem cung nguoi, trung binh / lon nhat diem khac nguoi, khoang ho
(nho nhat cung nguoi - lon nhat khac nguoi, duong = tach hoan toan), d' = (tb cung - tb khac) / sqrt((phuong sai cung +
phuong sai khac) / 2), AUC. Chon: (1) chuan hoa hay khong theo d' trung binh 2 bo; (2) thu tu kenh theo d', nhung neu
RGB va BGR chenh d' duoi 10% thi coi la khong phan biet duoc va giu RGB nhu cai dat tham chieu (InsightFace, UniFace).
SFace chay cung du lieu de doi chieu.

Chay:  .venv\\Scripts\\python.exe scripts\\kiem_tra_auraface.py
       .venv\\Scripts\\python.exe scripts\\kiem_tra_auraface.py --engine openvino --so-khung 4
Ket qua: docs/bao_cao/ket_qua_goc/kiem_tra_auraface_<ngay>.md
"""
import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.config import ROOT, load_settings, project_path
from src.face.can_mat import can_5_diem
from src.face.face_detector import face_detector_from_settings
from src.face.face_embedder import face_embedder_from_settings
from src.face.recognizers.auraface import AuraFaceRecognizer
from src.face.recognizers.lat_ngang import LatNgang
from src.face.recognizers.sface import SFaceRecognizer
from mo_hinh_danh_gia import co_w600k, tao_w600k

CACH = [("rgb", True), ("bgr", True), ("rgb", False), ("bgr", False)]
NGUONG_TUONG_DUONG = 0.10  # hai cach kenh chenh d' duoi 10% -> coi la nhu nhau (xem main)
CACH_CAN = ["alignCrop", "lmeds", "ransac"]
TEN_CAN = {"alignCrop": "alignCrop (OpenCV, cổng đang dùng)", "lmeds": "estimateAffinePartial2D, LMEDS",
           "ransac": "estimateAffinePartial2D, RANSAC (mặc định)", "umeyama": "Umeyama (bình phương nhỏ nhất, như InsightFace / UniFace)"}


def doc_anh_mau(folder: Path) -> tuple[list[np.ndarray], list[str]]:
    """Anh mat 112x112 da luu, moi cong nhan 1 thu muc. Bo ban chep "<ten>__<phien ban>.jpg" (tao lai vector cho mo
    hinh khac, app/services/tao_lai_mau.py): cung anh goc, de lai thi thanh cap trung nhau, d' cao gia."""
    anh, nhan = [], []
    for d in sorted((p for p in folder.iterdir() if p.is_dir()), key=lambda p: p.name) if folder.is_dir() else []:
        files = sorted(f for f in d.glob("*.jpg") if "__" not in f.stem)
        if len(files) < 2:
            continue
        for f in files:
            img = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
            if img is not None and img.shape == (112, 112, 3):
                anh.append(img)
                nhan.append(f"mau_{d.name}")
    return anh, nhan


def doc_nhan_video(answers: Path) -> dict[str, str]:
    if not answers.exists():
        return {}
    with open(answers, encoding="utf-8-sig", newline="") as f:
        return {r["ten_file"]: r["nguoi"].strip() for r in csv.DictReader(f) if (r.get("nguoi") or "").strip()}


def cat_tu_video(videos: Path, nhan_video: dict[str, str], fd, emb, min_px: float, so_khung: int):
    """({cach_can: [anh 112x112]}, nhan, nguon, {cach: [chenh lech diem anh TB so voi alignCrop]})."""
    anh, nhan, nguon = {c: [] for c in CACH_CAN}, [], []
    lech = {c: [] for c in ("umeyama", "lmeds", "ransac")}
    for ten, nguoi in sorted(nhan_video.items()):
        cap = cv2.VideoCapture(str(videos / ten))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for idx in np.linspace(0.2 * n, 0.8 * n, so_khung).astype(int) if n > 0 else []:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if not ok:
                continue
            rows = fd.detect(frame).rows
            rows = rows[rows[:, 2] >= min_px] if len(rows) else rows
            if not len(rows):
                continue
            row = rows[int(np.argmax(rows[:, 2]))]
            goc = emb.align(frame, row)
            anh["alignCrop"].append(goc)
            for c in lech:
                a = can_5_diem(frame, row, c)
                lech[c].append(float(np.abs(a.astype(np.int16) - goc).mean()))
                if c in anh:
                    anh[c].append(a)
            nhan.append(nguoi)
            nguon.append(ten)
        cap.release()
    return anh, nhan, nguon, lech


def chi_so(vecs: np.ndarray, nhan: list[str], nguon: list[str] | None = None, s: np.ndarray | None = None) -> dict:
    """s: ma tran diem tinh san (vd lat mot phia); None = vecs @ vecs.T."""
    s = vecs @ vecs.T if s is None else s
    nhan, iu = np.asarray(nhan), np.triu_indices(len(vecs), 1)
    cung = nhan[iu[0]] == nhan[iu[1]]
    if nguon is not None:  # bo cap cung video
        khac_video = np.asarray(nguon)[iu[0]] != np.asarray(nguon)[iu[1]]
        cung_ok, khac = cung & khac_video, ~cung
    else:
        cung_ok, khac = cung, ~cung
    a, b = s[iu][cung_ok], s[iu][khac]
    if not len(a) or not len(b):
        return {"n_cung": len(a), "n_khac": len(b)}
    d = (a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)
    auc = float((a[:, None] > b[None, :]).mean() + 0.5 * (a[:, None] == b[None, :]).mean())
    return {"n_cung": int(len(a)), "n_khac": int(len(b)), "tb_cung": float(a.mean()), "min_cung": float(a.min()),
            "tb_khac": float(b.mean()), "max_khac": float(b.max()), "khoang_ho": float(a.min() - b.max()),
            "d": float(d), "auc": auc}


def do_ms(fn, so_lan: int = 50) -> dict:
    for _ in range(3):
        fn()
    ms = []
    for _ in range(so_lan):
        t0 = time.perf_counter()
        fn()
        ms.append((time.perf_counter() - t0) * 1000)
    return {"n": so_lan, "tb": float(np.mean(ms)), "trung_vi": float(np.median(ms))}


def dong(ten: str, bo: str, c: dict) -> str:
    if "d" not in c:
        return f"| {ten} | {bo} | {c['n_cung']} / {c['n_khac']} | thiếu dữ liệu | | | | | | |"
    f = lambda v: f"{v:.3f}".replace(".", ",")
    return (f"| {ten} | {bo} | {c['n_cung']} / {c['n_khac']} | {f(c['tb_cung'])} | {f(c['min_cung'])} | {f(c['tb_khac'])} | "
            f"{f(c['max_khac'])} | {f(c['khoang_ho'])} | {f(c['d'])} | {f(c['auc'])} |")


def main():
    parser = argparse.ArgumentParser(description="Kiem chung tien xu ly AuraFace (kenh mau, chuan hoa).")
    parser.add_argument("--engine", default="onnxruntime", choices=["onnxruntime", "openvino"])
    parser.add_argument("--so-khung", type=int, default=3, help="So khung lay moi video cong_gia_v1.")
    parser.add_argument("--model", default=None, help="Tep AuraFace; bo trong = weights/face/auraface/glintr100.onnx")
    parser.add_argument("--out", default="docs/bao_cao/ket_qua_goc")
    args = parser.parse_args()

    s = load_settings()
    face = s["face"]
    model = project_path(args.model or face.get("auraface_model") or "weights/face/auraface/glintr100.onnx")
    fd, emb = face_detector_from_settings(face), face_embedder_from_settings(face)

    bo = {}
    anh, nhan = doc_anh_mau(s["paths"]["face_samples"])
    bo["Ảnh mẫu đã lưu"] = (anh, nhan, None)
    nhan_video = doc_nhan_video(project_path(s["demo"]["answers"]))
    va_can, vn, vs, lech = cat_tu_video(project_path(s["demo"]["videos_dir"]), nhan_video, fd, emb, face["min_face_px"],
                                        args.so_khung)
    va = va_can["alignCrop"]
    bo["Video cong_gia_v1"] = (va, vn, vs)
    for ten, (a, n, _) in bo.items():
        print(f"{ten}: {len(a)} anh, {len(set(n))} nguoi", flush=True)

    ket_qua = {}
    ung_vien = [("SFace (đối chiếu)", SFaceRecognizer(emb))]
    for kenh, ch in CACH:
        ten = f"AuraFace {kenh.upper()}, {'(x−127,5)/127,5' if ch else '0..255'}"
        ung_vien.append((ten, AuraFaceRecognizer(model, args.engine, face.get("threads", 4), kenh=kenh, chuan_hoa=ch)))
    for ten, rec in ung_vien:
        for ten_bo, (a, n, src) in bo.items():
            t = time.perf_counter()
            v = rec.embed(a) if a else np.zeros((0, rec.dim), np.float32)
            ket_qua[(ten, ten_bo)] = chi_so(v, n, src) if len(a) > 1 else {"n_cung": 0, "n_khac": 0}
            print(f"{ten:32s} {ten_bo:20s} {ket_qua[(ten, ten_bo)]}  ({(time.perf_counter() - t):.1f} s)", flush=True)

    def tb(ten, khoa):
        vs = [ket_qua[(ten, b)].get(khoa) for b in bo]
        return float(np.mean(vs)) if all(v is not None for v in vs) else float("-inf")
    aura = {CACH[i]: t for i, (t, _) in enumerate(ung_vien[1:])}
    # Buoc 1: chuan hoa hay khong = cach co d' trung binh lon nhat quyet dinh.
    kenh, ch = max(aura, key=lambda k: tb(aura[k], "d"))
    # Buoc 2: thu tu kenh trong cung cach chuan hoa. Chenh d' < NGUONG_TUONG_DUONG (ti le) -> coi nhu khong phan biet
    # duoc tren du lieu nay, giu thu tu kenh cua cai dat tham chieu (InsightFace ArcFaceONNX, UniFace: swapRB=True -> RGB).
    rgb, bgr = aura[("rgb", ch)], aura[("bgr", ch)]
    chenh = abs(tb(rgb, "d") - tb(bgr, "d")) / max(tb(rgb, "d"), tb(bgr, "d"))
    tuong_duong = chenh < NGUONG_TUONG_DUONG
    if tuong_duong:
        kenh = "rgb"
    tot = aura[(kenh, ch)]
    # So cach can mat tren bo video: SFace va AuraFace (cach tien xu ly da chon).
    rec_theo_ten = dict(ung_vien)
    so_can = {}
    for ten in ("SFace (đối chiếu)", tot):
        for c in CACH_CAN:
            so_can[(ten, c)] = chi_so(rec_theo_ten[ten].embed(va_can[c]), vn, vs) if len(va_can[c]) > 1 else {"n_cung": 0, "n_khac": 0}
            print(f"can {c:9s} {ten:32s} {so_can[(ten, c)]}", flush=True)
    # Them sau C.5: SFace lat ngang (hai phia, mot phia) va w600k_r50 (chi danh gia).
    sface = rec_theo_ten["SFace (đối chiếu)"]
    lat = LatNgang(sface)
    them = {}
    for ten_bo, (a, n, src) in bo.items():
        if len(a) < 2:
            continue
        p, f = sface.embed(a), lat.embed(a)
        them[("SFace, lật hai phía", ten_bo)] = chi_so(f, n, src)
        them[("SFace, lật một phía (chỉ ảnh ở cổng)", ten_bo)] = chi_so(p, n, src, s=(f @ p.T + p @ f.T) / 2)
    if co_w600k():
        for ch_w, nhan_w in ((True, "(x−127,5)/127,5"), (False, "0..255")):
            w = tao_w600k(args.engine, face.get("threads", 4), chuan_hoa=ch_w)
            for ten_bo, (a, n, src) in bo.items():
                if len(a) > 1:
                    them[(f"w600k_r50 RGB, {nhan_w} (chỉ đánh giá)", ten_bo)] = chi_so(w.embed(a), n, src)
            del w
    for k, v in them.items():
        print(f"{k[0]:40s} {k[1]:20s} d'={v.get('d')}", flush=True)
    mau = (anh or va)[:1]
    ms_sface, ms_lat = do_ms(lambda: sface.embed(mau)), do_ms(lambda: lat.embed(mau))

    f2 = lambda v: f"{v:.2f}".replace(".", ",")
    f3 = lambda v: f"{v:.3f}".replace(".", ",")
    f1 = lambda v: f"{v:.1f}".replace(".", ",")

    now = datetime.now()
    rows = [
        f"# Kiểm chứng tiền xử lý AuraFace ({now:%d/%m/%Y %H:%M})", "",
        f"- Lệnh: `python scripts\\kiem_tra_auraface.py --engine {args.engine} --so-khung {args.so_khung}`",
        f"- Mô hình: `{Path(model).relative_to(ROOT).as_posix() if Path(model).is_relative_to(ROOT) else Path(model).name}`, "
        f"chạy bằng {args.engine}. Ảnh căn 112×112 bằng `FaceEmbedder.align` (alignCrop của OpenCV, 5 điểm mốc YuNet), "
        "trừ mục \"Cách căn mặt\".",
        f"- Ảnh mẫu đã lưu: {len(anh)} ảnh của {len(set(nhan))} công nhân (mỗi người 5–8 mẫu, chụp bằng camera cổng).",
        f"- Video `cong_gia_v1`: {len(va)} ảnh cắt từ {len(set(vs))} video, {len(set(vn))} người (A, B theo cột `nguoi` của "
        f"tệp đáp án), {args.so_khung} khung mỗi video. Cặp cùng người chỉ lấy hai ảnh ở **hai video khác nhau**.",
        "- Không lưu ảnh, không lưu vector; bảng chỉ có số liệu.", "",
        "| Cách | Bộ dữ liệu | Cặp cùng / khác người | TB cùng | Nhỏ nhất cùng | TB khác | Lớn nhất khác | Khoảng hở | d' | AUC |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for ten, _ in ung_vien:
        for ten_bo in bo:
            rows.append(dong(ten, ten_bo, ket_qua[(ten, ten_bo)]))
    rows += ["", "Cách đọc: điểm là cosine giữa hai vector (−1..1). Khoảng hở > 0 nghĩa là mọi cặp cùng người đều cao hơn "
             "mọi cặp khác người. d' càng lớn thì hai nhóm điểm càng tách xa nhau.", "",
             "## Bảng gọn: d' theo cách tiền xử lý (căn bằng alignCrop)", "",
             "| Cách | " + " | ".join(f"d' {b}" for b in bo) + " | d' trung bình | AUC trung bình |",
             "|---|" + "---|" * (len(bo) + 2)]
    for ten, _ in ung_vien:
        rows.append(f"| {ten} | " + " | ".join(f2(ket_qua[(ten, b)]['d']) if 'd' in ket_qua[(ten, b)] else 'thiếu' for b in bo)
                    + f" | {f2(tb(ten, 'd'))} | {f3(tb(ten, 'auc'))} |")
    rows += ["", f"## Cách căn mặt (bộ video cong_gia_v1, {len(va)} ảnh)", "",
             "Ảnh mẫu đã lưu là ảnh đã căn sẵn lúc đăng ký (alignCrop) nên không căn lại được; so cách căn chỉ trên bộ video. "
             "Mẫu đích: 5 điểm chuẩn ArcFace 112×112 (`src/face/can_mat.py`, cùng bộ số với InsightFace, UniFace và alignCrop).", "",
             "| Cách căn | Lệch điểm ảnh so với alignCrop: TB / ảnh lệch nhất (mức sáng 0..255) |", "|---|---|"]
    for c, v in lech.items():
        rows.append(f"| {TEN_CAN[c]} | {f3(float(np.mean(v)))} / {f3(float(np.max(v)))} |" if v else f"| {TEN_CAN[c]} | không có ảnh |")
    rows += ["", "| Mô hình | Cách căn | Cặp cùng / khác người | TB cùng | Nhỏ nhất cùng | TB khác | Lớn nhất khác | Khoảng hở | d' | AUC |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for (ten, c), v in so_can.items():
        rows.append(dong(ten, TEN_CAN[c], v))
    ten_them = list(dict.fromkeys(k[0] for k in them))
    rows += ["", "## Thêm sau quyết định C.5: SFace lật ngang, w600k_r50", "",
             "Lật hai phía: cả hai ảnh của cặp đều lật (vector = chuẩn hoá(v(ảnh) + v(ảnh lật))). Lật một phía: chỉ ảnh ở cổng "
             "lật, mẫu đã đăng ký giữ vector cũ (`face.lat_ngang_cong`); điểm của cặp = trung bình hai chiều. w600k_r50 "
             "(InsightFace buffalo_l): giấy phép phi thương mại; đồ án dùng cho mục đích học tập.", "",
             "| Cách | " + " | ".join(f"d' {b}" for b in bo) + " | d' trung bình | AUC trung bình |", "|---|" + "---|" * (len(bo) + 2)]
    for ten in ["SFace (đối chiếu)"] + ten_them:
        src = ket_qua if ten == "SFace (đối chiếu)" else them
        ds = [src.get((ten, b), {}).get("d") for b in bo]
        au = [src.get((ten, b), {}).get("auc") for b in bo]
        ok = all(v is not None for v in ds)
        rows.append(f"| {ten} | " + " | ".join(f2(v) if v is not None else "thiếu" for v in ds)
                    + (f" | {f2(float(np.mean(ds)))} | {f3(float(np.mean(au)))} |" if ok else " | | |"))
    rows += ["", f"Thời gian nhận dạng 1 mặt, đo {ms_sface['n']} lần: SFace {f1(ms_sface['tb'])} ms (trung vị "
             f"{f1(ms_sface['trung_vi'])}), SFace lật ngang {f1(ms_lat['tb'])} ms (trung vị {f1(ms_lat['trung_vi'])}): "
             f"tăng {f1(ms_lat['tb'] - ms_sface['tb'])} ms mỗi mặt."]
    rows += ["",
             "## Kết luận", "",
             f"1. **Chuẩn hoá:** {'(x−127,5)/127,5' if ch else 'giữ 0..255'}. d' trung bình hai bộ: có chuẩn hoá "
             f"{f2(max(tb(aura[(k, True)], 'd') for k in ('rgb', 'bgr')))}, không chuẩn hoá "
             f"{f2(max(tb(aura[(k, False)], 'd') for k in ('rgb', 'bgr')))}.",
             f"2. **Thứ tự kênh:** d' trung bình RGB {f2(tb(rgb, 'd'))}, BGR {f2(tb(bgr, 'd'))} (chênh {f1(100 * chenh)} %); "
             f"điểm khác người lớn nhất (trung bình hai bộ) RGB {f3(tb(rgb, 'max_khac'))}, BGR {f3(tb(bgr, 'max_khac'))}; "
             f"điểm khác người trung bình RGB {f3(tb(rgb, 'tb_khac'))}, BGR {f3(tb(bgr, 'tb_khac'))}. "
             + (f"Chênh d' dưới {NGUONG_TUONG_DUONG:.0%}: dữ liệu này **không phân biệt rõ** hai cách, nên giữ RGB như cài "
                "đặt tham chiếu (InsightFace `ArcFaceONNX` và UniFace đều đổi BGR sang RGB, `swapRB=True`)."
                if tuong_duong else f"Chọn {kenh.upper()} vì d' lớn hơn rõ."),
             f"3. **Chọn:** {tot}. Trong code: `KENH = \"{kenh}\"`, `CHUAN_HOA = {ch}` ở `src/face/recognizers/auraface.py`.",
             f"4. **So với SFace trên cùng dữ liệu:** d' trung bình SFace {f2(tb('SFace (đối chiếu)', 'd'))}, AuraFace "
             f"(cách đã chọn) {f2(tb(tot, 'd'))}; AUC SFace {f3(tb('SFace (đối chiếu)', 'auc'))}, AuraFace {f3(tb(tot, 'auc'))}. "
             "Đây chỉ là bộ dữ liệu nhỏ dùng để kiểm chứng tiền xử lý; đánh giá nhận dạng chính thức ở DA8.",
             "5. **Căn mặt:** " + (f"alignCrop lệch cách Umeyama trung bình {f3(float(np.mean(lech['umeyama'])))} mức sáng (ảnh "
             f"lệch nhất {f3(float(np.max(lech['umeyama'])))}): alignCrop chính là nghiệm bình phương nhỏ nhất theo mẫu 5 điểm "
             "ArcFace, giống InsightFace / UniFace. " if lech["umeyama"] else "")
             + "d' trên bộ video: " + "; ".join(
                 f"{'SFace' if ten.startswith('SFace') else 'AuraFace'} " + ", ".join(
                     f"{ {'alignCrop': 'alignCrop', 'lmeds': 'LMEDS', 'ransac': 'RANSAC'}[c]} "
                     f"{f2(so_can[(ten, c)]['d']) if 'd' in so_can[(ten, c)] else 'thiếu'}" for c in CACH_CAN)
                 for ten in ("SFace (đối chiếu)", tot))
             + ". Đánh giá trên tập lớn (LFW, 6.000 cặp): `scripts/danh_gia_lfw.py`, kết quả ở `docs/bao_cao/ket_qua_goc/lfw/`."]
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"kiem_tra_auraface_{now:%Y%m%d}.md"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"Chon: {kenh} chuan_hoa={ch}. Ket qua: {path}")


if __name__ == "__main__":
    main()
