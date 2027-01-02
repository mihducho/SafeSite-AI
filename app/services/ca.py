"""Ca cua mot ngay cong (DA7 buoc 2, DE_TAI_DO_AN.md muc 6.5, docs/LOGIC_CHAM_CONG.md muc 5): MOT CHO DUY NHAT tra loi "ngay do nguoi
nay theo ca nao, to nao". Cong, cham tay, phep, bao cao, Viec can xu ly deu hoi LichCa, khong noi nao tu tim ca.

  - Ca cua ngay: phan_ca (nguoi, ngay) -> ca mac dinh cua to ma nguoi do thuoc NGAY DO -> ca he thong (dang dung, id nho nhat).
  - To cua ngay: dong lich_su_to co den_ngay >= ngay va nho nhat; khong co thi workers.team_id.
  - Dot lam viec: dot hien tai (workers.ngay_vao_lam, ngay_nghi_viec) neu chua ngay do, khong thi dot cu trong dot_lam_viec.
  - Ngay le: ca cong truong. Ngay ngung viec: ca cong truong, hoac rieng to cua ngay do.
  - Dong cong DA CO PHIEN giu ca va gio ca da chep; dong chi con phien huy ma ca cua ngay da doi thi theo ca moi.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from functools import cached_property
from zoneinfo import ZoneInfo

from sqlalchemy import literal, null, select, union_all
from sqlalchemy.orm import Session

from app.models import Attendance, DotLamViec, LichSuTo, NgayLe, NgayNgungViec, PhanCa, Shift, Team, Worker
from app.services.tinh_cong import HUY, GioCa, nghi_tuan_tu_cau_hinh

MOT_NGAY = timedelta(days=1)
HOM_SAU = " (hôm sau)"  # ghi sau gio:phut cua sang hom sau ngay cong
CHUA_CO_CA = "Chưa có ca làm trong CSDL: chạy scripts\\seed_demo.py"
# LichCa.nguon_ca: ca cua mot ngay lay tu dau
NGUON_PHAN_CA, NGUON_TO, NGUON_CA_CHUNG, NGUON_GIO_CONG = "phan_ca", "to", "ca_chung", "gio_cong"


class ChamCongError(ValueError):
    pass


def mui_gio(att_cfg: dict) -> ZoneInfo:
    return ZoneInfo(att_cfg["timezone"])


def ngay_cong(t: datetime, tz: ZoneInfo) -> date:
    """Ngay theo gio Viet Nam (vd 23:30 UTC ngay 28 = 06:30 ngay 29 o Viet Nam)."""
    return t.astimezone(tz).date()


def kiem_tra_nam(nam: int) -> None:
    """O chon ngay cua trinh duyet nhan ca nam 0026: bao loi thay vi luu ngay vo nghia."""
    if not 2000 <= nam <= 2100:
        raise ChamCongError(f"Năm {nam} không hợp lệ, cần từ 2000 đến 2100")


def moi_ngay(tu: date, den: date, toi_da: int, viec: str) -> list[date]:
    """Moi ngay cua [tu, den] cho mot lenh nhieu ngay. viec: chu trong cau loi, vd "phân ca"."""
    so_ngay = (den - tu).days + 1
    if so_ngay < 1:
        raise ChamCongError("Đến ngày phải từ ngày bắt đầu trở đi")
    if so_ngay > toi_da:
        raise ChamCongError(f"Mỗi lần {viec} tối đa {toi_da} ngày (đang chọn {so_ngay} ngày)")
    for d in (tu, den):
        kiem_tra_nam(d.year)
    return [tu + i * MOT_NGAY for i in range(so_ngay)]


# --- gio cua mot ca ---
def ca_mac_dinh(db: Session) -> Shift:
    """Ca he thong: ca dang dung co id nho nhat."""
    shift = db.scalar(select(Shift).where(Shift.dang_dung.is_(True)).order_by(Shift.id).limit(1))
    if shift is None:
        raise ChamCongError(CHUA_CO_CA)
    return shift


def thanh_gio_ca(ngay: date, tz: ZoneInfo, bat_dau: time, ket_thuc: time, nghi_tu: time, nghi_phut: int, an_han: int,
                 vao_som: int) -> GioCa:
    """Gio:phut cua ca -> thoi diem, voi `ngay` la ngay BAT DAU ca (ngay cong). Gio het ca <= gio vao ca la ca QUA DEM: gio het ca sang hom
    sau, gio nghi nho hon gio vao ca cung sang hom sau. Luon suy tu gio, khong dua vao shifts.is_overnight."""
    qua_dem, hom_sau = ket_thuc <= bat_dau, ngay + MOT_NGAY
    nghi = datetime.combine(hom_sau if qua_dem and nghi_tu < bat_dau else ngay, nghi_tu, tzinfo=tz)
    return GioCa(datetime.combine(ngay, bat_dau, tzinfo=tz), datetime.combine(hom_sau if qua_dem else ngay, ket_thuc, tzinfo=tz),
                 nghi, nghi + timedelta(minutes=nghi_phut), an_han=an_han, vao_som=vao_som)


def gio_ca(shift: Shift, ngay: date, tz: ZoneInfo) -> GioCa:
    return thanh_gio_ca(ngay, tz, shift.start_time, shift.end_time, shift.break_start, shift.break_minutes, shift.grace_minutes,
                        shift.early_checkin_minutes)


def chu_gio_ca(bat_dau: time, ket_thuc: time) -> str:
    """"07:00–17:00", ca qua dem "22:00–06:00 (hôm sau)"."""
    return f"{bat_dau:%H:%M}–{ket_thuc:%H:%M}" + (HOM_SAU if ket_thuc <= bat_dau else "")


def ca_gon_json(s: Shift) -> dict:
    """Du de goi ten mot ca: ten, gio, co qua dem khong."""
    return {"id": s.id, "name": s.name, "start_time": f"{s.start_time:%H:%M}", "end_time": f"{s.end_time:%H:%M}",
            "qua_dem": s.end_time <= s.start_time}


def gio_ca_ngay(att: Attendance | None, shift: Shift, ngay: date, tz: ZoneInfo) -> GioCa:
    """Gio ca cua 1 ngay: ban chep trong dong cong (luc tao dong) neu co, khong thi ca hien tai."""
    if att is None or att.ca_bat_dau is None:
        return gio_ca(shift, ngay, tz)
    return thanh_gio_ca(ngay, tz, att.ca_bat_dau, att.ca_ket_thuc, att.ca_nghi_tu, att.ca_nghi_phut, att.ca_an_han, att.ca_vao_som)


# --- gio nhap tay: cham tay va phep chi co gio:phut ---
def khung_nhap_gio(ca: GioCa) -> tuple[datetime, datetime]:
    """24 gio ma moi gio:phut nhap cho mot ngay cong roi vao. Ca thuong: [0h, 24h) cua ngay cong. Ca qua dem: tu DIEM GIUA khoang trong truoc gio
    vao ca toi diem giua khoang trong sau gio het ca (22:00-06:00: tu 14:00 toi 14:00 hom sau)."""
    dau = datetime.combine(ca.bat_dau.date(), time(0), tzinfo=ca.bat_dau.tzinfo)
    if ca.qua_dem:
        dau = ca.ket_thuc + (ca.bat_dau + MOT_NGAY - ca.ket_thuc) / 2 - MOT_NGAY
    return dau, dau + MOT_NGAY


def moc_hom_sau(ca: GioCa) -> str | None:
    """Ca qua dem: gio:phut nhap tay truoc moc nay la cua sang hom sau. Ca thuong: None."""
    return f"{khung_nhap_gio(ca)[1]:%H:%M}" if ca.qua_dem else None


def thoi_diem(gio: time, ca: GioCa) -> datetime:
    """Gio:phut nhap tay -> thoi diem trong khung_nhap_gio: voi ca qua dem, gio nho hon diem giua la cua sang hom sau."""
    dau, _ = khung_nhap_gio(ca)
    t = datetime.combine(dau.date(), gio, tzinfo=dau.tzinfo)
    return t if t >= dau else t + MOT_NGAY


def kiem_tra_thu_tu(tu: datetime, den: datetime, ca: GioCa, loi: str) -> None:
    """den phai sau tu. Ca qua dem: nhac moc chia ngay, vi nguoi nhap chi thay gio:phut."""
    if den <= tu:
        raise ChamCongError(loi + (f" (ca qua đêm: giờ trước {moc_hom_sau(ca)} là của sáng hôm sau)" if ca.qua_dem else ""))


def ngay_nghi_tuan(shift: Shift, att_cfg: dict, att: Attendance | None = None) -> list[str]:
    """Ten cac ngay nghi hang tuan (vd ["chu_nhat"]): ban chep trong dong cong att neu co, khong thi cua ca (trang Cau hinh ca), ca chua dat
    thi attendance.ngay_nghi_tuan."""
    for ds in (None if att is None else att.ca_nghi_tuan, shift.ngay_nghi_tuan):
        if ds is not None:
            return [x for x in ds.split(",") if x]
    return list(att_cfg.get("ngay_nghi_tuan") or [])


def la_nghi_tuan(shift: Shift, ngay: date, att_cfg: dict, att: Attendance | None = None) -> bool:
    return ngay.weekday() in nghi_tuan_tu_cau_hinh({"ngay_nghi_tuan": ngay_nghi_tuan(shift, att_cfg, att)})


def chep_gio_ca(att: Attendance, shift: Shift, att_cfg: dict) -> None:
    """Chep gio ca va ngay nghi tuan dang co hieu luc vao dong cong: sua ca sau do khong lam doi so lieu va co cua ngay nay."""
    att.ca_bat_dau, att.ca_ket_thuc, att.ca_nghi_tu = shift.start_time, shift.end_time, shift.break_start
    att.ca_nghi_phut, att.ca_an_han, att.ca_vao_som = shift.break_minutes, shift.grace_minutes, \
        shift.early_checkin_minutes
    att.ca_nghi_tuan = ",".join(ngay_nghi_tuan(shift, att_cfg))


# --- dot lam viec ---
def khoang_lam_viec(worker: Worker, tz: ZoneInfo) -> tuple[date | None, date | None]:
    """Dot HIEN TAI: [ngay vao lam, ngay nghi viec]; chua dat ngay vao lam -> ngay tao cong nhan (gio Viet Nam). Dot cu: LichCa.dot."""
    start = worker.ngay_vao_lam or (worker.created_at.astimezone(tz).date() if worker.created_at else None)
    return start, worker.ngay_nghi_viec


def _chua(dot: tuple[date | None, date | None], ngay: date) -> bool:
    return (dot[0] is None or ngay >= dot[0]) and (dot[1] is None or ngay <= dot[1])


# --- lich ---
@dataclass(frozen=True)
class _DuLieu:
    """Cac bang LichCa da doc."""
    ca: dict[int, Shift]                             # theo thu tu id
    to: dict[int, Team]
    phan_ca: dict[tuple[int, date], int]             # (cong nhan, ngay) -> ca
    ngay_le: dict[date, str]                         # ngay -> ten
    ngung_viec: dict[tuple[date, int | None], str]   # (ngay, to; None = ca cong truong) -> ly do
    to_cu: dict[int, list[tuple[date, int | None]]]  # cong nhan -> [(den_ngay, to)], den_ngay tang dan
    dot_cu: dict[int, list[tuple[date, date]]]       # cong nhan -> [(vao_lam, nghi_viec)], tang dan


def _nap(db: Session, tu: date, den: date, worker_ids) -> _DuLieu:
    """5 truy van, khong phu thuoc so nguoi, so ngay. Chi phan_ca loc theo ngay (moi nguoi mot dong mot ngay); bon bang con lai moi nam vai
    chuc dong nen doc het, gop tung cap bang UNION ALL: viec_can_xu_ly chi duoc toi da 15 truy van (test V12)."""
    def cua(cot) -> list:
        return [] if worker_ids is None else [cot.in_(worker_ids)]

    ca = {s.id: s for s in db.scalars(select(Shift).order_by(Shift.id))}
    to = {t.id: t for t in db.scalars(select(Team))}
    phan_ca = {(wid, ngay): ca_id for wid, ngay, ca_id in db.execute(
        select(PhanCa.worker_id, PhanCa.ngay, PhanCa.shift_id).where(PhanCa.ngay >= tu, PhanCa.ngay <= den,
                                                                     *cua(PhanCa.worker_id)))}
    ngay_le, ngung_viec = {}, {}
    for la_le, ngay, team_id, chu in db.execute(union_all(
            select(literal(1), NgayLe.ngay, null(), NgayLe.ten),
            select(literal(0), NgayNgungViec.ngay, NgayNgungViec.team_id, NgayNgungViec.ly_do))):
        if la_le:
            ngay_le[ngay] = chu
        else:
            ngung_viec[ngay, team_id] = chu
    to_cu, dot_cu = {}, {}
    for la_to, wid, dau, cuoi, team_id in db.execute(union_all(
            select(literal(1), LichSuTo.worker_id, LichSuTo.tu_ngay, LichSuTo.den_ngay, LichSuTo.team_id).where(
                *cua(LichSuTo.worker_id)),
            select(literal(0), DotLamViec.worker_id, DotLamViec.vao_lam, DotLamViec.nghi_viec, null()).where(
                *cua(DotLamViec.worker_id)))):
        if la_to:
            to_cu.setdefault(wid, []).append((cuoi, team_id))
        else:
            dot_cu.setdefault(wid, []).append((dau, cuoi))
    for ds in to_cu.values():
        ds.sort(key=lambda x: x[0])
    for ds in dot_cu.values():
        ds.sort()
    return _DuLieu(ca, to, phan_ca, ngay_le, ngung_viec, to_cu, dot_cu)


class LichCa:
    """Tra loi cho (cong nhan, ngay): ca, to, dot lam viec, ngay le, ngung viec. Du lieu chi doc o lan hoi DAU TIEN, nen ham thoat som
    khong ton truy van. Ca chi hoi duoc cho ngay trong [tu, den]; cac cau con lai hoi ngay nao cung duoc.
    Tao SAU khi da giu khoa_cong_nhan: khoa bo moi doi tuong da doc truoc do. worker_ids: chi nhung nguoi nay (None = moi nguoi)."""

    def __init__(self, db: Session, att_cfg: dict, tu: date, den: date, worker_ids=None):
        self._db, self._att_cfg, self._worker_ids = db, att_cfg, None if worker_ids is None else list(worker_ids)
        self.tu, self.den, self.tz = tu, den, mui_gio(att_cfg)

    @cached_property
    def _dl(self) -> _DuLieu:
        return _nap(self._db, self.tu, self.den, self._worker_ids)

    @property
    def cac_ca(self) -> list[Shift]:
        """Moi ca, ke ca ca da ngung dung, theo id."""
        return list(self._dl.ca.values())

    @property
    def ca_he_thong(self) -> Shift:
        ca = next((c for c in self._dl.ca.values() if c.dang_dung), None)
        if ca is None:
            raise ChamCongError(CHUA_CO_CA)
        return ca

    def to_id(self, worker: Worker, ngay: date) -> int | None:
        return next((to for den_ngay, to in self._dl.to_cu.get(worker.id, ()) if den_ngay >= ngay), worker.team_id)

    def to(self, worker: Worker, ngay: date) -> Team | None:
        return self._dl.to.get(self.to_id(worker, ngay))

    def ten_to(self, team_id: int | None) -> str | None:
        to = self._dl.to.get(team_id)
        return to.name if to is not None else None

    def ca(self, worker: Worker, ngay: date) -> Shift:
        """Ca THEO LICH cua ngay, chua xet dong cong da co: xem ca_cua_dong."""
        if not self.tu <= ngay <= self.den:
            raise ValueError(f"LichCa chi doc phan ca tu {self.tu} den {self.den}, khong tra loi duoc cho ngay {ngay}")
        ca_id = self._dl.phan_ca.get((worker.id, ngay))
        return self._dl.ca[ca_id] if ca_id is not None else self.ca_khong_phan(worker, ngay)

    def ca_khong_phan(self, worker: Worker, ngay: date) -> Shift:
        """Ca cua ngay neu khong co dong phan_ca: ca mac dinh cua to ngay do, khong co thi ca he thong."""
        to = self.to(worker, ngay)
        return self._dl.ca[to.ca_mac_dinh_id] if to is not None and to.ca_mac_dinh_id is not None else self.ca_he_thong

    def ca_cua_dong(self, worker: Worker, ngay: date, att: Attendance | None) -> tuple[Shift, Attendance | None]:
        """(ca, dong cong con dung duoc ban chep gio ca). Dong da co phien: ca da chep. Khong con phien nao (ngay chua co dong, hoac moi phien
        da huy): ca theo lich; ban chep cu chi dung tiep khi van la ca do."""
        if att is not None and any(s.trang_thai != HUY for s in att.segments):
            return self._dl.ca[att.shift_id], att
        ca = self.ca(worker, ngay)
        return ca, att if att is not None and att.shift_id == ca.id else None

    def nguon_ca(self, worker: Worker, ngay: date, att: Attendance | None = None) -> str:
        """Ca cua ngay (ca_cua_dong) lay tu dau: phan ca rieng, ca cua to ngay do, ca chung. NGUON_GIO_CONG: ca ma dong cong con giu, khac ca
        theo lich bay gio (ca cua to hoac ca chung da doi sau khi nguoi do di lam)."""
        if self.ca_cua_dong(worker, ngay, att)[0] is not self.ca(worker, ngay):
            return NGUON_GIO_CONG
        if (worker.id, ngay) in self._dl.phan_ca:
            return NGUON_PHAN_CA
        to = self.to(worker, ngay)
        return NGUON_TO if to is not None and to.ca_mac_dinh_id is not None else NGUON_CA_CHUNG

    def nghi_tuan(self, worker: Worker, ngay: date, att: Attendance | None = None) -> bool:
        """Ngay nghi hang tuan cua ca ngay do."""
        ca, ban_chep = self.ca_cua_dong(worker, ngay, att)
        return la_nghi_tuan(ca, ngay, self._att_cfg, ban_chep)

    def gio_ca(self, worker: Worker, ngay: date, att: Attendance | None = None) -> GioCa:
        ca, ban_chep = self.ca_cua_dong(worker, ngay, att)
        return gio_ca_ngay(ban_chep, ca, ngay, self.tz)

    def ngay_vao(self, worker: Worker, t: datetime, dong: dict[date, Attendance]) -> date | None:
        """Ngay cong co khung vao [gio vao ca - cho vao som, gio het ca] chua t (ca 2 bien). Xet hom nay va hom qua (ca dem bat dau toi hom qua;
        hom qua phai nam trong dot lam viec). Ca hai cung chua thi lay ca co gio vao GAN t nhat, cach deu thi hom nay. None = khong ca nao.
        dong: dong cong cua nguoi do theo ngay."""
        hom_nay = ngay_cong(t, self.tz)
        chon = []
        for ngay in (hom_nay, hom_nay - MOT_NGAY):
            ca = self.gio_ca(worker, ngay, dong.get(ngay))
            if ca.mo_cua_vao <= t <= ca.ket_thuc and (ngay == hom_nay or self.trong_dot(worker, ngay)):
                chon.append((abs(t - ca.bat_dau), ngay))
        return min(chon, key=lambda x: x[0])[1] if chon else None

    def ngay_cua_luc(self, worker: Worker, t: datetime, dong: dict[date, Attendance], sau_ca: timedelta) -> date:
        """Ngay cong cua mot thoi diem bat ky (loi nhac "co mat nhung chua cham cong"): ca co khung vao chua t (ngay_vao); khong co thi ca dem
        hom qua, neu chua qua het ca + sau_ca; con lai la ngay lich."""
        ngay, hom_nay = self.ngay_vao(worker, t, dong), ngay_cong(t, self.tz)
        if ngay is not None:
            return ngay
        hom_qua = hom_nay - MOT_NGAY
        ca = self.gio_ca(worker, hom_qua, dong.get(hom_qua))
        return hom_qua if ca.qua_dem and t <= ca.ket_thuc + sau_ca and self.trong_dot(worker, hom_qua) else hom_nay

    def cac_dot(self, worker: Worker) -> list[tuple[date | None, date | None]]:
        """Moi dot lam viec, cu truoc, dot hien tai sau cung."""
        return [*self._dl.dot_cu.get(worker.id, ()), khoang_lam_viec(worker, self.tz)]

    def dot(self, worker: Worker, ngay: date) -> tuple[date | None, date | None]:
        """Dot lam viec chua ngay; khong dot nao chua thi tra dot hien tai."""
        hien_tai = khoang_lam_viec(worker, self.tz)
        if _chua(hien_tai, ngay):
            return hien_tai
        return next((d for d in self._dl.dot_cu.get(worker.id, ()) if _chua(d, ngay)), hien_tai)

    def trong_dot(self, worker: Worker, ngay: date) -> bool:
        return _chua(self.dot(worker, ngay), ngay)

    def ten_le(self, ngay: date) -> str | None:
        return self._dl.ngay_le.get(ngay)

    def ngung_viec(self, worker: Worker, ngay: date) -> str | None:
        """Ly do ngung viec: cua rieng to ngay do, khong co thi cua ca cong truong."""
        ds = self._dl.ngung_viec
        return ds.get((ngay, self.to_id(worker, ngay)), ds.get((ngay, None)))
