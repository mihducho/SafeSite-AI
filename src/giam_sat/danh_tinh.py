"""Gan danh tinh cho nguoi dang theo doi bang khuon mat (DE_TAI_DO_AN.md muc 6.6). Khong doc CSDL: viec so khop la ham
goi lai so_khop(vector) -> MatchResult; ma = None khi khong dat nguong / khong du khoang cach voi nguoi thu hai.

Moi khung tao toi da 1 vector (~100 ms); tim mat tren vung cat re hon nhieu (~10 ms). Khong thay mat thi giu nguyen, khong
doan theo vi tri hay quan ao. Vector chi song trong mot lan goi so_khop, khong luu lai, khong ra log.

Gan ten: so_khung_mat_toi_thieu lan khop cung mot cong nhan trong so_khung_mat_xet lan so khop co diem gan nhat cua ma do. Lan khong khop
ai cung chiem mot cho: nguoi la dung lau thinh thoang bi khop nham, cong don khong gioi han thi truoc sau cung bi gan ten.

Nguoi la: chua co ten, thay mat RO nhieu lan trong thoi gian du dai ma hau nhu khong lan nao dat match_threshold. Chi nho
(giay, co dat nguong khong) cua tung lan. So khop khong co diem (chua co mau, khong doc duoc mau) la khong biet, khong tinh.
"""
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from src.face.analyze import face_centers
from src.face.match import MatchResult, match
from src.face.recognizers.factory import nguong_nhan_dang
from src.giam_sat.nghi_ngo import NghiNgo
from src.giam_sat.theo_doi import KetQuaKhung, Nguoi
from src.giam_sat.vung_dau import vung_dau

GAN, MAU_THUAN, NGHI_NGO, TRUNG, MAT_DAU = "gắn", "mâu thuẫn", "nghi ngờ", "trùng", "mất dấu"
NOI_NGANG = 0.15      # noi vung cat: mat o sat mep box van con du anh quanh mat cho YuNet
CANH_DAI_TIM_MAT = 640
SAI_SO = 1e-6         # sai so lam tron (giay, diem mat, ty le)


@dataclass(frozen=True)
class DoiDanhTinh:
    giay: float
    ma: int
    danh_tinh: str | None  # ma cong nhan; None = chua ro
    ly_do: str
    diem: float | None = None  # luc gan: diem cua lan quan sat cuoi


@dataclass
class _DuLieu:
    thay_luc: float
    gan_day: deque  # cac lan so khop gan nhat: ma cong nhan khop duoc, None = khong khop ai
    danh_tinh: str | None = None
    vector_luc: float = float("-inf")
    mat_ro: deque = field(default_factory=deque)  # (giay, co dat nguong khong) cua cac lan thay mat ro khi chua co ten
    la_tu: float | None = None   # dang duoc ket luan la nguoi la; gia tri: lan thay mat ro dau tien


def tao_so_khop(mau: dict[str, np.ndarray], nguong: float, khoang_cach: float) -> Callable[[np.ndarray], MatchResult]:
    """so_khop tu {ma cong nhan: cac vector mau}, cung cach tinh diem voi cong (src/face/match.py)."""
    return lambda vector: match(vector, mau, nguong, khoang_cach)


