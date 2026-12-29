"""Test DA5a buoc 8 (docs/GIAM_SAT_PHONG_LAB.md), phan AI: gan ten 3 trong 5 lan, ket luan nguoi la, su kien nguoi_la va chua_cham_cong.
Du lieu gia, khong can camera, trong so mo hinh hay CSDL. Phan CSDL, API, Viec can xu ly: test_co_mat_chua_cham_cong.py.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_su_kien_nguoi.py"""
import csv
import itertools
import json
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_danh_tinh import LA, MAU, MO, A, B, DanhTinhCase, MatGia, tam_mat  # noqa: E402
from test_danh_tinh import ScriptTest as ScriptGoc  # noqa: E402
from test_giam_sat import AO, CAO, CHUA_RO, DU, FPS, MU, RONG, THIEU, cai_dat, nguoi  # noqa: E402
from test_su_kien_giam_sat import SK  # noqa: E402

from src.config import MAC_DINH_DO_AN, kiem_tra_tham_so_do_an, load_settings  # noqa: E402
from src.face.match import MatchResult  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.danh_tinh import GAN, NGHI_NGO, TRUNG, DoiDanhTinh, tao_so_khop  # noqa: E402
from src.giam_sat.ghi_su_kien import XuLySuKien  # noqa: E402
from src.giam_sat.nghi_ngo import NghiNgo  # noqa: E402
from src.giam_sat.quy_trinh import KetQua  # noqa: E402
from src.giam_sat.su_kien import CAP_NHAT, DONG, LAP, MAT_DAU, MAT_HINH, NOI_LAI  # noqa: E402
from src.giam_sat.su_kien import MO as MO_MOI  # noqa: E402
from src.giam_sat.su_kien_nguoi import DA_CHAM_CONG, GIOI_HAN_NGUOI_LA, KHONG_RO_MAT, NHAN_RA, QuanLySuKienNguoi  # noqa: E402


class MatRo(MatGia):
    """MatGia co du diem moc: hai mat cach nhau 30 pixel, mui lech `lech` lan khoang cach do."""
    lech = 0.0

    def detect(self, anh, long_side=None):
        f = super().detect(anh, long_side)
        for r in f.rows:
            x, y = r[0] + r[2] / 2, r[1] + r[3] / 2
            r[4:10] = x - 15, y - 10, x + 15, y - 10, x + 30 * self.lech, y
        return f


class KhuonMatCase(DanhTinhCase):
    """Qua QuyTrinh that, khuon mat gia. 5 khung/giay, moi khung toi da 1 vector."""
    b = nguoi(500)

    def setUp(self):
        self.dung(MatRo())

    def mat_la(self, giay: float, *cac_ai, ma=1) -> dict:
        """Mot nguoi, lan luot thay cac_ai (0 = khong thay mat) lap lai trong `giay` giay. Tra ve KetQua.nguoi_la cua khung cuoi."""
        for ai in itertools.islice(itertools.cycle(cac_ai), round(giay * FPS)):
            r = self.khung({ma: self.b}, [(ai, tam_mat(self.b))] if ai else [])
        self.ten = r.danh_tinh[ma]
        return r.nguoi_la


