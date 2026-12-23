"""Bang mau_mat_vector tren MariaDB (DA1, DE_TAI_DO_AN.md muc 7; app/models.py TAO_BANG_VECTOR).

face_samples.embedding (BLOB) van la NGUON CHINH; bang nay chi la ban chep de tim mau gan nhat bang VECTOR INDEX.
  - ghi(db, mau, vector): them dong vector trong CUNG giao dich voi dong face_samples (goi sau flush, truoc commit).
    Khong phai MariaDB thi khong lam gi. Xoa mau: khoa ngoai ON DELETE CASCADE tu xoa dong vector.
  - tim_gan(db, vector, model_version, k): k mau gan nhat theo cosine, dung chi muc (ORDER BY ... LIMIT).
    Chi muc HNSW tim GAN DUNG (do 23/12/2026 tren test_safegate: phu 0,90-0,99 cua top 50 that) -> chi dung de chon
    ung vien; diem cua ung vien tinh lai CHINH XAC bang diem_theo_nguoi.
  - diem_theo_nguoi(db, vector, model_version, worker_ids): cosine lon nhat cua tung cong nhan (doc het mau cua ho).
Vector gui len CSDL o dang van ban '[...]' (VEC_FromText); khong ghi vao log.
"""
import numpy as np
from sqlalchemy import bindparam, text
from sqlalchemy.orm import Session

from app.models import BANG_VECTOR, DIM_VECTOR, FaceSample, la_mariadb


def co_bang_vector(db: Session) -> bool:
    return la_mariadb(db.connection())


def van_ban(vector) -> str:
    """Vector (d <= 512) -> '[...]' 512 so (them so 0): cosine voi vector khac cung mo hinh khong doi."""
    v = np.asarray(vector, np.float32).reshape(-1)
    if v.size > DIM_VECTOR:
        raise ValueError(f"Vector {v.size} chieu, bang {BANG_VECTOR} chi chua toi da {DIM_VECTOR}")
    v = np.concatenate([v, np.zeros(DIM_VECTOR - v.size, np.float32)])
    return "[" + ",".join(repr(float(x)) for x in v) + "]"


def ghi(db: Session, mau: FaceSample, vector) -> None:
    if not co_bang_vector(db):
        return
    db.execute(text(f"INSERT INTO {BANG_VECTOR} (sample_id, worker_id, model_version, vec) "
                    "VALUES (:s, :w, :m, VEC_FromText(:v))"),
               {"s": mau.id, "w": mau.worker_id, "m": mau.model_version, "v": van_ban(vector)})


def tim_gan(db: Session, vector, model_version: str, k: int) -> list[tuple[int, int, float]]:
    """[(sample_id, worker_id, cosine)] gan nhat truoc."""
    rows = db.execute(text(f"SELECT sample_id, worker_id, VEC_DISTANCE_COSINE(vec, VEC_FromText(:v)) AS d "
                           f"FROM {BANG_VECTOR} WHERE model_version = :m ORDER BY d LIMIT :k"),
                      {"v": van_ban(vector), "m": model_version, "k": int(k)}).all()
    return [(int(s), int(w), 1.0 - float(d)) for s, w, d in rows]


def diem_theo_nguoi(db: Session, vector, model_version: str, worker_ids) -> dict[int, float]:
    """{worker_id: cosine lon nhat voi cac mau cua nguoi do} (chinh xac, khong qua chi muc)."""
    ids = sorted({int(w) for w in worker_ids})
    if not ids:
        return {}
    q = text(f"SELECT worker_id, MIN(VEC_DISTANCE_COSINE(vec, VEC_FromText(:v))) AS d FROM {BANG_VECTOR} "
             "WHERE model_version = :m AND worker_id IN :ids GROUP BY worker_id").bindparams(
        bindparam("ids", expanding=True))
    return {int(w): 1.0 - float(d) for w, d in db.execute(q, {"v": van_ban(vector), "m": model_version, "ids": ids})}
