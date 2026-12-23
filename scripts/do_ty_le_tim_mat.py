"""Do toi uu "tim mat tren khung thu nho" (cong_nhanh.ty_le_tim_mat, DA1 23/12/2026) tren du lieu du an.

Cung cac khung cat tu video cong_gia_v1 (--so-khung khung moi video, tu 20 % den 80 % do dai video), moi ti le
(--ty-le, mac dinh 1 / 0,75 / 0,5):
  1. Tim mat dung y nhu luot o cong: FaceDetector.detect(khung, long_side=canh_dai_theo_ty_le(...)) -> khung mat va 5 diem
     moc nhan lai ve khung goc; mat chinh = chon_mat_chinh_khong_yolo (vung cong cong_gia_v1, face.min_face_px theo pixel
     khung GOC); dem mat trong vung (luat nhieu nguoi, face.multi_min_px).
  2. So voi ti le 1 tren cung khung: mat chinh mat di / them ra, lech khung mat va 5 diem moc (px khung goc), lech chieu
     rong mat, so khung bi coi la nhieu nguoi; theo tung video: ket luan NHIEU_NGUOI (ti le khung >= 2 mat trong vung
     >= checkpoint.multi_person_ratio, nhu luot o cong), dap an = ten video bat dau bang "hai_nguoi".
  3. d' tren CUNG tap khung (video co nhan nguoi, moi ti le deu tim thay mat chinh); can mat + nhan dang tren khung GOC
     bang bo nhan dang dang dung (face.recognizer) va SFace:
     a. "nhu o cong": vector luot (lat mot phia neu face.lat_ngang_cong) so voi mau dang ky da luu (anh 112x112, khong
        lat), diem 1 cong nhan = cosine lon nhat voi mau cua nguoi do. Nguoi trong video (nhan chu cai) ung voi cong nhan
        nao: suy ra o ti le 1 bang bo nhan dang dang dung (diem TB cao nhat >= nguong, hon nguoi thu hai >= 0,1); khong
        ro thi bo nhan do. Them ti le luot "nhan dung" theo nguong dang dat (face.nguong.<mo hinh>).
     b. "anh cat voi nhau": cap anh cat tu video (cung nguoi chi lay 2 video khac nhau), khong lat va lat mot phia.
     Khoang tin cay 95 % cua chenh lech d' so voi ti le 1: bootstrap theo video (--bootstrap lan, cap theo cung khung).
     Anh mau dang ky khong qua buoc tim mat o cong nen khong doi.
  4. Thoi gian YuNet moi khung: --khung-thoi-gian khung dau, khung goc cua video va khung phong len 1280x720 (co webcam
     laptop; chi de do thoi gian), --so-lan vong. Moi ti le 1 bo YuNet rieng (giu kich thuoc dau vao), do XEN KE cac ti
     le tren tung khung de may ban / ranh luc nao cung chia deu cho moi ti le.
Khong luu anh, khong luu vector, khong ghi ten. Ghi docs/bao_cao/ket_qua_goc/do_ty_le_tim_mat_<ngay>.md, .json.

Chay:  .venv\\Scripts\\python.exe scripts\\do_ty_le_tim_mat.py
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from src.config import load_settings, project_path  # noqa: E402
from src.face.analyze import chon_mat_chinh_khong_yolo, count_faces_in_zone, zone_x_range  # noqa: E402
from src.face.face_detector import canh_dai_theo_ty_le, face_detector_from_settings, quiet_opencv_logs  # noqa: E402
from src.face.face_embedder import face_embedder_from_settings  # noqa: E402
from src.face.recognizers.factory import nguong_nhan_dang, tao_khong_xet_nguong  # noqa: E402
from src.face.recognizers.lat_ngang import LatNgang  # noqa: E402
from src.face.recognizers.sface import SFaceRecognizer  # noqa: E402
from src.zone.zone import load_gate, zone_to_pixels  # noqa: E402

from do_truc_tiep import thong_tin_may  # noqa: E402
from kiem_tra_auraface import chi_so, doc_anh_mau, doc_nhan_video  # noqa: E402

WEBCAM = (1280, 720)


def doc_khung(videos: Path, so_khung: int) -> list[tuple[str, np.ndarray]]:
    out = []
    for f in sorted(videos.glob("*.mp4")):
        cap = cv2.VideoCapture(str(f))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for idx in np.linspace(0.2 * n, 0.8 * n, so_khung).astype(int) if n > 0 else []:
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
            ok, frame = cap.read()
            if ok:
                out.append((f.name, frame))
        cap.release()
    return out


def tim(fd, frame: np.ndarray, ty_le: float, zone, face_cfg: dict) -> dict:
    h, w = frame.shape[:2]
    zone_px = None if zone is None else zone_to_pixels(zone, w, h)
    rows = fd.detect(frame, long_side=canh_dai_theo_ty_le(frame.shape, ty_le)).rows
    idx = chon_mat_chinh_khong_yolo(rows, zone_x_range(zone_px, w), face_cfg["min_face_px"])
    n_zone = count_faces_in_zone(rows, zone_px, w, face_cfg["multi_min_px"], face_cfg["multi_min_ratio"])
    return {"row": None if idx is None else rows[idx].copy(), "n_zone": int(n_zone), "so_mat": int(len(rows))}


def lech(a: np.ndarray, b: np.ndarray) -> dict:
    """a, b: dong YuNet (toa do khung goc). Lech khung (TB |x, y, w, h|), 5 diem moc (TB khoang cach), rong (ti le)."""
    return {"khung_px": float(np.abs(a[:4] - b[:4]).mean()),
            "diem_moc_px": float(np.linalg.norm(a[4:14].reshape(5, 2) - b[4:14].reshape(5, 2), axis=1).mean()),
            "rong_ty_le": float(abs(a[2] - b[2]) / b[2])}


def d_hai_cach(p: np.ndarray, f: np.ndarray, nhan: list[str], nguon: list[str]) -> dict:
    """p: vector khong lat, f: vector lat ngang (LatNgang) cua cung cac anh."""
    return {"khong_lat": chi_so(p, nhan, nguon), "lat_mot_phia": chi_so(p, nhan, nguon, s=(f @ p.T + p @ f.T) / 2)}


def d_cap_lat(p: np.ndarray, f: np.ndarray, nhan: np.ndarray, nguon: np.ndarray) -> float | None:
    """Chi d' cua cap anh cat (lat mot phia), nhanh hon chi_so (khong tinh AUC): dung cho bootstrap."""
    s = (f @ p.T + p @ f.T) / 2
    iu = np.triu_indices(len(p), 1)
    cung = nhan[iu[0]] == nhan[iu[1]]
    khac_video = nguon[iu[0]] != nguon[iu[1]]
    return d_prime(s[iu][cung & khac_video], s[iu][~cung])


