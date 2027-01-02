"""Tinh cong 1 ngay tu cac phien vao-ra (HAM THUAN, khong doc CSDL) - docs/LOGIC_CHAM_CONG.md muc 6-10, Q21.

Dau vao: gio ca cua ngay (GioCa), cac phien (Phien), cac phep da duyet (PhepNgay), khoang lam viec cua cong nhan va
thoi diem hien tai. Dau ra: TongHopNgay. Moi thoi diem co mui gio; so sanh chinh xac toi giay.
  - Muon: vao phien dau > bat dau + an han -> lam tron LEN (vao - bat dau), tinh tu gio bat dau ca.
  - Ve som: phien cuoi DA DONG va ra < ket thuc -> lam tron LEN (ket thuc - ra). Khong co an han.
  - Phut lam: tong phan giao cua cac phien DA DONG voi gio ca, tru phan giao voi gio nghi, lam tron XUONG.
  - Ra ngoai: khoang trong giua 2 phien lien tiep, trong gio ca, khong tinh gio nghi. Phan nam trong phep
    ra_ngoai_cong_viec khong tinh ra ngoai; phep co tinh_cong thi cong phan do vao phut cong tac.
  - Cong tac o dau ca (truoc gio vao dau tien) va cuoi ca (sau gio ra cuoi cung) cung tinh vao phut cong tac (DA7).
    Hai phep chong nhau (du lieu cu): phan giao chi tinh 1 lan.
  - Phep di muon / ve som CO tinh_cong: phan vang dau ca (truoc gio duoc phep den) / cuoi ca (tu gio duoc phep ve)
    cong vao phut phep tinh cong. Cong quy doi = (phut lam + cong tac + phep tinh cong) / phut chuan.
  - Phut lam dem (DA7 buoc 2): phan cua phut lam nam trong khung lam_dem (22:00-06:00, vat qua nua dem), lam tron XUONG.
  - Ngay cong (0 / 1, DA7): trang thai thuoc CO_CONG va phut lam + cong tac + phep tinh cong >= nguong_ngay_cong x phut
    chuan (so bang phut, khong dung cong quy doi da lam tron). Nguong 0 = lam bao nhieu cung tinh.
  - Trang thai ngay (1 ham duy nhat cho bang cong ngay, thang, Excel, API): xem trang_thai_ngay().
"""
import math
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

# phien
TU_DONG, THU_CONG = "tu_dong", "thu_cong"
MO, DONG, THIEU_GIO_RA, HUY = "mo", "dong", "thieu_gio_ra", "huy"

# loai phep (Q21)
VE_SOM, DI_MUON, RA_NGOAI_CONG_VIEC, NGHI_CA_NGAY = "ve_som", "di_muon", "ra_ngoai_cong_viec", "nghi_ca_ngay"
LOAI_PHEP = (VE_SOM, DI_MUON, RA_NGOAI_CONG_VIEC, NGHI_CA_NGAY)

# trang thai ngay (Q10, Q21)
TT_DANG_LAM, TT_THIEU_GIO_RA = "dang_lam", "thieu_gio_ra"
TT_DU_CONG, TT_DI_MUON, TT_VE_SOM, TT_DI_MUON_VE_SOM = "du_cong", "di_muon", "ve_som", "di_muon_ve_som"
TT_DI_MUON_CO_PHEP, TT_VE_SOM_CO_PHEP = "di_muon_co_phep", "ve_som_co_phep"
TT_CHUA_VAO, TT_VANG, TT_NGHI_TUAN, TT_CHUA_DEN = "chua_vao", "vang", "nghi_tuan", "chua_den"
TT_NGOAI_THOI_GIAN, TT_NGHI_PHEP = "ngoai_thoi_gian_lam_viec", "nghi_phep"
TT_CONG_TAC = "cong_tac"  # DA7: khong qua cong, phep ra ngoai cong viec (tinh cong) du nguong ngay cong
# DA7 buoc 2: ngay le, ngay ngung viec (mua bao, cho vat tu) ma khong co phien: khong phai vang, ngay cong 0
TT_NGHI_LE, TT_NGUNG_VIEC = "nghi_le", "ngung_viec"
TT_KHAC_TO = "khac_to"  # bang cong loc theo to: ngay cong nhan thuoc to khac. bao_cao dat, trang_thai_ngay khong bao gio tra ve
CO_CONG = frozenset({TT_DU_CONG, TT_DI_MUON, TT_VE_SOM, TT_DI_MUON_VE_SOM, TT_DI_MUON_CO_PHEP, TT_VE_SOM_CO_PHEP,
                     TT_CONG_TAC})
