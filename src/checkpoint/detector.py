"""Bo phat hien dung cho che do cong: nhan 1 khung hinh, tra ve cac box.

Tach rieng khoi evaluate_frames de test tu dong thay bang bo phat hien gia
(box gia) — khong can file model, khong can video. Bo phat hien nao cung chi
can 2 thu: thuoc tinh `names` (dict chi so lop -> ten lop, giong model.names)
va goi duoc `detector(frame) -> Detections`.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from src.detection.detect import co_dau_khong_nms, find_class_ids, load_model


@dataclass
class Detections:
    xyxy: np.ndarray  # (N, 4) box x1, y1, x2, y2 theo pixel cua khung hinh
    cls: np.ndarray  # (N,) chi so lop cua tung box
    conf: np.ndarray | None = None  # (N,) do tin cay; chi de ghi chi tiet tung khung, thuat toan khong dung


class YoloDetector:
    """Boc model YOLO: chi giu lop nguoi + cac lop do bao ho khai bao trong cau hinh."""

    def __init__(self, settings: dict, model=None):
        mcfg = settings["model"]
        self.model = model if model is not None else load_model(mcfg["weights"])
        self.names = self.model.names
        class_names = [mcfg["person_class"]] + [item["class_name"] for item in settings["ppe"]["items"].values()]
        self.classes = list(find_class_ids(self.names, class_names).values())  # thieu ten lop -> loi, dung
        self.predict_kw = {"conf": mcfg["conf"], "iou": mcfg["iou"], "imgsz": mcfg["imgsz"], "verbose": False}
        if co_dau_khong_nms(self.model):
            self.predict_kw["nms"] = False  # YOLO26: ket qua da loc san, tham so iou khong con tac dung
        if mcfg.get("device"):
            self.predict_kw["device"] = mcfg["device"]
        self.nguong_lop = None  # nguong rieng tung lop (giam_sat.conf_theo_lop); None = mot nguong chung
        if mcfg.get("conf_theo_lop"):
            rieng = find_class_ids(self.names, list(mcfg["conf_theo_lop"]))  # go sai ten lop -> loi, dung
            self.nguong_lop = {i: mcfg["conf"] for i in self.classes}
            self.nguong_lop.update({i: float(mcfg["conf_theo_lop"][ten]) for ten, i in rieng.items()})
            self.predict_kw["conf"] = min(self.nguong_lop[i] for i in self.classes)
        if str(mcfg.get("device") or "").startswith("intel:"):
            # OpenVINO tu quan ly luong; torch chi con thu nho anh. Ultralytics dat torch 7 luong luc nap, cac luong do quay
            # cho sau moi buoc, tranh CPU voi OpenVINO (do 27/12/2026: ~130 -> ~70 ms/khung). Dat SAU lan chay dau vi luc
            # do Ultralytics moi dat lai. Chi khi backend openvino (cau_hinh_giam_sat). Tac dung ca tien trinh: cong che do cu (YOLO PyTorch) chay cung se cham di.
            import torch
            self.warmup()
            torch.set_num_threads(1)

    def __call__(self, frame: np.ndarray) -> Detections:
        boxes = self.model.predict(frame, classes=self.classes, **self.predict_kw)[0].boxes
        d = Detections(boxes.xyxy.cpu().numpy(), boxes.cls.cpu().numpy().astype(int), boxes.conf.cpu().numpy())
        if self.nguong_lop is None:
            return d
        giu = np.array([c >= self.nguong_lop[k] for k, c in zip(d.cls, d.conf)], dtype=bool)
        return Detections(d.xyxy[giu], d.cls[giu], d.conf[giu])

    def warmup(self) -> None:
        """Chay model 1 lan tren anh den luc khoi dong. Lan predict dau tien cham hon han
        (~1.5 s tren CPU do khoi tao); khong lam truoc thi luot kiem tra dau tien chi kip
        xu ly ~1 khung va ra KHONG_XAC_DINH."""
        size = self.predict_kw["imgsz"]
        self(np.zeros((size, size, 3), dtype=np.uint8))


_cache: dict[tuple, YoloDetector] = {}


def get_detector(settings: dict) -> YoloDetector:
    """Nap model 1 lan (mat vai giay) roi dung lai cho cac lan kiem tra sau.
    Doi model hoac tham so suy luan trong cau hinh thi tao bo phat hien moi."""
    mcfg = settings["model"]
    item_classes = tuple(item["class_name"] for item in settings["ppe"]["items"].values())
    key = (Path(mcfg["weights"]), mcfg["conf"], mcfg["iou"], mcfg["imgsz"], mcfg["person_class"], item_classes)
    if key not in _cache:
        detector = YoloDetector(settings)
        detector.warmup()
        _cache[key] = detector
    return _cache[key]


# Giam sat phong lab (DE_TAI_DO_AN.md muc 4, 8: khoi giam_sat). Cong che do cu van dung settings["model"] (YOLO11s).
THIET_BI_OPENVINO = "intel:cpu"  # de trong thi Ultralytics chon AUTO -> co the tu chay sang GPU Iris Xe, diem tin cay lech


def thu_muc_openvino(weights: str | Path) -> Path:
    """.../best.pt -> .../best_openvino_model (noi scripts/xuat_openvino.py ghi ra)."""
    weights = Path(weights)
    return weights.with_name(weights.stem + "_openvino_model")


def chon_tep_mo_hinh(model: str | Path, backend: str) -> Path:
    """Tep .pt (pytorch) hoac thu muc OpenVINO (openvino) can nap. `model` la .pt hoac chinh thu muc OpenVINO."""
    model = Path(model)
    la_openvino = model.name.endswith("_openvino_model") or model.is_dir()
    if backend == "pytorch":
        if la_openvino:
            raise ValueError(f"Mô hình {model} là bản OpenVINO, không chạy được với backend pytorch. "
                             "Đổi backend thành openvino, hoặc trỏ tới tệp .pt")
        if not model.is_file():
            raise FileNotFoundError(f"Không tìm thấy tệp mô hình: {model}")
        return model
    if backend != "openvino":
        raise ValueError(f"backend = {backend!r} không hợp lệ. Giá trị hợp lệ: pytorch, openvino")
    thu_muc = model if la_openvino else thu_muc_openvino(model)
    if not any(thu_muc.glob("*.xml")):
        goc = thu_muc.with_name(thu_muc.name.removesuffix("_openvino_model") + ".pt")
        raise FileNotFoundError(f"Chưa có bản OpenVINO của mô hình: {thu_muc}\nXuất bằng lệnh: "
                                f'.venv\\Scripts\\python.exe scripts\\xuat_openvino.py --weights "{goc}"')
    return thu_muc


def cau_hinh_giam_sat(settings: dict) -> dict:
    """Doi khoi giam_sat sang dang settings ma YoloDetector doc (khong sua `settings`)."""
    gs, cu = settings["giam_sat"], settings["model"]
    return {**settings, "model": {"weights": chon_tep_mo_hinh(gs["model"], gs["backend"]), "imgsz": gs["imgsz"],
                                  "conf": gs["conf"], "conf_theo_lop": gs.get("conf_theo_lop") or {}, "iou": cu["iou"],
                                  "person_class": cu["person_class"],
                                  "device": THIET_BI_OPENVINO if gs["backend"] == "openvino" else None}}


def tao_detector_giam_sat(settings: dict) -> YoloDetector:
    """Bo phat hien cho giam sat phong lab theo giam_sat.model / backend / conf / conf_theo_lop."""
    return YoloDetector(cau_hinh_giam_sat(settings))
