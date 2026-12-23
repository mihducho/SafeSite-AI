"""Quet docs/bao_cao tim bi mat (chi in ten tep va so lan gap, KHONG in gia tri), roi nen thanh bao_cao_tai_lieu.zip va quet lai trong zip."""
import io, json, re, sys, zipfile
from pathlib import Path
ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(ROOT))
from sqlalchemy.engine import make_url
from openpyxl import load_workbook
from app.config import load_app_config
cfg = load_app_config()
B = ROOT / "docs/bao_cao"
secrets = {"mat khau admin": cfg.admin_password, "mat khau CSDL": make_url(cfg.database_url).password, "SECRET_KEY": cfg.secret_key}
CAM = None
from sqlalchemy import create_engine, text
with create_engine(cfg.database_url).connect() as c:
    CAM = c.execute(text("select camera_source from gates limit 1")).scalar()
host = re.sub(r"^.*://(?:[^/@]*@)?", "", CAM or "").split("/")[0].split(":")[0] if CAM and "://" in CAM else None
if host: secrets["dia chi camera"] = host
CAM_BAD = {".env", ".npz", ".db", ".onnx", ".pt", ".part"}
TEXT = {".md", ".txt", ".csv", ".json", ".py", ".html"}
ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
loi = 0
def quet(name, s):
    global loi
    for k, v in secrets.items():
        if v and len(v) >= 3:
            n = s.count(v)
            if n:
                # mat khau ngan co the trung chuoi so: bao ten tep, so lan, va ngu canh DA CHE
                ctx = [re.sub(re.escape(v), "***", s[max(0, m.start() - 30):m.end() + 20]).replace("\n", " ") for m in list(re.finditer(re.escape(v), s))[:3]]
                print(f"  CANH BAO {name}: {k} x{n} | {ctx}"); loi += 1
    ips = {x for x in ip.findall(s) if x not in ("127.0.0.1", "0.0.0.0")}
    if ips: print(f"  chuoi giong IP {name}: {sorted(ips)[:6]}")
    if re.search(r"(mysql|postgresql)[+a-z]*://[^<\s`]*:[^<\s`*]+@", s) and "MAT_KHAU" not in s and "mat_khau" not in s:
        print(f"  CANH BAO {name}: URL CSDL co mat khau"); loi += 1
    if re.search(r'"(vectors|embedding|vector)"\s*:\s*\[', s):
        print(f"  CANH BAO {name}: co vector"); loi += 1
files = sorted(p for p in B.rglob("*") if p.is_file())
for p in files:
    r = p.relative_to(B).as_posix()
    if p.suffix.lower() in CAM_BAD or p.name.startswith(".env"):
        print("  CANH BAO tep cam:", r); loi += 1
    if p.suffix.lower() in TEXT:
        quet(r, p.read_text(encoding="utf-8", errors="replace"))
    if p.suffix.lower() == ".xlsx":
        wb = load_workbook(p)
        quet(r, " ".join(str(c.value) for ws in wb for row in ws.iter_rows() for c in row if c.value is not None))
print("so tep", len(files), "| canh bao", loi)
if loi:
    sys.exit("Co canh bao, chua nen")
z = ROOT / "bao_cao_tai_lieu_v2.zip"
with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
    for p in files:
        f.write(p, Path("bao_cao") / p.relative_to(B))
with zipfile.ZipFile(z) as f:
    assert f.testzip() is None
    names = f.namelist()
    assert not [n for n in names if Path(n).suffix.lower() in CAM_BAD or Path(n).name.startswith(".env")]
print("da nen", z.name, round(z.stat().st_size / 1e6, 1), "MB,", len(names), "tep")
