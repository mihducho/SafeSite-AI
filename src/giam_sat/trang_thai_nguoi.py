"""Trang thai tung mon bao ho cua tung nguoi (DE_TAI_DO_AN.md muc 6.7): CHUA_RO, DU, THIEU.

Moi khung cho moi mon mot quan sat: co / khong / khong tinh. Thay mon do gan dung nguoi (assign_ppe) -> luon la co.
Khong thay thi chi tinh la "khong" khi khung do nhin duoc cho deo mon do (thay_duoc). Ket luan tren cua so truot theo
THOI GIAN cua khung, co hai nguong (bat / tat) de khong nhap nhay.
"""
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from src.detection.detect import find_class_ids
from src.giam_sat.nghi_ngo import iou
from src.giam_sat.theo_doi import KetQuaKhung
from src.ppe.compliance import assign_kwargs, assign_ppe, rules_from_config

CHUA_RO, DU, THIEU = "CHUA_RO", "DU", "THIEU"
MU, AO = "hardhat", "vest"  # khoa trong ppe.items
SAI_SO = 1e-6  # giay: sai so lam tron khi tru hai thoi diem


@dataclass
class _Mon:
    trang_thai: str = CHUA_RO
    mau: deque = field(default_factory=deque)  # (giay, co mon do hay khong), chi khung hop le
    tu_luc: float = 0.0                        # khung hop le dau tien ke tu lan gan nhat cua so bi trong


@dataclass
class _DuLieu:
    mon: dict[str, _Mon]
    thay_luc: float


@dataclass(frozen=True)
class DoiTrangThai:
    giay: float
    ma: int
    mon: str
    trang_thai: str


class XetBaoHo:
    def __init__(self, settings: dict, names: dict):
        self.gs, self.ppe = settings["giam_sat"], settings["ppe"]
        if not 0 < self.gs["ty_le_thieu_tat"] <= self.gs["ty_le_thieu_bat"] <= 1:
            raise ValueError("Cấu hình sai: cần 0 < giam_sat.ty_le_thieu_tat <= giam_sat.ty_le_thieu_bat <= 1")
        lop = find_class_ids(names, [self.ppe["items"][m]["class_name"] for m in self.ppe["required"]])
        self.luat = rules_from_config(self.ppe, lop)
        self._nguoi: dict[int, _DuLieu] = {}

    def cap_nhat(self, kq: KetQuaKhung, giay: float) -> tuple[dict[int, dict[str, str]], list[DoiTrangThai]]:
        """Dua vao 1 khung o thoi diem `giay` (tang dan). Tra ve ({ma: {mon: trang thai}} cua nguoi trong khung, cac lan doi)."""
        gan = assign_ppe(kq.moi_nguoi, kq.do_xyxy, kq.do_cls, self.luat, **assign_kwargs(self.ppe))
        ra, doi = {}, []
        for n in kq.nguoi:
            dl = self._nguoi.setdefault(n.ma, _DuLieu({r.name: _Mon() for r in self.luat}, giay))
            dl.thay_luc = giay
            for ten, m in dl.mon.items():
                co = gan[n.vi_tri][ten]
                moi = self._xet(m, giay, True if co else False if self.thay_duoc(ten, n, kq) else None)
                if moi != m.trang_thai:
                    m.trang_thai = moi
                    doi.append(DoiTrangThai(giay, n.ma, ten, moi))
            ra[n.ma] = {ten: m.trang_thai for ten, m in dl.mon.items()}
        for ma in [ma for ma, dl in self._nguoi.items() if giay - dl.thay_luc > self.gs["xoa_ma_sau_giay"]]:
            del self._nguoi[ma]
        return ra, doi

    def dat_lai(self, cac_ma, giay: float) -> list[DoiTrangThai]:
        """Quen het cac khung cu cua nhung ma nay, moi mon ve CHUA_RO (dau / cuoi doan nghi ngo, ma mat lau roi hien lai)."""
        doi = []
        for ma in sorted(set(cac_ma) & self._nguoi.keys()):
            dl = self._nguoi[ma]
            doi += [DoiTrangThai(giay, ma, ten, CHUA_RO) for ten, m in dl.mon.items() if m.trang_thai != CHUA_RO]
            dl.mon = {ten: _Mon() for ten in dl.mon}
        return doi

    def thay_duoc(self, mon: str, n, kq: KetQuaKhung) -> bool:
        """Khung nay co nhin duoc cho deo `mon` khong; khong thi "khong thay mon do" khong phai bang chung la thieu."""
        cao = kq.co_khung[0]
        x1, y1, x2, y2 = (float(v) for v in n.xyxy)
        mep = self.gs["mep_khung"] * cao
        if y2 - y1 < self.gs["cao_nguoi_toi_thieu"] * cao:
            return False
        if mon == MU and y1 <= mep:
            return False
        if mon == AO and y2 >= cao - mep and y2 - y1 < self.gs["cao_rong_thay_than"] * (x2 - x1):
            return False  # bi mep duoi cat ngang than; cat o chan (box van cao) thi van thay ao
        return all(k == n.vi_tri or iou(n.xyxy, b) < self.gs["iou_cat_nhau"] for k, b in enumerate(kq.moi_nguoi))

    def _xet(self, m: _Mon, giay: float, co: bool | None) -> str:
        cua_so = self.gs["cua_so_giay"]
        while m.mau and m.mau[0][0] < giay - cua_so - SAI_SO:
            m.mau.popleft()
        if co is not None:
            if not m.mau:
                m.tu_luc = giay
            m.mau.append((giay, co))
        if (len(m.mau) < self.gs["so_khung_hop_le_toi_thieu"] or giay - m.tu_luc < cua_so - SAI_SO
                or m.mau[-1][0] - m.mau[0][0] < self.gs["phu_cua_so"] * cua_so - SAI_SO):
            return CHUA_RO
        ty_le_thieu = float(np.mean([not c for _, c in m.mau]))
        if ty_le_thieu >= self.gs["ty_le_thieu_bat"]:
            return THIEU
        return DU if ty_le_thieu < self.gs["ty_le_thieu_tat"] else m.trang_thai
