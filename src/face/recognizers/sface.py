"""SFace (OpenCV Zoo, vector 128 chieu) qua giao dien chung: boc FaceEmbedder cu, vector GIONG HET cach cu (test K12).
Giu lam du phong va de so sanh voi AuraFace (DE_TAI_DO_AN.md muc 4)."""
import numpy as np

from src.face.face_embedder import FaceEmbedder
from src.face.recognizers.base import Recognizer, kiem_tra_anh_can


class SFaceRecognizer(Recognizer):
    ten, phien_ban, dim = "sface", "sface_2021dec", 128

    def __init__(self, embedder: FaceEmbedder):
        self.emb = embedder

    def embed(self, anh_can: list[np.ndarray]) -> np.ndarray:
        anh = kiem_tra_anh_can(anh_can)
        if not anh:
            return np.zeros((0, self.dim), np.float32)
        # embed_aligned da chuan hoa L2 (src/face/face_embedder.py): khong chuan hoa lai de giu dung tung bit
        return np.stack([self.emb.embed_aligned(a) for a in anh]).astype(np.float32)
