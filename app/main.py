"""Ung dung FastAPI SafeGate (DE_TAI.md muc 8, 12 F2). Chay tu thu muc goc du an:

    .venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000     (hoac  .\\web)
    -> mo http://127.0.0.1:8000 (giao dien React da build, frontend/dist), thu API o /docs, giao dien cu o /cu/

Khoi dong (lifespan): CSDL phai o phien ban Alembic moi nhat (head), khac thi KHONG khoi dong va bao "can chay alembic
upgrade head (nho sao luu truoc)" (app/phien_ban_csdl.py; CSDL SQLite trong bo nho cua test: create_all nhu cu) -> lay event loop
cho Broadcaster -> bat cong (GateService, thread nen) -> theo doi trang thai cong, giam sat, kiem lai tai khoan cua cac ket noi
dang mo (app/ket_noi.py) -> tac vu nen danh dau "thieu gio ra"
(luc khoi dong roi moi attendance.quet_thieu_gio_ra_phut phut). Tat ung dung: dung vong lap cong va camera.
create_app(start_gate=False): khong bat cong (test, hoac GATE_ENABLED=0 trong .env).
Giam sat phong lab (app/giam_sat_service.py) mac dinh tat. Du giam sat bat hay tat, luc khoi dong va moi ngay mot lan ung dung xoa anh, clip vi
pham va thong bao qua giam_sat.luu_anh_ngay ngay. Gui tin Zalo (app/zalo_service.py) cung mac dinh tat.
"""
import asyncio
import logging
import signal
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.sessions import SessionMiddleware

from app.auth import LoginRequired
from app.config import AppConfig, load_app_config
from app.db import Database, utcnow
from app.events import Broadcaster
from app.gate_service import GateService
from app.giam_sat_service import GiamSatService
from app.ket_noi import SoKetNoi
from app.models import User
from app.phien_ban_csdl import kiem_tra_phien_ban
from app.routers import api, bien_ban, ca, frontend, giam_sat, ho_so, pages, stream, thong_bao, ws
from app.services.bien_ban import CaiDat as CaiDatBienBan
from app.services.cham_cong import ChamCongError, danh_dau_thieu_gio_ra, mui_gio, ngay_cong
from app.services.cong_nhan import CongNhanError
from app.services.dang_ky_mat import DangKyMat, DangKyMatError
from app.services.ho_so import HoSoError
from app.services.tai_khoan import TaiKhoanError
from app.services.nhan_dien import NhanDien
from app.services.thong_bao import BaoViPham, don_thong_bao
from app.services.vi_pham import don_minh_chung, dong_su_kien_do_dang
from app.services.xu_ly_vi_pham import VuaDoiError, XuLyViPhamError
from app.zalo_service import ZaloService
from src.config import project_path

log = logging.getLogger("uvicorn.error")  # in cung cho voi thong bao cua uvicorn


def enroll_models(face_cfg: dict, settings: dict | None = None):
    """Bo YuNet + SFace (+ chong gia mao khi chong_gia_mao.bat) rieng cho dang ky khuon mat (vong lap cong dung bo khac)."""
    from src.face.face_detector import face_detector_from_settings
    from src.face.face_embedder import face_embedder_from_settings
    fd, emb = face_detector_from_settings(face_cfg), face_embedder_from_settings(face_cfg)
    if settings is None:
        return fd, emb
    from src.face.anti_spoof import anti_spoof_from_settings
    return fd, emb, anti_spoof_from_settings(settings)


def install_exit_hook(loop: asyncio.AbstractEventLoop, on_exit):
    """Ctrl+C (hoac lenh tat): goi on_exit NGAY, roi moi chuyen cho uvicorn. Neu khong, uvicorn cho moi trinh duyet ngat
    ket noi (luong hinh MJPEG, WebSocket khong bao gio tu dong) moi chay phan tat cua lifespan -> vong lap cong van chay,
    van giu camera va ghi CSDL du cua so lenh bao "Shutting down". Tra ve ham go bo (dat lai xu ly cu)."""
    if threading.current_thread() is not threading.main_thread():  # vd TestClient: khong co tin hieu
        return lambda: None
    saved = {}
    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        prev = signal.getsignal(sig)

        def handler(signum, frame, prev=prev):
            loop.call_soon_threadsafe(on_exit)
            if callable(prev):
                prev(signum, frame)
            elif signum == signal.SIGINT:
                raise KeyboardInterrupt
        signal.signal(sig, handler)
        saved[sig] = prev

    def restore():
        for sig, prev in saved.items():
            signal.signal(sig, prev)
    return restore


