"""Test quay ca buoi (QB1-QB11, Y10): khong can camera that, khong mo cua so, cau hoi tra loi bang ham nhap gia.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_quay_buoi.py -v"""
import contextlib
import io
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import may_rtsp_gia  # noqa: E402
from scripts import quay_buoi  # noqa: E402
from src.checkpoint.camera import CameraError  # noqa: E402
from src.checkpoint.ghi_video import LoiGhiVideo, MayGhi, tep_tiep_theo  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url  # noqa: E402
from src.evaluation.buoi_quay import (COT, LoiKichBan, LoiNhatKy, canh_xong, chuan_nguoi, doc_kich_ban, doc_nhat_ky,  # noqa: E402
                                      them_dong)

KICH_BAN = ROOT / "configs" / "kich_ban_quay.yaml"
THU_TU = ["du_do", "thao_mu", "thao_ao", "quay_lung", "dong_nguoi", "de_nham", "trong"]
MAU = np.dstack([np.tile(np.linspace(40, 200, 320, dtype=np.uint8), (240, 1))] * 3)  # nen chuyen mau, khong co chu


class CamGia:
    """Nguon gia 20 khung/giay. het_sau: doc loi sau bay nhieu giay ke tu lan mo."""

    def __init__(self, het_sau=None):
        self.het = time.monotonic() + het_sau if het_sau else None

    def read(self):
        time.sleep(0.05)
        return (False, None) if self.het and time.monotonic() > self.het else (True, MAU.copy())

    def get(self, _):
        return 20.0

    def release(self):
        pass


class CuaSoGia(quay_buoi.CuaSo):
    """Ve that (de bat loi ve len khung duoc ghi) nhung khong mo cua so. q_sau: bam q sau bay nhieu giay quay."""

    def __init__(self, q_sau=None):
        super().__init__("gia")
        self.q_sau, self.t0, self.da_ve = q_sau, None, 0

    def mo(self):
        self.t0 = None

    def dong(self):
        return True

    def hien(self, khung, so_to, tieu_de, nhac, dang_quay):
        self.ve(khung, so_to, tieu_de, nhac, dang_quay)
        self.da_ve += 1
        time.sleep(0.02)
        if dang_quay:
            self.t0 = self.t0 or time.monotonic()
            if self.q_sau and time.monotonic() - self.t0 > self.q_sau:
                return "q"
        return ""


def dong(ten, hong="khong", **kw) -> dict:
    m = re.fullmatch(r"(den_du|cuaso|den_yeu)_(.+)_\d+\.mp4", ten)
    return dict(dict(ten_tep=ten, anh_sang=m[1], canh=m[2], nguoi="P2", gio_bat_dau="2026-12-28 09:32:10", thoi_luong_giay="60.00",
                     so_khung="1200", khung_moi_giay="20.00", dung_luong_mb="30.00", hong=hong, ghi_chu=""), **kw)


