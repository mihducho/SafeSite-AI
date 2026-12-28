"""Dan nguoi ngoi laptop quay ca buoi theo configs/kich_ban_quay.yaml: tu dat ten tep, tu ghi nhat ky, tu xep lai canh hong.
Moi cau hoi deu co mac dinh, chi can bam Enter. Huong dan: docs/huong_dan_quay_buoi.md

  .venv\\Scripts\\python.exe scripts\\quay_buoi.py --thu 20                  quay thu 20 giay, khong ghi nhat ky buoi
  .venv\\Scripts\\python.exe scripts\\quay_buoi.py                           quay buoi A; tat may giua chung thi chay lai lenh nay
  .venv\\Scripts\\python.exe scripts\\quay_buoi.py --chi-anh-sang cuaso      chi quay mot kieu anh sang

Nguon hinh: GIAM_SAT_SOURCE trong .env. URL, mat khau, ten dang nhap dai (so SN) khong bao gio duoc in hay ghi ra tep.
Chu va dong ho chi ve len cua so xem truoc, khong ve vao video.
"""
import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import textwrap
import threading
import time
import unicodedata
from collections import deque
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402

from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402
from src.checkpoint.camera import CameraError  # noqa: E402
from src.checkpoint.cau_noi_rtsp import SAI_MAT_KHAU  # noqa: E402
from src.checkpoint.ghi_video import MAT_HINH_S, LoiGhiVideo, MayGhi, NguonQuay, kiem_tra_tep, tep_tiep_theo  # noqa: E402
from src.checkpoint.nguon_rtsp import an_trong_chuoi, an_url, chon_nguon  # noqa: E402
from src.config import ROOT, load_settings  # noqa: E402
from src.evaluation.buoi_quay import (Canh, KichBan, LoiKichBan, LoiNhatKy, canh_xong, chuan_nguoi, doc_kich_ban,  # noqa: E402
                                      doc_nhat_ky, dong_cuoi, them_dong)

try:
    import msvcrt
    import winsound
except ImportError:  # khong phai Windows: khong bip, khong doc phim o terminal
    msvcrt = winsound = None

MAT_KET_NOI, DUNG_GIUA = "mất kết nối", "dừng giữa chừng"
CANH_BAO_GB, DUNG_GB, FPS_THAP = 10, 2, 15
DEM_NGUOC, DO_GIAY = (3, 2, 1), 3.0
GACH = "=" * 78


class Dung(Exception):
    """Dung script voi mot cau tieng Viet chi cach sua."""


class Thoat(Exception):
    """Nguoi quay chon thoat (q, Ctrl+C)."""


