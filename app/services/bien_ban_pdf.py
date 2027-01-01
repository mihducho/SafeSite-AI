"""Ve bien ban nhac nho ra PDF A4 (DA6 buoc 3; DE_TAI_DO_AN.md muc 6.8). Chi ve noi dung do app/services/bien_ban.py chuan bi: khong doc CSDL,
khong quyet dinh gi. Phong chu Be Vietnam Pro (giay phep OFL) o assets/fonts.

Chu nguoi dung nhap di qua _chu(): gop dau ve NFC (chu go dang NFD thi dau bi lech), bo ky tu dieu khien, vo hieu the danh dau.
"""
import threading
import unicodedata
from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import cv2
import numpy as np
from reportlab import rl_config
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import CondPageBreak, Flowable, Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table

from app.services.xu_ly_vi_pham import GHI_TAY, LOAI_GHI_TAY
from src.config import project_path

rl_config.useA85 = 0  # luu nhi phan thay vi chu ASCII: tep nho hon khoang 20%

TEN_MON = {"hardhat": "mũ bảo hộ", "vest": "áo phản quang"}  # giong frontend/src/lib/labels.js DO_BAO_HO, test so hai noi
KHONG_PHAI_KY_LUAT = ("Biên bản này dùng để nhắc nhở và ghi nhận vi phạm, không phải quyết định xử lý kỷ luật. Việc xử lý kỷ luật (nếu có) "
                      "thực hiện theo trình tự của Bộ luật Lao động.")
THUONG, DAM = "BeVietnamPro", "BeVietnamPro-Dam"
LE_TRAI, LE_PHAI, LE_TREN, LE_DUOI = 24 * mm, 16 * mm, 14 * mm, 17 * mm
DEM = 6  # khung chu cua reportlab lui vao moi phia 6 diem
RONG = A4[0] - LE_TRAI - LE_PHAI
ANH_RONG, ANH_CAO = RONG / 2 - 4 * mm, 50 * mm
ANH_PX, JPEG_ANH = 1000, 85  # anh trong PDF: in rong khoang 80 mm nen 1000 diem la du net; anh goc van giu rieng

_KHOA = threading.Lock()  # reportlab: mot doi tuong TTFont khong dung cho hai tai lieu cung luc


def _kieu(co: float, dan: float, font: str = THUONG, **kw) -> ParagraphStyle:
    return ParagraphStyle(f"{font}{co}", fontName=font, fontSize=co, leading=dan, **kw)


CHU, NHO = _kieu(10.5, 15), _kieu(9, 12.5)
GIUA, GIUA_DAM, GIUA_NHO = (_kieu(*x, alignment=TA_CENTER) for x in ((10, 14), (10, 14, DAM), (9, 12)))
TIEU_DE = _kieu(14, 19, DAM, alignment=TA_CENTER, spaceBefore=12, spaceAfter=7)
DAU_MUC = _kieu(10.5, 15, DAM, spaceBefore=6, spaceAfter=1)
KHONG_LE = [("VALIGN", (0, 0), (-1, -1), "TOP"), *((f"{p}PADDING", (0, 0), (-1, -1), 0) for p in ("LEFT", "RIGHT", "TOP", "BOTTOM"))]


def _nap_font() -> None:
    if THUONG not in pdfmetrics.getRegisteredFontNames():
        thu_muc = project_path("assets/fonts")
        pdfmetrics.registerFont(TTFont(THUONG, str(thu_muc / "BeVietnamPro-Regular.ttf")))
        pdfmetrics.registerFont(TTFont(DAM, str(thu_muc / "BeVietnamPro-Bold.ttf")))
        pdfmetrics.registerFontFamily(THUONG, normal=THUONG, bold=DAM, italic=THUONG, boldItalic=DAM)


def _chu(s: str) -> str:
    sach = ("".join(" " if c == "\t" else c for c in dong if c == "\t" or unicodedata.category(c)[0] != "C")
            for dong in unicodedata.normalize("NFC", s).splitlines())
    return "<br/>".join(map(escape, sach))


