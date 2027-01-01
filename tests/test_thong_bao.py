"""Test DA6 buoc 4: tao thong bao vi pham (ai nhan, gop nguoi chua ro ten, su kien bi gop, CSDL loi), thong bao bien ban, API cua chuong, don hang
ngay, bien Zalo trong .env, va chot chan de test khong goi Zalo that. Phan gui tin Zalo: test_gui_zalo.py.
Chay: .venv\\Scripts\\python.exe -m unittest discover -s tests -p test_thong_bao.py"""
import os
import re
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_giam_sat_service as goc  # noqa: E402
from app_helpers import FAST_HASH, TZ, vn  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import delete, func, select  # noqa: E402
from sqlalchemy.exc import IntegrityError, OperationalError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402
from test_bien_ban import BienBanCase  # noqa: E402
from test_giam_sat import AO, DU, MU, THIEU  # noqa: E402
from test_phan_quyen import BCH, BV, GS, NS, QT, TT  # noqa: E402
from test_zalo import TOKEN  # noqa: E402

from app import main, zalo_service  # noqa: E402
from app.config import load_app_config  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import CameraGiamSat, SuKienViPham, Team, ThongBao, User, Worker  # noqa: E402
from app.services import bien_ban as bb  # noqa: E402
from app.services import thong_bao as tb  # noqa: E402
from app.services import vi_pham as vp  # noqa: E402
from app.services import xu_ly_vi_pham as xl  # noqa: E402
from app.services.zalo import ZaloBot  # noqa: E402
from app.zalo_service import ZaloService  # noqa: E402
from src.giam_sat import minh_chung as mc  # noqa: E402
from src.giam_sat.danh_tinh import GAN, NGHI_NGO  # noqa: E402
from src.giam_sat.ghi_su_kien import XuLySuKien  # noqa: E402

GOC = Path(__file__).resolve().parents[1]
CHAT = ("chatgiamot", "chatgiahai")
DUOC_BAO = ["admin", "gs", "qt"]  # tai khoan dang hoat dong co quyen xac minh; "admin": ten vai tro cu cua quan tri


def mat_ket_noi(*_, **__):
    raise OperationalError("SELECT 1", None, Exception("mat ket noi"))


class ThongBaoCase(goc.DichVuCase):
    """CSDL va hang ghi that; su kien dua thang vao hang nhu NoiLuuViPham lam. Dong ho cua thong bao la self.gio."""

    def setUp(self):
        super().setUp()
        self.gio = vn(20, 10)
        for mod in (tb, zalo_service):
            self.va(mod, "utcnow", lambda: self.gio)
        with self.db.session() as s:
            t1, t2, cam, cam2 = Team(name="Tổ cốp pha"), Team(name="Tổ cốt thép"), CameraGiamSat(ten="Camera phòng lab"), CameraGiamSat(ten="Camera kho")
            s.add_all([t1, t2, cam, cam2])
            s.flush()
            s.get(Worker, self.a).team_id, s.get(Worker, self.b).team_id = t1.id, t2.id
            s.add_all(User(username=ten, password_hash=FAST_HASH, full_name=f"Người {ten}", role=vt, is_active=not ten.endswith("khoa"), team_id=to)
                      for ten, vt, to in (("qt", QT, None), ("admin", "admin", None), ("gs", GS, None), ("gs_khoa", GS, None), ("bch", BCH, None),
                                          ("tt", TT, t1.id), ("ns", NS, None), ("bv", BV, None)))
            s.commit()
            self.cam, self.cam2 = cam.id, cam2.id
        self.hang = self.mo_hang()

    def mo_hang(self, **kw) -> vp.HangChoGhi:
        hang = vp.HangChoGhi(self.db, thong_bao=tb.BaoViPham(**{"gian_cach_phut": 5, "chat_id": CHAT, "cho_anh_giay": 10, **kw})).start()
        self.addCleanup(hang.dong)
        return hang

    def ghi(self, khoa: str, nguoi: int | None = None, loai: str = "thieu_bao_ho", cam: int | None = None, hang: vp.HangChoGhi | None = None, **kw) -> None:
        hang = hang or self.hang
        hang.luu(khoa, {"camera_id": cam or self.cam, "loai": loai, "worker_id": nguoi, "danh_tinh": "da_xac_dinh" if nguoi else "chua_ro",
                        "diem": 0.5 if nguoi else None, "nguoi_ai_doan": nguoi, "mon_thieu": [MU] if loai == "thieu_bao_ho" else [],
                        "bat_dau_luc": self.gio, "ket_thuc_luc": None, "chi_tiet": {}, **kw})
        self.assertTrue(hang.cho_xong(10))

    def gop(self, khoa: str, vao: str) -> None:
        self.hang.xoa(khoa, vao=vao)
        self.assertTrue(self.hang.cho_xong(10))

    def sk(self, khoa: str) -> SuKienViPham | None:
        with self.db.session() as s:
            return s.scalar(select(SuKienViPham).where(SuKienViPham.khoa == khoa))

    def cac(self, khoa: str | None = None, *trang_thai: str) -> list[ThongBao]:
        q = select(ThongBao).order_by(ThongBao.id)
        if khoa:
            q = q.join(SuKienViPham, ThongBao.su_kien_id == SuKienViPham.id).where(SuKienViPham.khoa == khoa)
        with self.db.session() as s:
            return list(s.scalars(q.where(ThongBao.trang_thai.in_(trang_thai)) if trang_thai else q))

    def ai(self, khoa: str) -> list[str]:
        """Ai dang co thong bao cua su kien nay (khong ke thong bao da bo), moi thong bao mot ten."""
        with self.db.session() as s:
            ten = dict(s.execute(select(User.id, User.username)).all())
        return sorted(ten.get(x.user_id) or x.chat_id for x in self.cac(khoa) if x.trang_thai != tb.BO)

    def dat(self, khoa: str, kenh: str, trang_thai: str) -> None:
        with self.db.session() as s:
            for x in s.scalars(select(ThongBao).join(SuKienViPham, ThongBao.su_kien_id == SuKienViPham.id)
                               .where(SuKienViPham.khoa == khoa, ThongBao.kenh == kenh)):
                x.trang_thai = trang_thai
            s.commit()


