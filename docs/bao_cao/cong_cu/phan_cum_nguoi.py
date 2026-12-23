"""Phan cum nguoi trong bo video cong_gia_v1 bang vector SFace (chi trong bo nho, khong luu vector, khong xem anh)."""
import sys, json
from pathlib import Path
import cv2, numpy as np
sys.path.insert(0, ".")
from src.config import load_settings
from src.face.face_detector import face_detector_from_settings
from src.face.face_embedder import face_embedder_from_settings
S = load_settings(); F = S["face"]
fd, emb = face_detector_from_settings(F), face_embedder_from_settings(F)
V = Path("data/raw/cong_gia_v1")
faces = []  # (video, khung, rong, score, x, vector)
for p in sorted(V.glob("*.mp4")):
    cap = cv2.VideoCapture(str(p)); n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    for i in np.linspace(0, max(n - 1, 0), 12).astype(int):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(i)); ok, fr = cap.read()
        if not ok: continue
        r = fd.detect(fr)
        for row in r.rows:
            if row[2] >= 45:
                faces.append((p.stem, int(i), float(row[2]), float(row[14]), float(row[0]), emb.embed(fr, row)))
    cap.release()
print("so mat", len(faces))
vec = np.stack([f[5] for f in faces]); sim = vec @ vec.T
lab = list(range(len(faces)))
def find(a):
    while lab[a] != a: a = lab[a]
    return a
for i in range(len(faces)):
    for j in np.flatnonzero(sim[i] > 0.5):
        a, b = find(i), find(int(j))
        if a != b: lab[b] = a
cl = {}
for i in range(len(faces)): cl.setdefault(find(i), []).append(i)
big = sorted(cl.values(), key=len, reverse=True)
print("so cum", len(big), [len(c) for c in big[:12]])
ten = {}
for k, c in enumerate(big[:8]):
    vids = {}
    for i in c: vids[faces[i][0]] = vids.get(faces[i][0], 0) + 1
    w = [faces[i][2] for i in c]; s = [faces[i][3] for i in c]
    print(f"cum {k}: {len(c)} mat, video:", sorted(vids))
if len(big) > 1:
    m = [vec[c].mean(0) / np.linalg.norm(vec[c].mean(0)) for c in big[:8]]
    print("cosine giua cac cum:\n", np.round(np.array(m) @ np.array(m).T, 2))
