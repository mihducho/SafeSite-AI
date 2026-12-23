"""Test DA3 muc 5: cap phat do bao ho (app/services/bao_ho.py, bang cap_phat_bao_ho, migration 0004b).

B1 Them lan cap (mac dinh so luong 1, ngay cap hom nay), danh sach moi truoc, lan moi nhat cua cung mon thay lan cu
   (trang thai da_thay), nhat ky he thong them / sua.
B2 Kiem tra du lieu -> 400 dung cau: mon sai, so luong, ngay cap tuong lai, han thay khong sau ngay cap, cong nhan da
   nghi viec.
B3 Quyen: Nhan su, Giam sat an toan them duoc; Ban chi huy chi xem; To truong xem to minh; Bao ve 403.
B4 Viec can xu ly bao_ho_den_han_thay: han trong bao_truoc_ngay ngay toi (vang) / da qua (do); lan cu da thay khong
   tinh; con xa han, khong co han, cong nhan nghi viec khong co muc; theo vai tro va to; Tong quan dem.
B5 Tat co cap_phat_bao_ho.bat -> API 404, khong co muc, /api/cau-hinh-web bao tat.
B6 Viec den han thay: so truy van khong tang theo so cong nhan.
B7 Migration 0004_ho_so_an_toan -> 0004b_cap_phat_bao_ho -> ha xuong -> nang lai (SQLite; MariaDB khi co
   TEST_DATABASE_URL).
"""
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import TEST_DB, add_worker, reset_db  # noqa: E402
from sqlalchemy import event, inspect, select, text  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, PhanQuyenCase  # noqa: E402

from app.db import Database, utcnow  # noqa: E402
from app.models import NhatKyHeThong  # noqa: E402
from app.phien_ban_csdl import ha_cap, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import bao_cao, bao_ho  # noqa: E402


class BaoHoCase(PhanQuyenCase):
    """PhanQuyenCase: to 1 Binh (CN002), to 2 Cuong (CN003), An (CN001) khong to."""

    def setUp(self):
        super().setUp()
        st = self.app.state.settings
        st["cap_phat_bao_ho"] = {"bat": True}
        st["dieu_kien"]["bao_truoc_ngay"] = 30

    def cap(self, worker_id, mon="mu", ngay_cap=None, han_thay=None, status=201, **them):
        body = {"mon": mon, "ngay_cap": (ngay_cap or self.hom_nay).isoformat(),
                "han_thay": han_thay.isoformat() if han_thay else None, **them}
        r = self.client.post(f"/api/cong-nhan/{worker_id}/bao-ho", json=body)
        self.assertEqual(r.status_code, status, r.text)
        return r.json()

    def ds(self, worker_id):
        r = self.client.get(f"/api/cong-nhan/{worker_id}/bao-ho")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["ds"]

    def viec(self, vt=None):
        if vt:
            self.dang_nhap(vt)
        r = self.client.get("/api/viec-can-xu-ly")
        if r.status_code != 200:
            return r.status_code
        return sorted((x["ma"], x["mo_ta"]) for x in r.json()["ds"] if x["loai"] == bao_ho.LOAI_VIEC)