class GanTenTest(KhuonMatCase):
    """Chi gan ten khi khop cung mot cong nhan 3 lan trong 5 lan so khop gan nhat. Su kien nguoi la tu QuanLySuKienNguoi that."""

    def dung(self, mat=None, **gs):
        super().dung(mat or MatRo(), **gs)
        self.ql, self.su_kien = QuanLySuKienNguoi(cai_dat(**{**SK, **gs}), itertools.count(1)), []

    def khung(self, *tham_so):
        r = super().khung(*tham_so)
        self.su_kien += self.ql.cap_nhat(r, (self.i - 1) / FPS)
        return r

    def nhin(self, *cac_ai) -> str | None:
        """Moi khung mot khuon mat (0 = khong thay mat). Tra ve ten sau khung cuoi."""
        self.mat_la(len(cac_ai) / FPS, *cac_ai)
        return self.ten

    def test_khop_rai_rac_thi_khong_gan(self):
        for khong_khop in (LA, MO):  # MO: dat nguong nhung giong ca hai cong nhan
            self.dung()
            self.mat_la(60, A, khong_khop, khong_khop)
            self.assertEqual((self.doi, self.mat.dem[A]), ([], 100))

    def test_3_trong_5_lan_gan_nhat_thi_gan(self):
        for truoc in ((A, A), (A, LA, A), (LA, A, A), (A, LA, LA, A), (A, LA, A, MO), (A, A, LA, LA), (LA, LA, LA, LA, A, A)):
            with self.subTest(truoc=truoc):
                self.dung()
                self.assertIsNone(self.nhin(*truoc))
                self.assertEqual(self.nhin(A), "CN_A")
        for truoc in ((A, A, LA, LA, LA, A), (A, LA, A, LA, LA, A)):  # lan khop thu ba cach lan dau 5 lan
            with self.subTest(truoc=truoc):
                self.dung()
                self.assertIsNone(self.nhin(*truoc))
                self.assertEqual(self.nhin(A, A), "CN_A")

    def test_khong_thay_mat_hoac_khong_co_diem_thi_khong_tinh_la_mot_lan(self):
        self.assertEqual(self.nhin(A, *[0] * 6, A, *[0] * 6, A), "CN_A")
        self.dung()
        that = self.qt.nhan_ten.so_khop
        self.qt.nhan_ten.so_khop = lambda v: kq if (kq := that(v)).ma else MatchResult(None)  # nhu luc khong doc duoc mau
        self.assertEqual(self.nhin(A, *[LA] * 6, A, *[LA] * 6, A), "CN_A")

    def test_khop_nguoi_khac_thi_dem_lai_cho_nguoi_moi(self):
        self.assertIsNone(self.nhin(A, A, B, B, A, B, B))
        self.assertEqual(self.nhin(B), "CN_B")

    def test_cong_nhan_cui_mat_xen_ke_roi_ngang_len_van_gan_duoc(self):
        self.assertEqual((self.mat_la(20, A, LA, LA, LA), self.ten), ({}, None))
        self.assertEqual(self.nhin(A, A, A), "CN_A")
        self.assertEqual(self.su_kien, [])

    def test_nguoi_la_da_ket_luan_bi_khop_nham_rai_rac_van_la_nguoi_la(self):
        self.mat_la(10.2, LA)
        self.mat.dem.clear()  # tu day 2 giay moi so khop mot lan; cu 3 lan thi 1 lan khop nham CN_A
        self.assertEqual((set(self.mat_la(300, *[A] * 10, *[LA] * 20)), self.ten, self.doi), ({1}, None, []))
        self.assertEqual(self.mat.dem, {A: 50, LA: 100})
        self.assertEqual([(d.loai, d.su_kien.dang_mo) for d in self.su_kien], [(MO_MOI, True)])

    def test_cong_nhan_bi_ket_luan_nham_roi_nhin_ro_thi_gan_ten_va_dong_su_kien(self):
        for giay, nhin_ro in ((6.2, (A,)), (10.2, (*[A] * 10, *[LA] * 10))):  # 3 lan lien tiep; 3 trong 5 lan
            with self.subTest(giay=giay):
                self.dung()
                self.mat_la(15, LA)
                self.assertEqual([d.loai for d in self.su_kien], [MO_MOI])
                self.assertEqual((self.mat_la(giay, *nhin_ro), self.ten), ({}, "CN_A"))
                e = self.su_kien[0].su_kien
                self.assertEqual([d.loai for d in self.su_kien], [MO_MOI, DONG])
                self.assertEqual((e.ly_do_dong, e.nhan_ra, e.ma_cong_nhan, e.ket_thuc), (NHAN_RA, "CN_A", None, self.doi[-1].giay))

    def test_cau_hinh(self):
        self.assertEqual({s["giam_sat"]["so_khung_mat_xet"] for s in (MAC_DINH_DO_AN, load_settings())}, {5})
        for can, xet, dung in ((3, 5, True), (3, 3, True), (3, 2, False), (6, 5, False), (0, 5, False), (3, 5.0, False), (3, None, False),
                               ("3", 5, False)):
            s = load_settings()
            s["giam_sat"] |= {"so_khung_mat_toi_thieu": can, "so_khung_mat_xet": xet}
            with self.subTest(can=can, xet=xet):
                if dung:
                    kiem_tra_tham_so_do_an(s, "settings.yaml")
                else:
                    with self.assertRaisesRegex(ValueError, r"giam_sat\.so_khung_mat_xet = .*không nhỏ hơn so_khung_mat_toi_thieu"):
                        kiem_tra_tham_so_do_an(s, "settings.yaml")


