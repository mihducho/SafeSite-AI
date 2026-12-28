"""Test DA5a buoc 3 (docs/GIAM_SAT_PHONG_LAB.md): gan danh tinh bang khuon mat, doan nghi ngo khi hai nguoi lai gan nhau.
Khong can camera, trong so mo hinh hay CSDL that. Khuon mat gia = 1 diem anh khac 0 tren khung: gia tri = ai (bang VEC).
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_danh_tinh.py"""
import contextlib
import io
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from test_giam_sat import AO, CAO, CHUA_RO, DU, FPS, MU, NAMES, RONG, THIEU, PhatHienGia, ao, cai_dat, mu, nguoi  # noqa: E402

from scripts import xem_giam_sat  # noqa: E402
from src.face.face_detector import Faces  # noqa: E402
from src.giam_sat.danh_tinh import GAN, MAT_DAU, MAU_THUAN, NGHI_NGO, TRUNG, NhanTen, tao_so_khop  # noqa: E402
from src.giam_sat.quy_trinh import QuyTrinh  # noqa: E402
from src.giam_sat.theo_doi import KetQuaKhung, Nguoi, TheoDoi  # noqa: E402
from src.giam_sat.ve import nhan  # noqa: E402

A, B, LA, MO = 1, 2, 3, 4  # LA: nguoi la (duoi nguong); MO: giong ca A va B (khong du khoang cach)
VEC = {A: [1, 0, 0], B: [0, 1, 0], LA: [0, 0, 1], MO: [0.72, 0.69, 0]}
MAU = {"CN_A": np.array([VEC[A]], np.float32), "CN_B": np.array([VEC[B]], np.float32)}
GS = {"kiem_tra_lai_giay": 2.0, "iou_nghi_ngo": 0.1, "ty_le_sat_nhau": 0.1, "tach_ro_giay": 0.6, "cho_nguoi_lai_giay": 6.0,
      "mat_dau_giay": 1.0, "min_face_px": 36, "so_khung_mat_toi_thieu": 3}


class MatGia:
    """Thay YuNet (detect), FaceEmbedder (align) va bo nhan dang (embed); dem so vector da tao cho tung nguoi."""

    def __init__(self, rong=60, diem=0.9):
        self.rong, self.diem, self.dem, self.so_lan = rong, diem, Counter(), 0

    def detect(self, anh, long_side=None):
        ds = []
        for y, x in np.argwhere(anh[:, :, 0]):
            r = np.zeros(15, np.float32)
            r[:4], r[14] = (x - self.rong / 2, y - 30, self.rong, 60), self.diem
            ds.append(r)
        return Faces(np.array(ds, np.float32).reshape(-1, 15))

    def align(self, khung, r):
        return khung[round(r[1] + r[3] / 2), round(r[0] + r[2] / 2), 0]

    def embed(self, ds):
        self.so_lan += len(ds)
        self.dem.update(int(v) for v in ds)
        return np.array([VEC[int(v)] for v in ds], np.float32)


def tam_mat(b) -> tuple:
    return int((b[0] + b[2]) / 2), int(b[1] + 0.1 * (b[3] - b[1]))


class DanhTinhCase(unittest.TestCase):
    def setUp(self):
        self.dung()

    def dung(self, mat=None, **gs):
        s = cai_dat(**{**GS, **gs})
        s["face"]["score_threshold"] = 0.7
        self.mat = mat or MatGia()
        self.kq = None
        theo_doi = lambda khung: self.kq  # noqa: E731
        qt = SimpleNamespace(detector=SimpleNamespace(names=NAMES))
        self.qt = QuyTrinh(s, qt, NhanTen(s, self.mat, self.mat, self.mat, tao_so_khop(MAU, 0.31, 0.10)))
        self.qt.theo_doi = theo_doi
        self.i, self.doi = 0, []

    def khung(self, nguoi_ma: dict, mat=(), do=()):
        """nguoi_ma {ma: box}; mat [(ai, (x, y))]; do [("mu" | "ao", box nguoi)]. Tra ve KetQua."""
        anh = np.zeros((CAO, RONG, 3), np.uint8)
        for ai, (x, y) in mat:
            anh[y, x, 0] = ai
        ds = [Nguoi(ma, k, np.array(b, float)) for k, (ma, b) in enumerate(nguoi_ma.items())]
        self.kq = KetQuaKhung((CAO, RONG), ds, np.array(list(nguoi_ma.values()), np.float32).reshape(-1, 4),
                              np.array([mu(b) if t == "mu" else ao(b) for t, b in do], np.float32).reshape(-1, 4),
                              np.array([0 if t == "mu" else 2 for t, _ in do], int), theo_doi=ds)
        truoc = self.mat.so_lan
        r = self.qt(anh, self.i / FPS)
        self.assertLessEqual(self.mat.so_lan - truoc, 1)  # moi khung toi da 1 vector
        self.i += 1
        self.doi += r.doi_danh_tinh
        return r

    def chay(self, so_khung: int, nguoi_ma: dict, mat=(), do=()):
        for _ in range(so_khung):
            r = self.khung(nguoi_ma, mat, do)
        return r

    def ly_do(self) -> list:
        return [(d.ma, d.danh_tinh, d.ly_do) for d in self.doi]


