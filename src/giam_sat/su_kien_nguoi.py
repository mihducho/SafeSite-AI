"""Su kien theo NGUOI, khong theo mon do (quy tac: docs/GIAM_SAT_PHONG_LAB.md). Chi tinh toan, dung thoi gian cua khung; khong doc CSDL.

  nguoi_la: vi pham. Mo khi NhanTen ket luan mot ma theo doi la nguoi la (KetQua.nguoi_la).
  chua_cham_cong: LOI NHAC, khong phai vi pham. Cong nhan DA co ten ma khong nam trong tap duoc phep co mat. Tinh theo ma cong nhan.
Tap duoc phep co mat vao qua ham goi lai co_mat() -> tap ma cong nhan, hoac None = khong doc duoc (khong mo moi, khong dong vi da cham cong).
"""
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from src.giam_sat.danh_tinh import GAN
from src.giam_sat.quy_trinh import KetQua
from src.giam_sat.su_kien import (CAP_NHAT, CHUA_CHAM_CONG, CHUA_RO_TEN, DA_XAC_DINH, DONG, DUNG, LAP, MAT_DAU, MO, NGUOI_LA, NOI_LAI, ThayDoi,
                                  lam_tron)
from src.giam_sat.trang_thai_nguoi import SAI_SO

NHAN_RA, KHONG_RO_MAT, DA_CHAM_CONG = "nhan_ra_cong_nhan", "khong_ro_mat", "da_cham_cong"  # ly do dong
GIOI_HAN_NGUOI_LA = "giới hạn người lạ"  # loai thay doi


@dataclass
class SuKienNguoi:
    so: int
    loai: str
    bat_dau: float
    xac_nhan: float
    thay_cuoi: float
    ma_theo_doi: list[int]
    ma_cong_nhan: str | None = None  # chua_cham_cong; nguoi_la: luon None
    diem: float | None = None
    nhan_ra: str | None = None       # nguoi_la: sau do gan duoc ten cong nhan nay
    ket_thuc: float | None = None
    ly_do_dong: str | None = None
    dong_luc: float | None = None    # luc dong; ket_thuc la lan cuoi con thay
    so_lan_noi_lai: int = 0
    lap_lai: list[float] = field(default_factory=list)
    duoc_phep_luc: float = float("-inf")         # chua_cham_cong: lan cuoi thay nguoi nay luc da duoc phep co mat
    ma: int | None = None                        # nguoi_la: ma dang mang su kien; None = ma da phai bat dau lai, khong chac con la nguoi do
    cung_luc: set[int] = field(default_factory=set)  # nguoi_la: ma khac cung hien voi lan thay cuoi -> chac chan la nguoi khac
    mon = ()

    @property
    def dang_mo(self) -> bool:
        return self.ket_thuc is None

    def ghi_ma(self, ma: int) -> None:
        if ma in self.ma_theo_doi:
            self.ma_theo_doi.remove(ma)
        self.ma_theo_doi.append(ma)  # ma moi nhat o cuoi

    def du_lieu(self) -> dict:
        """Cung cac truong voi SuKien.du_lieu()."""
        return {
            "loai": self.loai, "trang_thai": "cho_xac_minh", "ma_cong_nhan": self.ma_cong_nhan,
            "danh_tinh": DA_XAC_DINH if self.ma_cong_nhan else CHUA_RO_TEN,
            "diem": None if self.diem is None else round(self.diem, 3), "nguoi_ai_doan": self.ma_cong_nhan,
            "mon_thieu": [], "bat_dau_giay": lam_tron(self.bat_dau), "ket_thuc_giay": lam_tron(self.ket_thuc),
            "chi_tiet": {
                "xac_nhan_giay": lam_tron(self.xac_nhan), "thay_cuoi_giay": lam_tron(self.thay_cuoi), "ly_do_dong": self.ly_do_dong,
                "ma_theo_doi": list(self.ma_theo_doi), "nhan_ra": self.nhan_ra, "so_lan_noi_lai": self.so_lan_noi_lai,
                "lap_lai_giay": [lam_tron(v) for v in self.lap_lai],
                "lap_lai": [{"giay": lam_tron(v), "mon": None} for v in self.lap_lai], "mon": {}}}