def nhieu_nguoi_theo_video(khung, kq: list[dict], goc: list[dict], ty_le_nhieu: float) -> dict:
    """Ket luan NHIEU_NGUOI moi video (nhu luot o cong) o ti le nay va o ti le 1; dap an theo ten video."""
    theo_video, theo_video_goc = {}, {}
    for (v, _), x, g in zip(khung, kq, goc):
        theo_video.setdefault(v, []).append(x["n_zone"] >= 2)
        theo_video_goc.setdefault(v, []).append(g["n_zone"] >= 2)
    kl = {v: float(np.mean(x)) >= ty_le_nhieu for v, x in theo_video.items()}
    kl_goc = {v: float(np.mean(x)) >= ty_le_nhieu for v, x in theo_video_goc.items()}
    hai = {v for v in kl if v.startswith("hai_nguoi")}
    return {"video_hai_nguoi": len(hai), "video_hai_nguoi_nhan_ra": sum(kl[v] for v in hai),
            "video_mot_nguoi_bi_coi_nhieu": sum(kl[v] for v in kl if v not in hai),
            "video_doi_ket_luan": sorted(v for v in kl if kl[v] != kl_goc[v])}


def d_prime(a: np.ndarray, b: np.ndarray) -> float | None:
    if len(a) < 2 or len(b) < 2:
        return None
    return float((a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2))


def diem_nhu_cong(probe: np.ndarray, gallery: np.ndarray, nhan_mau: np.ndarray) -> tuple[np.ndarray, list[str]]:
    """(so anh, so cong nhan): cosine lon nhat cua moi vector luot voi mau tung cong nhan; danh sach cong nhan."""
    ws = sorted(set(nhan_mau))
    return np.stack([(probe @ gallery[nhan_mau == w].T).max(axis=1) for w in ws], axis=1), ws


