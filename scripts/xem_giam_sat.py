"""Chay thu giam sat phong lab (DA5a): theo doi nguoi, xet mu va ao, gan ma cong nhan bang khuon mat. Chua luu vi pham.

  .venv\\Scripts\\python.exe scripts\\xem_giam_sat.py --nguon env                                   (camera Imou, GIAM_SAT_SOURCE trong .env)
  .venv\\Scripts\\python.exe scripts\\xem_giam_sat.py --nguon data\\lab_video\\buoi_B\\ten.mp4 --luu    (tep video, ghi ket qua)

--nhan-ten: gan ma cong nhan (CN008) hoac "Chua ro". Doc mau khuon mat tu CSDL trong .env, CHI DOC; khong co tham so nay thi khong
mo CSDL. --luu ghi vao runs\\giam_sat\\<gio>_<nguon>\\ (khong vao git): ket_qua.mp4, doi_trang_thai.csv va (khi
--nhan-ten) doi_danh_tinh.csv. Phim q: thoat.
Tep video: lay khung theo giam_sat.fps va thoi gian cua video, nen chay lai cho cung ket qua. Camera: luon lay khung moi nhat.
URL camera va mat khau khong bao gio duoc in ra.
"""
import argparse
import csv
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader, open_capture, parse_source  # noqa: E402
from src.checkpoint.ghi_video import LoiGhiVideo, mo_ghi  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, chon_nguon  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402

CUA_SO = "Giam sat phong lab (q: thoat)"
THU_MUC = ROOT / "runs" / "giam_sat"
RONG_VIDEO = 1280  # video ket qua thu nho ve toi da bay nhieu pixel chieu rong


def khung_tu_tep(cap, fps_xu_ly: float):
    """(giay cua video, khung) theo nhip fps_xu_ly; chi phu thuoc noi dung tep, khong phu thuoc toc do may."""
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        raise CameraError("tệp video không ghi số khung/giây")
    i, nhip_truoc = 0, -1
    while cap.grab():
        nhip = int(i / fps * fps_xu_ly + 1e-6)
        if nhip > nhip_truoc:
            ok, khung = cap.retrieve()
            if not ok:
                return
            nhip_truoc = nhip
            yield i / fps, khung
        i += 1


def khung_tu_camera(doc: CameraReader, fps_xu_ly: float):
    """(giay ke tu luc bat dau, khung moi nhat), khong qua fps_xu_ly; chua co khung moi -> (giay, None)."""
    cu, t0, ke_tiep = 0, time.monotonic(), 0.0
    while True:
        cho = ke_tiep - time.monotonic()
        if cho > 0:
            time.sleep(cho)
        moi = doc.wait_new(cu, timeout=0.5)
        nay = time.monotonic()
        if moi is None:
            time.sleep(0.01)
            yield nay - t0, None
            continue
        cu, ke_tiep = moi[0], nay + 1 / fps_xu_ly
        yield nay - t0, moi[1]


def doc_mau(settings: dict) -> dict:
    """{ma cong nhan: vector mau} cua cong nhan dang lam, da dong y, du mau (dieu kien nhu o cong). Chi doc CSDL."""
    from sqlalchemy import select, text

    from app.config import load_app_config
    from app.db import Database
    from app.models import Worker
    from app.services.nhan_dien import NhanDien
    db = Database(load_app_config().database_url)
    try:
        with db.session() as s:
            if db.engine.dialect.name in ("mysql", "mariadb"):
                s.execute(text("SET TRANSACTION READ ONLY"))  # CSDL tu choi moi lenh ghi trong phien nay
            mau = NhanDien(settings["face"]).gallery(s)
            ma = dict(s.execute(select(Worker.id, Worker.code).where(Worker.id.in_(list(mau)))).all())
    finally:
        db.engine.dispose()
    return {ma[i]: v for i, v in sorted(mau.items())}


