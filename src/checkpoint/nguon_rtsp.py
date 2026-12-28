"""Nguon hinh RTSP (camera giam sat Imou, DE_TAI_DO_AN.md muc 3, DA4 D0): an mat khau, doc GIAM_SAT_SOURCE, ep TCP.

URL RTSP co mat khau chi nam trong .env. Moi cau in ra man hinh, log, bao cao phai qua an_url() / an_trong_chuoi().
"""
import os
import re
from urllib.parse import unquote

BIEN_FFMPEG = "OPENCV_FFMPEG_CAPTURE_OPTIONS"
MAU_URL = "rtsp://admin:<mật khẩu>@<IP camera>:554/cam/realmonitor?channel=1&subtype=0"


def an_url(nguon) -> str:
    """rtsp://admin:matkhau@192.168.1.5:554/cam?x=1 -> rtsp://admin:****@192.168.1.5:554/... ; so webcam, tep: giu nguyen.
    Ten dang nhap dai (co the la so SN cua camera) thi che bot: 5602...J123 -> 560***.
    Phan sau dia chi may luon bo (co camera dat mat khau trong tham so ?pwd=)."""
    s = str(nguon)
    if "://" not in s:
        return s
    giao_thuc, con_lai = s.split("://", 1)
    tai_khoan = ""
    if "@" in con_lai:  # dau @ cuoi: mat khau chua ma hoa co the chua @ hoac /
        dang_nhap, con_lai = con_lai.rsplit("@", 1)
        ten = dang_nhap.split(":", 1)[0]
        tai_khoan = (ten[:3] + "***" if len(ten) > 8 else ten) + ":****@" if ":" in dang_nhap else "****@"
    may, co_duong_dan, _ = con_lai.partition("/")
    may = may.split("?", 1)[0]
    return f"{giao_thuc}://{tai_khoan}{may}" + ("/..." if co_duong_dan else "")


def an_trong_chuoi(chuoi, nguon=None) -> str:
    """Thay moi URL (va rieng mat khau cua `nguon`) trong mot cau bang dang da an: dung cho cau loi cua thu vien."""
    s = str(chuoi)
    if nguon is not None and "://" in str(nguon):
        s = s.replace(str(nguon), an_url(nguon))
        dang_nhap = str(nguon).split("://", 1)[1].rpartition("@")[0]
        ten, _, mat_khau = dang_nhap.partition(":")
        for lo in {mat_khau, unquote(mat_khau), *([ten] if len(ten) > 8 else [])}:
            if lo:
                s = s.replace(lo, "****")
    return re.sub(r"\b\w+://[^\s'\"]+", lambda m: an_url(m.group(0)), s)


def dat_rtsp_tcp() -> None:
    """Goi TRUOC cv2.VideoCapture: FFmpeg nhan RTSP qua TCP (Wi-Fi hay rot goi UDP). Da tu dat bien nay thi giu nguyen."""
    os.environ.setdefault(BIEN_FFMPEG, "rtsp_transport;tcp")


def nguon_tu_env(env_file=None) -> str:
    """GIAM_SAT_SOURCE trong bien moi truong hoac .env; thieu -> ValueError huong dan (khong in gia tri nao)."""
    from starlette.config import Config

    from src.config import ROOT
    env_file = ROOT / ".env" if env_file is None else env_file
    s = Config(env_file if os.path.exists(env_file) else None)("GIAM_SAT_SOURCE", default="").strip()
    if not s:
        raise ValueError(f"Chưa có GIAM_SAT_SOURCE trong .env. Thêm một dòng: GIAM_SAT_SOURCE={MAU_URL}\n"
                         "(mật khẩu có ký tự đặc biệt như @ : / # thì viết dạng mã hoá URL, vd @ thành %40)")
    if re.search(r"://[^:/]*:<.*>@", s):
        raise ValueError("Mật khẩu trong GIAM_SAT_SOURCE (.env) còn dấu < >. Hai dấu này chỉ đánh dấu chỗ cần thay: bỏ cả < và >.")
    return s


def chon_nguon(nguon: str, env_file=None) -> str:
    """Tham so --nguon cua cac script: 'env' -> GIAM_SAT_SOURCE; so webcam, tep video: giu nguyen."""
    return nguon_tu_env(env_file) if str(nguon).strip().lower() == "env" else str(nguon).strip()
