"""Sinh docs/bao_cao/02_CSDL.md tu CSDL that (CHI DOC: SHOW CREATE TABLE, information_schema). Khong in, khong ghi mat khau, khong doc du lieu."""
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\02_Projects_Code\DoAnTotNghiep\SafeSite-AI")
sys.path.insert(0, str(ROOT))
from sqlalchemy import create_engine, text  # noqa: E402

from app.config import load_app_config  # noqa: E402

Y = {
    "users": ("Tài khoản đăng nhập web. Hiện chỉ có vai trò `admin`.", {
        "id": "Khoá chính.", "username": "Tên đăng nhập.",
        "password_hash": "Mật khẩu đã băm, dạng `pbkdf2_sha256$<số vòng>$<muối base64>$<kết quả base64>` (`app/auth.py`, 600 000 vòng).",
        "full_name": "Họ tên hiển thị.", "role": "Vai trò. Mặc định `admin`; chưa có vai trò khác.", "is_active": "Tài khoản còn hoạt động."}),
    "teams": ("Tổ đội.", {"id": "Khoá chính.", "name": "Tên tổ.", "contractor": "Nhà thầu phụ.", "leader_name": "Tên tổ trưởng."}),
    "workers": ("Công nhân.", {
        "id": "Khoá chính.", "code": "Mã công nhân, ví dụ CN001.", "full_name": "Họ tên.", "phone": "Điện thoại.", "trade": "Nghề.",
        "team_id": "Tổ đội.", "status": "`dang_lam` hoặc `nghi_viec`.", "consent_at": "Lúc ghi nhận đồng ý đăng ký khuôn mặt (UTC). NULL = chưa đồng ý.",
        "consent_by": "Người ghi nhận đồng ý.", "created_at": "Lúc tạo (UTC).", "ngay_vao_lam": "Ngày vào làm. NULL = ngày tạo theo giờ Việt Nam.",
        "ngay_nghi_viec": "Đặt khi cho nghỉ việc, xoá khi đi làm lại."}),
    "face_samples": ("Mẫu khuôn mặt. Bảng duy nhất chứa vector khuôn mặt.", {
        "id": "Khoá chính.", "worker_id": "Công nhân. Xoá công nhân thì xoá mẫu.",
        "embedding": "Vector SFace: 128 số float32 little-endian = 512 byte (`vector_to_embedding` trong `app/services/nhan_dien.py`).",
        "quality": "Điểm chất lượng = score YuNet × min(1, rộng mặt / `quality_full_width_px`).",
        "thumb_path": "Đường dẫn ảnh mặt 112×112, tính từ `paths.face_samples`, ví dụ `1/5c881026ab7f.jpg`.",
        "source": "`camera` hoặc `upload`.", "created_at": "Lúc tạo (UTC)."}),
    "gates": ("Cổng kiểm tra. Ứng dụng dùng cổng có id nhỏ nhất.", {
        "id": "Khoá chính.", "name": "Tên cổng.", "camera_source": "Nguồn hình: số webcam, URL, file video. URL có mật khẩu không được lưu ở đây mà đặt `GATE_SOURCE` trong `.env`.",
        "zone": "Đa giác vùng kiểm tra, toạ độ tỷ lệ 0–1 (JSON).", "required_ppe": "Đồ bảo hộ bắt buộc (JSON). NULL = `ppe.required` trong `settings.yaml`.",
        "rotate": "Góc xoay hình: 0, 90, 180, 270."}),
    "ppe_checks": ("Một lượt kiểm tra tại cổng. Không chứa vector khuôn mặt.", {
        "id": "Khoá chính.", "gate_id": "Cổng.", "worker_id": "Công nhân nhận ra. NULL = không nhận ra hoặc không thấy mặt.",
        "checked_at": "Thời điểm lượt (UTC) = lúc bắt đầu lượt, khi mặt ổn định đủ `trigger_frames` khung.",
        "face_status": "`DA_NHAN_RA`, `KHONG_NHAN_RA`, `KHONG_THAY_MAT`.", "face_score": "Điểm của người giống nhất, kể cả khi không nhận ra.",
        "result": "`DAT`, `KHONG_DAT`, `KHONG_XAC_DINH`, `NHIEU_NGUOI`, `KHONG_CO_NGUOI` (sau luật `nhieu_mat`).",
        "missing": "Danh sách món thiếu, ví dụ `[\"thieu_mu\"]` (JSON).", "presence_ratio": "Tỷ lệ khung hợp lệ thấy từng món (JSON).",
        "reason": "Lý do kèm kết quả: `nhieu_mat`, `it_khung_hop_le`, `khong_chac`.", "duration_ms": "Thời gian của lượt (ms).",
        "direction": "`vao`, `ra`, hoặc NULL.", "action": "`ghi_vao`, `ghi_ra`, `khong_ghi`, `bo_qua_trung`.",
        "action_reason": "Lý do không ghi: `ngoai_gio_vao`, `chua_du_dieu_kien`.", "image_path": "Đường dẫn ảnh minh chứng, tính từ `paths.check_images`.",
        "review_status": "Cán bộ đánh giá: `dung`, `bao_nham`.", "detail": "Số liệu xem lại (JSON): số khung, tỷ lệ nhiều mặt, người giống nhất, điểm người thứ hai, `rong_mat_px`, `ms_tb`, `tu_luc_thay_mat_ms`. Không có vector."}),
    "shifts": ("Ca làm. Hiện dùng một ca (`ca_mac_dinh`: dòng id nhỏ nhất). Giờ theo giờ Việt Nam.", {
        "id": "Khoá chính.", "name": "Tên ca.", "start_time": "Giờ bắt đầu.", "end_time": "Giờ kết thúc.", "break_start": "Giờ bắt đầu nghỉ giữa ca.",
        "break_minutes": "Số phút nghỉ.", "grace_minutes": "Ân hạn đi muộn (phút).", "early_checkin_minutes": "Cho vào sớm (phút).",
        "phut_chong_trung": "Hai lần ghi công cách nhau ít hơn số phút này thì lần sau bị bỏ qua.",
        "is_overnight": "Chưa dùng.", "is_overtime": "Chưa dùng.", "ngay_nghi_tuan": "Ngày nghỉ hằng tuần, ví dụ `chu_nhat`. NULL = `attendance.ngay_nghi_tuan` trong `settings.yaml`."}),
    "attendance": ("Bảng công: 1 dòng cho 1 công nhân / ngày / ca. Là bảng tổng hợp, tính lại từ các phiên và phép mỗi khi chúng đổi (`tinh_lai_ngay`).", {
        "id": "Khoá chính.", "worker_id": "Công nhân.", "work_date": "Ngày công theo giờ Việt Nam.", "shift_id": "Ca.",
        "check_in": "Giờ vào của phiên đầu (UTC).", "check_out": "Giờ ra của phiên cuối nếu phiên cuối đã đóng (UTC).",
        "ppe_check_id": "Lượt vào đầu tiên.", "late_minutes": "Số phút đi muộn.", "early_leave_minutes": "Số phút về sớm.", "worked_minutes": "Số phút làm.",
        "status": "`binh_thuong` hoặc `cham_thu_cong`.", "note": "Lý do chấm tay gần nhất. Lịch sử đầy đủ ở `nhat_ky_cham_cong`.",
        "updated_by": "Người sửa tay gần nhất.", "updated_at": "Lúc sửa tay gần nhất (UTC).", "so_lan_ra_ngoai": "Số lần ra ngoài có phút ra ngoài > 0.",
        "phut_ra_ngoai": "Số phút ra ngoài.", "phut_cong_tac": "Số phút ra ngoài có phép công việc và có tính công.",
        "da_xac_nhan_khong_phep": "Đã bấm \"Xác nhận không phép\" ở Việc cần xử lý.", "ca_bat_dau": "Giờ bắt đầu ca đã chép cho ngày này.",
        "ca_ket_thuc": "Giờ kết thúc ca đã chép.", "ca_nghi_tu": "Giờ nghỉ đã chép.", "ca_nghi_phut": "Số phút nghỉ đã chép.", "ca_an_han": "Ân hạn đã chép.", "ca_vao_som": "Cho vào sớm đã chép."}),
    "attendance_segments": ("Một phiên làm việc: vào → ra.", {
        "id": "Khoá chính.", "attendance_id": "Dòng công của ngày.", "worker_id": "Công nhân.", "vao_at": "Giờ vào (UTC).", "ra_at": "Giờ ra (UTC).",
        "vao_check_id": "Lượt vào. NULL nếu chấm tay.", "ra_check_id": "Lượt ra. NULL nếu chấm tay.", "nguon_vao": "`tu_dong` hoặc `thu_cong`.", "nguon_ra": "`tu_dong` hoặc `thu_cong`.",
        "trang_thai": "`mo`, `dong`, `thieu_gio_ra`, `huy`.", "ghi_chu": "Ghi chú."}),
    "phep": ("Phép / giải trình của một ngày. Tạo là duyệt luôn vì chỉ có admin.", {
        "id": "Khoá chính.", "worker_id": "Công nhân.", "ngay": "Ngày áp dụng.", "loai": "`ve_som`, `di_muon`, `ra_ngoai_cong_viec`, `nghi_ca_ngay`.",
        "tu_gio": "`ve_som`: giờ được phép về. `ra_ngoai_cong_viec`: từ giờ.", "den_gio": "`di_muon`: giờ dự kiến đến. `ra_ngoai_cong_viec`: đến giờ.",
        "tinh_cong": "Phần vắng trong phép được cộng vào công quy đổi.", "ly_do": "Lý do (bắt buộc).", "trang_thai": "`da_duyet` hoặc `huy`.", "nguoi_tao": "Người tạo.", "thoi_diem_tao": "Lúc tạo (UTC)."}),
    "nhat_ky_cham_cong": ("Nhật ký mọi thao tác tay trên bảng công.", {
        "id": "Khoá chính.", "worker_id": "Công nhân.", "ngay": "Ngày công.", "attendance_id": "Dòng công.", "segment_id": "Phiên liên quan.", "phep_id": "Phép liên quan.",
        "hanh_dong": "`them_phien`, `sua_vao`, `sua_ra`, `huy_phien`, `dong_khi_nghi_viec`, `them_phep`, `huy_phep`, `xac_nhan_khong_phep`.",
        "gia_tri_cu": "Giá trị cũ, chữ để đọc.", "gia_tri_moi": "Giá trị mới, chữ để đọc.", "ly_do": "Lý do.", "user_id": "Người thao tác.", "thoi_diem": "Lúc thao tác (UTC)."}),
}
ORDER = ["users", "teams", "workers", "face_samples", "gates", "ppe_checks", "shifts", "attendance", "attendance_segments", "phep", "nhat_ky_cham_cong"]

