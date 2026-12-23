"""Test DA3 ho so an toan va dieu kien vao lam (prompt_dai_tu/PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 6; DE_TAI_DO_AN.md
muc 6.3; docs/NGHIEP_VU_HO_SO_AN_TOAN.md).

H1  Nhom 3, the nhom 3 con han 60 ngay, kham con han -> xanh.
H2  The con 10 ngay -> vang, cau "con 10 ngay".
H3  The het han hom qua -> do.
H4  The het han dung ngay xet -> con han (tinh ca ngay het han).
H5  Hai the cung loai, mot het han mot con han -> theo the het han muon nhat.
H6  The bi thu hoi -> coi nhu khong co.
H7  Nhom 4, chi co the nhom 3 -> do "Chua co chung chi ... nhom 4".
H8  Nhom 1, khong loai nao ap dung -> khong xet chung chi.
H9  Kham 01/06, kham_6_thang -> han 01/12; xet 02/12 -> do, ly do nhay cam.
H10 Kham moi nhat khong_du -> do.
H11 bat_buoc_kham_suc_khoe = false -> khong xet kham.
H12 Cong, do, chan -> khong_ghi, khong_du_dieu_kien, cau khong lo suc khoe.
H13 Cong, do, canh_bao -> ghi_vao, co thong_bao_phu, co canh_bao_dieu_kien.
H14 Cong, luot RA cua nguoi do + chan -> van ghi_ra.
H15 Sua chung chi roi quet ngay -> dem duoc xoa, ket qua moi.
H16 Migration: hai to cung contractor "Cty A", mot to rong -> 1 nha thau gan 2 to; cot contractor con; downgrade duoc.
H17 Ban chi huy goi API suc khoe -> 403; danh sach cong nhan: ly do suc khoe o dang chung.
H18 Viec can xu ly: the sap het han, kham qua han, theo vai tro (khong co quyen -> khong thay muc suc khoe).
H19 danh_gia_nhieu 50 cong nhan -> so truy van co dinh.
H20 Kiem tra du lieu (ngay sai, tep sai loai, hop dong chong) -> 400 dung cau.
H21 Su kien WebSocket, ppe_checks.detail, log -> khong co ket luan suc khoe.
H22 Doi kham_6_thang -> tinh lai ngay kham tiep cua lan kham moi nhat, xoa dem, ghi nhat ky (quyet dinh duyet DA3).
"""
import json
import logging
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import TEST_DB, add_worker, reset_db, vn  # noqa: E402
from sqlalchemy import event, inspect, select, text  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, PhanQuyenCase  # noqa: E402

from app.db import Database, utcnow  # noqa: E402
from app.models import ChungChi, KhamSucKhoe, LoaiChungChi, NhatKyHeThong, PpeCheck, User, Worker  # noqa: E402
from app.phien_ban_csdl import ha_cap, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import bao_cao, dieu_kien as dk, ho_so  # noqa: E402

NGAY = date(2026, 10, 6)
CFG = {"che_do": "canh_bao", "bao_truoc_ngay": 30, "bat_buoc_kham_suc_khoe": True, "bat_buoc_hop_dong": False}
L3 = SimpleNamespace(id=1, ten="Huấn luyện an toàn, vệ sinh lao động nhóm 3 (thẻ an toàn)", ten_ngan="Thẻ an toàn nhóm 3",
                     nhom_ap_dung=[3], thoi_han_thang=24, dang_dung=True)
L4 = SimpleNamespace(id=2, ten="Huấn luyện an toàn, vệ sinh lao động nhóm 4", ten_ngan="Huấn luyện an toàn nhóm 4",
                     nhom_ap_dung=[4], thoi_han_thang=12, dang_dung=True)
CHU_SUC_KHOE = ("khám", "Khám", "sức khoẻ", '"khong_du"', "không đủ", "kham_")  # khong duoc lo o cong / detail / log
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def the(loai=L3, het=None, cap=date(2025, 1, 1), trang_thai=dk.HIEU_LUC, id=None):
    return SimpleNamespace(id=id, loai_id=loai.id, ngay_cap=cap, ngay_het_han=het, trang_thai=trang_thai)


def kham(ngay_kham, ngay_tiep, ket_luan=dk.DU, id=None):
    return SimpleNamespace(id=id, ngay_kham=ngay_kham, ngay_kham_tiep=ngay_tiep, ket_luan=ket_luan)


KHAM_TOT = kham(NGAY - timedelta(days=30), NGAY + timedelta(days=300))


def ho(nhom=3, chung_chi=(), kham_ds=(KHAM_TOT,), hop_dong=()):
    return dk.HoSo(nhom, [L3, L4], list(chung_chi), list(kham_ds), list(hop_dong))


