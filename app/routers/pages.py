"""Giao dien cu (F3, Jinja2 + Bootstrap 5 + JavaScript thuan), giu lam DU PHONG o /cu/... (giao dien chinh la React
trong frontend/, xem main.py). DE_TAI.md muc 9.1, 12 F3.

Trang chi la khung (bo cuc, form, bang trong); du lieu do JavaScript (app/static/js/) lay tu API JSON cua F2 va cap nhat
truc tiep qua WebSocket /ws/events. Moi trang tru /cu/login deu can dang nhap (chua dang nhap -> /cu/login?next=...).
Bootstrap va moi file tinh nam trong app/static/ (khong dung CDN: phong thi co the khong co mang).
/docs, /openapi.json (thu API) nam o docs_router, khong co tien to /cu.
Phan quyen (DA2): giao dien cu chi cho quan tri; /docs, /openapi.json can quyen cau_hinh.sua (chi quan tri). Khong du
quyen -> 403. Tai khoan dang phai doi mat khau -> 403 (doi o giao dien React truoc).
"""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.auth import authenticate, login_session, page_user
from app.db import get_db, utcnow
from app.models import User, Worker
from app.quyen import CAU_HINH, PHAI_DOI_MAT_KHAU, co_quyen, la_quan_tri
from app.services.cham_cong import mui_gio, ngay_cong

PREFIX = "/cu"
router = APIRouter(prefix=PREFIX, include_in_schema=False)
docs_router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[1] / "templates"))
ASSET_VERSION = "f3d"  # doi khi sua file tinh de trinh duyet tai lai (khong dung ban cu trong bo nho dem)

NAV = [  # (khoa, duong dan, ten tren menu)
    ("tong_quan", "/cu/", "Tổng quan"),
    ("cong", "/cu/cong", "Màn hình cổng"),
    ("cong_nhan", "/cu/cong-nhan", "Công nhân"),
    ("to_doi", "/cu/to-doi", "Tổ đội"),
    ("lich_su", "/cu/lich-su", "Lịch sử kiểm tra"),
    ("bang_cong", "/cu/bang-cong", "Bảng công"),
    ("ca_lam", "/cu/ca-lam", "Ca làm"),
    ("cau_hinh_cong", "/cu/cau-hinh-cong", "Cấu hình cổng"),
]


def render(request: Request, name: str, user: User | None, active: str = "", title: str = "", status: int = 200,
           **ctx) -> HTMLResponse:
    settings = request.app.state.settings
    today = ngay_cong(utcnow(), mui_gio(settings["attendance"]))
    return templates.TemplateResponse(request, name, {
        "user": user, "nav": NAV, "active": active, "title": title, "today": today.isoformat(), "v": ASSET_VERSION,
        "web": settings["web"], "min_samples": settings["face"]["min_samples"],
        "max_samples": settings["face"]["max_samples"], **ctx}, status_code=status)


def quan_tri_page(user: User = Depends(page_user)) -> User:
    """Trang giao dien cu: chi quan tri (giao dien cu khong an nut theo quyen)."""
    if user.phai_doi_mat_khau:
        raise HTTPException(403, PHAI_DOI_MAT_KHAU)
    if not la_quan_tri(user):
        raise HTTPException(403, "Bạn không có quyền dùng giao diện cũ (chỉ quản trị)")
    return user


def docs_page(user: User = Depends(page_user)) -> User:
    """/docs, /openapi.json: chi nguoi co quyen sua cau hinh he thong (quan tri)."""
    if user.phai_doi_mat_khau:
        raise HTTPException(403, PHAI_DOI_MAT_KHAU)
    if not co_quyen(user, CAU_HINH):
        raise HTTPException(403, "Bạn không có quyền xem tài liệu API")
    return user


def _safe_next(url: str | None) -> str:
    """Chi cho chuyen toi duong dan trong ung dung (chan chuyen huong ra trang ngoai)."""
    return url if url and url.startswith("/") and not url.startswith("//") else "/cu/"


# ---------- dang nhap ----------
@router.get("", include_in_schema=False)
def old_root():
    return RedirectResponse("/cu/", status_code=307)


@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request, next: str = "/cu/"):
    return render(request, "login.html", None, title="Đăng nhập", next=_safe_next(next), error=None)


@router.post("/login")
def login_submit(request: Request, username: str = Form(...), password: str = Form(...), next: str = Form("/cu/"),
                 db: Session = Depends(get_db)):
    user = authenticate(db, username, password)
    if user is None:
        return render(request, "login.html", None, title="Đăng nhập", next=_safe_next(next), status=401,
                      error="Sai tên đăng nhập hoặc mật khẩu", username=username)
    login_session(request, user)
    return RedirectResponse(_safe_next(next), status_code=303)


@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/cu/login", status_code=303)


# ---------- cac trang ----------
@router.get("/", response_class=HTMLResponse)
def home(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "tong_quan.html", user, "tong_quan", "Tổng quan")


@router.get("/cong", response_class=HTMLResponse)
def gate_screen(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "cong.html", user, "cong", "Màn hình cổng")


@router.get("/cong-nhan", response_class=HTMLResponse)
def workers_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "cong_nhan.html", user, "cong_nhan", "Công nhân")


@router.get("/cong-nhan/{worker_id}", response_class=HTMLResponse)
def worker_page(worker_id: int, request: Request, user: User = Depends(quan_tri_page), db: Session = Depends(get_db)):
    w = db.get(Worker, worker_id)
    if w is None:
        return render(request, "loi.html", user, "cong_nhan", "Không tìm thấy", status=404,
                      message=f"Không có công nhân id={worker_id}.")
    return render(request, "chi_tiet_cong_nhan.html", user, "cong_nhan", f"{w.code} - {w.full_name}", worker=w)


@router.get("/to-doi", response_class=HTMLResponse)
def teams_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "to_doi.html", user, "to_doi", "Tổ đội")


@router.get("/lich-su", response_class=HTMLResponse)
def history_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "lich_su.html", user, "lich_su", "Lịch sử kiểm tra")


@router.get("/bang-cong", response_class=HTMLResponse)
def sheet_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "bang_cong.html", user, "bang_cong", "Bảng công")


@router.get("/bang-cong/thang", response_class=HTMLResponse)
def monthly_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "bang_cong_thang.html", user, "bang_cong", "Bảng công tháng")


@router.get("/ca-lam", response_class=HTMLResponse)
def shift_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "ca_lam.html", user, "ca_lam", "Ca làm")


@router.get("/cau-hinh-cong", response_class=HTMLResponse)
def gate_config_page(request: Request, user: User = Depends(quan_tri_page)):
    return render(request, "cau_hinh_cong.html", user, "cau_hinh_cong", "Cấu hình cổng")


# ---------- thu API (Swagger) ----------
@docs_router.get("/docs", response_class=HTMLResponse)
def docs(user: User = Depends(docs_page)):
    return get_swagger_ui_html(openapi_url="/openapi.json", title="SafeGate API")  # can mang (Swagger tai tu CDN)


@docs_router.get("/openapi.json")
def openapi(request: Request, user: User = Depends(docs_page)):
    return JSONResponse(request.app.openapi())