class BaoHoTest(BaoHoCase):
    def test_b1_them_sua_lan_moi_nhat_thay_lan_cu(self):
        hn = self.hom_nay
        self.dang_nhap(NS)
        r = self.client.post(f"/api/cong-nhan/{self.binh_id}/bao-ho", json={"mon": "giay", "co": " 42 "})
        self.assertEqual(r.status_code, 201, r.text)
        g = r.json()
        self.assertEqual((g["ten_mon"], g["co"], g["so_luong"], g["ngay_cap"], g["han_thay"], g["trang_thai"],
                          g["da_ky_nhan"]), ("Giày bảo hộ", "42", 1, hn.isoformat(), None, bao_ho.KHONG_HAN, False))
        cu = self.cap(self.binh_id, "mu", hn - timedelta(days=400), hn - timedelta(days=35))
        self.assertEqual(cu["trang_thai"], bao_ho.QUA_HAN)
        moi = self.cap(self.binh_id, "mu", hn - timedelta(days=5), hn + timedelta(days=360), co="L", so_luong=2,
                       da_ky_nhan=True)
        ds = {x["id"]: x for x in self.ds(self.binh_id)}
        self.assertEqual([x["id"] for x in self.ds(self.binh_id)], [g["id"], moi["id"], cu["id"]])  # moi truoc
        self.assertEqual((ds[cu["id"]]["trang_thai"], ds[cu["id"]]["la_moi_nhat"], ds[cu["id"]]["con_ngay"]),
                         (bao_ho.DA_THAY, False, None))
        self.assertEqual((ds[moi["id"]]["trang_thai"], ds[moi["id"]]["con_ngay"], ds[moi["id"]]["da_ky_nhan"]),
                         (bao_ho.CON_HAN, 360, True))
        r = self.client.patch(f"/api/bao-ho/{moi['id']}", json={"han_thay": (hn + timedelta(days=10)).isoformat()})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual((r.json()["trang_thai"], r.json()["con_ngay"]), (bao_ho.SAP_DEN_HAN, 10))
        r = self.client.patch(f"/api/bao-ho/{moi['id']}", json={"so_luong": None, "ghi_chu": "Thay mũ vỡ"})
        self.assertEqual((r.status_code, r.json()["so_luong"], r.json()["ghi_chu"]), (200, 2, "Thay mũ vỡ"))
        with self.app.state.db.session() as s:
            nk = s.scalars(select(NhatKyHeThong).where(NhatKyHeThong.doi_tuong == bao_ho.DOI_TUONG)
                           .order_by(NhatKyHeThong.id)).all()
            self.assertEqual([x.hanh_dong for x in nk], [bao_ho.THEM] * 3 + [bao_ho.SUA] * 2)
            self.assertEqual(nk[0].gia_tri_moi, f"CN002: Giày bảo hộ cỡ 42 x1, cấp {hn:%d/%m/%Y}")
            self.assertIn("Hạn thay", nk[3].gia_tri_moi)

    def test_b2_kiem_tra_du_lieu_400(self):
        hn = self.hom_nay
        self.dang_nhap(NS)
        url = f"/api/cong-nhan/{self.binh_id}/bao-ho"

        def loi(body):
            r = self.client.post(url, json=body)
            self.assertEqual(r.status_code, 400, r.text)
            return r.json()["detail"]

        self.assertEqual(self.client.post(url, json={"mon": "kinh"}).status_code, 422)  # ngoai danh sach mon
        self.assertEqual(loi({"mon": "mu", "so_luong": 0}), "Số lượng phải từ 1 đến 100")
        self.assertEqual(loi({"mon": "mu", "so_luong": 101}), "Số lượng phải từ 1 đến 100")
        mai = hn + timedelta(days=1)
        self.assertEqual(loi({"mon": "mu", "ngay_cap": mai.isoformat()}), f"Ngày cấp {mai:%d/%m/%Y} ở tương lai")
        self.assertEqual(loi({"mon": "mu", "han_thay": hn.isoformat()}), "Hạn thay phải sau ngày cấp")
        b = self.cap(self.binh_id, "mu", hn - timedelta(days=10))
        r = self.client.patch(f"/api/bao-ho/{b['id']}", json={"han_thay": (hn - timedelta(days=20)).isoformat()})
        self.assertEqual((r.status_code, r.json()["detail"]), (400, "Hạn thay phải sau ngày cấp"))
        self.assertEqual(self.client.patch("/api/bao-ho/999999", json={}).status_code, 404)
        r = self.client.post(f"/api/cong-nhan/{self.an_id}/nghi-viec")
        self.assertEqual(r.status_code, 200, r.text)
        r = self.client.post(f"/api/cong-nhan/{self.an_id}/bao-ho", json={"mon": "mu"})
        self.assertEqual((r.status_code, r.json()["detail"]), (400, "Công nhân đã nghỉ việc, không cấp phát được"))

    def test_b3_quyen(self):
        self.dang_nhap(NS)
        self.cap(self.binh_id)
        self.dang_nhap(GS)
        self.cap(self.cuong_id, "gang_tay")  # giam sat an toan: chung_chi.sua
        self.dang_nhap(BCH)
        self.assertEqual(len(self.ds(self.binh_id)), 1)
        self.cap(self.binh_id, status=403)
        self.dang_nhap(TT)  # to 1: Binh
        self.assertEqual(len(self.ds(self.binh_id)), 1)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.cuong_id}/bao-ho").status_code, 403)
        self.cap(self.binh_id, status=403)
        self.dang_nhap(BV)
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.binh_id}/bao-ho").status_code, 403)
        self.dang_nhap(QT)
        self.assertEqual(len(self.ds(self.cuong_id)), 1)

    def test_b4_viec_den_han_thay(self):
        hn = self.hom_nay
        self.dang_nhap(NS)
        self.cap(self.binh_id, "mu", hn - timedelta(days=300), hn + timedelta(days=10))            # vang
        self.cap(self.binh_id, "ao_phan_quang", hn - timedelta(days=200), hn + timedelta(days=60))  # con xa
        self.cap(self.binh_id, "giay", hn - timedelta(days=100))                                    # khong han
        self.cap(self.cuong_id, "day_dai_an_toan", hn - timedelta(days=400), hn - timedelta(days=3))  # do
        self.cap(self.cuong_id, "gang_tay", hn - timedelta(days=90), hn - timedelta(days=1))        # cu: da thay
        self.cap(self.cuong_id, "gang_tay", hn, hn + timedelta(days=90))
        self.cap(self.an_id, "mu", hn - timedelta(days=300), hn)                                    # hom nay
        mu = f"Mũ bảo hộ: còn 10 ngày đến hạn thay ({hn + timedelta(days=10):%d/%m/%Y})"
        day = f"Dây đai an toàn: quá hạn thay (hạn {hn - timedelta(days=3):%d/%m/%Y})"
        an = f"Mũ bảo hộ: đến hạn thay hôm nay ({hn:%d/%m/%Y})"
        tat_ca = [("CN001", an), ("CN002", mu), ("CN003", day)]
        self.assertEqual(self.viec(), tat_ca)
        muc = {x["ma"]: x for x in self.client.get("/api/viec-can-xu-ly").json()["ds"] if x["loai"] == bao_ho.LOAI_VIEC}
        self.assertEqual((muc["CN002"]["muc"], muc["CN002"]["tab"], muc["CN002"]["han"], muc["CN002"]["ngay"]),
                         ("vang", "bao-ho", (hn + timedelta(days=10)).isoformat(), (hn + timedelta(days=10)).isoformat()))
        self.assertEqual((muc["CN003"]["muc"], muc["CN001"]["muc"]), ("do", "vang"))
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], 3)
        self.assertEqual(self.viec(QT), tat_ca)
        self.assertEqual(self.viec(GS), tat_ca)
        self.assertEqual(self.viec(BCH), tat_ca)
        self.assertEqual(self.viec(TT), [("CN002", mu)])  # to minh
        self.assertEqual(self.viec(BV), 403)
        self.dang_nhap(NS)
        self.assertEqual(self.client.post(f"/api/cong-nhan/{self.an_id}/nghi-viec").status_code, 200)
        self.assertEqual(self.viec(), [("CN002", mu), ("CN003", day)])  # chi cong nhan dang lam
        self.cap(self.binh_id, "mu", hn, hn + timedelta(days=365))  # cap moi -> muc cu bien mat
        self.assertEqual(self.viec(), [("CN003", day)])

    def test_b5_tat_co(self):
        self.dang_nhap(NS)
        b = self.cap(self.binh_id, "mu", self.hom_nay - timedelta(days=300), self.hom_nay + timedelta(days=5))
        self.assertEqual(self.client.get("/api/cau-hinh-web").json()["cap_phat_bao_ho"], {"bat": True})
        self.app.state.settings["cap_phat_bao_ho"]["bat"] = False
        for method, path, body in (("GET", f"/api/cong-nhan/{self.binh_id}/bao-ho", None),
                                   ("POST", f"/api/cong-nhan/{self.binh_id}/bao-ho", {"mon": "mu"}),
                                   ("PATCH", f"/api/bao-ho/{b['id']}", {"so_luong": 3})):
            with self.subTest(path=path):
                r = self.client.request(method, path, json=body)
                self.assertEqual((r.status_code, r.json()["detail"]), (404, "Chức năng cấp phát đồ bảo hộ đang tắt"))
        self.assertEqual(self.viec(), [])
        self.assertEqual(self.client.get("/api/cau-hinh-web").json()["cap_phat_bao_ho"], {"bat": False})
        del self.app.state.settings["cap_phat_bao_ho"]  # thieu khoi = tat
        self.assertEqual(self.client.get(f"/api/cong-nhan/{self.binh_id}/bao-ho").status_code, 404)