class MotNguoiTest(DanhTinhCase):
    b = nguoi()

    def mat_la(self, *ds) -> str | None:
        for ai in ds:
            r = self.khung({1: self.b}, [(ai, tam_mat(self.b))] if ai else [])
        return r.danh_tinh[1]

    def test_ba_lan_tot_cung_nguoi_thi_gan(self):
        self.assertIsNone(self.mat_la(A, A))
        self.assertEqual(self.mat_la(A), "CN_A")
        self.assertEqual(self.ly_do(), [(1, "CN_A", GAN)])

    def test_hai_a_mot_b_chua_gan_va_dem_lai(self):
        self.assertIsNone(self.mat_la(A, A, B))
        self.assertIsNone(self.mat_la(A, A))
        self.assertEqual(self.mat_la(A), "CN_A")

    def test_nguoi_la_va_khoang_cach_nho_khong_tinh(self):
        self.assertIsNone(self.mat_la(*[LA] * 10))
        self.assertIsNone(self.mat_la(*[MO] * 10))
        self.assertIsNone(self.mat_la(A, MO, A, LA))  # moi co 2 lan tot
        self.assertEqual(self.mat_la(A), "CN_A")

    def test_dang_ten_a_mot_lan_tot_chi_b_thi_bo_ten_ngay(self):
        self.mat_la(A, A, A)
        ten = [self.mat_la(B) for _ in range(11)]
        self.assertIn(None, ten)
        self.assertIn((1, None, MAU_THUAN), self.ly_do())
        self.assertLessEqual(self.doi[1].giay - self.doi[0].giay, 2.0 + 1e-6)  # kiem tra lai sau 2 giay

    def test_quay_lung_giu_ten(self):
        self.mat_la(A, A, A)
        self.assertEqual(self.mat_la(*[None] * 50), "CN_A")

    def test_mat_nho_hoac_diem_thap_khong_dung(self):
        for mat in (MatGia(rong=30), MatGia(diem=0.5)):
            self.dung(mat)
            self.assertIsNone(self.mat_la(*[A] * 6))
            self.assertEqual(mat.so_lan, 0)

    def test_ma_moi_cung_cho_khong_thua_ke_ten(self):
        self.mat_la(A, A, A)
        self.assertIsNone(self.khung({2: self.b}).danh_tinh[2])
        self.assertIsNone(self.chay(20, {2: self.b}).danh_tinh[2])
        self.assertEqual(self.ly_do()[1:], [(1, None, MAT_DAU)])

    def test_mot_minh_bi_doi_ma_duoc_nhan_lai_ngay_bang_khuon_mat(self):
        self.mat_la(A, A, A)
        ten = [self.khung({2: self.b}, [(A, tam_mat(self.b))]).danh_tinh[2] for _ in range(3)]
        self.assertEqual(ten, [None, None, "CN_A"])
        self.assertIsNone(self.khung({1: self.b}).danh_tinh[1])  # ma cu tro lai ngay cung khong con ten

    def test_mat_dau_hon_1_giay_roi_hien_lai_thi_chua_ro(self):
        do = [("mu", self.b), ("ao", self.b)]
        for so_khung_mat, ten, mon in ((3, "CN_A", DU), (7, None, CHUA_RO)):  # 0,8 giay; 1,6 giay
            with self.subTest(so_khung_mat=so_khung_mat):
                self.dung()
                self.chay(20, {1: self.b}, [(A, tam_mat(self.b))], do)
                self.chay(so_khung_mat, {})
                r = self.khung({1: self.b}, do=do)
                self.assertEqual((r.danh_tinh[1], r.trang_thai[1][MU]), (ten, mon))


