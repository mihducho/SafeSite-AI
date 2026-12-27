"""Test cau noi dang nhap RTSP (src/checkpoint/cau_noi_rtsp.py) bang may chu RTSP gia phat hinh that.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_cau_noi_rtsp.py -v"""
import os
import socket
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from may_rtsp_gia import MAT_KHAU, MayRtspGia, doc_so, goi_hinh  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader, open_capture, parse_source  # noqa: E402
from src.checkpoint.cau_noi_rtsp import (KHONG_TOI, KIEU_LA, SAI_MAT_KHAU, CauNoiRtsp, can_cau_noi,  # noqa: E402
                                         chon_thu_thach, doc_thu_thach, tach_goi, tach_url, tra_loi)

CFG = {"url_open_timeout_s": 5, "url_read_timeout_s": 5, "rotate": 0, "first_frame_timeout_s": 10, "reconnect_delay_s": 0.3}
HINH = None


def setUpModule():
    global HINH
    HINH = goi_hinh()


def so_luong_cau_noi() -> int:
    return sum(t.name.startswith("cau-noi-rtsp") for t in threading.enumerate())


def cho(dieu_kien, giay=5.0) -> bool:
    het = time.monotonic() + giay
    while time.monotonic() < het:
        if dieu_kien():
            return True
        time.sleep(0.02)
    return dieu_kien()


class HamNhoTest(unittest.TestCase):
    def test_tach_url_mat_khau_ky_tu_la(self):
        may = tach_url("rtsp://admin:a@b/c#1@10.0.0.5:8554/cam?x=1")
        self.assertEqual(may, ("10.0.0.5", 8554, "admin", "a@b/c#1", "rtsp://10.0.0.5:8554/cam?x=1"))
        self.assertEqual(tach_url("rtsp://admin:a%40b@10.0.0.5/cam")[:4], ("10.0.0.5", 554, "admin", "a@b"))

    def test_url_sai_khong_lo_mat_khau(self):
        with self.assertRaises(CameraError) as e:
            open_capture(parse_source("rtsp://admin:BiMat@10.0.0.5:abc/cam"), CFG)
        self.assertNotIn("BiMat", str(e.exception))

    def test_chi_dung_cho_rtsp_co_dang_nhap(self):
        self.assertTrue(can_cau_noi("RTSP://a:b@1.2.3.4/x"))
        for u in ("rtsp://1.2.3.4/x", "http://a:b@1.2.3.4/x", "rtsps://a:b@1.2.3.4/x", "0", "a.mp4"):
            self.assertFalse(can_cau_noi(u), u)

    def test_vi_du_rfc(self):
        """Dap an co san trong RFC 2617 muc 3.5 (khong qop: tinh theo RFC 2069) va RFC 7616 muc 3.9.1."""
        t = {"kieu": "DIGEST", "realm": "testrealm@host.com", "nonce": "dcd98b7102dd2f0e8b11d0f600bfb0c093"}
        self.assertIn('response="670fd8c2df070c60b045671b8b24ff02"',
                      tra_loi(t, "Mufasa", "Circle Of Life", "GET", "/dir/index.html", 1))
        for kieu, dap in (("MD5", "8ca523f5e9506fed4657c9700eebdbec"),
                          ("SHA-256", "753927fa0e85d155564e2e272a28d1802ca10daf4496794697cf8db5856cb6c1")):
            t = {"kieu": "DIGEST", "realm": "http-auth@example.org", "algorithm": kieu, "qop": "auth, auth-int",
                 "nonce": "7ypf/xlj9XXwfDPEoM4URrv/xwf94BcCAzFZH4GiTo0v"}
            with mock.patch("secrets.token_hex", return_value="f2/wE4q74E6zIJEtWaHKaf5wv/H5QzzpXusqGemxURZJ"):
                self.assertIn(f'response="{dap}"', tra_loi(t, "Mufasa", "Circle of Life", "GET", "/dir/index.html", 1))

    def test_chon_kieu(self):
        dau = (b'RTSP/1.0 401 Unauthorized\r\nWWW-Authenticate: Basic realm="x"\r\nWWW-Authenticate: Digest realm="Login to A, B",'
               b'nonce="n1",algorithm="SHA-512"\r\nWWW-Authenticate: Digest realm="r",nonce="n2",algorithm="SHA-256"\r\n\r\n')
        ds = doc_thu_thach(dau)
        self.assertEqual(ds[1]["realm"], "Login to A, B")
        self.assertEqual(chon_thu_thach(ds)["nonce"], "n2")
        self.assertEqual(chon_thu_thach(ds[:1])["kieu"], "BASIC")
        self.assertIsNone(chon_thu_thach(ds[1:2]))

    def test_tach_goi_bi_cat_bat_ky_cho_nao(self):
        d = (b"RTSP/1.0 200 OK\r\nCSeq: 1\r\nContent-Length: 3\r\n\r\nabc" + b"$\x00\x00\x04\r\n\r\n" + b"$\x01\x00\x01z"
             + b"RTSP/1.0 401 X\r\nCSeq: 2\r\n\r\n")
        ca = tach_goi(d)
        self.assertEqual([la for la, _ in ca[0]], [True, False, True])
        for k in range(len(d) + 1):
            a, du = tach_goi(d[:k])
            b, du = tach_goi(du + d[k:])
            self.assertEqual((b"".join(x for _, x in a + b), du), (d, b""), k)


