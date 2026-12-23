"""Dung anh 21_file_excel tu file .xlsx THAT do API /api/bang-cong/thang/excel xuat (Excel tren may chua kich hoat): doc gia tri, mau o, do dam
bang openpyxl roi hien bang HTML trong Edge chay ngam. Anh co ghi ro la dung lai."""
import html, sys, time
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from cdp import Edge  # noqa: E402
ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
OUT = ROOT / "docs/bao_cao/anh"
wb = load_workbook(OUT / "21_file_excel.xlsx")
def bang(ws, zoom):
    merged = {}
    skip = set()
    for m in ws.merged_cells.ranges:
        merged[(m.min_row, m.min_col)] = (m.max_row - m.min_row + 1, m.max_col - m.min_col + 1)
        for r in range(m.min_row, m.max_row + 1):
            for c in range(m.min_col, m.max_col + 1):
                if (r, c) != (m.min_row, m.min_col):
                    skip.add((r, c))
    rows = ["<tr><th></th>" + "".join(f"<th>{get_column_letter(c)}</th>" for c in range(1, ws.max_column + 1)) + "</tr>"]
    for r in range(1, ws.max_row + 1):
        cells = [f"<th>{r}</th>"]
        for c in range(1, ws.max_column + 1):
            if (r, c) in skip:
                continue
            x = ws.cell(r, c)
            st = []
            rgb = x.fill.fgColor.rgb if x.fill and x.fill.fill_type == "solid" and isinstance(x.fill.fgColor.rgb, str) else None
            if rgb:
                st.append(f"background:#{rgb[-6:]}")
            if x.font and x.font.b:
                st.append("font-weight:700")
            if x.font and isinstance(x.font.color and x.font.color.rgb, str):
                st.append(f"color:#{x.font.color.rgb[-6:]}")
            if isinstance(x.value, (int, float)) or (x.alignment and x.alignment.horizontal == "center"):
                st.append("text-align:center")
            rs, cs = merged.get((r, c), (1, 1))
            v = "" if x.value is None else html.escape(str(x.value))
            cells.append(f'<td rowspan={rs} colspan={cs} style="{";".join(st)}">{v}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<div style="zoom:{zoom}"><table>{"".join(rows)}</table></div>'
CSS = """body{margin:0;background:#fff;font:12px Calibri,Arial,sans-serif;height:100vh;display:flex;flex-direction:column}
.bar{background:#217346;color:#fff;padding:6px 12px;font-size:13px}.note{background:#fff4ce;padding:4px 12px;font-size:12px;border-bottom:1px solid #ccc}
.grid{flex:1;overflow:hidden}table{border-collapse:collapse}td,th{border:1px solid #d4d4d4;padding:2px 4px;white-space:nowrap}
th{background:#f3f3f3;color:#555;font-weight:400;text-align:center}.tabs{background:#f3f3f3;border-top:1px solid #bbb;padding:4px 12px}
.tabs span{padding:3px 12px;margin-right:4px;border:1px solid #ccc;background:#e6e6e6}.tabs .on{background:#fff;font-weight:700;color:#217346;border-bottom:2px solid #217346}"""
def page(sheet, zoom):
    tabs = "".join(f'<span class="{"on" if n == sheet else ""}">{n}</span>' for n in wb.sheetnames)
    return f"""<!doctype html><meta charset=utf-8><style>{CSS}</style><div class=bar>21_file_excel.xlsx</div>
<div class=note>Ảnh dựng lại từ tệp .xlsx thật do hệ thống xuất (nút Xuất Excel, tháng 10/2026). Excel trên máy chạy demo chưa kích hoạt nên đây không phải cửa sổ Excel; giá trị, màu ô lấy nguyên từ tệp.</div>
<div class=grid>{bang(wb[sheet], zoom)}</div><div class=tabs>{tabs}</div>"""
print(wb.sheetnames, {n: (wb[n].max_row, wb[n].max_column) for n in wb.sheetnames})
e = Edge(HERE.parent / "edge_profile_b3", port=9345)
p = e.new_page(1920, 1080)
for sheet, name, zoom in ((wb.sheetnames[0], "21_file_excel", 0.77), (wb.sheetnames[1], "21_file_excel_chi_tiet", 0.67)):
    f = HERE / f"{name}.html"
    f.write_text(page(sheet, zoom), encoding="utf-8")
    p.goto(f.as_uri(), "document.readyState === 'complete'")
    time.sleep(0.8)
    print(name, p.eval("[document.querySelector('table').getBoundingClientRect().width, document.querySelector('table').getBoundingClientRect().height]"))
    p.shot(OUT / f"{name}.png", False)
e.close()
