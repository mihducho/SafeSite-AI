"""Test DA5a buoc 4 (docs/GIAM_SAT_PHONG_LAB.md): su kien thieu bao ho, anh va clip minh chung. Du lieu gia, khong can camera,
trong so mo hinh hay CSDL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_su_kien_giam_sat.py"""
import csv
import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_danh_tinh import GS, VEC, A, B, DanhTinhCase, tam_mat  # noqa: E402
from test_danh_tinh import ScriptTest as ScriptGoc  # noqa: E402
from test_giam_sat import AO, CAO, CHUA_RO, DU, MU, RONG, THIEU, cai_dat, nguoi  # noqa: E402

from src.face.analyze import head_box  # noqa: E402
from src.face.face_detector import Faces  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.danh_tinh import GAN, MAT_DAU, MAU_THUAN, NGHI_NGO, TRUNG, DoiDanhTinh  # noqa: E402
from src.giam_sat.nghi_ngo import NghiNgo  # noqa: E402
from src.giam_sat.quy_trinh import KetQua  # noqa: E402
from src.giam_sat.su_kien import (CAP_NHAT, CHUA_RO_DO, DOI_DANH_TINH, DONG, DU_DO, DUNG, GIOI_HAN, GOP, LAP, MO, NOI_LAI,  # noqa: E402
                                  QuanLySuKien)
from src.giam_sat.su_kien import MAT_DAU as DONG_MAT_DAU  # noqa: E402

SK = {**GS, "xac_nhan_thieu_giay": 3.0, "dong_sau_giay": 10.0, "chong_lap_phut": 5, "gioi_han_chua_ro_moi_phut": 5,
      "clip_truoc_giay": 5, "clip_sau_giay": 5, "bo_dem_mb": 32}


def tt(mu=DU, ao=DU) -> dict:
    return {MU: mu, AO: ao}


THIEU_MU, THIEU_AO, DU_CA, KHONG_RO = tt(THIEU), tt(ao=THIEU), tt(), tt(CHUA_RO, CHUA_RO)


class SuKienCase(unittest.TestCase):
    def setUp(self):
        self.dung()

    def dung(self, **gs):
        self.ql, self.i, self.ten, self.doi = QuanLySuKien(cai_dat(**{**SK, **gs})), 0, {}, []

    @property
    def giay(self) -> float:
        return self.i / 5

    def khung(self, trang_thai: dict, doi=(), nghi=(), xoa=()):
        """doi [(ma, ten, ly do)]."""
        r = KetQua(None, trang_thai, [], {}, [DoiDanhTinh(self.giay, m, t, l, 0.6 if t else None) for m, t, l in doi],
                   NghiNgo(frozenset(nghi), frozenset(xoa)))
        self.doi += self.ql.cap_nhat(r, self.giay)
        self.i += 1

    def chay(self, giay: float, trang_thai: dict, **kw):
        for _ in range(round(giay * 5)):
            self.khung(trang_thai, **kw)

    def gan(self, ma: int, ten: str, trang_thai: dict):
        self.khung(trang_thai, doi=[(ma, ten, GAN)])

    def loai(self) -> list:
        return [d.loai for d in self.doi]

    def con(self) -> list:
        """Su kien con lai: da mo, khong bi gop."""
        gop = {d.su_kien.so for d in self.doi if d.loai == GOP}
        return [d.su_kien for d in self.doi if d.loai == MO and d.su_kien.so not in gop]

    def mot(self):
        ds = self.con()
        self.assertEqual(len(ds), 1, self.loai())
        return ds[0]


