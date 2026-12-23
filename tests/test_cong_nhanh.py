"""Test DA1 phan B-C (PROMPT_DA1_KHUON_MAT.md muc G): cong chi khuon mat (FaceOnlyRound, GateWorker che do moi),
backend (KHONG_KIEM_TRA, GIA_MAO, diem noi dieu kien vao lam), chong gia mao (AntiSpoof), giao dien bo nhan dang chung
(SFace, AuraFace), chon mat chinh khong YOLO. Phan lon dung mo hinh GIA; test can mo hinh that (SFace, AuraFace,
MiniFASNet) bo qua kem thong bao khi thieu tep trong so.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -v"""
import copy
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from app_helpers import SETTINGS as APP_SETTINGS, add_admin, add_shift, add_worker, make_db, near, nhan_dien, vn
from fakes import CAM_CFG, FRAME, ZONE, FakeCapture
from sqlalchemy import select
from test_face import HEAD_FACE, face

from app.models import AttendanceSegment, Gate, PpeCheck
from app.services import dieu_kien
from app.services.cham_cong import BO_QUA_TRUNG, GHI_RA, GHI_VAO, KHONG_GHI, NGOAI_GIO_VAO
from app.services.luot import (DA_NHAN_RA, DO, GIA_MAO, KHONG_NHAN_RA, KHONG_THAY_MAT, NGHI_GIA_MAO, VANG, XANH,
                               LuotKiemTra, phan_loai_luot, xu_ly_luot)
from src.checkpoint.camera import CameraReader
from src.checkpoint.evaluate import NHIEU_NGUOI
from src.config import DEFAULT_SETTINGS, load_settings
from src.face.analyze import chon_mat_chinh_khong_yolo
from src.face.anti_spoof import AntiSpoof, anti_spoof_from_settings, cat_mat, vung_cat
from src.face.face_detector import Faces
from src.face.match import l2_normalize
from src.face.recognizers.auraface import tien_xu_ly
from src.face.recognizers.factory import NguongChuaHieuChinh, nguong_nhan_dang, tao_bo_nhan_dang, tao_bo_nhan_dang_cong
from src.face.recognizers.lat_ngang import LatNgang
from src.gate.round_face import (CHUA_KET_LUAN, GIA_MAO as KL_GIA_MAO, KHONG_KIEM_TRA, TAT, THAT, FaceOnlyRound,
                                 evaluate_face_round)
from src.gate.state import CHO_ROI_DI
from src.gate.worker import GateWorker

# Co dinh tham so test dua vao (gia tri DE_TAI_DO_AN.md muc 8), doi settings.yaml khong lam hong test.
CN = {"trigger_frames": 2, "thoi_gian_toi_da_s": 0.8, "so_khung_toi_da": 5, "so_khung_nhan_dang": 2, "dung_som": True,
      "cooldown_seconds": 3}
CGM = {"bat": True, "model": None, "model_v1se": None, "ty_le_cat": 2.7, "ty_le_cat_v1se": 4.0, "nguong_that": 0.7,
       "so_khung_toi_thieu": 2, "thu_lai_giay": 30}


def cfg(base=APP_SETTINGS, **cgm) -> dict:
    s = copy.deepcopy(base)
    s["gate"]["che_do"] = "chi_khuon_mat"
    s["cong_nhanh"] = dict(CN)
    s["chong_gia_mao"] = {**CGM, **cgm}
    s["face"].update(min_face_px=50, multi_min_px=40, multi_min_ratio=0.7, quality_full_width_px=100)
    s["checkpoint"]["multi_person_ratio"] = 0.5
    return s


S = cfg()
CHU_BAO_HO = re.compile(r"\b(mũ|áo)\b|bảo hộ|phản quang", re.IGNORECASE)


# --- mo hinh gia ---
class ScriptFaces:
    """Bo tim mat gia: khung thu i tra script[i] (het script thi lap lai dong cuoi)."""

    def __init__(self, *frames_rows):
        self.script = [np.asarray(r, np.float32).reshape(-1, 15) for r in frames_rows]
        self.calls = 0

    def detect(self, image, long_side=None):
        rows = self.script[min(self.calls, len(self.script) - 1)]
        self.calls += 1
        return Faces(rows.copy())


class FakeAligner:
    def __init__(self):
        self.calls = 0

    def align(self, image, row):
        self.calls += 1
        return np.full((112, 112, 3), int(row[0]) % 256, np.uint8)


class FakeRecognizer:
    """128 chieu nhu SFace; tra vector gan mat so `face_index` (khop mau gia cua add_worker)."""
    ten, phien_ban, dim = "gia", "gia_v1", 128

    def __init__(self, face_index: int = 0):
        self.face_index, self.batches = face_index, []

    def embed(self, anh_can):
        self.batches.append(len(anh_can))
        return np.stack([near(self.face_index, seed=20 + k) for k in range(len(anh_can))]).astype(np.float32)


def fake_spoof(p: float, calls: list | None = None) -> AntiSpoof:
    """AntiSpoof THAT voi mo hinh gia tra logit sao cho xac suat lop 1 (that) = p."""
    b = float(np.log(2 * p / (1 - p)))

    def model(x):
        if calls is not None:
            calls.append(x)
        return np.array([[0.0, b, 0.0]] * len(x), np.float32)
    return AntiSpoof(mo_hinh=model, ty_le_cat=2.7)


def chay_luot(faces_per_frame, p_that=0.95, settings=S, n=5, face_index=0, spoof=True):
    rec = FakeRecognizer(face_index)
    r = evaluate_face_round([FRAME] * n, ZONE, settings, ScriptFaces(*faces_per_frame), FakeAligner(), rec,
                            fake_spoof(p_that) if spoof else None)
    return r, rec


