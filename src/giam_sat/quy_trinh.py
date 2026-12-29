"""Ghep cac buoc cua mot khung: theo doi -> doan nghi ngo -> mu, ao -> danh tinh. Khong co nhan_ten thi chi theo doi va xet
mu, ao nhu buoc 2 (khong xet doan nghi ngo)."""
from dataclasses import dataclass, field

import numpy as np

from src.giam_sat.danh_tinh import DoiDanhTinh, NhanTen
from src.giam_sat.nghi_ngo import NghiNgo, TheoDoiNghiNgo
from src.giam_sat.theo_doi import KetQuaKhung, TheoDoi
from src.giam_sat.trang_thai_nguoi import DoiTrangThai, XetBaoHo


@dataclass
class KetQua:
    kq: KetQuaKhung
    trang_thai: dict[int, dict[str, str]]
    doi: list[DoiTrangThai]
    danh_tinh: dict[int, str | None] | None = None  # None = khong nhan ten
    doi_danh_tinh: list[DoiDanhTinh] = field(default_factory=list)
    nghi: NghiNgo | None = None
    nguoi_la: dict[int, float] = field(default_factory=dict)  # {ma dang duoc ket luan la nguoi la: lan thay mat ro dau tien}


class QuyTrinh:
    def __init__(self, settings: dict, theo_doi: TheoDoi, nhan_ten: NhanTen | None = None):
        self.theo_doi, self.nhan_ten = theo_doi, nhan_ten
        self.xet = XetBaoHo(settings, theo_doi.detector.names)
        self.nghi_ngo = TheoDoiNghiNgo(settings)

    def __call__(self, khung: np.ndarray, giay: float) -> KetQua:
        kq = self.theo_doi(khung)
        if self.nhan_ten is None:
            return KetQua(kq, *self.xet.cap_nhat(kq, giay))
        nghi = self.nghi_ngo.cap_nhat(kq, giay)
        doi = self.xet.dat_lai(nghi.xoa, giay)
        trang_thai, doi_them = self.xet.cap_nhat(kq, giay)
        ten = self.nhan_ten.cap_nhat(khung, kq, giay, nghi)
        return KetQua(kq, trang_thai, doi + doi_them, *ten, nghi, self.nhan_ten.nguoi_la)
