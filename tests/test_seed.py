"""Test scripts/seed_demo.py: --reset (xoa sach CSDL + anh luot + anh mau mat roi tao lai), --ca (doi gio ca), tao du lieu
ban dau khong trung khi chay lai; --reset bi chan voi CSDL khong co chu test / demo trong ten (DA0).
CSDL va thu muc tam, khong dung du lieu that.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -v"""
import argparse
import copy
import contextlib
import io
import sys
import tempfile
import unittest
from datetime import time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import SETTINGS, add_admin, add_shift, add_worker, make_db  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app.db import Database  # noqa: E402
from app.models import Shift, Team, User, Worker  # noqa: E402
from scripts import seed_demo  # noqa: E402
from scripts.seed_demo import (ResetBiChanError, kiem_tra_cho_phep_reset, parse_shift_hours, reset_all,  # noqa: E402
                               seed_shift, seed_teams, ten_csdl)


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = copy.deepcopy(SETTINGS)
        for key in ("check_images", "face_samples"):
            self.settings["paths"][key] = Path(self.tmp.name) / key
            (self.settings["paths"][key] / "2026-10-29").mkdir(parents=True)
            (self.settings["paths"][key] / "2026-10-29" / "a.jpg").write_bytes(b"x")
        self.db = make_db()

    def tearDown(self):
        self.db.engine.dispose()
        self.tmp.cleanup()

    def test_reset_xoa_sach_csdl_va_anh_roi_tao_lai(self):
        with self.db.session() as s:
            add_admin(s)
            add_shift(s)
            add_worker(s, "CN001", "Nguyễn Văn An", face_index=0)
        with contextlib.redirect_stdout(io.StringIO()):
            reset_all(self.db, self.settings, ask=False)
        with self.db.session() as s:
            self.assertEqual(s.scalar(select(func.count(Worker.id))), 0)
        for key in ("check_images", "face_samples"):
            self.assertFalse(self.settings["paths"][key].exists())
        with self.db.session() as s, contextlib.redirect_stdout(io.StringIO()):
            seed_shift(s, self.settings)
            seed_teams(s)
            seed_teams(s)  # chay lai khong tao trung
            shift = s.scalar(select(Shift))
            self.assertEqual((shift.start_time, shift.end_time, shift.break_start, shift.name),
                             (time(7, 0), time(17, 0), time(11, 30), "Ca hành chính"))
            self.assertEqual(s.scalar(select(func.count(Team.id))), 2)

    def test_ca_doi_gio_bat_dau_ket_thuc(self):
        self.assertEqual(parse_shift_hours("13:00-17:30"), (time(13, 0), time(17, 30)))
        for bad in ("17:00-07:00", "7h-17h", "07:00"):
            with self.subTest(bad=bad), self.assertRaises(argparse.ArgumentTypeError):
                parse_shift_hours(bad)
        with self.db.session() as s, contextlib.redirect_stdout(io.StringIO()):
            seed_shift(s, self.settings)
            shift = seed_shift(s, self.settings, (time(13, 0), time(17, 30)))
            self.assertEqual((shift.start_time, shift.end_time), (time(13, 0), time(17, 30)))
            self.assertEqual(s.scalar(select(func.count(Shift.id))), 1)


class ChanResetTest(unittest.TestCase):
    """--reset chi chay voi CSDL co chu "test" hoac "demo" trong ten (DE_TAI_DO_AN.md muc 13, sau DA0, diem 12)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.settings = copy.deepcopy(SETTINGS)
        for key in ("check_images", "face_samples"):
            self.settings["paths"][key] = Path(self.tmp.name) / key
            (self.settings["paths"][key] / "a.jpg").parent.mkdir(parents=True)
            (self.settings["paths"][key] / "a.jpg").write_bytes(b"x")

    def tearDown(self):
        self.tmp.cleanup()

    def test_ten_csdl_cho_phep_va_bi_chan(self):
        tep = Path(self.tmp.name)
        cho_phep = ["sqlite://", "sqlite:///:memory:", "mysql+pymysql://u:p@127.0.0.1:3307/test_safegate",
                    "mysql+pymysql://u:p@127.0.0.1/safegate_demo", "mysql+pymysql://u:p@127.0.0.1/DEMO_2026",
                    "postgresql+psycopg://u:p@127.0.0.1/safegate_TEST", "sqlite:///" + (tep / "test_seed.db").as_posix()]
        bi_chan = ["mysql+pymysql://u:p@127.0.0.1:3307/safegate", "mysql+pymysql://u:p@127.0.0.1/SafeGate",
                   "sqlite:///data/safegate.db", "sqlite:///" + (tep / "test" / "safegate.db").as_posix(),
                   "postgresql+psycopg://u:p@127.0.0.1/"]
        for url in cho_phep:
            with self.subTest(url=url):
                kiem_tra_cho_phep_reset(url)
        for url in bi_chan:
            with self.subTest(url=url), self.assertRaises(ResetBiChanError) as cm:
                kiem_tra_cho_phep_reset(url)
            self.assertIn(f"CSDL '{ten_csdl(url)}'", str(cm.exception))
        self.assertIsNone(ten_csdl("sqlite://"))
        self.assertEqual(ten_csdl("sqlite:///" + (tep / "test" / "safegate.db").as_posix()), "safegate.db")  # chi xet ten tep

    def test_reset_bi_chan_khong_hoi_khong_xoa_gi(self):
        url = "sqlite:///" + (Path(self.tmp.name) / "safegate.db").as_posix()
        db = Database(url)
        try:
            db.create_all()
            with db.session() as s:
                add_admin(s)
                add_worker(s, "CN001", "Nguyễn Văn An", face_index=0)
            with mock.patch("builtins.input", side_effect=AssertionError("khong duoc hoi xac nhan")), \
                    contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(ResetBiChanError):
                reset_all(db, self.settings, ask=True)
            self.assertEqual(out.getvalue(), "")  # chan truoc khi in "SE XOA SACH"
            with db.session() as s:
                self.assertEqual(s.scalar(select(func.count(Worker.id))), 1)
                self.assertEqual(s.scalar(select(func.count(User.id))), 1)
            for key in ("check_images", "face_samples"):
                self.assertTrue((self.settings["paths"][key] / "a.jpg").exists())
        finally:
            db.engine.dispose()

    def test_dong_lenh_reset_tren_csdl_that_dung_lai_bao_loi(self):
        url = "sqlite:///" + (Path(self.tmp.name) / "safegate.db").as_posix()  # vai CSDL that: ten khong co test / demo
        cfg = SimpleNamespace(settings=self.settings, database_url=url)
        with mock.patch.object(seed_demo, "load_app_config", return_value=cfg), \
                mock.patch.object(sys, "argv", ["seed_demo.py", "--reset", "--yes"]), \
                mock.patch.object(seed_demo, "chuan_bi_csdl", side_effect=AssertionError("khong duoc chay tiep")), \
                contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as cm:
            seed_demo.main()
        self.assertIn("--reset bi chan: CSDL 'safegate.db'", str(cm.exception.code))
        for key in ("check_images", "face_samples"):
            self.assertTrue((self.settings["paths"][key] / "a.jpg").exists())


if __name__ == "__main__":
    unittest.main()
