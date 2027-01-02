"""Nhieu ca, ca dem, ngay le, ngung viec, lich su to va dot lam viec (DA7 buoc 2; DE_TAI_DO_AN.md muc 6.5, 7).

Revision ID: 0007_ca_lam
Revises: 0006_xu_ly_vi_pham
Create Date: 2027-01-02

- attendance: rang buoc duy nhat doi tu (worker_id, work_date, shift_id) thanh (worker_id, work_date), mot nguoi mot ngay mot dong; them
  phut_lam_dem (0) va ca_nghi_tuan (dong cu chep tu shifts.ngay_nghi_tuan, NULL = lay cua ca hien tai).
  KIEM TRUOC: con cap (worker_id, work_date) trung thi dung lai, chua doi gi.
- shifts them dang_dung (ca cu: dang dung); teams them ca_mac_dinh_id (NULL = ca he thong).
- Bang moi phan_ca, ngay_le, ngay_ngung_viec, lich_su_to, dot_lam_viec: de trong. Hai bang lich su chi luu cac dot DA QUA; khong co dong
  nao nghia la dung cot hien tai cua workers.
- Lam attendance truoc: day la buoc duy nhat hong duoc vi du lieu, ma MariaDB tu luu tung lenh doi bang.
- downgrade: TU CHOI, chua doi gi, khi da co du lieu ma ban cu khong giu duoc (dong trong nam bang moi, ca mac dinh cua to, tu hai ca tro
  len, ca qua dem). phut_lam_dem va ca_nghi_tuan MAT: sao luu truoc.
- Cot phut_tang_ca de sang 0008.
"""
from datetime import date
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision: str = "0007_ca_lam"
down_revision: Union[str, Sequence[str], None] = "0006_xu_ly_vi_pham"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Ban chep co dinh cua kieu UTCDateTime (giong 0001_moc_goc)
THOI_DIEM = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), "mysql", "mariadb")

BANG_MOI = {"phan_ca": "ngày phân ca", "ngay_le": "ngày lễ", "ngay_ngung_viec": "ngày ngừng việc", "lich_su_to": "đợt ở tổ cũ",
            "dot_lam_viec": "đợt làm việc cũ"}


def _kiem_trung() -> None:
    """Mot nguoi co hai dong cong trong mot ngay: khong tu chon dong nao, de nguoi dung xu ly."""
    trung = op.get_bind().execute(sa.text(
        "SELECT w.code, a.work_date, COUNT(*) FROM attendance a JOIN workers w ON w.id = a.worker_id "
        "GROUP BY a.worker_id, w.code, a.work_date HAVING COUNT(*) > 1 ORDER BY a.work_date, w.code")).all()
    if trung:
        ds = ", ".join(f"{ma} ngày {date.fromisoformat(str(ngay)):%d/%m/%Y} ({n} dòng)" for ma, ngay, n in trung[:10])
        ds += ", ..." if len(trung) > 10 else ""
        raise RuntimeError(f"Không nâng cấp được: có {len(trung)} trường hợp một người có nhiều dòng công trong một ngày: {ds}. "
                           "Từ bản 0007_ca_lam mỗi người mỗi ngày chỉ có một dòng công. Chưa thay đổi gì. Gộp các dòng đó rồi chạy lại.")


