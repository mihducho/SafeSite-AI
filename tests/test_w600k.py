"""w600k_r50 (InsightFace buffalo_l): bo nhan dang mac dinh cua do an tu 23/12/2026 (DE_TAI_DO_AN.md muc 4, 13).

- Cau hinh: settings.yaml chon w600k_r50 + OpenVINO + nguong TAM; thieu khoa thi van sface (giu hanh vi cu); nguong null
  hoac chua dat tep mo hinh -> khong cho chay (giong AuraFace).
- Factory: MO_HINH khop lop; chua hieu chinh nguong -> NguongChuaHieuChinh; script (tao lai vector, hieu chinh nguong)
  tao duoc khi chua co nguong; o cong boc LatNgang.
- Khoi dong ung dung voi w600k_r50 -> 1 dong log nhac giay phep phi thuong mai; voi sface -> khong.
- Script tai mo hinh tai ca w600k_r50 (khong con can --buffalo-l).
- Tao lai vector: sang w600k_r50 roi doi NGUOC ve sface (trien khai thuong mai) -> khong tao trung mau SFace goc.
- Co tep mo hinh: vector 512 chieu chuan hoa L2, chay theo lo, ONNX Runtime va OpenVINO cho cung vector.
Chay: .venv\\Scripts\\python.exe -m unittest tests.test_w600k -v
"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402

from app_helpers import add_worker, app_config, fake_face_models, make_db  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.main import create_app  # noqa: E402
from app.models import FaceSample  # noqa: E402
from app.services.nhan_dien import NhanDien  # noqa: E402
from app.services.tao_lai_mau import tao_lai  # noqa: E402
from src.config import DEFAULT_SETTINGS, GIA_TRI_HOP_LE, MAC_DINH_DO_AN, load_settings  # noqa: E402
from src.face.recognizers.factory import (MO_HINH, TEN_HOP_LE, NguongChuaHieuChinh, nguong_nhan_dang,  # noqa: E402
                                          tao_bo_nhan_dang, tao_bo_nhan_dang_cong, tao_khong_xet_nguong)
from src.face.recognizers.lat_ngang import LatNgang  # noqa: E402
from src.face.recognizers.w600k import W600K, W600kRecognizer  # noqa: E402

TEP = ROOT / "weights" / "face" / "buffalo_l" / "w600k_r50.onnx"
LOP = "src.face.recognizers.w600k.W600kRecognizer"
NULL = {"match_threshold": None, "match_margin": None}


def goc() -> dict:
    return yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))


def doc(data: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.yaml"
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        return load_settings(path)


def lop_gia(lop):
    lop.return_value.ten, lop.return_value.phien_ban, lop.return_value.dim = "w600k_r50", "buffalo_l_w600k_r50", 512


class CauHinhTest(unittest.TestCase):
    def test_settings_yaml_chon_w600k_openvino_nguong_tam(self):
        f = load_settings()["face"]
        self.assertEqual((f["recognizer"], f["engine"]), ("w600k_r50", "openvino"))
        self.assertEqual(f["nguong"]["w600k_r50"], {"match_threshold": 0.31, "match_margin": 0.10})
        self.assertEqual(nguong_nhan_dang(f), (0.31, 0.10))
        self.assertEqual(f["nguong"]["sface"], {"match_threshold": 0.40, "match_margin": 0.05})  # SFace giu nguyen
        self.assertEqual(f["w600k_r50_model"], TEP)  # duong dan tuyet doi
        self.assertEqual(Path(W600K), Path("weights/face/buffalo_l/w600k_r50.onnx"))

    def test_thieu_khoa_thi_van_sface(self):
        self.assertEqual(MAC_DINH_DO_AN["face"]["recognizer"], "sface")
        self.assertEqual(MAC_DINH_DO_AN["face"]["nguong"]["w600k_r50"], NULL)  # nguong tam chi co trong settings.yaml
        data = goc()
        for k in ("recognizer", "engine", "nguong", "w600k_r50_model"):
            del data["face"][k]
        f = doc(data)["face"]
        self.assertEqual((f["recognizer"], f["engine"]), ("sface", "onnxruntime"))
        self.assertEqual(f["w600k_r50_model"], TEP)

    def test_chua_hieu_chinh_nguong_hoac_chua_dat_tep_thi_khong_cho_chay(self):
        data = goc()
        data["face"]["nguong"]["w600k_r50"] = dict(NULL)
        with self.assertRaises(ValueError) as ctx:
            doc(data)
        for x in ("face.nguong.w600k_r50", "hieu_chinh_nguong.py", "sface"):
            self.assertIn(x, str(ctx.exception))
        data["face"]["nguong"]["w600k_r50"] = {"match_threshold": 0.31, "match_margin": 0.10}
        data["face"]["w600k_r50_model"] = None
        with self.assertRaisesRegex(ValueError, "face.w600k_r50_model"):
            doc(data)
        data["face"]["recognizer"] = "sface"  # sface khong can tep w600k_r50
        self.assertEqual(doc(data)["face"]["recognizer"], "sface")

    def test_gia_tri_hop_le_khop_factory(self):
        self.assertEqual(GIA_TRI_HOP_LE[("face", "recognizer")], TEN_HOP_LE)
        self.assertIn("w600k_r50", TEN_HOP_LE)


class FactoryTest(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(load_settings()["face"])

    def test_mo_hinh_khop_lop(self):
        self.assertEqual(MO_HINH["w600k_r50"], (W600kRecognizer.phien_ban, W600kRecognizer.dim))
        self.assertEqual(W600kRecognizer.ten, "w600k_r50")
        nd = NhanDien(self.cfg)
        self.assertEqual((nd.ten, nd.phien_ban, nd.dim), ("w600k_r50", "buffalo_l_w600k_r50", 512))
        self.assertEqual(nd.nguong, (0.31, 0.10))

    def test_chua_hieu_chinh_nguong_thi_khong_tao(self):
        self.cfg["nguong"]["w600k_r50"] = dict(NULL)
        with mock.patch(LOP) as lop, self.assertRaisesRegex(NguongChuaHieuChinh, "face.nguong.w600k_r50"):
            tao_bo_nhan_dang(self.cfg)
        lop.assert_not_called()

    def test_tao_theo_cau_hinh_va_boc_lat_ngang_o_cong(self):
        with mock.patch(LOP) as lop:
            lop_gia(lop)
            rec = tao_bo_nhan_dang(self.cfg)
            lop.assert_called_once_with(TEP, "openvino", self.cfg["threads"])
            self.assertIs(rec, lop.return_value)
            cong = tao_bo_nhan_dang_cong(self.cfg)
            self.assertIsInstance(cong, LatNgang)  # face.lat_ngang_cong: true
            self.assertEqual((cong.ten, cong.phien_ban, cong.dim), ("w600k_r50", "buffalo_l_w600k_r50", 512))

    def test_script_tao_duoc_khi_chua_co_nguong_va_chua_dat_tep(self):
        cfg = {**self.cfg, "w600k_r50_model": None, "nguong": {"w600k_r50": dict(NULL)}}
        with mock.patch(LOP) as lop:
            tao_khong_xet_nguong(cfg, "w600k_r50", engine="onnxruntime")
        lop.assert_called_once_with(TEP, "onnxruntime", self.cfg["threads"])  # noi scripts tai ve mac dinh


class GiayPhepLogTest(unittest.TestCase):
    def khoi_dong(self, recognizer: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = app_config(tmp=tmp)
            cfg.settings["face"]["recognizer"] = recognizer
            cfg.settings["face"]["nguong"]["w600k_r50"] = {"match_threshold": 0.31, "match_margin": 0.10}
            app = create_app(cfg, start_gate=False, face_models=fake_face_models)
            with self.assertLogs("uvicorn.error", "INFO") as log, TestClient(app):
                pass
            app.state.db.engine.dispose()
        return log.output

    def test_khoi_dong_voi_w600k_ghi_mot_dong_nhac_giay_phep(self):
        dong = [x for x in self.khoi_dong("w600k_r50") if "phi thuong mai" in x]
        self.assertEqual(len(dong), 1)
        self.assertTrue(dong[0].startswith("WARNING"))
        for x in ("w600k_r50", "InsightFace", "sface", "giay phep"):
            self.assertIn(x, dong[0])

    def test_khoi_dong_voi_sface_khong_nhac(self):
        self.assertFalse([x for x in self.khoi_dong("sface") if "phi thuong mai" in x])


class TaiMoHinhTest(unittest.TestCase):
    def test_tai_ca_w600k_khong_can_co_rieng(self):
        from scripts import download_face_models as tai
        m = [x for x in tai.MO_HINH if x.dich == "weights/face/buffalo_l/w600k_r50.onnx"]
        self.assertEqual(len(m), 1)
        self.assertFalse(m[0].tuy_chon)
        self.assertEqual(m[0].trong_zip, "w600k_r50.onnx")
        self.assertEqual(len(m[0].sha256), 64)
        self.assertFalse(hasattr(m[0], "chi_danh_gia"))


class RecGia:
    """Bo nhan dang gia: vector co dinh, dem so anh da chay."""

    def __init__(self, ten: str, phien_ban: str, dim: int):
        self.ten, self.phien_ban, self.dim, self.so_anh = ten, phien_ban, dim, 0

    def embed(self, ds):
        self.so_anh += len(ds)
        out = np.zeros((len(ds), self.dim), np.float32)
        out[:, 0] = 1.0
        return out


class TaoLaiDoiNguocTest(unittest.TestCase):
    def test_sang_w600k_roi_ve_sface_khong_tao_trung(self):
        db = make_db()
        self.addCleanup(db.engine.dispose)
        with tempfile.TemporaryDirectory() as tmp, db.session() as s:
            add_worker(s, "CN001", "Nguyễn Văn An", face_index=0)  # 3 mau SFace goc (ten anh khong co "__")
            for fs in s.scalars(select(FaceSample)):
                path = Path(tmp) / fs.thumb_path
                path.parent.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(path), np.full((112, 112, 3), 100, np.uint8))
            w600k = RecGia("w600k_r50", "buffalo_l_w600k_r50", 512)
            kq = tao_lai(s, w600k, tmp)
            self.assertEqual((kq.tao, kq.da_co, kq.loi), (3, 0, []))
            sface = RecGia("sface", "sface_2021dec", 128)
            kq = tao_lai(s, sface, tmp)  # mau w600k_r50 deu tao tu anh cua mau SFace con nguyen
            self.assertEqual((kq.tao, kq.da_co, kq.loi, sface.so_anh), (0, 3, [], 0))
            dem = dict(s.execute(select(FaceSample.model_version, func.count(FaceSample.id))
                                 .group_by(FaceSample.model_version)).all())
            self.assertEqual(dem, {"sface_2021dec": 3, "buffalo_l_w600k_r50": 3})
            kq = tao_lai(s, w600k, tmp)  # chay lai: khong nhan doi
            self.assertEqual((kq.tao, kq.da_co), (0, 3))


@unittest.skipUnless(TEP.exists(), "bo qua: chua co weights/face/buffalo_l/w600k_r50.onnx, chay scripts\\download_face_models.py")
class W600kThatTest(unittest.TestCase):
    def test_vector_512_chuan_hoa_theo_lo_va_hai_engine(self):
        rng = np.random.default_rng(3)
        anh = [rng.integers(0, 255, (112, 112, 3), np.uint8) for _ in range(3)]
        ov = W600kRecognizer(TEP, "openvino", 2)
        v = ov.embed(anh)
        self.assertEqual(v.shape, (3, 512))
        np.testing.assert_allclose(np.linalg.norm(v, axis=1), 1.0, atol=1e-5)
        np.testing.assert_allclose(v[1:2], ov.embed(anh[1:2]), atol=1e-5)  # lo = tung anh
        np.testing.assert_allclose(v, W600kRecognizer(TEP, "onnxruntime", 2).embed(anh), atol=1e-3)
        self.assertEqual(ov.embed([]).shape, (0, 512))


if __name__ == "__main__":
    unittest.main()
