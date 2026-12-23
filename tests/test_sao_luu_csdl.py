"""Test nho cho scripts/khoi_phuc_csdl.py (DA3 duoc duyet): in bang so sanh co chu tieng Viet khi luong ra khong dung
UTF-8 (cua so lenh / ong dan cp1252) khong con UnicodeEncodeError. Khong can MariaDB.
"""
import io
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.khoi_phuc_csdl import bang_so_sanh, kiem_tra_ten_dich  # noqa: E402
from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402


class InTiengVietTest(unittest.TestCase):
    def test_luong_cp1252_doi_sang_utf8(self):
        bang, _ = bang_so_sanh({"workers": 5}, {"workers": 5}, "safegate", "test_khoi_phuc")
        luong = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        with self.assertRaises(UnicodeEncodeError):  # loi cu
            print(bang, file=luong)
        luong = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        in_duoc_tieng_viet(luong)
        print(bang, file=luong)
        luong.flush()
        self.assertIn("| Bảng | safegate | test_khoi_phuc | Khớp |", luong.buffer.getvalue().decode("utf-8"))

    def test_luong_utf8_giu_nguyen(self):
        luong = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="strict")
        in_duoc_tieng_viet(luong)
        self.assertEqual((luong.encoding, luong.errors), ("utf-8", "strict"))

    def test_chay_that_voi_bang_ma_cp1252(self):
        """Tien trinh con co PYTHONIOENCODING=cp1252 (nhu ong dan tren Windows): main() goi in_duoc_tieng_viet roi in
        chu co dau. Dung mot doan ma nho thay vi main() that (main can MariaDB)."""
        ma = ("import sys; sys.path.insert(0, r'%s'); from scripts.mariadb_cli import in_duoc_tieng_viet; "
              "from scripts.khoi_phuc_csdl import bang_so_sanh; in_duoc_tieng_viet(); "
              "print(bang_so_sanh({'phep': 5}, {'phep': 4}, 'a', 'b')[0])") % ROOT
        r = subprocess.run([sys.executable, "-c", ma], capture_output=True,
                           env={**os.environ, "PYTHONIOENCODING": "cp1252"})
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8", "replace"))
        self.assertIn("| `phep` | 5 | 4 | KHÔNG |", r.stdout.decode("utf-8"))

    def test_ten_dich_van_bi_chan(self):
        for ten in ("safegate", "mysql", "du_lieu"):
            with self.subTest(ten=ten), self.assertRaises(SystemExit):
                kiem_tra_ten_dich(ten, "safegate")
        kiem_tra_ten_dich("test_khoi_phuc", "safegate")


if __name__ == "__main__":
    unittest.main()
