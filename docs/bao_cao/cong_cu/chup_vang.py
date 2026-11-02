"""Kiem tra tren trinh duyet that + chup anh "Vang chua co phep" (CSDL demo test_baocao_demo, cong 8013, 1920x1080).
Anh that vao docs/bao_cao/anh; ban lam mo vao kiem_tra_bao_cao (chi xem ban lam mo). Khong dung CSDL that.
Thu tu: 18 -> 19b (chua bam Luu) -> them phep that roi huy (muc hien lai) -> loi backend trong hop -> xac nhan -> 18b -> thang -> mo ngay cong."""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ui_demo"))
from uicheck import ROOT, SET_VALUE, SP, UI

BASE = "http://127.0.0.1:8013"
ui = UI(BASE, ROOT / "docs/bao_cao/anh", SP / "kiem_tra_bao_cao", profile="edge_profile_b3")
ok = True


def kq(ten, dung, chi_tiet=""):
    global ok
    ok = ok and bool(dung)
    print(("  DAT  " if dung else "  LOI  ") + ten + (f" | {chi_tiet}" if chi_tiet else ""), flush=True)


def nav(p, path, ready, t=25):
    p.eval(f"window.history.pushState({{}}, '', {path!r}); window.dispatchEvent(new PopStateEvent('popstate')); true")
    p.wait(ready, t)
    p.eval(SET_VALUE)
    time.sleep(0.6)


def bam(p, sel, text):
    p.eval(f"[...document.querySelectorAll({sel!r})].find(b => b.textContent.trim().includes({text!r})).click()", gesture=True)
    time.sleep(0.5)


def viec():
    return ui.api.get("/api/viec-can-xu-ly").json()


def so_menu(p):
    return p.eval("(() => { const a = document.querySelector('a[href=\"/viec-can-xu-ly\"]'); return a ? a.innerText : '' })()")


def bam_dong(p, ma, ngay_vn, nut):
    """Bam nut trong dong cua cong nhan + ngay."""
    return p.eval(f"""(() => {{ const r = [...document.querySelectorAll('.sg-table tbody tr')]
        .find(x => x.innerText.includes({ma!r}) && x.innerText.includes({ngay_vn!r}) && x.innerText.includes('Vắng cả ngày'));
        if (!r) return false; const b = [...r.querySelectorAll('button')].find(b => (b.title || b.textContent).includes({nut!r}));
        if (!b) return false; b.click(); return true }})()""", gesture=True)


def co_dong(p, ma, ngay_vn):
    return p.eval(f"""[...document.querySelectorAll('.sg-table tbody tr')]
        .some(x => x.innerText.includes({ma!r}) && x.innerText.includes({ngay_vn!r}) && x.innerText.includes('Vắng cả ngày'))""")


def vn(iso):
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


