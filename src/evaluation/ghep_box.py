"""Ghep box du doan voi box dap an, dem dung / sai / sot theo anh, khoang tin cay bootstrap (DA4 D3, B4, Y5, Y7).

Box: mang (N, 4) x1 y1 x2 y2. Chi dung numpy, khong can mo hinh.
"""
import numpy as np


def ma_tran_iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = np.asarray(a, float).reshape(-1, 4), np.asarray(b, float).reshape(-1, 4)
    tren = np.maximum(a[:, None, :2], b[None, :, :2])
    duoi = np.minimum(a[:, None, 2:], b[None, :, 2:])
    giao = np.clip(duoi - tren, 0, None).prod(2)
    dt = lambda x: np.clip(x[:, 2:] - x[:, :2], 0, None).prod(1)  # noqa: E731
    hop = dt(a)[:, None] + dt(b)[None] - giao
    return np.divide(giao, hop, out=np.zeros_like(giao), where=hop > 0)


def ghep(du_doan: np.ndarray, diem: np.ndarray, dap_an: np.ndarray, iou_min: float = 0.5) -> np.ndarray:
    """Ghep 1-1 trong MOT lop cua MOT anh, box diem cao chon truoc. Tra ve chi so dap an cua tung du doan (-1: bao sai)."""
    du_doan = np.asarray(du_doan, float).reshape(-1, 4)
    kq = np.full(len(du_doan), -1, int)
    iou = ma_tran_iou(du_doan, dap_an)
    if iou.size == 0:
        return kq
    for i in np.argsort(-np.asarray(diem, float), kind="stable"):
        j = int(iou[i].argmax())
        if iou[i, j] >= iou_min:
            kq[i] = j
            iou[:, j] = -1  # dap an nay da co nguoi nhan
    return kq


def ty_le(tu: float, mau: float) -> float | None:
    return float(tu / mau) if mau else None


def p_r(tp: float, fp: float, fn: float) -> tuple[float | None, float | None]:
    return ty_le(tp, tp + fp), ty_le(tp, tp + fn)


def bootstrap(ham, so_anh: int, lan: int = 1000, hat_giong: int = 0, cum=None) -> tuple[float, float] | None:
    """Khoang tin cay 95% khi lay lai mau. ham(trong_so) -> gia tri hoac None; trong_so[i] = so lan anh i duoc chon.
    cum: nhan cum cua tung anh (vd ten video) -> lay lai THEO CUM, moi anh cua mot cum di cung nhau; None -> lay lai theo anh.
    Cung hat giong -> cung cac lan lay mau, nen hieu hai mo hinh tinh trong mot `ham` la so sanh theo cap."""
    if so_anh == 0:
        return None
    cum = np.arange(so_anh) if cum is None else np.unique(cum, return_inverse=True)[1]
    if len(cum) != so_anh:
        raise ValueError(f"cum có {len(cum)} phần tử, cần {so_anh}")
    so_cum = int(cum.max()) + 1
    rng = np.random.default_rng(hat_giong)
    gt = [ham(np.bincount(rng.integers(0, so_cum, so_cum), minlength=so_cum)[cum]) for _ in range(lan)]
    gt = [g for g in gt if g is not None]
    return (float(np.percentile(gt, 2.5)), float(np.percentile(gt, 97.5))) if gt else None


def so_khop_hai_ban(a, b, iou_min: float = 0.95, lech_max: float = 0.02) -> dict:
    """So hai ket qua (co .xyxy, .cls, .conf) cua CUNG mot khung: cung so box moi lop, IoU >= iou_min, diem lech <= lech_max."""
    cung_so, iou, lech = True, [], []
    for lop in sorted(set(a.cls.tolist()) | set(b.cls.tolist())):
        ia, ib = np.flatnonzero(a.cls == lop), np.flatnonzero(b.cls == lop)
        cung_so &= len(ia) == len(ib)
        m = ma_tran_iou(a.xyxy[ia], b.xyxy[ib])
        g = ghep(a.xyxy[ia], a.conf[ia], b.xyxy[ib], 0.5)
        for i, j in enumerate(g):
            if j >= 0:
                iou.append(float(m[i, j]))
                lech.append(abs(float(a.conf[ia[i]]) - float(b.conf[ib[j]])))
            else:
                cung_so = False
    dat = cung_so and all(x >= iou_min for x in iou) and all(x <= lech_max for x in lech)
    return {"dat": bool(dat), "cung_so_box": bool(cung_so), "so_box": len(iou), "iou_nho_nhat": min(iou, default=None),
            "lech_diem_lon_nhat": max(lech, default=None)}
