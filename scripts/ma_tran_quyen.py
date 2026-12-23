"""In bang ma tran quyen (Markdown) sinh tu app/quyen.py (DA2, PROMPT_DA2_PHAN_QUYEN.md muc 7).

Bang trong docs/bao_cao/03_API_VA_GIAO_DIEN.md muc 6 nam giua 2 dong danh dau
  <!-- MA_TRAN_QUYEN: bat dau -->  ...  <!-- MA_TRAN_QUYEN: ket thuc -->
--ghi: thay doan giua 2 dong do bang bang moi sinh (sua app/quyen.py xong chay lai de tai lieu khop code).

Chay:
  .venv\\Scripts\\python.exe scripts\\ma_tran_quyen.py           (in ra man hinh)
  .venv\\Scripts\\python.exe scripts\\ma_tran_quyen.py --ghi     (cap nhat tai lieu)
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.quyen import bang_ma_tran_markdown  # noqa: E402

TAI_LIEU = ROOT / "docs" / "bao_cao" / "03_API_VA_GIAO_DIEN.md"
DAU, CUOI = "<!-- MA_TRAN_QUYEN: bat dau -->", "<!-- MA_TRAN_QUYEN: ket thuc -->"


def ghi(path: Path = TAI_LIEU) -> None:
    s = path.read_text(encoding="utf-8")
    if s.count(DAU) != 1 or s.count(CUOI) != 1:
        sys.exit(f"Loi: {path} can dung 1 dong {DAU} va 1 dong {CUOI}")
    dau, phan_sau = s.split(DAU)
    _, cuoi = phan_sau.split(CUOI)
    path.write_text(f"{dau}{DAU}\n{bang_ma_tran_markdown()}\n{CUOI}{cuoi}", encoding="utf-8")
    print(f"Da cap nhat bang ma tran quyen trong {path.relative_to(ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Bang ma tran quyen sinh tu app/quyen.py")
    parser.add_argument("--ghi", action="store_true", help="Cap nhat docs/bao_cao/03_API_VA_GIAO_DIEN.md muc 6")
    args = parser.parse_args()
    if args.ghi:
        ghi()
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(bang_ma_tran_markdown())


if __name__ == "__main__":
    main()
