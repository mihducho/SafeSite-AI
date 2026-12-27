"""So sanh 3 mo hinh bao ho tren tap anh phong lab da gan nhan (DA4 D3, bang 1-5).

  .venv\\Scripts\\python.exe scripts\\so_sanh_yolo.py --tap data\\lab_test data\\lab_test_phong_hoc

Doi so lop cua nhan sang so lop cua tung mo hinh THEO TEN (thu muc tam) roi model.val(). YOLO26 cham bang dau ra khong
NMS, dung nhu luc chay that. Ghi docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngay>.md va .csv. Chi de xuat, khong sua cau hinh.
"""
import argparse
import csv
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.ghep_box import bootstrap, ghep, p_r  # noqa: E402
from src.evaluation.tap_lab import LOP, canh_cua_anh, doc_tap, doi_sang_mo_hinh, sang_xyxy  # noqa: E402

MO_HINH = ["ppe_s", "ppe_26s", "ppe_26s_sh17"]
UNG_VIEN = "ppe_26s_sh17"
CONF, CONF_THAP = 0.35, 0.10
QUET = [round(0.10 + 0.05 * i, 2) for i in range(13)]  # 0,10 -> 0,70


def so(x, n=3) -> str:
    return "–" if x is None or x != x else f"{x:.{n}f}".replace(".", ",")


def khoang(k) -> str:
    return "–" if k is None else f"[{so(k[0])}; {so(k[1])}]"


def cham_map(det, tap: list, tam: Path) -> dict:
    """model.val() tren tap da doi so lop. {lop: (mAP50, mAP50-95)}; lop khong co box nao trong dap an -> None."""
    for con in ("images", "labels"):
        (tam / con).mkdir(parents=True)
    for i, (anh, nhan) in enumerate(tap):
        shutil.copy(anh, tam / "images" / f"{i:05d}{anh.suffix}")
        (tam / "labels" / f"{i:05d}.txt").write_text("\n".join(doi_sang_mo_hinh(nhan, det.names)), encoding="utf-8")
    (tam / "data.yaml").write_text(yaml.safe_dump({"path": str(tam), "train": "images", "val": "images",
                                                   "names": dict(det.names)}, allow_unicode=True), encoding="utf-8")
    kq = det.model.val(data=str(tam / "data.yaml"), imgsz=640, batch=1, device="cpu", workers=0, plots=False, verbose=False,
                       classes=det.classes, project=str(tam), name="val", **({"nms": False} if "nms" in det.predict_kw else {}))
    theo_so = {int(k): (float(kq.box.ap50[i]), float(kq.box.ap[i])) for i, k in enumerate(kq.box.ap_class_index)}
    return {ten: theo_so.get(k) for k, ten in det.names.items() if ten in LOP}


def dem(du_doan: list, tap_xyxy: list, conf: float) -> dict:
    """{lop: mang (so anh, 3) tp, fp, fn} tai mot nguong. du_doan[i] = {lop: (xyxy, diem)}."""
    kq = {t: np.zeros((len(tap_xyxy), 3)) for t in LOP}
    for i, (d, g) in enumerate(zip(du_doan, tap_xyxy)):
        for t in LOP:
            x, c = d[t]
            giu = c >= conf
            tp = int((ghep(x[giu], c[giu], g[t]) >= 0).sum())
            kq[t][i] = tp, giu.sum() - tp, len(g[t]) - tp
    return kq