class KetLuanNguoiLaTest(KhuonMatCase):
    def test_du_10_giay_mat_ro_khong_khop_ai_thi_ket_luan(self):
        self.assertEqual(self.mat_la(10, LA), {})   # khung cuoi o giay 9.8
        self.assertEqual(self.mat_la(0.2, LA), {1: 0.0})
        self.assertEqual((self.ten, self.doi), (None, []))

    def test_can_du_so_lan_trong_cua_so(self):
        self.assertEqual(self.mat_la(40, LA, *[0] * 9), {})  # 2 giay moi thay mat mot lan: 15 giay chi co 8 lan
        self.dung(MatRo())
        self.assertEqual(set(self.mat_la(20, LA, *[0] * 5)), {1})  # 1.2 giay mot lan: du 10 lan

    def test_ty_le_dat_nguong(self):
        """Dat nguong ma khong du khoang cach voi nguoi thu hai (MO) van tinh la dat."""
        self.assertEqual(self.mat_la(40, LA, LA, LA, MO), {})
        self.dung(MatRo())
        self.assertEqual(set(self.mat_la(10.2, LA, LA, LA, LA, MO)), {1})  # 10 / 51 lan
        self.dung(MatRo())
        self.assertEqual(self.mat_la(40, MO), {})  # giong hai cong nhan, khong biet ai: khong phai nguoi la

    def test_cong_nhan_cui_mat_vai_giay_roi_nhan_ra(self):
        self.assertEqual(self.mat_la(6, LA), {})
        self.assertEqual((self.mat_la(0.6, A), self.ten), ({}, "CN_A"))
        self.assertEqual((self.mat_la(30, LA), self.ten), ({}, "CN_A"))  # da co ten thi khong ghi, khong ket luan

    def test_nhin_xuong_lau_nhung_thinh_thoang_giong_nguoi_do(self):
        """Truoc do 4 giay giong cong nhan (chua du khoang cach nen chua co ten), roi cui mat 8 giay."""
        self.mat_la(4, MO)
        self.assertEqual(self.mat_la(8, LA), {})

    def test_mat_nghieng_hoac_mo_khong_tinh(self):
        for ten, gia_tri, kq in (("lech", 0.26, set()), ("lech", -0.26, set()), ("lech", 0.25, {1}), ("diem", 0.89, set()), ("diem", 0.90, {1})):
            with self.subTest(ten=ten, gia_tri=gia_tri):
                self.dung(MatRo())
                setattr(self.mat, ten, gia_tri)
                self.assertEqual(set(self.mat_la(20, LA)), kq)
        self.dung(MatGia())  # khong co diem moc: khong biet mat nghieng hay thang
        self.assertEqual(self.mat_la(20, LA), {})

    def test_khong_co_mau_hoac_khong_co_diem_thi_khong_bao_gio(self):
        for so_khop in (tao_so_khop({}, 0.31, 0.10), lambda v: MatchResult(None)):
            self.dung(MatRo())
            self.qt.nhan_ten.so_khop = so_khop
            self.assertEqual(self.mat_la(60, LA), {})

    def test_nghi_ngo_thi_dem_lai(self):
        self.mat_la(9, LA)
        self.khung({1: self.b, 2: nguoi(560)}, [(LA, tam_mat(self.b))])  # hai box chong nhau
        self.chay(5, {1: self.b, 2: nguoi(1000)}, [(LA, tam_mat(self.b))])  # tach ro sau 0.6 giay
        het = self.i
        r = self.chay(48, {1: self.b, 2: nguoi(1000)}, [(LA, tam_mat(self.b))])
        self.assertEqual(r.nguoi_la, {})
        r = self.chay(5, {1: self.b, 2: nguoi(1000)}, [(LA, tam_mat(self.b))])
        self.assertEqual(set(r.nguoi_la), {1})
        self.assertGreater(r.nguoi_la[1], (het - 5) / FPS)  # tinh lai tu sau doan nghi ngo
        r = self.khung({1: self.b, 2: nguoi(560)}, [(LA, tam_mat(self.b))])
        self.assertEqual(r.nguoi_la, {})  # nghi ngo thi bo ca ket luan

    def test_mat_dau_thi_dem_lai(self):
        self.assertEqual(set(self.mat_la(10.2, LA)), {1})
        self.chay(7, {})
        self.assertEqual(self.mat_la(9.8, LA), {})
        self.assertEqual(set(self.mat_la(0.6, LA)), {1})

    def test_da_ket_luan_thi_kiem_tra_thua_va_giu_ket_luan(self):
        self.mat_la(10.2, LA)
        self.mat.dem.clear()
        self.assertEqual(self.mat_la(20, LA), {1: 0.0})  # 2 giay mot vector: cua so khong con du 10 lan, van giu
        self.assertLessEqual(self.mat.dem[LA], 11)
        self.assertEqual(self.mat_la(30, 0), {1: 0.0})   # quay lung

    def test_da_ket_luan_khong_chiem_vector_cua_nguoi_khac(self):
        ds = {1: self.b, 2: nguoi(900)}
        self.chay(120, ds, [(LA, tam_mat(ds[1])), (MO, tam_mat(ds[2]))])  # nguoi 2 khong bao gio co ten
        self.mat.dem.clear()
        r = self.chay(50, ds, [(LA, tam_mat(ds[1])), (MO, tam_mat(ds[2]))])
        self.assertEqual(set(r.nguoi_la), {1})
        self.assertLessEqual(self.mat.dem[LA], 6)
        self.assertGreaterEqual(self.mat.dem[MO], 44)

    def test_da_la_nguoi_la_roi_khop_cong_nhan_thi_gan_ten(self):
        self.mat_la(10.2, LA)
        self.assertEqual((set(self.mat_la(3.8, A)), self.ten), ({1}, None))  # moi khop 2 lan
        self.assertEqual((self.mat_la(2.2, A), self.ten), ({}, "CN_A"))

    def test_trung_ten_nguoi_dang_hien_thi_bo_ket_luan(self):
        ds = {1: self.b, 2: nguoi(900)}
        r = self.chay(60, ds, [(A, tam_mat(ds[1])), (LA, tam_mat(ds[2]))])
        self.assertEqual((r.danh_tinh, set(r.nguoi_la)), ({1: "CN_A", 2: None}, {2}))
        r = self.chay(1, ds)
        while not any(d.ly_do == TRUNG for d in self.doi):
            r = self.khung(ds, [(A, tam_mat(ds[2]))])
            self.assertLess(self.i, 200)
        self.assertEqual((r.danh_tinh, r.nguoi_la), ({1: None, 2: None}, {}))

    def test_tat_thi_nhu_truoc(self):
        self.dung(MatRo(), bat_nguoi_la=False)
        self.assertEqual(self.mat_la(30, LA), {})
        self.assertEqual(self.mat.dem[LA], 150)


