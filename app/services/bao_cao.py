"""So lieu cho web (DE_TAI.md muc 9.1, docs/LOGIC_CHAM_CONG.md muc 14): bang cong theo ngay / thang (xuat Excel),
tong quan hom nay, Viec can xu ly. Trang thai moi ngay do MOT ham tinh (tinh_cong.tong_hop qua
cham_cong.tinh_tu_du_lieu), dung chung cho bang cong ngay, thang, Excel va API. Gio hien thi theo gio Viet Nam.
Cac truong cu (gio_vao, gio_ra, di_muon_phut, ve_som_phut, so_phut_lam, trang_thai, thieu_gio_ra...) giu nguyen ten;
truong moi chi them vao."""
import calendar
import io
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import DANG_LAM, Attendance, AttendanceSegment, LichSuTo, NhatKyChamCong, Phep, PpeCheck, User, Worker
from app.quyen import (CHAM_CONG_SUA, CHAM_CONG_XEM, CHUNG_CHI_XEM, CONG_NHAN_SUA, DIEU_KIEN_XEM, PHEP_DE_NGHI,
                       PHEP_DUYET, SUC_KHOE, co_mot_trong, pham_vi_to)
from app.services import tinh_cong as tc
from app.services.ca import HOM_SAU, MOT_NGAY, NGUON_PHAN_CA, LichCa, ca_gon_json, chu_gio_ca, moc_hom_sau, moi_ngay
from app.services.cham_cong import (GHI_VAO, XAC_NHAN_VANG, QuetCongChuaChamCong, cac_phien, cau_cac_lan, co_mat_chua_cham_cong,
                                    cua_so_vang, gio_ca_ngay, gio_phut, gio_phut_ngay, han_gio_ra, khoang_ngay, la_hom_sau, mo_ta_co_mat,
                                    mui_gio, ngay_cong, phep_cua_ngay, quet_cong_chua_cham_cong, tim_bang_cong, tinh_tu_du_lieu)
from app.services import bao_ho, dieu_kien as dk
from app.services.dieu_kien import KHONG_DU_DIEU_KIEN
from app.services.luot import DO, LY_DO_CHUA_XAC_THUC, LY_DO_GIA_MAO, VANG, XANH, phan_loai_luot
from app.services.phep import CHO_DUYET, DA_DUYET, TEN_LOAI, TEN_TRANG_THAI as TEN_TRANG_THAI_PHEP, gio_ca_cua_phep, gom_dot, mo_ta
from app.services.tinh_cong import GioCa
from src.checkpoint.evaluate import DAT, KHONG_DAT

LUOI_TOI_DA_NGAY = 62  # luoi phan ca: nhieu nhat chung nay cot ngay


def _iso(t: datetime | None, tz) -> str | None:
    return t.astimezone(tz).isoformat(timespec="seconds") if t else None


def phien_json(s: AttendanceSegment, tz, ngay: date) -> dict:
    """ngay: ngay cong cua phien. vao_hom_sau, ra_hom_sau: gio do la cua sang hom sau (ca dem)."""
    return {"id": s.id, "vao": gio_phut(s.vao_at, tz), "ra": gio_phut(s.ra_at, tz), "vao_luc": _iso(s.vao_at, tz),
            "ra_luc": _iso(s.ra_at, tz), "vao_hom_sau": la_hom_sau(s.vao_at, tz, ngay), "ra_hom_sau": la_hom_sau(s.ra_at, tz, ngay),
            "nguon_vao": s.nguon_vao, "nguon_ra": s.nguon_ra, "trang_thai": s.trang_thai,
            "vao_check_id": s.vao_check_id, "ra_check_id": s.ra_check_id, "ghi_chu": s.ghi_chu}


def _ten(u: User | None) -> str | None:
    return (u.full_name or u.username) if u is not None else None


def phep_json(p: Phep, tz, ca: GioCa | None = None) -> dict:
    """DA2 them: ten trang thai, nguoi tao / nguoi duyet (ten), luc duyet, ly do tu choi, ma + ten cong nhan. ca: gio ca cua ngay do, de mo_ta
    ghi "(hôm sau)" (phep.gio_ca_cua_phep)."""
    return {"id": p.id, "worker_id": p.worker_id, "ngay": p.ngay.isoformat(), "loai": p.loai,
            "ten_loai": TEN_LOAI.get(p.loai, p.loai), "tu_gio": f"{p.tu_gio:%H:%M}" if p.tu_gio else None,
            "den_gio": f"{p.den_gio:%H:%M}" if p.den_gio else None, "tinh_cong": p.tinh_cong, "ly_do": p.ly_do,
            "trang_thai": p.trang_thai, "nguoi_tao": p.nguoi_tao, "thoi_diem_tao": _iso(p.thoi_diem_tao, tz),
            "mo_ta": mo_ta(p, ca),
            "ten_trang_thai": TEN_TRANG_THAI_PHEP.get(p.trang_thai, p.trang_thai),
            "ten_nguoi_tao": _ten(p.nguoi_tao_user), "nguoi_duyet": p.nguoi_duyet, "ten_nguoi_duyet": _ten(p.nguoi_duyet_user),
            "thoi_diem_duyet": _iso(p.thoi_diem_duyet, tz), "ly_do_tu_choi": p.ly_do_tu_choi,
            "ma": p.worker.code if p.worker else None, "ho_ten": p.worker.full_name if p.worker else None}


def dong_bang_cong(w: Worker, a: Attendance | None, lich: LichCa, ngay: date, now: datetime, att_cfg: dict,
                   pheps: list[Phep] = (), cho_duyet: list[Phep] | None = None) -> dict:
    """1 dong bang cong (ca ngay chua co dong cong: a = None); to, ca: cua NGAY DO. pheps: phep DA DUYET cua ngay do (co tac dung).
    cho_duyet (DA2): phep cho duyet cua ngay (chi de hien, khong tinh) -> truong "phep_cho_duyet"; None = khong them."""
    tz = mui_gio(att_cfg)
    segs = sorted(a.segments, key=lambda s: s.vao_at) if a is not None else []
    th, ca = tinh_tu_du_lieu(w, ngay, a, segs, list(pheps), lich, att_cfg, now), lich.gio_ca(w, ngay, a)
    return {
        "worker_id": w.id, "ma": w.code, "ho_ten": w.full_name, "to_doi": lich.ten_to(lich.to_id(w, ngay)),
        "ngay": ngay.isoformat(), "ca": lich.ca_cua_dong(w, ngay, a)[0].name,
        "gio_vao": gio_phut(th.check_in, tz), "gio_ra": gio_phut(th.check_out, tz),
        "di_muon_phut": th.late_minutes, "ve_som_phut": th.early_leave_minutes, "so_phut_lam": th.worked_minutes,
        "trang_thai": a.status if a is not None else "chua_vao",
        "thieu_gio_ra": th.thieu_gio_ra,
        "ghi_chu": a.note if a is not None else None,
        # cham cong v2
        "attendance_id": a.id if a is not None else None,
        "trang_thai_ngay": th.trang_thai_ngay, "ten_trang_thai": tc.TEN_TRANG_THAI[th.trang_thai_ngay],
        "ngay_cong": th.ngay_cong, "cong_quy_doi": th.cong_quy_doi,
        "so_lan_ra_ngoai": th.so_lan_ra_ngoai, "phut_ra_ngoai": th.phut_ra_ngoai, "phut_cong_tac": th.phut_cong_tac,
        "phut_phep_tinh_cong": th.phut_phep_tinh_cong,
        "co_sua_tay": th.co_sua_tay, "co_ra_ngoai": th.co_ra_ngoai, "lam_ngay_nghi": th.lam_ngay_nghi,
        # DA7 buoc 2. ten_ngay_le, ngung_viec (ly do): ke ca ngay co di lam; null = khong co
        "phut_lam_dem": th.phut_lam_dem,
        "lam_ngay_le": th.lam_ngay_le, "ten_ngay_le": lich.ten_le(ngay), "ngung_viec": lich.ngung_viec(w, ngay),
        "muon_co_phep": th.muon_co_phep, "som_co_phep": th.som_co_phep, "can_giai_trinh": th.can_giai_trinh,
        # DA7 buoc 3: gio cua sang hom sau (ca dem); gio ca cua ngay; moc_hom_sau: gio nhap tay truoc moc nay la cua sang hom sau
        "gio_vao_hom_sau": la_hom_sau(th.check_in, tz, ngay), "gio_ra_hom_sau": la_hom_sau(th.check_out, tz, ngay),
        "ca_gio": {"bat_dau": f"{ca.bat_dau:%H:%M}", "ket_thuc": f"{ca.ket_thuc:%H:%M}", "qua_dem": ca.qua_dem, "moc_hom_sau": moc_hom_sau(ca)},
        "phien": [phien_json(s, tz, ngay) for s in segs],
        "phep": [phep_json(p, tz, ca) for p in pheps],
        **({} if cho_duyet is None else {"phep_cho_duyet": [phep_json(p, tz, ca) for p in cho_duyet]}),
    }


