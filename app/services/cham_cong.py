"""Cham cong v2 (docs/LOGIC_CHAM_CONG.md, DE_TAI.md muc 7). CSDL luu gio UTC; ngay cong va gio ca tinh theo
attendance.timezone (Asia/Ho_Chi_Minh).

Phien (attendance_segments): moi lan VAO mo 1 phien, moi lan RA dong phien dang mo; vao lai KHONG xoa gio ra cu.
attendance (1 dong / cong nhan / ngay) la bang TONG HOP, tinh lai tu cac phien bang tinh_cong.tong_hop (ham thuan)
moi khi phien hoac phep cua ngay do thay doi (tinh_lai_ngay).
  - Ca, to, ngay le, dot lam viec cua mot ngay: hoi LichCa (app/services/ca.py), khong tu tim. Ngay cong = ngay BAT DAU ca (DA7 buoc 2).
  - Huong: co phien "mo" cua hom nay, hoac cua hom qua ma chua qua ket thuc ca + missing_checkout_hours -> RA cua phien do; khong co
    -> VAO. Phien mo khac khong anh huong.
  - VAO: nhan ra mat + bao ho DAT (hoac KHONG_KIEM_TRA: cong chi khuon mat, DE_TAI_DO_AN.md muc 6.1) + cong nhan
    dang lam, da dong y + thoi diem trong [bat dau - vao som, ket thuc] (ca 2 bien) cua ca hom nay hoac hom qua (LichCa.ngay_vao).
    Ngoai cua so: khong ghi, ly do ngoai_gio_vao. Trong attendance.khong_vao_cuoi_ca_phut phut cuoi ca (DA7): khong ghi, ly do sap_het_ca; luot do vao
    Viec can xu ly (quet_cong_chua_cham_cong), can bo them gio bang tay neu dung la di lam.
    Truoc khi ghi VAO: dieu_kien.kiem_tra_dieu_kien_vao_lam (DA3: chung chi, kham, hop dong; DE_TAI_DO_AN
    muc 6.3): do + che_do chan -> khong ghi, ly do khong_du_dieu_kien; do + canh_bao hoac vang -> van ghi, ket qua mang
    dieu kien de man hinh cong hien dong nhac. Luot RA khong xet dieu kien.
  - RA: nhan ra mat + ket qua khac NHIEU_NGUOI (khong xet bao ho, KHONG_CO_NGUOI van ghi ra).
  - Chong trung 2 chieu: tu moc ghi cong gan nhat (gio vao hoac gio ra cua 1 phien hom nay hay hom qua, tu dong hoac tay) toi luc nay
    chua du shifts.phut_chong_trung phut -> bo_qua_trung.
  - Thieu gio ra: tac vu nen danh_dau_thieu_gio_ra LUU phien mo qua ket thuc ca + missing_checkout_hours.
  - Cham tay theo phien: them / sua gio vao, gio ra / huy; bat buoc ly do; moi thao tac 1 dong nhat_ky_cham_cong. Gio nhap chi co gio:phut,
    ca qua dem thi ca.thoi_diem quyet dinh la cua ngay cong hay cua sang hom sau.
  - Ghi dong thoi: moi luot va moi thao tac tay chay duoi khoa_cong_nhan (khoa trong tien trinh + SELECT ... FOR UPDATE
    dong workers neu CSDL ho tro). Loi IntegrityError: xu_ly_luot rollback, doc lai, thu lai 1 lan.
"""
import threading
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import Session, selectinload

from app.db import utcnow
from app.models import DANG_LAM, Attendance, AttendanceSegment, NhatKyChamCong, Phep, PpeCheck, Shift, SuKienViPham, User, \
    Worker
from app.services import tinh_cong as tc
from app.services.ca import (HOM_SAU, MOT_NGAY, ChamCongError, LichCa, ca_mac_dinh, chep_gio_ca, chu_gio_ca, gio_ca,  # noqa: F401
                             gio_ca_ngay, khoang_lam_viec, kiem_tra_thu_tu, mui_gio, ngay_cong, ngay_nghi_tuan, thanh_gio_ca, thoi_diem)
# ca_mac_dinh, gio_ca, khoang_lam_viec: khong dung o day, chi de api.py va test goi qua cham_cong nhu truoc DA7 buoc 2
from app.services.tinh_cong import DONG, HUY, MO, THIEU_GIO_RA, THU_CONG, TU_DONG, GioCa, PhepNgay, Phien, TongHopNgay
from app.services.dieu_kien import KHONG_DU_DIEU_KIEN, DieuKienVaoLam, chan_vao, kiem_tra_dieu_kien_vao_lam
from src.checkpoint.evaluate import DAT, NHIEU_NGUOI
from src.gate.round_face import KHONG_KIEM_TRA
from src.giam_sat.su_kien import CHUA_CHAM_CONG

DUOC_VAO = (DAT, KHONG_KIEM_TRA)  # ket qua luot cho phep ghi VAO: bao ho dat, hoac cong khong kiem tra bao ho

VAO, RA = "vao", "ra"
GHI_VAO, GHI_RA, KHONG_GHI, BO_QUA_TRUNG = "ghi_vao", "ghi_ra", "khong_ghi", "bo_qua_trung"
BINH_THUONG, NGOAI_CA, CHAM_THU_CONG = "binh_thuong", "ngoai_ca", "cham_thu_cong"  # ngoai_ca: chi con de tuong thich
NGOAI_GIO_VAO = "ngoai_gio_vao"
SAP_HET_CA = "sap_het_ca"  # DA7: trong khong_vao_cuoi_ca_phut phut cuoi ca, khong co phien mo
LY_DO_KHONG_DUNG_GIO = (NGOAI_GIO_VAO, SAP_HET_CA)  # bi tu choi chi vi gio: dung tai cho quet lai cung khong ghi duoc
# nhat ky
THEM_PHIEN, SUA_VAO, SUA_RA, HUY_PHIEN = "them_phien", "sua_vao", "sua_ra", "huy_phien"
DONG_KHI_NGHI_VIEC, XAC_NHAN_KHONG_PHEP = "dong_khi_nghi_viec", "xac_nhan_khong_phep"
XAC_NHAN_VANG = "xac_nhan_vang"
BO_QUA_CHUA_CHAM_CONG = "bo_qua_chua_cham_cong"
TRONG = "(trống)"
CHAM_BU_TOI_DA_NGUOI = 100


# --- thoi gian ---
def khoang_ngay(ngay: date, tz: ZoneInfo) -> tuple[datetime, datetime]:
    """[0h, 24h) cua 1 ngay theo gio Viet Nam, de loc luot kiem tra luu bang UTC."""
    start = datetime.combine(ngay, time(0), tzinfo=tz)
    return start, start + timedelta(days=1)


def gio_phut(t: datetime | None, tz: ZoneInfo) -> str | None:
    return t.astimezone(tz).strftime("%H:%M") if t else None


def la_hom_sau(t: datetime | None, tz: ZoneInfo, ngay: date) -> bool:
    """t la gio cua sang hom sau ngay cong `ngay` (ca dem)."""
    return t is not None and ngay_cong(t, tz) == ngay + MOT_NGAY


def gio_phut_ngay(t: datetime | None, tz: ZoneInfo, ngay: date) -> str | None:
    """gio_phut, them "(hôm sau)" neu t la gio cua sang hom sau ngay cong `ngay`: "06:05 (hôm sau)"."""
    return None if t is None else gio_phut(t, tz) + (HOM_SAU if la_hom_sau(t, tz, ngay) else "")


def _gio(t: datetime | None, tz: ZoneInfo, ngay: date) -> str:
    """Gio:phut:giay de ghi nhat ky (rong -> "(trống)"). Gio cua hom sau ngay cong `ngay`: them "(hôm sau)"."""
    if t is None:
        return TRONG
    t = t.astimezone(tz)
    return f"{t:%H:%M:%S}" + (HOM_SAU if la_hom_sau(t, tz, ngay) else "")


