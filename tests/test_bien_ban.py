"""Test DA6 buoc 3: bien ban nhac nho: lap, sua, chot, tai ban ky, huy; dem lan; cap so; noi dung PDF; tep; quyen; hai nguoi bam cung luc.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_bien_ban.py"""
import re
import sys
import threading
import unicodedata
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfbase.pdfmetrics import stringWidth  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from app_helpers import TZ, vn  # noqa: E402
from doc_pdf import cac_dong, cac_trang  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT  # noqa: E402
from test_xu_ly_vi_pham import SQLITE, XuLyCase  # noqa: E402

from app.models import BienBan, CameraGiamSat, NhatKyHeThong, NhaThau, SuKienViPham, Team, User, Worker  # noqa: E402
from app.services import bien_ban as bb  # noqa: E402
from app.services import bien_ban_pdf as ve_pdf  # noqa: E402
from app.services.tai_khoan import TEN_DOI_TUONG, TEN_HANH_DONG  # noqa: E402
from app.services.vi_pham import don_minh_chung  # noqa: E402
from app.services.xu_ly_vi_pham import VuaDoiError, XuLyViPhamError, xac_minh  # noqa: E402
from src.config import MAC_DINH_DO_AN, kiem_tra_tham_so_do_an, load_settings  # noqa: E402

GOC = Path(__file__).resolve().parents[1]
NGUOI_GS = f"Người {GS}"
KHONG_PHAI_KY_LUAT = ("Biên bản này dùng để nhắc nhở và ghi nhận vi phạm, không phải quyết định xử lý kỷ luật. Việc xử lý kỷ luật (nếu có) thực hiện "
                      "theo trình tự của Bộ luật Lao động.")
CHO_KY = ("NGƯỜI VI PHẠM (Ký, ghi rõ họ tên)", "NGƯỜI CHỨNG KIẾN (Ký, ghi rõ họ tên)", "NGƯỜI LẬP BIÊN BẢN (Ký, ghi rõ họ tên)")


def jpg(mau: int = 90, rong: int = 320, cao: int = 240) -> bytes:
    return cv2.imencode(".jpg", np.full((cao, rong, 3), mau, np.uint8))[1].tobytes()


BAN_KY = {"pdf": b"%PDF-1.4 ban ky", "jpg": jpg(200), "png": cv2.imencode(".png", np.zeros((8, 8, 3), np.uint8))[1].tobytes()}


class BienBanCase(XuLyCase):
    """Gio co dinh 10:00 ngay 20/10/2026, dang nhap Giam sat an toan. Tep bien ban nam trong thu muc tam cua test."""

    def setUp(self):
        super().setUp()
        self.cd = self.app.state.bien_ban
        self.assertIn(Path(self.tmp.name), self.cd.thu_muc.parents)

    def them(self, luc: datetime = vn(20, 8), worker_id: int | None = -1, ai: int | None = -1, anh: bool = True, **kw) -> int:
        """Vi pham cua Binh do camera phat hien, da xac minh Đúng 30 phut sau. ai: nguoi camera nhan ra, None = chua ro."""
        w = self.binh_id if worker_id == -1 else worker_id
        with self.app.state.db.session() as s:
            n = s.scalar(select(func.count(SuKienViPham.id)))
            if anh:
                (self.goc / f"2026-10-20/t{n}.jpg").write_bytes(jpg(n))
            e = SuKienViPham(**{"khoa": f"t{n}", "camera_id": self.cam, "loai": "thieu_bao_ho", "worker_id": w, "danh_tinh": "da_xac_dinh" if w else "chua_ro",
                                "nguoi_ai_doan": w if ai == -1 else ai, "diem": None if ai is None else 0.8, "mon_thieu": ["hardhat"], "bat_dau_luc": luc,
                                "ket_thuc_luc": luc + timedelta(seconds=40), "anh": f"2026-10-20/t{n}.jpg" if anh else None, "trang_thai": "dung",
                                "nguoi_xac_minh": self.ids[GS], "xac_minh_luc": luc + timedelta(minutes=30), "chi_tiet": {}, **kw})
            s.add(e)
            s.commit()
            return e.id

    def doi(self, model, i: int, **kw) -> None:
        """Sua thang trong CSDL."""
        with self.app.state.db.session() as s:
            obj = s.get(model, i)
            for k, v in kw.items():
                setattr(obj, k, v)
            s.commit()

    def goi(self, cach: str, duong_dan: str, ma: int, **kw):
        r = self.client.request(cach, f"/api/bien-ban{duong_dan}", **kw)
        self.assertEqual(r.status_code, ma, r.text[:500])
        return r.json() if ma < 400 or ma == 422 else r.json()["detail"]

    def lap(self, ids: list[int], ma: int = 201):
        return self.goi("POST", "", ma, json={"vi_pham_ids": ids})

    def xem(self, i: int) -> dict:
        return self.goi("GET", f"/{i}", 200)

    def _pb(self, i: int, kw: dict) -> dict:
        return {"phien_ban": kw.pop("phien_ban", None) or self.xem(i)["phien_ban"], **kw}

    def sua(self, i: int, ma: int = 200, **kw):
        return self.goi("PATCH", f"/{i}", ma, json=self._pb(i, kw))

    def chot(self, i: int, ma: int = 200, **kw):
        return self.goi("POST", f"/{i}/chot", ma, json=self._pb(i, kw))

    def huy(self, i: int, ly_do: str = "Lập nhầm", ma: int = 200, **kw):
        return self.goi("POST", f"/{i}/huy", ma, json=self._pb(i, {"ly_do": ly_do, **kw}))

    def ky(self, i: int, du_lieu: bytes = BAN_KY["pdf"], ten: str = "da ky.pdf", ma: int = 200, **kw):
        return self.goi("POST", f"/{i}/ban-ky", ma, data=self._pb(i, kw), files={"file": (ten, du_lieu)})

    def lap_chot(self, *luc: datetime) -> dict:
        return self.chot(self.lap([self.them(t) for t in luc])["id"])

    def tai(self, i: int, tep: str = "pdf") -> bytes:
        r = self.client.get(f"/api/bien-ban/{i}/{tep}")
        self.assertEqual((r.status_code, r.headers["cache-control"]), (200, "no-store"), r.text[:200])
        return r.content

    def chu(self, i: int) -> str:
        return " ".join(cac_trang(self.tai(i)))

    def ban(self, i: int) -> BienBan:
        with self.app.state.db.session() as s:
            return s.get(BienBan, i)

    def tep(self) -> set[str]:
        """Moi tep dang co trong thu muc bien ban, bo phan ma ngau nhien."""
        return {re.sub(r"_[0-9a-f]{12}\.", ".", p.relative_to(self.cd.thu_muc).as_posix()) for p in self.cd.thu_muc.rglob("*") if p.is_file()}

    def tat_ca(self) -> tuple:
        """Moi cot cua moi bien ban, vi pham; so dong nhat ky; ten tep: de kiem tra "khong lam gi"."""
        with self.app.state.db.session() as s:
            return (self.dong(), {b.id: {c.name: getattr(b, c.name) for c in BienBan.__table__.columns} for b in s.scalars(select(BienBan))},
                    sorted(p.as_posix() for p in self.cd.thu_muc.rglob("*") if p.is_file()))

    def nhat_ky_bb(self) -> list[tuple]:
        with self.app.state.db.session() as s:
            return [(n.hanh_dong, n.doi_tuong_id, n.gia_tri_cu, n.gia_tri_moi, n.user_id)
                    for n in s.scalars(select(NhatKyHeThong).where(NhatKyHeThong.doi_tuong == "bien_ban").order_by(NhatKyHeThong.id))]


