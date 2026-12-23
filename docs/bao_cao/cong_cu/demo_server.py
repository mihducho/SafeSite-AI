"""May chu demo cho anh chup bao cao (cong 8013): code nhanh chinh, giao dien frontend/dist, cau hinh settings.yaml GIU NGUYEN,
CSDL rieng test_baocao_demo, anh luot va anh mau trong thu muc rieng (KHONG dung data/anh_luot, data/anh_mau_mat that).
Chay tu thu muc goc du an: python demo_server.py"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(MAIN))

import uvicorn  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import load_app_config  # noqa: E402

cfg = load_app_config(env_file=MAIN / ".env")
cfg.database_url = make_url(cfg.database_url).set(database="test_baocao_demo").render_as_string(hide_password=False)
cfg.gate_source = None  # nguon hinh lay tu bang gates cua CSDL demo
cfg.gate_enabled = True
cfg.settings["paths"]["check_images"] = HERE / "demo_anh_luot"
cfg.settings["paths"]["face_samples"] = HERE / "demo_anh_mau_mat"
cfg.settings["paths"]["frontend_dist"] = MAIN / "frontend" / "dist"

from app.main import create_app  # noqa: E402

uvicorn.run(create_app(cfg), host="127.0.0.1", port=8013, log_level="warning")