def chi_so_nhu_cong(diem: np.ndarray, dung: np.ndarray, nguong: tuple[float, float]) -> dict:
    """diem: (n, so cong nhan); dung: cot cua cong nhan dung moi anh."""
    n = np.arange(len(diem))
    cung = diem[n, dung]
    khac_mask = np.ones_like(diem, bool)
    khac_mask[n, dung] = False
    khac = diem[khac_mask]
    nhi = np.where(khac_mask, diem, -np.inf).max(axis=1)
    nhan_dung = (cung >= nguong[0]) & (cung - nhi >= nguong[1])
    return {"n": int(len(diem)), "d": d_prime(cung, khac), "tb_cung": float(cung.mean()), "min_cung": float(cung.min()),
            "tb_khac": float(khac.mean()), "max_khac": float(khac.max()), "kc_tb": float((cung - nhi).mean()),
            "nhan_dung": float(nhan_dung.mean())}


def bootstrap(fn, nguon: list[str], lan: int, seed: int = 0) -> tuple[float, float] | None:
    """Khoang tin cay 95 % cua fn(chi so anh) khi lay lai video co hoan lai."""
    if lan <= 0:
        return None
    rng = np.random.default_rng(seed)
    videos = sorted(set(nguon))
    theo_video = {v: [i for i, x in enumerate(nguon) if x == v] for v in videos}
    out = []
    for _ in range(lan):
        idx = [i for v in rng.choice(videos, len(videos)) for i in theo_video[v]]
        x = fn(np.asarray(idx))
        if x is not None:
            out.append(x)
    return (float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))) if out else None


def do_thoi_gian(face_cfg: dict, khung: list[np.ndarray], ty_le_ds: list[float], so_lan: int) -> dict:
    """{ty_le: thong ke ms}: moi ti le 1 bo YuNet rieng, do xen ke cac ti le tren tung khung."""
    fds = {t: face_detector_from_settings(face_cfg) for t in ty_le_ds}
    for t, fd in fds.items():
        for a in khung[:3]:
            fd.detect(a, long_side=canh_dai_theo_ty_le(a.shape, t))  # chay thu: cap phat bo nho, setInputSize
    ms = {t: [] for t in ty_le_ds}
    for _ in range(so_lan):
        for a in khung:
            for t, fd in fds.items():
                t0 = time.perf_counter()
                fd.detect(a, long_side=canh_dai_theo_ty_le(a.shape, t))
                ms[t].append((time.perf_counter() - t0) * 1000)
    return {t: {"n": len(v), "tb": float(np.mean(v)), "trung_vi": float(np.median(v)), "p95": float(np.percentile(v, 95))}
            for t, v in ms.items()}