def cham_tap(ten_tap: str, tap: list, dets: dict, thu_muc_tam: Path) -> tuple[list[str], list[dict]]:
    """Bang 1-4 cho mot tap: (dong markdown, dong csv)."""
    n = len(tap)
    khung = [cv2.imread(str(a)) for a, _ in tap]
    dap_an = [{t: np.array([sang_xyxy(b, k.shape[1], k.shape[0]) for ten, b in nhan if ten == t]).reshape(-1, 4) for t in LOP}
              for k, (_, nhan) in zip(khung, tap)]
    so_box = {t: sum(len(g[t]) for g in dap_an) for t in LOP}
    md = [f"## Tập `{ten_tap}`", "", f"{n} ảnh; số box đáp án: " + ", ".join(f"{t} {so_box[t]}" for t in LOP) + ".", ""]
    ghi, dems, thap = [], {}, {}
    md += ["### Bảng 1. mAP (model.val, 3 lớp dùng)", "", "| Mô hình | " + " | ".join(f"{t} mAP50 | {t} mAP50-95" for t in LOP)
           + " | TB mAP50 | TB mAP50-95 |", "|---" * 9 + "|"]
    for ten, det in dets.items():
        m = cham_map(det, tap, thu_muc_tam / f"{ten_tap}_{ten}")
        co = [v for v in m.values() if v]
        tb = [float(np.mean([v[i] for v in co])) if co else None for i in (0, 1)]
        md.append(f"| {ten} | " + " | ".join(f"{so(v[0] if v else None)} | {so(v[1] if v else None)}" for v in (m[t] for t in LOP))
                  + f" | {so(tb[0])} | {so(tb[1])} |")
        for t in LOP:
            for i, cs in enumerate(("mAP50", "mAP50-95")):
                ghi.append({"tap": ten_tap, "mo_hinh": ten, "lop": t, "chi_so": cs, "gia_tri": m[t][i] if m[t] else ""})
        thap[ten] = []
        for k in khung:
            d = det(k)
            lop = np.array([det.names[int(c)] for c in d.cls], dtype=object)
            thap[ten].append({t: (d.xyxy[lop == t], d.conf[lop == t]) for t in LOP})
        dems[ten] = dem(thap[ten], dap_an, CONF)

    md += ["", f"### Bảng 2. Tại conf = {so(CONF, 2)}, IoU ≥ 0,5 (khoảng tin cậy 95%, bootstrap 1.000 lần theo ảnh)", "",
           "| Mô hình | Lớp | P | KTC P | R | KTC R | Đúng | Báo sai | Sót |", "|---" * 9 + "|"]
    for ten, d in dems.items():
        for t in LOP:
            m = d[t]
            p, r = p_r(*m.sum(0))
            kp, kr = (bootstrap(lambda w, i=i: p_r(*(w @ m))[i], n) for i in (0, 1))
            md.append(f"| {ten} | {t} | {so(p)} | {khoang(kp)} | {so(r)} | {khoang(kr)} | " + " | ".join(str(int(x)) for x in m.sum(0)) + " |")
            for cs, v, k in (("P", p, kp), ("R", r, kr)):
                ghi.append({"tap": ten_tap, "mo_hinh": ten, "lop": t, "chi_so": cs, "gia_tri": v,
                            "ktc_duoi": k and k[0], "ktc_tren": k and k[1]})
    md += ["", "| Hiệu Recall Hardhat | Giá trị | KTC 95% | Chứa 0? |", "|---|---|---|---|"]
    if UNG_VIEN in dems:
        for ten in dems:
            if ten == UNG_VIEN:
                continue
            x, y = dems[UNG_VIEN]["Hardhat"], dems[ten]["Hardhat"]

            def hieu(w, x=x, y=y):
                a, b = p_r(*(w @ x))[1], p_r(*(w @ y))[1]
                return None if a is None or b is None else a - b
            k, v = bootstrap(hieu, n), hieu(np.ones(n))
            md.append(f"| {UNG_VIEN} − {ten} | {so(v)} | {khoang(k)} | " + ("–" if k is None else "có" if k[0] <= 0 <= k[1] else "không") + " |")
            ghi.append({"tap": ten_tap, "mo_hinh": f"{UNG_VIEN} - {ten}", "lop": "Hardhat", "chi_so": "hieu R", "gia_tri": v,
                        "ktc_duoi": k and k[0], "ktc_tren": k and k[1]})

    canh = np.array([canh_cua_anh(a.stem) for a, _ in tap])
    md += ["", f"### Bảng 3. Theo cảnh (conf {so(CONF, 2)})", "",
           "| Cảnh | Số ảnh | Số người | Mô hình | R Hardhat | R Safety-Vest | Hardhat báo sai | Safety-Vest báo sai |", "|---" * 8 + "|"]
    for c in sorted(set(canh)):
        w = (canh == c).astype(int)
        nguoi = sum(len(g["Person"]) for g, k in zip(dap_an, w) if k)
        for ten, d in dems.items():
            h, v = w @ d["Hardhat"], w @ d["Safety-Vest"]
            md.append(f"| {c} | {w.sum()} | {nguoi} | {ten} | {so(p_r(*h)[1])} | {so(p_r(*v)[1])} | {int(h[1])} | {int(v[1])} |")
    md += ["", "Báo sai = box không khớp nhãn nào cùng lớp (IoU ≥ 0,5). Nhãn gán theo vật: mũ bảo hộ cầm tay, áo phản quang vắt vai "
           "hay để trên bàn đều có nhãn, nên phát hiện chúng là đúng; mũ bảo hiểm xe máy, mũ lưỡi trai, nón, áo cam / vàng thường "
           "không có nhãn, nên nhận nhầm chúng là báo sai. Quan trọng nhất ở cảnh `de_nham` và `trong`."]
    thieu = [c for c in ("de_nham", "trong") if c not in canh]
    if thieu:
        md += ["", f"**Thiếu cảnh bắt buộc:** {', '.join(thieu)}."]

    if UNG_VIEN in thap:
        md += ["", f"### Bảng 4. Ngưỡng đề xuất cho `{UNG_VIEN}` (F1 lớn nhất, quét 0,10–0,70 bước 0,05; chỉ đề xuất)", "",
               "| Lớp | conf | F1 | P | R |", "|---|---|---|---|---|"]
        quet = {c: dem(thap[UNG_VIEN], dap_an, c) for c in QUET}
        for t in LOP:
            tot = None
            for c in QUET:
                tp, fp, fn = quet[c][t].sum(0)
                f1 = 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None
                if f1 is not None and (tot is None or f1 > tot[1]):
                    tot = (c, f1, *p_r(tp, fp, fn))
            md.append(f"| {t} | " + (" | ".join([so(tot[0], 2), *(so(x) for x in tot[1:])]) if tot else "– | – | – | –") + " |")
        md.append("\nNgưỡng này chọn trên chính tập chấm điểm nên lạc quan; không dùng để báo cáo độ chính xác.")
    return md + [""], ghi


