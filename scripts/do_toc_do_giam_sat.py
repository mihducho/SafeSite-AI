"""Do toc do giam sat phong lab va cong khi chay chung mot may (docs/VIEC_TREO.md viec 12, DE_TAI_DO_AN.md muc 10).

  .venv\\Scripts\\python.exe scripts\\do_toc_do_giam_sat.py --thu           (moi truong hop 20 giay, 1 vong; ghi vao runs/, khong dung cho bao cao)
  .venv\\Scripts\\python.exe scripts\\do_toc_do_giam_sat.py --chinh-thuc    (khoang 25 phut: cam sac, dong ung dung nang, khong dung may trong luc do)

Chay ung dung web that (create_app + uvicorn), nguon hinh la hai video phat dung toc do that, lap lai. Moi lan do la mot tien trinh rieng:
  A chi cong | B chi giam sat | C cong + giam sat, khong ai xem | D nhu C, them mot cua so Edge mo trang Giam sat.
CSDL SQLite va thu muc tam nam trong runs/do_toc_do_giam_sat/tam, xoa khi xong, ke ca khi loi hay Ctrl+C. CSDL trong .env chi duoc DOC, de lay mau
khuon mat (nhu xem_giam_sat.py).

Thoi gian tung buoc: lop DoKhung boc cac ham cua giam sat tu ben ngoai, khong sua src/, app/. CPU: tien trinh nay, nam ngoai ung dung, chup moi tien
trinh cua may moi 5 giay bang mot lenh goi Windows (~4 ms); chi ghi ten chuong trinh, khong ghi dong lenh.
Dung chung: scripts/do_truc_tiep.py --kem-giam-sat (giam_sat_kem). Chi chay tren Windows.
"""
import argparse
import contextlib
import ctypes
import io
import json
import os
import queue
import re
import secrets
import shutil
import signal
import socket
import statistics
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import NamedTuple
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import psutil  # noqa: E402

from src.config import ROOT, load_settings  # noqa: E402

VIDEO_GIAM_SAT = "data/lab_video/buoi_B/den_du_dong_nguoi_01.mp4"
VIDEO_CONG = "data/raw/cong_gia_v1/du_do_01.mp4"
TRUONG_HOP = {"A": "chỉ cổng", "B": "chỉ giám sát", "C": "cổng + giám sát, không ai xem",
              "D": "như C, thêm một cửa sổ Edge mở trang Giám sát trên cùng máy"}
VONG = ("ABCD", "DCBA")
GIAY_DO, GIAY_THU, BO_DAU, NGHI, CUA_SO = 124, 20, 10, 30, 5   # giay
# Quy tac chot truoc khi do, in o dau bao cao. Khong doi theo ket qua.
NHIEU_KHAC, DO_LAI = 25, 2        # % ca may cua ung dung khac; so lan do lai toi da
LECH_VONG = 15                    # %
DAT_FPS, DAT_THIEU = 4, 5         # khung/giay (trung vi); % thoi gian thieu khung
CHAM_FPS, MOC_YOLO = 3, 100       # khung/giay; ms
BUOC = ("YOLO", "Theo dõi và quy tắc", "Tìm mặt", "Nhận dạng mặt", "Sự kiện và minh chứng", "Tổng")
DIET_VIRUS = {f"{x}.exe" for x in ("msmpeng", "mpdefendercoreservice", "nissrv", "mpcmdrun", "securityhealthservice", "rsappui", "rsclientsvc",
                                   "rsdnsresolver", "rsdnssvc", "rsedrsvc", "rsenginesvc", "rshelper", "rssyncsvc", "rsvpnsvc", "rswsc",
                                   "rsremediation")}   # Windows Defender, RAV (ReasonLabs)
TEN_NHOM = {"ung_dung": "ứng dụng SafeGate", "edge": "Edge của phép đo", "cong_cu": "công cụ đo"}
TEN_CSDL, TAI_KHOAN = "demo_do_toc_do.db", "giamsat"
CHO_SAN_SANG, CHO_TAT = 150, 60   # giay


# --- tinh toan (khong dung may, khong dung ung dung) ---
def so(x, le: int = 1) -> str:
    return "–" if x is None else f"{x:.{le}f}".replace(".", ",")


def phan_tram_thieu_khung(luc, dau: float, cuoi: float, cua_so: float, toi_thieu: int) -> float:
    """% thoi gian trong [dau; cuoi] ma `cua_so` giay gan nhat co it hon `toi_thieu` khung."""
    dem, truoc, thieu = 0, dau, 0.0
    for t, d in sorted([(t, 1) for t in luc] + [(t + cua_so, -1) for t in luc]) + [(cuoi, 0)]:
        t = min(max(t, dau), cuoi)
        if dem < toi_thieu:
            thieu += t - truoc
        truoc, dem = t, dem + d
    return 100 * thieu / (cuoi - dau)


def nhip(luc, dau: float, cuoi: float, gs: dict) -> dict:
    """Nhip xu ly trong [dau; cuoi]. luc: thoi diem xu ly xong tung khung, gom ca khung truoc `dau` va sau `cuoi`. gs: settings["giam_sat"]."""
    luc = sorted(luc)
    trong = [t for t in luc if dau <= t < cuoi]
    so_cua_so = max(1, round((cuoi - dau) / CUA_SO))
    cua_so = np.histogram(trong, so_cua_so, (dau, cuoi))[0] * so_cua_so / (cuoi - dau)
    moc = [max((t for t in luc if t < dau), default=dau), *trong, min((t for t in luc if t >= cuoi), default=cuoi)]
    return {"khung_giay": len(trong) / (cuoi - dau), "cua_so": cua_so.tolist(), "trung_vi": float(np.median(cua_so)), "thap_nhat": float(min(cua_so)),
            "khoang_trong": max(b - a for a, b in zip(moc, moc[1:])),
            "thieu_khung": phan_tram_thieu_khung(luc, dau, cuoi, gs["cua_so_giay"], gs["so_khung_hop_le_toi_thieu"])}


def ly_do_nhieu(khac: float, cam_sac: bool) -> list[str]:
    return ([f"ứng dụng khác chiếm {so(khac)}% cả máy (quá {NHIEU_KHAC}%)"] if khac > NHIEU_KHAC else []) + ([] if cam_sac else ["máy không cắm sạc"])


def dat(n: dict) -> bool:
    return n["trung_vi"] >= DAT_FPS and n["thieu_khung"] <= DAT_THIEU


class TT(NamedTuple):
    """Mot tien trinh: ten tep, ma tien trinh cha, luc tao, giay CPU da dung, RAM lon nhat (byte)."""
    ten: str
    cha: int
    tao: int
    cpu: float
    ram: int