class DanhGiaTest(unittest.TestCase):
    """H1-H11: ham thuan danh_gia (khong CSDL)."""

    def test_h1_con_han_60_ngay_kham_con_han_xanh(self):
        kq = dk.danh_gia(ho(chung_chi=[the(het=NGAY + timedelta(days=60))]), NGAY, CFG)
        self.assertEqual((kq.mau, kq.ly_do, kq.han_gan_nhat), (dk.XANH, [], None))

    def test_h2_con_10_ngay_vang(self):
        kq = dk.danh_gia(ho(chung_chi=[the(het=NGAY + timedelta(days=10))]), NGAY, CFG)
        self.assertEqual(kq.mau, dk.VANG)
        self.assertEqual([x.ma for x in kq.ly_do], [dk.CHUNG_CHI_SAP_HET_HAN])
        self.assertEqual(kq.ly_do[0].cau, "Thẻ an toàn nhóm 3 còn 10 ngày (hết hạn 16/10/2026)")
        self.assertIn("còn 10 ngày", kq.ly_do[0].cau)
        self.assertEqual(kq.han_gan_nhat, date(2026, 10, 16))
        self.assertEqual(dk.danh_gia(ho(chung_chi=[the(het=NGAY + timedelta(days=31))]), NGAY, CFG).mau, dk.XANH)

    def test_h3_het_han_hom_qua_do(self):
        kq = dk.danh_gia(ho(chung_chi=[the(het=NGAY - timedelta(days=1))]), NGAY, CFG)
        self.assertEqual(kq.mau, dk.DO)
        self.assertEqual([(x.ma, x.cau) for x in kq.ly_do],
                         [(dk.CHUNG_CHI_HET_HAN, "Thẻ an toàn nhóm 3 hết hạn ngày 05/10/2026")])

    def test_h4_het_han_dung_ngay_xet_con_han(self):
        kq = dk.danh_gia(ho(chung_chi=[the(het=NGAY)]), NGAY, CFG)
        self.assertNotEqual(kq.mau, dk.DO)  # con han ca ngay het han; con 0 ngay -> vang
        self.assertEqual(kq.mau, dk.VANG)
        self.assertEqual(kq.ly_do[0].cau, "Thẻ an toàn nhóm 3 hết hạn hôm nay (06/10/2026)")
        self.assertEqual(dk.danh_gia(ho(chung_chi=[the(het=NGAY)]), NGAY + timedelta(days=1), CFG).mau, dk.DO)

    def test_h5_hai_the_theo_the_het_han_muon_nhat(self):
        cu, moi = the(het=NGAY - timedelta(days=200)), the(het=NGAY + timedelta(days=100))
        self.assertEqual(dk.danh_gia(ho(chung_chi=[cu, moi]), NGAY, CFG).mau, dk.XANH)
        self.assertEqual(dk.danh_gia(ho(chung_chi=[moi, cu]), NGAY, CFG).mau, dk.XANH)
        # hai the con han: the het han som (10 ngay) khong lam vang vi the kia con 100 ngay
        gan = the(het=NGAY + timedelta(days=10))
        self.assertEqual(dk.danh_gia(ho(chung_chi=[gan, moi]), NGAY, CFG).mau, dk.XANH)
        # hai the deu het han: ngay het han muon nhat
        kq = dk.danh_gia(ho(chung_chi=[cu, the(het=NGAY - timedelta(days=3))]), NGAY, CFG)
        self.assertEqual(kq.ly_do[0].cau, "Thẻ an toàn nhóm 3 hết hạn ngày 03/10/2026")

    def test_h6_the_thu_hoi_coi_nhu_khong_co(self):
        kq = dk.danh_gia(ho(chung_chi=[the(het=NGAY + timedelta(days=300), trang_thai=dk.THU_HOI)]), NGAY, CFG)
        self.assertEqual(kq.mau, dk.DO)
        self.assertEqual([(x.ma, x.cau) for x in kq.ly_do], [(dk.THIEU_CHUNG_CHI, "Chưa có chứng chỉ: Thẻ an toàn nhóm 3")])
        # the cap sau ngay xet cung chua tinh
        kq = dk.danh_gia(ho(chung_chi=[the(cap=NGAY + timedelta(days=1), het=NGAY + timedelta(days=700))]), NGAY, CFG)
        self.assertEqual(kq.ly_do[0].ma, dk.THIEU_CHUNG_CHI)

    def test_h7_nhom_4_chi_co_the_nhom_3(self):
        kq = dk.danh_gia(ho(nhom=4, chung_chi=[the(L3, het=NGAY + timedelta(days=300))]), NGAY, CFG)
        self.assertEqual(kq.mau, dk.DO)
        self.assertEqual(len(kq.ly_do), 1)
        self.assertTrue(kq.ly_do[0].cau.startswith("Chưa có chứng chỉ"))
        self.assertTrue(kq.ly_do[0].cau.endswith("nhóm 4"))
        self.assertEqual(kq.ly_do[0].loai_id, L4.id)

    def test_h8_nhom_1_khong_xet_chung_chi(self):
        kq = dk.danh_gia(ho(nhom=1), NGAY, CFG)
        self.assertEqual((kq.mau, kq.ly_do), (dk.XANH, []))
        self.assertEqual(dk.danh_gia(ho(nhom=1, chung_chi=[the(het=NGAY - timedelta(days=5))]), NGAY, CFG).mau, dk.XANH)

    def test_h9_kham_6_thang_qua_han_do_nhay_cam(self):
        ngay_kham = date(2026, 6, 1)
        tiep = ho_so.han_kham_tiep(SimpleNamespace(kham_6_thang=True), ngay_kham)
        self.assertEqual(tiep, date(2026, 12, 1))
        self.assertEqual(ho_so.han_kham_tiep(SimpleNamespace(kham_6_thang=False), ngay_kham), date(2027, 6, 1))
        hs = ho(nhom=1, kham_ds=[kham(ngay_kham, tiep)])
        kq = dk.danh_gia(hs, date(2026, 12, 2), CFG)
        self.assertEqual(kq.mau, dk.DO)
        self.assertEqual([(x.ma, x.nhay_cam) for x in kq.ly_do], [(dk.KHAM_QUA_HAN, True)])
        self.assertEqual(dk.danh_gia(hs, date(2026, 12, 1), CFG).mau, dk.VANG)  # dung han: chua qua han
        self.assertTrue(all(x.nhay_cam for x in dk.danh_gia(hs, date(2026, 12, 1), CFG).ly_do))
        # cau o cong khong lo suc khoe
        cau = dk.cau_chan(kq, "Nguyễn Văn An")
        self.assertEqual(cau, "Nguyễn Văn An: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công")
        self.assertEqual(dk.chi_tiet_luu(kq), {"mau": dk.DO, "ly_do": [dk.MA_SUC_KHOE]})

    def test_h10_kham_moi_nhat_khong_du_do(self):
        cu = kham(date(2026, 1, 5), date(2027, 1, 5))
        moi = kham(date(2026, 9, 1), date(2027, 9, 1), ket_luan=dk.KHONG_DU)
        kq = dk.danh_gia(ho(nhom=1, kham_ds=[cu, moi]), NGAY, CFG)
        self.assertEqual((kq.mau, [x.ma for x in kq.ly_do]), (dk.DO, [dk.KHAM_KHONG_DU]))
        self.assertTrue(kq.ly_do[0].nhay_cam)
        # khong_du truoc, lan kham moi nhat du -> khong do
        cu2 = kham(date(2026, 1, 5), date(2027, 1, 5), ket_luan=dk.KHONG_DU)
        moi2 = kham(date(2026, 9, 1), date(2027, 9, 1))
        self.assertEqual(dk.danh_gia(ho(nhom=1, kham_ds=[cu2, moi2]), NGAY, CFG).mau, dk.XANH)
        # lan kham sau ngay xet chua tinh
        sau = kham(NGAY + timedelta(days=2), NGAY + timedelta(days=400))
        self.assertEqual(dk.danh_gia(ho(nhom=1, kham_ds=[sau]), NGAY, CFG).ly_do[0].ma, dk.KHAM_CHUA_CO)

    def test_h11_khong_bat_buoc_kham(self):
        self.assertEqual(dk.danh_gia(ho(nhom=1, kham_ds=[]), NGAY, CFG).ly_do[0].ma, dk.KHAM_CHUA_CO)
        kq = dk.danh_gia(ho(nhom=1, kham_ds=[]), NGAY, {**CFG, "bat_buoc_kham_suc_khoe": False})
        self.assertEqual((kq.mau, kq.ly_do), (dk.XANH, []))

    def test_hop_dong_va_thu_tu_ly_do(self):
        cfg = {**CFG, "bat_buoc_hop_dong": True}
        hd = lambda bd, kt: SimpleNamespace(ngay_bat_dau=bd, ngay_ket_thuc=kt)  # noqa: E731
        self.assertEqual(dk.danh_gia(ho(nhom=1), NGAY, cfg).ly_do[0].cau, "Chưa có hợp đồng lao động còn hiệu lực")
        kq = dk.danh_gia(ho(nhom=1, hop_dong=[hd(date(2025, 1, 1), date(2026, 9, 30))]), NGAY, cfg)
        self.assertEqual((kq.mau, kq.ly_do[0].cau), (dk.DO, "Hợp đồng hết hạn ngày 30/09/2026"))
        kq = dk.danh_gia(ho(nhom=1, hop_dong=[hd(date(2026, 1, 1), date(2026, 10, 20))]), NGAY, cfg)
        self.assertEqual((kq.mau, kq.ly_do[0].cau), (dk.VANG, "Hợp đồng còn 14 ngày (hết hạn 20/10/2026)"))
        noi_tiep = [hd(date(2026, 1, 1), date(2026, 10, 20)), hd(date(2026, 10, 21), None)]
        self.assertEqual(dk.danh_gia(ho(nhom=1, hop_dong=noi_tiep), NGAY, cfg).mau, dk.XANH)
        # do truoc vang; cau cong cu the khi khong co ly do suc khoe
        kq = dk.danh_gia(ho(nhom=3, chung_chi=[the(het=NGAY + timedelta(days=5))], hop_dong=[]), NGAY, cfg)
        self.assertEqual([x.muc for x in kq.ly_do], [dk.DO, dk.VANG])
        self.assertEqual(dk.cau_chan(kq, "An"), "An: chưa có hợp đồng lao động còn hiệu lực. Chưa ghi công, mời gặp "
                                                "cán bộ an toàn")


