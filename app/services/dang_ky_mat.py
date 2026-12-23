"""Dang ky khuon mat cong nhan (DE_TAI.md muc 7 "Du lieu khuon mat", muc 12 F2).

Quy tac:
  - BAT BUOC da ghi nhan dong y (workers.consent_at) moi cho them mau. Du lieu sinh trac hoc la du lieu ca nhan nhay cam
    (Luat 91/2025/QH15, Nghi dinh 356/2025/ND-CP).
  - Anh mau phai co DUNG 1 khuon mat, score YuNet >= face.enroll_min_score, rong >= face.min_face_px
    (dung lai src/face/enroll.py cua F1). Toi da face.max_samples mau / cong nhan.
  - DA1 (DE_TAI_DO_AN.md muc 6.2), moi lan tu choi 1 cau tieng Viet cu the:
      rong mat < dang_ky_mat.rong_mat_toi_thieu_px; do net (phuong sai Laplacian anh mat 112x112 xam) <
      dang_ky_mat.do_net_toi_thieu (null: chua hieu chinh, chi ghi so do); chong gia mao (khi chong_gia_mao.bat) ket
      luan khong phai mat that; GIONG cong nhan khac (diem >= nguong nhan ra); KHONG giong cac mau truoc cua chinh
      nguoi do (da co >= 1 mau cung mo hinh, diem lon nhat < nguong nhan ra).
    Mau luu kem diem chong gia mao va do net. Nhan dien van chi can face.min_samples mau; dang_ky_mat.so_mau_toi_thieu
    chi de bao "du mau" (giao dien nhac bo sung). Khong tu them mau tu luot o cong.
  - Chi luu vector (CSDL; SFace 128 so, AuraFace 512 so) va anh mat da can chinh 112x112 (paths.face_samples/<worker_id>/).
    KHONG luu anh goc. Mau ghi kem model_version / dim cua mo hinh dang dung (face.recognizer); tren MariaDB ghi them
    dong mau_mat_vector trong CUNG giao dich (app/services/kho_vector.py). Xoa mau: khoa ngoai xoa luon dong vector.
  - So mau (du / toi da) tinh theo mo hinh dang dung.
  - Them / xoa mau -> xoa bo nho dem cua nhan_dien de lan so khop sau doc lai mau moi.
"""
import re
import shutil
import threading
import uuid
from pathlib import Path

import cv2
import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import utcnow
from app.models import DANG_LAM, FaceSample, User, Worker
from app.services import kho_vector
from app.services.nhan_dien import NhanDien, vector_to_embedding
from app.services.tao_lai_mau import KetQuaTaoLai, tao_lai
from src.face.enroll import Sample, do_net, sample_from_image
from src.face.recognizers.factory import tao_bo_nhan_dang

NOI_DUNG_DONG_Y = (
    "Tôi đồng ý để đơn vị thi công thu thập và lưu ảnh khuôn mặt của tôi (dữ liệu sinh trắc học, là dữ liệu cá nhân "
    "nhạy cảm) dưới dạng vector đặc trưng và ảnh mặt thu nhỏ, chỉ dùng để chấm công và kiểm tra trang bị bảo hộ tại cổng. "
    "Dữ liệu được xoá khi tôi nghỉ việc hoặc khi tôi yêu cầu."
)

CAMERA, UPLOAD = "camera", "upload"


class DangKyMatError(ValueError):
    """Khong them duoc mau (chua dong y, anh khong dat, du mau...). Thong bao tieng Viet de hien len web."""


def _loi_anh(why: str) -> str:
    """Ly do anh khong dat (chu khong dau tu src/face/enroll.py) -> cau tieng Viet co dau."""
    if why == "khong thay mat":
        return "Không thấy khuôn mặt trong ảnh"
    if m := re.match(r"co (\d+) mat", why):
        return f"Ảnh có {m.group(1)} khuôn mặt, cần đúng 1 người"
    if m := re.match(r"diem mat ([\d.]+) < ([\d.]+)", why):
        return f"Khuôn mặt không rõ (điểm {m.group(1)} < {m.group(2)}): nhìn thẳng camera, đủ sáng"
    if m := re.match(r"mat rong (\d+)px < ([\d.]+)px", why):
        return f"Khuôn mặt quá nhỏ ({m.group(1)} px < {m.group(2)} px): đứng gần camera hơn"
    return why


def _so(x: float) -> str:
    return f"{x:.2f}".replace(".", ",")


