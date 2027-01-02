"""Test DA6 buoc 5: may chu demo (docs/bao_cao/cong_cu/demo_server.py) khong dung thu muc that, khong mo camera, khong gui Zalo; seed_demo.py
--csdl-demo, --vi-pham-demo: chan CSDL that, chay lai khong tao trung, so lieu dung.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_du_lieu_demo.py"""
import contextlib
import copy
import importlib.util
import io
import re
import sys
import tempfile
import threading
import time
import unittest
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import FAST_HASH, PASSWORD, SETTINGS, TEST_DB, TZ, add_admin, app_config, make_db, vn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import AppConfig  # noqa: E402
from app.db import Base, Database, utcnow  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import BienBan, Gate, NhatKyHeThong, SuKienViPham, ThongBao, User, Worker  # noqa: E402
from app.phien_ban_csdl import tao_bang_moi  # noqa: E402
from scripts import seed_demo, vi_pham_demo  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader, parse_source  # noqa: E402
from src.giam_sat.minh_chung import ma_hoa  # noqa: E402

GOC = Path(__file__).resolve().parents[1]
MARIADB = "mysql+pymysql://safegate:m%40t%2Fkhau@127.0.0.1:3307/safegate?charset=utf8mb4"
URL_CAMERA = "rtsp://admin:matkhau@10.0.0.9:554/live"
THU_MUC_DEMO, VE_CLIP = seed_demo.THU_MUC_DEMO, vi_pham_demo.ve_clip  # gia tri that, truoc khi setUp thay


def nap_may_chu_demo():
    """Nap tep demo_server.py nhu mot module: chi import thi khong duoc chay may chu."""
    spec = importlib.util.spec_from_file_location("demo_server", GOC / "docs" / "bao_cao" / "cong_cu" / "demo_server.py")
    mod = importlib.util.module_from_spec(spec)
    with mock.patch("uvicorn.run", side_effect=AssertionError("import ma da chay may chu")):
        spec.loader.exec_module(mod)
    return mod


class DemoCase(unittest.TestCase):
    """self.that: cac thu muc dong vai du lieu that; self.demo: thay cho data/demo."""

    def setUp(self):
        tam = tempfile.TemporaryDirectory()
        self.addCleanup(tam.cleanup)
        self.goc = Path(tam.name)
        self.that, self.demo = self.goc / "that", self.goc / "demo"
        self.va(seed_demo, "THU_MUC_DEMO", self.demo)

    def va(self, cho, ten, moi):
        p = mock.patch.object(cho, ten, moi)
        p.start()
        self.addCleanup(p.stop)

    def cau_hinh_that(self, url: str) -> AppConfig:
        """Nhu cau hinh doc tu .env cua may that: Zalo, giam sat dang bat, nguon cong la webcam."""
        st = copy.deepcopy(SETTINGS)
        st["paths"].update({khoa: self.that / ten for khoa, ten in seed_demo.THU_MUC_CON.items()}, frontend_dist=self.goc / "dist")
        st["vi_pham"]["zalo"]["bat"] = st["giam_sat"]["bat"] = True
        return AppConfig(settings=st, database_url=url, secret_key="khoa-that", admin_password=PASSWORD, demo_password=PASSWORD, gate_source="0",
                         giam_sat_source=URL_CAMERA, giam_sat_enabled=True, zalo_bot_token="12345:token", zalo_chat_id=("chat1",), zalo_enabled=True)


