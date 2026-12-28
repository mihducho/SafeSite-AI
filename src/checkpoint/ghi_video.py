"""Phan quay dung chung cua scripts/quay_video.py va scripts/quay_buoi.py: dat ten tep, mo tep MP4, doc camera lien tuc, ghi o
luong rieng, kiem tra tep vua ghi."""
import queue
import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import cv2

from src.checkpoint.camera import CameraReader

MAT_HINH_S = 3.0  # khong co khung moi trong bay nhieu giay = mat hinh


class LoiGhiVideo(RuntimeError):
    """Khong tao duoc tep video."""


def tep_tiep_theo(thu_muc: Path, anh_sang: str, canh: str, ten_khac=()) -> Path:
    """<anh sang>_<canh>_<so lon nhat + 1>.mp4: khong bao gio ghi de video cu. ten_khac: ten tep da ghi trong nhat ky."""
    mau = re.compile(rf"{anh_sang}_{canh}_(\d+)\.mp4")
    ten = [p.name for p in thu_muc.glob("*.mp4")] + list(ten_khac)
    so = [int(m.group(1)) for t in ten if (m := mau.fullmatch(t))]
    return thu_muc / f"{anh_sang}_{canh}_{max(so, default=0) + 1:02d}.mp4"


def mo_ghi(tep: Path, fps: float, co: tuple[int, int]) -> cv2.VideoWriter:
    """MP4 H.264 bang Media Foundation cua Windows (Windows mo duoc ngay); khong co thi dung mp4v."""
    for api, ma in ((cv2.CAP_MSMF, "H264"), (cv2.CAP_FFMPEG, "mp4v")):
        g = cv2.VideoWriter(str(tep), api, cv2.VideoWriter_fourcc(*ma), fps, co)
        if g.isOpened():
            return g
    raise LoiGhiVideo(f"không tạo được tệp video {tep}")


class NguonQuay:
    """Giu camera mo suot buoi (CameraReader tu noi lai) va theo doi tung khung: tuoi khung cuoi, khung/giay thuc nhan.
    Gan `may_ghi` thi moi khung MOI duoc dua vao do dung mot lan."""

    def __init__(self, nguon, cam_cfg: dict, capture_factory=None):
        self._doc = CameraReader(nguon, {**cam_cfg, "rotate": 0, "first_frame_timeout_s": 10}, capture_factory)
        self._khoa = threading.Lock()
        self._moc: deque[float] = deque()
        self._dem_tu = 0.0
        self._khung, self._luc_cuoi = None, 0.0
        self._may_ghi: MayGhi | None = None
        self._dung = threading.Event()
        self._luong = threading.Thread(target=self._chay, name="nguon-quay", daemon=True)

    def mo(self) -> "NguonQuay":
        self._doc.start()  # CameraError: khong mo duoc, hoac 10 giay khong co khung
        self._luong.start()
        return self

    def dong(self) -> None:
        self._dung.set()
        self._doc.stop()
        if self._luong.is_alive():
            self._luong.join(timeout=5)

    def _chay(self) -> None:
        cu = 0
        while not self._dung.is_set():
            moi = self._doc.wait_new(cu, 0.5)
            if moi is None:
                self._dung.wait(0.01)  # wait_new tra ve ngay khi nguon da ket thuc: khong quay vong het CPU
                continue
            nay = time.monotonic()
            lo, cu = (moi[0] - cu - 1 if cu else 0), moi[0]
            with self._khoa:
                if nay - self._luc_cuoi > 1:  # vua mo hoac vua noi lai: giay dau RTSP day khung dem ra don, khong tinh
                    self._moc.clear()
                    self._dem_tu = nay + 1
                if nay >= self._dem_tu:
                    self._moc.append(nay)
                    while nay - self._moc[0] > 10:
                        self._moc.popleft()
                self._khung, self._luc_cuoi = moi[1], nay
                if self._may_ghi is not None:
                    self._may_ghi.nhan(moi[1], lo)

    def khung(self):
        with self._khoa:
            return self._khung

    def tuoi(self) -> float:
        """So giay ke tu khung moi nhat."""
        with self._khoa:
            return time.monotonic() - self._luc_cuoi

    def fps(self) -> float:
        """Khung/giay thuc nhan, toi da 10 giay gan nhat (khong tinh giay dau sau khi noi)."""
        with self._khoa:
            m = self._moc
            return (len(m) - 1) / (m[-1] - m[0]) if len(m) > 1 and m[-1] > m[0] else 0.0

    def cho_on_dinh(self, giay: float, toi_da: float) -> bool:
        """Cho toi khi hinh dang chay va da do khung/giay duoc `giay` giay. False: het `toi_da` giay ma chua duoc."""
        het = time.monotonic() + toi_da
        while time.monotonic() < het:
            with self._khoa:
                du = len(self._moc) > 1 and self._moc[-1] - self._moc[0] >= giay
            if du and self.tuoi() < 1:
                return True
            time.sleep(0.05)
        return False

    def gan(self, may_ghi: "MayGhi | None") -> None:
        with self._khoa:
            self._may_ghi = may_ghi


