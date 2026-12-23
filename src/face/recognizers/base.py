"""Giao dien chung cua bo nhan dang khuon mat (DE_TAI_DO_AN.md muc 4; PROMPT DA1 B.1).

Moi bo nhan dang nhan ANH MAT 112x112 DA CAN (BGR) va tra ve vector da chuan hoa L2, moi dong 1 anh. Buoc can chinh
dung chung cho moi bo: FaceEmbedder.align (alignCrop cua OpenCV, can theo 5 diem moc YuNet ve mau ArcFace 112x112),
lam 1 lan roi dua cung anh cho SFace hay AuraFace.

  ten        khoa cau hinh: face.recognizer, face.nguong.<ten>
  phien_ban  ghi vao face_samples.model_version (DA1 D): vector cua 2 phien ban khac nhau KHONG so voi nhau duoc
  dim        so chieu vector

Phan AI (src/) khong doc CSDL: chi tra vector; backend (app/services/nhan_dien.py) so khop.
"""
from abc import ABC, abstractmethod

import numpy as np

KICH_THUOC_CAN = (112, 112)  # anh mat da can (cao, rong)


def kiem_tra_anh_can(anh_can) -> list[np.ndarray]:
    """Danh sach anh mat da can: moi anh uint8 112x112x3. Sai -> ValueError (loi lap trinh, khong phai loi nguoi dung)."""
    out = list(anh_can)
    for i, a in enumerate(out):
        a = np.asarray(a)
        if a.shape != (*KICH_THUOC_CAN, 3) or a.dtype != np.uint8:
            raise ValueError(f"Anh mat da can thu {i} phai la uint8 112x112x3, nhan {a.dtype} {a.shape}")
    return out


class Recognizer(ABC):
    ten: str
    phien_ban: str
    dim: int

    @abstractmethod
    def embed(self, anh_can: list[np.ndarray]) -> np.ndarray:
        """(N, dim) float32, moi dong da chuan hoa L2. N = 0 -> mang (0, dim)."""

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.phien_ban}, {self.dim} chieu)"