class MayChuDemoTest(DemoCase):
    def setUp(self):
        super().setUp()
        self.mod = nap_may_chu_demo()
        self.va(self.mod, "load_app_config", lambda: self.cau_hinh_that(f"sqlite:///{(self.goc / 'safegate.db').as_posix()}"))

    def csdl(self, url: str) -> Database:
        db = Database(url)
        self.addCleanup(db.engine.dispose)
        tao_bang_moi(db)
        return db

    def mo(self, app):
        self.addCleanup(app.state.db.engine.dispose)
        return app

    def test_cau_hinh(self):
        cfg = self.mod.cau_hinh()
        self.assertEqual(Path(make_url(cfg.database_url).database), self.goc / "test_baocao_demo.db")
        self.assertEqual((cfg.zalo_enabled, cfg.zalo_bot_token, cfg.zalo_chat_id, cfg.giam_sat_enabled, cfg.giam_sat_source, cfg.gate_source, cfg.gate_enabled),
                         (False, None, (), False, None, None, True))
        self.assertNotEqual(cfg.secret_key, "khoa-that")
        self.assertEqual(self.mod.cau_hinh().secret_key, cfg.secret_key)  # khoi dong lai thi khong phai dang nhap lai
        # moi thu muc ma ung dung dung deu o trong thu muc demo; them thu muc moi vao app/ ma quen THU_MUC_CON thi dong nay bao loi
        dung = {x for tep in (GOC / "app").rglob("*.py") for x in re.findall(r"""\["paths"\](?:\.get\(|\[)["'](\w+)""", tep.read_text(encoding="utf-8"))}
        self.assertEqual(dung - {"frontend_dist"}, set(seed_demo.THU_MUC_CON))
        for khoa in seed_demo.THU_MUC_CON:
            self.assertEqual(cfg.settings["paths"][khoa].parent, self.demo, khoa)

    def test_thu_muc_demo_trong_gitignore(self):
        self.assertIn(f"{THU_MUC_DEMO.relative_to(GOC).as_posix()}/", (GOC / ".gitignore").read_text(encoding="utf-8").splitlines())

    def test_khoi_dong(self):
        """Khoi dong that: anh that qua han con nguyen, khong mo camera nao, khong co luong giam sat hay luong gui Zalo."""
        db = self.csdl(self.mod.cau_hinh().database_url)
        with db.session() as s:
            s.add(Gate(name="Cổng chính", camera_source="0", zone=[[0, 0], [1, 0], [1, 1]], rotate=0))
            add_admin(s)
        tep = Path("giam_sat/2026-01-05/080000_0123456789ab.jpg")  # dung kieu ten ma luc khoi dong se don
        for thu_muc in (self.that, self.demo):
            (thu_muc / tep).parent.mkdir(parents=True)
            (thu_muc / tep).write_bytes(b"x")
        truoc = {t.name for t in threading.enumerate()}
        with mock.patch("app.gate_service.load_gate_models", return_value=(None, None, None)), \
                mock.patch("cv2.VideoCapture", side_effect=AssertionError("mo camera that")):
            app = self.mo(self.mod.ung_dung())
            with TestClient(app):
                han = time.monotonic() + 10
                while "chỉ nhận tệp video" not in (app.state.gate.status()["loi"] or "") and time.monotonic() < han:
                    time.sleep(0.02)
                self.assertIn("máy chủ demo chỉ nhận tệp video, không mở camera", app.state.gate.status()["loi"])
                self.assertEqual(app.state.giam_sat.trang_thai()["trang_thai"], "tat")
                self.assertFalse({"zalo", "giam-sat", "giam-sat-csdl"} & ({t.name for t in threading.enumerate()} - truoc))
                self.assertFalse(app.state.bien_ban.zalo)
        self.assertTrue((self.that / tep).exists())
        self.assertFalse((self.demo / tep).exists())  # viec don co chay, nhung chi trong thu muc demo

    def test_nguon_hinh_cua_cong(self):
        for nguon in ("0", 1, "http://192.168.1.10:4747/video", URL_CAMERA):
            with self.subTest(nguon=nguon), self.assertRaises(CameraError) as cm:
                self.mod.chi_tep_video(nguon, SETTINGS["camera"])
            self.assertNotIn("matkhau", str(cm.exception))
        self.assertIsInstance(self.mod.chi_tep_video("a.mp4", SETTINGS["camera"]), CameraReader)

    def test_dang_nhap_demo_khong_thanh_dang_nhap_ung_dung_that(self):
        """Trinh duyet gui cung mot cookie toi moi cong cua 127.0.0.1."""
        that = self.cau_hinh_that(f"sqlite:///{(self.goc / 'safegate.db').as_posix()}")
        that.giam_sat_enabled = that.zalo_enabled = False
        for url in (that.database_url, self.mod.cau_hinh().database_url):
            with self.csdl(url).session() as s:
                add_admin(s)
        demo, ung_dung = TestClient(self.mo(self.mod.ung_dung())), TestClient(self.mo(create_app(that, start_gate=False)))
        dang_nhap = {"username": "admin", "password": PASSWORD}
        self.assertEqual(demo.post("/api/dang-nhap", json=dang_nhap).status_code, 200)
        self.assertEqual(demo.get("/api/toi").status_code, 200)
        cookie = {"safegate_session": demo.cookies["safegate_session"]}
        self.assertEqual(TestClient(ung_dung.app, cookies=cookie).get("/api/toi").status_code, 401)
        self.assertEqual(ung_dung.post("/api/dang-nhap", json=dang_nhap).status_code, 200)
        self.assertEqual(ung_dung.get("/api/toi").status_code, 200)


