"""Chong gia mao khuon mat bang MiniFASNet V2 (DE_TAI_DO_AN.md muc 4, 6.1; PROMPT DA1 B.2).

AntiSpoof.p_that(khung, dong YuNet) -> xac suat mat THAT (0..1). Bat anh in, anh tren man hinh, video phat lai; mat na 3D
cao cap co the lot (han che). Ghep 2 mo hinh V2 + V1SE nhu repo goc khi co chong_gia_mao.model_v1se (quyet dinh sau
DA1 C.5: rieng V2 lot anh dien thoai dua sat camera).

Cach cat va tien xu ly lay DUNG theo cai dat tham chieu (khong doan):
  UniFace, tep uniface/spoofing/minifasnet.py (https://github.com/yakhyo/uniface, doc ngay 22/12/2026), ban chuyen ONNX
  cua minivision-ai/Silent-Face-Anti-Spoofing:
  - cat vung quanh mat, GIU TAM khung mat, canh = canh khung mat x ty_le (V2: 2,7; V1SE: 4,0); ty le bi giam neu vung
    cat lon hon anh: scale = min((cao_anh - 1) / cao_mat, (rong_anh - 1) / rong_mat, ty_le); phan tran mep anh bi cat bo
    (vung cat nho lai, khong dich tam); toa do lam tron xuong (int);
  - doi ve kich thuoc dau vao doc tu mo hinh (80x80) bang cv2.resize;
  - anh BGR nhu OpenCV doc, float32 0..255, KHONG chuan hoa; HWC -> NCHW;
  - dau ra 3 lop (logit) -> softmax; lop 1 = THAT (lop 0 va 2 deu la gia).
Khung mat YuNet (x, y, w, h) doi sang (int(x), int(y), int(w), int(h)) nhu UniFace doi xyxy -> xywh.
"""
from pathlib import Path

import cv2
import numpy as np

LOP_THAT = 1


def vung_cat(box_xywh, rong_anh: int, cao_anh: int, ty_le: float) -> tuple[int, int, int, int] | None:
    """(x1, y1, x2, y2) vung cat (gom ca x2, y2) quanh mat; None neu khung mat hong hoac vung cat nam ngoai anh."""
    x, y, w, h = (int(v) for v in box_xywh)
    if w <= 0 or h <= 0:
        return None
    s = min((cao_anh - 1) / h, (rong_anh - 1) / w, ty_le)
    new_w, new_h = w * s, h * s
    cx, cy = x + w / 2, y + h / 2
    x1, y1 = max(0, int(cx - new_w / 2)), max(0, int(cy - new_h / 2))
    x2, y2 = min(rong_anh - 1, int(cx + new_w / 2)), min(cao_anh - 1, int(cy + new_h / 2))
    if x2 < x1 or y2 < y1:
        return None
    return x1, y1, x2, y2


def cat_mat(khung: np.ndarray, face_row, ty_le: float, kich_thuoc: tuple[int, int]) -> np.ndarray | None:
    """Anh BGR (cao, rong, 3) da cat quanh mat va doi ve kich_thuoc (cao, rong); None neu khong cat duoc."""
    h_anh, w_anh = khung.shape[:2]
    v = vung_cat(np.asarray(face_row, np.float32)[:4], w_anh, h_anh, ty_le)
    if v is None:
        return None
    x1, y1, x2, y2 = v
    return cv2.resize(khung[y1:y2 + 1, x1:x2 + 1], (kich_thuoc[1], kich_thuoc[0]))


def softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


