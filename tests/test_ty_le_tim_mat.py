"""Tim mat tren khung thu nho o luot cong chi khuon mat (cong_nhanh.ty_le_tim_mat, DA1 23/12/2026).

- canh_dai_theo_ty_le: ti le -> canh dai dua vao FaceDetector.detect; >= 1 thi giu nguyen khung.
- FaceDetector.detect thu nho: khung mat va 5 diem moc nhan lai ve khung goc THEO TUNG TRUC (kich thuoc le), score giu.
- FaceOnlyRound: YuNet nhan khung thu nho; min_face_px, chieu rong mat, can mat, chong gia mao deu theo khung GOC.
- Cau hinh: settings.yaml va mac dinh trong code 0,5; gia tri ngoai (0; 1] bi tu choi.
- Mo hinh that (co YuNet va video cong_gia_v1): toa do o ti le 0,5 gan toa do o ti le 1.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_ty_le_tim_mat.py -v
"""
import copy
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fakes import SETTINGS  # noqa: E402
from test_face import face  # noqa: E402

from src.config import DEFAULT_SETTINGS, MAC_DINH_DO_AN, load_settings  # noqa: E402
from src.face.analyze import CO_MAT, KHONG_THAY_MAT  # noqa: E402
from src.face.face_detector import COT_X, COT_Y, FaceDetector, canh_dai_theo_ty_le  # noqa: E402
from src.gate.round_face import FaceOnlyRound  # noqa: E402

KHUNG = np.zeros((720, 1280, 3), np.uint8)   # co webcam laptop


class YuNetGia:
    """Thay cv2.FaceDetectorYN: ghi kich thuoc anh nhan duoc, tra cac dong YuNet theo toa do ANH DUA VAO."""

    def __init__(self, rows):
        self.rows = np.asarray(rows, np.float32).reshape(-1, 15)
        self.anh, self.input_size = [], []

    def setInputSize(self, size):
        self.input_size.append(tuple(size))

    def detect(self, img):
        self.anh.append(img.shape)
        return 1, self.rows.copy()


def fd_gia(rows) -> FaceDetector:
    fd = FaceDetector.__new__(FaceDetector)  # khong nap mo hinh
    fd._det, fd._size = YuNetGia(rows), None
    return fd


class GhiLai:
    """Bo can mat / chong gia mao gia: ghi (kich thuoc khung, dong mat) nhan duoc."""

    def __init__(self):
        self.goi = []

    def align(self, image, row):
        self.goi.append((image.shape, np.asarray(row).copy()))
        return np.zeros((112, 112, 3), np.uint8)

    def p_that(self, image, row):
        self.goi.append((image.shape, np.asarray(row).copy()))
        return 0.95


class RecGia:
    ten, phien_ban, dim = "gia", "gia_v1", 4

    def embed(self, anh):
        return np.tile(np.asarray([1.0, 0, 0, 0], np.float32), (len(anh), 1))


def cfg(ty_le: float) -> dict:
    s = copy.deepcopy(SETTINGS)
    s["gate"]["che_do"] = "chi_khuon_mat"
    s["cong_nhanh"].update(ty_le_tim_mat=ty_le, so_khung_nhan_dang=2, so_khung_toi_da=3, dung_som=True)
    s["chong_gia_mao"].update(bat=True, so_khung_toi_thieu=2, nguong_that=0.7)
    s["face"].update(min_face_px=50, multi_min_px=40, multi_min_ratio=0.7, quality_full_width_px=100)
    return s


def chay_luot(ty_le: float, rows_dua_vao):
    fd, can, spoof = fd_gia(rows_dua_vao), GhiLai(), GhiLai()
    rnd = FaceOnlyRound(None, cfg(ty_le), fd, can, RecGia(), spoof)
    t0 = time.perf_counter()
    for _ in range(2):
        rnd.add(KHUNG)
    return rnd.finish(t0), fd._det, can, spoof


class CanhDaiTest(unittest.TestCase):
    def test_ty_le_sang_canh_dai(self):
        self.assertEqual(canh_dai_theo_ty_le(KHUNG.shape, 0.5), 640)
        self.assertEqual(canh_dai_theo_ty_le((854, 480, 3), 0.5), 427)
        self.assertEqual(canh_dai_theo_ty_le(KHUNG.shape, 0.75), 960)
        for t in (1, 1.0, None):
            self.assertIsNone(canh_dai_theo_ty_le(KHUNG.shape, t))


class NhanVeKhungGocTest(unittest.TestCase):
    def test_khung_va_5_diem_moc_nhan_doi_score_giu(self):
        nho = face(100, 50, 30, 36, score=0.93)
        fd = fd_gia([nho])
        rows = fd.detect(KHUNG, long_side=640).rows
        self.assertEqual(fd._det.anh, [(360, 640, 3)])
        self.assertEqual(fd._det.input_size, [(640, 360)])
        np.testing.assert_allclose(rows[0, :14], np.asarray(nho[:14]) * 2, rtol=1e-6)
        self.assertAlmostEqual(float(rows[0, 14]), 0.93, places=6)

    def test_kich_thuoc_le_nhan_theo_tung_truc(self):
        khung = np.zeros((721, 1281, 3), np.uint8)
        nho = face(100, 50, 30, 36)
        fd = fd_gia([nho])
        rows = fd.detect(khung, long_side=640).rows
        self.assertEqual(fd._det.anh, [(360, 640, 3)])  # round(721 * 640 / 1281) = 360
        np.testing.assert_allclose(rows[0, COT_X], np.asarray(nho)[COT_X] * 1281 / 640, rtol=1e-6)
        np.testing.assert_allclose(rows[0, COT_Y], np.asarray(nho)[COT_Y] * 721 / 360, rtol=1e-6)

    def test_khong_thu_nho_thi_giu_nguyen(self):
        goc = face(300, 100, 80)
        fd = fd_gia([goc])
        rows = fd.detect(KHUNG).rows
        self.assertEqual(fd._det.anh, [(720, 1280, 3)])
        np.testing.assert_allclose(rows[0], goc, rtol=1e-6)


