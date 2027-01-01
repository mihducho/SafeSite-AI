"""Luu su kien cua giam sat vao CSDL va don anh, clip qua han (DA5; docs/GIAM_SAT_PHONG_LAB.md). Su kien chua_cham_cong luu chung bang
nhung chi la loi nhac (Viec can xu ly), KHONG phai vi pham: khong thong bao, khong anh, khong clip.

HangChoGhi: hang cho co gioi han va MOT luong ghi. Moi su kien co mot khoa ngau nhien sinh luc mo; ghi lai cung khoa thi cap nhat dong cu, nen
CSDL loi giua chung khong tao trung. Hang cho giu trang thai MOI NHAT cua tung su kien, theo thu tu su kien vao hang.
Tep anh, clip chi duoc ghi sau khi dong su kien da commit (khi_da_luu), va duong dan chi vao CSDL sau khi ghi tep xong.
Tin "vi_pham" cho giao dien (khi_doi) cung chi gui sau khi da commit; loi khi gui khong lam ghi lai.
Thong bao (DA6 buoc 4, app/services/thong_bao.py BaoViPham) luu cung giao dich voi su kien, trong savepoint: loi o do khong lam mat su kien.

Vi pham da duoc nguoi xac minh (DA6, app/services/xu_ly_vi_pham.py; trang_thai khac cho_xac_minh): giam sat khong ghi de NGUOI_CHOT va khong
xoa dong khi su kien bi gop, chi dong lai. MinhChung van xoa anh, clip cua su kien bi gop nen NoiLuuViPham giu truoc mot ban sao.
"""
import logging
import os
import re
import shutil
import threading
import uuid
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.exc import InterfaceError, InternalError, OperationalError
from sqlalchemy.exc import TimeoutError as HetKetNoi

from app.db import Database, utcnow
from app.models import SuKienViPham, Worker
from src.giam_sat.minh_chung import DUOI, NHO_SU_KIEN
from src.giam_sat.su_kien import CHUA_CHAM_CONG, DA_XAC_DINH, GOP, SuKien, ThayDoi
from src.giam_sat.su_kien_nguoi import SuKienNguoi

log = logging.getLogger("uvicorn.error")
CHO_XAC_MINH = "cho_xac_minh"
TAT_DOT_NGOT = "tat_dot_ngot"   # ly do dong: su kien con mo tu lan chay truoc
DA_GOP = "da_gop"               # ly do dong: da gop vao su kien khac, giu lai vi nguoi da xac minh
NGUOI_CHOT = ("worker_id", "danh_tinh", "diem", "nguoi_ai_doan")  # da xac minh thi giam sat khong ghi de
SO_CHO_TOI_DA = 500             # so su kien co thay doi dang cho
CHO_LAI_GIAY = (1.0, 2.0, 5.0, 10.0, 30.0)
LOI_KET_NOI = (OperationalError, InterfaceError, InternalError, HetKetNoi, OSError)  # tam thoi: thu lai mai
THU_TOI_DA = 5                  # loi khac: thu bay nhieu lan roi bo, de khong chan cac su kien sau
THU_THONG_BAO = 3               # mat ket noi, khoa cheo ngay luc tao thong bao: bay nhieu lan thi luu su kien khong kem thong bao
TEN_TEP = re.compile(r"\d{6}_[0-9a-f]{12}\.(jpg|mp4)")


@dataclass
class _Viec:
    luu: dict | None = None                       # moi truong can ghi cua su kien
    tep: dict = field(default_factory=dict)       # {"anh" | "clip": duong dan tuong doi}
    xoa: bool = False
    bo_tep: Callable[[], None] | None = None      # xem HangChoGhi.xoa
    vao: str | None = None                        # khoa cua su kien ma su kien nay bi gop vao
    so_lan_loi: int = 0
    loi_thong_bao: int = 0
    truoc: dict | None = None                     # _chup() cua dong trong CSDL truoc lan ghi dau tien


def _chup(e: SuKienViPham | None) -> dict:
    """Nhung gi can bao khi doi; {} = CSDL chua co su kien nay."""
    if e is None:
        return {}
    return {"id": e.id, "worker_id": e.worker_id, "dang_mo": e.ket_thuc_luc is None, "mon": sorted(e.mon_thieu),
            "so_lan_lap": len(e.chi_tiet.get("lap_lai") or []), "anh": e.anh is not None, "clip": e.clip is not None}


