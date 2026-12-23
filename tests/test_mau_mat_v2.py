"""DA1 phan D, E: mau khuon mat v2 (PROMPT_DA1_KHUON_MAT.md muc G).

K14 kho mau chi nap dung model_version; so mau toi thieu tinh theo mo hinh dang dung.
K15 bo_nho va mariadb_vector (30 nguoi x 5 mau, vector ngau nhien; chi chay tren MariaDB): cung nguoi dung dau, diem
    lech < 1e-4, cung ket luan; ghi thoi gian truy van. Diem nguoi THU HAI chi tinh tren ung vien (co mau trong top_k
    cua it nhat 1 vector): nguoi thu hai o xa co the bi bo sot -> diem khong cao hon bo_nho, ket luan khoang cach
    van nhu bo_nho.
K16 dang ky: mo, nho, gia mao, giong nguoi khac, khong giong mau cu, mau tot -> 5 lan tu choi dung cau, 1 lan nhan.
K17 xoa mau, xoa het, cho nghi viec -> mat ca dong mau_mat_vector (MariaDB).
K18 tao_lai chay hai lan -> lan hai khong tao them; mau cu con nguyen.
K19 migration 0002 upgrade / downgrade tren SQLite va MariaDB: khong loi, du lieu cu giu nguyen; bang vector tao bang
    migration giong het bang tao bang create_all (MariaDB).
Chay tren MariaDB: dat TEST_DATABASE_URL (tests/app_helpers.py).
"""
import copy
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app_helpers import SETTINGS, TEST_DB, add_admin, add_worker, face, make_db, near, reset_db  # noqa: E402
from sqlalchemy import func, select, text  # noqa: E402

from app.db import Database, utcnow  # noqa: E402
from app.models import BANG_VECTOR, FaceSample, Worker  # noqa: E402
from app.phien_ban_csdl import ha_cap, head, nang_cap, phien_ban_hien_tai  # noqa: E402
from app.services import cong_nhan, kho_vector  # noqa: E402
from app.services.dang_ky_mat import CAMERA, DangKyMat, DangKyMatError  # noqa: E402
from app.services.nhan_dien import NhanDien, vector_to_embedding  # noqa: E402
from app.services.tao_lai_mau import tao_lai  # noqa: E402
from src.face.face_detector import Faces  # noqa: E402
from src.face.match import l2_normalize  # noqa: E402
from src.face.recognizers.factory import MO_HINH  # noqa: E402

MARIADB = not TEST_DB.startswith("sqlite")
NGUONG_AURA = {"match_threshold": 0.40, "match_margin": 0.05}


def face_cfg(recognizer="sface", backend="bo_nho", **kw) -> dict:
    f = copy.deepcopy(SETTINGS["face"])
    f.update(recognizer=recognizer, match_backend=backend, **kw)
    f.setdefault("nguong", {})["auraface"] = dict(NGUONG_AURA)
    return f


def them_mau(s, worker_id: int, vec: np.ndarray, model_version: str, k: int = 0) -> FaceSample:
    fs = FaceSample(worker_id=worker_id, embedding=vector_to_embedding(vec, vec.size), quality=0.9,
                    thumb_path=f"{worker_id}/v_{model_version}_{k}.jpg", source="upload", model_version=model_version,
                    dim=vec.size)
    s.add(fs)
    s.flush()
    kho_vector.ghi(s, fs, vec)
    return fs


def so_dong_vector(s) -> int:
    return s.execute(text(f"SELECT COUNT(*) FROM {BANG_VECTOR}")).scalar()


# --- anh gia cho dang ky: pixel (0,0) kenh 0 = chi so vector, kenh 1 = rong mat (px), kenh 2 = 1 -> anh mo;
#     pixel (1,0) kenh 0 = 1 -> mat gia (chong gia mao tra diem thap)
def anh(chi_so: int, rong: int = 90, mo: bool = False, gia: bool = False) -> np.ndarray:
    img = np.full((240, 320, 3), 128, np.uint8)
    img[0, 0] = (chi_so, rong, int(mo))
    img[1, 0, 0] = int(gia)
    return img