def khong_co_vector(test: unittest.TestCase, obj, path="") -> None:
    """Khong co khoa 'vector...' va khong co day so dai >= 128 o bat ky dau."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            test.assertNotIn("vector", str(k), f"{path}.{k}")
            khong_co_vector(test, v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        test.assertFalse(len(obj) >= 128 and all(isinstance(x, (int, float)) for x in obj), f"{path}: day so dai")
        for i, v in enumerate(obj):
            khong_co_vector(test, v, f"{path}[{i}]")


# --- C.1 chon mat chinh ---
class ChonMatChinhTest(unittest.TestCase):
    def test_mat_rong_nhat_trong_khoang_x_va_du_lon(self):
        rows = [face(400, 100, 60), face(600, 100, 90), face(1100, 100, 200), face(500, 300, 40)]
        self.assertEqual(chon_mat_chinh_khong_yolo(rows, (320, 960), 50), 1)  # 1100 ngoai vung, 40 < 50

    def test_khong_co_mat_hop_le(self):
        self.assertIsNone(chon_mat_chinh_khong_yolo([], (320, 960), 50))
        self.assertIsNone(chon_mat_chinh_khong_yolo([face(100, 100, 80), face(600, 100, 30)], (320, 960), 50))


# --- C.2 FaceOnlyRound ---
class FaceOnlyRoundTest(unittest.TestCase):
    def test_k2_mot_mat_hop_le_p_that_cao(self):
        r, rec = chay_luot([[HEAD_FACE]] * 3, n=3)
        km = r["khuon_mat"]
        self.assertEqual((r["ket_qua"], r["ly_do"], km["trang_thai"]), (KHONG_KIEM_TRA, None, "CO_MAT"))
        self.assertLessEqual(len(km["vectors"]), CN["so_khung_nhan_dang"])
        self.assertEqual(rec.batches, [2])  # chi lay vector 1 lan, theo lo, cho cac khung tot nhat
        self.assertEqual(km["chong_gia_mao"]["ket_luan"], THAT)
        self.assertEqual(km["mo_hinh"], "gia_v1")
        self.assertEqual(set(r["ms_buoc"]), {"tim_mat", "chong_gia_mao", "can", "nhan_dang", "tong"})
        self.assertIsNotNone(r["anh_jpeg"])

    def test_k3_du_khung_tot_thi_ket_thuc_som(self):
        r, _ = chay_luot([[HEAD_FACE]], n=5)
        self.assertEqual(r["so_khung"], 2)
        self.assertLess(r["so_khung"], CN["so_khung_toi_da"])
        s = copy.deepcopy(S)
        s["cong_nhanh"]["dung_som"] = False
        r, _ = chay_luot([[HEAD_FACE]], settings=s, n=7)
        self.assertEqual(r["so_khung"], CN["so_khung_toi_da"])  # khong dung som: toi da so_khung_toi_da

    def test_chon_khung_chat_luong_cao_nhat(self):
        rows = [[face(600, 100, 55, score=0.8)], [face(600, 100, 70, score=0.95)], [face(600, 100, 60, score=0.9)]]
        s = copy.deepcopy(S)
        s["cong_nhanh"]["dung_som"] = False
        r, _ = chay_luot(rows, settings=s, n=3)
        self.assertEqual(r["khuon_mat"]["chat_luong"], [0.665, 0.54])  # 0.95x0.7, 0.9x0.6 (bo 0.8x0.55)

    def test_k4_het_gio_khong_co_mat_hop_le(self):
        for rows in ([], [face(100, 100, 80)], [face(600, 100, 30)]):  # khong mat / ngoai vung / qua nho
            with self.subTest(rows=rows):
                r, rec = chay_luot([rows], n=5)
                self.assertEqual((r["ket_qua"], r["khuon_mat"]["trang_thai"], len(r["khuon_mat"]["vectors"])),
                                 (KHONG_KIEM_TRA, KHONG_THAY_MAT, 0))
                self.assertEqual(r["so_khung"], 5)
                self.assertEqual(rec.batches, [])

    def test_k5_nua_so_khung_co_hai_mat_cung_co(self):
        r, _ = chay_luot([[HEAD_FACE, face(780, 130, 58)]] * 2, n=5)
        self.assertEqual((r["ket_qua"], r["ly_do"]), (NHIEU_NGUOI, "nhieu_mat"))

    def test_k6_nguoi_phia_sau_mat_nho_khong_tinh(self):
        r, _ = chay_luot([[HEAD_FACE, face(780, 130, 40)]] * 2, n=5)  # 40 < 0.7 x 60
        self.assertEqual((r["ket_qua"], r["khuon_mat"]["ty_le_khung_nhieu_mat"]), (KHONG_KIEM_TRA, 0.0))

    def test_gia_mao_ket_luan_va_chua_du_khung(self):
        r, _ = chay_luot([[HEAD_FACE]], p_that=0.2)
        c = r["khuon_mat"]["chong_gia_mao"]
        self.assertEqual((c["ket_luan"], c["so_khung"], c["p_that_tb"]), (KL_GIA_MAO, 2, 0.2))
        # chi 1 khung thay mat: chua ket luan -> khong chac thi khong ghi cong (bo vector)
        r, rec = chay_luot([[HEAD_FACE], []], n=5)
        c = r["khuon_mat"]["chong_gia_mao"]
        self.assertEqual((c["ket_luan"], c["so_khung"]), (CHUA_KET_LUAN, 1))
        self.assertEqual((r["khuon_mat"]["trang_thai"], len(r["khuon_mat"]["vectors"]), rec.batches),
                         (KHONG_THAY_MAT, 0, []))

    def test_tat_chong_gia_mao(self):
        r, _ = chay_luot([[HEAD_FACE]], settings=cfg(bat=False))
        self.assertEqual(r["khuon_mat"]["chong_gia_mao"], {"p_that_tb": None, "so_khung": 0, "ket_luan": TAT})
        self.assertEqual((r["so_khung"], len(r["khuon_mat"]["vectors"])), (2, 2))


# --- C.3 GateWorker / GateService ---
class GateWorkerChiKhuonMatTest(unittest.TestCase):
    def test_vong_lap_cong_che_do_moi(self):
        s = copy.deepcopy(S)
        s["gate"].update(idle_max_fps=200)
        s["cong_nhanh"].update(thoi_gian_toi_da_s=0.5)
        results = []
        rec = FakeRecognizer()
        with CameraReader("0", CAM_CFG, capture_factory=lambda src: FakeCapture(read_delay=0.01)) as cam:
            worker = GateWorker(cam, ZONE, s, None, ScriptFaces([HEAD_FACE]), FakeAligner(),
                                on_result=lambda r: results.append(r) or True, recognizer=rec, anti_spoof=fake_spoof(0.9))
            self.assertEqual((worker.gate_cfg["trigger_frames"], worker.gate_cfg["cooldown_seconds"]), (2, 3))
            t = time.monotonic()
            while not results and time.monotonic() - t < 5:
                worker.step()
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertEqual(r["ket_qua"], KHONG_KIEM_TRA)
        self.assertIn("tu_luc_thay_mat_ms", r)
        self.assertLess(r["so_khung"], CN["so_khung_toi_da"])
        self.assertEqual((worker.state.phase, worker.state.recorded), (CHO_ROI_DI, True))

    def test_k20_che_do_chi_khuon_mat_khong_nap_yolo(self):
        from app.gate_service import load_gate_models
        with mock.patch("src.checkpoint.detector.get_detector", side_effect=AssertionError("khong duoc nap YOLO")), \
                mock.patch("src.face.face_detector.face_detector_from_settings", return_value="yunet"), \
                mock.patch("src.face.face_embedder.face_embedder_from_settings", return_value="sface"), \
                mock.patch("src.face.recognizers.factory.tao_bo_nhan_dang_cong", return_value="bo_nhan_dang"), \
                mock.patch("src.face.anti_spoof.anti_spoof_from_settings", return_value="chong_gia_mao"):
            self.assertEqual(load_gate_models(S), (None, "yunet", "sface", "bo_nhan_dang", "chong_gia_mao"))
            with mock.patch("src.checkpoint.detector.get_detector", return_value="yolo"):  # che do cu van nap YOLO
                self.assertEqual(load_gate_models(APP_SETTINGS), ("yolo", "yunet", "sface"))


# --- C.4 backend ---
class BackendCongNhanhTest(unittest.TestCase):
    """CSDL moi: ca 07:00-17:00, An = mat so 0, Binh = mat so 1 (mau SFace gia 128 chieu)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = make_db()
        self.s = self.db.session()
        add_admin(self.s)
        add_shift(self.s)
        self.an = add_worker(self.s, "CN001", "Nguyễn Văn An", face_index=0)
        self.binh = add_worker(self.s, "CN002", "Trần Thị Bình", face_index=1)
        self.nd = nhan_dien()

    def tearDown(self):
        self.s.close()
        self.db.engine.dispose()
        self.tmp.cleanup()

    def luot(self, t, faces=((HEAD_FACE,),), p_that=0.95, face_index=0, settings=S, spoof=True) -> dict:
        r, _ = chay_luot([list(f) for f in faces], p_that=p_that, settings=settings, face_index=face_index, spoof=spoof)
        return xu_ly_luot(self.s, LuotKiemTra.tu_ket_qua_cong(r, t), settings=settings, nhan_dien=self.nd,
                          image_dir=self.dir / "anh_luot")

    def check(self, ev) -> PpeCheck:
        self.s.expire_all()
        return self.s.get(PpeCheck, ev["id"])

    def mo(self) -> list:
        self.s.expire_all()
        return self.s.scalars(select(AttendanceSegment).where(AttendanceSegment.ra_at.is_(None))).all()

    def test_k8_khong_kiem_tra_nhan_ra_trong_cua_so_vao(self):
        ev = self.luot(vn(29, 7, 0))
        c = self.check(ev)
        self.assertEqual((ev["hanh_dong"], ev["mau"], c.result, c.face_status, c.worker_id),
                         (GHI_VAO, XANH, KHONG_KIEM_TRA, DA_NHAN_RA, self.an.id))
        self.assertEqual(ev["thong_bao"], "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00")

    def test_k9_khong_kiem_tra_ngoai_cua_so_vao(self):
        ev = self.luot(vn(29, 5, 30))
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"]), (KHONG_GHI, NGOAI_GIO_VAO))

    def test_k7_gia_mao_khong_ghi_ca_vao_lan_ra(self):
        # buoc 1: luot nghi gia mao dau tien -> vang, cho thu lai, chua ghi GIA_MAO
        ev = self.luot(vn(29, 7, 0), p_that=0.3)
        c = self.check(ev)
        self.assertEqual((c.face_status, c.worker_id, c.action, c.action_reason, c.face_score),
                         (NGHI_GIA_MAO, None, KHONG_GHI, "chua_xac_thuc", None))
        self.assertEqual((ev["mau"], ev["thong_bao"], ev["cong_nhan"], ev["ghi_cong"]),
                         (VANG, "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera", None, False))
        self.assertEqual((c.detail["nhan_dien"]["gan_nhat_ma"], c.detail["nhan_dien"]["chi_tham_khao"]), ("CN001", True))
        # buoc 2: nghi tiep trong 30 giay -> do, GIA_MAO, luu anh
        ev = self.luot(vn(29, 7, 0, 20), p_that=0.3)
        c = self.check(ev)
        self.assertEqual((c.face_status, c.worker_id, c.action, c.action_reason, c.face_score),
                         (GIA_MAO, None, KHONG_GHI, "gia_mao", None))
        self.assertEqual((ev["mau"], ev["thong_bao"], ev["cong_nhan"], ev["ghi_cong"]),
                         (DO, "Không xác thực được khuôn mặt. Mời gặp cán bộ", None, False))
        # nguoi giong nhat chi de tham khao trong detail
        self.assertEqual((c.detail["nhan_dien"]["gan_nhat_ma"], c.detail["nhan_dien"]["chi_tham_khao"]), ("CN001", True))
        self.assertTrue(c.image_path and (self.dir / "anh_luot" / c.image_path).is_file())
        self.assertEqual(self.mo(), [])
        # da co phien mo: luot gia mao cung KHONG ghi RA (ca buoc 1 lan buoc 2)
        self.luot(vn(29, 7, 5))
        self.assertEqual(len(self.mo()), 1)
        ev = self.luot(vn(29, 16, 0), p_that=0.3)
        self.assertEqual((ev["hanh_dong"], ev["trang_thai_mat"]), (KHONG_GHI, NGHI_GIA_MAO))
        ev = self.luot(vn(29, 16, 0, 10), p_that=0.3)
        self.assertEqual((ev["hanh_dong"], ev["trang_thai_mat"]), (KHONG_GHI, GIA_MAO))
        self.assertEqual(len(self.mo()), 1)
        self.assertEqual(phan_loai_luot(KHONG_KIEM_TRA, False, KHONG_GHI, "gia_mao"), DO)
        self.assertEqual(phan_loai_luot(KHONG_KIEM_TRA, False, KHONG_GHI, "chua_xac_thuc"), VANG)

    def test_gia_mao_hai_buoc_qua_30_giay_hoac_bi_ngat(self):
        self.assertEqual(self.luot(vn(29, 7, 0), p_that=0.3)["trang_thai_mat"], NGHI_GIA_MAO)
        # qua thu_lai_giay (31 giay sau): lai la buoc 1
        self.assertEqual(self.luot(vn(29, 7, 0, 31), p_that=0.3)["trang_thai_mat"], NGHI_GIA_MAO)
        # dung 30 giay sau luot nghi truoc: buoc 2
        self.assertEqual(self.luot(vn(29, 7, 1, 1), p_that=0.3)["trang_thai_mat"], GIA_MAO)
        # sau GIA_MAO, nghi tiep trong 30 giay: van do
        self.assertEqual(self.luot(vn(29, 7, 1, 10), p_that=0.3)["trang_thai_mat"], GIA_MAO)
        # mot luot binh thuong xen giua lam dut chuoi
        ev = self.luot(vn(29, 7, 1, 15))
        self.assertEqual((ev["trang_thai_mat"], ev["hanh_dong"]), (DA_NHAN_RA, GHI_VAO))
        self.assertEqual(self.luot(vn(29, 7, 1, 20), p_that=0.3)["trang_thai_mat"], NGHI_GIA_MAO)

    def test_gia_mao_hai_buoc_tinh_theo_tung_cong(self):
        cong = Gate(name="Cổng phụ", camera_source="0", zone=[[0, 0], [1, 0], [1, 1], [0, 1]], rotate=0)
        self.s.add(cong)
        self.s.commit()
        luot = lambda t, gate_id: xu_ly_luot(  # noqa: E731
            self.s, LuotKiemTra.tu_ket_qua_cong(chay_luot([[HEAD_FACE]], p_that=0.3, settings=S)[0], t), settings=S,
            nhan_dien=self.nd, image_dir=self.dir / "anh_luot", gate_id=gate_id)
        self.assertEqual(luot(vn(29, 7, 0), None)["trang_thai_mat"], NGHI_GIA_MAO)
        self.assertEqual(luot(vn(29, 7, 0, 10), cong.id)["trang_thai_mat"], NGHI_GIA_MAO)  # cong khac: chua tinh
        self.assertEqual(luot(vn(29, 7, 0, 20), None)["trang_thai_mat"], GIA_MAO)

    def test_chong_gia_mao_tat_thi_khong_xet(self):
        ev = self.luot(vn(29, 7, 0), p_that=0.3, settings=cfg(bat=False), spoof=False)
        self.assertEqual(ev["hanh_dong"], GHI_VAO)
        # luot co diem "that" thap nhung settings tat chong gia mao: backend khong xet
        r, _ = chay_luot([[HEAD_FACE]], p_that=0.3)
        luot = LuotKiemTra.tu_ket_qua_cong(r, vn(29, 8, 0))
        ev = xu_ly_luot(self.s, luot, settings=cfg(bat=False), nhan_dien=self.nd, image_dir=self.dir / "anh_luot")
        self.assertNotEqual(ev["trang_thai_mat"], GIA_MAO)

    def test_nhieu_nguoi_khong_ghi(self):
        ev = self.luot(vn(29, 7, 0), faces=((HEAD_FACE, face(780, 130, 58)),))
        self.assertEqual((ev["ket_qua"], ev["hanh_dong"], ev["thong_bao"]), (NHIEU_NGUOI, KHONG_GHI, "Mời từng người một"))

    def test_k10_cau_thong_bao_khong_noi_ve_mu_ao(self):
        with mock.patch("app.services.cham_cong.kiem_tra_dieu_kien_vao_lam",
                        return_value=dieu_kien.DieuKienVaoLam(dieu_kien.DO, ["the an toan het han"])):
            # dieu kien do + che_do chan -> khong ghi VAO, cau chung chung (khong neu chi tiet)
            ev = self.luot(vn(29, 7, 0), face_index=1, settings={**S, "dieu_kien": {**S["dieu_kien"], "che_do": "chan"}})
        self.assertEqual((ev["hanh_dong"], ev["ly_do_ghi"], ev["mau"]), (KHONG_GHI, "khong_du_dieu_kien", DO))
        cau = {"chan": ev["thong_bao"]}
        cau["vao"] = self.luot(vn(29, 7, 0))["thong_bao"]
        cau["trung"] = self.luot(vn(29, 7, 5))["thong_bao"]
        cau["ra"] = self.luot(vn(29, 16, 0))["thong_bao"]
        cau["ngoai_gio"] = self.luot(vn(29, 5, 0), face_index=1)["thong_bao"]
        cau["la"] = self.luot(vn(29, 8, 0), face_index=50)["thong_bao"]
        cau["khong_mat"] = self.luot(vn(29, 8, 0), faces=((),))["thong_bao"]
        cau["nhieu"] = self.luot(vn(29, 8, 0), faces=((HEAD_FACE, face(780, 130, 58)),))["thong_bao"]
        cau["nghi_gia_mao"] = self.luot(vn(29, 8, 0), p_that=0.1)["thong_bao"]
        cau["gia_mao"] = self.luot(vn(29, 8, 0, 10), p_that=0.1)["thong_bao"]
        self.assertEqual(cau, {
            "chan": "Trần Thị Bình: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công",
            "vao": "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00",
            "trung": "Nguyễn Văn An: đã ghi giờ vào 07:00, không ghi lặp",
            "ra": "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 16:00",
            "ngoai_gio": "Chưa đến giờ vào ca (từ 06:00)",
            "la": "Chưa nhận diện được, mời nhìn thẳng camera",
            "khong_mat": "Chưa nhận diện được, mời nhìn thẳng camera",
            "nhieu": "Mời từng người một",
            "nghi_gia_mao": "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera",
            "gia_mao": "Không xác thực được khuôn mặt. Mời gặp cán bộ"})
        for k, text in cau.items():
            self.assertIsNone(CHU_BAO_HO.search(text), f"{k}: {text}")

    def test_tong_quan_tach_gia_mao_va_khong_du_dieu_kien(self):
        """Quyet dinh 22/12/2026: khong gop gia mao, khong du dieu kien vao "luot khong dat"; "khong dat bao ho" chi
        tinh o che do cong cu."""
        from app.services import bao_cao
        self.luot(vn(29, 7, 0))                      # An vao: xanh
        self.luot(vn(29, 7, 1), p_that=0.2)          # nghi gia mao lan dau: vang
        self.luot(vn(29, 7, 1, 20), p_that=0.2)      # nghi lan hai trong 30 giay: do, GIA_MAO
        with mock.patch("app.services.cham_cong.kiem_tra_dieu_kien_vao_lam",
                        return_value=dieu_kien.DieuKienVaoLam(dieu_kien.DO, ["the an toan het han"])):
            self.luot(vn(29, 7, 5), face_index=1, settings={**S, "dieu_kien": {**S["dieu_kien"], "che_do": "chan"}})
        tq = bao_cao.tong_quan(self.s, S["attendance"], vn(29, 12, 0), che_do="chi_khuon_mat")
        self.assertEqual({k: tq[k] for k in ("so_luot", "luot_dat", "luot_khong_dat", "ty_le_dat", "nghi_gia_mao",
                                             "chua_xac_thuc", "khong_du_dieu_kien", "che_do")},
                         {"so_luot": 4, "luot_dat": 1, "luot_khong_dat": None, "ty_le_dat": None, "nghi_gia_mao": 1,
                          "chua_xac_thuc": 1, "khong_du_dieu_kien": 1, "che_do": "chi_khuon_mat"})
        self.assertEqual(sum(tq["luot_theo_gio"][7][m] for m in (XANH, DO, VANG)), 4)
        tq = bao_cao.tong_quan(self.s, S["attendance"], vn(29, 12, 0))  # che do cu: do vi gia mao / dieu kien khong tinh
        self.assertEqual((tq["luot_khong_dat"], tq["ty_le_dat"], tq["nghi_gia_mao"]), (0, 1.0, 1))

    def test_dieu_kien_mac_dinh_xanh_khong_doi_hanh_vi(self):
        dk = dieu_kien.kiem_tra_dieu_kien_vao_lam(self.s, self.an, vn(29, 7).date())
        self.assertEqual((dk.mau, dk.ly_do), (dieu_kien.XANH, []))
        do = dieu_kien.DieuKienVaoLam(dieu_kien.DO, ["x"])
        self.assertFalse(dieu_kien.chan_vao(do, {"che_do": "canh_bao"}))
        self.assertFalse(dieu_kien.chan_vao(do, None))
        self.assertTrue(dieu_kien.chan_vao(do, {"che_do": "chan"}))

    def test_k21_su_kien_va_chi_tiet_khong_co_vector(self):
        ev = self.luot(vn(29, 7, 0))
        c = self.check(ev)
        from app.routers.api import check_json
        from app.services.cham_cong import mui_gio
        api = check_json(c, mui_gio(S["attendance"]))  # API luot (lich su, chi tiet luot)
        khong_co_vector(self, ev)
        khong_co_vector(self, c.detail)
        khong_co_vector(self, api)
        self.assertNotIn("vectors", str(ev) + str(c.detail) + str(api))
        self.assertEqual(set(c.detail["ms_buoc"]), {"tim_mat", "chong_gia_mao", "can", "nhan_dang", "tong"})
        self.assertEqual((c.detail["mo_hinh"], c.detail["chong_gia_mao"]["ket_luan"]), ("gia_v1", THAT))
        self.assertEqual(c.detail["so_khung"], 2)

    def test_luot_cong_khong_nhan_ra(self):
        ev = self.luot(vn(29, 7, 0), face_index=50)
        self.assertEqual((ev["trang_thai_mat"], ev["hanh_dong"], ev["mau"]), (KHONG_NHAN_RA, KHONG_GHI, VANG))


