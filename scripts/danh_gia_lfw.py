"""Danh gia nhan dang khuon mat tren LFW, giao thuc 10 phan, 6.000 cap (pairs.txt, View 2). Ke hoach DA8, dua som len DA1
de kiem tra cai dat AuraFace (tien xu ly, can mat) truoc khi chon mo hinh.

Quy trinh giong cong: anh LFW GOC 250x250 (khong dung ban da can san) -> YuNet tim mat (face.score_threshold) -> chon mat
gan tam anh nhat (LFW: nguoi can danh gia o giua anh) -> can 112x112 -> vector (L2) -> cosine giua 2 anh cua cap.
  - Khong tim duoc mat o nguong mac dinh: tim lai voi nguong --nguong-tim-lai (mac dinh 0,3); van khong co thi can theo
    5 diem moc TRUNG BINH cua cac anh LFW da tim duoc (anh LFW da cat theo cung 1 ti le, mat o gan cung cho). Moi cap
    deu duoc tinh (giao thuc yeu cau du 6.000 cap); bao cao ghi so anh moi loai va do chinh xac rieng tren cac cap ma
    ca 2 anh tim duoc mat ngay.
  - Cach can: alignCrop (OpenCV, cach cong dang dung), estimateAffinePartial2D LMEDS va RANSAC (mac dinh cua OpenCV)
    theo mau 5 diem ArcFace (src/face/can_mat.py).
  - Lat ngang (chi voi alignCrop): vector = chuan hoa(v(anh) + v(anh lat ngang)), cach danh gia thuong dung khi cong bo
    (ma danh gia cua InsightFace); cong khong lat.
  - Do chinh xac 10 phan: moi phan, nguong chon tren 9 phan con lai (luoi 0,0005; trong cac nguong cho do chinh xac lon
    nhat lay nguong O GIUA, khong lay nguong dau tien vi no nam sat mep nhom khac nguoi), do tren phan do; bao cao
    trung binh +- do lech chuan. Them AUC, d', TAR o FAR 0,1 % va o FAR 0 tren ca 6.000 cap.

Du lieu (khong commit, data/lfw/ trong .gitignore): --tai tai lfw.tgz va pairs.txt, kiem SHA-256 (ma do scikit-learn
cong bo, sklearn/datasets/_lfw.py), giai nen an toan (tarfile filter="data"). Trang goc vis-www.cs.umass.edu thu truoc;
khong vao duoc thi tai ban sao figshare ma scikit-learn dung (cung SHA-256 = cung tep).
KHONG luu vector, KHONG luu anh; bao cao chi co so lieu, khong ghi ten nguoi trong LFW.

Chay:
  .venv\\Scripts\\python.exe scripts\\danh_gia_lfw.py --tai
  .venv\\Scripts\\python.exe scripts\\danh_gia_lfw.py --recognizer sface --gioi-han 30     (chay thu: 30 cap moi phan)
Ket qua: <--out>/<thoi_gian>_danh_gia_lfw.md va .json.
"""
import argparse
import hashlib
import json
import statistics
import sys
import tarfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from do_truc_tiep import an_nguon, thong_tin_may  # noqa: E402
from src.config import load_settings, project_path  # noqa: E402
from src.face.can_mat import can_5_diem  # noqa: E402
from src.face.face_detector import FaceDetector, face_detector_from_settings, quiet_opencv_logs  # noqa: E402
from src.face.face_embedder import face_embedder_from_settings  # noqa: E402
from src.face.recognizers.auraface import KENH, AuraFaceRecognizer  # noqa: E402
from src.face.recognizers.sface import SFaceRecognizer  # noqa: E402
from mo_hinh_danh_gia import tao_w600k  # noqa: E402

