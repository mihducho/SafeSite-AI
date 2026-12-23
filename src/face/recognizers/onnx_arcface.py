"""Bo boc chung cho mo hinh nhan dang kieu ArcFace dang ONNX (dau vao anh mat 112x112 da can, dau ra vector).

Dung cho AuraFace (auraface.py) va, CHI trong script danh gia, w600k_r50 cua InsightFace buffalo_l
(scripts/mo_hinh_danh_gia.py; giay phep phi thuong mai, factory.py khong tao duoc).

Chay ONNX tren CPU:
  onnxruntime  InferenceSession, so luong = face.threads (face.opencv_threads van danh cho YuNet, SFace)
  openvino     Core().compile_model(<tep onnx>, "CPU"), so luong = face.threads
Ten va kich thuoc dau vao, so chieu vector doc tu mo hinh. Chay theo lo. Nap xong chay thu 1 lan (lan dau cham hon do
cap phat bo nho) de luot dau tien o cong khong bi cham.
Tien xu ly: kenh (rgb | bgr), chuan hoa (x - 127.5) / 127.5 hay giu 0..255; moi mo hinh phai kiem chung rieng.
"""
from pathlib import Path

import cv2
import numpy as np

from src.face.match import l2_normalize
from src.face.recognizers.base import Recognizer, kiem_tra_anh_can

ENGINES = ("onnxruntime", "openvino")


def tien_xu_ly(anh_can: list[np.ndarray], kich_thuoc: tuple[int, int], kenh: str = "rgb",
               chuan_hoa: bool = True) -> np.ndarray:
    """Anh BGR uint8 -> lo NCHW float32. kich_thuoc: (cao, rong) dau vao cua mo hinh."""
    h, w = kich_thuoc
    out = []
    for a in anh_can:
        if a.shape[:2] != (h, w):
            a = cv2.resize(a, (w, h))
        x = a[:, :, ::-1] if kenh == "rgb" else a
        x = x.astype(np.float32)
        if chuan_hoa:
            x = (x - 127.5) / 127.5
        out.append(np.transpose(x, (2, 0, 1)))
    return np.ascontiguousarray(np.stack(out))


class OnnxArcFace(Recognizer):
    """ten, phien_ban: nhan cua mo hinh; dim: so chieu mong doi (None = lay tu mo hinh)."""

    def __init__(self, model_path: str | Path, engine: str = "onnxruntime", threads: int = 4, *, kenh: str = "rgb",
                 chuan_hoa: bool = True, chay_thu: bool = True, ten: str | None = None, phien_ban: str | None = None,
                 dim: int | None = None):
        if engine not in ENGINES:
            raise ValueError(f"face.engine phai la {' | '.join(ENGINES)}, nhan {engine!r}")
        if not Path(model_path).exists():
            raise FileNotFoundError(f"Khong thay mo hinh nhan dang: {model_path}. Chay scripts\\download_face_models.py")
        self.ten = ten or getattr(self, "ten", None) or Path(model_path).stem
        self.phien_ban = phien_ban or getattr(self, "phien_ban", None) or self.ten
        self.engine, self.kenh, self.chuan_hoa = engine, kenh, chuan_hoa
        if engine == "onnxruntime":
            import onnxruntime as ort
            so = ort.SessionOptions()
            so.intra_op_num_threads, so.inter_op_num_threads = int(threads), 1
            so.log_severity_level = 3  # mo hinh khai bao dau ra [1, d] nhung chay lo duoc: tat canh bao moi lan chay
            sess = ort.InferenceSession(str(model_path), so, providers=["CPUExecutionProvider"])
            inp, out = sess.get_inputs()[0], sess.get_outputs()[0]
            self.kich_thuoc = (int(inp.shape[2]), int(inp.shape[3]))
            dim_mo_hinh = int(out.shape[-1])
            name = inp.name
            self._chay = lambda x: sess.run(None, {name: x})[0]
        else:
            import openvino as ov
            compiled = ov.Core().compile_model(str(model_path), "CPU", {"INFERENCE_NUM_THREADS": int(threads)})
            shape = compiled.input(0).get_partial_shape()
            self.kich_thuoc = (shape[2].get_length(), shape[3].get_length())
            dim_mo_hinh = compiled.output(0).get_partial_shape()[-1].get_length()
            req, out = compiled.create_infer_request(), compiled.output(0)
            self._chay = lambda x: req.infer({0: x})[out]
        mong_doi = dim or getattr(type(self), "dim", None)
        if mong_doi and dim_mo_hinh != mong_doi:
            raise ValueError(f"Mo hinh {self.ten} tra vector {dim_mo_hinh} chieu, can {mong_doi}")
        self.dim = dim_mo_hinh
        if chay_thu:
            self.embed([np.zeros((112, 112, 3), np.uint8)])

    def embed(self, anh_can: list[np.ndarray]) -> np.ndarray:
        anh = kiem_tra_anh_can(anh_can)
        if not anh:
            return np.zeros((0, self.dim), np.float32)
        y = np.asarray(self._chay(tien_xu_ly(anh, self.kich_thuoc, self.kenh, self.chuan_hoa)), np.float32)
        return l2_normalize(y.reshape(len(anh), self.dim))
