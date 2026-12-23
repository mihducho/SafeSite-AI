"""Test Alembic (DE_TAI_DO_AN.md muc 7, 11.5; migrations/README.md).

M1  upgrade head tren tep SQLite tam -> du bang va cot nhu Base.metadata (ten bang, ten cot, cot nao cho phep NULL);
    chi muc, khoa ngoai, rang buoc duy nhat giong het CSDL tao bang create_all.
M2  downgrade base roi upgrade head -> khong loi.
M3  CSDL thieu phien ban Alembic hoac khac head -> ung dung tu choi khoi dong voi cau tieng Viet
    "CSDL dang o phien ban X, can chay alembic upgrade head (nho sao luu truoc)".
M4  M1, M2 tren MariaDB khi co TEST_DATABASE_URL; them: SHOW CREATE TABLE sau upgrade head giong create_all
    (ten rang buoc, chi muc, kieu JSON cua MariaDB), bo qua thu tu dong va AUTO_INCREMENT.
M5  migrations/versions chi co 1 head (doc tu Alembic), head() tra dung ma do; ban nao cung co ham downgrade.

Khong ghi cung so bang hay ma phien ban moi nhat (DA2, 23/12/2026): bang / cot mong doi lay tu Base.metadata, ban moi
nhat lay tu Alembic. Them migration moi (DA3 tro di) khong phai sua test nay. Test kiem RIENG mot buoc (vd K19:
0001 -> 0002, Q15: 0002 -> 0003) thi ghi ro ma hai dau cua buoc do, khong dung "head".
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""
import contextlib
import copy
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import PASSWORD, SETTINGS, TEST_DB, fake_face_models, reset_db  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from alembic.script import ScriptDirectory  # noqa: E402
from sqlalchemy import inspect, text  # noqa: E402

from app.config import AppConfig  # noqa: E402
from app.db import Base, Database  # noqa: E402
from app.models import BANG_VECTOR  # noqa: E402
from app.main import create_app  # noqa: E402
from app.phien_ban_csdl import (BANG_PHIEN_BAN, PhienBanCsdlError, cau_hinh, danh_dau, ha_cap,  # noqa: E402
                                head, kiem_tra_phien_ban, nang_cap, phien_ban_hien_tai, tao_bang_moi,
                                xoa_bang_phien_ban)

CAU_TU_CHOI = "cần chạy alembic upgrade head (nhớ sao lưu trước)"


def bang_ung_dung(engine) -> set[str]:
    # DA1: bo bang chi co tren MariaDB (mau_mat_vector, khong nam trong Base.metadata); kiem rieng o K19
    return set(inspect(engine).get_table_names()) - {BANG_PHIEN_BAN, BANG_VECTOR}


def cot_cho_phep_null(engine) -> dict:
    """{bang: {cot: nullable}} doc tu CSDL."""
    insp = inspect(engine)
    return {t: {c["name"]: c["nullable"] for c in insp.get_columns(t)} for t in bang_ung_dung(engine)}


def cau_truc(engine) -> dict:
    """Chi muc, khoa ngoai (cot, bang dich, khi xoa), rang buoc duy nhat cua moi bang (khong phu thuoc thu tu)."""
    insp = inspect(engine)
    out = {}
    for t in bang_ung_dung(engine):
        out[t] = {
            "chi_muc": sorted((i["name"], tuple(i["column_names"]), bool(i["unique"])) for i in insp.get_indexes(t)),
            "khoa_ngoai": sorted((tuple(f["constrained_columns"]), f["referred_table"], tuple(f["referred_columns"]),
                                  (f.get("options") or {}).get("ondelete") or "") for f in insp.get_foreign_keys(t)),
            "duy_nhat": sorted(tuple(u["column_names"]) for u in insp.get_unique_constraints(t)),
        }
    return out


MONG_DOI = {t.name: {c.name: c.nullable for c in t.columns} for t in Base.metadata.sorted_tables}  # tu app/models.py


class MigrationMixin:
    """M1, M2 cho mot loai CSDL; lop con dat self.url va xoa sach CSDL truoc / sau moi test."""
    url: str

    def db_moi(self) -> Database:
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        return db

    def test_M1_upgrade_head_du_bang_va_cot_nhu_models(self):
        db = self.db_moi()
        nang_cap(db, "head")
        self.assertEqual(phien_ban_hien_tai(db.engine), head())
        self.assertIn("workers", MONG_DOI)  # Base.metadata da nap app.models (khong so sanh voi tap rong)
        self.assertEqual(bang_ung_dung(db.engine), set(MONG_DOI))
        self.assertEqual(cot_cho_phep_null(db.engine), MONG_DOI)  # ten cot + cot nao cho phep NULL
        kiem_tra_phien_ban(db)  # khong bao loi
        self.assertEqual(db.cot_con_thieu(), [])

    def test_M1_chi_muc_khoa_ngoai_duy_nhat_giong_create_all(self):
        db = self.db_moi()
        db.create_all()
        tu_models = cau_truc(db.engine)
        Base.metadata.drop_all(db.engine)
        nang_cap(db, "head")
        self.assertEqual(cau_truc(db.engine), tu_models)

    def test_M2_downgrade_base_roi_upgrade_head(self):
        db = self.db_moi()
        nang_cap(db, "head")
        ha_cap(db, "base")
        self.assertEqual(bang_ung_dung(db.engine), set())
        self.assertIsNone(phien_ban_hien_tai(db.engine))
        nang_cap(db, "head")
        self.assertEqual(cot_cho_phep_null(db.engine), MONG_DOI)
        self.assertEqual(phien_ban_hien_tai(db.engine), head())


class DanhSachMigrationTest(unittest.TestCase):
    """M5: doc truc tiep thu muc migrations/versions bang Alembic."""

    def setUp(self):
        self.script = ScriptDirectory.from_config(cau_hinh())

    def test_M5_chi_mot_head_va_head_doc_tu_alembic(self):
        heads = self.script.get_heads()
        self.assertEqual(len(heads), 1, f"migrations/versions co {len(heads)} nhanh: {heads} (can alembic merge)")
        self.assertEqual(head(), heads[0])

    def test_M5_ban_nao_cung_co_downgrade(self):
        for rev in self.script.walk_revisions():
            with self.subTest(ban=rev.revision):
                self.assertTrue(callable(getattr(rev.module, "downgrade", None)))
                self.assertTrue(callable(getattr(rev.module, "upgrade", None)))


class SQLiteMigrationTest(MigrationMixin, unittest.TestCase):
    """M1, M2 tren tep SQLite tam."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "migration.db").as_posix()


