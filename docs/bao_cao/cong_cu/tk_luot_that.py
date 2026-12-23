"""CHI DOC: thong ke cac so do da luu trong ppe_checks.detail cua CSDL that (khong doc vector, khong doc anh)."""
import json, statistics as st, sys
sys.path.insert(0, ".")
from sqlalchemy import create_engine, text
from app.config import load_app_config
e = create_engine(load_app_config().database_url)
with e.connect() as c:
    rows = c.execute(text("select checked_at, face_status, result, duration_ms, detail from ppe_checks order by id")).all()
print("so luot", len(rows), "tu", rows[0][0], "den", rows[-1][0], "(UTC)")
def tk(a):
    a=[x for x in a if x is not None]
    return (len(a), round(st.fmean(a),1), round(min(a),1), round(max(a),1), round(st.median(a),1)) if a else None
D=[(json.loads(r[4]) if isinstance(r[4],str) else (r[4] or {})) for r in rows]
co_mat=[d for d,r in zip(D,rows) if r[1]!="KHONG_THAY_MAT"]
print("luot co mat", len(co_mat))
for k in ("tu_luc_thay_mat_ms","rong_mat_px","so_khung","so_khung_co_mat"):
    print(k, tk([d.get(k) for d in co_mat]))
for k in ("bao_ho","yunet","sface"):
    print("ms", k, tk([(d.get("ms_tb") or {}).get(k) for d in co_mat]))
print("duration_ms", tk([r[3] for r,d in zip(rows,D) if r[1]!="KHONG_THAY_MAT"]))