def create_app(cfg: AppConfig | None = None, *, start_gate: bool | None = None, face_models=None, gate_models=None,
               reader_factory=None, start_giam_sat: bool | None = None, giam_sat_models=None, giam_sat_reader=None, zalo_transport=None) -> FastAPI:
    """face_models / gate_models / reader_factory / giam_sat_* / zalo_transport: thay mo hinh, camera, mang bang bo gia khi test."""
    cfg = cfg or load_app_config()
    settings = cfg.settings
    db = Database(cfg.database_url)
    nhan_dien = NhanDien(settings["face"])
    dang_ky = DangKyMat(settings, settings["paths"]["face_samples"], nhan_dien,
                        face_models or (lambda: enroll_models(settings["face"], settings)))
    events = Broadcaster()
    gate = GateService(cfg, db, nhan_dien, events, settings["paths"]["check_images"], gate_models, reader_factory)
    run_gate = cfg.gate_enabled if start_gate is None else start_gate
    thu_muc_giam_sat = Path(settings["paths"].get("giam_sat") or project_path("data/giam_sat"))
    zalo, st_zalo = ZaloService(cfg, db, thu_muc_giam_sat, zalo_transport), settings["vi_pham"]["zalo"]
    dich_vu_giam_sat = GiamSatService(cfg, db, nhan_dien, thu_muc_giam_sat, gate, giam_sat_models, giam_sat_reader, events,
                                      BaoViPham(st_zalo["gian_cach_chua_ro_phut"], zalo.chat_id_vi_pham, st_zalo["cho_anh_giay"]))
    ket_noi = SoKetNoi(db)
    run_giam_sat = dich_vu_giam_sat.bat if start_giam_sat is None else start_giam_sat

    def quet_thieu_gio_ra() -> int:
        with db.session() as s:
            return danh_dau_thieu_gio_ra(s, settings["attendance"])

    async def quet_mot_lan():
        try:
            n = await run_in_threadpool(quet_thieu_gio_ra)
            if n:
                log.info("SafeGate: danh dau %d phien thieu gio ra", n)
        except Exception:  # khong de tac vu nen chet im lang; lan sau thu lai
            log.exception("SafeGate: loi khi danh dau thieu gio ra")

    async def quet_dinh_ky():
        """Q9: luu phien mo qua han thanh thieu_gio_ra moi quet_thieu_gio_ra_phut phut (lan dau: luc khoi dong)."""
        while True:
            await asyncio.sleep(settings["attendance"]["quet_thieu_gio_ra_phut"] * 60)
            await quet_mot_lan()

    def hom_nay():
        return ngay_cong(utcnow(), mui_gio(settings["attendance"]))

    async def don_vi_pham(tam_truoc=None):
        """Xoa anh, clip vi pham qua han luu, tep tam ghi do va thong bao cu (docs/GIAM_SAT_PHONG_LAB.md)."""
        luu_ngay = settings["giam_sat"]["luu_anh_ngay"]
        try:
            dem = await run_in_threadpool(don_minh_chung, db, thu_muc_giam_sat, luu_ngay, mui_gio(settings["attendance"]), None, tam_truoc)
            if any(dem.values()):
                log.info("SafeGate: don minh chung vi pham: %s", dem)
        except Exception:
            log.exception("SafeGate: loi khi don minh chung vi pham")
        try:
            if n := await run_in_threadpool(don_thong_bao, db, luu_ngay):
                log.info("SafeGate: xoa %d thong bao cu", n)
        except Exception:
            log.exception("SafeGate: loi khi xoa thong bao cu")

    async def don_hang_ngay(ngay):
        while True:
            await asyncio.sleep(3600)
            if hom_nay() != ngay:
                ngay = hom_nay()
                await don_vi_pham()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if db.trong_bo_nho:
            db.create_all()  # CSDL SQLite trong bo nho (test): moi lan la CSDL moi, tao bang nhu cu
        else:
            kiem_tra_phien_ban(db)  # Alembic (C11): CSDL khac head -> khong khoi dong, bao can chay upgrade
        missing = db.cot_con_thieu()
        if missing:
            raise RuntimeError(f"CSDL thieu cot {', '.join(missing[:6])} so voi app/models.py du da o phien ban Alembic "
                               "moi nhat: CSDL bi danh dau (stamp) nham hoac bi sua tay. Sao luu roi kiem tra lai.")
        events.bind(asyncio.get_running_loop())
        log.info("SafeGate: CSDL %s", db.kind)
        if nhan_dien.ten == "w600k_r50":  # giay phep InsightFace chi cho phi thuong mai: nhac moi lan khoi dong
            from src.face.recognizers.w600k import GIAY_PHEP_LOG
            log.warning(GIAY_PHEP_LOG)
        await quet_mot_lan()
        with db.session() as s:
            nhan_dien.dung_mariadb_vector(s)  # face.match_backend = mariadb_vector ma CSDL khac MariaDB: canh bao 1 lan
            if not s.scalar(select(func.count(User.id))):
                log.warning("Chua co tai khoan quan tri: chay  .venv\\Scripts\\python.exe scripts\\seed_demo.py")
        if not cfg.secret_from_env:
            log.warning("Chua dat SECRET_KEY trong .env: dung khoa tam, khoi dong lai thi phai dang nhap lai")
        n = await run_in_threadpool(dong_su_kien_do_dang, db)
        if n:
            log.warning("SafeGate: dong %d su kien vi pham con mo do lan truoc tat dot ngot", n)
        await don_vi_pham(utcnow())
        await run_in_threadpool(zalo.start)
        if run_gate:
            gate.start()
        if run_giam_sat:
            dich_vu_giam_sat.start()
        viec_nen = [asyncio.create_task(v) for v in (ws.watch_gate_status(gate, events), ws.theo_doi_giam_sat(dich_vu_giam_sat, events),
                                                     ket_noi.chay(), quet_dinh_ky(), don_hang_ngay(hom_nay()))]

        def on_exit():  # Ctrl+C: dung cong + camera ngay, ket thuc luong hinh va WebSocket de uvicorn tat duoc
            app.state.shutting_down.set()
            zalo.stop(0)
            threading.Thread(target=gate.stop, name="gate-stop", daemon=True).start()
            threading.Thread(target=dich_vu_giam_sat.stop, name="giam-sat-stop", daemon=True).start()
        restore = install_exit_hook(asyncio.get_running_loop(), on_exit)
        try:
            yield
        finally:
            restore()
            for v in viec_nen:
                v.cancel()
            await run_in_threadpool(gate.stop)
            await run_in_threadpool(dich_vu_giam_sat.stop)
            await run_in_threadpool(zalo.stop)

    app = FastAPI(title="SafeGate API", version="F2", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
                  description="Chấm công bằng khuôn mặt + kiểm tra bảo hộ tại cổng. Đăng nhập ở /login trước khi thử.")
    app.add_middleware(SessionMiddleware, secret_key=cfg.secret_key, session_cookie="safegate_session",
                       max_age=int(settings["web"]["session_hours"] * 3600), same_site="lax")
    app.state.cfg, app.state.settings, app.state.db = cfg, settings, db
    app.state.nhan_dien, app.state.dang_ky, app.state.events, app.state.gate = nhan_dien, dang_ky, events, gate
    app.state.image_dir = settings["paths"]["check_images"]
    app.state.giam_sat, app.state.thu_muc_giam_sat, app.state.ket_noi = dich_vu_giam_sat, thu_muc_giam_sat, ket_noi
    app.state.bien_ban = CaiDatBienBan(don_vi=settings["vi_pham"]["don_vi"], dia_diem=settings["vi_pham"]["dia_diem"],
                                       cua_so_ngay=settings["vi_pham"]["cua_so_ngay"], luu_anh_ngay=settings["giam_sat"]["luu_anh_ngay"],
                                       thu_muc=Path(settings["paths"].get("bien_ban") or project_path("data/bien_ban")),
                                       thu_muc_anh=thu_muc_giam_sat, tz=mui_gio(settings["attendance"]), zalo=zalo.bat)
    app.state.shutting_down = asyncio.Event()  # dat khi Ctrl+C: luong hinh, WebSocket tu ket thuc

    @app.exception_handler(LoginRequired)
    async def _login_required(request: Request, exc: LoginRequired):
        # trang giao dien cu -> dang nhap cua giao dien cu; con lai (/docs...) -> trang dang nhap cua giao dien React
        login = "/cu/login" if exc.next_url.startswith(pages.PREFIX) else "/login"
        return RedirectResponse(f"{login}?next={quote(exc.next_url)}", status_code=303)

    async def _bad_request(request: Request, exc: Exception):
        return JSONResponse({"detail": str(exc)}, status_code=400)

    for exc_type in (DangKyMatError, ChamCongError, CongNhanError, TaiKhoanError, HoSoError, XuLyViPhamError):
        app.add_exception_handler(exc_type, _bad_request)

    @app.exception_handler(VuaDoiError)
    async def _vua_doi(request: Request, exc: VuaDoiError):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(IntegrityError)
    async def _conflict(request: Request, exc: IntegrityError):
        return JSONResponse({"detail": "Dữ liệu bị trùng hoặc tham chiếu không hợp lệ"}, status_code=409)

    for r in (pages.router, pages.docs_router, api.public, api.router, ca.router, ho_so.router, giam_sat.router, bien_ban.router, thong_bao.router,
              ws.router, stream.router, stream.giam_sat_router):
        app.include_router(r)
    # Bootstrap, CSS, JavaScript cua giao dien cu: phuc vu tu may (khong CDN), khong can dang nhap (trang /cu/login dung)
    app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parent / "static"), name="static")
    app.include_router(frontend.frontend_router(settings["paths"]["frontend_dist"]))  # SAU CUNG: nhan moi duong dan con lai
    return app


app = create_app()
