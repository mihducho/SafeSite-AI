"""Xu ly 1 luot kiem tra tai cong (DE_TAI.md muc 5 buoc 5-6, muc 7, 8; docs/LOGIC_CHAM_CONG.md).

GateWorker (thread nen) xong 1 luot -> LuotKiemTra.tu_ket_qua_cong(ket_qua, luc bat dau luot) -> xu_ly_luot(db, luot):
  1. nhan dien: vector khuon mat -> cong nhan (nhan_dien.py) hoac KHONG_NHAN_RA / KHONG_THAY_MAT.
     Cong chi khuon mat (DE_TAI_DO_AN.md muc 6.1), chong gia mao bat: diem "that" trung binh < chong_gia_mao.nguong_that
     (tren >= so_khung_toi_thieu khung) = luot NGHI gia mao. Xu ly HAI BUOC (quyet dinh sau DA1 C.5, 23/12/2026):
       - luot nghi dau tien -> NGHI_GIA_MAO, ly do chua_xac_thuc, mau vang "Chua xac thuc duoc khuon mat, moi nhin
         thang camera" (nguoi that bi chan nham duoc thu lai ngay);
       - luot nghi ma luot NGAY TRUOC o cung cong cung nghi (NGHI_GIA_MAO / GIA_MAO) va cach <= chong_gia_mao.thu_lai_giay
         -> GIA_MAO, ly do gia_mao, mau do, luu anh minh chung.
     Ca hai buoc: KHONG ghi cong (ca VAO lan RA), worker_id rong, nguoi giong nhat va diem chi ghi vao detail
     (chi_tham_khao) de can bo xem lai;
  2. DUOI khoa theo cong nhan (cham_cong.khoa_cong_nhan): ghi ppe_checks (KHONG ghi vector), cham_cong.py quyet dinh
     vao / ra va ghi phien; commit. Loi IntegrityError (ghi dong thoi tu tien trinh khac): rollback, thu lai 1 lan;
  3. SAU khi commit thanh cong moi ghi anh minh chung paths.check_images/<ngay>/<gio>_<ma>.jpg (file tam roi doi ten):
     loi CSDL thi khong de lai file mo coi. Luot bi tu choi chi vi gio (ngoai_gio_vao, sap_het_ca) lap lai trong
     ANH_LAP_PHUT phut: van ghi ppe_checks nhung khong luu anh nua (DA7);
  4. tra ve SU KIEN cho man hinh cong: mau (xanh/do/vang, phan_loai_luot: dung chung voi trang Tong quan), cau thong
     bao (+ dong phu), cong nhan, hanh dong, gio, anh.
DA3 (dieu kien vao lam, DE_TAI_DO_AN.md muc 6.3): luot VAO cua nguoi ho so do + che_do chan -> do, khong ghi, cau neu cu
the ly do chung chi / hop dong, ly do suc khoe chi noi chung (dieu_kien.cau_chan); do + canh_bao hoac vang -> van ghi
VAO (xanh), thong_bao_phu la dong nhac (dieu_kien.cau_nhac), co canh_bao_dieu_kien de man hinh cong to dai vang.
ppe_checks.detail["dieu_kien"] chi gom mau + ma ly do (ma suc khoe thay bang ma chung).
"""
import os
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.models import PpeCheck, Worker
from app.services.cham_cong import (BO_QUA_TRUNG, GHI_RA, GHI_VAO, KHONG_GHI, LY_DO_KHONG_DUNG_GIO, NGOAI_GIO_VAO, SAP_HET_CA,
                                    VAO, KetQuaChamCong, cham_cong_tu_dong, gio_phut, khoa_cong_nhan, mui_gio)
from app.services.dieu_kien import KHONG_DU_DIEU_KIEN, XANH as DK_XANH, cau_chan, cau_nhac, chi_tiet_luu
from app.services.nhan_dien import NhanDien
from src.checkpoint.evaluate import KHONG_CO_NGUOI, KHONG_DAT, NHIEU_NGUOI