def chia_cpu(truoc: dict, sau: dict, giay: float, so_nhan: int, goc: dict) -> dict:
    """% cua ca may theo nhom giua hai lan chup {pid: TT}, va 5 chuong trinh ton CPU nhat (chi ten). goc: {pid: nhom} cua tien trinh do cong cu mo;
    con chau cua no cung nhom. "khac" = phan con lai cua ca may, gom ca phan mem diet virus."""
    def nhom(pid: int) -> str:
        p = pid
        while p not in goc:
            cha = sau[p].cha
            if cha not in sau or sau[cha].tao >= sau[p].tao:  # cha da tat, ma cua no da cap cho tien trinh khac
                break
            p = cha
        n, ten = goc.get(p), sau[pid].ten.lower()
        if n == "edge" and ten != "msedge.exe":
            return "cong_cu"  # node dieu khien cua so Edge
        return n or ("diet_virus" if ten in DIET_VIRUS else "khac")

    ra, ten_cpu, ram = dict.fromkeys((*TEN_NHOM, "diet_virus"), 0.0), {}, 0
    for pid, x in sau.items():
        if pid == 0:  # Idle: thoi gian may ranh
            continue
        cu, n = truoc.get(pid), nhom(pid)
        pt = 100 * (x.cpu - (cu.cpu if cu and cu.tao == x.tao else 0)) / giay / so_nhan
        if n in ra:
            ra[n] += pt
        if n == "ung_dung":
            ram = max(ram, x.ram)
        ten = TEN_NHOM.get(n, x.ten)
        ten_cpu[ten] = ten_cpu.get(ten, 0) + pt
    ra["ca_may"] = 100 * (1 - (sau[0].cpu - truoc[0].cpu) / giay / so_nhan)
    ra["khac"] = max(0.0, ra["ca_may"] - sum(ra[n] for n in TEN_NHOM))
    return {**{k: round(v, 1) for k, v in ra.items()}, "ram_mb": round(ram / 2 ** 20),
            "nhieu_nhat": [[t, round(v, 1)] for t, v in sorted(ten_cpu.items(), key=lambda x: -x[1])[:5]]}


def tinh(ds: list[dict], gs: dict) -> dict:
    """So lieu chung cua cac lan do `ds` cung mot truong hop (mot lan, hoac gop ca hai vong)."""
    cs = [c for l in ds for c in l["cua_so"]]
    ra = {"so_lan": len(ds), "cpu": {k: statistics.fmean(c[k] for c in cs) for k in ("ung_dung", "edge", "diet_virus", "khac", "cong_cu", "ca_may")},
          "ram_mb": max(c["ram_mb"] for c in cs)}
    xung = [c["xung_mhz"] for c in cs if c["xung_mhz"]]
    ra["xung_mhz"] = [statistics.fmean(xung), min(xung)] if xung else None
    if ds[0]["truong_hop"] != "B":
        luot = [ms for l in ds for _, ms in l["luot"] if ms is not None]
        ra["cong"] = {"khung_giay": statistics.fmean(l["fps_cong"] for l in ds), "so_luot": len(luot), "ms": _ms(luot) if luot else None}
    if ds[0]["truong_hop"] != "A":
        n = [nhip([k[0] for k in l["khung"]], 0, l["giay"], gs) for l in ds]
        cua_so = [x for y in n for x in y["cua_so"]]
        cot = np.array([k[1:] for l in ds for k in l["khung"] if 0 <= k[0] < l["giay"]]).T
        ra["giam_sat"] = {"khung_giay": statistics.fmean(y["khung_giay"] for y in n), "trung_vi": statistics.median(cua_so), "thap_nhat": min(cua_so),
                          "khoang_trong": max(y["khoang_trong"] for y in n), "thieu_khung": statistics.fmean(y["thieu_khung"] for y in n)}
        ra["buoc_ms"] = {ten: _ms(c) for ten, c in zip(BUOC, cot)}
        ra["dat_tung_lan"] = [dat(y) for y in n]
    return ra


def _ms(v) -> list[float]:
    """[trung binh, trung vi, phan vi 95]"""
    return [round(float(x), 2) for x in (np.mean(v), np.median(v), np.percentile(v, 95))]


def ket_luan(kq: dict, gs: dict) -> dict:
    """{truong hop: so lieu gop cac lan khong nhieu, canh bao lech giua hai vong, ket luan dat hay khong}. Chay thu ma lan nao cung nhieu thi
    van tinh, de xem cong cu co dung khong."""
    ra = {}
    for th in TRUONG_HOP:
        tat_ca = [l for l in kq["lan_do"] if l["truong_hop"] == th]
        ds = [l for l in tat_ca if not l["nhieu"]] or (tat_ca if kq["chay_thu"] else [])
        if not ds:
            if tat_ca:
                ra[th] = {"so_lan": 0, "ket_luan": "CHƯA KẾT LUẬN: mọi lần đo đều nhiễu"}
            continue
        x = ra[th] = tinh(ds, gs)
        tung = [l["so_lieu"] for l in ds]
        for phan in ("giam_sat", "cong"):
            fps = [y[phan]["khung_giay"] for y in tung if phan in y]
            if len(fps) > 1 and max(fps) > min(fps) * (1 + LECH_VONG / 100):
                x.setdefault("lech_vong", []).append(f"{'giám sát' if phan == 'giam_sat' else 'cổng'} {' và '.join(so(f, 2) for f in fps)} khung/giây")
        thieu = set(range(1, kq["so_vong"] + 1)) - {l["vong"] for l in ds}
        if th in "CD":
            x["ket_luan"] = (f"CHƯA KẾT LUẬN: vòng {', '.join(map(str, sorted(thieu)))} chưa có lần đo hợp lệ" if thieu
                             else "ĐẠT" if all(x["dat_tung_lan"]) else "KHÔNG ĐẠT") + (" (lần đo nhiễu)" if ds[0]["nhieu"] else "")
    return ra