e = create_engine(load_app_config().database_url)
with e.connect() as c:
    ver = c.execute(text("SELECT VERSION()")).scalar()
    db, cs, co = c.execute(text("SELECT DATABASE(), @@character_set_database, @@collation_database")).one()
    tz_sys, tz = c.execute(text("SELECT @@system_time_zone, @@time_zone")).one()
    tables = [r[0] for r in c.execute(text("SHOW TABLES"))]
    assert set(tables) == set(ORDER), set(tables) ^ set(ORDER)
    info, fks_all = {}, []
    for t in ORDER:
        ddl = c.execute(text(f"SHOW CREATE TABLE `{t}`")).one()[1]
        cols = [dict(r._mapping) for r in c.execute(text("SELECT COLUMN_NAME n, COLUMN_TYPE t, IS_NULLABLE nul, COLUMN_DEFAULT d, COLUMN_KEY k, EXTRA x, CHECK_CONSTRAINT_X FROM (SELECT *, NULL CHECK_CONSTRAINT_X FROM information_schema.COLUMNS) c WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=:t ORDER BY ORDINAL_POSITION"), {"t": t})]
        idx = [dict(r._mapping) for r in c.execute(text("SELECT INDEX_NAME i, NON_UNIQUE nu, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) cs FROM information_schema.STATISTICS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=:t GROUP BY INDEX_NAME, NON_UNIQUE ORDER BY INDEX_NAME"), {"t": t})]
        fks = [dict(r._mapping) for r in c.execute(text("SELECT k.CONSTRAINT_NAME cn, k.COLUMN_NAME col, k.REFERENCED_TABLE_NAME rt, k.REFERENCED_COLUMN_NAME rc, r.DELETE_RULE dr FROM information_schema.KEY_COLUMN_USAGE k JOIN information_schema.REFERENTIAL_CONSTRAINTS r ON r.CONSTRAINT_NAME=k.CONSTRAINT_NAME AND r.CONSTRAINT_SCHEMA=k.CONSTRAINT_SCHEMA AND r.TABLE_NAME=k.TABLE_NAME WHERE k.TABLE_SCHEMA=DATABASE() AND k.TABLE_NAME=:t AND k.REFERENCED_TABLE_NAME IS NOT NULL ORDER BY k.COLUMN_NAME"), {"t": t})]
        n = c.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
        info[t] = dict(ddl=ddl, cols=cols, idx=idx, fks=fks, n=n)
        fks_all += [(t, f) for f in fks]

