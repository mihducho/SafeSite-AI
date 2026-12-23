"""Dieu kien vao lam cua 1 cong nhan o 1 ngay (DE_TAI_DO_AN.md muc 6.3; docs/NGHIEP_VU_HO_SO_AN_TOAN.md): mau xanh /
vang / do + ly do tieng Viet. DA1 dat diem noi, DA3 cai that.

1. danh_gia(ho_so, ngay, cau_hinh) -> DieuKien: HAM THUAN (khong doc CSDL), quy tac:
   - chung chi bat buoc = cac loai dang dung co nhom huan luyen cua cong nhan trong nhom_ap_dung. "Con han": hieu_luc,
     da cap (ngay_cap <= ngay xet) va (ngay_het_han NULL hoac >= ngay xet: tinh CA ngay het han). Nhieu chung chi
     cung loai: lay cai het han muon nhat. Thu hoi = coi nhu khong co. Khong con han -> DO ("... het han ngay ..." neu
     tung co, khong thi "Chua co chung chi: ...");
   - kham suc khoe (khi bat_buoc_kham_suc_khoe): lan kham MOI NHAT co ngay_kham <= ngay xet; khong co, ket luan
     khong_du, hoac ngay_kham_tiep < ngay xet -> DO. Moi ly do suc khoe la NHAY CAM (nhay_cam = True);
   - hop dong (khi bat_buoc_hop_dong): khong co hop dong phu ngay xet -> DO;
   - VANG: khong do, nhung co han (chung chi, kham tiep, ket thuc hop dong noi tiep) roi vao bao_truoc_ngay ngay toi;
   - XANH: con lai.
2. danh_gia_nhieu(db, worker_ids, ngay, cau_hinh): doc ho so cua NHIEU nguoi bang so truy van co dinh (toi da 5, khong
   tang theo so nguoi): danh sach cong nhan, Viec can xu ly, tong quan.
3. kiem_tra_dieu_kien_vao_lam(db, worker, ngay, cau_hinh): o cong (cham_cong.cham_cong_tu_dong, truoc khi ghi VAO). Ket
   qua 1 nguoi / 1 ngay duoc DEM trong bo nho (dung chung moi session cua cung 1 Database: Session.info, app/db.py);
   xoa_dem khi chung chi, kham, hop dong, nhom huan luyen cua nguoi do doi (xoa het khi danh muc chung chi doi). Dem
   song toi da DEM_GIAY giay (du lieu sua tu ngoai ung dung, vd script). cau_hinh None -> luon xanh (nhu DA1).
4. Cau cho man hinh cong: KHONG neu chi tiet suc khoe (cau_chan, cau_nhac): ly do nhay cam -> cau chung.
   ppe_checks.detail chi luu mau + ma ly do; ma cua ly do suc khoe thay bang ma chung MA_SUC_KHOE (khong lo ket luan).
"""
import time as _time
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChungChi, HopDong, KhamSucKhoe, LoaiChungChi, Worker

XANH, VANG, DO = "xanh", "vang", "do"
CANH_BAO, CHAN = "canh_bao", "chan"
KHONG_DU_DIEU_KIEN = "khong_du_dieu_kien"
HIEU_LUC, THU_HOI = "hieu_luc", "thu_hoi"                                  # chung_chi.trang_thai
DU, KHONG_DU = "du", "khong_du"                                            # kham_suc_khoe.ket_luan
XAC_DINH, KHONG_XAC_DINH = "xac_dinh_thoi_han", "khong_xac_dinh_thoi_han"  # hop_dong.loai
NHOM_HUAN_LUYEN = range(1, 7)  # ND 44/2016/ND-CP: 6 nhom

# ma ly do (LyDo.ma)
CHUNG_CHI_HET_HAN, THIEU_CHUNG_CHI, CHUNG_CHI_SAP_HET_HAN = "chung_chi_het_han", "thieu_chung_chi", "chung_chi_sap_het_han"
KHAM_CHUA_CO, KHAM_QUA_HAN, KHAM_KHONG_DU, KHAM_SAP_DEN_HAN = "kham_chua_co", "kham_qua_han", "kham_khong_du", \
    "kham_sap_den_han"