class DongLenhTest(DemoCase):
    """main() cua seed_demo.py."""

    def setUp(self):
        super().setUp()
        self.url = f"sqlite:///{(self.goc / 'safegate.db').as_posix()}"  # vai CSDL that: ten khong co test / demo
        self.va(seed_demo, "load_app_config", lambda: self.cau_hinh_that(self.url))
        self.va(seed_demo, "hash_password", lambda mk: FAST_HASH)
        for thu_muc in seed_demo.THU_MUC_CON.values():
            (self.that / thu_muc).mkdir(parents=True)
            (self.that / thu_muc / "a.jpg").write_bytes(b"x")

    def chay(self, *tham_so: str) -> str:
        cac_db = []

        def mo(url):
            cac_db.append(Database(url))
            return cac_db[-1]
        try:
            with mock.patch.object(sys, "argv", ["seed_demo.py", *tham_so]), mock.patch.object(seed_demo, "Database", mo), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                seed_demo.main()
        finally:
            for db in cac_db:
                db.engine.dispose()
        return out.getvalue()

    def dem(self, url: str) -> dict[str, int]:
        db = Database(url)
        try:
            with db.session() as s:
                return {t.name: s.scalar(select(func.count()).select_from(t)) for t in Base.metadata.sorted_tables}
        finally:
            db.engine.dispose()

    def nguon_cong(self, url: str) -> str:
        db = Database(url)
        try:
            with db.session() as s:
                return s.scalar(select(Gate.camera_source))
        finally:
            db.engine.dispose()

    def con_nguyen_thu_muc_that(self):
        self.assertEqual(sorted(p.name for p in self.that.rglob("*") if p.is_file()), ["a.jpg"] * 5)

    def test_vi_pham_demo_bi_chan_tren_csdl_that(self):
        db = Database(self.url)
        db.create_all()
        db.engine.dispose()
        truoc = self.dem(self.url)
        for them in ((), ("--reset", "--yes")):
            with self.subTest(them=them), mock.patch.object(seed_demo, "chuan_bi_csdl", side_effect=AssertionError("khong duoc chay tiep")), \
                    mock.patch.object(vi_pham_demo, "tao", side_effect=AssertionError("khong duoc tao")), self.assertRaises(SystemExit) as cm:
                self.chay("--vi-pham-demo", *them)
            self.assertRegex(str(cm.exception.code), "--reset bi chan: CSDL 'safegate.db'" if them else "--vi-pham-demo chi chay voi CSDL .*--csdl-demo")
        self.assertEqual(self.dem(self.url), truoc)
        self.assertFalse(self.demo.exists())
        self.con_nguyen_thu_muc_that()

    def test_ham_tao_cung_tu_chan(self):
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        db.create_all()
        with db.session() as s, self.assertRaises(seed_demo.ResetBiChanError):
            seed_demo.seed_vi_pham_demo(s, self.cau_hinh_that(self.url))

    def test_csdl_demo_khong_dung_csdl_va_thu_muc_that(self):
        self.va(vi_pham_demo, "ve_clip", lambda tep, *_: tep.write_bytes(b"clip"))
        demo = seed_demo.url_csdl_demo(self.url)
        out = self.chay("--csdl-demo", "--vi-pham-demo")
        self.assertIn("demo_server.py", out)
        self.assertNotIn(PASSWORD, out)
        self.assertFalse((self.goc / "safegate.db").exists())
        lan_1 = self.dem(demo)
        self.assertGreater(lan_1["su_kien_vi_pham"], 10)
        self.assertEqual(parse_source(self.nguon_cong(demo)).kind, "file")  # nguon "0" trong .env va settings.yaml thi khong lay
        self.assertIn("Da co, giu nguyen", self.chay("--csdl-demo", "--vi-pham-demo"))
        self.assertEqual(self.dem(demo), lan_1)
        # --reset xoa du nam thu muc demo, khong dung toi thu muc that
        for ten in seed_demo.THU_MUC_CON.values():
            (self.demo / ten).mkdir(exist_ok=True)
            (self.demo / ten / "cu.jpg").write_bytes(b"x")
        self.chay("--csdl-demo", "--reset", "--yes", "--vi-pham-demo")
        self.assertEqual([p for p in self.demo.rglob("cu.jpg")], [])
        self.assertEqual(self.dem(demo), lan_1)
        self.con_nguyen_thu_muc_that()

    def test_vi_pham_demo_tren_csdl_demo_khac(self):
        """Khong co --csdl-demo: dung CSDL trong .env (ten co chu demo), nhung tep van ghi vao thu muc demo, --reset cung chi xoa o do."""
        self.va(vi_pham_demo, "ve_clip", lambda tep, *_: tep.write_bytes(b"clip"))
        self.url = f"sqlite:///{(self.goc / 'thu_demo.db').as_posix()}"
        for them in ((), ("--reset", "--yes")):
            with self.subTest(them=them):
                self.assertIn("uvicorn app.main:app", self.chay("--vi-pham-demo", *them))
                self.assertGreater(self.dem(self.url)["su_kien_vi_pham"], 10)
                for ten in ("giam_sat", "bien_ban"):
                    self.assertTrue(any(p.is_file() for p in (self.demo / ten).rglob("*")), ten)
                self.con_nguyen_thu_muc_that()
        self.assertFalse((self.goc / f"{seed_demo.CSDL_DEMO}.db").exists())

    def test_url_csdl_demo(self):
        u, goc = make_url(seed_demo.url_csdl_demo(MARIADB)), make_url(MARIADB)
        self.assertEqual(u.database, seed_demo.CSDL_DEMO)
        self.assertEqual(u.set(database=goc.database), goc)  # cung may chu, tai khoan, mat khau, bang ma
        seed_demo.kiem_tra_cho_phep_reset(u)