class LuongTest(BienBanCase):
    def test_ca_luong(self):
        a, b, hom_qua = self.them(vn(20, 8)), self.them(vn(20, 9)), self.them(vn(19, 9))
        g = self.goi("GET", f"/goi-y?vi_pham_id={a}", 200)
        self.assertEqual(([e["id"] for e in g["ds"]], [e["lan_thu"] for e in g["ds"]], g["ban_nhap_id"], g["cong_nhan"]["ma"], g["cua_so_ngay"]),
                         ([a, b], [1, 1], None, "CN002", 30))
        self.tin()

        d = self.lap([b, a])
        i = d["id"]
        self.assertEqual((d["trang_thai"], d["so"], d["lan_thu"], d["muc_xu_ly"], d["vi_pham_luc"], [e["id"] for e in d["vi_pham"]],
                          [e["id"] for e in d["co_the_them"]], d["hanh_dong"], d["nguoi_lap"], d["chua_chot_duoc"]),
                         ("nhap", None, 1, "nhac_nho", "2026-10-20T09:00:00+07:00", [a, b], [hom_qua], ["sua", "chot", "huy"], NGUOI_GS, None))
        self.assertEqual(self.tin(), [({"loai": "vi_pham", "thay_doi": ["bien_ban"], "ids": [a, b]}, self.t1)])
        self.assertIn("BẢN NHÁP", self.chu(i))
        self.assertIn("Số: (chưa cấp)", self.chu(i))
        self.assertEqual(self.tep(), {f"{i}/anh_{a}.jpg", f"{i}/anh_{b}.jpg"})
        vp = self.client.get(f"/api/vi-pham/{a}").json()
        self.assertEqual((vp["bien_ban"], vp["hanh_dong"]), ({"id": i, "so": None, "trang_thai": "nhap"}, []))

        d = self.sua(i, vi_pham_ids=[a, hom_qua], noi_dung="  Đội mũ khi vào xưởng ", y_kien_nguoi_lao_dong="Tôi đồng ý", nguoi_chung_kien="Phạm Văn Chứng")
        self.assertEqual(([e["id"] for e in d["vi_pham"]], [e["id"] for e in d["co_the_them"]], d["noi_dung"], d["y_kien_nguoi_lao_dong"], d["nguoi_chung_kien"],
                          d["vi_pham_luc"]), ([hom_qua, a], [b], "Đội mũ khi vào xưởng", "Tôi đồng ý", "Phạm Văn Chứng", "2026-10-20T08:00:00+07:00"))
        self.assertEqual(self.tin(), [({"loai": "vi_pham", "thay_doi": ["bien_ban"], "ids": sorted([a, b, hom_qua])}, self.t1)])  # ca vi pham vua bo ra
        self.assertEqual(self.tep(), {f"{i}/anh_{a}.jpg", f"{i}/anh_{hom_qua}.jpg"})
        d = self.sua(i, noi_dung="")  # chi doi mot o, cac o khac giu nguyen
        self.assertEqual((d["noi_dung"], d["y_kien_nguoi_lao_dong"], len(d["vi_pham"])), (None, "Tôi đồng ý", 2))

        d = self.chot(i)
        self.assertEqual((d["trang_thai"], d["so"], d["lan_thu"], d["muc_xu_ly"], d["chot_luc"], d["nguoi_chot"], d["hanh_dong"], d["co_the_them"],
                          [e["id"] for e in d["vi_pham"]]),
                         ("cho_ky", "BB-2026-0001", 1, "nhac_nho", "2026-10-20T10:00:00+07:00", NGUOI_GS, ["tai_ban_ky", "huy"], [], [hom_qua, a]))
        pdf = self.tai(i)
        self.assertEqual(pdf, (self.cd.thu_muc / self.ban(i).pdf).read_bytes())
        self.assertNotIn("BẢN NHÁP", self.chu(i))
        self.assertEqual(self.client.get(f"/api/vi-pham/{a}").json()["bien_ban"], {"id": i, "so": "BB-2026-0001", "trang_thai": "cho_ky"})

        d = self.ky(i)
        self.assertEqual((d["trang_thai"], d["ky_luc"], d["nguoi_nhan_ban_ky"], d["loai_ban_ky"], d["ban_ky"], d["hanh_dong"]),
                         ("da_ky", "2026-10-20T10:00:00+07:00", NGUOI_GS, "pdf", f"/api/bien-ban/{i}/ban-ky", []))
        self.assertEqual((self.tai(i, "ban-ky"), self.tai(i)), (BAN_KY["pdf"], pdf))
        self.assertEqual(self.huy(i, ma=409), "Biên bản BB-2026-0001 đã ký nên không huỷ được.")

        u = self.ids[GS]
        self.assertEqual(self.nhat_ky_bb(), [
            ("bien_ban_lap", i, None, f"Bản nháp cho CN002 Trần Văn Bình, vi phạm số {a}, {b}", u),
            ("bien_ban_chot", i, "Bản nháp", f"BB-2026-0001: CN002 Trần Văn Bình, vi phạm số {a}, {hom_qua}, lần thứ 1, Nhắc nhở", u),
            ("bien_ban_ky", i, "BB-2026-0001: Chờ ký", "BB-2026-0001: Đã ký, tệp PDF", u)])

    def test_huy(self):
        a = self.them()
        i = self.lap([a])["id"]
        for ly_do in ("", "   "):
            self.assertEqual(self.huy(i, ly_do, 400), "Nhập lý do huỷ")
        d = self.huy(i, " Lập nhầm người ")
        self.assertEqual((d["trang_thai"], d["so"], d["ly_do_huy"], d["nguoi_huy"], d["huy_luc"], d["hanh_dong"], d["pdf"], [e["id"] for e in d["vi_pham"]]),
                         ("huy", None, "Lập nhầm người", NGUOI_GS, "2026-10-20T10:00:00+07:00", [], None, [a]))
        self.assertEqual((self.tep(), self.client.get(f"/api/bien-ban/{i}/pdf").status_code), (set(), 404))

        d = self.chot(self.lap([a])["id"])
        self.assertEqual(d["so"], "BB-2026-0001")
        self.assertEqual(self.huy(d["id"])["trang_thai"], "huy")
        self.assertEqual(self.tep(), {f"{d['id']}/anh_{a}.jpg", f"{d['id']}/bien_ban.pdf"})  # da cap so thi giu lai tep
        self.assertIn("ĐÃ HUỶ", self.chu(d["id"]))
        self.assertEqual(self.huy(d["id"], ma=409), "Biên bản này đã được huỷ trước đó.")
        self.assertIsNone(self.client.get(f"/api/vi-pham/{a}").json()["bien_ban"])
        self.assertEqual(self.chot(self.lap([a])["id"])["so"], "BB-2026-0002")  # so cu khong dung lai
        self.assertEqual([x[3] for x in self.nhat_ky_bb() if x[0] == "bien_ban_huy"], ["Đã huỷ, lý do: Lập nhầm người", "Đã huỷ, lý do: Lập nhầm"])

    def test_moi_nguoi_mot_ban_nhap(self):
        a, b, c = self.them(), self.them(vn(20, 9)), self.them(worker_id=self.cuong_id)
        i = self.lap([a])["id"]
        self.assertEqual(self.goi("GET", f"/goi-y?vi_pham_id={b}", 200)["ban_nhap_id"], i)
        self.assertIn("CN002 Trần Văn Bình đang có một bản nháp chưa chốt", self.lap([b], 409))
        self.lap([c])
        self.chot(i)
        self.assertEqual(self.lap([b])["lan_thu"], 2)

    def test_danh_sach_loc(self):
        a = self.lap_chot(vn(1, 8))
        b = self.huy(self.lap_chot(vn(5, 23, 59))["id"])
        c = self.lap([self.them(vn(6, 0)), self.them(vn(6, 1))])
        d = self.ky(self.chot(self.lap([self.them(vn(6, 2), self.cuong_id)])["id"])["id"])
        for q, can in (("", [d, c, b, a]), ("trang_thai=cho_ky", [a]), ("trang_thai=nhap", [c]), ("trang_thai=da_ky", [d]), ("trang_thai=huy", [b]),
                       (f"cong_nhan_id={self.cuong_id}", [d]), ("so=2026-0002", [b]), ("so=%20bb-2026%20", [d, b, a]), ("so=%25", []), ("so=_", []),
                       ("tu=2026-10-06", [d, c]), ("den=2026-10-05", [b, a]), ("tu=2026-10-05&den=2026-10-05", [b]), ("so_dong=2&trang=2", [b, a])):
            r = self.goi("GET", f"?{q}", 200)
            self.assertEqual([x["id"] for x in r["ds"]], [x["id"] for x in can], q)
        self.assertEqual((r["tong"], r["so_trang"], r["so_dong"]), (4, 2, 2))
        ds = {x["id"]: x for x in self.goi("GET", "", 200)["ds"]}
        self.assertEqual({k: ds[c["id"]][k] for k in ("so", "so_vi_pham", "lan_thu", "muc_xu_ly", "cong_nhan", "nguoi_lap", "ban_ky")},
                         {"so": None, "so_vi_pham": 2, "lan_thu": 2, "muc_xu_ly": "bao_to_truong", "nguoi_lap": NGUOI_GS, "ban_ky": None,
                          "cong_nhan": {"id": self.binh_id, "ma": "CN002", "ten": "Trần Văn Bình", "to": "Tổ cốp pha", "nha_thau": None}})
        for x in (a, b, c, d):  # danh sach va chi tiet noi giong nhau; duong dan PDF cua chi tiet co them dau phien ban
            ct = self.xem(x["id"])
            self.assertEqual(ds[x["id"]], {k: ct[k] for k in ds[x["id"]]} | {"pdf": ct["pdf"].split("?")[0]})


