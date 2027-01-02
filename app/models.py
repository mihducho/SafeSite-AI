"""Cac bang CSDL (DE_TAI.md muc 10), viet bang SQLAlchemy nen chay tren MySQL 8 / MariaDB, SQLite, PostgreSQL.
Moi chuoi (String) deu co do dai (MySQL bat buoc VARCHAR(n)); thoi diem dung UTCDateTime (gio UTC, app/db.py);
JSON -> kieu JSON (MariaDB: LONGTEXT co kiem tra JSON); LargeBinary -> BLOB.
Ten bang, ten cot theo dung muc 10; them cac cot:
  gates.rotate        goc xoay hinh camera (truoc day luu cung vung trong configs/gates.yaml)
  ppe_checks.detail   so lieu de xem lai/hieu chinh nguong: ket qua bao ho goc, so khung, ti le khung nhieu mat,
                      nguoi giong nhat va diem nguoi thu hai... KHONG chua vector khuon mat.
Vector khuon mat: nguon chinh la face_samples.embedding (dim so float32: SFace 128 so = 512 byte, AuraFace 512 so);
DA1 (migration 0002_mau_mat_v2): face_samples them model_version, dim, spoof_score, do_net; CHI tren MariaDB them bang
mau_mat_vector (VECTOR(512) + VECTOR INDEX cosine) de tim mau gan nhat bang CSDL (face.match_backend: mariadb_vector).
Bang nay KHONG khai bao bang ORM (SQLite khong co kieu VECTOR): tao / xoa cung Base.metadata qua su kien ben duoi.

Cham cong v2 (docs/LOGIC_CHAM_CONG.md): attendance_segments (phien vao-ra), phep (phep / giai trinh),
nhat_ky_cham_cong (moi thao tac tay). attendance = bang TONG HOP 1 ngay, tinh lai tu cac phien.

DA3 (migration 0004_ho_so_an_toan, DE_TAI_DO_AN.md muc 6.3, 7): nha_thau; teams.nha_thau_id (cot chu contractor giu
nguyen); workers.ngay_sinh / nhom_huan_luyen / kham_6_thang; loai_chung_chi, chung_chi, kham_suc_khoe (du lieu suc khoe:
nhay cam), hop_dong. Tep scan luu o paths.ho_so (data/ho_so, khong dua vao git), cot tep_scan la duong dan tuong doi.
DA3 muc 5 (migration 0004b_cap_phat_bao_ho): cap_phat_bao_ho.

DA5 (migration 0005_giam_sat): camera_giam_sat, su_kien_vi_pham. Anh, clip luu o paths.giam_sat (data/giam_sat, khong dua
vao git), cot anh / clip la duong dan tuong doi.

DA6 (migration 0006_xu_ly_vi_pham): bien_ban, thong_bao; su_kien_vi_pham them cot cho xac minh va ghi bang tay;
users.telegram_chat_id doi ten thanh zalo_chat_id.

DA7 (migration 0007_ca_lam): nhieu ca. phan_ca, ngay_le, ngay_ngung_viec; lich_su_to, dot_lam_viec (CHI cac dot DA QUA: to va dot hien tai
van o workers); shifts.dang_dung, teams.ca_mac_dinh_id; attendance mot dong / nguoi / ngay. Noi doc cac bang nay: app/services/ca.py.
"""
import re
from datetime import date, datetime, time

from sqlalchemy import (JSON, Boolean, Date, Float, ForeignKey, Integer, LargeBinary, String, Text, Time, UniqueConstraint,
                        event, false, inspect, text, true)
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.db import Base, UTCDateTime, utcnow

# workers.status
DANG_LAM = "dang_lam"
NGHI_VIEC = "nghi_viec"