class Det:
    def detect(self, image, long_side=None):
        return Faces(np.asarray([face(100, 60, int(image[0, 0, 1]), score=0.95)], np.float32).reshape(-1, 15))


class Emb:
    def align(self, image, row):
        rng = np.random.default_rng(0)
        out = (np.full((112, 112, 3), 120, np.uint8) if image[0, 0, 2]
               else rng.integers(0, 255, (112, 112, 3), dtype=np.uint8))  # nhieu hat: Laplacian lon (net)
        out[0, 0] = (image[0, 0, 0], 0, 0)
        return out

    def embed_aligned(self, aligned):
        return near(int(aligned[0, 0, 0]), seed=99)


class Anti:
    def p_that(self, image, row):
        return 0.1 if image[1, 0, 0] else 0.95


class RecGia:
    """Bo nhan dang gia cua 1 mo hinh khac (512 chieu): vector tu chi so anh."""
    ten, phien_ban, dim = "thu", "thu_512", 512

    def __init__(self):
        self.so_lan = 0

    def embed(self, ds):
        self.so_lan += len(ds)
        out = np.zeros((len(ds), 512), np.float32)
        for i, a in enumerate(ds):
            out[i, int(a[0, 0, 0])] = 1.0
        return out


class CoSo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = make_db()
        self.s = self.db.session()
        self.admin = add_admin(self.s)

    def tearDown(self):
        self.s.close()
        self.db.engine.dispose()
        self.tmp.cleanup()


class K14KhoMauTheoMoHinhTest(CoSo):
    def test_k14_chi_nap_mau_cua_mo_hinh_dang_dung(self):
        an = add_worker(self.s, "CN001", "Nguyễn Văn An", face_index=0)                 # 3 mau SFace
        binh = add_worker(self.s, "CN002", "Trần Thị Bình", face_index=1, n_samples=2)  # 2 mau SFace
        rng = np.random.default_rng(1)
        tam = l2_normalize(rng.standard_normal(512).astype(np.float32))
        for k in range(3):  # Binh: 3 mau AuraFace
            them_mau(self.s, binh.id, l2_normalize(tam + 0.05 * rng.standard_normal(512).astype(np.float32)),
                     "auraface_v1", k)
        self.s.commit()

        sface = NhanDien(face_cfg("sface"))
        self.assertEqual((sface.phien_ban, sface.dim), ("sface_2021dec", 128))
        self.assertEqual(set(sface.gallery(self.s)), {an.id})  # Binh chi co 2 mau SFace (< min_samples 3)
        self.assertEqual(sface.nhan_dien(self.s, [near(0, seed=50)]).ma, an.id)
        self.assertIsNone(sface.nhan_dien(self.s, [near(1, seed=50)]).ma)

        aura = NhanDien(face_cfg("auraface"))
        self.assertEqual((aura.phien_ban, aura.dim), ("auraface_v1", 512))
        g = aura.gallery(self.s)
        self.assertEqual((set(g), g[binh.id].shape), ({binh.id}, (3, 512)))  # mau SFace cua An khong nap
        self.assertEqual(aura.nhan_dien(self.s, [tam]).ma, binh.id)
        with self.assertRaises(ValueError):  # vector 128 chieu voi mo hinh 512 chieu
            aura.nhan_dien(self.s, [near(0)])

    def test_mo_hinh_khop_lop_nhan_dang(self):
        from src.face.recognizers.auraface import AuraFaceRecognizer
        from src.face.recognizers.sface import SFaceRecognizer
        self.assertEqual(MO_HINH["sface"], (SFaceRecognizer.phien_ban, SFaceRecognizer.dim))
        self.assertEqual(MO_HINH["auraface"], (AuraFaceRecognizer.phien_ban, AuraFaceRecognizer.dim))

    def test_mariadb_vector_tren_sqlite_thi_dung_bo_nho(self):
        if MARIADB:
            self.skipTest("chi kiem tren SQLite")
        add_worker(self.s, "CN001", "Nguyễn Văn An", face_index=0)
        nd = NhanDien(face_cfg(backend="mariadb_vector"))
        with self.assertLogs("uvicorn.error", "WARNING") as log:
            self.assertFalse(nd.dung_mariadb_vector(self.s))
        self.assertIn("bo_nho", log.output[0])
        self.assertIsNotNone(nd.nhan_dien(self.s, [near(0, seed=50)]).ma)