# --- B.2 chong gia mao ---
class AntiSpoofTest(unittest.TestCase):
    def test_k11_cat_giu_tam_dung_ty_le(self):
        self.assertEqual(vung_cat((300, 200, 40, 40), 1280, 720, 2.7), (266, 166, 374, 274))  # tam (320, 220), canh 108

    def test_k11_mat_sat_mep_anh_bi_cat_phan_tran(self):
        self.assertEqual(vung_cat((0, 0, 50, 50), 640, 480, 2.7), (0, 0, 92, 92))
        self.assertEqual(vung_cat((600, 440, 40, 40), 640, 480, 2.7), (566, 406, 639, 479))

    def test_k11_mat_rat_nho_va_mat_lon_hon_anh(self):
        self.assertEqual(vung_cat((100, 100, 4, 4), 640, 480, 2.7), (96, 96, 107, 107))
        x1, y1, x2, y2 = vung_cat((10, 10, 600, 470), 640, 480, 2.7)  # ty le giam con 479/470: vung cat vua anh
        self.assertTrue(0 <= x1 and 0 <= y1 and x2 <= 639 and y2 <= 479)
        self.assertIsNone(vung_cat((10, 10, 0, 20), 640, 480, 2.7))
        self.assertIsNone(vung_cat((900, 900, 20, 20), 640, 480, 2.7))  # nam ngoai anh

    def test_k11_dau_vao_mo_hinh_bgr_0_255_khong_chuan_hoa(self):
        img = np.zeros((480, 640, 3), np.uint8)
        img[..., 0] = 255  # kenh B
        calls = []
        sp = fake_spoof(0.8, calls)
        for row in (face(0, 0, 50), face(620, 460, 20), face(300, 200, 3)):  # sat mep, mat rat nho
            p = sp.p_that(img, row)
            self.assertAlmostEqual(p, 0.8, places=5)
        x = calls[0]
        self.assertEqual((x.shape, x.dtype), ((1, 3, 80, 80), np.float32))
        self.assertEqual((float(x[0, 0].min()), float(x[0, 1].max()), float(x[0, 2].max())), (255.0, 0.0, 0.0))
        self.assertEqual(cat_mat(img, face(0, 0, 50), 2.7, (80, 80)).shape, (80, 80, 3))

    def test_khong_cat_duoc_tra_none(self):
        self.assertIsNone(fake_spoof(0.8).p_that(np.zeros((480, 640, 3), np.uint8), face(900, 900, 20)))

    def test_tu_cau_hinh(self):
        self.assertIsNone(anti_spoof_from_settings(cfg(bat=False)))
        with self.assertRaisesRegex(ValueError, "chong_gia_mao.model"):
            anti_spoof_from_settings(cfg(bat=True, model=None))

    def test_cau_hinh_bat_ma_thieu_mo_hinh_bi_tu_choi(self):
        data = yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))
        data["chong_gia_mao"].update(bat=True, model=None)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.yaml"
            path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "chong_gia_mao.model"):
                load_settings(path)


