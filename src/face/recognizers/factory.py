"""Tao bo nhan dang theo face.recognizer va doc nguong theo mo hinh (DE_TAI_DO_AN.md muc 8, muc 13 diem 1).

  nguong_nhan_dang(face_cfg, ten): face.nguong.<ten> la nguon chinh; thieu khoi face.nguong (cau hinh cu, test cu) thi
      doc face.match_threshold / face.match_margin cu. Nguong null -> NguongChuaHieuChinh.
  tao_bo_nhan_dang(face_cfg, embedder): "sface" boc FaceEmbedder san co; "auraface" CHI chay khi nguong da hieu chinh
      (src/config.py cung chan luc doc cau hinh -> ung dung khong khoi dong, bao ro can hieu chinh nguong).
  tao_auraface(face_cfg, engine): tao AuraFace KHONG xet nguong, chi dung cho script do toc do / hieu chinh nguong.
  tao_bo_nhan_dang_cong(face_cfg, embedder): bo nhan dang dung O CONG = tao_bo_nhan_dang, boc LatNgang khi
      face.lat_ngang_cong (lat ngang anh cua luot, mau dang ky giu nguyen). Dang ky mat KHONG dung ham nay.
"""
from src.face.face_embedder import FaceEmbedder, face_embedder_from_settings
from src.face.recognizers.base import Recognizer
from src.face.recognizers.sface import SFaceRecognizer

TEN_HOP_LE = ("sface", "auraface")
# (phien_ban, so chieu) cua tung bo nhan dang, KHONG can nap mo hinh: face_samples.model_version / dim, so khop chi dung
# mau cung phien ban (app/services/nhan_dien.py). Phai khop voi .phien_ban / .dim cua lop (test kiem tra).
MO_HINH = {"sface": ("sface_2021dec", 128), "auraface": ("auraface_v1", 512)}


def mo_hinh_dang_dung(face_cfg: dict) -> tuple[str, str, int]:
    """(ten, phien_ban, so chieu) cua face.recognizer."""
    ten = face_cfg.get("recognizer", "sface")
    if ten not in MO_HINH:
        raise ValueError(f"face.recognizer phai la {' | '.join(TEN_HOP_LE)}, nhan {ten!r}")
    return (ten, *MO_HINH[ten])


class NguongChuaHieuChinh(ValueError):
    pass


def nguong_nhan_dang(face_cfg: dict, ten: str | None = None) -> tuple[float, float]:
    """(match_threshold, match_margin) cua mo hinh `ten` (mac dinh face.recognizer)."""
    ten = ten or face_cfg.get("recognizer", "sface")
    nguong = face_cfg.get("nguong")
    if not nguong:
        return float(face_cfg["match_threshold"]), float(face_cfg["match_margin"])
    bo = nguong.get(ten) or {}
    if bo.get("match_threshold") is None or bo.get("match_margin") is None:
        raise NguongChuaHieuChinh(
            f"Chưa hiệu chỉnh ngưỡng nhận dạng cho mô hình '{ten}' (face.nguong.{ten}.match_threshold / match_margin = "
            "null). Chạy scripts\\hieu_chinh_nguong.py rồi điền ngưỡng đã duyệt, hoặc dùng face.recognizer: sface")
    return float(bo["match_threshold"]), float(bo["match_margin"])


def tao_auraface(face_cfg: dict, engine: str | None = None) -> Recognizer:
    from src.face.recognizers.auraface import AuraFaceRecognizer  # chi nap onnxruntime / openvino khi can
    path = face_cfg.get("auraface_model")
    if not path:
        raise ValueError("Chưa đặt face.auraface_model (đường dẫn tệp glintr100.onnx, tải bằng scripts\\download_face_models.py)")
    return AuraFaceRecognizer(path, engine or face_cfg.get("engine", "onnxruntime"), face_cfg.get("threads", 4))


def tao_bo_nhan_dang(face_cfg: dict, embedder: FaceEmbedder | None = None) -> Recognizer:
    ten = face_cfg.get("recognizer", "sface")
    if ten not in TEN_HOP_LE:
        raise ValueError(f"face.recognizer phai la {' | '.join(TEN_HOP_LE)}, nhan {ten!r}")
    if ten == "sface":
        return SFaceRecognizer(embedder or face_embedder_from_settings(face_cfg))
    nguong_nhan_dang(face_cfg, ten)  # chua hieu chinh -> loi, khong chay
    return tao_auraface(face_cfg)


def tao_bo_nhan_dang_cong(face_cfg: dict, embedder: FaceEmbedder | None = None) -> Recognizer:
    rec = tao_bo_nhan_dang(face_cfg, embedder)
    if face_cfg.get("lat_ngang_cong"):
        from src.face.recognizers.lat_ngang import LatNgang
        rec = LatNgang(rec)
    return rec
