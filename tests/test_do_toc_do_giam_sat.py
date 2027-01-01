"""Test cong cu do toc do (DA5a buoc 7): scripts/do_toc_do_giam_sat.py, --kem-giam-sat cua do_truc_tiep.py, ten tep cua do_toc_do_yolo.py.
Du lieu gia: khong mo camera, khong nap mo hinh, khong doc CSDL that.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_do_toc_do_giam_sat.py"""
import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import psutil  # noqa: E402

import test_giam_sat_service as goc  # noqa: E402
from scripts import do_toc_do_giam_sat as m  # noqa: E402
from scripts import do_toc_do_yolo, do_truc_tiep  # noqa: E402
from scripts.do_toc_do_giam_sat import TT, chia_cpu, dat, ly_do_nhieu, nhip  # noqa: E402

GS = {"cua_so_giay": 3.0, "so_khung_hop_le_toi_thieu": 8, "fps": 5, "model": "weights/ppe_x/weights/best.pt", "backend": "openvino"}


def khung(tu: float, den: float, moi_giay: float = 5.0) -> list[float]:
    """Thoi diem cac khung deu nhau, tu `tu` toi `den`."""
    return [round(tu + k / moi_giay, 6) for k in range(int((den - tu) * moi_giay + 1e-6) + 1)]


class NhipTest(unittest.TestCase):
    def test_deu_5_khung_moi_giay(self):
        n = nhip(khung(-10, 134), 0, 124, GS)
        self.assertAlmostEqual(n["khung_giay"], 5.0, places=6)
        self.assertEqual(len(n["cua_so"]), 25)  # 124 giay chia 25 phan, khong bo giay nao
        self.assertAlmostEqual(sum(n["cua_so"]) / 25, 5.0, places=6)
        self.assertGreater(n["thap_nhat"], 4.8)
        self.assertAlmostEqual(n["trung_vi"], 5.0, delta=0.2)
        self.assertAlmostEqual(n["khoang_trong"], 0.2, places=5)
        self.assertEqual(n["thieu_khung"], 0)

    def test_dung_hinh_10_giay(self):
        """Khung cuoi luc 40, khung ke tiep luc 50. Khung thu 8 tinh nguoc (38,6) ra khoi 3 giay gan nhat luc 41,6; khung thu 8 sau khi co hinh lai
        toi luc 51,4: thieu khung 9,8 giay trong 100 giay."""
        n = nhip(khung(-10, 40) + khung(50, 110), 0, 100, GS)
        self.assertAlmostEqual(n["thieu_khung"], 9.8, places=4)
        self.assertAlmostEqual(n["khoang_trong"], 10.0, places=5)
        self.assertEqual(len(n["cua_so"]), 20)
        self.assertAlmostEqual(n["thap_nhat"], 0.0, delta=0.21)
        self.assertAlmostEqual(n["trung_vi"], 5.0, delta=0.2)  # trung vi khong thay doan dung hinh, nen phai co them hai so tren
        self.assertAlmostEqual(n["khung_giay"], 4.51, places=2)

    def test_cham_deu_thi_luon_thieu_khung(self):
        n = nhip(khung(-10, 134, 2.0), 0, 124, GS)
        self.assertEqual(n["thieu_khung"], 100)
        self.assertAlmostEqual(n["khoang_trong"], 0.5, places=5)

    def test_khung_truoc_doan_do_duoc_tinh_cho_3_giay_dau(self):
        self.assertEqual(nhip(khung(-3, 30), 0, 20, GS)["thieu_khung"], 0)
        self.assertAlmostEqual(nhip(khung(0, 30), 0, 20, GS)["thieu_khung"], 100 * 1.4 / 20, places=4)

    def test_dung_hinh_vat_qua_mep_doan_do(self):
        self.assertAlmostEqual(nhip(khung(-10, -4) + khung(2, 30), 0, 20, GS)["khoang_trong"], 6.0, places=5)
        self.assertAlmostEqual(nhip(khung(-10, 18) + khung(25, 30), 0, 20, GS)["khoang_trong"], 7.0, places=5)
        self.assertAlmostEqual(nhip(khung(-10, 15), 0, 20, GS)["khoang_trong"], 5.0, places=5)  # tu do khong con khung nao

    def test_khong_co_khung_nao(self):
        n = nhip([], 0, 20, GS)
        self.assertEqual((n["khung_giay"], n["trung_vi"], n["thieu_khung"], n["khoang_trong"]), (0, 0, 100, 20))


