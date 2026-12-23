"""Phien ban cau truc CSDL bang Alembic (DE_TAI_DO_AN.md muc 7, 11.5; docs/LOGIC_CHAM_CONG.md lua chon C11).

- `kiem_tra_phien_ban(db)`: luc khoi dong, so phien ban Alembic cua CSDL (bang alembic_version) voi ban moi nhat (head)
  trong migrations/versions. Khac nhau (ke ca CSDL chua co phien ban) -> PhienBanCsdlError, ung dung KHONG khoi dong.
  CSDL SQLite trong bo nho (test) khong qua buoc nay: van create_all nhu cu (app/main.py).
- `nang_cap` / `ha_cap` / `danh_dau`: goi `alembic upgrade` / `downgrade` / `stamp` tu code (seed_demo.py --reset, test),
  dung chung ket noi cua `db` (CSDL SQLite trong bo nho chi co 1 ket noi).
- `tao_bang_moi(db)`: create_all roi danh dau head (CSDL test trong, nhanh hon chay tung migration).
"""
from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory

from src.config import ROOT

THU_MUC_MIGRATION = ROOT / "migrations"
BANG_PHIEN_BAN = "alembic_version"
CAU_NHAC = "cần chạy alembic upgrade head (nhớ sao lưu trước)"


class PhienBanCsdlError(RuntimeError):
    """CSDL khong o phien ban head: ung dung tu choi khoi dong."""


def cau_hinh(connection=None) -> Config:
    """Cau hinh Alembic dung tu code: khong doc alembic.ini (khong cau hinh lai log cua ung dung)."""
    cfg = Config()
    cfg.set_main_option("script_location", str(THU_MUC_MIGRATION))
    if connection is not None:
        cfg.attributes["connection"] = connection
    return cfg


def head() -> str:
    """Ma phien ban moi nhat trong migrations/versions (chi 1 nhanh)."""
    return ScriptDirectory.from_config(cau_hinh()).get_current_head()


def phien_ban_hien_tai(engine) -> str | None:
    """Phien ban Alembic cua CSDL; None neu chua co bang alembic_version (hoac bang rong)."""
    with engine.connect() as conn:
        heads = MigrationContext.configure(conn).get_current_heads()
    return ",".join(heads) if heads else None


def kiem_tra_phien_ban(db) -> str:
    """CSDL o dung phien ban head thi tra ve head; khac thi PhienBanCsdlError voi cau tieng Viet."""
    moi_nhat, hien_tai = head(), phien_ban_hien_tai(db.engine)
    if hien_tai == moi_nhat:
        return hien_tai
    cau = f"CSDL đang ở phiên bản {hien_tai or 'chưa có'}, {CAU_NHAC}."
    script = ScriptDirectory.from_config(cau_hinh())
    if hien_tai is None:
        from sqlalchemy import inspect
        if inspect(db.engine).get_table_names():
            cau += (" CSDL đã có bảng nhưng chưa có bảng alembic_version: nếu đây là CSDL tạo trước khi dùng Alembic thì"
                    " sao lưu (scripts\\sao_luu_csdl.py) rồi chạy alembic stamp 0001_moc_goc, sau đó alembic upgrade head.")
        else:
            cau += " CSDL trống: chạy alembic upgrade head hoặc scripts\\seed_demo.py để tạo bảng."
    else:
        la = [r for r in hien_tai.split(",") if not _co_trong_ma_nguon(script, r)]
        if la:
            cau += f" Phiên bản {', '.join(la)} không có trong migrations/versions (mã nguồn cũ hơn CSDL?), head = {moi_nhat}."
        else:
            cau += f" (head = {moi_nhat})."
    raise PhienBanCsdlError(cau)


def _co_trong_ma_nguon(script: ScriptDirectory, rev: str) -> bool:
    try:
        return script.get_revision(rev) is not None
    except Exception:  # noqa: BLE001 - ma phien ban la: Alembic bao loi rieng tuy truong hop
        return False


def _chay(db, ham, *args) -> None:
    with db.engine.begin() as conn:
        ham(cau_hinh(conn), *args)
    if db.engine.dialect.name == "sqlite":  # migrations/env.py tat kiem tra khoa ngoai trong luc chay: bat lai
        with db.engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def nang_cap(db, rev: str = "head") -> None:
    _chay(db, command.upgrade, rev)


def ha_cap(db, rev: str) -> None:
    _chay(db, command.downgrade, rev)


def danh_dau(db, rev: str = "head") -> None:
    """alembic stamp: ghi phien ban vao alembic_version, KHONG doi bang nao."""
    _chay(db, command.stamp, rev)


def xoa_bang_phien_ban(db) -> None:
    with db.engine.begin() as conn:
        conn.exec_driver_sql(f"DROP TABLE IF EXISTS {BANG_PHIEN_BAN}")


def tao_bang_moi(db) -> None:
    """CSDL trong: tao moi bang theo app/models.py roi danh dau head (cau truc giong het `alembic upgrade head`,
    tests/test_migrations.py M1, M4 kiem chung)."""
    db.create_all()
    danh_dau(db, "head")