def upgrade() -> None:
    if not op.get_context().as_sql:  # che do --sql chi in lenh, khong doc CSDL
        _kiem_trung()

    with op.batch_alter_table("attendance") as batch:  # SQLite chep bang; MariaDB sua tai cho
        batch.add_column(sa.Column("phut_lam_dem", sa.Integer(), nullable=False, server_default=sa.text("0")))
        batch.add_column(sa.Column("ca_nghi_tuan", sa.String(length=60), nullable=True))
        batch.create_unique_constraint("uq_attendance_worker_ngay", ["worker_id", "work_date"])
        batch.drop_constraint("uq_attendance_worker_ngay_ca", type_="unique")
    op.execute("UPDATE attendance SET ca_nghi_tuan = (SELECT ngay_nghi_tuan FROM shifts WHERE shifts.id = attendance.shift_id)")

    op.add_column("shifts", sa.Column("dang_dung", sa.Boolean(), nullable=False, server_default=sa.true()))
    with op.batch_alter_table("teams") as batch:
        batch.add_column(sa.Column("ca_mac_dinh_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_teams_ca_mac_dinh_id", "shifts", ["ca_mac_dinh_id"], ["id"])

    op.create_table(
        "phan_ca",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("ngay", sa.Date(), nullable=False),
        sa.Column("shift_id", sa.Integer(), nullable=False),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_phan_ca_worker_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["shift_id"], ["shifts.id"], name="fk_phan_ca_shift_id"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"], name="fk_phan_ca_nguoi_tao"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("worker_id", "ngay", name="uq_phan_ca_worker_ngay"),
    )
    op.create_index("ix_phan_ca_ngay", "phan_ca", ["ngay"])
    op.create_table(
        "ngay_le",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ngay", sa.Date(), nullable=False),
        sa.Column("ten", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ngay", name="uq_ngay_le_ngay"),
    )
    op.create_table(
        "ngay_ngung_viec",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ngay", sa.Date(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("ly_do", sa.String(length=200), nullable=False),
        sa.Column("nguoi_tao", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_ngay_ngung_viec_team_id"),
        sa.ForeignKeyConstraint(["nguoi_tao"], ["users.id"], name="fk_ngay_ngung_viec_nguoi_tao"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ngay_ngung_viec_ngay", "ngay_ngung_viec", ["ngay"])
    op.create_table(
        "lich_su_to",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("team_id", sa.Integer(), nullable=True),
        sa.Column("tu_ngay", sa.Date(), nullable=False),
        sa.Column("den_ngay", sa.Date(), nullable=False),
        sa.Column("nguoi_doi", sa.Integer(), nullable=True),
        sa.Column("tao_luc", THOI_DIEM, nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_lich_su_to_worker_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["team_id"], ["teams.id"], name="fk_lich_su_to_team_id"),
        sa.ForeignKeyConstraint(["nguoi_doi"], ["users.id"], name="fk_lich_su_to_nguoi_doi"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_lich_su_to_worker_id", "lich_su_to", ["worker_id"])
    op.create_table(
        "dot_lam_viec",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("worker_id", sa.Integer(), nullable=False),
        sa.Column("vao_lam", sa.Date(), nullable=False),
        sa.Column("nghi_viec", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], name="fk_dot_lam_viec_worker_id", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_dot_lam_viec_worker_id", "dot_lam_viec", ["worker_id"])


def downgrade() -> None:
    conn = op.get_bind()  # kiem truoc moi lenh doi bang, nhu 0006

    def dem(cau: str) -> int:
        return conn.execute(sa.text(cau)).scalar() or 0
    con = [f"{n} {ten}" for bang, ten in BANG_MOI.items() if (n := dem(f"SELECT COUNT(*) FROM {bang}"))]
    if n := dem("SELECT COUNT(*) FROM teams WHERE ca_mac_dinh_id IS NOT NULL"):
        con.append(f"{n} tổ có ca mặc định riêng")
    if (n := dem("SELECT COUNT(*) FROM shifts")) > 1:
        con.append(f"{n} ca làm (bản cũ chỉ dùng một ca)")
    if n := dem("SELECT COUNT(*) FROM shifts WHERE end_time <= start_time"):
        con.append(f"{n} ca qua đêm")
    if con:
        raise RuntimeError(f"Không hạ cấp được: CSDL đang có {', '.join(con)}, bản cũ không lưu được. Chưa thay đổi gì. "
                           "Muốn quay về bản cũ thì khôi phục bản sao lưu trước khi nâng cấp.")
    for bang in reversed(BANG_MOI):
        op.drop_table(bang)  # xoa bang thi xoa luon chi muc
    with op.batch_alter_table("teams") as batch:
        batch.drop_constraint("fk_teams_ca_mac_dinh_id", type_="foreignkey")  # truoc khi xoa cot, neu khong MariaDB khong cho
        batch.drop_column("ca_mac_dinh_id")
    with op.batch_alter_table("shifts") as batch:
        batch.drop_column("dang_dung")
    with op.batch_alter_table("attendance") as batch:
        batch.create_unique_constraint("uq_attendance_worker_ngay_ca", ["worker_id", "work_date", "shift_id"])
        batch.drop_constraint("uq_attendance_worker_ngay", type_="unique")
        batch.drop_column("ca_nghi_tuan")
        batch.drop_column("phut_lam_dem")