def khong_dau(s: str) -> str:
    """cv2.putText khong ve duoc chu co dau."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return s.encode("ascii", "ignore").decode()


def bip(*tieng: tuple[int, int]) -> None:
    """(tan so, ms) lan luot, o luong rieng de khong dung hinh."""
    if winsound is None:
        return

    def keu():
        for hz, ms in tieng:
            try:
                winsound.Beep(hz, ms)
            except RuntimeError:
                return
    threading.Thread(target=keu, daemon=True).start()


class CuaSo:
    """Cua so xem truoc. Chi ve len ban thu nho, khong dung toi khung duoc ghi."""

    def __init__(self, tieu_de: str):
        self.tieu_de = tieu_de
        self._truoc = 0

    def mo(self) -> None:
        if msvcrt is not None:
            self._truoc = ctypes.windll.user32.GetForegroundWindow()
        cv2.namedWindow(self.tieu_de, cv2.WINDOW_AUTOSIZE)
        cv2.setWindowProperty(self.tieu_de, cv2.WND_PROP_TOPMOST, 1)

    def dong(self) -> bool:
        """Dong va tra con tro ve terminal. False: Windows khong chiu tra, nguoi quay phai tu bam vao."""
        cv2.destroyAllWindows()
        cv2.waitKey(1)
        if msvcrt is None or not self._truoc:
            return True
        u = ctypes.windll.user32
        u.SetForegroundWindow(self._truoc)
        time.sleep(0.05)
        return u.GetForegroundWindow() == self._truoc

    def hien(self, khung, so_to: str, tieu_de: str, nhac: str, dang_quay: bool) -> str:
        """Ve va tra ve phim vua bam ('' neu khong co). q bam o cua so hay o terminal deu duoc."""
        cv2.imshow(self.tieu_de, self.ve(khung, so_to, tieu_de, nhac, dang_quay))
        k = cv2.waitKey(25) & 0xFF
        return chr(k).lower() if k < 128 else phim_terminal()

    @staticmethod
    def ve(khung, so_to: str, tieu_de: str, nhac: str, dang_quay: bool):
        k = min(1.0, 1280 / khung.shape[1], 720 / khung.shape[0])
        anh = cv2.resize(khung, None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR) if k < 1 else khung.copy()
        cao, rong = anh.shape[:2]
        t = rong / 1280
        mau = (0, 0, 255) if dang_quay else (0, 220, 255)

        def chu(s, x, y, co, mau_chu=(255, 255, 255)):
            day = max(1, round(co * 2))
            (r, c), day_chu = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, co, day)  # nen toi sau chu: doc duoc tren tuong trang
            o = anh[max(0, round(y - c - 8 * t)):round(y + day_chu), max(0, round(x - 8 * t)):round(x + r + 8 * t)]
            o[:] = o // 4
            cv2.putText(anh, s, (round(x), round(y)), cv2.FONT_HERSHEY_SIMPLEX, co, mau_chu, day, cv2.LINE_AA)
        chu(khong_dau(tieu_de), 20 * t, 45 * t, t, mau)
        chu(so_to, 20 * t, 200 * t, 5 * t, mau)
        dong = textwrap.wrap(khong_dau(nhac), 88)
        for i, d in enumerate(dong):
            chu(d, 20 * t, cao - (22 + 34 * (len(dong) - 1 - i)) * t, 0.75 * t)
        return anh


def phim_terminal() -> str:
    """Phim vua bam o terminal, khong cho. Doc luon de Enter / q bam luc dang quay khong bien thanh cau tra loi phia sau."""
    phim = ""
    if msvcrt is not None and sys.stdin is not None and sys.stdin.isatty():
        while msvcrt.kbhit():
            phim = msvcrt.getwch().lower()
            if phim == "\x03":
                raise KeyboardInterrupt
            if phim == "q":
                return phim
    return phim


class BuoiQuay:
    def __init__(self, kb: KichBan | None, nguon_chu: str, nguon: NguonQuay, cua_so, nhap, goc: Path, chi_anh_sang=None, lenh=""):
        self.kb, self.nguon_chu, self.nguon, self.cua_so, self._nhap, self.goc = kb, nguon_chu, nguon, cua_so, nhap, goc
        self.chi, self.lenh = chi_anh_sang, lenh
        self.anh_sang_cu: str | None = None
        self.bo_qua: set[tuple[str, str]] = set()
        self.truoc = ""  # ket qua canh truoc, in lai o dau the canh
        self.hang: deque[Canh] = deque()

    # --- nhap / in ---
    def hoi(self, cau: str) -> str:
        try:
            return self._nhap(cau).strip()
        except (EOFError, KeyboardInterrupt):
            print()
            raise Thoat from None

    def duong_dan(self, tep: Path) -> str:
        return str(tep.relative_to(self.goc)) if tep.is_relative_to(self.goc) else str(tep)

    # --- kiem tra khi khoi dong ---
    def kiem_dia(self, chi_loi=False) -> None:
        con = shutil.disk_usage(self.goc).free / 1e9
        if con < DUNG_GB:
            raise Dung(f"ổ đĩa chỉ còn {con:.1f} GB, không đủ để quay. Dọn bớt rồi chạy lại (nên còn trên {CANH_BAO_GB} GB).")
        if chi_loi:
            return
        print(f"Ổ đĩa còn {con:.0f} GB.")
        if con < CANH_BAO_GB:
            print(f"CẢNH BÁO: dưới {CANH_BAO_GB} GB, có thể không đủ cho cả buổi.")

    def do_nguon(self, giay: float) -> None:
        print(f"Đang đo khung/giây trong {giay:g} giây...", flush=True)
        if not self.nguon.cho_on_dinh(giay, giay + 10):
            raise Dung("camera kết nối được nhưng hình không chạy đều. Đưa camera và điểm phát Wi-Fi lại gần nhau rồi chạy lại.")
        khung, fps = self.nguon.khung(), self.nguon.fps()
        print(f"Hình {khung.shape[1]}x{khung.shape[0]}, nhận được {fps:.1f} khung/giây.")
        if fps < FPS_THAP:
            print(f"CẢNH BÁO: dưới {FPS_THAP} khung/giây. Wi-Fi yếu hoặc máy đang bận (đóng ứng dụng Imou).")
            if self.hoi("Tiếp tục? [Enter = có / n = dừng]: ").lower() == "n":
                raise Thoat

    def kiem_git(self, *duong_dan: Path) -> None:
        for p in duong_dan:
            try:
                ma = subprocess.run(["git", "check-ignore", "-q", str(p)], cwd=self.goc, capture_output=True).returncode
            except OSError:
                ma = 128
            if ma == 1:
                print(f"CẢNH BÁO: git KHÔNG bỏ qua {self.duong_dan(p)}. Video có người thật có thể bị đưa vào git: "
                      "thêm data/lab_*/ vào .gitignore trước khi commit.")

    def hoi_thong_tin(self) -> None:
        tep = self.kb.thong_tin
        if tep.is_file():
            return
        print("\nThông tin buổi quay (chỉ hỏi một lần, Enter để bỏ qua từng câu):")
        while True:
            cao = self.hoi("  Chiều cao camera, mét (ví dụ 2.5): ").replace(",", ".")
            try:
                cao = float(cao) if cao else None
                if cao is None or 0 < cao < 20:
                    break
            except ValueError:
                pass
            print("  Nhập một số, ví dụ 2.5")
        tt = {"buoi": self.kb.ma, "ngay_quay": f"{datetime.now():%Y-%m-%d}", "chieu_cao_camera_m": cao}
        for khoa, cau in (("che_do_ban_dem", "Chế độ ban đêm của camera"), ("hdr", "HDR (bật / tắt)"),
                          ("ghi_chu_bo_tri", "Ghi chú bố trí")):
            tt[khoa] = an_trong_chuoi(self.hoi(f"  {cau}: "), self.nguon_chu)
        tep.parent.mkdir(parents=True, exist_ok=True)
        tep.write_text(json.dumps(tt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # --- nhat ky ---
    def dong(self) -> list[dict]:
        return doc_nhat_ky(self.kb.nhat_ky)

    def ghi_dong(self, r: dict) -> None:
        while True:
            try:
                return them_dong(self.kb.nhat_ky, r)
            except PermissionError:
                print(f"Không ghi được nhật ký: {self.kb.nhat_ky.name} đang mở ở chương trình khác (Excel?).")
                try:
                    self._nhap("Đóng nó lại rồi bấm Enter: ")
                except (EOFError, KeyboardInterrupt):
                    raise Dung(f"chưa ghi được dòng cho {r['ten_tep']}. Thêm tay dòng này vào nhật ký: "
                               + ",".join(str(x) for x in r.values())) from None

    def ten_tep(self, c: Canh) -> Path:
        return tep_tiep_theo(self.kb.thu_muc, c.anh_sang, c.ma, [r["ten_tep"] for r in self.dong()])

    # --- quay mot doan ---
    def cho_hinh(self) -> None:
        """Dam bao co hinh truoc khi quay. NguonQuay tu noi lai; day chi cho va bao."""
        while not self.nguon.cho_on_dinh(1, 3 if self.nguon.tuoi() < MAT_HINH_S else 0):
            print("Mất hình từ camera, đang tự nối lại...", flush=True)
            if self.nguon.cho_on_dinh(1, 20):
                print("Đã có hình lại.")
                return
            print("Chưa nối lại được. Kiểm tra: camera có điện không, điểm phát Wi-Fi còn bật không.\n"
                  "IP camera có thể đã đổi: bấm q, chạy scripts\\tim_camera_rtsp.py, sửa .env rồi chạy lại lệnh cũ.")
            if self.hoi("[Enter] thử lại   [q] thoát: ").lower() == "q":
                raise Thoat

    def quay(self, tep: Path, giay: float, ten: str, nhac: str) -> tuple[str | None, datetime | None, MayGhi | None]:
        """(ly do dung som hoac None, luc bat dau, may ghi). May ghi None: chua ghi gi (dung luc dem nguoc)."""
        self.cho_hinh()
        self.cua_so.mo()
        may, ly_do, luc = None, None, None
        try:
            for so in DEM_NGUOC:
                print(f"  {so}...", flush=True)
                bip((800, 150))
                het = time.monotonic() + 1
                while time.monotonic() < het:
                    if self.cua_so.hien(self.nguon.khung(), str(so), f"CHUAN BI  {ten}", nhac, False) == "q":
                        return DUNG_GIUA, None, None
            tep.parent.mkdir(parents=True, exist_ok=True)
            may, luc = MayGhi(tep, self.nguon.fps() or 20), datetime.now()
            t0, da_nhac = time.monotonic(), False
            bip((1200, 400))
            print(f"  ĐANG QUAY {giay:g} giây (q hoặc Ctrl+C: dừng sớm)", flush=True)
            self.nguon.gan(may)
            while True:
                da = time.monotonic() - (may.bat_dau or t0)
                if da >= giay and may.bat_dau:
                    break
                if self.nguon.tuoi() > MAT_HINH_S or (may.bat_dau is None and da > MAT_HINH_S):
                    ly_do = MAT_KET_NOI
                    break
                if may.loi:
                    raise Dung(f"{may.loi}. Kiểm tra ổ đĩa rồi chạy lại.")
                if not da_nhac and giay > 10 and giay - da <= 5:
                    da_nhac = True
                    bip((1000, 100), (1000, 100))
                if self.cua_so.hien(self.nguon.khung(), f"{int(da)}", f"DANG QUAY  {ten}  / {giay:g} s", nhac, True) == "q":
                    ly_do = DUNG_GIUA
                    break
        except KeyboardInterrupt:
            ly_do = DUNG_GIUA
        finally:
            self.nguon.gan(None)
            if may is not None:
                may.xong()
                bip((600, 500))
            if not self.cua_so.dong():
                print("  >> Bấm vào cửa sổ terminal rồi trả lời tiếp <<")
        return ly_do, luc, may if may is not None and may.so_khung else None

    # --- mot canh ---
    def the_canh(self, c: Canh, tep: Path) -> str:
        if c.anh_sang != self.anh_sang_cu:
            print(f"\n{GACH}\n  ĐỔI ÁNH SÁNG: {c.ten_anh_sang.upper()} — {c.huong_dan}\n{GACH}")
            if self.hoi("Xong thì bấm Enter   [q] thoát: ").lower() == "q":
                return "q"
            self.anh_sang_cu = c.anh_sang
        if sys.stdout.isatty():
            os.system("cls" if os.name == "nt" else "clear")
        if self.truoc:
            print(self.truoc)
        print(f"\nCảnh {c.so}/{len(self.kb.canh)}  ·  Ánh sáng: {c.anh_sang} ({c.ten_anh_sang})  ·  Cảnh: {c.ma} ({c.ten})")
        print(f"Tệp: {self.duong_dan(tep)}   ·   {c.giay:g} giây")
        print(f"Người diễn gợi ý: {c.nguoi.replace(',', ', ') or 'không ai'}")
        print(textwrap.fill(f"Nhắc: {c.nhac}", 100, subsequent_indent="      "))
        while True:
            k = self.hoi("[Enter] quay   [b] bỏ qua cảnh này   [l] quay lại cảnh trước   [q] thoát: ").lower()
            if k in ("", "b", "l", "q"):
                return k
            print("Chỉ bấm Enter, b, l hoặc q.")

    def quay_canh(self, c: Canh, tep: Path) -> None:
        ly_do, luc, may = self.quay(tep, c.giay, f"{c.anh_sang} - {c.ten}", c.nhac)
        if may is None:
            print("Chưa quay được khung nào, làm lại cảnh này." if ly_do == MAT_KET_NOI else "Đã huỷ trước khi quay.")
            return
        kt = kiem_tra_tep(tep, c.giay)
        print(f"  {tep.name}: {kt.giay:.1f} giây, {kt.so_khung} khung, {kt.fps:.1f} khung/giây, {kt.mb:.0f} MB"
              + (f", lỡ {may.lo} khung" if may.lo else ""))
        nguoi, hong, ghi_chu, thoat = c.nguoi, bool(ly_do or kt.loi), ly_do or "", None
        if ly_do:
            print(f"  Tự ghi là HỎNG: {ly_do}.")
        else:
            try:
                nguoi = self.hoi_nguoi(c.nguoi)
                if kt.loi:
                    print(f"  Nên ghi là hỏng: {kt.loi}.")
                    hong = self.hoi("Tốt hay hỏng? [Enter = hỏng / t = tốt]: ").lower() != "t"
                else:
                    hong = self.hoi("Tốt hay hỏng? [Enter = tốt / h = hỏng]: ").lower() == "h"
                ghi_chu = an_trong_chuoi(self.hoi("Ghi chú [Enter = bỏ qua]: "), self.nguon_chu)
            except Thoat as e:
                thoat = e  # van phai ghi dong nay truoc khi thoat
        self.ghi_dong(dict(ten_tep=tep.name, anh_sang=c.anh_sang, canh=c.ma, nguoi=nguoi, gio_bat_dau=f"{luc:%Y-%m-%d %H:%M:%S}",
                           thoi_luong_giay=f"{kt.giay:.2f}", so_khung=kt.so_khung, khung_moi_giay=f"{kt.fps:.2f}",
                           dung_luong_mb=f"{kt.mb:.2f}", hong="co" if hong else "khong", ghi_chu=ghi_chu))
        self.truoc = f"Vừa ghi: {tep.name}, {'HỎNG' if hong else 'tốt'}" + (f" ({ghi_chu})" if ghi_chu else "")
        self.bo_qua.discard(c.khoa)
        if thoat:
            raise thoat
        if not hong:
            self.hang.popleft()
        elif self.hoi("Quay lại ngay? [Enter = có / n = để cuối buổi]: ").lower() == "n":
            self.hang.rotate(-1)

    def hoi_nguoi(self, goi_y: str) -> str:
        while True:
            s = self.hoi(f"Người trong cảnh [Enter = {goi_y or 'không ai'}" + (" / 0 = không ai" if goi_y else "") + "]: ")
            if not s:
                return goi_y
            nguoi = "" if s == "0" else chuan_nguoi(s)
            if nguoi is not None:
                return nguoi
            print("Chỉ nhận mã P1 đến P9, ví dụ P4,P5. Không gõ tên người.")

    def quay_lai(self, dang: Canh) -> None:
        """Phim l: dua canh vua quay len dau hang doi."""
        dong = self.dong()
        cuoi = dong[-1] if dong else None
        c = next((c for c in self.kb.canh if cuoi and c.khoa == (cuoi["anh_sang"], cuoi["canh"])), None)
        if c is None:
            print("Chưa có cảnh nào trước đó.")
            return
        if cuoi["hong"] == "khong" and \
                self.hoi(f"Đánh dấu bản trước ({cuoi['ten_tep']}) là hỏng? [Enter = có / n = không]: ").lower() != "n":
            self.ghi_dong({**cuoi, "hong": "co", "ghi_chu": "đánh dấu hỏng khi quay lại"})
        if c.khoa == dang.khoa:
            self.truoc = "Cảnh vừa quay chính là cảnh này."
            return
        if c in self.hang:
            self.hang.remove(c)
        self.hang.appendleft(c)
        self.truoc = f"Quay lại cảnh {c.so}."

    def bo_canh(self, c: Canh) -> None:
        if c.khoa in canh_xong(self.dong()):  # canh da co ban tot, chi quay them: bo han
            self.hang.popleft()
            return
        self.bo_qua.add(c.khoa)
        self.hang.rotate(-1)
        self.truoc = f"Đã để cảnh {c.so} xuống cuối."

    # --- ca buoi ---
    def chay(self) -> None:
        kb = self.kb
        kb.thu_muc.mkdir(parents=True, exist_ok=True)
        self.kiem_git(kb.thu_muc / "x.mp4", kb.nhat_ky)
        self.hoi_thong_tin()
        xong = canh_xong(self.dong())
        self.hang = deque(c for c in kb.canh if c.khoa not in xong and self.chi in (None, c.anh_sang))
        con = sum(c.khoa not in xong for c in kb.canh)
        print(f"\n{kb.ten}\nĐã xong {len(kb.canh) - con}/{len(kb.canh)}, còn {con} cảnh."
              + (f" Lần này chỉ quay {self.chi}: {len(self.hang)} cảnh." if self.chi else "")
              + (f" Cảnh tiếp theo: {self.hang[0].anh_sang} / {self.hang[0].ten}." if self.hang else ""))
        dung = None
        try:
            while self.hang:
                self.kiem_dia(chi_loi=True)
                c = self.hang[0]
                tep = self.ten_tep(c)
                k = self.the_canh(c, tep)
                if k == "q":
                    break
                if k == "b":
                    self.bo_canh(c)
                elif k == "l":
                    self.quay_lai(c)
                else:
                    self.quay_canh(c, tep)
        except Thoat:
            pass
        except (Dung, LoiGhiVideo) as e:
            dung = e
        self.tong_ket()
        if dung:
            raise dung

    def tong_ket(self) -> None:
        kb, dong = self.kb, self.dong()
        cuoi, xong = dong_cuoi(dong), canh_xong(dong)
        co_dong = {(r["anh_sang"], r["canh"]) for r in dong}
        tot = [r for r in cuoi.values() if r["hong"] == "khong"]
        ma_canh, ma_as = list(dict.fromkeys(c.ma for c in kb.canh)), list(dict.fromkeys(c.anh_sang for c in kb.canh))

        def o(k):
            return "xong" if k in xong else "hỏng chưa quay bù" if k in co_dong else "bỏ qua" if k in self.bo_qua else "chưa quay"
        ra = [f"Tổng kết {kb.ten}", f"Lúc {datetime.now():%Y-%m-%d %H:%M:%S}", "",
              f"{'':<12}" + "".join(f"{a:<20}" for a in ma_as)]
        ra += [f"{m:<12}" + "".join(f"{o((a, m)):<20}" for a in ma_as) for m in ma_canh]
        thu_muc = self.duong_dan(kb.thu_muc)
        ra += ["", f"Xong {len(xong & {c.khoa for c in kb.canh})}/{len(kb.canh)} cảnh. {len(tot)} tệp tốt, "
               f"{sum(float(r['thoi_luong_giay']) for r in tot) / 60:.1f} phút, {sum(float(r['dung_luong_mb']) for r in tot) / 1000:.2f} GB.", "",
               f"1. Sao lưu {thu_muc} và {self.duong_dan(kb.nhat_ky)} sang ổ ngoài.",
               "2. Chạy git status: không được thấy video nào.",
               "3. Cắt ảnh: xem docs\\huong_dan_gan_nhan_lab.md mục 3"]
        if len(xong) < len(kb.canh):
            ra.append(f"Còn cảnh chưa xong, quay tiếp bằng: {self.lenh}")
        chu = "\n".join(ra)
        tep = kb.thu_muc.parent / f"tong_ket_{kb.ma}.txt"
        tep.write_text(chu + "\n", encoding="utf-8")
        print(f"\n{GACH}\n{chu}\n{GACH}\nĐã lưu {self.duong_dan(tep)}")

    def quay_thu(self, giay: float, tong_giay: float) -> None:
        thu_muc = self.goc / "data" / "lab_video" / "thu"
        self.kiem_git(thu_muc / "x.mp4")
        tep = thu_muc / f"thu_{datetime.now():%H%M%S}.mp4"
        ly_do, _, may = self.quay(tep, giay, "Quay thu", "Quay thu, khong ghi nhat ky. Bam q de dung som.")
        if may is None:
            raise Dung("chưa quay được khung nào. Chạy lại lệnh quay thử.")
        kt = kiem_tra_tep(tep, giay)
        print(f"\nĐã lưu {self.duong_dan(tep)}" + (f" (dừng sớm: {ly_do})" if ly_do else ""))
        print(f"  {kt.co[0]}x{kt.co[1]}, {kt.fps:.1f} khung/giây, {kt.giay:.1f} giây, {kt.mb:.1f} MB"
              + (f", lỡ {may.lo} khung" if may.lo else ""))
        if kt.giay:
            print(f"  Ước tính: video 60 giây ~{kt.mb / kt.giay * 60:.0f} MB, cả buổi ~{kt.mb / kt.giay * tong_giay / 1000:.1f} GB.")
        print(f"  Mở lại tệp: {'được' if kt.loi is None else 'CÓ VẤN ĐỀ, ' + kt.loi}")


def cau_loi_camera(e: CameraError, nguon: str) -> str:
    if e.ly_do == SAI_MAT_KHAU:
        return "camera từ chối tên đăng nhập hoặc mật khẩu. Sửa GIAM_SAT_SOURCE trong .env. Đừng thử liên tục, camera có thể tạm khoá."
    return (f"không lấy được hình từ {an_url(nguon)}.\nIP camera có thể đã đổi sau khi bật lại điểm phát: chạy "
            "scripts\\tim_camera_rtsp.py rồi sửa .env. Kiểm tra thêm: laptop và camera cùng mạng Wi-Fi, camera có điện.")


def main(argv=None, nhap=input, cua_so=None, goc: Path = ROOT, tep_kich_ban: Path = ROOT / "configs" / "kich_ban_quay.yaml",
         capture_factory=None) -> int:
    """nhap, cua_so, goc, capture_factory: test truyen ham gia va thu muc tam."""
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Dẫn quay cả buổi theo kịch bản")
    ap.add_argument("--buoi", default="A", help="Chữ cái của buổi trong configs/kich_ban_quay.yaml (mặc định A)")
    ap.add_argument("--thu", type=float, metavar="GIAY", help="Quay thử, không ghi nhật ký buổi")
    ap.add_argument("--chi-anh-sang", help="Chỉ quay một kiểu ánh sáng, ví dụ cuaso")
    ap.add_argument("--nguon", default="env", help="env (GIAM_SAT_SOURCE trong .env) | tệp video hoặc số webcam để chạy thử")
    a = ap.parse_args(argv)
    nguon, nguon_chu = None, ""
    try:
        if a.thu is not None and not a.thu > 0:
            raise Dung("--thu phải là số giây lớn hơn 0")
        kb = doc_kich_ban(tep_kich_ban, f"buoi_{a.buoi.upper()}", goc)
        if kb.dong:
            raise Dung(f"{kb.ma} đã đóng, không quay thêm (dong: true trong {tep_kich_ban.name}). Chưa tạo tệp nào.")
        cac_as = list(dict.fromkeys(c.anh_sang for c in kb.canh))
        if a.chi_anh_sang not in (None, *cac_as):
            raise Dung(f"--chi-anh-sang phải là một trong: {', '.join(cac_as)}")
        doc_nhat_ky(kb.nhat_ky)  # nhat ky hong cot thi bao ngay, truoc khi mo camera
        try:
            nguon_chu = chon_nguon(a.nguon)
        except ValueError as e:
            raise Dung(f"{e}\nChưa biết IP camera thì chạy: .venv\\Scripts\\python.exe scripts\\tim_camera_rtsp.py") from None
        print(f"Đang mở {an_url(nguon_chu)} ...", flush=True)
        nguon = NguonQuay(nguon_chu, load_settings()["camera"], capture_factory)
        try:
            nguon.mo()
        except CameraError as e:
            raise Dung(cau_loi_camera(e, nguon_chu)) from None
        lenh = ".venv\\Scripts\\python.exe scripts\\quay_buoi.py" + (f" --buoi {a.buoi.upper()}" if a.buoi.upper() != "A" else "") \
            + (f" --chi-anh-sang {a.chi_anh_sang}" if a.chi_anh_sang else "")
        bq = BuoiQuay(kb, nguon_chu, nguon, cua_so or CuaSo(f"SafeGate - quay buoi {a.buoi.upper()}"), nhap, goc, a.chi_anh_sang, lenh)
        bq.do_nguon(DO_GIAY)
        bq.kiem_dia()
        if a.thu is not None:
            bq.quay_thu(a.thu, sum(c.giay for c in kb.canh))
        else:
            bq.chay()
    except (Dung, LoiKichBan, LoiNhatKy, LoiGhiVideo) as e:
        print(f"\nLỗi: {an_trong_chuoi(e, nguon_chu)}")
        return 1
    except (Thoat, KeyboardInterrupt):
        print("\nĐã thoát.")
    finally:
        if nguon is not None:
            nguon.dong()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