class MoDongTest(SuKienCase):
    def test_du_do_khong_su_kien(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(30, {1: DU_CA})
        self.assertEqual(self.doi, [])

    def test_thieu_2_2_giay_khong_su_kien(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(2.4, {1: THIEU_AO})
        self.chay(5, {1: DU_CA})
        self.chay(2.4, {1: THIEU_AO})
        self.chay(1, {1: KHONG_RO})  # chua ro cung huy dem
        self.chay(2.4, {1: THIEU_AO})
        self.assertEqual(self.doi, [])

    def test_thieu_du_lau_dung_1_su_kien(self):
        self.gan(1, "CN_A", {1: DU_CA})
        bd = self.giay
        self.chay(60, {1: THIEU_MU})
        e = self.mot()
        self.assertEqual(self.loai(), [MO])
        self.assertAlmostEqual(e.bat_dau, bd)
        self.assertAlmostEqual(e.xac_nhan, bd + 3)
        d = e.du_lieu()
        self.assertEqual((d["loai"], d["trang_thai"], d["danh_tinh"], d["ma_cong_nhan"], d["nguoi_ai_doan"], d["mon_thieu"], d["diem"]),
                         ("thieu_bao_ho", "cho_xac_minh", "da_xac_dinh", "CN_A", "CN_A", [MU], 0.6))
        self.assertIsNone(d["ket_thuc_giay"])

    def test_bien_mat_lau_khong_tinh_la_lien_tuc(self):
        self.chay(2, {1: THIEU_MU})
        self.chay(2, {})
        self.chay(2, {1: THIEU_MU})
        self.assertEqual(self.doi, [])

    def test_doi_lai_dong_dung_luc_roi_thao_lan_hai_khong_them(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(10, {1: THIEU_MU})
        luc = self.giay
        self.chay(20, {1: DU_CA})
        e = self.mot()
        self.assertAlmostEqual(e.ket_thuc, luc)
        self.assertEqual(e.ly_do_dong, DU_DO)
        self.chay(30, {1: THIEU_MU})
        self.assertEqual(self.loai(), [MO, DONG, LAP])  # bao 1 lan, su kien cu khong bi sua thoi gian
        self.assertAlmostEqual(e.ket_thuc, luc)
        self.assertEqual(len(e.lap_lai), 1)

    def test_thao_lai_sau_chong_lap_phut_thi_su_kien_moi(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.chay(301, {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.assertEqual(len(self.con()), 2)

    def test_mon_khac_trong_5_phut_la_su_kien_moi(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.chay(5, {1: DU_CA})
        self.chay(5, {1: THIEU_AO})
        self.assertEqual([list(e.mon) for e in self.con()], [[MU], [AO]])

    def test_hai_mon_mot_su_kien(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.chay(2.4, {1: tt(THIEU, THIEU)})
        self.assertEqual(list(self.mot().mon), [MU])  # mon thu hai cung phai du 3 giay
        self.chay(3, {1: tt(THIEU, THIEU)})
        self.assertEqual(list(self.mot().mon), [MU, AO])
        self.chay(1, {1: THIEU_AO})
        self.assertTrue(self.mot().dang_mo)  # con thieu ao
        luc = self.giay
        self.chay(1, {1: DU_CA})
        self.assertAlmostEqual(self.mot().ket_thuc, luc)

    def test_mat_dau_va_chua_ro_dong_sau_10_giay_ket_thuc_la_lan_cuoi_thay_thieu(self):
        for con_lai, ly_do in (({}, DONG_MAT_DAU), ({1: KHONG_RO}, CHUA_RO_DO)):
            self.dung()
            self.gan(1, "CN_A", {1: DU_CA})
            self.chay(5, {1: THIEU_MU})
            cuoi = self.giay - 0.2
            self.chay(10, con_lai)
            self.assertTrue(self.mot().dang_mo)
            self.chay(0.4, con_lai)
            e = self.mot()
            self.assertAlmostEqual(e.ket_thuc, cuoi)
            self.assertEqual(e.ly_do_dong, ly_do)

    def test_gian_doan_lau_thi_noi_lai_su_kien_cu(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.chay(15, {1: KHONG_RO})
        self.chay(5, {1: THIEU_MU})
        e = self.mot()
        self.assertEqual(self.loai(), [MO, DONG, NOI_LAI])
        self.assertTrue(e.dang_mo)
        self.assertEqual(e.so_lan_noi_lai, 1)

    def test_het_video_dong_not(self):
        self.chay(5, {1: THIEU_MU})
        self.doi += self.ql.ket_thuc(self.giay)
        e = self.mot()
        self.assertEqual(e.ly_do_dong, DUNG)
        self.assertAlmostEqual(e.ket_thuc, self.giay - 0.2)


class DanhTinhSuKienTest(SuKienCase):
    def test_chua_co_ten_roi_co_ten(self):
        self.chay(5, {1: THIEU_MU})
        e = self.mot()
        self.assertEqual(e.du_lieu()["danh_tinh"], "chua_ro")
        self.assertIsNone(e.nguoi_ai_doan)
        self.gan(1, "CN_A", {1: THIEU_MU})
        self.assertEqual((e.ma_cong_nhan, e.nguoi_ai_doan), ("CN_A", "CN_A"))
        self.assertEqual(self.loai(), [MO, CAP_NHAT])

    def test_mau_thuan_va_trung_ve_chua_ro(self):
        for ly_do in (MAU_THUAN, TRUNG):
            self.dung()
            self.gan(1, "CN_A", {1: DU_CA})
            self.chay(5, {1: THIEU_MU, 2: DU_CA})
            self.khung({1: THIEU_MU, 2: DU_CA}, doi=[(1, None, ly_do)])
            e = self.mot()
            self.assertEqual((e.ma_cong_nhan, e.nguoi_ai_doan, e.du_lieu()["danh_tinh"]), (None, "CN_A", "chua_ro"))
            self.chay(5, {1: THIEU_MU, 2: DU_CA})
            self.assertEqual(len(self.con()), 1)

    def test_mau_thuan_roi_nhan_lai_dung_nguoi_cu(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.khung({1: THIEU_MU}, doi=[(1, None, MAU_THUAN)])
        self.gan(1, "CN_A", {1: THIEU_MU})
        self.assertEqual(self.mot().ma_cong_nhan, "CN_A")

    def test_mau_thuan_roi_ra_nguoi_khac_khong_ghi_vi_pham_cu_cho_nguoi_do(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.khung({1: THIEU_MU}, doi=[(1, None, MAU_THUAN)])
        self.gan(1, "CN_B", {1: THIEU_MU})
        cu, luc = self.mot(), self.giay
        self.assertEqual((cu.ma_cong_nhan, cu.nguoi_ai_doan, cu.ly_do_dong), (None, "CN_A", DOI_DANH_TINH))
        self.chay(5, {1: THIEU_MU})
        moi = self.con()[1]
        self.assertEqual(moi.ma_cong_nhan, "CN_B")
        self.assertGreaterEqual(moi.bat_dau, luc - 0.2 - 1e-6)  # chi tinh tu khi da la CN_B

    def test_ten_chuyen_sang_ma_moi_khi_ma_cu_da_bien_mat(self):
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.khung({2: THIEU_MU}, doi=[(1, None, TRUNG), (2, "CN_A", GAN)])
        self.chay(5, {2: THIEU_MU})
        e = self.mot()
        self.assertEqual((e.ma_cong_nhan, e.ma_theo_doi), ("CN_A", [1, 2]))

    def test_hai_ma_doi_chu_khong_ai_bi_ghi_nham(self):
        """A thieu mu mang ma 1, B du do mang ma 2; di cheo, hai ma doi chu."""
        self.gan(1, "CN_A", {1: DU_CA, 2: DU_CA})
        self.gan(2, "CN_B", {1: THIEU_MU, 2: DU_CA})
        self.chay(5, {1: THIEU_MU, 2: DU_CA})
        e = self.mot()
        self.khung({1: KHONG_RO, 2: KHONG_RO}, doi=[(1, None, NGHI_NGO), (2, None, NGHI_NGO)], nghi={1, 2}, xoa={1, 2})
        # trong doan nghi ngo du lieu cua ma 1 khong duoc tinh, ke ca DU
        self.chay(1, {1: DU_CA, 2: THIEU_MU}, nghi={1, 2})
        self.assertTrue(e.dang_mo)
        self.khung({1: KHONG_RO, 2: KHONG_RO}, xoa={1, 2})
        self.chay(1, {1: DU_CA, 2: THIEU_MU})
        self.assertTrue(e.dang_mo)  # ma 1 bay gio la B, dang du do: khong duoc dong su kien cua A
        self.gan(1, "CN_B", {1: DU_CA, 2: THIEU_MU})
        self.gan(2, "CN_A", {1: DU_CA, 2: THIEU_MU})
        self.chay(5, {1: DU_CA, 2: THIEU_MU})
        self.assertIs(self.mot(), e)
        self.assertEqual((e.ma_cong_nhan, e.ma_theo_doi), ("CN_A", [1, 2]))
        self.assertAlmostEqual(e.mon[MU].thay_cuoi, self.giay - 0.2)

    def test_su_kien_chua_ro_khong_nhan_ten_cua_nguoi_doi_ma(self):
        self.chay(5, {1: THIEU_MU, 2: DU_CA})  # nguoi la thieu mu
        e = self.mot()
        self.khung({1: KHONG_RO, 2: KHONG_RO}, nghi={1, 2}, xoa={1, 2})
        self.khung({1: KHONG_RO, 2: KHONG_RO}, xoa={1, 2})
        self.gan(1, "CN_B", {1: DU_CA, 2: KHONG_RO})
        self.chay(12, {1: DU_CA, 2: KHONG_RO})
        self.assertEqual((e.ma_cong_nhan, e.nguoi_ai_doan, e.dang_mo), (None, None, False))

    def test_di_cheo_roi_nhan_lai_ten_van_1_su_kien(self):
        """Ca hai cach: nhan lai ten truoc, hoac sau khi da mo su kien chua ro."""
        for cho in (1, 5):
            with self.subTest(cho=cho):
                self.dung()
                self.gan(1, "CN_A", {1: DU_CA})
                self.chay(5, {1: THIEU_MU})
                self.khung({1: KHONG_RO}, doi=[(1, None, NGHI_NGO)], nghi={1}, xoa={1})
                self.chay(12, {1: KHONG_RO}, nghi={1})  # qua dong_sau_giay
                self.khung({1: KHONG_RO}, xoa={1})
                self.chay(cho, {1: THIEU_MU})
                self.gan(1, "CN_A", {1: THIEU_MU})
                self.chay(5, {1: THIEU_MU})
                e = self.mot()
                self.assertEqual((e.so, e.ma_cong_nhan, e.dang_mo), (1, "CN_A", True))
                self.assertEqual(GOP in self.loai(), cho == 5)
                self.assertEqual(self.loai().count(MO), 2 if cho == 5 else 1)

    def test_mat_dau_ngan_ma_cu_khong_tao_them(self):
        """Ra khoi vung 3 giay (bo theo doi van giu ma): mat ten nhung van la nguoi do."""
        self.gan(1, "CN_A", {1: DU_CA})
        self.chay(5, {1: THIEU_MU})
        self.chay(1.2, {})
        self.khung({}, doi=[(1, None, MAT_DAU)])
        self.chay(5, {1: THIEU_MU})
        self.assertEqual(self.mot().ma_cong_nhan, "CN_A")

    def test_gioi_han_chua_ro_co_dem(self):
        self.dung(gioi_han_chua_ro_moi_phut=2)
        self.chay(10, {k: THIEU_MU for k in range(1, 6)})
        self.assertEqual(self.loai(), [MO] * 2 + [GIOI_HAN] * 3)
        self.assertEqual(self.ql.so_bi_gioi_han, 3)
        self.gan(5, "CN_A", {k: THIEU_MU for k in range(1, 6)})  # co ten thi khong bi gioi han
        self.assertEqual(self.con()[-1].ma_cong_nhan, "CN_A")
        self.assertEqual(self.ql.so_bi_gioi_han, 2)
        self.chay(60, {k: THIEU_MU for k in range(1, 6)})  # het phut, van con thieu: duoc tao
        self.assertEqual((len(self.con()), self.ql.so_bi_gioi_han), (5, 0))


class QuyTrinhThatTest(DanhTinhCase):
    def test_di_cheo_doi_ma_qua_quy_trinh_that(self):
        """Qua QuyTrinh that (nghi ngo, mu ao, danh tinh): A thieu mu, hai ma doi cho nhau khi di cheo."""
        ql, doi = QuanLySuKien(cai_dat(**SK)), []
        trai, phai, giua, sat = nguoi(200), nguoi(800), nguoi(500), nguoi(560)

        def chay(n, cua_a, cua_b, ma_a, ma_b):
            for _ in range(n):
                t = self.i / 5
                r = self.khung(dict(sorted({ma_a: cua_a, ma_b: cua_b}.items())), [(A, tam_mat(cua_a)), (B, tam_mat(cua_b))],
                               [("ao", cua_a), ("ao", cua_b), ("mu", cua_b)])
                doi.extend(ql.cap_nhat(r, t))
        chay(60, trai, phai, 1, 2)
        chay(5, giua, sat, 1, 2)
        chay(5, sat, giua, 2, 1)
        chay(60, phai, trai, 2, 1)
        self.assertEqual({d.su_kien.so for d in doi}, {1})
        e = doi[0].su_kien
        self.assertEqual((e.ma_cong_nhan, list(e.mon), e.dang_mo, e.ma_theo_doi), ("CN_A", [MU], True, [1, 2]))


class MatCoDinh:
    """Tim mat gia: cac khung mat (x, y, w, h) tren khung goc; nhan ra vung cat qua gia tri anh la khong can."""

    def __init__(self, khung, *mat):
        self.goc, self.mat = khung.__array_interface__["data"][0], mat

    def detect(self, anh, long_side=None):
        o = anh.__array_interface__["data"][0] - self.goc
        y0, x0 = o // (RONG * 3), o % (RONG * 3) // 3
        ds = []
        for x, y, w, h in self.mat:
            if x0 <= x + w / 2 < x0 + anh.shape[1] and y0 <= y + h / 2 < y0 + anh.shape[0]:
                r = np.zeros(15, np.float32)
                r[:4], r[14] = (x - x0, y - y0, w, h), 0.9
                ds.append(r)
        return Faces(np.array(ds, np.float32).reshape(-1, 15))


def o_vuong(b) -> tuple:
    x, y = tam_mat(b)
    return x - 20, y - 25, 40, 50


class LamMoTest(unittest.TestCase):
    def setUp(self):
        self.k = np.random.default_rng(0).integers(0, 255, (CAO, RONG, 3), np.uint8)
        self.ppe = cai_dat()["ppe"]

    def mo(self, box, *mat):
        return mc.lam_mo_nguoi_khac(self.k, np.array(box, np.float32), 0, MatCoDinh(self.k, *mat), self.ppe)

    def giu(self, anh, o) -> bool:
        x, y, w, h = (int(v) for v in o)
        return np.array_equal(anh[y:y + h, x:x + w], self.k[y:y + h, x:x + w])

    def do_net(self, anh, o) -> float:
        x, y, w, h = (int(v) for v in o)
        return float(np.abs(np.diff(anh[y:y + h, x:x + w].astype(int), axis=1)).mean())

    def test_mat_nguoi_khac_bi_mo_nguoi_vi_pham_giu_nguyen(self):
        a, b = nguoi(200), nguoi(800)
        ma, mb = o_vuong(a), o_vuong(b)
        anh = self.mo([a, b], ma, mb)
        self.assertTrue(self.giu(anh, ma))
        self.assertLess(self.do_net(anh, mb), 0.1 * self.do_net(self.k, mb))

    def test_khong_thay_mat_thi_mo_ca_vung_dau(self):
        a, b = nguoi(200), nguoi(800)
        d = head_box(b, self.ppe)
        anh = self.mo([a, b], o_vuong(a))
        self.assertLess(self.do_net(anh, (d[0], d[1], d[2] - d[0], d[3] - d[1])), 10)

    def test_mat_khong_co_box_nguoi_cung_bi_mo(self):
        a, la = nguoi(200), (900, 300, 40, 50)
        self.assertLess(self.do_net(self.mo([a], o_vuong(a), la), la), 10)

    def test_dung_sat_nhau_van_mo_mat_nguoi_khac(self):
        a, b = nguoi(400), nguoi(480)
        anh = self.mo([a, b], o_vuong(b))  # nguoi vi pham quay lung
        self.assertLess(self.do_net(anh, o_vuong(b)), 10)


class MinhChungTest(unittest.TestCase):
    def setUp(self):
        self._tam = tempfile.TemporaryDirectory()
        self.addCleanup(self._tam.cleanup)
        self.tm = Path(self._tam.name)
        self.s = cai_dat(**SK)
        self.tim = SimpleNamespace(detect=lambda anh, long_side=None: Faces(np.zeros((0, 15), np.float32)))
        self.box = np.array([nguoi()], np.float32)

    def khung(self, i: int):
        return np.full((CAO, RONG, 3), (i * 4) % 250, np.uint8)

    def chay(self, mo_luc: int, so_khung: int, ten="CN_A"):
        m = mc.MinhChung(self.tm, self.s, self.tim)
        for i in range(so_khung):
            m.them_khung(i / 5, self.khung(i))
            if i == mo_luc:
                m.mo(1, i / 5, self.khung(i), self.box, 0, ten, [MU], "00:01")
        return m

    def so_khung(self) -> int:
        cap = cv2.VideoCapture(str(self.tm / "su_kien_001.mp4"))
        n = 0
        while cap.read()[0]:
            n += 1
        cap.release()
        return n

    def test_clip_10_giay_va_thieu_giay_dau(self):
        for mo_luc, tong, can in ((50, 100, 51), (10, 60, 36), (0, 60, 26), (50, 60, 35)):
            with self.subTest(mo_luc=mo_luc):
                kq = {k.loai: k for k in self.chay(mo_luc, tong).dong()}
                self.assertEqual((kq["anh"].loi, kq["anh"].tep), (None, "su_kien_001.jpg"))
                self.assertEqual(kq["clip"].tep, "su_kien_001.mp4")
                self.assertEqual(self.so_khung(), can)
                self.assertEqual([p.name for p in self.tm.glob("*.tam*")], [])

    def test_ma_hoa_khong_phai_h264_thi_bao(self):
        def mp4v(tep, fps, co):
            return cv2.VideoWriter(str(tep), cv2.CAP_FFMPEG, cv2.VideoWriter_fourcc(*"mp4v"), fps, co)
        with mock.patch.object(mc, "mo_ghi", mp4v):
            kq = {k.loai: k for k in self.chay(5, 40).dong()}
        self.assertEqual(kq["clip"].tep, "su_kien_001.mp4")
        self.assertIn("Edge không phát được", kq["clip"].loi)

    def test_loi_ghi_clip_van_con_anh(self):
        with mock.patch.object(mc, "mo_ghi", side_effect=OSError("hong")):
            kq = {k.loai: k for k in self.chay(5, 40).dong()}
        self.assertIsNone(kq["clip"].tep)
        self.assertIn("OSError", kq["clip"].loi)
        self.assertIsNone(kq["anh"].loi)

    def test_ghi_cham_khong_chan_vong_xu_ly(self):
        chan = threading.Event()
        with mock.patch.object(mc, "ghi_nhan", side_effect=lambda anh, *a: chan.wait(20) and anh):
            t = time.monotonic()
            m = self.chay(5, 6)
            for _ in range(mc.SUC_CHUA_VIEC + 5):
                m.doi_ten(1, "CN_B")  # hang doi day: bao loi, khong cho
            self.assertLess(time.monotonic() - t, 5)
            chan.set()
            kq = m.dong()
        self.assertTrue(any(k.loi == "hàng đợi ghi đầy" for k in kq))

    def test_doi_ten_viet_lai_anh_va_huy_xoa_tep(self):
        m = self.chay(5, 40)
        while not (self.tm / "su_kien_001.mp4").exists():
            time.sleep(0.02)
        truoc = (self.tm / "su_kien_001.jpg").read_bytes()
        m.doi_ten(1, None)
        while (self.tm / "su_kien_001.jpg").read_bytes() in (truoc, b""):
            time.sleep(0.02)
        m.huy(1)
        m.dong()
        self.assertEqual(list(self.tm.iterdir()), [])

    def test_bo_dem_gioi_han_giay_va_bo_nho(self):
        b = mc.BoDem(5, 32)
        for i in range(100):
            b.them(i / 5, np.zeros((1296, 2304, 3), np.uint8))
        self.assertEqual(len(b.khung), 26)
        self.assertEqual(cv2.imdecode(np.frombuffer(b.khung[0][1], np.uint8), 1).shape, (720, 1280, 3))
        nhieu = np.random.default_rng(0).integers(0, 255, (CAO, RONG, 3), np.uint8)
        b = mc.BoDem(5, 2)
        for i in range(20):
            b.them(i / 5, nhieu)
            self.assertLessEqual(b.byte, 2e6)
        self.assertEqual(b.byte, sum(len(x) for _, x in b.khung))


class GhiSuKienTest(unittest.TestCase):
    def chay(self, tm: Path, kich_ban):
        """kich_ban: [(so khung, trang thai cua ma 1, doi danh tinh o khung dau, xoa)]."""
        from scripts.xem_giam_sat import GhiSuKien
        g = GhiSuKien(tm / "su_kien", cai_dat(**SK), "thu", SimpleNamespace(detect=lambda *a: Faces(np.zeros((0, 15), np.float32))))
        kq = SimpleNamespace(nguoi=[SimpleNamespace(ma=1, vi_tri=0)], moi_nguoi=np.array([nguoi()], np.float32))
        i, k = 0, np.zeros((CAO, RONG, 3), np.uint8)
        with mock.patch("builtins.print") as p:
            for n, trang_thai, doi, xoa in kich_ban:
                for j in range(n):
                    dd = [DoiDanhTinh(i / 5, 1, ten, ld, 0.51234) for ten, ld in doi] if j == 0 else []
                    g.khung(i / 5, k, KetQua(kq, {1: trang_thai}, [], {}, dd, NghiNgo(frozenset(), frozenset({1} if xoa and j == 0 else ()))))
                    i += 1
            g.dong()
        self.in_ra = "\n".join(" ".join(map(str, c.args)) for c in p.call_args_list)
        with open(tm / "su_kien" / "danh_sach.csv", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    KICH_BAN = [(1, DU_CA, [("CN_A", GAN)], False), (25, THIEU_MU, [], False),
                (30, THIEU_MU, [(None, NGHI_NGO)], True), (60, THIEU_MU, [("CN_A", GAN)], False), (20, DU_CA, [], False)]

    def test_gop_xoa_tep_va_ket_qua_lap_lai_duoc(self):
        lan = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as t:
                ds = self.chay(Path(t), self.KICH_BAN)
                tep = sorted(p.name for p in Path(t, "su_kien").iterdir())
                lan.append((ds, tep, Path(t, "su_kien", "su_kien_001.json").read_bytes()))
        self.assertEqual(lan[0], lan[1])
        ds, tep, js = lan[0]
        self.assertEqual(tep, ["danh_sach.csv", "su_kien_001.jpg", "su_kien_001.json", "su_kien_001.mp4"])
        self.assertEqual([(d["ma_cong_nhan"], d["mon_thieu"], d["ly_do_dong"]) for d in ds], [("CN_A", MU, "du_do")])
        d = json.loads(js)
        self.assertEqual((d["anh"], d["clip"], d["diem"], d["bat_dau_luc"]), ("su_kien_001.jpg", "su_kien_001.mp4", 0.512, None))
        self.assertIn("GỘP sự kiện 2", self.in_ra)

    def test_loi_ghi_khong_mat_su_kien(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(mc, "mo_ghi", side_effect=OSError("hong")):
            ds = self.chay(Path(t), self.KICH_BAN[:2])
        self.assertEqual((len(ds), ds[0]["clip"]), (1, ""))
        self.assertIn("OSError", ds[0]["loi_minh_chung"])
        self.assertIn("CẢNH BÁO", self.in_ra)


class ScriptTest(ScriptGoc):
    """main() that. Chi chay cac test khai bao o day, khong chay lai test cua lop goc."""

    def test_su_kien_ghi_ra_tep_khong_co_vector(self):
        rut = {"cua_so_giay": 0.4, "so_khung_hop_le_toi_thieu": 2, "phu_cua_so": 0.5, "xac_nhan_thieu_giay": 0.4}
        with tempfile.TemporaryDirectory() as t, \
                mock.patch("test_danh_tinh.GS", {**SK, **rut}), \
                mock.patch("src.face.face_detector.face_detector_from_settings",
                           lambda s: SimpleNamespace(detect=lambda *a: Faces(np.zeros((0, 15), np.float32)))):
            ra = self.chay_script(Path(t), "--nhan-ten", "--su-kien",
                                  doc_mau=lambda s: {"CN_A": np.array([VEC[A]], np.float32) * 0.98765})
            tm = next(Path(t).glob("kq/*/su_kien"))
            ten = sorted(p.name for p in tm.iterdir())
            chu = ra + "".join(p.read_text(encoding="utf-8-sig") for p in tm.parent.rglob("*") if p.suffix in (".csv", ".json"))
        self.assertEqual(ten, ["danh_sach.csv", "su_kien_001.jpg", "su_kien_001.json", "su_kien_001.mp4"])
        self.assertIn('"ma_cong_nhan": "CN_A"', chu)
        self.assertIn("MỞ sự kiện 1: CN_A, thiếu mũ, áo", ra)
        for x in ("0.98", "array", "[["):
            self.assertNotIn(x, chu)

    def test_su_kien_can_nhan_ten(self):
        with self.assertRaises(SystemExit) as e:
            self.chay_script(Path("khong_dung"), "--su-kien", doc_mau=None)
        self.assertEqual(e.exception.code, 2)


for _t in [t for t in dir(ScriptGoc) if t.startswith("test_")]:
    setattr(ScriptTest, _t, None)  # khong chay lai test cua test_danh_tinh.py
for _c in ("ScriptGoc", "DanhTinhCase"):
    del globals()[_c]

if __name__ == "__main__":
    unittest.main()
