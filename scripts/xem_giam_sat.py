"""Chay thu giam sat phong lab (DA5a): theo doi nguoi, xet mu va ao, gan ma cong nhan bang khuon mat, tao su kien thieu
bao ho, nguoi la, chua cham cong. Khong ghi CSDL.

  .venv\\Scripts\\python.exe scripts\\xem_giam_sat.py --nguon env                                   (camera Imou, GIAM_SAT_SOURCE trong .env)
  .venv\\Scripts\\python.exe scripts\\xem_giam_sat.py --nguon data\\lab_video\\buoi_B\\ten.mp4 --luu    (tep video, ghi ket qua)

--nhan-ten: gan ma cong nhan (CN008) hoac "Chua ro". Doc mau khuon mat tu CSDL trong .env, CHI DOC; khong co tham so nay thi khong
mo CSDL. --luu ghi vao runs\\giam_sat\\<gio>_<nguon>\\ (khong vao git): ket_qua.mp4, doi_trang_thai.csv va (khi
--nhan-ten) doi_danh_tinh.csv. Phim q: thoat.
--su-kien (can --nhan-ten): ghi vao ...\\su_kien\\ danh_sach.csv, va moi su kien mot JSON, mot anh, mot clip.
Thu khong can nguoi la that, khong doc bang cong:
  --bo-mau CN007         bo mau khuon mat cua nguoi do, de nguoi do dong vai nguoi la
  --co-mat CN007,CN008   chi nhung nguoi nay da cham cong ("" = chua ai cham cong); khong truyen: coi nhu moi nguoi da cham cong
Tep video: lay khung theo giam_sat.fps va thoi gian cua video, nen chay lai cho cung ket qua. Camera: luon lay khung moi nhat.
URL camera va mat khau khong bao gio duoc in ra.
"""
import argparse
import csv
import json
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader, open_capture, parse_source  # noqa: E402
from src.checkpoint.ghi_video import LoiGhiVideo, mo_ghi  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, chon_nguon  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.giam_sat.nguon_khung import khung_tu_camera  # noqa: E402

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


def doc_mau(settings: dict) -> dict:
    """{ma cong nhan: vector mau} cua cong nhan dang lam, da dong y, du mau (dieu kien nhu o cong). Chi doc CSDL."""
    from sqlalchemy import text

    from app.config import load_app_config
    from app.db import Database
    from app.services.nhan_dien import NhanDien, mau_theo_ma
    db = Database(load_app_config().database_url)
    try:
        with db.session() as s:
            if db.engine.dialect.name in ("mysql", "mariadb"):
                s.execute(text("SET TRANSACTION READ ONLY"))  # CSDL tu choi moi lenh ghi trong phien nay
            return mau_theo_ma(s, NhanDien(settings["face"]).gallery(s))[0]
    finally:
        db.engine.dispose()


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


def _thoi_gian(giay: float) -> str:
    return f"{int(giay // 60):02d}:{giay % 60:04.1f}"