def _khoang(vao: datetime, ra: datetime | None, tz: ZoneInfo, ngay: date) -> str:
    return f"{_gio(vao, tz, ngay)}–{_gio(ra, tz, ngay)}"


_phut = tc.phut_xuong  # giu ten cu (scripts/kich_ban_cham_cong.py ban dau)


def moc_khong_vao(ca: GioCa, att_cfg: dict) -> datetime | None:
    """DA7: tu luc nay den het ca, cong khong tu ghi gio VAO (attendance.khong_vao_cuoi_ca_phut). None = tat (0 phut)."""
    phut = att_cfg["khong_vao_cuoi_ca_phut"]
    return ca.ket_thuc - timedelta(minutes=phut) if phut else None


def han_gio_ra(ca: GioCa, att_cfg: dict) -> datetime:
    """Het ca + missing_checkout_hours. Toi luc nay, luot quet con la gio ra cua phien dang mo; qua roi thi phien la thieu gio ra."""
    return ca.ket_thuc + timedelta(hours=att_cfg["missing_checkout_hours"])


# --- khoa theo cong nhan (Q15) ---
_KHOA_CHUNG = threading.Lock()
_KHOA: dict[int, threading.RLock] = {}


@contextmanager
def khoa_cong_nhan(db: Session, *worker_ids: int):
    """Moi thay doi bang cong cua 1 cong nhan chay lan luot: khoa trong tien trinh (thread cong, API cham tay, tac vu
    nen) + SELECT ... FOR UPDATE dong workers (MariaDB / PostgreSQL; SQLite bo qua) cho nhieu tien trinh.
    Ket thuc giao dich cu truoc khi khoa va doc lai moi doi tuong sau khi khoa: MariaDB (REPEATABLE READ) chi thay du
    lieu moi nhat neu lan doc dau tien cua giao dich dien ra SAU khi da giu khoa. Loi -> rollback roi bao tiep.
    Nhieu nguoi (phan ca, DA7): giu khoa cua tat ca cung luc, lay theo thu tu id de hai lenh khong cho lan nhau."""
    db.commit()
    with _KHOA_CHUNG:
        khoa = [_KHOA.setdefault(i, threading.RLock()) for i in sorted(set(worker_ids))]
    with ExitStack() as dang_giu:
        for k in khoa:
            dang_giu.enter_context(k)
        db.expire_all()
        try:
            db.execute(select(Worker.id).where(Worker.id.in_(worker_ids)).order_by(Worker.id).with_for_update())
            yield
        except BaseException:
            db.rollback()
            raise


# --- doc du lieu ---
def cac_cong_nhan(db: Session, worker_ids) -> list[Worker]:
    """Cac cong nhan cua mot lenh cho nhieu nguoi, theo ma."""
    ds = db.scalars(select(Worker).where(Worker.id.in_(worker_ids)).order_by(Worker.code)).all()
    thieu = sorted(set(worker_ids) - {w.id for w in ds})
    if thieu:
        raise ChamCongError(f"Không có công nhân id={', '.join(map(str, thieu))}")
    return ds


def tim_bang_cong(db: Session, worker_id: int, ngay: date) -> Attendance | None:
    """Dong cong cua 1 nguoi 1 ngay, du theo ca nao (moi nguoi moi ngay toi da 1 dong)."""
    return db.scalar(select(Attendance).where(Attendance.worker_id == worker_id, Attendance.work_date == ngay))


def cac_phien(att: Attendance | None) -> list[AttendanceSegment]:
    """Cac phien con hieu luc (khong tinh phien huy) cua 1 ngay, theo gio vao."""
    return [] if att is None else sorted((s for s in att.segments if s.trang_thai != HUY), key=lambda s: s.vao_at)


def moc_gan_nhat(segs: list[AttendanceSegment]) -> tuple[datetime, str] | None:
    """Lan ghi cong gan nhat trong cac phien: (thoi diem, "vao" / "ra")."""
    moc = [(s.vao_at, VAO) for s in segs] + [(s.ra_at, RA) for s in segs if s.ra_at is not None]
    return max(moc, key=lambda m: m[0]) if moc else None


def phep_ngay(p: Phep, ca: GioCa) -> PhepNgay:
    """ca: gio ca cua ngay p.ngay (ca qua dem: gio cua phep co the la cua sang hom sau, xem ca.thoi_diem)."""
    return PhepNgay(p.loai, *(None if g is None else thoi_diem(g, ca) for g in (p.tu_gio, p.den_gio)), p.tinh_cong)


def phep_cua_ngay(db: Session, worker_id: int, ngay: date) -> list[Phep]:
    return db.scalars(select(Phep).where(Phep.worker_id == worker_id, Phep.ngay == ngay, Phep.trang_thai == "da_duyet")
                      .order_by(Phep.id)).all()


def tinh_tu_du_lieu(worker: Worker, ngay: date, att: Attendance | None, segs: list[AttendanceSegment],
                    pheps: list[Phep], lich: LichCa, att_cfg: dict, now: datetime) -> TongHopNgay:
    """Tong hop 1 ngay tu du lieu da doc (segs: moi phien cua ngay, ke ca phien huy). Dung chung cho ghi va bao cao."""
    shift, ban_chep = lich.ca_cua_dong(worker, ngay, att)
    ca = gio_ca_ngay(ban_chep, shift, ngay, lich.tz)
    vao_lam, nghi = lich.dot(worker, ngay)
    return tc.tong_hop(
        ngay, ca, [Phien(s.vao_at, s.ra_at, s.trang_thai, s.nguon_vao, s.nguon_ra) for s in segs],
        [phep_ngay(p, ca) for p in pheps], now=now, ngay_vao_lam=vao_lam, ngay_nghi_viec=nghi,
        nghi_tuan=tc.nghi_tuan_tu_cau_hinh({"ngay_nghi_tuan": ngay_nghi_tuan(shift, att_cfg, ban_chep)}),
        dung_sai_phut=att_cfg["dung_sai_phep_phut"],
        nguong_phut=att_cfg["nguong_can_giai_trinh_phut"], da_xac_nhan_khong_phep=bool(att and att.da_xac_nhan_khong_phep),
        nguong_ngay_cong=att_cfg["nguong_ngay_cong"], nghi_le=lich.ten_le(ngay) is not None,
        ngung_viec=lich.ngung_viec(worker, ngay) is not None,
        lam_dem=(time.fromisoformat(att_cfg["lam_dem"]["tu"]), time.fromisoformat(att_cfg["lam_dem"]["den"])))


def tinh_lai_ngay(db: Session, att: Attendance, att_cfg: dict, now: datetime | None = None,
                  lich: LichCa | None = None) -> TongHopNgay:
    """Tinh lai dong tong hop cua 1 ngay tu cac phien + phep (sau moi thay doi). Chua commit. lich: dung lai lich da doc cua ngay do."""
    worker, ngay = att.worker, att.work_date
    th = tinh_tu_du_lieu(worker, ngay, att, list(att.segments), phep_cua_ngay(db, worker.id, ngay),
                         lich or LichCa(db, att_cfg, ngay, ngay, [worker.id]), att_cfg, now or utcnow())
    att.check_in, att.check_out = th.check_in, th.check_out
    att.late_minutes, att.early_leave_minutes = th.late_minutes, th.early_leave_minutes
    att.worked_minutes, att.phut_lam_dem = th.worked_minutes, th.phut_lam_dem
    att.so_lan_ra_ngoai, att.phut_ra_ngoai, att.phut_cong_tac = th.so_lan_ra_ngoai, th.phut_ra_ngoai, th.phut_cong_tac
    att.status = CHAM_THU_CONG if th.co_sua_tay else BINH_THUONG
    first = cac_phien(att)[:1]
    att.ppe_check_id = first[0].vao_check_id if first else None
    return th