# --- B.1 bo nhan dang ---
class BoNhanDangTest(unittest.TestCase):
    def test_tien_xu_ly_auraface(self):
        a = np.zeros((112, 112, 3), np.uint8)
        a[..., 0], a[..., 2] = 255, 0  # BGR: xanh duong
        x = tien_xu_ly([a, a], (112, 112), "rgb", True)
        self.assertEqual(x.shape, (2, 3, 112, 112))
        self.assertEqual((float(x[0, 0].max()), float(x[0, 2].min())), (-1.0, 1.0))  # R = -1, B = +1
        x = tien_xu_ly([a], (112, 112), "bgr", False)
        self.assertEqual((float(x[0, 0].min()), float(x[0, 2].max())), (255.0, 0.0))

    def test_k13_auraface_chua_hieu_chinh_nguong(self):
        face_cfg = copy.deepcopy(load_settings()["face"])
        face_cfg.update(recognizer="auraface", auraface_model="weights/face/auraface/glintr100.onnx")
        with self.assertRaisesRegex(NguongChuaHieuChinh, "face.nguong.auraface"):
            tao_bo_nhan_dang(face_cfg)
        with self.assertRaises(ValueError):
            tao_bo_nhan_dang({**face_cfg, "recognizer": "arcface"})

    def test_nguong_theo_mo_hinh_va_khoa_cu(self):
        face_cfg = copy.deepcopy(load_settings()["face"])
        face_cfg["recognizer"] = "sface"  # settings.yaml mac dinh w600k_r50 tu 23/12/2026; test nay viet cho sface
        face_cfg["nguong"]["sface"] = {"match_threshold": 0.42, "match_margin": 0.06}
        self.assertEqual(nguong_nhan_dang(face_cfg), (0.42, 0.06))  # face.nguong.<mo hinh> la nguon chinh
        del face_cfg["nguong"]
        self.assertEqual(nguong_nhan_dang(face_cfg), (0.40, 0.05))  # thieu khoi: doc khoa cu

    def test_sface_qua_factory(self):
        class Emb:
            def embed_aligned(self, a):
                return l2_normalize(np.ones(128, np.float32))
        rec = tao_bo_nhan_dang({"recognizer": "sface"}, Emb())
        self.assertEqual((rec.ten, rec.phien_ban, rec.dim), ("sface", "sface_2021dec", 128))
        self.assertEqual(rec.embed([]).shape, (0, 128))
        with self.assertRaises(ValueError):
            rec.embed([np.zeros((100, 100, 3), np.uint8)])

    def test_lat_ngang_o_cong(self):
        class Emb:  # vector = do sang trung binh nua trai / nua phai cua anh: lat ngang thi doi cho 2 so
            def embed_aligned(self, a):
                v = np.zeros(128, np.float32)
                v[0], v[1] = a[:, :56].mean() + 1, a[:, 56:].mean() + 1
                return l2_normalize(v)
        anh = np.zeros((112, 112, 3), np.uint8)
        anh[:, :56] = 200
        cfg_mat = {"recognizer": "sface", "lat_ngang_cong": True}
        rec = tao_bo_nhan_dang_cong(cfg_mat, Emb())
        self.assertIsInstance(rec, LatNgang)
        self.assertEqual((rec.ten, rec.phien_ban, rec.dim), ("sface", "sface_2021dec", 128))  # mau cu van dung
        v = rec.embed([anh, anh])
        self.assertEqual(v.shape, (2, 128))
        np.testing.assert_allclose(v[0, :2], [2 ** -0.5, 2 ** -0.5], atol=1e-6)  # v(anh) + v(lat): hai nua bang nhau
        self.assertEqual(rec.embed([]).shape, (0, 128))
        # tat co, hoac dang ky mat (tao_bo_nhan_dang): KHONG lat
        self.assertNotIsInstance(tao_bo_nhan_dang_cong({**cfg_mat, "lat_ngang_cong": False}, Emb()), LatNgang)
        self.assertNotIsInstance(tao_bo_nhan_dang(cfg_mat, Emb()), LatNgang)