# --- bao cao ---
def bao_cao(kq: dict) -> str:
    gs, ds, thu = kq["giam_sat"], kq["lan_do"], kq["chay_thu"]
    n_khung, n_giay = gs["so_khung_hop_le_toi_thieu"], so(gs["cua_so_giay"], 0)
    ra = [f"# Tốc độ giám sát phòng lab và cổng trên cùng một máy ({kq['bat_dau']})", ""]
    if thu:
        ra += ["> **CHẠY THỬ, không dùng cho báo cáo.** Mỗi trường hợp chỉ đo "
               f"{kq['giay_do']} giây, 1 vòng, không đo lại khi nhiễu. Kết luận bên dưới chỉ để kiểm tra công cụ.", ""]
    if not kq["xong"]:
        ra += [f"> **CHƯA ĐO XONG:** mới có {len(ds)} lần đo, chưa đủ {len(TRUONG_HOP) * kq['so_vong']} lần theo kế hoạch. Không dùng làm kết luận.", ""]
    ra += ["## Quy tắc chốt trước khi đo", "",
           "- Bốn trường hợp: " + "; ".join(f"**{k}** {v}" for k, v in TRUONG_HOP.items()) + ". Mỗi lần đo là một tiến trình riêng.",
           "- Thứ tự: " + "; ".join(f"vòng {i} {' '.join(v)}" for i, v in enumerate(VONG[:kq["so_vong"]], 1))
           + f"; nghỉ {NGHI} giây giữa các lần. Mỗi lần: bỏ {BO_DAU} giây đầu sau khi mọi phần đã chạy, rồi đo {kq['giay_do']} giây.",
           f"- **Nhiễu:** ứng dụng khác (gồm diệt virus, không gồm Edge ở D) chiếm trung bình trên {NHIEU_KHAC}% cả máy, hoặc máy không cắm sạc. Đo lại "
           f"tối đa {DO_LAI} lần. Lần nhiễu vẫn ghi ở mục Từng lần đo, không tính vào kết quả.",
           f"- Hai vòng lệch nhau trên {LECH_VONG}% về khung/giây (so với vòng thấp hơn) thì cảnh báo.",
           f"- **Mức đạt cho C và D:** trung vị từ {DAT_FPS} khung/giây trở lên và không quá {DAT_THIEU}% thời gian có ít hơn {n_khung} khung trong "
           f"{n_giay} giây gần nhất. Cả hai vòng đều phải đạt.",
           f"- YOLO chỉ so với mốc tham khảo {MOC_YOLO} ms mỗi khung, không có mức đạt.",
           "- Không đạt thì ghi là không đạt, không chỉnh tham số.", "",
           "## Điều kiện đo", "",
           f"- **Máy:** {kq['may'].get('cpu')}, {kq['may'].get('so_nhan_logic')} nhân logic, RAM {kq['may'].get('ram_gb', '?')} GB, {kq['may'].get('he_dieu_hanh')}.",
           f"- **Nguồn điện:** chế độ `{kq['che_do_nguon']}`; cắm sạc hay không xem từng lần đo.",
           f"- **Mã nguồn:** {kq['ma_nguon']}. ultralytics {kq['phien_ban']['ultralytics']}, openvino {kq['phien_ban']['openvino']}.",
           f"- **Mô hình giám sát:** `{Path(gs['model']).parts[-3]}`, {gs['backend']}, đặt tối đa {gs['fps']} khung/giây. **Cổng:** `{kq['che_do_cong']}`, "
           f"nhận dạng `{kq['nhan_dang']}`.",
           f"- **Nguồn hình:** giám sát `{VIDEO_GIAM_SAT}`; cổng `{VIDEO_CONG}` phát lặp lại nên luôn có người trước cổng (nặng hơn thực tế).",
           *([f"- **CPU nền trước khi đo** ({BO_DAU} giây): {so(kq['nen']['khac'])}% cả máy."] if kq.get("nen") else []), ""]
    kl = kq["ket_qua"]
    hang = [(f"**{th}**", x) for th, x in kl.items()] + [(f"{l['truong_hop']}, lần {i}{' (nhiễu)' if l['nhieu'] else ''}", l["so_lieu"]) for i, l in enumerate(ds, 1)]
    ra += ["## Kết quả", "", "Khung/giây tính từ thời điểm từng khung được xử lý xong. Trung vị và thấp nhất tính theo cửa sổ 5 giây.", "",
           f"| Trường hợp | Số lần tính | Giám sát, khung/giây | Trung vị | Thấp nhất | Khoảng trống dài nhất (giây) | Thời gian có ít hơn {n_khung} khung/{n_giay} giây "
           "| Cổng nhận, khung/giây | Lượt cổng | Thấy mặt → kết quả, trung vị (ms) | Kết luận |", "|---" * 11 + "|"]
    for th, x in kl.items():
        g, c = x.get("giam_sat"), x.get("cong")
        ra.append(f"| {th} | {x['so_lan']} | " + (" | ".join((so(g["khung_giay"], 2), so(g["trung_vi"], 2), so(g["thap_nhat"], 2), so(g["khoang_trong"], 2),
                                                              so(g["thieu_khung"]) + "%")) if g else "– | – | – | – | –")
                  + " | " + (f"{so(c['khung_giay'])} | {c['so_luot']} | {so(c['ms'][1], 0) if c['ms'] else '–'}" if c else "– | – | –")
                  + f" | {x.get('ket_luan', '–')} |")
    if canh_bao := [f"- **CẢNH BÁO, {th}:** hai vòng lệch nhau trên {LECH_VONG}%: {'; '.join(x['lech_vong'])}." for th, x in kl.items() if x.get("lech_vong")]:
        ra += ["", *canh_bao]
    ra += ["", "## Thời gian mỗi khung của giám sát (ms)", "", "Mỗi ô: trung bình / trung vị / phân vị 95. Dòng in đậm là số gộp của trường hợp, các dòng sau là từng lần đo.", "",
           "| Trường hợp | " + " | ".join(BUOC) + " | Các bước cộng lại so với tổng |", "|---" * (len(BUOC) + 2) + "|"]
    for th, x in hang:
        if b := x.get("buoc_ms"):
            ra.append(f"| {th} | " + " | ".join(" / ".join(so(v) for v in b[t]) for t in BUOC)
                      + f" | {so(100 * sum(b[t][0] for t in BUOC[:-1]) / b['Tổng'][0], 2)}% |")
    ra += [""] + [f"- YOLO ở {th}: trung vị {so(b['YOLO'][1])} ms, {'dưới' if b['YOLO'][1] < MOC_YOLO else 'KHÔNG dưới'} mốc tham khảo {MOC_YOLO} ms."
                  for th, x in kl.items() if (b := x.get("buoc_ms"))]
    ra += ["", "## CPU (% cả máy), RAM", "",
           "| Trường hợp | Ứng dụng SafeGate | Edge của phép đo | Ứng dụng khác (gồm diệt virus) | Riêng diệt virus | Công cụ đo | Cả máy | RAM lớn nhất của ứng dụng (MB) "
           "| Xung CPU trung bình; thấp nhất (MHz) |", "|---" * 9 + "|"]
    for th, x in hang:
        if "cpu" in x:
            c, m = x["cpu"], x["xung_mhz"]
            ra.append(f"| {th} | {so(c['ung_dung'])} | {so(c['edge']) if 'D' in th else '–'} | {so(c['khac'])} | {so(c['diet_virus'])} | {so(c['cong_cu'])} | "
                      f"{so(c['ca_may'])} | {x['ram_mb']} | {f'{m[0]:.0f}; {m[1]:.0f}' if m else 'không lấy được'} |")
    ra += ["", "## Từng lần đo", "", f"Thiếu khung: % thời gian có ít hơn {n_khung} khung trong {n_giay} giây gần nhất.", "",
           "| Lần | Giờ | Vòng | Trường hợp | Giám sát, khung/giây | Trung vị | Thấp nhất | Khoảng trống dài nhất (giây) | Thiếu khung | Cổng, khung/giây "
           "| Lượt cổng | Thấy mặt → kết quả, trung vị (ms) | Ứng dụng khác | Cả máy | Cắm sạc | Nhiễu |", "|---" * 16 + "|"]
    for i, l in enumerate(ds, 1):
        x = l["so_lieu"]
        g, c = x.get("giam_sat"), x.get("cong")
        ra.append(f"| {i} | {l['luc']} | {l['vong']} | {l['truong_hop']} | "
                  + (" | ".join((so(g["khung_giay"], 2), so(g["trung_vi"], 2), so(g["thap_nhat"], 2), so(g["khoang_trong"], 2), so(g["thieu_khung"]) + "%"))
                     if g else "– | – | – | – | –")
                  + " | " + (f"{so(c['khung_giay'])} | {c['so_luot']} | {so(c['ms'][1], 0) if c['ms'] else '–'}" if c else "– | – | –")
                  + f" | {so(x['cpu']['khac'])}% | {so(x['cpu']['ca_may'])}% | {'có' if l['cam_sac'] else 'KHÔNG'} | "
                  + ("; ".join(l["nhieu"]) or "không") + " |")
    if loi := [f"- **Lỗi trong nhật ký ứng dụng, lần {i}:** `{x}`" for i, l in enumerate(ds, 1) for x in l["nhat_ky"]]:
        ra += ["", *loi]
    ra += ["", f"## Các lúc giám sát dưới {CHAM_FPS} khung/giây", ""]
    cham = [f"| {i} ({l['truong_hop']}) | {so(k * l['giay'] / len(l['cua_so']), 0)}–{so((k + 1) * l['giay'] / len(l['cua_so']), 0)} | {so(f, 2)} | {so(c['ca_may'])}% | "
            + ", ".join(f"{t} {so(v)}%" for t, v in c["nhieu_nhat"]) + " |"
            for i, l in enumerate(ds, 1) if l["truong_hop"] != "A"
            for k, (f, c) in enumerate(zip(nhip([k[0] for k in l["khung"]], 0, l["giay"], gs)["cua_so"], l["cua_so"])) if f < CHAM_FPS]
    ra += ["| Lần đo | Giây | Khung/giây | CPU cả máy | 5 chương trình tốn CPU nhất |", "|---" * 5 + "|", *cham] if cham else ["Không có."]
    ra += ["", "## Cách đo", "",
           "- Ứng dụng web thật (`create_app` + uvicorn) trên CSDL SQLite tạm. Mẫu khuôn mặt chỉ đọc từ CSDL thật; tên người là tên giả.",
           "- Từng bước: bọc các hàm của giám sát từ bên ngoài, không sửa ứng dụng. \"Theo dõi và quy tắc\" là phần còn lại của bước xử lý khung sau khi trừ YOLO, "
           "tìm mặt, nhận dạng. \"Tổng\" đo riêng, từ lúc nhận khung tới lúc vòng lặp đòi khung tiếp theo, nên cột cuối cùng của bảng là phép kiểm tra thật.",
           "- \"Tìm mặt\", \"Nhận dạng mặt\" tính trên mọi khung, kể cả khung không cần tìm mặt (tính là 0). Ảnh và clip minh chứng ghi ở luồng riêng: chỉ tính vào CPU.",
           "- CPU tính theo thời gian, đo từ một tiến trình ngoài ứng dụng, mỗi 5 giây một lần. RAM là mức cao nhất từ lúc khởi động, gồm cả lúc nạp mô hình.",
           "- Số liệu từng khung, từng lượt, từng cửa sổ 5 giây (kèm 5 chương trình tốn CPU nhất) nằm trong tệp `.json` cùng tên.", ""]
    return "\n".join(ra)