def main():
    ap = argparse.ArgumentParser(description="Do tim mat tren khung thu nho (cong_nhanh.ty_le_tim_mat).")
    ap.add_argument("--ty-le", type=float, nargs="+", default=[1.0, 0.75, 0.5])
    ap.add_argument("--so-khung", type=int, default=5, help="So khung lay moi video cong_gia_v1.")
    ap.add_argument("--so-lan", type=int, default=5, help="So vong qua moi khung khi do thoi gian.")
    ap.add_argument("--khung-thoi-gian", type=int, default=100, help="So khung dung de do thoi gian YuNet.")
    ap.add_argument("--bootstrap", type=int, default=1000, help="So lan bootstrap cho khoang tin cay cua d' (0 = bo).")
    ap.add_argument("--gate", default="cong_gia_v1", help="Vung cong trong paths.gates_file.")
    ap.add_argument("--out", default="docs/bao_cao/ket_qua_goc")
    args = ap.parse_args()
    ty_le_ds = sorted(set([1.0] + args.ty_le), reverse=True)
    quiet_opencv_logs()

    s = load_settings()
    face = s["face"]
    fd, emb = face_detector_from_settings(face), face_embedder_from_settings(face)
    zone = load_gate(s["paths"]["gates_file"], args.gate).get("zone")
    videos = project_path(s["demo"]["videos_dir"])
    nhan_video = doc_nhan_video(project_path(s["demo"]["answers"]))
    khung = doc_khung(videos, args.so_khung)
    if not khung:
        sys.exit(f"Khong doc duoc khung nao trong {videos}")
    co_khung = sorted({f"{a.shape[1]}x{a.shape[0]}" for _, a in khung})
    print(f"{len(khung)} khung tu {len({v for v, _ in khung})} video ({', '.join(co_khung)})", flush=True)

    # 1-2. tim mat moi ti le, so voi ti le 1
    kq_tim = {t: [tim(fd, a, t, zone, face) for _, a in khung] for t in ty_le_ds}
    goc = kq_tim[1.0]
    so_sanh = {}
    for t in ty_le_ds:
        cung = [lech(x["row"], g["row"]) for x, g in zip(kq_tim[t], goc) if x["row"] is not None and g["row"] is not None]
        so_sanh[t] = {
            "co_mat_chinh": sum(x["row"] is not None for x in kq_tim[t]),
            "mat_di": sum(x["row"] is None and g["row"] is not None for x, g in zip(kq_tim[t], goc)),
            "them_ra": sum(x["row"] is not None and g["row"] is None for x, g in zip(kq_tim[t], goc)),
            "khung_nhieu_nguoi": sum(x["n_zone"] >= 2 for x in kq_tim[t]),
            "nhieu_nguoi_khac_ty_le_1": sum((x["n_zone"] >= 2) != (g["n_zone"] >= 2) for x, g in zip(kq_tim[t], goc)),
            "lech_khung_px_tb": float(np.mean([c["khung_px"] for c in cung])) if cung else None,
            "lech_diem_moc_px_tb": float(np.mean([c["diem_moc_px"] for c in cung])) if cung else None,
            "lech_diem_moc_px_max": float(np.max([c["diem_moc_px"] for c in cung])) if cung else None,
            "lech_rong_ty_le_tb": float(np.mean([c["rong_ty_le"] for c in cung])) if cung else None,
            "lech_rong_ty_le_max": float(np.max([c["rong_ty_le"] for c in cung])) if cung else None,
            "rong_mat_px_trung_vi": float(np.median([x["row"][2] for x in kq_tim[t] if x["row"] is not None]))
            if any(x["row"] is not None for x in kq_tim[t]) else None,
            **nhieu_nguoi_theo_video(khung, kq_tim[t], kq_tim[1.0], s["checkpoint"]["multi_person_ratio"]),
        }
        print(f"ti le {t}: {so_sanh[t]}", flush=True)

    # 3. d' tren cung tap khung (co nhan, moi ti le deu co mat chinh)
    chung = [i for i, (v, _) in enumerate(khung) if v in nhan_video and all(kq_tim[t][i]["row"] is not None for t in ty_le_ds)]
    nhan = [nhan_video[khung[i][0]] for i in chung]
    nguon = [khung[i][0] for i in chung]
    rec = tao_khong_xet_nguong(face)
    bo_nhan_dang = {f"{rec.phien_ban} (đang dùng)": (rec, face["recognizer"]),
                    "sface_2021dec": (SFaceRecognizer(emb), "sface")}
    anh_mau, nhan_mau = doc_anh_mau(s["paths"]["face_samples"])
    nhan_mau = np.asarray(nhan_mau)
    can = {t: [emb.align(khung[i][1], kq_tim[t][i]["row"]) for i in chung] for t in ty_le_ds}
    lat = bool(face.get("lat_ngang_cong"))
    d, cong, anh_xa = {}, {}, None
    for ten, (r, ten_cfg) in bo_nhan_dang.items():
        nguong = nguong_nhan_dang(face, ten_cfg)
        gallery = r.embed(anh_mau) if anh_mau else None
        d[ten], cong[ten] = {}, {"nguong": nguong}
        vec = {t: (r.embed(can[t]), LatNgang(r).embed(can[t])) for t in ty_le_ds}
        for t in ty_le_ds:
            d[ten][t] = d_hai_cach(*vec[t], nhan, nguon)
        if gallery is None:
            continue
        diem = {t: diem_nhu_cong(vec[t][1] if lat else vec[t][0], gallery, nhan_mau) for t in ty_le_ds}
        ws = diem[1.0][1]
        if anh_xa is None:  # suy ra nguoi trong video <-> cong nhan bang bo nhan dang dang dung, o ti le 1
            anh_xa = {}
            for lab in sorted(set(nhan)):
                tb = diem[1.0][0][np.asarray(nhan) == lab].mean(axis=0)
                thu_tu = np.argsort(-tb)
                if tb[thu_tu[0]] >= nguong[0] and tb[thu_tu[0]] - tb[thu_tu[1]] >= 0.1:
                    anh_xa[lab] = ws[thu_tu[0]]
        giu = np.asarray([lab in anh_xa for lab in nhan])
        dung = np.asarray([ws.index(anh_xa[lab]) for lab in np.asarray(nhan)[giu]])
        nguon_giu = [x for x, g in zip(nguon, giu) if g]
        for t in ty_le_ds:
            ma = diem[t][0][giu]
            c = chi_so_nhu_cong(ma, dung, nguong)
            if t != 1.0:
                goc_ma = diem[1.0][0][giu]

                def hieu(idx, ma=ma, goc_ma=goc_ma):
                    a, b = chi_so_nhu_cong(ma[idx], dung[idx], nguong)["d"], chi_so_nhu_cong(goc_ma[idx], dung[idx], nguong)["d"]
                    return None if a is None or b is None else a - b
                c["ci_hieu_d"] = bootstrap(hieu, nguon_giu, args.bootstrap)

                def hieu_cap(idx, t=t):  # anh cat voi nhau, lat mot phia
                    def dd(tt):
                        return d_cap_lat(vec[tt][0][idx], vec[tt][1][idx], np.asarray(nhan)[idx], np.asarray(nguon)[idx])
                    a, b = dd(t), dd(1.0)
                    return None if a is None or b is None else a - b
                d[ten][t]["ci_hieu_d_lat"] = bootstrap(hieu_cap, nguon, args.bootstrap, seed=1)
            cong[ten][t] = c
        print(ten, {t: (round(cong[ten][t]["d"], 3), cong[ten][t].get("ci_hieu_d")) for t in ty_le_ds},
              {t: round(d[ten][t]["lat_mot_phia"].get("d", float("nan")), 3) for t in ty_le_ds}, flush=True)

    # 4. thoi gian YuNet moi khung
    goc_anh = [a for _, a in khung][:args.khung_thoi_gian]
    webcam = [cv2.resize(a, WEBCAM) for a in goc_anh]
    thoi_gian = {"goc": do_thoi_gian(face, goc_anh, ty_le_ds, args.so_lan),
                 "webcam": do_thoi_gian(face, webcam, ty_le_ds, args.so_lan)}
    print("thoi gian", {k: {t: round(v["tb"], 1) for t, v in x.items()} for k, x in thoi_gian.items()}, flush=True)

    now, may = datetime.now(), thong_tin_may()
    out = project_path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"do_ty_le_tim_mat_{now:%Y%m%d}"
    kq = {"thoi_diem": now.isoformat(timespec="seconds"), "may": may, "opencv_threads": face["opencv_threads"],
          "so_khung": len(khung), "so_video": len({v for v, _ in khung}), "kich_thuoc_khung": co_khung,
          "min_face_px": face["min_face_px"], "multi_min_px": face["multi_min_px"], "ty_le": ty_le_ds,
          "so_sanh": {str(t): v for t, v in so_sanh.items()}, "so_khung_tinh_d": len(chung), "so_nguoi_d": len(set(nhan)),
          "d": {ten: {str(t): v for t, v in x.items()} for ten, x in d.items()},
          "nhu_cong": {ten: {str(t): v for t, v in x.items()} for ten, x in cong.items()},
          "so_anh_mau": len(anh_mau), "so_nguoi_video_anh_xa": len(anh_xa or {}), "so_khung_thoi_gian": len(goc_anh),
          "thoi_gian_yunet_ms": {k: {str(t): v for t, v in x.items()} for k, x in thoi_gian.items()}}
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    viet_md(stem.with_suffix(".md"), kq, args, ty_le_ds, d, so_sanh, thoi_gian, cong)
    print(f"Xong: {stem}.md")