class HaiNguoiTest(DanhTinhCase):
    a, b = nguoi(300), nguoi(800)

    def gan_ten(self):
        r = self.chay(20, {1: self.a, 2: self.b}, [(A, tam_mat(self.a)), (B, tam_mat(self.b))],
                      [("mu", self.a), ("ao", self.a), ("ao", self.b)])
        self.assertEqual(r.danh_tinh, {1: "CN_A", 2: "CN_B"})
        self.assertEqual(r.trang_thai, {1: {MU: DU, AO: DU}, 2: {MU: THIEU, AO: DU}})

    def test_tai_hien_buoi_b_ma_doi_chu_khong_khung_nao_sai_ten(self):
        """Giay 106,6-107,1: IoU 0,24 -> chi con mot box -> hai box voi ma doi chu. Ma 1 luc nay la nguoi B va nguoc lai."""
        self.gan_ten()
        gan_a, gan_b = nguoi(500, rong=200), nguoi(622, rong=200)  # IoU 0,24
        r = self.khung({1: gan_a, 2: gan_b}, [(A, tam_mat(gan_a)), (B, tam_mat(gan_b))])
        self.assertEqual(r.danh_tinh, {1: None, 2: None})
        self.assertEqual(r.trang_thai, {m: {MU: CHUA_RO, AO: CHUA_RO} for m in (1, 2)})
        r = self.khung({2: nguoi(520, rong=260)}, [(A, tam_mat(gan_a))])
        self.assertEqual(r.danh_tinh, {2: None})
        thay_ten = set()
        for x in (0, 40, 80, *[200] * 25):  # tach dan ra; mat cua dung nguoi, ma da doi chu
            moi_a, moi_b = nguoi(500 - x, rong=200), nguoi(622 + x, rong=200)
            r = self.khung({2: moi_a, 1: moi_b}, [(A, tam_mat(moi_a)), (B, tam_mat(moi_b))],
                           [("mu", moi_a), ("ao", moi_a), ("ao", moi_b)])
            thay_ten |= set(r.danh_tinh.items())
        self.assertEqual(thay_ten, {(1, None), (2, None), (1, "CN_B"), (2, "CN_A")})
        self.assertEqual(r.danh_tinh, {1: "CN_B", 2: "CN_A"})
        self.assertEqual(r.trang_thai, {2: {MU: DU, AO: DU}, 1: {MU: THIEU, AO: DU}})
        self.assertEqual([x for x in self.ly_do() if x[2] == NGHI_NGO], [(1, None, NGHI_NGO), (2, None, NGHI_NGO)])

    def test_trong_doan_nghi_ngo_khong_gan_va_khong_lay_vector(self):
        x, y = nguoi(500), nguoi(590)  # IoU 0,22 keo dai
        r = self.chay(40, {1: x, 2: y}, [(A, tam_mat(x)), (B, tam_mat(y))])
        self.assertEqual((r.danh_tinh, self.mat.so_lan), ({1: None, 2: None}, 0))

    def test_ma_bien_mat_sat_nguoi_khac_thi_nguoi_con_lai_bi_nghi_ngo(self):
        a, b = nguoi(500), nguoi(645)  # ho 5 px, khong chong nhau
        mat = [(A, tam_mat(a)), (B, tam_mat(b))]
        self.assertEqual(self.chay(20, {1: a, 2: b}, mat).danh_tinh, {1: "CN_A", 2: "CN_B"})
        r = self.chay(28, {1: a}, mat[:1])
        self.assertEqual((r.danh_tinh, self.ly_do()[2:]), ({1: None}, [(1, None, NGHI_NGO), (2, None, NGHI_NGO)]))
        self.assertEqual(self.chay(8, {1: a}, mat[:1]).danh_tinh, {1: "CN_A"})  # nguoi kia di han: 6 giay sau nhan lai

    def test_nguoi_bien_mat_hien_lai_bang_ma_moi_van_nghi_ngo_toi_khi_tach(self):
        a, b = nguoi(500), nguoi(645)
        mat = [(A, tam_mat(a)), (B, tam_mat(b))]
        self.chay(20, {1: a, 2: b}, mat)
        self.chay(5, {1: a}, mat[:1])
        r = self.khung({1: a, 7: b}, mat)
        self.assertEqual(r.danh_tinh, {1: None, 7: None})
        self.assertEqual(self.chay(12, {1: a, 7: b}, mat).danh_tinh, {1: "CN_A", 7: "CN_B"})

    def test_bien_mat_o_xa_khong_anh_huong_nguoi_khac(self):
        self.gan_ten()
        self.assertEqual(self.chay(10, {1: self.a}).danh_tinh, {1: "CN_A"})

    def test_hai_ma_trung_ten_ca_hai_chua_ro(self):
        self.chay(3, {1: self.a}, [(A, tam_mat(self.a))])
        r = self.chay(3, {1: self.a, 2: self.b}, [(A, tam_mat(self.b))])
        self.assertEqual(r.danh_tinh, {1: None, 2: None})
        self.assertEqual(self.ly_do(), [(1, "CN_A", GAN), (1, None, TRUNG), (2, None, TRUNG)])

    def test_mat_nguoi_ben_canh_khong_gan_nham(self):
        a, b = nguoi(500), nguoi(600)  # chong nhau 40 px, IoU 0,17: tat nghi ngo de chi thu buoc chon mat
        for ten, mat in (("mat B trong ca hai vung dau", [(B, (620, 240))]), ("ngoai vung dau A, trong phan noi", [(B, (650, 240))]),
                         ("hai mat trong vung dau A", [(A, (550, 240)), (B, (620, 240))])):
            with self.subTest(ten):
                self.dung(iou_nghi_ngo=0.9)
                self.assertIsNone(self.chay(12, {1: a, 2: b}, mat).danh_tinh[1])
        self.dung(iou_nghi_ngo=0.9)  # nguoi ben canh khong co box rieng: van thay hai mat -> bo
        self.assertIsNone(self.chay(12, {1: nguoi(500, rong=300)}, [(A, (560, 240)), (B, (720, 240))]).danh_tinh[1])

    def test_khong_ai_bi_bo_doi(self):
        """2 nguoi la khong bao gio co ten + 2 nguoi co ten: ai cung duoc lay vector deu."""
        ds = {k + 1: nguoi(20 + 300 * k) for k in range(4)}
        mat = [(ai, tam_mat(b)) for ai, b in zip((LA, MO, A, B), ds.values())]
        self.chay(20, ds, mat)
        self.mat.dem.clear()
        r = self.chay(100, ds, mat)  # 20 giay, 100 vector
        self.assertEqual(r.danh_tinh, {1: None, 2: None, 3: "CN_A", 4: "CN_B"})
        self.assertGreaterEqual(min(self.mat.dem[A], self.mat.dem[B]), 4)  # it nhat 5 giay mot lan
        self.assertLessEqual(abs(self.mat.dem[LA] - self.mat.dem[MO]), 1)
        self.assertEqual(sum(self.mat.dem.values()), 100)