def ghi(kq: dict, dich: Path) -> None:
    """Ghi lai ca hai tep sau moi lan do; ghi ra tep tam roi doi ten, bi ngat giua chung van con ban truoc."""
    kq["ket_qua"] = ket_luan(kq, kq["giam_sat"])
    dich.parent.mkdir(parents=True, exist_ok=True)
    for duoi, chu in ((".json", json.dumps(kq, ensure_ascii=False)), (".md", bao_cao(kq))):
        tam = dich.with_name(dich.name + duoi + ".tmp")
        tam.write_text(chu, encoding="utf-8")
        os.replace(tam, dich.with_name(dich.name + duoi))


# --- boc do trong tien trinh chay giam sat ---
class DoKhung:
    """Do gio tung buoc cua vong giam sat, boc tu ben ngoai. Chi luong giam sat ghi `khung`, chi luong cong ghi `luot`."""

    def __init__(self):
        self.khung: list[tuple] = []      # (luc xu ly xong, so ms cua tung buoc trong BUOC)
        self.luot: list[tuple] = []       # (luc co ket qua, ms tu luc thay mat)
        self.nhip_cong: list[tuple] = []  # (luc, so thu tu khung moi nhat cua cong)
        self.co_khung: tuple | None = None  # (rong, cao) cua khung giam sat
        self._ms = dict.fromkeys(("quy_trinh", "yolo", "tim_mat", "nhan_dang", "su_kien"), 0.0)

    def boc(self, buoc: str, ham):
        ms, dong_ho = self._ms, time.perf_counter

        def chay(*a, **kw):
            t = dong_ho()
            try:
                return ham(*a, **kw)
            finally:
                ms[buoc] += dong_ho() - t
        return chay

    def mo_hinh(self, m):
        """MoHinh cua giam sat, voi cac ham duoc goi trong vong xu ly co do gio. tim_mat_anh (luong ghi anh) giu nguyen."""
        class PhatHien:
            names = m.phat_hien.names
            __call__ = staticmethod(self.boc("yolo", m.phat_hien))
        m.phat_hien = PhatHien()
        m.tim_mat.detect = self.boc("tim_mat", m.tim_mat.detect)
        m.can_mat.align = self.boc("nhan_dang", m.can_mat.align)
        m.nhan_dang.embed = self.boc("nhan_dang", m.nhan_dang.embed)
        return m

    @contextlib.contextmanager
    def gan(self):
        """Trong khoi `with`: GiamSatService dung cac ban co do gio. Ten nao trong app/, src/ bi doi thi bao loi ngay, khong do sai."""
        import app.giam_sat_service as dv
        import src.giam_sat.quy_trinh as qt

        def lop(goc, ham, buoc):
            return type(goc.__name__, (goc,), {ham: self.boc(buoc, getattr(goc, ham))})
        with mock.patch.multiple(dv, khung_tu_camera=self._nguon(dv.khung_tu_camera), XuLySuKien=lop(dv.XuLySuKien, "khung", "su_kien"),
                                 SoKhop=lop(dv.SoKhop, "__call__", "nhan_dang")), \
                mock.patch.object(qt, "QuyTrinh", lop(qt.QuyTrinh, "__call__", "quy_trinh")):
            yield self

    def _nguon(self, goc):
        """khung_tu_camera co ghi moc: tu luc giao khung toi luc vong lap doi khung ke tiep la tong thoi gian cua khung do."""
        def chay(*a, **kw):
            for giay, khung in goc(*a, **kw):
                if khung is None:
                    yield giay, None
                    continue
                self.co_khung = khung.shape[1::-1]
                self._ms.update(dict.fromkeys(self._ms, 0.0))
                t = time.perf_counter()
                yield giay, khung
                xong, ms = time.perf_counter(), self._ms
                quy_tac = ms["quy_trinh"] - ms["yolo"] - ms["tim_mat"] - ms["nhan_dang"]
                self.khung.append((xong, *(round(1000 * x, 2) for x in (ms["yolo"], quy_tac, ms["tim_mat"], ms["nhan_dang"], ms["su_kien"], xong - t))))
        return chay

    def luot_cong(self, ham):
        """Boc GateService._on_result."""
        def chay(r):
            self.luot.append((time.perf_counter(), r.get("tu_luc_thay_mat_ms")))
            return ham(r)
        return chay