def _dong_de_ghi(db: Session, worker: Worker, ngay: date, att: Attendance | None, lich: LichCa, att_cfg: dict) -> Attendance:
    """Dong cong de them phien vao: chua co thi tao; chi con phien huy ma ca cua ngay da doi thi chep lai theo ca moi."""
    ca, ban_chep = lich.ca_cua_dong(worker, ngay, att)
    if ban_chep is not None:
        return att
    moi = att is None
    att = att or Attendance(worker=worker, worker_id=worker.id, work_date=ngay, status=BINH_THUONG)
    att.shift, att.shift_id = ca, ca.id
    chep_gio_ca(att, ca, att_cfg)
    if moi:
        db.add(att)
    return att


# --- cham cong tu dong (luot o cong) ---
@dataclass
class KetQuaChamCong:
    huong: str | None             # vao / ra / None (khong xet)
    hanh_dong: str                # ghi_vao / ghi_ra / khong_ghi / bo_qua_trung
    bang_cong: Attendance | None = None
    vao_lai: bool = False         # ghi_vao phien thu 2 tro di trong ngay
    # bo_qua_trung: lan ghi cong gan nhat; ngoai_gio_vao (som): gio mo cua vao; sap_het_ca: gio ra da ghi trong khung cuoi ca,
    # None = chua co
    moc: datetime | None = None
    moc_huong: str | None = None  # bo_qua_trung: lan gan nhat la vao hay ra
    ly_do: str | None = None      # khong_ghi: ngoai_gio_vao / sap_het_ca / chua_du_dieu_kien / khong_du_dieu_kien / gia_mao
    som_qua: bool = False         # ngoai_gio_vao: True = chua den gio vao, False = da het gio vao
    ca_hom_nay: str | None = None  # ngoai_gio_vao: ten va gio ca cua chinh nguoi do, de man hinh cong hien them mot dong
    tong_hop: TongHopNgay | None = None
    nhac_ve_som: bool = False     # ghi_ra: ve som KHONG phep qua nguong (khong phai ra nghi trua / cong tac co phep)
    dieu_kien: DieuKienVaoLam | None = None  # DA3: dieu kien vao lam da xet (chi luot VAO se ghi / bi chan vi dieu kien)


def cham_cong_tu_dong(db: Session, worker: Worker, ket_qua: str, t: datetime, ppe_check: PpeCheck,
                      att_cfg: dict, dk_cfg: dict | None = None) -> KetQuaChamCong:
    """Goi khi da NHAN RA cong nhan, DUOI khoa_cong_nhan. ket_qua: ket qua cua luot (sau luat nhieu_mat). Chua commit.
    dk_cfg: khoi dieu_kien trong settings (None = khong xet dieu kien, nhu truoc DA3)."""
    if ket_qua == NHIEU_NGUOI:
        return KetQuaChamCong(None, KHONG_GHI)
    tz = mui_gio(att_cfg)
    hom_nay = ngay_cong(t, tz)
    hom_qua = hom_nay - MOT_NGAY
    lich = LichCa(db, att_cfg, hom_qua, hom_nay, [worker.id])
    dong = {a.work_date: a for a in db.scalars(select(Attendance).options(selectinload(Attendance.segments)).where(
        Attendance.worker_id == worker.id, Attendance.work_date.in_((hom_qua, hom_nay))))}

    def phien_mo(ngay: date) -> AttendanceSegment | None:
        """Phien dang mo cua ngay cong do, neu luot nay con la gio ra cua no: cung ngay lich, hoac chua qua han_gio_ra."""
        mo = next((s for s in cac_phien(dong.get(ngay)) if s.trang_thai == MO), None)
        qua_han = mo is not None and ngay != hom_nay and t > han_gio_ra(lich.gio_ca(worker, ngay, dong[ngay]), att_cfg)
        return None if qua_han else mo

    mo = phien_mo(hom_nay) or phien_mo(hom_qua)
    ngay = mo.attendance.work_date if mo is not None else lich.ngay_vao(worker, t, dong) or hom_nay
    att = dong.get(ngay)
    shift, ca = lich.ca_cua_dong(worker, ngay, att)[0], lich.gio_ca(worker, ngay, att)
    segs = cac_phien(att)
    huong = RA if mo is not None else VAO
    moc = moc_gan_nhat([s for a in dong.values() for s in cac_phien(a)])
    if moc is not None and t - moc[0] < timedelta(minutes=shift.phut_chong_trung):
        return KetQuaChamCong(huong, BO_QUA_TRUNG, att, moc=moc[0], moc_huong=moc[1])

    if mo is not None:  # RA: dong phien dang mo
        mo.ra_at, mo.ra_check_id, mo.nguon_ra, mo.trang_thai = t, ppe_check.id, TU_DONG, DONG
        th = tinh_lai_ngay(db, att, att_cfg, t, lich)
        dung_sai = timedelta(minutes=att_cfg["dung_sai_phep_phut"])
        ra_nghi = ca.nghi_tu - dung_sai <= t <= ca.nghi_den
        cong_tac = any(p.loai == tc.RA_NGOAI_CONG_VIEC and p.tu and p.den and p.tu - dung_sai <= t <= p.den
                       for p in (phep_ngay(p, ca) for p in phep_cua_ngay(db, worker.id, ngay)))
        nhac = th.early_leave_minutes > att_cfg["nguong_can_giai_trinh_phut"] and not th.som_co_phep \
            and not ra_nghi and not cong_tac
        return KetQuaChamCong(RA, GHI_RA, att, tong_hop=th, nhac_ve_som=nhac)

    if t < ca.mo_cua_vao or t > ca.ket_thuc:
        return KetQuaChamCong(VAO, KHONG_GHI, att, ly_do=NGOAI_GIO_VAO, som_qua=t < ca.mo_cua_vao, moc=ca.mo_cua_vao,
                              ca_hom_nay=f"{shift.name} {chu_gio_ca(ca.bat_dau.time(), ca.ket_thuc.time())}")
    cuoi_ca = moc_khong_vao(ca, att_cfg)
    if cuoi_ca is not None and t >= cuoi_ca:
        gio_ra = max((s.ra_at for s in segs if s.ra_at is not None and s.ra_at >= cuoi_ca), default=None)
        return KetQuaChamCong(VAO, KHONG_GHI, att, ly_do=SAP_HET_CA, moc=gio_ra)
    if ket_qua not in DUOC_VAO:
        return KetQuaChamCong(VAO, KHONG_GHI, att)
    if worker.status != DANG_LAM or worker.consent_at is None:  # da loc o nhan dien (Q13); giu de chac chan
        return KetQuaChamCong(VAO, KHONG_GHI, att, ly_do="chua_du_dieu_kien")
    dk = kiem_tra_dieu_kien_vao_lam(db, worker, ngay, dk_cfg)
    if chan_vao(dk, dk_cfg):
        return KetQuaChamCong(VAO, KHONG_GHI, att, ly_do=KHONG_DU_DIEU_KIEN, dieu_kien=dk)
    att = _dong_de_ghi(db, worker, ngay, att, lich, att_cfg)
    att.segments.append(AttendanceSegment(worker_id=worker.id, vao_at=t, vao_check_id=ppe_check.id, nguon_vao=TU_DONG,
                                          trang_thai=MO))
    th = tinh_lai_ngay(db, att, att_cfg, t, lich)
    return KetQuaChamCong(VAO, GHI_VAO, att, vao_lai=bool(segs), tong_hop=th, dieu_kien=dk)


