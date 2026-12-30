"""Vung dau cua mot nguoi trong giam sat: noi tim mat de gan ten va noi lam mo tren anh vi pham.
Cong va cach xet mu, ao khong dung tep nay."""
import numpy as np

from src.face.analyze import head_box


def vung_dau(xyxy, ppe: dict, theo_rong: float) -> np.ndarray:
    """head_box cua cong, nhung canh duoi ha xuong it nhat toi y1 + theo_rong x chieu rong box (khong qua day box). Nguoi ngoi gan camera
    co box gan vuong, mat o 37-46% chieu cao, nam duoi canh 35% cua head_box. theo_rong 0,7: box cao tu 2 lan rong tro len khong doi."""
    o = head_box(xyxy, ppe)
    x1, y1, x2, y2 = np.asarray(xyxy, np.float32)
    if y2 - y1 >= ppe["upright_min_ratio"] * (x2 - x1):  # thap hon nua thi head_box da lay ca box
        o[3] = max(o[3], min(y2, y1 + theo_rong * (x2 - x1)))
    return o
