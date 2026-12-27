"""Cau noi dang nhap RTSP (DA4, 28/12/2026): dang nhap camera thay cho FFmpeg.

Vi sao can: camera Imou dua ra hai kieu xac thuc Digest, MD5 roi SHA-256. FFmpeg di kem OpenCV chi giu kieu SAU CUNG, khong hieu
SHA-256 nen KHONG gui mat khau, va luon bao 401 du mat khau dung.

Cach chay: OpenCV mo rtsp://127.0.0.1:<cong ngau nhien>/<ma ngau nhien> (khong co mat khau, khong co dia chi camera). Cau noi
chuyen tung yeu cau toi camera, doi lai dia chi that, tu tra loi cau hoi mat khau (MD5, SHA-256, Basic), roi chuyen nguyen goi hinh
ve. Moi lan mo camera la mot cau noi moi; CameraReader noi lai thi dong cau noi cu, mo cau noi moi.

An toan: chi nghe 127.0.0.1; chi nhan MOT ket noi dung ma roi dong cong nghe (chuong trinh khac tren may khong xem ke duoc);
khong in, khong ghi log, khong dua mat khau vao cau loi nao. Chi dung thu vien chuan.
"""
import base64
import hashlib
import re
import secrets
import socket
import threading
from urllib.parse import unquote, urlsplit

KHONG_TOI, SAI_MAT_KHAU, KIEU_LA = "khong_toi", "sai_mat_khau", "kieu_la"
CAU_LOI = {KHONG_TOI: "khong ket noi duoc toi camera (sai IP, khac mang, hoac camera dang tat)",
           SAI_MAT_KHAU: "camera tu choi ten dang nhap hoac mat khau (cung co the dang tam khoa vi sai nhieu lan)",
           KIEU_LA: "camera doi kieu xac thuc chua ho tro"}
HAM_BAM = {"MD5": hashlib.md5, "SHA-256": hashlib.sha256}
TOI_DA_DAU = 65536  # phan dau RTSP dai hon muc nay la du lieu hong


def can_cau_noi(url: str) -> bool:
    """rtsp:// co ten dang nhap. Khong dang nhap thi FFmpeg tu mo duoc, khong can cau noi."""
    s = str(url)
    return s.lower().startswith("rtsp://") and "@" in s


def tach_url(url: str) -> tuple[str, int, str, str, str]:
    """(may, cong, ten, mat khau, URL khong dang nhap). Dau @ CUOI la ranh gioi: mat khau chua ma hoa co the chua @ / #."""
    dang_nhap, con_lai = url.split("://", 1)[1].rsplit("@", 1)
    ten, _, mat_khau = dang_nhap.partition(":")
    try:
        u = urlsplit("rtsp://" + con_lai)
        may, cong = u.hostname, u.port or 554
    except ValueError:
        may = None
    if not may:
        raise ValueError("Dia chi camera RTSP khong hop le") from None  # khong kem URL: co mat khau
    return may, cong, unquote(ten), unquote(mat_khau), "rtsp://" + con_lai


def doc_thu_thach(dau: bytes) -> list[dict]:
    """Moi dong WWW-Authenticate -> {"kieu": "DIGEST" / "BASIC", "realm": ..., "algorithm": ...}, dung thu tu camera gui."""
    kq = []
    for dong in re.findall(r"(?im)^WWW-Authenticate:[ \t]*([^\r\n]+)", dau.decode("latin1")):
        kieu, _, con = dong.partition(" ")
        d = {k.lower(): a or b for k, a, b in re.findall(r'([\w-]+)=(?:"([^"]*)"|([^\s,]+))', con)}
        kq.append({**d, "kieu": kieu.upper()})
    return kq


def ten_kieu(t: dict) -> str:
    return (t.get("algorithm") or "MD5").upper() if t["kieu"] == "DIGEST" else t["kieu"].capitalize()


def chon_thu_thach(ds: list[dict]) -> dict | None:
    """Kieu DAU TIEN ho tro duoc (RFC 7616: camera xep theo thu tu uu tien); Basic chi dung khi khong co Digest nao."""
    for t in ds:
        if t["kieu"] == "DIGEST" and ten_kieu(t) in HAM_BAM and t.get("nonce"):
            return t
    return next((t for t in ds if t["kieu"] == "BASIC"), None)


