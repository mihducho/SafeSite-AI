"""Su kien thieu bao ho (DE_TAI_DO_AN.md muc 6.7, 7; quy tac: docs/GIAM_SAT_PHONG_LAB.md). Chi tinh toan, dung thoi gian cua khung;
khong ghi tep, khong doc CSDL.

THIEU cua buoc 2 moi la "nghi thieu"; keo dai them xac_nhan_thieu_giay moi thanh su kien.
Su kien di theo CHU: ten cong nhan, hoac (ma theo doi, doi cua ma) khi chua co ten. Moi lan ma co the da sang nguoi khac (doan nghi
ngo, mat dau, danh tinh doi) thi ma sang "doi" moi, nen du lieu cua nguoi moi khong bao gio vao su kien cu.
"""
import itertools
import math
from collections import deque
from dataclasses import dataclass, field

from src.giam_sat.danh_tinh import GAN, MAU_THUAN, TRUNG
from src.giam_sat.quy_trinh import KetQua
from src.giam_sat.trang_thai_nguoi import DU, SAI_SO, THIEU

THIEU_BAO_HO, NGUOI_LA, CHUA_CHAM_CONG = "thieu_bao_ho", "nguoi_la", "chua_cham_cong"  # loai su kien; hai loai sau: su_kien_nguoi.py
DA_XAC_DINH, CHUA_RO_TEN = "da_xac_dinh", "chua_ro"
# ly do dong
DU_DO, MAT_DAU, CHUA_RO_DO, DOI_DANH_TINH, DUNG = "du_do", "mat_dau", "chua_ro", "doi_danh_tinh", "dung_chuong_trinh"
MAT_HINH = "mat_hinh"  # camera khong co hinh qua dong_sau_giay (dich vu web)
# loai thay doi
MO, CAP_NHAT, DONG, NOI_LAI, GOP, LAP, GIOI_HAN = "mở", "cập nhật", "đóng", "nối lại", "gộp", "lặp", "giới hạn"


def lam_tron(v: float | None) -> float | None:
    return None if v is None else round(v, 2)


@dataclass
class MonThieu:
    bat_dau: float
    thay_cuoi: float               # lan cuoi con thay thieu
    ket_thuc: float | None = None  # None = dang thieu
    ly_do: str | None = None


@dataclass
class SuKien:
    loai = THIEU_BAO_HO
    so: int
    ma_cong_nhan: str | None
    diem: float | None
    nguoi_ai_doan: str | None      # giu lai khi danh tinh bi bo
    mon: dict[str, MonThieu]
    xac_nhan: float
    ma_theo_doi: list[int]
    khoa: set = field(default_factory=set)  # cac (ma, doi) da cung cap du lieu
    ket_thuc: float | None = None
    ly_do_dong: str | None = None
    so_lan_noi_lai: int = 0
    lap: list[tuple[float, str, float]] = field(default_factory=list)  # thieu lai trong chong_lap_phut: (luc, mon, lan DU truoc do)
    du_luc: dict[str, float] = field(default_factory=dict)  # {mon: lan gan nhat thay DU, o bat ky ma nao cua su kien}

    @property
    def dang_mo(self) -> bool:
        return self.ket_thuc is None

    @property
    def bat_dau(self) -> float:
        return min(m.bat_dau for m in self.mon.values())

    @property
    def lap_mon(self) -> list[tuple[float, str]]:
        return [(t, k) for t, k, _ in self.lap]

    @property
    def lap_lai(self) -> list[float]:
        return [t for t, *_ in self.lap]

    def dem_lap(self, giay: float, mon: str, du: float) -> bool:
        """Da dem mot lan lap thi chi dem tiep khi lan DU truoc doan thieu nay (du; -inf: khong biet) nam SAU lan lap truoc."""
        truoc = [t for t, k, _ in self.lap if k == mon]
        if truoc and du <= truoc[-1]:
            return False
        self.lap.append((giay, mon, du))
        return True

    def du_lieu(self) -> dict:
        """Ten truong theo bang su_kien_vi_pham (DE_TAI_DO_AN.md muc 7). Thoi gian: giay cua nguon hinh."""
        return {
            "loai": self.loai, "trang_thai": "cho_xac_minh", "ma_cong_nhan": self.ma_cong_nhan,
            "danh_tinh": DA_XAC_DINH if self.ma_cong_nhan else CHUA_RO_TEN,
            "diem": None if self.diem is None else round(self.diem, 3), "nguoi_ai_doan": self.nguoi_ai_doan,
            "mon_thieu": list(self.mon), "bat_dau_giay": lam_tron(self.bat_dau), "ket_thuc_giay": lam_tron(self.ket_thuc),
            "chi_tiet": {
                "xac_nhan_giay": lam_tron(self.xac_nhan), "ly_do_dong": self.ly_do_dong, "ma_theo_doi": list(self.ma_theo_doi),
                "so_lan_noi_lai": self.so_lan_noi_lai, "lap_lai_giay": [lam_tron(v) for v in self.lap_lai],
                "lap_lai": [{"giay": lam_tron(v), "mon": k} for v, k in self.lap_mon],
                "mon": {k: {"bat_dau_giay": lam_tron(m.bat_dau), "thay_cuoi_giay": lam_tron(m.thay_cuoi),
                            "ket_thuc_giay": lam_tron(m.ket_thuc), "ly_do": m.ly_do} for k, m in self.mon.items()}}}