@unittest.skipUnless(MARIADB, "K15 chi chay tren MariaDB (dat TEST_DATABASE_URL)")
class K15HaiCachSoKhopTest(CoSo):
    def kiem(self, model: str, dim: int):
        rng = np.random.default_rng(15)
        tam = l2_normalize(rng.standard_normal((30, dim)).astype(np.float32))
        for i in range(30):
            w = Worker(code=f"CN{i:03d}", full_name=f"Người {i}", consent_at=utcnow())
            self.s.add(w)
            self.s.flush()
            for k in range(5):
                them_mau(self.s, w.id, l2_normalize(tam[i] + 0.6 * rng.standard_normal(dim).astype(np.float32) / dim ** 0.5),
                         model, k)
        self.s.commit()
        ten = "sface" if dim == 128 else "auraface"
        bo_nho, vec = NhanDien(face_cfg(ten)), NhanDien(face_cfg(ten, backend="mariadb_vector"))
        self.assertTrue(vec.dung_mariadb_vector(self.s))
        ms = {"bo_nho": [], "mariadb_vector": []}
        luot = [l2_normalize(tam[i] + 0.6 * rng.standard_normal((3, dim)).astype(np.float32) / dim ** 0.5)
                for i in range(30)]
        luot += [l2_normalize(rng.standard_normal((3, dim)).astype(np.float32)) for _ in range(10)]  # nguoi la
        bo_nho.gallery(self.s)  # nap bo nho dem truoc (khong tinh vao thoi gian)
        margin = bo_nho.nguong[1]
        trung_thu_hai = 0
        for v in luot:
            t = time.perf_counter()
            a = bo_nho.nhan_dien(self.s, v)
            ms["bo_nho"].append((time.perf_counter() - t) * 1000)
            t = time.perf_counter()
            b = vec.nhan_dien(self.s, v)
            ms["mariadb_vector"].append((time.perf_counter() - t) * 1000)
            self.assertEqual((a.ma, a.ma_gan_nhat), (b.ma, b.ma_gan_nhat))
            self.assertAlmostEqual(a.diem, b.diem, delta=1e-4)
            self.assertLessEqual(b.diem_thu_hai, a.diem_thu_hai + 1e-4)  # chi co the bo sot, khong tinh cao hon
            self.assertEqual(a.diem - a.diem_thu_hai >= margin, b.diem - b.diem_thu_hai >= margin)
            if a.diem - a.diem_thu_hai < 0.2:  # nguoi thu hai gan (khoang cach co the quyet dinh): phai trung
                self.assertAlmostEqual(a.diem_thu_hai, b.diem_thu_hai, delta=1e-4)
            trung_thu_hai += abs(a.diem_thu_hai - b.diem_thu_hai) < 1e-4
        self.assertEqual(sum(bo_nho.nhan_dien(self.s, v).ma is not None for v in luot[:30]), 30)
        print(f"\n  K15 {model} ({dim} chieu, 150 mau, luot 3 vector): bo_nho "
              f"{np.mean(ms['bo_nho']):.2f} ms/luot, mariadb_vector {np.mean(ms['mariadb_vector']):.2f} ms/luot; "
              f"diem nguoi thu hai trung {trung_thu_hai}/{len(luot)} luot",
              file=sys.stderr)
        # tim_gan_nhat: hai cach cung thu tu
        v = luot[3]
        self.assertEqual([w for w, _ in bo_nho.tim_gan_nhat(self.s, v, so_nguoi=2)],
                         [w for w, _ in vec.tim_gan_nhat(self.s, v, so_nguoi=2)])

    def test_k15_sface_128_chieu(self):
        self.kiem("sface_2021dec", 128)

    def test_k15_auraface_512_chieu(self):
        self.kiem("auraface_v1", 512)