class QuyTacTest(unittest.TestCase):
    def test_nhieu(self):
        self.assertEqual(ly_do_nhieu(25.0, True), [])
        self.assertEqual(ly_do_nhieu(25.1, True), ["ứng dụng khác chiếm 25,1% cả máy (quá 25%)"])
        self.assertEqual(ly_do_nhieu(3, False), ["máy không cắm sạc"])
        self.assertEqual(len(ly_do_nhieu(60, False)), 2)

    def test_muc_dat(self):
        self.assertTrue(dat({"trung_vi": 4.0, "thieu_khung": 5.0}))
        self.assertFalse(dat({"trung_vi": 3.99, "thieu_khung": 0}))
        self.assertFalse(dat({"trung_vi": 5.0, "thieu_khung": 5.01}))

    def test_chia_cpu_theo_nhom(self):
        """8 nhan, 5 giay: 1 giay CPU = 2,5% ca may. Edge cua phep do tach rieng, Edge cua nguoi dung la ung dung khac."""
        def bang(**giay):
            cpu = {0: 0, 4: 0, 10: 0, 20: 0, 21: 0, 30: 0, 31: 0, 32: 0, 40: 0, 50: 0, 60: 0, **{int(k[1:]): v for k, v in giay.items()}}
            ds = {0: ("Idle", 0, 0), 4: ("System", 0, 0), 10: ("python.exe", 9, 100), 20: ("python.exe", 10, 200), 21: ("python.exe", 20, 201),
                  30: ("node.exe", 10, 300), 31: ("msedge.exe", 30, 301), 32: ("msedge.exe", 31, 302), 40: ("rsEngineSvc.exe", 4, 50),
                  50: ("msedge.exe", 8, 60), 60: ("chrome.exe", 21, 70)}  # 60: cha that da tat, ma 21 nay la cua ung dung
            return {p: TT(ten, cha, tao, cpu[p], 700 * 2 ** 20 if p == 21 else 0) for p, (ten, cha, tao) in ds.items()}
        kq = chia_cpu(bang(p40=100, p0=1000), bang(p0=1016, p10=0.1, p21=12, p30=0.1, p31=1, p32=1, p40=104, p50=2, p60=2.4), 5.0, 8,
                      {10: "cong_cu", 20: "ung_dung", 30: "edge"})
        self.assertEqual({k: kq[k] for k in ("ca_may", "ung_dung", "edge", "cong_cu", "diet_virus", "khac", "ram_mb")},
                         {"ca_may": 60.0, "ung_dung": 30.0, "edge": 5.0, "cong_cu": 0.5, "diet_virus": 10.0, "khac": 24.5, "ram_mb": 700})
        self.assertEqual(kq["nhieu_nhat"], [["ứng dụng SafeGate", 30.0], ["rsEngineSvc.exe", 10.0], ["chrome.exe", 6.0], ["Edge của phép đo", 5.0],
                                            ["msedge.exe", 5.0]])

    def test_chup_tien_trinh_that(self):
        """Doc bang mot lenh goi Windows: so voi psutil o chinh tien trinh nay."""
        t, p = m.chup_tien_trinh(), psutil.Process()
        self.assertGreater(len(t), 20)
        x = t[p.pid]
        self.assertEqual((x.ten.lower(), x.cha), (p.name().lower(), p.ppid()))
        self.assertAlmostEqual(x.cpu, sum(p.cpu_times()[:2]), delta=0.5)
        self.assertAlmostEqual(x.ram, p.memory_info().peak_wset, delta=50e6)


def lan(th: str, fps: float = 5.0, khac: float = 10.0, giay: float = 20, cam_sac: bool = True) -> dict:
    """Ket qua gia cua do_mot_lan."""
    cs = {"ung_dung": 40.0, "edge": 6.0 if th == "D" else 0.0, "cong_cu": 0.1, "diet_virus": khac / 2, "ca_may": 46 + khac, "khac": khac, "ram_mb": 900,
          "nhieu_nhat": [["ứng dụng SafeGate", 40.0], ["ke_ngon_cpu.exe", khac]], "xung_mhz": 3000, "cam_sac": cam_sac}
    return {"truong_hop": th, "luc": "21:00:00", "giay": giay, "nhat_ky": [], "cam_sac": cam_sac, "cua_so": [dict(cs) for _ in range(round(giay / 5))],
            "khung": [] if th == "A" else [[t, 80.0, 2.0, 5.0, 30.0, 10.0, 127.5] for t in khung(-10, giay + 2, fps)],
            "luot": [] if th == "B" else [[1.0, 600], [5.0, 700], [9.0, None]], "fps_cong": 0.0 if th == "B" else 29.8}


