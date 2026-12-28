"""Giam sat phong lab (DA5; DE_TAI_DO_AN.md muc 6.7, 7).

Revision ID: 0005_giam_sat
Revises: 0004b_cap_phat_bao_ho
Create Date: 2026-12-29

- Bang moi camera_giam_sat (cot cau hinh NULL = theo .env / settings.yaml) va su_kien_vi_pham (khoa ngoai co ten co dinh; chi
  muc bat_dau_luc, worker_id, trang_thai; khoa duy nhat `khoa`; xoa cong nhan thi worker_id, nguoi_ai_doan ve NULL).
- Khong dung den bang cu, khong chuyen du lieu. Dong camera_giam_sat dau tien do ung dung tu tao khi bat giam sat.
- downgrade: xoa hai bang (su kien vi pham MAT: sao luu truoc). Tep trong data/giam_sat khong bi xoa.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0005_giam_sat"
down_revision: Union[str, Sequence[str], None] = "0004b_cap_phat_bao_ho"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")


def upgrade() -> None:
    op.create_table(
        "camera_giam_sat",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ten", sa.String(length=50), nullable=False),
        sa.Column("nguon", sa.String(length=500), nullable=True),
        sa.Column("xoay", sa.Integer(), nullable=True),
        sa.Column("vung", sa.JSON(), nullable=True),
        sa.Column("do_bat_buoc", sa.JSON(), nullable=True),
        sa.Column("bat", sa.Boolean(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "su_kien_vi_pham",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("khoa", sa.String(length=32), nullable=False),
        sa.Column("camera_id", sa.Integer(), nullable=False),
        sa.Column("loai", sa.String(length=20), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=True),
        sa.Column("danh_tinh", sa.String(length=15), nullable=False),
        sa.Column("diem", sa.Float(), nullable=True),
        sa.Column("nguoi_ai_doan", sa.Integer(), nullable=True),
        sa.Column("mon_thieu", sa.JSON(), nullable=False),
        sa.Column("bat_dau_luc", THOI_DIEM, nullable=False),
        sa.Column("ket_thuc_luc", THOI_DIEM, nullable=True),
        sa.Column("anh", sa.String(length=255), nullable=True),
        sa.Column("clip", sa.String(length=255), nullable=True),
        sa.Column("trang_thai", sa.String(length=20), nullable=False),
        sa.Column("nguoi_xac_minh", sa.Integer(), nullable=True),
        sa.Column("xac_minh_luc", THOI_DIEM, nullable=True),
        sa.Column("chi_tiet", sa.JSON(), nullable=False),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["camera_id"], ["camera_giam_sat.id"], name="fk_su_kien_vi_pham_camera_id"),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_su_kien_vi_pham_worker_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["nguoi_ai_doan"], ["workers.id"], name="fk_su_kien_vi_pham_nguoi_ai_doan", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["nguoi_xac_minh"], ["users.id"], name="fk_su_kien_vi_pham_nguoi_xac_minh"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("khoa", name="uq_su_kien_vi_pham_khoa"),
    )
    for cot in ("bat_dau_luc", "worker_id", "trang_thai"):
        op.create_index(f"ix_su_kien_vi_pham_{cot}", "su_kien_vi_pham", [cot])


def downgrade() -> None:
    op.drop_table("su_kien_vi_pham")  # xoa bang thi xoa luon chi muc
    op.drop_table("camera_giam_sat")