class QuanLySuKienNguoi:
    def __init__(self, settings: dict, dem, co_mat: Callable[[], set[str] | None] | None = None):
        """dem: bo dem so su kien, dung chung voi QuanLySuKien. Khong truyen co_mat thi khong xet chua_cham_cong."""
        self.gs, self.dem = settings["giam_sat"], dem
        self.co_mat = co_mat if self.gs["bat_chua_cham_cong"] else None
        self.cua_so_lap = self.gs["chong_lap_phut"] * 60
        self._la: list[SuKienNguoi] = []      # nguoi_la dang mo, va vua dong con noi lai duoc
        self._moi_luc: deque = deque()        # luc tao cac su kien nguoi_la trong 60 giay gan nhat
        self._gioi_han: set[int] = set()      # ma nguoi la chua co su kien vi vuot nguoi_la_moi_phut
        self.so_bi_gioi_han = 0
        self._nhac: list[SuKienNguoi] = []    # chua_cham_cong dang mo, va da dong chua qua chong_lap_phut
        self._thay: dict[str, tuple[float, float]] = {}  # ma cong nhan chua duoc phep co mat -> (thay lien tuc tu, lan cuoi thay)
        self._diem: dict[str, float | None] = {}         # ma cong nhan -> diem luc gan ten

    def cap_nhat(self, r: KetQua, giay: float) -> list[ThayDoi]:
        ra: list[ThayDoi] = []
        self._xet_nguoi_la(r, giay, ra)
        if self.co_mat is not None:
            self._xet_cham_cong(r, giay, ra)
        return ra

    @property
    def dang_giu(self) -> set[int]:
        """So cua cac su kien con co the doi."""
        return {e.so for e in self._la + self._nhac}

    def ket_thuc(self, giay: float, ly_do: str = DUNG) -> list[ThayDoi]:
        """Dung chuong trinh, het video, mat hinh: dong moi su kien con mo."""
        ra: list[ThayDoi] = []
        for e in self._la + self._nhac:
            if e.dang_mo:
                self._dong(e, ly_do, giay, ra)
        return ra

    @staticmethod
    def _dong(e: SuKienNguoi, ly_do: str, giay: float, ra: list) -> None:
        e.ket_thuc, e.ly_do_dong, e.dong_luc = e.thay_cuoi, ly_do, giay
        ra.append(ThayDoi(giay, DONG, e, e.ma_theo_doi[-1]))

    @staticmethod
    def _noi_lai(e: SuKienNguoi, ma: int, giay: float, ra: list) -> None:
        e.ket_thuc = e.ly_do_dong = e.dong_luc = None
        e.so_lan_noi_lai += 1
        ra.append(ThayDoi(giay, NOI_LAI, e, ma))

    # --- nguoi la ---
    def _xet_nguoi_la(self, r: KetQua, giay: float, ra: list) -> None:
        gs = self.gs
        self._la = [e for e in self._la if e.dang_mo or giay - e.dong_luc <= gs["nguoi_la_noi_lai_giay"] + SAI_SO]
        lam_lai = r.nghi.xoa | r.nghi.dang_nghi  # ma co the da sang nguoi khac
        self._gioi_han -= lam_lai
        for e in self._la:
            e.cung_luc -= lam_lai
            if e.ma in lam_lai:
                e.ma = None
            if not e.dang_mo or e.ma is None:
                continue
            if r.danh_tinh.get(e.ma) is not None:
                e.nhan_ra, e.thay_cuoi = r.danh_tinh[e.ma], giay
                self._dong(e, NHAN_RA, giay, ra)
            elif e.ma in r.nguoi_la:
                self._thay_nguoi_la(e, e.ma, r, giay)
        for ma in sorted(r.nguoi_la.keys() - {e.ma for e in self._la if e.dang_mo}):
            self._nguoi_la_moi(ma, r, giay, ra)
        for e in self._la:
            if e.dang_mo and giay - e.thay_cuoi > gs["nguoi_la_dong_sau_giay"] + SAI_SO:
                self._dong(e, KHONG_RO_MAT if e.ma_theo_doi[-1] in r.trang_thai else MAT_DAU, giay, ra)

    @staticmethod
    def _thay_nguoi_la(e: SuKienNguoi, ma: int, r: KetQua, giay: float) -> None:
        e.ma, e.thay_cuoi, e.cung_luc = ma, giay, r.trang_thai.keys() - {ma}
        e.ghi_ma(ma)

    def _nguoi_la_moi(self, ma: int, r: KetQua, giay: float, ra: list) -> None:
        """Ma vua duoc ket luan la nguoi la, chua co su kien nao dang mang."""
        e = self._su_kien_cu(ma, giay)
        if e is not None:
            if e.dang_mo:
                ra.append(ThayDoi(giay, CAP_NHAT, e, ma))
            else:
                self._noi_lai(e, ma, giay, ra)
        else:
            while self._moi_luc and giay - self._moi_luc[0] >= 60 - SAI_SO:
                self._moi_luc.popleft()
            if len(self._moi_luc) >= self.gs["nguoi_la_moi_phut"]:
                if ma not in self._gioi_han:
                    self._gioi_han.add(ma)
                    self.so_bi_gioi_han += 1
                    ra.append(ThayDoi(giay, GIOI_HAN_NGUOI_LA, None, ma))
                return
            self._moi_luc.append(giay)
            e = SuKienNguoi(next(self.dem), NGUOI_LA, r.nguoi_la[ma], giay, giay, [])
            self._la.append(e)
            ra.append(ThayDoi(giay, MO, e, ma))
        self._thay_nguoi_la(e, ma, r, giay)
        if ma in self._gioi_han:  # gio da co su kien
            self._gioi_han.remove(ma)
            self.so_bi_gioi_han -= 1

    def _su_kien_cu(self, ma: int, giay: float) -> SuKienNguoi | None:
        """Su kien ma nay di tiep: cua chinh ma do, hoac cua nguoi la vua mat (bo theo doi hay cap ma moi cho cung mot nguoi). Dang theo doi
        mot nguoi la khac, hoac ma nay da tung cung hien voi nguoi la do, thi la nguoi khac."""
        dang_thay = [e for e in self._la if e.dang_mo and e.ma is not None and giay - e.thay_cuoi <= self.gs["mat_dau_giay"] + SAI_SO]
        co = [e for e in self._la if e not in dang_thay and e.nhan_ra is None and ma not in e.cung_luc]
        cung_ma = [e for e in co if ma in e.ma_theo_doi]
        if dang_thay and not cung_ma:
            return None
        return max(cung_ma or co, key=lambda e: e.thay_cuoi, default=None)

    # --- co mat nhung chua cham cong ---
    def _xet_cham_cong(self, r: KetQua, giay: float, ra: list) -> None:
        gs = self.gs
        self._nhac = [e for e in self._nhac if e.dang_mo or giay - e.ket_thuc <= self.cua_so_lap + SAI_SO]
        self._thay = {k: v for k, v in self._thay.items() if giay - v[1] <= gs["dong_sau_giay"] + SAI_SO}
        self._diem.update((d.danh_tinh, d.diem) for d in r.doi_danh_tinh if d.ly_do == GAN)
        thay = {ten: ma for ma, ten in r.danh_tinh.items() if ten is not None}
        dang_mo = [e for e in self._nhac if e.dang_mo]
        if not thay and not dang_mo:
            return
        duoc = self.co_mat()
        for e in dang_mo:
            ten = e.ma_cong_nhan
            if ten in thay:
                e.thay_cuoi = giay
                e.ghi_ma(thay[ten])
            if duoc is not None and ten in duoc:
                self._dong(e, DA_CHAM_CONG, giay, ra)
            elif giay - e.thay_cuoi > gs["dong_sau_giay"] + SAI_SO:
                self._dong(e, MAT_DAU, giay, ra)
        for ten, ma in thay.items():
            if duoc is not None and ten in duoc:
                self._thay.pop(ten, None)
                for e in self._nhac:
                    if e.ma_cong_nhan == ten:
                        e.duoc_phep_luc = giay
                continue
            tu = self._thay[ten][0] if ten in self._thay else giay
            self._thay[ten] = tu, giay
            if duoc is not None and giay - tu >= gs["chua_cham_cong_giay"] - SAI_SO:
                self._chua_cham_cong(ten, ma, tu, giay, ra)

    def _chua_cham_cong(self, ten: str, ma: int, tu: float, giay: float, ra: list) -> None:
        e = next((e for e in reversed(self._nhac) if e.ma_cong_nhan == ten), None)
        if e is None:
            e = SuKienNguoi(next(self.dem), CHUA_CHAM_CONG, tu, giay, giay, [ma], ten, self._diem.get(ten))
            self._nhac.append(e)
            ra.append(ThayDoi(giay, MO, e, ma))
        elif e.dang_mo:
            return
        elif e.ly_do_dong != DA_CHAM_CONG:
            e.thay_cuoi = giay
            e.ghi_ma(ma)
            self._noi_lai(e, ma, giay, ra)
        elif not e.lap_lai or e.duoc_phep_luc > e.lap_lai[-1]:  # da cham cong roi lai khong con duoc phep (vd phien cong bi huy)
            e.lap_lai.append(giay)
            ra.append(ThayDoi(giay, LAP, e, ma))