def _doi_gi(cu: dict, moi: dict) -> list[str]:
    """Loai thay doi cua thong bao "vi_pham"."""
    cu, ra = cu or {**moi, "dang_mo": True, "so_lan_lap": 0, "anh": False, "clip": False}, [] if cu else ["mo"]
    if cu["worker_id"] != moi["worker_id"]:
        ra.append("danh_tinh")
    if cu["dang_mo"] != moi["dang_mo"]:
        ra.append("mo_lai" if moi["dang_mo"] else "dong")
    if cu["mon"] != moi["mon"]:
        ra.append("mon_thieu")
    if cu["so_lan_lap"] != moi["so_lan_lap"]:
        ra.append("lap")
    return ra + [k for k in ("anh", "clip") if moi[k] and not cu[k]]


class HangChoGhi:
    def __init__(self, db: Database, khi_da_luu=lambda khoa: None, toi_da: int = SO_CHO_TOI_DA, khi_doi=lambda tin, to: None, thong_bao=None):
        """khi_doi(tin, to): noi dung tin "vi_pham" cua thay doi vua commit va to cua cong nhan (None = khong ro).
        thong_bao: thong_bao.BaoViPham; None = khong tao thong bao."""
        self.db, self.khi_da_luu, self.toi_da, self.khi_doi, self.thong_bao = db, khi_da_luu, toi_da, khi_doi, thong_bao
        self.loi: str | None = None
        self.so_bi_bo = 0
        self._cho: OrderedDict[str, _Viec] = OrderedDict()
        self._dang_ghi = False
        self._khoa = threading.Condition()
        self._dung = False
        self._luong = threading.Thread(target=self._chay, name="giam-sat-csdl", daemon=True)

    def start(self) -> "HangChoGhi":
        self._luong.start()
        return self

    @property
    def so_cho(self) -> int:
        with self._khoa:
            return len(self._cho) + self._dang_ghi

    def luu(self, khoa: str, du_lieu: dict) -> None:
        self._them(khoa, luu=du_lieu)

    def tep(self, khoa: str, loai: str, duong_dan: str) -> None:
        self._them(khoa, tep={loai: duong_dan})

    def xoa(self, khoa: str, luu: dict | None = None, tep: dict | None = None, bo_tep: Callable[[], None] | None = None,
            vao: str | None = None) -> None:
        """Su kien da gop vao su kien `vao`: xoa dong roi goi bo_tep(). Dong da duoc nguoi xac minh thi giu lai: ghi trang thai cuoi `luu`,
        dong su kien, anh va clip tro sang ban sao `tep`."""
        self._them(khoa, luu=luu, tep=tep, xoa=True, bo_tep=bo_tep, vao=vao)

    def _them(self, khoa: str, luu=None, tep=None, xoa=False, bo_tep=None, vao=None) -> None:
        with self._khoa:
            v = self._cho.get(khoa)
            if v is None:
                if len(self._cho) >= self.toi_da and not xoa:
                    self.so_bi_bo += 1
                    if self.so_bi_bo == 1:
                        log.warning("Giam sat: qua %d su kien dang cho luu, bat dau bo thay doi moi", self.toi_da)
                    return
                v = self._cho[khoa] = _Viec()
            self._gop(v, luu, tep or {}, xoa, bo_tep, vao)
            self._khoa.notify_all()

    @staticmethod
    def _gop(v: _Viec, luu, tep: dict, xoa: bool, bo_tep, vao: str | None) -> None:
        v.luu = luu if luu is not None else v.luu
        v.tep = tep if xoa else v.tep | tep  # xoa: tep goc sap mat, chi con ban sao
        v.xoa = v.xoa or xoa
        v.bo_tep, v.vao = bo_tep or v.bo_tep, vao or v.vao

    def cho_xong(self, giay: float) -> bool:
        """Doi ghi het hang cho, toi da `giay`."""
        with self._khoa:
            return self._khoa.wait_for(lambda: not self._cho and not self._dang_ghi, giay)

    def dong(self) -> None:
        """Dung luong ghi. Thay doi con lai trong hang cho bi mat (goi cho_xong truoc)."""
        with self._khoa:
            self._dung = True
            self._khoa.notify_all()
        self._luong.join(15)

    # --- luong ghi ---
    def _chay(self) -> None:
        lan = 0
        while True:
            with self._khoa:
                self._khoa.wait_for(lambda: self._cho or self._dung)
                if self._dung:
                    return
                khoa, v = self._cho.popitem(last=False)
                self._dang_ghi = True
            loi = tin = None
            try:
                tin = self._ghi(khoa, v)
                if v.luu is not None and not v.xoa:
                    self.khi_da_luu(khoa)
            except Exception as e:  # khong ghi cau loi goc: co the chua dia chi, tai khoan CSDL
                loi = e
            if tin is not None:
                self._bao(*tin)
            with self._khoa:
                self._dang_ghi = False
                if loi is None:
                    self.loi, lan = None, 0
                else:
                    lan += 1
                    self._that_bai(khoa, v, loi)
                self._khoa.notify_all()
            if loi is not None:
                with self._khoa:
                    self._khoa.wait_for(lambda: self._dung, CHO_LAI_GIAY[min(lan, len(CHO_LAI_GIAY)) - 1])

    def _bao(self, tin: dict, to: int | None) -> None:
        try:
            self.khi_doi(tin, to)
        except Exception as e:
            log.warning("Giam sat: khong gui duoc thong bao vi pham (%s)", type(e).__name__)

    def _that_bai(self, khoa: str, v: _Viec, e: Exception) -> None:
        if self.loi is None:
            log.warning("Giam sat: chua luu duoc su kien vao CSDL (%s), se thu lai", type(e).__name__)
        self.loi = f"Chưa lưu được sự kiện vào CSDL ({type(e).__name__}), đang thử lại"
        v.so_lan_loi += not isinstance(e, LOI_KET_NOI)
        if v.so_lan_loi >= THU_TOI_DA:
            self.so_bi_bo += 1
            log.error("Giam sat: bo mot thay doi cua su kien sau %d lan loi (%s)", THU_TOI_DA, type(e).__name__)
            return
        moi = self._cho.get(khoa)  # thay doi den trong luc dang ghi la ban moi hon
        if moi is not None:
            self._gop(v, moi.luu, moi.tep, moi.xoa, moi.bo_tep, moi.vao)
        self._cho[khoa] = v
        self._cho.move_to_end(khoa, last=False)

    def _ghi(self, khoa: str, v: _Viec) -> tuple[dict, int | None] | None:
        """Ghi va commit. Tra ve (noi dung tin "vi_pham", to), None = khong co gi dang bao."""
        with self.db.session() as s:
            # khoa su kien duoc giu truoc: no cu hon nen id nho hon, xac_minh cung khoa theo id
            giu = None if v.vao is None else self._khoa_dong(s, v.vao)
            dong = self._khoa_dong(s, khoa)  # nguoi dang xac minh thi cho
            if v.truoc is None:  # ghi lai sau khi mat ket noi luc commit: co the da ghi roi, van phai bao thay doi do
                v.truoc = _chup(dong)
            da_xac_minh = dong is not None and dong.trang_thai != CHO_XAC_MINH
            if v.xoa and not da_xac_minh:
                tin = None if dong is None else self._tin(s, dong, ["gop"])
                if dong is not None:
                    if giu is not None:
                        self._tao_thong_bao(s, v, lambda tb: tb.gop(s, dong, giu))
                    s.delete(dong)
                    s.commit()
                if v.bo_tep is not None:
                    v.bo_tep()
                return tin
            if v.luu is not None:
                gia_tri = dict(v.luu)
                for ten in ("worker_id", "nguoi_ai_doan"):
                    if gia_tri[ten] is not None and s.get(Worker, gia_tri[ten]) is None:
                        gia_tri[ten] = None  # cong nhan vua bi xoa
                if dong is None:
                    dong = SuKienViPham(khoa=khoa, trang_thai=CHO_XAC_MINH)
                    s.add(dong)
                for ten, x in gia_tri.items():
                    if not (da_xac_minh and ten in NGUOI_CHOT):
                        setattr(dong, ten, x)
            if dong is None:
                return None  # su kien da gop
            if v.xoa:
                dong.anh = dong.clip = None  # tep goc bi xoa; ban sao (neu co) o v.tep
                if dong.ket_thuc_luc is None:
                    dong.ket_thuc_luc, dong.chi_tiet = _dong_lai(dong, DA_GOP)
            for ten, duong_dan in v.tep.items():
                setattr(dong, ten, duong_dan)
            s.flush()  # su kien moi: co id
            moi = _chup(dong)
            doi = _doi_gi(v.truoc, moi)
            if "mo" in doi or "danh_tinh" in doi and moi["worker_id"] is not None:
                self._tao_thong_bao(s, v, lambda tb: tb.bao(s, dong))
            tin = self._tin(s, dong, doi) if doi else None
            s.commit()
            v.truoc = moi
            return tin

    @staticmethod
    def _khoa_dong(s, khoa: str) -> SuKienViPham | None:
        return s.scalar(select(SuKienViPham).where(SuKienViPham.khoa == khoa).with_for_update())

    def _tao_thong_bao(self, s, v: _Viec, lam) -> None:
        if self.thong_bao is None or v.loi_thong_bao >= THU_THONG_BAO:
            return
        try:
            with s.begin_nested():
                lam(self.thong_bao)
        except LOI_KET_NOI:  # khoa cheo, mat ket noi: ca giao dich mat theo nen phai ghi lai su kien tu dau
            v.loi_thong_bao += 1
            raise
        except Exception as e:
            log.warning("Giam sat: khong tao duoc thong bao cua mot vi pham (%s), vi pham van duoc luu", type(e).__name__)

    @staticmethod
    def _tin(s, e: SuKienViPham, doi: list[str]) -> tuple[dict, int | None] | None:
        """Noi dung tin CHI gom cac truong nay (khong co diem, nguoi AI doan, to, duong dan tep). loai_vi_pham: khong dat ten
        "loai", do la loai tin ("vi_pham"). None = khong bao."""
        if e.loai == CHUA_CHAM_CONG:
            return None
        nguoi = None if e.worker_id is None else s.get(Worker, e.worker_id)
        return ({"id": e.id, "loai_vi_pham": e.loai, "thay_doi": doi, "cong_nhan": None if nguoi is None else {"ma": nguoi.code, "ten": nguoi.full_name},
                 "mon_thieu": list(e.mon_thieu), "bat_dau_luc": e.bat_dau_luc, "ket_thuc_luc": e.ket_thuc_luc},
                None if nguoi is None else nguoi.team_id)


