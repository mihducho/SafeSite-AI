"""Mot luot o cong CHI KHUON MAT (gate.che_do = chi_khuon_mat; DE_TAI_DO_AN.md muc 6.1). KHONG chay YOLO, khong kiem
tra bao ho: kiem tra bao ho chuyen vao giam sat phong lab (DA5).

Moi khung (FaceOnlyRound.add):
  1. YuNet tren khung THU NHO theo cong_nhanh.ty_le_tim_mat (mac dinh 0,5; 1 = khung day du), khung mat va 5 diem moc
     nhan lai ve toa do khung goc (FaceDetector.detect) -> cac buoc sau (min_face_px, dem mat, can mat, chong gia mao,
     nhan dang) deu dung khung GOC va kich thuoc mat theo pixel khung goc;
  2. mat chinh = mat rong nhat co tam trong khoang x cua vung cong, rong >= face.min_face_px (chon_mat_chinh_khong_yolo);
  3. dem mat trong vung cho luat nhieu nguoi (count_faces_in_zone, giu nguyen nhu che do cu);
  4. diem chat luong cua mat chinh (face_quality); giu toi da cong_nhanh.so_khung_nhan_dang khung tot nhat;
  5. chong gia mao (MiniFASNet) tren mat chinh, neu chong_gia_mao.bat.
  Du so_khung_nhan_dang khung co mat chinh VA chong gia mao da co du chong_gia_mao.so_khung_toi_thieu khung -> xong som
  (cong_nhanh.dung_som). Toi da cong_nhanh.so_khung_toi_da khung, cong_nhanh.thoi_gian_toi_da_s giay (run_face_round).
Het luot (finish): CHI can + lay vector cho cac khung tot nhat (AuraFace ton thoi gian nhat), ket qua cung dang voi
GateRound.finish de app/services/luot.py dung lai:
  ket_qua      KHONG_KIEM_TRA, hoac NHIEU_NGUOI (ly_do "nhieu_mat") khi ti le khung >= 2 mat trong vung
               >= checkpoint.multi_person_ratio (cung luat voi che do cu)
  khuon_mat    vectors (KHONG ghi vao log / su kien / chi tiet luot), trang_thai (CO_MAT / KHONG_THAY_MAT),
               so_khung_co_mat, ty_le_khung_nhieu_mat, mo_hinh (phien ban bo nhan dang),
               chong_gia_mao = {p_that_tb, so_khung, ket_luan: that / gia_mao / chua_ket_luan / tat}
  ms_buoc      tong thoi gian tung buoc trong luot (ms): tim_mat, chong_gia_mao, can, nhan_dang, tong
Chong gia mao chua du so_khung_toi_thieu khung (vd chi 1 khung thay mat): "khong chac thi khong ghi cong" -> bo vector,
trang_thai KHONG_THAY_MAT (man hinh: moi nhin thang camera, kiem tra lai), ly do ghi trong chong_gia_mao.ket_luan.
Quyet dinh GIA_MAO (p_that_tb < chong_gia_mao.nguong_that) lam o backend (luot.py); ket_luan o day de hien anh / bao cao.
"""
import time

import cv2
import numpy as np

from src.checkpoint.camera import CameraError
from src.checkpoint.evaluate import NHIEU_NGUOI
from src.face.analyze import (CO_MAT, KHONG_THAY_MAT, chon_mat_chinh_khong_yolo, count_faces_in_zone, face_quality,
                              zone_x_range)
from src.face.face_detector import canh_dai_theo_ty_le
from src.utils.visualize import draw_faces, draw_header
from src.zone.zone import zone_to_pixels

KHONG_KIEM_TRA = "KHONG_KIEM_TRA"   # ppe_checks.result moi: cong khong kiem tra bao ho
CHI_KHUON_MAT, KHUON_MAT_BAO_HO = "chi_khuon_mat", "khuon_mat_bao_ho"   # gate.che_do
THAT, GIA_MAO, CHUA_KET_LUAN, TAT = "that", "gia_mao", "chua_ket_luan", "tat"   # chong_gia_mao.ket_luan