# --- thieu gio ra (Q9): tac vu nen ---
def danh_dau_thieu_gio_ra(db: Session, att_cfg: dict, now: datetime | None = None) -> int:
    """LUU phien "mo" qua (ket thuc ca + missing_checkout_hours) thanh "thieu_gio_ra" (lon hon han). Chay lai nhieu lan
    khong sai (phien da danh dau khong con "mo"). Tra ve so phien vua danh dau."""
    now, tz = now or utcnow(), mui_gio(att_cfg)

    def qua_han(att: Attendance) -> bool:
        return now > han_gio_ra(gio_ca_ngay(att, att.shift, att.work_date, tz), att_cfg)

    rows = db.execute(select(AttendanceSegment.worker_id, Attendance)
                      .join(Attendance, AttendanceSegment.attendance_id == Attendance.id)
                      .where(AttendanceSegment.trang_thai == MO)).all()
    n = 0
    for wid in sorted({wid for wid, att in rows if qua_han(att)}):
        with khoa_cong_nhan(db, wid):
            segs = db.scalars(select(AttendanceSegment).where(AttendanceSegment.worker_id == wid,
                                                              AttendanceSegment.trang_thai == MO)).all()
            touched = {}
            for s in segs:
                if qua_han(s.attendance):
                    s.trang_thai = THIEU_GIO_RA
                    touched[s.attendance_id] = s.attendance
                    n += 1
            for att in touched.values():
                tinh_lai_ngay(db, att, att_cfg, now)
            db.commit()
    return n


# --- nhat ky ---
def ghi_nhat_ky(db: Session, worker_id: int, ngay: date, hanh_dong: str, *, att: Attendance | None = None,
                seg: AttendanceSegment | None = None, phep: Phep | None = None, cu: str | None = None,
                moi: str | None = None, ly_do: str | None = None, user: User | None = None,
                now: datetime | None = None) -> NhatKyChamCong:
    db.flush()  # lay id cua dong cong / phien / phep vua tao
    nk = NhatKyChamCong(worker_id=worker_id, ngay=ngay, attendance_id=att.id if att else None,
                        segment_id=seg.id if seg else None, phep_id=phep.id if phep else None, hanh_dong=hanh_dong,
                        gia_tri_cu=cu, gia_tri_moi=moi, ly_do=ly_do, user_id=user.id if user else None,
                        thoi_diem=now or utcnow())
    db.add(nk)
    return nk


def _ly_do(ly_do: str | None) -> str:
    ly_do = (ly_do or "").strip()
    if not ly_do:
        raise ChamCongError("Bắt buộc ghi lý do khi chấm công thủ công")
    return ly_do


def _danh_dau_sua_tay(att: Attendance, user: User, now: datetime, ly_do: str, tz: ZoneInfo) -> None:
    line = f"{gio_phut(now, tz)} {now.astimezone(tz):%d/%m} {user.username}: {ly_do}"
    att.note = f"{att.note}\n{line}" if att.note else line  # tom tat; day du o nhat_ky_cham_cong
    att.updated_by, att.updated_at = user.id, now


def _kiem_tra_ngay_lam(worker: Worker, ngay: date, lich: LichCa) -> None:
    if not lich.trong_dot(worker, ngay):
        khoang = "; ".join(f"từ {dau:%d/%m/%Y}" + (f" đến {cuoi:%d/%m/%Y}" if cuoi else "") for dau, cuoi in lich.cac_dot(worker))
        raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} nằm ngoài thời gian làm việc của công nhân ({khoang})")


def _kiem_tra_thoi_diem(t: datetime, now: datetime, tz: ZoneInfo) -> None:
    if t > now:
        raise ChamCongError(f"Không chấm công cho thời điểm chưa tới ({t.astimezone(tz):%H:%M %d/%m/%Y})")


def _kiem_tra_chong_lan(db: Session, worker_id: int, ngay: date, vao: datetime, ra: datetime | None, cung_ngay: list[AttendanceSegment],
                        tz: ZoneInfo) -> None:
    """Phien [vao, ra] cua ngay cong `ngay` khong duoc chong len phien khac. Cung ngay cong: phien chua co gio ra coi nhu keo dai mai. Ngay
    cong lien truoc, lien sau (ca dem lan sang ngay khac): bo qua phien chua co gio ra, va phien dang kiem chua co gio ra thi chi xet gio vao."""
    mai = datetime.max.replace(tzinfo=tz)
    khac = [(ngay, s, ra or mai) for s in cung_ngay]
    khac += [(d, s, ra or vao + timedelta(microseconds=1)) for d, s in db.execute(
        select(Attendance.work_date, AttendanceSegment).join(Attendance, AttendanceSegment.attendance_id == Attendance.id).where(
            Attendance.worker_id == worker_id, Attendance.work_date.in_((ngay - MOT_NGAY, ngay + MOT_NGAY)),
            AttendanceSegment.trang_thai != HUY, AttendanceSegment.ra_at.is_not(None)).order_by(AttendanceSegment.vao_at))]
    for d, s, het in khac:
        if vao < (s.ra_at or mai) and s.vao_at < het:
            raise ChamCongError(f"Phiên {_khoang(vao, ra, tz, ngay)} chồng lên phiên {_khoang(s.vao_at, s.ra_at, tz, d)}"
                                + (f" của ngày {d:%d/%m/%Y}" if d != ngay else ""))


# --- cham cong thu cong theo phien (Q11) ---
def _them_phien(db: Session, worker: Worker, ngay: date, gio_vao: time | None, gio_ra: time | None, ly_do: str,
                user: User, att_cfg: dict, now: datetime, lich: LichCa | None = None) -> AttendanceSegment:
    """lich: dung lai lich da doc cua ngay do (cham bu nhieu nguoi)."""
    tz, lich = mui_gio(att_cfg), lich or LichCa(db, att_cfg, ngay, ngay, [worker.id])
    _kiem_tra_ngay_lam(worker, ngay, lich)
    if gio_vao is None:
        raise ChamCongError("Chưa có giờ vào: nhập giờ vào trước")
    att = tim_bang_cong(db, worker.id, ngay)
    ca = lich.gio_ca(worker, ngay, att)
    vao, ra = thoi_diem(gio_vao, ca), thoi_diem(gio_ra, ca) if gio_ra is not None else None
    _kiem_tra_thoi_diem(vao, now, tz)
    if ra is not None:
        _kiem_tra_thoi_diem(ra, now, tz)
        kiem_tra_thu_tu(vao, ra, ca, "Giờ ra phải sau giờ vào")
    others = cac_phien(att)
    mo = next((s for s in others if s.trang_thai == MO), None)
    if ra is None and mo is not None:
        raise ChamCongError(f"Đã có phiên đang mở (vào {_gio(mo.vao_at, tz, ngay)}): đóng phiên đó trước")
    _kiem_tra_chong_lan(db, worker.id, ngay, vao, ra, others, tz)
    att = _dong_de_ghi(db, worker, ngay, att, lich, att_cfg)
    seg = AttendanceSegment(worker_id=worker.id, vao_at=vao, ra_at=ra, nguon_vao=THU_CONG,
                            nguon_ra=THU_CONG if ra else None, trang_thai=DONG if ra else MO)
    att.segments.append(seg)
    ghi_nhat_ky(db, worker.id, ngay, THEM_PHIEN, att=att, seg=seg, moi=_khoang(vao, ra, tz, ngay), ly_do=ly_do, user=user, now=now)
    _danh_dau_sua_tay(att, user, now, ly_do, tz)
    tinh_lai_ngay(db, att, att_cfg, now, lich)
    return seg


