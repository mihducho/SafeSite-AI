"""Test vung dau cua giam sat (docs/GIAM_SAT_PHONG_LAB.md, muc "Thu that 30/12/2026"): nguoi ngoi gan camera co box gan vuong, mat nam
duoi vung dau ma cong dung. Du lieu gia, khong can camera, trong so mo hinh hay CSDL.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_vung_dau_giam_sat.py"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_danh_tinh import A, B, DanhTinhCase, tam_mat  # noqa: E402
from test_giam_sat import CAO, MU, RONG, THIEU, cai_dat, nguoi  # noqa: E402
from test_su_kien_giam_sat import SK, MatCoDinh, o_vuong  # noqa: E402

from src.config import MAC_DINH_DO_AN, kiem_tra_tham_so_do_an, load_settings  # noqa: E402
from src.face.analyze import head_box  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.vung_dau import vung_dau  # noqa: E402

NHU_TRUOC = 0.1  # he so nho: vung dau giong het luc chua sua


def ngoi(x=300, ty_le=1.0, rong=300) -> list:
    return nguoi(x, 250, rong, round(rong * ty_le))


def mat_ngoi(b, x=None) -> tuple:
    """Tam mat nguoi ngoi: 39% chieu cao box (clip 30/12/2026: 37-41%)."""
    return int((b[0] + b[2]) / 2) if x is None else x, int(b[1] + 0.39 * (b[3] - b[1]))


def o_mat_ngoi(b, x=None) -> tuple:
    """Khung mat (x, y, rong, cao): rong 0,30 va cao 0,35 lan chieu rong box, nhu trong clip."""
    (x, y), rong = mat_ngoi(b, x), b[2] - b[0]
    return round(x - 0.15 * rong), round(y - 0.175 * rong), round(0.3 * rong), round(0.35 * rong)


class VungDauTest(unittest.TestCase):
    def setUp(self):
        self.ppe = cai_dat()["ppe"]

    def test_cao_tu_2_lan_rong_hoac_dang_dung_ca_box_thi_giong_het_head_box(self):
        ds = [nguoi(100, 50, 100, cao) for cao in (30, 80, 99, 200, 201, 250, 400, 600)]
        ngau = np.random.default_rng(0).uniform((0, 0, 20, 0.2), (900, 500, 400, 5), (3000, 4))
        ds += [[x, y, x + rong, y + rong * ty_le] for x, y, rong, ty_le in ngau]
        so = 0
        for b in np.array(ds, np.float32):
            rong, cao = b[2] - b[0], b[3] - b[1]
            if rong <= cao < 2 * rong:
                continue
            so += 1
            np.testing.assert_array_equal(vung_dau(b, self.ppe, 0.7), head_box(b, self.ppe))
        self.assertGreater(so, 2000)

    def test_box_gan_vuong_chi_ha_canh_duoi_xuong_0_7_chieu_rong(self):
        for ty_le in (1.0, 1.3, 1.5, 1.9):
            with self.subTest(ty_le=ty_le):
                b = ngoi(ty_le=ty_le)
                moi, cu = vung_dau(b, self.ppe, 0.7), head_box(b, self.ppe)
                self.assertEqual(list(moi[:3]), list(cu[:3]))
                self.assertAlmostEqual(float(moi[3]), 250 + 0.7 * 300, places=3)
                self.assertGreater(moi[3], cu[3])

    def test_dang_dung_ca_box_thi_khong_ha_them(self):
        self.ppe["whole_box_region"] = [-0.1, 0.8]
        self.assertEqual(vung_dau(ngoi(ty_le=0.5), self.ppe, 0.7)[3], 370)  # 250 + 0,8 x 150, khong phai day box 400

    def test_khong_qua_day_box(self):
        self.ppe["upright_min_ratio"] = 0.4
        self.assertEqual(vung_dau(ngoi(ty_le=0.5), self.ppe, 0.7)[3], 400)  # 250 + 0,7 x 300 = 460

    def test_cau_hinh(self):
        self.assertEqual({s["giam_sat"]["vung_dau_theo_rong"] for s in (MAC_DINH_DO_AN, load_settings())}, {0.7})
        for gia_tri, dung in ((0.7, True), (1, True), (0.01, True), (0, False), (-0.7, False), (1.01, False), (float("nan"), False),
                              (True, False), ("0.7", False), (None, False)):
            s = load_settings()
            s["giam_sat"]["vung_dau_theo_rong"] = gia_tri
            with self.subTest(gia_tri=gia_tri):
                if dung:
                    kiem_tra_tham_so_do_an(s, "settings.yaml")
                else:
                    with self.assertRaisesRegex(ValueError, r"giam_sat\.vung_dau_theo_rong = .*Giá trị hợp lệ"):
                        kiem_tra_tham_so_do_an(s, "settings.yaml")


class GanTenTest(DanhTinhCase):
    def test_nguoi_ngoi_thay_mat_minh(self):
        for ty_le in (1.0, 1.3):
            for he_so, ten in ((0.7, "CN_A"), (NHU_TRUOC, None)):
                with self.subTest(ty_le=ty_le, he_so=he_so):
                    b = ngoi(ty_le=ty_le)
                    self.dung(vung_dau_theo_rong=he_so)
                    self.assertEqual(self.chay(3, {1: b}, [(A, mat_ngoi(b))]).danh_tinh, {1: ten})

    def test_hai_nguoi_ngoi_canh_nhau_ai_co_ten_nguoi_nay(self):
        for ty_le in (1.0, 1.3):
            with self.subTest(ty_le=ty_le):
                self.dung(vung_dau_theo_rong=0.7)
                a, b = ngoi(300, ty_le), ngoi(620, ty_le)
                self.assertEqual(self.chay(6, {1: a, 2: b}, [(A, mat_ngoi(a)), (B, mat_ngoi(b))]).danh_tinh, {1: "CN_A", 2: "CN_B"})

    def test_mat_nam_trong_vung_dau_cua_ca_hai_nguoi_thi_khong_tinh_cho_ai(self):
        """Tat nghi ngo de chi thu buoc chon mat. A quay lung, B ngoi chong mep va nghieng ve phia A."""
        for ty_le in (1.0, 1.3):
            with self.subTest(ty_le=ty_le):
                self.dung(iou_nghi_ngo=0.9, vung_dau_theo_rong=0.7)
                a, b = ngoi(300, ty_le), ngoi(500, ty_le)
                self.assertEqual(self.chay(12, {1: a, 2: b}, [(B, mat_ngoi(b, 560))]).danh_tinh, {1: None, 2: None})
                self.assertEqual(self.mat.so_lan, 0)

    def test_hai_mat_trong_vung_dau_nguoi_ngoi_thi_bo(self):
        self.dung(vung_dau_theo_rong=0.7)
        b = ngoi()
        self.assertEqual(self.chay(12, {1: b}, [(A, mat_ngoi(b, 380)), (B, mat_ngoi(b, 520))]).danh_tinh, {1: None})

    def test_nguoi_dung_sau_lung_nguoi_ngoi(self):
        self.dung(iou_nghi_ngo=0.9, vung_dau_theo_rong=0.7)
        dung, b = nguoi(380, 100, 140, 420), ngoi()
        self.assertEqual(self.chay(6, {1: dung, 2: b}, [(A, tam_mat(dung)), (B, mat_ngoi(b))]).danh_tinh, {1: "CN_A", 2: "CN_B"})

    def test_xet_mu_khong_theo_vung_dau_moi(self):
        """Mu dat o 45% chieu cao box: trong vung dau moi, nhung van la khong doi mu."""
        b = ngoi()
        for he_so in (0.7, NHU_TRUOC):
            self.dung(vung_dau_theo_rong=he_so)
            r = self.chay(40, {1: b}, do=[("mu", [b[0], b[1] + 135, b[2], b[3] + 135])])
            self.assertEqual(r.trang_thai[1][MU], THIEU)


class LamMoTest(unittest.TestCase):
    def setUp(self):
        self.k = np.random.default_rng(0).integers(0, 255, (CAO, RONG, 3), np.uint8)

    def mo(self, box, *mat, he_so=0.7):
        return mc.lam_mo_nguoi_khac(self.k, np.array(box, np.float32), 0, MatCoDinh(self.k, *mat), cai_dat()["ppe"], he_so)

    def con_ro(self, anh, o) -> float:
        """Phan diem anh trong khung mat o con y nguyen."""
        x, y, w, h = o
        return float((anh == self.k).all(axis=2)[y:y + h, x:x + w].mean())

    def test_nguoi_vi_pham_dang_ngoi_khong_bi_mo_mat_minh(self):
        for ty_le in (1.0, 1.3):
            with self.subTest(ty_le=ty_le):
                b = ngoi(ty_le=ty_le)
                self.assertTrue(np.array_equal(self.mo([b], o_mat_ngoi(b)), self.k))
                self.assertEqual(self.con_ro(self.mo([b], o_mat_ngoi(b), he_so=NHU_TRUOC), o_mat_ngoi(b)), 0)

    def test_nguoi_khac_dang_ngoi_khong_thay_mat_thi_vung_mo_trum_ca_mat(self):
        a = nguoi(100)
        for ty_le in (1.0, 1.3):
            with self.subTest(ty_le=ty_le):
                b = ngoi(700, ty_le)
                anh = self.mo([a, b], o_vuong(a))
                self.assertEqual((self.con_ro(anh, o_vuong(a)), self.con_ro(anh, o_mat_ngoi(b))), (1, 0))
                self.assertGreater(self.con_ro(self.mo([a, b], o_vuong(a), he_so=NHU_TRUOC), o_mat_ngoi(b)), 0.3)

    def test_hai_nguoi_ngoi_sat_nhau(self):
        for ty_le in (1.0, 1.3):
            with self.subTest(ty_le=ty_le):
                a, b = ngoi(300, ty_le), ngoi(500, ty_le)
                ma, mb = o_mat_ngoi(a, 430), o_mat_ngoi(b, 570)  # mat b nam trong vung dau cua ca hai
                self.assertEqual(self.con_ro(self.mo([a, b], mb), mb), 0)  # a quay lung: khong giu mat b
                anh = self.mo([a, b], ma, mb)
                self.assertGreater(self.con_ro(anh, ma), 0.8)  # vien quanh mat b lan sang mot it
                self.assertEqual(self.con_ro(anh, mb), 0)

    def test_minh_chung_dung_he_so_trong_cau_hinh(self):
        s = cai_dat(**SK, vung_dau_theo_rong=0.55)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(mc, "lam_mo_nguoi_khac", wraps=mc.lam_mo_nguoi_khac) as mo:
            m = mc.MinhChung(Path(t), s, MatCoDinh(self.k))
            m.them_khung(0, self.k)
            m.mo(1, 0, self.k, np.array([ngoi()], np.float32), 0, None, [MU], "00:00")
            self.assertEqual([k.loi for k in m.dong()], [None, None])
        self.assertEqual(mo.call_args.args[5], 0.55)


if __name__ == "__main__":
    unittest.main()
