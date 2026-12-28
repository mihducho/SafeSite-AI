"""Anh va clip minh chung cua su kien thieu bao ho (docs/GIAM_SAT_PHONG_LAB.md).

Vong xu ly chi nen JPEG khung thu nho vao bo dem; tim mat, lam mo, ve anh va ghi clip chay o mot luong rieng. Loi ghi chi thanh
KetQuaGhi.loi, khong lam mat su kien.
"""
import queue
import threading
from collections import OrderedDict, deque
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from src.checkpoint.ghi_video import mo_ghi
from src.face.analyze import face_centers, head_box
from src.giam_sat.ve import TEN_MON, dan, o_chu
from src.utils.visualize import RED

RONG_TOI_DA = 1280
JPEG_CLIP, JPEG_ANH = 80, 92
SUC_CHUA_VIEC = 32   # viec cho ghi; day thi bao loi, khong chan vong xu ly
GIU_ANH_GOC = 30     # so anh da lam mo, chua co chu, giu de viet lai nhan khi danh tinh doi
NOI_MAT = 0.25       # noi khung mat truoc khi lam mo
H264 = (b"h264", b"avc1", b"H264")
CHUA_RO_DANH_TINH = "Chưa rõ danh tính"


@dataclass(frozen=True)
class KetQuaGhi:
    so: int
    loai: str         # "anh" | "clip"
    tep: str | None   # ten tep; None = khong ghi duoc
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


def lam_mo_nguoi_khac(khung: np.ndarray, moi_nguoi: np.ndarray, vi_tri: int, tim_mat, ppe: dict) -> np.ndarray:
    """Ban sao cua khung, mat moi nguoi tru moi_nguoi[vi_tri] bi lam mo. Khong thay mat cua ai thi mo ca vung dau nguoi do.
    Ca mat khong nam trong box nguoi nao cung bi mo."""
    anh = khung.copy()
    dau = [head_box(b, ppe) for b in moi_nguoi]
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
    thieu = "Thiếu: " + ", ".join(TEN_MON.get(m, m).lower() for m in mon)
    o = o_chu(f"{ten or CHUA_RO_DANH_TINH}  {thieu}", co, RED)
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


class MinhChung:
    """them_khung() moi khung, TRUOC khi goi mo() cho khung do. tim_mat: FaceDetector RIENG, chi luong ghi dung."""

    def __init__(self, thu_muc: Path, settings: dict, tim_mat):
        gs = settings["giam_sat"]
        self.thu_muc, self.ppe, self.tim_mat = thu_muc, settings["ppe"], tim_mat
        self.fps, self.sau = gs["fps"], gs["clip_sau_giay"]
        self.bo_dem = BoDem(gs["clip_truoc_giay"], gs["bo_dem_mb"])
        self._cho: dict[int, tuple[float, list]] = {}  # clip chua du doan sau: so -> (het luc, khung)
        self._goc: OrderedDict[int, tuple] = OrderedDict()  # chi luong ghi dung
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
        self._gui(so, "anh", self._ghi_anh, khung, moi_nguoi, vi_tri, ten, list(mon), thoi_gian)
        self._cho[so] = (giay + self.sau, list(self.bo_dem.khung))

    def doi_ten(self, so: int, ten: str | None) -> None:
        self._gui(so, "anh", self._viet_lai, ten)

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
        while (viec := self._viec.get()) is not None:
            so, loai, ham, tham_so = viec
            try:
                kq = ham(so, *tham_so)
            except Exception as e:  # loi minh chung khong duoc dung luong ghi hay lam mat su kien
                kq = KetQuaGhi(so, loai, None, f"{type(e).__name__}: không ghi được {loai}")
            if kq is not None:
                self._xong.put(kq)

    def _ghi_anh(self, so, khung, moi_nguoi, vi_tri, ten, mon, thoi_gian) -> KetQuaGhi:
        mo = lam_mo_nguoi_khac(khung, moi_nguoi, vi_tri, self.tim_mat, self.ppe)
        self._goc[so] = (cv2.imencode(".jpg", mo, [cv2.IMWRITE_JPEG_QUALITY, 95])[1], moi_nguoi[vi_tri], mon, thoi_gian)
        while len(self._goc) > GIU_ANH_GOC:
            self._goc.popitem(last=False)
        return self._luu_anh(so, ghi_nhan(mo, moi_nguoi[vi_tri], ten, mon, thoi_gian))

    def _viet_lai(self, so, ten) -> KetQuaGhi | None:
        if so not in self._goc:
            tep = self._tep(so, "jpg")
            return KetQuaGhi(so, "anh", tep.name if tep.exists() else None, "không cập nhật được tên trên ảnh")
        b, box, mon, thoi_gian = self._goc[so]
        return self._luu_anh(so, ghi_nhan(cv2.imdecode(b, cv2.IMREAD_COLOR), box, ten, mon, thoi_gian))

    def _luu_anh(self, so, anh) -> KetQuaGhi:
        tep = self._tep(so, "jpg")
        tep.write_bytes(cv2.imencode(".jpg", anh, [cv2.IMWRITE_JPEG_QUALITY, JPEG_ANH])[1].tobytes())
        return KetQuaGhi(so, "anh", tep.name)

    def _ghi_clip(self, so, khung) -> KetQuaGhi:
        tep = self._tep(so, "mp4")
        return KetQuaGhi(so, "clip", tep.name, ghi_clip(tep, khung, self.fps))

    def _xoa(self, so) -> None:
        self._goc.pop(so, None)
        for duoi in ("jpg", "mp4"):
            self._tep(so, duoi).unlink(missing_ok=True)

    def _tep(self, so: int, duoi: str) -> Path:
        return self.thu_muc / f"{ten_tep(so)}.{duoi}"


def ten_tep(so: int) -> str:
    return f"su_kien_{so:03d}"