try:
    # --- thoi gian GET /api/viec-can-xu-ly tren du lieu demo ---
    ms = []
    for _ in range(30):
        t = time.perf_counter()
        d = viec()
        ms.append((time.perf_counter() - t) * 1000)
    print(f"GET /api/viec-can-xu-ly (demo, {d['tong']} muc, 30 lan): trung vi {statistics.median(ms):.1f} ms, "
          f"nho nhat {min(ms):.1f}, lon nhat {max(ms):.1f}", flush=True)
    cua = ui.api.get("/api/cau-hinh-web").json()
    print("hom nay:", cua["ngay_hom_nay"], "| cua so:", cua["vang_xet_toi_da_ngay"], flush=True)

    vang = [x for x in d["ds"] if x["loai"] == "vang_khong_phep"]
    print("muc vang:", [(x["ma"], x["ngay"]) for x in vang], flush=True)
    kq("co muc vang tren CSDL demo", len(vang) >= 3, f"{len(vang)} muc")

    p = ui.page(1920, 1080)
    ui.login(p)
    nav(p, "/viec-can-xu-ly", "document.querySelectorAll('.sg-table tbody tr td .pill, .sg-table tbody tr').length > 1")
    time.sleep(0.8)
    nhan = p.eval("[...document.querySelectorAll('.segmented button')].map(b => b.innerText)")
    print("o loc:", nhan, flush=True)
    kq("co o loc Vang chua co phep (n)", any(x == f"Vắng chưa có phép ({len(vang)})" for x in nhan))
    kq("so tren menu dung", str(d["tong"]) in so_menu(p), so_menu(p))
    time.sleep(0.5)
    ui.shot(p, "18_viec_can_xu_ly", True)

    bam(p, ".segmented button", "Vắng chưa có phép")
    so_dong = p.eval("document.querySelectorAll('.sg-table tbody tr').length")
    kq("loc chi con dong vang", so_dong == len(vang), f"{so_dong} dong")
    mo_ta = p.eval("[...document.querySelectorAll('.sg-table tbody tr td:nth-child(4)')].every(t => t.innerText.trim() === 'Vắng cả ngày, chưa có phép')")
    kq("mo ta dung cau", mo_ta)

    x0, x1, x2 = vang[0], vang[1], vang[2]  # x0: them phep roi huy; x1: xac nhan; x2: loi trong hop + mo ngay cong
    # --- 19b: hop Them phep dien san nghi ca ngay + ngay; CHUA bam Luu ---
    kq("bam Them phep", bam_dong(p, x0["ma"], vn(x0["ngay"]), "Thêm phép"))
    p.wait("!!document.querySelector('.modal.show .leave-form')", 10)
    time.sleep(0.6)
    chon = p.eval("document.querySelector('.modal.show .choice.active').innerText")
    ngay_o = p.eval("document.querySelector('.modal.show #p-ngay').value")
    kq("hop Them phep dien san loai", chon == "Nghỉ cả ngày", chon)
    kq("hop Them phep dien san ngay", ngay_o == x0["ngay"], ngay_o)
    ui.shot(p, "19b_them_phep_nghi_ca_ngay", False)

    # --- them phep that -> muc bien mat; huy phep -> muc hien lai (V3, V9) ---
    p.eval(SET_VALUE)
    p.eval("window.__set('#p-ly-do', 'Thử trên CSDL demo: ốm')")
    time.sleep(0.2)
    bam(p, ".modal.show button[type=submit]", "Thêm phép")
    p.wait("!document.querySelector('.modal.show')", 10)
    time.sleep(1)
    kq("them phep: dong bien mat", not co_dong(p, x0["ma"], vn(x0["ngay"])))
    kq("them phep: trang thai nghi_phep", ui.api.get(f"/api/bang-cong/cong-nhan/{x0['worker_id']}/{x0['ngay']}").json()["trang_thai_ngay"] == "nghi_phep")
    pid = ui.api.get("/api/phep", params={"worker_id": x0["worker_id"], "ngay": x0["ngay"]}).json()["ds"][-1]["id"]
    ui.api.post(f"/api/phep/{pid}/huy", json={"ly_do": "Thử trên CSDL demo: huỷ"}).raise_for_status()
    kq("huy phep: muc hien lai", any(x["loai"] == "vang_khong_phep" and x["ngay"] == x0["ngay"] and x["worker_id"] == x0["worker_id"] for x in viec()["ds"]))

    # --- loi backend hien dung cau trong hop: xac nhan qua API truoc, roi bam trong hop dang mo ---
    nav(p, "/viec-can-xu-ly", "document.querySelectorAll('.sg-table tbody tr').length > 1")
    bam(p, ".segmented button", "Vắng chưa có phép")
    kq("bam Xac nhan (x2)", bam_dong(p, x2["ma"], vn(x2["ngay"]), "Xác nhận không phép"))
    p.wait("!!document.querySelector('.modal.show #r-ly-do')", 10)
    tieu_de = p.eval("document.querySelector('.modal.show').innerText")
    kq("tieu de hop dung mau", f"Xác nhận {x2['ho_ten']} vắng không phép ngày {vn(x2['ngay'])}?" in tieu_de)
    kq("o ly do khong bat buoc", "Lý do (không bắt buộc)" in tieu_de)
    ui.api.post("/api/viec-can-xu-ly/xac-nhan-khong-phep", json={"worker_id": x2["worker_id"], "ngay": x2["ngay"]}).raise_for_status()
    bam(p, ".modal.show button[type=submit]", "Xác nhận không phép")
    p.wait("!!document.querySelector('.modal.show .note.bad')", 10)
    loi = p.eval("document.querySelector('.modal.show .note.bad').innerText").strip()
    kq("loi backend hien trong hop", loi == f"Ngày {vn(x2['ngay'])} đã được xác nhận vắng không phép", loi)
    p.eval("[...document.querySelectorAll('.modal.show button')].find(b => b.textContent.trim() === 'Huỷ' || b.textContent.trim() === 'Đóng').click()", gesture=True)
    p.wait("!document.querySelector('.modal.show')", 10)

    # --- xac nhan that tren giao dien (x1): muc bien mat, menu giam, the Tong quan giam ---
    nav(p, "/viec-can-xu-ly", "document.querySelectorAll('.sg-table tbody tr').length > 1")
    time.sleep(0.5)
    truoc = viec()["tong"]
    bam(p, ".segmented button", "Vắng chưa có phép")
    kq("bam Xac nhan (x1)", bam_dong(p, x1["ma"], vn(x1["ngay"]), "Xác nhận không phép"))
    p.wait("!!document.querySelector('.modal.show #r-ly-do')", 10)
    bam(p, ".modal.show button[type=submit]", "Xác nhận không phép")
    p.wait("!document.querySelector('.modal.show')", 10)
    time.sleep(1.2)
    kq("xac nhan: dong bien mat", not co_dong(p, x1["ma"], vn(x1["ngay"])))
    sau = viec()["tong"]
    kq("xac nhan: tong giam 1", sau == truoc - 1, f"{truoc} -> {sau}")
    kq("xac nhan: so tren menu cap nhat", str(sau) in so_menu(p), so_menu(p))
    r = ui.api.get(f"/api/bang-cong/cong-nhan/{x1['worker_id']}/{x1['ngay']}").json()
    kq("xac nhan: van la vang, ngay cong 0", (r["trang_thai_ngay"], r["ngay_cong"]) == ("vang", 0))
    kq("xac nhan: co nhat ky", [n["hanh_dong"] for n in r["nhat_ky"]].count("xac_nhan_vang") == 1)
    ui.shot(p, "18b_sau_xac_nhan_vang", True)

    nav(p, "/", "document.querySelectorAll('.stat-link').length > 0")
    time.sleep(1)
    the = p.eval("document.querySelector('a.stat-link[href=\"/viec-can-xu-ly\"]').innerText")
    kq("the Tong quan cap nhat", str(sau) in the, the.replace("\n", " "))

    # --- bang cong thang: tooltip, khong doi mau ---
    th = x1["ngay"][:7]
    nav(p, "/bang-cong-thang", "document.querySelectorAll('.mcell').length > 0")
    time.sleep(1)
    if th != cua["ngay_hom_nay"][:7]:
        p.eval("document.querySelector('button[aria-label=\"Tháng trước\"]').click()", gesture=True)
        time.sleep(2)
    o = p.eval(f"""(() => {{ const tr = [...document.querySelectorAll('tr')].find(t => t.innerText.includes({x1['ma']!r}) && t.querySelector('.mcell'));
        if (!tr) return null; const tds = [...tr.querySelectorAll('td.mday')]; const c = tds[{int(x1['ngay'][8:])} - 1].querySelector('.mcell');
        const c2 = [...tds].map(t => t.querySelector('.mcell')).find(m => m.className.includes('vang') && !m.title.includes('Đã xác nhận'));
        return {{ cls: c.className, title: c.title, cls_khac: c2 ? c2.className : null }} }})()""")
    print("o thang:", o, flush=True)
    kq("o ngay co tooltip", o and "Đã xác nhận không phép" in o["title"])
    kq("o ngay khong doi mau", o and o["cls_khac"] is not None and o["cls"] == o["cls_khac"])

    # --- Mo ngay cong: sang bang cong ngay, dong mo san, co Them phien ---
    nav(p, "/viec-can-xu-ly", "document.querySelectorAll('.sg-table tbody tr').length > 1")
    x3 = next(x for x in viec()["ds"] if x["loai"] == "vang_khong_phep")
    bam(p, ".segmented button", "Vắng chưa có phép")
    kq("bam Mo ngay cong", bam_dong(p, x3["ma"], vn(x3["ngay"]), "Mở ngày công"))
    p.wait("location.pathname === '/bang-cong' && !!document.querySelector('.expand-body')", 15)
    time.sleep(0.8)
    kq("sang dung ngay + dung nguoi", f"ngay={x3['ngay']}" in p.eval("location.search") and f"cn={x3['worker_id']}" in p.eval("location.search"))
    bam(p, ".expand-body button", "Chấm công thủ công")
    p.wait("!!document.querySelector('.modal.show')", 10)
    time.sleep(0.6)
    kq("co nut Them phien", p.eval("[...document.querySelectorAll('.modal.show button')].some(b => b.textContent.includes('Thêm phiên'))"))

    # --- moi trang khong loi console ---
    for path in ("/", "/cong-nhan", "/to-doi", "/lich-su", "/bang-cong", "/bang-cong-thang", "/viec-can-xu-ly", "/cau-hinh-ca", "/cau-hinh-cong"):
        nav(p, path, "document.readyState === 'complete'")
        time.sleep(0.5)
    loi = ui.errors(p)
    kq("khong loi console", not loi, str(loi[:5]))
    print("KET QUA:", "DAT TAT CA" if ok else "CO LOI", flush=True)
finally:
    ui.close()
