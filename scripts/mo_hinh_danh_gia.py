"""w600k_r50 cho script danh gia (danh_gia_lfw.py, kiem_tra_auraface.py, do_w600k.py).

Tu 23/12/2026 w600k_r50 la bo nhan dang mac dinh cua do an (src/face/recognizers/w600k.py, face.recognizer: w600k_r50).
Tep nay giu ten ham cu cho cac script danh gia: tao w600k_r50 voi engine / tien xu ly tuy chon, KHONG xet nguong.
Giay phep InsightFace buffalo_l: chi cho nghien cuu phi thuong mai (weights/NGUON_MO_HINH.md).
"""
from pathlib import Path

from src.config import project_path
from src.face.recognizers.w600k import W600K, W600kRecognizer

W600K_TEN, W600K_PHIEN_BAN = W600kRecognizer.ten, W600kRecognizer.phien_ban
GIAY_PHEP = ("InsightFace buffalo_l: chỉ cho nghiên cứu phi thương mại; đồ án dùng cho mục đích học tập, triển khai "
             "thương mại phải đổi về SFace hoặc mua giấy phép")


def co_w600k() -> bool:
    return project_path(W600K).exists()


def tao_w600k(engine: str = "openvino", threads: int = 4, kenh: str = "rgb", chuan_hoa: bool = True) -> W600kRecognizer:
    path = Path(project_path(W600K))
    if not path.exists():
        raise FileNotFoundError(f"Chua co {W600K}. Chay: scripts\\download_face_models.py")
    return W600kRecognizer(path, engine, threads, kenh=kenh, chuan_hoa=chuan_hoa)
