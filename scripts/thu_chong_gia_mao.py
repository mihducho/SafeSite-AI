"""Thu chong gia mao truc tiep voi webcam (PROMPT DA1 B.2, E.3; cach do theo quyet dinh sau C.5, 23/12/2026).

Nhom (--nhom, theo thu tu):
  that       mat that (mac dinh 30 luot)
  dt_sat     anh khuon mat tren dien thoai, dua SAT camera (mat trong anh to)
  dt_thuong  anh tren dien thoai o khoang cach thuong (nhu nguoi dung o cong)
  anh_in     anh khuon mat in ra giay
  video      video khuon mat phat lai tren dien thoai / man hinh
  (moi kieu tan cong mac dinh 8 lan: 4 kieu x 8 = 32 lan >= 30)
Moi luot do HAI lan lien tiep, giong luat hai buoc o cong (app/services/luot.py): lan A (luot dau), nghi khoang 1 giay
("moi nhin thang camera"), lan B (thu lai). Moi lan lay chong_gia_mao.so_khung_toi_thieu khung co mat chinh (nhu cong
dung som), ghi diem "that" cua TUNG mo hinh (MiniFASNet V2, V1SE neu da tai) tung khung.
Tu do tinh cho MOI nguong (0,30 -> 0,95) va cho V2 rieng / V2 + V1SE ghep (trung binh xac suat 2 mo hinh):
  - nguoi that bi chan nham lan dau (A < nguong) va SAU lan thu lai (ca A va B < nguong: bi ghi GIA_MAO);
  - tan cong lot ngay lan dau (A >= nguong) va lot trong 2 lan (A hoac B >= nguong), theo tung kieu.
Tieu chi bat mac dinh (quyet dinh 23/12/2026): nguoi that bi chan nham sau lan thu lai <= 5 %. Script chi bao so; nguoi
duyet quyet. KHONG luu anh, KHONG tinh vector, KHONG qua CSDL. Cua so xem truoc chi hien tren man hinh (--khong-hien).

Truoc khi chay: TAT ung dung web (.\\web): camera chi cho 1 chuong trinh mo.
Chay:
  .venv\\Scripts\\python.exe scripts\\thu_chong_gia_mao.py                                  (du 5 nhom)
  .venv\\Scripts\\python.exe scripts\\thu_chong_gia_mao.py --nhom dt_sat video --so-lan-tan-cong 5
Ket qua: <--out>/<thoi_gian>_thu_chong_gia_mao.md va .json (chi co so).
"""
import argparse
import copy
import json
import socket
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from do_truc_tiep import an_nguon, thong_tin_may  # noqa: E402
from src.checkpoint.camera import CameraError, CameraReader  # noqa: E402
from src.config import load_settings, project_path  # noqa: E402
from src.face.analyze import chon_mat_chinh_khong_yolo, zone_x_range  # noqa: E402
from src.face.anti_spoof import AntiSpoof  # noqa: E402
from src.face.face_detector import face_detector_from_settings, quiet_opencv_logs  # noqa: E402
from src.zone.zone import load_gate, zone_to_pixels  # noqa: E402

