"""Vi pham, bien ban, thong bao mau cho CSDL demo (DA6 buoc 5). Chi goi qua seed_demo.py --vi-pham-demo, noi da chan CSDL that.

Xac minh, ghi tay, lap, chot, nhan ban ky, bao deu di qua ham nghiep vu cua ung dung voi gio lui ve qua khu, nen so bien ban, lan thu, PDF,
nhat ky va chuong khop voi nhau. Anh, clip la hinh ve, khong co nguoi that. Khong tao tin Zalo.

Su kien camera co khoa co dinh. Su kien KHOA_CUOI ghi sau cung: da co no thi lan truoc chay tron ven, chay lai khong doi gi.
"""
import hashlib
from collections import Counter
from datetime import datetime, time, timedelta
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import AppConfig
from app.giam_sat_service import TEN_CAMERA
from app.models import BienBan, CameraGiamSat, SuKienViPham, Team, ThongBao, User, Worker
from app.services import bien_ban
from app.services.bien_ban_pdf import ve
from app.services.cham_cong import mui_gio
from app.services.cong_nhan import tao_cong_nhan
from app.services.thong_bao import DA_DOC, BaoViPham
from app.services.vi_pham import CHO_XAC_MINH
from app.services.xu_ly_vi_pham import BAO_NHAM, DUNG, ghi_tay, xac_minh
from src.giam_sat.minh_chung import ghi_clip, ghi_nhan
from src.giam_sat.su_kien import CHUA_CHAM_CONG, CHUA_RO_TEN, DA_XAC_DINH, DU_DO, NGUOI_LA, THIEU_BAO_HO
from src.giam_sat.su_kien_nguoi import KHONG_RO_MAT
from src.giam_sat.trang_thai_nguoi import AO, MU
from src.giam_sat.ve import dan, o_chu

AN, BINH, CUONG = "CN001", "CN002", "CN003"  # cung ma, ten, to voi docs/bao_cao/cong_cu/tao_du_lieu_demo.py
CONG_NHAN = {AN: ("Nguyễn Văn An", "Thợ cốp pha", 0), BINH: ("Trần Thị Bình", "Thợ cốp pha", 0), CUONG: ("Lê Văn Cường", "Thợ cốt thép", 1)}


def _khoa(so: int) -> str:
    return hashlib.md5(f"vi-pham-demo-{so}".encode()).hexdigest()


KHOA_DAU, KHOA_CUOI = _khoa(1), _khoa(99)


class DoDangError(RuntimeError):
    """Lan chay truoc bi ngat giua chung."""