def cau_hinh_tam(tam: Path, nguon_cong: str, nguon_giam_sat: str):
    """Cau hinh ung dung nhu that, tru CSDL, khoa ky cookie, nguon hinh va moi thu muc co ghi tep."""
    from app.config import load_app_config
    cfg = load_app_config()
    cfg.database_url, cfg.secret_key = "sqlite:///" + (tam / TEN_CSDL).as_posix(), secrets.token_urlsafe(32)
    cfg.settings["paths"].update({k: tam / k for k in ("check_images", "face_samples", "giam_sat", "ho_so")})
    cfg.gate_source, cfg.giam_sat_source, cfg.gate_enabled, cfg.giam_sat_enabled = nguon_cong, nguon_giam_sat, True, True
    cfg.zalo_enabled = False  # vi pham trong video do khong duoc gui toi Zalo that
    return cfg


def tao_csdl_tam(tep: Path, mat_khau: str) -> None:
    """CSDL SQLite tam: to, ca, cong, tai khoan demo, va cong nhan ten gia voi mau khuon mat CHI DOC tu CSDL trong .env."""
    from sqlalchemy.exc import SQLAlchemyError

    from app.config import load_app_config
    from app.db import Database, utcnow
    from app.models import FaceSample, Gate, Worker
    from app.phien_ban_csdl import tao_bang_moi
    from app.services.nhan_dien import vector_to_embedding
    from scripts.seed_demo import FULL_FRAME, seed_shift, seed_tai_khoan_demo, seed_teams
    from scripts.xem_giam_sat import doc_mau
    from src.face.recognizers.factory import mo_hinh_dang_dung
    cfg = load_app_config()
    cfg.demo_password = mat_khau
    try:
        mau = doc_mau(cfg.settings)
    except SQLAlchemyError as e:
        sys.exit(f"Lỗi: không đọc được mẫu khuôn mặt từ CSDL ({type(e).__name__}). MariaDB đã chạy chưa?")
    if not mau:
        sys.exit("Lỗi: CSDL chưa có công nhân nào đủ mẫu khuôn mặt, đo sẽ không giống thật.")
    _, phien_ban, chieu = mo_hinh_dang_dung(cfg.settings["face"])
    db = Database("sqlite:///" + tep.as_posix())
    try:
        tao_bang_moi(db)
        with db.session() as s, contextlib.redirect_stdout(io.StringIO()):
            seed_teams(s)
            seed_shift(s, cfg.settings)
            for ma, cac_vector in mau.items():
                s.add(Worker(code=ma, full_name=f"Người thử {ma}", consent_at=utcnow(), samples=[
                    FaceSample(embedding=vector_to_embedding(v, chieu), quality=1.0, thumb_path="", source="upload", model_version=phien_ban, dim=chieu)
                    for v in cac_vector]))
            s.add(Gate(name="Cổng thử", camera_source=VIDEO_CONG, zone=FULL_FRAME, rotate=0))
            s.commit()
            seed_tai_khoan_demo(s, cfg)
    finally:
        db.engine.dispose()


def con(a) -> None:
    """Tien trinh con: ung dung web that theo truong hop a.con. In SAN_SANG khi moi phan da chay; stdin dong thi tat nhu Ctrl+C roi in so lieu tho."""
    import uvicorn

    import app.main as web
    from app.gate_service import DANG_CHAY, LOI
    from app.giam_sat_service import nap_mo_hinh
    do, co_cong, co_giam_sat = DoKhung(), a.con != "B", a.con != "A"
    with do.gan():
        ud = web.create_app(cau_hinh_tam(Path(a.tam), str(ROOT / VIDEO_CONG), str(ROOT / VIDEO_GIAM_SAT)), start_gate=co_cong, start_giam_sat=co_giam_sat,
                            giam_sat_models=lambda st: do.mo_hinh(nap_mo_hinh(st)))
        cong, gs = ud.state.gate, ud.state.giam_sat
        cong._on_result = do.luot_cong(cong._on_result)

        def theo_doi():
            da_bao = False
            while True:
                doc = cong.reader
                if doc is not None:
                    do.nhip_cong.append((time.perf_counter(), doc.latest_id))
                if not da_bao:
                    if LOI in (cong.trang_thai, gs.trang_thai_chay):
                        print("LOI", cong.loi or gs.loi, flush=True)
                        return
                    if (not co_cong or cong.trang_thai == DANG_CHAY) and (not co_giam_sat or do.khung):
                        da_bao = True
                        print("SAN_SANG", flush=True)
                time.sleep(0.2)

        def tat():
            sys.stdin.read()
            signal.raise_signal(signal.SIGINT)
        for viec in (theo_doi, tat):
            threading.Thread(target=viec, daemon=True).start()
        with contextlib.suppress(KeyboardInterrupt):
            uvicorn.Server(uvicorn.Config(ud, host="127.0.0.1", port=a.cong, timeout_graceful_shutdown=3, access_log=False)).run()
    print("KQ " + json.dumps({"khung": do.khung, "luot": do.luot, "nhip_cong": do.nhip_cong}), flush=True)


