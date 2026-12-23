"""Test ham thuan cua scripts/thu_chong_gia_mao.py: bang theo nguong (chan nham lan dau / sau thu lai, lot theo kieu),
de xuat nguong theo tieu chi <= 5 %, bao cao viet duoc."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from thu_chong_gia_mao import tong_ket, viet_bao_cao  # noqa: E402


def luot(nhom, a, b, i=1):
    return {"nhom": nhom, "luot": i, "a_ghep": a, "b_ghep": b, "a_v2": a, "b_v2": b, "rong_mat_px": 120}


class ThuChongGiaMaoTest(unittest.TestCase):
    def setUp(self):
        # 20 luot that: 1 luot thap ca 2 lan (0.5, 0.55), 1 luot lan dau thap nhung thu lai cao (0.6, 0.9)
        self.ds = [luot("that", 0.95, 0.96, i) for i in range(18)] + [luot("that", 0.5, 0.55), luot("that", 0.6, 0.9)]
        self.ds += [luot("dt_sat", 0.98, 0.4), luot("dt_sat", 0.2, 0.1), luot("video", 0.3, 0.75)]

    def test_bang_theo_nguong(self):
        tk = tong_ket(self.ds, 0.7, ["ghep", "v2"])
        self.assertEqual(tk["nhom"], ["that", "dt_sat", "video"])
        r = tk["bang"]["ghep"]["0.7"]
        self.assertEqual((r["that"]["n"], r["that"]["chan_lan_dau"], r["that"]["chan_sau_thu_lai"]), (20, 0.1, 0.05))
        self.assertEqual((r["dt_sat"]["lot_lan_dau"], r["dt_sat"]["lot_trong_2_lan"]), (0.5, 0.5))
        self.assertEqual((r["video"]["lot_lan_dau"], r["video"]["lot_trong_2_lan"]), (0.0, 1.0))  # thu lai lot
        # nguong lon nhat ma chan nham sau thu lai <= 5 %: o 0,95 luot (0.6, 0.9) cung bi chan ca 2 lan -> 10 %
        self.assertEqual(tk["de_xuat"]["ghep"], 0.9)
        self.assertEqual(tk["bang"]["ghep"]["0.95"]["that"]["chan_sau_thu_lai"], 0.1)
        self.assertIn("0.3", tk["bang"]["v2"])

    def test_bao_cao(self):
        kq = {"bat_dau": "2026-12-23 15:00:00", "lenh": "python scripts/thu_chong_gia_mao.py", "may": {}, "nguon": "0",
              "cong": "cong_gia_v1", "so_khung": 4, "nghi_giay": 1.0, "mo_hinh": ["ghep", "v2"],
              "chong_gia_mao": {"ty_le_cat": 2.7, "ty_le_cat_v1se": 4.0, "nguong_that": 0.7, "so_khung_toi_thieu": 4,
                                "thu_lai_giay": 30}, "luot": self.ds}
        kq["tong_ket"] = tong_ket(self.ds, 0.7, kq["mo_hinh"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bc.md"
            viet_bao_cao(p, kq)
            md = p.read_text(encoding="utf-8")
        self.assertIn("sau thử lại **5,0 %** → **đạt** tiêu chí", md)
        self.assertIn("video phát lại 100,0 %", md)
        self.assertIn("| **0,70** | 10,0 % | 5,0 % |", md)


if __name__ == "__main__":
    unittest.main()
