"""Bang mau_mat_vector tren MariaDB (DA1, DE_TAI_DO_AN.md muc 7; app/models.py TAO_BANG_VECTOR).

face_samples.embedding (BLOB) van la NGUON CHINH; bang nay chi la ban chep de tim mau gan nhat bang VECTOR INDEX.
  - ghi(db, mau, vector): them dong vector trong CUNG giao dich voi dong face_samples (goi sau flush, truoc commit).
    Khong phai MariaDB thi khong lam gi. Xoa mau: khoa ngoai ON DELETE CASCADE tu xoa dong vector.
  - tim_gan(db, vector, model_version, k, ef_search): k mau gan nhat theo cosine, dung chi muc (ORDER BY ... LIMIT).
    Chi muc HNSW tim GAN DUNG -> chi dung de chon ung vien; diem cua ung vien tinh lai CHINH XAC bang diem_theo_nguoi.
    Moi truy van dat mhnsw_ef_search = max(ef_search, k) bang SET STATEMENT (chi anh huong cau do). Mac dinh MariaDB
    (ef 20, M 6) bo sot: do 27/12/2026 tren du lieu K15 (150 mau), sau lan tim dau tien chi muc chi tim duoc 0,55
    (SFace) / 0,96 (AuraFace) cua top 50 that -> K15 hong 5/30 lan (nguoi gan nhat cua nguoi la nam ngoai ung vien);
    ef 200: 0,999-1,00 (docs/VIEC_TREO.md muc 7).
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


def tim_gan(db: Session, vector, model_version: str, k: int,
            ef_search: int | None = None) -> list[tuple[int, int, float]]:
    """[(sample_id, worker_id, cosine)] gan nhat truoc. ef_search (face.ef_search): so ung vien chi muc xet; None = mac
    dinh cua MariaDB."""
    sql = (f"SELECT sample_id, worker_id, VEC_DISTANCE_COSINE(vec, VEC_FromText(:v)) AS d "
           f"FROM {BANG_VECTOR} WHERE model_version = :m ORDER BY d LIMIT :k")
    if ef_search:  # so nguyen da kiem o src/config.py; int() de chac chan khong ghep chuoi la vao SQL
        sql = f"SET STATEMENT mhnsw_ef_search={max(int(ef_search), int(k))} FOR " + sql
    rows = db.execute(text(sql), {"v": van_ban(vector), "m": model_version, "k": int(k)}).all()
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