HOP_DONG_CHUA_CO, HOP_DONG_HET_HAN, HOP_DONG_SAP_HET_HAN = "hop_dong_chua_co", "hop_dong_het_han", "hop_dong_sap_het_han"
MA_SUC_KHOE = "ho_so_suc_khoe"                     # ma chung thay cho moi ly do suc khoe (detail, nguoi khong co quyen)
CAU_SUC_KHOE = "Hồ sơ sức khoẻ cần cập nhật"       # cau chung cho nguoi khong co quyen xem suc khoe
DEM_GIAY = 600


@dataclass(frozen=True)
class LyDo:
    ma: str
    cau: str                    # tieng Viet, vd "Thẻ an toàn nhóm 3 hết hạn ngày 05/01/2027"
    nhay_cam: bool = False      # True: ly do suc khoe (chi vai tro co quyen suc_khoe.chi_tiet duoc thay)
    muc: str = DO               # do / vang
    han: date | None = None     # ngay het han / ngay kham tiep lien quan (Viec can xu ly, tong quan)
    loai_id: int | None = None  # chung chi: loai lien quan


@dataclass
class DieuKienVaoLam:
    mau: str = XANH
    ly_do: list = field(default_factory=list)  # list[LyDo] (do truoc, vang sau)
    han_gan_nhat: date | None = None           # han som nhat trong bao_truoc_ngay ngay toi (vang)


DieuKien = DieuKienVaoLam


@dataclass
class HoSo:
    """Du lieu cua 1 cong nhan cho danh_gia. Cac phan tu la doi tuong ORM (ChungChi, KhamSucKhoe, HopDong,
    LoaiChungChi) hoac doi tuong bat ky co cung thuoc tinh (test)."""
    nhom_huan_luyen: int = 4
    loai: list = field(default_factory=list)       # danh muc chung chi dang dung
    chung_chi: list = field(default_factory=list)
    kham: list = field(default_factory=list)
    hop_dong: list = field(default_factory=list)


def ten_loai(loai) -> str:
    return (getattr(loai, "ten_ngan", None) or "").strip() or loai.ten


def _ngay(d: date) -> str:
    return f"{d:%d/%m/%Y}"


def _con(so_ngay: int, han: date) -> str:
    return f"hết hạn hôm nay ({_ngay(han)})" if so_ngay == 0 else f"còn {so_ngay} ngày (hết hạn {_ngay(han)})"


def loai_bat_buoc(loai_ds, nhom: int) -> list:
    return sorted((lo for lo in loai_ds if getattr(lo, "dang_dung", True) and nhom in (lo.nhom_ap_dung or [])),
                  key=lambda lo: lo.id or 0)


def _xet_chung_chi(hs: HoSo, ngay: date, den: date) -> list[LyDo]:
    out = []
    for lo in loai_bat_buoc(hs.loai, hs.nhom_huan_luyen):
        ten = ten_loai(lo)
        cua_loai = [c for c in hs.chung_chi if c.loai_id == lo.id and c.trang_thai == HIEU_LUC
                    and (c.ngay_cap is None or c.ngay_cap <= ngay)]
        con_han = [c for c in cua_loai if c.ngay_het_han is None or c.ngay_het_han >= ngay]
        if not con_han:
            da_het = [c.ngay_het_han for c in cua_loai if c.ngay_het_han is not None]
            if da_het:
                h = max(da_het)
                out.append(LyDo(CHUNG_CHI_HET_HAN, f"{ten} hết hạn ngày {_ngay(h)}", han=h, loai_id=lo.id))
            else:
                out.append(LyDo(THIEU_CHUNG_CHI, f"Chưa có chứng chỉ: {ten}", loai_id=lo.id))
            continue
        if any(c.ngay_het_han is None for c in con_han):
            continue  # loai khong het han
        h = max(c.ngay_het_han for c in con_han)
        if h <= den:
            out.append(LyDo(CHUNG_CHI_SAP_HET_HAN, f"{ten} {_con((h - ngay).days, h)}", muc=VANG, han=h, loai_id=lo.id))
    return out