class _Gach(Flowable):
    """Gach ngang o giua cot. cham: dong ke cham de viet tay."""

    def __init__(self, ty_le: float, cao: float = 4, cham: bool = False):
        super().__init__()
        self.ty_le, self.cao, self.cham = ty_le, cao, cham

    def wrap(self, rong, cao):
        self.rong = rong
        return rong, self.cao

    def draw(self):
        self.canv.setLineWidth(0.6)
        self.canv.setDash(*((1, 2) if self.cham else ()))
        self.canv.line(self.rong * (1 - self.ty_le) / 2, 1, self.rong * (1 + self.ty_le) / 2, 1)


class _Giay(Canvas):
    """Chan trang "Trang i/n" va chu mo cheo trang, ve sau cung vi luc do moi biet co bao nhieu trang."""

    def __init__(self, *a, chan: str, dau: str | None, **kw):
        super().__init__(*a, **kw)
        self._chan, self._dau, self._cac_trang = chan, dau, []

    def showPage(self):
        self._cac_trang.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        for i, trang in enumerate(self._cac_trang, 1):
            self.__dict__.update(trang)
            if self._dau:
                self.saveState()
                self.setFont(DAM, 88)
                self.setFillColor(Color(0.78, 0, 0, alpha=0.14))
                self.translate(A4[0] / 2, A4[1] / 2)
                self.rotate(52)
                self.drawCentredString(0, -30, self._dau)
                self.restoreState()
            self.setFont(THUONG, 8.5)
            self.setFillColor(HexColor("#555555"))
            self.drawString(LE_TRAI, LE_DUOI - 7 * mm, self._chan)
            self.drawRightString(A4[0] - LE_PHAI, LE_DUOI - 7 * mm, f"Trang {i}/{len(self._cac_trang)}")
            super().showPage()
        super().save()


# ---------- cac cau ----------
def _luc(iso: str, giay: bool = False) -> str:
    return f"{datetime.fromisoformat(iso):{'%H:%M:%S' if giay else '%H:%M'} ngày %d/%m/%Y}"


def mo_ta_vi_pham(v: dict) -> str:
    """Giong moTaViPham o frontend/src/lib/labels.js."""
    if v["loai"] == GHI_TAY:
        return LOAI_GHI_TAY[v["loai_ghi_tay"]]
    return "Thiếu " + ", ".join(TEN_MON.get(m, m) for m in v["mon_thieu"])


def _thoi_gian(v: dict) -> str:
    tu, den = v["bat_dau_luc"], v["ket_thuc_luc"]
    if v["loai"] == GHI_TAY:
        ra = _luc(tu)
    elif den is None:
        ra = f"{_luc(tu, True)}, đang diễn ra"
    elif den[:10] != tu[:10]:
        return f"{_luc(tu, True)}<br/>đến {_luc(den, True)}"
    else:
        ra = f"{tu[11:19]} đến {_luc(den, True)}"
    return ra.replace(" ngày", "<br/>ngày")


def _phat_hien(v: dict) -> str:
    """Camera thay hay nguoi ghi, ai xac minh, luc nao."""
    ra = (f"{v['ghi']['ten']} ghi nhận trực tiếp lúc {_luc(v['ghi']['luc'])}." if v["ghi"]
          else f"Camera giám sát phát hiện{f' ({v['camera']})' if v['camera'] else ''}.")
    return ra + (f" {v['xac_minh']['ten']} xác minh lúc {_luc(v['xac_minh']['luc'])}." if v["xac_minh"] else "")


def _sua_nguoi(v: dict, nguoi: dict) -> str | None:
    """Anh giu nguyen nen ten in tren anh la ten cu cua camera: noi ro ngay duoi anh."""
    if not v["sua_nguoi"]:
        return None
    cu = f"nhận là {v['sua_nguoi']['ma_cu']}" if v["sua_nguoi"]["ma_cu"] else "ghi chưa rõ danh tính"
    return (f"Camera ban đầu {cu}, {v['xac_minh']['ten']} xác định lại là {nguoi['ma']} {nguoi['ten']} "
            f"lúc {_luc(v['xac_minh']['luc'])}.")


