"""May chu RTSP gia cho test va do cau noi (khong phai test): doi mat khau, phat hinh MPEG-4 that qua RTP / TCP.

    with MayRtspGia(["MD5", "SHA-256"]) as may:      # giong camera Imou: hai dong WWW-Authenticate, MD5 truoc
        cap = open_capture(parse_source(may.url()), {})
"""
import hashlib
import re
import socket
import struct
import tempfile
import threading
import time
from pathlib import Path

import cv2
import numpy as np

NGUOI, MAT_KHAU, REALM = "admin", "Mat@Khau/BiMat#1", "Login to TEST"
SO_BIT = 16


def ma_hoa_so(anh: np.ndarray, so: int) -> None:
    """Ghi so thu tu vao 16 o den / trang tren cung cua khung: doc lai duoc sau khi nen."""
    o = anh.shape[1] // SO_BIT
    for k in range(SO_BIT):
        anh[:o // 2, k * o:(k + 1) * o] = 255 if so >> k & 1 else 0


def doc_so(anh: np.ndarray) -> int:
    o = anh.shape[1] // SO_BIT
    return sum(1 << k for k in range(SO_BIT) if anh[o // 8:o // 4, k * o + o // 4:(k + 1) * o - o // 4].mean() > 127)


def goi_hinh(rong: int = 320, cao: int = 240, so_khung: int = 40, nhieu: int = 0) -> tuple[list[bytes], bytes]:
    """(tung khung da nen MPEG-4, phan dau VOL). nhieu > 0: them hat de tang bang thong nhu canh that."""
    rng = np.random.default_rng(0)
    with tempfile.TemporaryDirectory() as t:
        tep = str(Path(t) / "v.avi")
        g = cv2.VideoWriter(tep, cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*"XVID"), 20, (rong, cao))
        nen = cv2.resize(rng.integers(0, 255, (cao // 40 + 1, rong // 40 + 1, 3), np.uint8), (rong, cao))
        for i in range(so_khung):
            anh = nen.copy()
            if nhieu:
                hat = cv2.resize(rng.integers(0, nhieu, (cao // 4, rong // 4, 3), np.uint8), (rong, cao))
                anh = cv2.add(anh, hat)
            ma_hoa_so(anh, i)
            g.write(anh)
        g.release()
        cap = cv2.VideoCapture(tep, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_FORMAT, -1)  # lay goi da nen, khong giai ma
        ds = []
        while (d := cap.read())[0]:
            ds.append(d[1].tobytes())
        cap.release()
    i = ds[0].find(b"\x00\x00\x01\xb6")  # VOP dau tien; phia truoc la VOS / VOL
    return ds, ds[0][:i]


class MayRtspGia:
    """kieu: cac kieu camera dua ra ("MD5", "SHA-256", "Basic", "SHA-512"...), theo thu tu; rong = khong doi mat khau.
    doi_nonce_sau: sau N yeu cau dung thi doi nonce mot lan (camera het han nonce)."""

    def __init__(self, kieu, hinh=None, qop=False, doi_nonce_sau=0, fps=20.0, co_content_base=True,
                 tu_choi_khong_thach=False):
        self.tu_choi_khong_thach = tu_choi_khong_thach  # sai mat khau: 401 khong kem WWW-Authenticate (Imou that, 28/12/2026)
        self.kieu, self.qop, self.doi_nonce_sau, self.fps, self.co_content_base = list(kieu), qop, doi_nonce_sau, fps, co_content_base
        self.goi, self.dau_vol = hinh or goi_hinh()
        self.nhat_ky: list[tuple[str, str, str]] = []  # (lenh, URL, ket qua dang nhap)
        self.nguyen_van: list[str] = []
        self.luc_gui: dict[int, float] = {}  # so khung (trong vong phat) -> luc gui
        self.nonce, self.so_dung, self.bat = "a" * 32, 0, True
        self._ds: list[socket.socket] = []
        self._mo(0)

    def _mo(self, cong: int) -> None:
        self.may = socket.create_server(("127.0.0.1", cong))
        self.cong = self.may.getsockname()[1]
        self.bat = True
        threading.Thread(target=self._nghe, args=(self.may,), daemon=True).start()

    def url(self, mat_khau: str = MAT_KHAU) -> str:
        """Mat khau CHUA ma hoa, co @ / #: kho nhat cho cau noi."""
        return f"rtsp://{NGUOI}:{mat_khau}@127.0.0.1:{self.cong}/cam/realmonitor?channel=1&subtype=0"

    def tat(self) -> None:
        """Camera mat dien: ngat moi ket noi, khong nghe nua."""
        self.bat = False
        self.may.close()
        for s in self._ds:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self._ds.clear()

    def bat_lai(self) -> None:
        self._mo(self.cong)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.tat()

    def _nghe(self, may) -> None:
        while True:
            try:
                c, _ = may.accept()
            except OSError:
                return
            self._ds.append(c)
            threading.Thread(target=self._phuc_vu, args=(c,), daemon=True).start()

    def _kiem(self, lenh: str, d: str) -> str:
        if not self.kieu:
            return "khong can"
        m = re.search(r"(?im)^Authorization: (\w+) (.*)$", d)
        if not m:
            return "thieu"
        if m[1] == "Basic":
            import base64
            dung = "Basic" in self.kieu and base64.b64decode(m[2]).decode() == f"{NGUOI}:{MAT_KHAU}"
            return "Basic" if dung else "sai"
        f = {k: a or b for k, a, b in re.findall(r'(\w+)=(?:"([^"]*)"|([^\s,]+))', m[2])}
        kieu = f.get("algorithm", "MD5")
        if kieu not in self.kieu or f["nonce"] != self.nonce or f["uri"] != d.split(" ")[1]:
            return "sai"
        ham = hashlib.sha256 if kieu == "SHA-256" else hashlib.md5
        h = lambda s: ham(s.encode()).hexdigest()  # noqa: E731
        giua = f"{self.nonce}:{f['nc']}:{f['cnonce']}:auth" if self.qop else self.nonce
        dung = f["response"] == h(f"{h(f'{NGUOI}:{REALM}:{MAT_KHAU}')}:{giua}:{h(lenh + ':' + f['uri'])}")
        return kieu if dung else "sai"

    def _thach(self) -> str:
        return "".join(f'WWW-Authenticate: Basic realm="{REALM}"\r\n' if k == "Basic" else
                       f'WWW-Authenticate: Digest realm="{REALM}",nonce="{self.nonce}",algorithm="{k}"' +
                       (',qop="auth"' if self.qop else "") + "\r\n" for k in self.kieu)

    def _phuc_vu(self, c: socket.socket) -> None:
        dem = b""
        try:
            while True:
                while dem[:1] == b"$" and len(dem) >= 4 and len(dem) >= 4 + int.from_bytes(dem[2:4], "big"):  # RTCP
                    dem = dem[4 + int.from_bytes(dem[2:4], "big"):]
                if dem[:1] == b"$" or b"\r\n\r\n" not in dem:
                    d = c.recv(65536)
                    if not d:
                        return
                    dem += d
                    continue
                yc, dem = dem.split(b"\r\n\r\n", 1)
                yc = yc.decode("latin1")
                lenh, uri = yc.split(" ")[:2]
                cs = re.search(r"(?im)^CSeq: *(\d+)", yc)[1]
                kq = self._kiem(lenh, yc)
                self.nhat_ky.append((lenh, uri, kq))
                self.nguyen_van.append(yc)
                if kq in ("thieu", "sai"):
                    thach = "" if kq == "sai" and self.tu_choi_khong_thach else self._thach()
                    c.sendall(f"RTSP/1.0 401 Unauthorized\r\nCSeq: {cs}\r\n{thach}\r\n".encode())
                    continue
                self.so_dung += 1
                if self.so_dung == self.doi_nonce_sau:
                    self.nonce = "b" * 32
                them, than = "", ""
                if lenh == "OPTIONS":
                    them = "Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN, GET_PARAMETER\r\n"
                elif lenh == "DESCRIBE":
                    than = ("v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\ns=x\r\nt=0 0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 MP4V-ES/90000\r\n"
                            f"a=fmtp:96 profile-level-id=1;config={self.dau_vol.hex()}\r\na=control:trackID=0\r\n")
                    them = "Content-Type: application/sdp\r\n" + (f"Content-Base: {uri}/\r\n" if self.co_content_base else "")
                elif lenh == "SETUP":
                    them = "Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\nSession: 1\r\n"
                elif lenh == "PLAY":
                    them = "Session: 1\r\n"
                c.sendall(f"RTSP/1.0 200 OK\r\nCSeq: {cs}\r\n{them}Content-Length: {len(than)}\r\n\r\n{than}".encode())
                if lenh == "PLAY":
                    threading.Thread(target=self._phat, args=(c,), daemon=True).start()
                if lenh == "TEARDOWN":
                    return
        except OSError:
            pass
        finally:
            c.close()

    def _phat(self, c: socket.socket) -> None:
        seq, i, t0 = 0, 0, time.perf_counter()
        try:
            while True:
                khung = self.goi[i % len(self.goi)]
                ra = b""
                for k in range(0, len(khung), 1400):
                    manh = khung[k:k + 1400]
                    cuoi = k + 1400 >= len(khung)
                    rtp = struct.pack("!BBHII", 0x80, 96 | (0x80 if cuoi else 0), seq & 0xFFFF, int(i * 90000 / self.fps) & 0xFFFFFFFF, 1)
                    ra += b"$\x00" + struct.pack("!H", len(rtp) + len(manh)) + rtp + manh
                    seq += 1
                self.luc_gui[i % len(self.goi)] = time.perf_counter()
                c.sendall(ra)
                i += 1
                time.sleep(max(0.0, t0 + i / self.fps - time.perf_counter()))
        except OSError:
            pass
