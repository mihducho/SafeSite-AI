"""Nhan dien cong nhan tu vector khuon mat cua 1 luot (DE_TAI.md muc 6.2 "So khop"; DE_TAI_DO_AN.md muc 6.1, 7).

Mo hinh dang dung = face.recognizer (sface / auraface / w600k_r50) -> phien_ban (face_samples.model_version) va so chieu. CHI mau cung
phien_ban duoc dung; cong nhan DANG LAM, DA GHI NHAN DONG Y, co >= face.min_samples mau CUA MO HINH DANG DUNG moi duoc
so khop. Nguong lay tu face.nguong.<mo hinh> (thieu khoi face.nguong: face.match_threshold / match_margin cu).

Hai cach so khop (face.match_backend), cung giao dien, cung ket qua (test K15):
  - bo_nho: doc mau vao bo nho dem {worker_id: (m, d)} roi goi src/face/match.py (ham thuan).
  - mariadb_vector (chi MariaDB): moi vector cua luot tim face.top_k_mau mau gan nhat bang VECTOR INDEX (app/services/
    kho_vector.py, xet face.ef_search ung vien chi muc) -> cong nhan du dieu kien co mau trong do la UNG VIEN; diem ung vien tinh lai chinh xac (chi muc
    HNSW chi tim gan dung) roi gom nhu score_workers (lon nhat theo mau, trung binh qua cac vector) va ket_luan (nguong,
    khoang cach). Nguoi O XA (khong co mau trong top_k cua vector nao) khong duoc tinh: diem nguoi thu hai co the thap
    hon bo_nho mot chut, nhung khi do khoang cach da lon hon nhieu so voi match_margin nen ket luan khong doi (K15).
    Khong phai MariaDB -> dung bo_nho, ghi canh bao 1 lan. Do 23/12/2026 (K15, 150 mau): bo_nho ~3 ms/luot,
    mariadb_vector 43-86 ms/luot (6 truy van moi luot) -> mac dinh bo_nho; mariadb_vector de danh cho kho mau lon.
Bo nho dem (mau, tap cong nhan du dieu kien) bi xoa (doc lai o lan sau) khi them/xoa mau hoac doi trang thai cong nhan
(dang_ky_mat.py, cong_nhan.py). Vong lap cong (thread nen) va API (thread khac) cung dung -> co khoa (Lock).
"""
import logging
import threading

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import DANG_LAM, FaceSample, Worker
from app.services import kho_vector
from src.face.match import MatchResult, ket_luan, match, score_workers
from src.face.recognizers.factory import mo_hinh_dang_dung, nguong_nhan_dang

log = logging.getLogger("uvicorn.error")
BO_NHO, MARIADB_VECTOR = "bo_nho", "mariadb_vector"


def embedding_to_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype="<f4").astype(np.float32)


def vector_to_embedding(vector: np.ndarray, dim: int = 128) -> bytes:
    v = np.asarray(vector, dtype="<f4").reshape(-1)
    if v.size != dim:
        raise ValueError(f"Vector khuon mat phai co {dim} so, nhan duoc {v.size}")
    return v.tobytes()


def _du_dieu_kien(model_version: str, min_samples: int):
    """Cau truy van worker_id: dang lam, da dong y, co >= min_samples mau cua model_version."""
    return (select(FaceSample.worker_id).join(Worker)
            .where(Worker.status == DANG_LAM, Worker.consent_at.is_not(None), FaceSample.model_version == model_version)
            .group_by(FaceSample.worker_id).having(func.count(FaceSample.id) >= min_samples))


def load_gallery(db: Session, min_samples: int, model_version: str = "sface_2021dec",
                 chi_du_dieu_kien: bool = True) -> dict[int, np.ndarray]:
    """{worker_id: (m, d)} mau cua model_version. chi_du_dieu_kien: chi cong nhan dang lam, da dong y, >= min_samples
    mau (so khop o cong); False: moi cong nhan co mau (kiem tra trung khi dang ky)."""
    q = select(FaceSample.worker_id, FaceSample.embedding).where(FaceSample.model_version == model_version)
    if chi_du_dieu_kien:
        q = q.where(FaceSample.worker_id.in_(_du_dieu_kien(model_version, min_samples)))
    gallery: dict[int, list[np.ndarray]] = {}
    for worker_id, blob in db.execute(q.order_by(FaceSample.id)).all():
        gallery.setdefault(worker_id, []).append(embedding_to_vector(blob))
    return {wid: np.stack(v) for wid, v in gallery.items()}


def mau_theo_ma(db: Session, gallery: dict[int, np.ndarray]) -> tuple[dict[str, np.ndarray], dict[str, int]]:
    """Doi khoa worker_id cua gallery sang ma cong nhan (CN008) cho giam sat. Tra ve ({ma: mau}, {ma: worker_id})."""
    ma = dict(db.execute(select(Worker.id, Worker.code).where(Worker.id.in_(list(gallery)))).all())
    return {ma[i]: v for i, v in sorted(gallery.items()) if i in ma}, {c: i for i, c in ma.items()}