TAT_CA = sorted([*DUOC_BAO, *CHAT])


class TaoThongBaoTest(ThongBaoCase):
    def test_vi_pham_moi_bao_dung_nguoi(self):
        for khoa, nguoi, loai, loai_tb in (("a", self.a, "thieu_bao_ho", "vi_pham"), ("b", None, "nguoi_la", "chua_ro")):
            self.ghi(khoa, nguoi, loai)
            self.assertEqual(self.ai(khoa), TAT_CA)
            e = self.sk(khoa)
            for x in self.cac(khoa):
                self.assertEqual((x.loai, x.tieu_de, x.noi_dung, x.duong_dan, x.bien_ban_id, x.tao_luc, x.so_lan_thu, x.xong_luc),
                                 (loai_tb, f"Vi phạm số {e.id}", None, f"/vi-pham/{e.id}", None, self.gio, 0, None))
                web = x.kenh == "web"
                self.assertEqual((x.trang_thai, x.thu_lai_luc), ("chua_doc", None) if web else ("cho_gui", self.gio + timedelta(seconds=10)))
                self.assertEqual((x.user_id is None, x.chat_id is None), (not web, web))

    def test_tat_zalo_thi_khong_co_tin_zalo_nao(self):
        self.ghi("a", self.a, hang=self.mo_hang(chat_id=()))
        self.assertEqual(self.ai("a"), DUOC_BAO)
        self.assertEqual(self.ghi("b", self.a), None)  # cung camera, chi khac la co chat id
        self.assertEqual(self.ai("b"), TAT_CA)

    def test_khong_ai_de_bao_thi_van_luu_su_kien(self):
        with self.db.session() as s:
            for u in s.scalars(select(User)):
                u.is_active = False
            s.commit()
        self.ghi("a", self.a, hang=self.mo_hang(chat_id=()))
        self.assertEqual((self.sk("a").worker_id, self.cac()), (self.a, []))

    def test_khong_bao_loi_nhac_ghi_tay_va_vi_pham_co_tu_truoc(self):
        self.ghi("nhac", self.a, "chua_cham_cong")
        with self.db.session() as s:
            gs = s.scalar(select(User).where(User.username == "gs"))
            xl.ghi_tay(s, gs, "hut_thuoc", self.a, self.gio - timedelta(hours=1), None, None, self.goc, 90, TZ, now=self.gio)
            s.add(SuKienViPham(khoa="cu", camera_id=self.cam, loai="thieu_bao_ho", worker_id=self.a, danh_tinh="da_xac_dinh", mon_thieu=[MU],
                               bat_dau_luc=self.gio - timedelta(minutes=1), chi_tiet={}))
            s.commit()
        self.ghi("cu", self.a, mon_thieu=[MU, AO], ket_thuc_luc=self.gio)  # vi pham co truoc khi co thong bao: doi gi cung khong bao
        self.hang.tep("cu", "anh", "x.jpg")
        self.assertTrue(self.hang.cho_xong(10))
        self.assertEqual((self.sk("cu").anh, len(self.sk("cu").mon_thieu)), ("x.jpg", 2))
        self.assertEqual(self.cac(), [])

    def test_da_xac_minh_thi_khong_bao_nua(self):
        self.ghi("a")
        self.ghi("b")  # bi gop nen chua bao
        i = self.sk("b").id
        with self.db.session() as s:
            xl.xac_minh(s, s.scalar(select(User).where(User.username == "gs")), [i], "dung", TZ)
        self.ghi("b", self.a)  # camera nhan ra ten sau khi nguoi da xac minh
        self.assertEqual((self.ai("b"), self.sk("b").worker_id), ([], None))
        with self.db.session() as s:
            xl.xac_minh(s, s.scalar(select(User).where(User.username == "gs")), [i], "sua_nguoi", TZ, worker_id=self.b)
            self.hang.thong_bao.bao(s, s.get(SuKienViPham, i))  # luong ghi thu lai sau khi mat ket noi thi tuong camera vua nhan ra ten
            s.commit()
        self.assertEqual((self.ai("b"), self.sk("b").worker_id), ([], self.b))