class SuKienNguoiCase(unittest.TestCase):
    """QuanLySuKienNguoi voi ket qua tung khung tu dat, 5 khung/giay."""

    def setUp(self):
        self.dung()

    def dung(self, co_mat=None, **gs):
        self.ql, self.i, self.doi = QuanLySuKienNguoi(cai_dat(**{**SK, **gs}), itertools.count(1), co_mat), 0, []
        self.thay, self.la_tu, self.co_ten = {}, {}, {}

    @property
    def giay(self) -> float:
        return self.i / 5

    def khung(self, la=(), ten=None, hien=(), nghi=()):
        """la: cac ma dang duoc ket luan la nguoi la; ten: {ma: cong nhan}; hien: ma khac trong hinh; nghi: dang nghi ngo."""
        ten, cac_ma = ten or {}, {*la, *(ten or {}), *hien}
        xoa = {m for m in cac_ma if self.giay - self.thay.get(m, -9) > 1 + 1e-6} | set(nghi)  # nhu TheoDoiNghiNgo
        self.la_tu = {m: self.la_tu.get(m, self.giay - 10) for m in la}
        doi = [DoiDanhTinh(self.giay, m, t, GAN, 0.61) for m, t in ten.items() if self.co_ten.get(m) != t]
        self.co_ten = ten
        self.thay |= dict.fromkeys(cac_ma, self.giay)
        self.doi += self.ql.cap_nhat(KetQua(None, {m: {} for m in cac_ma}, [], {m: ten.get(m) for m in cac_ma}, doi,
                                            NghiNgo(frozenset(nghi), frozenset(xoa)), dict(self.la_tu)), self.giay)
        self.i += 1

    def chay(self, giay: float, **kw):
        for _ in range(round(giay * 5)):
            self.khung(**kw)

    def loai(self) -> list:
        return [d.loai for d in self.doi]

    def ds(self) -> list:
        return [d.su_kien for d in self.doi if d.loai == MO_MOI]

    def mot(self):
        self.assertEqual(self.loai().count(MO_MOI), 1, self.loai())
        return self.ds()[0]


class NguoiLaTest(SuKienNguoiCase):
    def test_mo_khi_co_ket_luan_moi_ma_mot_su_kien(self):
        self.chay(30, hien=[1, 2])
        self.assertEqual(self.doi, [])
        self.chay(5, la=[1], hien=[2])
        e = self.mot()
        self.assertEqual((e.so, e.bat_dau, e.xac_nhan, e.dang_mo), (1, 20.0, 30.0, True))
        d = e.du_lieu()
        self.assertEqual((d["loai"], d["trang_thai"], d["danh_tinh"], d["ma_cong_nhan"], d["nguoi_ai_doan"], d["diem"], d["mon_thieu"], d["ket_thuc_giay"]),
                         ("nguoi_la", "cho_xac_minh", "chua_ro", None, None, None, [], None))
        self.assertEqual((d["chi_tiet"]["thay_cuoi_giay"], d["chi_tiet"]["mon"], d["chi_tiet"]["ma_theo_doi"]), (34.8, {}, [1]))
        json.dumps(d)
        self.chay(5, la=[1, 2])
        self.assertEqual((self.loai(), [e.ma_theo_doi for e in self.ds()]), ([MO_MOI, MO_MOI], [[1], [2]]))

    def test_gan_duoc_ten_thi_dong_ghi_ma_cong_nhan(self):
        self.chay(5, la=[1])
        luc = self.giay
        self.chay(1, ten={1: "CN_A"})
        e = self.mot()
        self.assertEqual((self.loai(), e.ly_do_dong, e.nhan_ra, e.ma_cong_nhan, e.ket_thuc), ([MO_MOI, DONG], NHAN_RA, "CN_A", None, luc))
        self.assertEqual(e.du_lieu()["chi_tiet"]["nhan_ra"], "CN_A")
        self.chay(5, la=[2])  # nguoi la khac ngay sau do: khong noi vao su kien da nhan ra
        self.assertEqual(len(self.ds()), 2)

    def test_khong_con_ket_luan_qua_20_giay_thi_dong(self):
        for hien, ly_do in (((), MAT_DAU), ((1,), KHONG_RO_MAT)):
            self.dung()
            self.chay(5, la=[1])
            cuoi = self.giay - 0.2
            self.chay(20, hien=hien)
            self.assertTrue(self.mot().dang_mo)
            self.chay(0.2, hien=hien)
            self.assertEqual((self.mot().ly_do_dong, self.mot().ket_thuc), (ly_do, cuoi))

    def test_noi_lai_trong_60_giay_sau_khi_dong(self):
        for cho, so_su_kien in ((59, 1), (62, 2)):
            self.dung()
            self.chay(5, la=[1])
            self.chay(20.2)  # dong o khung cuoi
            self.assertEqual(self.loai(), [MO_MOI, DONG])
            self.chay(cho)
            self.chay(5, la=[2])
            self.assertEqual(len(self.ds()), so_su_kien)
            if so_su_kien == 1:
                e = self.mot()
                self.assertEqual((self.loai()[-1], e.so_lan_noi_lai, e.dang_mo, e.ly_do_dong, e.ma_theo_doi), (NOI_LAI, 1, True, None, [1, 2]))

    def test_dang_theo_doi_nguoi_la_khac_thi_khong_noi_lai(self):
        self.chay(5, la=[1, 2])
        self.chay(20.2, la=[2])
        self.assertEqual(self.ds()[0].ly_do_dong, MAT_DAU)
        self.chay(5, la=[2, 3])
        self.assertEqual((len(self.ds()), self.loai().count(NOI_LAI)), (3, 0))

    def test_mat_dau_ngan_roi_doi_ma_thi_van_mot_su_kien(self):
        """Di khuat 2 giay, bo theo doi cap ma moi, 10 giay sau moi du de ket luan lai: su kien cu con mo thi di tiep, khong mo them."""
        self.chay(5, la=[1])
        self.chay(2)
        self.chay(10, hien=[2])
        self.chay(30, la=[2])
        self.assertEqual((self.loai(), self.mot().ma_theo_doi, self.mot().dang_mo), ([MO_MOI, CAP_NHAT], [1, 2], True))

    def test_da_tung_cung_hien_thi_la_nguoi_khac(self):
        self.chay(5, la=[1], hien=[2])
        self.chay(12, hien=[2])
        self.chay(5, la=[2])
        self.assertEqual([e.ma_theo_doi for e in self.ds()], [[1], [2]])

    def test_sau_doan_nghi_ngo_co_the_da_doi_ma(self):
        """Nguoi la 1 dung sat cong nhan 2. Tach ra thi ma co the da doi cho: ten cua ma 1 khong noi gi ve su kien nguoi la."""
        self.chay(5, la=[1], hien=[2])
        self.chay(2, hien=[1, 2], nghi=[1, 2])
        self.chay(5, ten={1: "CN_A"}, hien=[2])
        self.assertTrue(self.mot().dang_mo)
        self.chay(30, ten={1: "CN_A"}, la=[2])
        e = self.mot()
        self.assertEqual((e.dang_mo, e.nhan_ra, e.ma_theo_doi), (True, None, [1, 2]))
        self.chay(1, ten={1: "CN_A", 2: "CN_B"})  # khong nghi ngo gi: dung la cua ma 2
        self.assertEqual((e.ly_do_dong, e.nhan_ra), (NHAN_RA, "CN_B"))

    def test_hai_nguoi_la_dung_sat_roi_tach_moi_ma_ve_dung_mot_su_kien(self):
        self.chay(5, la=[1, 2])
        self.chay(2, hien=[1, 2], nghi=[1, 2])
        self.chay(10, hien=[1, 2])
        self.chay(5, la=[2], hien=[1])
        self.chay(5, la=[1, 2])
        self.assertEqual([(e.ma_theo_doi, e.dang_mo) for e in self.ds()], [([1], True), ([2], True)])

    def test_toi_da_3_su_kien_moi_phut(self):
        self.chay(5, la=[1, 2, 3, 4])
        self.assertEqual((self.loai(), self.ql.so_bi_gioi_han), ([MO_MOI] * 3 + [GIOI_HAN_NGUOI_LA], 1))
        self.assertEqual((self.doi[-1].su_kien, self.doi[-1].ma), (None, 4))
        self.chay(54.8, la=[1, 2, 3, 4])
        self.assertEqual(len(self.ds()), 3)
        self.chay(0.6, la=[1, 2, 3, 4])  # qua mot phut, nguoi thu tu van con do
        self.assertEqual((len(self.ds()), self.ql.so_bi_gioi_han), (4, 0))

    def test_mat_hinh_dong_roi_noi_lai(self):
        self.chay(5, la=[1])
        self.doi += self.ql.ket_thuc(self.giay, MAT_HINH)
        self.assertEqual((self.mot().ly_do_dong, self.ql.ket_thuc(self.giay)), (MAT_HINH, []))
        self.i += 100  # mo lai camera: bo theo doi dem ma tu dau
        self.chay(5, la=[1])
        self.assertEqual(self.loai(), [MO_MOI, DONG, NOI_LAI])