class GhiKetQua:
    """ket_qua.mp4 (dung thoi gian: khung cham thi lap lai khung truoc) va cac CSV (ghi ngay tung dong)."""

    def __init__(self, thu_muc: Path, fps: float, nhan_ten: bool = False):
        thu_muc.mkdir(parents=True)
        self.thu_muc, self.fps, self._video, self._so = thu_muc, fps, None, 0
        self._tep = open(thu_muc / "doi_trang_thai.csv", "w", newline="", encoding="utf-8-sig")
        self._csv = csv.writer(self._tep)
        self._csv.writerow(["giay", "ma_nguoi", "mon", "trang_thai"])
        self._tep_ten = open(thu_muc / "doi_danh_tinh.csv", "w", newline="", encoding="utf-8-sig") if nhan_ten else None
        if nhan_ten:
            csv.writer(self._tep_ten).writerow(["giay", "ma_nguoi", "ma_cong_nhan", "ly_do"])

    def ghi(self, giay: float, anh, doi, doi_danh_tinh=()) -> None:
        for d in doi:
            self._csv.writerow([f"{d.giay:.2f}", d.ma, d.mon, d.trang_thai])
        self._tep.flush()
        if self._tep_ten is not None:
            csv.writer(self._tep_ten).writerows([f"{d.giay:.2f}", d.ma, d.danh_tinh or "", d.ly_do] for d in doi_danh_tinh)
            self._tep_ten.flush()
        k = min(1.0, RONG_VIDEO / anh.shape[1])
        co = tuple(round(v * k) // 2 * 2 for v in anh.shape[1::-1])  # H.264 can so chan
        if self._video is None:
            self._co, self._video = co, mo_ghi(self.thu_muc / "ket_qua.mp4", self.fps, co)
        nho = cv2.resize(anh, self._co, interpolation=cv2.INTER_AREA)
        for _ in range(max(1, int(giay * self.fps + 1e-6) + 1 - self._so)):
            self._video.write(nho)
            self._so += 1

    def dong(self) -> None:
        self._tep.close()
        if self._tep_ten is not None:
            self._tep_ten.close()
        if self._video is not None:
            self._video.release()


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Chạy thử giám sát phòng lab: theo dõi người, xét mũ và áo")
    ap.add_argument("--nguon", required=True, help="env (GIAM_SAT_SOURCE trong .env) | số webcam | tệp video")
    ap.add_argument("--luu", action="store_true", help="Ghi video kết quả và CSV các lần đổi trạng thái vào runs/giam_sat/")
    ap.add_argument("--nhan-ten", action="store_true", help="Gắn mã công nhân bằng khuôn mặt (chỉ đọc CSDL trong .env)")
    ap.add_argument("--khong-hien", action="store_true", help="Không mở cửa sổ xem (dừng bằng Ctrl+C)")
    a = ap.parse_args()
    s = load_settings()
    fps = s["giam_sat"]["fps"]

    from src.giam_sat.theo_doi import TheoDoi
    from src.giam_sat.quy_trinh import QuyTrinh
    from src.giam_sat.ve import ve
    nguon = cap = doc = ghi = None
    ms, cac_ma, dem_doi, bao_mat = [], set(), 0, False
    try:
        nguon = chon_nguon(a.nguon)
        src = parse_source(nguon)
        if src.kind == "file":  # mo truoc khi nap mo hinh: sai duong dan thi bao ngay
            cap = open_capture(src, s["camera"])
        print("Đang nạp mô hình...", flush=True)
        theo_doi = TheoDoi(s)
        theo_doi.detector.warmup()
        nhan_ten = None
        if a.nhan_ten:
            from sqlalchemy.exc import SQLAlchemyError

            from src.face.recognizers.factory import nguong_nhan_dang
            from src.giam_sat.danh_tinh import tao_nhan_ten, tao_so_khop
            try:
                mau = doc_mau(s)
            except SQLAlchemyError as e:  # khong in cau loi goc: co the chua dia chi, tai khoan CSDL
                sys.exit(f"Lỗi: không đọc được mẫu khuôn mặt từ CSDL ({type(e).__name__}). MariaDB đã chạy chưa? "
                         "Bỏ --nhan-ten để chạy không cần CSDL.")
            if not mau:
                sys.exit("Lỗi: CSDL chưa có công nhân nào đang làm, đã đồng ý và đủ mẫu khuôn mặt.")
            print(f"Mẫu khuôn mặt: {', '.join(mau)}", flush=True)
            nhan_ten = tao_nhan_ten(s, tao_so_khop(mau, *nguong_nhan_dang(s["face"])))
        chay = QuyTrinh(s, theo_doi, nhan_ten)
        print(f"Đang mở {an_url(nguon)} ...", flush=True)
        if cap is None:
            doc = CameraReader(nguon, {**s["camera"], "rotate": 0}).start()
        if a.luu:
            ghi = GhiKetQua(THU_MUC / f"{datetime.now():%Y%m%d_%H%M%S}_{src.label}", fps, a.nhan_ten)
        if not a.khong_hien:
            cv2.namedWindow(CUA_SO, cv2.WINDOW_NORMAL)
        for giay, khung in khung_tu_tep(cap, fps) if doc is None else khung_tu_camera(doc, fps):
            if khung is not None:
                bao_mat = False
                t = time.perf_counter()
                r = chay(khung, giay)
                ms.append((time.perf_counter() - t) * 1000)
                cac_ma.update(r.trang_thai)
                dem_doi += len(r.doi)
                if ghi is not None or not a.khong_hien:
                    anh = ve(khung, r.kq, r.trang_thai, theo_doi.vung, f"{giay:.1f} giây   {ms[-1]:.0f} ms", r.danh_tinh)
                if ghi is not None:
                    ghi.ghi(giay, anh, r.doi, r.doi_danh_tinh)
                if not a.khong_hien:
                    if len(ms) == 1:
                        k = min(1.0, 1280 / anh.shape[1], 720 / anh.shape[0])
                        cv2.resizeWindow(CUA_SO, round(anh.shape[1] * k), round(anh.shape[0] * k))
                    cv2.imshow(CUA_SO, anh)
            elif not bao_mat:
                print("Chưa có khung mới, đang chờ camera...", flush=True)
                bao_mat = True
            if not a.khong_hien and (cv2.waitKey(1) & 0xFF == ord("q")
                                     or cv2.getWindowProperty(CUA_SO, cv2.WND_PROP_VISIBLE) < 1):
                break
    except KeyboardInterrupt:
        pass
    except CameraError as e:
        goi_y = ("" if nguon is not None and parse_source(nguon).kind == "file" else
                 "\nKiểm tra: camera và laptop cùng mạng, đúng IP và mật khẩu trong .env, không có chương trình khác đang giữ camera.")
        sys.exit(f"Lỗi: {an_trong_chuoi(e, nguon)}{goi_y}")
    except (ValueError, FileNotFoundError, LoiGhiVideo) as e:
        sys.exit(f"Lỗi: {an_trong_chuoi(e, nguon)}")
    finally:
        if doc is not None:
            doc.stop()
        if cap is not None:
            cap.release()
        if ghi is not None:
            ghi.dong()
        if not a.khong_hien:
            cv2.destroyAllWindows()
    if ms:
        print(f"Đã xử lý {len(ms)} khung, trung vị {statistics.median(ms):.0f} ms mỗi khung (không phải số đo tốc độ chính "
              f"thức), {len(cac_ma)} mã người, {dem_doi} lần đổi trạng thái.")
    else:
        print("Không xử lý được khung nào.")
    if ghi is not None:
        print("Kết quả:", ghi.thu_muc.relative_to(ROOT))


if __name__ == "__main__":
    main()