class ChuaRoTest(ThongBaoCase):
    def test_moi_camera_mot_thong_bao_trong_gian_cach(self):
        moc = self.gio

        def luc(phut: float):
            self.gio = moc + timedelta(minutes=phut)
        self.ghi("a")
        self.assertEqual(self.ai("a"), TAT_CA)
        luc(2)
        self.ghi("b", loai="nguoi_la")      # nguoi la va nguoi chua ro tinh chung
        self.ghi("c", cam=self.cam2)        # camera khac thi tinh rieng
        self.ghi("d", self.a)               # da co ten thi luon bao
        self.assertEqual([self.ai(k) for k in "bcd"], [[], TAT_CA, TAT_CA])
        self.hang = self.mo_hang()          # khoi dong lai: tinh tu CSDL
        luc(4.99)
        self.ghi("e")
        luc(5)
        self.ghi("f", loai="nguoi_la")
        luc(9.99)
        self.ghi("g")                       # tinh tu thong bao gan nhat (f), khong tinh tu a
        self.assertEqual([self.ai(k) for k in "efg"], [[], TAT_CA, []])
        self.assertEqual([x.loai for x in self.cac("d")], ["vi_pham"] * 5)
        khong_gop = self.mo_hang(gian_cach_phut=0)
        for k in "hi":
            self.ghi(k, hang=khong_gop)
            self.assertEqual(self.ai(k), TAT_CA)

    def test_bi_gop_nen_chua_bao_sau_do_co_ten_thi_bao_mot_lan(self):
        self.ghi("a")
        self.ghi("b")
        self.assertEqual(self.ai("b"), [])
        self.gio += timedelta(minutes=1)
        self.ghi("b", self.a)
        self.assertEqual((self.ai("b"), {x.loai for x in self.cac("b")}, {x.tao_luc for x in self.cac("b")}), (TAT_CA, {"vi_pham"}, {self.gio}))
        self.ghi("b")            # AI rut ten roi gan lai ten khac
        self.ghi("b", self.b)
        self.ghi("a", self.b)    # a da bao luc chua ro ten: co ten cung khong bao lan nua
        self.assertEqual([self.ai(k) for k in "ab"], [TAT_CA] * 2)

    def test_vi_pham_gop_vao_vi_pham_da_bao(self):
        """Nguoi mat ten thi camera mo su kien moi, co ten lai thi gop vao su kien dau."""
        self.ghi("giu", self.a)
        self.ghi("moi")
        self.assertEqual(self.ai("moi"), TAT_CA)
        self.gop("moi", "giu")
        self.assertIsNone(self.sk("moi"))
        self.assertEqual(self.ai("giu"), TAT_CA)  # moi nguoi van mot thong bao
        self.assertEqual({(x.trang_thai, x.su_kien_id, x.xong_luc) for x in self.cac(None, tb.BO)}, {("bo", self.sk("giu").id, self.gio)})
        self.ghi("sau")  # chua ai nhan duoc gi ve nguoi chua ro ten, nen nguoi tiep theo van duoc bao
        self.assertEqual(self.ai("sau"), TAT_CA)

    def test_da_gui_zalo_roi_moi_gop_thi_van_tinh_gian_cach(self):
        self.ghi("giu", self.a)
        self.ghi("moi")
        self.dat("moi", "zalo", tb.DA_GUI)
        self.gop("moi", "giu")
        self.assertEqual(self.ai("giu"), sorted([*TAT_CA, *CHAT]))  # tin da gui thi khong thu lai duoc
        self.ghi("sau")
        self.assertEqual(self.ai("sau"), [])

    def test_gop_vao_vi_pham_chua_bao_thi_chuyen_thong_bao_sang(self):
        """Su kien chua ro ten cu hon duoc giu lai, su kien co ten da bao thi bi gop vao no."""
        self.ghi("truoc", cam=self.cam)
        self.ghi("giu")
        self.ghi("moi", self.a)
        self.dat("moi", "web", tb.DA_DOC)
        self.assertEqual((self.ai("giu"), self.ai("moi")), ([], TAT_CA))
        self.gop("moi", "giu")
        self.ghi("giu", self.a)  # ngay sau do su kien duoc giu co ten
        i = self.sk("giu").id
        self.assertEqual(self.ai("giu"), TAT_CA)
        self.assertEqual({(x.trang_thai, x.tieu_de, x.duong_dan) for x in self.cac("giu")},
                         {(t, f"Vi phạm số {i}", f"/vi-pham/{i}") for t in ("da_doc", "cho_gui")})

    def test_anh_luu_xong_sau_lenh_gop_van_chuyen_thong_bao_sang(self):
        self.ghi("cu", self.a)
        with self.db.session() as s:
            s.execute(delete(ThongBao))  # coi nhu vi pham nay chua duoc bao
            s.commit()
        self.ghi("moi", self.a)
        hang = vp.HangChoGhi(self.db, thong_bao=self.hang.thong_bao)
        hang.xoa("moi", vao="cu")
        hang.tep("moi", "anh", "2026-10-20/100000_0123456789ab.jpg")  # hai thay doi cua cung su kien nhap lam mot
        self.addCleanup(hang.start().dong)
        self.assertTrue(hang.cho_xong(10))
        self.assertEqual((self.sk("moi"), self.ai("cu")), (None, TAT_CA))

    def test_gop_ma_vi_pham_duoc_giu_khong_co_trong_csdl(self):
        self.ghi("moi", self.a)
        self.gop("moi", "khong_co")
        self.assertEqual((self.sk("moi"), self.cac()), (None, []))


