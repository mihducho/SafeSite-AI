"""Test nghiem thu "Vang chua co phep" (V1-V12) - docs/LOGIC_CHAM_CONG.md muc 12.3, 14.2.
Ca mau: 07:00-17:00, nghi tuan Chu nhat, thoi diem gia lap nhu T1-T25. Cac test khac dat vang_xet_toi_da_ngay = 0
(app_helpers.py) de danh sach cu khong lan muc vang; o day bat lai 31 nhu configs/settings.yaml.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_vang_chua_phep.py -v   (tu thu muc goc)"""
import sys
import unittest
from datetime import date, datetime, time, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import event, func, select  # noqa: E402

from app_helpers import TZ, add_worker, vn  # noqa: E402
from test_app import AppCase  # noqa: E402
from test_cham_cong_v2 import ATT, V2Case  # noqa: E402
from app.models import NGHI_VIEC, Attendance, AttendanceSegment, NhatKyChamCong, Phep  # noqa: E402
from app.services import bao_cao, cham_cong, phep  # noqa: E402
from app.services.cham_cong import XAC_NHAN_VANG, ChamCongError, huy_phien, them_phien  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402

ATT_VANG = {**ATT, "vang_xet_toi_da_ngay": 31}
D12, D13, D14 = date(2026, 10, 12), date(2026, 10, 13), date(2026, 10, 14)  # thu Hai, thu Ba, thu Tu
BAY_GIO = vn(14, 12, 0)  # hom nay 14/10, chua co phien


class VangCase(V2Case):
    def muc_vang(self, worker=None, now=BAY_GIO, att=ATT_VANG) -> dict[date, dict]:
        """Cac muc vang_khong_phep cua 1 cong nhan (mac dinh An), theo ngay."""
        self.s.expire_all()
        wid = (worker or self.an).id
        return {date.fromisoformat(x["ngay"]): x for x in bao_cao.viec_can_xu_ly(self.s, att, now)
                if x["loai"] == "vang_khong_phep" and x["worker_id"] == wid}

    def xac_nhan(self, d=D13, worker=None, ly_do=None, now=BAY_GIO, att=ATT_VANG):
        return cham_cong.xac_nhan_vang(self.s, worker or self.an, d, ly_do, self.admin, att, now=now)

    def thang(self, worker, now=BAY_GIO) -> dict:
        self.s.expire_all()
        return next(r for r in bao_cao.bang_cong_thang(self.s, 2026, 10, ATT_VANG, now)["ds"] if r["worker_id"] == worker.id)


