"""Doc chu trong PDF do reportlab ve, de test kiem tra noi dung bien ban (khong phai file test, khong phai bo doc PDF chung).

Moi font nhung trong PDF co bang ToUnicode (ma trong tep -> chu). Ghep bang do voi cac lenh Tf (chon font), Tj (in chu), T* va ET (het dong) cua
tung trang.
"""
import re
import zlib


def _doi_tuong(pdf: bytes) -> dict[int, bytes]:
    return {int(so): than for so, than in re.findall(rb"(?:^|[\r\n])(\d+) 0 obj\r?\n(.*?)endobj", pdf, re.S)}


def _luong(than: bytes) -> bytes:
    return zlib.decompressobj().decompress(than[re.search(rb"stream\r?\n", than).end():])  # bo qua phan "endstream" o sau du lieu nen


def _tro_toi(vat: dict[int, bytes], than: bytes, khoa: bytes) -> bytes:
    """Luong cua doi tuong ma `khoa` trong `than` tro toi."""
    return _luong(vat[int(re.search(rb"/%s (\d+) 0 R" % khoa, than)[1])])


def _bang_chu(cmap: bytes) -> dict[int, str]:
    def chu(ma_hex: bytes) -> str:
        return bytes.fromhex(ma_hex.decode()).decode("utf-16-be")
    ra = {}
    for khoi in re.findall(rb"beginbfrange(.*?)endbfrange", cmap, re.S):
        for dau, cac_chu in re.findall(rb"<(\w+)>\s*<\w+>\s*\[(.*?)\]", khoi, re.S):
            ra |= {int(dau, 16) + i: chu(x) for i, x in enumerate(re.findall(rb"<(\w+)>", cac_chu))}
    for khoi in re.findall(rb"beginbfchar(.*?)endbfchar", cmap, re.S):
        ra |= {int(ma, 16): chu(x) for ma, x in re.findall(rb"<(\w+)>\s*<(\w+)>", khoi)}
    return ra


def _bo_thoat(s: bytes) -> bytes:
    dac_biet = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}
    return re.sub(rb"\\([0-7]{1,3}|.)", lambda m: bytes([int(m[1], 8)]) if m[1][:1].isdigit() else dac_biet.get(m[1], m[1]), s, flags=re.S)


def cac_dong(pdf: bytes) -> list[list[str]]:
    """Moi trang: cac dong chu theo thu tu in."""
    vat = _doi_tuong(pdf)
    font = {ten: _bang_chu(_tro_toi(vat, vat[int(so)], b"ToUnicode")) for than in vat.values() for ten, so in re.findall(rb"/(F\d+\+\d+) (\d+) 0 R", than)}
    ra = []
    for than in vat.values():
        if not re.search(rb"/Type /Page\b(?!s)", than):
            continue
        dong, bang = [""], {}
        for ten, in_ra, het_dong in re.findall(rb"/(F\d+(?:\+\d+)?) [\d.]+ Tf|\(((?:\\.|[^\\()])*)\) Tj|(T\*|\bET\b)", _tro_toi(vat, than, b"Contents"), re.S):
            if ten:
                bang = font.get(ten, {})
            elif het_dong:
                dong.append("")
            else:
                dong[-1] += "".join(bang.get(c, "?") for c in _bo_thoat(in_ra))
        ra.append([d for d in dong if d])
    return ra


def cac_trang(pdf: bytes) -> list[str]:
    """Chu cua tung trang, moi khoang trang gop thanh mot dau cach."""
    return [" ".join(" ".join(dong).split()) for dong in cac_dong(pdf)]
