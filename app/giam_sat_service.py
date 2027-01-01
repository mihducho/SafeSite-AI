"""Giam sat phong lab chay ben trong ung dung web (DA5; docs/GIAM_SAT_PHONG_LAB.md), theo mau app/gate_service.py.

- Bat khi GIAM_SAT_ENABLED=1 trong .env, khong co bien nay thi theo giam_sat.bat (mac dinh tat). Mot luong rieng nap mo hinh, mo camera va
  xu ly khung; web va cong khong phai cho. Nap mo hinh SAU khi cong khoi dong xong (toi da CHO_CONG_GIAY).
- Nguon: GIAM_SAT_SOURCE trong .env -> camera_giam_sat.nguon -> giam_sat.nguon. Trung nguon cua cong thi khong mo.
- Loi camera, mo hinh, CSDL, o dia: ghi vao trang_thai() roi tu thu lai. URL camera chi hien dang da an.
- Mo hinh, bo tim mat RIENG, khong dung chung voi cong. Mau khuon mat lay qua NhanDien.gallery (dieu kien nhu cong, tu cap nhat).
- Hinh truc tiep (hinh()): vong giam sat chi giu tham chieu toi khung moi nhat; ve va nen o luong cua nguoi xem, khong ai xem thi khong ve.
"""
import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

import cv2
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.config import AppConfig
from app.db import Database, utcnow
from app.gate_service import DANG_CHAY, DANG_KHOI_DONG, LOI, TAT
from app.models import CameraGiamSat, Gate
from app.services.cham_cong import ma_duoc_phep_co_mat, mui_gio
from app.services.nhan_dien import NhanDien, mau_theo_ma
from app.services.vi_pham import HangChoGhi, NoiLuuViPham
from src.checkpoint.camera import CameraError, CameraReader, check_rotate, parse_source
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url
from src.face.match import MatchResult, match
from src.giam_sat.ghi_su_kien import XuLySuKien
from src.giam_sat.minh_chung import SE_THU_LAI, MinhChung
from src.giam_sat.nguon_khung import khung_tu_camera
from src.giam_sat.su_kien import DUNG, MAT_HINH
from src.giam_sat.ve import anh_bao, ve

log = logging.getLogger("uvicorn.error")
CHO_CONG_GIAY = 60.0        # cho cong nap mo hinh truoc
THU_LAI_GIAY = 15.0         # loi khong phai do camera (mo hinh, CSDL, cau hinh): thu lai sau bay nhieu giay
CO_MAT_GIAY = 3.0           # doc lai tap cong nhan duoc phep co mat sau bay nhieu giay
KHONG_HINH_GIAY = 3.0       # nhu NO_FRAME_SECONDS cua cong: qua bay nhieu giay khong co khung moi thi bao mat camera
MO_LAI_GIAY = 60.0          # khong co khung nao lau hon the thi dong camera va mo lai tu dau
XET_NGUON_GIAY = 5.0        # dang chay: bao lau xem lai nguon cua cong mot lan
CHO_LUU_KHI_TAT_GIAY = 10.0
TEN_CAMERA = "Camera phòng lab"
MAT_CAMERA = "Mất kết nối camera, đang thử lại"
TRUNG_NGUON = "Camera giám sát trùng camera của cổng nên không mở. Đặt GIAM_SAT_SOURCE trong .env sang camera khác."
# hinh truc tiep
HINH_CANH_DAI, HINH_CHAT_LUONG = 1280, 75
CAU_BAO = {TAT: "Giám sát đang tắt", DANG_KHOI_DONG: "Giám sát đang khởi động", LOI: "Giám sát đang gặp lỗi, sẽ tự thử lại"}
CHO_HINH = "Đang chờ hình từ camera"


class TrungNguon(RuntimeError):
    pass


class CameraTat(Exception):
    """camera_giam_sat.bat = 0."""


@dataclass
class MoHinh:
    """tim_mat dung trong vong xu ly, tim_mat_anh dung trong luong ghi anh: hai FaceDetector khac nhau."""
    phat_hien: object
    tim_mat: object
    can_mat: object
    nhan_dang: object
    tim_mat_anh: object