@contextlib.contextmanager
def giam_sat_kem(nguon: str, nguon_cong: str):
    """Chay GiamSatService ngay trong tien trinh nay (scripts/do_truc_tiep.py --kem-giam-sat), CSDL va thu muc tam. Vao khoi `with` khi giam sat da
    chay on dinh. nguon: tep video, hoac "env" = GIAM_SAT_SOURCE."""
    from app.db import Database
    from app.giam_sat_service import TRUNG_NGUON, GiamSatService, nap_mo_hinh
    from app.services.nhan_dien import NhanDien
    from src.checkpoint.nguon_rtsp import chon_nguon
    do = DoKhung()
    try:
        nguon = chon_nguon(nguon)
    except ValueError as e:
        sys.exit(f"Lỗi: {e}")
    with thu_muc_tam("tam_truc_tiep") as tam, do.gan():
        tao_csdl_tam(tam / TEN_CSDL, secrets.token_urlsafe(12))
        cfg = cau_hinh_tam(tam, str(nguon_cong), nguon)
        db = Database(cfg.database_url)
        dv = GiamSatService(cfg, db, NhanDien(cfg.settings["face"]), cfg.settings["paths"]["giam_sat"], models_factory=lambda st: do.mo_hinh(nap_mo_hinh(st)))
        dv.start()
        try:
            het = time.monotonic() + CHO_SAN_SANG
            while not do.khung:
                if dv.loi == TRUNG_NGUON or time.monotonic() > het:
                    sys.exit(f"Lỗi: giám sát không chạy được: {dv.trang_thai()['loi']}")
                time.sleep(0.2)
            time.sleep(BO_DAU)
            yield do
        finally:
            dv.stop()
            db.engine.dispose()


# --- phan do, nam ngoai ung dung ---
def chup_tien_trinh() -> dict[int, TT]:
    """Moi tien trinh cua may bang MOT lenh goi Windows. psutil hoi tung tien trinh: ~0,6 giay CPU moi lan chup tren may nay, qua nang de do."""
    nt, co, can = ctypes.WinDLL("ntdll"), 1 << 20, ctypes.c_ulong()
    while True:
        b = ctypes.create_string_buffer(co)
        ma = nt.NtQuerySystemInformation(5, b, co, ctypes.byref(can)) & 0xffffffff  # SystemProcessInformation
        if ma == 0:
            break
        if ma != 0xC0000004:  # khac "bo dem nho qua"
            raise OSError(f"NtQuerySystemInformation: {ma:#x}")
        co = can.value + 65536
    ra, i = {}, 0
    while True:  # cau truc SYSTEM_PROCESS_INFORMATION, ban 64 bit
        ke_tiep, = struct.unpack_from("I", b, i)
        tao, user, kernel, dai, dia_chi = struct.unpack_from("qqqH6xQ", b, i + 32)
        pid, cha = struct.unpack_from("QQ", b, i + 80)
        ram, = struct.unpack_from("Q", b, i + 136)
        ra[pid] = TT(ctypes.wstring_at(dia_chi, dai // 2) if dai else "Idle", cha, tao, (user + kernel) / 1e7, ram)
        if not ke_tiep:
            return ra
        i += ke_tiep


class XungCpu:
    """Xung that trung binh cac nhan (MHz) ke tu lan doc truoc, tu bo dem "Actual Frequency" cua Windows; khong co thi None."""

    def __init__(self):
        self.pdh, self.q, self.c = ctypes.WinDLL("pdh"), ctypes.c_void_p(), ctypes.c_void_p()
        self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.q))
        self.pdh.PdhAddEnglishCounterW(self.q, r"\Processor Information(_Total)\Actual Frequency", None, ctypes.byref(self.c))

    def doc(self) -> float | None:
        gt = (ctypes.c_double * 2)()  # PDH_FMT_COUNTERVALUE: trang thai, gia tri
        ok = self.pdh.PdhCollectQueryData(self.q) == 0 and self.pdh.PdhGetFormattedCounterValue(self.c, 0x200, None, gt) == 0  # PDH_FMT_DOUBLE
        return round(gt[1]) if ok else None


def cam_sac() -> bool:
    pin = psutil.sensors_battery()
    return pin is None or bool(pin.power_plugged)


def lay_mau(giay: float, goc: dict) -> tuple[float, list[dict]]:
    """Cho `giay` giay, chup tien trinh o dau va cuoi moi cua so. Tra ve (luc bat dau, so lieu CPU tung cua so)."""
    n, xung, truoc, ra = max(1, round(giay / CUA_SO)), XungCpu(), None, []
    dau = time.perf_counter()
    for k in range(n + 1):
        time.sleep(max(0.0, dau + k * giay / n - time.perf_counter()))
        nay = time.perf_counter(), chup_tien_trinh(), xung.doc(), cam_sac()
        if truoc is not None:
            ra.append({**chia_cpu(truoc[1], nay[1], nay[0] - truoc[0], os.cpu_count(), goc), "xung_mhz": nay[2], "cam_sac": truoc[3] and nay[3]})
        truoc = nay
    return dau, ra


class TienTrinh:
    """Tien trinh con cua cong cu. Dong stdin thi no tu tat; cong cu chet giua chung thi Windows dong ho. Qua han moi buoc dung, chi dung cay tien
    trinh cua chinh no."""

    def __init__(self, lenh: list[str], tep_log: Path, **moi_truong):
        self.tep_log = tep_log
        with open(tep_log, "w", encoding="utf-8") as log:
            self.p = subprocess.Popen(lenh, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log, text=True, encoding="utf-8",
                                      errors="replace", creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, env={**os.environ, **moi_truong})
        self._dong: queue.Queue = queue.Queue()
        threading.Thread(target=self._doc, daemon=True).start()

    def _doc(self) -> None:
        with self.p.stdout:
            for x in self.p.stdout:
                self._dong.put(x)
        self._dong.put(None)

    def cho(self, dau: str, han: float) -> str:
        """Phan con lai cua dong dau tien bat dau bang `dau`."""
        het, dong = time.monotonic() + han, ""
        while dong is not None and time.monotonic() < het:
            try:
                dong = self._dong.get(timeout=0.5)
            except queue.Empty:
                continue
            if dong and dong.startswith(dau):
                return dong[len(dau):].strip()
            if dong and dong.startswith("LOI "):
                sys.exit(f"Lỗi khi khởi động: {dong[4:].strip()}")
        sys.exit(f"Lỗi: {self.tep_log.stem} {'đã thoát' if dong is None else f'quá {han} giây'}, chưa in {dau.strip()}. Nhật ký:\n"
                 + self.tep_log.read_text(encoding="utf-8", errors="replace")[-1500:])

    def bao_tat(self) -> None:
        with contextlib.suppress(OSError):
            self.p.stdin.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.bao_tat()
        try:
            self.p.wait(CHO_TAT)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(psutil.Error):
                goc = psutil.Process(self.p.pid)
                for x in [*goc.children(recursive=True), goc]:
                    with contextlib.suppress(psutil.Error):
                        x.kill()