class NoiLuuViPham:
    """Noi luu cua XuLySuKien (src/giam_sat/ghi_su_kien.py) cho dich vu web.

    moc(): gio UTC cua giay 0; doc luc mo su kien roi giu nguyen cho su kien do. id_cua_ma: {ma cong nhan: worker_id}. thu_muc: noi
    MinhChung ghi tep, de giu ban sao khi gop (None = khong giu)."""

    def __init__(self, hang: HangChoGhi, camera_id: int, tz, id_cua_ma: dict[str, int], moc, khi_tep=lambda k: None,
                 thu_muc: Path | None = None):
        self.hang, self.camera_id, self.tz, self.id_cua_ma, self.moc, self.khi_tep = hang, camera_id, tz, id_cua_ma, moc, khi_tep
        self.thu_muc = thu_muc
        self._khoa: dict[int, str] = {}
        self._bi_gop: set[int] = set()
        self._moc: dict[int, datetime] = {}
        self._ten: dict[int, str] = {}
        self._da_gop: dict[int, list] = {}
        self._so: dict[str, int] = {}

    def so_cua(self, khoa: str) -> int | None:
        return self._so.get(khoa)

    def dat_ten(self, so: int) -> str:
        """Duong dan tuong doi khong duoi: 2026-12-29/091530_<12 ky tu dau cua khoa>."""
        return self._ten[so]

    def gio(self, giay: float) -> str:
        return f"{(self.moc() + timedelta(seconds=giay)).astimezone(self.tz):%d/%m/%Y %H:%M:%S}"

    def thay_doi(self, d: ThayDoi) -> None:
        e = d.su_kien
        if e is None:  # vuot gioi han moi phut: khong co su kien
            return
        if e.so not in self._khoa:
            self._them(e, d.giay)
        if d.loai == GOP:
            self._da_gop.setdefault(d.gop_vao, []).append(
                {"giay": round(d.giay, 2), "bat_dau_giay": round(e.bat_dau, 2), "mon_thieu": list(e.mon),
                 "ma_theo_doi": list(e.ma_theo_doi)})
            self._da_gop[d.gop_vao] += self._da_gop.pop(e.so, [])
            self._bi_gop.add(e.so)
            ban_sao = self._ban_sao(e.so)  # truoc khi XuLySuKien bao MinhChung xoa tep
            self.hang.xoa(self._khoa[e.so], self._du_lieu(e), ban_sao, lambda: self._bo(ban_sao), self._khoa.get(d.gop_vao))
            return
        self.hang.luu(self._khoa[e.so], self._du_lieu(e))

    def tep(self, k) -> None:
        if k.tep is not None and k.so in self._khoa and k.so not in self._bi_gop:
            self.hang.tep(self._khoa[k.so], k.loai, k.tep)
        self.khi_tep(k)

    def xong(self) -> None:
        pass

    def _them(self, e: SuKien | SuKienNguoi, giay: float) -> None:
        khoa, moc = uuid.uuid4().hex, self.moc()
        self._khoa[e.so], self._so[khoa], self._moc[e.so] = khoa, e.so, moc
        self._ten[e.so] = f"{(moc + timedelta(seconds=giay)).astimezone(self.tz):%Y-%m-%d/%H%M%S}_{khoa[:12]}"
        for cu in list(self._khoa)[:-NHO_SU_KIEN]:
            self._so.pop(self._khoa.pop(cu), None)
            self._bi_gop.discard(cu)
            for kho in (self._moc, self._ten, self._da_gop):
                kho.pop(cu, None)

    def _ban_sao(self, so: int) -> dict[str, str]:
        """Them mot ten nua (hard link, khong ton cho) cho anh, clip da ghi. Ten cung dang voi tep goc nen don_minh_chung van don duoc."""
        ra = {}
        if self.thu_muc is None:
            return ra
        goc, khoa = self._ten[so], self._khoa[so]
        for loai, duoi in DUOI.items():
            rel = f"{goc.removesuffix(khoa[:12])}{khoa[12:24]}.{duoi}"
            tu, toi = Path(self.thu_muc) / f"{goc}.{duoi}", Path(self.thu_muc) / rel
            try:
                try:
                    os.link(tu, toi)
                except FileNotFoundError:
                    continue
                except OSError:  # o dia khong co hard link
                    shutil.copyfile(tu, toi)
                ra[loai] = rel
            except OSError as e:
                log.warning("Giam sat: khong giu duoc %s cua su kien bi gop (%s)", loai, type(e).__name__)
        return ra

    def _bo(self, ban_sao: dict[str, str]) -> None:
        for rel in ban_sao.values():
            try:
                (Path(self.thu_muc) / rel).unlink(missing_ok=True)
            except OSError:  # don_minh_chung don sau
                log.warning("Giam sat: chua xoa duoc ban sao minh chung")

    def _du_lieu(self, e: SuKien | SuKienNguoi) -> dict:
        d, moc = e.du_lieu(), self._moc[e.so]
        luc = lambda giay: None if giay is None else moc + timedelta(seconds=giay)  # noqa: E731
        return {"camera_id": self.camera_id, "loai": d["loai"], "worker_id": self.id_cua_ma.get(e.ma_cong_nhan),
                "danh_tinh": d["danh_tinh"], "diem": d["diem"], "nguoi_ai_doan": self.id_cua_ma.get(d["nguoi_ai_doan"]),
                "mon_thieu": d["mon_thieu"], "bat_dau_luc": luc(e.bat_dau), "ket_thuc_luc": luc(e.ket_thuc),
                "chi_tiet": {**d["chi_tiet"], "moc_luc": moc.isoformat(), "da_gop": list(self._da_gop.get(e.so, []))}}