class ChuaChamCongTest(SuKienNguoiCase):
    def dung(self, co_mat=None, **gs):
        self.duoc, self.lan_doc = set(), 0

        def doc():
            self.lan_doc += 1
            return self.duoc
        super().dung(co_mat or doc, **gs)

    def test_du_30_giay_moi_mo(self):
        self.chay(4, hien=[1])
        self.chay(30, ten={1: "CN_A"}, hien=[2], la=[3])
        cua = [d for d in self.doi if d.su_kien.loai == "chua_cham_cong"]
        self.assertEqual(cua, [])
        self.chay(0.2, ten={1: "CN_A"})
        e = [d.su_kien for d in self.doi if d.su_kien.loai == "chua_cham_cong"][0]
        self.assertEqual((e.bat_dau, e.xac_nhan, e.ma_cong_nhan, e.diem), (4.0, 34.0, "CN_A", 0.61))
        d = e.du_lieu()
        self.assertEqual((d["loai"], d["danh_tinh"], d["ma_cong_nhan"], d["mon_thieu"], d["ket_thuc_giay"], d["chi_tiet"]["thay_cuoi_giay"]),
                         ("chua_cham_cong", "da_xac_dinh", "CN_A", [], None, 34.0))

    def test_doi_ma_theo_doi_va_ho_ngan_van_cong_don(self):
        self.chay(12, ten={1: "CN_A"})
        self.chay(9.8)
        self.chay(8.2, ten={2: "CN_A"})
        self.assertEqual(self.doi, [])
        self.chay(0.2, ten={2: "CN_A"})
        self.assertEqual((self.mot().bat_dau, self.mot().ma_theo_doi), (0.0, [2]))

    def test_ho_qua_10_giay_thi_dem_lai(self):
        self.chay(25, ten={1: "CN_A"})
        self.chay(10.2)
        self.chay(30, ten={1: "CN_A"})
        self.assertEqual(self.doi, [])
        self.chay(0.2, ten={1: "CN_A"})
        self.assertEqual(self.mot().bat_dau, 35.2)

    def test_da_cham_cong_thi_khong_tinh(self):
        self.duoc = {"CN_A"}
        self.chay(60, ten={1: "CN_A", 2: "CN_B"})
        self.assertEqual(self.mot().ma_cong_nhan, "CN_B")
        self.duoc = set()  # het duoc phep: dem tu luc nay, khong tinh thoi gian truoc do
        luc = self.giay
        self.chay(30.2, ten={1: "CN_A"})
        self.assertEqual([(e.ma_cong_nhan, e.bat_dau) for e in self.ds()], [("CN_B", 0.0), ("CN_A", luc)])

    def test_dang_dem_do_ma_cham_cong_thi_dem_lai_tu_dau(self):
        for giay, duoc in ((20, set()), (5, {"CN_A"}), (30, set())):
            self.duoc, luc = duoc, self.giay
            self.chay(giay, ten={1: "CN_A"})
        self.assertEqual(self.doi, [])
        self.chay(0.2, ten={1: "CN_A"})
        self.assertEqual(self.mot().bat_dau, luc)

    def test_cham_cong_khi_dang_mo_thi_dong(self):
        for con_thay in (True, False):  # thuong la dang di ra cong, camera phong lab khong con thay
            self.dung()
            self.chay(31, ten={1: "CN_A"})
            cuoi = self.giay - 0.2
            self.chay(3, **({"ten": {1: "CN_A"}} if con_thay else {}))
            self.duoc = {"CN_A"}
            luc = self.giay
            self.chay(5, **({"ten": {1: "CN_A"}} if con_thay else {}))
            e = self.mot()
            self.assertEqual((self.loai(), e.ly_do_dong, e.ket_thuc), ([MO_MOI, DONG], DA_CHAM_CONG, luc if con_thay else cuoi))

    def test_khong_thay_qua_10_giay_thi_dong(self):
        self.chay(31, ten={1: "CN_A"})
        cuoi = self.giay - 0.2
        self.chay(10, hien=[1])  # con nguoi do nhung mat ten: khong biet la ai
        self.assertTrue(self.mot().dang_mo)
        self.chay(0.2)
        self.assertEqual((self.mot().ly_do_dong, self.mot().ket_thuc), (MAT_DAU, cuoi))

    def test_khong_doc_duoc_gio_cong(self):
        self.duoc = None
        self.chay(60, ten={1: "CN_A"})
        self.assertEqual(self.doi, [])
        self.duoc = set()
        self.chay(0.2, ten={1: "CN_A"})  # doc lai duoc: nguoi nay da o day hon 30 giay
        self.assertEqual(self.mot().bat_dau, 0.0)
        self.duoc = None
        self.chay(30, ten={1: "CN_A"})
        self.assertTrue(self.mot().dang_mo)
        self.chay(10.4)
        self.assertEqual(self.mot().ly_do_dong, MAT_DAU)  # van dong khi khong con thay

    def test_gap_lai_trong_5_phut_thi_noi_lai(self):
        for nghi, loai in ((200, [MO_MOI, DONG, NOI_LAI]), (320, [MO_MOI, DONG, MO_MOI])):
            self.dung()
            self.chay(31, ten={1: "CN_A"})
            self.chay(nghi)
            self.chay(29.8, ten={2: "CN_A"})
            self.assertEqual(self.loai(), [MO_MOI, DONG])  # gap lai cung phai du 30 giay
            self.chay(1, ten={2: "CN_A"})
            self.assertEqual(self.loai(), loai)
        self.assertEqual(len({e.so for e in self.ds()}), 2)

    def test_da_cham_cong_roi_lai_khong_con_phien_thi_dem_lap(self):
        self.chay(31, ten={1: "CN_A"})
        for _ in range(2):  # huy phien cong hai lan
            self.duoc = {"CN_A"}
            self.chay(2, ten={1: "CN_A"})
            self.duoc = set()
            self.chay(40, ten={1: "CN_A"})
        e = self.mot()
        self.assertEqual((self.loai(), len(e.lap_lai), e.ly_do_dong), ([MO_MOI, DONG, LAP, LAP], 2, DA_CHAM_CONG))
        self.assertEqual([x["mon"] for x in e.du_lieu()["chi_tiet"]["lap_lai"]], [None, None])

    def test_chi_doc_gio_cong_khi_can(self):
        self.chay(20, hien=[1], la=[2])
        self.assertEqual(self.lan_doc, 0)
        self.chay(1, ten={1: "CN_A"})
        self.assertEqual(self.lan_doc, 5)

    def test_tat_hoac_khong_co_ham_doc_thi_khong_xet(self):
        doc = mock.Mock(side_effect=AssertionError("khong duoc goi"))
        self.dung(doc, bat_chua_cham_cong=False)
        self.chay(60, ten={1: "CN_A"})
        self.ql = QuanLySuKienNguoi(cai_dat(**SK), itertools.count(1))
        self.chay(60, ten={1: "CN_A"})
        self.assertEqual(self.doi, [])