class KiemTraTest(BienBanCase):
    def test_chi_nhan_vi_pham_dung_cua_mot_nguoi(self):
        a, cua_cuong = self.them(), self.them(worker_id=self.cuong_id)
        cho, nham, khong_ten = self.them(trang_thai="cho_xac_minh"), self.them(trang_thai="bao_nham"), self.them(worker_id=None)
        i = self.lap([self.them(vn(20, 9))])["id"]
        truoc = self.tat_ca()
        chua_dung = "Vi phạm số {} chưa được xác nhận là đúng nên không đưa vào biên bản được."
        for ids, ma, cau in (([a, cua_cuong], 400, "Một biên bản chỉ gồm vi phạm của cùng một người."), ([cho], 409, chua_dung.format(cho)),
                             ([a, nham, cho], 409, chua_dung.format(f"{cho}, {nham}")), ([khong_ten], 400, f"Vi phạm số {khong_ten} chưa rõ là ai"),
                             ([self.sk_nhac], 409, f"Không còn vi phạm số {self.sk_nhac}"), ([a, 99999], 409, "Không còn vi phạm số 99999")):
            self.assertIn(cau, self.lap(ids, ma), ids)
            self.assertIn(cau, self.sua(i, ma, vi_pham_ids=ids), ids)
            self.assertEqual(self.tat_ca(), truoc, ids)
        self.assertEqual(self.sua(i, 400, vi_pham_ids=[cua_cuong]), "Một biên bản chỉ gồm vi phạm của cùng một người.")
        self.lap([], 422)
        self.lap(list(range(1, 52)), 422)
        self.sua(i, 422, vi_pham_ids=[])
        self.assertEqual(self.goi("GET", f"/goi-y?vi_pham_id={cho}", 409), chua_dung.format(cho))
        self.assertEqual(self.tat_ca(), truoc)

    def test_da_o_bien_ban_khac(self):
        a, b = self.them(), self.them(vn(20, 9))
        so = self.chot(self.lap([a])["id"])["so"]
        self.assertEqual(self.lap([a, b], 409), f"Vi phạm số {a} đã nằm trong biên bản {so}.")
        i = self.lap([b])["id"]
        self.assertEqual(self.sua(i, 409, vi_pham_ids=[a, b]), f"Vi phạm số {a} đã nằm trong biên bản {so}.")
        self.assertIn(so, self.goi("GET", f"/goi-y?vi_pham_id={a}", 409))
        self.assertIn("đã nằm trong biên bản nên không đổi được", self.xm(a, "bao_nham", 409, ly_do="x"))

    def test_kiem_tra_lai_luc_chot(self):
        """Cac rang buoc van dung du CSDL bi doi ngoai y muon giua luc lap va luc chot."""
        a = self.them()
        i, cu = self.lap([a])["id"], self.sk(a)
        for doi, ma, cau in (({"trang_thai": "cho_xac_minh"}, 409, "chưa được xác nhận là đúng"), ({"worker_id": None}, 400, "chưa rõ là ai"),
                             ({"worker_id": self.cuong_id}, 400, "cùng một người"), ({"bien_ban_id": None}, 400, "Chọn ít nhất một vi phạm")):
            self.doi(SuKienViPham, a, **doi)
            truoc = self.tat_ca()
            self.assertIn(cau, self.chot(i, ma), doi)
            self.assertEqual(self.tat_ca(), truoc, doi)
            self.doi(SuKienViPham, a, **{k: getattr(cu, k) for k in doi})
        self.assertEqual(self.chot(i)["so"], "BB-2026-0001")

    def test_con_dang_dien_ra(self):
        a, mo = self.them(), self.them(vn(20, 9), ket_thuc_luc=None)
        d = self.lap([a, mo])
        cau = f"Vi phạm số {mo} còn đang diễn ra nên chưa chốt được. Chờ camera ghi nhận xong, hoặc bỏ vi phạm đó ra khỏi biên bản."
        self.assertEqual((d["chua_chot_duoc"], self.chot(d["id"], 400), self.ban(d["id"]).so), (cau, cau, None))
        self.assertIn("09:00:00 ngày 20/10/2026, đang diễn ra", self.chu(d["id"]))
        self.assertEqual(self.xem(d["id"])["pdf"], d["pdf"])
        self.doi(SuKienViPham, mo, ket_thuc_luc=vn(20, 9, 5))
        sau = self.xem(d["id"])
        self.assertEqual((sau["chua_chot_duoc"], sau["phien_ban"], sau["pdf"] == d["pdf"]), (None, d["phien_ban"], False))  # noi dung in da doi
        self.assertIn("09:00:00 đến 09:05:00 ngày 20/10/2026", " ".join(cac_trang(self.client.get(sau["pdf"]).content)))
        self.assertEqual(self.chot(d["id"])["so"], "BB-2026-0001")

    def test_da_chot_thi_khong_sua(self):
        a, b = self.them(), self.them(vn(20, 9))
        i = self.lap([a])["id"]
        self.assertEqual(self.ky(i, ma=409), "Chốt biên bản rồi mới tải bản đã ký lên.")
        so = self.chot(i)["so"]
        truoc = self.tat_ca()
        self.assertEqual(self.sua(i, 409, noi_dung="Khác"), f"Biên bản {so} đã chốt nên không sửa được nữa.")
        self.assertEqual(self.sua(i, 409, vi_pham_ids=[a, b]), f"Biên bản {so} đã chốt nên không sửa được nữa.")
        self.assertEqual(self.chot(i, 409), f"Bản nháp này đã được chốt thành biên bản {so}.")
        self.assertEqual(self.tat_ca(), truoc)
        self.ky(i)
        self.assertEqual(self.ky(i, ma=409), f"Biên bản {so} đã có bản ký.")
        self.assertEqual(self.sua(i, 409, noi_dung="Khác"), f"Biên bản {so} đã chốt nên không sửa được nữa.")
        i = self.huy(self.lap([b])["id"])["id"]
        self.assertEqual((self.sua(i, 409), self.chot(i, 409), self.ky(i, ma=409)),
                         ("Biên bản này đã huỷ nên không sửa được nữa.", "Bản nháp này đã bị huỷ.", "Biên bản này đã huỷ."))

    def test_nguoi_khac_vua_doi(self):
        """Moi thao tac gui kem dau cua ban dang xem: nguoi khac vua sua thi bao 409, khong lam gi."""
        a = self.them()
        d = self.lap([a])
        cu = d["phien_ban"]
        self.sua(d["id"], noi_dung="Người khác vừa sửa")
        truoc = self.tat_ca()
        cau = "Biên bản vừa thay đổi so với bản bạn đang xem. Hãy xem lại rồi làm lại."
        self.assertEqual([self.sua(d["id"], 409, phien_ban=cu, noi_dung="Của tôi"), self.chot(d["id"], 409, phien_ban=cu), self.huy(d["id"], ma=409, phien_ban=cu)],
                         [cau] * 3)
        self.assertEqual(self.tat_ca(), truoc)
        self.chot(d["id"])
        self.assertEqual((self.ky(d["id"], ma=409, phien_ban=cu), self.huy(d["id"], ma=409, phien_ban=cu)), (cau, cau))

    def test_khong_co_bien_ban(self):
        for cach, p in (("GET", ""), ("GET", "/pdf"), ("GET", "/ban-ky"), ("POST", "/chot"), ("POST", "/huy"), ("PATCH", "")):
            self.assertEqual(self.goi(cach, f"/99999{p}", 404, json={"phien_ban": "x", "ly_do": "x"}), "Không có biên bản id=99999", p)

    def test_cau_hinh(self):
        for khoa, sai in (("cua_so_ngay", (0, -1, True, "30", 1.5, None, 3651)), ("don_vi", (None, "", "  ", 5)), ("dia_diem", (None, ""))):
            for v in sai:
                s = load_settings()
                s["vi_pham"][khoa] = v
                with self.assertRaisesRegex(ValueError, f"vi_pham.{khoa}", msg=repr(v)):
                    kiem_tra_tham_so_do_an(s, "x")
        self.assertEqual({k: v for k, v in load_settings()["vi_pham"].items() if k != "zalo"}, {k: v for k, v in MAC_DINH_DO_AN["vi_pham"].items() if k != "zalo"})


