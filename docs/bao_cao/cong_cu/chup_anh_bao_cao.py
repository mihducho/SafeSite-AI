"""Chup anh giao dien cho bao cao (may chu demo cong 8013, CSDL test_baocao_demo). Co 1920x1080, PNG.
Anh that -> docs/bao_cao/anh/ (gitignore, co mat nguoi), ban lam mo -> scratchpad/kiem_tra_bao_cao/.
Trinh tu: dang ky mat A (CN001) bang anh -> video cua B (chua dang ky) = nguoi la -> dang ky mat B (CN002) -> video ngoai gio ->
ca tam bao quanh gio hien tai -> cac video khong dat, nhieu nguoi, dat -> cac trang quan ly -> tra lai ca mac dinh."""
import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import cv2
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ui_demo"))
from uicheck import ROOT, SET_VALUE, SP, UI  # noqa: E402

from src.config import load_settings  # noqa: E402
from src.face.enroll import check_enroll_face  # noqa: E402
from src.face.face_detector import face_detector_from_settings  # noqa: E402

BASE = "http://127.0.0.1:8013"
OUT = ROOT / "docs/bao_cao/anh"
GOC = OUT / "luot_goc"
V = "data/raw/cong_gia_v1"
TZ = ZoneInfo("Asia/Ho_Chi_Minh")
W, H = 1920, 1080
CA = {"name": "Ca hành chính", "start_time": "07:00", "end_time": "17:00", "break_start": "11:30", "break_minutes": 60,
      "grace_minutes": 5, "early_checkin_minutes": 60, "phut_chong_trung": 10, "ngay_nghi_tuan": ["chu_nhat"]}
ANH_DK = {"CN001": ["thieu_ca_hai_01", "thieu_mu_01", "thieu_ao_01", "du_do_01", "mu_luoi_trai_01"],
          "CN002": ["thieu_ca_hai_02", "thieu_ao_03", "ao_cam_01", "mu_trang_01", "ao_xanh_01"]}
ui = UI(BASE, OUT, SP / "kiem_tra_bao_cao", profile="edge_profile_b3")
report, su_kien, dang_ky = [], [], {}
GOC.mkdir(parents=True, exist_ok=True)


def src(name):
    ui.api.patch("/api/cong", json={"camera_source": f"{V}/{name}.mp4", "khoi_dong_lai": True}).raise_for_status()


def nav(p, path, ready, timeout=25):
    p.eval(f"window.history.pushState({{}}, '', {path!r}); window.dispatchEvent(new PopStateEvent('popstate')); true")
    p.wait(ready, timeout)
    p.eval(SET_VALUE)


def click(p, selector, text):
    p.eval(f"[...document.querySelectorAll({selector!r})].find(b => b.textContent.trim().includes({text!r})).click()", gesture=True)


def shot(p, name, full=False, wait=1.0):
    time.sleep(wait)
    hscroll = p.eval("document.documentElement.scrollWidth > window.innerWidth + 1")
    errs = ui.errors(p)
    p.logs.clear()
    ui.shot(p, name, full)
    report.append({"anh": name, "cuon_ngang": hscroll, "loi": errs})
    ui.say(f"{name}: cuon ngang={hscroll} loi={errs or '-'}")


def close_modal(p):
    p.eval("document.querySelector('.modal.show .btn-close')?.click(); true", gesture=True)
    p.wait("!document.querySelector('.modal.show')", 10)


def row_menu(p, code, item):
    p.eval(f"""(() => {{ const r = [...document.querySelectorAll('table.day-table tbody tr')].find(t => t.innerText.includes({code!r}));
      [...r.querySelectorAll('.dropdown-item')].find(b => b.textContent.includes({item!r})).click(); return true }})()""", gesture=True)


def anh_dang_ky(ma):
    """Lay 1 khung ro mat (dung dieu kien dang ky) tu moi video trong danh sach, chi trong bo nho."""
    s = load_settings()["face"]
    fd = face_detector_from_settings(s)
    out = []
    for name in ANH_DK[ma]:
        cap = cv2.VideoCapture(str(ROOT / V / f"{name}.mp4"))
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for i in np.linspace(0, n - 1, 15).astype(int):
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(i))
            ok, fr = cap.read()
            if ok and check_enroll_face(fd.detect(fr).rows, s["enroll_min_score"], s["min_face_px"])[0] is not None:
                out.append((f"{name}_khung{i}.jpg", cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()))
                break
        cap.release()
    return out


