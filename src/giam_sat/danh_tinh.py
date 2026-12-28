"""Gan danh tinh cho nguoi dang theo doi bang khuon mat (DE_TAI_DO_AN.md muc 6.6). Khong doc CSDL: viec so khop la ham
goi lai so_khop(vector) -> MatchResult; ma = None khi khong dat nguong / khong du khoang cach voi nguoi thu hai.

Moi khung tao toi da 1 vector (~100 ms); tim mat tren vung cat re hon nhieu (~10 ms). Khong thay mat thi giu nguyen, khong
doan theo vi tri hay quan ao. Vector chi song trong mot lan goi so_khop, khong luu lai, khong ra log.
"""
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from src.face.analyze import face_centers, head_box
from src.face.match import MatchResult, match
from src.giam_sat.nghi_ngo import NghiNgo
from src.giam_sat.theo_doi import KetQuaKhung, Nguoi

GAN, MAU_THUAN, NGHI_NGO, TRUNG, MAT_DAU = "gắn", "mâu thuẫn", "nghi ngờ", "trùng", "mất dấu"
NOI_NGANG = 0.15      # noi vung cat: mat o sat mep box van con du anh quanh mat cho YuNet
CANH_DAI_TIM_MAT = 640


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
    danh_tinh: str | None = None
    ung_vien: str | None = None  # nguoi ma cac lan quan sat tot gan day cung chi
    so_lan: int = 0
    vector_luc: float = float("-inf")


def tao_so_khop(mau: dict[str, np.ndarray], nguong: float, khoang_cach: float) -> Callable[[np.ndarray], MatchResult]:
    """so_khop tu {ma cong nhan: cac vector mau}, cung cach tinh diem voi cong (src/face/match.py)."""
    return lambda vector: match(vector, mau, nguong, khoang_cach)


class NhanTen:
    """tim_mat: FaceDetector; can_mat: FaceEmbedder (align); nhan_dang: bo nhan dang cong dang dung (embed)."""

    def __init__(self, settings: dict, tim_mat, can_mat, nhan_dang, so_khop: Callable):
        self.gs, self.ppe, self.diem_mat = settings["giam_sat"], settings["ppe"], settings["face"]["score_threshold"]
        self.tim_mat, self.can_mat, self.nhan_dang, self.so_khop = tim_mat, can_mat, nhan_dang, so_khop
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
            self._nguoi.setdefault(n.ma, _DuLieu(giay)).thay_luc = giay

        for n in self._thu_tu([n for n in kq.nguoi if n.ma not in nghi.dang_nghi], giay):
            dong = self.mat_cua(khung, n, kq)
            if dong is not None:  # vector duy nhat cua khung nay
                self._nguoi[n.ma].vector_luc = giay
                anh = self.can_mat.align(khung, dong)
                self._quan_sat(n.ma, self.so_khop(self.nhan_dang.embed([anh])), giay, doi)
                break
        return {n.ma: self._nguoi[n.ma].danh_tinh for n in kq.nguoi}, doi

    def _thu_tu(self, ds: list[Nguoi], giay: float) -> list[Nguoi]:
        """Chua co ten truoc, roi nguoi co ten den han kiem tra lai; trong moi nhom ai lay vector lau nhat thi truoc.
        Nguoi co ten qua han gap doi duoc len dau, de nguoi la (khong bao gio co ten) khong chiem het luot."""
        han, xep = self.gs["kiem_tra_lai_giay"], []
        for n in ds:
            dl = self._nguoi[n.ma]
            cho = giay - dl.vector_luc
            if dl.danh_tinh is None:
                xep.append((1, dl.vector_luc, n.ma, n))
            elif cho >= han - 1e-6:
                xep.append((0 if cho >= 2 * han - 1e-6 else 2, dl.vector_luc, n.ma, n))
        return [x[3] for x in sorted(xep, key=lambda x: x[:3])]

    def mat_cua(self, khung: np.ndarray, n: Nguoi, kq: KetQuaKhung) -> np.ndarray | None:
        """Dong YuNet (toa do khung goc) cua khuon mat CHAC CHAN thuoc nguoi n; None neu khong co hoac khong phan biet duoc."""
        dau = head_box(n.xyxy, self.ppe)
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
        if any(_trong(tam[i:i + 1], head_box(b, self.ppe))[0] for k, b in enumerate(kq.moi_nguoi) if k != n.vi_tri):
            return None  # nam ca trong vung dau nguoi ben canh
        return dong[i] if dong[i, 2] >= self.gs["min_face_px"] else None

    def _quan_sat(self, ma: int, khop: MatchResult, giay: float, doi: list) -> None:
        la_ai = khop.ma
        if la_ai is None:
            return
        dl = self._nguoi[ma]
        if dl.danh_tinh is not None and dl.danh_tinh != la_ai:
            self._bo_ten(ma, giay, MAU_THUAN, doi)
        if dl.ung_vien != la_ai:
            dl.ung_vien, dl.so_lan = la_ai, 0
        dl.so_lan += 1
        if dl.danh_tinh is not None or dl.so_lan < self.gs["so_khung_mat_toi_thieu"]:
            return
        trung = [m for m, d in self._nguoi.items() if m != ma and d.danh_tinh == la_ai]
        for m in trung:
            self._bo_ten(m, giay, TRUNG, doi)
        if any(self._nguoi[m].thay_luc == giay for m in trung):  # ca hai dang hien: khong biet ai dung, bo ca hai
            dl.ung_vien, dl.so_lan = None, 0
            doi.append(DoiDanhTinh(giay, ma, None, TRUNG))
            return
        dl.danh_tinh = la_ai
        doi.append(DoiDanhTinh(giay, ma, la_ai, GAN, khop.diem))

    def _bo_ten(self, ma: int, giay: float, ly_do: str, doi: list) -> None:
        dl = self._nguoi[ma]
        if dl.danh_tinh is not None:
            doi.append(DoiDanhTinh(giay, ma, None, ly_do))
        dl.danh_tinh, dl.ung_vien, dl.so_lan = None, None, 0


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
