"""Chup lai 11, 12, 23 sau khi da tra ca mac dinh (o Ca lam hien 07:00-17:00)."""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ui_demo"))
from uicheck import ROOT, SET_VALUE, SP, UI
BASE = "http://127.0.0.1:8013"; V = "data/raw/cong_gia_v1"
ui = UI(BASE, ROOT / "docs/bao_cao/anh", SP / "kiem_tra_bao_cao", profile="edge_profile_b3")
def src(n): ui.api.patch("/api/cong", json={"camera_source": f"{V}/{n}.mp4", "khoi_dong_lai": True}).raise_for_status()
def nav(p, path, ready, t=25):
    p.eval(f"window.history.pushState({{}}, '', {path!r}); window.dispatchEvent(new PopStateEvent('popstate')); true"); p.wait(ready, t); p.eval(SET_VALUE)
try:
    print("ca:", {k: ui.api.get("/api/ca-lam").json()[k] for k in ("start_time", "end_time", "phut_chong_trung")})
    ws = {w["code"]: w for w in ui.api.get("/api/cong-nhan").json()["ds"]}
    p = ui.page(1920, 1080); ui.login(p)
    src("thieu_ca_hai_01")
    nav(p, f"/cong-nhan/{ws['CN001']['id']}", "!!document.querySelector('img.portrait') && document.querySelectorAll('.face img').length > 0")
    time.sleep(5); ui.shot(p, "11_chi_tiet_cong_nhan_khuon_mat", True)
    src("trong_01"); time.sleep(4)
    nav(p, f"/cong-nhan/{ws['CN003']['id']}", "!!document.querySelector('img.portrait')"); time.sleep(3)
    p.eval("[...document.querySelectorAll('button')].find(b => b.textContent.trim().includes('Chụp mẫu')).click()", gesture=True)
    p.wait("!!document.querySelector('.note.bad')", 25); time.sleep(1)
    print(p.eval("document.querySelector('.note.bad').innerText")); ui.shot(p, "12_dang_ky_mat_loi", True)
    src("du_do_01"); nav(p, "/cau-hinh-cong", "document.readyState === 'complete'"); time.sleep(5); ui.shot(p, "23_cau_hinh_cong", False)
    src("trong_01")
finally:
    ui.close()