class ViPhamDemoTest(DemoCase):
    def setUp(self):
        super().setUp()
        self.va(seed_demo, "hash_password", lambda mk: FAST_HASH)
        self.va(vi_pham_demo, "ve_clip", lambda tep, *_: tep.write_bytes(b"clip"))
        self.db = make_db()
        self.addCleanup(self.db.engine.dispose)
        self.cfg = self.cau_hinh_that(TEST_DB)
        seed_demo.cau_hinh_demo(self.cfg)
        with self.db.session() as s, contextlib.redirect_stdout(io.StringIO()):
            seed_demo.seed_teams(s)
            seed_demo.seed_tai_khoan_demo(s, self.cfg)
            for u in s.scalars(select(User)):
                u.zalo_chat_id = f"chat-{u.username}"
            s.commit()

    def tao(self, nay: datetime | None = None) -> bool:
        with self.db.session() as s:
            return vi_pham_demo.tao(s, self.cfg, nay or utcnow())

    def test_du_loai_du_trang_thai(self):
        nay = utcnow()
        self.assertTrue(self.tao(nay))
        with self.db.session() as s:
            ds = s.scalars(select(SuKienViPham)).all()
            gan = [e for e in ds if (nay.astimezone(TZ).date() - e.bat_dau_luc.astimezone(TZ).date()).days <= 6]
            self.assertEqual({e.loai for e in gan}, {"thieu_bao_ho", "nguoi_la", "ghi_tay", "chua_cham_cong"})
            self.assertEqual({e.trang_thai for e in gan if e.loai != "chua_cham_cong"}, {"cho_xac_minh", "dung", "bao_nham"})
            for e in ds:
                self.assertLessEqual(max(e.bat_dau_luc, e.ket_thuc_luc, e.tao_luc, e.xac_minh_luc or e.tao_luc), nay)
                for rel in (e.anh, e.clip):
                    self.assertTrue(rel is None or (self.demo / "giam_sat" / rel).is_file(), rel)
            an = s.scalar(select(Worker).where(Worker.code == "CN001"))
            bb = s.scalars(select(BienBan).where(BienBan.worker_id == an.id).order_by(BienBan.id)).all()
            self.assertEqual([(b.lan_thu, b.trang_thai, b.muc_xu_ly) for b in bb],
                             [(1, "da_ky", "nhac_nho"), (2, "cho_ky", "bao_to_truong"), (3, "cho_ky", "de_xuat_xu_ly")])
            so = Counter()
            for b in bb:
                nam = b.chot_luc.astimezone(TZ).year
                so[nam] += 1
                self.assertEqual(b.so, f"BB-{nam}-{so[nam]:04d}")
                for rel in filter(None, (b.pdf, b.ban_ky)):
                    self.assertEqual((self.demo / "bien_ban" / rel).read_bytes()[:5], b"%PDF-")
            nhap = s.scalars(select(BienBan).where(BienBan.trang_thai == "nhap")).all()
            self.assertEqual([b.worker.code for b in nhap], ["CN003"])
            self.assertGreater(s.scalar(select(func.count(NhatKyHeThong.id)).where(NhatKyHeThong.hanh_dong.like("bien_ban_%"))), 6)
        self.assertFalse(self.that.exists())

    def test_chuong_co_san_du_lieu_va_khong_co_tin_zalo(self):
        self.assertTrue(self.tao())
        with self.db.session() as s:
            dem = Counter(s.execute(select(User.username, ThongBao.trang_thai).join(User, ThongBao.user_id == User.id)).all())
            self.assertEqual(s.scalar(select(func.count(ThongBao.id)).where(ThongBao.kenh != "web")), 0)
            luc = s.scalars(select(ThongBao.tao_luc).order_by(ThongBao.id)).all()
        self.assertEqual(luc, sorted(luc))  # chuong xep theo id
        for ten in ("quantri", "giamsat"):
            self.assertGreater(dem[ten, "chua_doc"], 0)
            self.assertGreater(dem[ten, "da_doc"], 0)
        self.assertEqual((dem["totruong", "da_doc"], dem["totruong", "chua_doc"], dem["chihuy", "chua_doc"]), (1, 1, 1))
        self.assertFalse({"nhansu", "baove"} & {ten for ten, _ in dem})

    def test_chay_lai_khong_doi_gi(self):
        def chup():
            with self.db.session() as s:
                return [(e.id, e.trang_thai, e.ly_do_xac_minh) for e in s.scalars(select(SuKienViPham).order_by(SuKienViPham.id))], \
                    s.scalar(select(func.count(BienBan.id))), s.scalar(select(func.count(ThongBao.id)))
        self.assertTrue(self.tao())
        with self.db.session() as s:  # nguoi dung dang thu, vua bao nham mot vi pham
            s.scalars(select(SuKienViPham).where(SuKienViPham.trang_thai == "cho_xac_minh")).first().trang_thai = "bao_nham"
            s.commit()
        truoc = chup()
        self.assertFalse(self.tao(utcnow() + timedelta(days=3)))
        self.assertEqual(chup(), truoc)

    def test_bi_ngat_giua_chung_thi_bao_chay_lai_kem_reset(self):
        with mock.patch.object(vi_pham_demo._KichBan, "ky", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.tao()
        with self.db.session() as s, self.assertRaises(SystemExit) as cm:
            seed_demo.seed_vi_pham_demo(s, self.cfg)
        self.assertIn("--reset", str(cm.exception.code))

    def test_chay_ngay_sau_nua_dem(self):
        nay = vn(2, 0, 3, month=1, year=2027)
        self.assertTrue(self.tao(nay))
        with self.db.session() as s:
            ds = s.scalars(select(SuKienViPham)).all()
        self.assertTrue(all(e.bat_dau_luc <= nay and e.ket_thuc_luc <= nay for e in ds))
        self.assertGreaterEqual(sum(e.bat_dau_luc.astimezone(TZ).date() == nay.date() for e in ds), 4)

    def test_clip_phat_duoc(self):
        with mock.patch.object(vi_pham_demo, "ve_clip", VE_CLIP), self.db.session() as s:
            e = vi_pham_demo._KichBan(s, self.cfg, utcnow()).thay(1, utcnow() - timedelta(hours=1), "thieu_bao_ho", "CN001", ["hardhat"])
            self.assertNotEqual(ma_hoa(self.demo / "giam_sat" / e.clip), b"")


if __name__ == "__main__":
    unittest.main()
