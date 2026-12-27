"""Test tham so giai doan do an (DE_TAI_DO_AN.md muc 8) trong configs/settings.yaml, doc bang src/config.py:
doc duoc cau hinh moi; gia tri liet ke / cong tac sai bi tu choi bang cau tieng Viet neu khoa va gia tri hop le; thieu
khoi moi thi dung mac dinh giu hanh vi cu. Them: camera.backend chon backend OpenCV cho webcam.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -v"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cv2
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.checkpoint import camera  # noqa: E402
from src.checkpoint.camera import CameraError, parse_source  # noqa: E402
from src.config import DEFAULT_SETTINGS, GIA_TRI_HOP_LE, MAC_DINH_DO_AN, load_settings  # noqa: E402

KHOI_MOI = ["cong_nhanh", "chong_gia_mao", "dang_ky_mat", "dieu_kien", "tang_ca", "lam_dem", "giam_sat", "vi_pham"]
KHOA_MOI_TRONG_KHOI_CU = {"gate": ["che_do"], "camera": ["backend"],
                          "face": ["recognizer", "engine", "auraface_model", "w600k_r50_model", "threads", "match_backend",
                                   "top_k_mau", "nguong"]}
# Khoa ma settings.yaml dat khac mac dinh "thieu khoa": camera.backend chot msmf sau DA0; thieu khoa van mac_dinh nhu cu
# settings.yaml dat khac mac dinh trong code (thieu khoa thi giu hanh vi cu): camera.backend (sau DA0),
# gate.che_do (sau DA1: settings.yaml chi_khuon_mat, thieu khoa -> khuon_mat_bao_ho),
# face.recognizer / engine / nguong (23/12/2026: settings.yaml w600k_r50 + openvino + nguong tam; thieu khoa -> sface)
KHAC_SETTINGS_YAML = {("camera", "backend"), ("gate", "che_do"), ("face", "recognizer"), ("face", "engine"),
                      ("face", "nguong")}


def goc() -> dict:
    return yaml.safe_load(DEFAULT_SETTINGS.read_text(encoding="utf-8"))


def doc(data: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "settings.yaml"
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        return load_settings(path)


class DocCauHinhMoiTest(unittest.TestCase):
    def test_doc_duoc_cau_hinh_moi_gia_tri_giu_hanh_vi_cu(self):
        s = load_settings()
        self.assertEqual(s["gate"]["che_do"], "chi_khuon_mat")  # 23/12/2026: mac dinh moi sau khi DA1 duoc duyet
        self.assertEqual(s["face"]["recognizer"], "w600k_r50")  # 23/12/2026: mac dinh moi (DE_TAI_DO_AN.md muc 13)
        self.assertEqual(s["face"]["match_backend"], "bo_nho")
        self.assertEqual(s["camera"]["backend"], "msmf")  # chot sau DA0 (DE_TAI_DO_AN.md muc 8, 13)
        self.assertFalse(s["giam_sat"]["bat"])
        self.assertFalse(s["vi_pham"]["telegram"]["bat"])
        self.assertFalse(s["chong_gia_mao"]["bat"])
        self.assertEqual(s["dieu_kien"]["che_do"], "canh_bao")
        self.assertEqual(s["face"]["nguong"]["sface"], {"match_threshold": 0.40, "match_margin": 0.05})
        self.assertIsNone(s["face"]["nguong"]["auraface"]["match_threshold"])
        self.assertEqual(s["cong_nhanh"]["so_khung_nhan_dang"], 3)  # 23/12/2026: doi theo quyet dinh sau DA1 C.5
        self.assertEqual(s["lam_dem"], {"tu": "22:00", "den": "06:00"})
        self.assertEqual(s["giam_sat"]["model"], ROOT / "weights" / "ppe_26s_sh17" / "weights" / "best.pt")  # 27/12/2026: doi theo Phu luc A cua DA4
        # khoa cu van y nguyen (code dang chay doc cac khoa nay)
        self.assertEqual((s["face"]["match_threshold"], s["face"]["match_margin"]), (0.40, 0.05))

    def test_settings_yaml_co_du_khoi_va_khoa_moi(self):
        data = goc()
        for khoi in KHOI_MOI:
            self.assertIn(khoi, data)
            self.assertEqual(set(data[khoi]), set(MAC_DINH_DO_AN[khoi]), khoi)
        for khoi, khoa in KHOA_MOI_TRONG_KHOI_CU.items():
            for k in khoa:
                self.assertIn(k, data[khoi], f"{khoi}.{k}")

    def test_thieu_khoi_moi_thi_dung_mac_dinh_giu_hanh_vi_cu(self):
        data = goc()
        for khoi in KHOI_MOI:
            del data[khoi]
        for khoi, khoa in KHOA_MOI_TRONG_KHOI_CU.items():
            for k in khoa:
                del data[khoi][k]
        s = doc(data)
        day_du = load_settings()
        for khoi in KHOI_MOI:
            self.assertEqual(s[khoi], day_du[khoi], khoi)  # settings.yaml dang dung = mac dinh
        for khoi, khoa in KHOA_MOI_TRONG_KHOI_CU.items():
            for k in khoa:
                if (khoi, k) in KHAC_SETTINGS_YAML:
                    continue
                self.assertEqual(s[khoi][k], day_du[khoi][k], f"{khoi}.{k}")
        self.assertEqual(s["camera"]["backend"], "mac_dinh")  # thieu khoa: OpenCV tu chon, nhu truoc DA0
        self.assertEqual(s["gate"]["che_do"], "khuon_mat_bao_ho")
        self.assertFalse(s["giam_sat"]["bat"])

    def test_thieu_mot_khoa_trong_khoi_moi_chi_bu_khoa_do(self):
        data = goc()
        del data["giam_sat"]["tracker"]
        data["giam_sat"]["fps"] = 3
        data["vi_pham"]["telegram"] = None
        s = doc(data)
        self.assertEqual(s["giam_sat"]["tracker"], "bytetrack.yaml")
        self.assertEqual(s["giam_sat"]["fps"], 3)  # khoa da co giu nguyen
        self.assertEqual(s["vi_pham"]["telegram"], MAC_DINH_DO_AN["vi_pham"]["telegram"])


class GiaTriSaiTest(unittest.TestCase):
    def assert_tu_choi(self, data: dict, *can_co: str):
        with self.assertRaises(ValueError) as ctx:
            doc(data)
        for x in can_co:
            self.assertIn(x, str(ctx.exception))

    def test_moi_khoa_liet_ke_sai_bi_tu_choi_neu_khoa_va_gia_tri_hop_le(self):
        for keys, hop_le in GIA_TRI_HOP_LE.items():
            with self.subTest(khoa=".".join(keys)):
                data = goc()
                data[keys[0]][keys[1]] = "sai_roi"
                self.assert_tu_choi(data, "Cấu hình sai", ".".join(keys), "'sai_roi'", "Giá trị hợp lệ: " + ", ".join(hop_le))

    def test_ef_search_chi_nhan_so_nguyen_1_10000_hoac_null(self):
        """face.ef_search (27/12/2026, docs/VIEC_TREO.md muc 7) duoc ghep vao SQL (SET STATEMENT) -> chi nhan so nguyen.
        Thieu khoa -> 200 (da sua loi bo sot nguoi gan nhat); null -> de mac dinh cua MariaDB."""
        for sai in (0, 10001, "200; DROP TABLE x", True, 2.5):
            with self.subTest(gia_tri=sai):
                data = goc()
                data["face"]["ef_search"] = sai
                self.assert_tu_choi(data, "face.ef_search", "1-10000")
        data = goc()
        data["face"]["ef_search"] = None
        self.assertIsNone(doc(data)["face"]["ef_search"])
        data = goc()
        del data["face"]["ef_search"]
        self.assertEqual(doc(data)["face"]["ef_search"], 200)

    def test_cong_tac_phai_la_true_false(self):
        data = goc()
        data["giam_sat"]["bat"] = "flase"
        self.assert_tu_choi(data, "giam_sat.bat", "true, false")
        data = goc()
        data["vi_pham"]["telegram"]["bat"] = 1
        self.assert_tu_choi(data, "vi_pham.telegram.bat")

    def test_auraface_chua_hieu_chinh_nguong_thi_khong_cho_chay(self):
        data = goc()
        data["face"]["recognizer"] = "auraface"
        self.assert_tu_choi(data, "face.nguong.auraface", "sface")
        data["face"]["nguong"]["auraface"] = {"match_threshold": 0.3, "match_margin": 0.05}
        self.assert_tu_choi(data, "face.auraface_model")
        data["face"]["auraface_model"] = "weights/face/auraface/thu.onnx"
        s = doc(data)
        self.assertEqual(s["face"]["auraface_model"], ROOT / "weights" / "face" / "auraface" / "thu.onnx")


class CameraBackendTest(unittest.TestCase):
    CFG = {"webcam_width": 1280, "webcam_height": 720}

    def mo(self, source, **cfg):
        calls = []

        class Cap:
            def __init__(self, *args):
                calls.append(args)

            def set(self, *a):
                return True

            def isOpened(self):
                return True

        with mock.patch.object(camera.cv2, "VideoCapture", Cap):
            camera.open_capture(parse_source(source), {**self.CFG, **cfg})
        return calls[0]

    def test_mac_dinh_goi_opencv_nhu_cu(self):
        self.assertEqual(self.mo("0"), (0,))
        self.assertEqual(self.mo("1", backend="mac_dinh"), (1,))

    def test_chon_dshow_msmf(self):
        self.assertEqual(self.mo("1", backend="dshow"), (1, cv2.CAP_DSHOW))
        self.assertEqual(self.mo("0", backend="msmf"), (0, cv2.CAP_MSMF))

    def test_backend_chi_ap_dung_cho_webcam(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "v.mp4"
            video.write_bytes(b"")
            self.assertEqual(self.mo(str(video), backend="dshow"), (str(video),))

    def test_backend_sai_bao_loi(self):
        with self.assertRaises(CameraError):
            self.mo("0", backend="v4l2")


if __name__ == "__main__":
    unittest.main()