class DangNhapTest(unittest.TestCase):
    def doc_khung(self, may, so=5):
        cap = open_capture(parse_source(may.url()), CFG)
        try:
            for _ in range(so):
                ok, khung = cap.read()
                self.assertTrue(ok)
            self.assertEqual(khung.shape, (240, 320, 3))
            self.assertLess(doc_so(khung), 40)  # hinh that, doc duoc so thu tu
            return cap.cau_noi
        finally:
            cap.release()

    def kiem(self, kieu_dung, *a, **kw):
        with MayRtspGia(*a, hinh=HINH, **kw) as may:
            cn = self.doc_khung(may)
            self.assertTrue(cho(lambda: any(l == "TEARDOWN" for l, _, _ in may.nhat_ky)), "camera khong nhan TEARDOWN")
        self.assertIsNone(cn.ly_do)
        self.assertEqual({k for _, _, k in may.nhat_ky} - {"thieu"}, {kieu_dung})
        self.assertEqual([k for _, _, k in may.nhat_ky].count("thieu"), 1)  # hoi mot lan, cac yeu cau sau gui kem luon
        self.assertTrue(all(f":{may.cong}/cam/realmonitor" in u for _, u, _ in may.nhat_ky), may.nhat_ky)
        return may, cn

    def test_chi_sha256(self):
        self.kiem("SHA-256", ["SHA-256"])

    def test_chi_md5(self):
        self.kiem("MD5", ["MD5"])

    def test_md5_roi_sha256_nhu_imou(self):
        _, cn = self.kiem("MD5", ["MD5", "SHA-256"])
        self.assertEqual(cn.kieu, ["MD5", "SHA-256"])

    def test_sha256_co_qop(self):
        self.kiem("SHA-256", ["SHA-256"], qop=True)

    def test_basic(self):
        self.kiem("Basic", ["Basic"])

    def test_khong_co_content_base(self):
        self.kiem("SHA-256", ["SHA-256"], co_content_base=False)

    def test_nonce_het_han_giua_chung(self):
        with MayRtspGia(["SHA-256"], hinh=HINH, doi_nonce_sau=2) as may:
            self.assertIsNone(self.doc_khung(may).ly_do)
        self.assertEqual([k for _, _, k in may.nhat_ky].count("sai"), 1)

    def test_sai_mat_khau_chi_thu_mot_lan(self):
        with MayRtspGia(["MD5", "SHA-256"], hinh=HINH) as may:
            with self.assertRaises(CameraError) as e:
                open_capture(parse_source(may.url("SaiRoi")), CFG)
        self.assertEqual((e.exception.ly_do, e.exception.kieu), (SAI_MAT_KHAU, ["MD5", "SHA-256"]))
        self.assertNotIn("SaiRoi", str(e.exception))
        self.assertEqual([k for _, _, k in may.nhat_ky], ["thieu", "sai"])  # thu nhieu lan thi camera khoa

    def test_tu_choi_khong_kem_kieu_xac_thuc_van_la_sai_mat_khau(self):
        """Imou that: sai mat khau thi lan 401 thu hai khong con WWW-Authenticate."""
        with MayRtspGia(["MD5", "SHA-256"], hinh=HINH, tu_choi_khong_thach=True) as may:
            with self.assertRaises(CameraError) as e:
                open_capture(parse_source(may.url("SaiRoi")), CFG)
        self.assertEqual((e.exception.ly_do, e.exception.kieu), (SAI_MAT_KHAU, ["MD5", "SHA-256"]))

    def test_env_con_dau_ngoac_nhon(self):
        from src.checkpoint.nguon_rtsp import nguon_tu_env
        with mock.patch.dict(os.environ, GIAM_SAT_SOURCE="rtsp://admin:<BiMat>@10.0.0.5:554/cam"):
            with self.assertRaisesRegex(ValueError, "< >") as e:
                nguon_tu_env()
        self.assertNotIn("BiMat", str(e.exception))
        with mock.patch.dict(os.environ, GIAM_SAT_SOURCE="rtsp://admin:a<b>c@10.0.0.5:554/cam"):
            self.assertTrue(nguon_tu_env())

    def test_kieu_chua_ho_tro(self):
        with MayRtspGia(["SHA-512"], hinh=HINH) as may:
            with self.assertRaises(CameraError) as e:
                open_capture(parse_source(may.url()), CFG)
        self.assertEqual(e.exception.ly_do, KIEU_LA)

    def test_khong_toi_duoc(self):
        with socket.create_server(("127.0.0.1", 0)) as s:
            cong = s.getsockname()[1]
        with self.assertRaises(CameraError) as e:
            open_capture(parse_source(f"rtsp://admin:BiMat@127.0.0.1:{cong}/x"), CFG)
        self.assertEqual(e.exception.ly_do, KHONG_TOI)
        self.assertNotIn("BiMat", str(e.exception))