def _sua_phien(db: Session, seg: AttendanceSegment, gio_vao: time | None, gio_ra: time | None, ly_do: str, user: User,
               att_cfg: dict, now: datetime, lich: LichCa | None = None) -> AttendanceSegment:
    tz = mui_gio(att_cfg)
    if seg.trang_thai == HUY:
        raise ChamCongError("Phiên này đã huỷ, không sửa được")
    if gio_vao is None and gio_ra is None:
        raise ChamCongError("Cần nhập giờ vào hoặc giờ ra")
    att, ngay = seg.attendance, seg.attendance.work_date
    lich = lich or LichCa(db, att_cfg, ngay, ngay, [att.worker_id])
    _kiem_tra_ngay_lam(att.worker, ngay, lich)
    ca = lich.gio_ca(att.worker, ngay, att)
    vao = thoi_diem(gio_vao, ca) if gio_vao is not None else seg.vao_at
    ra = thoi_diem(gio_ra, ca) if gio_ra is not None else seg.ra_at
    if gio_vao is not None:
        _kiem_tra_thoi_diem(vao, now, tz)
    if gio_ra is not None:
        _kiem_tra_thoi_diem(ra, now, tz)
    if ra is not None:
        kiem_tra_thu_tu(vao, ra, ca, "Giờ ra phải sau giờ vào")
    _kiem_tra_chong_lan(db, att.worker_id, ngay, vao, ra, [s for s in cac_phien(att) if s.id != seg.id], tz)
    changed = False
    if gio_vao is not None and vao != seg.vao_at:
        ghi_nhat_ky(db, att.worker_id, ngay, SUA_VAO, att=att, seg=seg, cu=_gio(seg.vao_at, tz, ngay), moi=_gio(vao, tz, ngay), ly_do=ly_do,
                    user=user, now=now)
        seg.vao_at, seg.nguon_vao, changed = vao, THU_CONG, True
    if gio_ra is not None and (ra != seg.ra_at or seg.trang_thai != DONG):
        cu = "(thiếu giờ ra)" if seg.ra_at is None and seg.trang_thai == THIEU_GIO_RA else _gio(seg.ra_at, tz, ngay)
        ghi_nhat_ky(db, att.worker_id, ngay, SUA_RA, att=att, seg=seg, cu=cu, moi=_gio(ra, tz, ngay), ly_do=ly_do, user=user, now=now)
        seg.ra_at, seg.nguon_ra, seg.trang_thai, changed = ra, THU_CONG, DONG, True
    if not changed:
        raise ChamCongError("Giờ nhập giống giờ đang có, không có gì để sửa")
    _danh_dau_sua_tay(att, user, now, ly_do, tz)
    tinh_lai_ngay(db, att, att_cfg, now, lich)
    return seg


def them_phien(db: Session, worker: Worker, ngay: date, gio_vao: time | None, gio_ra: time | None, ly_do: str,
               user: User, att_cfg: dict, now: datetime | None = None) -> AttendanceSegment:
    """Them 1 phien cua ngay cong `ngay` (gio ra co the trong = phien dang mo). Tu choi: thoi diem chua toi, ra <= vao, chong lan phien
    khac, ngoai cac dot lam viec, da co phien mo ma them phien mo nua."""
    ly_do = _ly_do(ly_do)
    with khoa_cong_nhan(db, worker.id):
        seg = _them_phien(db, worker, ngay, gio_vao, gio_ra, ly_do, user, att_cfg, now or utcnow())
        db.commit()
    return seg


def sua_phien(db: Session, seg: AttendanceSegment, gio_vao: time | None, gio_ra: time | None, ly_do: str,
              user: User, att_cfg: dict, now: datetime | None = None) -> AttendanceSegment:
    """Sua gio vao / gio ra cua 1 phien (ke ca dong phien thieu gio ra). Moi thay doi 1 dong nhat ky (cu, moi)."""
    ly_do = _ly_do(ly_do)
    with khoa_cong_nhan(db, seg.worker_id):
        seg = _sua_phien(db, seg, gio_vao, gio_ra, ly_do, user, att_cfg, now or utcnow())
        db.commit()
    return seg


def phien_chua_ra(att: Attendance | None) -> AttendanceSegment | None:
    """Phien dang mo hoac da danh dau thieu gio ra cua 1 ngay (moi ngay toi da 1 phien nhu vay)."""
    return next((s for s in reversed(cac_phien(att)) if s.trang_thai in (MO, THIEU_GIO_RA)), None)


def cham_bu_nhieu_nguoi(db: Session, worker_ids: list[int], ngay: date, gio_vao: time | None, gio_ra: time | None, ly_do: str,
                        user: User, att_cfg: dict, now: datetime | None = None) -> list[AttendanceSegment]:
    """DA7: cham bu cung mot gio cho nhieu nguoi (cong mat dien, dien cong tac quen quet). Co gio vao: them 1 phien cho tung nguoi (gio ra trong =
    phien dang mo). Khong co gio vao: gio ra dong phien chua co gio ra cua tung nguoi. Mot nguoi sai thi khong ghi cho ai: cau loi neu du moi nguoi
    sai, loi giong nhau thi gom lai. Moi nguoi mot dong nhat ky nhu cham tay."""
    ly_do, now = _ly_do(ly_do), now or utcnow()
    if gio_vao is None and gio_ra is None:
        raise ChamCongError("Cần nhập giờ vào hoặc giờ ra")
    so_nguoi = len(set(worker_ids))
    if not so_nguoi:
        raise ChamCongError("Chưa chọn công nhân nào")
    if so_nguoi > CHAM_BU_TOI_DA_NGUOI:
        raise ChamCongError(f"Mỗi lần chấm bù tối đa {CHAM_BU_TOI_DA_NGUOI} người (đang chọn {so_nguoi} người)")
    segs, loi = [], {}
    with khoa_cong_nhan(db, *worker_ids):
        cong_nhan, lich = cac_cong_nhan(db, worker_ids), LichCa(db, att_cfg, ngay, ngay, worker_ids)
        for w in cong_nhan:
            try:
                if gio_vao is not None:
                    segs.append(_them_phien(db, w, ngay, gio_vao, gio_ra, ly_do, user, att_cfg, now, lich))
                    continue
                seg = phien_chua_ra(tim_bang_cong(db, w.id, ngay))
                if seg is None:
                    raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} không có phiên nào chưa có giờ ra")
                segs.append(_sua_phien(db, seg, None, gio_ra, ly_do, user, att_cfg, now, lich))
            except ChamCongError as e:
                loi.setdefault(str(e), []).append(f"{w.code} {w.full_name}")
        if loi:  # khoa_cong_nhan rollback ca nhung nguoi khong sai
            raise ChamCongError("Chưa ghi cho ai. " + ". ".join(f"{', '.join(ds)}: {cau}" for cau, ds in loi.items()))
        db.commit()
    return segs


def huy_phien(db: Session, seg: AttendanceSegment, ly_do: str, user: User, att_cfg: dict,
              now: datetime | None = None) -> AttendanceSegment:
    ly_do, now, tz = _ly_do(ly_do), now or utcnow(), mui_gio(att_cfg)
    with khoa_cong_nhan(db, seg.worker_id):
        if seg.trang_thai == HUY:
            raise ChamCongError("Phiên này đã huỷ")
        att = seg.attendance
        ghi_nhat_ky(db, att.worker_id, att.work_date, HUY_PHIEN, att=att, seg=seg, cu=_khoang(seg.vao_at, seg.ra_at, tz, att.work_date),
                    moi="(huỷ)", ly_do=ly_do, user=user, now=now)
        seg.trang_thai = HUY
        _danh_dau_sua_tay(att, user, now, ly_do, tz)
        tinh_lai_ngay(db, att, att_cfg, now)
        db.commit()
    return seg


def cham_thu_cong(db: Session, worker: Worker, ngay: date, gio_vao: time | None, gio_ra: time | None, ly_do: str,
                  user: User, att_cfg: dict, now: datetime | None = None) -> Attendance:
    """API cu (POST /api/cham-cong-thu-cong): them / sua gio vao, gio ra CUA NGAY. Ngay chua co phien -> them 1 phien;
    da co -> gio vao sua phien DAU, gio ra sua (hoac dong) phien CUOI. Cung kiem tra va nhat ky nhu thao tac theo phien."""
    ly_do, now = _ly_do(ly_do), now or utcnow()
    if gio_vao is None and gio_ra is None:
        raise ChamCongError("Cần nhập giờ vào hoặc giờ ra")
    with khoa_cong_nhan(db, worker.id):
        segs = cac_phien(tim_bang_cong(db, worker.id, ngay))
        if not segs:
            _them_phien(db, worker, ngay, gio_vao, gio_ra, ly_do, user, att_cfg, now)
        else:
            if gio_vao is not None:
                _sua_phien(db, segs[0], gio_vao, None, ly_do, user, att_cfg, now)
            if gio_ra is not None:
                _sua_phien(db, cac_phien(segs[0].attendance)[-1], None, gio_ra, ly_do, user, att_cfg, now)
        db.commit()
    return tim_bang_cong(db, worker.id, ngay)