now = datetime.now().strftime("%Y-%m-%d %H:%M")
o = [f"# Cơ sở dữ liệu\n",
     f"- **Nguồn:** chạy trên MariaDB thật của máy demo, CSDL `{db}`. Chỉ đọc cấu trúc, không đổi dữ liệu.",
     f"- **Ngày chạy:** {now}.",
     "- **Lệnh:** `SELECT VERSION()`, `SHOW TABLES`, `SHOW CREATE TABLE <bảng>`, truy vấn `information_schema.COLUMNS`, `STATISTICS`, `KEY_COLUMN_USAGE`, `REFERENTIAL_CONSTRAINTS`.",
     f"- **Phiên bản:** `{ver}`. Bảng mã `{cs}`, đối chiếu `{co}`. Múi giờ máy chủ: `@@time_zone = {tz}`, `@@system_time_zone = {tz_sys}`.",
     f"- **Số bảng:** {len(ORDER)}. Bảng do `Base.metadata.create_all` tạo khi ứng dụng khởi động, định nghĩa ở `app/models.py`. Chưa dùng công cụ migration (Alembic).\n",
     "## 1. Sơ đồ quan hệ\n", "Sinh từ khoá ngoại thật trong `information_schema`.\n", "```mermaid", "erDiagram"]
for t, f in fks_all:
    o.append(f"    {f['rt']} ||--o{{ {t} : \"{f['col']}\"")
