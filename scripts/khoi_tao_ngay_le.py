"""Them ngay le duong lich co dinh cua nam nay va nam sau (DA7 buoc 2, DE_TAI_DO_AN.md muc 6.5).

Danh sach: app/services/quan_ly_ca.py NGAY_LE_CO_DINH. Chay lai khong nhan doi: chi them ngay con thieu, ngay da co giu nguyen. Moi ngay them
1 dong nhat ky he thong (nguoi thao tac: trong). In them:
  - ngay le trung ngay nghi hang tuan cua ca he thong: nhac nghi bu vao ngay lam viec ke tiep;
  - cac ngay doi theo nam, phai nhap tay: Tet Am lich, Gio To Hung Vuong, ngay nghi thu hai cua Quoc khanh.

CSDL lay tu DATABASE_URL (.env), phai o phien ban Alembic head (sao luu va alembic upgrade head truoc).

Chay:
  .venv\\Scripts\\python.exe scripts\\khoi_tao_ngay_le.py
"""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.config import load_app_config  # noqa: E402
from app.db import Database, utcnow  # noqa: E402
from app.models import NgayLe  # noqa: E402
from app.phien_ban_csdl import PhienBanCsdlError, kiem_tra_phien_ban  # noqa: E402
from app.services.ca import ChamCongError, ca_mac_dinh, mui_gio, ngay_cong, ngay_nghi_tuan  # noqa: E402
from app.services.quan_ly_ca import khoi_tao_ngay_le, ngay_le_co_dinh, nghi_bu  # noqa: E402
from app.services.tinh_cong import nghi_tuan_tu_cau_hinh  # noqa: E402
from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402

TEN_THU = ("thứ Hai", "thứ Ba", "thứ Tư", "thứ Năm", "thứ Sáu", "thứ Bảy", "Chủ nhật")
NHAP_TAY = ("Tết Âm lịch", "Giỗ Tổ Hùng Vương (10/3 âm lịch)", "Ngày nghỉ thứ hai của Quốc khánh (liền trước hoặc liền sau ngày 02/09)")


def _ngay(d: date) -> str:
    return f"{d:%d/%m/%Y} ({TEN_THU[d.weekday()]})"


def them_va_bao_cao(s, att_cfg: dict, nam: int) -> list[str]:
    """Them ngay le cua nam va nam sau, tra ve cac dong de in."""
    nghi_tuan = nghi_tuan_tu_cau_hinh({"ngay_nghi_tuan": ngay_nghi_tuan(ca_mac_dinh(s), att_cfg)})
    co_dinh = {**ngay_le_co_dinh(nam), **ngay_le_co_dinh(nam + 1)}
    them = khoi_tao_ngay_le(s, (nam, nam + 1))
    dong = [f"Ngày lễ năm {nam} và {nam + 1}: thêm {len(them)} ngày, {len(co_dinh) - len(them)} ngày đã có từ trước.",
            *(f"  {_ngay(x.ngay)}: {x.ten}" for x in them)]
    ten = {x.ngay: x.ten for x in s.scalars(select(NgayLe))}
    bu = nghi_bu(co_dinh, nghi_tuan)
    if bu:
        dong += ["Ngày lễ trùng ngày nghỉ hằng tuần: nghỉ bù vào ngày làm việc kế tiếp, nhập tay ngày nghỉ bù:",
                 *(f"  {_ngay(d)} {co_dinh[d]}: nghỉ bù {_ngay(b)}" + (f", đã có trong danh sách ({ten[b]})" if b in ten else "")
                   for d, b in bu.items())]
    return [*dong, "Các ngày đổi theo năm, phải nhập tay theo thông báo hằng năm:", *(f"  - {x}" for x in NHAP_TAY)]


def main():
    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    in_duoc_tieng_viet()
    cfg = load_app_config()
    att_cfg, db = cfg.settings["attendance"], Database(cfg.database_url)
    try:
        kiem_tra_phien_ban(db)
        with db.session() as s:
            print("\n".join(them_va_bao_cao(s, att_cfg, ngay_cong(utcnow(), mui_gio(att_cfg)).year)))
    except (PhienBanCsdlError, ChamCongError) as e:
        sys.exit(f"Lỗi: {e}")
    finally:
        db.engine.dispose()


if __name__ == "__main__":
    main()
