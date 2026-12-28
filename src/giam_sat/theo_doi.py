"""Phat hien va theo doi nguoi trong phong lab: moi khung chay YOLO dung MOT lan (nguoi, mu, ao), roi chi dua box nguoi
vao ByteTrack cua Ultralytics de giu ma nguoi qua cac khung.

Moi nguoi thay duoc deu vao bo theo doi, KE CA nguoi ngoai vung; loc vung va gioi han so nguoi lam SAU do. Nho vay ma khong
nhay khi mot nguoi dung sat mep vung, va mu cua nguoi ngoai vung khong bi gan nham cho nguoi ben trong.
"""
from dataclasses import dataclass, field

import numpy as np

from src.detection.detect import find_class_ids
from src.utils.postprocess import suppress_contained
from src.zone.zone import person_feet_point, point_in_zone, zone_to_pixels


@dataclass
class Nguoi:
    ma: int           # ma cua bo theo doi; KHONG phai danh tinh
    vi_tri: int       # chi so trong KetQuaKhung.moi_nguoi
    xyxy: np.ndarray  # box YOLO cua khung nay (khong phai box du doan cua bo theo doi)


@dataclass
class KetQuaKhung:
    co_khung: tuple[int, int]                    # (cao, rong)
    nguoi: list[Nguoi] = field(default_factory=list)  # nguoi duoc xet: da co ma, trong vung, khong qua so_nguoi_toi_da
    moi_nguoi: np.ndarray = field(default_factory=lambda: np.zeros((0, 4), np.float32))  # ca nguoi ngoai vung, chua co ma
    do_xyxy: np.ndarray = field(default_factory=lambda: np.zeros((0, 4), np.float32))    # box mu, ao
    do_cls: np.ndarray = field(default_factory=lambda: np.zeros(0, int))
    so_trong_vung: int = 0                       # truoc khi gioi han
    dong_nguoi: bool = False
    theo_doi: list[Nguoi] = field(default_factory=list)  # moi nguoi co ma, KE CA ngoai vung va qua so_nguoi_toi_da


def tao_bo_theo_doi(ten_tep: str):
    """BYTETracker voi tham so trong tep cau hinh cua Ultralytics (giam_sat.tracker)."""
    from ultralytics.trackers.byte_tracker import BYTETracker
    from ultralytics.utils import YAML, IterableSimpleNamespace
    from ultralytics.utils.checks import check_yaml
    args = IterableSimpleNamespace(**YAML.load(check_yaml(ten_tep)))
    if args.tracker_type != "bytetrack":
        raise ValueError(f"giam_sat.tracker = {ten_tep}: giám sát phòng lab hiện chỉ hỗ trợ bytetrack.yaml")
    return BYTETracker(args)


class TheoDoi:
    def __init__(self, settings: dict, detector=None):
        gs, self.ppe = settings["giam_sat"], settings["ppe"]
        self.vung = gs["vung"]
        if self.vung is not None:
            zone_to_pixels(self.vung, 1, 1)  # sai toa do thi bao loi ngay, truoc khi nap mo hinh
        self.so_nguoi_toi_da, self.conf = gs["so_nguoi_toi_da"], gs["conf"]
        self.bo_theo_doi = tao_bo_theo_doi(gs["tracker"])
        if detector is None:
            from src.checkpoint.detector import tao_detector_giam_sat
            detector = tao_detector_giam_sat(settings)
        self.detector = detector
        ten_nguoi = settings["model"]["person_class"]
        self.lop_nguoi = find_class_ids(detector.names, [ten_nguoi])[ten_nguoi]

    def __call__(self, khung: np.ndarray) -> KetQuaKhung:
        from ultralytics.engine.results import Boxes
        d = self.detector(khung)  # lan chay YOLO duy nhat cua khung
        cao, rong = khung.shape[:2]
        la_nguoi = d.cls == self.lop_nguoi
        xyxy, conf = self._bo_box_trung(d.xyxy[la_nguoi].reshape(-1, 4), d.conf[la_nguoi])

        bang = np.column_stack([xyxy, conf, np.zeros(len(xyxy))]).astype(np.float32).reshape(-1, 6)
        # cot 4: ma nguoi; cot 7: thu tu box dau vao da khop voi ma do o khung nay
        ra = np.asarray(self.bo_theo_doi.update(Boxes(bang, (cao, rong)), None)).reshape(-1, 8)
        ma_cua_box = {int(r[7]): int(r[4]) for r in ra}

        # box diem thap (khi conf_theo_lop ha nguong Person) chi dang tin khi khop voi nguoi dang theo doi
        giu = [i for i in range(len(xyxy)) if conf[i] >= self.conf or i in ma_cua_box]
        moi_nguoi = xyxy[giu]
        nguoi = tat_ca = [Nguoi(ma_cua_box[i], k, xyxy[i]) for k, i in enumerate(giu) if i in ma_cua_box]
        if self.vung is not None:
            da_giac = zone_to_pixels(self.vung, rong, cao)
            nguoi = [n for n in nguoi if point_in_zone(person_feet_point(n.xyxy), da_giac)]
        so_trong_vung = len(nguoi)
        if so_trong_vung > self.so_nguoi_toi_da:
            nguoi = sorted(nguoi, key=lambda n: -_dien_tich(n.xyxy))[:self.so_nguoi_toi_da]
        return KetQuaKhung((cao, rong), nguoi, moi_nguoi, d.xyxy[~la_nguoi].reshape(-1, 4), d.cls[~la_nguoi],
                           so_trong_vung, so_trong_vung > self.so_nguoi_toi_da, tat_ca)

    def _bo_box_trung(self, xyxy: np.ndarray, conf: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """suppress_contained tren cac box dat nguong chung; box diem thap khong duoc loai box diem cao."""
        kw = {"contain_thresh": self.ppe["contain_thresh"], "group_max_x_overlap": self.ppe["group_max_x_overlap"]}
        ro = conf >= self.conf
        cao, thap = np.flatnonzero(ro), np.flatnonzero(~ro)
        cao = cao[suppress_contained(xyxy[cao], **kw)]
        if len(thap):
            chung = np.concatenate([cao, thap])
            thap = thap[suppress_contained(xyxy[chung], **kw)[len(cao):]]
        chon = np.concatenate([cao, thap])
        return xyxy[chon], conf[chon]


def _dien_tich(b) -> float:
    return float((b[2] - b[0]) * (b[3] - b[1]))
