"""Test cac ham thuan cua scripts/do_truc_tiep.py (thong ke, an URL camera, % CPU theo pha)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from do_truc_tiep import an_nguon, thong_ke, tong_hop_cpu  # noqa: E402


class AnNguonTest(unittest.TestCase):
    def test_an_dia_chi_giu_cong_va_duong_dan(self):
        self.assertEqual(an_nguon("http://192.168.1.10:4747/video"), "http://<an>:4747/video")

    def test_an_ca_tai_khoan_mat_khau(self):
        self.assertEqual(an_nguon("rtsp://user:pass@10.0.0.2:554/x"), "rtsp://<an>:554/x")

    def test_file_va_webcam_giu_nguyen(self):
        self.assertEqual(an_nguon("data/raw/du_do_01.mp4"), "data/raw/du_do_01.mp4")
        self.assertEqual(an_nguon("0"), "0")


class ThongKeTest(unittest.TestCase):
    def test_trung_binh_nho_nhat_lon_nhat_trung_vi(self):
        self.assertEqual(thong_ke([1000, 2000, 3000, None]), {"n": 3, "tb": 2000.0, "nho_nhat": 1000.0, "lon_nhat": 3000.0, "trung_vi": 2000.0})

    def test_khong_co_so_lieu(self):
        self.assertEqual(thong_ke([None]), {"n": 0})


class CpuTest(unittest.TestCase):
    def test_tach_theo_pha_tinh_theo_thoi_gian(self):
        # CHO: 2 giay thuc, 1 giay CPU tren may 4 nhan -> 12,5% ca may, 50% cua 1 nhan
        r = tong_hop_cpu([("CHO", 1.0, 0.5, 20.0), ("CHO", 1.0, 0.5, 40.0), ("KIEM_TRA", 1.0, 3.0, 90.0)], so_nhan=4)
        self.assertEqual(r["CHO"], {"giay": 2.0, "tien_trinh_phan_tram_ca_may": 12.5, "tien_trinh_phan_tram_1_nhan": 50.0, "ca_may_phan_tram": 30.0})
        self.assertEqual(r["KIEM_TRA"]["tien_trinh_phan_tram_ca_may"], 75.0)


if __name__ == "__main__":
    unittest.main()