class HoSoCase(PhanQuyenCase):
    """PhanQuyenCase (6 vai tro, to 1: Binh, to 2: Cuong, An khong to) + danh muc nhom 3 / nhom 4."""

    def setUp(self):
        super().setUp()
        self.dk_cfg = self.app.state.settings["dieu_kien"]
        self.dk_cfg.update(che_do="canh_bao", bao_truoc_ngay=30, bat_buoc_kham_suc_khoe=True, bat_buoc_hop_dong=False)
        with self.app.state.db.session() as s:
            ho_so.khoi_tao_danh_muc(s)
            self.l3, self.l4 = self._loai(s)

    @staticmethod
    def _loai(s):
        ds = {tuple(lo.nhom_ap_dung): lo.id for lo in s.scalars(select(LoaiChungChi))}
        return ds[(3,)], ds[(4,)]

    def them_cc(self, worker_id, loai_id, ngay_cap, ngay_het_han=None, status=201):
        r = self.client.post(f"/api/cong-nhan/{worker_id}/chung-chi",
                             json={"loai_id": loai_id, "so_hieu": "AT-01", "ngay_cap": ngay_cap.isoformat(),
                                   "ngay_het_han": ngay_het_han.isoformat() if ngay_het_han else None})
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def them_kham(self, worker_id, ngay_kham, ngay_tiep=None, ket_luan="du", status=201):
        r = self.client.post(f"/api/cong-nhan/{worker_id}/suc-khoe",
                             json={"ngay_kham": ngay_kham.isoformat(), "ket_luan": ket_luan, "noi_kham": "Phòng khám A",
                                   "ngay_kham_tiep": ngay_tiep.isoformat() if ngay_tiep else None})
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def quet(self, t, face_index=0) -> dict:
        return self.add_check(t, face_index=face_index)

    def doc_detail(self, check_id: int) -> dict:
        with self.app.state.db.session() as s:
            return s.get(PpeCheck, check_id).detail


