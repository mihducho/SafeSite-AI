"""Anh va clip minh chung cua vi pham: thieu bao ho, nguoi la (docs/GIAM_SAT_PHONG_LAB.md).

Vong xu ly chi nen JPEG khung thu nho vao bo dem; tim mat, lam mo, ve anh va ghi clip chay o mot luong rieng. Loi ghi chi thanh
KetQuaGhi.loi, khong lam mat su kien.

cho_phep = True (dich vu web): tep cua mot su kien chi duoc ghi sau khi duoc_ghi(so), tuc la sau khi CSDL da co su kien do; ghi loi thi
tu thu lai. Phan phai cho nam trong bo nho, toi da GIU_CHO su kien, day thi bo su kien cu nhat va bao loi.
"""
import os
import queue
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from src.checkpoint.ghi_video import mo_ghi
from src.config import MAC_DINH_DO_AN
from src.face.analyze import face_centers
from src.giam_sat.ve import TEN_MON, dan, o_chu
from src.giam_sat.vung_dau import vung_dau
from src.utils.visualize import RED

RONG_TOI_DA = 1280
JPEG_CLIP, JPEG_ANH = 80, 92
SUC_CHUA_VIEC = 32   # viec cho ghi; day thi bao loi, khong chan vong xu ly
GIU_ANH_GOC = 30     # so anh da lam mo, chua co chu, giu de viet lai nhan khi danh tinh doi
GIU_CHO = 10         # so su kien co anh, clip dang cho CSDL hoac cho ghi lai
THU_LAI_GIAY = 5.0   # ghi loi: thu lai sau bay nhieu giay, moi lan gap doi, toi da THU_LAI_TOI_DA
THU_LAI_TOI_DA = 300.0
NHO_SU_KIEN = 1000   # so su kien gan nhat con nho duong dan
DUOI = {"anh": "jpg", "clip": "mp4"}
SE_THU_LAI = "sẽ thử lại"
NOI_MAT = 0.25       # noi khung mat truoc khi lam mo
H264 = (b"h264", b"avc1", b"H264")
CHUA_RO_DANH_TINH = "Chưa rõ danh tính"


@dataclass(frozen=True)
class KetQuaGhi:
    so: int
    loai: str         # "anh" | "clip"
    tep: str | None   # duong dan tinh tu thu_muc; None = khong ghi duoc
    loi: str | None = None


class BoDem:
    """Cac khung JPEG cua `giay` giay gan nhat, khong qua `mb` MB (day thi bo khung cu nhat)."""

    def __init__(self, giay: float, mb: float):
        self.giay, self.toi_da, self.byte = giay, int(mb * 1e6), 0
        self.khung: deque[tuple[float, bytes]] = deque()

    def them(self, giay: float, khung: np.ndarray) -> bytes:
        k = min(1.0, RONG_TOI_DA / khung.shape[1])
        if k < 1:
            khung = cv2.resize(khung, (RONG_TOI_DA, round(khung.shape[0] * k)), interpolation=cv2.INTER_AREA)
        b = cv2.imencode(".jpg", khung, [cv2.IMWRITE_JPEG_QUALITY, JPEG_CLIP])[1].tobytes()
        self.khung.append((giay, b))
        self.byte += len(b)
        while len(self.khung) > 1 and (self.khung[0][0] < giay - self.giay - 1e-6 or self.byte > self.toi_da):
            self.byte -= len(self.khung.popleft()[1])
        return b


def lam_mo_vung(anh: np.ndarray, o, chua=None) -> None:
    """Lam mo tai cho (con khoang 6 x 6 o mau); `chua`: vung giu nguyen."""
    cao, rong = anh.shape[:2]
    x1, y1, x2, y2 = max(0, int(o[0])), max(0, int(o[1])), min(rong, int(np.ceil(o[2]))), min(cao, int(np.ceil(o[3])))
    if x2 <= x1 or y2 <= y1:
        return
    goc = anh.copy() if chua is not None else None
    vung = anh[y1:y2, x1:x2]
    nho = cv2.resize(vung, (min(6, x2 - x1), min(6, y2 - y1)), interpolation=cv2.INTER_AREA)
    anh[y1:y2, x1:x2] = cv2.resize(nho, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)
    if chua is not None:
        a1, b1, a2, b2 = max(0, int(chua[0])), max(0, int(chua[1])), max(0, int(chua[2])), max(0, int(chua[3]))
        anh[b1:b2, a1:a2] = goc[b1:b2, a1:a2]


