"""Tao lai mau khuon mat cho mo hinh moi tu anh mat 112x112 da luu (PROMPT DA1 muc D.4).

Doi face.recognizer (vd sface -> auraface): mau cu (model_version khac) khong dung de so khop duoc nua. Ham nay doc
anh mat 112x112 cua moi mau cu, lay vector bang bo nhan dang moi va tao mau MOI (giu nguyen mau cu):
  - anh mau moi la BAN CHEP anh cu, ten <ten goc>__<phien_ban>.jpg (xoa mau nay khong lam mat anh cua mau kia);
  - mo hinh dich da co mau tu CUNG ANH GOC (ten anh bo phan "__<phien_ban>"; ke ca mau goc khong co duoi, vd mau SFace
    dang ky ban dau khi doi nguoc ve sface) -> bo qua: chay lai khong nhan doi;
  - nhieu mau cu cung 1 anh goc (vd anh da tao lai cho 2 mo hinh) -> chi tao 1 mau;
  - chep diem chat luong, diem chong gia mao, do net tu mau cu (thuoc ve anh, khong thuoc mo hinh);
  - ghi dong mau_mat_vector (MariaDB) trong cung giao dich, roi moi coi la xong.
Dung o scripts/tao_lai_vector.py (moi cong nhan, mo hinh chon tren dong lenh) va API "Tao lai tu anh mau" (1 cong
nhan, mo hinh dang dung).
"""
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FaceSample
from app.services import kho_vector
from app.services.nhan_dien import vector_to_embedding


@dataclass
class KetQuaTaoLai:
    tao: int = 0                                  # so mau moi da tao (--thu: se tao)
    da_co: int = 0                                # da tao tu truoc, bo qua
    loi: list[str] = field(default_factory=list)  # mau khong tao duoc (khong doc duoc anh...)


def anh_goc(thumb_path: str) -> str:
    """Khoa cua anh goc: <thu muc>/<ten anh truoc "__">. Mau goc va moi ban tao lai tu no co cung khoa."""
    p = Path(thumb_path)
    return (p.parent / p.stem.split("__")[0]).as_posix()


def ten_anh_moi(thumb_path: str, phien_ban: str) -> str:
    return f"{anh_goc(thumb_path)}__{phien_ban}.jpg"


def tao_lai(db: Session, recognizer, sample_dir: str | Path, *, worker_id: int | None = None,
            thu: bool = False) -> KetQuaTaoLai:
    """recognizer: bo nhan dang cua mo hinh dich (src/face/recognizers, co phien_ban, dim, embed)."""
    sample_dir, pb = Path(sample_dir), recognizer.phien_ban
    q = select(FaceSample).where(FaceSample.model_version != pb)
    if worker_id is not None:
        q = q.where(FaceSample.worker_id == worker_id)
    nguon = db.scalars(q.order_by(FaceSample.id)).all()
    co_san = {anh_goc(t) for t in db.scalars(select(FaceSample.thumb_path).where(FaceSample.model_version == pb))}
    kq = KetQuaTaoLai()
    for s in nguon:
        rel = ten_anh_moi(s.thumb_path, pb)
        if anh_goc(s.thumb_path) in co_san:
            kq.da_co += 1
            continue
        src = sample_dir / s.thumb_path
        anh = cv2.imdecode(np.fromfile(str(src), np.uint8), cv2.IMREAD_COLOR) if src.is_file() else None
        if anh is None or anh.shape[:2] != (112, 112):
            kq.loi.append(f"Mẫu số {s.id}: không đọc được ảnh mặt 112×112")
            continue
        co_san.add(anh_goc(s.thumb_path))
        if thu:
            kq.tao += 1
            continue
        v = np.asarray(recognizer.embed([anh]), np.float32).reshape(-1)
        dst = sample_dir / rel
        shutil.copyfile(src, dst)
        fs = FaceSample(worker_id=s.worker_id, embedding=vector_to_embedding(v, recognizer.dim), quality=s.quality,
                        thumb_path=rel, source=s.source, model_version=pb, dim=recognizer.dim,
                        spoof_score=s.spoof_score, do_net=s.do_net)
        db.add(fs)
        try:
            db.flush()
            kho_vector.ghi(db, fs, v)
            db.commit()
        except Exception:
            db.rollback()
            dst.unlink(missing_ok=True)
            raise
        kq.tao += 1
    return kq
