"""Nha thau, ho so an toan, suc khoe, hop dong (DA3, PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 1; DE_TAI_DO_AN.md muc 7).

Revision ID: 0004_ho_so_an_toan
Revises: 0003_phan_quyen
Create Date: 2026-12-23

- Bang moi: nha_thau, loai_chung_chi, chung_chi, kham_suc_khoe (du lieu suc khoe, nhay cam), hop_dong.
- teams them nha_thau_id (khoa ngoai nha_thau, fk_teams_nha_thau_id). CHUYEN DU LIEU: moi gia tri khac rong (bo khoang
  trang hai dau) cua cot chu contractor thanh MOT dong nha_thau loai "phu", gan lai cho cac to co gia tri do. GIU cot
  contractor (khong xoa, khong sua).
- workers them ngay_sinh (NULL duoc), nhom_huan_luyen (NOT NULL, mac dinh 4), kham_6_thang (NOT NULL, mac dinh 0):
  dong cu nhan gia tri mac dinh qua server_default.
- downgrade: xoa cac bang moi va cac cot moi (du lieu nha thau, chung chi, kham, hop dong MAT: sao luu truoc). Cot
  contractor van con nguyen nen to doi khong mat ten nha thau.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0004_ho_so_an_toan"
down_revision: Union[str, Sequence[str], None] = "0003_phan_quyen"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")


def _sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _chuyen_nha_thau() -> int:
    """contractor (chu) -> nha_thau + teams.nha_thau_id. Tra ve so nha thau da tao."""
    conn = op.get_bind()
    to_doi = conn.execute(sa.text("SELECT id, contractor FROM teams WHERE contractor IS NOT NULL")).all()
    theo_ten: dict[str, list[int]] = {}
    for team_id, ten in to_doi:
        ten = (ten or "").strip()
        if ten:
            theo_ten.setdefault(ten, []).append(team_id)
    for ten in sorted(theo_ten):
        conn.execute(sa.text("INSERT INTO nha_thau (ten, loai, dang_hoat_dong) VALUES (:ten, 'phu', :co)"),
                     {"ten": ten, "co": True})
        nt_id = conn.execute(sa.text("SELECT MAX(id) FROM nha_thau WHERE ten = :ten"), {"ten": ten}).scalar()
        for team_id in theo_ten[ten]:
            conn.execute(sa.text("UPDATE teams SET nha_thau_id = :nt WHERE id = :id"), {"nt": nt_id, "id": team_id})
    return len(theo_ten)


def upgrade() -> None:
    op.create_table(
        "nha_thau",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ten", sa.String(length=150), nullable=False),
        sa.Column("ma_so_thue", sa.String(length=20), nullable=True),
        sa.Column("loai", sa.String(length=10), nullable=False),
        sa.Column("nguoi_lien_he", sa.String(length=100), nullable=True),
        sa.Column("dien_thoai", sa.String(length=20), nullable=True),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.Column("dang_hoat_dong", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    if _sqlite():
        op.execute("ALTER TABLE teams ADD COLUMN nha_thau_id INTEGER "
                   "CONSTRAINT fk_teams_nha_thau_id REFERENCES nha_thau (id)")
    else:
        op.add_column("teams", sa.Column("nha_thau_id", sa.Integer(), nullable=True))
        op.create_foreign_key("fk_teams_nha_thau_id", "teams", "nha_thau", ["nha_thau_id"], ["id"])

    op.add_column("workers", sa.Column("ngay_sinh", sa.Date(), nullable=True))
    op.add_column("workers", sa.Column("nhom_huan_luyen", sa.Integer(), nullable=False, server_default=sa.text("4")))
    op.add_column("workers", sa.Column("kham_6_thang", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.create_table(
        "loai_chung_chi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ten", sa.String(length=200), nullable=False),
        sa.Column("ten_ngan", sa.String(length=60), nullable=True),
        sa.Column("nhom_ap_dung", sa.JSON(), nullable=False),
        sa.Column("thoi_han_thang", sa.Integer(), nullable=True),
        sa.Column("mo_ta", sa.Text(), nullable=True),
        sa.Column("dang_dung", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "chung_chi",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("loai_id", sa.Integer(), nullable=False),
        sa.Column("so_hieu", sa.String(length=50), nullable=True),
        sa.Column("noi_cap", sa.String(length=150), nullable=True),
        sa.Column("ngay_cap", sa.Date(), nullable=False),
        sa.Column("ngay_het_han", sa.Date(), nullable=True),
        sa.Column("tep_scan", sa.String(length=255), nullable=True),
        sa.Column("trang_thai", sa.String(length=10), nullable=False),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_chung_chi_worker_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["loai_id"], ["loai_chung_chi.id"], name="fk_chung_chi_loai_id"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"], name="fk_chung_chi_nguoi_tao"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_chung_chi_worker_id", "chung_chi", ["worker_id"])
    op.create_table(
        "kham_suc_khoe",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("ngay_kham", sa.Date(), nullable=False),
        sa.Column("noi_kham", sa.String(length=150), nullable=True),
        sa.Column("ket_luan", sa.String(length=10), nullable=False),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.Column("tep_scan", sa.String(length=255), nullable=True),
        sa.Column("ngay_kham_tiep", sa.Date(), nullable=False),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_kham_suc_khoe_worker_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"], name="fk_kham_suc_khoe_nguoi_tao"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_kham_suc_khoe_worker_id", "kham_suc_khoe", ["worker_id"])
    op.create_table(
        "hop_dong",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("so_hop_dong", sa.String(length=50), nullable=True),
        sa.Column("loai", sa.String(length=30), nullable=False),
        sa.Column("ngay_bat_dau", sa.Date(), nullable=False),
        sa.Column("ngay_ket_thuc", sa.Date(), nullable=True),
        sa.Column("tep_scan", sa.String(length=255), nullable=True),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_hop_dong_worker_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hop_dong_worker_id", "hop_dong", ["worker_id"])

    _chuyen_nha_thau()


def downgrade() -> None:
    # xoa bang thi xoa luon chi muc (MariaDB khong cho xoa rieng chi muc worker_id truoc: khoa ngoai dang dung)
    for bang in ("hop_dong", "kham_suc_khoe", "chung_chi"):
        op.drop_table(bang)
    op.drop_table("loai_chung_chi")
    if _sqlite():  # SQLite khong xoa duoc cot co khoa ngoai: chep lai bang
        with op.batch_alter_table("workers", recreate="always") as batch:
            for cot in ("kham_6_thang", "nhom_huan_luyen", "ngay_sinh"):
                batch.drop_column(cot)
        with op.batch_alter_table("teams", recreate="always") as batch:
            batch.drop_column("nha_thau_id")
    else:
        for cot in ("kham_6_thang", "nhom_huan_luyen", "ngay_sinh"):
            op.drop_column("workers", cot)
        op.drop_constraint("fk_teams_nha_thau_id", "teams", type_="foreignkey")
        op.drop_column("teams", "nha_thau_id")
    op.drop_table("nha_thau")
