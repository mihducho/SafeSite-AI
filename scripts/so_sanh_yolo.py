"""So sanh 3 mo hinh bao ho tren tap anh phong lab da gan nhan (DA4 D3, bang 1-5).

  .venv\\Scripts\\python.exe scripts\\so_sanh_yolo.py --tap data\\lab_test

Doi so lop cua nhan sang so lop cua tung mo hinh THEO TEN (thu muc tam) roi model.val().
Don vi phan tich la VIDEO (video, canh lay tu <tap>\\danh_sach_anh.csv): khoang tin cay chinh lay lai theo video.
YOLO26 co hai dau ra, cham ca hai. CHINH THUC = dau ra ma YoloDetector dung luc chay that (hien la khong NMS): chi dau ra nay vao
bang hieu Recall va bang nguong de xuat. Dau ra kia ghi "(co NMS)", chi de so o bang 6. Ghi docs/bao_cao/ket_qua_goc/so_sanh_yolo_<ngay>.md va .csv. Chi de xuat, khong sua cau hinh.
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
from src.evaluation.tap_lab import LOP, doc_tap, doi_sang_mo_hinh, sang_xyxy, video_va_canh  # noqa: E402

MO_HINH = ["ppe_s", "ppe_26s", "ppe_26s_sh17"]
UNG_VIEN = "ppe_26s_sh17"
CONF, CONF_THAP = 0.35, 0.10
CO_NMS = " (có NMS)"  # hau to ten cua dau ra thu hai cua YOLO26
QUET = [round(0.10 + 0.05 * i, 2) for i in range(13)]  # 0,10 -> 0,70


def so(x, n=3) -> str:
    return "–" if x is None or x != x else f"{x:.{n}f}".replace(".", ",")


def khoang(k) -> str:
    return "–" if k is None else f"[{so(k[0])}; {so(k[1])}]"



def cot_ktc(video, anh) -> dict:
    """Cot CSV cua hai khoang tin cay: theo video (ban chinh) va theo anh (de so)."""
    return {f"ktc_{ten}_{dau}": k and k[i] for ten, k in (("video", video), ("anh", anh)) for i, dau in enumerate(("duoi", "tren"))}


def them_dau_ra_nms(dets: dict, tao_lai) -> dict:
    """Sau moi YOLO26 (predict_kw co nms=False), them ban thu hai chay dau ra thuong + NMS. YOLO11 chi co mot dau ra: giu nguyen.
    tao_lai(ten) -> YoloDetector moi: khong dung chung mo hinh, vi Ultralytics nho dau ra da chon o lan chay dau."""
    kq = {}
    for ten, det in dets.items():
        kq[ten] = det
        if "nms" in det.predict_kw:
            kq[ten + CO_NMS] = tao_lai(ten)
            del kq[ten + CO_NMS].predict_kw["nms"]
    return kq


def f1(d) -> float | None:
    tp, fp, fn = d
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None


def nguong_tot(quet: dict, lop: str) -> float | None:
    """conf co F1 lon nhat (bang nhau thi lay nguong thap). quet: {conf: ket qua dem()}."""
    ds = [(f1(quet[c][lop].sum(0)), -c) for c in quet]
    ds = [x for x in ds if x[0] is not None]
    return -max(ds)[1] if ds else None


def bang_hai_dau_ra(ten: str, m: dict, quet: dict, n: int, cum=None) -> list[str]:
    """Dong bang 6 cho mot YOLO26. F1 o nguong tot nhat RIENG cua tung dau ra: diem tin cay hai dau ra khac thang do."""
    md = []
    for t in LOP:
        a, b = quet[ten], quet[ten + CO_NMS]
        ca, cb = nguong_tot(a, t), nguong_tot(b, t)
        if ca is None or cb is None:
            md.append(f"| {ten} | {t} |" + " – |" * 6)
            continue
        x, y = a[ca][t], b[cb][t]

        def hieu(w, x=x, y=y):
            p, q = f1(w @ y), f1(w @ x)
            return None if p is None or q is None else p - q
        k = bootstrap(hieu, n, cum=cum)
        md.append(f"| {ten} | {t} | {so(m[ten][t] and m[ten][t][0])} | {so(m[ten + CO_NMS][t] and m[ten + CO_NMS][t][0])} | "
                  f"{so(f1(x.sum(0)))} ({so(ca, 2)}) | {so(f1(y.sum(0)))} ({so(cb, 2)}) | {so(hieu(np.ones(n)))} | {khoang(k)} |")
    return md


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


def bang_theo_video(video: np.ndarray, canh: np.ndarray, dems: dict) -> tuple[list[str], list[dict]]:
    """Bang 3: moi video mot nhom dong, them dong gop cho canh co tu 2 video tro len. dems: {mo hinh: ket qua dem()}."""
    nhom = [(v, video == v) for v in dict.fromkeys(video)]
    nhom += [(f"gộp cảnh {c}", canh == c) for c in dict.fromkeys(canh) if len(set(video[canh == c])) > 1]
    md, ghi = [], []
    for ten_nhom, chon in nhom:
        for ten, d in dems.items():
            k = {t: d[t][chon].sum(0) for t in LOP}
            r = {t: p_r(*k[t])[1] for t in LOP}
            md.append(f"| {ten_nhom} | {chon.sum()} | " + " | ".join(str(int(k[t][0] + k[t][2])) for t in LOP) + f" | {ten} | "
                      + " | ".join(so(r[t]) for t in LOP) + f" | {int(k['Hardhat'][1])} | {int(k['Safety-Vest'][1])} |")
            for t in LOP:
                ghi += [{"video": ten_nhom, "mo_hinh": ten, "lop": t, "chi_so": cs, "gia_tri": v} for cs, v in
                        (("so box that", int(k[t][0] + k[t][2])), ("R", r[t]), ("bao sai", int(k[t][1])))]
    return md, ghi


def gioi_han() -> list[str]:
    """Muc 'Gioi han cua tap lab'; tham so xoay / nghieng doc tu args.yaml that cua tung mo hinh."""
    md = ["## Giới hạn của tập lab", "",
          "- 1 buổi (28/12/2026), 1 vị trí camera, 1 nhóm 4–5 người mặc cùng quần áo. Không có đèn yếu, không có mũ lưỡi trai.",
          "- Chỉ có 8 video nên khoảng tin cậy theo video rộng. Không thu hẹp bằng cách dùng khoảng theo ảnh: các ảnh trong một video "
          "rất giống nhau, coi chúng là độc lập thì khoảng hẹp giả.",
          "- Camera đặt cao ở góc phòng, chúc mạnh, người trong hình nghiêng chéo. Đây là giới hạn của tập lab, không phải lỗi của một mô "
          "hình. Tham số tăng cường ảnh khi train (`args.yaml`):", ""]
    for m in MO_HINH:
        tep = ROOT / "weights" / m / "args.yaml"
        ts = yaml.safe_load(tep.read_text(encoding="utf-8")) if tep.is_file() else {}
        md.append(f"  - `{m}`: " + ", ".join(f"`{k}={ts.get(k, '?')}`" for k in ("degrees", "shear", "perspective")))
    return md + [""]


def cham_tap(ten_tap: str, tap: list, video: np.ndarray, canh: np.ndarray, dets: dict, thu_muc_tam: Path) -> tuple[list[str], list[dict]]:
    """Bang 1-4, 6 cho mot tap: (dong markdown, dong csv). video, canh: cua tung anh."""
    n = len(tap)
    khung = [cv2.imread(str(a)) for a, _ in tap]
    dap_an = [{t: np.array([sang_xyxy(b, k.shape[1], k.shape[0]) for ten, b in nhan if ten == t]).reshape(-1, 4) for t in LOP}
              for k, (_, nhan) in zip(khung, tap)]
    so_box = {t: sum(len(g[t]) for g in dap_an) for t in LOP}
    md = [f"## Tập `{ten_tap}`", "", f"{n} ảnh từ {len(set(video))} video; số box đáp án: " + ", ".join(f"{t} {so_box[t]}" for t in LOP) + ".", ""]
    ghi, dems, thap, maps = [], {}, {}, {}
    md += ["### Bảng 1. mAP (model.val, 3 lớp dùng)", "", "| Mô hình | " + " | ".join(f"{t} mAP50 | {t} mAP50-95" for t in LOP)
           + " | TB mAP50 | TB mAP50-95 |", "|---" * 9 + "|"]
    for ten, det in dets.items():
        m = cham_map(det, tap, thu_muc_tam / f"{ten_tap}_{len(maps)}")
        maps[ten] = m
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

    md += ["", f"### Bảng 2. Tại conf = {so(CONF, 2)}, IoU ≥ 0,5", "",
           "KTC = khoảng tin cậy 95%, bootstrap 1.000 lần. **Bản chính là KTC theo video** (lấy lại cả video, ảnh của một video đi cùng "
           f"nhau); KTC theo ảnh chỉ để so. Chỉ có {len(set(video))} video nên khoảng rộng.", "",
           "| Mô hình | Lớp | P | KTC P theo video | KTC P theo ảnh | R | KTC R theo video | KTC R theo ảnh | Đúng | Báo sai | Sót |",
           "|---" * 11 + "|"]
    for ten, d in dems.items():
        for t in LOP:
            m = d[t]
            p, r = p_r(*m.sum(0))
            kp, kr = ([bootstrap(lambda w, i=i: p_r(*(w @ m))[i], n, cum=c) for c in (video, None)] for i in (0, 1))
            md.append(f"| {ten} | {t} | {so(p)} | {khoang(kp[0])} | {khoang(kp[1])} | {so(r)} | {khoang(kr[0])} | {khoang(kr[1])} | " + " | ".join(str(int(x)) for x in m.sum(0)) + " |")
            for cs, v, k in (("P", p, kp), ("R", r, kr)):
                ghi.append({"tap": ten_tap, "mo_hinh": ten, "lop": t, "chi_so": cs, "gia_tri": v, **cot_ktc(*k)})
    md += ["", "Hiệu số tính ghép cặp: mỗi lần lấy lại, mọi mô hình dùng cùng một bộ video.", "",
           "| Hiệu Recall Hardhat | Giá trị | KTC theo video | Chứa 0? | KTC theo ảnh |", "|---|---|---|---|---|"]
    if UNG_VIEN in dems:
        for ten in dems:
            if ten == UNG_VIEN or ten.endswith(CO_NMS):  # chi so cac dau ra chinh thuc
                continue
            x, y = dems[UNG_VIEN]["Hardhat"], dems[ten]["Hardhat"]

            def hieu(w, x=x, y=y):
                a, b = p_r(*(w @ x))[1], p_r(*(w @ y))[1]
                return None if a is None or b is None else a - b
            k, ka, v = bootstrap(hieu, n, cum=video), bootstrap(hieu, n), hieu(np.ones(n))
            md.append(f"| {UNG_VIEN} − {ten} | {so(v)} | {khoang(k)} | " + ("–" if k is None else "có" if k[0] <= 0 <= k[1] else "không")
                      + f" | {khoang(ka)} |")
            ghi.append({"tap": ten_tap, "mo_hinh": f"{UNG_VIEN} - {ten}", "lop": "Hardhat", "chi_so": "hieu R", "gia_tri": v,
                        **cot_ktc(k, ka)})

    md += ["", f"### Bảng 3. Theo từng video (conf {so(CONF, 2)})", "",
           "| Video | Số ảnh | " + " | ".join(f"Box thật {t}" for t in LOP) + " | Mô hình | " + " | ".join(f"R {t}" for t in LOP)
           + " | Hardhat báo sai | Safety-Vest báo sai |", "|---" * 11 + "|"]
    m, g = bang_theo_video(video, canh, dems)
    md += m
    ghi += [{"tap": ten_tap, **r} for r in g]
    md += ["", "Báo sai = box không khớp nhãn nào cùng lớp (IoU ≥ 0,5). Nhãn gán theo vật: mũ bảo hộ cầm tay, áo phản quang vắt vai "
           "hay để trên bàn đều có nhãn, nên phát hiện chúng là đúng; mũ bảo hiểm xe máy, mũ lưỡi trai, nón, áo cam / vàng thường "
           "không có nhãn, nên nhận nhầm chúng là báo sai. Quan trọng nhất ở cảnh `de_nham`. "
           "Recall `Person` theo từng video cho biết góc camera ảnh hưởng tới đâu."]

    quet = {ten: {c: dem(d, dap_an, c) for c in QUET} for ten, d in thap.items()}
    if UNG_VIEN in thap:
        md += ["", f"### Bảng 4. Ngưỡng đề xuất cho `{UNG_VIEN}` (F1 lớn nhất, quét 0,10–0,70 bước 0,05; chỉ đề xuất)", "",
               "| Lớp | conf | F1 | P | R |", "|---|---|---|---|---|"]
        for t in LOP:
            c = nguong_tot(quet[UNG_VIEN], t)
            d = None if c is None else quet[UNG_VIEN][c][t].sum(0)
            tot = None if c is None else (c, f1(d), *p_r(*d))
            md.append(f"| {t} | " + (" | ".join([so(tot[0], 2), *(so(x) for x in tot[1:])]) if tot else "– | – | – | –") + " |")
        md.append("\nNgưỡng này chọn trên chính tập chấm điểm nên lạc quan; không dùng để báo cáo độ chính xác. Chỉ tính trên đầu ra "
                  "chính thức (cùng đầu ra lúc chạy thật): không dùng ngưỡng này cho đầu ra kia.")
    hai = [ten for ten in dets if ten + CO_NMS in dets]
    if hai:
        md += ["", "### Bảng 6. Hai đầu ra của YOLO26", "",
               "| Mô hình | Lớp | mAP50 không NMS | mAP50 có NMS | F1 lớn nhất không NMS (conf) | F1 lớn nhất có NMS (conf) | "
               "Hiệu F1 (có − không) | KTC theo video |", "|---" * 8 + "|"]
        for ten in hai:
            md += bang_hai_dau_ra(ten, maps, quet, n, video)
        md += ["", "Đầu ra **chính thức là không NMS**: chấm, chọn ngưỡng và chạy thật đều dùng nó. Chỉ đề xuất đổi khi có NMS hơn rõ: "
               "KTC của hiệu F1 nằm hẳn trên 0 ở `Hardhat` hoặc `Safety-Vest`, và không lớp nào kém rõ. Đổi thì phải đổi cả ba chỗ: "
               "`YoloDetector`, bản xuất OpenVINO, và chọn lại ngưỡng. Không so hai đầu ra tại cùng conf 0,35 (bảng 2, 3) để kết luận, "
               "vì điểm tin cậy của chúng khác thang đo."]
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
        cac_tap = {}
        for t in a.tap:
            tap = doc_tap(t)
            cac_tap[t.name] = tap, *video_va_canh(t, [p for p, _ in tap])
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"Lỗi: {e}")
    dets = them_dau_ra_nms({m: tao(s, m, "pytorch") for m in a.mo_hinh}, lambda m: tao(s, m, "pytorch"))
    md = [f"# So sánh mô hình bảo hộ trên tập ảnh phòng lab ({datetime.now():%d/%m/%Y %H:%M})", "",
          f"Tên mô hình không ghi gì thêm = đầu ra **chính thức** (đang chạy thật). `{CO_NMS.strip()}` = đầu ra thứ hai của YOLO26, chỉ để so.", ""]
    if a.chay_thu:
        md += ["**CHẠY THỬ SCRIPT: nhãn không do người gán. Không dùng các số dưới đây.**", ""]
    ghi = []
    with tempfile.TemporaryDirectory() as tam:
        for ten, (tap, video, canh) in cac_tap.items():
            m, g = cham_tap(ten, tap, video, canh, dets, Path(tam))
            md, ghi = md + m, ghi + g
    md += gioi_han()
    md += bang_cong_khai(ROOT / "docs/bao_cao/ket_qua_goc/so_sanh_mo_hinh_sh17.csv")
    a.ra.mkdir(parents=True, exist_ok=True)
    goc = a.ra / f"so_sanh_yolo_{datetime.now():%Y%m%d}"
    goc.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(goc.with_suffix(".csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, ["tap", "video", "mo_hinh", "lop", "chi_so", "gia_tri", *cot_ktc(None, None)])
        w.writeheader()
        w.writerows(ghi)
    print("\n".join(md), f"\nĐã ghi {goc}.md và .csv")


if __name__ == "__main__":
    main()