def _bang_cong(db: Session, tu: date, den: date, worker_id: int | None = None) -> dict[tuple[int, date], Attendance]:
    q = select(Attendance).options(selectinload(Attendance.segments)).where(Attendance.work_date >= tu,
                                                                            Attendance.work_date <= den)
    if worker_id is not None:
        q = q.where(Attendance.worker_id == worker_id)
    return {(a.worker_id, a.work_date): a for a in db.scalars(q)}


def _phep(db: Session, tu: date, den: date, trang_thai: str = DA_DUYET) -> dict[tuple[int, date], list[Phep]]:
    """Phep theo (cong nhan, ngay). Mac dinh CHI phep da duyet (phep co tac dung voi ngay cong, DA2)."""
    out: dict[tuple[int, date], list[Phep]] = {}
    for p in db.scalars(select(Phep).where(Phep.ngay >= tu, Phep.ngay <= den, Phep.trang_thai == trang_thai)
                        .order_by(Phep.id)):
        out.setdefault((p.worker_id, p.ngay), []).append(p)
    return out


def _da_xac_nhan_vang(db: Session, tu: date, den: date) -> set[tuple[int, date]]:
    """Cac (cong nhan, ngay) trong khoang da co dong nhat ky xac_nhan_vang."""
    return {tuple(r) for r in db.execute(select(NhatKyChamCong.worker_id, NhatKyChamCong.ngay).where(
        NhatKyChamCong.hanh_dong == XAC_NHAN_VANG, NhatKyChamCong.ngay >= tu, NhatKyChamCong.ngay <= den))}


def _workers_for(db: Session, worker_ids_with_rows, tu: date, team_id: int | None = None, ca_to_cu: bool = False) -> list[Worker]:
    """Cong nhan dang lam + cong nhan da nghi co cong trong khoang dang xem hoac nghi viec tu ngay `tu` tro di. team_id: to HIEN TAI;
    ca_to_cu: ca nguoi tung o to do, noi goi phai tu loc theo to cua tung ngay (LichCa.to_id)."""
    q = select(Worker).where(or_(Worker.status == DANG_LAM, Worker.id.in_(list(worker_ids_with_rows) or [-1]),
                                 Worker.ngay_nghi_viec >= tu))
    if team_id is not None:
        q = q.where(or_(Worker.team_id == team_id, *(
            [Worker.id.in_(select(LichSuTo.worker_id).where(LichSuTo.team_id == team_id))] if ca_to_cu else [])))
    return db.scalars(q.order_by(Worker.code)).all()


def bang_cong_ngay(db: Session, ngay: date, att_cfg: dict, now: datetime, team_id: int | None = None) -> list[dict]:
    """1 dong / cong nhan dang lam (va cong nhan da nghi co cong / con lam viec ngay do), ke ca nguoi chua vao. team_id: to cua NGAY DO."""
    lich, rows = LichCa(db, att_cfg, ngay, ngay), _bang_cong(db, ngay, ngay)
    pheps, cho = _phep(db, ngay, ngay), _phep(db, ngay, ngay, CHO_DUYET)
    return [dong_bang_cong(w, rows.get((w.id, ngay)), lich, ngay, now, att_cfg, pheps.get((w.id, ngay), []),
                           cho.get((w.id, ngay), []))
            for w in _workers_for(db, {wid for wid, _ in rows}, ngay, team_id, ca_to_cu=True)
            if team_id is None or lich.to_id(w, ngay) == team_id]


def bang_cong_gan_day(db: Session, worker: Worker, att_cfg: dict, now: datetime, so_ngay: int = 14) -> list[dict]:
    """Trong so_ngay ngay gan nhat cua 1 cong nhan: cac ngay co dong cong va cac ngay cong tac (DA7: thuong khong co dong cong vi
    khong qua cong), moi nhat truoc. Ngay vang, ngay chi co phep nghi: khong liet ke."""
    den = ngay_cong(now, mui_gio(att_cfg))
    tu = den - timedelta(days=so_ngay - 1)
    lich = LichCa(db, att_cfg, tu, den, [worker.id])
    rows = {d: a for (_, d), a in _bang_cong(db, tu, den, worker.id).items()}
    pheps = {d: ds for (wid, d), ds in _phep(db, tu, den).items() if wid == worker.id}
    out = []
    for d in sorted({*rows, *pheps}, reverse=True):
        a = rows.get(d)
        r = dong_bang_cong(worker, a, lich, d, now, att_cfg, pheps.get(d, []))
        if a is not None or r["trang_thai_ngay"] == tc.TT_CONG_TAC:
            out.append(r)
    return out


def chi_tiet_ngay(db: Session, worker: Worker, ngay: date, att_cfg: dict, now: datetime) -> dict:
    """Bang cong 1 ngay cua 1 cong nhan: dong bang cong (co cac phien, cac phep)."""
    a = _bang_cong(db, ngay, ngay, worker.id).get((worker.id, ngay))
    cho = db.scalars(select(Phep).where(Phep.worker_id == worker.id, Phep.ngay == ngay, Phep.trang_thai == CHO_DUYET)
                     .order_by(Phep.id)).all()
    return dong_bang_cong(worker, a, LichCa(db, att_cfg, ngay, ngay, [worker.id]), ngay, now, att_cfg,
                          phep_cua_ngay(db, worker.id, ngay), cho)