def _xet_kham(hs: HoSo, ngay: date, den: date) -> list[LyDo]:
    truoc = [(k.ngay_kham, i, k) for i, k in enumerate(hs.kham) if k.ngay_kham <= ngay]
    if not truoc:
        return [LyDo(KHAM_CHUA_CO, "Chưa có hồ sơ khám sức khoẻ", nhay_cam=True)]
    k = max(truoc, key=lambda x: (x[0], getattr(x[2], "id", None) or 0, x[1]))[2]  # moi nhat
    if k.ket_luan == KHONG_DU:
        return [LyDo(KHAM_KHONG_DU, f"Khám sức khoẻ ngày {_ngay(k.ngay_kham)}: không đủ sức khoẻ", nhay_cam=True)]
    if k.ngay_kham_tiep < ngay:
        return [LyDo(KHAM_QUA_HAN, f"Khám sức khoẻ quá hạn (hạn {_ngay(k.ngay_kham_tiep)})", nhay_cam=True,
                     han=k.ngay_kham_tiep)]
    if k.ngay_kham_tiep <= den:
        so = (k.ngay_kham_tiep - ngay).days
        cau = (f"Khám sức khoẻ định kỳ đến hạn hôm nay ({_ngay(k.ngay_kham_tiep)})" if so == 0
               else f"Khám sức khoẻ định kỳ còn {so} ngày (hạn {_ngay(k.ngay_kham_tiep)})")
        return [LyDo(KHAM_SAP_DEN_HAN, cau, nhay_cam=True, muc=VANG, han=k.ngay_kham_tiep)]
    return []


def _xet_hop_dong(hs: HoSo, ngay: date, den: date) -> list[LyDo]:
    phu = [h for h in hs.hop_dong if h.ngay_bat_dau <= ngay and (h.ngay_ket_thuc is None or h.ngay_ket_thuc >= ngay)]
    if not phu:
        da_het = [h.ngay_ket_thuc for h in hs.hop_dong if h.ngay_ket_thuc is not None and h.ngay_ket_thuc < ngay]
        if da_het:
            return [LyDo(HOP_DONG_HET_HAN, f"Hợp đồng hết hạn ngày {_ngay(max(da_het))}", han=max(da_het))]
        return [LyDo(HOP_DONG_CHUA_CO, "Chưa có hợp đồng lao động còn hiệu lực")]
    het = None if any(h.ngay_ket_thuc is None for h in phu) else max(h.ngay_ket_thuc for h in phu)
    while het is not None:  # hop dong noi tiep (bat dau ngay sau khi hop dong truoc ket thuc): chua coi la sap het han
        tiep = [h for h in hs.hop_dong if h.ngay_bat_dau <= het + timedelta(days=1)
                and (h.ngay_ket_thuc is None or h.ngay_ket_thuc > het)]
        if not tiep:
            break
        het = None if any(h.ngay_ket_thuc is None for h in tiep) else max(h.ngay_ket_thuc for h in tiep)
    if het is not None and het <= den:
        return [LyDo(HOP_DONG_SAP_HET_HAN, f"Hợp đồng {_con((het - ngay).days, het)}", muc=VANG, han=het)]
    return []


