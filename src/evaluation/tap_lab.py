"""Tap anh phong lab (DA4 D): ten buoi, canh trong ten anh, doc nhan YOLO va doi so lop THEO TEN.

data/<tap>/images/*.jpg, data/<tap>/labels/*.txt, ten lop o data/<tap>/classes.txt (Label Studio xuat, moi dong 1 ten)
hoac data/<tap>/data.yaml. So thu tu lop khac nhau giua cac cong cu va cac mo hinh, nen luon doi qua ten.
"""
import re
from pathlib import Path

import numpy as np
import yaml

LOP = ("Person", "Hardhat", "Safety-Vest")
BUOI_TAP = {"buoi_A": "lab_test", "buoi_B": "lab_tinh_chinh", "buoi_C": "lab_test_phong_hoc"}
TAP_CHAM_DIEM = ("lab_test", "lab_test_phong_hoc")  # khong bao gio dung de train; nhan goi y chi co Person
ANH_SANG = ("den_du", "den_yeu", "cuaso", "phong_hoc")
CANH = ("du_do", "thao_mu", "thao_ao", "quay_lung", "dong_nguoi", "trong", "mau_khac", "de_nham")
DUOI_ANH = (".jpg", ".jpeg", ".png")
_MAU_TEN = re.compile(rf"(?:^|[^a-z])(?:{'|'.join(ANH_SANG)})_({'|'.join(CANH)})_\d+")


def canh_cua_anh(ten: str) -> str:
    """'den_du_thao_mu_01_003.5' -> 'thao_mu'; khong dung quy uoc -> 'khac'."""
    m = _MAU_TEN.search(ten)
    return m.group(1) if m else "khac"


def ten_lop_cua_tap(tap: Path) -> list[str]:
    if (tap / "classes.txt").is_file():
        ds = [d.strip() for d in (tap / "classes.txt").read_text(encoding="utf-8-sig").splitlines()]
        ten = [d for d in ds if d]
    elif (tap / "data.yaml").is_file():
        n = yaml.safe_load((tap / "data.yaml").read_text(encoding="utf-8"))["names"]
        ten = [n[i] for i in sorted(n)] if isinstance(n, dict) else list(n)
    else:
        raise FileNotFoundError(f"Thiếu {tap / 'classes.txt'} (hoặc data.yaml): không biết số lớp trong nhãn là lớp nào")
    la = [t for t in ten if t not in LOP]
    if la:
        raise ValueError(f"Nhãn của {tap} có lớp lạ {la}. Chỉ nhận: {', '.join(LOP)}")
    if len(set(ten)) != len(ten):
        raise ValueError(f"Nhãn của {tap} có tên lớp trùng: {ten}")
    return ten


def doc_nhan(tep: Path, ten_lop: list[str]) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Tep nhan YOLO -> [(ten lop, (xc, yc, w, h) ti le 0-1)]. So lop ngoai danh sach -> ValueError."""
    kq = []
    for i, dong in enumerate(tep.read_text(encoding="utf-8").splitlines(), 1):
        p = dong.split()
        if not p:
            continue
        if len(p) != 5:
            raise ValueError(f"{tep.name} dòng {i}: cần 5 số (lớp xc yc w h), có {len(p)}")
        k = int(p[0])
        if not 0 <= k < len(ten_lop):
            raise ValueError(f"{tep.name} dòng {i}: số lớp {k} không có trong danh sách {ten_lop}")
        kq.append((ten_lop[k], tuple(float(x) for x in p[1:])))
    return kq


def doi_sang_mo_hinh(nhan, names: dict[int, str]) -> list[str]:
    """Dong nhan YOLO voi so lop CUA MO HINH, tra theo ten. Mo hinh khong co lop do -> ValueError."""
    so = {ten: i for i, ten in names.items()}
    dong = []
    for ten, box in nhan:
        if ten not in LOP or ten not in so:
            raise ValueError(f"Lớp lạ trong nhãn: {ten!r}. Mô hình có: {list(names.values())}")
        dong.append(" ".join([str(so[ten]), *(f"{x:.6f}" for x in box)]))
    return dong


def sang_xyxy(box, rong: int, cao: int) -> np.ndarray:
    xc, yc, w, h = box
    return np.array([(xc - w / 2) * rong, (yc - h / 2) * cao, (xc + w / 2) * rong, (yc + h / 2) * cao])


def doc_tap(tap: Path) -> list[tuple[Path, list]]:
    """[(anh, nhan)] cua ca tap. Moi anh PHAI co tep nhan (anh khong co nguoi: tep rong) de khong tinh nham anh chua gan."""
    ten_lop = ten_lop_cua_tap(tap)
    anh = sorted(p for p in (tap / "images").glob("*") if p.suffix.lower() in DUOI_ANH)
    if not anh:
        raise FileNotFoundError(f"Không có ảnh trong {tap / 'images'}")
    nhan = {p.stem: p for p in (tap / "labels").glob("*.txt") if p.name != "classes.txt"}
    kq, thieu = [], []
    for a in anh:
        # Label Studio co the them tien to vao ten tep nhan (vd "ab12cd34-den_du_..."): nhan theo phan cuoi, duy nhat
        cuoi = [v for s, v in nhan.items() if s.endswith(a.stem)]
        tep = nhan.get(a.stem) or (cuoi[0] if len(cuoi) == 1 else None)
        if tep is None:
            thieu.append(a.name)
        else:
            kq.append((a, doc_nhan(tep, ten_lop)))
    if thieu:
        raise FileNotFoundError(f"{len(thieu)}/{len(anh)} ảnh của {tap} chưa có tệp nhãn, vd {', '.join(thieu[:3])}. "
                                "Ảnh không có người vẫn cần tệp nhãn rỗng (trong Label Studio bấm Submit khi không vẽ gì)")
    return kq
