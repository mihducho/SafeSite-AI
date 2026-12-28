"""Test DA5a buoc 2 (docs/GIAM_SAT_PHONG_LAB.md): theo doi nguoi, trang thai mu / ao, ve, lay khung. Dung box va bo phat hien
gia, khong can camera hay trong so mo hinh; bo theo doi la ByteTrack that cua Ultralytics.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_giam_sat.py"""
import copy
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from scripts.xem_giam_sat import GhiKetQua, khung_tu_camera, khung_tu_tep  # noqa: E402
from src.checkpoint.detector import Detections  # noqa: E402
from src.config import load_settings  # noqa: E402
from src.giam_sat.theo_doi import KetQuaKhung, Nguoi, TheoDoi  # noqa: E402
from src.giam_sat.trang_thai_nguoi import AO, CHUA_RO, DU, MU, THIEU, DoiTrangThai, XetBaoHo  # noqa: E402
from src.giam_sat.ve import XAM, mau_nguoi, nhan, ve  # noqa: E402
from src.utils.visualize import GREEN, RED  # noqa: E402

NAMES = {0: "Hardhat", 1: "Person", 2: "Safety-Vest"}
CAO, RONG, FPS = 720, 1280, 5
KHUNG = np.zeros((CAO, RONG, 3), np.uint8)
GOC = load_settings()


def cai_dat(**gs) -> dict:
    """Co dinh cac tham so test dua vao, de chinh settings.yaml khong lam hong test."""
    s = copy.deepcopy(GOC)
    s["giam_sat"].update({"conf": 0.35, "conf_theo_lop": {}, "fps": FPS, "tracker": "bytetrack.yaml", "cua_so_giay": 3.0,
                          "ty_le_thieu_bat": 0.7, "ty_le_thieu_tat": 0.4, "iou_cat_nhau": 0.3, "so_nguoi_toi_da": 5,
                          "vung": None, "cao_nguoi_toi_thieu": 0.2, "mep_khung": 0.005, "cao_rong_thay_than": 1.5,
                          "so_khung_hop_le_toi_thieu": 8, "phu_cua_so": 0.8, "xoa_ma_sau_giay": 10, **gs})
    return s


def nguoi(x=500, y=200, rong=140, cao=400) -> list:
    return [x, y, x + rong, y + cao]


def mu(b) -> list:
    x1, y1, x2, y2 = b
    w, h = x2 - x1, y2 - y1
    return [x1 + 0.3 * w, y1, x2 - 0.3 * w, y1 + 0.1 * h]


def ao(b) -> list:
    x1, y1, x2, y2 = b
    w, h = x2 - x1, y2 - y1
    return [x1 + 0.1 * w, y1 + 0.2 * h, x2 - 0.1 * w, y1 + 0.55 * h]


def do(*mon) -> tuple:
    """(box, lop) tu cac cap ("mu" | "ao", box nguoi)."""
    return [mu(b) if ten == "mu" else ao(b) for ten, b in mon], [0 if ten == "mu" else 2 for ten, _ in mon]