class LuotDungKhungGocTest(unittest.TestCase):
    def test_yunet_nhan_khung_nho_con_lai_dung_khung_goc(self):
        nho = face(300, 100, 30)  # rong 30 px tren khung nho = 60 px khung goc
        out, det, can, spoof = chay_luot(0.5, [nho])
        self.assertEqual(det.anh, [(360, 640, 3)] * 2)
        km = out["khuon_mat"]
        self.assertEqual((km["trang_thai"], km["so_khung_co_mat"], km["rong_mat_px"]), (CO_MAT, 2, 60))
        self.assertEqual(km["chong_gia_mao"]["so_khung"], 2)
        for shape, row in can.goi + spoof.goi:  # can mat va chong gia mao: khung goc, toa do khung goc
            self.assertEqual(shape, (720, 1280, 3))
            np.testing.assert_allclose(row[:14], np.asarray(nho[:14]) * 2, rtol=1e-6)
        self.assertEqual(len(can.goi), 2)

    def test_min_face_px_tinh_theo_khung_goc(self):
        # 26 px tren khung nho (< 50) = 52 px khung goc (>= 50): VAN nhan
        out = chay_luot(0.5, [face(300, 100, 26)])[0]
        self.assertEqual((out["khuon_mat"]["trang_thai"], out["khuon_mat"]["rong_mat_px"]), (CO_MAT, 52))
        # 22 px tren khung nho = 44 px khung goc (< 50): khong nhan, khong can mat
        out, _, can, spoof = chay_luot(0.5, [face(300, 100, 22)])
        self.assertEqual((out["khuon_mat"]["trang_thai"], out["khuon_mat"]["so_khung_co_mat"]), (KHONG_THAY_MAT, 0))
        self.assertEqual((can.goi, spoof.goi), ([], []))

    def test_ty_le_1_tim_tren_khung_day_du(self):
        out, det, can, _ = chay_luot(1.0, [face(600, 200, 60)])
        self.assertEqual(det.anh, [(720, 1280, 3)] * 2)
        self.assertEqual(out["khuon_mat"]["rong_mat_px"], 60)
        np.testing.assert_allclose(can.goi[0][1], face(600, 200, 60), rtol=1e-6)

    def test_thieu_khoa_thi_khung_day_du(self):  # settings dung tay khong co khoa (test cu): nhu truoc
        s = cfg(0.5)
        del s["cong_nhanh"]["ty_le_tim_mat"]
        fd = fd_gia([face(600, 200, 60)])
        FaceOnlyRound(None, s, fd, GhiLai(), RecGia(), GhiLai()).add(KHUNG)
        self.assertEqual(fd._det.anh, [(720, 1280, 3)])


class CauHinhTest(unittest.TestCase):
    def doc(self, value):
        data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
        data["cong_nhanh"]["ty_le_tim_mat"] = value
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.yaml"
            path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
            return load_settings(path)

    def test_mac_dinh_0_5(self):
        self.assertEqual(load_settings()["cong_nhanh"]["ty_le_tim_mat"], 0.5)
        self.assertEqual(MAC_DINH_DO_AN["cong_nhanh"]["ty_le_tim_mat"], 0.5)

    def test_gia_tri_hop_le_va_sai(self):
        for v in (1, 0.75, 0.25):
            self.assertEqual(self.doc(v)["cong_nhanh"]["ty_le_tim_mat"], v)
        for v in (0, -0.5, 1.5, "nua", True, None):
            with self.subTest(v=v), self.assertRaises(ValueError) as ctx:
                self.doc(v)
            self.assertIn("cong_nhanh.ty_le_tim_mat", str(ctx.exception))


VIDEO = ROOT / "data" / "raw" / "cong_gia_v1" / "du_do_01.mp4"
_face = load_settings()["face"]


@unittest.skipUnless(Path(_face["detector_model"]).exists() and VIDEO.exists(), "chua co YuNet hoac video cong_gia_v1")
class YuNetThatTest(unittest.TestCase):
    def test_ty_le_0_5_gan_ty_le_1(self):
        import cv2
        from src.face.face_detector import face_detector_from_settings
        fd = face_detector_from_settings(_face)
        cap = cv2.VideoCapture(str(VIDEO))
        for idx in (10, 60):
            cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
            frame = cap.read()[1]
            full = fd.detect(frame).rows
            nho = fd.detect(frame, long_side=canh_dai_theo_ty_le(frame.shape, 0.5)).rows
            self.assertEqual(len(nho), len(full))
            a, b = full[np.argmax(full[:, 2])], nho[np.argmax(nho[:, 2])]
            w = float(a[2])
            self.assertLess(abs(float(b[2]) - w) / w, 0.15)  # chieu rong mat (px khung goc) lech < 15 %
            lech_moc = np.linalg.norm(a[4:14].reshape(5, 2) - b[4:14].reshape(5, 2), axis=1)
            self.assertLess(float(lech_moc.max()), 0.12 * w)  # 5 diem moc lech < 12 % chieu rong mat
        cap.release()


if __name__ == "__main__":
    unittest.main()
