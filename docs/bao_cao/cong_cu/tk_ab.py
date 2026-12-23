"""Tong hop 3 lan danh gia A, B tu ket_qua.csv that (dung lai ham sweep cua src/evaluation/face_eval.py). In JSON + bang de ghi vao tai lieu."""
import csv
import json
import re
import statistics as st
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(ROOT))
from src.evaluation.face_eval import FaceRound, decide_at, outcome, sweep  # noqa: E402

HERE = Path(__file__).resolve().parent
log = (HERE / "danh_gia_ab.log").read_text(encoding="utf-8", errors="replace")
dirs = re.findall(r"^Ket qua: (.+)$", log, re.M)
assert len(dirs) == 3, dirs
RUN = dict(zip(("AB", "A", "B"), (Path(d.strip()) for d in dirs)))
THRESH = [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60]
NHOM = {"Có mũ bảo hộ": ("du_do", "mu_trang", "ao_cam", "ao_xanh", "thieu_ao"), "Không mũ": ("thieu_mu", "thieu_ca_hai"),
        "Mũ lưỡi trai": ("mu_luoi_trai",), "Mũ bảo hiểm xe máy": ("mubaohiem",), "Nón lá": ("non_la",)}


def doc(k):
    with open(RUN[k] / "ket_qua.csv", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def so(x):
    return float(x) if x not in ("", None) else None


def tk(v):
    v = [x for x in v if x is not None]
    return {"n": len(v), "tb": round(st.fmean(v), 3), "min": round(min(v), 3), "max": round(max(v), 3), "tv": round(st.median(v), 3)} if v else {"n": 0}


def fr(rows):
    return [FaceRound(r["ten_file"], r["nguoi"], r["gan_nhat"] or None, so(r["diem"]), so(r["diem_thu_hai"])) for r in rows]


ab, a_only, b_only = doc("AB"), doc("A"), doc("B")
kq = {"thu_muc": {k: v.name for k, v in RUN.items()}}
thu = [r for r in ab if r["nguoi"]]
kq["so_video_tinh"] = {"AB": len(thu), "khong_xet": len(ab) - len(thu), "nguoi": dict(Counter(r["nguoi"] for r in thu))}
kq["sweep_AB"] = sweep(fr(ab), THRESH, 0.05, {"A", "B"})
kq["sweep_chi_A"] = sweep(fr(a_only), THRESH, 0.05, {"A"})
kq["sweep_chi_B"] = sweep(fr(b_only), THRESH, 0.05, {"B"})
cung, khac, theo_nguoi = [], [], {"A": [], "B": []}
for r in thu:
    d1, d2 = so(r["diem"]), so(r["diem_thu_hai"])
    if r["gan_nhat"] == r["nguoi"]:
        c, k = d1, d2
    else:
        c, k = d2, d1
    cung.append(c), khac.append(k), theo_nguoi[r["nguoi"]].append(c)
la = [so(r["diem"]) for r in a_only if r["nguoi"] == "B"] + [so(r["diem"]) for r in b_only if r["nguoi"] == "A"]
kq["diem"] = {"cung_nguoi": tk(cung), "khac_nguoi_khi_ca_2_dang_ky": tk(khac), "nguoi_la_chi_1_dang_ky": tk(la),
              "cung_nguoi_A": tk(theo_nguoi["A"]), "cung_nguoi_B": tk(theo_nguoi["B"])}
bins = [(i / 10, (i + 1) / 10) for i in range(0, 9)]
kq["phan_bo"] = [{"khoang": f"{lo:.1f}–{hi:.1f}", "cung_nguoi": sum(lo <= x < hi for x in cung if x is not None), "khac_nguoi": sum(lo <= x < hi for x in khac if x is not None),
                  "nguoi_la": sum(lo <= x < hi for x in la if x is not None)} for lo, hi in bins]
kq["khoang_cach"] = {"cung_thap_nhat": min(x for x in cung if x is not None), "khac_cao_nhat": max(x for x in khac if x is not None),
                     "la_cao_nhat": max(x for x in la if x is not None)}
rows_nhom = []
for ten, ds in NHOM.items():
    rr = [r for r in thu if r["dieu_kien"] in ds]
    c = [so(r["diem"]) if r["gan_nhat"] == r["nguoi"] else so(r["diem_thu_hai"]) for r in rr]
    o = Counter(outcome(f.nguoi, decide_at(f, 0.40, 0.05), {"A", "B"}) for f in fr(rr))
    rows_nhom.append({"nhom": ten, "dieu_kien": ", ".join(ds), "so_luot": len(rr), "dung": o["dung"], "nham": o["nham"], "khong_nhan_ra": o["khong_nhan_ra"], "diem": tk(c)})
kq["theo_mu"] = rows_nhom
kq["sai_o_040"] = [{"video": r["ten_file"], "nguoi": r["nguoi"], "kq": r["ket_qua_nhan_dien"], "gan_nhat": r["gan_nhat"], "diem": r["diem"], "thu_hai": r["diem_thu_hai"]} for r in thu if r["ket_qua_nhan_dien"] != "dung"]
kq["la_bi_nhan_nham_040"] = [{"video": r["ten_file"], "dang_ky": k, "diem": r["diem"]} for k, rows in (("A", a_only), ("B", b_only)) for r in rows if r["ket_qua_nhan_dien"] == "la_bi_nhan_nham"]
kq["bao_ho"] = {}
for k, rows in (("AB", ab), ("A", a_only), ("B", b_only)):
    kq["bao_ho"][k] = {"truoc": sum(int(r["dung_bao_ho"]) for r in rows), "sau": sum(int(r["dung"]) for r in rows), "tong": len(rows)}
kq["so_khung_tb"] = round(st.fmean(int(r["so_khung"]) for r in ab), 1)
(HERE / "tk_ab.json").write_text(json.dumps(kq, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(kq, ensure_ascii=False)[:6000])