class CoThuMuc(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.goc = Path(t.name)
        self.lab = self.goc / "data" / "lab_video"
        self.nhat_ky = self.lab / "nhat_ky_buoi_A.csv"
        self.kb = self.goc / "kb.yaml"  # nhu that, chi mo lai buoi va rut ngan thoi luong
        chu = re.sub(r"  dong: true.*\n", "", KICH_BAN.read_text(encoding="utf-8"))  # buoi that da dong 28/12/2026
        self.kb.write_text(re.sub(r"giay: \d+", "giay: 1.5", chu), encoding="utf-8")
        for ten, gt in (("DEM_NGUOC", ()), ("DO_GIAY", 1.0), ("bip", lambda *a: None)):
            p = mock.patch.object(quay_buoi, ten, gt)
            p.start()
            self.addCleanup(p.stop)

    def chay(self, *tham_so, tra_loi=(), cua_so=None, mo=None, kich_ban=None):
        """tra_loi: {mau trong cau hoi: tra loi} theo thu tu; khong khop mau nao -> Enter. Het canh dau thi q."""
        self.da_hoi, con, so_the = [], list(tra_loi), 0

        def nhap(cau):
            nonlocal so_the
            self.da_hoi.append(cau)
            if con and con[0][0] in cau:
                return con.pop(0)[1]
            if cau.startswith("[Enter] quay"):
                so_the += 1
                return "" if so_the == 1 else "q"
            return ""
        ra = io.StringIO()
        with contextlib.redirect_stdout(ra), contextlib.redirect_stderr(ra):
            ma = quay_buoi.main(["--nguon", "0", *tham_so], nhap, cua_so or CuaSoGia(), self.goc, kich_ban or self.kb,
                                mo or (lambda src: CamGia()))
        self.ra = ra.getvalue()
        return ma


class KichBanTest(CoThuMuc):
    def test_qb1_kich_ban_that(self):
        kb = doc_kich_ban(KICH_BAN, "buoi_A", self.goc)
        self.assertEqual([c.khoa for c in kb.canh], [(a, c) for a in ("den_du", "cuaso", "den_yeu") for c in THU_TU])
        self.assertEqual([c.so for c in kb.canh], list(range(1, 22)))
        self.assertEqual({c.ma: c.giay for c in kb.canh}, {**dict.fromkeys(THU_TU, 60), "trong": 30})
        tat_ca = "P1,P2,P3,P4,P5"
        self.assertEqual([c.nguoi for c in kb.canh],
                         ["P2,P3", "P3,P4", "P4,P5", "P2,P5", tat_ca, "P2,P3,P4", "",
                          "P4,P5", "P5,P2", "P2,P3", "P3,P4", tat_ca, "P3,P4,P5", "",
                          "P3,P4", "P2,P5", "P5,P3", "P4,P2", tat_ca, "P5,P2,P3", ""])
        self.assertEqual(kb.nhat_ky, self.goc / "data/lab_video/nhat_ky_buoi_A.csv")

    def test_qb2_kich_ban_sai_chi_dung_dong(self):
        goc = KICH_BAN.read_text(encoding="utf-8")

        def so_dong(chu):
            return goc[:goc.index(chu)].count("\n") + 1
        for cu, moi, dong_sai, mau in (
                ("    - ma: thao_mu\n", "    - ma: tháo_mu\n", so_dong("- ma: thao_mu"), "không dấu"),
                ("    - ma: thao_mu\n", "    - ma: Thao_mu\n", so_dong("- ma: thao_mu"), "chữ thường"),
                ("    - ma: thao_mu\n", "    - ma: du_do\n", so_dong("- ma: thao_mu"), "trùng"),
                ("    - ma: thao_mu\n", "    - ma: canh_la\n", so_dong("- ma: thao_mu"), "quy ước"),
                ("      giay: 30\n", "      giay: -30\n", so_dong("giay: 30"), "số dương"),
                ("      giay: 30\n", "      giay: lau\n", so_dong("giay: 30"), "số dương"),
                ("      giay: 30\n", "", so_dong("- ma: trong"), "thiếu khoá 'giay'"),
                ("  thu_muc: data/lab_video/buoi_A\n", "", 1, "thiếu khoá 'thu_muc'"),
                ('thao_mu: "P5,P2"', 'thao_mu: "Lan"', so_dong("    cuaso:   {"), "P1 đến P9"),
                ('thao_mu: "P5,P2", ', "", so_dong("    cuaso:   {"), "thiếu khoá 'thao_mu'"),
                ('  ten: "Buổi A', '  ten: "x"\n  ten: "Buổi A', 3, "trùng"),
                ("  canh:  ", "  canh  ", None, "sai cú pháp")):
            self.assertEqual(goc.count(cu), 1, cu)
            self.kb.write_text(goc.replace(cu, moi), encoding="utf-8")
            with self.subTest(moi=moi), self.assertRaises(LoiKichBan) as e:
                doc_kich_ban(self.kb, "buoi_A", self.goc)
            self.assertRegex(str(e.exception), mau)
            self.assertIn(f"dòng {dong_sai}:" if dong_sai else "dòng ", str(e.exception))
        self.kb.write_text(goc.replace("giay: 30", "giay: 0"), encoding="utf-8")
        self.assertEqual(self.chay(), 1)
        self.assertIn("Lỗi: kb.yaml, dòng", self.ra)

    def test_chi_nhan_ma_nguoi(self):
        self.assertEqual([chuan_nguoi(s) for s in ("p4 p5", "P4,P4;P1", "", "Lan", "P10", "P4,Nam")], ["P4,P5", "P4,P1", "", None, None, None])


class NhatKyTest(CoThuMuc):
    def test_qb3_dat_ten_khong_ghi_de(self):
        self.lab.mkdir(parents=True)
        self.assertEqual(tep_tiep_theo(self.lab, "den_du", "du_do").name, "den_du_du_do_01.mp4")
        (self.lab / "den_du_du_do_01.mp4").touch()
        self.assertEqual(tep_tiep_theo(self.lab, "den_du", "du_do").name, "den_du_du_do_02.mp4")
        self.assertEqual(tep_tiep_theo(self.lab, "cuaso", "du_do", ["cuaso_du_do_01.mp4", "den_du_du_do_09.mp4"]).name, "cuaso_du_do_02.mp4")
        with self.assertRaises(LoiGhiVideo):
            MayGhi(self.lab / "den_du_du_do_01.mp4", 20)

    def test_qb5_hang_doi_con_lai(self):
        for c in ("du_do", "thao_mu", "thao_ao", "dong_nguoi", "de_nham"):
            them_dong(self.nhat_ky, dong(f"den_du_{c}_01.mp4"))
        them_dong(self.nhat_ky, dong("den_du_quay_lung_01.mp4", "co"))
        hang = []
        goc = quay_buoi.BuoiQuay.the_canh
        with mock.patch.object(quay_buoi.BuoiQuay, "the_canh", lambda s, c, t: (hang.extend(s.hang), goc(s, c, t))[1]):
            self.assertEqual(self.chay(tra_loi=[("[Enter] quay", "q")]), 0)
        con = [k for a in ("den_du", "cuaso", "den_yeu") for k in ((a, c) for c in THU_TU)]
        con = [k for k in con if k not in {("den_du", c) for c in ("du_do", "thao_mu", "thao_ao", "dong_nguoi", "de_nham")}]
        self.assertEqual([c.khoa for c in hang], con)
        self.assertEqual((len(con), con[0]), (16, ("den_du", "quay_lung")))
        self.assertIn("Đã xong 5/21, còn 16 cảnh.", self.ra)
        self.assertIn("den_du_quay_lung_02.mp4", self.ra)
        self.assertIn("hỏng chưa quay bù", (self.lab / "tong_ket_buoi_A.txt").read_text(encoding="utf-8"))

    def test_qb10_nhat_ky_tieng_viet_va_dong_cut(self):
        ghi_chu = 'Ánh sáng ngược, "B" quên áo; đổi ghế, ỡ ự ẵ'
        them_dong(self.nhat_ky, dong("den_du_du_do_01.mp4", ghi_chu=ghi_chu))
        with open(self.nhat_ky, "ab") as f:  # tat may giua luc ghi
            f.write(b"den_du_thao_mu_01.mp4,den_du,tha")
        them_dong(self.nhat_ky, dong("den_du_trong_01.mp4", ghi_chu="ổn"))
        tho = self.nhat_ky.read_bytes()
        self.assertEqual((tho[:3], tho.count(b"\xef\xbb\xbf")), (b"\xef\xbb\xbf", 1))
        self.assertEqual(self.nhat_ky.read_text(encoding="utf-8-sig").splitlines()[0], ",".join(COT))
        ds = doc_nhat_ky(self.nhat_ky)
        self.assertEqual([(r["ten_tep"], r["ghi_chu"]) for r in ds], [("den_du_du_do_01.mp4", ghi_chu), ("den_du_trong_01.mp4", "ổn")])

    def test_dong_sau_danh_dau_hong_va_nhat_ky_sai_cot(self):
        ds = [dong("den_du_du_do_01.mp4"), dong("den_du_du_do_01.mp4", "co")]
        self.assertEqual(canh_xong(ds), set())
        self.assertEqual(canh_xong([*ds, dong("den_du_du_do_02.mp4")]), {("den_du", "du_do")})
        self.lab.mkdir(parents=True)
        self.nhat_ky.write_text("ten_tep;hong\r\na;co\r\n", encoding="utf-8-sig")
        with self.assertRaises(LoiNhatKy):
            doc_nhat_ky(self.nhat_ky)

    def test_nhat_ky_dang_mo_trong_excel(self):
        them_dong(self.nhat_ky, dong("den_du_thao_mu_01.mp4"))
        that, lan = quay_buoi.them_dong, []

        def khoa(*a):
            lan.append(1)
            if len(lan) == 1:
                raise PermissionError
            return that(*a)
        with mock.patch.object(quay_buoi, "them_dong", khoa):
            self.chay()
        self.assertTrue(any("Đóng nó lại" in c for c in self.da_hoi))
        self.assertEqual(len(doc_nhat_ky(self.nhat_ky)), 2)


class QuayTest(CoThuMuc):
    def mot_dong(self) -> dict:
        ds = doc_nhat_ky(self.nhat_ky)
        self.assertEqual(len(ds), 1, self.ra)
        return ds[0]

    def test_qb4_qb9_toan_enter(self):
        self.assertEqual(self.chay(), 0, )
        r = self.mot_dong()
        self.assertEqual((r["ten_tep"], r["nguoi"], r["hong"], r["ghi_chu"]), ("den_du_du_do_01.mp4", "P2,P3", "khong", ""), self.ra)
        self.assertRegex(r["gio_bat_dau"], r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$")
        self.assertAlmostEqual(float(r["thoi_luong_giay"]), 1.5, delta=0.15)
        self.assertIn("ĐỔI ÁNH SÁNG: ĐÈN ĐỦ", self.ra)
        self.assertIn("Cảnh 2/21", self.ra)  # tu sang canh sau
        self.assertTrue((self.lab / "thong_tin_buoi_A.json").is_file())
        # QB9: khung dau (va giua) cua tep giong nguon, khong co chu ve len
        cap = cv2.VideoCapture(str(self.lab / "buoi_A" / r["ten_tep"]))
        self.assertEqual(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), int(r["so_khung"]))
        for _ in range(10):
            ok, khung = cap.read()
            self.assertTrue(ok)
            self.assertLess(cv2.blur(cv2.absdiff(khung, MAU), (9, 9)).max(), 12)
        cap.release()
        ve = CuaSoGia.ve(MAU, "12", "DANG QUAY", "nhac", True)  # doi chung: phep so nay bat duoc chu
        self.assertGreater(cv2.blur(cv2.absdiff(ve, MAU), (9, 9)).max(), 50)

    def test_qb6_mat_hinh_giua_chung_roi_noi_lai(self):
        mo_luc = []

        def mo(src):
            mo_luc.append(time.monotonic())
            if len(mo_luc) == 1:
                return CamGia(het_sau=3.2)
            if time.monotonic() - mo_luc[0] < 8:
                raise CameraError("mat mang")
            return CamGia()
        self.kb.write_text(self.kb.read_text(encoding="utf-8").replace("giay: 1.5", "giay: 30"), encoding="utf-8")
        self.assertEqual(self.chay(mo=mo), 0)
        r = self.mot_dong()
        self.assertEqual((r["hong"], r["ghi_chu"], r["nguoi"]), ("co", "mất kết nối", "P2,P3"))
        self.assertGreater(int(r["so_khung"]), 5)
        self.assertTrue((self.lab / "buoi_A" / r["ten_tep"]).is_file())
        self.assertIn("den_du_du_do_02.mp4", self.ra)  # Enter = quay lai ngay, so moi
        self.assertLess(mo_luc[-1] - mo_luc[0], 15)

    def test_qb7_dung_som(self):
        self.assertEqual(self.chay(cua_so=CuaSoGia(q_sau=0.6), tra_loi=[("Đổi", "")]), 0)
        r = self.mot_dong()
        self.assertEqual((r["hong"], r["ghi_chu"]), ("co", "dừng giữa chừng"))
        self.assertTrue((self.lab / "buoi_A" / r["ten_tep"]).is_file())

    def test_ctrl_c_khi_dang_quay_van_giu_tep_va_ghi_nhat_ky(self):
        class CtrlC(CuaSoGia):
            def hien(self, *a):
                if super().hien(*a) == "q":
                    raise KeyboardInterrupt
                return ""
        self.assertEqual(self.chay(cua_so=CtrlC(q_sau=0.6)), 0)
        r = self.mot_dong()
        self.assertEqual((r["hong"], r["ghi_chu"]), ("co", "dừng giữa chừng"))
        self.assertGreater(int(r["so_khung"]), 3)

    def test_qb8_khong_lo_mat_khau_va_so_sn(self):
        sn, mk = "5602TESTSN38244", may_rtsp_gia.MAT_KHAU
        with mock.patch.object(may_rtsp_gia, "NGUOI", sn), may_rtsp_gia.MayRtspGia(["MD5", "SHA-256"]) as may, \
                mock.patch.dict(os.environ, GIAM_SAT_SOURCE=may.url()):
            nhap = [("Ghi chú bố trí", f"dan {may.url()}"), ("Ghi chú", f"lo {mk} va {sn}")]
            ma = self.chay_env(nhap)
        self.assertEqual(ma, 0, self.ra)
        self.assertIn("rtsp://560***:****@127.0.0.1", self.ra)
        tep = [p for p in self.lab.rglob("*") if p.suffix in (".csv", ".json", ".txt")]
        self.assertEqual(len(tep), 3)
        for chu in (self.ra, *(p.read_text(encoding="utf-8-sig") for p in tep)):
            for lo in (sn, mk, "BiMat", "realmonitor"):
                self.assertNotIn(lo, chu)
        self.assertEqual(self.mot_dong()["ghi_chu"], "lo **** va ****")
        self.assertEqual(an_url(f"rtsp://{sn}:x@1.2.3.4/a"), "rtsp://560***:****@1.2.3.4/...")
        self.assertNotIn("a@b", an_trong_chuoi("sai a@b", "rtsp://admin:a%40b@1.2.3.4/x"))

    def chay_env(self, tra_loi):
        from src.checkpoint.camera import open_capture
        that = quay_buoi.main
        with mock.patch.object(quay_buoi, "main", lambda ds, *a: that(ds[2:], *a)):  # bo --nguon 0: doc GIAM_SAT_SOURCE
            return self.chay(tra_loi=tra_loi, mo=lambda src: open_capture(src, {}))

    def test_qb11_quay_thu(self):
        self.assertEqual(self.chay("--thu", "1.5"), 0)
        self.assertEqual(len(list((self.lab / "thu").glob("thu_*.mp4"))), 1)
        self.assertEqual([p.name for p in self.lab.iterdir()], ["thu"])
        self.assertIn("Mở lại tệp: được", self.ra)
        self.assertIn("cả buổi", self.ra)

    def test_phim_b_l_va_hong(self):
        """b dua xuong cuoi; quay xong danh hong + de cuoi buoi; l danh dau ban truoc hong bang dong moi."""
        self.assertEqual(self.chay(tra_loi=[
            ("[Enter] quay", "b"),        # canh 1: bo qua
            ("[Enter] quay", ""), ("Người", "Lan"), ("Người", "p2"), ("Tốt hay", "h"), ("Quay lại ngay", "n"),  # canh 2: hong
            ("[Enter] quay", ""), ("Ghi chú", "ổn"),  # canh 3: tot
            ("[Enter] quay", "l"), ("Đánh dấu bản trước", ""),  # canh 4 -> ve canh 3
            ("[Enter] quay", "q")]), 0)
        ds = [(r["ten_tep"], r["nguoi"], r["hong"]) for r in doc_nhat_ky(self.nhat_ky)]
        self.assertEqual(ds, [("den_du_thao_mu_01.mp4", "P2", "co"), ("den_du_thao_ao_01.mp4", "P4,P5", "khong"),
                              ("den_du_thao_ao_01.mp4", "P4,P5", "co")], self.ra)
        self.assertIn("den_du_thao_ao_02.mp4", self.ra)
        tk = (self.lab / "tong_ket_buoi_A.txt").read_text(encoding="utf-8")
        self.assertRegex(tk, r"du_do +bỏ qua +chưa quay")

    def test_tep_ngan_hon_kich_ban_thi_mac_dinh_hong(self):
        from src.checkpoint.ghi_video import kiem_tra_tep
        self.assertEqual(self.chay("--thu", "1.5"), 0)
        tep = next((self.lab / "thu").glob("*.mp4"))
        self.assertIn("lệch quá 10%", kiem_tra_tep(tep, 60).loi)
        kt = kiem_tra_tep(tep, 60)
        with mock.patch.object(quay_buoi, "kiem_tra_tep", lambda *a: kt):
            self.chay()
        self.assertEqual(self.mot_dong()["hong"], "co")
        self.assertTrue(any("Enter = hỏng" in c for c in self.da_hoi))

    def test_loi_khi_khong_co_camera(self):
        def mo(src):
            raise CameraError("x")
        self.assertEqual(self.chay(mo=mo), 1)
        self.assertIn("tim_camera_rtsp.py", self.ra)
        self.assertEqual(self.chay("--chi-anh-sang", "toi"), 1)
        self.assertIn("den_du, cuaso, den_yeu", self.ra)


class BuoiDaDongTest(CoThuMuc):
    def test_y10_buoi_da_dong_tu_choi_khong_tao_tep(self):
        def khong_mo(src):
            raise AssertionError("buổi đã đóng mà vẫn mở camera")
        truoc = sorted(self.goc.rglob("*"))
        for tham_so in ((), ("--thu", "2")):
            self.assertEqual(self.chay(*tham_so, kich_ban=KICH_BAN, mo=khong_mo), 1)
            self.assertIn("buoi_A đã đóng, không quay thêm", self.ra)
        self.assertEqual(sorted(self.goc.rglob("*")), truoc)

    def test_dong_chi_nhan_true_false(self):
        chu = KICH_BAN.read_text(encoding="utf-8")
        self.assertTrue(doc_kich_ban(KICH_BAN, "buoi_A", self.goc).dong)
        self.assertFalse(doc_kich_ban(self.kb, "buoi_A", self.goc).dong)
        self.kb.write_text(chu.replace("dong: true", "dong: roi"), encoding="utf-8")
        with self.assertRaisesRegex(LoiKichBan, r"dòng 6: 'dong' .* chỉ nhận true hoặc false"):
            doc_kich_ban(self.kb, "buoi_A", self.goc)


if __name__ == "__main__":
    unittest.main()
