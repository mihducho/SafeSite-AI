"""Noi hai bo quan ly su kien (su kien nao mo, doi, dong) voi MinhChung (anh, clip) va noi luu. Dung chung cho scripts/xem_giam_sat.py
(luu ra tep) va app/giam_sat_service.py (luu vao CSDL). chua_cham_cong chi la loi nhac: di vao noi luu, KHONG goi MinhChung."""
import itertools
from typing import Protocol

from src.giam_sat.minh_chung import KetQuaGhi, MinhChung
from src.giam_sat.quy_trinh import KetQua
from src.giam_sat.su_kien import CHUA_CHAM_CONG, DUNG, GOP, MO, NGUOI_LA, QuanLySuKien, ThayDoi
from src.giam_sat.su_kien_nguoi import QuanLySuKienNguoi

TEN_NGUOI_LA = "Người lạ"  # chu tren anh


class NoiLuu(Protocol):
    def gio(self, giay: float) -> str: ...            # chu thoi gian tren anh
    def thay_doi(self, d: ThayDoi) -> None: ...       # goi TRUOC khi giao anh, clip cua su kien do cho MinhChung
    def tep(self, k: KetQuaGhi) -> None: ...          # ket qua ghi anh, clip
    def xong(self) -> None: ...                       # het mot loat thay_doi / tep


class XuLySuKien:
    def __init__(self, settings: dict, minh_chung: MinhChung, noi_luu: NoiLuu, co_mat=None):
        """co_mat: xem QuanLySuKienNguoi."""
        dem = itertools.count(1)
        self.quan_ly, self.quan_ly_nguoi = QuanLySuKien(settings, dem), QuanLySuKienNguoi(settings, dem, co_mat)
        self.minh_chung, self.noi_luu, self.giay = minh_chung, noi_luu, 0.0
        self._ten_anh: dict[int, str | None] = {}  # so su kien -> ten dang ghi tren anh

    def khung(self, giay: float, khung, r: KetQua) -> None:
        self.giay = giay
        self.minh_chung.them_khung(giay, khung)
        self._ap_dung(self.quan_ly.cap_nhat(r, giay) + self.quan_ly_nguoi.cap_nhat(r, giay), khung, r)
        self.nhan_tep(self.minh_chung.lay_xong())

    def dong_su_kien(self, giay: float, ly_do: str) -> None:
        """Dong moi su kien dang mo (mat hinh, dung chuong trinh)."""
        self._ap_dung(self.quan_ly.ket_thuc(giay, ly_do) + self.quan_ly_nguoi.ket_thuc(giay, ly_do))

    def dong(self) -> None:
        self.dong_su_kien(self.giay, DUNG)
        self.nhan_tep(self.minh_chung.dong())

    def nhan_tep(self, ds: list[KetQuaGhi]) -> None:
        for k in ds:
            if k.loai != "xoa":
                self.noi_luu.tep(k)
        if ds:
            self.noi_luu.xong()

    def _ap_dung(self, cac_doi: list[ThayDoi], khung=None, r: KetQua | None = None) -> None:
        for d in cac_doi:
            e = d.su_kien
            self.noi_luu.thay_doi(d)
            if e is None or e.loai == CHUA_CHAM_CONG:
                continue
            if d.loai == GOP:
                self.minh_chung.huy(e.so)
                self._ten_anh.pop(e.so, None)
            elif d.loai == MO:
                n = next(n for n in r.kq.nguoi if n.ma == d.ma)
                self._ten_anh[e.so] = e.ma_cong_nhan
                ten = TEN_NGUOI_LA if e.loai == NGUOI_LA else e.ma_cong_nhan
                self.minh_chung.mo(e.so, d.giay, khung, r.kq.moi_nguoi, n.vi_tri, ten, e.mon, self.noi_luu.gio(d.giay))
            elif self._ten_anh[e.so] != e.ma_cong_nhan:
                self._ten_anh[e.so] = e.ma_cong_nhan
                self.minh_chung.doi_ten(e.so, e.ma_cong_nhan)
        if cac_doi:
            self.noi_luu.xong()
            giu = self.quan_ly.dang_giu | self.quan_ly_nguoi.dang_giu
            self._ten_anh = {so: t for so, t in self._ten_anh.items() if so in giu}
