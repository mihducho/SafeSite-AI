"""Tao CSDL DEMO RIENG cho anh chup bao cao: CSDL test_baocao_demo tren cung may chu MariaDB (KHONG dung CSDL safegate).
Du lieu thang 10/2026 sinh bang lop San cua scripts/kich_ban_cham_cong.py: moi luot di qua DUNG ham nghiep vu cua ung dung
(xu_ly_luot, cham_thu_cong, them_phien, huy_phien, them_phep, danh_dau_thieu_gio_ra) voi thoi diem gia lap, khong co anh.
Vector o buoc nay la vector gia cua kich ban; xong thi xoa het, buoc sau (chup_anh_bao_cao.py) dang ky mat that bang anh.
Mat khau admin lay tu .env, khong in."""
import sys
from datetime import date, time
from pathlib import Path

ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from sqlalchemy import create_engine, delete, select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

import kich_ban_cham_cong as kb  # noqa: E402
from app.auth import hash_password  # noqa: E402
from app.config import load_app_config  # noqa: E402
from app.models import FaceSample, Gate, Team  # noqa: E402
from app.services import cham_cong, phep  # noqa: E402
from src.zone.zone import load_gate  # noqa: E402

DB = "test_baocao_demo"
assert DB.startswith("test_")  # chot chan: khong bao gio xoa nham CSDL that
cfg = load_app_config()
url = make_url(cfg.database_url)
with create_engine(url.set(database=None)).connect() as c:
    c.execute(text(f"DROP DATABASE IF EXISTS {DB}"))
    c.execute(text(f"CREATE DATABASE {DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
demo_url = url.set(database=DB).render_as_string(hide_password=False)
ATT, vn = kb.ATT, kb.vn
kb.SETTINGS["face"]["recognizer"] = "sface"  # vector gia cua kich ban co 128 chieu nhu SFace, khac mo hinh dang dung (512 chieu)
AN, BINH, CUONG = "CN001", "CN002", "CN003"
VAO_LAM = date(2026, 10, 1)


def lam(k, ma, d, i, vao=None, ra=None, trua=True):
    """Ngay binh thuong: vao, ra an trua 11:31, vao lai 12:28, ra."""
    vao = vao or (6, 50 + (d.day * 7 + i * 3) % 9)
    ra = ra or (17, (d.day * 5 + i * 2) % 9)
    k.luot(vn(*vao, ngay=d), ma=ma, in_ra=False)
    if trua:
        k.luot(vn(11, 31, ngay=d), ma=ma, in_ra=False)
        k.luot(vn(12, 28, ngay=d), ma=ma, in_ra=False)
    k.luot(vn(*ra, ngay=d), ma=ma, in_ra=False)


def phep_(k, ma, n, loai, ly_do, **kw):
    d = date(2026, 10, n)
    return phep.them_phep(k.s, k.worker(ma), d, loai, ly_do, k.admin, ATT, now=vn(6, 0, ngay=d), **kw)


with kb.San(demo_url) as k:
    k.admin.username, k.admin.password_hash = cfg.admin_username, hash_password(cfg.admin_password)
    teams = [Team(name="Tổ cốp pha", contractor="Nhà thầu phụ A", leader_name="Tổ trưởng cốp pha"),
             Team(name="Tổ cốt thép", contractor="Nhà thầu phụ B", leader_name="Tổ trưởng cốt thép")]
    k.s.add_all(teams)
    k.s.add(Gate(name="Cổng chính", camera_source="data/raw/cong_gia_v1/trong_01.mp4",
                 zone=load_gate(cfg.settings["paths"]["gates_file"], "cong_gia_v1")["zone"], rotate=0, required_ppe=None))
    k.s.commit()
    tao = vn(8, 0, ngay=VAO_LAM)
    for ma, ten, to, nghe in ((AN, "Nguyễn Văn An", 0, "Thợ cốp pha"), (BINH, "Trần Thị Bình", 0, "Thợ cốp pha"),
                              (CUONG, "Lê Văn Cường", 1, "Thợ cốt thép")):
        w = k.cong_nhan(ma, ten, tao_luc=tao)
        w.team_id, w.trade, w.consent_by = teams[to].id, nghe, k.admin.id
    k.s.commit()

    # phep tao truoc ngay (phep ve som 27/10 co tinh cong, ra ngoai 23/10 tinh cong mac dinh)
    phep_(k, AN, 9, "nghi_ca_ngay", "Việc gia đình")
    phep_(k, AN, 15, "di_muon", "Đưa con đi khám", den_gio=time(7, 30))
    phep_(k, AN, 23, "ra_ngoai_cong_viec", "Đi mua vật tư cho công trường", tu_gio=time(8, 15), den_gio=time(9, 0))
    phep_(k, AN, 27, "ve_som", "Đi họp phụ huynh", tu_gio=time(16, 0), tinh_cong=True)
    phep_(k, BINH, 16, "ve_som", "Khám sức khoẻ định kỳ", tu_gio=time(15, 0))
    phep_(k, CUONG, 16, "nghi_ca_ngay", "Nghỉ ốm")

    VANG = {AN: {7, 21}, BINH: {9}, CUONG: {14, 28}}
    NGHI_PHEP = {AN: {9}, CUONG: {16}}
    for n in range(1, 32):
        d = date(2026, 10, n)
        if d.weekday() == 6:  # chu nhat: nghi tuan
            continue
        for i, ma in enumerate((AN, BINH, CUONG)):
            if n in VANG[ma] or n in NGHI_PHEP.get(ma, ()):
                continue
            if ma == AN and n == 5:
                lam(k, ma, d, i, vao=(7, 12))  # muon 12 phut: duoi nguong giai trinh
            elif ma == AN and n == 13:
                lam(k, ma, d, i, vao=(7, 24))  # muon khong phep -> Viec can xu ly
            elif ma == AN and n == 15:
                lam(k, ma, d, i, vao=(7, 26))  # muon co phep
            elif ma == AN and n in (22, 23):  # ra ngoai 08:15-09:00: 22/10 khong phep, 23/10 co phep cong viec
                k.luot(vn(7, 0, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(8, 15, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(9, 0, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(17, 1, ngay=d), ma=ma, in_ra=False)
            elif ma == AN and n == 27:
                lam(k, ma, d, i, ra=(16, 0))  # ve som co phep co tinh cong
            elif ma == AN and n == 28:
                k.luot(vn(6, 50, ngay=d), kb.KHONG_DAT, ma=ma, in_ra=False)  # thieu mu -> chua ghi cong, doi mu roi quet lai
                lam(k, ma, d, i, vao=(6, 53))
            elif ma == BINH and n == 14:
                lam(k, ma, d, i, ra=(15, 10))  # ve som khong phep -> Viec can xu ly
            elif ma == BINH and n == 16:
                lam(k, ma, d, i, ra=(15, 2))  # ve som co phep
            elif ma == BINH and n == 19:  # quen quet ca ngay -> can bo cham tay
                k.tay_ngay(BINH, d, time(7, 0), time(17, 0), "Quên quét cả ngày, tổ trưởng xác nhận", now=vn(18, 0, ngay=d))
            elif ma == BINH and n == 20:
                lam(k, ma, d, i, vao=(7, 35))  # muon khong phep -> Viec can xu ly
            elif ma == BINH and n == 26:  # ra an trua 11:30, 14:00 moi vao lai
                k.luot(vn(7, 0, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(11, 30, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(14, 0, ngay=d), ma=ma, in_ra=False)
                k.luot(vn(17, 0, ngay=d), ma=ma, in_ra=False)
            elif ma == BINH and n == 30:
                k.luot(vn(6, 58, ngay=d), ma=ma, in_ra=False)  # quen quet ra -> tac vu nen danh dau thieu gio ra
                k.quet_thieu(vn(21, 5, ngay=d))
            elif ma == CUONG and n == 12:  # thieu gio ra, hom sau can bo nhap gio ra
                k.luot(vn(6, 55, ngay=d), ma=ma, in_ra=False)
                k.quet_thieu(vn(21, 5, ngay=d))
                k.tay_ngay(CUONG, d, None, time(17, 0), "Camera cổng lỗi lúc ra về, tổ trưởng xác nhận",
                           now=vn(7, 30, ngay=date(2026, 10, 13)))
            elif ma == CUONG and n == 6:  # sua gio vao, them nham 1 phien roi huy (3 dong nhat ky)
                lam(k, ma, d, i)
                k.tay_ngay(CUONG, d, time(7, 0), None, "Đứng ngoài vùng kiểm tra, tổ trưởng xác nhận vào 07:00", now=vn(18, 0, ngay=d))
                w = k.worker(CUONG)
                seg = cham_cong.them_phien(k.s, w, d, time(18, 0), time(18, 30), "Thêm nhầm ngày", k.admin, ATT, now=vn(18, 40, ngay=d))
                cham_cong.huy_phien(k.s, seg, "Huỷ phiên thêm nhầm", k.admin, ATT, now=vn(18, 45, ngay=d))
            else:
                lam(k, ma, d, i)
    # xoa vector gia cua kich ban: mau that dang ky o buoc sau
    k.s.execute(delete(FaceSample))
    k.s.commit()
    n_luot = k.s.scalar(text("select count(*) from ppe_checks"))
    n_cong = k.s.scalar(text("select count(*) from attendance"))
    n_phien = k.s.scalar(text("select count(*) from attendance_segments"))
    print(f"Da tao CSDL {DB}: {n_luot} luot gia lap, {n_cong} dong cong, {n_phien} phien, "
          f"{k.s.scalar(text('select count(*) from nhat_ky_cham_cong'))} dong nhat ky, {k.s.scalar(text('select count(*) from phep'))} phep")
