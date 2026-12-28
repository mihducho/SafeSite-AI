"""Buoi quay phong lab: doc configs/kich_ban_quay.yaml, nhat ky quay (CSV) va hang doi canh chua xong.
Dung cho scripts/quay_buoi.py (quay) va scripts/trich_anh_lab.py (chon ban tot de cat anh)."""
import csv
import os
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from src.evaluation.tap_lab import ANH_SANG, CANH

COT = ["ten_tep", "anh_sang", "canh", "nguoi", "gio_bat_dau", "thoi_luong_giay", "so_khung", "khung_moi_giay", "dung_luong_mb",
       "hong", "ghi_chu"]
_MA = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
_BUOI = re.compile(r"buoi_[A-Z]")


class LoiKichBan(ValueError):
    """Tep kich ban sai; cau loi co so dong."""


@dataclass(frozen=True)
class Canh:
    so: int  # thu tu trong kich ban, tu 1
    anh_sang: str
    ten_anh_sang: str
    huong_dan: str
    ma: str
    ten: str
    giay: float
    nhac: str
    nguoi: str  # goi y: "P2,P3" hoac ""

    @property
    def khoa(self) -> tuple[str, str]:
        return self.anh_sang, self.ma


@dataclass(frozen=True)
class KichBan:
    ma: str
    ten: str
    thu_muc: Path
    nhat_ky: Path
    thong_tin: Path
    canh: tuple[Canh, ...]


def chuan_nguoi(s: str) -> str | None:
    """'p4 p5' -> 'P4,P5'; '' -> ''; co gi khac P1-P9 (vi du ten nguoi) -> None."""
    ds = [x.upper() for x in re.split(r"[,;\s]+", s.strip()) if x]
    return ",".join(dict.fromkeys(ds)) if all(re.fullmatch(r"P[1-9]", x) for x in ds) else None


# --- kich ban ---
class _Doc:
    """Doc YAML giu so dong cua tung muc, de cau loi chi dung dong sai."""

    def __init__(self, tep: Path):
        self.tep = tep

    def loi(self, nut, chu: str):
        return LoiKichBan(f"{self.tep.name}, dòng {nut.start_mark.line + 1}: {chu}")

    def bang(self, nut, ten: str) -> dict:
        """{khoa: (nut khoa, nut gia tri)}"""
        if not isinstance(nut, yaml.MappingNode):
            raise self.loi(nut, f"{ten} phải gồm các dòng 'khoá: giá trị'")
        kq = {}
        for k, v in nut.value:
            if k.value in kq:
                raise self.loi(k, f"khoá '{k.value}' bị trùng trong {ten}")
            kq[k.value] = (k, v)
        return kq

    def lay(self, nut, bang: dict, khoa: str, ten: str):
        if khoa not in bang:
            raise self.loi(nut, f"{ten} thiếu khoá '{khoa}'")
        return bang[khoa][1]

    def chu(self, nut, bang: dict, khoa: str, ten: str, rong=False) -> str:
        v = self.lay(nut, bang, khoa, ten)
        if not isinstance(v, yaml.ScalarNode) or not (rong or v.value.strip()):
            raise self.loi(bang[khoa][0], f"'{khoa}' của {ten} phải là một dòng chữ, không được trống")
        return v.value.strip()

    def ds(self, nut, bang: dict, khoa: str, ten: str, duoc_dung: tuple) -> list[tuple]:
        """Danh sach muc co 'ma': [(nut, bang, ma)]."""
        v = self.lay(nut, bang, khoa, ten)
        if not isinstance(v, yaml.SequenceNode) or not v.value:
            raise self.loi(bang[khoa][0], f"'{khoa}' phải là danh sách, có ít nhất một mục bắt đầu bằng '- ma:'")
        kq, thay = [], {}
        for m in v.value:
            b = self.bang(m, f"một mục của '{khoa}'")
            ma, cho = self.chu(m, b, "ma", f"một mục của '{khoa}'"), b["ma"][1]
            if not _MA.fullmatch(ma):
                raise self.loi(cho, f"mã '{ma}' chỉ được dùng chữ thường không dấu, số và dấu gạch dưới")
            if ma in thay:
                raise self.loi(cho, f"mã '{ma}' bị trùng (đã có ở dòng {thay[ma]})")
            if ma not in duoc_dung:
                raise self.loi(cho, f"mã '{ma}' không có trong quy ước tên tệp ({', '.join(duoc_dung)}); "
                                    "các script cắt ảnh và chấm điểm sẽ không hiểu")
            thay[ma] = cho.start_mark.line + 1
            kq.append((m, b, ma))
        return kq


