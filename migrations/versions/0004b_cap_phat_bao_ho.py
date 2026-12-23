"""Cap phat do bao ho ca nhan (DA3 muc 5, PROMPT_DA3_HO_SO_DIEU_KIEN.md; DE_TAI_DO_AN.md muc 7).

Revision ID: 0004b_cap_phat_bao_ho
Revises: 0004_ho_so_an_toan
Create Date: 2026-12-23

- Bang moi cap_phat_bao_ho: cong nhan, mon (mu / ao_phan_quang / giay / gang_tay / day_dai_an_toan / khac), co, so
  luong, ngay cap, han thay (NULL duoc), da ky nhan, ghi chu, nguoi tao, luc tao. Khoa ngoai co ten co dinh
  (migrations/README.md), chi muc worker_id.
- Khong chuyen du lieu (bang moi, CSDL cu khong co thong tin cap phat).
- downgrade: xoa bang (du lieu cap phat MAT: sao luu truoc). MariaDB: xoa thang bang, khong xoa rieng chi muc
  worker_id truoc (loi 1553, xem 0004_ho_so_an_toan).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0004b_cap_phat_bao_ho"
down_revision: Union[str, Sequence[str], None] = "0004_ho_so_an_toan"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")


def upgrade() -> None:
    op.create_table(
        "cap_phat_bao_ho",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("mon", sa.String(length=20), nullable=False),
        sa.Column("co", sa.String(length=20), nullable=True),
        sa.Column("so_luong", sa.Integer(), nullable=False),
        sa.Column("ngay_cap", sa.Date(), nullable=False),
        sa.Column("han_thay", sa.Date(), nullable=True),
        sa.Column("da_ky_nhan", sa.Boolean(), nullable=False),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_cap_phat_bao_ho_worker_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"], name="fk_cap_phat_bao_ho_nguoi_tao"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_cap_phat_bao_ho_worker_id", "cap_phat_bao_ho", ["worker_id"])


def downgrade() -> None:
    op.drop_table("cap_phat_bao_ho")  # xoa bang thi xoa luon chi muc