def nap_mo_hinh(settings: dict) -> MoHinh:
    """Goi trong luong giam sat. Ultralytics dat OpenCV ve 1 luong va bo OpenVINO dat torch ve 1 luong, tac dung ca tien trinh, nen phai
    dat lai de cong khong cham di: OpenCV theo face.opencv_threads (dung nhu cong), torch nhu truoc khi nap (chi luong nay giu 1)."""
    from src.face.face_detector import face_detector_from_settings, set_opencv_threads
    from src.face.face_embedder import face_embedder_from_settings
    from src.face.recognizers.factory import tao_bo_nhan_dang_cong
    import torch
    import ultralytics.utils  # noqa: F401  (dat OpenCV ve 1 luong ngay luc import)
    face = settings["face"]
    set_opencv_threads(face["opencv_threads"])
    torch.get_num_threads()  # luong chua dung torch lan nao thi lan dau se lay so chung, mat so rieng dat o duoi
    torch_truoc = _luong_torch()
    try:
        from src.checkpoint.detector import tao_detector_giam_sat
        phat_hien = tao_detector_giam_sat(settings)
        if settings["giam_sat"]["backend"] != "openvino":
            phat_hien.warmup()
        can_mat = face_embedder_from_settings(face)
        return MoHinh(phat_hien, face_detector_from_settings(face), can_mat, tao_bo_nhan_dang_cong(face, can_mat),
                      face_detector_from_settings(face))
    finally:
        set_opencv_threads(face["opencv_threads"])
        _luong_torch(torch_truoc)
        log.info("Giam sat: sau khi nap mo hinh, OpenCV %d luong, torch %d luong (rieng luong giam sat %d)", cv2.getNumThreads(),
                 _luong_torch(), torch.get_num_threads())


def _luong_torch(dat: int | None = None) -> int:
    """So luong torch ma cac luong MOI se nhan; `dat`: doi so do. Lam trong mot luong khac: torch.set_num_threads doi ca luong dang goi."""
    import torch
    ra = []

    def chay():
        if dat is not None:
            torch.set_num_threads(dat)
        ra.append(torch.get_num_threads())
    t = threading.Thread(target=chay)
    t.start()
    t.join()
    return ra[0]


def _dau_nguon(nguon) -> tuple:
    """De so hai nguon hinh: URL bo ten dang nhap va mat khau, tep doi ra duong dan day du."""
    s = parse_source(nguon)
    if s.kind == "file":
        return "file", str(Path(s.value).resolve()).lower()
    if s.kind == "url":
        giao_thuc, con_lai = s.value.lower().split("://", 1)
        u = urlsplit("//" + con_lai.rpartition("@")[2])
        return giao_thuc, u.hostname, u.port or {"rtsp": 554, "http": 80, "https": 443}.get(giao_thuc), u.path, u.query
    return s.kind, s.value


def trung_nguon(a, b) -> bool:
    return a is not None and b is not None and _dau_nguon(a) == _dau_nguon(b)


def _nen(anh) -> bytes:
    return cv2.imencode(".jpg", anh, [cv2.IMWRITE_JPEG_QUALITY, HINH_CHAT_LUONG])[1].tobytes()


@lru_cache(maxsize=16)
def _anh_bao(cau: str) -> bytes:
    return _nen(anh_bao(cau))


class SoKhop:
    """so_khop cua NhanTen: mau cua cong nhan du dieu kien nhu o cong. NhanDien xoa bo nho dem khi mau hay cong nhan doi, nen nguoi moi
    duoc nhan ngay. CSDL loi thi dung tiep mau da co."""

    def __init__(self, db: Database, nhan_dien: NhanDien):
        self.db, self.nhan_dien = db, nhan_dien
        self.id_cua_ma: dict[str, int] = {}
        self.loi: str | None = None
        self._kho, self._mau, self._thu_lai = None, {}, 0.0

    def __call__(self, vector) -> MatchResult:
        self.cap_nhat()
        kq = match(vector, self._mau, *self.nhan_dien.nguong)
        # dang dung mau cu ma khong nhan ra ai: co the la nguoi moi dang ky -> khong biet (khong co diem), khong phai nguoi la
        return MatchResult(None) if self.loi and kq.ma is None else kq

    def cap_nhat(self) -> None:
        if time.monotonic() < self._thu_lai:
            return
        try:
            with self.db.session() as s:
                kho = self.nhan_dien.gallery(s)
                if kho is not self._kho:
                    self._mau, ma = mau_theo_ma(s, kho)
                    self.id_cua_ma.update(ma)
                    self._kho = kho
            self.loi = None
        except SQLAlchemyError as e:
            self.loi = f"Chưa đọc được mẫu khuôn mặt từ CSDL ({type(e).__name__}), đang dùng mẫu cũ"
            self._thu_lai = time.monotonic() + THU_LAI_GIAY