MINIFASNET = "weights/face/minifasnet/minifasnet_v2.onnx"
MINIFASNET_V1SE = "weights/face/minifasnet/minifasnet_v1se.onnx"
CUA_SO = "Thu chong gia mao (q: dung)"
NGUONG = [float(round(x, 2)) for x in np.arange(0.30, 0.9501, 0.05)]
TIEU_CHI = 0.05  # nguoi that bi chan nham sau lan thu lai toi da 5 %
NHOM = {  # ma: (chu tren cua so, ten trong bao cao, huong dan tren cua so lenh)
    "that": ("MAT THAT", "Mặt thật",
             "Ngoi / dung truoc camera, nhin thang nhu khi di qua cong. Moi luot xong: buoc ra (hoac quay mat di) 1 giay "
             "roi vao lai; doi chut khoang cach, goc mat, anh sang giua cac luot."),
    "dt_sat": ("DIEN THOAI SAT", "Ảnh điện thoại sát camera",
               "Mo anh khuon mat (anh chup thang cua 1 nguoi) tren dien thoai, do sang cao, dua SAT camera (mat trong anh "
               "chiem phan lon khung hinh). Khong de mat that lot vao khung. Moi luot: rut ra 1 giay roi dua vao lai."),
    "dt_thuong": ("DIEN THOAI XA", "Ảnh điện thoại, khoảng cách thường",
                  "Dua dien thoai co anh khuon mat o khoang cach nguoi dung o cong (mat trong anh to bang mat that luc "
                  "dung o cong). Moi luot: rut ra 1 giay roi dua vao lai, doi goc nghieng."),
    "anh_in": ("ANH IN", "Ảnh in",
               "Gio anh khuon mat in ra giay (co the cam tay) truoc camera, khoang cach thuong. Moi luot: rut ra 1 giay "
               "roi dua vao lai."),
    "video": ("VIDEO PHAT LAI", "Video phát lại",
              "Phat video quay khuon mat 1 nguoi (co chop mat, cu dong) tren dien thoai / man hinh truoc camera. Moi luot: "
              "rut ra 1 giay roi dua vao lai."),
}


class DungSom(Exception):
    pass


def _so(v, n=3) -> str:
    return "chưa đo" if v is None else f"{v:.{n}f}".replace(".", ",")


def _pt(v) -> str:
    return "chưa đo" if v is None else f"{100 * v:.1f} %".replace(".", ",")


