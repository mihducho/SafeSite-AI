"""Phan quyen 6 vai tro, duyet phep, nhat ky he thong (DA2, PROMPT_DA2_PHAN_QUYEN.md muc 1; DE_TAI_DO_AN.md muc 7).

Revision ID: 0003_phan_quyen
Revises: 0002_mau_mat_v2
Create Date: 2026-12-23

- users them team_id (khoa ngoai teams, fk_users_team_id), telegram_chat_id, doi_mat_khau_luc, phai_doi_mat_khau
  (NOT NULL, mac dinh 0: tai khoan cu khong bi bat doi mat khau). Du lieu cu: role 'admin' -> 'quan_tri'.
- phep them nguoi_duyet (khoa ngoai users, fk_phep_nguoi_duyet), thoi_diem_duyet, ly_do_tu_choi. trang_thai co them
  gia tri cho_duyet / tu_choi (cot da co, String(10)); dong cu giu da_duyet / huy.
- Bang moi nhat_ky_he_thong (chi muc theo thoi_diem, doi_tuong).
- SQLite (chi dung cho test): them cot co khoa ngoai bang ALTER TABLE ... ADD COLUMN ... REFERENCES (SQLite khong
  them rang buoc vao bang da co); downgrade chep lai bang (batch_alter_table) - migrations/env.py tat kiem tra khoa
  ngoai cua SQLite trong luc chay migration (bang users dang duoc bang khac tro toi).
- downgrade: tu choi neu con tai khoan DANG HOAT DONG voi vai tro khac quan tri (ma nguon truoc DA2 khong phan quyen:
  cac tai khoan do se co toan quyen) -> khoa cac tai khoan do hoac khoi phuc ban sao luu truoc. Doi 'quan_tri' ->
  'admin', xoa bang nhat_ky_he_thong va cac cot moi. Phep cho_duyet / tu_choi giu nguyen (ma nguon cu chi tinh da_duyet).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0003_phan_quyen"
down_revision: Union[str, Sequence[str], None] = "0002_mau_mat_v2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")


def _sqlite() -> bool:
    return op.get_bind().dialect.name == "sqlite"


def _them_cot_khoa_ngoai(bang: str, cot: str, bang_dich: str, ten: str) -> None:
    if _sqlite():
        op.execute(f"ALTER TABLE {bang} ADD COLUMN {cot} INTEGER CONSTRAINT {ten} REFERENCES {bang_dich} (id)")
    else:
        op.add_column(bang, sa.Column(cot, sa.Integer(), nullable=True))
        op.create_foreign_key(ten, bang, bang_dich, [cot], ["id"])


def upgrade() -> None:
    _them_cot_khoa_ngoai("users", "team_id", "teams", "fk_users_team_id")
    op.add_column("users", sa.Column("telegram_chat_id", sa.String(length=50), nullable=True))
    op.add_column("users", sa.Column("doi_mat_khau_luc", THOI_DIEM, nullable=True))
    op.add_column("users", sa.Column("phai_doi_mat_khau", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE users SET role = 'quan_tri' WHERE role = 'admin'")

    _them_cot_khoa_ngoai("phep", "nguoi_duyet", "users", "fk_phep_nguoi_duyet")
    op.add_column("phep", sa.Column("thoi_diem_duyet", THOI_DIEM, nullable=True))
    op.add_column("phep", sa.Column("ly_do_tu_choi", sa.Text(), nullable=True))

    op.create_table(
        "nhat_ky_he_thong",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("hanh_dong", sa.String(length=40), nullable=False),
        sa.Column("doi_tuong", sa.String(length=40), nullable=False),
        sa.Column("doi_tuong_id", sa.Integer(), nullable=True),
        sa.Column("gia_tri_cu", sa.Text(), nullable=True),
        sa.Column("gia_tri_moi", sa.Text(), nullable=True),
        sa.Column("thoi_diem", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_nhat_ky_he_thong_doi_tuong", "nhat_ky_he_thong", ["doi_tuong"])
    op.create_index("ix_nhat_ky_he_thong_thoi_diem", "nhat_ky_he_thong", ["thoi_diem"])


def downgrade() -> None:
    conn = op.get_bind()
    khac = conn.execute(sa.text("SELECT COUNT(*) FROM users WHERE is_active = :co AND role NOT IN ('quan_tri', 'admin')"),
                        {"co": True}).scalar()
    if khac:
        raise RuntimeError(f"Không hạ cấp được: có {khac} tài khoản đang hoạt động với vai trò khác Quản trị. Mã nguồn "
                           "trước DA2 không phân quyền nên các tài khoản này sẽ có toàn quyền. Khoá các tài khoản đó "
                           "hoặc khôi phục bản sao lưu trước khi hạ cấp.")
    op.drop_index("ix_nhat_ky_he_thong_thoi_diem", table_name="nhat_ky_he_thong")
    op.drop_index("ix_nhat_ky_he_thong_doi_tuong", table_name="nhat_ky_he_thong")
    op.drop_table("nhat_ky_he_thong")
    op.execute("UPDATE users SET role = 'admin' WHERE role = 'quan_tri'")
    if _sqlite():  # SQLite khong xoa duoc cot co khoa ngoai: chep lai bang
        with op.batch_alter_table("phep", recreate="always") as batch:
            for cot in ("ly_do_tu_choi", "thoi_diem_duyet", "nguoi_duyet"):
                batch.drop_column(cot)
        with op.batch_alter_table("users", recreate="always") as batch:
            for cot in ("phai_doi_mat_khau", "doi_mat_khau_luc", "telegram_chat_id", "team_id"):
                batch.drop_column(cot)
        return
    op.drop_constraint("fk_phep_nguoi_duyet", "phep", type_="foreignkey")
    for cot in ("ly_do_tu_choi", "thoi_diem_duyet", "nguoi_duyet"):
        op.drop_column("phep", cot)
    op.drop_constraint("fk_users_team_id", "users", type_="foreignkey")
    for cot in ("phai_doi_mat_khau", "doi_mat_khau_luc", "telegram_chat_id", "team_id"):
        op.drop_column("users", cot)
