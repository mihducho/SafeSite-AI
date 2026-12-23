"""Moc goc: 11 bang dang co (app/models.py, CSDL that `safegate` ngay 22/12/2026).

Revision ID: 0001_moc_goc
Revises:
Create Date: 2026-12-22

Tao dung cau truc ma `Base.metadata.create_all` da tao (docs/bao_cao/02_CSDL.md muc 6, SHOW CREATE TABLE):
- khoa ngoai va UNIQUE mot cot KHONG dat ten (MariaDB tu dat: khoa ngoai `1`, `2`...; UNIQUE mang ten cot), chi
  `uq_attendance_worker_ngay_ca` co ten; chi muc `ix_<bang>_<cot>` cua cac cot index=True;
- JSON -> MariaDB: LONGTEXT utf8mb4_bin + CHECK (json_valid(...)); thoi diem -> MariaDB DATETIME(6);
- khong co gia tri mac dinh phia CSDL (mac dinh dat trong Python, app/models.py).
`shifts.ngay_nghi_tuan` dat CUOI bang nhu CSDL that (cot nay duoc them sau, 30/10); app/models.py khai bao truoc
`is_overnight` nhung thu tu cot khong anh huong code (luon doc / ghi theo ten cot).

CSDL that da co du lieu: KHONG chay upgrade ma `alembic stamp 0001_moc_goc` (sau khi sao luu).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0001_moc_goc"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (app/db.py), de migration khong doi theo code sau nay:
# MariaDB / MySQL DATETIME(6), PostgreSQL timestamptz, SQLite DATETIME.
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")

# Thu tu tao (cha truoc con); xoa theo thu tu nguoc lai.
BANG = ["users", "teams", "workers", "face_samples", "gates", "ppe_checks", "shifts", "attendance",
        "attendance_segments", "phep", "nhat_ky_cham_cong"]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=200), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "teams",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("contractor", sa.String(length=100), nullable=True),
        sa.Column("leader_name", sa.String(length=100), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "workers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=20), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=20), nullable=True),
        sa.Column("trade", sa.String(length=50), nullable=True),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("consent_at", THOI_DIEM, nullable=True),
        sa.Column("consent_by", sa.Integer(), nullable=True),
        sa.Column("created_at", THOI_DIEM, nullable=False),
        sa.Column("ngay_vao_lam", sa.Date(), nullable=True),
        sa.Column("ngay_nghi_viec", sa.Date(), nullable=True),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"]),
        sa.ForeignKeyConstraint(["consent_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_table(
        "face_samples",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
        sa.Column("quality", sa.Float(), nullable=False),
        sa.Column("thumb_path", sa.String(length=255), nullable=False),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("created_at", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_face_samples_worker_id", "face_samples", ["worker_id"])
    op.create_table(
        "gates",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("camera_source", sa.String(length=500), nullable=False),
        sa.Column("zone", sa.JSON(), nullable=False),
        sa.Column("required_ppe", sa.JSON(), nullable=True),
        sa.Column("rotate", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ppe_checks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("gate_id", sa.Integer(), nullable=True),
        sa.Column("worker_id", sa.Integer(), nullable=True),
        sa.Column("checked_at", THOI_DIEM, nullable=False),
        sa.Column("face_status", sa.String(length=20), nullable=False),
        sa.Column("face_score", sa.Float(), nullable=True),
        sa.Column("result", sa.String(length=20), nullable=False),
        sa.Column("missing", sa.JSON(), nullable=False),
        sa.Column("presence_ratio", sa.JSON(), nullable=False),
        sa.Column("reason", sa.String(length=30), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("direction", sa.String(length=5), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("action_reason", sa.String(length=30), nullable=True),
        sa.Column("image_path", sa.String(length=255), nullable=True),
        sa.Column("review_status", sa.String(length=20), nullable=True),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["gate_id"], ["gates.id"]),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ppe_checks_checked_at", "ppe_checks", ["checked_at"])
    op.create_index("ix_ppe_checks_worker_id", "ppe_checks", ["worker_id"])
    op.create_table(
        "shifts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("break_start", sa.Time(), nullable=False),
        sa.Column("break_minutes", sa.Integer(), nullable=False),
        sa.Column("grace_minutes", sa.Integer(), nullable=False),
        sa.Column("early_checkin_minutes", sa.Integer(), nullable=False),
        sa.Column("phut_chong_trung", sa.Integer(), nullable=False),
        sa.Column("is_overnight", sa.Boolean(), nullable=False),
        sa.Column("is_overtime", sa.Boolean(), nullable=False),
        sa.Column("ngay_nghi_tuan", sa.String(length=60), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "attendance",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("shift_id", sa.Integer(), nullable=False),
        sa.Column("check_in", THOI_DIEM, nullable=True),
        sa.Column("check_out", THOI_DIEM, nullable=True),
        sa.Column("ppe_check_id", sa.Integer(), nullable=True),
        sa.Column("late_minutes", sa.Integer(), nullable=False),
        sa.Column("early_leave_minutes", sa.Integer(), nullable=False),
        sa.Column("worked_minutes", sa.Integer(), nullable=False),
        sa.Column("so_lan_ra_ngoai", sa.Integer(), nullable=False),
        sa.Column("phut_ra_ngoai", sa.Integer(), nullable=False),
        sa.Column("phut_cong_tac", sa.Integer(), nullable=False),
        sa.Column("da_xac_nhan_khong_phep", sa.Boolean(), nullable=False),
        sa.Column("ca_bat_dau", sa.Time(), nullable=True),
        sa.Column("ca_ket_thuc", sa.Time(), nullable=True),
        sa.Column("ca_nghi_tu", sa.Time(), nullable=True),
        sa.Column("ca_nghi_phut", sa.Integer(), nullable=True),
        sa.Column("ca_an_han", sa.Integer(), nullable=True),
        sa.Column("ca_vao_som", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("updated_by", sa.Integer(), nullable=True),
        sa.Column("updated_at", THOI_DIEM, nullable=True),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shift_id"], ["shifts.id"]),
        sa.ForeignKeyConstraint(["ppe_check_id"], ["ppe_checks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("worker_id", "work_date", "shift_id", name="uq_attendance_worker_ngay_ca"),
    )
    op.create_index("ix_attendance_worker_id", "attendance", ["worker_id"])
    op.create_index("ix_attendance_work_date", "attendance", ["work_date"])
    op.create_table(
        "attendance_segments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("attendance_id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("vao_at", THOI_DIEM, nullable=False),
        sa.Column("ra_at", THOI_DIEM, nullable=True),
        sa.Column("vao_check_id", sa.Integer(), nullable=True),
        sa.Column("ra_check_id", sa.Integer(), nullable=True),
        sa.Column("nguon_vao", sa.String(length=10), nullable=False),
        sa.Column("nguon_ra", sa.String(length=10), nullable=True),
        sa.Column("trang_thai", sa.String(length=15), nullable=False),
        sa.Column("ghi_chu", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["attendance_id"], ["attendance.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["vao_check_id"], ["ppe_checks.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["ra_check_id"], ["ppe_checks.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_attendance_segments_attendance_id", "attendance_segments", ["attendance_id"])
    op.create_index("ix_attendance_segments_worker_id", "attendance_segments", ["worker_id"])
    op.create_index("ix_attendance_segments_trang_thai", "attendance_segments", ["trang_thai"])
    op.create_table(
        "phep",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("ngay", sa.Date(), nullable=False),
        sa.Column("loai", sa.String(length=25), nullable=False),
        sa.Column("tu_gio", sa.Time(), nullable=True),
        sa.Column("den_gio", sa.Time(), nullable=True),
        sa.Column("tinh_cong", sa.Boolean(), nullable=False),
        sa.Column("ly_do", sa.Text(), nullable=False),
        sa.Column("trang_thai", sa.String(length=10), nullable=False),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("thoi_diem_tao", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_phep_ngay", "phep", ["ngay"])  # thu tu tao chi muc theo SHOW CREATE TABLE cua CSDL that
    op.create_index("ix_phep_worker_id", "phep", ["worker_id"])
    op.create_table(
        "nhat_ky_cham_cong",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("ngay", sa.Date(), nullable=False),
        sa.Column("attendance_id", sa.Integer(), nullable=True),
        sa.Column("segment_id", sa.Integer(), nullable=True),
        sa.Column("phep_id", sa.Integer(), nullable=True),
        sa.Column("hanh_dong", sa.String(length=25), nullable=False),
        sa.Column("gia_tri_cu", sa.String(length=200), nullable=True),
        sa.Column("gia_tri_moi", sa.String(length=200), nullable=True),
        sa.Column("ly_do", sa.Text(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("thoi_diem", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["attendance_id"], ["attendance.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["segment_id"], ["attendance_segments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["phep_id"], ["phep.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_nhat_ky_cham_cong_worker_id", "nhat_ky_cham_cong", ["worker_id"])
    op.create_index("ix_nhat_ky_cham_cong_attendance_id", "nhat_ky_cham_cong", ["attendance_id"])


def downgrade() -> None:
    # Chi xoa bang (chi muc di theo bang). MariaDB khong cho xoa rieng chi muc dang phuc vu khoa ngoai.
    for bang in reversed(BANG):
        op.drop_table(bang)