class User(Base):
    """Tai khoan dang nhap. role: 1 trong 6 vai tro cua app/quyen.py (DA2); gia tri cu "admin" = quan_tri.
    DA2 (0003_phan_quyen): team_id (to cua to truong; quyen to truong chi dua vao cot nay), zalo_chat_id (truoc DA6 ten la
    telegram_chat_id), doi_mat_khau_luc (lan gan nhat TU doi mat khau), phai_doi_mat_khau (mat khau do quan tri dat: tao tai khoan / dat
    lai -> phai doi truoc khi dung tiep)."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    full_name: Mapped[str] = mapped_column(String(100), default="")
    role: Mapped[str] = mapped_column(String(20))  # quan_tri / ban_chi_huy / giam_sat_an_toan / to_truong / nhan_su / bao_ve
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", name="fk_users_team_id"))
    zalo_chat_id: Mapped[str | None] = mapped_column(String(50))
    doi_mat_khau_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)
    phai_doi_mat_khau: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    team: Mapped["Team | None"] = relationship()


class NhaThau(Base):
    """Nha thau (DA3): chinh / phu. Tat dang_hoat_dong thay vi xoa (to doi cu van tro toi)."""
    __tablename__ = "nha_thau"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten: Mapped[str] = mapped_column(String(150))
    ma_so_thue: Mapped[str | None] = mapped_column(String(20))
    loai: Mapped[str] = mapped_column(String(10), default="phu")  # chinh / phu
    nguoi_lien_he: Mapped[str | None] = mapped_column(String(100))
    dien_thoai: Mapped[str | None] = mapped_column(String(20))
    ghi_chu: Mapped[str | None] = mapped_column(Text)
    dang_hoat_dong: Mapped[bool] = mapped_column(Boolean, default=True)


class Team(Base):
    __tablename__ = "teams"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    contractor: Mapped[str | None] = mapped_column(String(100))   # nha thau phu (chu, truoc DA3; giu, dong bo theo nha_thau)
    leader_name: Mapped[str | None] = mapped_column(String(100))  # to truong
    nha_thau_id: Mapped[int | None] = mapped_column(ForeignKey("nha_thau.id", name="fk_teams_nha_thau_id"))  # DA3
    ca_mac_dinh_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id", name="fk_teams_ca_mac_dinh_id"))  # DA7; NULL = ca he thong

    nha_thau: Mapped[NhaThau | None] = relationship()


class Worker(Base):
    __tablename__ = "workers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)  # vd CN001
    full_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(20))
    trade: Mapped[str | None] = mapped_column(String(50))  # nghe
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    status: Mapped[str] = mapped_column(String(20), default=DANG_LAM)
    consent_at: Mapped[datetime | None] = mapped_column(UTCDateTime)  # luc ghi nhan dong y dang ky khuon mat
    consent_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    ngay_vao_lam: Mapped[date | None] = mapped_column(Date)    # rong = ngay tao (gio Viet Nam)
    ngay_nghi_viec: Mapped[date | None] = mapped_column(Date)  # dat khi cho nghi viec, xoa khi di lam lai
    # DA3: nhom huan luyen ATVSLD 1-6 (ND 44/2016), kham 6 thang / lan (nhan su dat; khong tu suy tu tuoi)
    ngay_sinh: Mapped[date | None] = mapped_column(Date)
    nhom_huan_luyen: Mapped[int] = mapped_column(Integer, default=4, server_default=text("4"))
    kham_6_thang: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    team: Mapped[Team | None] = relationship()
    consent_user: Mapped[User | None] = relationship(foreign_keys=[consent_by])  # nguoi ghi nhan dong y
    samples: Mapped[list["FaceSample"]] = relationship(back_populates="worker", cascade="all, delete-orphan")


class FaceSample(Base):
    __tablename__ = "face_samples"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), index=True)
    embedding: Mapped[bytes] = mapped_column(LargeBinary)  # dim x float32 (little-endian); SFace 128 so = 512 byte
    quality: Mapped[float] = mapped_column(Float)
    thumb_path: Mapped[str] = mapped_column(String(255))  # anh mat 112x112, tinh tu paths.face_samples
    source: Mapped[str] = mapped_column(String(10))  # camera / upload
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # DA1 (0002_mau_mat_v2). Mau truoc DA1 deu la SFace: migration dien sface_2021dec / 128.
    model_version: Mapped[str] = mapped_column(String(40), default="sface_2021dec")  # phien_ban cua bo nhan dang
    dim: Mapped[int] = mapped_column(Integer, default=128)                           # so chieu vector
    spoof_score: Mapped[float | None] = mapped_column(Float)  # diem "that" chong gia mao luc dang ky (NULL: mau cu)
    do_net: Mapped[float | None] = mapped_column(Float)       # phuong sai Laplacian anh mat 112x112 xam (NULL: mau cu)

    worker: Mapped[Worker] = relationship(back_populates="samples")


class Gate(Base):
    __tablename__ = "gates"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    camera_source: Mapped[str] = mapped_column(String(500))  # so webcam / URL / file video. URL co mat khau: dat o .env
    zone: Mapped[list] = mapped_column(JSON)  # da giac ti le 0-1
    required_ppe: Mapped[list | None] = mapped_column(JSON)  # None = ppe.required trong settings.yaml
    rotate: Mapped[int] = mapped_column(Integer, default=0)


class PpeCheck(Base):
    """1 luot kiem tra tai cong."""
    __tablename__ = "ppe_checks"
    id: Mapped[int] = mapped_column(primary_key=True)
    gate_id: Mapped[int | None] = mapped_column(ForeignKey("gates.id"))
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL"), index=True)
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    face_status: Mapped[str] = mapped_column(String(20))  # DA_NHAN_RA / KHONG_NHAN_RA / KHONG_THAY_MAT / NGHI_GIA_MAO / GIA_MAO (DA1)
    face_score: Mapped[float | None] = mapped_column(Float)  # diem cua nguoi giong nhat (ke ca khi khong nhan ra)
    result: Mapped[str] = mapped_column(String(20))  # DAT / KHONG_DAT / KHONG_XAC_DINH / NHIEU_NGUOI / KHONG_CO_NGUOI /
                                                     # KHONG_KIEM_TRA (DA1: cong chi khuon mat)
    missing: Mapped[list] = mapped_column(JSON, default=list)
    presence_ratio: Mapped[dict] = mapped_column(JSON, default=dict)
    reason: Mapped[str | None] = mapped_column(String(30))
    duration_ms: Mapped[float | None] = mapped_column(Float)
    direction: Mapped[str | None] = mapped_column(String(5))  # vao / ra / None
    action: Mapped[str] = mapped_column(String(20))  # ghi_vao / ghi_ra / khong_ghi / bo_qua_trung
    action_reason: Mapped[str | None] = mapped_column(String(30))  # vd ngoai_gio_vao, sap_het_ca (DA7), chua_xac_thuc, gia_mao,
                                                                   # khong_du_dieu_kien
    image_path: Mapped[str | None] = mapped_column(String(255))  # tinh tu paths.check_images; rong = khong luu anh
    review_status: Mapped[str | None] = mapped_column(String(20))  # F3/F4: dung / bao_nham
    detail: Mapped[dict] = mapped_column(JSON, default=dict)

    worker: Mapped[Worker | None] = relationship()


class Shift(Base):
    __tablename__ = "shifts"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50))
    start_time: Mapped[time] = mapped_column(Time)  # gio Viet Nam
    end_time: Mapped[time] = mapped_column(Time)
    break_start: Mapped[time] = mapped_column(Time, default=time(11, 30))  # gio bat dau nghi trua
    break_minutes: Mapped[int] = mapped_column(Integer, default=60)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=5)
    early_checkin_minutes: Mapped[int] = mapped_column(Integer, default=60)
    phut_chong_trung: Mapped[int] = mapped_column(Integer, default=10)  # sua o trang Cau hinh ca
    # ngay nghi hang tuan, vd "chu_nhat" / "thu_bay,chu_nhat" / "" (khong nghi); rong (NULL) = attendance.ngay_nghi_tuan
    ngay_nghi_tuan: Mapped[str | None] = mapped_column(String(60))
    is_overnight: Mapped[bool] = mapped_column(Boolean, default=False)  # dat khi luu ca (gio het <= gio vao); tinh toan luon suy tu gio
    is_overtime: Mapped[bool] = mapped_column(Boolean, default=False)   # chua dung
    dang_dung: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())  # DA7: ngung dung thay vi xoa


class Attendance(Base):
    """Bang cong: 1 dong / cong nhan / ngay cong. Tong hop tu cac phien (attendance_segments), tinh lai moi khi phien
    hoac phep cua ngay do thay doi (services/cham_cong.py tinh_lai_ngay). Ngay cong = ngay BAT DAU ca (DA7: ca qua dem)."""
    __tablename__ = "attendance"
    __table_args__ = (UniqueConstraint("worker_id", "work_date", name="uq_attendance_worker_ngay"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), index=True)
    work_date: Mapped[date] = mapped_column(Date, index=True)  # ngay theo gio Viet Nam
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"))
    check_in: Mapped[datetime | None] = mapped_column(UTCDateTime)   # gio vao cua phien dau tien
    check_out: Mapped[datetime | None] = mapped_column(UTCDateTime)  # gio ra cua phien cuoi (neu phien cuoi da dong)
    ppe_check_id: Mapped[int | None] = mapped_column(ForeignKey("ppe_checks.id", ondelete="SET NULL"))  # luot vao dau
    late_minutes: Mapped[int] = mapped_column(Integer, default=0)
    early_leave_minutes: Mapped[int] = mapped_column(Integer, default=0)
    worked_minutes: Mapped[int] = mapped_column(Integer, default=0)
    so_lan_ra_ngoai: Mapped[int] = mapped_column(Integer, default=0)
    phut_ra_ngoai: Mapped[int] = mapped_column(Integer, default=0)
    phut_cong_tac: Mapped[int] = mapped_column(Integer, default=0)  # ra ngoai co phep cong tac (tinh cong)
    phut_lam_dem: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))  # DA7: phan worked_minutes trong khung lam_dem
    da_xac_nhan_khong_phep: Mapped[bool] = mapped_column(Boolean, default=False)  # "Xac nhan khong phep" (Viec can xu ly)
    # gio ca da ap dung cho ngay nay (chep luc tao dong): sua ca sau do khong lam doi so lieu ngay cu
    ca_bat_dau: Mapped[time | None] = mapped_column(Time)
    ca_ket_thuc: Mapped[time | None] = mapped_column(Time)
    ca_nghi_tu: Mapped[time | None] = mapped_column(Time)
    ca_nghi_phut: Mapped[int | None] = mapped_column(Integer)
    ca_an_han: Mapped[int | None] = mapped_column(Integer)
    ca_vao_som: Mapped[int | None] = mapped_column(Integer)
    ca_nghi_tuan: Mapped[str | None] = mapped_column(String(60))  # DA7: nhu shifts.ngay_nghi_tuan; NULL = lay cua ca hien tai
    status: Mapped[str] = mapped_column(String(20), default="binh_thuong")  # binh_thuong / cham_thu_cong (ngoai_ca: cu)
    note: Mapped[str | None] = mapped_column(Text)  # cham thu cong: ly do (lich su day du o nhat_ky_cham_cong)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # lan sua tay gan nhat
    updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    worker: Mapped[Worker] = relationship()
    shift: Mapped[Shift] = relationship()
    segments: Mapped[list["AttendanceSegment"]] = relationship(back_populates="attendance", cascade="all, delete-orphan",
                                                              order_by="AttendanceSegment.vao_at")


class AttendanceSegment(Base):
    """1 phien lam viec: vao -> ra. trang_thai: mo (dang lam) / dong / thieu_gio_ra (luu boi tac vu nen) / huy."""
    __tablename__ = "attendance_segments"
    id: Mapped[int] = mapped_column(primary_key=True)
    attendance_id: Mapped[int] = mapped_column(ForeignKey("attendance.id", ondelete="CASCADE"), index=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), index=True)
    vao_at: Mapped[datetime] = mapped_column(UTCDateTime)
    ra_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    vao_check_id: Mapped[int | None] = mapped_column(ForeignKey("ppe_checks.id", ondelete="SET NULL"))
    ra_check_id: Mapped[int | None] = mapped_column(ForeignKey("ppe_checks.id", ondelete="SET NULL"))
    nguon_vao: Mapped[str] = mapped_column(String(10), default="tu_dong")  # tu_dong / thu_cong
    nguon_ra: Mapped[str | None] = mapped_column(String(10))
    trang_thai: Mapped[str] = mapped_column(String(15), default="mo", index=True)
    ghi_chu: Mapped[str | None] = mapped_column(Text)

    attendance: Mapped[Attendance] = relationship(back_populates="segments")


class Phep(Base):
    """Phep / giai trinh cua 1 ngay cong (Q21): ve_som (tu_gio = gio duoc ve), di_muon (den_gio = gio du kien den),
    ra_ngoai_cong_viec [tu_gio, den_gio], nghi_ca_ngay. DA2 (DE_TAI_DO_AN.md muc 6.4): trang_thai cho_duyet / da_duyet /
    tu_choi / huy; CHI da_duyet co tac dung voi trang thai ngay va cong. Nguoi tao co quyen phep.duyet -> da_duyet ngay."""
    __tablename__ = "phep"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), index=True)
    ngay: Mapped[date] = mapped_column(Date, index=True)
    loai: Mapped[str] = mapped_column(String(25))
    tu_gio: Mapped[time | None] = mapped_column(Time)
    den_gio: Mapped[time | None] = mapped_column(Time)
    tinh_cong: Mapped[bool] = mapped_column(Boolean, default=False)
    ly_do: Mapped[str] = mapped_column(Text)
    trang_thai: Mapped[str] = mapped_column(String(10), default="da_duyet")  # cho_duyet / da_duyet / tu_choi / huy
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    thoi_diem_tao: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    # DA2: nguoi duyet / tu choi (phep tao boi nguoi co quyen duyet: chinh nguoi tao), luc duyet, ly do tu choi
    nguoi_duyet: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_phep_nguoi_duyet"))
    thoi_diem_duyet: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ly_do_tu_choi: Mapped[str | None] = mapped_column(Text)

    worker: Mapped[Worker] = relationship()
    nguoi_tao_user: Mapped[User | None] = relationship(foreign_keys=[nguoi_tao])
    nguoi_duyet_user: Mapped[User | None] = relationship(foreign_keys=[nguoi_duyet])


# --- Nhieu ca (DA7, DE_TAI_DO_AN.md muc 6.5, 7) ---
class PhanCa(Base):
    """Ca cua MOT nguoi trong MOT ngay, uu tien hon ca mac dinh cua to va ca he thong."""
    __tablename__ = "phan_ca"
    __table_args__ = (UniqueConstraint("worker_id", "ngay", name="uq_phan_ca_worker_ngay"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_phan_ca_worker_id"))
    ngay: Mapped[date] = mapped_column(Date, index=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id", name="fk_phan_ca_shift_id"))
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_phan_ca_nguoi_tao"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class NgayLe(Base):
    """Ngay le duoc nghi, ca cong truong."""
    __tablename__ = "ngay_le"
    __table_args__ = (UniqueConstraint("ngay", name="uq_ngay_le_ngay"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ngay: Mapped[date] = mapped_column(Date)
    ten: Mapped[str] = mapped_column(String(100))


class NgayNgungViec(Base):
    """Ngay cong truong ngung viec (mua bao, mat dien...). team_id NULL = ca cong truong."""
    __tablename__ = "ngay_ngung_viec"
    id: Mapped[int] = mapped_column(primary_key=True)
    ngay: Mapped[date] = mapped_column(Date, index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", name="fk_ngay_ngung_viec_team_id"))
    ly_do: Mapped[str] = mapped_column(String(200))
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_ngay_ngung_viec_nguoi_tao"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class LichSuTo(Base):
    """Mot dot DA QUA cua cong nhan o mot to (team_id NULL = khong thuoc to nao), ke ca hai dau. To hien tai: workers.team_id."""
    __tablename__ = "lich_su_to"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_lich_su_to_worker_id"), index=True)
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id", name="fk_lich_su_to_team_id"))
    tu_ngay: Mapped[date] = mapped_column(Date)
    den_ngay: Mapped[date] = mapped_column(Date)
    nguoi_doi: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_lich_su_to_nguoi_doi"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class DotLamViec(Base):
    """Mot dot lam viec DA QUA (nghi viec roi di lam lai), ke ca hai dau. Dot hien tai: workers.ngay_vao_lam, ngay_nghi_viec."""
    __tablename__ = "dot_lam_viec"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_dot_lam_viec_worker_id"), index=True)
    vao_lam: Mapped[date] = mapped_column(Date)
    nghi_viec: Mapped[date] = mapped_column(Date)


class NhatKyChamCong(Base):
    """Nhat ky moi thao tac tay tren bang cong: them_phien / sua_vao / sua_ra / huy_phien / dong_khi_nghi_viec /
    them_phep / huy_phep / xac_nhan_khong_phep / xac_nhan_vang / bo_qua_chua_cham_cong. gia_tri_cu / gia_tri_moi: chu de doc
    (vd "07:00:00"). xac_nhan_vang: cach luu duy nhat cua "xac nhan vang khong phep" (ngay vang thuong khong co dong
    attendance); bo_qua_chua_cham_cong: nhu vay voi loi nhac "co mat nhung chua cham cong"."""
    __tablename__ = "nhat_ky_cham_cong"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE"), index=True)
    ngay: Mapped[date] = mapped_column(Date)
    attendance_id: Mapped[int | None] = mapped_column(ForeignKey("attendance.id", ondelete="SET NULL"), index=True)
    segment_id: Mapped[int | None] = mapped_column(ForeignKey("attendance_segments.id", ondelete="SET NULL"))
    phep_id: Mapped[int | None] = mapped_column(ForeignKey("phep.id", ondelete="SET NULL"))
    hanh_dong: Mapped[str] = mapped_column(String(25))
    gia_tri_cu: Mapped[str | None] = mapped_column(String(200))
    gia_tri_moi: Mapped[str | None] = mapped_column(String(200))
    ly_do: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    thoi_diem: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    user: Mapped[User | None] = relationship()


class NhatKyHeThong(Base):
    """Nhat ky thao tac NGOAI bang cong (DA2, DE_TAI_DO_AN.md muc 7): tai khoan (tao_tai_khoan, doi_vai_tro,
    khoa_tai_khoan, dat_lai_mat_khau...), cau hinh (sua_cau_hinh_cong, sua_ca); DA3, DA6 them ho so, chung chi, suc khoe,
    xac minh vi pham, bien ban. gia_tri_cu / gia_tri_moi: chu de doc, KHONG chua mat khau, vector, du lieu suc khoe."""
    __tablename__ = "nhat_ky_he_thong"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))  # nguoi thao tac
    hanh_dong: Mapped[str] = mapped_column(String(40))
    doi_tuong: Mapped[str] = mapped_column(String(40), index=True)  # ten bang, vd users / gates / shifts
    doi_tuong_id: Mapped[int | None] = mapped_column(Integer)
    gia_tri_cu: Mapped[str | None] = mapped_column(Text)
    gia_tri_moi: Mapped[str | None] = mapped_column(Text)
    thoi_diem: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)

    user: Mapped[User | None] = relationship()


# --- Ho so an toan (DA3, DE_TAI_DO_AN.md muc 6.3; docs/NGHIEP_VU_HO_SO_AN_TOAN.md) ---
class LoaiChungChi(Base):
    """Danh muc chung chi / huan luyen. nhom_ap_dung: danh sach nhom huan luyen BAT BUOC co loai nay ([] = khong bat
    buoc voi nhom nao); thoi_han_thang NULL = khong het han. ten_ngan: ten dung trong cau ly do (man hinh cong), vd
    "Thẻ an toàn nhóm 3"; trong = dung ten."""
    __tablename__ = "loai_chung_chi"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten: Mapped[str] = mapped_column(String(200))
    ten_ngan: Mapped[str | None] = mapped_column(String(60))
    nhom_ap_dung: Mapped[list] = mapped_column(JSON, default=list)
    thoi_han_thang: Mapped[int | None] = mapped_column(Integer)
    mo_ta: Mapped[str | None] = mapped_column(Text)
    dang_dung: Mapped[bool] = mapped_column(Boolean, default=True)


class ChungChi(Base):
    """Chung chi / the an toan cua 1 cong nhan. trang_thai hieu_luc / thu_hoi (thu hoi = coi nhu khong co).
    ngay_het_han mac dinh = ngay_cap + loai.thoi_han_thang (sua duoc); NULL = khong het han."""
    __tablename__ = "chung_chi"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_chung_chi_worker_id"),
                                           index=True)
    loai_id: Mapped[int] = mapped_column(ForeignKey("loai_chung_chi.id", name="fk_chung_chi_loai_id"))
    so_hieu: Mapped[str | None] = mapped_column(String(50))
    noi_cap: Mapped[str | None] = mapped_column(String(150))
    ngay_cap: Mapped[date] = mapped_column(Date)
    ngay_het_han: Mapped[date | None] = mapped_column(Date)
    tep_scan: Mapped[str | None] = mapped_column(String(255))
    trang_thai: Mapped[str] = mapped_column(String(10), default="hieu_luc")
    ghi_chu: Mapped[str | None] = mapped_column(Text)
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_chung_chi_nguoi_tao"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    loai: Mapped[LoaiChungChi] = relationship()


class KhamSucKhoe(Base):
    """1 lan kham suc khoe (DU LIEU SUC KHOE, nhay cam: chi vai tro co quyen suc_khoe.chi_tiet). ket_luan du / khong_du.
    ngay_kham_tiep mac dinh = ngay_kham + 6 thang (workers.kham_6_thang) hoac 12 thang (sua duoc)."""
    __tablename__ = "kham_suc_khoe"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_kham_suc_khoe_worker_id"),
                                           index=True)
    ngay_kham: Mapped[date] = mapped_column(Date)
    noi_kham: Mapped[str | None] = mapped_column(String(150))
    ket_luan: Mapped[str] = mapped_column(String(10))
    ghi_chu: Mapped[str | None] = mapped_column(Text)
    tep_scan: Mapped[str | None] = mapped_column(String(255))
    ngay_kham_tiep: Mapped[date] = mapped_column(Date)
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_kham_suc_khoe_nguoi_tao"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class HopDong(Base):
    """Hop dong lao dong: xac_dinh_thoi_han (co ngay_ket_thuc) / khong_xac_dinh_thoi_han (ngay_ket_thuc NULL).
    Hai hop dong cua cung 1 cong nhan khong duoc chong thoi gian."""
    __tablename__ = "hop_dong"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE", name="fk_hop_dong_worker_id"),
                                           index=True)
    so_hop_dong: Mapped[str | None] = mapped_column(String(50))
    loai: Mapped[str] = mapped_column(String(30))
    ngay_bat_dau: Mapped[date] = mapped_column(Date)
    ngay_ket_thuc: Mapped[date | None] = mapped_column(Date)
    tep_scan: Mapped[str | None] = mapped_column(String(255))
    ghi_chu: Mapped[str | None] = mapped_column(Text)


class CapPhatBaoHo(Base):
    """DA3 (PROMPT_DA3_HO_SO_DIEU_KIEN.md muc 5, migration 0004b): 1 lan cap phat do bao ho ca nhan cho 1 cong nhan.
    mon: mu / ao_phan_quang / giay / gang_tay / day_dai_an_toan / khac. han_thay NULL = khong theo doi han thay.
    Lan cap MOI NHAT cua cung mon thay cho cac lan truoc (Viec can xu ly bao_ho_den_han_thay chi xet lan moi nhat)."""
    __tablename__ = "cap_phat_bao_ho"
    id: Mapped[int] = mapped_column(primary_key=True)
    worker_id: Mapped[int] = mapped_column(ForeignKey("workers.id", ondelete="CASCADE",
                                                      name="fk_cap_phat_bao_ho_worker_id"), index=True)
    mon: Mapped[str] = mapped_column(String(20))
    co: Mapped[str | None] = mapped_column(String(20))
    so_luong: Mapped[int] = mapped_column(Integer, default=1)
    ngay_cap: Mapped[date] = mapped_column(Date)
    han_thay: Mapped[date | None] = mapped_column(Date)
    da_ky_nhan: Mapped[bool] = mapped_column(Boolean, default=False)
    ghi_chu: Mapped[str | None] = mapped_column(Text)
    nguoi_tao: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_cap_phat_bao_ho_nguoi_tao"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class CameraGiamSat(Base):
    """DA5: camera giam sat. Cot cau hinh NULL = theo .env / settings.yaml. GIAM_SAT_SOURCE trong .env luon duoc uu tien hon nguon.
    bat = 0: tat rieng camera nay; cot nay khong tu bat duoc giam sat (viec do o .env / settings.yaml)."""
    __tablename__ = "camera_giam_sat"
    id: Mapped[int] = mapped_column(primary_key=True)
    ten: Mapped[str] = mapped_column(String(50))
    nguon: Mapped[str | None] = mapped_column(String(500))  # so webcam / tep video / URL KHONG mat khau
    xoay: Mapped[int | None] = mapped_column(Integer)       # NULL = 0
    vung: Mapped[list | None] = mapped_column(JSON(none_as_null=True))         # NULL = giam_sat.vung
    do_bat_buoc: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # NULL = ppe.required
    bat: Mapped[bool | None] = mapped_column(Boolean)

    @validates("nguon")
    def _nguon_khong_mat_khau(self, _key, nguon):
        if nguon and "://" in nguon and re.search(r"@|[?&](pwd|pass|password|passwd|token)=", nguon, re.I):
            raise ValueError("URL camera có mật khẩu: đặt GIAM_SAT_SOURCE trong file .env, không lưu vào CSDL")
        return nguon


class BienBan(Base):
    """DA6 buoc 3: bien ban nhac nho cho MOT nguoi, gom nhieu vi pham (su_kien_vi_pham.bien_ban_id). nhap: so, lan_thu, muc_xu_ly va
    thong_tin con NULL; luc chot thi dat mot lan roi giu co dinh. Ban huy giu lai so, khong dung so do cho ban khac."""
    __tablename__ = "bien_ban"
    __table_args__ = (UniqueConstraint("so", name="uq_bien_ban_so"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    so: Mapped[str | None] = mapped_column(String(20))           # BB-2026-0001
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL", name="fk_bien_ban_worker_id"),
                                                  index=True)
    vi_pham_luc: Mapped[datetime] = mapped_column(UTCDateTime)   # de dem lan tai pham trong vi_pham.cua_so_ngay ngay
    lan_thu: Mapped[int | None] = mapped_column(Integer)
    muc_xu_ly: Mapped[str | None] = mapped_column(String(20))    # nhac_nho / bao_to_truong / de_xuat_xu_ly
    noi_dung: Mapped[str | None] = mapped_column(Text)
    y_kien_nguoi_lao_dong: Mapped[str | None] = mapped_column(Text)
    nguoi_chung_kien: Mapped[str | None] = mapped_column(String(200))
    trang_thai: Mapped[str] = mapped_column(String(10), default="nhap", index=True)  # nhap / cho_ky / da_ky / huy
    ly_do_huy: Mapped[str | None] = mapped_column(Text)
    nguoi_lap: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_bien_ban_nguoi_lap"))
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    chot_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ky_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)
    thong_tin: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))  # ma, ten, to, nha thau, cac vi pham luc chot
    anh: Mapped[list] = mapped_column(JSON, default=list)        # anh chep sang paths.bien_ban: [{"vi_pham": id, "tep": ...}]
    pdf: Mapped[str | None] = mapped_column(String(255))
    ban_ky: Mapped[str | None] = mapped_column(String(255))

    worker: Mapped["Worker | None"] = relationship()
    nguoi_lap_user: Mapped[User | None] = relationship()


class SuKienViPham(Base):
    """DA5: 1 su kien vi pham (DE_TAI_DO_AN.md muc 6.7, 7). khoa: sinh luc mo su kien, de ghi lai sau loi CSDL khong tao trung.
    Xoa cong nhan: su kien con, worker_id va nguoi_ai_doan ve NULL.
    DA6: nguoi xac minh (app/services/xu_ly_vi_pham.py). Khi trang_thai khac cho_xac_minh, giam sat khong ghi de worker_id, danh_tinh, diem,
    nguoi_ai_doan va khong xoa dong (app/services/vi_pham.py). loai = ghi_tay: nguoi ghi, khong co camera."""
    __tablename__ = "su_kien_vi_pham"
    __table_args__ = (UniqueConstraint("khoa", name="uq_su_kien_vi_pham_khoa"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    khoa: Mapped[str] = mapped_column(String(32))
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("camera_giam_sat.id", name="fk_su_kien_vi_pham_camera_id"))
    loai: Mapped[str] = mapped_column(String(20))       # thieu_bao_ho / nguoi_la / ghi_tay; chua_cham_cong: loi nhac, KHONG phai vi pham
    loai_ghi_tay: Mapped[str | None] = mapped_column(String(20))  # xu_ly_vi_pham.LOAI_GHI_TAY
    mo_ta: Mapped[str | None] = mapped_column(Text)
    nguoi_ghi: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_su_kien_vi_pham_nguoi_ghi"))
    worker_id: Mapped[int | None] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL",
                                                             name="fk_su_kien_vi_pham_worker_id"), index=True)
    danh_tinh: Mapped[str] = mapped_column(String(15))  # da_xac_dinh / chua_ro
    diem: Mapped[float | None] = mapped_column(Float)
    nguoi_ai_doan: Mapped[int | None] = mapped_column(ForeignKey("workers.id", ondelete="SET NULL",
                                                                 name="fk_su_kien_vi_pham_nguoi_ai_doan"))
    mon_thieu: Mapped[list] = mapped_column(JSON)
    bat_dau_luc: Mapped[datetime] = mapped_column(UTCDateTime, index=True)
    ket_thuc_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)  # NULL = dang mo
    anh: Mapped[str | None] = mapped_column(String(255))
    clip: Mapped[str | None] = mapped_column(String(255))
    trang_thai: Mapped[str] = mapped_column(String(20), default="cho_xac_minh", index=True)  # cho_xac_minh / dung / bao_nham
    nguoi_xac_minh: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_su_kien_vi_pham_nguoi_xac_minh"))
    xac_minh_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)
    ly_do_xac_minh: Mapped[str | None] = mapped_column(Text)  # ly do bao nham; dang cho_xac_minh ma co: ly do quan tri mo lai
    bien_ban_id: Mapped[int | None] = mapped_column(ForeignKey("bien_ban.id", name="fk_su_kien_vi_pham_bien_ban_id"))
    chi_tiet: Mapped[dict] = mapped_column(JSON)
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    camera: Mapped[CameraGiamSat | None] = relationship()
    worker: Mapped["Worker | None"] = relationship(foreign_keys=[worker_id])
    ai_doan: Mapped["Worker | None"] = relationship(foreign_keys=[nguoi_ai_doan])
    nguoi_ghi_user: Mapped[User | None] = relationship(foreign_keys=[nguoi_ghi])
    nguoi_xac_minh_user: Mapped[User | None] = relationship(foreign_keys=[nguoi_xac_minh])
    bien_ban: Mapped[BienBan | None] = relationship()


class ThongBao(Base):
    """DA6 buoc 4 (app/services/thong_bao.py): mot thong bao cho MOT nguoi nhan. kenh web: user_id, chua_doc / da_doc. kenh zalo: chat_id, la
    hang cho gui: cho_gui / da_gui / loi. Ca hai kenh: bo = khong hien, khong gui nua."""
    __tablename__ = "thong_bao"
    id: Mapped[int] = mapped_column(primary_key=True)
    kenh: Mapped[str] = mapped_column(String(5))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", name="fk_thong_bao_user_id"), index=True)
    chat_id: Mapped[str | None] = mapped_column(String(50))
    loai: Mapped[str] = mapped_column(String(30))  # vi_pham / chua_ro (luc bao chua ro ten) / bien_ban
    tieu_de: Mapped[str] = mapped_column(String(200))
    noi_dung: Mapped[str | None] = mapped_column(Text)  # vi pham: NULL, chu lay tu su kien luc doc
    duong_dan: Mapped[str | None] = mapped_column(String(255))
    su_kien_id: Mapped[int | None] = mapped_column(ForeignKey("su_kien_vi_pham.id", ondelete="CASCADE",
                                                              name="fk_thong_bao_su_kien_id"))
    bien_ban_id: Mapped[int | None] = mapped_column(ForeignKey("bien_ban.id", ondelete="CASCADE",
                                                               name="fk_thong_bao_bien_ban_id"))
    trang_thai: Mapped[str] = mapped_column(String(10), index=True)
    so_lan_thu: Mapped[int] = mapped_column(Integer, default=0)
    thu_lai_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)  # zalo: tu luc nay moi gui
    loi_cuoi: Mapped[str | None] = mapped_column(Text)
    tao_luc: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    xong_luc: Mapped[datetime | None] = mapped_column(UTCDateTime)  # da doc, da gui, hoac thoi khong gui nua

    su_kien: Mapped[SuKienViPham | None] = relationship()
    bien_ban: Mapped[BienBan | None] = relationship()


# --- Bang chi co tren MariaDB (DA1, DE_TAI_DO_AN.md muc 7): vector mau de tim bang VECTOR INDEX ---
# sample_id: khoa chinh + khoa ngoai toi face_samples, xoa mau (hoac xoa cong nhan -> xoa mau) thi xoa dong vector.
# model_version: chi tim trong mau cua mo hinh dang dung. vec: SFace 128 chieu them 512 - 128 so 0 (cosine khong doi).
# migrations/versions/0002_mau_mat_v2.py giu ban chep CO DINH cua cau lenh nay (test so SHOW CREATE TABLE hai cach tao).
BANG_VECTOR = "mau_mat_vector"
DIM_VECTOR = 512
TAO_BANG_VECTOR = f"""CREATE TABLE {BANG_VECTOR} (
  sample_id INT NOT NULL,
  worker_id INT NOT NULL,
  model_version VARCHAR(40) NOT NULL,
  vec VECTOR({DIM_VECTOR}) NOT NULL,
  PRIMARY KEY (sample_id),
  KEY ix_{BANG_VECTOR}_worker_id (worker_id),
  CONSTRAINT fk_{BANG_VECTOR}_sample FOREIGN KEY (sample_id) REFERENCES face_samples (id) ON DELETE CASCADE,
  VECTOR INDEX (vec) DISTANCE=cosine
)"""


def la_mariadb(connection) -> bool:
    """Ket noi toi MariaDB (PyMySQL bao dialect "mysql" ca khi noi MariaDB: xem is_mariadb)."""
    return bool(getattr(connection.dialect, "is_mariadb", False))


@event.listens_for(Base.metadata, "after_create")
def _tao_bang_vector(target, connection, **kw):
    """create_all (test, scripts\\seed_demo.py tren CSDL trong): tao them bang vector tren MariaDB."""
    if la_mariadb(connection) and not inspect(connection).has_table(BANG_VECTOR):
        connection.exec_driver_sql(TAO_BANG_VECTOR)


@event.listens_for(Base.metadata, "before_drop")
def _xoa_bang_vector(target, connection, **kw):
    """drop_all: xoa bang vector truoc (khoa ngoai toi face_samples)."""
    if la_mariadb(connection):
        connection.exec_driver_sql(f"DROP TABLE IF EXISTS {BANG_VECTOR}")