def _dong_tu_diem(diem: np.ndarray) -> np.ndarray:
    r = np.zeros(15, np.float32)
    r[4:14] = np.asarray(diem, np.float32).reshape(-1)
    return r


def _bien_doi(diem: np.ndarray, ti_le: float, goc_do: float, dich) -> np.ndarray:
    g = np.deg2rad(goc_do)
    rot = ti_le * np.array([[np.cos(g), -np.sin(g)], [np.sin(g), np.cos(g)]])
    return diem @ rot.T + np.asarray(dich)


class CanMatTest(unittest.TestCase):
    """src/face/can_mat.py: can theo mau 5 diem ArcFace (thu nghiem so voi alignCrop)."""

    def test_diem_trung_mau_thi_anh_giu_nguyen(self):
        from src.face.can_mat import MAU_ARCFACE_112, can_5_diem
        anh = np.random.default_rng(0).integers(0, 255, (112, 112, 3), np.uint8)
        row = _dong_tu_diem(MAU_ARCFACE_112)
        for cach in ("umeyama", "lmeds"):
            self.assertTrue(np.array_equal(can_5_diem(anh, row, cach), anh), cach)

    def test_umeyama_tim_lai_phep_bien_doi(self):
        from src.face.can_mat import MAU_ARCFACE_112, ma_tran_can
        # diem moc = mau bien doi (ti le 2, xoay 15 do, dich) -> ma tran can phai dua diem moc ve dung mau
        diem = _bien_doi(MAU_ARCFACE_112, 2.0, 15.0, (120.0, 40.0))
        for cach in ("umeyama", "lmeds"):
            m = ma_tran_can(_dong_tu_diem(diem), cach)
            ve = diem @ m[:, :2].T + m[:, 2]
            np.testing.assert_allclose(ve, MAU_ARCFACE_112, atol=1e-3, err_msg=cach)

    def test_cach_can_sai(self):
        from src.face.can_mat import ma_tran_can
        with self.assertRaises(ValueError):
            ma_tran_can(np.zeros(15, np.float32), "khong_co")


