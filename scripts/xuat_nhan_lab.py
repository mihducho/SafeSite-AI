"""Xuat dap an da Submit trong Label Studio ra data/lab_test/labels de cham diem (DA4 D2 -> D3).

  .venv\\Scripts\\python.exe scripts\\xuat_nhan_lab.py
  .venv\\Scripts\\python.exe scripts\\so_sanh_yolo.py --tap data\\lab_test

Chi DOC co so du lieu cua Label Studio, chay lai bao nhieu lan cung duoc (moi lan ghi de labels). Bao ro bao nhieu anh con y nguyen
khung nhap may tao: chua soat thi khong duoc ghi trong bao cao la "dap an do nguoi kiem tra".
"""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.config import ROOT  # noqa: E402
from src.evaluation.tap_lab import DUOI_ANH, LOP  # noqa: E402

CSDL = Path(r"C:\label_studio\du_lieu\label_studio.sqlite3")


def box_cua(ket_qua: list[dict], ten_anh: str) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Ket qua Label Studio -> [(ten lop, (x1, y1, x2, y2) phan tram)], cat theo mep anh."""
    kq = []
    for r in ket_qua:
        if r.get("type") != "rectanglelabels":
            continue
        v = r["value"]
        nhan = v.get("rectanglelabels") or []
        if len(nhan) != 1 or nhan[0] not in LOP:
            raise ValueError(f"{ten_anh}: có khung chưa chọn nhãn hoặc nhãn lạ {nhan}")
        if v.get("rotation"):
            raise ValueError(f"{ten_anh}: có khung bị xoay, hãy vẽ lại khung thẳng")
        x1, y1 = max(0.0, v["x"]), max(0.0, v["y"])
        x2, y2 = min(100.0, v["x"] + v["width"]), min(100.0, v["y"] + v["height"])
        if x2 <= x1 or y2 <= y1:
            raise ValueError(f"{ten_anh}: có khung rỗng, hãy xoá khung đó")
        kq.append((nhan[0], (x1, y1, x2, y2)))
    return kq


def dong_yolo(box: list[tuple[str, tuple]]) -> str:
    return "\n".join(f"{LOP.index(t)} {(x1 + x2) / 200:.6f} {(y1 + y2) / 200:.6f} {(x2 - x1) / 100:.6f} {(y2 - y1) / 100:.6f}"
                     for t, (x1, y1, x2, y2) in box)


def doc_dap_an(csdl: Path, du_an: str) -> dict[str, tuple[list, bool]]:
    """{ten anh: (box, con y nguyen khung nhap?)} cua cac anh da Submit."""
    kq = {}
    with closing(sqlite3.connect(f"{csdl.as_uri()}?mode=ro", uri=True)) as c:
        nv = c.execute("SELECT t.id, t.data FROM task t JOIN project p ON p.id = t.project_id WHERE p.title = ?", (du_an,)).fetchall()
        if not nv:
            raise ValueError(f"Label Studio không có project '{du_an}' hoặc project chưa có ảnh")
        for ma, du_lieu in nv:
            ten = unquote(json.loads(du_lieu)["image"]).replace("\\", "/").split("/")[-1]
            da = c.execute("SELECT result FROM task_completion WHERE task_id = ? AND was_cancelled = 0", (ma,)).fetchall()
            if not da:
                continue
            if len(da) > 1 or ten in kq:
                raise ValueError(f"{ten}: có nhiều hơn 1 đáp án, hãy xoá bớt trong Label Studio")
            box = box_cua(json.loads(da[0][0]), ten)
            nhap = [box_cua(json.loads(r), ten) for r, in c.execute("SELECT result FROM prediction WHERE task_id = ?", (ma,))]
            tron = [sorted((t, tuple(round(x, 2) for x in b)) for t, b in n) for n in [box, *nhap]]
            kq[ten] = box, tron[0] in tron[1:]
    return kq


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Xuất đáp án từ Label Studio ra định dạng YOLO")
    ap.add_argument("--tap", type=Path, default=ROOT / "data/lab_test")
    ap.add_argument("--du-an", default="lab_test_115", help="Tên project trong Label Studio")
    ap.add_argument("--csdl", type=Path, default=CSDL)
    a = ap.parse_args()
    if not a.csdl.is_file():
        sys.exit(f"Lỗi: không thấy dữ liệu Label Studio ở {a.csdl}")
    try:
        dap_an = doc_dap_an(a.csdl, a.du_an)
    except ValueError as e:
        sys.exit(f"Lỗi: {e}")
    anh = {p.name for p in (a.tap / "images").glob("*") if p.suffix.lower() in DUOI_ANH}
    if set(dap_an) != anh:
        thieu, la = sorted(anh - set(dap_an)), sorted(set(dap_an) - anh)
        sys.exit(f"Lỗi: {len(thieu)} ảnh chưa Submit, {len(la)} ảnh lạ. Vd: {', '.join((thieu + la)[:8])}")
    nhan = a.tap / "labels"
    nhan.mkdir(exist_ok=True)
    for ten, (box, _) in dap_an.items():
        (nhan / f"{Path(ten).stem}.txt").write_text(dong_yolo(box), encoding="utf-8")
    (a.tap / "classes.txt").write_text("\n".join(LOP) + "\n", encoding="utf-8")
    tong = {t: sum(k == t for box, _ in dap_an.values() for k, _ in box) for t in LOP}
    print(f"Đã xuất {len(dap_an)} ảnh vào {nhan}: " + ", ".join(f"{t} {n}" for t, n in tong.items()))
    y_nguyen = sum(g for _, g in dap_an.values())
    print(f"Ảnh đã sửa khung: {len(dap_an) - y_nguyen}. Ảnh giữ y nguyên khung nháp máy tạo: {y_nguyen}.")


if __name__ == "__main__":
    main()