def viet_md(path: Path, kq: dict, args, ty_le_ds, d, so_sanh, thoi_gian, cong):
    f = lambda v, n=1: "—" if v is None else f"{v:.{n}f}".replace(".", ",")  # noqa: E731
    tl = lambda t: f"{t:g}".replace(".", ",")  # noqa: E731
    may = kq["may"]
    rows = [f"# Tìm mặt trên khung thu nhỏ (`cong_nhanh.ty_le_tim_mat`) ({kq['thoi_diem'].replace('T', ' ')})", "",
            "- **Lệnh:** `python scripts\\do_ty_le_tim_mat.py`"
            + (f" (--so-khung {args.so_khung}, --so-lan {args.so_lan})" if (args.so_khung, args.so_lan) != (5, 5) else ""),
            f"- **Máy:** {may['cpu']}, {may['so_nhan_logic']} nhân logic, RAM {may.get('ram_gb', '?')} GB, "
            f"{may['he_dieu_hanh']}; `face.opencv_threads` = {kq['opencv_threads']}.",
            f"- **Dữ liệu:** {kq['so_khung']} khung của {kq['so_video']} video `cong_gia_v1` "
            f"({', '.join(kq['kich_thuoc_khung'])}), {args.so_khung} khung mỗi video, vùng cổng `{args.gate}`. "
            "Không lưu ảnh, không lưu vector.",
            "- **Cách làm:** giống lượt ở cổng chỉ khuôn mặt: YuNet trên khung thu nhỏ, khung mặt và 5 điểm mốc nhân lại về "
            f"khung gốc; mặt chính phải rộng ≥ `face.min_face_px` = {kq['min_face_px']} px **của khung gốc**; căn mặt, "
            "nhận dạng trên khung gốc. Tỷ lệ 1 = trước khi tối ưu.", "",
            "## Tìm mặt: so với tỷ lệ 1 trên cùng khung", "",
            "| Tỷ lệ | Khung có mặt chính | Mất mặt chính | Thêm mặt chính | Khung bị coi là nhiều người | Khác tỷ lệ 1 (nhiều người) | "
            "Lệch khung mặt TB (px) | Lệch điểm mốc TB / lớn nhất (px) | Lệch chiều rộng TB / lớn nhất | Rộng mặt trung vị (px) |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    bang_video = ["", "Luật nhiều người theo từng video (như lượt ở cổng: tỷ lệ khung có ≥ 2 mặt trong vùng ≥ "
                  f"`checkpoint.multi_person_ratio`; đáp án: video `hai_nguoi_*` có hai người):", "",
                  "| Tỷ lệ | Video hai người nhận ra | Video một người bị coi là nhiều người | Video đổi kết luận so với tỷ lệ 1 |",
                  "|---|---|---|---|"]
    for t in ty_le_ds:
        c = so_sanh[t]
        bang_video.append(f"| {tl(t)} | {c['video_hai_nguoi_nhan_ra']}/{c['video_hai_nguoi']} | {c['video_mot_nguoi_bi_coi_nhieu']} | "
                          f"{', '.join('`' + v + '`' for v in c['video_doi_ket_luan']) or 'không'} |")
    for t in ty_le_ds:
        c = so_sanh[t]
        rows.append(f"| {tl(t)} | {c['co_mat_chinh']}/{kq['so_khung']} | {c['mat_di']} | {c['them_ra']} | {c['khung_nhieu_nguoi']} | "
                    f"{c['nhieu_nguoi_khac_ty_le_1']} | {f(c['lech_khung_px_tb'], 2)} | {f(c['lech_diem_moc_px_tb'], 2)} / "
                    f"{f(c['lech_diem_moc_px_max'], 2)} | "
                    f"{f(None if c['lech_rong_ty_le_tb'] is None else 100 * c['lech_rong_ty_le_tb'], 1)} % / "
                    f"{f(None if c['lech_rong_ty_le_max'] is None else 100 * c['lech_rong_ty_le_max'], 1)} % | "
                    f"{f(c['rong_mat_px_trung_vi'], 0)} |")
    rows += bang_video
    ci = lambda c: "—" if not c else f"[{f(c[0], 2)}; {f(c[1], 2)}]"  # noqa: E731
    rows += ["", f"## d' như ở cổng: ảnh của lượt so với mẫu đăng ký ({kq['so_anh_mau']} ảnh mẫu đã lưu)", "",
             f"Cùng tập khung cho mọi tỷ lệ ({kq['so_khung_tinh_d']} khung có nhãn). Người trong video ứng với công nhân "
             f"đã đăng ký: suy ra ở tỷ lệ 1 bằng bộ nhận dạng đang dùng ({kq['so_nguoi_video_anh_xa']}/{kq['so_nguoi_d']} người "
             "rõ ràng). Vector của lượt lật một phía như ở cổng; điểm một công nhân = cosine lớn nhất với mẫu của người đó. "
             "\"Nhận đúng\": điểm người đúng ≥ ngưỡng và hơn người thứ hai ≥ khoảng cách (ngưỡng đang đặt). Khoảng tin cậy "
             f"95 % của chênh lệch d' so với tỷ lệ 1: bootstrap theo video, {args.bootstrap} lần.", "",
             "| Bộ nhận dạng | Ngưỡng | Tỷ lệ | Số ảnh | d' | Chênh d' so với tỷ lệ 1 (KTC 95 %) | TB / nhỏ nhất người đúng | "
             "TB / lớn nhất người khác | Hơn người thứ hai TB | Nhận đúng |", "|---|---|---|---|---|---|---|---|---|---|"]
    for ten, x in cong.items():
        for t in ty_le_ds:
            if t not in x:
                continue
            c = x[t]
            rows.append(f"| {ten} | {f(x['nguong'][0], 2)} / {f(x['nguong'][1], 2)} | {tl(t)} | {c['n']} | **{f(c['d'], 3)}** | "
                        + ("—" if t == 1.0 else f"{f(c['d'] - x[1.0]['d'], 3)} {ci(c.get('ci_hieu_d'))}")
                        + f" | {f(c['tb_cung'], 3)} / {f(c['min_cung'], 3)} | {f(c['tb_khac'], 3)} / {f(c['max_khac'], 3)} | "
                        f"{f(c['kc_tb'], 3)} | {f(100 * c['nhan_dung'], 1)} % |")
    rows += ["", f"## d' giữa các ảnh cắt từ video ({kq['so_khung_tinh_d']} khung có nhãn, {kq['so_nguoi_d']} người)", "",
             "Cả hai ảnh của cặp đều qua bước tìm mặt ở cổng (khó hơn thực tế: ở cổng chỉ ảnh của lượt qua bước này). Cặp "
             "cùng người chỉ lấy hai video khác nhau. Lật một phía như `face.lat_ngang_cong`.", "",
             "| Bộ nhận dạng | Tỷ lệ | Cặp cùng / khác người | d' không lật | d' lật một phía | Chênh d' lật một phía so với "
             "tỷ lệ 1 (KTC 95 %) | TB cùng người | TB khác người |", "|---|---|---|---|---|---|---|---|"]
    for ten, x in d.items():
        for t in ty_le_ds:
            k, l1 = x[t]["khong_lat"], x[t]["lat_mot_phia"]
            hieu = "—" if t == 1.0 or l1.get("d") is None else (
                f"{f(l1['d'] - x[1.0]['lat_mot_phia']['d'], 3)} {ci(x[t].get('ci_hieu_d_lat'))}")
            rows.append(f"| {ten} | {tl(t)} | {k.get('n_cung')} / {k.get('n_khac')} | {f(k.get('d'), 3)} | "
                        f"**{f(l1.get('d'), 3)}** | {hieu} | {f(l1.get('tb_cung'), 3)} | {f(l1.get('tb_khac'), 3)} |")
    rows += ["", "## Thời gian YuNet mỗi khung (ms)", "",
             f"Đo {args.so_lan} vòng qua {kq['so_khung_thoi_gian']} khung mỗi tỷ lệ, cùng một tiến trình. \"Cỡ webcam\": cùng các khung "
             f"phóng lên {WEBCAM[0]}×{WEBCAM[1]} như webcam laptop (chỉ để đo thời gian).", "",
             "| Khung | Tỷ lệ | Ảnh đưa vào YuNet | TB | Trung vị | P95 | So với tỷ lệ 1 |", "|---|---|---|---|---|---|---|"]
    for ten, k, size in (("gốc của video", "goc", None), ("cỡ webcam", "webcam", WEBCAM)):
        base = thoi_gian[k][1.0]["tb"]
        for t in ty_le_ds:
            v = thoi_gian[k][t]
            if size:
                kt = f"{round(size[0] * t)}×{round(size[1] * t)}"
            else:
                w, h = (int(x) for x in kq["kich_thuoc_khung"][0].split("x"))
                kt = f"{round(w * t)}×{round(h * t)}"
            rows.append(f"| {ten} | {tl(t)} | {kt} | {f(v['tb'])} | {f(v['trung_vi'])} | {f(v['p95'])} | "
                        f"{f(100 * v['tb'] / base, 0)} % |")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