def _tb(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def ket_luan_chong_gia_mao(p_that: list[float], bat: bool, nguong_that: float, so_khung_toi_thieu: int) -> dict:
    """{p_that_tb, so_khung, ket_luan} tu diem 'that' cua cac khung."""
    if not bat:
        return {"p_that_tb": None, "so_khung": 0, "ket_luan": TAT}
    tb = round(float(np.mean(p_that)), 4) if p_that else None
    if len(p_that) < so_khung_toi_thieu:
        return {"p_that_tb": tb, "so_khung": len(p_that), "ket_luan": CHUA_KET_LUAN}
    return {"p_that_tb": tb, "so_khung": len(p_that), "ket_luan": THAT if tb >= nguong_that else GIA_MAO}


class FaceOnlyRound:
    """face_detector: YuNet (detect); aligner: FaceEmbedder (align = alignCrop); recognizer: src/face/recognizers;
    anti_spoof: AntiSpoof hoac None (chong_gia_mao.bat = false thi bo qua du co truyen vao)."""

    def __init__(self, zone, settings: dict, face_detector, aligner, recognizer, anti_spoof=None, record: bool = False):
        self.zone, self.settings = zone, settings
        self.face_cfg, self.cn, self.cgm = settings["face"], settings["cong_nhanh"], settings["chong_gia_mao"]
        self.fd, self.aligner, self.rec = face_detector, aligner, recognizer
        self.anti_spoof = anti_spoof if self.cgm["bat"] else None
        self.ty_le_tim_mat = float(self.cn.get("ty_le_tim_mat", 1.0))
        self.record = record
        self.frames = self.frames_multi = self.frames_with_face = 0
        self.tot: list[tuple[float, int, np.ndarray, np.ndarray]] = []  # (chat luong, thu tu, khung, dong mat) tot nhat
        self.p_that: list[float] = []
        self.face_widths: list[float] = []
        self.ms = {"tim_mat": [], "chong_gia_mao": []}
        self.ms_can = self.ms_nhan_dang = 0.0
        self._snap: tuple[float, np.ndarray, np.ndarray, int | None] | None = None  # (chat luong, khung, mat, chinh)
        self.chi_tiet: list[dict] = []
        self.last: tuple[np.ndarray, np.ndarray, int | None] | None = None  # (nguoi = rong, mat, mat chinh) cho luong hinh

    # --- moi khung ---
    def add(self, frame: np.ndarray):
        t0 = time.perf_counter()
        faces = self.fd.detect(frame, long_side=canh_dai_theo_ty_le(frame.shape, self.ty_le_tim_mat))
        self.ms["tim_mat"].append((time.perf_counter() - t0) * 1000)
        h, w = frame.shape[:2]
        zone_px = None if self.zone is None else zone_to_pixels(self.zone, w, h)
        fc = self.face_cfg
        n_zone = count_faces_in_zone(faces.rows, zone_px, w, fc["multi_min_px"], fc["multi_min_ratio"])
        idx = chon_mat_chinh_khong_yolo(faces.rows, zone_x_range(zone_px, w), fc["min_face_px"])
        self.frames += 1
        self.frames_multi += n_zone >= 2
        p = None
        if idx is not None:
            row = faces.rows[idx]
            q = face_quality(row[14], row[2], fc["quality_full_width_px"])
            self.frames_with_face += 1
            self.face_widths.append(float(row[2]))
            self.tot = sorted(self.tot + [(q, self.frames, frame, row)], key=lambda x: (-x[0], x[1]))[
                :self.cn["so_khung_nhan_dang"]]
            if self.anti_spoof is not None:
                t1 = time.perf_counter()
                p = self.anti_spoof.p_that(frame, row)
                self.ms["chong_gia_mao"].append((time.perf_counter() - t1) * 1000)
                if p is not None:
                    self.p_that.append(p)
            if self._snap is None or self._snap[3] is None or q > self._snap[0]:
                self._snap = (q, frame, faces.rows, idx)
        elif self._snap is None:
            self._snap = (0.0, frame, faces.rows, None)
        self.last = (np.zeros((0, 4), np.float32), faces.rows, idx)
        if self.record:
            self.chi_tiet.append({"so_mat": len(faces), "so_mat_trong_vung": n_zone, "mat_chinh": idx is not None,
                                  "p_that": None if p is None else round(p, 4)})
        return faces, idx

    @property
    def du_khung(self) -> bool:
        """Du khung tot de nhan dang va chong gia mao da ket luan duoc."""
        return self.frames_with_face >= self.cn["so_khung_nhan_dang"] and (
            self.anti_spoof is None or len(self.p_that) >= self.cgm["so_khung_toi_thieu"])

    @property
    def xong(self) -> bool:
        return (self.cn["dung_som"] and self.du_khung) or self.frames >= self.cn["so_khung_toi_da"]

    # --- het luot ---
    def finish(self, t0: float) -> dict:
        cgm = ket_luan_chong_gia_mao(self.p_that, self.anti_spoof is not None, self.cgm["nguong_that"],
                                     self.cgm["so_khung_toi_thieu"])
        vectors = np.zeros((0, self.rec.dim), np.float32)
        if self.tot and cgm["ket_luan"] != CHUA_KET_LUAN:
            t1 = time.perf_counter()
            can = [self.aligner.align(frame, row) for _, _, frame, row in self.tot]
            t2 = time.perf_counter()
            vectors = self.rec.embed(can)
            t3 = time.perf_counter()
            self.ms_can, self.ms_nhan_dang = (t2 - t1) * 1000, (t3 - t2) * 1000
        multi = self.frames > 0 and self.frames_multi / self.frames >= self.settings["checkpoint"]["multi_person_ratio"]
        tong = round((time.perf_counter() - t0) * 1000, 1)
        out = {
            "ket_qua": NHIEU_NGUOI if multi else KHONG_KIEM_TRA,
            "ly_do": "nhieu_mat" if multi else None,
            "thieu": [],
            "ty_le_co_mat": {},
            "so_khung": self.frames,
            "khuon_mat": {
                "vectors": list(vectors),
                "chat_luong": [round(float(q), 3) for q, *_ in self.tot] if len(vectors) else [],
                "trang_thai": CO_MAT if len(vectors) else KHONG_THAY_MAT,
                "so_khung_co_mat": self.frames_with_face,
                "so_khung_nhieu_mat": self.frames_multi,
                "ty_le_khung_nhieu_mat": round(self.frames_multi / self.frames, 3) if self.frames else 0.0,
                "rong_mat_px": round(float(np.median(self.face_widths))) if self.face_widths else None,
                "mo_hinh": self.rec.phien_ban,
                "chong_gia_mao": cgm,
            },
            "thoi_gian_ms": tong,
            "ms_buoc": {"tim_mat": round(sum(self.ms["tim_mat"]), 1), "chong_gia_mao": round(sum(self.ms["chong_gia_mao"]), 1),
                        "can": round(self.ms_can, 1), "nhan_dang": round(self.ms_nhan_dang, 1), "tong": tong},
            "ms_tb": {"yunet": _tb(self.ms["tim_mat"]), "chong_gia_mao": _tb(self.ms["chong_gia_mao"]),
                      "nhan_dang_moi_mat": round(self.ms_nhan_dang / len(vectors), 1) if len(vectors) else None},
        }
        out["anh_jpeg"] = self._anh(out)
        if self.record:
            out["chi_tiet_mat"] = self.chi_tiet
        return out

    def _anh(self, out: dict) -> bytes | None:
        """Anh minh chung: khung co mat chinh chat luong cao nhat (khong co thi khung dau), ve khung mat + dong ket qua."""
        if self._snap is None:
            return None
        _, frame, rows, idx = self._snap
        img = frame.copy()
        draw_faces(img, rows, idx)
        km = out["khuon_mat"]
        cgm = km["chong_gia_mao"]
        line2 = f"mat: {km['so_khung_co_mat']}/{out['so_khung']} khung, nhieu mat {km['ty_le_khung_nhieu_mat']:.0%}"
        if cgm["ket_luan"] != TAT:
            line2 += f", that {cgm['p_that_tb'] if cgm['p_that_tb'] is not None else '-'} ({cgm['ket_luan']})"
        draw_header(img, [out["ket_qua"] + (f" ({out['ly_do']})" if out.get("ly_do") else ""), line2])
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, int(self.settings["checkpoint"]["snapshot_jpeg_quality"])])
        return buf.tobytes() if ok else None