class LfwChiSoTest(unittest.TestCase):
    """scripts/danh_gia_lfw.py: doc pairs.txt va do chinh xac 10 phan."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        import danh_gia_lfw
        cls.m = danh_gia_lfw

    def test_doc_cap(self):
        noi_dung = "2\t2\nA\t1\t2\nB\t1\t3\nA\t1\tC\t2\nB\t2\tD\t1\n" + "E\t1\t2\nF\t1\t2\nE\t1\tG\t1\nF\t1\tH\t3\n"
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "pairs.txt"
            p.write_text(noi_dung, encoding="utf-8")
            cap, cung, phan = self.m.doc_cap(p, None)
            cap1, cung1, phan1 = self.m.doc_cap(p, 1)
        self.assertEqual(len(cap), 8)
        self.assertEqual(cap[0], (("A", 1), ("A", 2)))
        self.assertEqual(cap[2], (("A", 1), ("C", 2)))
        self.assertEqual(cung.tolist(), [True, True, False, False] * 2)
        self.assertEqual(phan.tolist(), [0, 0, 0, 0, 1, 1, 1, 1])
        self.assertEqual(len(cap1), 4)  # gioi han 1 cap moi loai moi phan
        self.assertEqual(cung1.tolist(), [True, False] * 2)
        self.assertEqual(self.m.duong_dan(Path("x"), ("A", 7)), Path("x") / "lfw" / "A" / "A_0007.jpg")

    def test_do_chinh_xac_10_phan(self):
        rng = np.random.default_rng(0)
        phan = np.repeat(np.arange(10), 20)
        cung = np.tile(np.r_[np.ones(10, bool), np.zeros(10, bool)], 10)
        s = np.where(cung, 0.6, 0.1) + rng.uniform(-0.05, 0.05, len(cung))
        kq = self.m.do_chinh_xac_10_phan(s, cung, phan)
        self.assertEqual(kq["tb"], 1.0)  # tach hoan toan
        self.assertTrue(0.15 <= kq["nguong_tb"] <= 0.55)
        s2 = s.copy()
        s2[0] = 0.0  # 1 cap cung nguoi diem thap -> phan 0 sai dung 1 cap / 20
        kq2 = self.m.do_chinh_xac_10_phan(s2, cung, phan)
        self.assertEqual(kq2["theo_phan"][0], 0.95)
        self.assertAlmostEqual(kq2["tb"], 0.995)
        cs = self.m.chi_so(s2, cung, phan, np.ones(len(cung), bool))
        self.assertEqual(cs["tar_far_0"], 0.99)  # 99/100 cap cung nguoi tren moi cap khac nguoi


_s = load_settings()
SFACE = Path(_s["face"]["recognizer_model"])
AURAFACE = ROOT / "weights" / "face" / "auraface" / "glintr100.onnx"
MINIFASNET = ROOT / "weights" / "face" / "minifasnet" / "minifasnet_v2.onnx"
VIDEO = ROOT / "data" / "raw" / "cong_gia_v1" / "du_do_01.mp4"


@unittest.skipUnless(SFACE.exists(), f"bo qua: chua co mo hinh SFace ({SFACE.name}), chay scripts\\download_face_models.py")
class SFaceThatTest(unittest.TestCase):
    def test_k12_vector_giong_het_cach_cu(self):
        from src.face.face_embedder import face_embedder_from_settings
        from src.face.recognizers.sface import SFaceRecognizer
        emb = face_embedder_from_settings(_s["face"])
        rng = np.random.default_rng(1)
        frame = rng.integers(0, 255, (480, 640, 3), np.uint8)
        rows = [face(200, 100, 120), face(400, 200, 90)]
        cu = np.stack([emb.embed(frame, np.asarray(r, np.float32)) for r in rows])
        moi = SFaceRecognizer(emb).embed([emb.align(frame, np.asarray(r, np.float32)) for r in rows])
        self.assertEqual(moi.shape, (2, 128))
        self.assertTrue(np.array_equal(cu, moi))

    def test_aligncrop_trung_umeyama(self):
        """alignCrop cua OpenCV = nghiem binh phuong nho nhat theo mau ArcFace (lech toi da 1 muc sang do lam tron)."""
        import cv2
        from src.face.can_mat import MAU_ARCFACE_112, can_5_diem
        from src.face.face_embedder import face_embedder_from_settings
        emb = face_embedder_from_settings(_s["face"])
        anh = np.random.default_rng(2).integers(0, 255, (400, 400, 3), np.uint8)
        anh = cv2.GaussianBlur(anh, (7, 7), 0)  # anh tron de noi suy on dinh
        diem = _bien_doi(MAU_ARCFACE_112, 2.3, -12.0, (130.0, 90.0))
        diem[2] += (3.0, -2.0)  # mui lech mau: 5 diem khong con khop tuyet doi
        row = _dong_tu_diem(diem)
        lech = np.abs(emb.align(anh, row).astype(int) - can_5_diem(anh, row, "umeyama").astype(int))
        self.assertLessEqual(lech.max(), 1)


@unittest.skipUnless(AURAFACE.exists(), "bo qua: chua co weights/face/auraface/glintr100.onnx, chay scripts\\download_face_models.py")
class AuraFaceThatTest(unittest.TestCase):
    def test_vector_512_chuan_hoa_theo_lo_va_hai_engine(self):
        from src.face.recognizers.auraface import AuraFaceRecognizer
        rng = np.random.default_rng(2)
        anh = [rng.integers(0, 255, (112, 112, 3), np.uint8) for _ in range(3)]
        ort = AuraFaceRecognizer(AURAFACE, "onnxruntime", 2)
        v = ort.embed(anh)
        self.assertEqual(v.shape, (3, 512))
        np.testing.assert_allclose(np.linalg.norm(v, axis=1), 1.0, atol=1e-5)
        np.testing.assert_allclose(v[1:2], ort.embed(anh[1:2]), atol=1e-5)  # lo = tung anh
        ov = AuraFaceRecognizer(AURAFACE, "openvino", 2).embed(anh)
        np.testing.assert_allclose(v, ov, atol=1e-3)
        self.assertEqual(ort.embed([]).shape, (0, 512))


@unittest.skipUnless(MINIFASNET.exists() and VIDEO.exists() and SFACE.exists(),
                     "bo qua: chua co weights/face/minifasnet/minifasnet_v2.onnx hoac video cong_gia_v1")
class MiniFASNetThatTest(unittest.TestCase):
    def test_xac_suat_trong_khoang_0_1(self):
        import cv2
        from src.face.face_detector import face_detector_from_settings
        cap = cv2.VideoCapture(str(VIDEO))
        cap.set(cv2.CAP_PROP_POS_FRAMES, 30)
        frame = cap.read()[1]
        cap.release()
        row = face_detector_from_settings(_s["face"]).detect(frame).rows[0]
        sp = AntiSpoof(MINIFASNET, ty_le_cat=2.7, threads=2)
        self.assertEqual(sp.kich_thuoc, (80, 80))
        p = sp.p_that(frame, row)
        self.assertTrue(0.0 <= p <= 1.0)


if __name__ == "__main__":
    unittest.main()