def bang_cong_thang(db: Session, nam: int, thang: int, att_cfg: dict, now: datetime, team_id: int | None = None) -> dict:
    """Bang cong 1 thang: moi cong nhan 1 dong. "ngay": o cua cac ngay CO dong cong (nhu truoc) va cac ngay cong tac (DA7:
    thuong khong co dong cong vi khong qua cong); "trang_thai_ngay": trang thai MOI ngay trong thang (vang, nghi tuan, chua
    den...); cac cot tong; "da_xac_nhan_vang": cac ngay vang da duoc xac nhan khong phep (van dem la vang, chi de hien tren
    o ngay). "ca": ten cac ca co trong bang.
    team_id (DA7 buoc 2): to cua TUNG NGAY. Nguoi co it nhat mot ngay o to do trong thang thi co mat, ke ca da chuyen di; ngay o to khac
    la khac_to: khong co o, khong cong vao tong."""
    so_ngay = calendar.monthrange(nam, thang)[1]
    tu, den = date(nam, thang, 1), date(nam, thang, so_ngay)
    cac_ngay = [tu + timedelta(days=i) for i in range(so_ngay)]
    lich = LichCa(db, att_cfg, tu, den)
    rows, pheps, xac_nhan = _bang_cong(db, tu, den), _phep(db, tu, den), _da_xac_nhan_vang(db, tu, den)
    ds, cac_ca = [], {}
    for w in _workers_for(db, {wid for wid, _ in rows}, tu, team_id, ca_to_cu=True):
        if team_id is not None and all(lich.to_id(w, x) != team_id for x in cac_ngay):
            continue
        cells, trang_thai = {}, {}
        tong = dict.fromkeys(("so_ngay_cong", "tong_phut", "so_lan_muon", "so_lan_muon_khong_phep",
                              "so_lan_muon_co_phep", "so_lan_ve_som_khong_phep", "so_lan_ve_som_co_phep",
                              "so_ngay_nghi_phep", "so_ngay_vang", "so_ngay_thieu_gio_ra", "tong_phut_ra_ngoai",
                              "tong_phut_cong_tac", "tong_phut_phep_tinh_cong", "tong_phut_lam_dem", "so_ngay_nghi_le",
                              "so_ngay_lam_le", "so_ngay_ngung_viec"), 0)
        cong_quy_doi = 0.0
        for d, ngay in enumerate(cac_ngay, 1):
            if team_id is not None and lich.to_id(w, ngay) != team_id:
                trang_thai[d] = tc.TT_KHAC_TO if lich.trong_dot(w, ngay) else tc.TT_NGOAI_THOI_GIAN
                continue
            a = rows.get((w.id, ngay))
            r = dong_bang_cong(w, a, lich, ngay, now, att_cfg, pheps.get((w.id, ngay), []))
            trang_thai[d] = r["trang_thai_ngay"]
            if r["trang_thai_ngay"] != tc.TT_NGOAI_THOI_GIAN:
                ca = lich.ca_cua_dong(w, ngay, a)[0]
                cac_ca[ca.id] = ca.name
            if a is not None or r["trang_thai_ngay"] == tc.TT_CONG_TAC:
                cells[d] = r
            tong["so_ngay_cong"] += r["ngay_cong"]
            tong["tong_phut"] += r["so_phut_lam"]
            tong["tong_phut_ra_ngoai"] += r["phut_ra_ngoai"]
            tong["tong_phut_cong_tac"] += r["phut_cong_tac"]
            tong["tong_phut_phep_tinh_cong"] += r["phut_phep_tinh_cong"]
            tong["tong_phut_lam_dem"] += r["phut_lam_dem"]
            cong_quy_doi += r["cong_quy_doi"]
            if r["di_muon_phut"] > 0:
                tong["so_lan_muon"] += 1
                tong["so_lan_muon_co_phep" if r["muon_co_phep"] else "so_lan_muon_khong_phep"] += 1
            if r["ve_som_phut"] > 0:
                tong["so_lan_ve_som_co_phep" if r["som_co_phep"] else "so_lan_ve_som_khong_phep"] += 1
            tong["so_ngay_nghi_phep"] += r["trang_thai_ngay"] == tc.TT_NGHI_PHEP
            tong["so_ngay_vang"] += r["trang_thai_ngay"] == tc.TT_VANG
            tong["so_ngay_thieu_gio_ra"] += r["trang_thai_ngay"] == tc.TT_THIEU_GIO_RA
            tong["so_ngay_nghi_le"] += r["trang_thai_ngay"] == tc.TT_NGHI_LE
            tong["so_ngay_lam_le"] += r["lam_ngay_le"]
            tong["so_ngay_ngung_viec"] += r["trang_thai_ngay"] == tc.TT_NGUNG_VIEC
        ds.append({"worker_id": w.id, "ma": w.code, "ho_ten": w.full_name,
                   "to_doi": lich.ten_to(w.team_id if team_id is None else team_id),
                   "ngay": cells, "trang_thai_ngay": trang_thai, **tong, "tong_cong_quy_doi": round(cong_quy_doi, 2),
                   "da_xac_nhan_vang": [d for d, tt in trang_thai.items()
                                        if tt == tc.TT_VANG and (w.id, date(nam, thang, d)) in xac_nhan]})
    return {"thang": f"{nam:04d}-{thang:02d}", "so_ngay": so_ngay,
            "ca": ", ".join(cac_ca[i] for i in sorted(cac_ca)) or lich.ca_he_thong.name, "ds": ds}


def ca_hom_nay(db: Session, w: Worker, att_cfg: dict, now: datetime) -> dict | None:
    """Ca hom nay cua 1 cong nhan va ca do lay tu dau (LichCa.nguon_ca). None: hom nay ngoai thoi gian lam viec."""
    ngay = ngay_cong(now, mui_gio(att_cfg))
    lich, att = LichCa(db, att_cfg, ngay, ngay, [w.id]), tim_bang_cong(db, w.id, ngay)
    if not lich.trong_dot(w, ngay):
        return None
    return {**ca_gon_json(lich.ca_cua_dong(w, ngay, att)[0]), "nguon": lich.nguon_ca(w, ngay, att)}


def luoi_phan_ca(db: Session, tu: date, den: date, att_cfg: dict, team_id: int | None = None) -> dict:
    """Luoi trang Phan ca: moi cong nhan 1 dong, moi ngay cua [tu, den] 1 o. Ngay da co phien cong (da_co_cong) thi ca la ca da ghi cong, khong
    doi duoc nua. team_id: to cua TUNG NGAY nhu bang_cong_thang; ngay o to khac chi noi khac_to, khong lo ca. 8 truy van, khong tang theo so
    nguoi, so ngay."""
    cac_ngay = moi_ngay(tu, den, LUOI_TOI_DA_NGAY, "xem phân ca")
    lich, rows = LichCa(db, att_cfg, tu, den), _bang_cong(db, tu, den)
    co_trong_luoi, ds = set(), []

    def o(w: Worker, ngay: date) -> dict:
        trong_dot = lich.trong_dot(w, ngay)
        if not trong_dot or (team_id is not None and lich.to_id(w, ngay) != team_id):
            return {"ca_id": None, "ngoai_thoi_gian": not trong_dot, "khac_to": trong_dot}
        att = rows.get((w.id, ngay))
        ca, gio, nguon = lich.ca_cua_dong(w, ngay, att)[0], lich.gio_ca(w, ngay, att), lich.nguon_ca(w, ngay, att)
        co_trong_luoi.add(ca.id)
        bo = lich.ca_khong_phan(w, ngay) if nguon == NGUON_PHAN_CA else None
        return {"ca_id": ca.id, "ca": ca.name, "bat_dau": f"{gio.bat_dau:%H:%M}", "ket_thuc": f"{gio.ket_thuc:%H:%M}", "nguon": nguon,
                "neu_bo_phan_ca": f"{bo.name} {chu_gio_ca(bo.start_time, bo.end_time)}" if bo is not None else None,
                "da_co_cong": bool(cac_phien(att)), "nghi_tuan": lich.nghi_tuan(w, ngay, att), "ten_ngay_le": lich.ten_le(ngay),
                "ngung_viec": lich.ngung_viec(w, ngay), "ngoai_thoi_gian": False, "khac_to": False}

    for w in _workers_for(db, {wid for wid, _ in rows}, tu, team_id, ca_to_cu=True):
        if team_id is None or any(lich.to_id(w, x) == team_id for x in cac_ngay):
            ds.append({"worker_id": w.id, "ma": w.code, "ho_ten": w.full_name, "to_doi": lich.ten_to(w.team_id if team_id is None else team_id),
                       "ngay": {x.isoformat(): o(w, x) for x in cac_ngay}})
    return {"tu": tu.isoformat(), "den": den.isoformat(), "cac_ca": [ca_gon_json(s) for s in lich.cac_ca if s.dang_dung],
            "ca_da_ngung": [ca_gon_json(s) for s in lich.cac_ca if not s.dang_dung and s.id in co_trong_luoi], "ds": ds}


