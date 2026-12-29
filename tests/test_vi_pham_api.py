"""Test DA5a buoc 5: API chi doc cua su kien vi pham va giam sat (6 vai tro), bang moi, xoa anh va clip theo thoi han luu.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_vi_pham_api.py"""
import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402

from app_helpers import TZ, make_db, vn  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT, PhanQuyenCase  # noqa: E402

from app.db import utcnow  # noqa: E402
from app.models import CameraGiamSat, SuKienViPham, Worker  # noqa: E402
from app.services.vi_pham import don_minh_chung  # noqa: E402

MOC = vn(20, 9, 0)


class ViPhamCase(PhanQuyenCase):
    """5 su kien: binh (to 1), cuong (to 2), chua ro (AI tung doan la binh), binh ngay hom sau, duong dan doc hai."""

    def setUp(self):
        super().setUp()
        self.goc = Path(self.app.state.thu_muc_giam_sat)
        (self.goc / "2026-10-20").mkdir(parents=True)
        (self.goc.parent / "bi_mat.jpg").write_bytes(b"bi mat")
        with self.app.state.db.session() as s:
            cam = CameraGiamSat(ten="Lab")
            s.add(cam)
            s.commit()
            self.cam = cam.id
            self.ids_sk = []
            for i, (w, doan, mon, luc) in enumerate(((self.binh_id, self.binh_id, ["hardhat"], MOC), (self.cuong_id, self.cuong_id, ["vest"], MOC),
                                                     (None, self.binh_id, ["hardhat", "vest"], MOC), (self.binh_id, self.binh_id, ["vest"], MOC + timedelta(days=1)))):
                goc = f"2026-10-20/09000{i}_{i:012x}"
                (self.goc / f"{goc}.jpg").write_bytes(b"\xff\xd8anh%d" % i)
                (self.goc / f"{goc}.mp4").write_bytes(bytes(range(256)) * 10)
                e = SuKienViPham(khoa=f"k{i}", camera_id=cam.id, loai="thieu_bao_ho", worker_id=w, nguoi_ai_doan=doan, diem=0.7,
                                 danh_tinh="da_xac_dinh" if w else "chua_ro", mon_thieu=mon, bat_dau_luc=luc + timedelta(seconds=i),
                                 ket_thuc_luc=luc + timedelta(seconds=30), anh=f"{goc}.jpg", clip=f"{goc}.mp4",
                                 trang_thai="dung" if i == 1 else "cho_xac_minh",
                                 chi_tiet={"moc_luc": MOC.isoformat(), "ly_do_dong": "du_do", "so_lan_noi_lai": 1, "da_gop": [],
                                           "lap_lai_giay": [60.0], "lap_lai": [{"giay": 60.0, "mon": "hardhat"}],
                                           "mon": {mon[0]: {"bat_dau_giay": 1.0, "ket_thuc_giay": 30.0, "ly_do": "du_do"}}})
                s.add(e)
                s.commit()
                self.ids_sk.append(e.id)
        self.sk_binh, self.sk_cuong, self.sk_chua_ro, self.sk_mai = self.ids_sk