class TrangThaiTest(unittest.TestCase):
    """XetBaoHo voi ma nguoi cho san (khong qua bo theo doi)."""

    def setUp(self):
        self.xet, self.i, self.doi = XetBaoHo(cai_dat(), NAMES), 0, []

    def khung(self, nguoi_ma: dict, *mon):
        """Dua vao 1 khung; tra ve (giay, trang thai)."""
        box, lop = do(*mon)
        ds = [Nguoi(ma, k, np.array(b, float)) for k, (ma, b) in enumerate(nguoi_ma.items())]
        kq = KetQuaKhung((CAO, RONG), ds, np.array(list(nguoi_ma.values()), np.float32).reshape(-1, 4),
                         np.array(box, np.float32).reshape(-1, 4), np.array(lop, int))
        t = self.i / FPS
        self.i += 1
        tt, doi = self.xet.cap_nhat(kq, t)
        self.doi += doi
        return t, tt

    def chay(self, giay: float, nguoi_ma: dict, *mon) -> dict:
        for _ in range(round(giay * FPS)):
            _, tt = self.khung(nguoi_ma, *mon)
        return tt

    def bi_thieu(self) -> set:
        return {(d.ma, d.mon) for d in self.doi if d.trang_thai == THIEU}

    def test_du_mu_ao_5_giay_khong_thieu(self):
        b = nguoi()
        self.assertEqual(self.chay(5, {1: b}, ("mu", b), ("ao", b)), {1: {MU: DU, AO: DU}})
        self.assertEqual(self.bi_thieu(), set())

    def test_thieu_mu_lien_tuc_bat_sau_cua_so_khong_som_hon(self):
        b = nguoi()
        self.chay(5, {1: b}, ("ao", b))
        luc = [d.giay for d in self.doi if (d.mon, d.trang_thai) == (MU, THIEU)]
        self.assertEqual(len(luc), 1)
        self.assertGreaterEqual(luc[0], 3.0)
        self.assertLessEqual(luc[0], 3.4)
        self.assertEqual(self.bi_thieu(), {(1, MU)})  # ao van du

    def test_mat_mu_vai_khung_le_khong_thieu(self):
        b = nguoi()
        for i in range(50):
            _, tt = self.khung({1: b}, *([] if i % 5 == 2 else [("mu", b)]), ("ao", b))
        self.assertEqual((tt[1][MU], self.bi_thieu()), (DU, set()))

    def test_doi_lai_mu_ve_du_va_giua_hai_nguong_giu_nguyen(self):
        b = nguoi()
        xen_ke = lambda giay: [self.khung({1: b}, *([("mu", b)] if i % 2 else []), ("ao", b))[1][1][MU]  # noqa: E731
                               for i in range(round(giay * FPS))]
        self.assertEqual(self.chay(4, {1: b}, ("ao", b))[1][MU], THIEU)
        self.assertEqual(set(xen_ke(6)), {THIEU})  # ty le thieu ~0,5: giu THIEU
        self.assertEqual(self.chay(4, {1: b}, ("mu", b), ("ao", b))[1][MU], DU)
        self.assertEqual(set(xen_ke(6)), {DU})     # cung ty le do: giu DU

    def test_khung_khong_hop_le_khong_ket_luan_thieu(self):
        gan_1, gan_2 = nguoi(500), nguoi(560)  # IoU 0,4
        for ten, ds, mon in (
                ("dau bi cat", {1: nguoi(y=0)}, {MU}),
                ("qua nho", {1: nguoi(rong=50, cao=130)}, {MU, AO}),
                ("than bi khuat o mep duoi", {1: nguoi(y=560, rong=140, cao=160)}, {AO}),
                ("hai nguoi chong nhau", {1: gan_1, 2: gan_2}, {MU, AO})):
            with self.subTest(ten):
                self.setUp()
                tt = self.chay(6, ds)
                for ma in ds:
                    self.assertEqual({m for m in (MU, AO) if tt[ma][m] == CHUA_RO}, mon)
                self.assertFalse({m for _, m in self.bi_thieu()} & mon)

    def test_cat_o_chan_van_xet_ao(self):
        self.assertEqual(self.chay(4, {1: nguoi(y=320, cao=400)})[1][AO], THIEU)

    def test_thay_do_thi_luon_tinh_la_co_ke_ca_khung_kho(self):
        a, b = nguoi(500), nguoi(560)
        tt = self.chay(4, {1: a, 2: b}, ("mu", nguoi(480)), ("mu", nguoi(580)))
        self.assertEqual((tt[1][MU], tt[2][MU], tt[1][AO]), (DU, DU, CHUA_RO))

    def test_dang_du_ma_khong_con_khung_hop_le_thi_ve_chua_ro(self):
        b = nguoi()
        self.assertEqual(self.chay(4, {1: b}, ("mu", b))[1][MU], DU)
        self.assertEqual(self.chay(4, {1: nguoi(y=0)})[1][MU], CHUA_RO)

    def test_mot_mu_giua_hai_nguoi_chi_tinh_cho_mot(self):
        a, b = nguoi(400), nguoi(545)
        tt = self.chay(5, {1: a, 2: b}, ("mu", nguoi(465)), ("ao", a), ("ao", b))
        self.assertEqual(sorted([tt[1][MU], tt[2][MU]]), [DU, THIEU])

    def test_ma_moi_cung_cho_bat_dau_chua_ro(self):
        b = nguoi()
        self.assertEqual(self.chay(5, {1: b})[1], {MU: THIEU, AO: THIEU})
        self.assertEqual(self.khung({2: b})[1], {2: {MU: CHUA_RO, AO: CHUA_RO}})
        self.assertEqual(self.chay(2.6, {2: b})[2][MU], CHUA_RO)

    def test_xoa_du_lieu_ma_da_mat_lau(self):
        b = nguoi()
        self.chay(4, {1: b})
        self.chay(9, {})
        self.assertIn(1, self.xet._nguoi)
        self.chay(2, {})
        self.assertEqual(self.xet._nguoi, {})

    def test_cua_so_theo_thoi_gian_khong_theo_so_khung(self):
        """Nhieu khung don trong 1 giay: du so khung nhung chua du thoi gian -> chua ket luan."""
        b = np.array(nguoi(), np.float32)
        kq = KetQuaKhung((CAO, RONG), [Nguoi(1, 0, b)], b.reshape(1, 4))
        for i in range(40):
            tt, _ = self.xet.cap_nhat(kq, i / 40)
        self.assertEqual(tt[1][MU], CHUA_RO)