class NhanDien:
    def __init__(self, face_cfg: dict):
        self.cfg = face_cfg
        self.ten, self.phien_ban, self.dim = mo_hinh_dang_dung(face_cfg)
        self.backend = face_cfg.get("match_backend", BO_NHO)
        self.top_k = int(face_cfg.get("top_k_mau", 50))
        self.ef_search = face_cfg.get("ef_search", 200)  # None: mac dinh MariaDB (bo sot nguoi gan nhat, K15)
        self._lock = threading.Lock()
        self._gallery: dict[int, np.ndarray] | None = None   # mau cua cong nhan du dieu kien (bo_nho)
        self._tat_ca: dict[int, np.ndarray] | None = None    # mau cua moi cong nhan co mau (tim_gan_nhat, bo_nho)
        self._du: set[int] | None = None                     # worker_id du dieu kien (mariadb_vector)
        self._dung_vector: bool | None = None                # da chon cach so khop chua

    @property
    def nguong(self) -> tuple[float, float]:
        return nguong_nhan_dang(self.cfg, self.ten)

    def xoa_bo_nho_dem(self) -> None:
        with self._lock:
            self._gallery = self._tat_ca = self._du = None

    def dung_mariadb_vector(self, db: Session) -> bool:
        """face.match_backend = mariadb_vector va CSDL la MariaDB. Goi luc khoi dong (app/main.py) de canh bao som."""
        if self._dung_vector is None:
            muon = self.backend == MARIADB_VECTOR
            self._dung_vector = muon and kho_vector.co_bang_vector(db)
            if muon and not self._dung_vector:
                log.warning("face.match_backend = mariadb_vector nhung CSDL khong phai MariaDB: so khop trong bo nho (bo_nho)")
        return self._dung_vector

    def gallery(self, db: Session) -> dict[int, np.ndarray]:
        with self._lock:
            if self._gallery is None:
                self._gallery = load_gallery(db, self.cfg["min_samples"], self.phien_ban)
            return self._gallery

    def _tap_du_dieu_kien(self, db: Session) -> set[int]:
        with self._lock:
            if self._du is None:
                self._du = set(db.scalars(_du_dieu_kien(self.phien_ban, self.cfg["min_samples"])).all())
            return self._du

    def _vectors(self, vectors) -> np.ndarray:
        return np.asarray(vectors, np.float32).reshape(-1, self.dim)

    def _diem_mariadb(self, db: Session, vecs: np.ndarray, chi_trong: set[int] | None) -> dict[int, float]:
        """Diem theo cong nhan qua bang mau_mat_vector, gom dung nhu score_workers (chi tren ung vien)."""
        ung_vien = set()
        for v in vecs:
            ung_vien |= {w for _, w, _ in kho_vector.tim_gan(db, v, self.phien_ban, self.top_k, self.ef_search)}
        if chi_trong is not None:
            ung_vien &= chi_trong
        if not ung_vien:
            return {}
        theo_vector = [kho_vector.diem_theo_nguoi(db, v, self.phien_ban, ung_vien) for v in vecs]
        return {w: float(np.mean([d[w] for d in theo_vector])) for w in ung_vien}

    def nhan_dien(self, db: Session, vectors) -> MatchResult:
        """MatchResult.ma = worker_id nhan ra (None = khong nhan ra); ma_gan_nhat, diem de xem lai."""
        vecs = self._vectors(vectors)
        threshold, margin = self.nguong
        if len(vecs) and self.dung_mariadb_vector(db):
            return ket_luan(self._diem_mariadb(db, vecs, self._tap_du_dieu_kien(db)), threshold, margin)
        return match(vecs, self.gallery(db), threshold, margin)

    def tim_gan_nhat(self, db: Session, vectors, chi_trong=None, so_nguoi: int = 5) -> list[tuple[int, float]]:
        """[(worker_id, diem)] giong nhat truoc, tren MOI cong nhan co mau cua mo hinh dang dung (khong xet so mau toi
        thieu, trang thai): kiem tra trung khi dang ky (muc E), giam sat (DA5, chi_trong = tap worker_id ung vien)."""
        vecs = self._vectors(vectors)
        if not len(vecs):
            return []
        chi_trong = None if chi_trong is None else {int(w) for w in chi_trong}
        if self.dung_mariadb_vector(db):
            diem = self._diem_mariadb(db, vecs, chi_trong)
        else:
            with self._lock:
                if self._tat_ca is None:
                    self._tat_ca = load_gallery(db, 0, self.phien_ban, chi_du_dieu_kien=False)
                tat_ca = self._tat_ca
            if chi_trong is not None:
                tat_ca = {w: m for w, m in tat_ca.items() if w in chi_trong}
            diem = score_workers(vecs, tat_ca)
        return sorted(diem.items(), key=lambda kv: kv[1], reverse=True)[:so_nguoi]
