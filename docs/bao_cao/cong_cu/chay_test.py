"""Chay toan bo test (unittest discover -v) tren SQLite va MariaDB that (CSDL rieng test_safegate), luu nguyen dau ra.
Mat khau lay tu .env, khong in, thay bang *** trong file ket qua."""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import load_app_config  # noqa: E402

url = make_url(load_app_config().database_url)
TEST_DB = "test_safegate"
with create_engine(url.set(database=None)).connect() as c:
    c.execute(text(f"CREATE DATABASE IF NOT EXISTS {TEST_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
test_url = url.set(database=TEST_DB).render_as_string(hide_password=False)
base = {k: v for k, v in os.environ.items() if k != "TEST_DATABASE_URL"}
base["PYTHONIOENCODING"] = "utf-8"
for name, env in (("sqlite", base), ("mariadb", {**base, "TEST_DATABASE_URL": test_url})):
    t = time.strftime("%Y-%m-%d %H:%M:%S")
    r = subprocess.run([str(ROOT / ".venv/Scripts/python.exe"), "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout + r.stderr).replace(url.password or "\0", "***")
    (OUT / f"test_{name}.txt").write_text(f"# bat dau {t}, exit {r.returncode}\n" + out, encoding="utf-8")
    print(name, t, "exit", r.returncode, "|", " / ".join(out.strip().splitlines()[-3:]), flush=True)
