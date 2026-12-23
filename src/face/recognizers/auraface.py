"""AuraFace v1 (fal/AuraFace-v1, tep glintr100.onnx: ResNet100 kieu ArcFace, vector 512 chieu, Apache-2.0).

Bo nhan dang TUY CHON (face.recognizer: auraface); mac dinh la SFace (quyet dinh sau DA1 C.5, DE_TAI_DO_AN.md muc 13).
Neu chon thi dung face.engine: openvino (nhanh hon ONNX Runtime khoang 30 %). Chay ONNX bang bo boc chung OnnxArcFace
(onnx_arcface.py).

Tien xu ly (thu tu kenh, chuan hoa) KHONG doan: kiem chung bang scripts/kiem_tra_auraface.py tren anh mau da luu va anh
cat tu video cong_gia_v1, chon cach cho cung nguoi diem cao, khac nguoi diem thap, tach nhau ro nhat. Ket qua:
docs/bao_cao/ket_qua_goc/kiem_tra_auraface_20261222.md -> KENH, CHUAN_HOA ben duoi.
"""
from pathlib import Path

import numpy as np

from src.face.recognizers.onnx_arcface import ENGINES, OnnxArcFace, tien_xu_ly as _tien_xu_ly

__all__ = ["AuraFaceRecognizer", "CHUAN_HOA", "ENGINES", "KENH", "tien_xu_ly"]

# Da kiem chung ngay 22/12/2026 (xem dau file): BAT BUOC chuan hoa (x - 127.5) / 127.5 (khong chuan hoa: d' 0,56 thay vi
# 4,14); RGB va BGR chenh d' 2,2% (khong phan biet ro) -> giu RGB nhu InsightFace ArcFaceONNX / UniFace (swapRB=True).
# LFW 6.000 cap (23/12/2026, docs/bao_cao/ket_qua_goc/lfw/): RGB 99,18 %, d' 5,34; BGR 98,97 %, d' 4,86 -> RGB dung.
KENH = "rgb"         # rgb | bgr
CHUAN_HOA = True     # True: (x - 127.5) / 127.5; False: giu 0..255


def tien_xu_ly(anh_can: list[np.ndarray], kich_thuoc: tuple[int, int], kenh: str = KENH,
               chuan_hoa: bool = CHUAN_HOA) -> np.ndarray:
    """Anh BGR uint8 -> lo NCHW float32 (mac dinh theo cach da kiem chung cho AuraFace)."""
    return _tien_xu_ly(anh_can, kich_thuoc, kenh, chuan_hoa)


class AuraFaceRecognizer(OnnxArcFace):
    ten, phien_ban, dim = "auraface", "auraface_v1", 512

    def __init__(self, model_path: str | Path, engine: str = "onnxruntime", threads: int = 4, kenh: str = KENH,
                 chuan_hoa: bool = CHUAN_HOA, chay_thu: bool = True):
        super().__init__(model_path, engine, threads, kenh=kenh, chuan_hoa=chuan_hoa, chay_thu=chay_thu)