class GhiSuKien:
    """su_kien/: danh_sach.csv, moi su kien mot JSON (ghi lai moi khi doi), anh va clip. Noi luu cua XuLySuKien.
    moc: gio thuc cua giay 0, chi co voi camera."""

    COT = ["so", "loai", "trang_thai", "ma_cong_nhan", "danh_tinh", "nguoi_ai_doan", "diem", "mon_thieu", "bat_dau_giay", "ket_thuc_giay",
           "ly_do_dong", "anh", "clip", "loi_minh_chung"]

    def __init__(self, thu_muc: Path, settings: dict, camera: str, tim_mat, moc: datetime | None = None, co_mat=None):
        from src.giam_sat.ghi_su_kien import XuLySuKien
        from src.giam_sat.minh_chung import MinhChung
        thu_muc.mkdir(parents=True)
        self.thu_muc, self.camera, self.moc = thu_muc, camera, moc
        self.xu_ly = XuLySuKien(settings, MinhChung(thu_muc, settings, tim_mat), self, co_mat)
        self._sk, self._tep = {}, {}  # theo so su kien
        self.xong()

    def khung(self, giay: float, khung, r) -> None:
        self.xu_ly.khung(giay, khung, r)

    def dong(self) -> None:
        from src.giam_sat.su_kien import CHUA_CHAM_CONG, NGUOI_LA, THIEU_BAO_HO
        self.xu_ly.dong()
        loi = sum(any(t.get("loi", {}).values()) for t in self._tep.values())
        print(f"Sự kiện: {len(self._sk)}. Đoạn thiếu đồ chưa rõ danh tính bị bỏ vì vượt giới hạn mỗi phút: "
              f"{self.xu_ly.quan_ly.so_bi_gioi_han}. Sự kiện có lỗi ảnh, clip: {loi}.")
        dem = Counter(e.loai for e in self._sk.values())
        print(f"Thiếu bảo hộ: {dem[THIEU_BAO_HO]}. Người lạ: {dem[NGUOI_LA]} (bỏ vì vượt giới hạn mỗi phút: "
              f"{self.xu_ly.quan_ly_nguoi.so_bi_gioi_han}). Chưa chấm công: {dem[CHUA_CHAM_CONG]}.")

    # --- noi luu cua XuLySuKien ---
    def thay_doi(self, d) -> None:
        from src.giam_sat.su_kien import GIOI_HAN, GOP, MO
        from src.giam_sat.su_kien_nguoi import GIOI_HAN_NGUOI_LA
        e = d.su_kien
        if d.loai == GIOI_HAN:
            print(f"{_thoi_gian(d.giay)}  GIỚI HẠN: mã #{d.ma} thiếu đồ, chưa rõ danh tính, không tạo sự kiện "
                  "(đã đủ số sự kiện chưa rõ trong một phút)", flush=True)
            return
        if d.loai == GIOI_HAN_NGUOI_LA:
            print(f"{_thoi_gian(d.giay)}  GIỚI HẠN: mã #{d.ma} là người lạ, chưa tạo sự kiện (đã đủ số người lạ mới trong một phút)",
                  flush=True)
            return
        self._in(d)
        if d.loai == GOP:
            for kho in (self._sk, self._tep):
                kho.pop(e.so, None)
            self._json(e.so).unlink(missing_ok=True)
            return
        self._sk[e.so] = e
        if d.loai == MO:
            self._tep[e.so] = {"anh": None, "clip": None, "loi": {}}
        self._ghi(e.so)

    def _in(self, d) -> None:
        from src.giam_sat.su_kien import CHUA_CHAM_CONG, NGUOI_LA
        from src.giam_sat.ve import TEN_MON
        e = d.su_kien
        them = f", gộp vào sự kiện {d.gop_vao}" if d.gop_vao else f", lý do: {e.ly_do_dong}" if e.ly_do_dong and d.loai == "đóng" else ""
        if e.loai == NGUOI_LA:
            ai = "Người lạ"
            them += f" ({e.nhan_ra})" if e.nhan_ra else ""
        elif e.loai == CHUA_CHAM_CONG:
            ai = f"{e.ma_cong_nhan}, chưa chấm công"
        else:
            ai = f"{e.ma_cong_nhan or 'Chưa rõ'}, thiếu {', '.join(TEN_MON.get(m, m).lower() for m in ([d.mon] if d.mon else e.mon))}"
        print(f"{_thoi_gian(d.giay)}  {d.loai.upper()} sự kiện {e.so}: {ai}{them}", flush=True)

    def tep(self, k) -> None:
        t = self._tep.get(k.so)
        if t is None:  # su kien da gop
            return
        if k.tep is not None or k.loai not in t:
            t[k.loai] = k.tep
        t["loi"][k.loai] = k.loi
        if k.loi:
            print(f"CẢNH BÁO sự kiện {k.so}: {k.loi}", flush=True)
        self._ghi(k.so)

    def gio(self, giay: float) -> str:
        return f"{_thoi_gian(giay)} của video" if self.moc is None else f"{self.moc + timedelta(seconds=giay):%d/%m/%Y %H:%M:%S}"

    def _luc(self, giay: float | None) -> str | None:
        return None if self.moc is None or giay is None else (self.moc + timedelta(seconds=giay)).isoformat(timespec="milliseconds")

    def _json(self, so: int) -> Path:
        from src.giam_sat.minh_chung import ten_tep
        return self.thu_muc / f"{ten_tep(so)}.json"

    def _du_lieu(self, so: int) -> dict:
        d, t = self._sk[so].du_lieu(), self._tep[so]
        loi = "; ".join(v for v in t["loi"].values() if v)
        return {"so": so, "camera": self.camera, **d, "bat_dau_luc": self._luc(d["bat_dau_giay"]), "ket_thuc_luc": self._luc(d["ket_thuc_giay"]),
                "anh": t["anh"], "clip": t["clip"], "loi_minh_chung": loi or None}

    def _ghi(self, so: int) -> None:
        self._json(so).write_text(json.dumps(self._du_lieu(so), ensure_ascii=False, indent=2), encoding="utf-8")

    def xong(self) -> None:
        """Ghi lai danh_sach.csv."""
        with open(self.thu_muc / "danh_sach.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(self.COT)
            for so in sorted(self._sk):
                d = self._du_lieu(so)
                d |= {"mon_thieu": "+".join(d["mon_thieu"]), "ly_do_dong": d["chi_tiet"]["ly_do_dong"]}
                w.writerow(["" if d[c] is None else d[c] for c in self.COT])


def cac_ma_cong_nhan(chu: str) -> set[str]:
    return {x.strip().upper() for x in chu.split(",") if x.strip()}


def main() -> None:
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Chạy thử giám sát phòng lab: theo dõi người, xét mũ và áo")
    ap.add_argument("--nguon", required=True, help="env (GIAM_SAT_SOURCE trong .env) | số webcam | tệp video")
    ap.add_argument("--luu", action="store_true", help="Ghi video kết quả và CSV các lần đổi trạng thái vào runs/giam_sat/")
    ap.add_argument("--nhan-ten", action="store_true", help="Gắn mã công nhân bằng khuôn mặt (chỉ đọc CSDL trong .env)")
    ap.add_argument("--khong-hien", action="store_true", help="Không mở cửa sổ xem (dừng bằng Ctrl+C)")
    ap.add_argument("--su-kien", action="store_true", help="Tạo sự kiện thiếu mũ, áo, người lạ kèm ảnh và clip (cần --nhan-ten)")
    ap.add_argument("--bo-mau", type=cac_ma_cong_nhan, metavar="CN007,...",
                    help="Bỏ mẫu khuôn mặt của những người này, để đóng vai người lạ (cần --nhan-ten)")
    ap.add_argument("--co-mat", type=cac_ma_cong_nhan, metavar="CN007,...",
                    help="Chỉ những người này đã chấm công; không truyền thì coi như mọi người đã chấm công (cần --su-kien)")
    a = ap.parse_args()
    if a.su_kien and not a.nhan_ten:
        ap.error("--su-kien cần kèm --nhan-ten")
    if a.bo_mau and not a.nhan_ten:
        ap.error("--bo-mau cần kèm --nhan-ten")
    if a.co_mat is not None and not a.su_kien:
        ap.error("--co-mat cần kèm --su-kien")
    s = load_settings()
    fps = s["giam_sat"]["fps"]

    from src.giam_sat.theo_doi import TheoDoi
    from src.giam_sat.quy_trinh import QuyTrinh
    from src.giam_sat.ve import ve
    nguon = cap = doc = ghi = ghi_sk = None
    ms, ms_sk, cac_ma, dem_doi, bao_mat = [], [], set(), 0, False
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
            for ten, ds in (("--bo-mau", a.bo_mau), ("--co-mat", a.co_mat)):
                if la := sorted((ds or set()) - mau.keys()):
                    sys.exit(f"Lỗi: {ten} có mã không nằm trong danh sách mẫu khuôn mặt: {', '.join(la)}. Đang có: {', '.join(mau)}")
            mau = {ma: v for ma, v in mau.items() if ma not in (a.bo_mau or ())}
            if not mau:
                sys.exit("Lỗi: --bo-mau bỏ hết mẫu khuôn mặt, không còn ai để so khớp.")
            print(f"Mẫu khuôn mặt: {', '.join(mau)}", flush=True)
            if a.bo_mau:
                print(f"Đã bỏ mẫu của {', '.join(sorted(a.bo_mau))}: đóng vai người lạ", flush=True)
            if a.co_mat is not None:
                print(f"Coi như đã chấm công: {', '.join(sorted(a.co_mat)) or 'không có ai'}", flush=True)
            nhan_ten = tao_nhan_ten(s, tao_so_khop(mau, *nguong_nhan_dang(s["face"])))
        chay = QuyTrinh(s, theo_doi, nhan_ten)
        print(f"Đang mở {an_url(nguon)} ...", flush=True)
        if cap is None:
            doc = CameraReader(nguon, {**s["camera"], "rotate": 0}).start()
        thu_muc = THU_MUC / f"{datetime.now():%Y%m%d_%H%M%S}_{src.label}"
        if a.luu:
            ghi = GhiKetQua(thu_muc, fps, a.nhan_ten)
        if a.su_kien:
            from src.face.face_detector import face_detector_from_settings
            ghi_sk = GhiSuKien(thu_muc / "su_kien", s, src.label, face_detector_from_settings(s["face"]),
                               None if doc is None else datetime.now().astimezone(), None if a.co_mat is None else lambda: a.co_mat)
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
                if ghi_sk is not None:
                    t = time.perf_counter()
                    ghi_sk.khung(giay, khung, r)
                    ms_sk.append((time.perf_counter() - t) * 1000)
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
        if ghi_sk is not None:
            ghi_sk.dong()
        if ghi is not None:
            ghi.dong()
        if not a.khong_hien:
            cv2.destroyAllWindows()
    if ms:
        print(f"Đã xử lý {len(ms)} khung, trung vị {statistics.median(ms):.0f} ms mỗi khung (không phải số đo tốc độ chính "
              f"thức), {len(cac_ma)} mã người, {dem_doi} lần đổi trạng thái.")
    else:
        print("Không xử lý được khung nào.")
    if ms_sk:
        print(f"Phần sự kiện thêm trung vị {statistics.median(ms_sk):.0f} ms, lớn nhất {max(ms_sk):.0f} ms mỗi khung.")
    if ghi is not None or ghi_sk is not None:
        print("Kết quả:", thu_muc.relative_to(ROOT))


if __name__ == "__main__":
    main()