def dong_phien_khi_nghi_viec(db: Session, worker: Worker, user: User | None, att_cfg: dict, now: datetime) -> int:
    """Q12, goi DUOI khoa_cong_nhan: dong moi phien dang mo tai thoi diem cho nghi viec (nguon tay, nhat ky)."""
    tz = mui_gio(att_cfg)
    segs = db.scalars(select(AttendanceSegment).where(AttendanceSegment.worker_id == worker.id,
                                                      AttendanceSegment.trang_thai == MO)).all()
    for s in segs:
        ra = max(now, s.vao_at)
        ghi_nhat_ky(db, worker.id, s.attendance.work_date, DONG_KHI_NGHI_VIEC, att=s.attendance, seg=s, cu=TRONG,
                    moi=_gio(ra, tz, s.attendance.work_date), ly_do="Cho nghỉ việc", user=user, now=now)
        s.ra_at, s.nguon_ra, s.trang_thai = ra, THU_CONG, DONG
        tinh_lai_ngay(db, s.attendance, att_cfg, now)
    return len(segs)


def xac_nhan_khong_phep(db: Session, att: Attendance, ly_do: str | None, user: User, att_cfg: dict,
                        now: datetime | None = None) -> Attendance:
    """Q21: can bo xac nhan ngay di muon / ve som la KHONG co phep -> roi khoi danh sach Viec can xu ly (co nhat ky)."""
    now = now or utcnow()
    with khoa_cong_nhan(db, att.worker_id):
        att.da_xac_nhan_khong_phep = True
        ghi_nhat_ky(db, att.worker_id, att.work_date, XAC_NHAN_KHONG_PHEP, att=att,
                    moi=f"muộn {att.late_minutes} phút, về sớm {att.early_leave_minutes} phút",
                    ly_do=(ly_do or "").strip() or "Xác nhận không phép", user=user, now=now)
        db.commit()
    return att


def cua_so_vang(att_cfg: dict, now: datetime) -> tuple[date, date]:
    """Cac ngay xet "Vang chua co phep": tu hom nay - attendance.vang_xet_toi_da_ngay den hom qua (0 -> khong co ngay nao)."""
    hom_nay = ngay_cong(now, mui_gio(att_cfg))
    return hom_nay - timedelta(days=att_cfg["vang_xet_toi_da_ngay"]), hom_nay - timedelta(days=1)


def xac_nhan_vang(db: Session, worker: Worker, ngay: date, ly_do: str | None, user: User, att_cfg: dict,
                  now: datetime | None = None) -> NhatKyChamCong:
    """Can bo xac nhan ngay vang la KHONG co phep. Chi ghi 1 dong nhat ky (attendance_id NULL, khong tao dong attendance):
    ngay van la vang, ngay cong 0, bang thang van dem vang; chi roi khoi danh sach Viec can xu ly."""
    now = now or utcnow()
    tu, den = cua_so_vang(att_cfg, now)
    with khoa_cong_nhan(db, worker.id):
        att = tim_bang_cong(db, worker.id, ngay)
        th = tinh_tu_du_lieu(worker, ngay, att, list(att.segments) if att else [], phep_cua_ngay(db, worker.id, ngay),
                             LichCa(db, att_cfg, ngay, ngay, [worker.id]), att_cfg, now)
        if th.trang_thai_ngay != tc.TT_VANG:
            raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} không phải ngày vắng "
                                f"(đang là: {tc.TEN_TRANG_THAI[th.trang_thai_ngay]}), không xác nhận được")
        if db.scalar(select(NhatKyChamCong.id).where(NhatKyChamCong.worker_id == worker.id, NhatKyChamCong.ngay == ngay,
                                                     NhatKyChamCong.hanh_dong == XAC_NHAN_VANG).limit(1)) is not None:
            raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} đã được xác nhận vắng không phép")
        if not tu <= ngay <= den:
            raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} nằm ngoài khoảng xét vắng ({tu:%d/%m/%Y} – {den:%d/%m/%Y})")
        nk = ghi_nhat_ky(db, worker.id, ngay, XAC_NHAN_VANG, moi="vắng cả ngày, không phép",
                         ly_do=(ly_do or "").strip() or "Xác nhận không phép", user=user, now=now)
        db.commit()
    return nk


# --- co mat nhung chua cham cong (DA5a): camera phong lab thay, nhung khong co phien cong. Chi la loi nhac o Viec can xu ly ---
def ma_duoc_phep_co_mat(db: Session, vua_ra_phut: float, now: datetime | None = None) -> set[str]:
    """Ma cong nhan co phien dang mo (moi ngay, vi ca dem) hoac vua cham cong ra trong vua_ra_phut phut gan nhat. Chi doc."""
    P, moc = AttendanceSegment, (now or utcnow()) - timedelta(minutes=vua_ra_phut)
    return set(db.scalars(select(Worker.code).join(P, P.worker_id == Worker.id).where(
        or_(P.trang_thai == MO, and_(P.trang_thai != HUY, P.ra_at >= moc)))))


def cau_cac_lan(cac_lan: list[datetime], tz: ZoneInfo) -> str:
    """"lúc 17:00", hoac "lần đầu 16:45, lần cuối 17:10". cac_lan: khong rong, theo thu tu thoi gian."""
    dau, cuoi = gio_phut(cac_lan[0], tz), gio_phut(cac_lan[-1], tz)
    return f"lúc {dau}" if dau == cuoi else f"lần đầu {dau}, lần cuối {cuoi}"


def dong_cong(db: Session, cac_id, tu: date, den: date) -> dict[int, dict[date, Attendance]]:
    """Cong nhan -> ngay cong -> dong cong (kem phien), trong [tu, den] va moi dong con phien dang mo. 2 truy van."""
    out: dict[int, dict[date, Attendance]] = {}
    for a in db.scalars(select(Attendance).options(selectinload(Attendance.segments)).where(Attendance.worker_id.in_(list(cac_id)), or_(
            Attendance.work_date.between(tu, den),
            Attendance.id.in_(select(AttendanceSegment.attendance_id).where(AttendanceSegment.trang_thai == MO))))):
        out.setdefault(a.worker_id, {})[a.work_date] = a
    return out


def _theo_ngay_cong(cac_luc, dong: dict[int, dict[date, Attendance]], lich: LichCa, tu: date, att_cfg: dict) -> \
        dict[tuple[int, date], list[datetime]]:
    """Gom cac lan thay (cong nhan, luc; cu truoc) theo ngay cong cua luc do: 03:00 cua nguoi lam ca dem la ngay bat dau ca. Bo ngay truoc tu."""
    sau_ca, out = timedelta(hours=att_cfg["missing_checkout_hours"]), {}
    for w, luc in cac_luc:
        ngay = lich.ngay_cua_luc(w, luc, dong.get(w.id, {}), sau_ca)
        if ngay >= tu:
            out.setdefault((w.id, ngay), []).append(luc)
    return out


@dataclass(frozen=True)
class CoMatChuaChamCong:
    """Camera phong lab thay 1 cong nhan trong 1 ngay cong."""
    worker: Worker
    ngay: date
    cac_lan: list[datetime]  # luc bat dau cac lan thay CHUA co phien cong nao tinh cho luc do; rong = khong con gi de nhac
    bo_qua: bool

    def mo_ta(self, tz: ZoneInfo) -> str:
        return f"Camera phòng lab thấy {cau_cac_lan(self.cac_lan, tz)}, chưa có giờ vào"


