"""Danh gia nhan dien khuon mat A, B tren cong_gia_v1 bang scripts/evaluate_faces.py, khong sua script do.
Mau: vector trong bang face_samples cua CSDL that (worker_id 2 = A, worker_id 1 = B, chup tu camera 31/10/2026), doc vao bo nho,
KHONG ghi vector ra file (thay load_gallery cua script bang ham tra ve mau trong bo nho).
Chay: python danh_gia_ab.py AB | A | B   (A: chi dang ky A, video cua B la nguoi la; B: nguoc lai). FPS 6.5 = toi da 10 khung, gan voi cong that."""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from sqlalchemy import create_engine, text  # noqa: E402
import evaluate_faces as ef  # noqa: E402
from app.config import load_app_config  # noqa: E402
from app.services.nhan_dien import embedding_to_vector  # noqa: E402
WHO = {2: "A", 1: "B"}
chon = sys.argv[1]
with create_engine(load_app_config().database_url).connect() as c:
    rows = c.execute(text("select worker_id, embedding from face_samples where worker_id in (1, 2) order by id")).all()
g = {}
for wid, b in rows:
    g.setdefault(WHO[wid], []).append(embedding_to_vector(b))
gallery = {k: np.stack(v) for k, v in g.items() if k in chon}
print("mau:", {k: len(v) for k, v in gallery.items()}, flush=True)
ef.load_gallery = lambda _: gallery
sys.argv = ["evaluate_faces.py", "--videos", "data/raw/cong_gia_v1", "--answers", "data/annotations/cong_gia_v1.csv", "--gate", "cong_gia_v1",
            "--fps", "6.5", "--gallery", f"bang face_samples, dang ky {chon}, 14 mau chup tu camera 31-10"]
ef.main()