class PhatHienGia:
    """kich_ban(so thu tu khung) -> [(ten lop, box, diem)]."""
    names = NAMES

    def __init__(self, kich_ban):
        self.kich_ban, self.so_lan = kich_ban, 0

    def __call__(self, khung):
        ds = self.kich_ban(self.so_lan)
        self.so_lan += 1
        lop = {v: k for k, v in NAMES.items()}
        return Detections(np.array([b for _, b, _ in ds], np.float32).reshape(-1, 4),
                          np.array([lop[t] for t, _, _ in ds], int), np.array([c for _, _, c in ds], np.float32))


class TheoDoiTest(unittest.TestCase):
    def tao(self, kich_ban, **gs) -> TheoDoi:
        return TheoDoi(cai_dat(**gs), PhatHienGia(kich_ban))

    def test_yolo_goi_dung_mot_lan_moi_khung(self):
        td = self.tao(lambda i: [("Person", nguoi(), 0.9), ("Hardhat", mu(nguoi()), 0.8)])
        for i in range(10):
            kq = td(KHUNG)
            self.assertEqual(td.detector.so_lan, i + 1)
        self.assertEqual((len(kq.nguoi), len(kq.do_xyxy)), (1, 1))  # mu khong bi theo doi nhu nguoi

    def test_hai_nguoi_di_deu_giu_dung_ma(self):
        vi_tri = lambda i: (nguoi(100 + 10 * i, 150), nguoi(1000 - 6 * i, 250))  # noqa: E731
        td = self.tao(lambda i: [("Person", b, 0.9) for b in (vi_tri(i) if i % 2 else vi_tri(i)[::-1])])  # dao thu tu box
        for i in range(40):
            kq = td(KHUNG)
            theo_ma = {n.ma: n.xyxy[0] for n in kq.nguoi}
            if i == 0:
                trai, phai = sorted(theo_ma, key=theo_ma.get)
            self.assertEqual(theo_ma, {trai: 100 + 10 * i, phai: 1000 - 6 * i})

    def test_ngoai_vung_bi_bo_qua_va_mu_cua_ho_khong_gan_cho_nguoi_trong_vung(self):
        trong, ngoai = nguoi(500), nguoi(630)
        td = self.tao(lambda i: [("Person", trong, 0.9), ("Person", ngoai, 0.9), ("Hardhat", mu(ngoai), 0.9)],
                      vung=[[0, 0], [0.5, 0], [0.5, 1], [0, 1]])  # diem chan: 570 trong, 700 ngoai (ranh gioi 640)
        xet = XetBaoHo(cai_dat(), NAMES)
        for i in range(25):
            kq = td(KHUNG)
            tt, _ = xet.cap_nhat(kq, i / FPS)
        self.assertEqual([int(n.xyxy[0]) for n in kq.nguoi], [500])
        self.assertEqual(len(kq.moi_nguoi), 2)
        self.assertEqual([v[MU] for v in tt.values()], [THIEU])

    def test_qua_so_nguoi_giu_nguoi_lon_nhat(self):
        ds = [nguoi(20 + 170 * k, 100, 100, 200 + 40 * k) for k in range(7)]
        kq = self.tao(lambda i: [("Person", b, 0.9) for b in ds])(KHUNG)
        self.assertEqual((len(kq.nguoi), kq.so_trong_vung, kq.dong_nguoi), (5, 7, True))
        self.assertEqual(sorted(round(n.xyxy[3] - n.xyxy[1]) for n in kq.nguoi), [280, 320, 360, 400, 440])
        kq = self.tao(lambda i: [("Person", b, 0.9) for b in ds[:5]])(KHUNG)
        self.assertEqual((len(kq.nguoi), kq.dong_nguoi), (5, False))

    def test_box_trung_bi_bo(self):
        b = nguoi()
        kq = self.tao(lambda i: [("Person", b, 0.9), ("Person", [510, 300, 630, 590], 0.6)])(KHUNG)
        self.assertEqual((len(kq.nguoi), len(kq.moi_nguoi)), (1, 1))

    def test_ha_nguong_person_box_diem_thap_chi_giu_ma_cu(self):
        """conf_theo_lop {Person: 0.1}: nguoi mo di mot luc van giu ma; box diem thap khong tu tao nguoi, khong nhan mu."""
        ma = nguoi(900)
        td = self.tao(lambda i: [("Person", nguoi(), 0.15 if 5 <= i < 10 else 0.9), ("Person", ma, 0.15)],
                      conf_theo_lop={"Person": 0.1})
        for _ in range(12):
            kq = td(KHUNG)
            self.assertEqual([(n.ma, int(n.xyxy[0])) for n in kq.nguoi], [(1, 500)])
            self.assertEqual(len(kq.moi_nguoi), 1)

    def test_khung_khong_co_ai(self):
        kq = self.tao(lambda i: [])(KHUNG)
        self.assertEqual((kq.nguoi, len(kq.moi_nguoi)), ([], 0))
        self.assertEqual(XetBaoHo(cai_dat(), NAMES).cap_nhat(kq, 0.0), ({}, []))

    def test_cau_hinh_sai_bao_loi(self):
        with self.assertRaises(ValueError):
            self.tao(lambda i: [], vung=[[0, 0], [640, 0], [640, 480]])  # toa do pixel
        with self.assertRaisesRegex(ValueError, "bytetrack"):
            self.tao(lambda i: [], tracker="botsort.yaml")
        with self.assertRaisesRegex(ValueError, "ty_le_thieu"):
            XetBaoHo(cai_dat(ty_le_thieu_tat=0.9), NAMES)

    def test_src_giam_sat_khong_import_app(self):
        ma = ("import sys; import src.giam_sat.theo_doi, src.giam_sat.trang_thai_nguoi, src.giam_sat.ve; "
              "print([m for m in sys.modules if m.split('.')[0] in ('app', 'sqlalchemy')])")
        r = subprocess.run([sys.executable, "-c", ma], cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.stdout.strip(), "[]", r.stderr)