TEP = {  # ten: (SHA-256 theo scikit-learn, [URL goc, URL ban sao figshare])
    "pairs.txt": ("ea42330c62c92989f9d7c03237ed5d591365e89b3e649747777b70e692dc1592",
                  ["http://vis-www.cs.umass.edu/lfw/pairs.txt", "https://ndownloader.figshare.com/files/5976006"]),
    "lfw.tgz": ("055f7d9c632d7370e6fb4afc7468d40f970c34a80d4c6f50ffec63f5a8d536c0",
                ["http://vis-www.cs.umass.edu/lfw/lfw.tgz", "https://ndownloader.figshare.com/files/5976018"]),
}
CONG_BO = {  # so cong bo, doc ngay 22/12/2026
    "sface": ("99,40 %", "OpenCV Zoo, models/face_recognition_sface/README.md (\"SFace 0.9940\"); tools/eval: YuNet tìm mặt "
                         "trên ảnh LFW gốc + pairs.txt, mã đánh giá sửa từ InsightFace; không ghi rõ có lật ngang hay không"),
    "auraface": ("99,65 %", "huggingface.co/fal/AuraFace-v1 (\"LFW: 0.99650\"); trang không ghi cách đo (căn mặt, lật ngang, mã "
                            "đánh giá)"),
    "w600k_r50": ("99,83 %", "InsightFace model_zoo README, bảng \"Recognition accuracy of python library model packs\": "
                             "buffalo_l LFW 99.83 (bộ tìm mặt của gói là SCRFD-10GF); không ghi cách đo. Giấy phép phi "
                             "thương mại: đồ án dùng cho mục đích học tập"),
}
AURAFACE = "weights/face/auraface/glintr100.onnx"
LUOI = np.arange(-1.0, 1.0, 0.0005)


