"""Do viec_can_xu_ly voi 20 cong nhan x 31 ngay (du lieu gia, CSDL test: SQLite hoac TEST_DATABASE_URL), dem so truy van.
Moi cong nhan: cach 1 ngay lam viec co 1 dong cong (khoang 13 dong), con lai la ngay vang. Khong dung CSDL that."""
import os
import statistics
import sys
import time as t
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from sqlalchemy import event  # noqa: E402

from app_helpers import SETTINGS, TZ, add_shift, add_worker, make_db, vn  # noqa: E402
from app.models import Attendance, AttendanceSegment  # noqa: E402
from app.services import bao_cao  # noqa: E402
from app.services import tinh_cong as tc  # noqa: E402

ATT = {**SETTINGS["attendance"], "vang_xet_toi_da_ngay": 31}
db = make_db()
s = db.session()
shift = add_shift(s)
lam_viec = [d for d in (date(2026, 10, 13) - timedelta(days=i) for i in range(31)) if d.weekday() != 6]
for i in range(20):
    w = add_worker(s, f"CN{i:03d}", f"Công nhân {i}")
    for k, d in enumerate(lam_viec[::2]):
        vao, ra = datetime.combine(d, time(7, 30 if k % 4 == 0 else 0), tzinfo=TZ), datetime.combine(d, time(17, 0), tzinfo=TZ)
        a = Attendance(worker_id=w.id, work_date=d, shift_id=shift.id, check_in=vao, check_out=ra,
                       late_minutes=30 if k % 4 == 0 else 0, worked_minutes=510)
        a.segments.append(AttendanceSegment(worker_id=w.id, vao_at=vao, ra_at=ra, nguon_vao=tc.TU_DONG, nguon_ra=tc.TU_DONG,
                                            trang_thai=tc.DONG))
        s.add(a)
    s.commit()
s.close()
so = []
event.listen(db.engine, "before_cursor_execute", lambda c, cur, st, *a: so.append(st))
ms = []
for _ in range(20):
    so.clear()
    with db.session() as x:
        b = t.perf_counter()
        ds = bao_cao.viec_can_xu_ly(x, ATT, vn(14, 12, 0))
        ms.append((t.perf_counter() - b) * 1000)
print(f"{'MariaDB' if os.environ.get('TEST_DATABASE_URL') else 'SQLite'}: 20 cong nhan x 31 ngay, {len(ds)} muc "
      f"({sum(x['loai'] == 'vang_khong_phep' for x in ds)} vang), {len(so)} truy van, 20 lan: trung vi "
      f"{statistics.median(ms):.1f} ms, nho nhat {min(ms):.1f}, lon nhat {max(ms):.1f}")
db.engine.dispose()
