"""Tao bo nhan dang theo face.recognizer va doc nguong theo mo hinh (DE_TAI_DO_AN.md muc 8, muc 13 diem 1).

  nguong_nhan_dang(face_cfg, ten): face.nguong.<ten> la nguon chinh; thieu khoi face.nguong (cau hinh cu, test cu) thi
      doc face.match_threshold / face.match_margin cu. Nguong null -> NguongChuaHieuChinh.
  tao_bo_nhan_dang(face_cfg, embedder): "sface" boc FaceEmbedder san co; "auraface", "w600k_r50" (ONNX, chay bang
      face.engine) CHI chay khi nguong da hieu chinh (src/config.py cung chan luc doc cau hinh -> ung dung khong khoi
      dong, bao ro can hieu chinh nguong). Tep mo hinh: face.<ten>_model (TEP_MO_HINH).
  tao_khong_xet_nguong(face_cfg, ten, ...): tao bo nhan dang KHONG xet nguong, tep chua dat thi dung noi tai ve mac
      dinh. Chi dung cho script (tao lai vector, hieu chinh nguong, do toc do): phai co mau truoc moi hieu chinh duoc.
  tao_auraface(face_cfg, engine): nhu tren cho AuraFace (giu cho script cu).
  tao_bo_nhan_dang_cong(face_cfg, embedder): bo nhan dang dung O CONG = tao_bo_nhan_dang, boc LatNgang khi
      face.lat_ngang_cong (lat ngang anh cua luot, mau dang ky giu nguyen). Dang ky mat KHONG dung ham nay.
w600k_r50: giay phep InsightFace chi cho nghien cuu phi thuong mai (src/face/recognizers/w600k.py).
"""
from src.config import project_path
from src.face.face_embedder import FaceEmbedder, face_embedder_from_settings
from src.face.recognizers.base import Recognizer
from src.face.recognizers.sface import SFaceRecognizer

TEN_HOP_LE = ("sface", "auraface", "w600k_r50")
# (phien_ban, so chieu) cua tung bo nhan dang, KHONG can nap mo hinh: face_samples.model_version / dim, so khop chi dung
# mau cung phien ban (app/services/nhan_dien.py). Phai khop voi .phien_ban / .dim cua lop (test kiem tra).
MO_HINH = {"sface": ("sface_2021dec", 128), "auraface": ("auraface_v1", 512), "w600k_r50": ("buffalo_l_w600k_r50", 512)}
# mo hinh ONNX: (khoa duong dan trong face, noi scripts/download_face_models.py tai ve)
TEP_MO_HINH = {"auraface": ("auraface_model", "weights/face/auraface/glintr100.onnx"),
               "w600k_r50": ("w600k_r50_model", "weights/face/buffalo_l/w600k_r50.onnx")}


def _ten(face_cfg: dict, ten: str | None = None) -> str:
    ten = ten or face_cfg.get("recognizer", "sface")
    if ten not in TEN_HOP_LE:
        raise ValueError(f"face.recognizer phai la {' | '.join(TEN_HOP_LE)}, nhan {ten!r}")
    return ten


def mo_hinh_dang_dung(face_cfg: dict) -> tuple[str, str, int]:
    """(ten, phien_ban, so chieu) cua face.recognizer."""
    ten = _ten(face_cfg)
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


def tep_mo_hinh(face_cfg: dict, ten: str, mac_dinh: bool = False):
    """Duong dan tep ONNX cua mo hinh `ten`: face.<ten>_model; mac_dinh=True: chua dat thi dung noi tai ve mac dinh."""
    khoa, noi_tai = TEP_MO_HINH[ten]
    path = face_cfg.get(khoa) or (project_path(noi_tai) if mac_dinh else None)
    if not path:
        raise ValueError(f"Chưa đặt face.{khoa} (đường dẫn tệp {noi_tai}, tải bằng scripts\\download_face_models.py)")
    return path


def _tao_onnx(face_cfg: dict, ten: str, path, engine: str | None) -> Recognizer:
    # chi nap onnxruntime / openvino khi can
    engine, threads = engine or face_cfg.get("engine", "onnxruntime"), face_cfg.get("threads", 4)
    if ten == "auraface":
        from src.face.recognizers.auraface import AuraFaceRecognizer
        return AuraFaceRecognizer(path, engine, threads)
    from src.face.recognizers.w600k import W600kRecognizer
    return W600kRecognizer(path, engine, threads)


def tao_khong_xet_nguong(face_cfg: dict, ten: str | None = None, embedder: FaceEmbedder | None = None,
                         engine: str | None = None) -> Recognizer:
    ten = _ten(face_cfg, ten)
    if ten == "sface":
        return SFaceRecognizer(embedder or face_embedder_from_settings(face_cfg))
    return _tao_onnx(face_cfg, ten, tep_mo_hinh(face_cfg, ten, mac_dinh=True), engine)


def tao_auraface(face_cfg: dict, engine: str | None = None) -> Recognizer:
    return _tao_onnx(face_cfg, "auraface", tep_mo_hinh(face_cfg, "auraface"), engine)


def tao_bo_nhan_dang(face_cfg: dict, embedder: FaceEmbedder | None = None) -> Recognizer:
    ten = _ten(face_cfg)
    if ten == "sface":
        return SFaceRecognizer(embedder or face_embedder_from_settings(face_cfg))
    nguong_nhan_dang(face_cfg, ten)  # chua hieu chinh -> loi, khong chay
    return _tao_onnx(face_cfg, ten, tep_mo_hinh(face_cfg, ten), None)


def tao_bo_nhan_dang_cong(face_cfg: dict, embedder: FaceEmbedder | None = None) -> Recognizer:
    rec = tao_bo_nhan_dang(face_cfg, embedder)
    if face_cfg.get("lat_ngang_cong"):
        from src.face.recognizers.lat_ngang import LatNgang
        rec = LatNgang(rec)
    return rec