o.append("```\n")
o += ["## 2. Khoá ngoại\n", "| Bảng | Cột | Tham chiếu | Khi xoá dòng cha | Tên ràng buộc |", "|---|---|---|---|---|"]
for t, f in fks_all:
    o.append(f"| `{t}` | `{f['col']}` | `{f['rt']}.{f['rc']}` | {f['dr']} | `{f['cn']}` |")
o += ["", "## 3. Chỉ mục và ràng buộc quan trọng\n", "| Bảng | Chỉ mục | Cột | Loại |", "|---|---|---|---|"]
for t in ORDER:
    for i in info[t]["idx"]:
        o.append(f"| `{t}` | `{i['i']}` | {i['cs']} | {'Khoá chính' if i['i'] == 'PRIMARY' else ('UNIQUE' if not i['nu'] else 'Thường')} |")
o += ["",
      "Các ràng buộc có ý nghĩa nghiệp vụ:\n",
      "- `attendance`: `UNIQUE (worker_id, work_date, shift_id)`, tên `uq_attendance_worker_ngay_ca`. Mỗi công nhân chỉ có một dòng công cho một ngày và một ca.",
      "- `users.username` và `workers.code` là `UNIQUE`.",
      "- Cột JSON của MariaDB là `LONGTEXT` kèm `CHECK (json_valid(...))`, xem `SHOW CREATE TABLE` ở mục 6.\n",
      "## 4. Cách lưu vector, ảnh và thời gian\n",
      "| Dữ liệu | Cách lưu | Nguồn trong code |", "|---|---|---|",
      "| Vector khuôn mặt | Chỉ ở `face_samples.embedding`: 128 số float32 little-endian = 512 byte, kiểu `BLOB`. Không lưu vector của từng lượt; không ghi ra log hay `ppe_checks.detail`. | `app/models.py`, `app/services/nhan_dien.py` (`vector_to_embedding`, `embedding_to_vector`) |",
      "| Ảnh mẫu mặt | Tệp JPEG 112×112 trong `data/anh_mau_mat/<worker_id>/<12 ký tự hex>.jpg`. CSDL chỉ giữ đường dẫn tương đối. Không lưu ảnh gốc. | `app/services/dang_ky_mat.py` (`luu_mau`) |",
      "| Ảnh lượt kiểm tra | Tệp JPEG trong `data/anh_luot/<YYYY-MM-DD>/<HHMMSS>_<8 ký tự hex>.jpg`. Ghi sau khi commit CSDL, qua tệp tạm rồi đổi tên. | `app/services/luot.py` (`duong_dan_anh`, `ghi_anh`) |",
      "| Thời điểm | Kiểu `UTCDateTime`: ghi về UTC, MariaDB lưu `DATETIME(6)` không kèm múi giờ, đọc ra gắn lại UTC. Thời điểm không có múi giờ thì báo lỗi. | `app/db.py` |",
      "| Ngày công, giờ ca | `attendance.work_date` là ngày theo giờ Việt Nam (`attendance.timezone`). `shifts.*_time` và `attendance.ca_*` là giờ Việt Nam, kiểu `TIME`. | `app/services/cham_cong.py` (`ngay_cong`, `chep_gio_ca`) |",
      "| Mật khẩu | PBKDF2-HMAC-SHA256, muối 16 byte, 600 000 vòng. | `app/auth.py` |", "",
      "## 5. Mô tả từng bảng\n",
      "Cột Ràng buộc: PK = khoá chính, FK = khoá ngoại, UNIQUE, NOT NULL, DEFAULT. Kiểu lấy từ `information_schema.COLUMNS.COLUMN_TYPE`.\n"]