class ScriptTest(unittest.TestCase):
    def chay_script(self, tmp: Path, *tham_so, doc_mau) -> str:
        """Chay main() that tren tep video nho, chi thay YOLO, YuNet, bo nhan dang va viec doc CSDL."""
        video, b = tmp / "v.avi", nguoi()
        g = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (RONG, CAO))
        for _ in range(10):
            g.write(np.zeros((CAO, RONG, 3), np.uint8))
        g.release()
        phat_hien = PhatHienGia(lambda i: [("Person", b, 0.9)])
        phat_hien.warmup = lambda: None

        class Mat(MatGia):
            def detect(self, anh, long_side=None):
                anh = np.zeros_like(anh)
                anh[100, anh.shape[1] // 2, 0] = A
                return super().detect(anh)

            def align(self, khung, r):
                return A
        m, ra = Mat(), io.StringIO()
        with mock.patch.object(sys, "argv", ["x", "--nguon", str(video), "--khong-hien", "--luu", *tham_so]), \
                mock.patch.object(xem_giam_sat, "THU_MUC", tmp / "kq"), mock.patch.object(xem_giam_sat, "ROOT", tmp), \
                mock.patch.object(xem_giam_sat, "doc_mau", doc_mau), mock.patch.object(xem_giam_sat, "load_settings", lambda: cai_dat(**GS)), \
                mock.patch("src.giam_sat.theo_doi.TheoDoi", lambda s: TheoDoi(s, phat_hien)), \
                mock.patch("src.giam_sat.danh_tinh.tao_nhan_ten", lambda s, k: NhanTen(s, m, m, m, k)), \
                contextlib.redirect_stdout(ra), contextlib.redirect_stderr(ra):
            xem_giam_sat.main()
        return ra.getvalue()

    def test_nhan_ten_ghi_csv_khong_co_vector(self):
        with tempfile.TemporaryDirectory() as t:
            ra = self.chay_script(Path(t), "--nhan-ten", doc_mau=lambda s: {k: v * 0.98765 for k, v in MAU.items()})
            tep = {p.name: p.read_text(encoding="utf-8-sig") for p in Path(t).glob("kq/*/*.csv")}
        self.assertEqual(tep["doi_danh_tinh.csv"].split("\n")[:-1], ["giay,ma_nguoi,ma_cong_nhan,ly_do", "0.40,1,CN_A,gắn"])
        self.assertEqual(tep["doi_trang_thai.csv"].strip(), "giay,ma_nguoi,mon,trang_thai")
        for x in ("0.98", "array", "[["):
            self.assertNotIn(x, ra + "".join(tep.values()))

    def test_khong_nhan_ten_thi_khong_doc_csdl(self):
        doc = mock.Mock(side_effect=AssertionError("khong duoc mo CSDL"))
        with tempfile.TemporaryDirectory() as t:
            self.chay_script(Path(t), doc_mau=doc)
            self.assertEqual([p.name for p in Path(t).glob("kq/*/*.csv")], ["doi_trang_thai.csv"])
        doc.assert_not_called()

    def test_doc_mau_chi_lay_nguoi_du_dieu_kien_va_khong_ghi(self):
        from app.db import Database, utcnow
        from app.models import FaceSample, Worker
        s = cai_dat()
        s["face"].update(recognizer="w600k_r50", min_samples=3)
        with tempfile.TemporaryDirectory() as t:
            url = f"sqlite:///{Path(t, 'x.db').as_posix()}"
            db = Database(url)
            db.create_all()
            with db.session() as q:
                for ma, dang_lam, dong_y, so_mau, ban in (("OK", True, True, 3, "buffalo_l_w600k_r50"), ("NGHI", False, True, 3, "buffalo_l_w600k_r50"),
                                                          ("CHUA", True, False, 3, "buffalo_l_w600k_r50"), ("IT", True, True, 2, "buffalo_l_w600k_r50"),
                                                          ("CU", True, True, 3, "sface_2021dec")):
                    w = Worker(code=ma, full_name=ma, consent_at=utcnow() if dong_y else None, **({} if dang_lam else {"status": "nghi_viec"}))
                    w.samples = [FaceSample(embedding=np.ones(512, "<f4").tobytes(), quality=0.9, thumb_path="x", source="upload",
                                            model_version=ban, dim=512) for _ in range(so_mau)]
                    q.add(w)
                q.commit()
            db.engine.dispose()
            truoc = Path(t, "x.db").read_bytes()
            with mock.patch("app.config.load_app_config", lambda: SimpleNamespace(database_url=url)):
                mau = xem_giam_sat.doc_mau(s)
            self.assertEqual({k: v.shape for k, v in mau.items()}, {"OK": (3, 512)})
            self.assertEqual(Path(t, "x.db").read_bytes(), truoc)

    def test_nhan_hien_ma_cong_nhan(self):
        self.assertEqual(nhan(2, {MU: DU}, "CN008"), "#2 CN008  Mũ: đủ")


if __name__ == "__main__":
    unittest.main()