class CongTest(HoSoCase):
    """H12-H15, H21: luot o cong (xu_ly_luot) voi cau hinh dieu_kien."""

    def test_h12_do_chan_khong_ghi_cau_khong_lo_suc_khoe(self):
        self.dang_nhap(NS)
        self.them_cc(self.an_id, self.l4, date(2026, 9, 1))  # chung chi du, chi thieu kham (nhay cam)
        self.dk_cfg["che_do"] = "chan"
        ev = self.quet(vn(6, 7, 0))
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"], ev["mau"]), ("khong_ghi", "khong_du_dieu_kien", "do"))
        self.assertEqual(ev["thong_bao"], "Nguyễn Văn An: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công")
        self.assertIsNone(ev["thong_bao_phu"])
        self.assertFalse(ev["canh_bao_dieu_kien"])
        for chu in CHU_SUC_KHOE:
            self.assertNotIn(chu, json.dumps(ev, ensure_ascii=False))
        self.assertEqual(self.doc_detail(ev["id"])["dieu_kien"], {"mau": "do", "ly_do": [dk.MA_SUC_KHOE]})
        # chi thieu chung chi (khong nhay cam) -> cau cu the
        with self.app.state.db.session() as s:
            s.add(KhamSucKhoe(worker_id=self.an_id, ngay_kham=date(2026, 9, 1), ket_luan="du",
                              ngay_kham_tiep=date(2027, 9, 1)))
            s.commit()
            for cc in s.scalars(select(ChungChi)):
                s.delete(cc)
            s.commit()
            dk.xoa_dem(s, self.an_id)
        ev = self.quet(vn(6, 7, 5))
        self.assertEqual(ev["hanh_dong"], "khong_ghi")
        self.assertEqual(ev["thong_bao"], "Nguyễn Văn An: chưa có chứng chỉ: Huấn luyện an toàn nhóm 4. Chưa ghi công, "
                                          "mời gặp cán bộ an toàn")
        self.assertEqual(self.doc_detail(ev["id"])["dieu_kien"], {"mau": "do", "ly_do": [dk.THIEU_CHUNG_CHI]})

    def test_h13_do_canh_bao_van_ghi_vao_co_nhac(self):
        ev = self.quet(vn(6, 7, 0))  # An: khong chung chi, khong kham -> do; mac dinh canh_bao
        self.assertEqual((ev["hanh_dong"], ev["mau"], ev["mau_dieu_kien"]), ("ghi_vao", "xanh", "do"))
        self.assertTrue(ev["canh_bao_dieu_kien"])
        self.assertEqual(ev["thong_bao_phu"], "Hồ sơ an toàn chưa đủ, mời gặp cán bộ")  # co ly do suc khoe -> cau chung
        self.assertEqual(self.doc_detail(ev["id"])["dieu_kien"]["mau"], "do")
        # vang (the con 10 ngay, da kham) -> van ghi vao, dong nhac neu han
        self.dang_nhap(NS)
        self.them_cc(self.binh_id, self.l4, date(2025, 10, 16), date(2026, 10, 16))
        self.them_kham(self.binh_id, date(2026, 9, 1))
        ev = self.quet(vn(6, 7, 0), face_index=1)
        self.assertEqual((ev["hanh_dong"], ev["mau_dieu_kien"]), ("ghi_vao", "vang"))
        self.assertTrue(ev["canh_bao_dieu_kien"])
        self.assertEqual(ev["thong_bao_phu"], "Huấn luyện an toàn nhóm 4 còn 10 ngày (hết hạn 16/10/2026)")
        # xanh -> khong dai vang
        self.them_cc(self.cuong_id, self.l4, date(2026, 9, 1))
        self.them_kham(self.cuong_id, date(2026, 9, 1))
        ev = self.quet(vn(6, 7, 0), face_index=2)
        self.assertEqual((ev["hanh_dong"], ev["mau_dieu_kien"], ev["canh_bao_dieu_kien"], ev["thong_bao_phu"]),
                         ("ghi_vao", "xanh", False, None))

    def test_h14_luot_ra_cua_nguoi_do_van_ghi_ra(self):
        self.dk_cfg["bat_buoc_kham_suc_khoe"] = False
        with self.app.state.db.session() as s:
            s.get(Worker, self.an_id).nhom_huan_luyen = 1  # khong loai nao ap dung -> xanh
            s.commit()
        self.assertEqual(self.quet(vn(6, 7, 0))["hanh_dong"], "ghi_vao")
        self.dk_cfg.update(che_do="chan", bat_buoc_kham_suc_khoe=True)  # gio An do (chua kham), che do chan
        ev = self.quet(vn(6, 17, 0))
        self.assertEqual((ev["hanh_dong"], ev["huong"]), ("ghi_ra", "ra"))
        self.assertNotIn("dieu_kien", self.doc_detail(ev["id"]))  # luot RA khong xet dieu kien

    def test_h15_sua_chung_chi_roi_quet_ngay(self):
        self.dk_cfg.update(che_do="chan", bat_buoc_kham_suc_khoe=False)
        self.dang_nhap(NS)
        cc = self.them_cc(self.an_id, self.l4, date(2025, 1, 1), date(2025, 12, 31))  # da het han
        ev = self.quet(vn(6, 7, 0))
        self.assertEqual(ev["hanh_dong"], "khong_ghi")
        self.assertIn("hết hạn ngày 31/12/2025", ev["thong_bao"])
        dem = self.app.state.db.bo_nho_dem["dieu_kien"]
        self.assertTrue(any(k[0] == self.an_id for k in dem))
        r = self.client.patch(f"/api/chung-chi/{cc['id']}", json={"ngay_het_han": "2027-01-01"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(any(k[0] == self.an_id for k in dem))  # dem cua An da xoa
        self.assertEqual(self.quet(vn(6, 7, 5))["hanh_dong"], "ghi_vao")
        self.assertEqual(self.quet(vn(6, 17, 0))["hanh_dong"], "ghi_ra")
        # thu hoi -> lan VAO sau (ngay khac) bi chan ngay
        r = self.client.post(f"/api/chung-chi/{cc['id']}/thu-hoi", json={"ly_do": "Cấp sai"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["trang_thai"], dk.THU_HOI)
        self.assertEqual(self.quet(vn(7, 7, 0))["hanh_dong"], "khong_ghi")

    def test_h21_su_kien_detail_log_khong_co_ket_luan_suc_khoe(self):
        self.dang_nhap(NS)
        bat = []

        class Bat(logging.Handler):
            def emit(self, record):
                bat.append(record.getMessage())

        h = Bat(level=logging.DEBUG)
        goc = logging.getLogger()
        muc_cu = goc.level
        goc.addHandler(h)
        goc.setLevel(logging.DEBUG)
        self.addCleanup(goc.removeHandler, h)
        self.addCleanup(goc.setLevel, muc_cu)
        self.them_cc(self.an_id, self.l4, date(2026, 9, 1))
        k = self.them_kham(self.an_id, date(2026, 9, 1), ket_luan="khong_du")
        self.client.patch(f"/api/suc-khoe/{k['id']}", json={"ghi_chu": "Huyết áp cao, tái khám"})
        evs = [self.quet(vn(6, 7, 0))]
        self.assertEqual(self.quet(vn(6, 17, 0))["hanh_dong"], "ghi_ra")
        self.dk_cfg["che_do"] = "chan"
        with self.app.state.db.session() as s:
            dk.xoa_dem(s)
        evs.append(self.quet(vn(7, 7, 0)))
        self.assertEqual([e["hanh_dong"] for e in evs], ["ghi_vao", "khong_ghi"])
        for ev in evs:
            noi_dung = json.dumps(ev, ensure_ascii=False)
            detail = json.dumps(self.doc_detail(ev["id"]), ensure_ascii=False)
            for chu in CHU_SUC_KHOE + ("Huyết áp",):
                self.assertNotIn(chu, noi_dung)
                self.assertNotIn(chu, detail)
        with self.app.state.db.session() as s:
            nk = [(x.hanh_dong, x.gia_tri_cu, x.gia_tri_moi) for x in s.scalars(
                select(NhatKyHeThong).where(NhatKyHeThong.doi_tuong == "kham_suc_khoe"))]
        self.assertEqual(nk, [("them_kham_suc_khoe", None, "CN001: đã thêm bản ghi khám sức khoẻ"),
                              ("sua_kham_suc_khoe", None, "CN001: đã sửa bản ghi khám sức khoẻ")])
        for dong in bat:
            for chu in ('"khong_du"', "không đủ", "Không đủ", "Huyết áp"):
                self.assertNotIn(chu, dong)


class ApiTest(HoSoCase):
    """H17, H18, H20 + nha thau, tep scan, danh muc."""

    def test_h17_ban_chi_huy_suc_khoe_403_ly_do_chung(self):
        self.dang_nhap(NS)
        self.them_cc(self.binh_id, self.l4, date(2026, 9, 1))
        self.them_kham(self.binh_id, date(2025, 1, 10), date(2025, 7, 10))  # qua han
        self.dang_nhap(BCH)
        for r in (self.client.get(f"/api/cong-nhan/{self.binh_id}/suc-khoe"),
                  self.client.post(f"/api/cong-nhan/{self.binh_id}/suc-khoe",
                                   json={"ngay_kham": "2026-09-01", "ket_luan": "du"})):
            self.assertEqual(r.status_code, 403, r.text)
        ds = {w["code"]: w for w in self.client.get("/api/cong-nhan").json()["ds"]}
        binh = ds["CN002"]["dieu_kien"]
        self.assertEqual(binh, {"mau": "do", "ly_do": [{"ma": dk.MA_SUC_KHOE, "cau": "Hồ sơ sức khoẻ cần cập nhật",
                                                        "muc": "do", "han": None}]})
        self.assertIsNone(ds["CN002"]["kham_6_thang"])
        r = self.client.get(f"/api/cong-nhan/{self.binh_id}/dieu-kien")
        self.assertEqual(r.json()["ly_do"], binh["ly_do"])
        self.assertNotIn("Khám", r.text)
        self.dang_nhap(NS)  # nhan su xem duoc chi tiet
        ds = {w["code"]: w for w in self.client.get("/api/cong-nhan").json()["ds"]}
        self.assertEqual([x["cau"] for x in ds["CN002"]["dieu_kien"]["ly_do"]],
                         ["Khám sức khoẻ quá hạn (hạn 10/07/2025)"])
        self.assertIs(ds["CN002"]["kham_6_thang"], False)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.binh_id}/suc-khoe").status_code, 200)
        # loc theo dieu kien
        do = {w["code"] for w in self.client.get("/api/cong-nhan?dieu_kien=do").json()["ds"]}
        self.assertEqual(do, {"CN001", "CN002", "CN003"})
        # bao ve: xem dieu kien (dang chung), khong xem suc khoe
        self.dang_nhap(BV)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.binh_id}/suc-khoe").status_code, 403)

    def test_h18_viec_can_xu_ly_theo_vai_tro(self):
        hn = self.hom_nay
        self.dang_nhap(NS)
        self.them_cc(self.binh_id, self.l4, hn - timedelta(days=355), hn + timedelta(days=10))  # sap het han
        self.them_kham(self.binh_id, hn - timedelta(days=30))
        self.them_cc(self.cuong_id, self.l4, hn - timedelta(days=30))
        self.them_kham(self.cuong_id, hn - timedelta(days=400), hn - timedelta(days=35))  # qua han
        r = self.client.post(f"/api/cong-nhan/{self.an_id}/nghi-viec")  # chi xet nguoi dang lam
        self.assertEqual(r.status_code, 200, r.text)

        def viec(vt):
            self.dang_nhap(vt)
            r = self.client.get("/api/viec-can-xu-ly")
            if r.status_code != 200:
                return r.status_code
            return sorted((x["loai"], x["ma"]) for x in r.json()["ds"])

        tat_ca = [("chung_chi_sap_het_han", "CN002"), ("kham_qua_han", "CN003")]
        self.assertEqual(viec(NS), tat_ca)
        self.assertEqual(viec(QT), tat_ca)
        # quyet dinh duyet DA3: muc chung chi cho nguoi co chung_chi.xem (to truong: to minh), muc kham chi suc_khoe.chi_tiet
        chi_cc = [("chung_chi_sap_het_han", "CN002")]
        self.assertEqual(viec(BCH), chi_cc)
        self.assertEqual(viec(TT), chi_cc)  # to 1: Binh
        self.assertEqual(viec(GS), chi_cc)
        self.assertEqual(viec(BV), 403)
        with self.app.state.db.session() as s:  # to truong to 2 (Cuong): chung chi Cuong con han, kham qua han -> khong co
            s.add(User(username="tt2", password_hash=s.get(User, self.ids[TT]).password_hash, full_name="Tổ trưởng 2",
                       role=TT, is_active=True, team_id=self.t2))
            s.commit()
        self.assertEqual(viec("tt2"), [])
        self.dang_nhap(NS)
        muc = {x["loai"]: x for x in self.client.get("/api/viec-can-xu-ly").json()["ds"]}
        self.assertEqual((muc["chung_chi_sap_het_han"]["tab"], muc["chung_chi_sap_het_han"]["han"],
                          muc["kham_qua_han"]["tab"]),
                         ("ho-so-an-toan", (hn + timedelta(days=10)).isoformat(), "suc-khoe"))
        # giam sat an toan (co chung_chi.sua, khong co suc_khoe.chi_tiet): muc chung chi, KHONG muc suc khoe
        with self.app.state.db.session() as s:
            gs = s.get(User, self.ids[GS])
            ds = bao_cao.viec_can_xu_ly(s, self.app.state.settings["attendance"], utcnow(), nguoi_xem=gs,
                                        dk_cfg=self.dk_cfg)
            self.assertEqual(sorted((x["loai"], x["ma"]) for x in ds), chi_cc)
        # tong quan cua giam sat an toan: khong co so lieu cham cong / luot cong, co dieu kien va Viec can xu ly
        self.dang_nhap(GS)
        r = self.client.get("/api/tong-quan")
        self.assertEqual(r.status_code, 200, r.text)
        tq = r.json()
        for khoa in ("da_vao", "dang_co_mat", "so_luot", "luot_theo_gio", "luot_moi_nhat", "dang_co_mat_ds",
                     "nghi_gia_mao", "khong_du_dieu_kien"):
            self.assertNotIn(khoa, tq)
        self.assertEqual((tq["so_cong_nhan"], tq["viec_can_xu_ly"], tq["dieu_kien_hom_nay"]),
                         (2, 1, {"xanh": 0, "vang": 1, "do": 1}))
        self.assertEqual([(x["ma"], x["loai"]) for x in tq["sap_het_han"]], [("CN002", "chung_chi_sap_het_han")])
        self.dang_nhap(BV)
        self.assertEqual(self.client.get("/api/tong-quan").status_code, 403)
        self.dang_nhap(NS)
        # tong quan: dem theo mau, danh sach sap het han (khong muc suc khoe voi nguoi khong co quyen)
        tq = self.client.get("/api/tong-quan").json()
        self.assertEqual(tq["dieu_kien_hom_nay"], {"xanh": 0, "vang": 1, "do": 1})
        self.assertEqual([(x["ma"], x["loai"]) for x in tq["sap_het_han"]], [("CN002", "chung_chi_sap_het_han")])
        self.dang_nhap(TT)
        tq = self.client.get("/api/tong-quan").json()
        self.assertEqual(tq["dieu_kien_hom_nay"], {"xanh": 0, "vang": 1, "do": 0})  # to 1: chi Binh

    def test_h20_kiem_tra_du_lieu_400(self):
        self.dang_nhap(NS)

        def loi(r):
            self.assertEqual(r.status_code, 400, r.text)
            return r.json()["detail"]

        c = self.client
        self.assertEqual(loi(c.post(f"/api/cong-nhan/{self.an_id}/chung-chi", json={
            "loai_id": self.l4, "ngay_cap": "2026-02-01", "ngay_het_han": "2026-01-01"})),
            "Ngày hết hạn 01/01/2026 trước ngày cấp 01/02/2026")
        tuong_lai = self.hom_nay + timedelta(days=3)
        self.assertEqual(loi(c.post(f"/api/cong-nhan/{self.an_id}/suc-khoe", json={
            "ngay_kham": tuong_lai.isoformat(), "ket_luan": "du"})), f"Ngày khám {tuong_lai:%d/%m/%Y} ở tương lai")
        hd = {"so_hop_dong": "HD-01", "loai": "xac_dinh_thoi_han", "ngay_bat_dau": "2026-03-01",
              "ngay_ket_thuc": "2026-02-01"}
        self.assertEqual(loi(c.post(f"/api/cong-nhan/{self.an_id}/hop-dong", json=hd)),
                         "Ngày kết thúc hợp đồng 01/02/2026 trước ngày bắt đầu 01/03/2026")
        r = c.post(f"/api/cong-nhan/{self.an_id}/hop-dong", json={**hd, "ngay_ket_thuc": "2026-12-31"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(loi(c.post(f"/api/cong-nhan/{self.an_id}/hop-dong", json={
            **hd, "so_hop_dong": "HD-02", "ngay_bat_dau": "2026-12-01", "ngay_ket_thuc": "2027-12-31"})),
            "Hợp đồng chồng thời gian với hợp đồng số HD-01 (01/03/2026 – 31/12/2026)")
        r = c.post(f"/api/cong-nhan/{self.an_id}/hop-dong", json={**hd, "so_hop_dong": "HD-02",
                                                                  "ngay_bat_dau": "2027-01-01", "ngay_ket_thuc": None,
                                                                  "loai": "khong_xac_dinh_thoi_han"})
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(loi(c.patch(f"/api/cong-nhan/{self.an_id}", json={"nhom_huan_luyen": 7})),
                         "Nhóm huấn luyện phải từ 1 đến 6 (nhận được 7)")
        cc = self.them_cc(self.an_id, self.l4, date(2026, 9, 1))
        url = f"/api/chung-chi/{cc['id']}/tep"
        self.assertEqual(loi(c.post(url, files={"file": ("the.txt", b"khong phai anh", "text/plain")})),
                         "Chỉ nhận tệp JPG, PNG hoặc PDF")
        self.assertEqual(loi(c.post(url, files={"file": ("the.pdf", PNG, "application/pdf")})),
                         "Chỉ nhận tệp JPG, PNG hoặc PDF")  # duoi tep khong khop noi dung
        self.app.state.settings["web"]["max_upload_mb"] = 0.001
        self.assertEqual(loi(c.post(url, files={"file": ("the.png", PNG + b"\x00" * 2000, "image/png")})),
                         "Tệp lớn hơn 0.001 MB")
        self.app.state.settings["web"]["max_upload_mb"] = 10
        self.assertEqual(loi(c.post(f"/api/chung-chi/{cc['id']}/thu-hoi", json={"ly_do": " "})),
                         "Bắt buộc ghi lý do thu hồi")
        self.assertEqual(c.get(url).status_code, 404)  # chua co tep

    def test_tep_scan_luu_ngoai_git_chi_tra_qua_api_co_quyen(self):
        self.dang_nhap(NS)
        cc = self.them_cc(self.binh_id, self.l4, date(2026, 9, 1))
        url = f"/api/chung-chi/{cc['id']}/tep"
        r = self.client.post(url, files={"file": ("the.png", PNG, "image/png")})
        self.assertEqual(r.status_code, 200, r.text)
        r = self.client.get(url)
        self.assertEqual((r.status_code, r.content, r.headers["cache-control"]), (200, PNG, "no-store"))
        thu_muc = Path(self.app.state.settings["paths"]["ho_so"])
        self.assertEqual([p.parent.name for p in thu_muc.rglob("*") if p.is_file()], ["chung_chi"])
        self.dang_nhap(TT)  # to truong to 1 xem chung chi cua Binh (to minh)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.dang_nhap(BV)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.dang_nhap(NS)
        cc2 = self.them_cc(self.cuong_id, self.l4, date(2026, 9, 1))
        self.dang_nhap(TT)  # Cuong o to 2
        self.assertEqual(self.client.get(f"/api/chung-chi/{cc2['id']}/tep").status_code, 403)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.cuong_id}/chung-chi").status_code, 403)

    def test_nha_thau_gan_to_doi_va_danh_muc(self):
        self.dang_nhap(NS)
        r = self.client.post("/api/nha-thau", json={"ten": "Công ty Xây dựng B", "loai": "phu",
                                                    "ma_so_thue": "0101234567"})
        self.assertEqual(r.status_code, 201, r.text)
        nt = r.json()
        self.assertEqual(self.client.post("/api/nha-thau", json={"ten": "X", "ma_so_thue": "12"}).status_code, 400)
        r = self.client.patch(f"/api/to-doi/{self.t1}", json={"nha_thau_id": nt["id"]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["nha_thau_id"], r.json()["ten_nha_thau"]), (nt["id"], "Công ty Xây dựng B"))
        ds = self.client.get(f"/api/cong-nhan?nha_thau={nt['id']}").json()["ds"]
        self.assertEqual([w["code"] for w in ds], ["CN002"])
        ds = self.client.get("/api/nha-thau").json()["ds"]
        self.assertEqual([(x["ten"], x["so_to"], x["so_cong_nhan"]) for x in ds], [("Công ty Xây dựng B", 1, 1)])
        # danh muc: nhan su (chung_chi.sua) sua duoc; ban chi huy chi xem
        r = self.client.get("/api/loai-chung-chi").json()
        ds = r["ds"]
        self.assertEqual(len(ds), 2)
        self.assertEqual(r["ghi_chu"], "Theo quy định hiện hành, cần đối chiếu văn bản gốc.")
        self.assertTrue(all("cần đối chiếu văn bản gốc" in x["mo_ta"] for x in ds))
        self.assertEqual(self.client.patch(f"/api/loai-chung-chi/{self.l3}", json={"nhom_ap_dung": [7]}).status_code, 400)
        self.dang_nhap(BCH)
        self.assertEqual(self.client.get("/api/loai-chung-chi").status_code, 200)
        self.assertEqual(self.client.patch(f"/api/loai-chung-chi/{self.l3}", json={"thoi_han_thang": 36}).status_code,
                         403)
        with self.app.state.db.session() as s:
            self.assertEqual(ho_so.khoi_tao_danh_muc(s), (0, 2))  # chay lai khong nhan doi
            hanh_dong = set(s.scalars(select(NhatKyHeThong.hanh_dong)))
        self.assertTrue({"tao_nha_thau", "tao_loai_chung_chi"} <= hanh_dong)

    def test_h22_doi_kham_6_thang_tinh_lai_lan_kham_moi_nhat(self):
        """Quyet dinh duyet DA3: doi co kham_6_thang -> ngay_kham_tiep cua lan kham moi nhat tinh lai, xoa dem, ghi nhat
        ky (khong ngay, khong ket luan); lan kham cu giu nguyen; khong doi / khong co lan kham -> khong ghi."""
        hn = self.hom_nay
        self.dang_nhap(NS)
        self.them_cc(self.an_id, self.l4, hn - timedelta(days=30))
        cu = self.them_kham(self.an_id, hn - timedelta(days=400))
        moi = self.them_kham(self.an_id, hn - timedelta(days=200))
        self.assertEqual(moi["ngay_kham_tiep"], ho_so.cong_thang(hn - timedelta(days=200), 12).isoformat())
        mau = lambda: self.client.get(f"/api/cong-nhan/{self.an_id}/dieu-kien").json()["mau"]  # noqa: E731
        self.assertEqual(mau(), "xanh")
        with self.app.state.db.session() as s:  # dien dem nhu o cong
            self.assertEqual(dk.kiem_tra_dieu_kien_vao_lam(s, s.get(Worker, self.an_id), hn, self.dk_cfg).mau, "xanh")
        dem = self.app.state.db.bo_nho_dem["dieu_kien"]
        self.assertTrue(any(k[0] == self.an_id for k in dem))

        def kham_tiep():
            with self.app.state.db.session() as s:
                return {k.id: k.ngay_kham_tiep for k in s.scalars(select(KhamSucKhoe))}

        def dong_kham():
            with self.app.state.db.session() as s:
                return s.scalars(select(NhatKyHeThong).where(NhatKyHeThong.hanh_dong == ho_so.SUA_KHAM)
                                 .order_by(NhatKyHeThong.id)).all()

        r = self.client.patch(f"/api/cong-nhan/{self.an_id}", json={"kham_6_thang": True})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(any(k[0] == self.an_id for k in dem))  # dem cua An da xoa
        tiep = kham_tiep()
        self.assertEqual(tiep[moi["id"]], ho_so.cong_thang(hn - timedelta(days=200), 6))  # da qua han
        self.assertEqual(tiep[cu["id"]].isoformat(), cu["ngay_kham_tiep"])                # lan cu giu nguyen
        self.assertEqual(mau(), "do")
        nk = dong_kham()
        self.assertEqual([(x.doi_tuong, x.doi_tuong_id) for x in nk], [("kham_suc_khoe", moi["id"])])
        self.assertNotRegex(nk[0].gia_tri_moi, r"\d{2}/\d{2}/\d{4}")
        for chu in ("không đủ", "khong_du", "Đủ sức khoẻ"):
            self.assertNotIn(chu, nk[0].gia_tri_moi)
        # gui lai cung gia tri: khong tinh lai, khong ghi them
        self.assertEqual(self.client.patch(f"/api/cong-nhan/{self.an_id}", json={"kham_6_thang": True}).status_code, 200)
        self.assertEqual(len(dong_kham()), 1)
        # tat lai: 12 thang
        self.assertEqual(self.client.patch(f"/api/cong-nhan/{self.an_id}", json={"kham_6_thang": False}).status_code, 200)
        self.assertEqual(kham_tiep()[moi["id"]], ho_so.cong_thang(hn - timedelta(days=200), 12))
        self.assertEqual((len(dong_kham()), mau()), (2, "xanh"))
        # cong nhan chua kham: doi co khong loi, khong co dong "sua ban ghi kham"
        self.assertEqual(self.client.patch(f"/api/cong-nhan/{self.binh_id}", json={"kham_6_thang": True}).status_code,
                         200)
        self.assertEqual(len(dong_kham()), 2)


class TruyVanTest(unittest.TestCase):
    """H19: danh_gia_nhieu doc ho so bang so truy van co dinh."""

    def test_h19_so_truy_van_khong_tang_theo_so_nguoi(self):
        reset_db()
        db = Database(TEST_DB)
        db.create_all()
        self.addCleanup(reset_db)
        self.addCleanup(db.engine.dispose)
        with db.session() as s:
            ho_so.khoi_tao_danh_muc(s)
            l4 = s.scalar(select(LoaiChungChi.id).where(LoaiChungChi.thoi_han_thang == 12))
            ids = []
            for i in range(50):
                w = add_worker(s, f"CN{i:03d}", f"Người {i}")
                ids.append(w.id)
                s.add(ChungChi(worker_id=w.id, loai_id=l4, ngay_cap=date(2026, 1, 1), ngay_het_han=date(2027, 1, 1),
                               trang_thai=dk.HIEU_LUC))
                s.add(KhamSucKhoe(worker_id=w.id, ngay_kham=date(2026, 1, 1), ket_luan="du",
                                  ngay_kham_tiep=date(2026, 10 + i % 3, 1)))
            s.commit()
        dem = []

        def dem_truy_van(*a, **kw):
            dem.append(1)

        cfg = {**CFG, "bat_buoc_hop_dong": True}
        so = {}
        for n in (5, 50):
            event.listen(db.engine, "before_cursor_execute", dem_truy_van)
            dem.clear()
            with db.session() as s:
                kq = dk.danh_gia_nhieu(s, ids[:n], NGAY, cfg)
            event.remove(db.engine, "before_cursor_execute", dem_truy_van)
            so[n] = len(dem)
            self.assertEqual(len(kq), n)
        self.assertEqual(so[5], so[50])
        self.assertLessEqual(so[50], 5)
        self.assertEqual({x.ma for m in kq.values() for x in m.ly_do},
                         {dk.HOP_DONG_CHUA_CO, dk.KHAM_QUA_HAN, dk.KHAM_SAP_DEN_HAN})


class MigrationHoSoMixin:
    """H16: 0003 -> 0004 (chuyen contractor sang nha_thau) -> 0003 -> head."""
    url: str

    def test_h16_migration_0004_len_xuong(self):
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        nang_cap(db, "0003_phan_quyen")
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO teams (name, contractor) VALUES ('Tổ 1', 'Cty A'), ('Tổ 2', ' Cty A '), "
                           "('Tổ 3', ''), ('Tổ 4', NULL)"))
            c.execute(text("INSERT INTO workers (code, full_name, status, created_at, ngay_vao_lam) "
                           "VALUES ('CN001', 'An', 'dang_lam', '2026-12-01 00:00:00', '2026-12-01')"))
        nang_cap(db, "0004_ho_so_an_toan")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0004_ho_so_an_toan")
        insp = inspect(db.engine)
        self.assertTrue({"nha_thau", "loai_chung_chi", "chung_chi", "kham_suc_khoe", "hop_dong"}
                        <= set(insp.get_table_names()))
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT id, ten, loai, dang_hoat_dong FROM nha_thau")).all(),
                             [(1, "Cty A", "phu", 1)])
            self.assertEqual(c.execute(text("SELECT name, contractor, nha_thau_id FROM teams ORDER BY id")).all(),
                             [("Tổ 1", "Cty A", 1), ("Tổ 2", " Cty A ", 1), ("Tổ 3", "", None), ("Tổ 4", None, None)])
            self.assertEqual(c.execute(text("SELECT nhom_huan_luyen, kham_6_thang, ngay_sinh FROM workers")).one(),
                             (4, 0, None))
        ha_cap(db, "0003_phan_quyen")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0003_phan_quyen")
        insp = inspect(db.engine)
        self.assertNotIn("nha_thau", insp.get_table_names())
        self.assertNotIn("chung_chi", insp.get_table_names())
        self.assertNotIn("nha_thau_id", {c["name"] for c in insp.get_columns("teams")})
        self.assertNotIn("nhom_huan_luyen", {c["name"] for c in insp.get_columns("workers")})
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT contractor FROM teams ORDER BY id")).scalars().all(),
                             ["Cty A", " Cty A ", "", None])
        nang_cap(db, "head")
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT count(*) FROM nha_thau")).scalar(), 1)


class SQLiteMigrationHoSoTest(MigrationHoSoMixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "h16.db").as_posix()


@unittest.skipIf(TEST_DB.startswith("sqlite"), "H16 tren MariaDB chi chay khi TEST_DATABASE_URL tro toi MariaDB")
class MariaDBMigrationHoSoTest(MigrationHoSoMixin, unittest.TestCase):
    def setUp(self):
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)
        self.url = TEST_DB


if __name__ == "__main__":
    unittest.main()