def _dong_lai(e: SuKienViPham, ly_do: str) -> tuple[datetime, dict]:
    """(ket_thuc_luc, chi_tiet) cua su kien con mo ma khong co ai dong nua: ket thuc o lan cuoi con thay DA LUU."""
    ct = dict(e.chi_tiet or {})
    mon = {k: dict(m) for k, m in (ct.get("mon") or {}).items()}
    for m in mon.values():
        if m.get("ket_thuc_giay") is None:
            m["ket_thuc_giay"], m["ly_do"] = m.get("thay_cuoi_giay"), ly_do
    cuoi = max((m["ket_thuc_giay"] for m in mon.values() if m.get("ket_thuc_giay") is not None),
               default=ct.get("thay_cuoi_giay"))  # su kien khong co mon nao (nguoi_la, chua_cham_cong)
    luc = e.bat_dau_luc
    if cuoi is not None and ct.get("moc_luc"):
        luc = max(luc, datetime.fromisoformat(ct["moc_luc"]) + timedelta(seconds=cuoi))
    return luc, {**ct, "mon": mon, "ly_do_dong": ly_do}


# ---------- luc khoi dong va hang ngay ----------
def dong_su_kien_do_dang(db: Database) -> int:
    """Su kien con mo do lan truoc tat dot ngot: dong voi ly do tat_dot_ngot. Gio ket thuc = lan cuoi con thay DA LUU."""
    with db.session() as s:
        ds = s.scalars(select(SuKienViPham).where(SuKienViPham.ket_thuc_luc.is_(None))).all()
        for e in ds:
            e.ket_thuc_luc, e.chi_tiet = _dong_lai(e, TAT_DOT_NGOT)
        s.commit()
        return len(ds)