class AnToanTest(unittest.TestCase):
    def test_chi_nghe_may_minh_va_chi_mot_ket_noi_dung_ma(self):
        with MayRtspGia(["SHA-256"], hinh=HINH) as may:
            cn = CauNoiRtsp(may.url())
            try:
                self.assertEqual(cn._nghe.getsockname()[0], "127.0.0.1")
                self.assertTrue(cn.url.startswith("rtsp://127.0.0.1:"))
                for lo in (MAT_KHAU, "admin", "realmonitor", str(may.cong)):
                    self.assertNotIn(lo, cn.url)
                    self.assertNotIn(lo, repr(cn))
                dia_chi = ("127.0.0.1", int(cn.url.split(":")[2].split("/")[0]))
                with socket.create_connection(dia_chi, 3) as la:  # chuong trinh khac, khong biet ma
                    la.settimeout(3)
                    la.sendall(b"OPTIONS rtsp://127.0.0.1/ RTSP/1.0\r\nCSeq: 1\r\n\r\n")
                    try:
                        self.assertEqual(la.recv(100), b"")
                    except ConnectionError:
                        pass
                self.assertEqual(may.nhat_ky, [])
                with socket.create_connection(dia_chi, 3) as minh:
                    minh.settimeout(3)
                    minh.sendall(f"OPTIONS {cn.url} RTSP/1.0\r\nCSeq: 1\r\n\r\n".encode())
                    self.assertIn(b"200 OK", minh.recv(1000))
                    with self.assertRaises(OSError):  # dang xem: khong ai noi them duoc, ke ca biet ma
                        socket.create_connection(dia_chi, 1)
            finally:
                cn.dong()

    def test_khong_lo_mat_khau_ra_man_hinh_ke_ca_log_ffmpeg(self):
        """xem_thu / quay deu qua open_capture: chay that trong tien trinh rieng, bat het log cua OpenCV va FFmpeg."""
        ma = ("import os, sys; sys.path.insert(0, '.')\n"
              "from src.checkpoint.camera import *\n"
              "for u in (os.environ['U1'], os.environ['U2']):\n"
              "    try:\n"
              "        c = open_capture(parse_source(u), {}); print('mo', c.read()[0], c, c.cau_noi); c.release()\n"
              "    except CameraError as e: print('loi', e, repr(e))\n")
        with MayRtspGia(["MD5", "SHA-256"], hinh=HINH) as may:
            env = dict(os.environ, U1=may.url(), U2=may.url("SaiBiMat"), OPENCV_LOG_LEVEL="DEBUG", OPENCV_FFMPEG_DEBUG="1",
                       OPENCV_FFMPEG_LOGLEVEL="56", PYTHONIOENCODING="utf-8")
            r = subprocess.run([sys.executable, "-c", ma], env=env, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60)
        ra = r.stdout + r.stderr
        self.assertIn("mo True", ra)
        self.assertIn("tu choi", ra)
        for lo in ("BiMat", "Mat@Khau", "Authorization", "response="):
            self.assertNotIn(lo, ra)


