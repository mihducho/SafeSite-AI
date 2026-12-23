"""Moi truong chay Alembic cua SafeGate (quy uoc: migrations/README.md).

URL CSDL, theo thu tu uu tien:
  1. ket noi truyen san tu code: config.attributes["connection"] (app/phien_ban_csdl.py; CSDL SQLite trong bo nho cua
     test chi co 1 ket noi, phai dung chung);
  2. URL truyen tu code (config.attributes["url"], test migration tren tep SQLite tam / CSDL test) hoac `-x url=...`
     tren dong lenh;
  3. DATABASE_URL lay bang DUNG bo doc cau hinh cua ung dung (app/config.py load_app_config: .env, bien moi truong
     cung ten ghi de .env). Chay tren CSDL test: dat bien moi truong DATABASE_URL truoc khi goi alembic.
target_metadata = Base.metadata (app/models.py) de `alembic revision --autogenerate` so duoc voi models.
"""
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import models  # noqa: E402,F401  (dang ky cac bang voi Base.metadata)
from app.db import Base, make_engine  # noqa: E402

config = context.config
# Chi cau hinh log khi chay bang dong lenh (co alembic.ini); goi tu code thi giu nguyen log cua ung dung / test.
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def url_csdl() -> str:
    url = config.attributes.get("url") or context.get_x_argument(as_dictionary=True).get("url")
    if url:
        from app.config import normalize_database_url
        return normalize_database_url(url)
    from app.config import load_app_config
    return load_app_config().database_url


def _chay(connection) -> None:
    sqlite = connection.dialect.name == "sqlite"
    if sqlite:
        # batch_alter_table chep bang (CREATE moi, chep du lieu, DROP cu, doi ten): bang dang duoc bang khac tro toi (vd
        # users) se khong DROP duoc khi SQLite kiem tra khoa ngoai. Tat trong luc chay migration (lenh PRAGMA nay chi co
        # tac dung ngoai giao dich: chay truoc khi migration ghi gi); app/phien_ban_csdl.py bat lai sau khi xong.
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
    context.configure(connection=connection, target_metadata=target_metadata,
                      render_as_batch=sqlite)  # SQLite: sua bang bang batch_alter_table
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    """`alembic upgrade head --sql`: in lenh SQL, khong ket noi CSDL."""
    context.configure(url=url_csdl(), target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _chay(connection)
        return
    engine = make_engine(url_csdl())  # cung cach tao engine voi ung dung (SQLite: bat kiem tra khoa ngoai)
    try:
        with engine.connect() as connection:
            _chay(connection)
            connection.commit()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