class NoiLuuGia:
    def __init__(self):
        self.doi, self.kq = [], []

    def gio(self, giay):
        return "08:15"

    def thay_doi(self, d):
        self.doi.append(d)

    def tep(self, k):
        self.kq.append(k)

    def xong(self):
        pass


class XuLyTest(unittest.TestCase):
    """XuLySuKien voi MinhChung that: anh, clip, so su kien dung chung cho ca ba loai."""

    def setUp(self):
        tam = tempfile.TemporaryDirectory()
        self.addCleanup(tam.cleanup)
        self.tm, self.nl, self.i, self.duoc = Path(tam.name), NoiLuuGia(), 0, set()
        s = cai_dat(**{**SK, "clip_sau_giay": 1})
        self.xl = XuLySuKien(s, mc.MinhChung(self.tm, s, MatGia()), self.nl, lambda: self.duoc)
        self.addCleanup(self.xl.minh_chung.dong)

    def chay(self, giay: float, ten=None, la=False, mu=DU, doi_ten=False):
        """Ma 1 o ben trai, ma 2 (chua ro) o ben phai."""
        b = np.array([nguoi(300), nguoi(900)], np.float32)
        kq = SimpleNamespace(nguoi=[SimpleNamespace(ma=1, vi_tri=0), SimpleNamespace(ma=2, vi_tri=1)], moi_nguoi=b)
        k = np.zeros((CAO, RONG, 3), np.uint8)
        for v in b:
            x, y = tam_mat(v)
            k[y, x, 0] = 255
        for j in range(round(giay * 5)):
            dau, t = j == 0, self.i / 5
            self.xl.khung(t, k, KetQua(kq, {1: {MU: mu, AO: DU}, 2: {MU: CHUA_RO, AO: CHUA_RO}}, [], {1: ten, 2: None},
                                       [DoiDanhTinh(t, 1, ten, GAN if ten else NGHI_NGO, 0.6)] if doi_ten and dau else [],
                                       NghiNgo(frozenset(), frozenset({1, 2} if self.i == 0 else ())), {1: 0.0} if la else {}))
            self.i += 1

    def theo_loai(self) -> dict:
        return {d.su_kien.loai: d.su_kien for d in self.nl.doi if d.loai == MO_MOI}

    def tep(self) -> list:
        return sorted(p.name for p in self.tm.iterdir())

    def test_mot_nguoi_co_ca_hai_loai_so_khong_trung_loi_nhac_khong_co_anh(self):
        with mock.patch.object(self.xl.minh_chung, "mo", wraps=self.xl.minh_chung.mo) as mo:
            self.chay(40, "CN_A", mu=THIEU, doi_ten=True)
        ds = self.theo_loai()
        self.assertEqual({k: (e.so, e.ma_cong_nhan) for k, e in ds.items()}, {"thieu_bao_ho": (1, "CN_A"), "chua_cham_cong": (2, "CN_A")})
        self.assertEqual([c.args[0] for c in mo.call_args_list], [1])
        self.duoc = {"CN_A"}
        self.chay(1, "CN_A", mu=THIEU)
        self.assertEqual((ds["chua_cham_cong"].ly_do_dong, ds["thieu_bao_ho"].dang_mo), (DA_CHAM_CONG, True))
        self.xl.dong()
        self.assertEqual(self.tep(), ["su_kien_001.jpg", "su_kien_001.mp4"])
        self.assertEqual({k.so for k in self.nl.kq}, {1})

    def test_nguoi_la_thieu_mu_co_hai_su_kien_deu_co_anh_dung_chu_dung_nguoi(self):
        with mock.patch.object(mc, "o_chu", wraps=mc.o_chu) as chu, \
                mock.patch.object(mc, "lam_mo_nguoi_khac", wraps=mc.lam_mo_nguoi_khac) as mo_mat:
            self.chay(8, la=True, mu=THIEU)
            self.xl.dong()
        self.assertEqual({k: e.so for k, e in self.theo_loai().items()}, {"nguoi_la": 1, "thieu_bao_ho": 2})
        self.assertEqual({c.args[0] for c in chu.call_args_list}, {"Người lạ", "Chưa rõ danh tính  Thiếu: mũ", "08:15"})
        self.assertEqual([(len(c.args[1]), c.args[2]) for c in mo_mat.call_args_list], [(2, 0)] * 2)  # nguoi 2 van bi lam mo
        self.assertEqual(self.tep(), [f"su_kien_00{i}.{d}" for i in (1, 2) for d in ("jpg", "mp4")])
        self.assertEqual({e.ly_do_dong for e in self.theo_loai().values()}, {"dung_chuong_trinh"})

    def test_don_ten_anh_theo_su_kien_dang_giu_cua_ca_hai_bo(self):
        self.chay(2, la=True)
        self.assertEqual(self.xl._ten_anh, {1: None})
        self.chay(25)
        self.assertEqual(self.theo_loai()["nguoi_la"].ly_do_dong, KHONG_RO_MAT)
        self.chay(5, mu=THIEU)  # thay doi moi trong 60 giay: su kien nguoi la con co the noi lai
        self.assertEqual(set(self.xl._ten_anh), {1, 2})
        self.chay(60)
        self.chay(5, mu=DU)
        self.chay(5, mu=THIEU)
        self.assertEqual(set(self.xl._ten_anh), {2})

    def test_mat_hinh_dong_ca_ba_loai(self):
        self.chay(35, "CN_A", mu=THIEU, doi_ten=True)
        self.xl.dong_su_kien(self.i / 5, MAT_HINH)
        self.assertEqual({k: e.ly_do_dong for k, e in self.theo_loai().items()}, {"thieu_bao_ho": MAT_HINH, "chua_cham_cong": MAT_HINH})


