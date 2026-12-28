"""Test DA4 (prompt_dai_tu/PROMPT_DA4_YOLO26.md muc F): Y1-Y7; PROMPT_DA4_DOI_TAP_LAB.md muc 4: Y8, Y9 (Y10 o test_quay_buoi.py).
Y5: tests/du_lieu/y5_yolo11s_20_khung.json luu bang ultralytics 8.4.152 truoc khi nang (28/12/2026).
Y1, Y5 can tep mo hinh that trong weights/ (khong vao git): thieu thi bo qua co thong bao.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -v"""
import contextlib
import csv
import io
import json
import os
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from scripts import trich_anh_lab  # noqa: E402
from scripts.nhan_goi_y import lop_goi_y, nhiem_vu  # noqa: E402
from scripts.quay_video import tep_tiep_theo  # noqa: E402
from scripts.xuat_nhan_lab import doc_dap_an, dong_yolo  # noqa: E402
from scripts.so_sanh_yolo import CO_NMS, bang_hai_dau_ra, bang_theo_video, dem, nguong_tot, them_dau_ra_nms  # noqa: E402
from src.checkpoint.detector import (THIET_BI_OPENVINO, YoloDetector, cau_hinh_giam_sat, chon_tep_mo_hinh,  # noqa: E402
                                     tao_detector_giam_sat, thu_muc_openvino)
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, nguon_tu_env  # noqa: E402
from src.config import load_settings  # noqa: E402
from src.evaluation.ghep_box import bootstrap, ghep, p_r, so_khop_hai_ban  # noqa: E402
from src.evaluation.tap_lab import LOP, doc_nhan, doc_tap, doi_sang_mo_hinh, ten_lop_cua_tap, video_va_canh  # noqa: E402

TEN_10 = {0: "Mask", 1: "Safety-Vest", 2: "NO-Safety-Vest", 3: "Person", 4: "machinery", 5: "Safety-Cone", 6: "vehicle",
          7: "Hardhat", 8: "NO-Mask", 9: "NO-Hardhat"}
TEN_3 = {0: "Person", 1: "Hardhat", 2: "Safety-Vest"}
MAT_KHAU = "MatKhau@Bi/Mat#1"


def pt(ten: str) -> Path:
    return ROOT / "weights" / ten / "weights" / "best.pt"


def giam_sat(**kw) -> dict:
    s = load_settings()
    s["giam_sat"].update(kw)
    return s


class Y1TenLopTest(unittest.TestCase):
    def kiem(self, ten: str, names: dict):
        if not pt(ten).is_file() or not any(thu_muc_openvino(pt(ten)).glob("*.xml")):
            self.skipTest(f"thieu weights/{ten}/weights/best.pt hoac ban OpenVINO (scripts/xuat_openvino.py)")
        anh = np.zeros((360, 640, 3), np.uint8)
        for backend in ("pytorch", "openvino"):
            det = tao_detector_giam_sat(giam_sat(model=pt(ten), backend=backend))
            self.assertEqual(dict(det.names), names, backend)
            self.assertEqual({det.names[i] for i in det.classes}, set(LOP))
            self.assertEqual(det(anh).xyxy.shape[1:], (4,))
            # YOLO26: ca hai ban deu tra ket qua da loc san, khong NMS; YOLO11: NMS nhu cu
            self.assertEqual(bool(det.model.predictor.model.end2end), "26" in ten, backend)

    def test_y1_mo_hinh_3_lop(self):
        self.kiem("ppe_26s_sh17", TEN_3)

    def test_y1_mo_hinh_10_lop(self):
        self.kiem("ppe_s", TEN_10)