class DangKyMat:
    """face_models: ham tra ve (FaceDetector, FaceEmbedder) hoac (FaceDetector, FaceEmbedder, AntiSpoof | None), goi
    lan dau khi can (test truyen bo gia). Bo nhan dang = face.recognizer (SFace boc FaceEmbedder; KHONG lat ngang: chi
    cong lat). Dung bo YuNet/SFace RIENG voi vong lap cong (2 thread dung chung 1 bo OpenCV khong an toan) + khoa."""

    def __init__(self, settings: dict, sample_dir: str | Path, nhan_dien: NhanDien, face_models=None):
        self.settings = settings  # cong_nhan.cho_nghi_viec can muc attendance (mui gio, tinh lai cong)
        self.face_cfg = settings["face"]
        self.sample_dir = Path(sample_dir)
        self.nhan_dien = nhan_dien
        self._face_models = face_models
        self._models = None
        self._lock = threading.Lock()

    # --- dong y ---
    def ghi_nhan_dong_y(self, db: Session, worker: Worker, user: User) -> Worker:
        if worker.status != DANG_LAM:
            raise DangKyMatError("Công nhân đã nghỉ việc")
        worker.consent_at, worker.consent_by = utcnow(), user.id
        db.commit()
        self.nhan_dien.xoa_bo_nho_dem()  # chi cong nhan da dong y moi duoc so khop (Q13)
        return worker

    # --- them mau ---
    def so_mau(self, db: Session, worker: Worker) -> int:
        """So mau cua mo hinh dang dung."""
        return db.scalar(select(func.count(FaceSample.id)).where(
            FaceSample.worker_id == worker.id, FaceSample.model_version == self.nhan_dien.phien_ban)) or 0

    def kiem_tra(self, db: Session, worker: Worker) -> None:
        """Con them mau duoc khong (dang lam, da dong y, chua du mau). Khong -> DangKyMatError."""
        if worker.status != DANG_LAM:
            raise DangKyMatError("Công nhân đã nghỉ việc, không đăng ký khuôn mặt")
        if worker.consent_at is None:
            raise DangKyMatError("Chưa ghi nhận đồng ý của công nhân: phải tích ô đồng ý trước khi đăng ký khuôn mặt")
        if self.so_mau(db, worker) >= self.face_cfg["max_samples"]:
            raise DangKyMatError(f"Đã đủ {self.face_cfg['max_samples']} mẫu, xoá bớt mẫu cũ trước khi thêm")

    def _mo_hinh(self):
        """(YuNet, SFace dung de can mat, bo nhan dang, chong gia mao | None); goi trong self._lock."""
        if self._models is None:
            m = tuple(self._face_models())
            fd, emb, anti = m[0], m[1], (m[2] if len(m) > 2 else None)
            self._models = (fd, emb, tao_bo_nhan_dang(self.face_cfg, emb), anti)
        return self._models

    def mau_tu_anh(self, image: np.ndarray, source: str) -> Sample:
        """Anh BGR -> Sample (vector cua mo hinh dang dung + anh mat 112x112 + do net, diem chong gia mao).
        Anh khong dat -> DangKyMatError."""
        if image is None or image.size == 0:
            raise DangKyMatError("Không đọc được ảnh")
        dk = self.settings.get("dang_ky_mat") or {}
        cgm = self.settings.get("chong_gia_mao") or {}
        with self._lock:
            fd, emb, rec, anti = self._mo_hinh()
            sample, why = sample_from_image(image, fd, emb, self.face_cfg, source,
                                            long_side=self.face_cfg["enroll_long_side"])
            if sample is None:
                raise DangKyMatError(_loi_anh(why))
            rong, rong_min = float(sample.row[2]), dk.get("rong_mat_toi_thieu_px")
            if rong_min and rong < rong_min:
                raise DangKyMatError(f"Khuôn mặt quá nhỏ ({rong:.0f} px < {rong_min:.0f} px): đứng gần camera hơn")
            sample.do_net = do_net(sample.thumb)
            net_min = dk.get("do_net_toi_thieu")
            if net_min is not None and sample.do_net < net_min:
                raise DangKyMatError(f"Ảnh bị mờ (độ nét {sample.do_net:.0f} < {net_min:.0f}): giữ yên máy, đủ sáng "
                                     "rồi chụp lại")
            if anti is not None:  # chi khi chong_gia_mao.bat
                sample.spoof_score = float(anti.p_that(image, sample.row))
                if sample.spoof_score < cgm.get("nguong_that", 0.7):
                    raise DangKyMatError("Không xác nhận được đây là khuôn mặt thật (có thể là ảnh chụp lại hoặc màn "
                                         "hình). Chụp trực tiếp công nhân")
            if rec.ten != "sface":  # SFace: giu vector cu (giong het); mo hinh khac: lay vector tu anh mat 112x112
                sample.vector = np.asarray(rec.embed([sample.thumb]), np.float32).reshape(-1)
        return sample

    def kiem_tra_giong(self, db: Session, worker: Worker, vector) -> None:
        """Giong cong nhan khac -> tu choi (moi nguoi 1 ho so); khong giong cac mau truoc cua chinh nguoi do -> tu choi."""
        nguong = self.nhan_dien.nguong[0]
        for wid, diem in self.nhan_dien.tim_gan_nhat(db, [vector], so_nguoi=3):
            if wid != worker.id and diem >= nguong:
                khac = db.get(Worker, wid)
                raise DangKyMatError(f"Khuôn mặt này giống công nhân {khac.code} {khac.full_name} (điểm {_so(diem)}). "
                                     "Mỗi người chỉ được một hồ sơ, kiểm tra lại.")
        cua_minh = self.nhan_dien.tim_gan_nhat(db, [vector], chi_trong={worker.id}, so_nguoi=1)
        if cua_minh and cua_minh[0][1] < nguong:
            raise DangKyMatError(f"Mẫu này không giống các mẫu trước của {worker.full_name}. Chụp lại.")

    def luu_mau(self, db: Session, worker: Worker, sample: Sample, source: str) -> FaceSample:
        """Luu 1 mau da kiem tra: vector vao CSDL, anh mat 112x112 ra file."""
        self.kiem_tra(db, worker)
        rel = f"{worker.id}/{uuid.uuid4().hex[:12]}.jpg"
        path = self.sample_dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        ok, buf = cv2.imencode(".jpg", sample.thumb, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise DangKyMatError("Không lưu được ảnh mặt")
        path.write_bytes(buf.tobytes())
        nd = self.nhan_dien
        fs = FaceSample(worker_id=worker.id, embedding=vector_to_embedding(sample.vector, nd.dim),
                        quality=float(sample.quality), thumb_path=rel, source=source, model_version=nd.phien_ban,
                        dim=nd.dim, spoof_score=getattr(sample, "spoof_score", None), do_net=getattr(sample, "do_net", None))
        db.add(fs)
        try:
            db.flush()  # lay fs.id cho dong vector
            kho_vector.ghi(db, fs, sample.vector)  # chi MariaDB; cung giao dich voi dong face_samples
            db.commit()
        except Exception:
            db.rollback()  # khong de lai dong face_samples thieu dong vector
            path.unlink(missing_ok=True)
            raise
        self.nhan_dien.xoa_bo_nho_dem()
        return fs

    def them_mau(self, db: Session, worker: Worker, image: np.ndarray, source: str) -> FaceSample:
        """Kiem tra dong y / so mau TRUOC khi chay mo hinh, roi lay vector, kiem tra giong / khac, luu."""
        self.kiem_tra(db, worker)
        sample = self.mau_tu_anh(image, source)
        self.kiem_tra_giong(db, worker, sample.vector)
        return self.luu_mau(db, worker, sample, source)

    def tao_lai_tu_anh_mau(self, db: Session, worker: Worker) -> KetQuaTaoLai:
        """Tao mau cho mo hinh dang dung tu anh mat 112x112 cua cac mau mo hinh cu (app/services/tao_lai_mau.py)."""
        if worker.status != DANG_LAM:
            raise DangKyMatError("Công nhân đã nghỉ việc, không đăng ký khuôn mặt")
        with self._lock:
            rec = self._mo_hinh()[2]
            kq = tao_lai(db, rec, self.sample_dir, worker_id=worker.id)
        self.nhan_dien.xoa_bo_nho_dem()
        return kq

    # --- xoa ---
    def thumb_file(self, sample: FaceSample) -> Path:
        return self.sample_dir / sample.thumb_path

    def xoa_mau(self, db: Session, sample: FaceSample) -> None:
        path = self.thumb_file(sample)
        db.delete(sample)
        db.commit()
        path.unlink(missing_ok=True)
        self.nhan_dien.xoa_bo_nho_dem()

    def xoa_tat_ca(self, db: Session, worker: Worker, commit: bool = True) -> int:
        """Xoa toan bo mau khuon mat (vector + anh) cua 1 cong nhan. Tra ve so mau da xoa."""
        samples = db.scalars(select(FaceSample).where(FaceSample.worker_id == worker.id)).all()
        for s in samples:
            db.delete(s)
        if commit:
            db.commit()
        folder = self.sample_dir / str(worker.id)
        if folder.is_dir():
            shutil.rmtree(folder, ignore_errors=True)
        self.nhan_dien.xoa_bo_nho_dem()
        return len(samples)