class DemLanTest(BienBanCase):
    def test_moc_30_ngay(self):
        luc = vn(1, 8)
        self.assertEqual([bb.dem_lan([luc], luc + timedelta(days=30, seconds=s), 30) for s in (-1, 0, 1)], [2, 2, 1])
        self.assertEqual([bb.dem_lan([luc], luc + timedelta(seconds=s), 30) for s in (-1, 0)], [1, 2])  # bien ban cua vi pham xay ra sau thi khong tinh
        self.assertEqual([bb.muc_xu_ly(n) for n in (1, 2, 3, 4, 20)], ["nhac_nho", "bao_to_truong", *["de_xuat_xu_ly"] * 3])
        self.assertEqual(self.lap_chot(luc)["lan_thu"], 1)
        dung_moc, qua_moc = self.them(luc + timedelta(days=30)), self.them(luc + timedelta(days=30, seconds=1))
        i = self.lap([dung_moc])["id"]
        self.assertEqual((self.xem(i)["lan_thu"], self.sua(i, vi_pham_ids=[qua_moc])["lan_thu"]), (2, 1))
        self.assertEqual(self.sua(i, vi_pham_ids=[dung_moc, qua_moc])["lan_thu"], 1)  # tinh theo vi pham moi nhat trong bien ban
        self.assertEqual({e["id"]: e["lan_thu"] for e in self.xem(i)["vi_pham"]}, {dung_moc: 2, qua_moc: 1})

    def test_chin_vi_pham_mot_bien_ban_la_mot_lan(self):
        d = self.chot(self.lap([self.them(vn(19, 8, i)) for i in range(9)])["id"])
        self.assertEqual((d["lan_thu"], d["so_vi_pham"]), (1, 9))
        d = self.lap_chot(vn(19, 9))
        self.assertEqual((d["lan_thu"], d["muc_xu_ly"]), (2, "bao_to_truong"))
        self.assertIn("Đây là lần thứ 2 người lao động bị lập biên bản nhắc nhở trong 30 ngày. Mức xử lý: Nhắc nhở và báo tổ trưởng.", self.chu(d["id"]))
        d = self.lap_chot(vn(19, 10))
        self.assertEqual((d["lan_thu"], d["muc_xu_ly"]), (3, "de_xuat_xu_ly"))
        self.assertEqual(self.lap([self.them(vn(19, 10), self.cuong_id)])["lan_thu"], 1)  # nguoi khac

    def test_ban_nhap_ban_huy_khong_tinh(self):
        self.ky(self.lap_chot(vn(18, 8))["id"])       # da ky: tinh
        cho_ky = self.lap_chot(vn(18, 9))             # cho ky: tinh
        self.huy(self.lap_chot(vn(18, 10))["id"])     # huy sau khi chot: khong tinh
        self.huy(self.lap([self.them(vn(18, 11))])["id"])
        with self.app.state.db.session() as s:
            s.add(BienBan(worker_id=self.cuong_id, vi_pham_luc=vn(18, 9), trang_thai="nhap", anh=[]))
            s.commit()
            self.assertEqual({k: sorted(v) for k, v in bb.cac_luc_da_chot(s, {self.binh_id, self.cuong_id}).items()}, {self.binh_id: [vn(18, 8), vn(18, 9)]})
        d = self.lap([self.them(vn(19, 8))])
        self.assertEqual(d["lan_thu"], 3)
        self.huy(cho_ky["id"])
        self.assertEqual(self.chot(d["id"], 409, phien_ban=d["phien_ban"])[:22], "Biên bản vừa thay đổi ")  # nguoi bam dang thay lan thu 3
        d = self.chot(d["id"])
        self.assertEqual((d["lan_thu"], d["muc_xu_ly"]), (2, "bao_to_truong"))
        self.lap_chot(vn(17, 8))  # lap sau nhung vi pham truoc: bien ban da chot khong doi
        self.assertEqual((self.xem(d["id"])["lan_thu"], self.ban(d["id"]).lan_thu), (2, 2))