class GopThatTest(ThongBaoCase):
    """Qua XuLySuKien va NoiLuuViPham that, thoi gian ao (nhu NoiLuuTest): dung khoa cua su kien duoc giu toi duoc hang ghi."""
    chay, dong = goc.NoiLuuTest.chay, goc.NoiLuuTest.dong

    def setUp(self):
        super().setUp()
        st = {**self.cfg.settings, "giam_sat": {**self.cfg.settings["giam_sat"], "fps": 5, "xac_nhan_thieu_giay": 3.0, "dong_sau_giay": 10.0,
                                                "mat_dau_giay": 1.0, "clip_truoc_giay": 5, "clip_sau_giay": 5}}
        self.nl = vp.NoiLuuViPham(self.hang, self.cam, TZ, {"CN001": self.a, "CN002": self.b}, lambda: self.gio)
        self.xl, self.i = XuLySuKien(st, mc.MinhChung(self.goc, st, goc.MatApp(), self.nl.dat_ten), self.nl), 0

    def test_mat_ten_roi_co_lai_thi_con_mot_vi_pham_moi_nguoi_mot_thong_bao(self):
        self.chay(0.2, (DU, DU), ("CN001", GAN))
        self.chay(5, (THIEU, DU))
        self.chay(12, (THIEU, DU), (None, NGHI_NGO), xoa=True)
        mot, hai = self.ds()
        self.assertEqual([self.ai(e.khoa) for e in (mot, hai)], [TAT_CA] * 2)
        self.chay(5, (THIEU, DU), ("CN001", GAN))
        self.dong()
        e, = self.ds()
        self.assertEqual((e.id, self.ai(e.khoa), len(self.cac(e.khoa, tb.BO))), (mot.id, TAT_CA, 5))


class LoiCsdlTest(ThongBaoCase):
    def test_mat_ket_noi_sau_khi_da_luu_thi_khong_tao_trung(self):
        commit, hong = Session.commit, []

        def luu_xong_moi_bao_loi(s):
            commit(s)
            if hong:
                hong.pop()
                mat_ket_noi()
        for khoa, nguoi, ai in (("a", self.a, TAT_CA), ("b", None, TAT_CA), ("c", None, [])):  # c: bi gop, ghi lai cung van chua bao
            hong.append(1)
            with mock.patch.object(Session, "commit", luu_xong_moi_bao_loi):
                self.ghi(khoa, nguoi)
            self.assertEqual((hong, self.ai(khoa)), ([], ai), khoa)
        self.assertEqual(len(self.ds()), 3)

    def test_mat_ket_noi_luc_tao_thong_bao_thi_ghi_lai_ca_hai(self):
        tao, lan = tb._tao, []

        def hong_lan_dau(*a, **kw):
            lan.append(1)
            return mat_ket_noi() if len(lan) == 1 else tao(*a, **kw)
        with mock.patch.object(tb, "_tao", hong_lan_dau):
            self.ghi("a", self.a)
        self.assertEqual((len(lan), self.ai("a"), len(self.ds())), (2, TAT_CA, 1))

    def test_loi_tao_thong_bao_khong_lam_mat_su_kien(self):
        khong_co = SimpleNamespace(id=99999, role=QT)  # khoa ngoai sai: loi that cua CSDL, giua savepoint
        for khoa, ham, kw, so_lan in (("a", "_tao", {"side_effect": RuntimeError("hong")}, 1), ("b", "_tao", {"side_effect": mat_ket_noi}, vp.THU_THONG_BAO),
                                      ("c", "_dang_hoat_dong", {"return_value": [khong_co]}, 1)):
            with mock.patch.object(tb, ham, **kw) as m, self.assertLogs("uvicorn.error", "WARNING") as nk:
                self.ghi(khoa, self.a)
            self.assertEqual((self.sk(khoa).worker_id, self.cac(khoa), m.call_count), (self.a, [], so_lan), khoa)
            self.assertEqual(self.hang.so_bi_bo, 0)
            self.assertIn("khong tao duoc thong bao" if khoa != "b" else "chua luu duoc su kien", nk.output[0])
        self.ghi("d", self.a)  # het loi thi lai bao nhu thuong
        self.assertEqual(self.ai("d"), TAT_CA)

    def test_loi_chuyen_thong_bao_khong_can_viec_gop(self):
        self.ghi("giu", self.a)
        self.ghi("moi")
        with mock.patch.object(tb.BaoViPham, "gop", side_effect=RuntimeError("hong")), self.assertLogs("uvicorn.error", "WARNING"):
            self.gop("moi", "giu")
        self.assertEqual((self.sk("moi"), self.ai("giu")), (None, TAT_CA))