@dataclass(frozen=True)
class ThayDoi:
    giay: float
    loai: str
    su_kien: SuKien | None  # hoac SuKienNguoi (su_kien_nguoi.py); None: khong tao su kien vi vuot gioi han
    ma: int | None = None
    gop_vao: int | None = None
    mon: str | None = None  # LAP: mon thieu cua lan nay


@dataclass
class _Ma:
    thay_luc: float
    doi: int = 0
    ten: str | None = None
    diem: float | None = None
    thieu_tu: dict[str, float] = field(default_factory=dict)
    bi_gioi_han: bool = False


class QuanLySuKien:
    def __init__(self, settings: dict, dem=None):
        """dem: bo dem so su kien, dung chung voi QuanLySuKienNguoi de so khong trung."""
        self.gs = settings["giam_sat"]
        self.cua_so_lap = self.gs["chong_lap_phut"] * 60
        self._ma: dict[int, _Ma] = {}
        self._sk: list[SuKien] = []     # dang mo, va da dong chua qua chong_lap_phut
        self._dem = itertools.count(1) if dem is None else dem
        self._chua_ro_luc: deque = deque()  # luc tao cac su kien chua_ro trong 60 giay gan nhat
        self.so_bi_gioi_han = 0         # doan thieu do khong co su kien vi vuot gioi_han_chua_ro_moi_phut

    def cap_nhat(self, r: KetQua, giay: float) -> list[ThayDoi]:
        if r.nghi is None:
            raise ValueError("Sự kiện cần chạy cùng nhận tên")
        ra: list[ThayDoi] = []
        for ma in r.trang_thai:
            m = self._ma.setdefault(ma, _Ma(giay))
            if giay - m.thay_luc > self.gs["mat_dau_giay"]:
                m.thieu_tu.clear()  # khong con lien tuc
            m.thay_luc = giay
        for ma in (r.nghi.xoa | r.nghi.dang_nghi) & self._ma.keys():
            self._sang_doi(ma)
        self._xet_danh_tinh(r, giay, ra)
        for ma, tt in r.trang_thai.items():
            if ma not in r.nghi.dang_nghi:
                self._xet_nguoi(ma, tt, giay, ra)
        self._dong_qua_han(r, giay, ra)
        self._sk = [e for e in self._sk if e.dang_mo or giay - e.ket_thuc <= self.cua_so_lap + SAI_SO]
        self._ma = {k: m for k, m in self._ma.items() if giay - m.thay_luc <= self.cua_so_lap}
        return ra

    @property
    def dang_giu(self) -> set[int]:
        """So cua cac su kien con co the doi (dang mo, hoac dong chua qua chong_lap_phut)."""
        return {e.so for e in self._sk}

    def ket_thuc(self, giay: float, ly_do: str = DUNG) -> list[ThayDoi]:
        """Dung chuong trinh, het video, mat hinh: dong moi su kien con mo."""
        ra: list[ThayDoi] = []
        for e in self._sk:
            if e.dang_mo:
                self._dong(e, ly_do, giay, ra)
        return ra

    # --- danh tinh ---
    def _sang_doi(self, ma: int) -> None:
        cu = self._ma[ma]
        self._ma[ma] = _Ma(cu.thay_luc, cu.doi + 1)

    def _xet_danh_tinh(self, r: KetQua, giay: float, ra: list) -> None:
        vua_gan = {d.danh_tinh for d in r.doi_danh_tinh if d.ly_do == GAN}
        for d in r.doi_danh_tinh:
            m = self._ma.get(d.ma)
            if m is None:
                continue
            if d.ly_do == GAN:
                self._gan(d.ma, d.danh_tinh, d.diem, giay, ra)
                continue
            ten, m.ten, m.diem = m.ten, None, None
            # ten chuyen tu ma da bien mat sang ma moi cua chinh nguoi do: khong phai mau thuan
            chuyen_ma = d.ly_do == TRUNG and ten in vua_gan and d.ma not in r.trang_thai
            if d.ly_do in (MAU_THUAN, TRUNG) and ten is not None and not chuyen_ma:
                for e in self._sk:
                    if e.dang_mo and e.ma_cong_nhan == ten:
                        e.ma_cong_nhan = e.diem = None
                        ra.append(ThayDoi(giay, CAP_NHAT, e, d.ma))

    def _gan(self, ma: int, ten: str, diem: float | None, giay: float, ra: list) -> None:
        m = self._ma[ma]
        cua_ma = [e for e in self._sk if (ma, m.doi) in e.khoa]
        if any(e.nguoi_ai_doan not in (None, ten) for e in cua_ma):
            # su kien ghi luc ma nay mang ten nguoi khac: khong the biet la cua ai, khong doi sang ten moi
            for e in cua_ma:
                if e.dang_mo and e.nguoi_ai_doan != ten:
                    if e.ma_cong_nhan is not None:
                        e.ma_cong_nhan = e.diem = None
                    self._dong(e, DOI_DANH_TINH, giay, ra)
            self._sang_doi(ma)
            m, cua_ma = self._ma[ma], []
        m.ten, m.diem = ten, diem
        for e in cua_ma:
            if e.dang_mo:
                self._dat_ten(e, ma, giay, ra)
                break

    def _dat_ten(self, e: SuKien, ma: int, giay: float, ra: list) -> None:
        """Su kien dang mo cua ma nay duoc biet la cua ai; nguoi do da co su kien khac thi gop."""
        m = self._ma[ma]
        if e.ma_cong_nhan == m.ten:
            return
        e.ma_cong_nhan = e.nguoi_ai_doan = m.ten
        e.diem = m.diem
        khac = [f for f in self._sk if f is not e and f.ma_cong_nhan == m.ten
                and (f.dang_mo or any(self._vua_xong(f, k, giay) for k in e.mon))]
        if khac:
            f = max(khac, key=lambda f: (f.dang_mo, f.so))
            self._gop(*sorted((f, e), key=lambda x: x.so), giay, ma, ra)
        else:
            ra.append(ThayDoi(giay, CAP_NHAT, e, ma))

    def _gop(self, giu: SuKien, bo: SuKien, giay: float, ma: int, ra: list) -> None:
        for k, b in bo.mon.items():
            g = giu.mon.get(k)
            if g is None:
                giu.mon[k] = b
                continue
            moi = max(g, b, key=lambda x: (x.ket_thuc is None, x.thay_cuoi))
            giu.mon[k] = MonThieu(min(g.bat_dau, b.bat_dau), max(g.thay_cuoi, b.thay_cuoi), moi.ket_thuc, moi.ly_do)
        if any(x.ket_thuc is None for x in giu.mon.values()):
            giu.ket_thuc = giu.ly_do_dong = None
        giu.khoa |= bo.khoa
        giu.ma_theo_doi += [x for x in bo.ma_theo_doi if x not in giu.ma_theo_doi]
        lap, giu.lap = sorted(giu.lap + bo.lap), []
        for x in lap:  # mot lan thao co the da dem o ca hai su kien: ap lai quy tac cho danh sach chung
            giu.dem_lap(*x)
        giu.du_luc = {k: max(x.du_luc[k] for x in (giu, bo) if k in x.du_luc) for k in giu.du_luc | bo.du_luc}
        giu.so_lan_noi_lai += bo.so_lan_noi_lai
        self._sk.remove(bo)
        ra += [ThayDoi(giay, GOP, bo, ma, giu.so), ThayDoi(giay, CAP_NHAT, giu, ma)]

    # --- mon thieu ---
    def _cua(self, ma: int) -> list[SuKien]:
        """Su kien cua nguoi dang mang ma nay, moi nhat truoc."""
        m = self._ma[ma]
        return [e for e in reversed(self._sk)
                if (m.ten is not None and e.ma_cong_nhan == m.ten) or (ma, m.doi) in e.khoa]

    def _vua_xong(self, e: SuKien, mon: str, giay: float) -> bool:
        x = e.mon.get(mon)
        return x is not None and (x.ket_thuc is None or giay - x.ket_thuc <= self.cua_so_lap + SAI_SO)

    def _xet_nguoi(self, ma: int, tt: dict[str, str], giay: float, ra: list) -> None:
        m = self._ma[ma]
        cua = self._cua(ma)
        for mon, v in tt.items():
            if v == THIEU:
                m.thieu_tu.setdefault(mon, giay)
                continue
            m.thieu_tu.pop(mon, None)
            if v == DU:  # CHUA_RO khong phai la da doi / mac lai
                for e in cua:
                    e.du_luc[mon] = giay
        if not m.thieu_tu and m.bi_gioi_han:
            m.bi_gioi_han = False
        chac = [k for k, t in m.thieu_tu.items() if giay - t >= self.gs["xac_nhan_thieu_giay"] - SAI_SO]
        e = next((e for e in cua if e.dang_mo), None)
        if e is not None:
            self._nuoi(e, ma, tt, chac, giay, ra)
        elif chac:
            self._mo_moi(ma, chac, cua, giay, ra)

    def _nuoi(self, e: SuKien, ma: int, tt: dict[str, str], chac: list[str], giay: float, ra: list) -> None:
        m = self._ma[ma]
        self._ghi_ma(e, ma)
        them = False
        for mon, v in tt.items():
            x = e.mon.get(mon)
            if x is not None and x.ket_thuc is None:
                if v == THIEU:
                    x.thay_cuoi = giay
                elif v == DU:
                    x.ket_thuc, x.ly_do = giay, DU_DO
            elif mon in chac:
                self._them_mon(e, mon, m.thieu_tu[mon], giay)
                them = True
        if all(x.ket_thuc is not None for x in e.mon.values()):
            self._dong(e, DU_DO, giay, ra)
        elif them:
            ra.append(ThayDoi(giay, CAP_NHAT, e, ma))

    @staticmethod
    def _them_mon(e: SuKien, mon: str, tu: float, giay: float) -> None:
        cu = e.mon.get(mon)
        e.mon[mon] = MonThieu(cu.bat_dau if cu else tu, giay)

    def _ghi_ma(self, e: SuKien, ma: int) -> None:
        e.khoa.add((ma, self._ma[ma].doi))
        if ma in e.ma_theo_doi:
            e.ma_theo_doi.remove(ma)
        e.ma_theo_doi.append(ma)  # ma moi nhat o cuoi

    def _mo_moi(self, ma: int, chac: list[str], cua: list[SuKien], giay: float, ra: list) -> None:
        m = self._ma[ma]
        cu = {k: next((e for e in cua if self._vua_xong(e, k, giay)), None) for k in chac}
        noi = next((e for k, e in cu.items() if e is not None and e.mon[k].ly_do != DU_DO), None)
        if noi is not None:  # vi pham cu bi gian doan: mo lai
            noi.ket_thuc = noi.ly_do_dong = None
            noi.so_lan_noi_lai += 1
            for k in chac:
                self._them_mon(noi, k, m.thieu_tu[k], giay)
            self._ghi_ma(noi, ma)
            ra.append(ThayDoi(giay, NOI_LAI, noi, ma))
            if m.ten is not None and noi.ma_cong_nhan is None:
                self._dat_ten(noi, ma, giay, ra)
            return
        if all(cu.values()):  # da doi / mac lai roi lai thieu trong chong_lap_phut
            for k in chac:
                # DU gan nhat khong nam truoc doan thieu: ma khac cua su kien nay dang DU, khong phai nguoi nay vua doi / mac lai
                du = cu[k].du_luc.get(k, math.inf)
                if cu[k].dem_lap(giay, k, du if du < m.thieu_tu[k] else -math.inf):
                    ra.append(ThayDoi(giay, LAP, cu[k], ma, mon=k))
            return
        if m.ten is None:
            while self._chua_ro_luc and giay - self._chua_ro_luc[0] >= 60 - SAI_SO:
                self._chua_ro_luc.popleft()
            if len(self._chua_ro_luc) >= self.gs["gioi_han_chua_ro_moi_phut"]:
                if not m.bi_gioi_han:
                    m.bi_gioi_han = True
                    self.so_bi_gioi_han += 1
                    ra.append(ThayDoi(giay, GIOI_HAN, None, ma))
                return
            self._chua_ro_luc.append(giay)
        if m.bi_gioi_han:  # van con thieu, gio da tao duoc su kien
            m.bi_gioi_han = False
            self.so_bi_gioi_han -= 1
        e = SuKien(next(self._dem), m.ten, m.diem, m.ten, {k: MonThieu(m.thieu_tu[k], giay) for k in chac}, giay, [])
        self._ghi_ma(e, ma)
        self._sk.append(e)
        ra.append(ThayDoi(giay, MO, e, ma))

    # --- dong ---
    def _dong_qua_han(self, r: KetQua, giay: float, ra: list) -> None:
        for e in self._sk:
            if e.dang_mo and giay - max(x.thay_cuoi for x in e.mon.values() if x.ket_thuc is None) > self.gs["dong_sau_giay"] + SAI_SO:
                self._dong(e, CHUA_RO_DO if e.ma_theo_doi[-1] in r.trang_thai else MAT_DAU, giay, ra)

    def _dong(self, e: SuKien, ly_do: str, giay: float, ra: list) -> None:
        for x in e.mon.values():
            if x.ket_thuc is None:
                x.ket_thuc, x.ly_do = x.thay_cuoi, ly_do
        e.ket_thuc, e.ly_do_dong = max(x.ket_thuc for x in e.mon.values()), ly_do
        ra.append(ThayDoi(giay, DONG, e, e.ma_theo_doi[-1]))