class K16DangKyChatTest(CoSo):
    def setUp(self):
        super().setUp()
        self.an = add_worker(self.s, "CN001", "Nguyễn Văn An", face_index=0)
        self.em = add_worker(self.s, "CN010", "Võ Văn Em")  # da dong y, chua co mau
        self.settings = copy.deepcopy(SETTINGS)
        self.settings["dang_ky_mat"].update(rong_mat_toi_thieu_px=80, do_net_toi_thieu=50.0)
        self.settings["chong_gia_mao"]["nguong_that"] = 0.7
        self.nd = NhanDien(self.settings["face"])
        self.dk = DangKyMat(self.settings, self.dir / "anh_mau_mat", self.nd, lambda: (Det(), Emb(), Anti()))

    def test_k16_nam_lan_tu_choi_mot_lan_nhan(self):
        mau = self.dk.them_mau(self.s, self.em, anh(10), CAMERA)  # mau dau tien: tot
        self.assertGreater(mau.do_net, 50)
        self.assertEqual((mau.spoof_score, mau.model_version, mau.dim), (0.95, "sface_2021dec", 128))
        tu_choi = {}
        for ten, a in (("mo", anh(10, mo=True)), ("nho", anh(10, rong=60)), ("gia_mao", anh(10, gia=True)),
                       ("giong_nguoi_khac", anh(0)), ("khong_giong_mau_cu", anh(40))):
            with self.assertRaises(DangKyMatError) as cm:
                self.dk.them_mau(self.s, self.em, a, CAMERA)
            tu_choi[ten] = str(cm.exception)
        self.assertRegex(tu_choi["mo"], r"^Ảnh bị mờ \(độ nét \d+ < 50\): giữ yên máy, đủ sáng rồi chụp lại$")
        self.assertEqual(tu_choi["nho"], "Khuôn mặt quá nhỏ (60 px < 80 px): đứng gần camera hơn")
        self.assertIn("Không xác nhận được đây là khuôn mặt thật", tu_choi["gia_mao"])
        self.assertRegex(tu_choi["giong_nguoi_khac"], r"^Khuôn mặt này giống công nhân CN001 Nguyễn Văn An \(điểm 0,\d\d\)\. "
                                                       r"Mỗi người chỉ được một hồ sơ, kiểm tra lại\.$")
        self.assertEqual(tu_choi["khong_giong_mau_cu"], "Mẫu này không giống các mẫu trước của Võ Văn Em. Chụp lại.")
        self.dk.them_mau(self.s, self.em, anh(10), CAMERA)  # mau tot: nhan
        self.assertEqual(self.dk.so_mau(self.s, self.em), 2)

    def test_khong_bat_chong_gia_mao_thi_khong_cham_diem(self):
        dk = DangKyMat(self.settings, self.dir / "anh_mau_mat", self.nd, lambda: (Det(), Emb()))
        mau = dk.them_mau(self.s, self.em, anh(10, gia=True), CAMERA)
        self.assertIsNone(mau.spoof_score)

    def test_do_net_chua_hieu_chinh_thi_chi_ghi_so_do(self):
        self.settings["dang_ky_mat"]["do_net_toi_thieu"] = None
        mau = self.dk.them_mau(self.s, self.em, anh(10, mo=True), CAMERA)
        self.assertLess(mau.do_net, 50)


class K17XoaDongVectorTest(CoSo):
    def setUp(self):
        super().setUp()
        self.nd = NhanDien(SETTINGS["face"])
        self.dk = DangKyMat(SETTINGS, self.dir / "anh_mau_mat", self.nd, lambda: (Det(), Emb()))
        self.em = add_worker(self.s, "CN010", "Võ Văn Em")

    def dem(self) -> int:
        self.s.expire_all()
        return so_dong_vector(self.s) if MARIADB else self.s.scalar(select(func.count(FaceSample.id)))

    def test_k17_xoa_mau_xoa_het_nghi_viec(self):
        mau = [self.dk.them_mau(self.s, self.em, anh(10), CAMERA) for _ in range(4)]
        self.assertEqual(self.dem(), 4)
        if MARIADB:  # dong vector ghi cung giao dich, cung phien ban mo hinh
            self.assertEqual(self.s.execute(text(f"SELECT COUNT(*) FROM {BANG_VECTOR} WHERE model_version = "
                                                 "'sface_2021dec'")).scalar(), 4)
        self.dk.xoa_mau(self.s, mau[0])
        self.assertEqual(self.dem(), 3)
        self.assertEqual(self.dk.xoa_tat_ca(self.s, self.em), 3)
        self.assertEqual(self.dem(), 0)
        for _ in range(3):
            self.dk.them_mau(self.s, self.em, anh(10), CAMERA)
        self.assertEqual(cong_nhan.cho_nghi_viec(self.s, self.em, self.dk), 3)
        self.assertEqual(self.dem(), 0)