@unittest.skipIf(TEST_DB.startswith("sqlite"), "M4 chi chay khi TEST_DATABASE_URL tro toi MariaDB / MySQL / PostgreSQL")
class MariaDBMigrationTest(MigrationMixin, unittest.TestCase):
    """M4: M1, M2 tren CSDL test that (TEST_DATABASE_URL)."""

    def setUp(self):
        self.url = TEST_DB
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)

    def show_create(self, db) -> dict[str, set[str]]:
        """SHOW CREATE TABLE tung bang -> tap cac dong (bo AUTO_INCREMENT=n, dau phay cuoi dong, thu tu dong)."""
        out = {}
        with db.engine.connect() as c:
            for t in sorted(bang_ung_dung(db.engine)):
                sql = c.execute(text(f"SHOW CREATE TABLE `{t}`")).one()[1]
                sql = re.sub(r" AUTO_INCREMENT=\d+", "", sql)
                out[t] = {line.strip().rstrip(",") for line in sql.splitlines()}
        return out

    def test_M4_show_create_table_giong_create_all(self):
        db = self.db_moi()
        if db.kind not in ("mysql", "mariadb"):
            self.skipTest("SHOW CREATE TABLE chi co tren MariaDB / MySQL")
        db.create_all()
        tu_models = self.show_create(db)
        Base.metadata.drop_all(db.engine)
        nang_cap(db, "head")
        tu_migration = self.show_create(db)
        self.assertEqual(tu_migration, tu_models)
        # kieu JSON cua MariaDB va ten rang buoc nhu CSDL that (docs/bao_cao/02_CSDL.md muc 6)
        if db.kind == "mariadb":
            self.assertIn("`zone` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL CHECK (json_valid(`zone`))",
                          tu_migration["gates"])
        self.assertIn("UNIQUE KEY `uq_attendance_worker_ngay_ca` (`worker_id`,`work_date`,`shift_id`)",
                      tu_migration["attendance"])
        self.assertIn("CONSTRAINT `1` FOREIGN KEY (`worker_id`) REFERENCES `workers` (`id`) ON DELETE CASCADE",
                      tu_migration["face_samples"])


class KhoiDongTheoPhienBanTest(unittest.TestCase):
    """M3: CSDL (tep SQLite tam) khong o phien ban head -> ung dung khong khoi dong."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.url = "sqlite:///" + (self.tmp / "app.db").as_posix()
        self.db = Database(self.url)
        self.addCleanup(self.db.engine.dispose)

    def khoi_dong(self):
        s = copy.deepcopy(SETTINGS)
        for key in ("check_images", "face_samples", "frontend_dist"):
            s["paths"][key] = self.tmp / key
        cfg = AppConfig(settings=s, database_url=self.url, secret_key="khoa-test", admin_password=PASSWORD,
                        gate_enabled=False)
        app = create_app(cfg, start_gate=False, face_models=fake_face_models)
        try:
            with contextlib.redirect_stderr(io.StringIO()), TestClient(app) as client:
                return client.get("/api/cau-hinh-web").status_code
        finally:
            app.state.db.engine.dispose()  # Windows: dong tep SQLite truoc khi xoa thu muc tam

    def assert_tu_choi(self, phien_ban: str):
        with self.assertRaises(PhienBanCsdlError) as ctx:
            self.khoi_dong()
        self.assertIn(f"CSDL đang ở phiên bản {phien_ban}, {CAU_TU_CHOI}", str(ctx.exception))

    def test_M3_csdl_co_bang_nhung_thieu_phien_ban(self):
        self.db.create_all()  # nhu CSDL tao truoc khi dung Alembic
        self.assert_tu_choi("chưa có")

    def test_M3_csdl_trong_thieu_phien_ban(self):
        self.assert_tu_choi("chưa có")

    def test_M3_phien_ban_khac_head(self):
        tao_bang_moi(self.db)
        with self.db.engine.begin() as c:
            c.execute(text(f"UPDATE {BANG_PHIEN_BAN} SET version_num = '0000_cu'"))
        self.assert_tu_choi("0000_cu")

    def test_M3_csdl_o_head_thi_khoi_dong_binh_thuong(self):
        nang_cap(self.db, "head")
        self.assertIn(self.khoi_dong(), (200, 401))

    def test_M3_danh_dau_moc_goc_roi_khoi_dong(self):
        """CSDL tao bang create_all truoc 22/12, stamp 0001_moc_goc: khoi dong duoc chi khi head la 0001, con lai tu choi."""
        self.db.create_all()
        xoa_bang_phien_ban(self.db)
        danh_dau(self.db, "0001_moc_goc")
        if head() == "0001_moc_goc":
            self.assertIn(self.khoi_dong(), (200, 401))
        else:
            self.assert_tu_choi("0001_moc_goc")


if __name__ == "__main__":
    unittest.main()