class NhanTen:
    """tim_mat: FaceDetector; can_mat: FaceEmbedder (align); nhan_dang: bo nhan dang cong dang dung (embed)."""

    def __init__(self, settings: dict, tim_mat, can_mat, nhan_dang, so_khop: Callable):
        self.gs, self.ppe, self.diem_mat = settings["giam_sat"], settings["ppe"], settings["face"]["score_threshold"]
        self.tim_mat, self.can_mat, self.nhan_dang, self.so_khop = tim_mat, can_mat, nhan_dang, so_khop
        self.nguong = nguong_nhan_dang(settings["face"])[0]
        self.nguoi_la: dict[int, float] = {}  # cua khung vua xet: {ma duoc ket luan la nguoi la: lan thay mat ro dau tien}
        self._nguoi: dict[int, _DuLieu] = {}

    def cap_nhat(self, khung: np.ndarray, kq: KetQuaKhung, giay: float,
                 nghi: NghiNgo) -> tuple[dict[int, str | None], list[DoiDanhTinh]]:
        doi: list[DoiDanhTinh] = []
        for ma, dl in list(self._nguoi.items()):
            if giay - dl.thay_luc > self.gs["mat_dau_giay"]:
                self._bo_ten(ma, giay, MAT_DAU, doi)
                del self._nguoi[ma]
            elif ma in nghi.xoa or ma in nghi.dang_nghi:
                self._bo_ten(ma, giay, NGHI_NGO, doi)
        for n in kq.nguoi:
            self._nguoi.setdefault(n.ma, _DuLieu(giay, deque(maxlen=self.gs["so_khung_mat_xet"]))).thay_luc = giay

        for n in self._thu_tu([n for n in kq.nguoi if n.ma not in nghi.dang_nghi], giay):
            dong = self.mat_cua(khung, n, kq)
            if dong is not None:  # vector duy nhat cua khung nay
                self._nguoi[n.ma].vector_luc = giay
                anh = self.can_mat.align(khung, dong)
                khop = self.so_khop(self.nhan_dang.embed([anh]))
                self._xet_nguoi_la(n.ma, dong, khop, giay)
                self._quan_sat(n.ma, khop, giay, doi)
                break
        self.nguoi_la = {n.ma: self._nguoi[n.ma].la_tu for n in kq.nguoi if self._nguoi[n.ma].la_tu is not None}
        return {n.ma: self._nguoi[n.ma].danh_tinh for n in kq.nguoi}, doi

    def _thu_tu(self, ds: list[Nguoi], giay: float) -> list[Nguoi]:
        """Chua co ten truoc, roi nguoi co ten den han kiem tra lai; trong moi nhom ai lay vector lau nhat thi truoc.
        Nguoi co ten qua han gap doi duoc len dau, de nguoi chua co ten khong chiem het luot. Nguoi la da ket luan: nhu nguoi co ten."""
        han, xep = self.gs["kiem_tra_lai_giay"], []
        for n in ds:
            dl = self._nguoi[n.ma]
            cho = giay - dl.vector_luc
            if dl.danh_tinh is None and dl.la_tu is None:
                xep.append((1, dl.vector_luc, n.ma, n))
            elif cho >= han - 1e-6:
                xep.append((0 if cho >= 2 * han - 1e-6 else 2, dl.vector_luc, n.ma, n))
        return [x[3] for x in sorted(xep, key=lambda x: x[:3])]

    def mat_cua(self, khung: np.ndarray, n: Nguoi, kq: KetQuaKhung) -> np.ndarray | None:
        """Dong YuNet (toa do khung goc) cua khuon mat CHAC CHAN thuoc nguoi n; None neu khong co hoac khong phan biet duoc."""
        dau = self._vung_dau(n.xyxy)
        noi = NOI_NGANG * (dau[2] - dau[0])
        cao, rong = khung.shape[:2]
        x1, y1 = max(0, int(dau[0] - noi)), max(0, int(dau[1] - noi))
        x2, y2 = min(rong, int(dau[2] + noi)), min(cao, int(dau[3] + noi))
        if x2 - x1 < self.gs["min_face_px"] or y2 - y1 < self.gs["min_face_px"]:
            return None
        dong = np.array(self.tim_mat.detect(khung[y1:y2, x1:x2], CANH_DAI_TIM_MAT).rows, np.float32).reshape(-1, 15)
        dong = dong[dong[:, 14] >= self.diem_mat]
        dong[:, [0, 4, 6, 8, 10, 12]] += x1
        dong[:, [1, 5, 7, 9, 11, 13]] += y1
        tam = face_centers(dong)
        cua_minh = np.flatnonzero(_trong(tam, dau))
        if len(cua_minh) != 1:
            return None
        i = cua_minh[0]
        if any(_trong(tam[i:i + 1], self._vung_dau(b))[0] for k, b in enumerate(kq.moi_nguoi) if k != n.vi_tri):
            return None  # nam ca trong vung dau nguoi ben canh
        return dong[i] if dong[i, 2] >= self.gs["min_face_px"] else None

    def _vung_dau(self, box) -> np.ndarray:
        return vung_dau(box, self.ppe, self.gs["vung_dau_theo_rong"])

    def _mat_ro(self, dong: np.ndarray) -> bool:
        mat = float(np.hypot(dong[4] - dong[6], dong[5] - dong[7]))
        lech = abs(float(dong[8]) - float(dong[4] + dong[6]) / 2)
        return (float(dong[14]) >= self.gs["nguoi_la_diem_mat"] - SAI_SO and mat > 0
                and lech <= self.gs["nguoi_la_lech_mui"] * mat + SAI_SO)

    def _xet_nguoi_la(self, ma: int, dong: np.ndarray, khop: MatchResult, giay: float) -> None:
        """Da ket luan thi giu, ke ca khi kiem tra lai thua hon va cua so khong con du so lan; chi _quen_nguoi_la bo ket luan."""
        gs, dl = self.gs, self._nguoi[ma]
        if not gs["bat_nguoi_la"] or dl.danh_tinh is not None or dl.la_tu is not None or khop.diem is None or not self._mat_ro(dong):
            return
        ds = dl.mat_ro
        ds.append((giay, khop.diem >= self.nguong))
        while ds[0][0] < giay - gs["nguoi_la_cua_so_giay"] - SAI_SO:
            ds.popleft()
        if (len(ds) >= gs["nguoi_la_so_lan"] and giay - ds[0][0] >= gs["nguoi_la_toi_thieu_giay"] - SAI_SO
                and sum(dat for _, dat in ds) <= gs["nguoi_la_ty_le_dat_toi_da"] * len(ds) + SAI_SO):
            dl.la_tu = ds[0][0]

    def _quan_sat(self, ma: int, khop: MatchResult, giay: float, doi: list) -> None:
        if khop.diem is None:
            return
        la_ai, dl = khop.ma, self._nguoi[ma]
        if la_ai is None:
            dl.gan_day.append(None)
            return
        if dl.danh_tinh is not None and dl.danh_tinh != la_ai:
            self._bo_ten(ma, giay, MAU_THUAN, doi)
        if any(x not in (None, la_ai) for x in dl.gan_day):  # truoc do khop nguoi khac: dem lai cho nguoi moi
            dl.gan_day.clear()
        dl.gan_day.append(la_ai)
        if dl.danh_tinh is not None or dl.gan_day.count(la_ai) < self.gs["so_khung_mat_toi_thieu"]:
            return
        trung = [m for m, d in self._nguoi.items() if m != ma and d.danh_tinh == la_ai]
        for m in trung:
            self._bo_ten(m, giay, TRUNG, doi)
        if any(self._nguoi[m].thay_luc == giay for m in trung):  # ca hai dang hien: khong biet ai dung, bo ca hai
            dl.gan_day.clear()
            self._quen_nguoi_la(dl)
            doi.append(DoiDanhTinh(giay, ma, None, TRUNG))
            return
        dl.danh_tinh = la_ai
        self._quen_nguoi_la(dl)
        doi.append(DoiDanhTinh(giay, ma, la_ai, GAN, khop.diem))

    def _bo_ten(self, ma: int, giay: float, ly_do: str, doi: list) -> None:
        dl = self._nguoi[ma]
        if dl.danh_tinh is not None:
            doi.append(DoiDanhTinh(giay, ma, None, ly_do))
        dl.danh_tinh = None
        dl.gan_day.clear()
        self._quen_nguoi_la(dl)

    @staticmethod
    def _quen_nguoi_la(dl: _DuLieu) -> None:
        dl.mat_ro.clear()
        dl.la_tu = None


def _trong(tam: np.ndarray, o) -> np.ndarray:
    return (tam[:, 0] >= o[0]) & (tam[:, 0] <= o[2]) & (tam[:, 1] >= o[1]) & (tam[:, 1] <= o[3])


def tao_nhan_ten(settings: dict, so_khop: Callable) -> NhanTen:
    """Nap YuNet va bo nhan dang cong (face.recognizer). Goi SAU khi nap YOLO (Ultralytics dat lai so luong OpenCV)."""
    from src.face.face_detector import face_detector_from_settings
    from src.face.face_embedder import face_embedder_from_settings
    from src.face.recognizers.factory import tao_bo_nhan_dang_cong
    can_mat = face_embedder_from_settings(settings["face"])
    return NhanTen(settings, face_detector_from_settings(settings["face"]), can_mat,
                   tao_bo_nhan_dang_cong(settings["face"], can_mat), so_khop)