class CapSoTest(BienBanCase):
    def test_so_tiep_theo(self):
        with self.app.state.db.session() as s:
            def co(*so):
                s.add_all([BienBan(so=x, vi_pham_luc=vn(1, 1), trang_thai="huy", anh=[]) for x in so])
                s.commit()
                return bb.so_moi(s, 2026)
            self.assertEqual(co(), "BB-2026-0001")
            self.assertEqual(co("BB-2026-0009", "BB-2025-0050", "BB-2027-0001"), "BB-2026-0010")
            self.assertEqual(co("BB-2026-9999"), "BB-2026-10000")
            self.assertEqual(co("BB-2026-10000"), "BB-2026-10001")
            self.assertEqual(bb.so_moi(s, 2028), "BB-2028-0001")

    def test_nam_theo_gio_viet_nam(self):
        cuoi_nam = datetime(2026, 12, 31, 16, 59, 59, tzinfo=timezone.utc)
        for giay, so in ((0, "BB-2026-0001"), (1, "BB-2027-0001")):
            bb.utcnow.return_value = cuoi_nam + timedelta(seconds=giay)
            self.assertEqual(self.lap_chot(vn(20, 8, giay))["so"], so)

    def test_trung_so_thi_lay_so_ke_tiep(self):
        """Nguoi kia chot xong giua luc minh doc so va luc minh luu."""
        cu, that, lan = self.lap_chot(vn(19, 8)), bb.so_moi, []

        def doc_cham(db, nam):
            lan.append(1)
            return cu["so"] if len(lan) == 1 else that(db, nam)
        i = self.lap([self.them()])["id"]
        with mock.patch.object(bb, "so_moi", doc_cham):
            d = self.chot(i)
        self.assertEqual((d["so"], len(lan), d["lan_thu"]), ("BB-2026-0002", 2, 2))
        self.assertEqual(len([p for p in (self.cd.thu_muc / str(i)).iterdir()]), 2)  # mot anh, mot PDF: lan hong khong de lai tep
        self.assertEqual(self.xem(cu["id"])["so"], "BB-2026-0001")


class TepTest(BienBanCase):
    def test_ban_ky(self):
        i = self.lap_chot(vn(20, 8))["id"]
        truoc = self.tat_ca()
        for du_lieu, ten, cau in ((b"MZ\x90\x00", "ky.exe", "Chỉ nhận tệp JPG, PNG hoặc PDF"), (b"<html>", "ky.pdf", "Chỉ nhận tệp JPG, PNG hoặc PDF"),
                                  (BAN_KY["pdf"], "ky.jpg", "Chỉ nhận tệp JPG, PNG hoặc PDF"), (b"", "ky.pdf", "Tệp rỗng"),
                                  (b"%PDF-" + bytes(10 * 1024 * 1024), "ky.pdf", "Tệp lớn hơn 10 MB")):
            self.assertEqual(self.ky(i, du_lieu, ten, 400), cau)
        self.goi("POST", f"/{i}/ban-ky", 422, data={"phien_ban": "x"})
        self.assertEqual(self.tat_ca(), truoc)
        for n, (duoi, kieu) in enumerate((("jpg", "image/jpeg"), ("png", "image/png"), ("pdf", "application/pdf"))):
            i = self.lap_chot(vn(20, 9, n))["id"] if n else i
            self.assertEqual(self.ky(i, BAN_KY[duoi], f"Biên bản.{duoi.upper()}")["loai_ban_ky"], duoi)
            r = self.client.get(f"/api/bien-ban/{i}/ban-ky")
            self.assertEqual((r.content, r.headers["content-type"], r.headers["content-disposition"]),
                             (BAN_KY[duoi], kieu, f'inline; filename="BB-2026-000{n + 1}-da-ky.{duoi}"'))

    def test_ghi_tep_loi_thi_chua_chot(self):
        """Ve PDF loi, o dia day, CSDL loi luc luu: ban nhap con nguyen, chua mat so, khong de lai tep thua."""
        i = self.lap([self.them(anh=False)])["id"]
        truoc = self.tat_ca()
        cau = "Chưa tạo được tệp PDF nên chưa chốt, chưa cấp số. Bản nháp vẫn còn nguyên, hãy thử lại."
        for loi in (mock.patch.object(bb, "ve", side_effect=RuntimeError("hong")), mock.patch.object(bb.os, "fsync", side_effect=OSError("day dia"))):
            with loi, self.assertLogs("uvicorn.error", "ERROR"):
                self.assertEqual(self.chot(i, 400), cau)
            self.assertEqual(self.tat_ca(), truoc)
        with mock.patch.object(bb, "ghi_nhat_ky_he_thong", side_effect=RuntimeError("mat CSDL")), self.assertRaises(RuntimeError):
            self.chot(i)
        self.assertEqual(self.tat_ca(), truoc)
        self.assertEqual(self.chot(i)["so"], "BB-2026-0001")

        a = self.them(vn(20, 9))
        truoc = self.tat_ca()
        with mock.patch.object(bb.os, "fsync", side_effect=OSError("day dia")), self.assertLogs("uvicorn.error", "ERROR"):
            self.assertEqual(self.lap([a], 400), "Chưa lưu được tệp vào ổ đĩa nên chưa thay đổi gì. Hãy thử lại.")
        self.assertEqual(self.tat_ca(), truoc)

    def test_luu_xong_moi_mat_ket_noi_thi_giu_tep(self):
        d = self.lap([self.them()])
        with self.app.state.db.session() as s:
            that, lan = s.commit, []

            def luu():
                that()
                lan.append(1)
                if len(lan) == 2:  # lan 1: mo giao dich moi, lan 2: luu that
                    raise RuntimeError("mat ket noi")
            s.commit = luu
            with self.assertRaises(RuntimeError):
                bb.chot(s, s.get(User, self.ids[GS]), d["id"], d["phien_ban"], self.cd)
        self.assertEqual((self.xem(d["id"])["so"], "Số: BB-2026-0001" in self.chu(d["id"])), ("BB-2026-0001", True))

    def test_anh_con_sau_khi_don_anh_qua_han(self):
        a, nhap, da_xoa = self.them(), self.them(vn(20, 9), self.cuong_id), self.them(vn(20, 8, 30))
        i, j = self.chot(self.lap([a])["id"])["id"], self.lap([nhap])["id"]
        pdf, muon = self.tai(i), vn(20, 10) + timedelta(days=91)
        self.assertEqual(don_minh_chung(self.app.state.db, self.goc, 90, TZ, muon)["loi"], 0)
        bb.utcnow.return_value = muon
        self.assertEqual([self.sk(x).anh for x in (a, nhap, da_xoa)], [None] * 3)
        self.assertEqual((self.tai(i), self.tep()), (pdf, {f"{i}/anh_{a}.jpg", f"{i}/bien_ban.pdf", f"{j}/anh_{nhap}.jpg"}))
        self.chot(j)  # anh goc da xoa, ban nhap van con ban chep
        self.assertEqual(self.tai(j).count(b"/Subtype /Image"), 1)
        k = self.chot(self.lap([da_xoa])["id"])["id"]
        self.assertEqual((self.tai(k).count(b"/Subtype /Image"), "Vi phạm 1: Không còn ảnh." in self.chu(k)), (0, True))

    def test_duong_dan_la_hoac_mat_tep(self):
        i = self.ky(self.lap_chot(vn(20, 8))["id"])["id"]
        (self.cd.thu_muc.parent / "bi_mat.pdf").write_bytes(b"%PDF-bi mat")
        for rel in ("../bi_mat.pdf", str(self.cd.thu_muc.parent / "bi_mat.pdf"), f"{i}/khong_co.pdf"):
            self.doi(BienBan, i, pdf=rel, ban_ky=rel)
            for tep in ("pdf", "ban-ky"):
                self.assertEqual(self.goi("GET", f"/{i}/{tep}", 404), "Không thấy tệp này của biên bản", rel)