def _hm(minutes: int) -> str:
    return f"{minutes // 60}:{minutes % 60:02d}"


# ngay khong co gio lam: ghi ky hieu (vang, nghi tuan de trong)
KY_HIEU_EXCEL = {tc.TT_NGHI_LE: "L", tc.TT_NGUNG_VIEC: "N", tc.TT_NGHI_PHEP: "P", tc.TT_CONG_TAC: "CT"}
CHU_THICH_EXCEL = "Chú thích: giờ:phút = giờ làm trong ngày; L = nghỉ lễ; N = ngừng việc; P = nghỉ phép; CT = đi công tác; " \
                  "ô trống = vắng, nghỉ hằng tuần hoặc chưa tới ngày; ô tô màu = đi muộn."
TONG_EXCEL = [("tong_phut_lam_dem", "Giờ làm đêm", _hm), ("so_ngay_nghi_le", "Ngày nghỉ lễ", None),
              ("so_ngay_lam_le", "Ngày làm lễ", None), ("so_ngay_ngung_viec", "Ngày ngừng việc", None),
              ("so_ngay_cong", "Số ngày công", None), ("tong_phut", "Tổng giờ làm", _hm),
              ("so_lan_muon", "Số lần đi muộn", None), ("so_lan_muon_khong_phep", "Muộn không phép", None),
              ("so_lan_muon_co_phep", "Muộn có phép", None), ("so_lan_ve_som_khong_phep", "Về sớm không phép", None),
              ("so_lan_ve_som_co_phep", "Về sớm có phép", None), ("so_ngay_nghi_phep", "Ngày nghỉ phép", None),
              ("so_ngay_vang", "Ngày vắng", None), ("so_ngay_thieu_gio_ra", "Ngày thiếu giờ ra", None),
              ("tong_phut_ra_ngoai", "Giờ ra ngoài", _hm), ("tong_phut_cong_tac", "Giờ công tác", _hm),
              ("tong_phut_phep_tinh_cong", "Giờ phép tính công", _hm), ("tong_cong_quy_doi", "Công quy đổi", None)]