class QuyenTest(ViPhamCase):
    def test_sau_vai_tro_tung_api(self):
        day_du = {"/api/giam-sat/trang-thai": (QT, BCH, GS), "/api/vi-pham": (QT, BCH, GS, TT)}
        for sk in self.ids_sk:
            tt = (TT,) if sk in (self.sk_binh, self.sk_mai) else ()
            day_du |= {f"/api/vi-pham/{sk}": (QT, BCH, GS, *tt), f"/api/vi-pham/{sk}/anh": (QT, BCH, GS, *tt),
                       f"/api/vi-pham/{sk}/clip": (QT, BCH, GS)}
        for vt in (QT, BCH, GS, TT, NS, BV):
            self.dang_nhap(vt)
            for duong_dan, duoc in day_du.items():
                with self.subTest(vai_tro=vt, duong_dan=duong_dan):
                    self.assertEqual(self.client.get(duong_dan).status_code, 200 if vt in duoc else 403)

    def test_chua_dang_nhap(self):
        c = TestClient(self.app)
        for p in ("giam-sat/trang-thai", "vi-pham", f"vi-pham/{self.sk_binh}", f"vi-pham/{self.sk_binh}/anh", f"vi-pham/{self.sk_binh}/clip"):
            self.assertEqual(c.get(f"/api/{p}").status_code, 401, p)

    def test_chi_doc(self):
        self.dang_nhap(QT)
        for p in ("vi-pham", f"vi-pham/{self.sk_binh}", f"vi-pham/{self.sk_binh}/anh", "giam-sat/trang-thai"):
            for ham in (self.client.post, self.client.patch, self.client.put, self.client.delete):
                self.assertIn(ham(f"/api/{p}").status_code, (404, 405), p)

    def test_to_truong_chi_thay_to_minh_khong_co_clip(self):
        self.dang_nhap(TT)
        ds = self.client.get("/api/vi-pham").json()
        self.assertEqual(([e["id"] for e in ds["ds"]], ds["tong"]), ([self.sk_mai, self.sk_binh], 2))
        for q in ("danh_tinh=chua_ro", f"cong_nhan_id={self.cuong_id}", "trang_thai=dung"):
            self.assertEqual(self.client.get(f"/api/vi-pham?{q}").json()["tong"], 0, q)
        for e in (ds["ds"][0], self.client.get(f"/api/vi-pham/{self.sk_binh}").json()):
            self.assertEqual((e["clip"], e["nguoi_ai_doan"]), (None, None))
            self.assertIsNotNone(e["anh"])
        r = self.client.get(f"/api/vi-pham/{self.sk_binh}/clip")
        self.assertIn("không làm mờ mặt", r.json()["detail"])

    def test_to_truong_chua_gan_to_khong_thay_gi(self):
        with self.app.state.db.session() as s:
            from app.models import User
            s.scalar(select(User).where(User.username == TT)).team_id = None
            s.commit()
        self.dang_nhap(TT)
        self.assertEqual(self.client.get("/api/vi-pham").json()["tong"], 0)
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_binh}").status_code, 403)


class DocTest(ViPhamCase):
    def setUp(self):
        super().setUp()
        self.dang_nhap(GS)

    def lay(self, q: str = "") -> list:
        r = self.client.get(f"/api/vi-pham?{q}")
        self.assertEqual(r.status_code, 200, r.text)
        return [e["id"] for e in r.json()["ds"]]

    def test_loc_va_phan_trang(self):
        b, c, r, m = self.ids_sk
        for q, kq in (("", [m, r, c, b]), ("ngay=2026-10-20", [r, c, b]), ("ngay=2026-10-21", [m]), ("ngay=2026-10-19", []), ("trang_thai=dung", [c]),
                      (f"cong_nhan_id={self.binh_id}", [m, b]), ("danh_tinh=chua_ro", [r]), ("mon=hardhat", [r, b]), ("mon=vest", [m, r, c]),
                      ("mon=vest&danh_tinh=da_xac_dinh&ngay=2026-10-20", [c]), ("so_dong=3", [m, r, c]), ("so_dong=3&trang=2", [b])):
            with self.subTest(q=q):
                self.assertEqual(self.lay(q), kq)
        d = self.client.get("/api/vi-pham?so_dong=3").json()
        self.assertEqual((d["tong"], d["trang"], d["so_dong"], d["so_trang"]), (4, 1, 3, 2))
        for q in ("mon=giay", "trang_thai=x", "danh_tinh=x", "trang=0", "ngay=hom-nay"):
            self.assertEqual(self.client.get(f"/api/vi-pham?{q}").status_code, 422, q)

    def test_chi_tiet(self):
        d = self.client.get(f"/api/vi-pham/{self.sk_binh}").json()
        self.assertEqual((d["cong_nhan"]["ma"], d["nguoi_ai_doan"]["ma"], d["mon_thieu"], d["dang_mo"], d["ly_do_dong"], d["camera"]["ten"]),
                         ("CN002", "CN002", ["hardhat"], False, "du_do", "Lab"))
        self.assertEqual(d["mon"]["hardhat"]["bat_dau_luc"], "2026-10-20T09:00:01+07:00")
        self.assertEqual((d["lap_lai"], d["so_lan_lap"], d["so_lan_noi_lai"]), ([{"luc": "2026-10-20T09:01:00+07:00", "mon": "hardhat"}], 1, 1))
        self.assertEqual(self.client.get("/api/vi-pham/99999").status_code, 404)
        self.assertIn(self.client.get("/api/vi-pham/..%2f..%2fx").status_code, (404, 422))

    def test_anh_va_clip_khong_cache_tua_duoc(self):
        a = self.client.get(f"/api/vi-pham/{self.sk_binh}/anh")
        self.assertEqual((a.content, a.headers["content-type"], a.headers["cache-control"]), (b"\xff\xd8anh0", "image/jpeg", "no-store"))
        c = self.client.get(f"/api/vi-pham/{self.sk_binh}/clip", headers={"Range": "bytes=100-199"})
        self.assertEqual((c.status_code, c.headers["content-range"], c.headers["cache-control"], c.headers["content-type"]),
                         (206, "bytes 100-199/2560", "no-store", "video/mp4"))
        self.assertEqual(c.content, (bytes(range(256)) * 10)[100:200])

    def test_duong_dan_doc_hai_va_tep_khong_con(self):
        for rel, ma in (("../bi_mat.jpg", 400), ("2026-10-20/../../bi_mat.jpg", 400), ("..\\bi_mat.jpg", 400 if os.name == "nt" else 404),
                        ((self.goc.parent / "bi_mat.jpg").as_posix(), 400), (".", 400), ("2026-10-20", 404), ("2026-10-20/khong_co.jpg", 404), (None, 404)):
            with self.app.state.db.session() as s:
                e = s.get(SuKienViPham, self.sk_binh)
                e.anh = e.clip = rel
                s.commit()
            for loai in ("anh", "clip"):
                with self.subTest(rel=rel, loai=loai):
                    r = self.client.get(f"/api/vi-pham/{self.sk_binh}/{loai}")
                    self.assertEqual(r.status_code, ma)
                    self.assertNotIn(b"bi mat", r.content)

    def test_xoa_cong_nhan_su_kien_con(self):
        with self.app.state.db.session() as s:
            s.delete(s.get(Worker, self.binh_id))
            s.commit()
        d = self.client.get(f"/api/vi-pham/{self.sk_binh}").json()
        self.assertEqual((d["cong_nhan"], d["nguoi_ai_doan"], d["danh_tinh"]), (None, None, "da_xac_dinh"))