def tep_trong(goc: Path, rel: str) -> Path | None:
    """Duong dan tuyet doi cua tep trong `goc`; None neu tro ra ngoai."""
    goc = Path(goc).resolve()
    tep = (goc / rel).resolve()
    return tep if goc in tep.parents else None


def don_minh_chung(db: Database, goc: Path, luu_ngay: int, tz, nay: datetime | None = None,
                   tam_truoc: datetime | None = None) -> dict[str, int]:
    """Xoa anh, clip cua su kien bat dau qua luu_ngay ngay (giu dong su kien, duong dan ve NULL), tep khong con dong nao tro toi trong thu
    muc ngay da qua han, va tep tam ghi do truoc tam_truoc (mac dinh: truoc `nay` 1 gio). Chi dung toi tep trong `goc`."""
    if luu_ngay < 1:
        raise ValueError(f"giam_sat.luu_anh_ngay = {luu_ngay}: cần từ 1 ngày trở lên")
    nay = nay or utcnow()
    tam_truoc = tam_truoc or nay - timedelta(hours=1)
    han, goc = nay - timedelta(days=luu_ngay), Path(goc)
    dem = {"su_kien": 0, "tep": 0, "tam": 0, "loi": 0}

    def xoa(tep: Path, loai: str) -> bool:
        try:
            tep.unlink()
        except FileNotFoundError:
            return True
        except OSError:  # vd dang co nguoi xem: de lan sau
            dem["loi"] += 1
            return False
        dem[loai] += 1
        return True

    with db.session() as s:
        for e in s.scalars(select(SuKienViPham).where(SuKienViPham.bat_dau_luc < han, or_(SuKienViPham.anh.is_not(None),
                                                                                          SuKienViPham.clip.is_not(None)))).all():
            for loai in ("anh", "clip"):
                rel = getattr(e, loai)
                if rel is None:
                    continue
                tep = tep_trong(goc, rel)
                if tep is None:
                    log.warning("Giam sat: su kien %d co duong dan %s ngoai thu muc minh chung, khong xoa tep", e.id, loai)
                if tep is None or xoa(tep, "tep"):
                    setattr(e, loai, None)
            dem["su_kien"] += e.anh is None and e.clip is None
        s.commit()
    if goc.is_dir():
        for thu_muc in [p for p in goc.iterdir() if p.is_dir() and not p.is_symlink()]:
            try:
                ngay = date.fromisoformat(thu_muc.name)
            except ValueError:
                continue
            try:
                for tep in list(thu_muc.iterdir()):
                    if ".tam." in tep.name:
                        if tep.stat().st_mtime < tam_truoc.timestamp():
                            xoa(tep, "tam")
                    elif ngay < han.astimezone(tz).date() and TEN_TEP.fullmatch(tep.name):
                        xoa(tep, "tep")
                if ngay < nay.astimezone(tz).date() and not any(thu_muc.iterdir()):
                    thu_muc.rmdir()
            except OSError:  # tep, thu muc vua bi doi boi luong ghi
                dem["loi"] += 1
    return dem