class TruyVanBaoHoTest(unittest.TestCase):
    """B6: so truy van cua viec_den_han_thay khong tang theo so cong nhan."""

    def dem(self, n: int) -> int:
        db = Database("sqlite:///:memory:")
        db.create_all()
        self.addCleanup(db.engine.dispose)
        hn = date(2026, 10, 6)
        with db.session() as s:
            for i in range(n):
                w = add_worker(s, f"CN{i:03d}", f"Người {i}", n_samples=0)
                for mon in ("mu", "giay"):
                    s.add(bao_ho.CapPhatBaoHo(worker_id=w.id, mon=mon, so_luong=1, ngay_cap=hn - timedelta(days=300),
                                              han_thay=hn + timedelta(days=5), da_ky_nhan=False))
            s.commit()
            so = []
            event.listen(db.engine, "before_cursor_execute", lambda *a, **k: so.append(1))
            ds = bao_ho.viec_den_han_thay(s, {"bao_truoc_ngay": 30}, hn)
            self.assertEqual(len(ds), 2 * n)
            return len(so)

    def test_b6_so_truy_van_co_dinh(self):
        self.assertEqual(self.dem(5), self.dem(50))
        self.assertLessEqual(self.dem(5), 2)


class MigrationBaoHoMixin:
    """B7: 0004 -> 0004b -> 0004 -> 0004b (ghi ro ma hai dau, khong dung head)."""
    url: str

    def test_b7_migration_0004b_len_xuong(self):
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        nang_cap(db, "0004_ho_so_an_toan")
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO workers (code, full_name, status, created_at, ngay_vao_lam, nhom_huan_luyen, "
                           "kham_6_thang) VALUES ('CN001', 'An', 'dang_lam', '2026-12-01 00:00:00', '2026-12-01', 4, 0)"))
        nang_cap(db, "0004b_cap_phat_bao_ho")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0004b_cap_phat_bao_ho")
        insp = inspect(db.engine)
        self.assertIn("cap_phat_bao_ho", insp.get_table_names())
        self.assertEqual({f["name"] for f in insp.get_foreign_keys("cap_phat_bao_ho")},
                         {"fk_cap_phat_bao_ho_worker_id", "fk_cap_phat_bao_ho_nguoi_tao"})
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO cap_phat_bao_ho (worker_id, mon, so_luong, ngay_cap, da_ky_nhan, tao_luc) "
                           "VALUES (1, 'mu', 1, '2026-12-01', 0, '2026-12-01 00:00:00')"))
            self.assertEqual(c.execute(text("SELECT count(*) FROM workers")).scalar(), 1)
        ha_cap(db, "0004_ho_so_an_toan")
        self.assertEqual(phien_ban_hien_tai(db.engine), "0004_ho_so_an_toan")
        self.assertNotIn("cap_phat_bao_ho", inspect(db.engine).get_table_names())
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT code FROM workers")).scalars().all(), ["CN001"])
        nang_cap(db, "0004b_cap_phat_bao_ho")
        with db.engine.begin() as c:
            self.assertEqual(c.execute(text("SELECT count(*) FROM cap_phat_bao_ho")).scalar(), 0)


class SQLiteMigrationBaoHoTest(MigrationBaoHoMixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "b7.db").as_posix()


@unittest.skipIf(TEST_DB.startswith("sqlite"), "B7 tren MariaDB chi chay khi TEST_DATABASE_URL tro toi MariaDB")
class MariaDBMigrationBaoHoTest(MigrationBaoHoMixin, unittest.TestCase):
    def setUp(self):
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)
        self.url = TEST_DB


if __name__ == "__main__":
    unittest.main()