def _xoa(p: Path, han: float = 20) -> bool:
    """Xoa thu muc; Edge vua dong con giu tep mot luc nen thu lai."""
    het = time.monotonic() + han
    while p.exists():
        shutil.rmtree(p, ignore_errors=True)
        if time.monotonic() > het:
            break
        if p.exists():
            time.sleep(0.5)
    return not p.exists()


@contextlib.contextmanager
def thu_muc_tam(ten: str = "tam"):
    """runs/do_toc_do_giam_sat/<ten>: tao moi, xoa khi ra khoi khoi `with`, ke ca khi loi hay Ctrl+C. Con sot tu lan bi tat ngang thi xoa truoc."""
    tam = ROOT / "runs/do_toc_do_giam_sat" / ten
    if not _xoa(tam):
        sys.exit(f"Lỗi: không xoá được thư mục tạm cũ {tam}. Có lần đo khác đang chạy không?")
    tam.mkdir(parents=True)
    try:
        yield tam
    finally:
        if not _xoa(tam):
            print(f"CẢNH BÁO: chưa xoá được thư mục tạm {tam}. Trong đó có bản sao mẫu khuôn mặt, hãy xoá tay.")


def _cong_trong() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _web_dang_chay() -> bool:
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", 8000)) == 0


def loi_trong_nhat_ky(chu: str) -> list[str]:
    """Dong bao loi cua ung dung va dong ten loi duoi moi Traceback; bo phan than Traceback va tham so SQL (co the la vector)."""
    return [x[:200] for x in re.findall(r"^(?:ERROR|WARNING:\s+Giam sat|[\w.]+(?:[Ee]rror|Exception)\b).*", chu, re.M)][:5]


def do_mot_lan(truong_hop: str, giay: float, tam: Path, mat_khau: str) -> dict:
    """Mot lan do trong tien trinh rieng. tam: thu muc rieng cua lan nay, da co CSDL."""
    luc, cong = datetime.now(), _cong_trong()
    lenh = [sys.executable, str(Path(__file__).resolve()), "--con", truong_hop, "--tam", str(tam), "--cong", str(cong)]
    with TienTrinh(lenh, tam / "ung_dung.log") as ud:
        ud.cho("SAN_SANG", CHO_SAN_SANG)
        goc = {os.getpid(): "cong_cu", ud.p.pid: "ung_dung"}
        with contextlib.ExitStack() as mo:
            if truong_hop == "D":
                edge = mo.enter_context(TienTrinh([shutil.which("node"), str(ROOT / "scripts/mo_trang_giam_sat.mjs"), f"http://127.0.0.1:{cong}", TAI_KHOAN,
                                                   str(tam / "edge")], tam / "edge.log", DO_MAT_KHAU=mat_khau))
                edge.cho("SAN_SANG", 60)
                goc[edge.p.pid] = "edge"
            time.sleep(BO_DAU)
            dau, cua_so = lay_mau(giay, goc)
            nhat_ky = ud.tep_log.read_text(encoding="utf-8", errors="replace")  # loi sinh ra sau day la do dong Edge, tat ung dung: khong thuoc phep do
            if truong_hop == "D" and edge.p.poll() is not None:
                sys.exit("Lỗi: cửa sổ Edge của phép đo bị đóng giữa chừng.")
        ud.bao_tat()
        tho = json.loads(ud.cho("KQ ", 120))
    nhip_cong = [x for x in tho["nhip_cong"] if dau <= x[0] <= dau + giay]
    return {"truong_hop": truong_hop, "luc": f"{luc:%H:%M:%S}", "giay": giay,
            "khung": [[round(t - dau, 3), *ms] for t, *ms in tho["khung"] if t >= dau - BO_DAU],
            "luot": [[round(t - dau, 3), ms] for t, ms in tho["luot"] if dau <= t < dau + giay],
            "fps_cong": round((nhip_cong[-1][1] - nhip_cong[0][1]) / (nhip_cong[-1][0] - nhip_cong[0][0]), 2) if len(nhip_cong) > 1 else 0.0,
            "cua_so": cua_so, "cam_sac": all(c["cam_sac"] for c in cua_so), "nhat_ky": loi_trong_nhat_ky(nhat_ky)}


def _lenh(*a) -> str:
    return subprocess.run(a, cwd=ROOT, capture_output=True, text=True, errors="replace").stdout.strip()


def thong_tin_do(chinh_thuc: bool) -> dict:
    """Phan dau cua bao cao: may, ma nguon, cau hinh dang dung."""
    from scripts.do_truc_tiep import thong_tin_may
    st = load_settings()
    nguon = _lenh("powercfg", "/getactivescheme")
    return {"chay_thu": not chinh_thuc, "xong": False, "bat_dau": f"{datetime.now():%d/%m/%Y %H:%M}", "giay_do": GIAY_DO if chinh_thuc else GIAY_THU,
            "so_vong": len(VONG) if chinh_thuc else 1, "may": thong_tin_may(), "che_do_nguon": nguon.rpartition("(")[2].rstrip(")") or "không rõ",
            "ma_nguon": f"commit {_lenh('git', 'rev-parse', '--short', 'HEAD')}" + (" và thay đổi chưa commit" if _lenh("git", "status", "--porcelain") else ""),
            "phien_ban": {x: metadata.version(x) for x in ("ultralytics", "openvino")}, "che_do_cong": st["gate"]["che_do"],
            "nhan_dang": st["face"]["recognizer"], "giam_sat": {k: str(v) if k == "model" else v for k, v in st["giam_sat"].items() if k != "nguon"}, "lan_do": []}