class Y2BackendTest(unittest.TestCase):
    def test_y2_openvino_thieu_thu_muc_xuat(self):
        with tempfile.TemporaryDirectory() as t:
            tep = Path(t) / "best.pt"
            tep.write_bytes(b"x")
            with self.assertRaises(FileNotFoundError) as c:
                tao_detector_giam_sat(giam_sat(model=tep, backend="openvino"))
            for x in ("Chưa có bản OpenVINO", "xuat_openvino.py --weights", str(tep)):
                self.assertIn(x, str(c.exception))
            self.assertEqual(chon_tep_mo_hinh(tep, "pytorch"), tep)
            ov = thu_muc_openvino(tep)
            ov.mkdir()
            (ov / "best.xml").write_text("x")
            self.assertEqual(chon_tep_mo_hinh(tep, "openvino"), ov)  # tu .pt suy ra thu muc
            self.assertEqual(chon_tep_mo_hinh(ov, "openvino"), ov)  # hoac chi thang thu muc
            with self.assertRaisesRegex(ValueError, "không chạy được với backend pytorch"):
                chon_tep_mo_hinh(ov, "pytorch")

    def test_openvino_ghim_cpu_va_nguong_theo_lop(self):
        with mock.patch("src.checkpoint.detector.chon_tep_mo_hinh", return_value=Path("x")):
            m = cau_hinh_giam_sat(giam_sat(backend="openvino", conf_theo_lop={"Hardhat": 0.2}))["model"]
        self.assertEqual((m["device"], THIET_BI_OPENVINO), ("intel:cpu", "intel:cpu"))

        class Gia:
            names = TEN_3

            def predict(self, frame, **kw):
                self.kw = kw
                t = lambda x: SimpleNamespace(cpu=lambda: SimpleNamespace(numpy=lambda: np.array(x)))  # noqa: E731
                return [SimpleNamespace(boxes=SimpleNamespace(xyxy=t([[0., 0, 1, 1]] * 4), cls=t([0., 0, 1, 1]),
                                                              conf=t([.25, .5, .25, .15])))]
        gia, s = Gia(), load_settings()
        det = YoloDetector({**s, "model": m}, model=gia)
        d = det(np.zeros((4, 4, 3), np.uint8))
        self.assertEqual(gia.kw["conf"], 0.2)
        self.assertEqual(list(zip(d.cls.tolist(), d.conf.tolist())), [(0, .5), (1, .25)])  # Person giu 0,35; Hardhat 0,20
        with self.assertRaisesRegex(ValueError, "Hardhatt"):
            YoloDetector({**s, "model": {**m, "conf_theo_lop": {"Hardhatt": 0.2}}}, model=gia)


