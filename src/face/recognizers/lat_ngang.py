"""Lat ngang anh o cong (quyet dinh sau DA1 C.5): vector = chuan hoa L2(v(anh) + v(anh lat ngang)).

Chi lat anh CUA LUOT o cong (face.lat_ngang_cong, chi che do chi_khuon_mat); mau da dang ky giu nguyen vector cu nen
phien_ban (face_samples.model_version) KHONG doi. Kiem chung: scripts/kiem_tra_auraface.py (d' tren du lieu du an,
"lat mot phia") va scripts/danh_gia_lfw.py (LFW, cot "mot phia"). Ton them 1 lan nhan dang moi mat (chay chung 1 lo).
"""
import cv2
import numpy as np

from src.face.match import l2_normalize
from src.face.recognizers.base import Recognizer, kiem_tra_anh_can


class LatNgang(Recognizer):
    def __init__(self, goc: Recognizer):
        self.goc = goc
        self.ten, self.phien_ban, self.dim = goc.ten, goc.phien_ban, goc.dim

    def embed(self, anh_can: list[np.ndarray]) -> np.ndarray:
        anh = kiem_tra_anh_can(anh_can)
        if not anh:
            return np.zeros((0, self.dim), np.float32)
        v = self.goc.embed(anh + [cv2.flip(a, 1) for a in anh])
        return l2_normalize(v[:len(anh)] + v[len(anh):]).astype(np.float32)

    def __repr__(self) -> str:
        return f"LatNgang({self.goc!r})"