class BaoBienBanTest(BienBanCase):
    """Cac to truong, ban chi huy them vao: bi khoa, to khac, chung chat id."""

    def setUp(self):
        super().setUp()
        self.app.state.bien_ban = replace(self.cd, zalo=True)
        with self.app.state.db.session() as s:
            s.get(User, self.ids[TT]).zalo_chat_id, s.get(User, self.ids[BCH]).zalo_chat_id = "chattt", "chatbch"
            s.add_all(User(username=ten, password_hash=FAST_HASH, full_name=ten, role=vt, is_active=not ten.endswith("khoa"), team_id=to, zalo_chat_id=chat)
                      for ten, vt, to, chat in (("tt_khoa", TT, self.t1, "chatkhoa"), ("tt_to2", TT, self.t2, "chatto2"), ("tt_khong_to", TT, None, "chatkt"),
                                                ("bch_khoa", BCH, None, "chatkhoa2"), ("bch_chung", BCH, None, "chattt"), ("bch_khong_zalo", BCH, None, None)))
            s.commit()

    def tb(self, bien_ban_id: int | None = None) -> list[ThongBao]:
        q = select(ThongBao).order_by(ThongBao.id)
        with self.app.state.db.session() as s:
            return list(s.scalars(q if bien_ban_id is None else q.where(ThongBao.bien_ban_id == bien_ban_id)))

    def ai(self, d: dict) -> tuple[list[str], list[str]]:
        """(tai khoan nhan tren web, chat id nhan qua Zalo)"""
        with self.app.state.db.session() as s:
            ten = dict(s.execute(select(User.id, User.username)).all())
        ds = self.tb(d["id"])
        return sorted(ten[x.user_id] for x in ds if x.kenh == "web"), sorted(x.chat_id for x in ds if x.kenh == "zalo")

    def test_lan_2_bao_to_truong_tu_lan_3_them_ban_chi_huy(self):
        mot, hai = self.lap_chot(vn(20, 7)), self.lap_chot(vn(20, 8))
        self.assertEqual((mot["lan_thu"], self.ai(mot)), (1, ([], [])))
        self.assertEqual((hai["lan_thu"], self.ai(hai)), (2, ([TT], ["chattt"])))
        ba = self.lap_chot(vn(20, 9))
        self.assertEqual((ba["lan_thu"], self.ai(ba)), (3, (sorted([BCH, "bch_chung", "bch_khong_zalo", TT]), ["chatbch", "chattt"])))  # chung chat id: mot tin
        for d, muc in ((hai, "Nhắc nhở và báo tổ trưởng"), (ba, "Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động")):
            for x in self.tb(d["id"]):
                self.assertEqual((x.loai, x.su_kien_id, x.duong_dan, x.tieu_de, x.noi_dung, x.tao_luc),
                                 ("bien_ban", None, f"/vi-pham/bien-ban/{d['id']}", f"Biên bản {d['so']}",
                                  f"CN002 Trần Văn Bình, Tổ cốp pha\nLần thứ {d['lan_thu']} trong 30 ngày. {muc}.", vn(20, 10)))
                self.assertEqual((x.trang_thai, x.thu_lai_luc), ("chua_doc", None) if x.kenh == "web" else ("cho_gui", vn(20, 10)))

    def test_tat_zalo_thi_chi_bao_tren_web(self):
        self.app.state.bien_ban = self.cd
        self.lap_chot(vn(20, 7))
        self.assertEqual(self.ai(self.lap_chot(vn(20, 8))), ([TT], []))

    def test_khong_co_ai_de_bao_van_chot_duoc(self):
        self.doi(User, self.ids[TT], is_active=False)
        self.lap_chot(vn(20, 7))
        d = self.lap_chot(vn(20, 8))
        self.assertEqual((d["trang_thai"], d["lan_thu"], self.ai(d)), ("cho_ky", 2, ([], [])))
        # cong nhan khong thuoc to nao: to truong chua gan to khong duoc coi la to truong cua nguoi do
        so = [self.chot(self.lap([self.them(vn(20, h), self.an_id)])["id"]) for h in (6, 7, 8)]
        self.assertEqual([self.ai(x) for x in so[:2]], [([], []), ([], [])])
        self.assertEqual(self.ai(so[2])[0], sorted([BCH, "bch_chung", "bch_khong_zalo"]))
        self.assertTrue(self.tb(so[2]["id"])[0].noi_dung.startswith("CN001 Nguyễn Văn An\nLần thứ 3"))

    def test_cung_giao_dich_voi_chot(self):
        self.lap_chot(vn(20, 7))
        i = self.lap([self.them(vn(20, 8))])["id"]
        with mock.patch.object(bb, "ve", side_effect=RuntimeError("hong")), self.assertLogs("uvicorn.error", "ERROR"):
            self.chot(i, 400)
        with mock.patch.object(bb, "bao_bien_ban", side_effect=RuntimeError("hong")), self.assertRaises(RuntimeError):
            self.chot(i)
        self.assertEqual((self.ban(i).trang_thai, self.ban(i).so, self.tb()), ("nhap", None, []))
        so_moi, lan = bb.so_moi, []

        def trung_so(*a):  # nguoi khac vua lay so nay: lam lai tu dau
            lan.append(1)
            return "BB-2026-0001" if len(lan) == 1 else so_moi(*a)
        with mock.patch.object(bb, "so_moi", trung_so):
            d = self.chot(i)
        self.assertEqual((len(lan), d["so"], self.ai(d)), (2, "BB-2026-0002", ([TT], ["chattt"])))

    def test_chi_bao_luc_chot(self):
        self.lap_chot(vn(20, 7))
        i = self.lap([self.them(vn(20, 8))])["id"]
        self.sua(i, noi_dung="x")
        self.assertEqual(self.tb(), [])
        self.chot(i)
        n = len(self.tb())
        self.ky(i)
        self.assertEqual((n, len(self.tb())), (2, 2))


