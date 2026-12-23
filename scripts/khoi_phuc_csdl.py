"""Khoi phuc 1 tep sao luu (scripts/sao_luu_csdl.py) vao 1 CSDL THU, roi so so dong tung bang (DE_TAI_DO_AN.md muc 11.5).

Chot an toan: chi khoi phuc vao CSDL co chu "test" hoac "khoi_phuc" trong ten; KHONG BAO GIO ghi de `safegate` hay
CSDL dang dung trong DATABASE_URL. CSDL dich bi XOA va tao lai (utf8mb4_unicode_ci) truoc khi nap tep.
Tai khoan va mat khau lay tu DATABASE_URL (.env); mat khau qua bien moi truong MYSQL_PWD, khong in ra.

Sau khi nap: dem so dong tung bang cua CSDL dich va cua CSDL goc (mac dinh CSDL trong DATABASE_URL, doi bang --so-voi),
in bang so sanh. Lech -> ma thoat 1. Tat ung dung web truoc khi so (cong dang chay se them luot vao CSDL goc).

Chay:
  .venv\\Scripts\\python.exe scripts\\khoi_phuc_csdl.py --tep backups\\safegate_20261222_180000.sql --csdl test_khoi_phuc
"""
import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.mariadb_cli import (chay, dem_dong, in_duoc_tieng_viet, tham_so_ket_noi, tim_lenh,  # noqa: E402
                                 url_csdl_that)

CSDL_CAM = {"safegate", "mysql", "information_schema", "performance_schema", "sys"}


def kiem_tra_ten_dich(ten: str, csdl_that: str | None) -> None:
    """Chi nhan ten CSDL thu: co chu test / khoi_phuc, khong phai CSDL that. Sai -> SystemExit (chua dung vao CSDL)."""
    if not re.fullmatch(r"[A-Za-z0-9_]+", ten):
        sys.exit(f"Loi: ten CSDL '{ten}' chi duoc gom chu khong dau, so, dau gach duoi")
    if ten.lower() in CSDL_CAM or (csdl_that and ten.lower() == csdl_that.lower()):
        sys.exit(f"Loi: KHONG khoi phuc de len CSDL '{ten}' (CSDL that / CSDL he thong)")
    if "test" not in ten.lower() and "khoi_phuc" not in ten.lower():
        sys.exit(f"Loi: chi khoi phuc vao CSDL co chu 'test' hoac 'khoi_phuc' trong ten (nhan duoc '{ten}')")


def bang_so_sanh(goc: dict[str, int], dich: dict[str, int], ten_goc: str, ten_dich: str) -> tuple[str, bool]:
    """Bang Markdown so so dong tung bang; tra ve (bang, khop het)."""
    dong = [f"| Bảng | {ten_goc} | {ten_dich} | Khớp |", "|---|---:|---:|---|"]
    khop_het = True
    for b in sorted(set(goc) | set(dich)):
        a, c = goc.get(b), dich.get(b)
        khop = a == c
        khop_het &= khop
        dong.append(f"| `{b}` | {'—' if a is None else a} | {'—' if c is None else c} | {'có' if khop else 'KHÔNG'} |")
    return "\n".join(dong), khop_het


def main():
    in_duoc_tieng_viet()  # bang so sanh co chu co dau: khong loi khi cua so lenh khong dung UTF-8
    ap = argparse.ArgumentParser(description="Khoi phuc tep sao luu vao CSDL thu (ten co 'test' / 'khoi_phuc').")
    ap.add_argument("--tep", required=True, help="Tep .sql do sao_luu_csdl.py tao.")
    ap.add_argument("--csdl", required=True, help="Ten CSDL dich, vd test_khoi_phuc.")
    ap.add_argument("--so-voi", default=None, help="CSDL goc de so so dong (mac dinh: CSDL trong DATABASE_URL).")
    ap.add_argument("--khong-so-sanh", action="store_true", help="Chi khoi phuc, khong so so dong.")
    ap.add_argument("--mariadb-exe", default=None, help="Duong dan mariadb.exe / mysql.exe (mac dinh: tu tim).")
    args = ap.parse_args()

    url = url_csdl_that()
    kiem_tra_ten_dich(args.csdl, url.database)
    tep = Path(args.tep)
    if not tep.is_file():
        sys.exit(f"Loi: khong co tep {tep}")
    exe = tim_lenh(["mariadb", "mysql"], args.mariadb_exe)

    from sqlalchemy import create_engine, text
    eng = create_engine(url.set(database=None))
    with eng.begin() as c:
        c.execute(text(f"DROP DATABASE IF EXISTS `{args.csdl}`"))
        c.execute(text(f"CREATE DATABASE `{args.csdl}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
    eng.dispose()
    print(f"Nap {tep} vao CSDL '{args.csdl}' (da xoa va tao lai) bang {exe}")
    t0 = time.perf_counter()
    with open(tep, "rb") as f:
        chay([exe, *tham_so_ket_noi(url), "--default-character-set=utf8mb4", args.csdl], url, stdin=f)
    print(f"Xong khoi phuc ({time.perf_counter() - t0:.1f} giay)")
    if args.khong_so_sanh:
        return
    goc = args.so_voi or url.database
    bang, khop = bang_so_sanh(dem_dong(url, goc), dem_dong(url, args.csdl), goc, args.csdl)
    print(bang)
    print("KET QUA: so dong moi bang KHOP" if khop else "KET QUA: CO BANG LECH SO DONG")
    sys.exit(0 if khop else 1)


if __name__ == "__main__":
    main()
