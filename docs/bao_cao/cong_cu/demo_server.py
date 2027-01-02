"""May chu demo (cong 8013): chup anh bao cao, tu thu vi pham va bien ban voi du lieu mau.

Code, frontend/dist va settings.yaml giong ung dung that. Khac: CSDL rieng test_baocao_demo, moi tep ghi vao data/demo, khong gui Zalo, khong bat
giam sat, cong chi nhan tep video nen khong mo camera nao (cau_hinh_demo trong scripts/seed_demo.py).

Chay tu thu muc goc du an:
  .venv\\Scripts\\python.exe docs\\bao_cao\\cong_cu\\tao_du_lieu_demo.py           (xoa va tao lai CSDL demo)
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --csdl-demo --vi-pham-demo      (them vi pham, bien ban mau)
  .venv\\Scripts\\python.exe docs\\bao_cao\\cong_cu\\demo_server.py                -> http://127.0.0.1:8013
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import uvicorn  # noqa: E402

from app.config import AppConfig, load_app_config  # noqa: E402
from app.main import create_app  # noqa: E402
from scripts.seed_demo import cau_hinh_demo, url_csdl_demo  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader, parse_source  # noqa: E402

CONG = 8013


def cau_hinh() -> AppConfig:
    cfg = cau_hinh_demo(load_app_config())
    cfg.database_url = url_csdl_demo(cfg.database_url)
    cfg.gate_enabled = True  # nguon hinh lay tu bang gates cua CSDL demo
    return cfg


def chi_tep_video(nguon, cam_cfg: dict) -> CameraReader:
    if parse_source(nguon).kind != "file":
        raise CameraError("máy chủ demo chỉ nhận tệp video, không mở camera")
    return CameraReader(nguon, cam_cfg)


def ung_dung():
    return create_app(cau_hinh(), start_giam_sat=False, reader_factory=chi_tep_video)


if __name__ == "__main__":
    uvicorn.run(ung_dung(), host="127.0.0.1", port=CONG, log_level="warning")