class AntiSpoof:
    """Chong gia mao bang 1 hoac 2 mo hinh MiniFASNet.

    model_path (+ ty_le_cat): MiniFASNet V2 (cat 2,7 x mat). model_phu (+ ty_le_cat_phu): MiniFASNet V1SE (cat 4,0 x mat,
    vung rong hon nen thay vien dien thoai / giay). Co ca hai: GHEP NHU REPO GOC (minivision-ai/Silent-Face-Anti-Spoofing,
    test.py: cong ket qua softmax cua cac mo hinh trong resources/anti_spoof_models - 2.7_80x80_MiniFASNetV2 va
    4_0_0_80x80_MiniFASNetV1SE - roi "value = prediction[0][label]/2"): p_that = trung binh xac suat lop THAT.
    Test truyen mo hinh gia: mo_hinh / mo_hinh_phu = ham nhan lo NCHW float32, tra logit (N, 3); kich_thuoc 80x80."""

    def __init__(self, model_path: str | Path | None = None, *, ty_le_cat: float = 2.7, threads: int = 4, mo_hinh=None,
                 kich_thuoc: tuple[int, int] = (80, 80), model_phu: str | Path | None = None, ty_le_cat_phu: float = 4.0,
                 mo_hinh_phu=None):
        self.ty_le_cat = float(ty_le_cat)
        self.nhanh = [self._nap(model_path, mo_hinh, kich_thuoc, threads) + (self.ty_le_cat,)]
        if model_phu is not None or mo_hinh_phu is not None:
            self.nhanh.append(self._nap(model_phu, mo_hinh_phu, kich_thuoc, threads) + (float(ty_le_cat_phu),))
        self._chay, self.kich_thuoc = self.nhanh[0][0], self.nhanh[0][1]
        if mo_hinh is None:  # chay thu 1 lan (lan dau cham hon do cap phat bo nho)
            h, w = self.kich_thuoc
            self.p_that(np.zeros((h * 5, w * 5, 3), np.uint8), [w * 2, h * 2, w, h])

    @staticmethod
    def _nap(model_path, mo_hinh, kich_thuoc, threads):
        if mo_hinh is not None:
            return mo_hinh, tuple(kich_thuoc)
        if model_path is None or not Path(model_path).exists():
            raise FileNotFoundError(f"Khong thay mo hinh chong gia mao: {model_path}. Chay scripts\\download_face_models.py")
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads, so.inter_op_num_threads = int(threads), 1
        so.log_severity_level = 3
        sess = ort.InferenceSession(str(model_path), so, providers=["CPUExecutionProvider"])
        inp = sess.get_inputs()[0]
        name = inp.name
        return (lambda x: sess.run(None, {name: x})[0]), (int(inp.shape[2]), int(inp.shape[3]))

    @property
    def so_mo_hinh(self) -> int:
        return len(self.nhanh)

    def xac_suat(self, khung: np.ndarray, face_row) -> list[float] | None:
        """Xac suat mat that theo TUNG mo hinh (V2 truoc); None neu khong cat duoc vung mat."""
        out = []
        for chay, kich_thuoc, ty_le in self.nhanh:
            anh = cat_mat(khung, face_row, ty_le, kich_thuoc)
            if anh is None:
                return None
            x = np.ascontiguousarray(np.transpose(anh.astype(np.float32), (2, 0, 1))[None])
            out.append(float(softmax(np.asarray(chay(x), np.float32).reshape(1, -1))[0, LOP_THAT]))
        return out

    def p_that(self, khung: np.ndarray, face_row) -> float | None:
        """Xac suat mat that (trung binh cac mo hinh); None neu khong cat duoc vung mat."""
        p = self.xac_suat(khung, face_row)
        return None if p is None else float(np.mean(p))


def anti_spoof_from_settings(settings: dict) -> AntiSpoof | None:
    """None khi chong_gia_mao.bat = false (giu hanh vi cu)."""
    cgm = settings["chong_gia_mao"]
    if not cgm["bat"]:
        return None
    if not cgm.get("model"):
        raise ValueError("chong_gia_mao.bat = true nhưng chưa đặt chong_gia_mao.model (tệp minifasnet_v2.onnx)")
    return AntiSpoof(cgm["model"], ty_le_cat=cgm["ty_le_cat"], threads=settings["face"].get("threads", 4),
                     model_phu=cgm.get("model_v1se"), ty_le_cat_phu=cgm.get("ty_le_cat_v1se", 4.0))