def dang_ky_anh(ma, wid):
    files = [("files", (n, b, "image/jpeg")) for n, b in anh_dang_ky(ma)]
    r = ui.api.post(f"/api/cong-nhan/{wid}/mau-mat/tai-len", files=files).json()
    dang_ky[ma] = {"so_anh": len(files), "so_mau": r["so_mau"], "ket_qua": [{"ten": x["ten"], "ok": x["ok"], "ly_do": x["ly_do"]} for x in r["ket_qua"]]}
    ui.say(f"   dang ky {ma}: {len(files)} anh -> {r['so_mau']} mau; {[x['ly_do'] for x in r['ket_qua'] if not x['ok']] or 'tat ca dat'}")


try:
    ui.api.patch("/api/ca-lam", json=CA).raise_for_status()
    src("trong_01")
    ws = {w["code"]: w for w in ui.api.get("/api/cong-nhan").json()["ds"]}
    p = ui.page(W, H)

    p.goto(BASE + "/favicon.svg")
    p.eval("fetch('/api/dang-xuat', {method: 'POST'}).then(r => r.status)")
    p.goto(BASE + "/login", "!!document.getElementById('username')")
    shot(p, "01_dang_nhap", wait=2)
    ui.login(p)

    dang_ky_anh("CN001", ws["CN001"]["id"])

    # ── man hinh cong ──
    g = ui.page(W, H)
    ui.login(g, "/man-hinh-cong")
    g.wait("!!document.querySelector('.gs')", 15)
    g.eval("""window.__ev = []; (() => { const w = new WebSocket(`ws://${location.host}/ws/events`);
      w.onmessage = e => { const x = JSON.parse(e.data); if (x.loai === 'luot') window.__ev.push(x) } })(); true""")
    g.eval("document.dispatchEvent(new PointerEvent('pointerdown', {bubbles: true})); true", gesture=True)
    shot(g, "03_cong_cho", wait=4)

    def gate(video, pred, name=None, luu=None, timeout=90, dang_kiem_tra=None):
        n0 = g.eval("window.__ev.length")
        src(video)
        if dang_kiem_tra:
            g.wait("!!document.querySelector('.gs-box.kiem-tra')", timeout)
            shot(g, dang_kiem_tra, wait=0.1)
        ev = g.wait(f"(() => {{ const e = window.__ev.slice({n0}).filter(e => {pred}); return e.length ? e[e.length - 1] : null }})()", timeout)
        if name:
            shot(g, name, wait=1.0)
        ct = ui.api.get(f"/api/luot/{ev['id']}").json()
        su_kien.append({"video": video, "anh_bao_cao": name, "anh_luot": luu, "mau": ev["mau"], "ket_qua": ev["ket_qua"], "thieu": ev["thieu"],
                        "hanh_dong": ev["hanh_dong"], "ly_do_ghi": ev["ly_do_ghi"], "thong_bao": ev["thong_bao"], "thong_bao_phu": ev.get("thong_bao_phu"),
                        "trang_thai_mat": ev["trang_thai_mat"], "diem": ev["diem"], "cong_nhan": (ev["cong_nhan"] or {}).get("ma"),
                        "gio": ev["gio"], "chi_tiet": {k: (ct.get("chi_tiet") or {}).get(k) for k in ("ty_le_khung_nhieu_mat", "so_khung", "so_khung_co_mat", "rong_mat_px", "nhan_dien", "ly_do")}})
        ui.say(f"   {video}: {ev['mau']} | {ev['ket_qua']} | {ev['hanh_dong']} | mat {ev['trang_thai_mat']} {ev['diem']} | {ev['thong_bao']}")
        if luu and ev.get("anh"):
            (GOC / f"{luu}.jpg").write_bytes(ui.api.get(ev["anh"]).content)
        return ev

    # B chua dang ky: nguoi la (trong mau chi co A)
    gate("ao_cam_01", "e.trang_thai_mat === 'KHONG_NHAN_RA'", "07_cong_chua_nhan_dien_vang", "luot_06_nguoi_la")
    src("trong_01")
    dang_ky_anh("CN002", ws["CN002"]["id"])

    # dang sau gio ket thuc ca mac dinh (ca 07:00-17:00) -> het gio vao ca
    now = datetime.now(TZ)
    if now.hour >= 17:
        gate("du_do_02", "e.ly_do_ghi === 'ngoai_gio_vao'", "09_cong_ngoai_gio")
    else:
        ui.api.patch("/api/ca-lam", json={**CA, "start_time": (now + timedelta(hours=3)).strftime("%H:%M"), "end_time": "23:00",
                                          "break_start": "22:00", "early_checkin_minutes": 60}).raise_for_status()
        gate("du_do_02", "e.ly_do_ghi === 'ngoai_gio_vao'", "09_cong_ngoai_gio")

    # ca tam bao quanh gio hien tai, chong quet trung 1 phut (chi de chup, CSDL demo)
    now = datetime.now(TZ)
    bd, nghi, kt = now + timedelta(minutes=10), now + timedelta(minutes=60), now + timedelta(minutes=120)
    ui.api.patch("/api/ca-lam", json={**CA, "start_time": bd.strftime("%H:%M"), "end_time": kt.strftime("%H:%M"), "break_start": nghi.strftime("%H:%M"),
                                      "break_minutes": 15, "phut_chong_trung": 1}).raise_for_status()
    src("trong_01")
    time.sleep(2)
    ME = "e.cong_nhan && e.cong_nhan.ma === 'CN001'"
    gate("thieu_mu_01", ME + " && e.mau === 'do'", "06_cong_khong_dat_do", "luot_02_thieu_mu")
    gate("mu_luoi_trai_01", ME, None, "luot_04_mu_luoi_trai")
    gate("hai_nguoi_canhnhau_01", "e.ket_qua === 'NHIEU_NGUOI'", "08_cong_nhieu_nguoi")
    gate("hai_nguoi_dungsau_01", "e.ket_qua === 'NHIEU_NGUOI'", None, "luot_05_hai_nguoi_truoc_sau")
    gate("non_la_01", "e.cong_nhan && e.cong_nhan.ma === 'CN002'", None, "luot_03_non_la")
    src("trong_01")
    time.sleep(load_settings()["web"]["gate_result_seconds"] + 2)  # het thoi gian hien ket qua cu thi moi thay "dang kiem tra"
    gate("du_do_01", ME + " && e.hanh_dong === 'ghi_vao'", "05_cong_dat_xanh", "luot_01_du_do", dang_kiem_tra="04_cong_dang_kiem_tra")
    t_vao = datetime.now(TZ)
    src("trong_01")
    cho = (t_vao + timedelta(seconds=68) - datetime.now(TZ)).total_seconds()
    if cho > 0:
        ui.say(f"   cho {cho:.0f} s qua khoang chong quet trung")
        time.sleep(cho)
    gate("du_do_03", ME + " && e.hanh_dong === 'ghi_ra'")
    gate("mu_trang_01", "e.cong_nhan && e.cong_nhan.ma === 'CN002'")
    src("trong_01")

    # ── cac trang quan ly ──
    nav(p, "/", "document.readyState === 'complete'")
    shot(p, "02_tong_quan", wait=3.5)
    nav(p, "/cong-nhan", "document.querySelectorAll('table tbody tr').length >= 3")
    shot(p, "10_cong_nhan_danh_sach", wait=1.5)

    src("thieu_ca_hai_01")
    nav(p, f"/cong-nhan/{ws['CN001']['id']}", "!!document.querySelector('img.portrait') && document.querySelectorAll('.face img').length > 0")
    shot(p, "11_chi_tiet_cong_nhan_khuon_mat", full=True, wait=5)
    src("trong_01")
    time.sleep(4)
    nav(p, f"/cong-nhan/{ws['CN003']['id']}", "!!document.querySelector('img.portrait')")
    time.sleep(3)
    click(p, "button", "Chụp mẫu")
    p.wait("!!document.querySelector('.note.bad')", 25)
    shot(p, "12_dang_ky_mat_loi", full=True, wait=1)

    nav(p, "/lich-su", "document.querySelectorAll('table tbody tr.clickable').length > 0")
    shot(p, "13_lich_su_kiem_tra", wait=2.5)
    p.eval("document.querySelector('table tbody tr.clickable').click()", gesture=True)
    p.wait("!!document.querySelector('.modal.show img')", 15)
    shot(p, "14_chi_tiet_luot", wait=2.5)
    close_modal(p)

    nav(p, f"/bang-cong?ngay=2026-10-22&cn={ws['CN001']['id']}", "!!document.querySelector('tr.expand-row')")
    shot(p, "15_bang_cong_ngay_mo_rong_phien", wait=2)

    nav(p, "/bang-cong?ngay=2026-10-30", "document.querySelectorAll('table.day-table tbody tr').length >= 3 && document.body.innerText.includes('CN002')")
    time.sleep(1.5)
    row_menu(p, "CN002", "Chấm công thủ công")
    p.wait("!!document.querySelector('.modal.show .seg-list')", 15)
    p.eval(SET_VALUE)
    click(p, ".modal.show button", "Nhập giờ ra")
    p.wait("!!document.querySelector('.modal.show #m-reason')", 10)
    p.eval("__set('#m-out', '17:00') && __set('#m-reason', 'Quên quét ra, tổ trưởng xác nhận ra lúc 17:00')")
    shot(p, "16_cham_cong_thu_cong", wait=0.8)
    close_modal(p)

    nav(p, "/bang-cong?ngay=2026-10-06", "document.querySelectorAll('table.day-table tbody tr').length >= 3 && document.body.innerText.includes('CN003')")
    time.sleep(1.5)
    row_menu(p, "CN003", "Nhật ký sửa")
    p.wait("!!document.querySelector('.modal.show') && document.querySelector('.modal.show').innerText.includes('Huỷ phiên thêm nhầm')", 15)
    shot(p, "17_nhat_ky_sua", wait=1)
    close_modal(p)

    nav(p, "/viec-can-xu-ly", "[...document.querySelectorAll('button')].some(b => b.textContent.includes('Thêm phép'))")
    shot(p, "18_viec_can_xu_ly", wait=1.5)
    click(p, "table button", "Thêm phép")
    p.wait("!!document.querySelector('.modal.show #p-ly-do')", 10)
    p.eval(SET_VALUE)
    p.eval("__set('#p-ly-do', 'Có giấy xác nhận của tổ trưởng')")
    shot(p, "19_them_phep", wait=0.8)
    close_modal(p)

    nav(p, "/bang-cong-thang", "document.querySelectorAll('table.month tbody tr').length > 0")
    p.eval("document.querySelector('[aria-label=\"Tháng trước\"]').click()", gesture=True)
    p.wait("document.body.innerText.includes('Tháng 10/2026') && document.querySelectorAll('.mcell.du').length > 20", 20)
    shot(p, "20_bang_cong_thang", wait=1.5)
    r = ui.api.get("/api/bang-cong/thang/excel", params={"thang": "2026-10"})
    r.raise_for_status()
    (OUT / "21_file_excel.xlsx").write_bytes(r.content)

    # tra lai ca mac dinh de chup trang cau hinh
    ui.api.patch("/api/ca-lam", json=CA).raise_for_status()
    nav(p, "/cau-hinh-ca", "!!document.querySelector('#s-start') && document.querySelector('#s-start').value === '07:00'")
    shot(p, "22_cau_hinh_ca", full=True, wait=1.5)
    src("du_do_01")
    nav(p, "/cau-hinh-cong", "document.readyState === 'complete'")
    shot(p, "23_cau_hinh_cong", full=True, wait=5)
    src("trong_01")
finally:
    (HERE / "su_kien_cong.json").write_text(json.dumps({"bao_cao_anh": report, "su_kien": su_kien, "dang_ky": dang_ky}, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        ui.api.patch("/api/ca-lam", json=CA)
    finally:
        ui.close()

print(f"{len(report)} anh | cuon ngang: {[r['anh'] for r in report if r['cuon_ngang']] or 'khong'} | loi: {[r['anh'] for r in report if r['loi']] or 'khong'}")