def doc_kich_ban(tep: Path, ma_buoi: str, goc: Path) -> KichBan:
    """Duong dan trong kich ban tinh tu `goc`. Sai -> LoiKichBan chi dung dong."""
    d = _Doc(tep)
    try:
        nut = yaml.compose(tep.read_text(encoding="utf-8-sig"), Loader=yaml.SafeLoader)
    except OSError:
        raise LoiKichBan(f"Không đọc được tệp kịch bản {tep}") from None
    except yaml.MarkedYAMLError as e:
        dong = (e.problem_mark or e.context_mark).line + 1
        raise LoiKichBan(f"{tep.name}, dòng {dong}: sai cú pháp YAML (thụt lề, dấu hai chấm hoặc dấu nháy)") from None
    if nut is None:
        raise LoiKichBan(f"{tep.name} đang trống")
    cac_buoi = d.bang(nut, "tệp kịch bản")
    for k, _ in cac_buoi.values():
        if not _BUOI.fullmatch(k.value):
            raise d.loi(k, f"tên buổi '{k.value}' phải có dạng buoi_A, buoi_B...")
    if ma_buoi not in cac_buoi:
        raise LoiKichBan(f"{tep.name} không có buổi '{ma_buoi}'. Đang có: {', '.join(cac_buoi)}")
    khoa_buoi, nut_buoi = cac_buoi[ma_buoi]
    b = d.bang(nut_buoi, ma_buoi)
    ten, thu_muc, nhat_ky, thong_tin = (d.chu(khoa_buoi, b, k, ma_buoi) for k in ("ten", "thu_muc", "nhat_ky", "thong_tin"))
    anh_sang = [(ma, d.chu(m, x, "ten", f"ánh sáng '{ma}'"), d.chu(m, x, "huong_dan", f"ánh sáng '{ma}'"))
                for m, x, ma in d.ds(khoa_buoi, b, "anh_sang", ma_buoi, ANH_SANG)]
    canh = []
    for m, x, ma in d.ds(khoa_buoi, b, "canh", ma_buoi, CANH):
        cho = d.lay(m, x, "giay", f"cảnh '{ma}'")
        try:
            giay = float(cho.value) if isinstance(cho, yaml.ScalarNode) else 0.0
        except ValueError:
            giay = 0.0
        if not 0 < giay < float("inf"):
            raise d.loi(x["giay"][0], f"'giay' của cảnh '{ma}' phải là số dương")
        canh.append((ma, d.chu(m, x, "ten", f"cảnh '{ma}'"), giay, d.chu(m, x, "nhac", f"cảnh '{ma}'")))
    nut_vai = d.lay(khoa_buoi, b, "phan_vai", ma_buoi)
    vai = d.bang(nut_vai, "'phan_vai'")
    ma_as, ma_canh = [a[0] for a in anh_sang], [c[0] for c in canh]
    for k, _ in vai.values():
        if k.value not in ma_as:
            raise d.loi(k, f"'phan_vai' có ánh sáng lạ '{k.value}'")
    ds = []
    for a, ten_a, hd in anh_sang:
        hang_nut = d.lay(b["phan_vai"][0], vai, a, "'phan_vai'")
        hang = d.bang(hang_nut, f"phân vai '{a}'")
        for k, _ in hang.values():
            if k.value not in ma_canh:
                raise d.loi(k, f"phân vai '{a}' có cảnh lạ '{k.value}'")
        for c, ten_c, giay, nhac in canh:
            nguoi = chuan_nguoi(d.chu(vai[a][0], hang, c, f"phân vai '{a}'", rong=True))
            if nguoi is None:
                raise d.loi(hang[c][0], f"phân vai '{a}' / '{c}' chỉ nhận mã P1 đến P9, cách nhau bằng dấu phẩy")
            ds.append(Canh(len(ds) + 1, a, ten_a, hd, c, ten_c, giay, nhac, nguoi))
    return KichBan(ma_buoi, ten, goc / thu_muc, goc / nhat_ky, goc / thong_tin, tuple(ds))


# --- nhat ky ---
class LoiNhatKy(ValueError):
    """Nhat ky bi doi cot, thuong do Excel luu lai."""


def doc_nhat_ky(tep: Path) -> list[dict]:
    """Cac dong hop le, dung thu tu. Dong cut (tat may giua luc ghi) thi bo qua."""
    if not tep.is_file():
        return []
    with open(tep, encoding="utf-8-sig", newline="") as f:
        d = csv.DictReader(f)
        if d.fieldnames is None:
            return []
        if d.fieldnames != COT:
            raise LoiNhatKy(f"Nhật ký {tep} sai dòng tiêu đề (có thể Excel đã lưu lại). Dòng đầu phải là: {','.join(COT)}")
        return [r for r in d if r["ten_tep"] and r["hong"] in ("co", "khong")]


def them_dong(tep: Path, dong: dict) -> None:
    """Them mot dong roi dong tep ngay. PermissionError: tep dang mo trong Excel."""
    tep.parent.mkdir(parents=True, exist_ok=True)
    moi = not tep.is_file() or tep.stat().st_size == 0
    cut = False
    if not moi:
        with open(tep, "rb") as f:
            f.seek(-1, os.SEEK_END)
            cut = f.read(1) != b"\n"  # lan truoc tat may giua luc ghi: xuong dong de khong dinh vao dong cut
    with open(tep, "a", encoding="utf-8-sig" if moi else "utf-8", newline="") as f:
        if cut:
            f.write("\r\n")
        w = csv.DictWriter(f, COT)
        if moi:
            w.writeheader()
        w.writerow(dong)
        f.flush()
        os.fsync(f.fileno())


def dong_cuoi(dong: list[dict]) -> dict[str, dict]:
    """{ten tep: dong MOI NHAT cua tep do}: dong sau danh dau hong thi thang dong truoc."""
    return {r["ten_tep"]: r for r in dong}


def canh_xong(dong: list[dict]) -> set[tuple[str, str]]:
    return {(r["anh_sang"], r["canh"]) for r in dong_cuoi(dong).values() if r["hong"] == "khong"}


def so_ban(ten_tep: str) -> int:
    m = re.search(r"_(\d+)\.mp4$", ten_tep)
    return int(m.group(1)) if m else 0


def chon_ban_tot(dong: list[dict], co_tren_dia: set[str]) -> dict[tuple[str, str], str]:
    """{(anh sang, canh): ten tep tot co so lon nhat va con tren dia}."""
    kq = {}
    for ten, r in dong_cuoi(dong).items():
        khoa = r["anh_sang"], r["canh"]
        if r["hong"] == "khong" and ten in co_tren_dia and so_ban(ten) > so_ban(kq.get(khoa, "")):
            kq[khoa] = ten
    return kq