class ScriptTest(ScriptGoc):
    """scripts/xem_giam_sat.py: main() that, video 2 giay chi co mot nguoi la A. Chi chay cac test khai bao o day."""
    RUT = {"cua_so_giay": 0.4, "so_khung_hop_le_toi_thieu": 2, "phu_cua_so": 0.5, "xac_nhan_thieu_giay": 0.4, "nguoi_la_toi_thieu_giay": 1.0,
           "nguoi_la_so_lan": 3, "chua_cham_cong_giay": 0.6}

    def chay_thu(self, *tham_so) -> tuple[str, list[dict], list[str]]:
        with tempfile.TemporaryDirectory() as t, mock.patch("test_danh_tinh.GS", {**SK, **self.RUT}), \
                mock.patch("test_danh_tinh.MatGia", MatRo), \
                mock.patch("src.face.face_detector.face_detector_from_settings", lambda s: MatRo()):
            ra = self.chay_script(Path(t), "--nhan-ten", "--su-kien", *tham_so, doc_mau=lambda s: {k: v * 0.98765 for k, v in MAU.items()})
            tm = next(Path(t).glob("kq/*/su_kien"))
            with open(tm / "danh_sach.csv", encoding="utf-8-sig", newline="") as f:
                ds = list(csv.DictReader(f))
            chu = ra + "".join(p.read_text(encoding="utf-8-sig") for p in tm.iterdir() if p.suffix in (".csv", ".json"))
            for x in ("0.98", "array", "[[", "vector"):
                self.assertNotIn(x, chu)
            return ra, ds, sorted(p.name for p in tm.iterdir() if p.suffix in (".jpg", ".mp4"))

    def test_lenh_cu_khong_co_hai_loai_moi(self):
        ra, ds, _ = self.chay_thu()
        self.assertEqual([(d["loai"], d["ma_cong_nhan"]) for d in ds], [("thieu_bao_ho", "CN_A")])
        self.assertIn("Mẫu khuôn mặt: CN_A, CN_B", ra)
        self.assertIn("Thiếu bảo hộ: 1. Người lạ: 0 (bỏ vì vượt giới hạn mỗi phút: 0). Chưa chấm công: 0.", ra)

    def test_bo_mau_dong_vai_nguoi_la(self):
        ra, ds, tep = self.chay_thu("--bo-mau", "cn_a")
        self.assertEqual(Counter(d["loai"] for d in ds), {"thieu_bao_ho": 1, "nguoi_la": 1})
        la = next(d for d in ds if d["loai"] == "nguoi_la")
        self.assertEqual((la["danh_tinh"], la["ma_cong_nhan"], la["mon_thieu"], la["ly_do_dong"]), ("chua_ro", "", "", "dung_chuong_trinh"))
        self.assertIn("Mẫu khuôn mặt: CN_B\n", ra)
        self.assertIn(f"MỞ sự kiện {la['so']}: Người lạ\n", ra)
        self.assertEqual(len(tep), 4)

    def test_co_mat(self):
        ra, ds, tep = self.chay_thu("--co-mat", "CN_B")
        self.assertEqual([(d["loai"], d["ma_cong_nhan"], d["anh"], d["clip"]) for d in ds if d["loai"] == "chua_cham_cong"],
                         [("chua_cham_cong", "CN_A", "", "")])
        self.assertIn(": CN_A, chưa chấm công\n", ra)
        self.assertEqual(len(tep), 2)  # chi cua su kien thieu bao ho
        self.assertIn("Chưa chấm công: 0.", self.chay_thu("--co-mat", "CN_A,CN_B")[0])
        self.assertIn("Chưa chấm công: 1.", self.chay_thu("--co-mat", "")[0])

    def test_tham_so_sai_thi_bao(self):
        for tham_so, cau in ((("--nhan-ten", "--bo-mau", "CN_A,CN9"), "CN9"), (("--nhan-ten", "--su-kien", "--co-mat", "CN9"), "CN9"),
                             (("--nhan-ten", "--bo-mau", "CN_A,CN_B"), "bỏ hết mẫu")):
            with self.subTest(tham_so=tham_so), tempfile.TemporaryDirectory() as t, self.assertRaises(SystemExit) as e:
                self.chay_script(Path(t), *tham_so, doc_mau=lambda s: dict(MAU))
            self.assertIn(cau, str(e.exception.code))
        for tham_so in (("--bo-mau", "CN_A"), ("--nhan-ten", "--co-mat", "CN_A")):
            with self.subTest(tham_so=tham_so), self.assertRaises(SystemExit) as e:
                self.chay_script(Path("khong_dung"), *tham_so, doc_mau=None)
            self.assertEqual(e.exception.code, 2)


for _t in [t for t in dir(ScriptGoc) if t.startswith("test_")]:
    setattr(ScriptTest, _t, None)  # khong chay lai test cua test_danh_tinh.py
for _c in ("ScriptGoc", "DanhTinhCase", "KhuonMatCase", "SuKienNguoiCase"):
    del globals()[_c]

if __name__ == "__main__":
    unittest.main()
