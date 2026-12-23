"""Dieu kien vao lam cua 1 cong nhan o 1 ngay (DE_TAI_DO_AN.md muc 6.3): mau xanh / vang / do + ly do tieng Viet.

DA1 chi dat DIEM NOI: cham_cong_tu_dong goi ham nay truoc khi ghi VAO. Tam thoi luon tra "xanh, khong ly do" nen hanh vi
khong doi. DA3 cai that (chung chi, kham suc khoe, hop dong). Khi mau = do va dieu_kien.che_do = chan -> khong ghi VAO,
ly do khong_du_dieu_kien; che_do = canh_bao (mac dinh) -> van ghi, man hinh them dong nhac (DA3).
"""
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from app.models import Worker

XANH, VANG, DO = "xanh", "vang", "do"
CANH_BAO, CHAN = "canh_bao", "chan"
KHONG_DU_DIEU_KIEN = "khong_du_dieu_kien"


@dataclass
class DieuKienVaoLam:
    mau: str = XANH
    ly_do: list[str] = field(default_factory=list)


def kiem_tra_dieu_kien_vao_lam(db: Session, worker: Worker, ngay: date) -> DieuKienVaoLam:
    """DA1: luon xanh. DA3 thay bang kiem tra chung chi, kham suc khoe, hop dong."""
    return DieuKienVaoLam()


def chan_vao(dk: DieuKienVaoLam, dk_cfg: dict | None) -> bool:
    """Co chan ghi VAO khong: chi khi mau do VA dieu_kien.che_do = chan."""
    return dk.mau == DO and (dk_cfg or {}).get("che_do") == CHAN