def tra_loi(t: dict, ten: str, mat_khau: str, lenh: str, uri: str, lan: int) -> str:
    """Gia tri cua Authorization cho mot yeu cau."""
    if t["kieu"] == "BASIC":
        return "Basic " + base64.b64encode(f"{ten}:{mat_khau}".encode()).decode()

    def h(s: str) -> str:
        return HAM_BAM[ten_kieu(t)](s.encode()).hexdigest()
    a1, a2 = h(f"{ten}:{t.get('realm', '')}:{mat_khau}"), h(f"{lenh}:{uri}")
    dau = f'Digest username="{ten}", realm="{t.get("realm", "")}", nonce="{t["nonce"]}", uri="{uri}"'
    if "auth" in [q.strip() for q in t.get("qop", "").split(",")]:
        nc, cn = f"{lan:08x}", secrets.token_hex(8)
        dau += f', response="{h(f"{a1}:{t["nonce"]}:{nc}:{cn}:auth:{a2}")}", qop=auth, nc={nc}, cnonce="{cn}"'
    else:
        dau += f', response="{h(f"{a1}:{t["nonce"]}:{a2}")}"'
    if t.get("algorithm"):
        dau += f', algorithm={t["algorithm"]}'
    if t.get("opaque"):
        dau += f', opaque="{t["opaque"]}"'
    return dau


def tach_goi(b: bytes) -> tuple[list[tuple[bool, bytes]], bytes]:
    """Cat bo dem thanh cac phan tron ven: (True, thong diep RTSP) hoac (False, nhieu goi hinh lien nhau). Con du tra lai."""
    kq, i, dau_hinh = [], 0, None
    while i < len(b):
        if b[i] == 0x24:  # '$': goi hinh / RTCP di chung ket noi TCP
            if len(b) - i < 4:
                break
            n = 4 + int.from_bytes(b[i + 2:i + 4], "big")
            if len(b) - i < n:
                break
            dau_hinh = i if dau_hinh is None else dau_hinh
            i += n
            continue
        if dau_hinh is not None:
            kq.append((False, b[dau_hinh:i]))
            dau_hinh = None
        j = b.find(b"\r\n\r\n", i)
        if j < 0:
            if len(b) - i > TOI_DA_DAU:
                raise OSError("du lieu RTSP hong")
            break
        m = re.search(rb"(?im)^Content-Length:[ \t]*(\d+)", b[i:j])
        n = j + 4 - i + (int(m[1]) if m else 0)
        if len(b) - i < n:
            break
        kq.append((True, b[i:i + n]))
        i += n
    if dau_hinh is not None:
        kq.append((False, b[dau_hinh:i]))
    return kq, b[i:]


