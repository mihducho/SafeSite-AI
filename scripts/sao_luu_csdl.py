"""Sao luu CSDL that (DATABASE_URL trong .env) ra backups/<ten CSDL>_<YYYYmmdd_HHMMSS>.sql (DE_TAI_DO_AN.md muc 11.5).

Bat buoc chay truoc moi lan `alembic upgrade` tren CSDL that. Goi mariadb-dump (hoac mysqldump neu chi co lenh do) voi
--single-transaction (anh chup nhat quan, khong khoa bang), --routines, --triggers. Khong co --databases: tep sao luu
khong chua CREATE DATABASE / USE, nen khoi phuc duoc vao CSDL ten khac (scripts/khoi_phuc_csdl.py).

Mat khau truyen qua bien moi truong MYSQL_PWD cua tien trinh con, khong nam tren dong lenh, khong in ra.
Tep sao luu co du lieu cong nhan va vector khuon mat (du lieu nhay cam): thu muc backups/ khong dua vao git.

Chay:
  .venv\\Scripts\\python.exe scripts\\sao_luu_csdl.py
  .venv\\Scripts\\python.exe scripts\\sao_luu_csdl.py --dump-exe "C:\\Program Files\\MariaDB 12.2\\bin\\mariadb-dump.exe"
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mariadb_cli import ROOT, chay, dem_dong, tham_so_ket_noi, tim_lenh, url_csdl_that  # noqa: E402


def lenh_sao_luu(exe: Path, url, tep_tam: Path) -> list:
    return [exe, *tham_so_ket_noi(url), "--single-transaction", "--routines", "--triggers",
            "--default-character-set=utf8mb4", f"--result-file={tep_tam}", url.database]


def main():
    ap = argparse.ArgumentParser(description="Sao luu CSDL that (DATABASE_URL) bang mariadb-dump.")
    ap.add_argument("--dump-exe", default=None, help="Duong dan mariadb-dump.exe / mysqldump.exe (mac dinh: tu tim).")
    ap.add_argument("--thu-muc", default=str(ROOT / "backups"), help="Thu muc ghi tep sao luu (mac dinh backups/).")
    args = ap.parse_args()

    url = url_csdl_that()
    exe = tim_lenh(["mariadb-dump", "mysqldump"], args.dump_exe)
    out_dir = Path(args.thu_muc)
    out_dir.mkdir(parents=True, exist_ok=True)
    tep = out_dir / f"{url.database}_{datetime.now():%Y%m%d_%H%M%S}.sql"
    tam = tep.with_name(tep.name + ".dang_ghi")  # ghi xong moi doi ten: khong bao gio de lai tep sao luu do dang
    print(f"Sao luu CSDL '{url.database}' ({url.host}:{url.port}) bang {exe}")
    t0 = time.perf_counter()
    try:
        chay(lenh_sao_luu(exe, url, tam), url)
        tam.replace(tep)
    finally:
        tam.unlink(missing_ok=True)
    so_dong = dem_dong(url, url.database)
    print(f"Xong: {tep} ({tep.stat().st_size / 1024:.1f} KB, {time.perf_counter() - t0:.1f} giay)")
    print(f"So bang: {len(so_dong)}; so dong ngay sau khi sao luu: " + ", ".join(f"{b} {n}" for b, n in so_dong.items()))
    print("Kiem tra ban sao luu:  .venv\\Scripts\\python.exe scripts\\khoi_phuc_csdl.py --tep "
          f"{tep.relative_to(ROOT) if tep.is_relative_to(ROOT) else tep} --csdl test_khoi_phuc")


if __name__ == "__main__":
    main()