class CoMat:
    """co_mat cua XuLySuKien: ma cong nhan duoc phep co mat, doc lai moi CO_MAT_GIAY giay. None = khong doc duoc CSDL.
    CSDL tat thi moi lan ket noi lam vong giam sat dung khoang 2 giay, nen khi SoKhop da bao loi thi chi SoKhop thu lai."""

    def __init__(self, db: Database, so_khop: SoKhop, vua_ra_phut: float):
        self.db, self.so_khop, self.vua_ra_phut = db, so_khop, vua_ra_phut
        self.loi: str | None = None
        self._ma: set[str] | None = None
        self._doc_lai = 0.0

    def __call__(self) -> set[str] | None:
        if self.so_khop.loi:
            self.so_khop.cap_nhat()
            if self.so_khop.loi:
                self._doc_lai = 0.0
                return None
        if time.monotonic() >= self._doc_lai:
            try:
                with self.db.session() as s:
                    self._ma = ma_duoc_phep_co_mat(s, self.vua_ra_phut)
                self.loi, cho = None, CO_MAT_GIAY
            except SQLAlchemyError as e:
                if self.loi is None:
                    log.warning("Giam sat: chua doc duoc gio cong (%s), tam dung nhac cham cong", type(e).__name__)
                self.loi = f"Chưa đọc được giờ công từ CSDL ({type(e).__name__}), tạm dừng nhắc chấm công"
                self._ma, cho = None, THU_LAI_GIAY
            self._doc_lai = time.monotonic() + cho
        return self._ma


