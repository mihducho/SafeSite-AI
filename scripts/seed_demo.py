"""Tao du lieu ban dau cho ung dung web (DE_TAI.md muc 12, F2). Chay nhieu lan khong sao (khong tao trung).

  1. Tai khoan quan tri: ADMIN_USERNAME / ADMIN_PASSWORD trong .env (mat khau doi trong .env thi chay lai de cap nhat).
  2. 1 cong: nguon hinh + vung kiem tra. Vung lay tu configs/gates.yaml (--zone ten_cong, vd cong_dt) hoac ca khung hinh.
  3. Ca mac dinh (attendance.default_shift trong settings.yaml): 07:00-17:00, nghi trua 11:30 (60 phut), an han 5,
     vao som 60 phut, chong quet trung 10 phut. --ca 08:00-16:00: doi gio bat dau/ket thuc ca (vd cho hop gio thi).
  4. 2 to doi mau (chi tao khi chua co to doi nao).
  --tai-khoan-demo (DA2): 6 tai khoan demo, moi vai tro 1 (to truong gan to doi mau dau tien), KHONG bat doi mat khau.
     CHI CSDL co chu "test" hoac "demo" trong ten (giong --reset). Mat khau: DEMO_PASSWORD trong .env; bo trong thi
     sinh ngau nhien va in ra man hinh MOT lan (khong ghi vao tep nao). Chay lai: tai khoan da co giu nguyen mat khau,
     tru khi DEMO_PASSWORD dat (cap nhat theo .env).
  --vi-pham-demo (DA6): vi pham, bien ban, thong bao mau trong 7 ngay gan nhat (scripts/vi_pham_demo.py), kem 6 tai khoan demo. CHI CSDL demo /
     test. Anh, clip la hinh ve, ghi vao data/demo. Chay lai khong tao trung; muon ngay moi lai thi them --reset.
  --csdl-demo: dung CSDL test_baocao_demo (cung may chu, cung tai khoan voi DATABASE_URL) va thu muc data/demo, nhu may chu demo
     docs/bao_cao/cong_cu/demo_server.py. --reset luc nay chi xoa CSDL va thu muc demo.
  5. (tuy chon) --faces <thu_muc>: nhap mau khuon mat tu <thu_muc>/<ma_cong_nhan>/*.jpg cho cong nhan DA CO trong CSDL
     (dung lai src/face/enroll.py). Cong nhan chua ghi nhan dong y thi bo qua, tru khi them --dong-y (xac nhan da co
     giay dong y cua cac cong nhan do; ghi consent_at, consent_by = admin).

  --reset: XOA SACH CSDL (moi bang, ca alembic_version), data/anh_luot/, data/anh_mau_mat/ roi tao lai bang bang
     `alembic upgrade head` va du lieu ban dau (hoi xac nhan; them --yes de khong hoi). CHI CHAY voi CSDL co chu
     "test" hoac "demo" trong ten (SQLite tep: ten tep); CSDL khac, vd CSDL that `safegate`, bi chan han, khong xoa
     gi (DE_TAI_DO_AN.md muc 13, sau DA0). CSDL co du lieu can giu: sao luu truoc (scripts/sao_luu_csdl.py).
  Khong --reset: CSDL trong thi tao bang bang `alembic upgrade head`; CSDL da co bang thi phai o phien ban head
     (khong thi dung lai, bao can chay alembic upgrade head), KHONG tu nang cap.

Chay:
  .venv\\Scripts\\python.exe scripts\\seed_demo.py
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --source 0                       (doi nguon hinh cua cong)
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --source http://192.168.1.10:4747/video --zone cong_dt
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --source data\\raw\\cong_gia_v1\\du_do_01.mp4 --zone cong_gia_v1
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --faces data\\anh_dang_ky --dong-y
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --tai-khoan-demo         (DATABASE_URL tro toi CSDL demo / test)
  .venv\\Scripts\\python.exe scripts\\seed_demo.py --csdl-demo --vi-pham-demo
URL camera co mat khau: KHONG luu vao CSDL, dat GATE_SOURCE trong .env.
"""
import argparse
import secrets
import shutil
import sys
from datetime import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, select
from sqlalchemy.engine import make_url

