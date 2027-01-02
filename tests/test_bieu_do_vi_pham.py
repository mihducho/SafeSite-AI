"""Test DA6 buoc 5: so vi pham theo ngay cho bieu do 7 ngay, lan thu neu hom nay vi pham tiep, danh sach vi pham cua mot nguoi khong co Báo nhầm.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_bieu_do_vi_pham.py"""
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import vn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete  # noqa: E402
from test_bien_ban import BienBanCase  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT  # noqa: E402

from app.models import SuKienViPham, User, Worker  # noqa: E402

KHONG_DUOC_XEM = "Bạn không có quyền xem sự kiện vi phạm"


class TrongCase(BienBanCase):
    """Nhu BienBanCase nhung chua co su kien nao. Bay gio la 10:00 ngay 20/10/2026, nen 7 ngay la 14/10 den 20/10."""

    def setUp(self):
        super().setUp()
        with self.app.state.db.session() as s:
            s.execute(delete(SuKienViPham))
            s.commit()

    def them(self, *a, anh: bool = False, **kw) -> int:
        return super().them(*a, anh=anh, **kw)


class TheoNgayTest(TrongCase):
    def xem_7(self) -> dict[str, tuple]:
        r = self.client.get("/api/vi-pham/theo-ngay")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([x["ngay"] for x in r.json()["ds"]], [(date(2026, 10, 14) + timedelta(days=i)).isoformat() for i in range(7)])
        return {x["ngay"][-2:]: (x["thieu_bao_ho"], x["nguoi_la"], x["ghi_tay"]) for x in r.json()["ds"]}

    def co(self, **ngay: tuple) -> None:
        """co(n20=(1, 0, 0)): ngay 20 nhu vay, cac ngay con lai bang 0."""
        self.assertEqual(self.xem_7(), {str(n): ngay.get(f"n{n}", (0, 0, 0)) for n in range(14, 21)})

    def test_ngay_khong_co_vi_pham_van_du_bay_cot(self):
        self.co()

    def test_quanh_nua_dem(self):
        """Nua dem Viet Nam la 17:00 UTC cua hom truoc: dem theo ngay UTC thi sai ca bon dong dau."""
        for luc in (vn(20, 0), vn(19, 23, 59, 59), vn(18, 0), vn(14, 0)):
            self.them(luc)
        self.co(n20=(1, 0, 0), n19=(1, 0, 0), n18=(1, 0, 0), n14=(1, 0, 0))
        self.them(vn(13, 23, 59, 59))  # truoc ngay dau tien
        self.them(vn(21, 0))           # ngay mai
        self.co(n20=(1, 0, 0), n19=(1, 0, 0), n18=(1, 0, 0), n14=(1, 0, 0))

    def test_gio_phut_co_phan_le_giay(self):
        self.them(vn(19, 23, 59, 59) + timedelta(microseconds=999999))
        self.co(n19=(1, 0, 0))

    def test_chi_tinh_dung_va_tach_ba_loai(self):
        la = {"loai": "nguoi_la", "worker_id": None, "mon_thieu": []}
        for kw in ({}, {"mon_thieu": ["vest"]}, {"worker_id": None}, la, {"loai": "ghi_tay", "loai_ghi_tay": "hut_thuoc", "mon_thieu": [], "camera_id": None}):
            self.them(vn(17, 9), **kw)
        for kw in ({}, la):  # khong duoc tinh
            self.them(vn(17, 9), trang_thai="bao_nham", **kw)
            self.them(vn(17, 9), trang_thai="cho_xac_minh", **kw)
        for trang_thai in ("cho_xac_minh", "dung"):  # loi nhac khong phai vi pham, du trang thai la gi
            self.them(vn(17, 9), loai="chua_cham_cong", mon_thieu=[], trang_thai=trang_thai)
        self.co(n17=(3, 1, 1))

    def test_xac_minh_xong_thi_doi(self):
        i = self.them(vn(20, 8), trang_thai="cho_xac_minh", nguoi_xac_minh=None, xac_minh_luc=None)
        self.co()
        self.xm(i, "dung")
        self.co(n20=(1, 0, 0))
        self.xm(i, "bao_nham", ly_do="Đang đội mũ")
        self.co()

    def test_sau_vai_tro(self):
        self.them(vn(20, 8))                                                   # Binh, to 1
        self.them(vn(20, 8), worker_id=self.cuong_id)                          # to 2
        self.them(vn(19, 8), worker_id=None)                                   # chua ro ten
        self.them(vn(19, 8), loai="nguoi_la", worker_id=None, mon_thieu=[])
        for vt in (QT, BCH, GS):
            self.dang_nhap(vt)
            self.co(n20=(2, 0, 0), n19=(1, 1, 0))
        self.dang_nhap(TT)
        self.co(n20=(1, 0, 0))
        self.doi(User, self.ids[TT], team_id=None)
        self.co()
        for vt in (NS, BV):
            self.dang_nhap(vt)
            r = self.client.get("/api/vi-pham/theo-ngay")
            self.assertEqual((r.status_code, r.json()["detail"]), (403, KHONG_DUOC_XEM))
        self.assertEqual(TestClient(self.app).get("/api/vi-pham/theo-ngay").status_code, 401)