class Y3NhanLabTest(unittest.TestCase):
    def test_y3_doi_so_lop_theo_ten(self):
        nhan = [(t, (.5, .5, .1, .2)) for t in ("Safety-Vest", "Person", "Hardhat")]
        so = lambda names: [int(d.split()[0]) for d in doi_sang_mo_hinh(nhan, names)]  # noqa: E731
        self.assertEqual(so(TEN_10), [1, 3, 7])
        self.assertEqual(so(TEN_3), [2, 0, 1])
        with self.assertRaisesRegex(ValueError, "Lớp lạ"):
            doi_sang_mo_hinh([("Mask", (.5, .5, .1, .1))], TEN_10)

    def test_y3_doc_tap_theo_classes_txt_cua_label_studio(self):
        with tempfile.TemporaryDirectory() as t:
            tap = Path(t)
            for d in ("images", "labels"):
                (tap / d).mkdir()
            ten = "den_du_thao_mu_01_003.5"
            (tap / "images" / f"{ten}.jpg").write_bytes(b"x")
            (tap / "classes.txt").write_text("Hardhat\nPerson\nSafety-Vest\n", encoding="utf-8")  # xep theo chu cai
            with self.assertRaisesRegex(FileNotFoundError, "chưa có tệp nhãn"):
                doc_tap(tap)
            (tap / "labels" / f"ab12-{ten}.txt").write_text("1 .5 .5 .2 .4\n", encoding="utf-8")
            self.assertEqual(doc_tap(tap)[0][1], [("Person", (.5, .5, .2, .4))])
            (tap / "labels" / f"ab12-{ten}.txt").write_text("3 .5 .5 .2 .4\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "số lớp 3"):
                doc_tap(tap)
            (tap / "classes.txt").write_text("Person\nMask\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "lớp lạ"):
                ten_lop_cua_tap(tap)

    def test_goi_y_tap_cham_diem_chi_person(self):
        self.assertEqual(lop_goi_y("lab_test"), ("Person",))
        self.assertEqual(lop_goi_y("lab_test_phong_hoc"), ("Person",))
        self.assertEqual(lop_goi_y("lab_tinh_chinh"), LOP)
        v = nhiem_vu("lab_test/images/a.jpg", 200, 100, [("Person", .9, (20, 10, 60, 60))], "m")["predictions"][0]["result"][0]["value"]
        self.assertEqual([v[k] for k in ("x", "y", "width", "height")], [10, 10, 20, 50])


class Torch1LuongTest(unittest.TestCase):
    """torch 1 luong CHI khi giam sat chay backend openvino (28/12/2026 muc 3)."""

    def test_chi_dat_khi_openvino(self):
        s = load_settings()
        for backend, so_lan in (("pytorch", 0), ("openvino", 1)):
            with mock.patch("src.checkpoint.detector.chon_tep_mo_hinh", return_value=Path("x")), \
                    mock.patch.object(YoloDetector, "warmup"), mock.patch("torch.set_num_threads") as dat:
                YoloDetector(cau_hinh_giam_sat(giam_sat(backend=backend)), model=SimpleNamespace(names=TEN_3))
                self.assertEqual(dat.call_count, so_lan, backend)
                YoloDetector(s, model=SimpleNamespace(names=TEN_10))  # cong che do cu: khong bao gio dat
                self.assertEqual(dat.call_count, so_lan)
        self.assertEqual(s["giam_sat"]["backend"], "openvino")


class Y4CongCuTest(unittest.TestCase):
    def test_y4_cong_che_do_cu_van_dung_yolo11s(self):
        from src.checkpoint import detector
        s, goi = load_settings(), []
        self.assertEqual(s["model"]["weights"], pt("ppe_s"))
        gia = SimpleNamespace(names=TEN_10, predict=lambda f, **kw: goi.append(kw) or [SimpleNamespace(boxes=mock.MagicMock())])
        with mock.patch.object(detector, "load_model", return_value=gia) as nap, mock.patch.object(detector, "_cache", {}), \
                mock.patch.object(YoloDetector, "warmup"):
            det = detector.get_detector(s)
        nap.assert_called_once_with(pt("ppe_s"))
        self.assertEqual(det.predict_kw, {"conf": .35, "iou": .7, "imgsz": 640, "verbose": False})  # dung tham so nhu truoc DA4


class Y5NangUltralyticsTest(unittest.TestCase):
    def test_y5_yolo11s_giong_truoc_khi_nang(self):
        from scripts.so_khop_openvino import lay_khung
        from src.checkpoint.detector import Detections
        mau = json.loads((ROOT / "tests" / "du_lieu" / "y5_yolo11s_20_khung.json").read_text(encoding="utf-8"))
        if not pt("ppe_s").is_file() or not (ROOT / mau["video"]).is_dir():
            self.skipTest(f"thieu weights/ppe_s hoac {mau['video']}")
        det = YoloDetector(load_settings())
        khung = lay_khung(ROOT / mau["video"], len(mau["khung"]))
        self.assertEqual(len(khung), 20)
        for i, (f, m) in enumerate(zip(khung, mau["khung"])):
            cu = Detections(np.array(m["xyxy"]).reshape(-1, 4), np.array(m["cls"], int), np.array(m["conf"]))
            kq = so_khop_hai_ban(cu, det(f), iou_min=0.95, lech_max=0.02)
            self.assertTrue(kq["dat"], (i, kq))


class Y6MatKhauTest(unittest.TestCase):
    def test_y6_an_url(self):
        self.assertEqual(an_url("rtsp://admin:abc123@192.168.1.5:554/cam/realmonitor?channel=1&subtype=0"),
                         "rtsp://admin:****@192.168.1.5:554/...")
        self.assertNotIn("Mat", an_url(f"rtsp://admin:{MAT_KHAU}@192.168.1.5:554/cam").replace("rtsp", ""))
        self.assertEqual(an_url("http://10.0.0.2/video?pwd=bimat"), "http://10.0.0.2/...")
        self.assertEqual(an_url("http://10.0.0.2?pwd=bimat"), "http://10.0.0.2")
        self.assertEqual((an_url("1"), an_url("a/b.mp4")), ("1", "a/b.mp4"))
        url = "rtsp://admin:abc123@1.2.3.4/x"
        self.assertEqual(an_trong_chuoi(f"loi {url} sai abc123", url), "loi rtsp://admin:****@1.2.3.4/... sai ****")

    def test_y6_thieu_bien_env(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ):
            os.environ.pop("GIAM_SAT_SOURCE", None)
            with self.assertRaisesRegex(ValueError, "GIAM_SAT_SOURCE"):
                nguon_tu_env(Path(t) / ".env")

    def chay(self, script: str, *tham_so: str, cong: int) -> str:
        """Chay script that voi URL co mat khau, tra ve MOI thu in ra (stdout + stderr, gom log cua OpenCV / FFmpeg)."""
        env = dict(os.environ, GIAM_SAT_SOURCE=f"rtsp://admin:MatKhauBiMat@127.0.0.1:{cong}/cam?x=MatKhauBiMat",
                   PYTHONIOENCODING="utf-8", OPENCV_LOG_LEVEL="DEBUG", OPENCV_FFMPEG_DEBUG="1")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--nguon", "env", *tham_so], env=env, cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
        self.assertNotEqual(r.returncode, 0)
        ra = r.stdout + r.stderr
        self.assertIn("rtsp://admin:****@127.0.0.1", ra)
        self.assertNotIn("MatKhauBiMat", ra)
        return ra

    def test_y6_quay_video_khong_in_mat_khau_va_dung_tcp(self):
        """Camera RTSP gia: tra loi du de FFmpeg gui SETUP, ghi lai yeu cau -> phai xin RTP qua TCP."""
        may = socket.create_server(("127.0.0.1", 0))
        nhan = []

        def phuc_vu():
            sdp = "v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\ns=x\r\nt=0 0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 H264/90000\r\na=control:track1\r\n"
            while True:
                try:
                    c, _ = may.accept()
                except OSError:
                    return
                with c:
                    c.settimeout(5)
                    try:
                        while (d := c.recv(4096).decode("latin1")):
                            nhan.append(d)
                            dong = next((x for x in d.split("\r\n") if x.lower().startswith("cseq")), "CSeq: 1")
                            if d.startswith("OPTIONS"):
                                c.sendall(f"RTSP/1.0 200 OK\r\n{dong}\r\nPublic: DESCRIBE, SETUP, PLAY\r\n\r\n".encode())
                            elif d.startswith("DESCRIBE"):
                                c.sendall(f"RTSP/1.0 200 OK\r\n{dong}\r\nContent-Type: application/sdp\r\nContent-Length: {len(sdp)}\r\n\r\n{sdp}".encode())
                            else:
                                c.sendall(f"RTSP/1.0 404 Not Found\r\n{dong}\r\n\r\n".encode())
                                break
                    except OSError:
                        pass
        threading.Thread(target=phuc_vu, daemon=True).start()
        try:
            with tempfile.TemporaryDirectory() as t:
                self.chay("quay_video.py", "--buoi", "buoi_A", "--anh-sang", "den_du", "--canh", "du_do", "--giay", "1",
                          "--khong-xem", "--thu-muc", t, cong=may.getsockname()[1])
        finally:
            may.close()
        setup = [d for d in nhan if d.startswith("SETUP")]
        self.assertTrue(setup, [d.split("\r\n")[0] for d in nhan])
        self.assertIn("RTP/AVP/TCP", setup[0])

    def test_y6_xem_thu_yolo_khong_in_mat_khau(self):
        if not pt("ppe_26s_sh17").is_file():
            self.skipTest("thieu weights/ppe_26s_sh17/weights/best.pt")
        with socket.create_server(("127.0.0.1", 0)) as s:
            cong = s.getsockname()[1]  # dong ngay sau khoi with: khong con ai nghe
        self.chay("xem_thu_yolo.py", "--backend", "pytorch", cong=cong)

    @unittest.skipUnless((ROOT / "scripts" / "thu_rtsp.py").is_file(), "chua co scripts/thu_rtsp.py trong du an")
    def test_y6_thu_rtsp_khong_in_mat_khau(self):
        with socket.create_server(("127.0.0.1", 0)) as s:
            cong = str(s.getsockname()[1])
        env = dict(os.environ, MK_THU="Mat@Khau/BiMat", PYTHONIOENCODING="utf-8", OPENCV_LOG_LEVEL="DEBUG", OPENCV_FFMPEG_DEBUG="1")
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / "thu_rtsp.py"), "--ip", "127.0.0.1", "--port", cong,
                            "--khong-hien", "1", "--mat-khau-env", "MK_THU"], env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=90)
        ra = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, ra)
        self.assertIn("admin:****@127.0.0.1", ra)
        for lo in ("Mat@Khau", "BiMat"):
            self.assertNotIn(lo, ra)