TEN_TRANG_THAI = {
    TT_DANG_LAM: "Đang làm", TT_THIEU_GIO_RA: "Thiếu giờ ra", TT_DU_CONG: "Đủ công", TT_DI_MUON: "Đi muộn",
    TT_VE_SOM: "Về sớm", TT_DI_MUON_VE_SOM: "Đi muộn, về sớm", TT_DI_MUON_CO_PHEP: "Đi muộn có phép",
    TT_VE_SOM_CO_PHEP: "Về sớm có phép", TT_CHUA_VAO: "Chưa vào", TT_VANG: "Vắng", TT_NGHI_TUAN: "Nghỉ tuần",
    TT_CHUA_DEN: "Chưa đến", TT_NGOAI_THOI_GIAN: "Ngoài thời gian làm việc", TT_NGHI_PHEP: "Nghỉ phép",
    TT_CONG_TAC: "Công tác", TT_NGHI_LE: "Nghỉ lễ", TT_NGUNG_VIEC: "Ngừng việc", TT_KHAC_TO: "Ở tổ khác",
}
THU = {"thu_hai": 0, "thu_ba": 1, "thu_tu": 2, "thu_nam": 3, "thu_sau": 4, "thu_bay": 5, "chu_nhat": 6}


def phut_xuong(td: timedelta) -> int:
    """So phut, lam tron XUONG, khong am."""
    return max(0, int(td.total_seconds() // 60))


def phut_len(td: timedelta) -> int:
    """So phut, lam tron LEN (5 phut 1 giay -> 6), khong am. Tinh bang micro giay de khong sai so so thuc."""
    us = td // timedelta(microseconds=1)
    return max(0, -(-us // 60_000_000))


@dataclass(frozen=True)
class GioCa:
    """Gio ca cua 1 ngay cu the (thoi diem co mui gio)."""
    bat_dau: datetime
    ket_thuc: datetime
    nghi_tu: datetime
    nghi_den: datetime
    an_han: int = 5      # phut
    vao_som: int = 60    # phut

    @property
    def mo_cua_vao(self) -> datetime:
        return self.bat_dau - timedelta(minutes=self.vao_som)

    @property
    def qua_dem(self) -> bool:
        return self.ket_thuc.date() > self.bat_dau.date()

    @property
    def phut_chuan(self) -> int:
        """So phut lam chuan cua ca = gio ca - phan nghi nam trong ca."""
        return phut_xuong(self.ket_thuc - self.bat_dau - _do_dai(_giao([(self.bat_dau, self.ket_thuc)],
                                                                       [(self.nghi_tu, self.nghi_den)])))


@dataclass(frozen=True)
class Phien:
    vao: datetime
    ra: datetime | None = None
    trang_thai: str = DONG
    nguon_vao: str = TU_DONG
    nguon_ra: str | None = None


@dataclass(frozen=True)
class PhepNgay:
    """Phep da duyet cua ngay dang tinh. tu / den: thoi diem (theo loai: ve_som dung tu, di_muon dung den)."""
    loai: str
    tu: datetime | None = None
    den: datetime | None = None
    tinh_cong: bool = False


@dataclass
class TongHopNgay:
    check_in: datetime | None = None
    check_out: datetime | None = None
    late_minutes: int = 0
    early_leave_minutes: int = 0
    worked_minutes: int = 0
    phut_lam_dem: int = 0         # phan cua worked_minutes nam trong khung lam dem
    so_lan_ra_ngoai: int = 0
    phut_ra_ngoai: int = 0
    phut_cong_tac: int = 0
    phut_phep_tinh_cong: int = 0  # phep di muon / ve som co tinh cong: phut vang mat nam trong phep
    cong_quy_doi: float = 0.0
    trang_thai_ngay: str = TT_CHUA_VAO
    ngay_cong: int = 0
    co_sua_tay: bool = False
    co_ra_ngoai: bool = False
    lam_ngay_nghi: bool = False
    lam_ngay_le: bool = False
    thieu_gio_ra: bool = False
    muon_co_phep: bool = False   # di muon nhung co phep (vao <= gio du kien + dung sai), hoac ngay ngung viec
    som_co_phep: bool = False    # ve som nhung co phep (ra >= gio duoc ve - dung sai), hoac ngay ngung viec
    can_giai_trinh: bool = False  # muon / ve som KHONG phep vuot nguong, chua "xac nhan khong phep"
    phien: list = field(default_factory=list)  # cac phien da tinh (khong tinh phien huy), theo gio vao


# --- khoang thoi gian ---
def _giao(a: list[tuple], b: list[tuple]) -> list[tuple]:
    """Giao cua 2 danh sach khoang [tu, den)."""
    out = []
    for a1, a2 in a:
        for b1, b2 in b:
            lo, hi = max(a1, b1), min(a2, b2)
            if lo < hi:
                out.append((lo, hi))
    return out


def _tru(a: list[tuple], b: list[tuple]) -> list[tuple]:
    """Cac khoang trong a, bo di moi phan nam trong b."""
    for b1, b2 in b:
        nxt = []
        for a1, a2 in a:
            if b2 <= a1 or a2 <= b1:
                nxt.append((a1, a2))
                continue
            if a1 < b1:
                nxt.append((a1, b1))
            if b2 < a2:
                nxt.append((b2, a2))
        a = nxt
    return a


def _do_dai(ds: list[tuple]) -> timedelta:
    return sum((b - a for a, b in ds), timedelta(0))


def _hop(ds: list[tuple]) -> list[tuple]:
    """Gop cac khoang chong nhau hoac cham nhau, de phan giao khong bi tinh 2 lan."""
    out = []
    for a, b in sorted(ds):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _trong_ca(tu: datetime, den: datetime, ca: GioCa) -> list[tuple]:
    """Cac phan cua [tu, den] nam trong gio ca va ngoai gio nghi."""
    return _tru(_giao([(tu, den)], [(ca.bat_dau, ca.ket_thuc)]), [(ca.nghi_tu, ca.nghi_den)])


def thoi_gian_lam(tu: datetime, den: datetime, ca: GioCa) -> timedelta:
    """Do dai phan cua [tu, den] nam trong gio ca va ngoai gio nghi."""
    return _do_dai(_trong_ca(tu, den, ca))


def _khoang_cong_tac(phep, chi_tinh_cong: bool) -> list[tuple]:
    """Khoang gio cua cac phep ra ngoai cong viec (chi_tinh_cong: chi phep co tinh cong), da gop phan chong nhau."""
    return _hop([(p.tu, p.den) for p in phep if p.loai == RA_NGOAI_CONG_VIEC and p.tu and p.den
                 and (p.tinh_cong or not chi_tinh_cong)])


def phut_cong_tac_trong_ca(phep, ca: GioCa) -> int:
    """So phut cong tac co tinh cong nam trong gio ca, tru gio nghi (dung cho ngay khong co phien nao)."""
    return phut_xuong(sum((thoi_gian_lam(a, b, ca) for a, b in _khoang_cong_tac(phep, True)), timedelta(0)))


def du_ngay_cong(phut: int, ca: GioCa, nguong: float) -> bool:
    """phut >= nguong x phut chuan cua ca. Phan cong 1e-6: phep nhan so thuc co the lon hon so dung mot chut."""
    return phut + 1e-6 >= nguong * ca.phut_chuan


def _khung_dem(ca: GioCa, lam_dem: tuple[time, time]) -> list[tuple]:
    """Cac khung lam dem [tu, den) co the cham vao ca: bat dau tu toi hom truoc (ca vao luc 04:00), toi ngay cong, toi hom sau."""
    tu, den = lam_dem
    ngay, tz = ca.bat_dau.date(), ca.bat_dau.tzinfo
    return [(datetime.combine(d, tu, tzinfo=tz), datetime.combine(d + timedelta(days=den <= tu), den, tzinfo=tz))
            for d in (ngay + timedelta(days=i) for i in (-1, 0, 1))]


# --- tong hop 1 ngay ---
def tong_hop(ngay: date, ca: GioCa, phien: list[Phien], phep: list[PhepNgay] = (), *, now: datetime,
             ngay_vao_lam: date | None = None, ngay_nghi_viec: date | None = None, nghi_tuan=frozenset({6}),
             dung_sai_phut: int = 15, nguong_phut: int = 15, da_xac_nhan_khong_phep: bool = False,
             nguong_ngay_cong: float = 0, nghi_le: bool = False, ngung_viec: bool = False,
             lam_dem: tuple[time, time] = (time(22), time(6))) -> TongHopNgay:
    """Tinh cong 1 ngay. phien: moi phien cua ngay (ke ca phien huy, de biet co sua tay). nghi_tuan: cac thu trong tuan
    (0 = thu Hai ... 6 = Chu nhat) la ngay nghi hang tuan. nguong_ngay_cong: phan ca toi thieu de ngay la ngay cong.
    nghi_le: ngay le; co phien thi tinh nhu thuong, them co lam_ngay_le. ngung_viec: ngay ngung viec; co phien thi di muon, ve som coi la co
    phep (cho ve giua chung), cong van theo phut lam that."""
    r = TongHopNgay()
    r.co_sua_tay = any(p.nguon_vao == THU_CONG or p.nguon_ra == THU_CONG or p.trang_thai == HUY for p in phien)
    ps = sorted((p for p in phien if p.trang_thai != HUY), key=lambda p: p.vao)
    r.phien = ps
    dung_sai = timedelta(minutes=dung_sai_phut)
    if ps:
        first, last = ps[0], ps[-1]
        r.check_in = first.vao
        r.check_out = last.ra if last.trang_thai == DONG else None
        if first.vao > ca.bat_dau + timedelta(minutes=ca.an_han):
            r.late_minutes = phut_len(first.vao - ca.bat_dau)
        if r.check_out is not None and r.check_out < ca.ket_thuc:
            r.early_leave_minutes = phut_len(ca.ket_thuc - r.check_out)
        khoang_lam = [k for p in ps if p.trang_thai == DONG and p.ra for k in _trong_ca(p.vao, p.ra, ca)]
        lam = _do_dai(khoang_lam)
        r.worked_minutes = phut_xuong(lam)
        r.phut_lam_dem = phut_xuong(_do_dai(_giao(khoang_lam, _khung_dem(ca, lam_dem))))
        # ra ngoai / cong tac: khoang trong giua 2 phien lien tiep (phien truoc phai co gio ra)
        cong_tac, co_phep = _khoang_cong_tac(phep, True), _khoang_cong_tac(phep, False)
        ra_ngoai, phut_ct = timedelta(0), timedelta(0)
        for a, b in zip(ps, ps[1:]):
            if a.ra is None or b.vao <= a.ra:
                continue
            trong_ca = _trong_ca(a.ra, b.vao, ca)
            phut_ct += _do_dai(_giao(trong_ca, cong_tac))
            con_lai = _do_dai(_tru(trong_ca, co_phep))
            if con_lai > timedelta(0):
                ra_ngoai += con_lai
                r.so_lan_ra_ngoai += 1
        # DA7: phan vang dau ca (truoc gio vao dau tien) va cuoi ca (sau gio ra cuoi cung), tru gio nghi. Cong tac trong phan
        # do cung la phut cong tac; dau ca chi tinh khi phien dau da dong (nhu phut lam).
        vang_dau = _trong_ca(ca.bat_dau, first.vao, ca)
        vang_cuoi = _trong_ca(r.check_out, ca.ket_thuc, ca) if r.check_out is not None else []
        if first.trang_thai == DONG:
            phut_ct += _do_dai(_giao(vang_dau, cong_tac))
        phut_ct += _do_dai(_giao(vang_cuoi, cong_tac))
        r.phut_ra_ngoai, r.phut_cong_tac = phut_xuong(ra_ngoai), phut_xuong(phut_ct)
        r.co_ra_ngoai = r.phut_ra_ngoai > 0

        # phep di muon (dau ca -> gio duoc den), ve som (gio duoc ve -> het ca) noi voi phep ra ngoai cong viec: cung che phan vang
        muon_som = [(ca.bat_dau, p.den) for p in phep if p.loai == DI_MUON and p.den] \
            + [(p.tu, ca.ket_thuc) for p in phep if p.loai == VE_SOM and p.tu]

        def di_cong_tac(vang: list[tuple]) -> bool:
            """Phep ra ngoai cong viec, ke ca phep di muon / ve som noi voi no, che phan vang, con thua khong qua dung sai. Phep ra
            ngoai phai that su nam trong phan vang: khong thi ai muon / ve som duoi dung sai cung thanh co phep."""
            return bool(_giao(vang, co_phep)) and _do_dai(_tru(vang, co_phep + muon_som)) <= dung_sai

        # co phep: ngung viec, phep di muon / ve som (dung sai: vao toi da den + dung sai; ra som nhat tu - dung sai), di cong tac
        r.muon_co_phep = r.late_minutes > 0 and (ngung_viec or di_cong_tac(vang_dau) or any(
            p.loai == DI_MUON and p.den and r.check_in <= p.den + dung_sai for p in phep))
        r.som_co_phep = r.early_leave_minutes > 0 and (ngung_viec or di_cong_tac(vang_cuoi) or any(
            p.loai == VE_SOM and p.tu and r.check_out >= p.tu - dung_sai for p in phep))
        # phep di muon / ve som CO tinh cong: chi phan vang nam trong phep (dau ca -> gio duoc phep den, gio duoc phep
        # ve -> het ca), tru gio nghi; chi tinh khi phien lien ke da dong (nhu phut lam). Lam tron chung voi phut lam
        # de vao 08:50:30 + phep den 09:00 van du 540. Tru phan da tinh la cong tac (du lieu cu co 2 phep chong nhau).
        den_phep = max((p.den for p in phep if p.loai == DI_MUON and p.tinh_cong and p.den), default=None)
        tu_phep = min((p.tu for p in phep if p.loai == VE_SOM and p.tinh_cong and p.tu), default=None)
        vang = timedelta(0)
        if den_phep is not None and first.trang_thai == DONG:
            vang += _do_dai(_tru(_trong_ca(ca.bat_dau, min(first.vao, den_phep), ca), cong_tac))
        if tu_phep is not None and r.check_out is not None:
            vang += _do_dai(_tru(_trong_ca(max(r.check_out, tu_phep), ca.ket_thuc, ca), cong_tac))
        r.phut_phep_tinh_cong = phut_xuong(lam + vang) - r.worked_minutes
        r.thieu_gio_ra = any(p.trang_thai == THIEU_GIO_RA for p in ps)
        r.lam_ngay_nghi, r.lam_ngay_le = ngay.weekday() in nghi_tuan, nghi_le
    r.trang_thai_ngay = trang_thai_ngay(ngay, r, phep, now=now, ca=ca, ngay_vao_lam=ngay_vao_lam,
                                        ngay_nghi_viec=ngay_nghi_viec, nghi_tuan=nghi_tuan,
                                        nguong_ngay_cong=nguong_ngay_cong, nghi_le=nghi_le, ngung_viec=ngung_viec)
    if r.trang_thai_ngay == TT_CONG_TAC and now >= ca.ket_thuc:  # chua het ca thi chua tinh cong
        r.phut_cong_tac = phut_cong_tac_trong_ca(phep, ca)
    phut = r.worked_minutes + r.phut_cong_tac + r.phut_phep_tinh_cong
    if ca.phut_chuan > 0:
        r.cong_quy_doi = round(phut / ca.phut_chuan, 2)
    r.ngay_cong = int(r.trang_thai_ngay in CO_CONG and (bool(ps) or phut > 0) and du_ngay_cong(phut, ca, nguong_ngay_cong))
    # can giai trinh: muon / ve som KHONG phep qua nguong. Ve som chi xet khi ca cua ngay do da ket thuc (truoc do co
    # the chi la ra an trua / ra ngoai roi vao lai).
    muon = r.late_minutes > nguong_phut and not r.muon_co_phep
    som = r.early_leave_minutes > nguong_phut and not r.som_co_phep and now >= ca.ket_thuc
    r.can_giai_trinh = bool(ps) and (muon or som) and not da_xac_nhan_khong_phep \
        and r.trang_thai_ngay not in (TT_DANG_LAM, TT_THIEU_GIO_RA)
    return r


def trang_thai_ngay(ngay: date, r: TongHopNgay, phep: list[PhepNgay], *, now: datetime, ca: GioCa,
                    ngay_vao_lam: date | None, ngay_nghi_viec: date | None, nghi_tuan, nguong_ngay_cong: float = 0,
                    nghi_le: bool = False, ngung_viec: bool = False) -> str:
    """Trang thai chinh cua 1 ngay (Q10, Q21). Ngay co phien: dang_lam > thieu_gio_ra > muon/ve som/du cong.
    Ngay khong co phien: ngoai thoi gian lam viec > nghi le > nghi tuan > nghi phep > cong tac (ngay da toi; phep ra ngoai cong viec co
    tinh cong, phan trong gio ca du nguong_ngay_cong) > ngung viec > chua den > chua vao (hom nay, hoac ca chua het) > vang."""
    if r.phien:
        if any(p.trang_thai == MO for p in r.phien):
            return TT_DANG_LAM
        if r.thieu_gio_ra:
            return TT_THIEU_GIO_RA
        muon = r.late_minutes > 0 and not r.muon_co_phep
        som = r.early_leave_minutes > 0 and not r.som_co_phep
        if muon and som:
            return TT_DI_MUON_VE_SOM
        if muon:
            return TT_DI_MUON
        if som:
            return TT_VE_SOM
        if r.muon_co_phep:
            return TT_DI_MUON_CO_PHEP
        if r.som_co_phep:
            return TT_VE_SOM_CO_PHEP
        return TT_DU_CONG
    if (ngay_vao_lam and ngay < ngay_vao_lam) or (ngay_nghi_viec and ngay > ngay_nghi_viec):
        return TT_NGOAI_THOI_GIAN
    if nghi_le:
        return TT_NGHI_LE
    if ngay.weekday() in nghi_tuan:
        return TT_NGHI_TUAN
    if any(p.loai == NGHI_CA_NGAY for p in phep):
        return TT_NGHI_PHEP
    hom_nay = now.astimezone(ca.bat_dau.tzinfo).date()
    cong_tac = phut_cong_tac_trong_ca(phep, ca) if ngay <= hom_nay else 0
    if cong_tac > 0 and du_ngay_cong(cong_tac, ca, nguong_ngay_cong):
        return TT_CONG_TAC
    if ngung_viec:
        return TT_NGUNG_VIEC
    if ngay > hom_nay:
        return TT_CHUA_DEN
    if ngay == hom_nay or now < ca.ket_thuc:  # ca dem cua hom qua chua het thi chua phai vang
        return TT_CHUA_VAO
    return TT_VANG


def nghi_tuan_tu_cau_hinh(att_cfg: dict) -> frozenset:
    """attendance.ngay_nghi_tuan (vd [chu_nhat]) -> {6}."""
    names = att_cfg.get("ngay_nghi_tuan") or []
    unknown = [n for n in names if n not in THU]
    if unknown:
        raise ValueError(f"attendance.ngay_nghi_tuan co gia tri khong hop le: {unknown} (dung {', '.join(THU)})")
    return frozenset(THU[n] for n in names)