class BoSungBuoc6Test(ViPhamCase):
    def test_vi_sao_khong_co_anh_clip(self):
        with self.app.state.db.session() as s:
            nay = utcnow()
            for i, (bat_dau, tao) in ((self.sk_binh, (100, 100)), (self.sk_cuong, (1, 1)), (self.sk_chua_ro, (0, 0))):
                e = s.get(SuKienViPham, i)
                e.anh = e.clip = None
                e.bat_dau_luc, e.tao_luc = nay - timedelta(days=bat_dau), nay - timedelta(days=tao)
            s.commit()
        self.dang_nhap(GS)
        ds = {e["id"]: e for e in self.client.get("/api/vi-pham").json()["ds"]}
        for i, ly_do in ((self.sk_binh, "da_xoa"), (self.sk_cuong, "khong_ghi_duoc"), (self.sk_chua_ro, "dang_ghi"), (self.sk_mai, None)):
            for e in (ds[i], self.client.get(f"/api/vi-pham/{i}").json()):
                self.assertEqual((e["ly_do_khong_anh"], e["ly_do_khong_clip"]), (ly_do, ly_do))
        with self.app.state.db.session() as s:   # ung dung bi tat ngang: tep dang ghi do khong bao gio xong
            e = s.get(SuKienViPham, self.sk_chua_ro)
            e.chi_tiet = {**(e.chi_tiet or {}), "ly_do_dong": "tat_dot_ngot"}
            s.commit()
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_chua_ro}").json()["ly_do_khong_clip"], "khong_ghi_duoc")
        self.dang_nhap(TT)
        e = self.client.get(f"/api/vi-pham/{self.sk_mai}").json()
        self.assertEqual((e["ly_do_khong_anh"], e["ly_do_khong_clip"]), (None, "khong_duoc_xem"))

    def test_anh_nho(self):
        self.dang_nhap(TT)
        r = self.client.get(f"/api/vi-pham/{self.sk_binh}/anh?nho=1")
        self.assertEqual((r.status_code, r.content), (200, b"\xff\xd8anh0"))  # khong doc duoc anh: tra tep goc
        (self.goc / "2026-10-20/090000_000000000000.jpg").write_bytes(b"")     # mat dien luc ghi: tep rong
        r = self.client.get(f"/api/vi-pham/{self.sk_binh}/anh?nho=1")
        self.assertEqual((r.status_code, r.content), (200, b""))
        goc = cv2.imencode(".jpg", np.random.default_rng(0).integers(0, 255, (1296, 2304, 3), np.uint8))[1].tobytes()
        (self.goc / "2026-10-20/090000_000000000000.jpg").write_bytes(goc)
        r = self.client.get(f"/api/vi-pham/{self.sk_binh}/anh?nho=1")
        self.assertEqual((r.headers["content-type"], r.headers["cache-control"]), ("image/jpeg", "no-store"))
        self.assertEqual(cv2.imdecode(np.frombuffer(r.content, np.uint8), 1).shape, (135, 240, 3))
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_binh}/anh").content, goc)
        self.assertEqual(self.client.get(f"/api/vi-pham/{self.sk_cuong}/anh?nho=1").status_code, 403)