def co_mat_chua_cham_cong(db: Session, att_cfg: dict, now: datetime, team_id: int | None = None, worker_id: int | None = None,
                          lich: LichCa | None = None) -> dict[tuple[int, date], CoMatChuaChamCong]:
    """Moi (cong nhan, ngay cong) co su kien chua_cham_cong, tu hom nay - attendance.vang_xet_toi_da_ngay den hom nay. So truy van
    co dinh: 1 neu khong co su kien nao, khong thi them 8 (them 3 khi duoc dua lich). lich: phai doc tu truoc ngay dau cua so 1 ngay.
    Mot lan thay coi nhu DA co cong khi co phien chua huy cua ngay cong do hoac ngay cong truoc, va: ra sau luc bat dau thay, hoac chua
    co gio ra (phien dang mo; phien cua chinh ngay do bi thieu gio ra)."""
    tz = mui_gio(att_cfg)
    hom_nay = ngay_cong(now, tz)
    tu = hom_nay - timedelta(days=att_cfg["vang_xet_toi_da_ngay"])
    E, N = SuKienViPham, NhatKyChamCong
    q = select(E.bat_dau_luc, Worker).join(Worker, E.worker_id == Worker.id).where(
        E.loai == CHUA_CHAM_CONG, E.bat_dau_luc >= khoang_ngay(tu, tz)[0], E.bat_dau_luc < khoang_ngay(hom_nay, tz)[1])
    if team_id is not None:
        q = q.where(Worker.team_id == team_id)
    if worker_id is not None:
        q = q.where(Worker.id == worker_id)
    su_kien = db.execute(q.order_by(E.bat_dau_luc)).all()
    if not su_kien:
        return {}
    cong_nhan = {w.id: w for _, w in su_kien}
    lich = lich or LichCa(db, att_cfg, tu - MOT_NGAY, hom_nay, cong_nhan)
    dong = dong_cong(db, cong_nhan, tu - MOT_NGAY, hom_nay)
    bo_qua = {tuple(x) for x in db.execute(select(N.worker_id, N.ngay).where(
        N.hanh_dong == BO_QUA_CHUA_CHAM_CONG, N.ngay >= tu, N.ngay <= hom_nay))}

    def co_cong(wid: int, ngay: date, luc: datetime) -> bool:
        return any(s.ra_at > luc if s.ra_at is not None else s.trang_thai == MO or d == ngay
                   for d, a in dong.get(wid, {}).items() if d <= ngay for s in cac_phien(a))
    return {(wid, ngay): CoMatChuaChamCong(cong_nhan[wid], ngay, [t for t in ds if not co_cong(wid, ngay, t)], (wid, ngay) in bo_qua)
            for (wid, ngay), ds in _theo_ngay_cong(((w, luc) for luc, w in su_kien), dong, lich, tu, att_cfg).items()}


@dataclass(frozen=True)
class QuetCongChuaChamCong:
    """DA7: 1 cong nhan quet o cong luc cuoi ca / sau gio lam cua 1 ngay cong, ma ngay do chua co gio cong nao toi luc do."""
    worker: Worker
    ngay: date
    cac_lan: list[datetime]   # khong bao gio rong
    gio_ra: datetime | None   # gio ra cuoi cung cua ngay; None = ngay chua co phien nao
    bo_qua: bool
    di_cong_tac: bool = False  # co phep ra ngoai cong viec toi cuoi ca: khong co muc nhac rieng, muc "Vang" van ghi da quet o cong

    def tinh_trang(self, tz: ZoneInfo) -> str:
        return f"sau giờ ra {gio_phut(self.gio_ra, tz)}" if self.gio_ra is not None else "chưa có giờ vào"

    def mo_ta(self, tz: ZoneInfo) -> str:
        return f"Quét ở cổng {cau_cac_lan(self.cac_lan, tz)}, {self.tinh_trang(tz)}"


def quet_cong_chua_cham_cong(db: Session, att_cfg: dict, now: datetime, team_id: int | None = None, worker_id: int | None = None,
                             lich: LichCa | None = None, ca_cong_tac: bool = False) -> dict[tuple[int, date], QuetCongChuaChamCong]:
    """Nguon thu hai cua loai co_mat_chua_cham_cong: luot o cong da nhan ra cong nhan nhung khong ghi gio vao vi sap_het_ca /
    ngoai_gio_vao, thoi diem tu moc_khong_vao den han_gio_ra (ca 2 bien) cua ca ngay cong do, trong cung cua so ngay voi
    nguon camera. Khong nhac khi ngay do da co phien dang mo, thieu gio ra (da co muc rieng), gio ra tu moc_khong_vao tro di,
    hoac phep ra ngoai cong viec da duyet co den_gio tu moc_khong_vao tro di (di cong tac toi cuoi ca: coi nhu da co gio cuoi
    ca; ca_cong_tac = True thi van tra ve, danh dau di_cong_tac). So truy van co dinh: 1 neu khong co luot nao, khong thi them 10
    (them 5 khi duoc dua lich). lich: phai doc tu truoc ngay dau cua so 1 ngay. khong_vao_cuoi_ca_phut = 0: khong co nguon nay."""
    if not att_cfg["khong_vao_cuoi_ca_phut"]:
        return {}
    tz = mui_gio(att_cfg)
    hom_nay = ngay_cong(now, tz)
    tu = hom_nay - timedelta(days=att_cfg["vang_xet_toi_da_ngay"])
    C, N = PpeCheck, NhatKyChamCong
    q = select(C.worker_id, C.checked_at).where(
        C.worker_id.is_not(None), C.action_reason.in_(LY_DO_KHONG_DUNG_GIO), C.checked_at >= khoang_ngay(tu, tz)[0],
        C.checked_at < khoang_ngay(hom_nay, tz)[1])
    if team_id is not None:
        q = q.join(Worker, C.worker_id == Worker.id).where(Worker.team_id == team_id)
    if worker_id is not None:
        q = q.where(C.worker_id == worker_id)
    luot = db.execute(q.order_by(C.checked_at)).all()
    if not luot:
        return {}
    cac_id = {wid for wid, _ in luot}
    cong_nhan = {w.id: w for w in db.scalars(select(Worker).where(Worker.id.in_(cac_id)))}
    lich = lich or LichCa(db, att_cfg, tu - MOT_NGAY, hom_nay, cac_id)
    dong = dong_cong(db, cac_id, tu - MOT_NGAY, hom_nay)
    bo_qua = {tuple(x) for x in db.execute(select(N.worker_id, N.ngay).where(
        N.hanh_dong == BO_QUA_CHUA_CHAM_CONG, N.ngay >= tu, N.ngay <= hom_nay))}
    cong_tac: dict[tuple[int, date], list[Phep]] = {}
    for p in db.scalars(select(Phep).where(Phep.worker_id.in_(cac_id), Phep.ngay >= tu, Phep.ngay <= hom_nay,
                                           Phep.loai == tc.RA_NGOAI_CONG_VIEC, Phep.trang_thai == "da_duyet")):
        cong_tac.setdefault((p.worker_id, p.ngay), []).append(p)
    out = {}
    for (wid, ngay), ds in _theo_ngay_cong(((cong_nhan[wid], luc) for wid, luc in luot), dong, lich, tu, att_cfg).items():
        att = dong.get(wid, {}).get(ngay)
        ca, segs = lich.gio_ca(cong_nhan[wid], ngay, att), cac_phien(att)
        dau, cuoi = moc_khong_vao(ca, att_cfg), han_gio_ra(ca, att_cfg)
        cac_lan = [t for t in ds if dau <= t <= cuoi]
        if not cac_lan or any(s.ra_at is None or s.ra_at >= dau for s in segs):
            continue
        di_cong_tac = any(p.den and p.den >= dau for p in (phep_ngay(p, ca) for p in cong_tac.get((wid, ngay), ())))
        if ca_cong_tac or not di_cong_tac:
            out[wid, ngay] = QuetCongChuaChamCong(cong_nhan[wid], ngay, cac_lan, max((s.ra_at for s in segs), default=None),
                                                  (wid, ngay) in bo_qua, di_cong_tac)
    return out