class VangChuaPhepTest(VangCase):
    def test_v1_co_cong_ngay_truoc_vang_ngay_sau(self):
        self.run_luot(vn(12, 7, 0))
        self.run_luot(vn(12, 17, 0))
        ds = self.muc_vang()
        self.assertNotIn(D12, ds)
        self.assertEqual(ds[D13], {
            "loai": "vang_khong_phep", "ten_loai": "Vắng chưa có phép", "attendance_id": None, "worker_id": self.an.id,
            "ma": "CN001", "ho_ten": "Nguyễn Văn An", "ngay": "2026-10-13", "mo_ta": "Vắng cả ngày, chưa có phép",
            "phut": None, "gio_vao": None, "gio_ra": None, "segment_id": None, "phien_vao": None})

    def test_v1_tong_quan_dem_ca_loai_moi(self):
        self.s.expire_all()
        tong = len(bao_cao.viec_can_xu_ly(self.s, ATT_VANG, BAY_GIO))
        self.assertGreater(tong, 0)
        self.assertEqual(bao_cao.tong_quan(self.s, ATT_VANG, BAY_GIO)["viec_can_xu_ly"], tong)

    def test_v2_chu_nhat_khong_co_muc(self):
        self.assertNotIn(date(2026, 10, 11), self.muc_vang())
        self.assertEqual(self.ngay(d=date(2026, 10, 11), now=BAY_GIO)["trang_thai_ngay"], tc.TT_NGHI_TUAN)

    def test_v3_co_phep_nghi_ca_ngay_khong_co_muc(self):
        phep.them_phep(self.s, self.an, D13, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=vn(13, 6, 0))
        self.assertNotIn(D13, self.muc_vang())
        self.assertEqual(self.ngay(d=D13, now=BAY_GIO)["trang_thai_ngay"], tc.TT_NGHI_PHEP)

    def test_v4_ngoai_thoi_gian_lam_viec_khong_co_muc(self):
        w = add_worker(self.s, "CN040", "Phan Văn Lâm", ngay_vao_lam=D12)
        w.ngay_nghi_viec, w.status = D13, NGHI_VIEC
        self.s.commit()
        self.assertEqual(set(self.muc_vang(w, now=vn(16, 12, 0))), {D12, D13})
        for d in (date(2026, 10, 10), D14):
            self.assertEqual(self.ngay(w, d, now=vn(16, 12, 0))["trang_thai_ngay"], tc.TT_NGOAI_THOI_GIAN)

    def test_v5_hom_nay_chua_co_phien_khong_co_muc(self):
        ds = self.muc_vang()
        self.assertNotIn(D14, ds)
        self.assertNotIn(date(2026, 10, 15), ds)
        self.assertEqual(self.ngay(d=D14, now=BAY_GIO)["trang_thai_ngay"], tc.TT_CHUA_VAO)

    def test_v6_xac_nhan_roi_danh_sach_van_la_vang(self):
        w = add_worker(self.s, "CN040", "Phan Văn Lâm", ngay_vao_lam=D13)
        self.assertEqual((self.thang(w)["so_ngay_vang"], self.thang(w)["da_xac_nhan_vang"]), (1, []))
        nk = self.xac_nhan(worker=w)
        self.assertNotIn(D13, self.muc_vang(w))
        r = self.ngay(w, D13, now=BAY_GIO)
        self.assertEqual((r["trang_thai_ngay"], r["ngay_cong"], r["attendance_id"]), (tc.TT_VANG, 0, None))
        th = self.thang(w)
        self.assertEqual((th["so_ngay_vang"], th["so_ngay_cong"], th["da_xac_nhan_vang"]), (1, 0, [13]))
        ds = self.nhat_ky(XAC_NHAN_VANG)
        self.assertEqual(len(ds), 1)
        self.assertEqual(ds[0].id, nk.id)
        self.assertEqual((ds[0].worker_id, ds[0].ngay, ds[0].attendance_id, ds[0].user_id, ds[0].ly_do),
                         (w.id, D13, None, self.admin.id, "Xác nhận không phép"))
        # khong tao dong attendance rong
        self.assertEqual(self.s.scalar(select(func.count(Attendance.id)).where(Attendance.worker_id == w.id)), 0)

    def test_v6_ly_do_cua_can_bo_duoc_ghi_lai(self):
        self.xac_nhan(ly_do="  Đã gọi điện, không liên lạc được ")
        self.assertEqual(self.nhat_ky(XAC_NHAN_VANG)[0].ly_do, "Đã gọi điện, không liên lạc được")

    def test_v7_cac_truong_hop_tu_choi_khong_ghi_nhat_ky(self):
        self.run_luot(vn(12, 7, 0))
        self.run_luot(vn(12, 17, 0))
        self.xac_nhan()
        for d, cau in ((D13, "Ngày 13/10/2026 đã được xác nhận vắng không phép"),
                       (D12, "Ngày 12/10/2026 không phải ngày vắng (đang là: Đủ công), không xác nhận được"),
                       (D14, "Ngày 14/10/2026 không phải ngày vắng (đang là: Chưa vào), không xác nhận được"),
                       (date(2026, 10, 11), "Ngày 11/10/2026 không phải ngày vắng (đang là: Nghỉ tuần), không xác nhận được"),
                       (date(2026, 9, 12),
                        "Ngày 12/09/2026 nằm ngoài khoảng xét vắng (13/09/2026 – 13/10/2026)")):
            with self.subTest(d=d), self.assertRaises(ChamCongError) as cm:
                self.xac_nhan(d)
            self.assertEqual(str(cm.exception), cau)
        self.assertEqual(len(self.nhat_ky(XAC_NHAN_VANG)), 1)

    def test_v8_them_phien_thu_cong_roi_danh_sach(self):
        them_phien(self.s, self.an, D13, time(7, 0), time(17, 0), "Quên quét", self.admin, ATT, now=BAY_GIO)
        self.assertNotIn(D13, self.muc_vang())
        self.assertEqual(self.ngay(d=D13, now=BAY_GIO)["trang_thai_ngay"], tc.TT_DU_CONG)

    def test_v9_huy_phep_chua_xac_nhan_muc_hien_lai(self):
        p = phep.them_phep(self.s, self.an, D13, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=vn(13, 6, 0))
        self.assertNotIn(D13, self.muc_vang())
        phep.huy_phep(self.s, p, "Nhập nhầm", self.admin, ATT, now=vn(14, 8, 0))
        self.assertIn(D13, self.muc_vang())

    def test_v9_huy_phep_da_xac_nhan_khong_hien_lai(self):
        self.xac_nhan()
        p = phep.them_phep(self.s, self.an, D13, "nghi_ca_ngay", "Ốm", self.admin, ATT, now=vn(14, 8, 0))
        self.assertEqual(self.ngay(d=D13, now=BAY_GIO)["trang_thai_ngay"], tc.TT_NGHI_PHEP)
        self.assertEqual(self.thang(self.an)["da_xac_nhan_vang"], [])  # dang la nghi phep: khong con la ngay vang da xac nhan
        phep.huy_phep(self.s, p, "Nhập nhầm", self.admin, ATT, now=vn(14, 9, 0))
        self.assertNotIn(D13, self.muc_vang())
        self.assertEqual(self.thang(self.an)["da_xac_nhan_vang"], [13])

    def test_v10_ngay_cu_hon_cua_so_khong_co_muc(self):
        now = vn(16, 12, 0)  # 16/10 - 31 ngay = 15/09 (thu Ba): con trong cua so; 14/09 (thu Hai): da ra ngoai
        ds = self.muc_vang(now=now)
        self.assertIn(date(2026, 9, 15), ds)
        self.assertNotIn(date(2026, 9, 14), ds)
        self.assertEqual(self.ngay(d=date(2026, 9, 14), now=now)["trang_thai_ngay"], tc.TT_VANG)  # van la vang trong bang cong

    def test_v10_tham_so_quyet_dinh_cua_so(self):
        now = vn(15, 12, 0)  # thu Nam
        self.assertEqual(set(self.muc_vang(now=now, att={**ATT, "vang_xet_toi_da_ngay": 2})), {D13, D14})
        self.assertEqual(self.muc_vang(now=now, att={**ATT, "vang_xet_toi_da_ngay": 0}), {})

    def test_ngay_chi_co_phien_da_huy_van_vao_danh_sach(self):
        s = them_phien(self.s, self.an, D13, time(7, 0), time(17, 0), "Nhập nhầm ngày", self.admin, ATT, now=BAY_GIO)
        att_id = s.attendance_id
        huy_phien(self.s, s, "Nhập nhầm ngày", self.admin, ATT, now=BAY_GIO)
        self.assertEqual(self.muc_vang()[D13]["attendance_id"], att_id)
        self.xac_nhan()
        self.assertNotIn(D13, self.muc_vang())
        self.assertIsNone(self.nhat_ky(XAC_NHAN_VANG)[0].attendance_id)

    def test_v12_so_truy_van_khong_tang_theo_cong_nhan_va_ngay(self):
        den = D13
        ngays = [den - timedelta(days=i) for i in range(31)]
        lam_viec = [d for d in ngays if d.weekday() != 6]
        co_mat = lam_viec[::2]

        def them_du_lieu(w):
            for i, d in enumerate(co_mat):
                muon = i % 4 == 0
                vao = datetime.combine(d, time(7, 30) if muon else time(7, 0), tzinfo=TZ)
                thieu = i % 4 == 1
                ra = None if thieu else datetime.combine(d, time(17, 0), tzinfo=TZ)
                a = Attendance(worker_id=w.id, work_date=d, shift_id=self.shift.id, check_in=vao, check_out=ra,
                               late_minutes=30 if muon else 0, worked_minutes=510)
                a.segments.append(AttendanceSegment(worker_id=w.id, vao_at=vao, ra_at=ra, nguon_vao=tc.TU_DONG,
                                                    nguon_ra=None if thieu else tc.TU_DONG,
                                                    trang_thai=tc.THIEU_GIO_RA if thieu else tc.DONG))
                self.s.add(a)
            vang = [d for d in lam_viec if d not in co_mat]
            self.s.add(Phep(worker_id=w.id, ngay=vang[0], loai="nghi_ca_ngay", ly_do="Ốm", trang_thai="da_duyet",
                            tinh_cong=False))
            self.s.add(NhatKyChamCong(worker_id=w.id, ngay=vang[1], hanh_dong=XAC_NHAN_VANG, ly_do="Xác nhận không phép"))
            self.s.commit()
            return len(vang) - 2

        def dem(att) -> tuple[int, int]:
            so = []
            def ghi(conn, cursor, statement, *a):
                so.append(statement)
            event.listen(self.db.engine, "before_cursor_execute", ghi)
            try:
                with self.db.session() as s:
                    ds = bao_cao.viec_can_xu_ly(s, att, BAY_GIO)
            finally:
                event.remove(self.db.engine, "before_cursor_execute", ghi)
            return len(so), sum(x["loai"] == "vang_khong_phep" for x in ds)

        them_du_lieu(self.an)
        them_du_lieu(self.binh)
        ban_dau, _ = dem({**ATT, "vang_xet_toi_da_ngay": 7})  # 2 cong nhan x 7 ngay
        so_vang = 0
        for i in range(18):
            w = add_worker(self.s, f"CN1{i:02d}", f"Công nhân {i}")
            so_vang = them_du_lieu(w)
        sau, n_vang = dem(ATT_VANG)                           # 20 cong nhan x 31 ngay
        self.assertEqual(n_vang, 20 * so_vang)
        self.assertEqual(sau, ban_dau)
        self.assertLessEqual(sau, 15)