# ---------------- du lieu ----------------
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tai(thu_muc: Path) -> dict:
    """Tai (neu chua co tep dung SHA-256) vao thu_muc/_tai, giai nen lfw.tgz vao thu_muc. Tra {ten: url da dung}."""
    dl = thu_muc / "_tai"
    dl.mkdir(parents=True, exist_ok=True)
    nguon = {}
    for ten, (sha, urls) in TEP.items():
        dich = dl / ten
        if dich.exists() and sha256(dich) == sha:
            print(f"{ten}: da co, SHA-256 dung", flush=True)
            nguon[ten] = "đã có sẵn (SHA-256 đúng)"
            continue
        for url in urls:
            try:
                print(f"{ten}: dang tai {url}", flush=True)
                tam = dich.with_suffix(dich.suffix + ".tam")
                with urllib.request.urlopen(url, timeout=60) as r, open(tam, "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                if sha256(tam) != sha:
                    tam.unlink()
                    print(f"   SHA-256 SAI, bo tep tu {url}", flush=True)
                    continue
                tam.replace(dich)
                nguon[ten] = url
                break
            except OSError as e:
                print(f"   khong tai duoc: {e}", flush=True)
        else:
            sys.exit(f"Loi: khong tai duoc {ten} tu nguon nao (SHA-256 {sha}).")
    if not (thu_muc / "lfw").is_dir():
        print("Giai nen lfw.tgz...", flush=True)
        with tarfile.open(dl / "lfw.tgz") as t:
            t.extractall(thu_muc, filter="data")
    return nguon


def doc_cap(path: Path, gioi_han: int | None) -> tuple[list, np.ndarray, np.ndarray]:
    """[(anh1, anh2)], cung (bool), phan (0..9). anh = (ten, so)."""
    dong = path.read_text(encoding="utf-8").splitlines()
    so_phan, n = (int(v) for v in dong[0].split())
    cap, cung, phan, i = [], [], [], 1
    for p in range(so_phan):
        for k in range(2 * n):
            t = dong[i].split()
            i += 1
            if gioi_han and k % n >= gioi_han:
                continue
            if len(t) == 3:
                cap.append(((t[0], int(t[1])), (t[0], int(t[2]))))
                cung.append(True)
            else:
                cap.append(((t[0], int(t[1])), (t[2], int(t[3]))))
                cung.append(False)
            phan.append(p)
    return cap, np.array(cung), np.array(phan)


def duong_dan(thu_muc: Path, anh) -> Path:
    ten, so = anh
    return thu_muc / "lfw" / ten / f"{ten}_{so:04d}.jpg"


def doc_anh(path: Path) -> np.ndarray:
    img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(f"Khong doc duoc anh LFW: {path}")
    return img


# ---------------- tim mat ----------------
def mat_gan_tam(rows: np.ndarray, w: int, h: int) -> np.ndarray:
    c = np.stack([rows[:, 0] + rows[:, 2] / 2, rows[:, 1] + rows[:, 3] / 2], 1)
    return rows[int(np.argmin(((c - [w / 2, h / 2]) ** 2).sum(1)))]


def tim_mat_tat_ca(ds_anh: list, thu_muc: Path, fd, fd_thap) -> tuple[dict, dict]:
    """{anh: dong YuNet}, thong ke. Anh khong tim duoc mat: dong co 5 diem moc trung binh."""
    dong, loai, nhieu = {}, {}, 0
    t0 = time.perf_counter()
    for i, a in enumerate(ds_anh, 1):
        img = doc_anh(duong_dan(thu_muc, a))
        h, w = img.shape[:2]
        rows = fd.detect(img).rows
        if len(rows):
            nhieu += len(rows) >= 2
            dong[a], loai[a] = mat_gan_tam(rows, w, h), "mac_dinh"
        else:
            rows = fd_thap.detect(img).rows
            if len(rows):
                dong[a], loai[a] = mat_gan_tam(rows, w, h), "nguong_thap"
            else:
                loai[a] = "trung_binh"
        if i % 2000 == 0:
            print(f"   tim mat {i}/{len(ds_anh)} ({time.perf_counter() - t0:.0f} s)", flush=True)
    co = np.stack([dong[a] for a in dong if loai[a] == "mac_dinh"])
    tb = np.zeros(15, np.float32)
    tb[4:14] = co[:, 4:14].mean(0)
    for a in ds_anh:
        if loai[a] == "trung_binh":
            dong[a] = tb
    dem = {k: sum(v == k for v in loai.values()) for k in ("mac_dinh", "nguong_thap", "trung_binh")}
    return dong, {"so_anh": len(ds_anh), **dem, "nhieu_mat": int(nhieu), "loai": loai,
                  "giay": round(time.perf_counter() - t0, 1)}


# ---------------- vector ----------------
def can(img, row, cach: str, emb) -> np.ndarray:
    return emb.align(img, row) if cach == "alignCrop" else can_5_diem(img, row, cach)


def l2(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def lay_vector(rec, ds_anh: list, thu_muc: Path, dong: dict, emb, cach_can: list[str], lat: bool) -> tuple[dict, dict]:
    """{(cach, lat): ma tran N x dim} (chi trong RAM), {cach: chenh lech diem anh so voi alignCrop}."""
    cfg = [(c, False) for c in cach_can] + ([("alignCrop", True)] if lat and "alignCrop" in cach_can else [])
    out = {k: np.zeros((len(ds_anh), rec.dim), np.float32) for k in cfg}
    lech = {c: [] for c in cach_can if c != "alignCrop"}
    t0 = time.perf_counter()
    for i, a in enumerate(ds_anh):
        img = doc_anh(duong_dan(thu_muc, a))
        anh_can = {c: can(img, dong[a], c, emb) for c in cach_can}
        if "alignCrop" in anh_can:
            for c in lech:
                lech[c].append(float(np.abs(anh_can[c].astype(np.int16) - anh_can["alignCrop"]).mean()))
        for c in cach_can:
            if lat and c == "alignCrop":
                v = rec.embed([anh_can[c], cv2.flip(anh_can[c], 1)])
                out[(c, False)][i], out[(c, True)][i] = v[0], l2(v[0] + v[1])
            else:
                out[(c, False)][i] = rec.embed([anh_can[c]])[0]
        if (i + 1) % 500 == 0 or i + 1 == len(ds_anh):
            da = time.perf_counter() - t0
            print(f"   {rec.ten}: {i + 1}/{len(ds_anh)} anh, {da:.0f} s, con khoang {da / (i + 1) * (len(ds_anh) - i - 1):.0f} s",
                  flush=True)
    lech_tk = {c: {"tb": round(statistics.fmean(v), 3), "lon_nhat_tb_1_anh": round(max(v), 3),
                   "so_anh_lech_tren_1": int(sum(x > 1 for x in v))} for c, v in lech.items() if v}
    return out, {"lech_anh_so_voi_alignCrop": lech_tk, "giay": round(time.perf_counter() - t0, 1)}


# ---------------- chi so ----------------
def do_chinh_xac_10_phan(s: np.ndarray, cung: np.ndarray, phan: np.ndarray) -> dict:
    acc, nguong = [], []
    for p in np.unique(phan):
        test = phan == p
        tr_s, tr_c = s[~test], cung[~test]
        acc_tr = ((tr_s[None, :] >= LUOI[:, None]) == tr_c[None, :]).mean(1)
        tot = np.flatnonzero(acc_tr == acc_tr.max())
        t = float(LUOI[tot[len(tot) // 2]])  # giua cac nguong tot nhat: khong sat mep nhom nao
        acc.append(float(((s[test] >= t) == cung[test]).mean()))
        nguong.append(t)
    return {"tb": statistics.fmean(acc), "dlc": statistics.pstdev(acc), "nguong_tb": statistics.fmean(nguong),
            "theo_phan": [round(a, 4) for a in acc]}


def chi_so(s: np.ndarray, cung: np.ndarray, phan: np.ndarray, chon: np.ndarray) -> dict:
    a, b = s[cung], s[~cung]
    d = (a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)
    auc = float((a[:, None] > b[None, :]).mean() + 0.5 * (a[:, None] == b[None, :]).mean())
    b_giam = np.sort(b)[::-1]
    k = int(0.001 * len(b))
    acc = do_chinh_xac_10_phan(s, cung, phan)
    acc_chon = do_chinh_xac_10_phan(s[chon], cung[chon], phan[chon])
    return {"chinh_xac": acc, "chinh_xac_chi_cap_tim_duoc_mat": {**acc_chon, "so_cap": int(chon.sum())},
            "auc": auc, "d": float(d), "tb_cung": float(a.mean()), "tb_khac": float(b.mean()),
            "tar_far_0_1": float((a > b_giam[k]).mean()), "nguong_far_0_1": float(b_giam[k]),
            "tar_far_0": float((a > b_giam[0]).mean()), "nguong_far_0": float(b_giam[0])}


# ---------------- bao cao ----------------
def pt(v, so=2) -> str:
    return f"{100 * v:.{so}f}".replace(".", ",") + " %"


def so(v, n=3) -> str:
    return f"{v:.{n}f}".replace(".", ",")


TEN_CAN = {"alignCrop": "alignCrop (OpenCV, cổng đang dùng)", "lmeds": "estimateAffinePartial2D, LMEDS",
           "ransac": "estimateAffinePartial2D, RANSAC (mặc định)"}


def viet_bao_cao(path: Path, kq: dict) -> None:
    m = kq["tim_mat"]
    thu = (f", **CHẠY THỬ**: chỉ {kq['gioi_han']} cặp mỗi loại mỗi phần, không dùng cho báo cáo"
           if kq["gioi_han"] else "")
    rows = [f"# Đánh giá nhận dạng trên LFW ({kq['bat_dau']})", "",
            f"- **Lệnh:** `{kq['lenh']}`",
            f"- **Máy:** {kq['may'].get('cpu')}, {kq['may'].get('so_nhan_logic')} nhân logic, {kq['may'].get('he_dieu_hanh')}",
            f"- **Dữ liệu:** LFW ảnh gốc 250×250 (`lfw.tgz`) và `pairs.txt` (View 2: 10 phần × 300 cặp cùng người + 300 cặp "
            f"khác người){thu}. "
            f"Nguồn: {kq['nguon_du_lieu']}. SHA-256 đúng mã scikit-learn công bố (`sklearn/datasets/_lfw.py`): "
            f"`lfw.tgz` {TEP['lfw.tgz'][0][:12]}…, `pairs.txt` {TEP['pairs.txt'][0][:12]}…",
            f"- **Số cặp:** {kq['so_cap']} ({kq['so_cap_cung']} cùng người, {kq['so_cap'] - kq['so_cap_cung']} khác người), "
            f"{m['so_anh']} ảnh khác nhau.",
            f"- **Tìm mặt (YuNet `{Path(kq['yunet']).name}`, ngưỡng `face.score_threshold` = {so(kq['nguong_tim'], 2)}):** "
            f"tìm được ngay {m['mac_dinh']} ảnh; **không tìm được mặt {m['nguong_thap'] + m['trung_binh']} ảnh**, trong đó "
            f"{m['nguong_thap']} ảnh tìm lại được ở ngưỡng {so(kq['nguong_tim_lai'], 2)} và {m['trung_binh']} ảnh vẫn không có, "
            "phải căn theo 5 điểm mốc trung bình của các ảnh LFW đã tìm được. "
            f"{m['nhieu_mat']} ảnh có từ 2 mặt trở lên: lấy mặt gần tâm ảnh nhất.",
            f"- Ngưỡng chọn trên 9 phần, đo trên phần còn lại; lưới ngưỡng cosine bước 0,0005, lấy ngưỡng ở giữa các ngưỡng "
            "cho độ chính xác lớn nhất trên 9 phần. Cột \"Cặp tìm được mặt ngay\": "
            "chỉ các cặp mà cả hai ảnh tìm được mặt ở ngưỡng mặc định.",
            "- Không lưu ảnh, không lưu vector; không ghi tên người trong LFW.", "",
            "## Kết quả", "",
            "| Mô hình | Cách căn | Lật ngang | Độ chính xác 10 phần | Ngưỡng TB | Cặp tìm được mặt ngay | AUC | d' | "
            "TAR @ FAR 0,1 % | TAR @ FAR 0 |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in kq["ket_qua"]:
        c = r["chi_so"]
        a, a2 = c["chinh_xac"], c["chinh_xac_chi_cap_tim_duoc_mat"]
        lat = {True: "có", False: "không", "mot_phia": "một phía (ảnh 1 lật, ảnh 2 không)"}[r["lat"]]
        rows.append(f"| {r['mo_hinh']} | {TEN_CAN[r['cach_can']]} | {lat} | "
                    f"**{pt(a['tb'])}** ± {pt(a['dlc'])} | {so(a['nguong_tb'])} | {pt(a2['tb'])} ({a2['so_cap']} cặp) | "
                    f"{so(c['auc'], 4)} | {so(c['d'], 2)} | {pt(c['tar_far_0_1'], 1)} | {pt(c['tar_far_0'], 1)} |")
    rows += ["", "TAR @ FAR x: tỉ lệ cặp cùng người vượt ngưỡng khi ngưỡng đặt để tỉ lệ cặp khác người lọt qua không quá x "
             "(FAR 0: ngưỡng cao hơn mọi cặp khác người; gần với yêu cầu \"người lạ bị nhận nhầm = 0\" ở cổng).", "",
             "## So với số công bố", "", "| Mô hình | Công bố | Đo ở đây, căn alignCrop, không lật | Đo ở đây, có lật | Nguồn công bố |",
             "|---|---|---|---|---|"]
    for ma, (cb, nguon) in CONG_BO.items():
        rs = {r["lat"]: r for r in kq["ket_qua"] if r["ma"] == ma and r["cach_can"] == "alignCrop"}
        if rs:
            f = lambda r: pt(r["chi_so"]["chinh_xac"]["tb"]) if r else "chưa đo"
            rows.append(f"| {rs[False]['mo_hinh'] if False in rs else ma} | {cb} | {f(rs.get(False))} | {f(rs.get(True))} | {nguon} |")
    if kq["lech_can"]:  # chi khi do them cach can khac alignCrop (--cach-can)
        rows += ["", "## Căn mặt: chênh lệch điểm ảnh so với alignCrop", "",
                 "| Cách căn | Lệch trung bình (mức sáng 0..255, trung bình mọi ảnh) | Ảnh lệch nhất (lệch TB của ảnh đó) | Số ảnh lệch TB > 1 |",
                 "|---|---|---|---|"]
        for c, v in kq["lech_can"].items():
            rows.append(f"| {TEN_CAN[c]} | {so(v['tb'])} | {so(v['lon_nhat_tb_1_anh'])} | {v['so_anh_lech_tren_1']} |")
    rows += ["", "## Thời gian", ""] + [f"- {t}: {so(g, 0)} giây" for t, g in kq["thoi_gian"].items()]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Danh gia nhan dang tren LFW (10 phan, 6.000 cap).")
    parser.add_argument("--lfw", default="data/lfw", help="Thu muc LFW: <lfw>/lfw/<ten>/*.jpg va <lfw>/_tai/pairs.txt")
    parser.add_argument("--tai", action="store_true", help="Tai va giai nen LFW neu chua co.")
    parser.add_argument("--recognizer", nargs="+", choices=["sface", "auraface", "w600k_r50"], default=["sface", "auraface"],
                        help="w600k_r50: InsightFace buffalo_l, giay phep phi thuong mai (do an dung cho muc dich hoc tap).")
    parser.add_argument("--engine", choices=["onnxruntime", "openvino"], default="openvino", help="Cho AuraFace.")
    parser.add_argument("--auraface-kenh", choices=["rgb", "bgr"], default=KENH,
                        help="Thu tu kenh dua vao AuraFace (thu nghiem; mac dinh = cach dang dung).")
    parser.add_argument("--cach-can", nargs="+", choices=["alignCrop", "lmeds", "ransac"], default=["alignCrop", "lmeds", "ransac"])
    parser.add_argument("--khong-lat", action="store_true", help="Bo phep do co lat ngang.")
    parser.add_argument("--nguong-tim-lai", type=float, default=0.3)
    parser.add_argument("--gioi-han", type=int, default=None, help="Chay thu: chi lay N cap moi loai moi phan.")
    parser.add_argument("--out", default="docs/bao_cao/ket_qua_goc/lfw")
    args = parser.parse_args()
    quiet_opencv_logs()

    thu_muc = project_path(args.lfw)
    nguon = tai(thu_muc) if args.tai else {}
    pairs = thu_muc / "_tai" / "pairs.txt"
    if not pairs.exists() or not (thu_muc / "lfw").is_dir():
        sys.exit(f"Loi: chua co LFW trong {thu_muc}. Chay lai voi --tai.")
    if sha256(pairs) != TEP["pairs.txt"][0]:
        sys.exit("Loi: pairs.txt sai SHA-256.")
    cap, cung, phan = doc_cap(pairs, args.gioi_han)
    ds_anh = sorted({a for c in cap for a in c})
    print(f"{len(cap)} cap, {len(ds_anh)} anh", flush=True)

    s = load_settings()
    face = s["face"]
    fd = face_detector_from_settings(face)
    fd_thap = FaceDetector(face["detector_model"], args.nguong_tim_lai, face["nms_threshold"])
    emb = face_embedder_from_settings(face)
    print("Tim mat...", flush=True)
    dong, tk_mat = tim_mat_tat_ca(ds_anh, thu_muc, fd, fd_thap)
    print(f"   {({k: v for k, v in tk_mat.items() if k != 'loai'})}", flush=True)
    idx = {a: i for i, a in enumerate(ds_anh)}
    i1, i2 = np.array([idx[a] for a, _ in cap]), np.array([idx[b] for _, b in cap])
    chon = np.array([tk_mat["loai"][a] == "mac_dinh" and tk_mat["loai"][b] == "mac_dinh" for a, b in cap])

    kq = {"bat_dau": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "lenh": "python " + " ".join(an_nguon(a) for a in sys.argv),
          "may": thong_tin_may(), "gioi_han": args.gioi_han,
          "nguon_du_lieu": "bản sao figshare mà scikit-learn dùng (ndownloader.figshare.com/files/5976018 và 5976006); trang gốc "
                           "vis-www.cs.umass.edu không phân giải được tên miền ngày 22/12/2026",
          "nguon_tai_lan_nay": nguon, "so_cap": len(cap), "so_cap_cung": int(cung.sum()), "yunet": face["detector_model"],
          "nguong_tim": face["score_threshold"], "nguong_tim_lai": args.nguong_tim_lai,
          "tim_mat": {k: v for k, v in tk_mat.items() if k != "loai"}, "ket_qua": [], "lech_can": {},
          "thoi_gian": {"Tìm mặt (YuNet)": tk_mat["giay"]}}
    for ma in args.recognizer:
        if ma == "sface":
            rec, ten = SFaceRecognizer(emb), "SFace"
        elif ma == "w600k_r50":
            rec = tao_w600k(args.engine, face.get("threads", 4))
            ten = f"w600k_r50 (buffalo_l; {'OpenVINO' if args.engine == 'openvino' else 'ONNX Runtime'})"
        else:
            rec = AuraFaceRecognizer(face.get("auraface_model") or project_path(AURAFACE), args.engine, face.get("threads", 4),
                                     kenh=args.auraface_kenh)
            ten = (f"AuraFace ({'OpenVINO' if args.engine == 'openvino' else 'ONNX Runtime'}"
                   + ("" if args.auraface_kenh == KENH else f", kênh {args.auraface_kenh.upper()}") + ")")
        print(f"{ten}: lay vector...", flush=True)
        vec, them = lay_vector(rec, ds_anh, thu_muc, dong, emb, args.cach_can, not args.khong_lat)
        kq["lech_can"] = them["lech_anh_so_voi_alignCrop"]
        kq["thoi_gian"][f"Vector {ten} ({len(vec)} cách)"] = them["giay"]
        cau_hinh = [((c, lat), (v[i1] * v[i2]).sum(1)) for (c, lat), v in vec.items()]
        for c in args.cach_can:  # lat MOT PHIA (nhu bat lat o cong): anh 1 lat + cong, anh 2 khong lat (nhu mau da luu)
            if (c, True) in vec:
                cau_hinh.append(((c, "mot_phia"), (vec[(c, True)][i1] * vec[(c, False)][i2]).sum(1)))
        for (c, lat), sc in cau_hinh:
            cs = chi_so(sc, cung, phan, chon)
            kq["ket_qua"].append({"ma": ma, "mo_hinh": ten, "cach_can": c, "lat": lat, "chi_so": cs})
            print(f"   {ten} | {c} | lat={lat}: {pt(cs['chinh_xac']['tb'])} +- {pt(cs['chinh_xac']['dlc'])}, "
                  f"AUC {cs['auc']:.4f}, d' {cs['d']:.2f}", flush=True)
        del vec, rec

    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d_%H%M%S')}_danh_gia_lfw"
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    viet_bao_cao(stem.with_suffix(".md"), kq)
    print(f"Xong. Ket qua: {stem.with_suffix('.md')}")


if __name__ == "__main__":
    main()