class CauNoiRtsp:
    """Mot cau noi cho mot lan mo camera. `ly_do`: vi sao hong (None: chua thay loi). `kieu`: cac kieu xac thuc camera dua ra."""

    def __init__(self, url: str, cho_mo_s: float = 5):
        self._may, self._cong, self._ten, self._mk, self._goc = tach_url(url)
        self._cho = cho_mo_s
        self.ly_do: str | None = None
        self.kieu: list[str] = []
        self.da_dang_nhap = False
        self._thach: dict | None = None
        self._lan = 0
        self._cho_tra_loi: dict[bytes, tuple[bytes, int]] = {}  # CSeq -> (yeu cau goc, so lan da gui kem mat khau)
        self._khoa = threading.Lock()  # hai luong cung gui toi camera
        self._khoa_ds = threading.Lock()  # khac _khoa: dong() phai chay duoc ca khi mot luong dang ket o sendall
        self._ket_noi: list[socket.socket] = []
        self._dong = False
        self.xong = threading.Event()  # da dong
        self._nghe = socket.create_server(("127.0.0.1", 0))
        self._nghe.settimeout(cho_mo_s + 1)
        self.url = f"rtsp://127.0.0.1:{self._nghe.getsockname()[1]}/{secrets.token_hex(16)}"
        threading.Thread(target=self._chay, name="cau-noi-rtsp", daemon=True).start()

    def __repr__(self) -> str:
        return f"<CauNoiRtsp ly_do={self.ly_do}>"

    def dong(self) -> None:
        with self._khoa_ds:
            self._dong = True
            ds = [self._nghe, *self._ket_noi]
        for s in ds:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()
        self.xong.set()

    # --- noi bo ---
    def _giu(self, s: socket.socket) -> None:
        with self._khoa_ds:
            if not self._dong:
                self._ket_noi.append(s)
                return
        s.close()
        raise OSError("da dong")

    def _chay(self) -> None:
        try:
            khach, dau = self._nhan_khach()
            self._nghe.close()  # tu day khong ai noi them duoc
            try:
                cam = socket.create_connection((self._may, self._cong), 0.8 * self._cho)  # truoc khi FFmpeg het gio
            except OSError:
                self.ly_do = KHONG_TOI
                raise
            self._giu(cam)
            cam.settimeout(None)
            for s in (khach, cam):
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._chuyen, args=(cam, lambda la, d: self._xuong(khach, cam, la, d), b""),
                             name="cau-noi-rtsp-hinh", daemon=True).start()
            self._chuyen(khach, lambda la, d: self._len(cam, la, d), dau)
        except OSError:
            self.dong()

    def _nhan_khach(self) -> tuple[socket.socket, bytes]:
        """Cho dung OpenCV cua minh: yeu cau dau tien phai chua ma ngau nhien; ai khac thi dong ngay."""
        ma = self.url.rsplit("/", 1)[1].encode()
        while True:
            khach, _ = self._nghe.accept()
            self._giu(khach)
            try:
                khach.settimeout(self._cho)
                dau = b""
                while b"\r\n" not in dau and len(dau) < 4096 and (d := khach.recv(4096)):
                    dau += d
                if ma in dau.split(b"\r\n", 1)[0]:
                    khach.settimeout(None)
                    return khach, dau
            except OSError:
                pass
            khach.close()

    def _chuyen(self, nguon: socket.socket, xu_ly, dem: bytes) -> None:
        """Doc `nguon`, dua tung phan tron ven cho xu_ly. Mot dau dut thi dong ca hai: OpenCV bao loi doc, CameraReader noi lai."""
        try:
            while True:
                phan, dem = tach_goi(dem)
                for la_rtsp, d in phan:
                    xu_ly(la_rtsp, d)
                d = nguon.recv(262144)
                if not d:
                    return
                dem += d
        except OSError:
            pass
        finally:
            self.dong()

    def _len(self, cam: socket.socket, la_rtsp: bool, d: bytes) -> None:
        if not la_rtsp:  # RTCP cua FFmpeg
            with self._khoa:
                cam.sendall(d)
            return
        dong_dau, con = d.split(b"\r\n", 1)
        d = dong_dau.replace(self.url.encode(), self._goc.encode()) + b"\r\n" + con
        self._gui(cam, d, 0)

    def _gui(self, cam: socket.socket, d: bytes, lan_mk: int) -> None:
        cseq = re.search(rb"(?im)^CSeq:[ \t]*(\d+)", d)
        with self._khoa:
            gui = d
            if self._thach is not None:
                lenh, uri = d.split(b"\r\n", 1)[0].decode("latin1").split(" ")[:2]
                self._lan += 1
                lan_mk += 1
                xac_thuc = tra_loi(self._thach, self._ten, self._mk, lenh, uri, self._lan)
                dong_dau, con = d.split(b"\r\n", 1)
                gui = dong_dau + b"\r\nAuthorization: " + xac_thuc.encode() + b"\r\n" + con
            if cseq:
                self._cho_tra_loi[cseq[1]] = (d, lan_mk)
            cam.sendall(gui)

    def _xuong(self, khach: socket.socket, cam: socket.socket, la_rtsp: bool, d: bytes) -> None:
        if la_rtsp and d.startswith(b"RTSP/"):
            ma = d.split(b" ", 2)[1][:3]
            cseq = re.search(rb"(?im)^CSeq:[ \t]*(\d+)", d)
            with self._khoa:
                yeu_cau, lan_mk = self._cho_tra_loi.pop(cseq[1], (None, 0)) if cseq else (None, 0)
            if ma == b"401":
                ds = doc_thu_thach(d)
                self.kieu = [ten_kieu(t) for t in ds] or self.kieu
                chon = chon_thu_thach(ds)
                # Lan dau chua gui mat khau; hoac camera chi doi nonce (het han) sau khi da dang nhap duoc: gui lai MOT lan.
                het_han = (chon or {}).get("stale", "").lower() == "true" or self.da_dang_nhap
                if chon and yeu_cau and (lan_mk == 0 or (het_han and lan_mk == 1)):
                    self._thach = chon
                    self._gui(cam, yeu_cau, lan_mk)
                    return
                # Da gui mat khau ma van 401 = bi tu choi. Imou tu choi thi khong kem WWW-Authenticate nua.
                self.ly_do = SAI_MAT_KHAU if chon or lan_mk else KIEU_LA
                d = re.sub(rb"(?im)^WWW-Authenticate:[^\r\n]*\r\n", b"", d)  # FFmpeg khong co mat khau de tra loi
            elif lan_mk and ma == b"200":
                self.da_dang_nhap = True
        khach.sendall(d)


class CaptureQuaCauNoi:
    """cv2.VideoCapture kem cau noi cua no: release() dong ca hai. Cac ham khac chuyen thang cho VideoCapture."""

    def __init__(self, cap, cau_noi: CauNoiRtsp):
        self._cap, self.cau_noi = cap, cau_noi

    def __getattr__(self, ten):
        return getattr(self._cap, ten)

    def release(self) -> None:
        self._cap.release()  # FFmpeg gui TEARDOWN roi ngat
        self.cau_noi.xong.wait(0.5)  # cho cau noi chuyen TEARDOWN toi camera; ket mang thi khong cho lau
        self.cau_noi.dong()
