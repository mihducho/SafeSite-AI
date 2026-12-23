"""Can mat 112x112 theo mau 5 diem chuan ArcFace, tu viet (PROMPT DA1, thu nghiem so voi alignCrop cua OpenCV).

Cong hien dung FaceEmbedder.align (alignCrop cua OpenCV, FaceRecognizerSF). Tep nay chi dung cho thu nghiem
(scripts/kiem_tra_auraface.py, scripts/danh_gia_lfw.py), chua dung o cong.

- MAU_ARCFACE_112: toa do 5 diem dich trong anh 112x112 (mat trai anh, mat phai anh, mui, mep mieng trai, mep mieng
  phai), cung bo so voi InsightFace / UniFace (uniface/face_utils.py) va alignCrop cua OpenCV.
- Diem moc YuNet (cot 4..13 cua 1 dong) da theo dung thu tu do: mat phai CUA NGUOI (ben trai anh) truoc.
- can_5_diem(..., cach="lmeds" | "ransac"): ma tran tuong tu (xoay + ti le + dich) uoc luong bang cv2.estimateAffinePartial2D
  (phuong phap ben vung: co the bo qua 1-2 diem lech); "umeyama": nghiem binh phuong nho nhat tren ca 5 diem (cach cua
  InsightFace / UniFace, ham _umeyama), dung de kiem tra alignCrop.
- warpAffine noi suy song tuyen tinh, vien den (0), giong UniFace va alignCrop.
"""
import cv2
import numpy as np

KICH_THUOC = 112
MAU_ARCFACE_112 = np.array([[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366], [41.5493, 92.3655],
                            [70.7299, 92.2041]], np.float32)
CACH_CAN = ("lmeds", "ransac", "umeyama")


def diem_moc(face_row) -> np.ndarray:
    """(5, 2) float32 tu 1 dong YuNet (15 so)."""
    return np.asarray(face_row, np.float32)[4:14].reshape(5, 2)


def ma_tran_umeyama(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    """Ma tran tuong tu 2x3 binh phuong nho nhat (Umeyama 1991), giong skimage SimilarityTransform / UniFace _umeyama."""
    src, dst = np.asarray(src, np.float64), np.asarray(dst, np.float64)
    n, m = src.shape
    sm, dm = src.mean(0), dst.mean(0)
    sd, dd = src - sm, dst - dm
    a = dd.T @ sd / n
    d = np.ones(m)
    if np.linalg.det(a) < 0:
        d[m - 1] = -1
    u, s, vt = np.linalg.svd(a)
    r = u @ np.diag(d) @ vt
    scale = (s @ d) / sd.var(0).sum()
    t = dm - scale * (r @ sm)
    return np.hstack([scale * r, t[:, None]]).astype(np.float64)


def ma_tran_can(face_row, cach: str = "lmeds") -> np.ndarray | None:
    """Ma tran 2x3 dua 5 diem moc ve MAU_ARCFACE_112; None neu khong uoc luong duoc."""
    src = diem_moc(face_row)
    if cach == "umeyama":
        return ma_tran_umeyama(src, MAU_ARCFACE_112)
    if cach not in CACH_CAN:
        raise ValueError(f"cach can khong hop le: {cach} (chon {CACH_CAN})")
    m, _ = cv2.estimateAffinePartial2D(src, MAU_ARCFACE_112, method=cv2.LMEDS if cach == "lmeds" else cv2.RANSAC)
    return m


def can_5_diem(anh: np.ndarray, face_row, cach: str = "lmeds") -> np.ndarray:
    """Anh mat 112x112 BGR uint8 da can. Khong uoc luong duoc ma tran thi bao ValueError."""
    m = ma_tran_can(face_row, cach)
    if m is None:
        raise ValueError("Khong uoc luong duoc ma tran can mat tu 5 diem moc")
    return cv2.warpAffine(anh, m, (KICH_THUOC, KICH_THUOC), flags=cv2.INTER_LINEAR, borderValue=0)