class K18TaoLaiTest(CoSo):
    def test_k18_chay_hai_lan(self):
        nd = NhanDien(SETTINGS["face"])
        dk = DangKyMat(SETTINGS, self.dir / "anh_mau_mat", nd, lambda: (Det(), Emb()))
        em = add_worker(self.s, "CN010", "Võ Văn Em")
        for _ in range(3):
            dk.them_mau(self.s, em, anh(10), CAMERA)
        cu = {m.id: (m.embedding, m.thumb_path) for m in self.s.scalars(select(FaceSample))}
        rec = RecGia()
        kq = tao_lai(self.s, rec, self.dir / "anh_mau_mat", thu=True)
        self.assertEqual((kq.tao, kq.da_co, rec.so_lan), (3, 0, 0))  # --thu: khong chay mo hinh, khong ghi
        self.assertEqual(self.s.scalar(select(func.count(FaceSample.id))), 3)
        kq = tao_lai(self.s, rec, self.dir / "anh_mau_mat")
        self.assertEqual((kq.tao, kq.da_co, kq.loi), (3, 0, []))
        moi = self.s.scalars(select(FaceSample).where(FaceSample.model_version == "thu_512")).all()
        self.assertEqual({(m.dim, len(m.embedding)) for m in moi}, {(512, 2048)})
        self.assertTrue(all((self.dir / "anh_mau_mat" / m.thumb_path).is_file() for m in moi))
        kq = tao_lai(self.s, rec, self.dir / "anh_mau_mat")
        self.assertEqual((kq.tao, kq.da_co), (0, 3))
        self.s.expire_all()
        self.assertEqual({m.id: (m.embedding, m.thumb_path) for m in self.s.scalars(
            select(FaceSample).where(FaceSample.model_version == "sface_2021dec"))}, cu)  # mau cu con nguyen
        if MARIADB:
            self.assertEqual(so_dong_vector(self.s), 6)
        # xoa mau moi khong lam mat anh cua mau cu
        dk.xoa_mau(self.s, moi[0])
        self.assertTrue(all((self.dir / "anh_mau_mat" / p).is_file() for _, p in cu.values()))
        # mo hinh thu ba: thieu anh -> bao loi, khong dung; 2 mau thu_512 con lai cung anh goc voi 2 mau SFace
        # -> moi anh goc chi tao 1 mau
        (self.dir / "anh_mau_mat" / cu[min(cu)][1]).unlink()
        rec3 = RecGia()
        rec3.phien_ban = "thu_khac"
        kq = tao_lai(self.s, rec3, self.dir / "anh_mau_mat")
        self.assertEqual((kq.tao, kq.da_co, len(kq.loi)), (2, 2, 1))
        self.assertIn("không đọc được ảnh mặt", kq.loi[0])


