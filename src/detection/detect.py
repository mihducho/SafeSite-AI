"""Detection: load model YOLO, tra chi so lop theo ten."""
from pathlib import Path

from ultralytics import YOLO

from src.config import load_settings


def load_model(weights: str | Path | None = None) -> YOLO:
    """Mac dinh lay duong dan model tu configs/settings.yaml (model.weights)."""
    if weights is None:
        weights = load_settings()["model"]["weights"]
    if not Path(weights).exists():
        raise FileNotFoundError(f"Khong tim thay file model: {weights}")
    if Path(weights).is_dir():  # thu muc OpenVINO (scripts/xuat_openvino.py): khong tu doan duoc loai bai toan
        return YOLO(str(weights), task="detect")
    return YOLO(str(weights))


def co_dau_khong_nms(model) -> bool:
    """YOLO26 (.pt) co them dau ra 1-1 da loc san, khong can NMS. Ultralytics (8.4.152 va 8.4.262) mac dinh van dung dau ra thuong +
    NMS, phai truyen nms=False moi dung dau ra nay. YOLO11 khong co -> False. Ban OpenVINO: chon luc xuat -> False."""
    lop = getattr(getattr(model, "model", None), "model", None)
    return lop is not None and getattr(lop[-1], "one2one_cv2", None) is not None


def find_class_ids(model_names: dict[int, str], class_names: list[str]) -> dict[str, int]:
    """Tra chi so lop theo TEN trong model.names (vd "Hardhat" -> 7).

    Khong ghi cung so thu tu de doi sang model khac (vd model 3 lop) van chay.
    Thieu ten nao thi bao loi kem danh sach lop cua model va dung lai.
    """
    by_name = {name: idx for idx, name in model_names.items()}
    missing = [n for n in class_names if n not in by_name]
    if missing:
        raise ValueError(f"Model khong co lop {missing}. Cac lop cua model: {list(model_names.values())}")
    return {n: by_name[n] for n in class_names}