class ChuongTest(BienBanCase):
    """API cua chuong tren thanh tren."""

    def chuong(self, ma: int = 200, **kw) -> dict:
        r = self.client.get("/api/thong-bao", params=kw)
        self.assertEqual(r.status_code, ma, r.text)
        return r.json()

    def bao_vp(self, *sk: int) -> None:
        with self.app.state.db.session() as s:
            for i in sk:
                tb.BaoViPham(gian_cach_phut=0, chat_id=CHAT).bao(s, s.get(SuKienViPham, i))
                s.flush()
            s.commit()

    def test_noi_dung_theo_csdl_luc_doc(self):
        self.bao_vp(self.sk_binh, self.sk_chua_ro, self.sk_la)
        d = self.chuong()
        self.assertEqual((d["chua_doc"], d["tong"]), (3, 3))
        self.assertEqual([(x["tieu_de"], x["noi_dung"]) for x in d["ds"]],
                         [("Người lạ", "Chưa rõ danh tính, Lab"), ("Thiếu mũ bảo hộ, áo phản quang", "Chưa rõ danh tính, Lab"),
                          ("Thiếu mũ bảo hộ", "CN002 Trần Văn Bình, Lab")])
        self.assertEqual({**d["ds"][2], "id": None}, {"id": None, "loai": "vi_pham", "tieu_de": "Thiếu mũ bảo hộ", "noi_dung": "CN002 Trần Văn Bình, Lab",
                                                     "duong_dan": f"/vi-pham/{self.sk_binh}", "luc": "2026-10-20T10:00:00+07:00", "da_doc": False,
                                                     "da_huy": False})
        self.doi(SuKienViPham, self.sk_chua_ro, worker_id=self.cuong_id)
        self.doi(Worker, self.binh_id, full_name="Trần Văn Bình Minh")
        d = self.chuong()
        self.assertEqual([(x["loai"], x["noi_dung"]) for x in d["ds"][1:]], [("vi_pham", "CN003 Lê Văn Cường, Lab"), ("vi_pham", "CN002 Trần Văn Bình Minh, Lab")])

    def test_moi_nguoi_chi_thay_va_danh_dau_cua_minh(self):
        self.bao_vp(self.sk_binh, self.sk_la)
        cua_gs = self.chuong()["ds"]
        self.dang_nhap(QT)
        d = self.chuong()
        self.assertEqual((d["chua_doc"], {x["id"] for x in d["ds"]} & {x["id"] for x in cua_gs}), (2, set()))
        for i in (cua_gs[0]["id"], 99999):
            self.assertEqual(self.client.post(f"/api/thong-bao/{i}/da-doc").status_code, 404)
        self.assertEqual(self.client.post(f"/api/thong-bao/{d['ds'][1]['id']}/da-doc").json(), {"ok": True})
        sau = self.chuong()
        self.assertEqual((sau["chua_doc"], sau["tong"], [x["da_doc"] for x in sau["ds"]]), (1, 2, [False, True]))
        self.bao_vp(self.sk_mai)  # den sau khi danh sach da hien: van la chua doc
        self.assertEqual(self.client.post("/api/thong-bao/da-doc-het", json={"den_id": d["ds"][0]["id"]}).json(), {"ok": True})
        self.assertEqual([x["da_doc"] for x in self.chuong()["ds"]], [False, True, True])
        self.dang_nhap(GS)
        self.assertEqual(self.chuong()["chua_doc"], 3)
        with self.app.state.db.session() as s:
            zalo = s.execute(select(ThongBao.trang_thai, func.count()).where(ThongBao.kenh == "zalo").group_by(ThongBao.trang_thai)).all()
        self.assertEqual([tuple(x) for x in zalo], [("cho_gui", 6)])  # danh dau tren web khong dung toi tin Zalo

    def test_danh_dau_dung_luc_thong_bao_vua_doi(self):
        """Yeu cau nao cung doc tai khoan truoc. Thong bao doi, hoac den, sau luc do: MariaDB khong cho sua dong moi hon luc bat dau doc (loi 1020)."""
        self.bao_vp(self.sk_binh, self.sk_la)
        moi, cu = self.chuong()["ds"]

        def sau_khi_da_doc(doi, danh_dau):
            with self.app.state.db.session() as s:
                u = s.scalar(select(User).where(User.username == GS))
                doi()
                danh_dau(s, u)
        sau_khi_da_doc(lambda: self.doi(ThongBao, cu["id"], trang_thai="bo"), lambda s, u: tb.danh_dau_da_doc(s, u, cu["id"]))
        self.assertEqual([x["id"] for x in self.chuong()["ds"]], [moi["id"]])  # da bo thi khong song lai thanh da doc
        sau_khi_da_doc(lambda: self.bao_vp(self.sk_mai), lambda s, u: tb.danh_dau_het(s, u, moi["id"]))
        self.assertEqual([x["da_doc"] for x in self.chuong()["ds"]], [False, True])

    def test_so_dong(self):
        self.bao_vp(self.sk_binh, self.sk_chua_ro, self.sk_la)
        self.assertEqual((len(self.chuong(so_dong=2)["ds"]), self.chuong(so_dong=2)["tong"], len(self.chuong(so_dong=100000)["ds"])), (2, 3, 3))
        self.chuong(422, so_dong=0)
        with mock.patch.dict(self.app.state.settings["web"], max_page_size=2):
            self.assertEqual(len(self.chuong(so_dong=100000)["ds"]), 2)

    def test_quyen(self):
        self.bao_vp(self.sk_binh)
        goi = lambda: (self.client.get("/api/thong-bao"), self.client.post("/api/thong-bao/1/da-doc"),  # noqa: E731
                       self.client.post("/api/thong-bao/da-doc-het", json={"den_id": 1}))
        for vt in (NS, BV):
            self.dang_nhap(vt)
            self.assertEqual([r.status_code for r in goi()], [403] * 3, vt)
        for vt in (BCH, TT):  # co chuong, nhung vi pham moi khong bao cho hai vai tro nay
            self.dang_nhap(vt)
            self.assertEqual(self.chuong(), {"chua_doc": 0, "tong": 0, "ds": []})
        self.client.cookies.clear()
        self.assertEqual([r.status_code for r in goi()], [401] * 3)

    def test_bien_ban_huy_sau_khi_bao_va_to_truong_chi_thay_to_minh(self):
        self.lap_chot(vn(20, 7))
        d = self.lap_chot(vn(20, 8))
        self.dang_nhap(TT)
        x, = self.chuong()["ds"]
        self.assertEqual({**x, "id": None}, {
            "id": None, "loai": "bien_ban", "tieu_de": "Biên bản BB-2026-0002",
            "noi_dung": "CN002 Trần Văn Bình, Tổ cốp pha\nLần thứ 2 trong 30 ngày. Nhắc nhở và báo tổ trưởng.",
            "duong_dan": f"/vi-pham/bien-ban/{d['id']}", "luc": "2026-10-20T10:00:00+07:00", "da_doc": False, "da_huy": False})
        self.doi(Worker, self.binh_id, team_id=self.t2)  # Binh sang to khac: to truong cu khong xem duoc bien ban nua
        self.assertEqual(self.chuong(), {"chua_doc": 0, "tong": 0, "ds": []})
        self.assertEqual(self.client.post(f"/api/thong-bao/{x['id']}/da-doc").status_code, 404)
        self.doi(Worker, self.binh_id, team_id=self.t1)
        self.dang_nhap(GS)
        self.huy(d["id"])
        self.dang_nhap(TT)
        self.assertEqual(self.chuong(), {"chua_doc": 1, "tong": 1, "ds": [{**x, "da_huy": True}]})