class GiamSatService:
    def __init__(self, cfg: AppConfig, db: Database, nhan_dien: NhanDien, thu_muc: str | Path, cong=None, models_factory=None,
                 reader_factory=None, events=None, thong_bao=None):
        """cong: GateService (chi doc trang thai va nguon hinh). events: Broadcaster nhan tin "vi_pham". thong_bao: thong_bao.BaoViPham."""
        self.cfg, self.settings, self.db, self.nhan_dien, self.thu_muc, self.cong = cfg, cfg.settings, db, nhan_dien, Path(thu_muc), cong
        self.events, self.thong_bao = events, thong_bao
        self._models_factory = models_factory or nap_mo_hinh
        self._reader_factory = reader_factory or (lambda nguon, cam_cfg: CameraReader(nguon, cam_cfg))
        self.tz = mui_gio(self.settings["attendance"])
        self.trang_thai_chay, self.loi = TAT, None
        self.nguon: str | None = None
        self.camera_id: int | None = None
        self._mat_camera = False
        self._loi_tep: dict[tuple, str] = {}     # (so su kien, loai) -> loi ghi anh, clip dang thu lai
        self.so_tep_mat = 0                      # anh, clip khong ghi duoc va da thoi thu
        self._xu_ly_hong = False
        self._so_nguoi, self._nhip = 0, deque(maxlen=200)
        self._khung_luc = 0.0
        self._dung = threading.Event()
        self._khoa = threading.Lock()
        self._luong: threading.Thread | None = None
        self._mo_hinh: MoHinh | None = None
        self._hang: HangChoGhi | None = None
        self._xu_ly: XuLySuKien | None = None
        self._noi_luu: NoiLuuViPham | None = None
        self._so_khop: SoKhop | None = None
        self._co_mat: CoMat | None = None
        self._giay_cuoi: float | None = None
        self._hinh: tuple | None = None          # (khung, KetQua, vung) moi nhat
        self._khoa_ve = threading.Lock()
        self._da_ve, self._anh = None, b""       # _hinh da ve lan cuoi va JPEG cua no

    @property
    def bat(self) -> bool:
        x = self.cfg.giam_sat_enabled
        return self.settings["giam_sat"]["bat"] if x is None else x

    # --- bat / tat ---
    def start(self) -> None:
        with self._khoa:
            if self._luong is not None and self._luong.is_alive():
                return
            self._dung.clear()
            self.trang_thai_chay, self.loi = DANG_KHOI_DONG, None
            self._luong = threading.Thread(target=self._chay, name="giam-sat", daemon=True)
            self._luong.start()

    def stop(self, cho: float = 60.0) -> None:
        """Dong su kien dang mo, ghi not anh, clip va CSDL roi moi tra ve (toi da `cho` giay)."""
        self._dung.set()
        luong = self._luong
        if luong is not None and luong is not threading.current_thread():
            luong.join(cho)

    # --- trang thai ---
    def _mat_hinh(self) -> bool:
        return self._mat_camera or self.trang_thai_chay == DANG_CHAY and time.monotonic() - self._khung_luc > KHONG_HINH_GIAY

    def trang_thai(self) -> dict:
        """loi: cau ky thuat cho nguoi quan tri. van_de: ma de giao dien hien cau de hieu."""
        nay, hang, khop, co_mat = time.monotonic(), self._hang, self._so_khop, self._co_mat
        chay, mat = self.trang_thai_chay == DANG_CHAY, self._mat_hinh()
        gan = [t for t in list(self._nhip) if t >= nay - 5]
        fps = round((len(gan) - 1) / (gan[-1] - gan[0]), 1) if chay and not mat and len(gan) >= 2 and gan[-1] > gan[0] else None
        loi_tep = next(iter(list(self._loi_tep.values())), None)
        loi = [self.loi, MAT_CAMERA if mat and not self.loi else None, hang and hang.loi, khop and khop.loi, co_mat and co_mat.loi, loi_tep]
        trung = self.loi == TRUNG_NGUON
        van_de = {"mat_camera": mat, "trung_camera": trung, "loi": self.trang_thai_chay == LOI and not mat and not trung,
                  "csdl": hang and hang.loi or khop and khop.loi or co_mat and co_mat.loi, "ghi_tep": loi_tep}
        return {"trang_thai": self.trang_thai_chay, "loi": "; ".join(x for x in loi if x) or None, "mat_camera": mat,
                "van_de": [ma for ma, co in van_de.items() if co], "khung_giay": fps, "so_nguoi": self._so_nguoi if chay and not mat else 0,
                "so_cho_luu": hang.so_cho if hang else 0, "so_bi_bo": hang.so_bi_bo if hang else 0,
                "so_tep_mat": self.so_tep_mat,
                "camera_id": self.camera_id, "nguon": None if self.nguon is None else an_url(self.nguon)}

    # --- hinh truc tiep (luong cua nguoi xem) ---
    def hinh(self) -> bytes:
        """JPEG cho /stream/giam-sat. Nhieu nguoi xem dung chung anh da nen cua cung mot khung."""
        with self._khoa_ve:
            moi = self._hinh
            if self._mat_hinh():
                return _anh_bao(MAT_CAMERA)
            if self.trang_thai_chay != DANG_CHAY:
                return _anh_bao(CAU_BAO[self.trang_thai_chay])
            if moi is None:
                return _anh_bao(CHO_HINH)
            if moi is not self._da_ve:
                khung, r, vung = moi
                self._anh = _nen(ve(khung, r.kq, r.trang_thai, vung, danh_tinh=r.danh_tinh, canh_dai=HINH_CANH_DAI))
                self._da_ve = moi
            return self._anh

    @staticmethod
    def anh_bao(cau: str) -> bytes:
        return _anh_bao(cau)

    # --- luong giam sat ---
    def _bao_vi_pham(self, tin: dict, to: int | None) -> None:
        """Goi trong luong ghi CSDL, sau khi commit. Chi xep lich gui o event loop, khong cho."""
        if self.events is not None:
            gio = {k: t and t.astimezone(self.tz).isoformat(timespec="seconds") for k, t in tin.items() if k.endswith("_luc")}
            self.events.publish_threadsafe({"loai": "vi_pham", **tin, **gio}, to)

    def _chay(self) -> None:
        self._t0 = time.monotonic()
        self._so_khop = SoKhop(self.db, self.nhan_dien)
        self._hang = HangChoGhi(self.db, self._da_luu, khi_doi=self._bao_vi_pham, thong_bao=self.thong_bao).start()
        self._cho_cong()
        try:
            while not self._dung.is_set():
                cho, mat_camera = THU_LAI_GIAY, False
                try:
                    self._mot_phien()
                    if self._dung.is_set():
                        break
                except CameraTat:
                    self._dat_loi(TAT, None)
                    return
                except CameraError as e:
                    cho, mat_camera = self.settings["camera"]["reconnect_delay_s"], True
                    self._dat_loi(LOI, f"{MAT_CAMERA} ({self._an(e)})")
                except TrungNguon as e:
                    self._dat_loi(LOI, str(e))
                except SQLAlchemyError as e:  # cau loi goc co the chua dia chi, tai khoan CSDL
                    self._dat_loi(LOI, f"Lỗi CSDL ({type(e).__name__}), đang thử lại")
                except Exception as e:  # mo hinh, cau hinh sai, loi khi xu ly khung: web va cong van chay
                    self._dat_loi(LOI, f"{type(e).__name__}: {self._an(e)}")
                self._mat_camera = mat_camera
                self._cham_dut_doan()
                self._dung.wait(cho)
        finally:
            self._ket_thuc()

    def _dat_loi(self, trang_thai: str, loi: str | None) -> None:
        if loi is not None and loi != self.loi:
            log.warning("Giam sat: %s", loi)
        self.trang_thai_chay, self.loi = trang_thai, loi

    def _an(self, e) -> str:
        return an_trong_chuoi(e, self.nguon)

    def _cho_cong(self) -> None:
        het = time.monotonic() + CHO_CONG_GIAY
        while (self.cong is not None and self.cong.trang_thai == DANG_KHOI_DONG and not self.cong.camera_lost()
               and time.monotonic() < het and not self._dung.wait(0.1)):
            pass

    def _cau_hinh(self) -> tuple[dict, str, int]:
        """(settings da ap cau hinh cua camera, nguon hinh, goc xoay). Chua co dong camera_giam_sat nao thi tao mot dong de trong."""
        with self.db.session() as s:
            cam = s.scalar(select(CameraGiamSat).order_by(CameraGiamSat.id).limit(1))
            if cam is None:
                cam = CameraGiamSat(ten=TEN_CAMERA)
                s.add(cam)
                s.commit()
            cong = s.scalar(select(Gate.camera_source).order_by(Gate.id).limit(1))
            self.camera_id = cam.id
            if cam.bat is False:
                raise CameraTat
            gs, ppe = self.settings["giam_sat"], self.settings["ppe"]
            st = {**self.settings, "giam_sat": {**gs, "vung": gs["vung"] if cam.vung is None else cam.vung},
                  "ppe": {**ppe, "required": cam.do_bat_buoc or ppe["required"]}}
            self.nguon = self.cfg.giam_sat_source or cam.nguon or str(gs["nguon"])
            xoay = check_rotate(cam.xoay or 0)
        if trung_nguon(self.nguon, self.cfg.gate_source or cong):
            raise TrungNguon(TRUNG_NGUON)
        return st, self.nguon, xoay

    def _mot_phien(self) -> None:
        """Tu luc mo camera toi luc dung hoac loi. Theo doi nguoi va danh tinh bat dau lai tu dau o moi phien."""
        from src.giam_sat.danh_tinh import NhanTen
        from src.giam_sat.quy_trinh import QuyTrinh
        from src.giam_sat.theo_doi import TheoDoi
        st, nguon, xoay = self._cau_hinh()
        if self._mo_hinh is None:
            self._mo_hinh = self._models_factory(st)
            log.info("Giam sat: da nap mo hinh")
        m = self._mo_hinh
        chay = QuyTrinh(st, TheoDoi(st, m.phat_hien), NhanTen(st, m.tim_mat, m.can_mat, m.nhan_dang, self._so_khop))
        self._so_khop.cap_nhat()
        if self._dung.is_set():
            return
        doc = self._reader_factory(nguon, {**st["camera"], "rotate": xoay}).start()
        try:
            if self._xu_ly_hong:
                self._bo_xu_ly()
            if self._xu_ly is None:
                self._tao_xu_ly(st)
            self._mat_camera, self._hinh = False, None
            self._khung_luc = time.monotonic()
            self._dat_loi(DANG_CHAY, None)
            self._vong_khung(st, chay, doc)
        finally:
            doc.stop()

    def _tao_xu_ly(self, st: dict) -> None:
        self._noi_luu = nl = NoiLuuViPham(self._hang, self.camera_id, self.tz, self._so_khop.id_cua_ma,
                                          lambda: utcnow() - timedelta(seconds=time.monotonic() - self._t0), self._khi_tep, self.thu_muc)
        self._co_mat = CoMat(self.db, self._so_khop, st["giam_sat"]["vua_ra_phut"])
        self._xu_ly = XuLySuKien(st, MinhChung(self.thu_muc, st, self._mo_hinh.tim_mat_anh, nl.dat_ten, cho_phep=True), nl, self._co_mat)

    def _bo_xu_ly(self) -> None:
        """Loi trong phan su kien: ghi not nhung gi da co roi lam lai tu dau, khong dung tiep trang thai hong."""
        xl, self._xu_ly_hong = self._xu_ly, False
        self._hang.cho_xong(CHO_LUU_KHI_TAT_GIAY)
        xl.nhan_tep(xl.minh_chung.dong())
        self._xu_ly = None

    def _vong_khung(self, st: dict, chay, doc) -> None:
        gs, xu_ly = st["giam_sat"], self._xu_ly
        bat_dau = self._giay_cuoi = time.monotonic() - self._t0
        xet_nguon, da_dong = bat_dau, False
        for giay, khung in khung_tu_camera(doc, gs["fps"], self._t0, self._dung.is_set):
            if giay - xet_nguon >= XET_NGUON_GIAY:
                xet_nguon = giay
                if self.cong is not None and trung_nguon(self.nguon, self.cong.source):  # cong vua doi sang camera nay: nhuong
                    raise TrungNguon(TRUNG_NGUON)
            if khung is None:
                if giay - self._giay_cuoi > gs["dong_sau_giay"] and not da_dong:
                    self._cham_dut_doan(giay)
                    da_dong = True
                if giay - self._giay_cuoi > MO_LAI_GIAY:
                    raise CameraError(f"không có hình trong {MO_LAI_GIAY:.0f} giây")
                xu_ly.nhan_tep(xu_ly.minh_chung.lay_xong())
                continue
            # khoang trong dai hon mat_dau_giay: quy tac cua buoc 3, 4 tu bo ten va cho ma sang "doi" moi, nen ai cung nhan ten lai tu dau
            r = chay(khung, giay)
            try:
                xu_ly.khung(giay, khung, r)
            except Exception:
                self._xu_ly_hong = True
                raise
            self._giay_cuoi, da_dong, self._khung_luc = giay, False, time.monotonic()
            self._so_nguoi = len(r.trang_thai)
            self._nhip.append(self._khung_luc)
            self._hinh = khung, r, gs["vung"]

    def _cham_dut_doan(self, giay: float | None = None) -> None:
        """Mat hinh: dong su kien dang mo, ghi clip voi phan da co."""
        self._so_nguoi = 0
        if self._xu_ly is None:
            return
        try:
            self._xu_ly.dong_su_kien(time.monotonic() - self._t0 if giay is None else giay, MAT_HINH)
            self._xu_ly.minh_chung.gui_het()
            self._xu_ly.nhan_tep(self._xu_ly.minh_chung.lay_xong())
        except Exception as e:
            log.warning("Giam sat: loi khi dong su kien (%s)", type(e).__name__)

    def _da_luu(self, khoa: str) -> None:
        nl, xl = self._noi_luu, self._xu_ly
        so = nl.so_cua(khoa) if nl is not None else None
        if so is not None and xl is not None:
            xl.minh_chung.duoc_ghi(so)

    def _khi_tep(self, k) -> None:
        khoa = (k.so, k.loai)
        if k.loi and khoa not in self._loi_tep:
            log.warning("Giam sat: %s", k.loi)
        cu = {x: v for x, v in self._loi_tep.items() if x != khoa}
        if k.tep is None and SE_THU_LAI in k.loi:
            cu[khoa] = k.loi
        elif k.tep is None:
            self.so_tep_mat += 1
        self._loi_tep = cu

    def _ket_thuc(self) -> None:
        """Dong su kien -> luu CSDL -> ghi anh, clip -> luu duong dan."""
        try:
            if self._xu_ly is not None:
                self._xu_ly.dong_su_kien(self._xu_ly.giay, DUNG)
                self._hang.cho_xong(CHO_LUU_KHI_TAT_GIAY)
                self._xu_ly.dong()
            if not self._hang.cho_xong(CHO_LUU_KHI_TAT_GIAY):
                log.warning("Giam sat: tat khi con %d su kien chua luu duoc vao CSDL", self._hang.so_cho)
        except Exception:
            log.exception("Giam sat: loi khi tat")
        finally:
            self._hang.dong()
            self._xu_ly = self._noi_luu = self._co_mat = self._hinh = self._da_ve = None
            self._so_nguoi = 0
            self._loi_tep = {}
            self._mat_camera = False
            self._dat_loi(TAT, None)
