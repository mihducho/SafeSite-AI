"""Xu ly vi pham (DA6; DE_TAI_DO_AN.md muc 6.8, 7): xac minh, ghi bang tay, bien ban, thong bao.

Revision ID: 0006_xu_ly_vi_pham
Revises: 0005_giam_sat
Create Date: 2026-12-31

- Mot migration cho ca DA6. Buoc 2 dung su_kien_vi_pham; bien_ban va thong_bao tao san, buoc 3 va 4 moi ghi vao.
- Bang moi bien_ban (so duy nhat, NULL khi con nhap; xoa cong nhan thi worker_id ve NULL) va thong_bao (xoa vi pham hoac bien ban thi
  xoa thong bao theo).
- su_kien_vi_pham: camera_id cho phep NULL (vi pham ghi bang tay khong co camera); them loai_ghi_tay, mo_ta, nguoi_ghi, ly_do_xac_minh,
  bien_ban_id. Cot loai co them gia tri ghi_tay (cot da co).
- users: telegram_chat_id doi ten thanh zalo_chat_id, gia tri giu nguyen. CSDL that khong co gia tri nao (theo prompt DA6).
- downgrade: TU CHOI, chua doi gi, khi con vi pham ghi bang tay (camera_id NULL khong hop voi cau truc cu) hoac con bien ban. Vi pham camera
  va ket qua xac minh giu nguyen; ly do xac minh va thong bao MAT: sao luu truoc.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0006_xu_ly_vi_pham"
down_revision: Union[str, Sequence[str], None] = "0005_giam_sat"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")


def upgrade() -> None:
    op.create_table(
        "bien_ban",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("so", sa.String(length=20), nullable=True),
        sa.Column("worker_id", sa.Integer(), nullable=True),
        sa.Column("vi_pham_luc", THOI_DIEM, nullable=False),
        sa.Column("lan_thu", sa.Integer(), nullable=True),
        sa.Column("muc_xu_ly", sa.String(length=20), nullable=True),
        sa.Column("noi_dung", sa.Text(), nullable=True),
        sa.Column("y_kien_nguoi_lao_dong", sa.Text(), nullable=True),
        sa.Column("nguoi_chung_kien", sa.String(length=200), nullable=True),
        sa.Column("trang_thai", sa.String(length=10), nullable=False),
        sa.Column("ly_do_huy", sa.Text(), nullable=True),
        sa.Column("nguoi_lap", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.Column("chot_luc", THOI_DIEM, nullable=True),
        sa.Column("ky_luc", THOI_DIEM, nullable=True),
        sa.Column("thong_tin", sa.JSON(), nullable=True),
        sa.Column("anh", sa.JSON(), nullable=False),
        sa.Column("pdf", sa.String(length=255), nullable=True),
        sa.Column("ban_ky", sa.String(length=255), nullable=True),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_bien_ban_worker_id", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["nguoi_lap"], ["users.id"], name="fk_bien_ban_nguoi_lap"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("so", name="uq_bien_ban_so"),
    )
    for cot in ("worker_id", "trang_thai"):
        op.create_index(f"ix_bien_ban_{cot}", "bien_ban", [cot])

    with op.batch_alter_table("su_kien_vi_pham") as batch:  # SQLite chep bang; MariaDB sua tai cho
        batch.alter_column("camera_id", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("loai_ghi_tay", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("mo_ta", sa.Text(), nullable=True))
        batch.add_column(sa.Column("nguoi_ghi", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("ly_do_xac_minh", sa.Text(), nullable=True))
        batch.add_column(sa.Column("bien_ban_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_su_kien_vi_pham_nguoi_ghi", "users", ["nguoi_ghi"], ["id"])
        batch.create_foreign_key("fk_su_kien_vi_pham_bien_ban_id", "bien_ban", ["bien_ban_id"], ["id"])

    op.create_table(
        "thong_bao",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("kenh", sa.String(length=5), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("chat_id", sa.String(length=50), nullable=True),
        sa.Column("loai", sa.String(length=30), nullable=False),
        sa.Column("tieu_de", sa.String(length=200), nullable=False),
        sa.Column("noi_dung", sa.Text(), nullable=True),
        sa.Column("duong_dan", sa.String(length=255), nullable=True),
        sa.Column("su_kien_id", sa.Integer(), nullable=True),
        sa.Column("bien_ban_id", sa.Integer(), nullable=True),
        sa.Column("trang_thai", sa.String(length=10), nullable=False),
        sa.Column("so_lan_thu", sa.Integer(), nullable=False),
        sa.Column("thu_lai_luc", THOI_DIEM, nullable=True),
        sa.Column("loi_cuoi", sa.Text(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.Column("xong_luc", THOI_DIEM, nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_thong_bao_user_id"),
        sa.ForeignKeyConstraint(["su_kien_id"], ["su_kien_vi_pham.id"], name="fk_thong_bao_su_kien_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["bien_ban_id"], ["bien_ban.id"], name="fk_thong_bao_bien_ban_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    for cot in ("user_id", "trang_thai"):
        op.create_index(f"ix_thong_bao_{cot}", "thong_bao", [cot])

    op.execute("ALTER TABLE users RENAME COLUMN telegram_chat_id TO zalo_chat_id")  # MariaDB >= 10.5, SQLite >= 3.25


def downgrade() -> None:
    conn = op.get_bind()  # kiem truoc moi lenh doi bang: MariaDB tu luu tung lenh, dung giua chung la CSDL nua cu nua moi
    ghi_tay = conn.execute(sa.text("SELECT COUNT(*) FROM su_kien_vi_pham WHERE loai = 'ghi_tay' OR camera_id IS NULL")).scalar()
    bien_ban = conn.execute(sa.text("SELECT COUNT(*) FROM bien_ban")).scalar()
    if ghi_tay or bien_ban:
        raise RuntimeError(f"Không hạ cấp được: CSDL đang có {ghi_tay} vi phạm ghi bằng tay và {bien_ban} biên bản, bản cũ không lưu được. "
                           "Chưa thay đổi gì. Muốn quay về bản cũ thì khôi phục bản sao lưu trước khi nâng cấp.")
    op.execute("ALTER TABLE users RENAME COLUMN zalo_chat_id TO telegram_chat_id")
    op.drop_table("thong_bao")
    with op.batch_alter_table("su_kien_vi_pham") as batch:
        for cot in ("bien_ban_id", "nguoi_ghi"):  # bo khoa ngoai truoc, neu khong MariaDB khong cho xoa cot
            batch.drop_constraint(f"fk_su_kien_vi_pham_{cot}", type_="foreignkey")
        for cot in ("bien_ban_id", "ly_do_xac_minh", "nguoi_ghi", "mo_ta", "loai_ghi_tay"):
            batch.drop_column(cot)
        batch.alter_column("camera_id", existing_type=sa.Integer(), nullable=False)
    op.drop_table("bien_ban")