class ApiVangTest(AppCase):
    def setUp(self):
        super().setUp()
        self.login()
        for p in (mock.patch.dict(self.app.state.settings["attendance"], vang_xet_toi_da_ngay=31),
                  mock.patch("app.routers.api.utcnow", return_value=BAY_GIO)):
            p.start()
            self.addCleanup(p.stop)

    def viec(self) -> list[dict]:
        return self.client.get("/api/viec-can-xu-ly").json()["ds"]

    def test_v11_xac_nhan_kieu_cu_theo_attendance_id(self):
        r = self.client.post("/api/phien", json={"worker_id": self.an_id, "ngay": "2026-10-13", "gio_vao": "07:30",
                                                  "gio_ra": "17:00", "ly_do": "Camera hỏng"})
        self.assertEqual(r.status_code, 201, r.text)
        att_id = r.json()["ngay"]["attendance_id"]
        self.assertIn(("di_muon_khong_phep", att_id), [(x["loai"], x["attendance_id"]) for x in self.viec()])
        r = self.client.post("/api/viec-can-xu-ly/xac-nhan-khong-phep", json={"attendance_id": att_id, "ly_do": "Đã nhắc"})
        self.assertEqual((r.status_code, r.json()["attendance_id"], r.json()["trang_thai_ngay"]), (200, att_id, tc.TT_DI_MUON))
        self.assertNotIn("di_muon_khong_phep", [x["loai"] for x in self.viec()])
        logs = self.client.get(f"/api/bang-cong/{att_id}/nhat-ky").json()["ds"]
        self.assertEqual([(x["hanh_dong"], x["ly_do"]) for x in logs if x["hanh_dong"].startswith("xac_nhan")],
                         [("xac_nhan_khong_phep", "Đã nhắc")])
        r = self.client.post("/api/viec-can-xu-ly/xac-nhan-khong-phep", json={"attendance_id": 999999})
        self.assertEqual(r.status_code, 404)

    def test_xac_nhan_vang_theo_worker_va_ngay(self):
        than = {"worker_id": self.an_id, "ngay": "2026-10-13"}
        self.assertIn(("vang_khong_phep", "2026-10-13"), [(x["loai"], x["ngay"]) for x in self.viec()])
        tong = self.client.get("/api/viec-can-xu-ly").json()["tong"]
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], tong)
        r = self.client.post("/api/viec-can-xu-ly/xac-nhan-khong-phep", json={**than, "ly_do": "Không liên lạc được"})
        self.assertEqual((r.status_code, r.json()["trang_thai_ngay"], r.json()["ngay_cong"]), (200, tc.TT_VANG, 0))
        self.assertNotIn(("vang_khong_phep", "2026-10-13"), [(x["loai"], x["ngay"]) for x in self.viec()])
        self.assertEqual(self.client.get("/api/tong-quan").json()["viec_can_xu_ly"], tong - 1)
        d = self.client.get(f"/api/bang-cong/cong-nhan/{self.an_id}/2026-10-13").json()
        self.assertEqual([(x["hanh_dong"], x["ly_do"]) for x in d["nhat_ky"]], [("xac_nhan_vang", "Không liên lạc được")])
        th = self.client.get("/api/bang-cong/thang", params={"thang": "2026-10"}).json()["ds"][0]
        self.assertEqual((th["trang_thai_ngay"]["13"], th["da_xac_nhan_vang"]), (tc.TT_VANG, [13]))

    def test_v7_api_tu_choi_400_bang_tieng_viet(self):
        url = "/api/viec-can-xu-ly/xac-nhan-khong-phep"
        self.assertEqual(self.client.post(url, json={"worker_id": self.an_id, "ngay": "2026-10-13"}).status_code, 200)
        for than, cau in (
                ({"worker_id": self.an_id, "ngay": "2026-10-13"}, "Ngày 13/10/2026 đã được xác nhận vắng không phép"),
                ({"worker_id": self.an_id, "ngay": "2026-10-14"},
                 "Ngày 14/10/2026 không phải ngày vắng (đang là: Chưa vào), không xác nhận được"),
                ({"worker_id": self.an_id, "ngay": "2026-09-12"},
                 "Ngày 12/09/2026 nằm ngoài khoảng xét vắng (13/09/2026 – 13/10/2026)"),
                ({"worker_id": self.an_id}, "Cần gửi attendance_id, hoặc worker_id và ngay"),
                ({}, "Cần gửi attendance_id, hoặc worker_id và ngay")):
            r = self.client.post(url, json=than)
            with self.subTest(than=than):
                self.assertEqual((r.status_code, r.json()["detail"]), (400, cau))
        self.assertEqual(self.client.post(url, json={"worker_id": 999999, "ngay": "2026-10-13"}).status_code, 404)
        d = self.client.get(f"/api/bang-cong/cong-nhan/{self.an_id}/2026-10-13").json()
        self.assertEqual(len(d["nhat_ky"]), 1)

    def test_cau_hinh_web_co_tham_so(self):
        self.assertEqual(self.client.get("/api/cau-hinh-web").json()["vang_xet_toi_da_ngay"], 31)


if __name__ == "__main__":
    unittest.main()
