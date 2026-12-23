"""Khoi tao danh muc chung chi ban dau (DA3, PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 1; DE_TAI_DO_AN.md muc 6.3).

Them 2 loai (neu chua co, so theo ten; chay lai KHONG nhan doi), can bo sua duoc tren web (Cai dat -> Danh muc chung chi):
  - "Huan luyen an toan, ve sinh lao dong nhom 3 (the an toan)": nhom [3], 24 thang;
  - "Huan luyen an toan, ve sinh lao dong nhom 4": nhom [4], 12 thang.
Can cu: ND 44/2016/ND-CP (sua boi ND 140/2018/ND-CP). Theo quy dinh hien hanh, can doi chieu van ban goc.
Noi dung: app/services/ho_so.py DANH_MUC_BAN_DAU. Moi loai them 1 dong nhat ky he thong (nguoi thao tac: trong).

CSDL lay tu DATABASE_URL (.env), phai o phien ban Alembic head (alembic upgrade head truoc, nho sao luu).
Luu y: cong nhan mac dinh nhom huan luyen 4 -> sau khi chay, cong nhan chua co chung chi nhom 4 thanh "chua du dieu
kien" (do). Che do mac dinh dieu_kien.che_do = canh_bao: van ghi cong, man hinh cong chi them dong nhac.

Chay:
  .venv\\Scripts\\python.exe scripts\\khoi_tao_danh_muc.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_app_config  # noqa: E402
from app.db import Database  # noqa: E402
from app.phien_ban_csdl import PhienBanCsdlError, kiem_tra_phien_ban  # noqa: E402
from app.services.ho_so import khoi_tao_danh_muc  # noqa: E402


def main():
    db = Database(load_app_config().database_url)
    try:
        kiem_tra_phien_ban(db)
    except PhienBanCsdlError as e:
        sys.exit(f"Loi: {e}")
    with db.session() as s:
        them, da_co = khoi_tao_danh_muc(s)
    print(f"Danh muc chung chi: them {them} loai, {da_co} loai da co tu truoc.")
    db.engine.dispose()


if __name__ == "__main__":
    main()