# ---------- ve ----------
def _anh(tep: Path) -> Image | None:
    """None = tep khong con hoac hong."""
    try:
        anh = cv2.imdecode(np.fromfile(tep, np.uint8), cv2.IMREAD_COLOR)
    except (OSError, cv2.error):  # cv2.error: tep rong
        return None
    if anh is None:
        return None
    k = ANH_PX / max(anh.shape[:2])
    if k < 1:
        anh = cv2.resize(anh, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    cao, rong = anh.shape[:2]
    k = min(ANH_RONG / rong, ANH_CAO / cao)
    return Image(BytesIO(cv2.imencode(".jpg", anh, [cv2.IMWRITE_JPEG_QUALITY, JPEG_ANH])[1].tobytes()), rong * k, cao * k)


def _p(s: str, kieu: ParagraphStyle = CHU) -> Paragraph:
    return Paragraph(s, kieu)


def _dong(nhan: str, gia_tri: str) -> Paragraph:
    return _p(f"<b>{nhan}:</b> {gia_tri}")


def _muc(so: int, ten: str, can: float = 60) -> list[Flowable]:
    """Dau muc; con it hon `can` diem thi sang trang, de dau muc khong nam mot minh o cuoi trang."""
    return [CondPageBreak(can), _p(f"{so}. {ten}", DAU_MUC)]


def _dau_trang(nd: dict) -> Table:
    trai = [_p(_chu(nd["don_vi"].upper()), GIUA_DAM), _Gach(0.35), Spacer(1, 4), _p(f"Số: {nd['so'] or '(chưa cấp)'}", GIUA)]
    phai = [_p("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM", GIUA_DAM), _p("Độc lập - Tự do - Hạnh phúc", GIUA_DAM), _Gach(0.56)]
    return Table([[trai, phai]], colWidths=[RONG * 0.42, RONG * 0.58], style=KHONG_LE)


def _bang_vi_pham(vp: list[dict]) -> Table:
    dong = [[_p(f"<b>{t}</b>", NHO) for t in ("STT", "Thời gian", "Vi phạm", "Cách phát hiện")]]
    for i, v in enumerate(vp, 1):
        noi_dung = mo_ta_vi_pham(v) + (f"<br/>{_chu(v['mo_ta'])}" if v["mo_ta"] else "")
        dong.append([_p(str(i), NHO), _p(_thoi_gian(v), NHO), _p(noi_dung, NHO), _p(_chu(_phat_hien(v)), NHO)])
    return Table(dong, colWidths=[10 * mm, 42 * mm, 50 * mm, RONG - 102 * mm], repeatRows=1, splitInRow=1, style=[
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#777777")), ("BACKGROUND", (0, 0), (-1, 0), HexColor("#EEEEEE")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5)])


def _anh_minh_chung(vp: list[dict], nguoi: dict) -> list[Flowable]:
    """Hai anh mot hang; vi pham khong co anh thi ghi mot dong."""
    o, chu = [], []
    for i, v in enumerate(vp, 1):
        anh, ghi_chu = _anh(v["anh"]) if v["anh"] else None, _sua_nguoi(v, nguoi)
        if anh is None:
            chu.append(_p(f"Vi phạm {i}: {v['khong_anh'] or 'Không còn ảnh'}.{' ' + _chu(ghi_chu) if ghi_chu else ''}"))
        else:
            o.append([anh, Spacer(1, 2), _p(f"<b>Vi phạm {i}</b>, {_luc(v['bat_dau_luc'], v['loai'] != GHI_TAY)}", GIUA_NHO),
                      *([_p(_chu(ghi_chu), GIUA_NHO)] if ghi_chu else [])])
    kieu = [*KHONG_LE, ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    return [*(Table([[*o[i:i + 2], *[""] * (i + 1 == len(o))]], colWidths=[RONG / 2] * 2, style=kieu) for i in range(0, len(o), 2)), *chu]


def _cho_ky(nd: dict) -> Table:
    """Mot hang, moi cho ky mot o: hang cua bang khong bao gio bi chia sang hai trang."""
    ten = (("NGƯỜI VI PHẠM", nd["cong_nhan"]["ten"]), ("NGƯỜI CHỨNG KIẾN", nd["nguoi_chung_kien"]), ("NGƯỜI LẬP BIÊN BẢN", nd["nguoi_lap"]["ten"]))
    return Table([[[_p(vai, GIUA_DAM), _p("(Ký, ghi rõ họ tên)", GIUA_NHO), Spacer(1, 19 * mm), _p(_chu(t or ""), GIUA_DAM)] for vai, t in ten]],
                 colWidths=[RONG / 3] * 3, style=[*KHONG_LE, ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)])


def ve(nd: dict, dau: str | None = None) -> bytes:
    """nd: bien_ban.noi_dung_in(). dau: chu mo cheo moi trang, vd "BẢN NHÁP"."""
    nguoi, lap, vp = nd["cong_nhan"], nd["nguoi_lap"], nd["vi_pham"]
    ten = f"Biên bản {nd['so']}" if nd["so"] else "Bản nháp biên bản"
    ra = BytesIO()
    with _KHOA:
        _nap_font()
        phan = [
            _dau_trang(nd), _p("BIÊN BẢN NHẮC NHỞ VI PHẠM AN TOÀN LAO ĐỘNG", TIEU_DE),
            _dong("Thời gian lập", _luc(nd["luc"]) if nd["luc"] else "ghi khi chốt biên bản"), _dong("Địa điểm", _chu(nd["dia_diem"])),
            *_muc(1, "Thành phần"),
            _dong("Người lập biên bản", _chu(", ".join(x for x in (lap["ten"], lap["vai_tro"]) if x))),
            _dong("Người vi phạm", _chu(nguoi["ten"])), _dong("Người chứng kiến", _chu(nd["nguoi_chung_kien"] or "." * 60)),
            *_muc(2, "Người vi phạm"),
            Table([[_dong("Mã công nhân", _chu(nguoi["ma"])), _dong("Họ và tên", _chu(nguoi["ten"]))],
                   [_dong("Tổ đội", _chu(nguoi["to"] or "chưa xếp tổ")), _dong("Nhà thầu", _chu(nguoi["nha_thau"] or "không ghi"))]],
                  colWidths=[RONG * 0.42, RONG * 0.58], style=[*KHONG_LE, ("RIGHTPADDING", (0, 0), (0, -1), 8)]),
            *_muc(3, f"Các vi phạm ({len(vp)})"), _bang_vi_pham(vp),
            *_muc(4, "Ảnh minh chứng", 60 + ANH_CAO), *_anh_minh_chung(vp, nguoi),
            *_muc(5, "Lần thứ và mức xử lý"),
            _p(f"Đây là lần thứ <b>{nd['lan_thu']}</b> người lao động bị lập biên bản nhắc nhở trong {nd['cua_so_ngay']} ngày."),
            _dong("Mức xử lý", nd["muc_xu_ly"]),
            *([*_muc(6, "Nội dung nhắc nhở"), _p(_chu(nd["noi_dung"]))] if nd["noi_dung"] else []),
            *_muc(7 if nd["noi_dung"] else 6, "Ý kiến của người lao động", 75),
            *([_p(_chu(nd["y_kien"]))] if nd["y_kien"] else [_Gach(1, 17, True) for _ in range(3)]),
            KeepTogether([Spacer(1, 8), _p(KHONG_PHAI_KY_LUAT), Spacer(1, 10), _cho_ky(nd)])]
        SimpleDocTemplate(ra, pagesize=A4, leftMargin=LE_TRAI - DEM, rightMargin=LE_PHAI - DEM, topMargin=LE_TREN - DEM, bottomMargin=LE_DUOI - DEM,
                          title=ten, author=unicodedata.normalize("NFC", nd["don_vi"]), lang="vi").build(
            phan, canvasmaker=lambda *a, **kw: _Giay(*a, chan=ten, dau=dau, **kw))
    return ra.getvalue()