class PdfTest(BienBanCase):
    def ghi_tay(self, **kw) -> int:
        r = self.client.post("/api/vi-pham/ghi-tay", data={"loai": "hut_thuoc", "worker_id": self.binh_id, "luc": "2026-10-20T09:15", **kw})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

    def test_noi_dung(self):
        """Camera nhan dung, camera nhan nham nguoi, camera khong ro la ai, ghi tay."""
        ids = [self.them(vn(20, 8)), self.them(vn(20, 8, 20), ai=self.cuong_id, mon_thieu=["hardhat", "vest"]), self.them(vn(20, 8, 40), ai=None),
               self.ghi_tay(mo_ta="Hút thuốc cạnh kho sơn")]
        i = self.lap(ids)["id"]
        self.sua(i, noi_dung="Nhắc đội mũ.\nKhông tái phạm.", y_kien_nguoi_lao_dong="Tôi đồng ý.", nguoi_chung_kien="Phạm Văn Chứng")
        with self.app.state.db.session() as s:
            s.get(Team, self.t1).nha_thau = NhaThau(ten="Công ty An Phát")
            s.commit()
        self.chot(i)
        chu = self.chu(i)
        for cau in ("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM Độc lập - Tự do - Hạnh phúc", "BAN CHỈ HUY CÔNG TRƯỜNG", "Số: BB-2026-0001",
                    "BIÊN BẢN NHẮC NHỞ VI PHẠM AN TOÀN LAO ĐỘNG", "Thời gian lập: 10:00 ngày 20/10/2026", "Địa điểm: Phòng lab",
                    f"Người lập biên bản: {NGUOI_GS}, Giám sát an toàn", "Người vi phạm: Trần Văn Bình", "Người chứng kiến: Phạm Văn Chứng",
                    "Mã công nhân: CN002", "Họ và tên: Trần Văn Bình", "Tổ đội: Tổ cốp pha", "Nhà thầu: Công ty An Phát", "Các vi phạm (4)",
                    f"1 08:00:00 đến 08:00:40 ngày 20/10/2026 Thiếu mũ bảo hộ Camera giám sát phát hiện (Lab). {NGUOI_GS} xác minh lúc 08:30 ngày 20/10/2026.",
                    "2 08:20:00 đến 08:20:40 ngày 20/10/2026 Thiếu mũ bảo hộ, áo phản quang Camera",
                    "4 09:15 ngày 20/10/2026 Hút thuốc sai nơi quy định Hút thuốc cạnh kho sơn "
                    f"{NGUOI_GS} ghi nhận trực tiếp lúc 10:00 ngày 20/10/2026. 4. Ảnh minh chứng",
                    "Vi phạm 1, 08:00:00 ngày 20/10/2026 Vi phạm 2, 08:20:00 ngày 20/10/2026 "
                    f"Camera ban đầu nhận là CN003, {NGUOI_GS} xác định lại là CN002 Trần Văn Bình lúc 08:50 ngày 20/10/2026.",
                    f"Camera ban đầu ghi chưa rõ danh tính, {NGUOI_GS} xác định lại là CN002 Trần Văn Bình lúc 09:10 ngày 20/10/2026.",
                    "Vi phạm 4: Không có ảnh.", "Đây là lần thứ 1 người lao động bị lập biên bản nhắc nhở trong 30 ngày. Mức xử lý: Nhắc nhở.",
                    "Nội dung nhắc nhở Nhắc đội mũ. Không tái phạm.", "Ý kiến của người lao động Tôi đồng ý.", KHONG_PHAI_KY_LUAT, *CHO_KY,
                    "Biên bản BB-2026-0001 Trang 1/"):
            self.assertIn(cau, chu)
        self.assertEqual((chu.count("Camera ban đầu"), self.tai(i).count(b"/Subtype /Image"), "?" in chu), (2, 3, False))
        d = self.xem(i)["vi_pham"]
        self.assertEqual([(e["camera"], e["nguoi_ghi"], e["da_sua_nguoi"], e["nguoi_xac_minh"]) for e in d],
                         [({"ten": "Lab"}, None, False, NGUOI_GS), ({"ten": "Lab"}, None, True, NGUOI_GS), ({"ten": "Lab"}, None, True, NGUOI_GS),
                          (None, NGUOI_GS, False, None)])

    def test_giu_thong_tin_luc_chot(self):
        """Doi ten, chuyen to, doi ten camera, ten nguoi lap sau khi chot: bien ban va PDF khong doi."""
        nhap, i = self.them(worker_id=self.cuong_id), self.lap_chot(vn(20, 8))["id"]
        j = self.lap([nhap])["id"]
        pdf, truoc, ds = self.tai(i), self.xem(i), self.goi("GET", "", 200)["ds"]
        for w in (self.binh_id, self.cuong_id):
            self.doi(Worker, w, full_name="Tên Mới", code=f"M{w}", team_id=self.t2)
        self.doi(CameraGiamSat, self.cam, ten="Camera mới")
        self.doi(User, self.ids[GS], full_name="Giám sát mới")
        self.assertEqual((self.tai(i), self.xem(i), self.goi("GET", "", 200)["ds"][1]), (pdf, truoc, ds[1]))
        self.assertIn("Họ và tên: Tên Mới", self.chu(j))  # ban nhap thi theo du lieu hien tai
        self.huy(i)
        chu = self.chu(i)
        self.assertIn("Họ và tên: Trần Văn Bình Tổ đội: Tổ cốp pha", chu)
        self.assertNotIn("mới", chu.lower())

    def test_chu_khong_chuan(self):
        """Dau go roi (NFD), the danh dau, ky tu dieu khien, bieu tuong la."""
        self.doi(Worker, self.binh_id, full_name=unicodedata.normalize("NFD", "Nguyễn Thị Bưởi"))
        i = self.lap([self.them(loai="ghi_tay", camera_id=None, loai_ghi_tay="khac", mon_thieu=[], nguoi_ghi=self.ids[GS],
                                mo_ta=unicodedata.normalize("NFD", "Đứng dưới tải trọng đang cẩu"))])["id"]
        self.sua(i, noi_dung="Dòng <b>một</b> & hai\r\nDòng\tba \x07\x1b\u200b(hết) </para> &lt;", y_kien_nguoi_lao_dong="Đã hiểu \U0001f9ba \u2116 5")
        self.chot(i)
        chu = self.chu(i)
        for cau in ("Họ và tên: Nguyễn Thị Bưởi", "Đứng dưới tải trọng đang cẩu", "Dòng <b>một</b> & hai Dòng ba (hết) </para> &lt;", "Đã hiểu"):
            self.assertIn(cau, chu)
        self.assertEqual(unicodedata.normalize("NFC", chu), chu)

    def nd(self, n: int, **kw) -> dict:
        """Noi dung in cho n vi pham, khong qua CSDL."""
        v = {"loai": "ghi_tay", "loai_ghi_tay": "hut_thuoc", "mo_ta": None, "mon_thieu": [], "bat_dau_luc": "2026-10-20T08:00:00+07:00",
             "ket_thuc_luc": "2026-10-20T08:00:00+07:00", "camera": None, "ghi": {"ten": NGUOI_GS, "luc": "2026-10-20T09:00:00+07:00"}, "xac_minh": None,
             "sua_nguoi": None, "anh": None, "khong_anh": "Không có ảnh"}
        nd = {"so": "BB-2026-0001", "luc": "2026-10-20T10:00:00+07:00", "don_vi": "Ban chỉ huy", "dia_diem": "Phòng lab", "cua_so_ngay": 30, "lan_thu": 1,
              "muc_xu_ly": "Nhắc nhở.", "noi_dung": None, "y_kien": None, "nguoi_chung_kien": None, "nguoi_lap": {"ten": NGUOI_GS, "vai_tro": "Giám sát an toàn"},
              "cong_nhan": {"ma": "CN002", "ten": "Trần Văn Bình", "to": None, "nha_thau": None}, **kw}
        return {**nd, "vi_pham": [v | {"mo_ta": kw.get("mo_ta")} for _ in range(n)]}

    def test_ba_cho_ky_khong_bi_tach(self):
        so_trang = set()
        for n in (*range(1, 25), 50):
            for noi_dung in (None, "Nhắc nhở.\n" * 9):
                trang = cac_trang(ve_pdf.ve(self.nd(n, noi_dung=noi_dung)))
                so_trang.add(len(trang))
                self.assertEqual([[k for k, t in enumerate(trang) if cho in t] for cho in CHO_KY], [[len(trang) - 1]] * 3, (n, noi_dung))
                self.assertIn(KHONG_PHAI_KY_LUAT, trang[-1])
                chu = " ".join(trang)
                self.assertEqual(sum(f" {i} 08:00 ngày" in chu for i in range(1, n + 1)), n)
                self.assertEqual([f"Trang {k}/{len(trang)}" in t for k, t in enumerate(trang, 1)], [True] * len(trang))
        self.assertGreater(len(so_trang), 2)  # co qua cac cho sang trang

    def test_chu_dai_tu_xuong_dong(self):
        lien = "W" * 900                     # khong co dau cach nao de ngat
        ten = "Công Tằng Tôn Nữ Thị Huyền Trang Anh Thư " * 3
        pdf = ve_pdf.ve(self.nd(3, mo_ta=lien, noi_dung="Dài " * 1000, nguoi_chung_kien="Q" * 200,
                                cong_nhan={"ma": "M" * 30, "ten": ten, "to": "T" * 100, "nha_thau": "N" * 150}))
        dong = [d for trang in cac_dong(pdf) for d in trang]
        self.assertEqual(sum(d.count("W") for d in dong), 3 * 900)  # khong mat chu
        self.assertLessEqual(max(stringWidth(d, ve_pdf.THUONG, 9) for d in dong if set(d) == {"W"}), 50 * mm - 10)
        self.assertLessEqual(max(stringWidth(d, ve_pdf.THUONG, 10.5) for d in dong), ve_pdf.RONG + 0.01)
        trang = cac_trang(pdf)
        self.assertEqual(sum(t.count("Dài") for t in trang), 1000)
        self.assertEqual([[k for k, t in enumerate(trang) if cho in t] for cho in CHO_KY], [[len(trang) - 1]] * 3)

    def test_ten_giong_giao_dien(self):
        js = (GOC / "frontend" / "src" / "lib" / "labels.js").read_text(encoding="utf-8")

        def bang(ten):
            khoi = re.search(rf"export const {ten} = \{{(.*?)\n?\}}", js, re.S).group(1)
            return dict(re.findall(r"(\w+): \[?'([^']*)'", khoi))
        self.assertEqual(bang("DO_BAO_HO"), ve_pdf.TEN_MON)
        self.assertEqual(bang("MUC_XU_LY"), bb.MUC_XU_LY)
        self.assertEqual(bang("TRANG_THAI_BIEN_BAN"), bb.TEN_TRANG_THAI)
        self.assertLessEqual({f"bien_ban_{x}" for x in ("lap", "chot", "ky", "huy")}, set(TEN_HANH_DONG))
        self.assertIn("bien_ban", TEN_DOI_TUONG)


