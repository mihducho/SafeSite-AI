"""Doan nghi ngo: luc bo theo doi co the doi ma giua hai nguoi (docs/VIEC_TREO.md muc 19).

Hai nguoi lai gan nhau thi YOLO co khi chi con ve MOT box, roi khi tach ra ByteTrack gan ma nguoc lai. Khong the biet ma
co bi doi hay khong, nen moi ma lien quan phai quen het: bo danh tinh, dua mu / ao ve CHUA_RO.
  Bat dau: hai box IoU >= iou_nghi_ngo; hoac mot ma bien mat khi box cuoi cua no nam sat / chong len box nguoi khac.
  Ket thuc: ca hai cung hien va IoU < iou_nghi_ngo / 2 lien tuc tach_ro_giay; hoac nguoi bien mat khong tro lai sau
  cho_nguoi_lai_giay (da di khoi khung).
"""
from dataclasses import dataclass

from src.giam_sat.theo_doi import KetQuaKhung


@dataclass
class _Cap:
    tach_tu: float | None = None  # hai nguoi bat dau tach nhau luc nao
    mat_tu: float | None = None   # mot trong hai ma bien mat luc nao


@dataclass(frozen=True)
class NghiNgo:
    dang_nghi: frozenset  # ma dang trong doan nghi ngo
    xoa: frozenset        # ma phai bat dau lai tu "chua ro" o khung nay (dau / cuoi doan, ma moi, ma mat lau roi hien lai)


def iou(a, b) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    giao = float(w * h)
    return giao / (float((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1])) - giao)


def sat_nhau(a, b, ty_le: float) -> bool:
    """Chong nhau, hoac khe ho (ngang va doc) khong qua ty_le x be ngang box hep hon."""
    ho = ty_le * min(a[2] - a[0], b[2] - b[0])
    return max(a[0], b[0]) - min(a[2], b[2]) <= ho and max(a[1], b[1]) - min(a[3], b[3]) <= ho


class TheoDoiNghiNgo:
    def __init__(self, settings: dict):
        self.gs = settings["giam_sat"]
        self._cap: dict[frozenset, _Cap] = {}
        self._cuoi: dict[int, tuple[float, object]] = {}  # ma -> (lan cuoi thay, box luc do)
        self._truoc: set[int] = set()                     # ma co mat o khung truoc

    def cap_nhat(self, kq: KetQuaKhung, giay: float) -> NghiNgo:
        gs = self.gs
        nay = {n.ma: n.xyxy for n in kq.theo_doi}
        moi = {m for m in nay if m not in self._cuoi or giay - self._cuoi[m][0] > gs["mat_dau_giay"]}
        gan = lambda a, b: sat_nhau(a, b, gs["ty_le_sat_nhau"])  # noqa: E731
        xoa = set(moi)

        ds = sorted(nay)
        mo = [frozenset((a, b)) for i, a in enumerate(ds) for b in ds[i + 1:] if iou(nay[a], nay[b]) >= gs["iou_nghi_ngo"]]
        for m in self._truoc - nay.keys():
            box = self._cuoi[m][1]
            # bo qua ma vua hien (o in moi): no chua co gi de mat, va thuong la chinh nguoi do bi doi ma
            mo += [frozenset((m, o)) for o in ds if o not in moi and (gan(box, nay[o]) or o in self._truoc and gan(box, self._cuoi[o][1]))]
        # nguoi bien mat hien lai duoi MA MOI canh nguoi con lai: doan nghi ngo chuyen sang cap (nguoi con lai, ma moi)
        for cap in [c for c in self._cap if len(c & nay.keys()) == 1]:
            con = next(iter(cap & nay.keys()))
            thay = [m for m in moi if m not in cap and gan(nay[m], nay[con])]
            if thay:
                del self._cap[cap]
                mo += [frozenset((con, m)) for m in thay]
        for cap in mo:
            if cap not in self._cap:
                self._cap[cap] = _Cap()
                xoa |= cap

        for cap, d in list(self._cap.items()):
            con = cap & nay.keys()
            if len(con) == 2:
                d.mat_tu = None
                if iou(*(nay[m] for m in cap)) >= gs["iou_nghi_ngo"] / 2:
                    d.tach_tu = None
                    continue
                d.tach_tu = giay if d.tach_tu is None else d.tach_tu
                xong = giay - d.tach_tu >= gs["tach_ro_giay"] - 1e-6
            else:
                d.tach_tu = None
                d.mat_tu = giay if d.mat_tu is None else d.mat_tu
                xong = giay - d.mat_tu > (gs["cho_nguoi_lai_giay"] if con else gs["mat_dau_giay"])
            if xong:
                del self._cap[cap]
                xoa |= cap

        self._truoc = set(nay)
        self._cuoi.update({m: (giay, b) for m, b in nay.items()})
        self._cuoi = {m: v for m, v in self._cuoi.items() if giay - v[0] <= gs["xoa_ma_sau_giay"]}
        return NghiNgo(frozenset().union(*self._cap), frozenset(xoa))
