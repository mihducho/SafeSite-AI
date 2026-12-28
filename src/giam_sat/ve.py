"""Ve ket qua giam sat len ban sao cua khung: xanh = du moi mon, do = co mon THIEU, xam = chua ro. Chu tieng Viet co dau ve
bang Pillow (cv2.putText khong ve duoc dau), chi ve mot o nho cho moi nhan nen khong phai doi ca khung sang Pillow."""
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.giam_sat.theo_doi import KetQuaKhung
from src.giam_sat.trang_thai_nguoi import AO, CHUA_RO, DU, MU, THIEU
from src.utils.visualize import GREEN, RED, WHITE, YELLOW, draw_zone
from src.zone.zone import zone_to_pixels

XAM = (130, 130, 130)
DEN = (0, 0, 0)
TEN_MON = {MU: "Mũ", AO: "Áo"}
TEN_TRANG_THAI = {CHUA_RO: "chưa rõ", DU: "đủ", THIEU: "thiếu"}
CHUA_RO_TEN = "Chưa rõ"
PHONG_CHU = ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")  # deu co du dau tieng Viet


@lru_cache(maxsize=8)
def _phong(co: int):
    for ten in PHONG_CHU:
        try:
            return ImageFont.truetype(ten, co)
        except OSError:
            pass
    raise OSError(f"Không tìm thấy phông chữ có dấu tiếng Việt: {', '.join(PHONG_CHU)}")


@lru_cache(maxsize=256)
def o_chu(chu: str, co: int, nen: tuple) -> np.ndarray:
    """Anh BGR nho: chu trang tren nen mau `nen` (BGR)."""
    phong, le = _phong(co), max(2, co // 5)
    x1, _, x2, _ = phong.getbbox(chu)
    len_, xuong = phong.getmetrics()
    anh = Image.new("RGB", (round(x2 - x1) + 2 * le, len_ + xuong + le), nen[::-1])
    ImageDraw.Draw(anh).text((le - x1, le // 2), chu, font=phong, fill=WHITE)
    return np.asarray(anh)[:, :, ::-1]


def _dan(anh: np.ndarray, o: np.ndarray, x: int, y: int) -> None:
    """Dan o chu, day vao trong khung neu cham mep."""
    h, w = min(o.shape[0], anh.shape[0]), min(o.shape[1], anh.shape[1])
    x, y = min(max(x, 0), anh.shape[1] - w), min(max(y, 0), anh.shape[0] - h)
    anh[y:y + h, x:x + w] = o[:h, :w]


def mau_nguoi(trang_thai: dict[str, str]) -> tuple:
    gia_tri = trang_thai.values()
    return RED if THIEU in gia_tri else GREEN if gia_tri and all(v == DU for v in gia_tri) else XAM


def nhan(ma: int, trang_thai: dict[str, str], ten: str | None = None) -> str:
    dau = f"#{ma} {ten}" if ten else f"#{ma}"
    return "  ".join([dau, *(f"{TEN_MON.get(m, m)}: {TEN_TRANG_THAI[v]}" for m, v in trang_thai.items())])


def ve(khung: np.ndarray, kq: KetQuaKhung, trang_thai: dict[int, dict[str, str]], vung=None, dong: str = "",
       danh_tinh: dict[int, str | None] | None = None) -> np.ndarray:
    """danh_tinh: {ma: ma cong nhan hoac None = "Chưa rõ"}; None ca dict = khong hien danh tinh."""
    anh = khung.copy()
    cao, rong = anh.shape[:2]
    k = max(cao, rong) / 1280
    net, co = max(1, round(2 * k)), max(12, round(18 * k))
    if vung is not None:
        draw_zone(anh, zone_to_pixels(vung, rong, cao), alpha=0.12, color=YELLOW)
    for n in kq.nguoi:
        x1, y1, x2, y2 = (int(v) for v in n.xyxy)
        cv2.rectangle(anh, (x1, y1), (x2, y2), mau_nguoi(trang_thai[n.ma]), net)
    for n in kq.nguoi:  # nhan ve sau cung: khong bi khung cua nguoi khac de len
        ten = None if danh_tinh is None else danh_tinh.get(n.ma) or CHUA_RO_TEN
        o = o_chu(nhan(n.ma, trang_thai[n.ma], ten), co, mau_nguoi(trang_thai[n.ma]))
        _dan(anh, o, int(n.xyxy[0]), int(n.xyxy[1]) - o.shape[0])
    if kq.dong_nguoi:
        dong = f"{dong}  ĐÔNG NGƯỜI: {kq.so_trong_vung} người, chỉ xét {len(kq.nguoi)}".strip()
    if dong:
        _dan(anh, o_chu(dong, co, DEN), 0, 0)
    return anh