class QuyenTest(BienBanCase):
    def setUp(self):
        super().setUp()
        self.cua_binh = self.ky(self.lap_chot(vn(20, 8))["id"])["id"]
        self.cua_cuong = self.ky(self.chot(self.lap([self.them(worker_id=self.cuong_id)])["id"])["id"])["id"]
        self.sk_moi = self.them(vn(20, 9))
        self.nhap = self.lap([self.them(vn(20, 9, 1))])["id"]

    def test_xem(self):
        for vt in (QT, BCH, GS, TT, NS, BV):
            self.dang_nhap(vt)
            xem_het = vt in (QT, BCH, GS)
            for i, duoc in ((self.cua_binh, xem_het or vt == TT), (self.cua_cuong, xem_het), (self.nhap, xem_het or vt == TT)):
                for p in ("", "/pdf", *(["/ban-ky"] if i != self.nhap else [])):
                    with self.subTest(vai_tro=vt, bien_ban=i, duong_dan=p):
                        r = self.client.get(f"/api/bien-ban/{i}{p}")
                        self.assertEqual(r.status_code, 200 if duoc else 403)
                        if not duoc:
                            self.assertEqual(r.json()["detail"], "Biên bản này không thuộc tổ của bạn" if vt == TT else "Bạn không có quyền xem sự kiện vi phạm")
                        elif not p:
                            self.assertEqual((bool(r.json()["hanh_dong"]), r.json()["co_the_them"] == []), (i == self.nhap and vt in (QT, GS),
                                                                                                           i != self.nhap or vt not in (QT, GS)))
            r = self.client.get("/api/bien-ban")
            self.assertEqual(r.status_code, 200 if xem_het or vt == TT else 403)
            if r.status_code == 200:
                self.assertEqual(([x["id"] for x in r.json()["ds"]], r.json()["tong"]),
                                 ([self.nhap, self.cua_cuong, self.cua_binh], 3) if xem_het else ([self.nhap, self.cua_binh], 2))

    def test_thao_tac(self):
        pb = self.xem(self.nhap)["phien_ban"]
        goi = (("GET", f"/goi-y?vi_pham_id={self.sk_moi}", {}), ("POST", "", {"json": {"vi_pham_ids": [self.sk_moi]}}),
               ("PATCH", f"/{self.nhap}", {"json": {"phien_ban": pb, "noi_dung": "x"}}), ("POST", f"/{self.nhap}/chot", {"json": {"phien_ban": pb}}),
               ("POST", f"/{self.nhap}/ban-ky", {"data": {"phien_ban": pb}, "files": {"file": ("a.pdf", BAN_KY["pdf"])}}),
               ("POST", f"/{self.nhap}/huy", {"json": {"phien_ban": pb, "ly_do": "x"}}))
        truoc = self.tat_ca()
        for vt in (BCH, TT, NS, BV):
            self.dang_nhap(vt)
            for cach, p, kw in goi:
                with self.subTest(vai_tro=vt, goi=f"{cach} {p}"):
                    self.assertEqual(self.goi(cach, p, 403, **kw), "Bạn không có quyền xác minh vi phạm, lập biên bản")
        c = TestClient(self.app)
        for cach, p, kw in (*goi, ("GET", "", {}), *(("GET", f"/{self.cua_binh}{p}", {}) for p in ("", "/pdf", "/ban-ky"))):
            self.assertEqual(c.request(cach, f"/api/bien-ban{p}", **kw).status_code, 401, p)
        self.assertEqual(self.tat_ca(), truoc)
        self.dang_nhap(QT)
        self.assertEqual(self.chot(self.nhap)["trang_thai"], "cho_ky")

    def test_to_truong_chua_gan_to_va_chuyen_to(self):
        self.dang_nhap(TT)
        self.doi(Worker, self.binh_id, team_id=self.t2)
        self.doi(Worker, self.cuong_id, team_id=self.t1)
        self.assertEqual([x["id"] for x in self.goi("GET", "", 200)["ds"]], [self.cua_cuong])  # theo to hien tai cua cong nhan, nhu vi pham
        self.goi("GET", f"/{self.cua_binh}/pdf", 403)
        self.doi(User, self.ids[TT], team_id=None)
        self.doi(Worker, self.binh_id, team_id=None)
        self.assertEqual(self.goi("GET", "", 200)["tong"], 0)
        self.goi("GET", f"/{self.cua_binh}", 403)