def bang_cong_khai(tep: Path) -> list[str]:
    md = ["## Bảng 5 (tham khảo). Bốn tập test công khai", ""]
    if not tep.is_file():
        return md + [f"Chưa có tệp `{tep.name}` trong `docs/bao_cao/ket_qua_goc/`.", ""]
    with open(tep, encoding="utf-8-sig", newline="") as f:
        dong = [r for r in csv.reader(f) if r]
    return md + ["| " + " | ".join(dong[0]) + " |", "|---" * len(dong[0]) + "|", *("| " + " | ".join(r) + " |" for r in dong[1:]), "",
                 "- `test_css`: rò rỉ (94% ảnh trùng ảnh gốc với train của `ppe_s`, `ppe_26s`, và phần bộ cũ trong train của `ppe_26s_sh17`).",
                 "- `test_css_sach`: phần không trùng, chỉ 60 ảnh nên sai số lớn.",
                 "- `test_cppe`, `test_sh17`: cùng nguồn với dữ liệu train của `ppe_26s_sh17` nên thiên vị mô hình này.", ""]


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="So sánh mô hình bảo hộ trên tập ảnh phòng lab")
    ap.add_argument("--tap", nargs="+", type=Path, required=True)
    ap.add_argument("--mo-hinh", nargs="+", default=MO_HINH, choices=MO_HINH)
    ap.add_argument("--ra", type=Path, default=ROOT / "docs/bao_cao/ket_qua_goc")
    ap.add_argument("--chay-thu", action="store_true", help="Ghi rõ trong báo cáo: nhãn không phải người gán, không dùng số")
    a = ap.parse_args()
    from scripts.so_khop_openvino import tao
    s = load_settings()
    s["giam_sat"]["conf"] = CONF_THAP
    try:
        cac_tap = {t.name: doc_tap(t) for t in a.tap}
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"Lỗi: {e}")
    dets = {m: tao(s, m, "pytorch") for m in a.mo_hinh}
    md = [f"# So sánh mô hình bảo hộ trên tập ảnh phòng lab ({datetime.now():%d/%m/%Y %H:%M})", ""]
    if a.chay_thu:
        md += ["**CHẠY THỬ SCRIPT: nhãn không do người gán. Không dùng các số dưới đây.**", ""]
    ghi = []
    with tempfile.TemporaryDirectory() as tam:
        for ten, tap in cac_tap.items():
            m, g = cham_tap(ten, tap, dets, Path(tam))
            md, ghi = md + m, ghi + g
    md += bang_cong_khai(ROOT / "docs/bao_cao/ket_qua_goc/so_sanh_mo_hinh_sh17.csv")
    a.ra.mkdir(parents=True, exist_ok=True)
    goc = a.ra / f"so_sanh_yolo_{datetime.now():%Y%m%d}"
    goc.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(goc.with_suffix(".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["tap", "mo_hinh", "lop", "chi_so", "gia_tri", "ktc_duoi", "ktc_tren"])
        w.writeheader()
        w.writerows(ghi)
    print("\n".join(md), f"\nĐã ghi {goc}.md và .csv")


if __name__ == "__main__":
    main()