def _trong(tam, o) -> bool:
    return bool(o[0] <= tam[0] <= o[2] and o[1] <= tam[1] <= o[3])


def _noi(r) -> tuple:
    dx, dy = NOI_MAT * r[2], NOI_MAT * r[3]
    return r[0] - dx, r[1] - dy, r[0] + r[2] + dx, r[1] + r[3] + dy


def lam_mo_nguoi_khac(khung: np.ndarray, moi_nguoi: np.ndarray, vi_tri: int, tim_mat, ppe: dict,
                      dau_theo_rong: float = MAC_DINH_DO_AN["giam_sat"]["vung_dau_theo_rong"]) -> np.ndarray:
    """Ban sao cua khung, mat moi nguoi tru moi_nguoi[vi_tri] bi lam mo. Khong thay mat cua ai thi mo ca vung dau nguoi do.
    Ca mat khong nam trong box nguoi nao cung bi mo."""
    anh = khung.copy()
    dau = [vung_dau(b, ppe, dau_theo_rong) for b in moi_nguoi]
    cua_minh = dau[vi_tri]
    dong = [np.asarray(tim_mat.detect(khung, RONG_TOI_DA).rows, np.float32).reshape(-1, 15)]
    for d in dau:  # mat nho: tim lai tren vung dau
        x1, y1 = max(0, int(d[0])), max(0, int(d[1]))
        cat = khung[y1:max(y1, int(d[3])), x1:max(x1, int(d[2]))]
        if min(cat.shape[:2]) >= 16:
            r = np.array(tim_mat.detect(cat, 640).rows, np.float32).reshape(-1, 15)
            r[:, 0] += x1
            r[:, 1] += y1
            dong.append(r)
    mat = np.concatenate(dong)
    tam = face_centers(mat)
    giua = (cua_minh[0] + cua_minh[2]) / 2
    # mat nguoi vi pham: trong vung dau cua ho, khong trong vung dau nguoi khac; nhieu mat thi lay mat gan giua nhat
    cua = [i for i in range(len(mat)) if _trong(tam[i], cua_minh)
           and not any(_trong(tam[i], d) for k, d in enumerate(dau) if k != vi_tri)]
    chinh = min(cua, key=lambda i: abs(tam[i][0] - giua), default=None)
    giu = None if chinh is None else (mat[chinh, 0], mat[chinh, 1], mat[chinh, 0] + mat[chinh, 2], mat[chinh, 1] + mat[chinh, 3])
    khac = [i for i in range(len(mat)) if chinh is None or not _trong(tam[i], giu)]
    for k, d in enumerate(dau):
        if k != vi_tri and not any(_trong(tam[i], d) for i in khac):
            lam_mo_vung(anh, d, giu)
    for i in khac:  # mat da tim thay luon bi mo, ke ca khi de len mat nguoi vi pham
        lam_mo_vung(anh, _noi(mat[i]))
    return anh


def ghi_nhan(anh: np.ndarray, box, ten: str | None, mon, thoi_gian: str) -> np.ndarray:
    ra = anh.copy()
    k = max(ra.shape[:2]) / 1280
    co = max(12, round(20 * k))
    x1, y1, x2, y2 = (int(v) for v in box)
    cv2.rectangle(ra, (x1, y1), (x2, y2), RED, max(2, round(3 * k)))
    thieu = "  Thiếu: " + ", ".join(TEN_MON.get(m, m).lower() for m in mon) if mon else ""  # nguoi la: khong co mon nao
    o = o_chu(f"{ten or CHUA_RO_DANH_TINH}{thieu}", co, RED)
    dan(ra, o, x1, y1 - o.shape[0])
    dan(ra, o_chu(thoi_gian, co, (0, 0, 0)), 0, 0)
    return ra