class BangTest(unittest.TestCase):
    def setUp(self):
        self.db = make_db()
        self.addCleanup(self.db.engine.dispose)

    def test_nguon_co_mat_khau_bi_tu_choi(self):
        for nguon in ("rtsp://admin:abc@192.0.2.1:554/x", "http://192.0.2.1/video?user=a&pwd=abc", "http://192.0.2.1/v?PASSWORD=abc"):
            with self.assertRaises(ValueError) as e:
                CameraGiamSat(ten="x", nguon=nguon)
            self.assertNotIn("abc", str(e.exception))
        for nguon in (None, "1", "data/x.mp4", "http://192.0.2.1:4747/video?size=720"):
            CameraGiamSat(ten="x", nguon=nguon)

    def test_khoa_khong_trung(self):
        with self.db.session() as s:
            cam = CameraGiamSat(ten="x")
            s.add(cam)
            s.flush()
            for _ in range(2):
                s.add(SuKienViPham(khoa="k", camera_id=cam.id, loai="thieu_bao_ho", danh_tinh="chua_ro", mon_thieu=[], bat_dau_luc=MOC, chi_tiet={}))
            with self.assertRaises(IntegrityError):
                s.commit()


class XoaTheoHanTest(unittest.TestCase):
    """Gio gia, thu muc tam. Luu 90 ngay; `nay` = 20/01/2027 12:00."""
    NAY = datetime(2027, 1, 20, 12, tzinfo=TZ).astimezone(timezone.utc)

    def setUp(self):
        self.db = make_db()
        self.addCleanup(self.db.engine.dispose)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.goc = Path(t.name) / "giam_sat"
        self.ngoai = Path(t.name) / "ngoai.jpg"
        self.ngoai.write_bytes(b"x")
        with self.db.session() as s:
            cam = CameraGiamSat(ten="x")
            s.add(cam)
            s.commit()
            self.cam = cam.id

    def tep(self, rel: str, luc: datetime | None = None) -> str:
        p = self.goc / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
        if luc:
            os.utime(p, (luc.timestamp(),) * 2)
        return rel

    def su_kien(self, tuoi_ngay: float, anh=None, clip=None) -> int:
        with self.db.session() as s:
            e = SuKienViPham(khoa=f"{tuoi_ngay}", camera_id=self.cam, loai="thieu_bao_ho", danh_tinh="chua_ro", mon_thieu=["vest"], chi_tiet={},
                             bat_dau_luc=self.NAY - timedelta(days=tuoi_ngay), ket_thuc_luc=self.NAY - timedelta(days=tuoi_ngay), anh=anh, clip=clip)
            s.add(e)
            s.commit()
            return e.id

    def don(self, **kw) -> dict:
        return don_minh_chung(self.db, self.goc, 90, TZ, self.NAY, **kw)

    def con(self) -> list:
        return sorted(p.relative_to(self.goc).as_posix() for p in self.goc.rglob("*") if p.is_file())

    def dong(self, i: int) -> tuple:
        with self.db.session() as s:
            e = s.get(SuKienViPham, i)
            return e.anh, e.clip

    def test_xoa_dung_su_kien_qua_han_giu_dong(self):
        ngay = lambda n: f"{(self.NAY - timedelta(days=n)).astimezone(TZ):%Y-%m-%d}"  # noqa: E731
        cu = self.su_kien(90.1, self.tep(f"{ngay(90.1)}/120000_00000000000a.jpg"), self.tep(f"{ngay(90.1)}/120000_00000000000a.mp4"))
        moi = [self.tep(f"{ngay(89.9)}/120000_00000000000b.jpg"), self.tep(f"{ngay(89.9)}/120000_00000000000b.mp4")]
        i_moi = self.su_kien(89.9, *moi)
        self.assertEqual(self.don(), {"su_kien": 1, "tep": 2, "tam": 0, "loi": 0})
        self.assertEqual((self.dong(cu), self.dong(i_moi), self.con()), ((None, None), tuple(moi), sorted(moi)))
        self.assertFalse((self.goc / ngay(90.1)).exists() and ngay(90.1) != ngay(89.9))
        self.assertEqual(sum(self.don().values()), 0)  # chay lai khong lam gi them

    def test_khong_xoa_tep_ngoai_thu_muc(self):
        i = self.su_kien(200, "../ngoai.jpg", self.ngoai.as_posix())
        with self.assertLogs("uvicorn.error", "WARNING"):
            self.don()
        self.assertTrue(self.ngoai.exists())
        self.assertEqual(self.dong(i), (None, None))

    def test_tep_mo_coi_tep_tam_va_tep_la(self):
        gio = self.NAY - timedelta(hours=2)
        self.tep("2026-09-01/120000_00000000000c.mp4")      # khong co dong nao tro toi, qua han
        self.tep("2026-09-01/ghi_chu.txt")                  # khong phai tep cua ung dung: giu
        self.tep("khac/120000_00000000000c.mp4")            # khong phai thu muc ngay: giu
        self.tep("2027-01-20/090000_00000000000d.tam.mp4", gio)
        self.tep("2027-01-20/115900_00000000000e.tam.jpg", self.NAY - timedelta(minutes=1))  # co the dang ghi: giu
        self.tep("2027-01-20/090000_00000000000f.jpg", gio)
        self.assertEqual(self.don(), {"su_kien": 0, "tep": 1, "tam": 1, "loi": 0})
        self.assertEqual(self.con(), ["2026-09-01/ghi_chu.txt", "2027-01-20/090000_00000000000f.jpg", "2027-01-20/115900_00000000000e.tam.jpg",
                                      "khac/120000_00000000000c.mp4"])
        self.don(tam_truoc=self.NAY)  # luc khoi dong: moi tep tam cua lan chay truoc
        self.assertNotIn("2027-01-20/115900_00000000000e.tam.jpg", self.con())

    def test_tep_dang_mo_thi_de_lan_sau(self):
        from unittest import mock
        rel = self.tep("2026-09-01/120000_00000000000a.jpg")
        i = self.su_kien(200, rel)
        with mock.patch.object(Path, "unlink", side_effect=PermissionError):
            self.assertGreaterEqual(self.don()["loi"], 1)
        self.assertEqual(self.dong(i)[0], rel)
        self.don()
        self.assertEqual((self.dong(i)[0], self.con()), (None, []))

    def test_khong_nhan_so_ngay_sai_va_thu_muc_chua_co(self):
        self.assertEqual(sum(self.don().values()), 0)
        with self.assertRaises(ValueError):
            don_minh_chung(self.db, self.goc, 0, TZ, self.NAY)


class KhoiDongTest(PhanQuyenCase):
    def test_don_luc_khoi_dong_ke_ca_khi_giam_sat_tat(self):
        goc = Path(self.app.state.thu_muc_giam_sat)
        (goc / "2020-01-01").mkdir(parents=True)
        (goc / "2020-01-01" / "120000_00000000000a.jpg").write_bytes(b"x")
        (goc / f"{date.today()}").mkdir()
        tam = goc / f"{date.today()}" / "120000_00000000000a.tam.jpg"
        tam.write_bytes(b"x")
        os.utime(tam, (0, 0))
        self.assertEqual(self.app.state.giam_sat.trang_thai()["trang_thai"], "tat")
        with TestClient(self.app):
            pass
        self.assertEqual([p for p in goc.rglob("*") if p.is_file()], [])


for _c in ("PhanQuyenCase",):
    del globals()[_c]

if __name__ == "__main__":
    unittest.main()