def kiem_tra_truoc(chinh_thuc: bool) -> dict | None:
    """Thieu thu gi thi bao ngay. Chinh thuc: may phai ranh va cam sac; tra ve CPU nen."""
    thieu = [x for x in (VIDEO_GIAM_SAT, VIDEO_CONG, "frontend/dist/index.html", "frontend/node_modules/@playwright/test") if not (ROOT / x).exists()]
    if thieu or not shutil.which("node"):
        sys.exit(f"Lỗi: thiếu {', '.join(thieu) or 'node'}.")
    if not chinh_thuc:
        if _web_dang_chay():
            print("Lưu ý: ứng dụng web đang chạy ở cổng 8000, số chạy thử sẽ thấp hơn thật.")
        return None
    if _web_dang_chay():
        sys.exit("Lỗi: ứng dụng web đang chạy ở cổng 8000. Tắt .\\web rồi chạy lại.")
    if not cam_sac():
        sys.exit("Lỗi: máy đang dùng pin. Cắm sạc rồi chạy lại.")
    print("Đóng các ứng dụng nặng (trình duyệt, Imou, Label Studio, VS Code...), chờ phần mềm diệt virus quét xong. Không dùng máy trong lúc đo.\n"
          f"Đang đo CPU nền trong {BO_DAU} giây...", flush=True)
    cs = lay_mau(BO_DAU, {os.getpid(): "cong_cu"})[1]
    khac = statistics.fmean(c["khac"] for c in cs)
    print(f"CPU nền {so(khac)}% cả máy. Nhiều nhất: " + ", ".join(f"{t} {so(v)}%" for t, v in cs[-1]["nhieu_nhat"]))
    if khac > NHIEU_KHAC:
        sys.exit(f"Lỗi: CPU nền quá {NHIEU_KHAC}%, mọi lần đo sẽ bị tính là nhiễu. Đóng bớt ứng dụng rồi chạy lại.")
    return {"khac": khac}


def chay(chinh_thuc: bool) -> Path:
    """Do het cac truong hop, ghi ket qua sau moi lan. Tra ve duong dan tep .md."""
    nen, kq = kiem_tra_truoc(chinh_thuc), thong_tin_do(chinh_thuc)
    kq["nen"] = nen
    dich = ROOT / ("docs/bao_cao/ket_qua_goc" if chinh_thuc else "runs/do_toc_do_giam_sat") / f"toc_do_giam_sat_{datetime.now():%Y%m%d_%H%M}"
    ke_hoach = [(v, th) for v in range(1, kq["so_vong"] + 1) for th in VONG[v - 1]]
    mot_lan = BO_DAU + kq["giay_do"] + 25  # 25: khoi dong va tat, uoc tinh; sau lan dau thi lay so that
    print(f"Sẽ đo {len(ke_hoach)} lần, dự kiến khoảng {round((len(ke_hoach) * (mot_lan + NGHI) - NGHI) / 60)} phút"
          + (f"; mỗi lần nhiễu phải đo lại thêm khoảng {round((mot_lan + NGHI) / 60)} phút." if chinh_thuc else "."), flush=True)
    # man hinh tat hoac may ngu thi so do sai: xin Windows giu may thuc toi khi chuong trinh thoat
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000003)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
    with thu_muc_tam() as tam:
        mat_khau = secrets.token_urlsafe(12)
        tao_csdl_tam(tam / TEN_CSDL, mat_khau)
        for i, (vong, th) in enumerate(ke_hoach):
            for lai in range(1 + (DO_LAI if chinh_thuc else 0)):
                if kq["lan_do"]:
                    time.sleep(NGHI)
                print(f"[{i + 1}/{len(ke_hoach)}] Vòng {vong}, {th}: {TRUONG_HOP[th]}{f' (đo lại lần {lai})' if lai else ''}...", flush=True)
                rieng, bd = tam / f"lan_{len(kq['lan_do']) + 1}", time.monotonic()
                rieng.mkdir()
                shutil.copy(tam / TEN_CSDL, rieng)
                l = do_mot_lan(th, kq["giay_do"], rieng, mat_khau)
                _xoa(rieng)
                if th != "A" and not any(0 <= k[0] < l["giay"] for k in l["khung"]):
                    sys.exit("Lỗi: giám sát không xử lý được khung nào trong lúc đo.")
                x = tinh([l], kq["giam_sat"])
                l |= {"vong": vong, "nhieu": ly_do_nhieu(x["cpu"]["khac"], l["cam_sac"]), "so_lieu": x}
                kq["lan_do"].append(l)
                kq["xong"] = i + 1 == len(ke_hoach) and (not l["nhieu"] or not chinh_thuc or lai == DO_LAI)
                ghi(kq, dich)
                mot_lan, g, c = time.monotonic() - bd, x.get("giam_sat"), x.get("cong")
                print("   " + "; ".join(([f"giám sát {so(g['khung_giay'], 2)} khung/giây, thiếu khung {so(g['thieu_khung'])}% thời gian"] if g else [])
                                        + ([f"cổng {so(c['khung_giay'])} khung/giây, {c['so_luot']} lượt"] if c else [])
                                        + [f"ứng dụng khác {so(x['cpu']['khac'])}% CPU"] + [f"NHIỄU: {n}" for n in l["nhieu"]])
                      + f". Còn khoảng {round((len(ke_hoach) - i - 1) * (mot_lan + NGHI) / 60)} phút.", flush=True)
                if not l["nhieu"]:
                    break
    return dich.with_name(dich.name + ".md")


def main() -> None:
    from scripts.mariadb_cli import in_duoc_tieng_viet
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Đo tốc độ giám sát phòng lab và cổng trên cùng một máy.")
    che_do = ap.add_mutually_exclusive_group(required=True)
    che_do.add_argument("--thu", action="store_true", help=f"Chạy thử: mỗi trường hợp {GIAY_THU} giây, 1 vòng, ghi vào runs/. Không dùng cho báo cáo.")
    che_do.add_argument("--chinh-thuc", action="store_true", help=f"Đo chính thức: mỗi trường hợp {GIAY_DO} giây, 2 vòng, ghi vào docs/bao_cao/ket_qua_goc/.")
    che_do.add_argument("--con", choices=list(TRUONG_HOP), help=argparse.SUPPRESS)
    ap.add_argument("--tam", help=argparse.SUPPRESS)
    ap.add_argument("--cong", type=int, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.con:
        return con(a)

    def dung(*_):
        signal.signal(signal.SIGINT, signal.SIG_IGN)  # bam Ctrl+C lan nua khong cat ngang viec don dep
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT, dung)
    signal.signal(signal.SIGBREAK, dung)
    try:
        print(f"Xong. Kết quả: {chay(a.chinh_thuc)}")
    except KeyboardInterrupt:
        sys.exit("Đã dừng theo yêu cầu, thư mục tạm đã xoá. Các lần đo đã xong vẫn nằm trong tệp kết quả, ghi là chưa đo xong.")


if __name__ == "__main__":
    main()
