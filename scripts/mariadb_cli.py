"""Dung chung cho scripts/sao_luu_csdl.py va scripts/khoi_phuc_csdl.py (DE_TAI_DO_AN.md muc 11.5).

- Tim lenh cua MariaDB (mariadb-dump, mariadb...) tren Windows: tham so --dump-exe / --mariadb-exe neu co, roi PATH,
  roi thu muc cai dat (C:\\Program Files\\MariaDB *\\bin, ban moi nhat truoc).
- Tham so ket noi lay tu DATABASE_URL (bo doc cau hinh cua ung dung, app/config.py).
- Mat khau KHONG dua len dong lenh va KHONG in ra: truyen qua bien moi truong MYSQL_PWD cua rieng tien trinh con;
  moi dong loi in ra deu da thay mat khau bang ***.
"""
import glob
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from sqlalchemy.engine import URL, make_url

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

THU_MUC_CAI = [r"C:\Program Files\MariaDB *\bin", r"C:\Program Files (x86)\MariaDB *\bin",
               r"C:\Program Files\MySQL\MySQL Server *\bin"]


def in_duoc_tieng_viet(*luong) -> None:
    """Cho print chu tieng Viet co dau khi cua so lenh / ong dan khong dung UTF-8.

    Khi chuyen huong ra tep hoac qua ong dan (`| Select-Object`, cong cu khac), Python tren Windows ghi theo bang ma cua
    he thong (vd cp1252) va print "Bảng" bao UnicodeEncodeError. Doi luong do sang UTF-8 (ky tu khong ghi duoc thi
    thay bang dau ?, khong bao loi). Luong da la UTF-8 (cua so lenh Windows binh thuong) giu nguyen.
    Khong truyen luong nao: sys.stdout va sys.stderr."""
    for s in luong or (sys.stdout, sys.stderr):
        ma = (getattr(s, "encoding", None) or "").lower().replace("-", "").replace("_", "")
        if ma != "utf8" and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")


def _phien_ban(thu_muc: str) -> tuple:
    """'C:\\Program Files\\MariaDB 12.2\\bin' -> (12, 2): sap xep de lay ban moi nhat."""
    m = re.search(r"(\d+(?:\.\d+)*)", Path(thu_muc).parent.name)
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def tim_lenh(ten: list[str], chi_dinh: str | None = None) -> Path:
    """Duong dan lenh dau tien tim thay trong `ten` (vd ["mariadb-dump", "mysqldump"])."""
    if chi_dinh:
        p = Path(chi_dinh)
        if not p.is_file():
            sys.exit(f"Loi: khong co tep {p}")
        return p
    for t in ten:
        w = shutil.which(t)
        if w:
            return Path(w)
    for mau in THU_MUC_CAI:
        for d in sorted(glob.glob(mau), key=_phien_ban, reverse=True):
            for t in ten:
                p = Path(d) / f"{t}.exe"
                if p.is_file():
                    return p
    sys.exit(f"Loi: khong tim thay {' / '.join(ten)}. Cai MariaDB, hoac chi duong dan bang tham so --dump-exe / --mariadb-exe")


def url_csdl_that() -> URL:
    """DATABASE_URL cua ung dung (.env, bien moi truong cung ten ghi de). Chi nhan MariaDB / MySQL."""
    from app.config import load_app_config

    url = make_url(load_app_config().database_url)
    if not url.drivername.startswith(("mysql", "mariadb")):
        sys.exit(f"Loi: DATABASE_URL dang tro toi {url.get_backend_name()}; sao luu / khoi phuc chi ho tro MariaDB / MySQL")
    return url


def tham_so_ket_noi(url: URL) -> list[str]:
    """--host, --port, --user (khong co mat khau)."""
    return [f"--host={url.host or '127.0.0.1'}", f"--port={url.port or 3306}", "--protocol=TCP", f"--user={url.username}"]


def moi_truong(url: URL) -> dict:
    """Bien moi truong cho tien trinh con: MYSQL_PWD = mat khau (khong nam tren dong lenh, khong ghi ra dia)."""
    env = {k: v for k, v in os.environ.items() if k != "MYSQL_PWD"}
    if url.password:
        env["MYSQL_PWD"] = url.password
    return env


def an_mat_khau(text: str, url: URL) -> str:
    return text.replace(url.password, "***") if url.password else text


def chay(cmd: list, url: URL, **kw) -> subprocess.CompletedProcess:
    """Chay lenh MariaDB; loi thi in stderr (da an mat khau) roi thoat."""
    r = subprocess.run([str(c) for c in cmd], env=moi_truong(url), capture_output=True, **kw)
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace") if isinstance(r.stderr, bytes) else (r.stderr or "")
        sys.exit(f"Loi khi chay {Path(cmd[0]).name} (ma {r.returncode}): {an_mat_khau(err.strip(), url)}")
    return r


def dem_dong(url: URL, csdl: str) -> dict[str, int]:
    """So dong cua tung bang trong CSDL `csdl` (SELECT COUNT(*), chinh xac, chi doc)."""
    from sqlalchemy import create_engine, text

    eng = create_engine(url.set(database=csdl))
    try:
        with eng.connect() as c:
            bang = [r[0] for r in c.execute(text("SHOW FULL TABLES WHERE Table_type = 'BASE TABLE'"))]
            return {b: c.execute(text(f"SELECT COUNT(*) FROM `{b}`")).scalar() for b in sorted(bang)}
    finally:
        eng.dispose()