def ve_nguoi(thieu=(), nguoi_la: bool = False, x: int = 640) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Hinh ve 1280x720: mot nguoi dung o hoanh do x. Tra ve (anh, khung nguoi)."""
    net = cv2.LINE_AA
    anh = np.full((720, 1280, 3), (222, 218, 212), np.uint8)
    cv2.rectangle(anh, (0, 560), (1280, 720), (160, 165, 170), -1)           # san
    cv2.rectangle(anh, (70, 210), (330, 590), (140, 120, 95), -1)            # tu
    for y in (305, 400, 495):
        cv2.line(anh, (70, y), (330, y), (105, 88, 68), 4)
    cv2.rectangle(anh, (940, 440), (1230, 466), (70, 105, 150), -1)          # ban
    for cot in (960, 1200):
        cv2.rectangle(anh, (cot, 466), (cot + 14, 620), (60, 90, 130), -1)
    da, quan, toc = (160, 190, 232), (95, 70, 50), (40, 45, 55)
    ao = (150, 128, 104) if AO in thieu else (70, 170, 120) if nguoi_la else (20, 120, 245)
    for dx in (-45, 8):
        cv2.rectangle(anh, (x + dx, 460), (x + dx + 37, 650), quan, -1)
    for huong in (-1, 1):
        cv2.line(anh, (x + huong * 58, 292), (x + huong * 92, 440), ao, 28, net)
        cv2.circle(anh, (x + huong * 94, 452), 15, da, -1, net)
    cv2.rectangle(anh, (x - 62, 268), (x + 62, 472), ao, -1)
    if AO not in thieu:
        for y in (350, 415):
            cv2.rectangle(anh, (x - 62, y), (x + 62, y + 16), (200, 245, 245), -1)
    cv2.circle(anh, (x, 205), 48, da, -1, net)
    for dx in (-17, 17):
        cv2.circle(anh, (x + dx, 208), 5, toc, -1, net)
    cv2.ellipse(anh, (x, 192), (51, 46), 0, 180, 360, toc if MU in thieu else (245, 245, 245) if nguoi_la else (0, 200, 250), -1, net)
    if MU not in thieu:
        cv2.line(anh, (x - 62, 192), (x + 62, 192), (230, 230, 230) if nguoi_la else (0, 175, 230), 9, net)
    dan(anh, o_chu("Hình vẽ minh hoạ", 22, (110, 110, 110)), 0, 720)
    return anh, (x - 118, 132, x + 118, 662)


def _jpg(anh: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", anh)[1].tobytes()


def ve_clip(tep: Path, thieu, nguoi_la: bool) -> None:
    """5 giay, nguoi di ngang phong."""
    ghi_clip(tep, [(i / 5, _jpg(cv2.resize(ve_nguoi(thieu, nguoi_la, 540 + 8 * i)[0], (640, 360)))) for i in range(25)], 5)


class _KichBan:
    """Goi theo dung thu tu thoi gian: chuong va trang Bien ban xep theo id."""

    def __init__(self, db: Session, cfg: AppConfig, nay: datetime):
        st, vp = cfg.settings, cfg.settings["vi_pham"]
        self.db, self.nay, self.tz = db, nay, mui_gio(st["attendance"])
        self.dau_ngay = datetime.combine(nay.astimezone(self.tz).date(), time(0), self.tz)
        self.thu_muc, self.luu_ngay, self.max_mb = Path(st["paths"]["giam_sat"]), st["giam_sat"]["luu_anh_ngay"], st["web"]["max_upload_mb"]
        self.cd = bien_ban.CaiDat(vp["don_vi"], vp["dia_diem"], vp["cua_so_ngay"], self.luu_ngay, Path(st["paths"]["bien_ban"]), self.thu_muc, self.tz)
        self.giam_sat = db.scalars(select(User).where(User.username == "giamsat")).one()
        self.camera = db.scalar(select(CameraGiamSat).where(CameraGiamSat.ten == TEN_CAMERA)) or CameraGiamSat(ten=TEN_CAMERA)
        self.cn = {ma: self._cong_nhan(ma, *x) for ma, x in CONG_NHAN.items()}

    def _cong_nhan(self, ma: str, ten: str, nghe: str, to: int) -> Worker:
        cac_to = self.db.scalars(select(Team).order_by(Team.id)).all()
        return self.db.scalar(select(Worker).where(Worker.code == ma)) or tao_cong_nhan(
            self.db, {"code": ma, "full_name": ten, "trade": nghe, "team_id": cac_to[min(to, len(cac_to) - 1)].id,
                      "ngay_vao_lam": (self.dau_ngay - timedelta(days=90)).date()})

    def luc(self, truoc: int, gio: float) -> datetime:
        """`truoc` ngay truoc luc `gio` gio (8.5 = 08:30). Hom nay: co lai cho nam giua 00:00 va bay gio, de khong co vi pham o tuong lai."""
        if truoc == 0:
            return self.dau_ngay + (self.nay - self.dau_ngay) * (gio / 24)
        return self.dau_ngay + timedelta(hours=gio) - timedelta(days=truoc)

    def _sau(self, t: datetime, phut: float) -> datetime:
        return min(t + timedelta(minutes=phut), self.nay)

    def thay(self, so: int, luc: datetime, loai: str, ma: str | None = None, mon=(), xu_ly: str | None = None, ly_do: str | None = None) -> SuKienViPham:
        """Camera thay vi pham: luu, bao len chuong, roi xac minh (neu co `xu_ly`) nhu luc chay that."""
        khoa, w, giay = _khoa(so), self.cn.get(ma), 40 + so % 7 * 9
        rel = None if loai == CHUA_CHAM_CONG else self._ghi_tep(luc.astimezone(self.tz), khoa, mon, loai == NGUOI_LA, ma)
        e = SuKienViPham(khoa=khoa, camera=self.camera, loai=loai, worker=w, ai_doan=w, diem=0.62 if w else None,
                         danh_tinh=DA_XAC_DINH if w else CHUA_RO_TEN, mon_thieu=list(mon), bat_dau_luc=luc, ket_thuc_luc=self._sau(luc, giay / 60),
                         anh=rel and f"{rel}.jpg", clip=rel and f"{rel}.mp4", trang_thai=CHO_XAC_MINH, tao_luc=self._sau(luc, 0.05),
                         chi_tiet={"moc_luc": luc.isoformat(), "ly_do_dong": DU_DO if mon else KHONG_RO_MAT, "lap_lai": [], "da_gop": [],
                                   "mon": {m: {"bat_dau_giay": 0.0, "ket_thuc_giay": float(giay), "ly_do": DU_DO} for m in mon}})
        self.db.add(e)
        self.db.flush()
        BaoViPham(gian_cach_phut=0).bao(self.db, e)
        self.db.flush()
        self.db.execute(update(ThongBao).where(ThongBao.su_kien_id == e.id).values(tao_luc=e.tao_luc))
        self.db.commit()
        if xu_ly:
            xac_minh(self.db, self.giam_sat, [e.id], xu_ly, self.tz, ly_do=ly_do, now=self._sau(luc, 20))
        return e

    def _ghi_tep(self, luc: datetime, khoa: str, mon, nguoi_la: bool, ma: str | None) -> str:
        rel = f"{luc:%Y-%m-%d/%H%M%S}_{khoa[:12]}"
        tep = self.thu_muc / rel
        tep.parent.mkdir(parents=True, exist_ok=True)
        anh, khung = ve_nguoi(mon, nguoi_la)
        tep.with_suffix(".jpg").write_bytes(_jpg(ghi_nhan(anh, khung, ma, mon, f"{luc:%H:%M:%S %d/%m/%Y}")))
        ve_clip(tep.with_suffix(".mp4"), mon, nguoi_la)
        return rel

    def tay(self, luc: datetime, loai: str, ma: str, mo_ta: str | None = None, anh: np.ndarray | None = None) -> SuKienViPham:
        return ghi_tay(self.db, self.giam_sat, loai, self.cn[ma].id, luc, mo_ta, anh, self.thu_muc, self.luu_ngay, self.tz, now=self._sau(luc, 25))

    def _dau(self, b: BienBan) -> str:
        return bien_ban.phien_ban(b, *bien_ban.xem(self.db, b, self.cd))

    def lap(self, ds: list[SuKienViPham], noi_dung: str, chot: bool = True) -> BienBan:
        t = self._sau(max(e.xac_minh_luc for e in ds), 30)
        b = bien_ban.tao(self.db, self.giam_sat, [e.id for e in ds], self.cd, now=t)
        b = bien_ban.sua(self.db, self.giam_sat, b.id, {"noi_dung": noi_dung}, self._dau(b), self.cd, now=t)
        return bien_ban.chot(self.db, self.giam_sat, b.id, self._dau(b), self.cd, now=self._sau(t, 15)) if chot else b

    def ky(self, b: BienBan) -> None:
        ban_ky = ve(bien_ban.noi_dung_in(b, b.thong_tin, b.lan_thu, self.cd), "ĐÃ KÝ (DEMO)")
        bien_ban.nhan_ban_ky(self.db, self.giam_sat, b.id, ban_ky, "ban_ky.pdf", self.max_mb, self._dau(b), self.cd, now=self._sau(b.chot_luc, 24 * 60))


def tao(db: Session, cfg: AppConfig, nay: datetime) -> bool:
    """False = da co tu lan truoc, khong doi gi. Can co san cac to, camera thi tu tao, va tai khoan demo `giamsat`."""
    E = SuKienViPham
    if db.scalar(select(E.id).where(E.khoa == KHOA_CUOI)):
        return False
    if db.scalar(select(E.id).where(E.khoa == KHOA_DAU)):
        raise DoDangError("du lieu vi pham demo dang do vi lan chay truoc bi ngat. Chay lai kem --reset de tao lai tu dau.")
    k = _KichBan(db, cfg, nay)
    # An: ba bien ban trong 30 ngay, lan 1 da ky, lan 2 va lan 3 cho ky
    k.ky(k.lap([k.thay(1, k.luc(20, 8.25), THIEU_BAO_HO, AN, [MU], DUNG)], "Nhắc đội mũ bảo hộ trong suốt thời gian ở khu vực làm việc."))
    k.lap([k.thay(2, k.luc(9, 14.1), THIEU_BAO_HO, AN, [AO], DUNG)], "Nhắc mặc áo phản quang trước khi vào khu vực làm việc.")
    # 7 ngay gan nhat; ngay -5 chi co Báo nhầm nen cot cua ngay do bang 0
    c1 = k.thay(3, k.luc(6, 9.3), THIEU_BAO_HO, CUONG, [MU], DUNG)
    k.thay(4, k.luc(6, 15.7), NGUOI_LA, xu_ly=DUNG)
    k.thay(5, k.luc(5, 10.2), THIEU_BAO_HO, BINH, [MU], BAO_NHAM, "Đang đội mũ, bị cột nhà che mất.")
    k.thay(6, k.luc(4, 8.6), THIEU_BAO_HO, BINH, [AO], DUNG)
    c2 = k.tay(k.luc(4, 13.75), "hut_thuoc", CUONG, "Hút thuốc cạnh khu vực để cốp pha gỗ.")
    k.lap([c1, c2], "Nhắc đội mũ bảo hộ và chỉ hút thuốc ở khu vực cho phép.", chot=False)
    k.thay(7, k.luc(4, 16.2), THIEU_BAO_HO, mon=[MU, AO], xu_ly=DUNG)
    k.thay(8, k.luc(3, 9.1), THIEU_BAO_HO, mon=[MU], xu_ly=DUNG)
    k.thay(9, k.luc(3, 11), NGUOI_LA, xu_ly=BAO_NHAM, ly_do="Khách tham quan, có người đi cùng.")
    a1 = k.thay(10, k.luc(2, 8.7), THIEU_BAO_HO, AN, [MU, AO], DUNG)
    a2 = k.tay(k.luc(2, 14.3), "khong_day_an_toan", AN, "Đứng trên giàn giáo không móc dây an toàn.", ve_nguoi()[0])
    k.lap([a1, a2], "Đã nhắc hai lần trong 30 ngày qua nhưng vẫn vi phạm.")
    k.thay(11, k.luc(1, 10.4), NGUOI_LA, xu_ly=DUNG)
    k.thay(12, k.luc(1, 13.2), THIEU_BAO_HO, mon=[AO])
    k.thay(13, k.luc(1, 15.5), THIEU_BAO_HO, BINH, [MU])
    k.thay(14, k.luc(0, 10), THIEU_BAO_HO, CUONG, [AO], DUNG)
    k.tay(k.luc(0, 13), "dung_may_sai", BINH, "Dùng máy cắt sắt khi chưa được giao.")
    k.thay(15, k.luc(0, 17), NGUOI_LA)
    k.thay(16, k.luc(0, 20), THIEU_BAO_HO, CUONG, [MU])
    # da doc cac thong bao cu hon 3 ngay, con lai de chua doc
    db.execute(update(ThongBao).where(ThongBao.tao_luc < nay - timedelta(days=3)).values(trang_thai=DA_DOC, xong_luc=nay))
    k.thay(99, k.luc(0, 21), CHUA_CHAM_CONG, BINH)  # loi nhac, khong phai vi pham: de thay no khong lot vao danh sach, bieu do
    return True


def tom_tat(db: Session) -> str:
    dem = Counter(db.scalars(select(SuKienViPham.trang_thai).where(SuKienViPham.loai != CHUA_CHAM_CONG)))
    so = db.scalars(select(BienBan.so).where(BienBan.so.is_not(None)).order_by(BienBan.id)).all()
    nhap = db.scalar(select(func.count(BienBan.id)).where(BienBan.trang_thai == bien_ban.NHAP))
    return (f"{dem[DUNG]} vi pham Dung, {dem[BAO_NHAM]} bao nham, {dem[CHO_XAC_MINH]} cho xac minh; bien ban {', '.join(so)} va {nhap} ban nhap; "
            f"{db.scalar(select(func.count(ThongBao.id)))} thong bao tren chuong")