def excel_bang_cong_thang(data: dict) -> bytes:
    """File .xlsx: sheet "Bang cong" (moi o = so gio lam h:mm, hoac KY_HIEU_EXCEL; cac cot tong; dong chu thich duoi cung) va sheet
    "Chi tiet" (moi ngay co cong 1 dong, trang thai bang chu tieng Viet)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = "Bang cong"
    nam, thang = data["thang"].split("-")
    ws.append([f"BẢNG CÔNG THÁNG {thang}/{nam} - {data['ca']}"])
    ws["A1"].font = Font(bold=True, size=13)
    header = ["Mã", "Họ tên", "Tổ đội"] + [str(d) for d in range(1, data["so_ngay"] + 1)] + [t for _, t, _ in TONG_EXCEL]
    ws.append(header)
    bold, fill = Font(bold=True), PatternFill("solid", fgColor="DDEBF7")
    late_fill = PatternFill("solid", fgColor="FCE4D6")
    for c in ws[2]:
        c.font, c.fill, c.alignment = bold, fill, Alignment(horizontal="center")
    for r in data["ds"]:
        row = [r["ma"], r["ho_ten"], r["to_doi"] or ""]
        for d in range(1, data["so_ngay"] + 1):
            cell = r["ngay"].get(d)
            row.append(_hm(cell["so_phut_lam"]) if cell and cell["gio_vao"] else KY_HIEU_EXCEL.get(r["trang_thai_ngay"][d], ""))
        row += [fmt(r[k]) if fmt else r[k] for k, _, fmt in TONG_EXCEL]
        ws.append(row)
        for d, cell in r["ngay"].items():  # to mau ngay di muon
            if cell["di_muon_phut"] > 0:
                ws.cell(row=ws.max_row, column=3 + d).fill = late_fill
    ws.append([])
    ws.append([CHU_THICH_EXCEL])
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 10, 24, 16
    for col in range(4, 4 + data["so_ngay"]):
        ws.column_dimensions[get_column_letter(col)].width = 6
    for col in range(4 + data["so_ngay"], 4 + data["so_ngay"] + len(TONG_EXCEL)):
        ws.column_dimensions[get_column_letter(col)].width = 14
    ws.freeze_panes = "D3"

    ct = wb.create_sheet("Chi tiet")
    cols = ["Ngày", "Mã", "Họ tên", "Tổ đội", "Ca", "Giờ vào", "Giờ ra", "Đi muộn (phút)", "Về sớm (phút)", "Số giờ làm",
            "Làm đêm (phút)", "Trạng thái", "Ngày lễ", "Số phiên", "Ra ngoài (phút)", "Công tác (phút)", "Phép tính công (phút)",
            "Công quy đổi", "Ghi chú"]
    ct.append(cols)
    for c in ct[1]:
        c.font, c.fill = bold, fill
    for r in data["ds"]:
        for d, cell in sorted(r["ngay"].items()):
            y, m, dd = cell["ngay"].split("-")
            vao, ra = ((cell[k] or "") + (HOM_SAU if cell[f"{k}_hom_sau"] else "") for k in ("gio_vao", "gio_ra"))
            ct.append([f"{dd}/{m}/{y}", r["ma"], r["ho_ten"], cell["to_doi"] or "", cell["ca"], vao, ra,
                       cell["di_muon_phut"], cell["ve_som_phut"], _hm(cell["so_phut_lam"]), cell["phut_lam_dem"],
                       cell["ten_trang_thai"], cell["ten_ngay_le"] or "", sum(p["trang_thai"] != tc.HUY for p in cell["phien"]),
                       cell["phut_ra_ngoai"], cell["phut_cong_tac"], cell["phut_phep_tinh_cong"], cell["cong_quy_doi"],
                       cell["ghi_chu"] or ""])
    for col, width in zip("ABCDEFGHIJKLMNOPQRS", (12, 10, 24, 16, 18, 16, 16, 15, 14, 11, 15, 22, 24, 9, 15, 15, 20, 13, 50)):
        ct.column_dimensions[col].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# --- Viec can xu ly (Q9, Q14, Q21) ---
TEN_VIEC = {"thieu_gio_ra": "Thiếu giờ ra", "di_muon_khong_phep": "Đi muộn chưa có phép",
            "ve_som_khong_phep": "Về sớm chưa có phép", "vang_khong_phep": "Vắng chưa có phép",
            "phep_cho_duyet": "Phép chờ duyệt",
            "nghi_phep_van_di_lam": "Có phép nghỉ nhưng vẫn đi làm",  # DA7
            # loi nhac, khong phai vi pham: camera phong lab thay (DA5a), hoac quet o cong luc cuoi ca / sau gio lam (DA7)
            "co_mat_chua_cham_cong": "Có mặt nhưng chưa chấm công",
            # DA3: ho so an toan (dieu kien vao lam hom nay, chi cong nhan dang lam)
            "chung_chi_het_han": "Chứng chỉ hết hạn", "chung_chi_sap_het_han": "Chứng chỉ sắp hết hạn",
            "thieu_chung_chi": "Thiếu chứng chỉ", "kham_qua_han": "Khám sức khoẻ quá hạn",
            "kham_khong_du": "Không đủ sức khoẻ", "kham_sap_den_han": "Khám sức khoẻ sắp đến hạn",
            "hop_dong_het_han": "Hợp đồng hết hạn", "hop_dong_sap_het_han": "Hợp đồng sắp hết hạn",
            # DA3 muc 5: cap phat do bao ho (app/services/bao_ho.py)
            "bao_ho_den_han_thay": "Đồ bảo hộ đến hạn thay"}
CO_PHEP_CHO_DUYET = " (có phép đang chờ duyệt)"
CAMERA_CO_THAY = " (camera phòng lab có thấy trong ngày)"
CONG_CO_QUET = " (có quét ở cổng {})"  # DA7: them vao muc vang, ve som cung nguoi cung ngay
# ma ly do dieu kien -> (loai viec, tab o trang chi tiet cong nhan, quyen can de THAY muc; quyet dinh duyet DA3:
# chung chi -> chung_chi.xem (to truong: to minh; nut sua chi voi chung_chi.sua), kham -> suc_khoe.chi_tiet,
# hop dong -> cong_nhan.sua)
VIEC_HO_SO = {
    dk.CHUNG_CHI_HET_HAN: ("chung_chi_het_han", "ho-so-an-toan", CHUNG_CHI_XEM),
    dk.THIEU_CHUNG_CHI: ("thieu_chung_chi", "ho-so-an-toan", CHUNG_CHI_XEM),
    dk.CHUNG_CHI_SAP_HET_HAN: ("chung_chi_sap_het_han", "ho-so-an-toan", CHUNG_CHI_XEM),
    dk.KHAM_CHUA_CO: ("kham_qua_han", "suc-khoe", SUC_KHOE),
    dk.KHAM_QUA_HAN: ("kham_qua_han", "suc-khoe", SUC_KHOE),
    dk.KHAM_KHONG_DU: ("kham_khong_du", "suc-khoe", SUC_KHOE),
    dk.KHAM_SAP_DEN_HAN: ("kham_sap_den_han", "suc-khoe", SUC_KHOE),
    dk.HOP_DONG_CHUA_CO: ("hop_dong_het_han", "hop-dong", CONG_NHAN_SUA),
    dk.HOP_DONG_HET_HAN: ("hop_dong_het_han", "hop-dong", CONG_NHAN_SUA),
    dk.HOP_DONG_SAP_HET_HAN: ("hop_dong_sap_het_han", "hop-dong", CONG_NHAN_SUA),
}


def _cong_nhan_dang_lam(db: Session, team_id: int | None) -> list[Worker]:
    q = select(Worker).where(Worker.status == DANG_LAM)
    if team_id is not None:
        q = q.where(Worker.team_id == team_id)
    return db.scalars(q.order_by(Worker.code)).all()


def _viec_ho_so(db: Session, dk_cfg: dict, today: date, team_id: int | None, xem) -> list[dict]:
    """DA3: chung chi het han / sap het han / thieu, kham qua han / khong du / sap den han (CHI nguoi co quyen xem suc
    khoe), hop dong het han / sap het han. Chi cong nhan dang lam; truy van gop (dieu_kien.danh_gia_nhieu)."""
    ws = _cong_nhan_dang_lam(db, team_id)
    if not ws:
        return []
    cfg = {**dk_cfg, "bat_buoc_kham_suc_khoe": bool(dk_cfg.get("bat_buoc_kham_suc_khoe")) and xem(SUC_KHOE),
           "bat_buoc_hop_dong": bool(dk_cfg.get("bat_buoc_hop_dong")) and xem(CONG_NHAN_SUA)}
    ket_qua = dk.danh_gia_nhieu(db, [w.id for w in ws], today, cfg)
    out = []
    for w in ws:
        for x in ket_qua[w.id].ly_do:
            loai, tab, ma_quyen = VIEC_HO_SO[x.ma]
            if not xem(ma_quyen):
                continue
            out.append({"loai": loai, "ten_loai": TEN_VIEC[loai], "attendance_id": None, "worker_id": w.id,
                        "ma": w.code, "ho_ten": w.full_name, "ngay": (x.han or today).isoformat(), "mo_ta": x.cau,
                        "phut": None, "gio_vao": None, "gio_ra": None, "segment_id": None, "phien_vao": None,
                        "tab": tab, "muc": x.muc, "han": x.han.isoformat() if x.han else None})
    return out


def _viec_vang(db: Session, att_cfg: dict, now: datetime, cong_nhan: list[Worker], rows: dict[tuple[int, date], Attendance],
               pheps: dict[tuple[int, date], list[Phep]], lich: LichCa) -> list[dict]:
    """Ngay ma ham trang thai tinh ra la vang, trong cua so xet, chua "xac nhan khong phep". Moi cong nhan x moi ngay chi tinh trong bo
    nho, tu dong cong, phep va lich ca ma viec_can_xu_ly da doc."""
    tu, den = cua_so_vang(att_cfg, now)
    if tu > den:
        return []
    xac_nhan = _da_xac_nhan_vang(db, tu, den)
    ngays = [tu + timedelta(days=i) for i in range((den - tu).days + 1)]
    out = []
    for w in cong_nhan:
        for ngay in ngays:
            if (w.id, ngay) in xac_nhan:
                continue
            a = rows.get((w.id, ngay))
            th = tinh_tu_du_lieu(w, ngay, a, list(a.segments) if a else [], pheps.get((w.id, ngay), []), lich, att_cfg, now)
            if th.trang_thai_ngay == tc.TT_VANG:
                out.append({"loai": "vang_khong_phep", "ten_loai": TEN_VIEC["vang_khong_phep"],
                            "attendance_id": a.id if a else None,  # thuong null; co khi moi phien cua ngay da bi huy
                            "worker_id": w.id, "ma": w.code, "ho_ten": w.full_name, "ngay": ngay.isoformat(),
                            "mo_ta": "Vắng cả ngày, chưa có phép", "phut": None, "gio_vao": None, "gio_ra": None,
                            "segment_id": None, "phien_vao": None})
    return out


def _cong_co_quet(x: QuetCongChuaChamCong | None, tz) -> str:
    return CONG_CO_QUET.format(cau_cac_lan(x.cac_lan, tz)) if x is not None else ""


def _viec_co_mat(db: Session, att_cfg: dict, now: datetime, team_id: int | None, viec_vang: list[dict],
                 quet: dict[tuple[int, date], QuetCongChuaChamCong], lich: LichCa) -> list[dict]:
    """Loai co_mat_chua_cham_cong: moi cong nhan moi ngay 1 muc, tu mat khi da co phien cong hoac da bo qua. Hai nguon gop lam
    mot: camera phong lab (DA5a) va luot quet o cong (quet, DA7; di cong tac toi cuoi ca thi khong co muc nay). Muc vang cung nguoi
    cung ngay (viec_vang): them CAMERA_CO_THAY, CONG_CO_QUET vao mo ta (ke ca nguoi di cong tac), de can bo khong xac nhan nham."""
    tz, thay = mui_gio(att_cfg), co_mat_chua_cham_cong(db, att_cfg, now, team_id, lich=lich)
    for x in viec_vang:
        khoa = x["worker_id"], date.fromisoformat(x["ngay"])
        x["mo_ta"] += (CAMERA_CO_THAY if khoa in thay else "") + _cong_co_quet(quet.get(khoa), tz)
    quet = {k: x for k, x in quet.items() if not x.di_cong_tac}
    out = []
    for wid, ngay in {**thay, **quet}:
        camera, cong = thay.get((wid, ngay)), quet.get((wid, ngay))
        x, mo_ta_viec = camera or cong, mo_ta_co_mat(camera, cong, tz)
        if mo_ta_viec is not None and not x.bo_qua:
            out.append({"loai": "co_mat_chua_cham_cong", "ten_loai": TEN_VIEC["co_mat_chua_cham_cong"], "attendance_id": None,
                        "worker_id": wid, "ma": x.worker.code, "ho_ten": x.worker.full_name, "ngay": ngay.isoformat(),
                        "mo_ta": mo_ta_viec, "phut": None, "gio_vao": None, "gio_ra": None, "segment_id": None,
                        "phien_vao": None})
    return out


def _viec_nghi_van_di_lam(db: Session, att_cfg: dict, now: datetime, team_id: int | None = None) -> list[dict]:
    """Loai nghi_phep_van_di_lam (DA7): phep nghi ca ngay da duyet ma ngay do co gio vao, tu hom nay - vang_xet_toi_da_ngay den
    hom nay. Cho nguoi co quyen duyet phep (nut Huy phep). Cong cua ngay tinh theo phien nhu thuong, khong doi. 1 truy van;
    huy phep hoac huy het phien (check_in thanh rong) thi tu mat."""
    tz = mui_gio(att_cfg)
    hom_nay = ngay_cong(now, tz)
    q = select(Phep.id, Phep.ngay, Attendance.id, Attendance.check_in, Worker).select_from(Phep).join(
        Attendance, and_(Attendance.worker_id == Phep.worker_id, Attendance.work_date == Phep.ngay)).join(
        Worker, Phep.worker_id == Worker.id).where(
        Phep.loai == tc.NGHI_CA_NGAY, Phep.trang_thai == DA_DUYET, Attendance.check_in.is_not(None),
        Phep.ngay >= hom_nay - timedelta(days=att_cfg["vang_xet_toi_da_ngay"]), Phep.ngay <= hom_nay)
    if team_id is not None:
        q = q.where(Worker.team_id == team_id)
    return [{"loai": "nghi_phep_van_di_lam", "ten_loai": TEN_VIEC["nghi_phep_van_di_lam"], "attendance_id": att_id,
             "worker_id": w.id, "ma": w.code, "ho_ten": w.full_name, "ngay": ngay.isoformat(),
             "mo_ta": f"Có phép nghỉ cả ngày, nhưng đã vào làm lúc {gio_phut_ngay(vao, tz, ngay)}", "phut": None,
             "gio_vao": gio_phut(vao, tz), "gio_ra": None, "segment_id": None, "phien_vao": None, "phep_id": phep_id}
            for phep_id, ngay, att_id, vao, w in db.execute(q)]


def _viec_phep_cho_duyet(pheps: list[Phep], gio_ca: dict[int, GioCa]) -> list[dict]:
    """Loai phep_cho_duyet (DA2): moi DOT phep cho duyet 1 muc (phep.gom_dot; phep mot ngay la dot co 1 phep), cho nguoi co quyen duyet: nut
    Duyet / Tu choi ap dung cho moi phep trong phep_ids. ngay: ngay dau cua dot."""
    out = []
    for ds in gom_dot(pheps):
        p, cuoi = ds[0], ds[-1]
        khoang = f", {len(ds)} ngày từ {p.ngay:%d/%m/%Y} đến {cuoi.ngay:%d/%m/%Y}" if len(ds) > 1 else ""
        out.append({"loai": "phep_cho_duyet", "ten_loai": TEN_VIEC["phep_cho_duyet"], "attendance_id": None,
                    "worker_id": p.worker_id, "ma": p.worker.code, "ho_ten": p.worker.full_name, "ngay": p.ngay.isoformat(),
                    "mo_ta": f"{mo_ta(p, gio_ca.get(p.id))}{khoang}. Lý do: {p.ly_do}", "phut": None, "gio_vao": None, "gio_ra": None,
                    "segment_id": None, "phien_vao": None, "phep_id": p.id, "nguoi_de_nghi": _ten(p.nguoi_tao_user),
                    "den_ngay": cuoi.ngay.isoformat(), "so_ngay": len(ds), "phep_ids": [x.id for x in ds]})
    return out


def viec_can_xu_ly(db: Session, att_cfg: dict, now: datetime, nguoi_xem: User | None = None,
                   dk_cfg: dict | None = None, bh_cfg: dict | None = None) -> list[dict]:
    """Cac ngay can can bo xu ly: co phien thieu gio ra (chua tinh ngay cong); di muon / ve som KHONG phep qua
    attendance.nguong_can_giai_trinh_phut chua "xac nhan khong phep" (ve som chi xet khi ca ngay do da ket thuc);
    vang ca ngay chua co phep (_viec_vang); co mat nhung chua cham cong (_viec_co_mat, DA5a, DA7); phep cho duyet (DA2); co
    phep nghi nhung van di lam (_viec_nghi_van_di_lam, DA7).

    nguoi_xem (DA2, PROMPT_DA2 muc 4.5-4.6): chi tra muc nguoi do XU LY DUOC, trong to cua ho (to truong):
      thieu_gio_ra: cham_cong.sua; di muon / ve som / vang chua co phep, co mat nhung chua cham cong: cham_cong.sua hoac
      phep.de_nghi (them phep);
      phep_cho_duyet (moi dot 1 muc), nghi_phep_van_di_lam: phep.duyet. None = moi muc, moi to (nhu truoc DA2). Ngay vang / muon /
      som co phep dang cho duyet: van la muc do, mo ta them "(co phep dang cho duyet)". Van la truy van gop: so truy van khong
      tang theo so cong nhan x so ngay.
    dk_cfg (DA3, khoi dieu_kien): them muc ho so an toan hom nay (_viec_ho_so): chung chi -> chung_chi.xem (Giam sat
      an toan, Ban chi huy thay; to truong: to minh); kham suc khoe -> suc_khoe.chi_tiet (nguoi khong co quyen KHONG
      thay muc suc khoe); hop dong -> cong_nhan.sua. None = khong co muc ho so (nhu truoc DA3).
    bh_cfg (DA3 muc 5, bao_ho.cau_hinh): them muc bao_ho_den_han_thay cho nguoi co chung_chi.xem. None = khong co."""
    tz, nguong = mui_gio(att_cfg), att_cfg["nguong_can_giai_trinh_phut"]
    xem = (lambda *ma: True) if nguoi_xem is None else (lambda *ma: co_mot_trong(nguoi_xem, *ma))  # noqa: E731
    team_id = pham_vi_to(nguoi_xem)
    # xem_thieu (cham_cong.sua) thi luon co xem_giai_trinh: khong co xem_giai_trinh thi khong can doc dong cong nao
    xem_thieu, xem_giai_trinh, xem_duyet = xem(CHAM_CONG_SUA), xem(CHAM_CONG_SUA, PHEP_DE_NGHI), xem(PHEP_DUYET)
    (tu, den), hom_nay = cua_so_vang(att_cfg, now), ngay_cong(now, tz)
    cho: list[Phep] = []
    if xem_giai_trinh or xem_duyet:  # 1 truy van: phep cho duyet (+ 2 truy van nap cong nhan, nguoi tao neu co phep)
        q = select(Phep).options(selectinload(Phep.worker), selectinload(Phep.nguoi_tao_user)).where(Phep.trang_thai == CHO_DUYET)
        if team_id is not None:
            q = q.join(Worker, Phep.worker_id == Worker.id).where(Worker.team_id == team_id)
        cho = db.scalars(q.order_by(Phep.ngay, Phep.id)).all()
    # lui 1 ngay: lan thay luc rang sang cua ngay tu co the thuoc ca dem hom truoc; phu ca ngay cua moi phep cho duyet
    lich = LichCa(db, att_cfg, min([tu - MOT_NGAY, *(p.ngay for p in cho)]), max([hom_nay, *(p.ngay for p in cho)]))
    out, quet, dong = [], {}, []
    if xem_giai_trinh:
        # mot truy van: dong cong trong cua so xet vang, va moi dong con viec (co phien thieu gio ra; muon / som qua nguong chua xac nhan)
        q = select(Attendance).options(selectinload(Attendance.segments)).where(or_(
            and_(Attendance.work_date >= tu, Attendance.work_date <= den),
            Attendance.id.in_(select(AttendanceSegment.attendance_id).where(AttendanceSegment.trang_thai == tc.THIEU_GIO_RA)),
            and_(or_(Attendance.late_minutes > nguong, Attendance.early_leave_minutes > nguong),
                 Attendance.da_xac_nhan_khong_phep.is_(False))))
        if team_id is not None:
            q = q.join(Worker, Attendance.worker_id == Worker.id).where(Worker.team_id == team_id)
        dong = db.scalars(q).all()
        cong_nhan = _workers_for(db, {a.worker_id for a in dong}, tu, team_id)  # nap ca cong nhan cua moi dong cong o tren
        pheps = _phep(db, min([tu, *(a.work_date for a in dong)]), hom_nay)
        out = _viec_vang(db, att_cfg, now, cong_nhan, {(a.worker_id, a.work_date): a for a in dong}, pheps, lich)
        quet = quet_cong_chua_cham_cong(db, att_cfg, now, team_id, lich=lich, ca_cong_tac=True)
        out += _viec_co_mat(db, att_cfg, now, team_id, out, quet, lich)

    def item(a: Attendance, loai: str, mo_ta_viec: str, phut: int | None = None) -> dict:
        thieu = next((s for s in sorted(a.segments, key=lambda s: s.vao_at) if s.trang_thai == tc.THIEU_GIO_RA), None)
        return {"loai": loai, "ten_loai": TEN_VIEC[loai], "attendance_id": a.id, "worker_id": a.worker_id,
                "ma": a.worker.code, "ho_ten": a.worker.full_name, "ngay": a.work_date.isoformat(), "mo_ta": mo_ta_viec,
                "phut": phut, "gio_vao": gio_phut(a.check_in, tz), "gio_ra": gio_phut(a.check_out, tz),
                # thieu_gio_ra: phien can nhap gio ra (nut "Nhap gio ra")
                "segment_id": thieu.id if loai == "thieu_gio_ra" and thieu else None,
                "phien_vao": gio_phut(thieu.vao_at, tz) if loai == "thieu_gio_ra" and thieu else None,
                "phien_vao_hom_sau": loai == "thieu_gio_ra" and thieu is not None and la_hom_sau(thieu.vao_at, tz, a.work_date)}

    for a in dong:
        vao = [gio_phut_ngay(s.vao_at, tz, a.work_date) for s in a.segments if s.trang_thai == tc.THIEU_GIO_RA]
        if xem_thieu and vao:
            out.append(item(a, "thieu_gio_ra", f"Phiên vào {', '.join(vao)} chưa có giờ ra"))
    for a in dong:
        if a.da_xac_nhan_khong_phep or max(a.late_minutes or 0, a.early_leave_minutes or 0) <= nguong or not cac_phien(a):
            continue
        th = tinh_tu_du_lieu(a.worker, a.work_date, a, list(a.segments), pheps.get((a.worker_id, a.work_date), []), lich, att_cfg,
                             now)
        if not th.can_giai_trinh:
            continue
        if th.late_minutes > nguong and not th.muon_co_phep:
            out.append(item(a, "di_muon_khong_phep", f"Đi muộn {th.late_minutes} phút, chưa có phép", th.late_minutes))
        # phien bi dong luc cho nghi viec (gio ra dung ngay cuoi cua dot lam viec; ca dem thi la hom sau ngay cong): khong phai ve som
        nghi_viec_hom_do = th.check_out is not None and lich.dot(a.worker, a.work_date)[1] == ngay_cong(th.check_out, tz)
        if th.early_leave_minutes > nguong and not th.som_co_phep and not nghi_viec_hom_do \
                and now >= lich.gio_ca(a.worker, a.work_date, a).ket_thuc:
            x = quet.get((a.worker_id, a.work_date))
            out.append(item(a, "ve_som_khong_phep", f"Về sớm {th.early_leave_minutes} phút, chưa có phép"
                            + _cong_co_quet(None if x is None or x.di_cong_tac else x, tz), th.early_leave_minutes))
    if dk_cfg is not None and (xem(CHUNG_CHI_XEM) or xem(SUC_KHOE) or xem(CONG_NHAN_SUA)):
        out += _viec_ho_so(db, dk_cfg, hom_nay, team_id, xem)
    if bh_cfg is not None and xem(CHUNG_CHI_XEM):
        out += bao_ho.viec_den_han_thay(db, bh_cfg, hom_nay, team_id)
    co_cho = {(p.worker_id, p.ngay.isoformat()) for p in cho}
    for x in out:  # ngay vang / muon / som da co phep de nghi, chua duyet: van can xu ly (phep chua co tac dung)
        if x["loai"] not in ("thieu_gio_ra", "co_mat_chua_cham_cong") and (x["worker_id"], x["ngay"]) in co_cho:
            x["mo_ta"] += CO_PHEP_CHO_DUYET
    if xem_duyet:
        out += _viec_phep_cho_duyet(cho, gio_ca_cua_phep(db, cho, att_cfg, lich)) + _viec_nghi_van_di_lam(db, att_cfg, now, team_id)
    return sorted(out, key=lambda x: (x["ngay"], x["ma"], x["loai"]), reverse=True)


def dieu_kien_tong_quan(db: Session, dk_cfg: dict, today: date, team_id: int | None, xem=None,
                        so_muc: int = 10) -> dict:
    """DA3: so cong nhan dang lam theo mau dieu kien hom nay; so_muc muc sap het han gan nhat (vang: han trong
    bao_truoc_ngay ngay toi). Moi muc chi hien voi nguoi co quyen cua loai do (VIEC_HO_SO): KHONG co muc suc khoe voi
    nguoi khong co suc_khoe.chi_tiet, khong co muc hop dong voi nguoi khong co cong_nhan.sua. xem None = moi muc."""
    xem = xem or (lambda *ma: True)  # noqa: E731
    ws = _cong_nhan_dang_lam(db, team_id)
    ket_qua = dk.danh_gia_nhieu(db, [w.id for w in ws], today, dk_cfg) if ws else {}
    dem = {dk.XANH: 0, dk.VANG: 0, dk.DO: 0}
    sap = []
    for w in ws:
        d = ket_qua[w.id]
        dem[d.mau] += 1
        for x in d.ly_do:
            if x.muc == dk.VANG and x.han is not None and xem(VIEC_HO_SO[x.ma][2]):
                sap.append({"worker_id": w.id, "ma": w.code, "ho_ten": w.full_name, "loai": VIEC_HO_SO[x.ma][0],
                            "ten_loai": TEN_VIEC[VIEC_HO_SO[x.ma][0]], "mo_ta": x.cau, "han": x.han.isoformat(),
                            "so_ngay": (x.han - today).days, "tab": VIEC_HO_SO[x.ma][1]})
    sap.sort(key=lambda r: (r["han"], r["ma"], r["loai"]))
    return {"dieu_kien_hom_nay": dem, "sap_het_han": sap[:so_muc]}


def tong_quan(db: Session, att_cfg: dict, now: datetime, latest: int = 10, che_do: str = "khuon_mat_bao_ho",
              nguoi_xem: User | None = None, dk_cfg: dict | None = None, bh_cfg: dict | None = None) -> dict:
    """So cong nhan, da vao, dang co mat (kem danh sach), luot dat / khong dat, ti le dat, so luot theo gio, Viec can
    xu ly, luot moi nhat. Mau moi luot: phan_loai_luot (giong man hinh cong). Da vao, dang co mat (DA7 buoc 2): gom ca nguoi vao ca
    tu hom qua con phien mo, chua qua han_gio_ra (ca dem).
    DA1 (quyet dinh 22/12/2026): luot do vi nghi gia mao (gia_mao) va vi khong du dieu kien vao lam (khong_du_dieu_kien)
    KHONG gop vao "luot khong dat": dem rieng nghi_gia_mao, khong_du_dieu_kien (va chua_xac_thuc = luot nghi gia mao
    dau tien, mau vang, cho thu lai). "Khong dat bao ho" (luot_khong_dat, ty_le_dat) chi tinh o che do cong cu
    khuon_mat_bao_ho; che do chi_khuon_mat tra None.
    nguoi_xem (DA2): to truong chi thay so lieu cong nhan to minh (luot khong nhan ra ai thi khong tinh); so Viec can
    xu ly theo quyen cua nguoi xem. None = ca cong truong (nhu truoc).
    dk_cfg (DA3): them dieu_kien_hom_nay {xanh, vang, do} va sap_het_han (dieu_kien_tong_quan) cho nguoi xem duoc dieu
    kien vao lam. None = khong them (nhu truoc DA3).
    Nguoi xem KHONG co cham_cong.xem (Giam sat an toan, quyet dinh duyet DA3): chi ngay, che_do, so_cong_nhan,
    viec_can_xu_ly va phan dieu kien; KHONG co so lieu cham cong / luot cong (khong chay cac truy van do)."""
    tz = mui_gio(att_cfg)
    today = ngay_cong(now, tz)
    start, end = khoang_ngay(today, tz)
    team_id = pham_vi_to(nguoi_xem)
    xem = (lambda *ma: True) if nguoi_xem is None else (lambda *ma: co_mot_trong(nguoi_xem, *ma))  # noqa: E731
    phan_dieu_kien = (dieu_kien_tong_quan(db, dk_cfg, today, team_id, xem)
                      if dk_cfg is not None and xem(DIEU_KIEN_XEM) else {})
    if not xem(CHAM_CONG_XEM):
        q_cn = select(func.count(Worker.id)).where(Worker.status == DANG_LAM)
        if team_id is not None:
            q_cn = q_cn.where(Worker.team_id == team_id)
        return {"ngay": today.isoformat(), "che_do": che_do, "so_cong_nhan": db.scalar(q_cn) or 0,
                "viec_can_xu_ly": len(viec_can_xu_ly(db, att_cfg, now, nguoi_xem, dk_cfg, bh_cfg)), **phan_dieu_kien}
    cua_to = None if team_id is None else select(Worker.id).where(Worker.team_id == team_id)
    dang_mo = select(AttendanceSegment.attendance_id).where(AttendanceSegment.trang_thai == tc.MO)
    q_came = select(Attendance).options(selectinload(Attendance.segments)).where(Attendance.check_in.is_not(None), or_(
        Attendance.work_date == today, and_(Attendance.work_date == today - MOT_NGAY, Attendance.id.in_(dang_mo))))
    came = [a for a in db.scalars(q_came if cua_to is None else q_came.where(Attendance.worker_id.in_(cua_to)))
            if a.work_date == today or now <= han_gio_ra(gio_ca_ngay(a, a.shift, a.work_date, tz), att_cfg)]
    present = sorted({a.worker_id: a for a in sorted(came, key=lambda a: a.work_date) if any(s.trang_thai == tc.MO for s in a.segments)}.values(),
                     key=lambda a: a.check_in)
    theo_gio = [{"gio": h, "dat": 0, "khong_dat": 0, "khac": 0, XANH: 0, DO: 0, VANG: 0} for h in range(24)]
    so_luot = luot_dat = luot_khong_dat = 0
    dem_ly_do = {LY_DO_GIA_MAO: 0, LY_DO_CHUA_XAC_THUC: 0, KHONG_DU_DIEU_KIEN: 0}
    q_luot = select(PpeCheck.checked_at, PpeCheck.result, PpeCheck.worker_id, PpeCheck.action, PpeCheck.action_reason) \
        .where(PpeCheck.checked_at >= start, PpeCheck.checked_at < end)
    q_moi = select(PpeCheck).options(selectinload(PpeCheck.worker)).order_by(PpeCheck.checked_at.desc(), PpeCheck.id.desc()).limit(latest)
    q_cn = select(func.count(Worker.id)).where(Worker.status == DANG_LAM)
    if cua_to is not None:
        q_luot, q_moi = q_luot.where(PpeCheck.worker_id.in_(cua_to)), q_moi.where(PpeCheck.worker_id.in_(cua_to))
        q_cn = q_cn.where(Worker.team_id == team_id)
    for t, kq, wid, action, reason in db.execute(q_luot).all():
        mau = phan_loai_luot(kq, wid is not None, action, reason)
        o = theo_gio[t.astimezone(tz).hour]
        o["dat" if kq == DAT else "khong_dat" if kq == KHONG_DAT else "khac"] += 1  # theo ket qua bao ho (nhu truoc)
        o[mau] += 1
        so_luot += 1
        luot_dat += action == GHI_VAO
        luot_khong_dat += mau == DO and reason not in dem_ly_do  # do vi thieu bao ho
        if reason in dem_ly_do:
            dem_ly_do[reason] += 1
    bao_ho = che_do != "chi_khuon_mat"
    return {
        "ngay": today.isoformat(),
        "so_cong_nhan": db.scalar(q_cn) or 0,
        "da_vao": len({a.worker_id for a in came}),
        "dang_co_mat": len(present),
        "so_luot": so_luot,
        # luot VAO da ghi gio vao / luot VAO cua nguoi da nhan ra bi KHONG_DAT (mau do tren man hinh cong)
        "che_do": che_do,
        "luot_dat": luot_dat,
        "luot_khong_dat": luot_khong_dat if bao_ho else None,
        "ty_le_dat": (round(luot_dat / (luot_dat + luot_khong_dat), 3) if luot_dat + luot_khong_dat else None) if bao_ho
        else None,
        "nghi_gia_mao": dem_ly_do[LY_DO_GIA_MAO],              # do: nghi gia mao 2 luot lien tiep
        "chua_xac_thuc": dem_ly_do[LY_DO_CHUA_XAC_THUC],       # vang: luot nghi gia mao dau tien, cho thu lai
        "khong_du_dieu_kien": dem_ly_do[KHONG_DU_DIEU_KIEN],   # do: ho so an toan chua du
        "viec_can_xu_ly": len(viec_can_xu_ly(db, att_cfg, now, nguoi_xem, dk_cfg, bh_cfg)),
        "dang_co_mat_ds": [{"worker_id": a.worker_id, "ma": a.worker.code, "ho_ten": a.worker.full_name,
                            "to_doi": a.worker.team.name if a.worker.team else None,
                            "gio_vao": gio_phut(a.check_in, tz)} for a in present],
        "luot_theo_gio": theo_gio,  # 24 gio: dat / khong_dat / khac (ket qua bao ho) + xanh / do / vang (mau man hinh)
        "luot_moi_nhat": db.scalars(q_moi).all(),  # API doi sang JSON
        **phan_dieu_kien,
    }
