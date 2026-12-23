"""Mo hinh CHI dung trong script danh gia (khong dung trong ung dung, factory.py khong tao duoc).

w600k_r50: nhan dang ResNet50 @ WebFace600K trong goi buffalo_l cua InsightFace (tai: download_face_models.py
--buffalo-l). Giay phep: "ALL models are available for non-commercial research purposes only" (InsightFace
model_zoo README) -> chi de so sanh trong bao cao, khong dua vao cau hinh face.recognizer.
Chay bang bo boc chung OnnxArcFace (cung cach chay voi AuraFace). Tien xu ly theo cai dat tham chieu
insightface/model_zoo/arcface_onnx.py: blobFromImages(..., 1/127.5, mean 127.5, swapRB=True) khi do thi ONNX khong
co nut Sub va Mul o dau -> RGB, (x - 127.5) / 127.5; kiem chung lai bang kiem_tra_auraface.py va danh_gia_lfw.py.
"""
from pathlib import Path

from src.config import project_path
from src.face.recognizers.onnx_arcface import OnnxArcFace

W600K = "weights/face/buffalo_l/w600k_r50.onnx"
W600K_TEN, W600K_PHIEN_BAN = "w600k_r50", "buffalo_l_w600k_r50"
GIAY_PHEP = "InsightFace buffalo_l: chỉ cho nghiên cứu phi thương mại, chỉ dùng trong script đánh giá"


def co_w600k() -> bool:
    return project_path(W600K).exists()


def tao_w600k(engine: str = "openvino", threads: int = 4, kenh: str = "rgb", chuan_hoa: bool = True) -> OnnxArcFace:
    path = Path(project_path(W600K))
    if not path.exists():
        raise FileNotFoundError(f"Chua co {W600K}. Chay: scripts\\download_face_models.py --buffalo-l")
    return OnnxArcFace(path, engine, threads, kenh=kenh, chuan_hoa=chuan_hoa, ten=W600K_TEN, phien_ban=W600K_PHIEN_BAN,
                       dim=512)