class DonThongBaoTest(ThongBaoCase):
    def them(self, *ngay: float) -> None:
        with self.db.session() as s:
            u = s.scalar(select(User.id).where(User.username == "qt"))
            for n in ngay:
                chung = dict(loai="vi_pham", tieu_de=f"{n}", tao_luc=self.gio - timedelta(days=n))
                s.add_all([ThongBao(kenh="web", user_id=u, trang_thai="chua_doc", **chung), ThongBao(kenh="zalo", chat_id="c", trang_thai="da_gui", **chung)])
            s.commit()

    def test_xoa_thong_bao_qua_han_luu(self):
        self.them(89.9, 90.1, 200)
        self.assertEqual(tb.don_thong_bao(self.db, 90), 4)
        self.assertEqual([x.tieu_de for x in self.cac()], ["89.9"] * 2)
        with self.assertRaises(ValueError):
            tb.don_thong_bao(self.db, 0)
        self.assertEqual(len(self.cac()), 2)

    def test_ung_dung_don_luc_khoi_dong_ke_ca_khi_don_anh_loi(self):
        self.them(1, 91)
        app = create_app(self.cfg, start_gate=False)
        self.addCleanup(app.state.db.engine.dispose)
        with mock.patch.object(main, "don_minh_chung", side_effect=OSError("hong")), self.assertLogs("uvicorn.error", "ERROR"), TestClient(app):
            pass
        self.assertEqual({x.tieu_de for x in self.cac()}, {"1"})