def danh_gia(hs: HoSo, ngay: date, cau_hinh: dict) -> DieuKien:
    """Ham thuan: mau + ly do (do truoc, vang sau) cua 1 cong nhan o ngay xet."""
    den = ngay + timedelta(days=int(cau_hinh.get("bao_truoc_ngay", 30)))
    ly_do = _xet_chung_chi(hs, ngay, den)
    if cau_hinh.get("bat_buoc_kham_suc_khoe"):
        ly_do += _xet_kham(hs, ngay, den)
    if cau_hinh.get("bat_buoc_hop_dong"):
        ly_do += _xet_hop_dong(hs, ngay, den)
    do = [x for x in ly_do if x.muc == DO]
    vang = [x for x in ly_do if x.muc == VANG]
    return DieuKien(DO if do else VANG if vang else XANH, do + vang,
                    min((x.han for x in vang if x.han is not None), default=None))


# --- doc CSDL theo lo ---
def danh_muc_dang_dung(db: Session) -> list[LoaiChungChi]:
    return list(db.scalars(select(LoaiChungChi).where(LoaiChungChi.dang_dung.is_(True)).order_by(LoaiChungChi.id)))


def doc_ho_so(db: Session, worker_ids, cau_hinh: dict) -> dict[int, HoSo]:
    """{worker_id: HoSo} bang toi da 5 truy van (cong nhan, danh muc, chung chi, kham neu bat buoc, hop dong neu bat
    buoc), khong phu thuoc so nguoi."""
    ids = sorted(set(worker_ids))
    if not ids:
        return {}
    loai = danh_muc_dang_dung(db)
    ho_so = {wid: HoSo(nhom, loai) for wid, nhom in db.execute(
        select(Worker.id, Worker.nhom_huan_luyen).where(Worker.id.in_(ids)))}
    for c in db.scalars(select(ChungChi).where(ChungChi.worker_id.in_(ids), ChungChi.trang_thai == HIEU_LUC)):
        if c.worker_id in ho_so:
            ho_so[c.worker_id].chung_chi.append(c)
    if cau_hinh.get("bat_buoc_kham_suc_khoe"):
        for k in db.scalars(select(KhamSucKhoe).where(KhamSucKhoe.worker_id.in_(ids))):
            ho_so[k.worker_id].kham.append(k)
    if cau_hinh.get("bat_buoc_hop_dong"):
        for h in db.scalars(select(HopDong).where(HopDong.worker_id.in_(ids))):
            ho_so[h.worker_id].hop_dong.append(h)
    return ho_so


def danh_gia_nhieu(db: Session, worker_ids, ngay: date, cau_hinh: dict) -> dict[int, DieuKien]:
    return {wid: danh_gia(hs, ngay, cau_hinh) for wid, hs in doc_ho_so(db, worker_ids, cau_hinh).items()}


# --- dem (o cong) ---
def _khoa_cau_hinh(cau_hinh: dict) -> tuple:
    return (int(cau_hinh.get("bao_truoc_ngay", 30)), bool(cau_hinh.get("bat_buoc_kham_suc_khoe")),
            bool(cau_hinh.get("bat_buoc_hop_dong")))


def _dem(db: Session) -> dict | None:
    """Bo nho dem dung chung cua Database (app/db.py dat Session.info["bo_nho_dem"]); session khac -> khong dem."""
    chung = db.info.get("bo_nho_dem")
    return None if chung is None else chung.setdefault("dieu_kien", {})


def xoa_dem(db: Session, worker_id: int | None = None) -> None:
    """Xoa ket qua da dem cua 1 cong nhan (None: cua moi nguoi, vd danh muc chung chi doi)."""
    dem = _dem(db)
    if dem is None:
        return
    if worker_id is None:
        dem.clear()
    else:
        for k in [k for k in list(dem) if k[0] == worker_id]:
            dem.pop(k, None)


def kiem_tra_dieu_kien_vao_lam(db: Session, worker: Worker, ngay: date, cau_hinh: dict | None = None) -> DieuKien:
    """O cong, truoc khi ghi VAO. cau_hinh None (goi kieu DA1) -> xanh, khong ly do."""
    if cau_hinh is None:
        return DieuKienVaoLam()
    dem, khoa, now = _dem(db), (worker.id, ngay, _khoa_cau_hinh(cau_hinh)), _time.monotonic()
    if dem is not None and khoa in dem and now - dem[khoa][1] < DEM_GIAY:
        return dem[khoa][0]
    dk = danh_gia_nhieu(db, [worker.id], ngay, cau_hinh).get(worker.id, DieuKienVaoLam())
    if dem is not None:
        dem[khoa] = (dk, now)
    return dk