from app.auth import hash_password, verify_password
from app.config import AppConfig, load_app_config, mask_source
from app.db import Base, Database, utcnow
from app.main import enroll_models
from app.models import Gate, Shift, Team, User, Worker
from app.quyen import BAN_CHI_HUY, BAO_VE, GIAM_SAT_AN_TOAN, NHAN_SU, QUAN_TRI, TO_TRUONG
from app.phien_ban_csdl import PhienBanCsdlError, head, kiem_tra_phien_ban, nang_cap, xoa_bang_phien_ban
from app.services.dang_ky_mat import UPLOAD, DangKyMat, DangKyMatError
from app.services.nhan_dien import NhanDien
from scripts import vi_pham_demo
from src.config import project_path
from src.face.enroll import best_samples, enroll_folder
from src.zone.zone import choose_rotate, load_gate

FULL_FRAME = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
DEMO_TEAMS = [
    {"name": "Tổ cốp pha", "contractor": "Nhà thầu phụ A", "leader_name": "Tổ trưởng cốp pha"},
    {"name": "Tổ cốt thép", "contractor": "Nhà thầu phụ B", "leader_name": "Tổ trưởng cốt thép"},
]
# CSDL va thu muc demo: docs/bao_cao/cong_cu/demo_server.py va --csdl-demo, --vi-pham-demo dung chung
CSDL_DEMO = "test_baocao_demo"
THU_MUC_DEMO = project_path("data/demo")  # trong .gitignore
THU_MUC_CON = {"check_images": "anh_luot", "face_samples": "anh_mau_mat", "ho_so": "ho_so", "giam_sat": "giam_sat", "bien_ban": "bien_ban"}
CONG_DEMO = {"source": "data/raw/cong_gia_v1/trong_01.mp4", "zone_name": "cong_gia_v1"}


def parse_hhmm(s: str) -> time:
    h, m = str(s).strip().split(":")
    return time(int(h), int(m))