@unittest.skipIf(SQLITE, "SQLite trong bo nho chi co mot ket noi")
class CungLucTest(BienBanCase):
    """Hai phien CSDL that bam cung luc."""

    def cung_luc(self, *viec) -> list:
        """Moi viec mot luong, mot phien CSDL. Tra ve ket qua hoac loi bao cho nguoi dung cua tung viec."""
        kq, cho = [None] * len(viec), threading.Barrier(len(viec))

        def chay(k):
            with self.app.state.db.session() as s:
                u = s.get(User, self.ids[GS])
                cho.wait(10)
                try:
                    kq[k] = viec[k](s, u)
                except XuLyViPhamError as e:
                    kq[k] = e
        ds = [threading.Thread(target=chay, args=(k,)) for k in range(len(viec))]
        [t.start() for t in ds]
        [t.join(60) for t in ds]
        return kq

    def chot_boi(self, d: dict):
        return lambda s, u: bb.chot(s, u, d["id"], d["phien_ban"], self.cd).so

    def test_chot_cung_luc_khong_trung_so(self):
        for lan in range(6):
            nhap = [self.lap([self.them(vn(20, 8, lan), w)]) for w in (self.an_id, self.binh_id, self.cuong_id)]
            kq = self.cung_luc(*map(self.chot_boi, nhap))
            self.assertEqual(sorted(map(str, kq)), [f"BB-2026-{lan * 3 + k:04d}" for k in (1, 2, 3)])
            for d, so in zip(nhap, kq):
                self.assertIn(f"Số: {so}", self.chu(d["id"]))
                self.assertEqual(len(list((self.cd.thu_muc / str(d["id"])).iterdir())), 2)

    def test_hai_nguoi_chot_mot_ban_nhap(self):
        for lan in range(6):
            kq = self.cung_luc(*[self.chot_boi(self.lap([self.them(vn(20, 8, lan))]))] * 2)
            self.assertEqual(sorted(type(x).__name__ for x in kq), ["VuaDoiError", "str"], kq)
        self.assertEqual(len([x for x in self.nhat_ky_bb() if x[0] == "bien_ban_chot"]), 6)

    def test_lap_cung_luc_chi_mot_ban_nhap(self):
        for lan in range(6):
            ids = [self.them(vn(20, 8, lan * 2 + k)) for k in (0, 1)]
            kq = self.cung_luc(*[lambda s, u, x=x: bb.tao(s, u, [x], self.cd).id for x in ids])
            self.assertEqual(sorted(type(x).__name__ for x in kq), ["VuaDoiError", "int"], kq)
            self.huy(next(x for x in kq if isinstance(x, int)))

    def test_chot_cung_luc_bao_nham(self):
        """Lap bien ban va bao nham cung mot vi pham: chi mot viec thanh cong."""
        for lan in range(6):
            a = self.them(vn(20, 8, lan))
            kq = self.cung_luc(lambda s, u: bb.tao(s, u, [a], self.cd).id, lambda s, u: bool(xac_minh(s, u, [a], "bao_nham", TZ, ly_do="x")))
            self.assertEqual([isinstance(x, VuaDoiError) for x in kq].count(True), 1, kq)
            self.assertEqual(self.sk(a).trang_thai, "bao_nham" if isinstance(kq[0], VuaDoiError) else "dung")
            if isinstance(kq[0], int):
                self.huy(kq[0])


if __name__ == "__main__":
    unittest.main()