class Y7GhepBoxTest(unittest.TestCase):
    def test_y7_ghep_mot_mot_diem_cao_truoc(self):
        gt = [[0, 0, 10, 10], [20, 0, 30, 10]]
        # hai du doan cung trum dap an 0: diem cao an, cai kia la bao sai; du doan thu ba lech han
        self.assertEqual(ghep([[0, 0, 10, 9], [0, 0, 10, 10], [50, 50, 60, 60]], [.5, .9, .8], gt).tolist(), [-1, 0, -1])
        self.assertEqual(ghep([], [], gt).tolist(), [])
        self.assertEqual(ghep([[0, 0, 1, 1]], [.9], []).tolist(), [-1])

    def test_y7_p_r_dung_dap_an(self):
        r = lambda *b: np.array(b, float).reshape(-1, 4)  # noqa: E731
        rong = (r(), np.array([]))
        dap = [{"Person": r([0, 0, 10, 10], [20, 0, 30, 10]), "Hardhat": r([0, 0, 4, 4]), "Safety-Vest": r()}, {t: r() for t in LOP}]
        doan = [{"Person": (r([0, 0, 10, 10]), np.array([.9])), "Hardhat": (r([0, 0, 4, 4]), np.array([.2])), "Safety-Vest": rong},
                {"Person": (r([5, 5, 9, 9]), np.array([.6])), "Hardhat": rong, "Safety-Vest": rong}]
        k = dem(doan, dap, .35)
        self.assertEqual(k["Person"].tolist(), [[1, 0, 1], [0, 1, 0]])
        self.assertEqual(p_r(*k["Person"].sum(0)), (.5, .5))
        self.assertEqual(p_r(*k["Hardhat"].sum(0)), (None, 0.0))  # box mu 0,20 duoi nguong
        self.assertEqual(p_r(*dem(doan, dap, .1)["Hardhat"].sum(0)), (1.0, 1.0))
        self.assertEqual(p_r(*k["Safety-Vest"].sum(0)), (None, None))

    def test_y7_canh_de_nham_mu_cam_tay_la_dung_mu_xe_may_la_bao_sai(self):
        """Nhan theo vat (28/12/2026): mu bao ho cam tay co nhan -> dung; mu bao hiem xe may khong co nhan -> bao sai."""
        r = lambda *b: np.array(b, float).reshape(-1, 4)  # noqa: E731
        rong = (r(), np.array([]))
        cam_tay, xe_may = [50, 80, 60, 90], [10, 0, 20, 10]
        dap = [{"Person": r(), "Hardhat": r(cam_tay), "Safety-Vest": r()}]
        doan = [{"Person": rong, "Hardhat": (r(cam_tay, xe_may), np.array([.8, .7])), "Safety-Vest": rong}]
        self.assertEqual(dem(doan, dap, .35)["Hardhat"].tolist(), [[1, 1, 0]])

    def test_y7_bootstrap_cung_hat_giong_cung_khoang(self):
        m = np.array([[1, 0, 1], [2, 1, 0], [0, 0, 2], [3, 0, 0], [1, 1, 1]])
        f = lambda w: p_r(*(w @ m))[1]  # noqa: E731
        a = bootstrap(f, 5, hat_giong=0)
        self.assertEqual(a, bootstrap(f, 5, hat_giong=0))
        self.assertNotEqual(a, bootstrap(f, 5, hat_giong=1, lan=37))
        self.assertTrue(0 <= a[0] < f(np.ones(5)) < a[1] <= 1)
        self.assertEqual(bootstrap(lambda w: 0.5, 5), (.5, .5))
        self.assertIsNone(bootstrap(f, 0))

    def test_so_khop_hai_ban(self):
        d = lambda box, diem: SimpleNamespace(xyxy=np.array(box, float).reshape(-1, 4), cls=np.zeros(len(diem), int),  # noqa: E731
                                              conf=np.array(diem))
        a = d([[0, 0, 100, 100]], [.9])
        self.assertTrue(so_khop_hai_ban(a, d([[0, 0, 100, 99]], [.89]))["dat"])
        self.assertFalse(so_khop_hai_ban(a, d([[0, 0, 100, 99]], [.87]))["dat"])
        self.assertFalse(so_khop_hai_ban(a, d([[0, 0, 100, 90]], [.9]))["dat"])
        self.assertFalse(so_khop_hai_ban(a, d([], []))["dat"])