def mo_ta_co_mat(camera: CoMatChuaChamCong | None, cong: QuetCongChuaChamCong | None, tz: ZoneInfo) -> str | None:
    """Mo ta muc co_mat_chua_cham_cong cua 1 cong nhan trong 1 ngay, gop hai nguon. None = khong con gi de nhac."""
    if camera is None or not camera.cac_lan:
        return None if cong is None else cong.mo_ta(tz)
    if cong is None:
        return camera.mo_ta(tz)
    return f"Camera phòng lab thấy {cau_cac_lan(camera.cac_lan, tz)}, quét ở cổng {cau_cac_lan(cong.cac_lan, tz)}, " \
           f"{cong.tinh_trang(tz)}"


def bo_qua_chua_cham_cong(db: Session, worker: Worker, ngay: date, ly_do: str | None, user: User, att_cfg: dict,
                          now: datetime | None = None) -> NhatKyChamCong:
    """Can bo bo qua loi nhac cua ngay do (ca hai nguon: camera va cong). Nhu xac_nhan_vang: chi ghi 1 dong nhat ky, khong tao
    va khong sua phien cong."""
    now, ly_do = now or utcnow(), (ly_do or "").strip()
    if not ly_do:
        raise ChamCongError("Bắt buộc ghi lý do khi bỏ qua")
    with khoa_cong_nhan(db, worker.id):
        camera, cong = (nguon(db, att_cfg, now, worker_id=worker.id).get((worker.id, ngay))
                        for nguon in (co_mat_chua_cham_cong, quet_cong_chua_cham_cong))
        mo_ta = mo_ta_co_mat(camera, cong, mui_gio(att_cfg))
        if mo_ta is None:
            raise ChamCongError(f"Ngày {ngay:%d/%m/%Y} không có lời nhắc có mặt nhưng chưa chấm công")
        if (camera or cong).bo_qua:
            raise ChamCongError(f"Lời nhắc ngày {ngay:%d/%m/%Y} đã được bỏ qua")
        nk = ghi_nhat_ky(db, worker.id, ngay, BO_QUA_CHUA_CHAM_CONG, moi=mo_ta, ly_do=ly_do, user=user, now=now)
        db.commit()
    return nk


# --- sua ca lam (trang Cau hinh ca) ---
SHIFT_FIELDS = ("name", "start_time", "end_time", "break_start", "break_minutes", "grace_minutes", "early_checkin_minutes",
                "phut_chong_trung")
CA_DAI_NHAT_GIO = 16


def kiem_tra_ca(new: dict, nghi_tuan: list[str] | None, cho_qua_dem: bool) -> None:
    """new: du SHIFT_FIELDS. Dung chung cho sua ca va tao ca. cho_qua_dem = False: gio het ca phai sau gio vao ca."""
    if nghi_tuan is not None and any(x not in tc.THU for x in nghi_tuan):
        raise ChamCongError(f"Ngày nghỉ hằng tuần không hợp lệ: {', '.join(x for x in nghi_tuan if x not in tc.THU)}")
    if not str(new["name"] or "").strip():
        raise ChamCongError("Tên ca không được để trống")
    if not cho_qua_dem and new["end_time"] <= new["start_time"]:
        raise ChamCongError("Giờ kết thúc ca phải sau giờ bắt đầu (trang này chưa đặt được ca qua đêm)")
    if new["end_time"] == new["start_time"]:
        raise ChamCongError("Giờ vào ca và giờ hết ca không được trùng nhau")
    for k, lo, hi, label in (("break_minutes", 0, 240, "Số phút nghỉ"), ("grace_minutes", 0, 120, "Số phút ân hạn"),
                             ("early_checkin_minutes", 0, 240, "Số phút cho vào sớm"),
                             ("phut_chong_trung", 1, 120, "Số phút chống quét trùng")):
        if not lo <= int(new[k]) <= hi:
            raise ChamCongError(f"{label} phải từ {lo} đến {hi}")
    ca = thanh_gio_ca(date(2000, 1, 1), ZoneInfo("UTC"), new["start_time"], new["end_time"], new["break_start"],
                      int(new["break_minutes"]), int(new["grace_minutes"]), int(new["early_checkin_minutes"]))
    if ca.ket_thuc - ca.bat_dau > timedelta(hours=CA_DAI_NHAT_GIO):
        raise ChamCongError(f"Ca dài tối đa {CA_DAI_NHAT_GIO} giờ")
    if ca.mo_cua_vao.date() < ca.bat_dau.date():  # moi luot quet chi xet ca cua hom nay va hom qua
        raise ChamCongError(f"Ca vào lúc {new['start_time']:%H:%M} thì số phút cho vào sớm tối đa là "
                            f"{new['start_time'].hour * 60 + new['start_time'].minute}, không được lùi sang hôm trước")
    if new["break_minutes"] and not ca.bat_dau <= ca.nghi_tu <= ca.nghi_den <= ca.ket_thuc:
        raise ChamCongError("Giờ nghỉ phải nằm trong giờ ca")


def dat_gia_tri_ca(shift: Shift, values: dict, nghi_tuan: list[str] | None) -> None:
    """Goi SAU kiem_tra_ca."""
    for k, v in values.items():
        setattr(shift, k, v.strip() if isinstance(v, str) else v)
    if nghi_tuan is not None:
        shift.ngay_nghi_tuan = ",".join(sorted(set(nghi_tuan), key=list(tc.THU).index))
    shift.is_overnight = shift.end_time <= shift.start_time


def sua_ca(db: Session, shift: Shift, data: dict, att_cfg: dict, now: datetime | None = None, cho_qua_dem: bool = False) -> int:
    """Sua ca. Kiem tra hop le roi chep lai gio ca, ngay nghi tuan va tinh lai cho cac dong HOM NAY va dong ca dem HOM QUA chua het ca; dong
    cu hon giu ban da chep nen so lieu khong doi. Tra ve so dong da tinh lai."""
    values = {k: data[k] for k in SHIFT_FIELDS if k in data and data[k] is not None}
    nghi_tuan = data.get("ngay_nghi_tuan")  # danh sach ten ngay; [] = khong co ngay nghi hang tuan
    kiem_tra_ca({k: values.get(k, getattr(shift, k)) for k in SHIFT_FIELDS}, nghi_tuan, cho_qua_dem)
    tz, now = mui_gio(att_cfg), now or utcnow()
    hom_nay = ngay_cong(now, tz)
    rows = [a for a in db.scalars(select(Attendance).where(Attendance.shift_id == shift.id,
                                                           Attendance.work_date.in_((hom_nay, hom_nay - MOT_NGAY))))
            if a.work_date == hom_nay or now < gio_ca_ngay(a, shift, a.work_date, tz).ket_thuc]  # theo gio ca TRUOC khi sua
    if nghi_tuan is not None:  # dong cu chua co ban chep ngay nghi tuan: giu theo ca truoc khi sua
        db.execute(update(Attendance).where(Attendance.shift_id == shift.id, Attendance.ca_nghi_tuan.is_(None)).values(
            ca_nghi_tuan=",".join(ngay_nghi_tuan(shift, att_cfg))))
    dat_gia_tri_ca(shift, values, nghi_tuan)
    for a in rows:
        chep_gio_ca(a, shift, att_cfg)
        tinh_lai_ngay(db, a, att_cfg, now)
    db.commit()
    return len(rows)