def chan_vao(dk: DieuKienVaoLam, dk_cfg: dict | None) -> bool:
    """Co chan ghi VAO khong: chi khi mau do VA dieu_kien.che_do = chan."""
    return dk.mau == DO and (dk_cfg or {}).get("che_do") == CHAN


# --- hien thi ---
def _ly_do_quyet_dinh(dk: DieuKien) -> list:
    return [x for x in dk.ly_do if not isinstance(x, LyDo) or x.muc == dk.mau]


def _cau_ro(dk: DieuKien) -> str | None:
    """Cau cu the cho man hinh cong (chu dau viet thuong) neu MOI ly do quyet dinh mau deu khong nhay cam; co ly do suc
    khoe (hoac ly do khong ro loai, vd test DA1 truyen chuoi) -> None (dung cau chung)."""
    ld = _ly_do_quyet_dinh(dk)
    if not ld or any(not isinstance(x, LyDo) or x.nhay_cam for x in ld):
        return None
    return "; ".join(x.cau[:1].lower() + x.cau[1:] for x in ld)


def cau_chan(dk: DieuKien, ten: str) -> str:
    """Man hinh cong, do + che_do chan (khong ghi VAO)."""
    ro = _cau_ro(dk)
    if ro:
        return f"{ten}: {ro}. Chưa ghi công, mời gặp cán bộ an toàn"
    return f"{ten}: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công"


def cau_nhac(dk: DieuKien | None) -> str | None:
    """Dong nhac duoi ket qua (van ghi VAO): do + canh_bao, hoac vang. Xanh -> None."""
    if dk is None or dk.mau == XANH:
        return None
    ro = _cau_ro(dk)
    if dk.mau == DO:
        return f"{ro[:1].upper() + ro[1:]}, mời gặp cán bộ an toàn" if ro else "Hồ sơ an toàn chưa đủ, mời gặp cán bộ"
    return ro[:1].upper() + ro[1:] if ro else "Hồ sơ an toàn sắp hết hạn, mời gặp cán bộ"


def ma_luu(x) -> str:
    """Ma ly do luu vao ppe_checks.detail: ly do suc khoe -> ma chung (khong lo ket luan)."""
    if not isinstance(x, LyDo):
        return "ho_so"
    return MA_SUC_KHOE if x.nhay_cam else x.ma


def chi_tiet_luu(dk: DieuKien) -> dict:
    return {"mau": dk.mau, "ly_do": list(dict.fromkeys(ma_luu(x) for x in dk.ly_do))}


def ly_do_hien_thi(dk: DieuKien, xem_suc_khoe: bool) -> list[dict]:
    """Ly do cho API: nguoi KHONG co quyen xem suc khoe nhan ly do nhay cam o dang chung (1 dong)."""
    out, da_chung = [], False
    for x in dk.ly_do:
        if not isinstance(x, LyDo):
            out.append({"ma": "ho_so", "cau": str(x), "muc": dk.mau, "han": None})
        elif x.nhay_cam and not xem_suc_khoe:
            if not da_chung:
                out.append({"ma": MA_SUC_KHOE, "cau": CAU_SUC_KHOE, "muc": x.muc, "han": None})
                da_chung = True
        else:
            out.append({"ma": x.ma, "cau": x.cau, "muc": x.muc, "han": x.han.isoformat() if x.han else None})
    return out


def dieu_kien_json(dk: DieuKien, xem_suc_khoe: bool) -> dict:
    return {"mau": dk.mau, "ly_do": ly_do_hien_thi(dk, xem_suc_khoe)}