class MayGhi:
    """Ghi MP4 o luong rieng, co hang doi: xem truoc cham khong lam cham viec ghi. Tep chi tao khi co khung dau tien."""

    SUC_CHUA = 60  # khung; 2304x1296 la ~9 MB/khung

    def __init__(self, tep: Path, fps: float):
        if tep.exists():
            raise LoiGhiVideo(f"tệp đã có, không ghi đè: {tep}")
        self.tep, self.fps = tep, round(fps, 2)
        self.so_khung, self.lo, self.loi = 0, 0, None  # lo: khung camera gui ma khong kip ghi
        self.bat_dau: float | None = None  # time.monotonic() cua khung dau
        self._co = None
        self._hang: queue.Queue = queue.Queue(self.SUC_CHUA)
        self._luong = threading.Thread(target=self._chay, name="ghi-video", daemon=True)
        self._luong.start()

    def nhan(self, khung, lo: int) -> None:
        if self.bat_dau is None:
            self.bat_dau, self._co, lo = time.monotonic(), khung.shape[1::-1], 0
        self.lo += lo
        try:
            if khung.shape[1::-1] != self._co:  # noi lai bang luong khac do phan giai
                raise queue.Full
            self._hang.put_nowait(khung)
        except queue.Full:
            self.lo += 1

    def _chay(self) -> None:
        g = None
        while (khung := self._hang.get()) is not None:
            if self.loi is not None:
                continue
            try:
                g = g or mo_ghi(self.tep, self.fps, self._co)  # mo, ghi, dong cung mot luong
                g.write(khung)
                self.so_khung += 1
            except (LoiGhiVideo, cv2.error) as e:
                self.loi = str(e)
        if g is not None:
            g.release()

    def xong(self) -> None:
        """Ghi not hang doi roi dong tep. Goi SAU khi da go khoi NguonQuay. Ctrl+C luc nay khong duoc lam hong tep."""
        gui = False
        while self._luong.is_alive():
            try:
                if not gui:
                    self._hang.put(None)
                    gui = True
                self._luong.join(0.2)
            except KeyboardInterrupt:
                pass


@dataclass
class KetQuaTep:
    so_khung: int
    fps: float
    giay: float
    mb: float
    co: tuple[int, int]
    loi: str | None  # vi sao nen coi la hong; None = dat


def kiem_tra_tep(tep: Path, giay_can: float) -> KetQuaTep:
    """Mo lai tep: so khung (theo muc luc cua MP4), thoi luong, doc thu khung dau va khung gan cuoi."""
    if not tep.is_file():
        return KetQuaTep(0, 0.0, 0.0, 0.0, (0, 0), "không có tệp")
    mb = tep.stat().st_size / 1e6
    cap = cv2.VideoCapture(str(tep), cv2.CAP_FFMPEG)
    try:
        n, fps = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), cap.get(cv2.CAP_PROP_FPS)
        ok, dau = cap.read()
        if not cap.isOpened() or not ok:
            return KetQuaTep(0, 0.0, 0.0, mb, (0, 0), "không đọc được tệp" if not cap.isOpened() else "tệp không có khung hình nào")
        giay = n / fps if fps > 0 else 0.0
        loi = None
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 5))
        if not cap.read()[0]:
            loi = "không đọc được đoạn cuối tệp"
        elif abs(giay - giay_can) > 0.1 * giay_can:
            loi = f"thời lượng {giay:.1f} giây, lệch quá 10% so với {giay_can:g} giây"
        return KetQuaTep(n, fps, giay, mb, dau.shape[1::-1], loi)
    finally:
        cap.release()