class VeVaGhiTest(unittest.TestCase):
    def test_mau_va_nhan(self):
        self.assertEqual(mau_nguoi({MU: DU, AO: DU}), GREEN)
        self.assertEqual(mau_nguoi({MU: THIEU, AO: CHUA_RO}), RED)
        self.assertEqual(mau_nguoi({MU: DU, AO: CHUA_RO}), XAM)
        self.assertEqual(nhan(3, {MU: THIEU, AO: DU}), "#3  Mũ: thiếu  Áo: đủ")

    def test_ve_khong_sua_khung_goc_ke_ca_sat_mep(self):
        ds = [Nguoi(1, 0, np.array([0, 0, 100, 300])), Nguoi(2, 1, np.array([1200, 400, 1280, 720]))]
        kq = KetQuaKhung((CAO, RONG), ds, so_trong_vung=7, dong_nguoi=True)
        tt = {1: {MU: DU, AO: DU}, 2: {MU: THIEU, AO: DU}}
        anh = ve(KHUNG, kq, tt, [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9]], "1.0 giây")
        self.assertEqual((anh.shape, int(KHUNG.max())), (KHUNG.shape, 0))
        self.assertEqual((tuple(anh[250, 0]), tuple(anh[719, 1240])), (GREEN, RED))

    def test_lay_khung_theo_nhip_va_thoi_gian_video(self):
        class Cap:
            def __init__(self): self.i = -1
            def get(self, _): return 20.0
            def grab(self): self.i += 1; return self.i < 60
            def retrieve(self): return True, self.i
        ra = list(khung_tu_tep(Cap(), 5))
        self.assertEqual([i for _, i in ra], list(range(0, 60, 4)))
        self.assertEqual([round(t, 3) for t, _ in ra], [round(k / 5, 3) for k in range(15)])

    def test_camera_luon_lay_khung_moi_nhat_va_bao_khi_chua_co_khung(self):
        class Doc:  # camera gia 100 khung/giay, mat hinh sau khung 60
            def __init__(self): self.t0 = time.monotonic()
            def wait_new(self, cu, timeout):
                moi = min(int((time.monotonic() - self.t0) * 100) + 1, 60)
                return (moi, moi) if moi > cu else None
        nguon, ra = khung_tu_camera(Doc(), 10), []
        while (kq := next(nguon))[1] is not None:
            ra.append(kq)
            time.sleep(0.15)  # xu ly cham hon nhip: phai bo khung cu, khong xep hang
        self.assertLessEqual(len(ra), 6)
        for giay, so in ra[:-1]:
            self.assertLess(abs(giay * 100 - so), 10)  # khung vua chup, khong phai khung ton dong

    def test_ghi_video_va_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = GhiKetQua(Path(tmp) / "kq", 5)
            g.ghi(0.0, KHUNG, [])
            g.ghi(1.0, KHUNG, [DoiTrangThai(1.0, 1, MU, THIEU)])  # khung cham 1 giay: lap lai cho dung thoi gian
            g.dong()
            self.assertEqual((Path(tmp) / "kq" / "doi_trang_thai.csv").read_text(encoding="utf-8-sig").split(),
                             ["giay,ma_nguoi,mon,trang_thai", "1.00,1,hardhat,THIEU"])
            cap = cv2.VideoCapture(str(Path(tmp) / "kq" / "ket_qua.mp4"))
            so = 0
            while cap.read()[0]:
                so += 1
            cap.release()
            self.assertEqual(so, 6)


if __name__ == "__main__":
    unittest.main()