class CauHinhTest(unittest.TestCase):
    def doc(self, chu: str):
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ):
            for ten in ("ZALO_ENABLED", "ZALO_DIA_CHI_WEB", "ZALO_BOT_TOKEN", "ZALO_CHAT_ID"):
                os.environ.pop(ten, None)
            tep = Path(t) / "thu.env"
            tep.write_text(chu, encoding="utf-8")
            return load_app_config(tep)

    def test_hai_bien_moi(self):
        for chu, bat, web in (("", None, None), ("ZALO_ENABLED=\nZALO_DIA_CHI_WEB=\n", None, None), ("ZALO_ENABLED=1\n", True, None),
                              ("ZALO_ENABLED=0\nZALO_DIA_CHI_WEB= http://192.168.1.10:8000 \n", False, "http://192.168.1.10:8000")):
            cfg = self.doc(chu)
            self.assertEqual((cfg.zalo_enabled, cfg.zalo_dia_chi_web), (bat, web), chu)

    def test_env_uu_tien_hon_settings(self):
        for yaml, env, kq in ((False, None, False), (True, None, True), (True, False, False), (False, True, True)):
            cfg = self.doc(f"ZALO_BOT_TOKEN={TOKEN}\n")
            cfg.settings["vi_pham"]["zalo"]["bat"], cfg.zalo_enabled = yaml, env
            self.assertEqual(ZaloService(cfg, None, ".").bat, kq)
        for yaml, env, kq in ((None, None, None), ("http://may:1/", None, "http://may:1"), ("http://may:1", "https://web.vn/", "https://web.vn"),
                              (None, "http://localhost:8000", None), ("http://may:1", "may", None)):
            cfg = self.doc("")
            cfg.settings["vi_pham"]["zalo"]["dia_chi_web"], cfg.zalo_dia_chi_web = yaml, env
            self.assertEqual(ZaloService(cfg, None, ".").dia_chi_web, kq)

    def test_env_mau_co_hai_dong_moi_va_de_trong(self):
        dong = (GOC / ".env.example").read_text(encoding="utf-8").splitlines()
        self.assertEqual([d for d in dong if re.match(r"#? ?ZALO_\w+=", d)], ["ZALO_BOT_TOKEN=", "ZALO_CHAT_ID=", "# ZALO_ENABLED=", "# ZALO_DIA_CHI_WEB="])


class ChanZaloThatTest(unittest.TestCase):
    """Test khong goi Zalo that, ke ca khi .env cua may co token va ZALO_ENABLED=1 (chot chan o app_helpers.py)."""

    def test_env_co_token_va_bat_ma_trong_test_van_tat(self):
        with tempfile.TemporaryDirectory() as t:
            tep = Path(t) / "thu.env"
            tep.write_text(f"ZALO_ENABLED=1\nZALO_BOT_TOKEN={TOKEN}\nZALO_CHAT_ID=a,b\nZALO_DIA_CHI_WEB=http://may:1\n", encoding="utf-8")
            cfg = load_app_config(tep)
        self.assertEqual((cfg.zalo_enabled, cfg.zalo_bot_token, cfg.zalo_chat_id, cfg.zalo_dia_chi_web), (False, None, (), None))
        self.assertFalse(ZaloService(cfg, None, ".").bat)
        self.assertFalse(main.app.state.bien_ban.zalo)  # ung dung tao tu .env that luc import app.main

    def test_httpx_khong_ra_duoc_mang(self):
        with self.assertRaisesRegex(AssertionError, "mang that"):
            ZaloBot(TOKEN).gui_chu("x", "y")

    def test_moi_tep_test_tao_ung_dung_deu_import_app_helpers_truoc(self):
        for tep in sorted((GOC / "tests").glob("test_*.py")):
            chu = tep.read_text(encoding="utf-8")
            if co := re.search(r"^ *from app\.main import|^ *from app import .*\bmain\b|^ *from scripts.*seed_demo", chu, re.M):
                self.assertRegex(chu[:co.start()], r"(?m)^from app_helpers import", tep.name)

    def test_do_toc_do_giam_sat_khong_gui_zalo(self):
        from scripts.do_toc_do_giam_sat import cau_hinh_tam
        cfg = SimpleNamespace(settings={"paths": {}}, zalo_enabled=True)
        with mock.patch("app.config.load_app_config", return_value=cfg):
            self.assertIs(cau_hinh_tam(Path("."), "a", "b").zalo_enabled, False)


class SavepointTest(ThongBaoCase):
    def test_loi_khoa_ngoai_trong_savepoint_khong_huy_phan_da_ghi(self):
        """Chac rang cach dung savepoint chay dung tren CSDL dang test (SQLite, MariaDB)."""
        with self.db.session() as s:
            s.add(Team(name="Tổ mới"))
            s.flush()
            with self.assertRaises(IntegrityError), s.begin_nested():
                s.add(ThongBao(kenh="web", user_id=99999, loai="vi_pham", tieu_de="x", trang_thai="chua_doc"))
            s.commit()
        with self.db.session() as s:
            self.assertEqual((s.scalar(select(func.count(Team.id)).where(Team.name == "Tổ mới")), self.cac()), (1, []))


if __name__ == "__main__":
    unittest.main()