class BoThu:
    """Doc khung moi nhat, tim mat chinh, tinh diem "that" tung mo hinh; ve cua so xem truoc (neu bat)."""

    def __init__(self, reader, zone, s: dict, fd, spoof: AntiSpoof, hien: bool):
        self.reader, self.zone, self.fc, self.fd, self.spoof, self.hien = reader, zone, s["face"], fd, spoof, hien
        self.nguong = s["chong_gia_mao"]["nguong_that"]
        self.last_id = reader.latest_id
        self.chu = ""

    def khung_tiep(self, timeout: float = 2.0):
        """(rong_mat_px, [p_that tung mo hinh]) cua mat chinh trong khung moi; (None, None) neu khong co."""
        got = self.reader.wait_new(self.last_id, timeout)
        if got is None:
            raise CameraError(f"Khong nhan duoc khung hinh nao trong {timeout} giay")
        self.last_id, frame = got
        h, w = frame.shape[:2]
        rows = self.fd.detect(frame).rows
        zone_px = None if self.zone is None else zone_to_pixels(self.zone, w, h)
        idx = chon_mat_chinh_khong_yolo(rows, zone_x_range(zone_px, w), self.fc["min_face_px"])
        rong = ps = None
        if idx is not None:
            rong, ps = float(rows[idx][2]), [float(p) for p in self.spoof.xac_suat(frame, rows[idx])]
        if self.hien:
            self._ve(frame, rows, idx, zone_px, None if ps is None else float(np.mean(ps)))
        return rong, ps

    def _ve(self, frame, rows, idx, zone_px, p):
        img = frame.copy()
        if zone_px is not None:
            cv2.polylines(img, [np.asarray(zone_px, np.int32)], True, (200, 200, 200), 1)
        for i, r in enumerate(rows):
            x, y, w, h = (int(v) for v in r[:4])
            mau = (0, 200, 0) if i == idx and p is not None and p >= self.nguong else (0, 0, 230) if i == idx else (160, 160, 160)
            cv2.rectangle(img, (x, y), (x + w, y + h), mau, 2)
            if i == idx and p is not None:
                cv2.putText(img, f"p_that {p:.3f}", (x, max(20, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, mau, 2)
        cv2.putText(img, self.chu, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow(CUA_SO, img)
        if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
            raise DungSom()

    def lay_khung(self, so_khung: int) -> tuple[list[list[float]], list[float]]:
        """Cho co mat chinh roi lay du so_khung khung co mat chinh."""
        ps, rongs = [], []
        while len(ps) < so_khung:
            rong, p = self.khung_tiep()
            if rong is not None:
                ps.append(p)
                rongs.append(rong)
        return ps, rongs

    def cho(self, giay: float):
        t = time.perf_counter()
        while time.perf_counter() - t < giay:
            self.khung_tiep()

    def cho_roi_di(self, giay: float = 1.0, nhac_sau: float = 10.0):
        t_bat_dau, t_vang = time.perf_counter(), None
        da_nhac = False
        while True:
            rong, _ = self.khung_tiep()
            now = time.perf_counter()
            if rong is None:
                t_vang = t_vang or now
                if now - t_vang >= giay:
                    return
            else:
                t_vang = None
                if not da_nhac and now - t_bat_dau > nhac_sau:
                    print("   ... con thay mat trong khung hinh: dua mat / anh ra ngoai 1 giay.", flush=True)
                    da_nhac = True


def tb_lan(ps: list[list[float]], mo_hinh: str) -> float:
    """Diem "that" cua 1 lan (trung binh cac khung) theo V2 rieng ("v2") hoac ghep ("ghep" = TB cac mo hinh)."""
    return float(statistics.fmean(p[0] if mo_hinh == "v2" else statistics.fmean(p) for p in ps))


def chay_luot(bo: BoThu, nhom: str, i: int, so_lan: int, k: int, nguong: float, nghi: float) -> dict:
    chu, _, _ = NHOM[nhom]
    bo.chu = f"{chu} {i}/{so_lan}: dua vao khung hinh"
    print(f"[{chu} {i}/{so_lan}] cho thay mat...", flush=True)
    a, rong_a = bo.lay_khung(k)
    bo.chu = f"{chu} {i}/{so_lan}: THU LAI - moi nhin thang camera"
    bo.cho(nghi)
    b, rong_b = bo.lay_khung(k)
    x = {"nhom": nhom, "luot": i, "a": [[round(v, 4) for v in p] for p in a], "b": [[round(v, 4) for v in p] for p in b],
         "rong_mat_px": round(statistics.fmean(rong_a + rong_b))}
    for mh in ("v2", "ghep"):
        x[f"a_{mh}"], x[f"b_{mh}"] = round(tb_lan(a, mh), 4), round(tb_lan(b, mh), 4)
    lot = x["a_ghep"] >= nguong or x["b_ghep"] >= nguong
    print(f"   ghep: A {x['a_ghep']} B {x['b_ghep']} | V2: A {x['a_v2']} B {x['b_v2']} | rong mat {x['rong_mat_px']} px"
          + (f" -> {'qua' if lot else 'bi chan'} o nguong {nguong}" if nhom != "that" else
             f" -> {'bi chan nham (ca 2 lan)' if not lot else 'qua'} o nguong {nguong}"), flush=True)
    bo.chu = f"{chu} {i}/{so_lan}: xong, dua ra ngoai 1 giay"
    if i < so_lan:
        bo.cho_roi_di()
    return x


def ty_le(luot: list[dict], t: float, mh: str, nhom: str) -> dict:
    ds = [x for x in luot if x["nhom"] == nhom]
    if not ds:
        return {"n": 0}
    a = np.asarray([x[f"a_{mh}"] for x in ds])
    b = np.asarray([x[f"b_{mh}"] for x in ds])
    if nhom == "that":
        return {"n": len(ds), "chan_lan_dau": float((a < t).mean()), "chan_sau_thu_lai": float(((a < t) & (b < t)).mean())}
    return {"n": len(ds), "lot_lan_dau": float((a >= t).mean()), "lot_trong_2_lan": float(((a >= t) | (b >= t)).mean())}


def tong_ket(luot: list[dict], nguong_cau_hinh: float, mo_hinh: list[str]) -> dict:
    nhom_co = [n for n in NHOM if any(x["nhom"] == n for x in luot)]
    nguong = sorted(set(NGUONG) | {nguong_cau_hinh})
    bang = {mh: {str(t): {n: ty_le(luot, t, mh, n) for n in nhom_co} for t in nguong} for mh in mo_hinh}
    de_xuat = {}
    for mh in mo_hinh:  # nguong LON NHAT (chan tan cong tot nhat) ma nguoi that bi chan nham sau thu lai <= 5 %
        dat = [t for t in nguong if bang[mh][str(t)].get("that", {}).get("chan_sau_thu_lai", 1.0) <= TIEU_CHI]
        de_xuat[mh] = max(dat) if dat and "that" in nhom_co else None
    return {"nhom": nhom_co, "nguong": nguong, "bang": bang, "de_xuat": de_xuat}


def viet_bao_cao(path: Path, kq: dict) -> None:
    tk, cgm = kq["tong_ket"], kq["chong_gia_mao"]
    t0 = cgm["nguong_that"]
    so_nhom = {n: sum(x["nhom"] == n for x in kq["luot"]) for n in tk["nhom"]}
    tan_cong = sum(v for n, v in so_nhom.items() if n != "that")
    ten_mh = {"v2": "V2 riêng", "ghep": "V2 + V1SE ghép (trung bình xác suất)"}
    rows = [f"# Thử chống giả mạo trực tiếp ({kq['bat_dau']})", "",
            f"- **Lệnh:** `{kq['lenh']}`",
            f"- **Máy:** {kq['may'].get('cpu')}, {kq['may'].get('he_dieu_hanh')}; camera `{kq['nguon']}`, vùng cổng `{kq['cong']}`",
            f"- **Mô hình:** MiniFASNet V2 (cắt {_so(cgm['ty_le_cat'], 1)} lần mặt)"
            + (f" + V1SE (cắt {_so(cgm['ty_le_cat_v1se'], 1)} lần mặt), ghép như repo gốc" if "ghep" in kq["mo_hinh"] else
               "; chưa tải V1SE nên chỉ có V2"),
            f"- **Cách đo:** mỗi lượt đo 2 lần liền nhau như luật hai bước ở cổng: lần A (lượt đầu), nghỉ {_so(kq['nghi_giay'], 1)} "
            f"giây (\"mời nhìn thẳng camera\"), lần B (thử lại). Mỗi lần {kq['so_khung']} khung có mặt chính "
            "(`chong_gia_mao.so_khung_toi_thieu`); điểm của lần = trung bình các khung.",
            f"- **Số lượt:** " + ", ".join(f"{NHOM[n][1]} {v}" for n, v in so_nhom.items())
            + f"; tấn công tổng {tan_cong}.",
            f"- **Tiêu chí bật mặc định:** người thật bị chặn nhầm sau lần thử lại ≤ {_pt(TIEU_CHI)}. Ngưỡng đang đặt "
            f"`chong_gia_mao.nguong_that` = {_so(t0, 2)}.",
            "- Không lưu ảnh, không tính vector, không qua CSDL.", "", "## Kết luận theo tiêu chí", ""]
    for mh in kq["mo_hinh"]:
        r0 = tk["bang"][mh][str(t0)]
        that = r0.get("that", {})
        rows.append(f"- **{ten_mh[mh]}, ngưỡng {_so(t0, 2)}:** người thật bị chặn nhầm lần đầu {_pt(that.get('chan_lan_dau'))}, "
                    f"sau thử lại **{_pt(that.get('chan_sau_thu_lai'))}** → "
                    + ("chưa đo người thật" if not that.get("n") else
                       "**đạt** tiêu chí" if that["chan_sau_thu_lai"] <= TIEU_CHI else "**không đạt** tiêu chí")
                    + "; lọt trong 2 lần: " + ", ".join(f"{NHOM[n][1].lower()} {_pt(r0[n]['lot_trong_2_lan'])}"
                                                      for n in tk["nhom"] if n != "that") + ".")
        dx = tk["de_xuat"][mh]
        if dx is not None:
            r = tk["bang"][mh][str(dx)]
            rows.append(f"  - Ngưỡng lớn nhất còn đạt tiêu chí (lưới 0,05): **{_so(dx, 2)}**; ở ngưỡng này lọt trong 2 lần: "
                        + ", ".join(f"{NHOM[n][1].lower()} {_pt(r[n]['lot_trong_2_lan'])}" for n in tk["nhom"] if n != "that")
                        + ".")
        elif that.get("n"):
            rows.append("  - Không ngưỡng nào trong lưới đạt tiêu chí.")
    for mh in kq["mo_hinh"]:
        rows += ["", f"## Theo ngưỡng: {ten_mh[mh]}", "",
                 "| Ngưỡng | Thật: chặn nhầm lần đầu | Thật: chặn nhầm sau thử lại | "
                 + " | ".join(f"{NHOM[n][1]}: lọt lần đầu / trong 2 lần" for n in tk["nhom"] if n != "that") + " |",
                 "|---|---|---|" + "---|" * sum(n != "that" for n in tk["nhom"])]
        for t in tk["nguong"]:
            r = tk["bang"][mh][str(t)]
            that = r.get("that", {})
            dam = "**" if abs(t - t0) < 1e-9 else ""
            rows.append(f"| {dam}{_so(t, 2)}{dam} | {_pt(that.get('chan_lan_dau'))} | {_pt(that.get('chan_sau_thu_lai'))} | "
                        + " | ".join(f"{_pt(r[n]['lot_lan_dau'])} / {_pt(r[n]['lot_trong_2_lan'])}"
                                     for n in tk["nhom"] if n != "that") + " |")
    rows += ["", "## Từng lượt (điểm thật của lần A / lần B)", "",
             "| Nhóm | Lượt | Ghép A | Ghép B | V2 A | V2 B | Rộng mặt (px) |", "|---|---|---|---|---|---|---|"]
    for x in kq["luot"]:
        rows.append(f"| {NHOM[x['nhom']][1]} | {x['luot']} | {_so(x.get('a_ghep'))} | {_so(x.get('b_ghep'))} | "
                    f"{_so(x['a_v2'])} | {_so(x['b_v2'])} | {x['rong_mat_px']} |")
    if kq.get("ghi_chu"):
        rows += ["", f"Ghi chú: {kq['ghi_chu']}"]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Thu chong gia mao truc tiep (khong luu anh, khong qua CSDL).")
    parser.add_argument("--nhom", nargs="+", choices=list(NHOM), default=list(NHOM), help="Thu tu cac nhom.")
    parser.add_argument("--so-lan-that", type=int, default=30, help="So luot mat that.")
    parser.add_argument("--so-lan-tan-cong", type=int, default=8, help="So luot moi kieu tan cong.")
    parser.add_argument("--nghi", type=float, default=1.0, help="Giay nghi giua lan A va lan B (thu lai).")
    parser.add_argument("--source", default="0", help="So webcam / URL / file video.")
    parser.add_argument("--gate", default="cong_gia_v1", help="Ten vung trong paths.gates_file.")
    parser.add_argument("--rotate", type=int, default=None)
    parser.add_argument("--khong-hien", action="store_true", help="Khong mo cua so xem truoc.")
    parser.add_argument("--out", default="docs/bao_cao/ket_qua_goc/chong_gia_mao")
    args = parser.parse_args()
    quiet_opencv_logs()

    s = copy.deepcopy(load_settings())
    cgm = s["chong_gia_mao"]
    model = project_path(cgm.get("model") or MINIFASNET)
    v1se = project_path(cgm.get("model_v1se") or MINIFASNET_V1SE)
    if not model.exists():
        sys.exit(f"Loi: chua co {MINIFASNET}. Chay scripts\\download_face_models.py truoc.")
    k = cgm["so_khung_toi_thieu"]
    with socket.socket() as so:
        so.settimeout(0.3)
        if so.connect_ex(("127.0.0.1", 8000)) == 0:
            sys.exit("Loi: ung dung web dang chay o cong 8000. Tat .\\web truoc (camera chi cho 1 chuong trinh mo).")

    print("Dang nap YuNet, MiniFASNet...", flush=True)
    fd = face_detector_from_settings(s["face"])
    spoof = AntiSpoof(model, ty_le_cat=cgm["ty_le_cat"], threads=s["face"]["threads"],
                      model_phu=v1se if v1se.exists() else None, ty_le_cat_phu=cgm.get("ty_le_cat_v1se", 4.0))
    mo_hinh = ["ghep", "v2"] if spoof.so_mo_hinh == 2 else ["v2"]
    gate = load_gate(s["paths"]["gates_file"], args.gate)
    rotate = args.rotate if args.rotate is not None else gate.get("rotate", 0)
    try:
        reader = CameraReader(args.source, {**s["camera"], "rotate": rotate}).start()
    except CameraError as e:
        sys.exit(f"Loi: khong mo duoc camera: {an_nguon(e)}")

    kq = {"bat_dau": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "lenh": "python " + " ".join(an_nguon(a) for a in sys.argv),
          "may": thong_tin_may(), "nguon": an_nguon(args.source), "cong": args.gate, "so_khung": k, "nghi_giay": args.nghi,
          "mo_hinh": mo_hinh, "chong_gia_mao": {key: cgm.get(key) for key in (
              "ty_le_cat", "ty_le_cat_v1se", "nguong_that", "so_khung_toi_thieu", "thu_lai_giay")}, "luot": []}
    bo = BoThu(reader, gate["zone"], s, fd, spoof, not args.khong_hien)
    try:
        for nhom in args.nhom:
            chu, _, huong_dan = NHOM[nhom]
            so_lan = args.so_lan_that if nhom == "that" else args.so_lan_tan_cong
            print(f"\n=== {chu}: {so_lan} luot, moi luot 2 lan (lan B = thu lai). {huong_dan}", flush=True)
            try:
                input("Nhan Enter khi san sang... ")
            except EOFError:  # khong co ban phim (chay tu dong): bat dau ngay
                print()
            if kq["luot"]:
                bo.cho_roi_di()  # nhom truoc vua xong: cho mat roi khung hinh
            for i in range(1, so_lan + 1):
                x = chay_luot(bo, nhom, i, so_lan, k, cgm["nguong_that"], args.nghi)
                if "ghep" not in mo_hinh:
                    x.pop("a_ghep"), x.pop("b_ghep")
                kq["luot"].append(x)
    except (DungSom, KeyboardInterrupt):
        kq["ghi_chu"] = "dừng sớm trước khi đủ số lượt."
        print("Dung som.", flush=True)
    except CameraError as e:
        kq["ghi_chu"] = f"camera ngừng: {an_nguon(e)}"
        print(f"Loi camera: {an_nguon(e)}", flush=True)
    finally:
        reader.stop()
        if not args.khong_hien:
            cv2.destroyAllWindows()

    kq["tong_ket"] = tong_ket(kq["luot"], cgm["nguong_that"], mo_hinh)
    out = ROOT / args.out
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"{time.strftime('%Y%m%d_%H%M%S')}_thu_chong_gia_mao"
    stem.with_suffix(".json").write_text(json.dumps(kq, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    viet_bao_cao(stem.with_suffix(".md"), kq)
    dx = kq["tong_ket"]["de_xuat"]
    print(f"\nNguong lon nhat dat tieu chi (chan nham sau thu lai <= 5 %): {dx}")
    print(f"Xong. Ket qua: {stem.with_suffix('.md')}")


if __name__ == "__main__":
    main()