class ScriptLabTest(unittest.TestCase):
    def test_ten_video_tu_tang(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(tep_tiep_theo(Path(t), "den_du", "du_do").name, "den_du_du_do_01.mp4")
            for n in ("den_du_du_do_01.mp4", "den_du_du_do_07.mp4", "den_du_trong_09.mp4"):
                (Path(t) / n).touch()
            self.assertEqual(tep_tiep_theo(Path(t), "den_du", "du_do").name, "den_du_du_do_08.mp4")


class TrichAnhTest(unittest.TestCase):
    """Y8: cat anh theo danh_sach_video.csv."""
    VIDEO = (("du_do_01", "du_do", 60), ("de_nham_02", "de_nham", 30), ("ten_la_01", "khong_do", 60))  # canh cuoi khong doan duoc tu ten

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.lab, self.ra = Path(t.name) / "lab_video", Path(t.name) / "lab_test"
        (self.lab / "buoi_A").mkdir(parents=True)
        for ten, _, giay in self.VIDEO:
            self.video(ten, giay)
        self.danh_sach([(v, c) for v, c, _ in self.VIDEO])

    def video(self, ten, giay, dung=()):
        """5 khung/giay, moi giay mot mau xam khac han; cac giay trong `dung` giu nguyen hinh cua giay truoc."""
        w = cv2.VideoWriter(str(self.lab / "buoi_A" / f"{ten}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 5, (64, 36))
        muc = 0
        for g in range(giay):
            muc = muc if g in dung else g * 37 % 200 + 20
            for _ in range(5):
                w.write(np.full((36, 64, 3), muc, np.uint8))
        w.release()

    def danh_sach(self, dong):
        (self.lab / "danh_sach_video.csv").write_text("stt,ten_tep,canh\n" + "".join(f"{i},{v}.mp4,{c}\n" for i, (v, c) in enumerate(dong, 1)),
                                                      encoding="utf-8-sig")

    def chay(self):
        with contextlib.redirect_stdout(io.StringIO()) as ra:
            trich_anh_lab.main(["--danh-sach", str(self.lab / "danh_sach_video.csv"), "--ra", str(self.ra)])
        return ra.getvalue()

    def loi(self) -> str:
        with self.assertRaises(SystemExit) as e:
            self.chay()
        self.assertFalse(self.ra.exists())  # loi thi khong de lai gi
        return str(e.exception)

    def test_y8_rai_deu_ten_dung_mau_va_danh_sach_anh(self):
        in_ra = self.chay()
        with open(self.ra / "danh_sach_anh.csv", encoding="utf-8-sig", newline="") as f:
            ds = list(csv.DictReader(f))
        self.assertEqual(list(ds[0]), ["anh", "video", "canh", "giay"])
        self.assertEqual(sorted(r["anh"] for r in ds), sorted(p.name for p in (self.ra / "images").iterdir()))
        for ten, canh, dai in self.VIDEO:
            cua = [r for r in ds if r["video"] == ten]
            giay = [int(r["giay"]) for r in cua]
            self.assertEqual(giay, [dai // 15 * i for i in range(15)])  # 60 giay: moi 4 giay; 30 giay: moi 2 giay
            self.assertGreaterEqual(giay[-1], dai * 3 / 4)
            self.assertEqual({r["canh"] for r in cua}, {canh})
            self.assertEqual([r["anh"] for r in cua], [f"{ten}_{g:03d}.jpg" for g in giay])
            self.assertIn(f"{ten}.mp4 ({canh}): 15 ảnh", in_ra)
        self.assertIn("Tổng: 45 ảnh từ 3 video", in_ra)
        video, canh = video_va_canh(self.ra, [self.ra / "images" / "ten_la_01_004.jpg", *(self.ra / "images" / r["anh"] for r in ds
                                                                                            if r["anh"] != "ten_la_01_004.jpg")])
        self.assertEqual((video[0], canh[0]), ("ten_la_01", "khong_do"))
        with self.assertRaisesRegex(ValueError, "44 ảnh thiếu"):
            video_va_canh(self.ra, [self.ra / "images" / "ten_la_01_004.jpg"])
        with self.assertRaises(SystemExit) as e:  # chay lai: khong ghi de anh co the da gan nhan
            self.chay()
        self.assertIn("đã có ảnh", str(e.exception))

    def test_y8_khung_gan_giong_lay_khung_ke_trong_cung_khoang(self):
        self.video("du_do_01", 60, dung=[*range(1, 6), *range(12, 20)])  # giay 0-5 mot hinh; 11-19 mot hinh
        anh = trich_anh_lab.trich(self.lab / "buoi_A" / "du_do_01.mp4", 15, 2.0)
        # khoang 4-7: khung giay 4 giong giay 0 nen lay giay 6; khoang 16-19 giong het anh giay 12 nen khong co anh, khong lay bu
        self.assertEqual([g for g, _ in anh], [0, 6, 8, 12, *range(20, 60, 4)])

    def test_y8_thieu_hoac_thua_video_thi_dung(self):
        (self.lab / "buoi_A" / "du_do_01.mp4").rename(self.lab / "buoi_A" / "den_du_du_do_01.mp4")
        loi = self.loi()
        self.assertIn("có trong danh sách nhưng không thấy tệp: du_do_01.mp4", loi)
        self.assertIn("có tệp nhưng không có trong danh sách: den_du_du_do_01.mp4", loi)

    def test_y8_danh_sach_hong_hoac_video_hong(self):
        (self.lab / "buoi_A" / "du_do_01.mp4").write_bytes(b"x")
        self.assertIn("Không đọc được video du_do_01.mp4", self.loi())
        self.danh_sach([("du_do_01", "du_do"), ("du_do_01", "du_do")])
        self.assertIn("dòng trùng", self.loi())
        (self.lab / "danh_sach_video.csv").write_text("stt;ten_tep;canh\n1;a.mp4;b\n", encoding="utf-8")
        self.assertIn("thiếu cột", self.loi())


class BootstrapTheoVideoTest(unittest.TestCase):
    """Y9."""
    VIDEO = np.repeat(["a", "b", "c", "d"], [2, 3, 5, 10])

    def test_y9_anh_cua_mot_video_di_cung_nhau_va_cung_hat_giong(self):
        da_thay = []
        bootstrap(lambda w: da_thay.append(w), 20, lan=50, cum=self.VIDEO)
        for w in da_thay:
            theo = [set(w[self.VIDEO == v]) for v in "abcd"]
            self.assertTrue(all(len(x) == 1 for x in theo))
            self.assertEqual(sum(x.pop() for x in theo), 4)  # lay lai dung 4 video
        f = lambda w: float(w @ np.arange(20) / w.sum())  # noqa: E731
        self.assertEqual(bootstrap(f, 20, cum=self.VIDEO), bootstrap(f, 20, cum=self.VIDEO))
        self.assertNotEqual(bootstrap(f, 20, cum=self.VIDEO), bootstrap(f, 20, hat_giong=1, lan=37, cum=self.VIDEO))
        with self.assertRaises(ValueError):
            bootstrap(f, 20, cum=self.VIDEO[:5])

    def test_y9_dap_an_biet_truoc(self):
        """4 video bang nhau, Recall 0, 0, 1, 1. Lay lai 4 video: ca 4 deu bang 0 co xac suat 1/16 > 2,5% nen khoang phai la [0; 1]."""
        video = np.repeat(list("abcd"), 10)
        m = np.array([[0, 0, 1]] * 20 + [[1, 0, 0]] * 20)
        f = lambda w: p_r(*(w @ m))[1]  # noqa: E731
        self.assertEqual(bootstrap(f, 40, cum=video), (0.0, 1.0))
        theo_anh = bootstrap(f, 40)
        self.assertTrue(.3 < theo_anh[0] < .5 < theo_anh[1] < .7)

    def test_y9_hieu_ghep_cap(self):
        """Moi video mot do kho, mo hinh y luon hon x dung 0,2: ghep cap thi hieu luon la 0,2 du tung mo hinh dao dong manh."""
        video = np.repeat(list("abcd"), 10)
        r = np.repeat([0, .3, .5, .8], 10)
        x, y = np.c_[r, 0 * r, 1 - r], np.c_[r + .2, 0 * r, .8 - r]
        k = bootstrap(lambda w: p_r(*(w @ y))[1] - p_r(*(w @ x))[1], 40, cum=video)
        np.testing.assert_allclose(k, (.2, .2), atol=1e-9)
        rieng = bootstrap(lambda w: p_r(*(w @ x))[1], 40, cum=video)
        self.assertGreater(rieng[1] - rieng[0], .3)

    def test_y9_video_khong_khac_nhau_thi_hai_khoang_gan_nhau(self):
        """Khong co hieu ung video (anh xep ngau nhien vao 40 video) thi lay lai theo video va theo anh cho khoang gan nhau."""
        dung = np.random.default_rng(3).random(400) < .6
        m, video = np.c_[dung, np.zeros(400), ~dung].astype(float), np.repeat(np.arange(40), 10)
        f = lambda w: p_r(*(w @ m))[1]  # noqa: E731
        np.testing.assert_allclose(bootstrap(f, 400, cum=video), bootstrap(f, 400), atol=.03)

    def test_bang_theo_video_co_dong_gop_de_nham(self):
        video, canh = np.array(["de_nham_01", "de_nham_02", "de_nham_02", "du_do_01"]), np.array(["de_nham"] * 3 + ["du_do"])
        d = {t: np.array([[1, 2, 0], [0, 1, 1], [1, 0, 1], [3, 0, 0]], float) for t in LOP}
        md, ghi = bang_theo_video(video, canh, {"m": d})
        self.assertEqual([x.split(" | ")[0] for x in md], ["| de_nham_01", "| de_nham_02", "| du_do_01", "| gộp cảnh de_nham"])
        self.assertEqual(md[1], "| de_nham_02 | 2 | 3 | 3 | 3 | m | 0,333 | 0,333 | 0,333 | 1 | 1 |")
        self.assertEqual(md[3], "| gộp cảnh de_nham | 3 | 4 | 4 | 4 | m | 0,500 | 0,500 | 0,500 | 3 | 3 |")
        self.assertEqual(len(ghi), 4 * 3 * 3)


class HaiDauRaTest(unittest.TestCase):
    """28/12/2026: so_sanh_yolo.py cham ca hai dau ra cua YOLO26; dau ra chinh thuc phai la dau ra dang chay that."""

    def test_chi_yolo26_co_ban_thu_hai_va_ban_chinh_thuc_giu_nguyen(self):
        tao = lambda ten: SimpleNamespace(predict_kw={"conf": .1, **({"nms": False} if "26" in ten else {})})  # noqa: E731
        goc = {t: tao(t) for t in ("ppe_s", "ppe_26s_sh17")}
        kq = them_dau_ra_nms(goc, tao)
        self.assertEqual(list(kq), ["ppe_s", "ppe_26s_sh17", "ppe_26s_sh17" + CO_NMS])
        self.assertIs(kq["ppe_26s_sh17"], goc["ppe_26s_sh17"])
        self.assertIs(kq["ppe_26s_sh17"].predict_kw["nms"], False)
        self.assertNotIn("nms", kq["ppe_26s_sh17" + CO_NMS].predict_kw)

    def test_chay_that_va_ban_openvino_cung_dau_ra_chinh_thuc(self):
        """Ban .pt chay nms=False; ban OpenVINO xuat bang ultralytics dang cai, cung dau ra khong NMS."""
        import ultralytics
        import yaml
        for ten in ("ppe_26s_sh17", "ppe_26s"):
            tep = thu_muc_openvino(pt(ten)) / "metadata.yaml"
            if not pt(ten).is_file() or not tep.is_file():
                self.skipTest(f"thieu weights/{ten} hoac ban OpenVINO cua no")
            self.assertIs(tao_detector_giam_sat(giam_sat(model=pt(ten), backend="pytorch")).predict_kw["nms"], False)
            m = yaml.safe_load(tep.read_text(encoding="utf-8"))
            self.assertIs(m["end2end"], True)
            self.assertEqual(m["version"], ultralytics.__version__)

    def test_nguong_tot_va_bang_hai_dau_ra(self):
        n = 20
        k = lambda tp, fp, fn: {t: np.tile([tp, fp, fn], (n, 1)).astype(float) for t in LOP}  # noqa: E731
        quet = {"a": {.1: k(1, 1, 0), .3: k(1, 0, 0), .5: k(1, 0, 0)}, "a" + CO_NMS: {.1: k(1, 1, 0), .3: k(1, 1, 0), .5: k(0, 0, 1)}}
        self.assertEqual(nguong_tot(quet["a"], "Hardhat"), .3)  # bang nhau: lay nguong thap
        self.assertIsNone(nguong_tot({.1: k(0, 0, 0)}, "Hardhat"))
        m = {x: {t: (.5, .4) for t in LOP} for x in quet}
        dong = bang_hai_dau_ra("a", m, quet, n)[LOP.index("Hardhat")]
        self.assertIn("| 1,000 (0,30) | 0,667 (0,10) | -0,333 | [-0,333; -0,333] |", dong)


class XuatNhanLabTest(unittest.TestCase):
    """Dap an Label Studio (SQLite) -> nhan YOLO; dem duoc anh con y nguyen khung nhap."""

    def csdl(self, nhan_nop):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        tep = Path(t.name) / "ls.sqlite3"
        kq = lambda *b: json.dumps([{"type": "rectanglelabels", "value": {"x": x, "y": y, "width": w, "height": h, "rotation": 0,  # noqa: E731
                                                                       "rectanglelabels": [ten]}} for ten, x, y, w, h in b])
        with contextlib.closing(sqlite3.connect(tep)) as c:
            c.executescript("CREATE TABLE project(id, title); CREATE TABLE task(id, project_id, data);"
                            "CREATE TABLE task_completion(task_id, was_cancelled, result); CREATE TABLE prediction(task_id, result);"
                            "INSERT INTO project VALUES (1, 'p');")
            for i, nop in enumerate(nhan_nop):
                c.execute("INSERT INTO task VALUES (?, 1, ?)", (i, json.dumps({"image": f"/data/local-files/?d=lab_test/images/a{i}.jpg"})))
                c.execute("INSERT INTO prediction VALUES (?, ?)", (i, kq(("Hardhat", 10, 20, 20, 40))))
                for n in nop:
                    c.execute("INSERT INTO task_completion VALUES (?, 0, ?)", (i, kq(*n)))
            c.commit()
        return tep

    def test_xuat(self):
        tep = self.csdl([[[("Hardhat", 10, 20, 20, 40)]], [[("Safety-Vest", 90, 0, 20, 50)]], [[]], []])
        d = doc_dap_an(tep, "p")
        self.assertEqual(sorted(d), ["a0.jpg", "a1.jpg", "a2.jpg"])  # a3 chua Submit
        self.assertEqual([d[k][1] for k in sorted(d)], [True, False, False])
        self.assertEqual(dong_yolo(d["a0.jpg"][0]), "1 0.200000 0.400000 0.200000 0.400000")
        self.assertEqual(dong_yolo(d["a1.jpg"][0]), "2 0.950000 0.250000 0.100000 0.500000")  # cat theo mep anh
        self.assertEqual(dong_yolo(d["a2.jpg"][0]), "")

    def test_loi(self):
        for nop in ([[("Mu la", 1, 1, 5, 5)]], [[("Person", 1, 1, 0, 5)]], [[], []]):
            with self.assertRaises(ValueError):
                doc_dap_an(self.csdl([nop]), "p")
        with self.assertRaises(ValueError):
            doc_dap_an(self.csdl([[]]), "khong co")


if __name__ == "__main__":
    unittest.main()