DA_NHAN_RA, KHONG_NHAN_RA, KHONG_THAY_MAT = "DA_NHAN_RA", "KHONG_NHAN_RA", "KHONG_THAY_MAT"
GIA_MAO = "GIA_MAO"            # ppe_checks.face_status moi (DA1): nghi gia mao 2 luot lien tiep
LY_DO_GIA_MAO = "gia_mao"      # ppe_checks.action_reason moi (DA1)
NGHI_GIA_MAO = "NGHI_GIA_MAO"  # ppe_checks.face_status moi (DA1): luot nghi gia mao dau tien, cho thu lai
LY_DO_CHUA_XAC_THUC = "chua_xac_thuc"  # ppe_checks.action_reason moi (DA1)
XANH, DO, VANG = "xanh", "do", "vang"
TEN_THIEU = {"thieu_mu": "thiếu mũ bảo hộ", "thieu_ao": "thiếu áo phản quang"}
ANH_LAP_PHUT = 10  # DA7: cung nguoi, cung ly do ve gio, da co luot kem anh chua qua bay nhieu phut -> khong luu anh nua


def json_safe(v):
    """So numpy -> so Python de luu cot JSON."""
    if isinstance(v, dict):
        return {str(k): json_safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [json_safe(x) for x in v]
    if isinstance(v, np.generic):
        return v.item()
    return v


@dataclass
class LuotKiemTra:
    """Du lieu 1 luot gui sang backend (DE_TAI muc 5 buoc 4). Test tao truc tiep, khong can camera."""
    thoi_diem: datetime                   # co mui gio
    ket_qua: str                          # sau luat nhieu_mat (src/gate/combine.py)
    thieu: list[str] = field(default_factory=list)
    vectors: np.ndarray = field(default_factory=lambda: np.zeros((0, 128), np.float32))  # toi da 5 vector khuon mat
    anh_jpeg: bytes | None = None
    ly_do: str | None = None
    ty_le_co_mat: dict = field(default_factory=dict)
    thoi_gian_ms: float | None = None
    chi_tiet: dict = field(default_factory=dict)  # so lieu xem lai, KHONG co vector
    chong_gia_mao: dict | None = None  # cong chi khuon mat: {p_that_tb, so_khung, ket_luan}; None = khong chay

    @classmethod
    def tu_ket_qua_cong(cls, r: dict, thoi_diem: datetime) -> "LuotKiemTra":
        """Ket qua GateRound.finish (src/gate/round.py) hoac FaceOnlyRound.finish (src/gate/round_face.py) -> LuotKiemTra.
        Vector giu dung so chieu cua bo nhan dang (SFace 128, AuraFace 512)."""
        km = r["khuon_mat"]
        cgm = km.get("chong_gia_mao")
        chi_tiet = {
            "ket_qua_bao_ho": r.get("ket_qua_bao_ho"), "thieu_bao_ho": r.get("thieu_bao_ho"),
            "so_khung": r.get("so_khung"), "so_khung_hop_le": r.get("so_khung_hop_le"), "dem_khung": r.get("dem_khung"),
            "so_khung_co_mat": km.get("so_khung_co_mat"), "ty_le_khung_nhieu_mat": km.get("ty_le_khung_nhieu_mat"),
            "chat_luong_mat": km.get("chat_luong"), "rong_mat_px": km.get("rong_mat_px"), "ms_tb": r.get("ms_tb"),
            "tu_luc_thay_mat_ms": r.get("tu_luc_thay_mat_ms"),
        }
        if "ms_buoc" in r:  # cong chi khuon mat: thoi gian tung buoc, mo hinh nhan dang, chong gia mao (KHONG vector)
            chi_tiet.update(ms_buoc=r["ms_buoc"], mo_hinh=km.get("mo_hinh"), chong_gia_mao=cgm)
        vecs = [np.asarray(v, np.float32).reshape(-1) for v in km["vectors"]]
        return cls(thoi_diem=thoi_diem, ket_qua=r["ket_qua"], thieu=list(r.get("thieu") or []),
                   vectors=np.stack(vecs) if vecs else np.zeros((0, 128), np.float32), anh_jpeg=r.get("anh_jpeg"),
                   ly_do=r.get("ly_do"), ty_le_co_mat=dict(r.get("ty_le_co_mat") or {}),
                   thoi_gian_ms=r.get("thoi_gian_ms"), chi_tiet=json_safe(chi_tiet),
                   chong_gia_mao=json_safe(cgm) if cgm else None)


def la_gia_mao(luot: LuotKiemTra, cgm_cfg: dict | None) -> bool:
    """Chong gia mao dang bat, da co du so_khung_toi_thieu khung va diem "that" trung binh < nguong_that."""
    c = luot.chong_gia_mao or {}
    if not (cgm_cfg or {}).get("bat") or c.get("p_that_tb") is None:
        return False
    return c.get("so_khung", 0) >= cgm_cfg["so_khung_toi_thieu"] and c["p_that_tb"] < cgm_cfg["nguong_that"]


def buoc_gia_mao(db: Session, luot: LuotKiemTra, gate_id: int | None, cgm_cfg: dict) -> str:
    """Luot nghi gia mao: GIA_MAO neu luot NGAY TRUOC o cung cong cung nghi gia mao (NGHI_GIA_MAO hoac GIA_MAO) va
    cach khong qua chong_gia_mao.thu_lai_giay giay; nguoc lai NGHI_GIA_MAO (lan dau, cho thu lai). Mot luot binh thuong
    xen giua (vd khong thay mat, nhan ra binh thuong) lam dut chuoi."""
    q = select(PpeCheck.face_status, PpeCheck.checked_at).where(PpeCheck.checked_at <= luot.thoi_diem)
    q = q.where(PpeCheck.gate_id.is_(None) if gate_id is None else PpeCheck.gate_id == gate_id)
    truoc = db.execute(q.order_by(PpeCheck.checked_at.desc(), PpeCheck.id.desc()).limit(1)).first()
    if truoc is None or truoc.face_status not in (NGHI_GIA_MAO, GIA_MAO):
        return NGHI_GIA_MAO
    cach = (luot.thoi_diem - truoc.checked_at).total_seconds()
    return GIA_MAO if cach <= cgm_cfg.get("thu_lai_giay", 30) else NGHI_GIA_MAO


def duong_dan_anh(t: datetime, tz) -> str:
    """Duong dan tuong doi cua anh luot (luu vao ppe_checks.image_path), vd 2026-11-02/070000_ab12cd34.jpg."""
    local = t.astimezone(tz)
    return f"{local:%Y-%m-%d}/{local:%H%M%S}_{uuid.uuid4().hex[:8]}.jpg"


def ghi_anh(jpeg: bytes, image_dir: Path, rel: str) -> None:
    """Ghi file tam roi doi ten: khong bao gio co file anh ghi do dang."""
    path = Path(image_dir) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(jpeg)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def da_co_anh_gan_day(db: Session, check: PpeCheck) -> bool:
    """Trong ANH_LAP_PHUT phut truoc luot nay, chinh nguoi do da co luot cung ly do va co anh (DA7, VIEC_TREO viec 23)."""
    return db.scalar(select(PpeCheck.id).where(
        PpeCheck.worker_id == check.worker_id, PpeCheck.action_reason == check.action_reason, PpeCheck.id != check.id,
        PpeCheck.image_path.is_not(None), PpeCheck.checked_at > check.checked_at - timedelta(minutes=ANH_LAP_PHUT),
        PpeCheck.checked_at <= check.checked_at).limit(1)) is not None


def anh_trung_luot(db: Session, checks: list[PpeCheck]) -> dict[int, tuple[int, datetime]]:
    """Luc DOC (web, DA7 buoc 3): luot khong co anh vi da_co_anh_gan_day -> (id, thoi diem) cua luot co anh MOI NHAT, de o anh trong noi ro vi sao.
    Dung dieu kien cua da_co_anh_gan_day, tinh lai moi lan doc nen luot cu cung co. Nhieu nhat 1 truy van cho ca danh sach."""
    can = [c for c in checks if not c.image_path and c.worker_id is not None and c.action_reason in LY_DO_KHONG_DUNG_GIO]
    if not can:
        return {}
    P, lui, cac_luc = PpeCheck, timedelta(minutes=ANH_LAP_PHUT), [c.checked_at for c in can]
    co_anh = db.execute(select(P.id, P.worker_id, P.action_reason, P.checked_at).where(
        P.worker_id.in_({c.worker_id for c in can}), P.action_reason.in_(LY_DO_KHONG_DUNG_GIO), P.image_path.is_not(None),
        P.checked_at > min(cac_luc) - lui, P.checked_at <= max(cac_luc)).order_by(P.checked_at, P.id)).all()
    return {c.id: (r.id, r.checked_at) for c in can for r in co_anh  # cu truoc, nen luot moi nhat ghi de len luot cu
            if r.worker_id == c.worker_id and r.action_reason == c.action_reason and c.checked_at - lui < r.checked_at <= c.checked_at}


def phan_loai_luot(ket_qua: str, nhan_ra: bool, hanh_dong: str, ly_do: str | None = None) -> str:
    """Mau cua 1 luot tren man hinh cong (xanh / do / vang). Dung chung voi trang Tong quan (Q14): "luot khong dat"
    = luot mau DO = luot VAO cua nguoi DA NHAN RA bi KHONG_DAT (trong gio vao ca). DA1: gia mao (ly do gia_mao, nghi
    2 luot lien tiep) va bi chan vi ho so an toan do (khong_du_dieu_kien, DE_TAI_DO_AN.md muc 12 buoc 3) cung la do;
    luot nghi gia mao dau tien (chua_xac_thuc) la vang."""
    if ly_do in (LY_DO_GIA_MAO, KHONG_DU_DIEU_KIEN):
        return DO
    if ly_do == LY_DO_CHUA_XAC_THUC:
        return VANG
    if hanh_dong in (GHI_VAO, GHI_RA, BO_QUA_TRUNG):
        return XANH
    if nhan_ra and ket_qua == KHONG_DAT and not ly_do:
        return DO
    return VANG


def thong_bao_cong(luot: LuotKiemTra, worker: Worker | None, kq: KetQuaChamCong, tz) -> tuple[str, str, str | None]:
    """(mau, cau thong bao, dong phu) cho man hinh cong (DE_TAI muc 5 buoc 6)."""
    mau = phan_loai_luot(luot.ket_qua, worker is not None, kq.hanh_dong, kq.ly_do)
    if kq.ly_do == LY_DO_GIA_MAO:
        return mau, "Không xác thực được khuôn mặt. Mời gặp cán bộ", None
    if kq.ly_do == LY_DO_CHUA_XAC_THUC:
        return mau, "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera", None
    # bi tu choi vi gio thi noi ly do gio, khong moi dung lai vao vi tri: cong cho nguoi do roi di moi kiem tra tiep (DA7)
    if worker is None or (kq.hanh_dong == KHONG_GHI and luot.ket_qua in (NHIEU_NGUOI, KHONG_CO_NGUOI)
                          and kq.ly_do not in LY_DO_KHONG_DUNG_GIO):
        if luot.ket_qua == NHIEU_NGUOI:
            return mau, "Mời từng người một", None
        if luot.ket_qua == KHONG_CO_NGUOI:
            return mau, "Mời đứng vào vị trí, nhìn vào camera", None
        return mau, "Chưa nhận diện được, mời nhìn thẳng camera", None
    ten, gio = worker.full_name, gio_phut(luot.thoi_diem, tz)
    if kq.hanh_dong == GHI_VAO:
        return mau, (f"Chào mừng trở lại {ten}. Đã ghi giờ vào {gio}" if kq.vao_lai
                     else f"Xin chào {ten}. Đã ghi giờ vào {gio}"), cau_nhac(kq.dieu_kien)
    if kq.hanh_dong == GHI_RA:
        if kq.tong_hop is not None and kq.tong_hop.som_co_phep:
            return mau, f"Tạm biệt {ten}. Đã ghi giờ ra {gio} (về sớm có phép)", None
        return mau, f"Tạm biệt {ten}. Đã ghi giờ ra {gio}", \
            "Về sớm chưa có phép, vui lòng báo tổ trưởng" if kq.nhac_ve_som else None
    if kq.hanh_dong == BO_QUA_TRUNG:
        loai = "vào" if kq.moc_huong == VAO else "ra"
        return mau, f"{ten}: đã ghi giờ {loai} {gio_phut(kq.moc, tz)}, không ghi lặp", None
    if kq.ly_do == NGOAI_GIO_VAO:
        return mau, (f"Chưa đến giờ vào ca (từ {gio_phut(kq.moc, tz)})" if kq.som_qua
                     else "Đã hết giờ vào ca hôm nay"), None
    if kq.ly_do == SAP_HET_CA:
        return mau, (f"{ten}: đã ghi giờ ra {gio_phut(kq.moc, tz)}, sắp hết ca nên không ghi giờ vào nữa" if kq.moc is not None
                     else f"{ten}: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ"), None
    if kq.ly_do == KHONG_DU_DIEU_KIEN:  # khong neu chi tiet suc khoe o cong (du lieu nhay cam, DE_TAI_DO_AN.md muc 6.3)
        return mau, cau_chan(kq.dieu_kien, ten) if kq.dieu_kien is not None else \
            f"{ten}: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công", None
    if luot.ket_qua == KHONG_DAT:  # luot vao khong dat
        return mau, f"{ten}: {', '.join(TEN_THIEU.get(t, t) for t in luot.thieu)}. Chưa ghi công", None
    return mau, f"{ten}: mời đứng yên để kiểm tra lại", None  # KHONG_XAC_DINH


def xu_ly_luot(db: Session, luot: LuotKiemTra, *, settings: dict, nhan_dien: NhanDien, image_dir: str | Path,
               gate_id: int | None = None) -> dict:
    tz = mui_gio(settings["attendance"])

    worker, m = None, None
    gia_mao = la_gia_mao(luot, settings.get("chong_gia_mao"))  # nghi gia mao (buoc 1 hoac 2)
    if len(luot.vectors) == 0:
        face_status = KHONG_THAY_MAT
    else:
        m = nhan_dien.nhan_dien(db, luot.vectors)  # nghi gia mao: van so de ghi nguoi giong nhat vao detail, KHONG ghi cong
        worker = db.get(Worker, m.ma) if m.ma is not None and not gia_mao else None
        face_status = (buoc_gia_mao(db, luot, gate_id, settings["chong_gia_mao"]) if gia_mao
                       else DA_NHAN_RA if worker is not None else KHONG_NHAN_RA)
    ly_do_gia_mao = {GIA_MAO: LY_DO_GIA_MAO, NGHI_GIA_MAO: LY_DO_CHUA_XAC_THUC}.get(face_status)

    nearest = db.get(Worker, m.ma_gan_nhat) if m is not None and m.ma_gan_nhat is not None else None
    detail = {**luot.chi_tiet, "ly_do": luot.ly_do,
              "nhan_dien": None if m is None else {
                  "gan_nhat_id": m.ma_gan_nhat, "gan_nhat_ma": nearest.code if nearest else None,
                  "diem": None if m.diem is None else round(m.diem, 4),
                  "diem_thu_hai": None if m.diem_thu_hai is None else round(m.diem_thu_hai, 4),
                  **({"chi_tham_khao": True} if gia_mao else {})}}
    worker_id = worker.id if worker is not None else None
    rel = duong_dan_anh(luot.thoi_diem, tz) if luot.anh_jpeg else None

    for lan in (1, 2):  # ghi dong thoi tu tien trinh khac -> IntegrityError: rollback, doc lai, thu lai 1 lan
        try:
            with khoa_cong_nhan(db, worker_id) if worker_id is not None else nullcontext():
                worker = db.get(Worker, worker_id) if worker_id is not None else None
                check = PpeCheck(
                    gate_id=gate_id, worker_id=worker_id, checked_at=luot.thoi_diem, face_status=face_status,
                    face_score=None if m is None or m.diem is None or gia_mao else round(m.diem, 4), result=luot.ket_qua,
                    missing=list(luot.thieu), presence_ratio=json_safe(luot.ty_le_co_mat), reason=luot.ly_do,
                    duration_ms=luot.thoi_gian_ms, action=KHONG_GHI, image_path=rel, detail=json_safe(detail))
                db.add(check)
                db.flush()  # lay check.id cho phien (vao_check_id / ra_check_id)
                kq = KetQuaChamCong(None, KHONG_GHI, ly_do=ly_do_gia_mao)
                if worker is not None:
                    kq = cham_cong_tu_dong(db, worker, luot.ket_qua, luot.thoi_diem, check, settings["attendance"],
                                           settings.get("dieu_kien"))
                check.direction, check.action, check.action_reason = kq.huong, kq.hanh_dong, kq.ly_do
                if kq.ly_do in LY_DO_KHONG_DUNG_GIO and check.image_path and da_co_anh_gan_day(db, check):
                    check.image_path = None
                if kq.dieu_kien is not None:  # chi mau + ma ly do; ma suc khoe la ma chung (khong lo ket luan)
                    check.detail = {**check.detail, "dieu_kien": chi_tiet_luu(kq.dieu_kien)}
                db.commit()
            break
        except (IntegrityError, OperationalError):
            db.rollback()
            if lan == 2:
                raise
    if check.image_path:
        ghi_anh(luot.anh_jpeg, Path(image_dir), check.image_path)  # sau khi commit: loi CSDL thi khong co file mo coi

    mau, text, phu = thong_bao_cong(luot, worker, kq, tz)
    return {
        "loai": "luot",
        "id": check.id,
        "mau": mau,
        "thong_bao": text,
        "thong_bao_phu": phu,  # vd "Về sớm chưa có phép, vui lòng báo tổ trưởng"
        # DA7 buoc 3, chi luot ngoai gio vao ca: dong phu chi hien chu, man hinh cong khong doc (khac thong_bao_phu)
        **({"ca_hom_nay": f"Ca hôm nay: {kq.ca_hom_nay}"} if kq.ca_hom_nay else {}),
        "cong_nhan": None if worker is None else {"id": worker.id, "ma": worker.code, "ten": worker.full_name},
        "hanh_dong": kq.hanh_dong,
        "huong": kq.huong,
        "ly_do_ghi": kq.ly_do,
        "gio": gio_phut(luot.thoi_diem, tz),
        "thoi_diem": luot.thoi_diem.astimezone(tz).isoformat(timespec="seconds"),
        "ket_qua": luot.ket_qua,
        "thieu": list(luot.thieu),
        "trang_thai_mat": face_status,
        "diem": check.face_score,
        "anh": f"/api/luot/{check.id}/anh" if check.image_path else None,
        "ghi_cong": kq.hanh_dong in (GHI_VAO, GHI_RA),
        "vao_lai": kq.vao_lai,                                                   # ghi_vao phien thu 2 tro di
        "som_co_phep": bool(kq.tong_hop is not None and kq.tong_hop.som_co_phep),  # ghi_ra ve som co phep
        # DA3: ghi VAO nhung ho so an toan do (che do canh_bao) / vang -> man hinh cong to dai nhac mau vang
        "canh_bao_dieu_kien": kq.hanh_dong == GHI_VAO and kq.dieu_kien is not None and kq.dieu_kien.mau != DK_XANH,
        "mau_dieu_kien": kq.dieu_kien.mau if kq.dieu_kien is not None else None,
    }