def parse_shift_hours(s: str) -> tuple[time, time]:
    """ "07:00-17:00" -> (07:00, 17:00)."""
    try:
        start, end = (parse_hhmm(x) for x in s.split("-"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"--ca can dang HH:MM-HH:MM, vd 07:00-17:00 (nhan duoc {s!r})")
    if end <= start:
        raise argparse.ArgumentTypeError("--ca: gio ket thuc phai sau gio bat dau (ca qua dem chua ho tro)")
    return start, end


def url_csdl_demo(url: str) -> str:
    """CSDL demo tren cung may chu, cung tai khoan voi DATABASE_URL (SQLite: tep .db cung thu muc)."""
    u = make_url(url)
    ten = Path(u.database).with_name(f"{CSDL_DEMO}.db").as_posix() if u.get_backend_name() == "sqlite" else CSDL_DEMO
    return u.set(database=ten).render_as_string(hide_password=False)


def cau_hinh_demo(cfg: AppConfig) -> AppConfig:
    """Cau hinh doc tu .env that -> cau hinh chay demo (sua ngay tren cfg): moi tep ghi vao THU_MUC_DEMO, khong gui Zalo, khong bat giam sat,
    khong dung camera dat trong .env. Khoa cookie phai khac .env: trinh duyet dung chung cookie cho moi cong cua mot may, cung khoa thi dang nhap
    o may chu demo la dang nhap luon ung dung that, voi tai khoan co cung id."""
    cfg.settings["paths"].update({khoa: THU_MUC_DEMO / ten for khoa, ten in THU_MUC_CON.items()})
    cfg.settings["gate"].update(CONG_DEMO)
    cfg.secret_key = f"demo-{cfg.secret_key}"
    cfg.gate_source = cfg.giam_sat_source = None
    cfg.giam_sat_enabled = False
    cfg.zalo_enabled, cfg.zalo_bot_token, cfg.zalo_chat_id = False, None, ()
    return cfg


CHU_CHO_PHEP_RESET = ("test", "demo")  # --reset chi chay voi CSDL co mot trong cac chu nay trong ten


class ResetBiChanError(RuntimeError):
    """--reset tren CSDL khong phai CSDL demo / test (vd CSDL that safegate)."""


def ten_csdl(url) -> str | None:
    """Ten CSDL de xet --reset. MariaDB / MySQL / PostgreSQL: ten database; SQLite tep: ten tep (khong gom thu muc);
    SQLite trong bo nho: None."""
    url = make_url(url)
    if url.get_backend_name() == "sqlite":
        return Path(url.database).name if url.database not in (None, "", ":memory:") else None
    return url.database or ""


def kiem_tra_cho_phep_reset(url) -> None:
    """Ten CSDL khong co chu "test" hoac "demo" (khong phan biet hoa thuong) -> ResetBiChanError.
    CSDL SQLite trong bo nho (test) luon cho: tat la mat, khong co du lieu that."""
    ten = ten_csdl(url)
    if ten is None:
        return
    if not any(chu in ten.lower() for chu in CHU_CHO_PHEP_RESET):
        raise ResetBiChanError(
            f"--reset bi chan: CSDL '{ten}' khong co chu 'test' hoac 'demo' trong ten, khong xoa gi. --reset xoa sach "
            "moi bang va anh mau mat nen chi dung cho CSDL demo / test (DE_TAI_DO_AN.md muc 13). Muon demo tren CSDL "
            "sach: tao CSDL rieng co chu test hoac demo trong ten roi tro DATABASE_URL toi do.")


def reset_all(db, settings, ask: bool, thu_muc=("check_images", "face_samples")) -> None:
    """Xoa moi bang cua ung dung (ca bang alembic_version) va anh luot, anh mau mat (du lieu sinh trac hoc), roi tao
    lai bang bang `alembic upgrade head`. CSDL khong phai demo / test -> ResetBiChanError, truoc khi hoi va xoa.
    thu_muc: khoa trong settings["paths"]; chi xoa them ho_so, giam_sat, bien_ban khi chung la thu muc demo."""
    kiem_tra_cho_phep_reset(db.engine.url)
    dirs = [settings["paths"][khoa] for khoa in thu_muc]
    print(f"SE XOA SACH: moi bang trong CSDL {db.kind} + thu muc {', '.join(str(d) for d in dirs)}")
    if ask:
        print("Nho sao luu truoc neu CSDL co du lieu can giu:  .venv\\Scripts\\python.exe scripts\\sao_luu_csdl.py")
        if input("Go 'xoa' de xac nhan: ").strip().lower() != "xoa":
            sys.exit("Da huy, khong xoa gi.")
    Base.metadata.drop_all(db.engine)
    xoa_bang_phien_ban(db)
    for d in dirs:
        shutil.rmtree(d, ignore_errors=True)
    nang_cap(db, "head")
    print(f"Da xoa sach, tao lai bang trong bang alembic upgrade head (phien ban CSDL {head()})")


def chuan_bi_csdl(db) -> None:
    """CSDL trong (chua co bang nao): tao bang bang `alembic upgrade head`. CSDL da co: phai o dung phien ban head,
    khac thi dung lai va bao cach sua (khong tu nang cap CSDL dang co du lieu)."""
    if db.trong_bo_nho:
        db.create_all()
        return
    from sqlalchemy import inspect
    if not inspect(db.engine).get_table_names():
        nang_cap(db, "head")
        print(f"CSDL trong: da tao bang bang alembic upgrade head (phien ban {head()})")
        return
    try:
        kiem_tra_phien_ban(db)
    except PhienBanCsdlError as e:
        sys.exit(f"Loi: {e}")


def seed_admin(db, cfg) -> User:
    if not cfg.admin_password:
        sys.exit("Loi: chua dat ADMIN_PASSWORD trong .env (xem .env.example)")
    user = db.scalar(select(User).where(User.username == cfg.admin_username))
    if user is None:
        user = User(username=cfg.admin_username, password_hash=hash_password(cfg.admin_password),
                    full_name="Quản trị viên", role=QUAN_TRI, is_active=True, doi_mat_khau_luc=utcnow())
        db.add(user)
        print(f"Tao tai khoan quan tri: {cfg.admin_username}")
    elif not verify_password(cfg.admin_password, user.password_hash):
        user.password_hash, user.doi_mat_khau_luc, user.phai_doi_mat_khau = hash_password(cfg.admin_password), utcnow(), False
        print(f"Cap nhat mat khau tai khoan {cfg.admin_username} theo .env")
    else:
        print(f"Tai khoan quan tri {cfg.admin_username}: da co")
    db.commit()
    return user


def seed_gate(db, settings, args) -> Gate:
    gate = db.scalar(select(Gate).order_by(Gate.id).limit(1))
    changing = gate is None or any(v is not None for v in (args.source, args.zone, args.rotate))
    if not changing:
        print(f"Cong '{gate.name}': da co (nguon {mask_source(gate.camera_source)}), giu nguyen")
        return gate
    source = args.source if args.source is not None else (gate.camera_source if gate else str(settings["gate"]["source"]))
    if "@" in source and "://" in source:
        sys.exit("Loi: URL camera co mat khau -> dat GATE_SOURCE trong .env, khong luu vao CSDL")
    zone_name = args.zone if args.zone is not None else (None if gate else settings["gate"]["zone_name"])
    if zone_name:
        try:
            entry = load_gate(settings["paths"]["gates_file"], zone_name)
            rotate = choose_rotate(args.rotate, entry, 0)
        except (KeyError, ValueError) as e:
            sys.exit(f"Loi: {e}")
        zone = entry["zone"]
    elif gate is not None and args.zone is None:
        zone, rotate = gate.zone, args.rotate if args.rotate is not None else gate.rotate
    else:
        zone, rotate = FULL_FRAME, args.rotate if args.rotate is not None else settings["camera"]["rotate"]
    if gate is None:
        gate = Gate(name="Cổng chính", camera_source=source, zone=zone, rotate=rotate, required_ppe=None)
        db.add(gate)
        print("Tao cong 'Cổng chính'")
    else:
        gate.camera_source, gate.zone, gate.rotate = source, zone, rotate
        print(f"Cap nhat cong '{gate.name}'")
    db.commit()
    print(f"   nguon hinh: {mask_source(source)} | vung: {zone_name or ('ca khung hinh' if zone == FULL_FRAME else 'giu nguyen')}"
          f" | xoay {rotate} do")
    return gate


def seed_shift(db, settings, hours: tuple[time, time] | None = None) -> Shift:
    shift = db.scalar(select(Shift).order_by(Shift.id).limit(1))
    if shift is None:
        d = settings["attendance"]["default_shift"]
        shift = Shift(name=d["name"], start_time=parse_hhmm(d["start"]), end_time=parse_hhmm(d["end"]),
                      break_start=parse_hhmm(d["break_start"]), break_minutes=d["break_minutes"],
                      grace_minutes=d["grace_minutes"], early_checkin_minutes=d["early_checkin_minutes"],
                      phut_chong_trung=d["phut_chong_trung"], is_overnight=False, is_overtime=False)
        db.add(shift)
        action = "Tao"
    else:
        action = "Ca da co:"
    if hours is not None:
        shift.start_time, shift.end_time = hours
        action = "Doi gio" if action != "Tao" else action
    db.commit()
    print(f"{action} ca '{shift.name}' {shift.start_time:%H:%M}-{shift.end_time:%H:%M}, nghi trua {shift.break_start:%H:%M} "
          f"({shift.break_minutes} phut), an han {shift.grace_minutes}, vao som {shift.early_checkin_minutes} phut, "
          f"chong quet trung {shift.phut_chong_trung} phut")
    return shift


def seed_teams(db) -> None:
    if db.scalar(select(func.count(Team.id))):
        print("To doi: da co, giu nguyen")
        return
    for t in DEMO_TEAMS:
        db.add(Team(**t))
    db.commit()
    print(f"Tao {len(DEMO_TEAMS)} to doi mau: {', '.join(t['name'] for t in DEMO_TEAMS)}")


DEMO_ACCOUNTS = [  # (ten dang nhap, ho ten, vai tro)
    ("quantri", "Quản trị demo", QUAN_TRI),
    ("chihuy", "Chỉ huy demo", BAN_CHI_HUY),
    ("giamsat", "Giám sát demo", GIAM_SAT_AN_TOAN),
    ("totruong", "Tổ trưởng cốp pha", TO_TRUONG),
    ("nhansu", "Nhân sự demo", NHAN_SU),
    ("baove", "Bảo vệ demo", BAO_VE),
]


def seed_tai_khoan_demo(db, cfg) -> list[str]:
    """6 tai khoan demo (DA2). Chi CSDL demo / test (ResetBiChanError). Tra ve ten cac tai khoan vua tao."""
    kiem_tra_cho_phep_reset(db.get_bind().url)
    team = db.scalar(select(Team).where(Team.name == DEMO_TEAMS[0]["name"])) or db.scalar(select(Team).order_by(Team.id))
    if team is None:
        sys.exit("Loi: chua co to doi nao de gan cho tai khoan to truong demo")
    mk, ngau_nhien = cfg.demo_password, cfg.demo_password is None
    if ngau_nhien:
        mk = secrets.token_urlsafe(9)
    tao = []
    for username, ho_ten, vt in DEMO_ACCOUNTS:
        u = db.scalar(select(User).where(User.username == username))
        if u is None:
            db.add(User(username=username, password_hash=hash_password(mk), full_name=ho_ten, role=vt, is_active=True,
                        team_id=team.id if vt == TO_TRUONG else None, doi_mat_khau_luc=utcnow()))
            tao.append(username)
        elif not ngau_nhien and not verify_password(mk, u.password_hash):
            u.password_hash, u.phai_doi_mat_khau = hash_password(mk), False
            print(f"Cap nhat mat khau tai khoan demo {username} theo DEMO_PASSWORD")
    db.commit()
    print(f"Tai khoan demo ({', '.join(u for u, _, _ in DEMO_ACCOUNTS)}); to truong gan to: {team.name}")
    if tao:
        print(f"Tao moi: {', '.join(tao)}")
        if ngau_nhien:  # chi in ra man hinh, 1 lan, khong ghi tep / log
            print(f"Mat khau chung (sinh ngau nhien, CHI hien lan nay, ghi lai ngay): {mk}")
        else:
            print("Mat khau: DEMO_PASSWORD trong .env")
    return tao


def seed_vi_pham_demo(db, cfg) -> None:
    """Vi pham, bien ban, thong bao mau (DA6). Chi CSDL demo / test (ResetBiChanError). Chay sau seed_teams, seed_tai_khoan_demo."""
    kiem_tra_cho_phep_reset(db.get_bind().url)
    try:
        moi = vi_pham_demo.tao(db, cfg, utcnow())
    except vi_pham_demo.DoDangError as e:
        sys.exit(f"Loi: {e}")
    print(f"{'Tao' if moi else 'Da co, giu nguyen'}: {vi_pham_demo.tom_tat(db)}")


def import_faces(db, settings, admin: User, folder: Path, consent: bool) -> None:
    if not folder.is_dir():
        sys.exit(f"Loi: khong thay thu muc anh {folder}")
    nhan_dien = NhanDien(settings["face"])
    dang_ky = DangKyMat(settings, settings["paths"]["face_samples"], nhan_dien, lambda: enroll_models(settings["face"]))
    fd, emb = enroll_models(settings["face"])
    samples, notes = enroll_folder(folder, fd, emb, settings["face"])
    for line in notes:
        print(f"   {line}")
    for code, lst in samples.items():
        worker = db.scalar(select(Worker).where(Worker.code == code))
        if worker is None:
            print(f"   {code}: khong co cong nhan ma nay trong CSDL, bo qua (tao cong nhan truoc)")
            continue
        if worker.consent_at is None:
            if not consent:
                print(f"   {code}: chua ghi nhan dong y, bo qua (ghi nhan qua API, hoac chay lai voi --dong-y)")
                continue
            dang_ky.ghi_nhan_dong_y(db, worker, admin)
        added = 0
        for s in best_samples(lst, settings["face"]["max_samples"]):
            try:
                dang_ky.luu_mau(db, worker, s, UPLOAD)
                added += 1
            except DangKyMatError as e:
                print(f"   {code}: {e}")
                break
        print(f"   {code} ({worker.full_name}): them {added} mau, tong {dang_ky.so_mau(db, worker)}")


def main():
    cfg = load_app_config()
    settings = cfg.settings
    parser = argparse.ArgumentParser(description="Tao tai khoan quan tri, cong, ca, to doi mau; nhap mau khuon mat.")
    parser.add_argument("--source", default=None, help="Nguon hinh cua cong: so webcam, URL, file video.")
    parser.add_argument("--zone", default=None, help="Ten vung trong configs/gates.yaml; 'ca_khung' = ca khung hinh.")
    parser.add_argument("--rotate", type=int, choices=[0, 90, 180, 270], default=None)
    parser.add_argument("--faces", type=Path, default=None, help="Thu muc anh <ma_cong_nhan>/*.jpg.")
    parser.add_argument("--dong-y", action="store_true",
                        help="Xac nhan da co giay dong y cua cac cong nhan trong --faces (ghi nhan dong y khi nhap).")
    parser.add_argument("--ca", type=parse_shift_hours, default=None, metavar="HH:MM-HH:MM",
                        help="Doi gio bat dau-ket thuc cua ca mac dinh, vd 07:00-17:00.")
    parser.add_argument("--reset", action="store_true",
                        help="XOA SACH CSDL, anh luot, anh mau mat roi tao lai du lieu ban dau.")
    parser.add_argument("--yes", action="store_true", help="Khong hoi xac nhan khi --reset.")
    parser.add_argument("--tai-khoan-demo", action="store_true",
                        help="Tao 6 tai khoan demo (moi vai tro 1); chi CSDL co chu test / demo trong ten.")
    parser.add_argument("--vi-pham-demo", action="store_true",
                        help="Tao vi pham, bien ban, thong bao mau va 6 tai khoan demo; chi CSDL co chu test / demo trong ten.")
    parser.add_argument("--csdl-demo", action="store_true",
                        help=f"Dung CSDL {CSDL_DEMO} va thu muc data/demo nhu demo_server.py, khong dung CSDL va thu muc trong .env.")
    args = parser.parse_args()
    if args.zone == "ca_khung":
        args.zone = ""
    thu_muc_demo = args.csdl_demo or args.vi_pham_demo
    if args.csdl_demo:
        cfg.database_url = url_csdl_demo(cfg.database_url)
    if thu_muc_demo:
        cau_hinh_demo(cfg)

    db = Database(cfg.database_url)
    print(f"CSDL: {db.kind}")
    if args.reset:
        try:
            reset_all(db, settings, not args.yes, THU_MUC_CON if thu_muc_demo else ("check_images", "face_samples"))
        except ResetBiChanError as e:
            sys.exit(f"Loi: {e}")
    if args.tai_khoan_demo or args.vi_pham_demo:  # kiem tra TRUOC khi ghi gi vao CSDL
        try:
            kiem_tra_cho_phep_reset(db.engine.url)
        except ResetBiChanError:
            if args.vi_pham_demo:
                sys.exit("Loi: --vi-pham-demo chi chay voi CSDL co chu 'test' hoac 'demo' trong ten, de vi pham mau khong lan voi du lieu that. "
                         f"Khong tao gi. Them --csdl-demo de dung CSDL {CSDL_DEMO}.")
            sys.exit("Loi: --tai-khoan-demo chi chay voi CSDL co chu 'test' hoac 'demo' trong ten (tai khoan demo dung "
                     "mat khau chung, khong dua vao CSDL that). Khong tao gi.")
    chuan_bi_csdl(db)
    with db.session() as s:
        admin = seed_admin(s, cfg)
        seed_gate(s, settings, args)
        seed_shift(s, settings, args.ca)
        seed_teams(s)
        if args.tai_khoan_demo or args.vi_pham_demo:
            seed_tai_khoan_demo(s, cfg)
        if args.vi_pham_demo:
            seed_vi_pham_demo(s, cfg)
        if args.faces is not None:
            print(f"Nhap mau khuon mat tu {args.faces}:")
            import_faces(s, settings, admin, args.faces, args.dong_y)
    print("Xong. Chay ung dung:  .venv\\Scripts\\python.exe "
          + ("docs\\bao_cao\\cong_cu\\demo_server.py" if args.csdl_demo else "-m uvicorn app.main:app --port 8000"))


if __name__ == "__main__":
    main()
