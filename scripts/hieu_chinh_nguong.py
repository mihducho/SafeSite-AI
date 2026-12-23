"""Hieu chinh nguong nhan dang va nguong do net (PROMPT DA1 muc E.2, E.3; DE_TAI_DO_AN.md muc 8, 11).

Du lieu (CHI DOC, khong ghi CSDL):
  1. Mau da dang ky cua mo hinh --mo-hinh (face_samples.model_version), moi cong nhan co mau:
     - cap mau cung nguoi / khac nguoi (cosine tung cap);
     - "bo 1 mau": moi mau lam luot thu, so voi cac mau con lai giong cach so khop o cong (diem 1 nguoi = cosine lon nhat
       voi mau cua nguoi do): diem cua chinh nguoi do (cung nguoi), diem cao nhat cua nguoi khac (khac nguoi).
  2. Neu co thu muc --eval-mat (mac dinh data/eval_mat/<ma cong nhan>/*.jpg; thu muc bat dau bang LA = nguoi la): anh
     thu KHONG dung khi dang ky. Tim mat YuNet (lay mat lon nhat), can, lay vector bang bo nhan dang O CONG (lat ngang
     neu face.lat_ngang_cong), so voi mau nhu o cong.
Quet nguong 0,20 -> 0,80 buoc 0,01: ti le cap khac nguoi vuot nguong, ti le nguoi la vuot nguong, ti le khong nhan ra.
De xuat nguong = nguong nho nhat ma KHONG cap khac nguoi nao (ke ca nguoi la) vuot qua, cong bien an toan 0,03.
De xuat match_margin = khoang cach lon nhat (0,02 -> 0,10) ma ti le luot cung nguoi bi chan vi khoang cach <= 1 %.
Do net (dang_ky_mat.do_net_toi_thieu): phuong sai Laplacian cua anh mat 112x112 da luu (anh ro, da duoc nhan) va cua
chinh cac anh do lam mo nhan tao kieu lac tay (nhan chap duong thang 5 / 9 / 13 px, huong ngau nhien co dinh).
Ghi: docs/bao_cao/ket_qua_goc/hieu_chinh_nguong_<mo hinh>_<ngay>.md, .png (bieu do), .json. Khong ghi ten, ma cong
nhan, vector hay anh. NGUOI DUYET quyet nguong; script KHONG sua settings.yaml.

Chay:
  .venv\\Scripts\\python.exe scripts\\hieu_chinh_nguong.py --mo-hinh sface
  .venv\\Scripts\\python.exe scripts\\hieu_chinh_nguong.py --mo-hinh auraface   (truoc do: scripts\\tao_lai_vector.py)
"""
import argparse
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import load_app_config  # noqa: E402
from app.db import Database  # noqa: E402
from app.models import FaceSample  # noqa: E402
from app.phien_ban_csdl import PhienBanCsdlError, kiem_tra_phien_ban  # noqa: E402
from app.services.nhan_dien import load_gallery  # noqa: E402
from src.config import project_path  # noqa: E402
from src.face.enroll import IMAGE_EXTS, do_net  # noqa: E402
from src.face.match import l2_normalize  # noqa: E402
from src.face.recognizers.factory import MO_HINH, TEN_HOP_LE, nguong_nhan_dang  # noqa: E402

LUOI = np.round(np.arange(0.20, 0.8001, 0.01), 2)
BIEN_AN_TOAN = 0.03
KHOANG_CACH = np.round(np.arange(0.02, 0.1001, 0.01), 2)
DO_DAI_MO = (5, 9, 13)


def so(x, n=2) -> str:
    return "chưa đo" if x is None else f"{x:.{n}f}".replace(".", ",")


def pt(x) -> str:
    return "chưa đo" if x is None else f"{100 * x:.1f} %".replace(".", ",")