for t in ORDER:
    mo_ta, y = Y[t]
    v = info[t]
    o += [f"### `{t}`\n", f"{mo_ta}\n", "| Cột | Kiểu MariaDB | Ràng buộc | Ý nghĩa |", "|---|---|---|---|"]
    fk = {f["col"]: f for f in v["fks"]}
    uniq = {i["cs"] for i in v["idx"] if not i["nu"] and i["i"] != "PRIMARY"}
    for col in v["cols"]:
        r = []
        if col["k"] == "PRI":
            r.append("PK" + (", AUTO_INCREMENT" if "auto_increment" in col["x"] else ""))
        if col["n"] in fk:
            r.append(f"FK → `{fk[col['n']]['rt']}.{fk[col['n']]['rc']}`")
        if col["n"] in uniq:
            r.append("UNIQUE")
        if col["nul"] == "NO" and col["k"] != "PRI":
            r.append("NOT NULL")
        if col["d"] not in (None, "NULL"):
            r.append(f"DEFAULT {col['d']}")
        assert col["n"] in y, (t, col["n"])
        o.append(f"| `{col['n']}` | `{col['t']}` | {', '.join(r)} | {y[col['n']]} |")
    extra = set(y) - {c["n"] for c in v["cols"]}
    assert not extra, (t, extra)
    o.append("")
o += ["## 6. Kết quả `SHOW CREATE TABLE`\n", "Chép nguyên kết quả chạy thật, không sửa.\n"]
for t in ORDER:
    o += [f"### `{t}`\n", "```sql", info[t]["ddl"] + ";", "```\n"]
out = ROOT / "docs/bao_cao/02_CSDL.md"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(o), encoding="utf-8")
print("Da viet", out, len(o), "dong;", {t: info[t]["n"] for t in ORDER}, "FK", len(fks_all))
for t, f in fks_all[:4]:
    print(t, f)
