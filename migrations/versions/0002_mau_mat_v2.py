"""Mau khuon mat v2 (DA1, PROMPT_DA1_KHUON_MAT.md muc D.1; DE_TAI_DO_AN.md muc 7).

Revision ID: 0002_mau_mat_v2
Revises: 0001_moc_goc
Create Date: 2026-12-23

- face_samples them 4 cot: model_version (NOT NULL, mau cu = sface_2021dec), dim (NOT NULL, mau cu = 128),
  spoof_score, do_net (NULL duoc). Them cot cho phep NULL, dien gia tri cho dong cu, roi moi dat NOT NULL
  (migrations/README.md quy uoc 6).
- CHI tren MariaDB: bang mau_mat_vector (VECTOR(512) + VECTOR INDEX cosine), dien san vector cua cac mau dang co
  (SFace 128 chieu them so 0 cho du 512: cosine khong doi). SQLite, PostgreSQL: bo qua.
- downgrade: xoa bang vector, xoa 4 cot. Tu choi neu CSDL da co mau cua mo hinh khac SFace (ma nguon cu chi doc duoc
  vector 128 chieu): xoa cac mau do (hoac khoi phuc ban sao luu) truoc.
"""
import struct
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_mau_mat_v2"
down_revision: Union[str, Sequence[str], None] = "0001_moc_goc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SFACE = "sface_2021dec"
# Ban chep CO DINH cua app/models.py TAO_BANG_VECTOR (ngay 23/12/2026): migration khong doi theo code sau nay.
TAO_BANG_VECTOR = """CREATE TABLE mau_mat_vector (
  sample_id INT NOT NULL,
  worker_id INT NOT NULL,
  model_version VARCHAR(40) NOT NULL,
  vec VECTOR(512) NOT NULL,
  PRIMARY KEY (sample_id),
  KEY ix_mau_mat_vector_worker_id (worker_id),
  CONSTRAINT fk_mau_mat_vector_sample FOREIGN KEY (sample_id) REFERENCES face_samples (id) ON DELETE CASCADE,
  VECTOR INDEX (vec) DISTANCE=cosine
)"""


def _la_mariadb() -> bool:
    return bool(getattr(op.get_bind().dialect, "is_mariadb", False))


def _van_ban_vector(blob: bytes) -> str:
    """BLOB float32 little-endian (128 so) -> '[...]' 512 so cho VEC_FromText."""
    so = list(struct.unpack(f"<{len(blob) // 4}f", blob)) + [0.0] * (512 - len(blob) // 4)
    return "[" + ",".join(repr(x) for x in so) + "]"


def upgrade() -> None:
    with op.batch_alter_table("face_samples") as batch:
        batch.add_column(sa.Column("model_version", sa.String(length=40), nullable=True))
        batch.add_column(sa.Column("dim", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("spoof_score", sa.Float(), nullable=True))
        batch.add_column(sa.Column("do_net", sa.Float(), nullable=True))
    op.execute(f"UPDATE face_samples SET model_version = '{SFACE}', dim = 128")
    with op.batch_alter_table("face_samples") as batch:
        batch.alter_column("model_version", existing_type=sa.String(length=40), nullable=False)
        batch.alter_column("dim", existing_type=sa.Integer(), nullable=False)

    if _la_mariadb():
        conn = op.get_bind()
        conn.exec_driver_sql(TAO_BANG_VECTOR)
        rows = conn.execute(sa.text("SELECT id, worker_id, embedding FROM face_samples ORDER BY id")).all()
        for sample_id, worker_id, blob in rows:
            if len(blob) != 128 * 4:
                raise RuntimeError(f"face_samples.id={sample_id}: vector {len(blob) // 4} chieu, mong doi 128 (SFace)")
            conn.execute(sa.text("INSERT INTO mau_mat_vector (sample_id, worker_id, model_version, vec) "
                                 "VALUES (:s, :w, :m, VEC_FromText(:v))"),
                         {"s": sample_id, "w": worker_id, "m": SFACE, "v": _van_ban_vector(blob)})


def downgrade() -> None:
    conn = op.get_bind()
    khac = conn.execute(sa.text(f"SELECT COUNT(*) FROM face_samples WHERE model_version <> '{SFACE}'")).scalar()
    if khac:
        raise RuntimeError(f"Không hạ cấp được: có {khac} mẫu khuôn mặt của mô hình khác SFace (mã nguồn cũ chỉ đọc được "
                           "vector 128 chiều). Xoá các mẫu đó hoặc khôi phục bản sao lưu trước khi hạ cấp.")
    if _la_mariadb():
        conn.exec_driver_sql("DROP TABLE IF EXISTS mau_mat_vector")
    with op.batch_alter_table("face_samples") as batch:
        batch.drop_column("do_net")
        batch.drop_column("spoof_score")
        batch.drop_column("dim")
        batch.drop_column("model_version")