def run_face_round(reader, rnd: FaceOnlyRound, timeout: float) -> dict:
    """1 luot tren camera: xu ly tung khung MOI NHAT ngay khi lay duoc, den khi rnd.xong hoac het timeout.
    Chi xet khung moi hon luc goi. Khong nhan duoc khung nao -> CameraError."""
    t0 = time.perf_counter()
    deadline = t0 + timeout
    last_id = reader.latest_id
    while not rnd.xong and (remaining := deadline - time.perf_counter()) > 0:
        got = reader.wait_new(last_id, remaining)
        if got is None:
            break
        last_id, frame = got
        rnd.add(frame)
    if rnd.frames == 0:
        raise CameraError(f"Khong nhan duoc khung hinh nao trong {timeout} giay")
    return rnd.finish(t0)


def evaluate_face_round(frames: list[np.ndarray], zone, settings: dict, face_detector, aligner, recognizer,
                        anti_spoof=None, record: bool = False) -> dict:
    """1 luot tren danh sach khung co san (test, danh gia tren video): dung som nhu tren camera."""
    t0 = time.perf_counter()
    rnd = FaceOnlyRound(zone, settings, face_detector, aligner, recognizer, anti_spoof, record)
    for frame in frames:
        if rnd.xong:
            break
        rnd.add(frame)
    return rnd.finish(t0)