class NoiLaiTest(unittest.TestCase):
    def test_camera_mat_roi_co_lai(self):
        """Camera tat 1,5 giay roi bat: CameraReader tu noi lai; nguon hinh khac (cong) khong bi anh huong; khong ro ri luong."""
        truoc = so_luong_cau_noi()
        with MayRtspGia(["MD5", "SHA-256"], hinh=HINH) as may, MayRtspGia([], hinh=HINH) as cong:
            url_cong = f"rtsp://127.0.0.1:{cong.cong}/cong"  # khong mat khau: khong qua cau noi
            with CameraReader(may.url(), CFG) as gs, CameraReader(url_cong, CFG) as doc_cong:
                self.assertIsNotNone(gs.wait_new(gs.latest_id, 3))
                may.tat()
                self.assertTrue(cho(lambda: gs.read_errors > 0))
                cu = doc_cong.latest_id
                time.sleep(1.5)
                self.assertGreater(doc_cong.latest_id - cu, 15)  # 20 khung/giay trong 1,5 giay
                self.assertEqual(doc_cong.read_errors, 0)
                may.bat_lai()
                moc = gs.latest_id
                self.assertIsNotNone(gs.wait_new(moc, 10), "khong tu noi lai")
                self.assertLessEqual(so_luong_cau_noi() - truoc, 2)
        self.assertTrue(cho(lambda: so_luong_cau_noi() <= truoc), "con luong cau noi sau khi dong")


class ThuRtspTest(unittest.TestCase):
    def chay(self, may, mat_khau) -> tuple[int, str]:
        env = dict(os.environ, MK_THU=mat_khau, PYTHONIOENCODING="utf-8", OPENCV_LOG_LEVEL="DEBUG", OPENCV_FFMPEG_DEBUG="1")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "thu_rtsp.py"), "--ip", "127.0.0.1", "--port", str(may.cong),
                            "--khong-hien", "1", "--mat-khau-env", "MK_THU"], env=env, cwd=self.tam.name, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertNotIn(mat_khau, r.stdout + r.stderr)
        return r.returncode, r.stdout + r.stderr

    def setUp(self):
        import tempfile
        self.tam = tempfile.TemporaryDirectory()  # script ghi anh_rtsp/ vao thu muc dang dung
        self.addCleanup(self.tam.cleanup)

    def test_camera_doi_sha256_lay_duoc_hinh(self):
        with MayRtspGia(["SHA-256"], hinh=HINH) as may:
            ma, ra = self.chay(may, MAT_KHAU)
        self.assertEqual(ma, 0, ra)
        self.assertIn("lấy hình OK", ra)

    def test_bao_dung_nguyen_nhan(self):
        with MayRtspGia(["SHA-512"], hinh=HINH) as may:
            ma, ra = self.chay(may, MAT_KHAU)
        self.assertEqual(ma, 1)
        self.assertIn("SHA-512", ra)
        self.assertNotIn("sai mật khẩu", ra.lower())
        with MayRtspGia(["MD5", "SHA-256"], hinh=HINH) as may:
            ma, ra = self.chay(may, "KhongDungDau")
        self.assertEqual(ma, 1)
        self.assertIn("đã gửi mật khẩu", ra)
        self.assertIn("MD5, SHA-256", ra)


if __name__ == "__main__":
    unittest.main()