class K19MigrationMixin:
    url: str

    def db_moi(self) -> Database:
        db = Database(self.url)
        self.addCleanup(db.engine.dispose)
        return db

    def test_k19_upgrade_giu_du_lieu_cu_roi_downgrade(self):
        db = self.db_moi()
        nang_cap(db, "0001_moc_goc")
        v = near(3, seed=1)
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO workers (id, code, full_name, status, created_at) VALUES (1, 'CN001', 'An', 'dang_lam', "
                           "'2026-12-23 00:00:00')"))
            c.execute(text("INSERT INTO face_samples (id, worker_id, embedding, quality, thumb_path, source, created_at) "
                           "VALUES (7, 1, :e, 0.9, '1/a.jpg', 'upload', '2026-12-23 00:00:00')"), {"e": vector_to_embedding(v)})
        nang_cap(db, "0002_mau_mat_v2")  # kiem rieng buoc 0001 -> 0002 (khong dung "head": DA2 tro di head doi)
        self.assertEqual(phien_ban_hien_tai(db.engine), "0002_mau_mat_v2")
        with db.engine.connect() as c:
            r = c.execute(text("SELECT model_version, dim, spoof_score, do_net, embedding FROM face_samples")).one()
            self.assertEqual(tuple(r[:4]), ("sface_2021dec", 128, None, None))
            self.assertEqual(r[4], vector_to_embedding(v))
            if db.kind == "mariadb":
                d = c.execute(text(f"SELECT sample_id, worker_id, model_version, VEC_DISTANCE_COSINE(vec, "
                                   f"VEC_FromText(:v)) FROM {BANG_VECTOR}"), {"v": kho_vector.van_ban(v)}).one()
                self.assertEqual(tuple(d[:3]), (7, 1, "sface_2021dec"))
                self.assertLess(abs(d[3]), 1e-6)
        ha_cap(db, "0001_moc_goc")
        with db.engine.connect() as c:
            cot = {x[1] if db.kind == "sqlite" else x[0] for x in c.execute(
                text("PRAGMA table_info(face_samples)" if db.kind == "sqlite" else "SHOW COLUMNS FROM face_samples"))}
            self.assertNotIn("model_version", cot)
            self.assertEqual(c.execute(text("SELECT embedding FROM face_samples WHERE id = 7")).scalar(),
                             vector_to_embedding(v))
            if db.kind == "mariadb":
                self.assertFalse(c.execute(text(f"SHOW TABLES LIKE '{BANG_VECTOR}'")).all())
        nang_cap(db, "head")

    def test_k19_tu_choi_ha_cap_khi_co_mau_mo_hinh_khac(self):
        db = self.db_moi()
        nang_cap(db, "0002_mau_mat_v2")  # cau truc dung luc 0002: cau INSERT duoi khong hong khi ban sau them cot
        with db.engine.begin() as c:
            c.execute(text("INSERT INTO workers (id, code, full_name, status, created_at) VALUES (1, 'CN001', 'An', 'dang_lam', "
                           "'2026-12-23 00:00:00')"))
            c.execute(text("INSERT INTO face_samples (worker_id, embedding, quality, thumb_path, source, model_version, "
                           "dim, created_at) VALUES (1, :e, 0.9, '1/a.jpg', 'upload', 'auraface_v1', 512, "
                           "'2026-12-23 00:00:00')"),
                      {"e": np.zeros(512, "<f4").tobytes()})
        with self.assertRaisesRegex(RuntimeError, "mô hình khác SFace"):
            ha_cap(db, "0001_moc_goc")


class K19SQLiteTest(K19MigrationMixin, unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.url = "sqlite:///" + (Path(tmp.name) / "k19.db").as_posix()


@unittest.skipUnless(MARIADB, "K19 tren MariaDB chi chay khi co TEST_DATABASE_URL")
class K19MariaDBTest(K19MigrationMixin, unittest.TestCase):
    def setUp(self):
        self.url = TEST_DB
        reset_db(TEST_DB)
        self.addCleanup(reset_db, TEST_DB)

    def show_create(self, db) -> set[str]:
        with db.engine.connect() as c:
            sql = c.execute(text(f"SHOW CREATE TABLE {BANG_VECTOR}")).one()[1]
        return {line.strip().rstrip(",") for line in sql.splitlines()}

    def test_k19_bang_vector_migration_giong_create_all(self):
        db = self.db_moi()
        if db.kind != "mariadb":
            self.skipTest("chi MariaDB")
        db.create_all()
        tu_create_all = self.show_create(db)
        reset_db(TEST_DB)
        nang_cap(db, "head")
        self.assertEqual(self.show_create(db), tu_create_all)
        self.assertIn("`vec` vector(512) NOT NULL", tu_create_all)
        self.assertIn("VECTOR KEY `vec` (`vec`) `DISTANCE`=cosine", tu_create_all)
        self.assertIn("CONSTRAINT `fk_mau_mat_vector_sample` FOREIGN KEY (`sample_id`) REFERENCES `face_samples` (`id`) "
                      "ON DELETE CASCADE", tu_create_all)


if __name__ == "__main__":
    unittest.main()
