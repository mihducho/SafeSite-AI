"""Tao lai vector mau khuon mat cho mot mo hinh nhan dang tu anh mat 112x112 da luu (PROMPT DA1 muc D.4).

Dung khi doi face.recognizer (vd sface -> auraface) hoac truoc khi hieu chinh nguong cho mo hinh moi
(scripts/hieu_chinh_nguong.py can mau cua mo hinh do). Voi moi mau cua mo hinh KHAC: doc anh mat 112x112, lay vector
bang mo hinh --mo-hinh, tao mau moi (model_version moi) va GIU mau cu; mau da tao thi bo qua (chay lai khong nhan doi).
Tren MariaDB ghi them dong mau_mat_vector trong cung giao dich. Logic: app/services/tao_lai_mau.py.

CSDL lay tu DATABASE_URL (.env), phai o phien ban Alembic head (chay alembic upgrade head truoc, nho sao luu).
Khong in vector, khong in ten cong nhan.

Chay:
  .venv\\Scripts\\python.exe scripts\\tao_lai_vector.py --mo-hinh auraface --thu   (chi dem, khong ghi)
  .venv\\Scripts\\python.exe scripts\\tao_lai_vector.py --mo-hinh auraface
Ung dung web dang chay: neu --mo-hinh la mo hinh dang dung thi khoi dong lai ung dung de nap mau moi.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_app_config  # noqa: E402
from app.db import Database  # noqa: E402
from app.phien_ban_csdl import PhienBanCsdlError, kiem_tra_phien_ban  # noqa: E402
from app.services.tao_lai_mau import tao_lai  # noqa: E402
from src.config import project_path  # noqa: E402
from src.face.face_detector import quiet_opencv_logs  # noqa: E402
from src.face.recognizers.factory import TEN_HOP_LE, tao_auraface  # noqa: E402

AURAFACE = "weights/face/auraface/glintr100.onnx"


def tao_bo_nhan_dang(ten: str, face_cfg: dict, engine: str | None):
    if ten == "sface":
        from src.face.face_embedder import face_embedder_from_settings
        from src.face.recognizers.sface import SFaceRecognizer
        return SFaceRecognizer(face_embedder_from_settings(face_cfg))
    # KHONG xet nguong: tao mau truoc roi moi hieu chinh nguong. face.auraface_model null: dung noi tai ve mac dinh
    face_cfg = {**face_cfg, "auraface_model": face_cfg.get("auraface_model") or project_path(AURAFACE)}
    return tao_auraface(face_cfg, engine)


def main():
    ap = argparse.ArgumentParser(description="Tao lai vector mau khuon mat cho 1 mo hinh nhan dang.")
    ap.add_argument("--mo-hinh", required=True, choices=TEN_HOP_LE)
    ap.add_argument("--engine", choices=["onnxruntime", "openvino"], default=None,
                    help="Chi cho auraface (mac dinh face.engine).")
    ap.add_argument("--thu", action="store_true", help="Chi dem so mau se tao, khong ghi CSDL / tep.")
    args = ap.parse_args()
    quiet_opencv_logs()

    cfg = load_app_config()
    settings = cfg.settings
    db = Database(cfg.database_url)
    try:
        kiem_tra_phien_ban(db)
    except PhienBanCsdlError as e:
        sys.exit(f"Loi: {e}")
    print(f"Dang nap mo hinh {args.mo_hinh}...", flush=True)
    rec = tao_bo_nhan_dang(args.mo_hinh, settings["face"], args.engine)
    t0 = time.perf_counter()
    with db.session() as s:
        kq = tao_lai(s, rec, settings["paths"]["face_samples"], thu=args.thu)
    print(f"{'Se tao' if args.thu else 'Da tao'} {kq.tao} mau '{rec.phien_ban}' ({rec.dim} chieu), bo qua {kq.da_co} mau "
          f"da tao tu truoc, loi {len(kq.loi)} mau, {time.perf_counter() - t0:.1f} giay.")
    for dong in kq.loi:
        print("  -", dong)
    db.engine.dispose()


if __name__ == "__main__":
    main()