def lam_mo(anh: np.ndarray, do_dai: int, goc: float) -> np.ndarray:
    """Mo kieu lac tay: nhan chap voi doan thang dai do_dai px, nghieng goc do."""
    k = np.zeros((do_dai, do_dai), np.float32)
    k[do_dai // 2, :] = 1.0
    m = cv2.getRotationMatrix2D(((do_dai - 1) / 2, (do_dai - 1) / 2), goc, 1.0)
    k = cv2.warpAffine(k, m, (do_dai, do_dai))
    return cv2.filter2D(anh, -1, k / max(k.sum(), 1e-6))


def cap_mau(gallery: dict[int, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    ids = list(gallery)
    cung, khac = [], []
    for i, a in enumerate(ids):
        va = l2_normalize(gallery[a])
        s = va @ va.T
        cung += s[np.triu_indices(len(va), 1)].tolist()
        for b in ids[i + 1:]:
            khac += (va @ l2_normalize(gallery[b]).T).ravel().tolist()
    return np.asarray(cung), np.asarray(khac)


def bo_mot_mau(gallery: dict[int, np.ndarray]) -> list[dict]:
    """Moi mau lam luot thu (chi nguoi co >= 2 mau): diem chinh nguoi do (mau con lai), diem cao nhat nguoi khac."""
    norm = {w: l2_normalize(v) for w, v in gallery.items()}
    out = []
    for w, v in norm.items():
        if len(v) < 2:
            continue
        for i in range(len(v)):
            con_lai = np.delete(v, i, axis=0)
            khac = [float((norm[w2] @ v[i]).max()) for w2 in norm if w2 != w]
            out.append({"cua_minh": float((con_lai @ v[i]).max()), "nguoi_khac": max(khac) if khac else None})
    return out


def diem_anh_thu(thu_muc: Path, gallery: dict[int, np.ndarray], ma_sang_id: dict[str, int], face_cfg: dict,
                 ten: str) -> tuple[list[dict], list[float], dict]:
    """Anh trong data/eval_mat: (luot cua cong nhan da dang ky, diem cao nhat cua nguoi la, thong ke)."""
    from src.face.face_detector import face_detector_from_settings
    from src.face.face_embedder import face_embedder_from_settings
    from src.face.recognizers.lat_ngang import LatNgang
    from src.face.recognizers.sface import SFaceRecognizer
    fd, emb = face_detector_from_settings(face_cfg), face_embedder_from_settings(face_cfg)
    if ten == "sface":
        rec = SFaceRecognizer(emb)
    else:
        from src.face.recognizers.factory import tao_auraface
        rec = tao_auraface({**face_cfg, "auraface_model": face_cfg.get("auraface_model")
                            or project_path("weights/face/auraface/glintr100.onnx")})
    if face_cfg.get("lat_ngang_cong"):
        rec = LatNgang(rec)
    norm = {w: l2_normalize(v) for w, v in gallery.items()}
    quen, la, tk = [], [], {"anh": 0, "khong_thay_mat": 0, "khong_co_mau": 0, "lat_ngang": face_cfg.get("lat_ngang_cong")}
    for d in sorted(p for p in thu_muc.iterdir() if p.is_dir()):
        nguoi_la = d.name.upper().startswith("LA")
        wid = ma_sang_id.get(d.name)
        if not nguoi_la and wid not in norm:
            tk["khong_co_mau"] += sum(1 for f in d.iterdir() if f.suffix.lower() in IMAGE_EXTS)
            continue
        for f in sorted(p for p in d.iterdir() if p.suffix.lower() in IMAGE_EXTS):
            img = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
            tk["anh"] += 1
            rows = fd.detect(img, long_side=face_cfg.get("enroll_long_side")).rows if img is not None else []
            if len(rows) == 0:
                tk["khong_thay_mat"] += 1
                continue
            row = max(rows, key=lambda r: r[2] * r[3])
            v = l2_normalize(np.asarray(rec.embed([emb.align(img, row)]), np.float32).reshape(-1))
            diem = {w: float((m @ v).max()) for w, m in norm.items()}
            if nguoi_la:
                la.append(max(diem.values()))
            else:
                khac = [x for w, x in diem.items() if w != wid]
                quen.append({"cua_minh": diem[wid], "nguoi_khac": max(khac) if khac else None})
    return quen, la, tk


def quet(cung_luot: list[dict], khac_cap: np.ndarray, la: list[float]) -> list[dict]:
    mine = np.asarray([x["cua_minh"] for x in cung_luot])
    khac_luot = np.asarray([x["nguoi_khac"] for x in cung_luot if x["nguoi_khac"] is not None])
    la = np.asarray(la)
    out = []
    for t in LUOI:
        out.append({"nguong": float(t),
                    "khong_nhan_ra": float((mine < t).mean()) if len(mine) else None,
                    "cap_khac_nguoi_vuot": float((khac_cap >= t).mean()) if len(khac_cap) else None,
                    "luot_co_nguoi_khac_vuot": float((khac_luot >= t).mean()) if len(khac_luot) else None,
                    "nguoi_la_vuot": float((la >= t).mean()) if len(la) else None})
    return out


def main():
    ap = argparse.ArgumentParser(description="Hieu chinh nguong nhan dang va do net (chi doc CSDL).")
    ap.add_argument("--mo-hinh", choices=TEN_HOP_LE, default=None, help="Mac dinh face.recognizer.")
    ap.add_argument("--eval-mat", default="data/eval_mat")
    ap.add_argument("--out", default="docs/bao_cao/ket_qua_goc")
    args = ap.parse_args()
    from src.face.face_detector import quiet_opencv_logs
    quiet_opencv_logs()

    cfg = load_app_config()
    settings = cfg.settings
    face_cfg = settings["face"]
    ten = args.mo_hinh or face_cfg.get("recognizer", "sface")
    pb, dim = MO_HINH[ten]
    db = Database(cfg.database_url)
    try:
        kiem_tra_phien_ban(db)
    except PhienBanCsdlError as e:
        sys.exit(f"Loi: {e}")
    from app.models import Worker
    from sqlalchemy import select
    with db.session() as s:
        gallery = load_gallery(s, 0, pb, chi_du_dieu_kien=False)
        ma_sang_id = {c: i for i, c in s.execute(select(Worker.id, Worker.code)).all()}
        thumbs = s.scalars(select(FaceSample.thumb_path).where(FaceSample.model_version == pb)).all()
    db.engine.dispose()
    if len(gallery) < 2:
        sys.exit(f"Chua du du lieu: can mau '{pb}' cua it nhat 2 cong nhan (dang co {len(gallery)}). "
                 + ("Chay scripts\\tao_lai_vector.py truoc." if ten != "sface" else ""))

    t0 = time.perf_counter()
    cung_cap, khac_cap = cap_mau(gallery)
    loo = bo_mot_mau(gallery)
    thu_muc = project_path(args.eval_mat)
    quen, la, tk_anh = ([], [], None)
    if thu_muc.is_dir():
        print("Dang tinh vector anh thu trong", args.eval_mat, flush=True)
        quen, la, tk_anh = diem_anh_thu(thu_muc, gallery, ma_sang_id, face_cfg, ten)
    luot_cung = loo + quen
    bang = quet(luot_cung, khac_cap, la)

    # de xuat nguong: nho nhat ma khong cap khac nguoi nao (ke ca nguoi la) vuot qua, cong bien an toan
    cao_nhat_khac = max([float(khac_cap.max()) if len(khac_cap) else -1.0]
                        + [x["nguoi_khac"] for x in luot_cung if x["nguoi_khac"] is not None] + list(la))
    t_sach = math.ceil(round(cao_nhat_khac * 100, 6)) / 100
    de_xuat = round(min(max(t_sach + BIEN_AN_TOAN, LUOI[0]), LUOI[-1]), 2)
    mine = np.asarray([x["cua_minh"] for x in luot_cung])
    khong_nhan_ra = float((mine < de_xuat).mean()) if len(mine) else None
    nhan_ra = [x for x in luot_cung if x["cua_minh"] >= de_xuat and x["nguoi_khac"] is not None]
    gap = np.asarray([x["cua_minh"] - x["nguoi_khac"] for x in nhan_ra])
    chan_vi_kc = {float(m): float((gap < m).mean()) if len(gap) else None for m in KHOANG_CACH}
    dat = [m for m, r in chan_vi_kc.items() if r is not None and r <= 0.01]
    de_xuat_kc = max(dat) if dat else None
    hien_tai = None
    try:
        hien_tai = nguong_nhan_dang(face_cfg, ten)
    except ValueError:
        pass

    # do net
    goc_dir = project_path(settings["paths"]["face_samples"])
    rng = np.random.default_rng(0)
    net_ro, net_mo = [], {L: [] for L in DO_DAI_MO}
    for rel in thumbs:
        a = cv2.imdecode(np.fromfile(str(goc_dir / rel), np.uint8), cv2.IMREAD_COLOR) if (goc_dir / rel).is_file() else None
        if a is None:
            continue
        net_ro.append(do_net(a))
        for L in DO_DAI_MO:
            net_mo[L].append(do_net(lam_mo(a, L, float(rng.uniform(0, 180)))))
    p = lambda v, q: float(np.percentile(v, q)) if len(v) else None  # noqa: E731
    de_xuat_net = math.floor(p(net_ro, 1)) if net_ro else None
    giay = time.perf_counter() - t0

    out = project_path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"hieu_chinh_nguong_{ten}_{datetime.now():%Y%m%d}"
    kq = {"thoi_diem": datetime.now().isoformat(timespec="seconds"), "mo_hinh": ten, "phien_ban": pb, "dim": dim,
          "so_cong_nhan": len(gallery), "so_mau": int(sum(len(v) for v in gallery.values())),
          "so_cap_cung": int(len(cung_cap)), "so_cap_khac": int(len(khac_cap)), "so_luot_bo_mot_mau": len(loo),
          "anh_thu": tk_anh, "so_luot_anh_thu_quen": len(quen), "so_anh_nguoi_la": len(la),
          "cao_nhat_khac_nguoi": cao_nhat_khac, "de_xuat_nguong": de_xuat, "khong_nhan_ra_tai_de_xuat": khong_nhan_ra,
          "chan_vi_khoang_cach": chan_vi_kc, "de_xuat_khoang_cach": de_xuat_kc, "nguong_hien_tai": hien_tai,
          "bang": bang, "do_net": {"ro": {"n": len(net_ro), "p1": p(net_ro, 1), "p5": p(net_ro, 5), "tv": p(net_ro, 50)},
                                    "mo": {L: {"tv": p(v, 50), "p95": p(v, 95),
                                               "duoi_de_xuat": float(np.mean(np.asarray(v) < de_xuat_net)) if v and de_xuat_net else None}
                                           for L, v in net_mo.items()},
                                    "de_xuat": de_xuat_net}}
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
    ve_bieu_do(stem.with_suffix(".png"), cung_cap, khac_cap, luot_cung, la, de_xuat, net_ro, net_mo, de_xuat_net, ten)
    viet_md(stem.with_suffix(".md"), kq, args, giay, stem.with_suffix(".png").name)
    print(f"Xong. De xuat nguong {de_xuat}, khoang cach {de_xuat_kc}, do net {de_xuat_net}. Ket qua: {stem}.md")


def ve_bieu_do(path, cung_cap, khac_cap, luot_cung, la, de_xuat, net_ro, net_mo, de_xuat_net, ten):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2))
    bins = np.linspace(-0.3, 1.0, 66)
    a1.hist(khac_cap, bins=bins, alpha=0.55, label=f"cặp khác người ({len(khac_cap)})", density=True, color="#c0504d")
    a1.hist(cung_cap, bins=bins, alpha=0.55, label=f"cặp cùng người ({len(cung_cap)})", density=True, color="#4f81bd")
    if la:
        a1.hist(la, bins=bins, alpha=0.55, label=f"người lạ, điểm cao nhất ({len(la)})", density=True, color="#9b9b9b")
    a1.axvline(de_xuat, color="black", ls="--", lw=1)
    a1.text(de_xuat, a1.get_ylim()[1] * 0.92, f" đề xuất {de_xuat:.2f}".replace(".", ","), fontsize=9)
    a1.set_xlabel("cosine")
    a1.set_title(f"Phân bố điểm ({ten})")
    a1.legend(fontsize=8)
    if net_ro:
        hi = max(net_ro) * 1.05
        b2 = np.linspace(0, hi, 50)
        a2.hist(net_ro, bins=b2, alpha=0.6, label=f"ảnh mẫu đã lưu ({len(net_ro)})", color="#4f81bd")
        for L, v in net_mo.items():
            a2.hist(v, bins=b2, alpha=0.35, label=f"làm mờ {L} px", histtype="stepfilled")
        if de_xuat_net:
            a2.axvline(de_xuat_net, color="black", ls="--", lw=1)
        a2.set_xlabel("độ nét (phương sai Laplacian, ảnh 112×112 xám)")
        a2.set_title("Độ nét")
        a2.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def viet_md(path: Path, kq: dict, args, giay: float, ten_png: str):
    ht = kq["nguong_hien_tai"]
    rows = [f"# Hiệu chỉnh ngưỡng nhận dạng: {kq['mo_hinh']} ({kq['thoi_diem'].replace('T', ' ')})", "",
            f"- **Lệnh:** `python scripts/hieu_chinh_nguong.py --mo-hinh {kq['mo_hinh']}`",
            f"- **Mô hình:** `{kq['phien_ban']}` ({kq['dim']} chiều). Ngưỡng đang đặt: "
            + (f"`match_threshold` {so(ht[0])}, `match_margin` {so(ht[1])}" if ht else "chưa hiệu chỉnh (null)"),
            f"- **Dữ liệu (chỉ đọc CSDL):** {kq['so_cong_nhan']} công nhân, {kq['so_mau']} mẫu; {kq['so_cap_cung']} cặp mẫu "
            f"cùng người, {kq['so_cap_khac']} cặp khác người; {kq['so_luot_bo_mot_mau']} lượt \"bỏ 1 mẫu\".",
            "- **Ảnh thử** (`" + args.eval_mat + "`): " + (
                f"{kq['anh_thu']['anh']} ảnh, không thấy mặt {kq['anh_thu']['khong_thay_mat']}, của người chưa có mẫu "
                f"{kq['anh_thu']['khong_co_mau']}; {kq['so_luot_anh_thu_quen']} lượt người đã đăng ký, "
                f"{kq['so_anh_nguoi_la']} ảnh người lạ; lật ngang như ở cổng: "
                f"{'có' if kq['anh_thu']['lat_ngang'] else 'không'}." if kq["anh_thu"] else
                "**chưa có** thư mục: chưa đo được người lạ (tỉ lệ nhận nhầm người lạ: chưa đo)."),
            f"- Không ghi tên, mã công nhân, vector hay ảnh. Thời gian chạy {so(giay, 1)} giây.", "",
            f"![Biểu đồ]({ten_png})", "",
            "## Đề xuất (người duyệt quyết, script không sửa `settings.yaml`)", "",
            f"- Điểm cao nhất của một cặp khác người (kể cả người lạ): **{so(kq['cao_nhat_khac_nguoi'], 3)}**.",
            f"- **Ngưỡng đề xuất: {so(kq['de_xuat_nguong'])}** = ngưỡng nhỏ nhất (lưới 0,01) mà không cặp khác người nào "
            f"vượt qua, cộng biên an toàn {so(BIEN_AN_TOAN)}. Ở ngưỡng này, tỉ lệ lượt cùng người không nhận ra: "
            f"**{pt(kq['khong_nhan_ra_tai_de_xuat'])}**.",
            f"- **`match_margin` đề xuất: {so(kq['de_xuat_khoang_cach']) if kq['de_xuat_khoang_cach'] else 'chưa đo'}** "
            "= khoảng cách lớn nhất (0,02 → 0,10) mà tỉ lệ lượt cùng người bị chặn vì khoảng cách ≤ 1 %. Tỉ lệ bị chặn: "
            + ", ".join(f"{so(m)} → {pt(r)}" for m, r in kq["chan_vi_khoang_cach"].items()) + ".", "",
            "## Quét ngưỡng (bước 0,05; đủ bước 0,01 trong tệp .json)", "",
            "| Ngưỡng | Không nhận ra (cùng người) | Cặp mẫu khác người vượt ngưỡng | Lượt có người khác vượt ngưỡng | "
            "Người lạ vượt ngưỡng |", "|---|---|---|---|---|"]
    for r in kq["bang"]:
        if round(r["nguong"] * 100) % 5 == 0 or abs(r["nguong"] - kq["de_xuat_nguong"]) < 1e-6:
            dam = "**" if abs(r["nguong"] - kq["de_xuat_nguong"]) < 1e-6 else ""
            rows.append(f"| {dam}{so(r['nguong'])}{dam} | {pt(r['khong_nhan_ra'])} | {pt(r['cap_khac_nguoi_vuot'])} | "
                        f"{pt(r['luot_co_nguoi_khac_vuot'])} | {pt(r['nguoi_la_vuot'])} |")
    dn = kq["do_net"]
    rows += ["", "## Độ nét (`dang_ky_mat.do_net_toi_thieu`)", "",
             f"Ảnh mẫu đã lưu ({dn['ro']['n']} ảnh, đã qua kiểm tra khi đăng ký): P1 {so(dn['ro']['p1'], 0)}, "
             f"P5 {so(dn['ro']['p5'], 0)}, trung vị {so(dn['ro']['tv'], 0)}.", "",
             "| Làm mờ nhân tạo (lắc tay) | Trung vị | P95 | Tỉ lệ dưới mức đề xuất |", "|---|---|---|---|"]
    for L, v in dn["mo"].items():
        rows.append(f"| đường thẳng {L} px | {so(v['tv'], 0)} | {so(v['p95'], 0)} | {pt(v['duoi_de_xuat'])} |")
    rows += ["", f"**Đề xuất `do_net_toi_thieu`: {so(dn['de_xuat'], 0) if dn['de_xuat'] is not None else 'chưa đo'}** "
             "(P1 của ảnh mẫu đã lưu, làm tròn xuống: gần như không từ chối ảnh rõ). Ảnh mờ ở đây là làm mờ nhân tạo từ "
             "chính các ảnh mẫu; cần thử thêm ảnh mờ thật (chụp khi lắc tay) trước khi chốt.", "",
             "## Giới hạn", "",
             f"- Chỉ {kq['so_cong_nhan']} công nhân: số cặp khác người ít, ngưỡng đề xuất chỉ để tham khảo; cần thêm người "
             "đăng ký và ảnh thử (`data/eval_mat/<mã>/*.jpg`, người lạ `LA*`) theo DE_TAI_DO_AN.md mục 11.",
             "- Lượt \"bỏ 1 mẫu\" dùng vector mẫu (không lật ngang), còn ở cổng vector được lật ngang "
             "(`face.lat_ngang_cong`): điểm ở cổng thường cao hơn một chút (LFW: d' 5,53 → 5,59 với SFace)."]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
