"""Doi chieu nguoi trong data/anh_mau_mat/1, /2 (CSDL that, worker_id 1, 2) voi tung video: chi tinh trong bo nho, KHONG luu vector, KHONG xem anh.
Dung vector trong bang face_samples. In: nguon mau, ngay tao, va video nao giong mau nao."""
import sys
from collections import Counter
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, ".")
from sqlalchemy import create_engine, text
from app.config import load_app_config
from app.services.nhan_dien import embedding_to_vector
from src.config import load_settings
from src.face.face_detector import face_detector_from_settings
from src.face.face_embedder import face_embedder_from_settings
from src.face.match import l2_normalize
cfg = load_app_config()
with create_engine(cfg.database_url).connect() as c:
    rows = c.execute(text("select f.worker_id, w.code, f.source, f.quality, f.created_at, f.embedding from face_samples f join workers w on w.id=f.worker_id order by f.id")).all()
g = {}
for wid, code, src, q, t, b in rows:
    g.setdefault(wid, dict(code=code, v=[], src=Counter(), t=[], q=[]))
    g[wid]["v"].append(embedding_to_vector(b)); g[wid]["src"][src] += 1; g[wid]["t"].append(t); g[wid]["q"].append(q)
for wid, x in g.items():
    x["v"] = l2_normalize(np.stack(x["v"]))
    print(f"worker_id {wid} ({x['code']}): {len(x['v'])} mau, nguon {dict(x['src'])}, tao {min(x['t'])} -> {max(x['t'])} UTC, chat luong {min(x['q']):.2f}-{max(x['q']):.2f}")
ids = sorted(g)
print("cosine lon nhat giua mau 2 nguoi:", round(float((g[ids[0]]["v"] @ g[ids[1]]["v"].T).max()), 3))
S = load_settings()["face"]; fd, emb = face_detector_from_settings(S), face_embedder_from_settings(S)
ket = {}
for p in sorted(Path("data/raw/cong_gia_v1").glob("*.mp4")):
    cap = cv2.VideoCapture(str(p)); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)); d = []
    for i in np.linspace(0, max(n - 1, 0), 10).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, fr = cap.read()
        if not ok: continue
        for row in fd.detect(fr).rows:
            if row[2] >= 45:
                v = emb.embed(fr, row); d.append([float((v @ g[w]["v"].T).max()) for w in ids])
    cap.release()
    if d:
        a = np.array(d); ket[p.stem] = (a[:, 0].mean(), a[:, 1].mean(), a.max(0))
for k, (a, b, m) in ket.items():
    print(f"{k:24s} giong id{ids[0]}={a:.2f} giong id{ids[1]}={b:.2f} -> {'id' + str(ids[0]) if a > b else 'id' + str(ids[1])}")