class ChayTest(unittest.TestCase):
    """Toan bo trinh tu do, voi do_mot_lan gia va thu muc goc tam."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root, self.tam, self.da_do, self.nghi = Path(t.name), Path(t.name) / "runs/do_toc_do_giam_sat/tam", [], []
        info = {"xong": False, "bat_dau": "29/12/2026 21:00", "may": {"cpu": "CPU thử"}, "che_do_nguon": "Balanced", "ma_nguon": "commit abc",
                "phien_ban": {"ultralytics": "1", "openvino": "2"}, "che_do_cong": "chi_khuon_mat", "nhan_dang": "w600k_r50", "giam_sat": GS}
        for ten, gia in (("ROOT", self.root), ("kiem_tra_truoc", lambda ct: {"khac": 8.0} if ct else None), ("do_mot_lan", self.do),
                         ("tao_csdl_tam", lambda tep, mk: tep.write_text("CSDL gia")),
                         ("thong_tin_do", lambda ct: {**info, "chay_thu": not ct, "giay_do": 20, "so_vong": 2 if ct else 1, "lan_do": []})):
            p = mock.patch.object(m, ten, gia)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(m.time, "sleep", self.nghi.append)
        p.start()
        self.addCleanup(p.stop)
        self.kich_ban = lambda th, i: lan(th)

    def do(self, th, giay, tam, mat_khau):
        self.assertEqual((tam / m.TEN_CSDL).read_text(), "CSDL gia")  # moi lan do mot ban CSDL rieng, trong thu muc tam
        self.assertTrue(tam.is_relative_to(self.tam))
        self.da_do.append(th)
        kq = self.kich_ban(th, len(self.da_do))
        if isinstance(kq, BaseException):
            raise kq
        return kq

    def chay(self, chinh_thuc: bool) -> tuple[str, dict]:
        with contextlib.redirect_stdout(io.StringIO()) as ra:
            tep = m.chay(chinh_thuc)
        self.in_ra = ra.getvalue()
        return tep.read_text(encoding="utf-8"), json.loads(tep.with_suffix(".json").read_text(encoding="utf-8"))

    def tep(self) -> list[str]:
        return sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())

    def test_chay_thu_khong_ghi_vao_docs(self):
        md, kq = self.chay(False)
        self.assertEqual(self.da_do, list("ABCD"))
        self.assertFalse((self.root / "docs").exists())
        self.assertEqual([t.rpartition("/")[0] for t in self.tep()], ["runs/do_toc_do_giam_sat"] * 2)
        self.assertIn("**CHẠY THỬ, không dùng cho báo cáo.**", md.split("## ")[0])
        self.assertFalse(self.tam.exists())
        self.assertEqual(self.nghi, [m.NGHI] * 3)
        self.assertNotIn("CHƯA ĐO XONG", md)

    def test_chay_thu_nhieu_thi_khong_do_lai(self):
        self.kich_ban = lambda th, i: lan(th, khac=40)
        md, kq = self.chay(False)
        self.assertEqual(self.da_do, list("ABCD"))
        self.assertEqual(md.count("ứng dụng khác chiếm 40,0% cả máy (quá 25%)"), 4)

    def test_chinh_thuc_du_hai_vong(self):
        md, kq = self.chay(True)
        self.assertEqual(self.da_do, list("ABCDDCBA"))
        self.assertEqual(self.nghi, [m.NGHI] * 7)
        self.assertRegex(" ".join(self.tep()), r"^docs/bao_cao/ket_qua_goc/toc_do_giam_sat_\d{8}_\d{4}\.json docs/bao_cao/ket_qua_goc/toc_do_giam_sat_\d{8}_\d{4}\.md$")
        self.assertFalse(self.tam.exists())
        for chu in ("CHẠY THỬ", "CHƯA ĐO XONG", "CẢNH BÁO"):
            self.assertNotIn(chu, md)
        self.assertTrue(md.index("## Quy tắc chốt trước khi đo") < md.index("## Kết quả"))
        self.assertEqual([kq["ket_qua"][t].get("ket_luan") for t in "ABCD"], [None, None, "ĐẠT", "ĐẠT"])
        c = kq["ket_qua"]["C"]
        self.assertEqual((c["so_lan"], c["cong"]["so_luot"], c["cong"]["ms"][1], c["buoc_ms"]["YOLO"]), (2, 4, 650.0, [80.0, 80.0, 80.0]))
        self.assertIn("| 99,61% |", md)  # (80 + 2 + 5 + 30 + 10) / 127,5
        for dau in ("| **C** |", "| C, lần 3 |", "| C, lần 6 |"):  # so gop, roi so cua tung lan: bang thoi gian va bang CPU
            self.assertEqual(sum(x.startswith(dau) for x in md.splitlines()), 2)
        self.assertEqual(kq["lan_do"][2]["so_lieu"]["cong"]["so_luot"], 2)
        self.assertIn("YOLO ở C: trung vị 80,0 ms, dưới mốc tham khảo 100 ms.", md)
        self.assertIn("## Các lúc giám sát dưới 3 khung/giây\n\nKhông có.", md)

    def test_nhieu_thi_do_lai_toi_da_2_lan_va_khong_tinh(self):
        """Lan 3 (C vong 1) nhieu, do lai mot lan thi duoc. D vong 2 nhieu ca 3 lan: khong du hai vong nen chua ket luan."""
        self.kich_ban = lambda th, i: lan(th, 1.0, khac=60) if i in (3, 6, 7, 8) else lan(th)
        md, kq = self.chay(True)
        self.assertEqual("".join(self.da_do), "ABC" "CD" "DDD" "CBA")
        self.assertEqual([bool(l["nhieu"]) for l in kq["lan_do"]], [i in (3, 6, 7, 8) for i in range(1, 12)])
        self.assertEqual((kq["ket_qua"]["C"]["so_lan"], kq["ket_qua"]["C"]["ket_luan"]), (2, "ĐẠT"))
        self.assertAlmostEqual(kq["ket_qua"]["C"]["giam_sat"]["khung_giay"], 5.0)  # lan nhieu 1 khung/giay khong lot vao
        self.assertEqual(kq["ket_qua"]["D"]["ket_luan"], "CHƯA KẾT LUẬN: vòng 2 chưa có lần đo hợp lệ")
        self.assertEqual(md.count("ứng dụng khác chiếm 60,0% cả máy (quá 25%)"), 4)  # van nam trong bao cao
        self.assertEqual(sum(x.startswith("| C, lần 3 (nhiễu) |") for x in md.splitlines()), 2)
        self.assertNotIn("CHƯA ĐO XONG", md)

    def test_moi_lan_deu_nhieu(self):
        self.kich_ban = lambda th, i: lan(th, cam_sac=False)
        md, kq = self.chay(True)
        self.assertEqual(len(self.da_do), 24)
        self.assertEqual({x["ket_luan"] for x in kq["ket_qua"].values()}, {"CHƯA KẾT LUẬN: mọi lần đo đều nhiễu"})
        self.assertEqual(md.count("máy không cắm sạc |"), 24)

    def test_khong_dat_va_canh_bao_lech_vong(self):
        self.kich_ban = lambda th, i: {**lan(th, 2.0 if i == 6 else 5.0), "nhat_ky": ["ValueError: x"] if i == 2 else []}  # C o vong 2 cham
        md, kq = self.chay(True)
        self.assertEqual((kq["ket_qua"]["C"]["ket_luan"], kq["ket_qua"]["D"]["ket_luan"]), ("KHÔNG ĐẠT", "ĐẠT"))
        self.assertIn("**CẢNH BÁO, C:** hai vòng lệch nhau trên 15%: giám sát 5,00 và 2,00 khung/giây.", md)
        self.assertRegex(md, r"\n\| 8 \|.*\n\n- \*\*Lỗi trong nhật ký ứng dụng, lần 2:\*\* `ValueError: x`\n\n## Các lúc")  # duoi bang, khong chen giua bang
        self.assertEqual(md.count("| 6 (C) |"), 4)  # 20 giay = 4 cua so, moi dong kem 5 chuong trinh
        self.assertIn("| 6 (C) | 0–5 | 2,00 | 56,0% | ứng dụng SafeGate 40,0%, ke_ngon_cpu.exe 10,0% |", md)

    def test_loi_hoac_ctrl_c_giua_chung(self):
        for loi in (RuntimeError("hỏng"), KeyboardInterrupt(), SystemExit("Lỗi")):
            with self.subTest(loi=type(loi).__name__):
                self.da_do.clear()
                self.kich_ban = lambda th, i, loi=loi: loi if i == 4 else lan(th)
                with self.assertRaises(type(loi)):
                    self.chay(True)
                self.assertFalse(self.tam.exists())
                md = next((self.root / "docs/bao_cao/ket_qua_goc").glob("*.md"))
                self.assertIn("**CHƯA ĐO XONG:** mới có 3 lần đo, chưa đủ 8 lần", md.read_text(encoding="utf-8"))
                self.assertEqual(len(json.loads(md.with_suffix(".json").read_text(encoding="utf-8"))["lan_do"]), 3)
                self.assertFalse([t for t in self.tep() if t.endswith(".tmp")])

    def test_xoa_tep_tam_sot_tu_lan_bi_tat_ngang(self):
        (self.tam / "lan_1").mkdir(parents=True)
        (self.tam / "lan_1/cu.db").write_text("cu")
        self.chay(False)
        self.assertFalse(self.tam.exists())

    def test_giam_sat_khong_xu_ly_khung_nao(self):
        self.kich_ban = lambda th, i: {**lan(th), "khung": []}
        with self.assertRaisesRegex(SystemExit, "không xử lý được khung nào"):
            self.chay(False)
        self.assertFalse(self.tam.exists())


class MotLanTest(unittest.TestCase):
    """do_mot_lan voi ung dung va Edge gia: so lieu tho cua tien trinh con -> so lieu cua lan do."""

    def test_moc_gio_va_nhat_ky(self):
        """Do tu giay 100 toi 120 cua dong ho may. Loi sinh ra khi cong cu dong Edge, tat ung dung thi khong thuoc phep do."""
        tho = {"khung": [[89, 1], [95, 2], [100.5, 3], [121, 4]], "luot": [[99, 500], [105, 600], [120, 700]],
               "nhip_cong": [[99, 1], [100, 30], [110, 330], [120, 630], [121, 9999]]}

        class Gia:
            def __init__(self, lenh, tep_log, **moi_truong):
                self.tep_log, self.p = tep_log, mock.Mock(pid=len(lenh), **{"poll.return_value": None})
                tep_log.write_text("INFO:     chạy\nTraceback (most recent call last):\n  File x\nsqlite3.OperationalError: hỏng thật\n[parameters: (0.12, 0.34)]\n",
                                   encoding="utf-8")

            def cho(self, dau, han):
                return json.dumps(tho) if dau == "KQ " else ""

            def bao_tat(self):
                with open(self.tep_log, "a", encoding="utf-8") as f:
                    f.write("ERROR:    Cancel 0 running task(s), timeout graceful shutdown exceeded\n")

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self.bao_tat()
        cs = lan("D")["cua_so"]
        with tempfile.TemporaryDirectory() as t, mock.patch.multiple(m, TienTrinh=Gia, lay_mau=lambda giay, goc: (100, cs)), mock.patch.object(m.time, "sleep"):
            l = m.do_mot_lan("D", 20, Path(t), "x")
        self.assertEqual((l["khung"], l["luot"], l["fps_cong"]), ([[-5, 2], [0.5, 3], [21, 4]], [[5, 600]], 30.0))
        self.assertEqual((l["nhat_ky"], l["cam_sac"], l["cua_so"]), (["sqlite3.OperationalError: hỏng thật"], True, cs))


class TienTrinhTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.log = Path(t.name) / "con.log"

    def mo(self, ma: str):
        return m.TienTrinh([sys.executable, "-c", ma], self.log)

    def test_dong_stdin_thi_tat(self):
        with self.mo("import sys; print('SAN_SANG', flush=True); sys.stdin.read(); print('KQ {}')") as p:
            p.cho("SAN_SANG", 30)
            p.bao_tat()
            self.assertEqual(p.cho("KQ ", 30), "{}")
        self.assertEqual(p.p.returncode, 0)

    def test_treo_thi_dung_ca_cay_tien_trinh(self):
        """Dung ca tien trinh chau: dung rieng tien trinh cha thi no van song."""
        ma = ("import subprocess, sys, time; c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
              "print('SAN_SANG', c.pid, flush=True); time.sleep(30)")
        with mock.patch.object(m, "CHO_TAT", 0.5), self.mo(ma) as p:
            chau = psutil.Process(int(p.cho("SAN_SANG", 30)))
        chau.wait(10)
        self.assertFalse(chau.is_running())
        p.p.wait(10)  # may ban: Windows bao tien trinh tat tre vai mili giay
        self.assertIsNotNone(p.p.poll())

    def test_loi_khoi_dong_bao_ngay(self):
        with self.assertRaisesRegex(SystemExit, "Lỗi khi khởi động: thieu mo hinh"), self.mo("print('LOI thieu mo hinh')") as p:
            p.cho("SAN_SANG", 30)
        with self.assertRaisesRegex(SystemExit, "con đã thoát, chưa in SAN_SANG(?s:.*)hong roi"), self.mo("raise SystemExit('hong roi')") as p:
            p.cho("SAN_SANG", 30)


class BocDoTest(goc.DichVuCase):
    """Dich vu giam sat that (mo hinh, camera gia) voi phan boc do."""
    box = goc.nguoi()

    def mo_hinh_cham(self, st):
        """Bo phat hien gia mat them 20 ms, tim mat 5 ms, nhan dang 10 ms."""
        mh = self.mo_hinh(st)
        lop, phat_hien = type(mh.phat_hien), mh.phat_hien.__class__.__call__

        class Cham(lop):
            def __call__(self, k):
                time.sleep(0.02)
                return phat_hien(self, k)
        mh.phat_hien = Cham(self.doc)
        detect, embed = mh.tim_mat.detect, mh.nhan_dang.embed
        mh.tim_mat.detect = lambda *a: (time.sleep(0.005), detect(*a))[1]
        mh.nhan_dang.embed = lambda *a: (time.sleep(0.01), embed(*a))[1]
        return mh

    def test_do_du_cac_buoc_va_ket_qua_khong_doi(self):
        do, truoc = m.DoKhung(), (goc.dv.khung_tu_camera, goc.dv.XuLySuKien, goc.dv.SoKhop)
        with do.gan():
            self.bat([(goc.A, self.box, ("ao",))], models_factory=lambda st: do.mo_hinh(self.mo_hinh_cham(st)))
            e = self.mot(lambda e: e.anh and e.worker_id)
            self.assertEqual((e.worker_id, e.danh_tinh, e.mon_thieu), (self.a, "da_xac_dinh", [goc.MU]))  # van nhan ten, tao su kien nhu thuong
            self.dv.stop()
        self.assertEqual((goc.dv.khung_tu_camera, goc.dv.XuLySuKien, goc.dv.SoKhop), truoc)  # ra khoi `with` thi tra lai
        self.assertGreater(len(do.khung), 5)
        self.assertEqual(do.co_khung, (goc.RONG, goc.CAO))
        for luc, yolo, quy_tac, tim_mat, nhan_dang, su_kien, tong in do.khung:
            self.assertGreaterEqual(yolo, 19)
            self.assertGreater(quy_tac, 0)
            self.assertGreater(su_kien, 0)
            self.assertLessEqual(yolo + quy_tac + tim_mat + nhan_dang + su_kien, tong + 0.05)  # tong do rieng, 0,05: lam tron
        self.assertGreaterEqual(max(k[3] for k in do.khung), 4)
        self.assertGreaterEqual(max(k[4] for k in do.khung), 9)
        self.assertEqual(min(k[4] for k in do.khung), 0)  # khong phai khung nao cung nhan dang: khong duoc cong don tu khung truoc
        self.assertEqual([k[0] for k in do.khung], sorted(k[0] for k in do.khung))

    def test_giam_sat_kem_xoa_tep_tam_ke_ca_khi_loi(self):
        """do_truc_tiep.py --kem-giam-sat: chi vao khoi `with` khi da co khung; loi ben trong thi dich vu dung, thu muc tam mat."""
        with tempfile.TemporaryDirectory() as t:
            tam = Path(t) / "runs/do_toc_do_giam_sat/tam_truc_tiep"

            def tao(tep, mk):
                self.assertTrue(tep.is_relative_to(tam))
                db = goc.Database("sqlite:///" + tep.as_posix())
                db.create_all()
                db.engine.dispose()
            self.doc.dat([(goc.A, self.box, ("ao",))])
            with mock.patch.multiple(m, ROOT=Path(t), BO_DAU=0, tao_csdl_tam=tao), mock.patch.object(goc.dv, "CameraReader", self.doc), \
                    mock.patch.object(goc.dv, "nap_mo_hinh", self.mo_hinh):
                with self.assertRaisesRegex(RuntimeError, "hong"), m.giam_sat_kem("gia.mp4", "0") as do:
                    self.assertTrue(do.khung and tam.exists())
                    self.assertEqual((self.doc.nguon, self.doc.dang_mo), ("gia.mp4", 1))
                    raise RuntimeError("hong")
                self.assertEqual((self.doc.dang_mo, tam.exists()), (0, False))
                with self.assertRaisesRegex(SystemExit, "trùng camera của cổng"), m.giam_sat_kem("0", "0"):
                    self.fail("khong duoc chay khi trung nguon voi cong")
                self.assertFalse(tam.exists())


class TepKetQuaTest(unittest.TestCase):
    KQ = {"bat_dau": "x", "lenh": "x", "nguon": "0", "khung_hinh": "1280x720", "xoay": 0, "chay_thu": False, "may": {}, "fps_nhan": 30, "fps_giay": 10, "luot": [],
          "so_luot_bo": 0, "cpu": {}, "thong_ke": dict.fromkeys(("thoi_gian_luot_ms", "so_khung", "rong_mat_px", "bao_ho_ms", "yunet_ms", "sface_ms"), {"n": 0})
          | {"tu_luc_thay_mat_ms": {"n": 3, "tb": 700, "nho_nhat": 600, "lon_nhat": 800, "trung_vi": 700.0}}}
    GS = {"nguon": "GIAM_SAT_SOURCE trong .env", "khung_hinh": "2304x1296", "giay": 60.0, "khung_giay": 4.5, "trung_vi": 4.4, "thap_nhat": 4.0,
          "khoang_trong": 0.6, "thieu_khung": 1.25, "so_khung_toi_thieu": 8, "cua_so_giay": 3.0}

    def viet(self, **them) -> list[str]:
        with tempfile.TemporaryDirectory() as t:
            do_truc_tiep.viet_bao_cao(Path(t) / "a.md", {**self.KQ, **them})
            return (Path(t) / "a.md").read_text(encoding="utf-8").splitlines()

    def test_do_truc_tiep_chi_them_dong_khi_co_kem_giam_sat(self):
        cu, moi = self.viet(), self.viet(giam_sat=self.GS)
        self.assertNotIn("iám sát", "\n".join(cu))
        them = [x for x in moi if x not in cu]
        self.assertEqual([x for x in moi if x in cu and x], [x for x in cu if x])
        self.assertEqual(len(them), 2)
        self.assertIn("4,50 khung/giây", them[0])
        self.assertIn("1,25% thời gian có ít hơn 8 khung trong 3 giây gần nhất", them[0])
        self.assertIn("dưới 1000 ms. Kết quả: ĐẠT (700 ms)", them[1])
        cham = {**self.KQ["thong_ke"], "tu_luc_thay_mat_ms": {**self.KQ["thong_ke"]["tu_luc_thay_mat_ms"], "trung_vi": 1000.0}}
        self.assertIn("KHÔNG ĐẠT (1000 ms)", "\n".join(self.viet(giam_sat=self.GS, thong_ke=cham)))

    def test_do_yolo_hai_lan_trong_ngay_khong_ghi_de(self):
        kq = {"ms": [80.0, 90.0], "nhan": 3.0, "ca_may": 50.0, "giay": 1.0, "luot_cong": [], "khung": "10x10"}
        with tempfile.TemporaryDirectory() as t:
            ra = Path(t) / "docs/bao_cao/ket_qua_goc"
            ra.mkdir(parents=True)
            gio = mock.Mock(**{"now.side_effect": [datetime(2026, 12, 30, 9, p) for p in (0, 5, 10, 15)]})  # moi lan chay goi now() hai lan
            with mock.patch.multiple(do_toc_do_yolo, ROOT=Path(t), do=lambda *a: kq, datetime=gio), mock.patch.object(do_truc_tiep, "thong_tin_may", dict), \
                    mock.patch.object(psutil, "cpu_percent", return_value=5.0), mock.patch.object(sys, "argv", ["x", "--video", "v.mp4"]), \
                    contextlib.redirect_stdout(io.StringIO()):
                do_toc_do_yolo.main()
                do_toc_do_yolo.main()
            self.assertEqual(sorted(p.name for p in ra.iterdir()), ["toc_do_yolo_20261230_090500.md", "toc_do_yolo_20261230_091500.md"])


if __name__ == "__main__":
    unittest.main()