class LanThuTest(TrongCase):
    def lan(self, ma: int = 200, w: int | None = None):
        return self.goi("GET", f"/lan-thu?cong_nhan_id={w or self.binh_id}", ma)

    def co(self, so: int, muc: str) -> None:
        self.assertEqual(self.lan(), {"cua_so_ngay": 30, "so_da_chot": so, "lan_toi": so + 1, "muc_xu_ly": muc})

    def test_dung_bang_lan_thu_cua_bien_ban_tiep_theo(self):
        for so, muc in enumerate(("nhac_nho", "bao_to_truong", "de_xuat_xu_ly", "de_xuat_xu_ly")):
            self.co(so, muc)
            d = self.lap_chot(vn(20, 9, so))
            self.assertEqual((d["lan_thu"], d["muc_xu_ly"]), (so + 1, muc))

    def test_khong_tinh_ban_nhap_ban_huy_va_ngoai_30_ngay(self):
        bay_gio = vn(20, 10)
        self.lap_chot(bay_gio - timedelta(days=30, seconds=1))
        self.co(0, "nhac_nho")
        self.lap_chot(bay_gio - timedelta(days=30))
        self.co(1, "bao_to_truong")
        self.huy(self.lap_chot(vn(18, 8))["id"])
        self.lap([self.them(vn(19, 8))])
        self.co(1, "bao_to_truong")
        self.assertEqual(self.lan(w=self.cuong_id)["so_da_chot"], 0)

    def test_so_ngay_lay_tu_cau_hinh(self):
        from dataclasses import replace
        self.lap_chot(vn(10, 8))
        self.app.state.bien_ban = replace(self.cd, cua_so_ngay=7)
        self.assertEqual(self.lan(), {"cua_so_ngay": 7, "so_da_chot": 0, "lan_toi": 1, "muc_xu_ly": "nhac_nho"})

    def test_sau_vai_tro(self):
        for vt in (QT, BCH, GS, TT):
            self.dang_nhap(vt)
            self.co(0, "nhac_nho")
            if vt == TT:
                for w in (self.cuong_id, 99999):
                    self.assertEqual(self.lan(403, w), "Công nhân này không thuộc tổ của bạn")
            else:
                self.assertEqual(self.lan(404, 99999), "Không có công nhân id=99999")
        for vt in (NS, BV):
            self.dang_nhap(vt)
            self.assertEqual(self.lan(403), KHONG_DUOC_XEM)
        self.assertEqual(TestClient(self.app).get(f"/api/bien-ban/lan-thu?cong_nhan_id={self.binh_id}").status_code, 401)


class DanhSachMotNguoiTest(TrongCase):
    def test_bo_bao_nham(self):
        giu = [self.them(vn(20, 8, i), trang_thai=tt) for i, tt in enumerate(("dung", "cho_xac_minh", "dung"))]
        for i in range(3):
            self.them(vn(20, 9, i), trang_thai="bao_nham")
        self.them(vn(20, 9), loai="chua_cham_cong", mon_thieu=[], trang_thai="cho_xac_minh")
        self.them(vn(20, 9), worker_id=self.cuong_id)
        q = f"/api/vi-pham?cong_nhan_id={self.binh_id}&so_dong=2"
        het = self.client.get(q).json()
        self.assertEqual((het["tong"], het["so_bao_nham"], het["so_trang"]), (6, 3, 3))
        trang = [self.client.get(f"{q}&bo_bao_nham=true&trang={i}").json() for i in (1, 2)]
        self.assertEqual([(t["tong"], t["so_bao_nham"], t["so_trang"]) for t in trang], [(3, 0, 2)] * 2)  # bo truoc khi chia trang
        self.assertEqual([e["id"] for t in trang for e in t["ds"]], giu[::-1])

    def test_to_truong_hoi_nguoi_to_khac_thi_khong_thay_gi(self):
        self.them(vn(20, 8), worker_id=self.cuong_id)
        self.them(vn(20, 8))
        self.dang_nhap(TT)
        for w, n in ((self.binh_id, 1), (self.cuong_id, 0)):
            self.assertEqual(self.client.get(f"/api/vi-pham?cong_nhan_id={w}&bo_bao_nham=true").json()["tong"], n)
        self.doi(Worker, self.cuong_id, team_id=self.t1)  # chuyen ve to minh thi thay
        self.assertEqual(self.client.get(f"/api/vi-pham?cong_nhan_id={self.cuong_id}&bo_bao_nham=true").json()["tong"], 1)


if __name__ == "__main__":
    unittest.main()
