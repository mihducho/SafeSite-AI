"""w600k_r50 (InsightFace buffalo_l): ResNet50 huan luyen tren WebFace600K, vector 512 chieu.

Bo nhan dang MAC DINH cua do an tu 23/12/2026 (face.recognizer: w600k_r50, face.engine: openvino; DE_TAI_DO_AN.md
muc 4, 13). Ly do: tach cung nguoi / khac nguoi ro hon SFace (d' du lieu du an 8,48 so voi 5,90; LFW 99,85 %), moi
luot cham hon SFace khoang 0,2 s (docs/bao_cao/ket_qua_goc/do_w600k_20261223.md).

GIAY PHEP: InsightFace "ALL models are available for non-commercial research purposes only". Do an la muc dich hoc tap
nen duoc dung. TRIEN KHAI THUONG MAI: doi face.recognizer ve sface hoac mua giay phep cua InsightFace. Ung dung ghi 1
dong log nhac giay phep khi khoi dong voi mo hinh nay (app/main.py, GIAY_PHEP_LOG).

Khong cai goi insightface: chi 1 tep w600k_r50.onnx trong buffalo_l.zip (scripts/download_face_models.py), chay bang bo
boc chung OnnxArcFace (onnx_arcface.py). Tien xu ly theo insightface/model_zoo/arcface_onnx.py: RGB, (x - 127,5) / 127,5;
da kiem chung bang scripts/kiem_tra_auraface.py va scripts/danh_gia_lfw.py (LFW 99,85 %, cong bo 99,83 %).
"""
from pathlib import Path

from src.face.recognizers.onnx_arcface import OnnxArcFace

W600K = "weights/face/buffalo_l/w600k_r50.onnx"   # noi scripts/download_face_models.py tai ve
GIAY_PHEP_LOG = ("SafeGate: bo nhan dang w600k_r50 (InsightFace buffalo_l) co giay phep CHI cho nghien cuu phi thuong mai "
                 "(do an, muc dich hoc tap). Trien khai thuong mai: doi face.recognizer ve sface hoac mua giay phep "
                 "InsightFace (weights/NGUON_MO_HINH.md)")


class W600kRecognizer(OnnxArcFace):
    ten, phien_ban, dim = "w600k_r50", "buffalo_l_w600k_r50", 512

    def __init__(self, model_path: str | Path, engine: str = "openvino", threads: int = 4, kenh: str = "rgb",
                 chuan_hoa: bool = True, chay_thu: bool = True):
        super().__init__(model_path, engine, threads, kenh=kenh, chuan_hoa=chuan_hoa, chay_thu=chay_thu)
