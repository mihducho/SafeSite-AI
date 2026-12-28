"""Khung moi nhat tu camera theo nhip giam_sat.fps. Dung chung cho scripts/xem_giam_sat.py va app/giam_sat_service.py."""
import time


def khung_tu_camera(doc, fps_xu_ly: float, t0: float | None = None, dung=lambda: False):
    """(giay ke tu t0, khung moi nhat cua CameraReader), khong qua fps_xu_ly; chua co khung moi -> (giay, None).
    t0: time.monotonic() cua giay 0 (mac dinh: luc goi). dung(): True thi ngung."""
    cu, ke_tiep = 0, 0.0
    t0 = time.monotonic() if t0 is None else t0
    while not dung():
        cho = ke_tiep - time.monotonic()
        if cho > 0:
            time.sleep(cho)
        moi = doc.wait_new(cu, timeout=0.5)
        nay = time.monotonic()
        if moi is None:
            time.sleep(0.01)
            yield nay - t0, None
            continue
        cu, ke_tiep = moi[0], nay + 1 / fps_xu_ly
        yield nay - t0, moi[1]