def ma_hoa(tep: Path) -> bytes:
    """Ma hoa thuc te ghi trong tep video (4 ky tu); b"" = khong doc duoc."""
    cap = cv2.VideoCapture(str(tep), cv2.CAP_FFMPEG)
    try:
        return int(cap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little") if cap.isOpened() and cap.read()[0] else b""
    finally:
        cap.release()


def ghi_clip(tep: Path, khung: list[tuple[float, bytes]], fps: float) -> str | None:
    """Ghi dung thoi gian (thieu khung thi lap lai khung truoc). Tra ve canh bao, None = Edge phat duoc (H.264)."""
    tam, g, so = tep.with_suffix(".tam.mp4"), None, 0
    try:
        for giay, b in khung:
            anh = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_COLOR)
            if g is None:
                co = tuple(v // 2 * 2 for v in anh.shape[1::-1])  # H.264 can so chan
                g = mo_ghi(tam, fps, co)
            if anh.shape[1::-1] != co:
                anh = cv2.resize(anh, co, interpolation=cv2.INTER_AREA)
            for _ in range(round((giay - khung[0][0]) * fps) + 1 - so):
                g.write(anh)
                so += 1
        g.release()
        g = None
        ma = ma_hoa(tam)
        if not ma:
            raise RuntimeError("không đọc lại được clip vừa ghi")
        tam.replace(tep)
        return None if ma in H264 else f"clip mã hoá {ma.decode('ascii', 'replace')}, không phải H.264: Edge không phát được"
    finally:
        if g is not None:
            g.release()
        tam.unlink(missing_ok=True)


def ten_tep(so: int) -> str:
    return f"su_kien_{so:03d}"


@dataclass
class _DangCho:
    viec: dict = field(default_factory=dict)  # "anh" -> ten tren anh; "clip" -> cac khung
    thu_lai: float = 0.0
    so_lan_loi: int = 0


class MinhChung:
    """them_khung() moi khung, TRUOC khi goi mo() cho khung do. tim_mat: FaceDetector RIENG, chi luong ghi dung.
    dat_ten(so): duong dan khong duoi, tinh tu thu_muc."""

    def __init__(self, thu_muc: Path, settings: dict, tim_mat, dat_ten=ten_tep, cho_phep: bool = False):
        gs = settings["giam_sat"]
        self.thu_muc, self.ppe, self.tim_mat, self.dat_ten, self.cho_phep = thu_muc, settings["ppe"], tim_mat, dat_ten, cho_phep
        self.fps, self.sau, self.dau_theo_rong = gs["fps"], gs["clip_sau_giay"], gs["vung_dau_theo_rong"]
        self.bo_dem = BoDem(gs["clip_truoc_giay"], gs["bo_dem_mb"])
        self._cho: dict[int, tuple[float, list]] = {}  # clip chua du doan sau: so -> (het luc, khung)
        self._ten: dict[int, str] = {}      # so -> dat_ten(so)
        self._duoc: dict[int, bool] = {}    # su kien da co trong CSDL
        self._goc: OrderedDict[int, tuple] = OrderedDict()       # chi luong ghi dung
        self._dang_cho: OrderedDict[int, _DangCho] = OrderedDict()  # chi luong ghi dung
        self._viec: queue.Queue = queue.Queue(SUC_CHUA_VIEC)
        self._xong: queue.Queue = queue.Queue()
        self._luong = threading.Thread(target=self._chay, name="ghi-minh-chung", daemon=True)
        self._luong.start()

    def them_khung(self, giay: float, khung: np.ndarray) -> None:
        b = self.bo_dem.them(giay, khung)
        for so, (het, ds) in list(self._cho.items()):
            if giay <= het + 1e-6:
                ds.append((giay, b))
            if giay >= het - 0.5 / self.fps:  # khung ke tiep se vuot het
                self._gui_clip(so)

    def mo(self, so: int, giay: float, khung: np.ndarray, moi_nguoi: np.ndarray, vi_tri: int, ten: str | None, mon, thoi_gian: str) -> None:
        self._ten[so] = self.dat_ten(so)
        for kho in (self._ten, self._duoc):
            for cu in list(kho)[:-NHO_SU_KIEN]:
                kho.pop(cu, None)
        self._gui(so, "anh", self._ghi_anh, khung, moi_nguoi, vi_tri, ten, list(mon), thoi_gian)
        self._cho[so] = (giay + self.sau, list(self.bo_dem.khung))

    def doi_ten(self, so: int, ten: str | None) -> None:
        self._gui(so, "anh", self._viet_lai, ten)

    def duoc_ghi(self, so: int) -> None:
        """CSDL da co su kien nay (goi tu luong nao cung duoc)."""
        self._duoc[so] = True

    def gui_het(self) -> None:
        """Camera mat hinh: ghi moi clip voi phan da co, khong cho du doan sau."""
        for so in list(self._cho):
            self._gui_clip(so)

    def huy(self, so: int) -> None:
        """Su kien da gop vao su kien khac: bo anh, clip cua no."""
        self._cho.pop(so, None)
        self._gui(so, "xoa", self._xoa)

    def lay_xong(self) -> list[KetQuaGhi]:
        ra = []
        while True:
            try:
                ra.append(self._xong.get_nowait())
            except queue.Empty:
                return ra

    def dong(self) -> list[KetQuaGhi]:
        """Ghi not moi viec (clip chua du doan sau thi ghi phan da co). Ctrl+C luc nay khong lam mat tep."""
        gui = False
        while self._luong.is_alive():
            try:
                for so in list(self._cho):
                    self._gui_clip(so, cho=True)
                if not gui:
                    self._viec.put(None)
                    gui = True
                self._luong.join(0.2)
            except KeyboardInterrupt:
                pass
        return self.lay_xong()

    def _gui_clip(self, so: int, cho: bool = False) -> None:
        self._gui(so, "clip", self._ghi_clip, self._cho[so][1], cho=cho)
        del self._cho[so]

    def _gui(self, so: int, loai: str, ham, *tham_so, cho: bool = False) -> None:
        try:
            self._viec.put((so, loai, ham, tham_so), block=cho)
        except queue.Full:
            self._xong.put(KetQuaGhi(so, loai, None, "hàng đợi ghi đầy"))

    # --- luong ghi ---
    def _chay(self) -> None:
        while True:
            try:
                viec = self._viec.get(timeout=0.2 if self.cho_phep else None)
            except queue.Empty:
                viec = ()
            if viec is None:
                break
            if viec:
                self._lam(*viec)
            self._lam_viec_cho()
        self._lam_viec_cho(cuoi=True)

    def _lam(self, so, loai, ham, tham_so) -> None:
        try:
            kq = ham(so, *tham_so)
        except Exception as e:  # loi minh chung khong duoc dung luong ghi hay lam mat su kien
            kq = KetQuaGhi(so, loai, None, f"{type(e).__name__}: không ghi được {loai}")
        if kq is not None:
            self._xong.put(kq)

    def _viet(self, so, loai: str, du_lieu, *them) -> KetQuaGhi:
        return self._viet_anh(so, du_lieu, *them) if loai == "anh" else self._viet_clip(so, du_lieu)

    def _luu(self, so, loai: str, du_lieu, *them) -> KetQuaGhi | None:
        if not self.cho_phep:
            return self._viet(so, loai, du_lieu, *them)
        if so in self._dang_cho or so not in self._duoc:
            self._giu(so, loai, du_lieu)
            return None
        try:
            return self._viet(so, loai, du_lieu, *them)
        except Exception as e:
            cho = self._giu(so, loai, du_lieu)
            return self._hen_lai(so, loai, cho, e)

    def _giu(self, so, loai, du_lieu) -> _DangCho:
        cho = self._dang_cho.setdefault(so, _DangCho())
        cho.viec[loai] = du_lieu
        while len(self._dang_cho) > GIU_CHO:
            cu, bo = self._dang_cho.popitem(last=False)
            for x in bo.viec:
                self._xong.put(KetQuaGhi(cu, x, None, f"chờ ghi quá nhiều sự kiện, đã bỏ {x}"))
        return cho

    def _hen_lai(self, so, loai, cho: _DangCho, e: Exception) -> KetQuaGhi:
        cho.thu_lai = time.monotonic() + min(THU_LAI_TOI_DA, THU_LAI_GIAY * 2 ** cho.so_lan_loi)
        cho.so_lan_loi += 1
        return KetQuaGhi(so, loai, None, f"{type(e).__name__}: không ghi được {loai}, {SE_THU_LAI}")

    def _lam_viec_cho(self, cuoi: bool = False) -> None:
        for so, cho in list(self._dang_cho.items()):
            if so in self._duoc and (cuoi or time.monotonic() >= cho.thu_lai):
                for loai in list(cho.viec):
                    try:
                        kq = self._viet(so, loai, cho.viec[loai])
                    except Exception as e:
                        self._xong.put(self._hen_lai(so, loai, cho, e))
                        break
                    del cho.viec[loai]
                    self._xong.put(kq)
            if cuoi:
                for loai in cho.viec:
                    self._xong.put(KetQuaGhi(so, loai, None, f"dừng khi chưa ghi được {loai}"))
            if cuoi or not cho.viec:
                del self._dang_cho[so]

    def _ghi_anh(self, so, khung, moi_nguoi, vi_tri, ten, mon, thoi_gian) -> KetQuaGhi:
        mo = lam_mo_nguoi_khac(khung, moi_nguoi, vi_tri, self.tim_mat, self.ppe, self.dau_theo_rong)
        self._goc[so] = (cv2.imencode(".jpg", mo, [cv2.IMWRITE_JPEG_QUALITY, 95])[1], moi_nguoi[vi_tri], mon, thoi_gian)
        while len(self._goc) > GIU_ANH_GOC:
            self._goc.popitem(last=False)
        return self._luu(so, "anh", ten, mo)

    def _viet_lai(self, so, ten) -> KetQuaGhi | None:
        return self._luu(so, "anh", ten)

    def _ghi_clip(self, so, khung) -> KetQuaGhi | None:
        return self._luu(so, "clip", khung)

    def _viet_anh(self, so, ten, mo: np.ndarray | None = None) -> KetQuaGhi:
        """mo: anh vua lam mo; khong co thi lay ban nen trong _goc."""
        rel, tep = self._tep(so, "anh")
        if so not in self._goc:
            return KetQuaGhi(so, "anh", rel if tep.exists() else None, "không cập nhật được tên trên ảnh")
        b, box, mon, thoi_gian = self._goc[so]
        anh = ghi_nhan(cv2.imdecode(b, cv2.IMREAD_COLOR) if mo is None else mo, box, ten, mon, thoi_gian)
        tam = tep.with_suffix(".tam.jpg")
        try:
            tam.write_bytes(cv2.imencode(".jpg", anh, [cv2.IMWRITE_JPEG_QUALITY, JPEG_ANH])[1].tobytes())
            os.replace(tam, tep)
        finally:
            tam.unlink(missing_ok=True)
        return KetQuaGhi(so, "anh", rel)

    def _viet_clip(self, so, khung) -> KetQuaGhi:
        rel, tep = self._tep(so, "clip")
        return KetQuaGhi(so, "clip", rel, ghi_clip(tep, khung, self.fps))

    def _xoa(self, so) -> None:
        self._goc.pop(so, None)
        self._dang_cho.pop(so, None)
        for loai in DUOI:
            self._tep(so, loai)[1].unlink(missing_ok=True)

    def _tep(self, so: int, loai: str) -> tuple[str, Path]:
        rel = f"{self._ten.get(so) or self.dat_ten(so)}.{DUOI[loai]}"
        tep = self.thu_muc / rel
        tep.parent.mkdir(parents=True, exist_ok=True)
        return rel, tep
