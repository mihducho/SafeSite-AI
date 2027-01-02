"""Doc file cau hinh chung configs/settings.yaml.

Tra ve dict long nhau dung nhu trong file YAML; rieng cac duong dan
(model.weights, paths.*) duoc doi thanh Path tuyet doi tinh tu thu muc goc du
an, de script chay o thu muc nao cung dung.
"""
import copy
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SETTINGS = ROOT / "configs" / "settings.yaml"

# Cac khoa bat buoc phai co, de loi cau hinh lo ra ngay khi khoi dong thay vi giua chung.
REQUIRED_KEYS = {
    "model": ["weights", "imgsz", "conf", "iou", "person_class"],
    "ppe": ["items", "required", "min_inside", "upright_min_ratio", "whole_box_region", "contain_thresh",
            "group_max_x_overlap"],
    "checkpoint": ["timeout_s", "min_person_height_px", "top_edge_margin_px", "multi_person_ratio", "min_valid_frames",
                   "present_ratio", "absent_ratio", "snapshot_jpeg_quality"],
    "camera": ["webcam_width", "webcam_height", "first_frame_timeout_s", "reconnect_delay_s", "loop_video", "rotate",
               "url_open_timeout_s", "url_read_timeout_s"],
    "face": ["detector_model", "recognizer_model", "score_threshold", "nms_threshold", "opencv_threads", "enroll_min_score",
             "min_face_px", "multi_min_px", "multi_min_ratio", "quality_full_width_px", "max_vectors",
             "match_threshold", "match_margin", "min_samples", "max_samples", "enroll_long_side"],
    "gate": ["idle_long_side", "idle_max_fps", "trigger_frames", "cooldown_seconds", "empty_seconds",
             "result_display_seconds", "source", "zone_name", "stream_fps", "stream_long_side", "stream_jpeg_quality"],
    "attendance": ["missing_checkout_hours", "quet_thieu_gio_ra_phut", "timezone", "ngay_nghi_tuan", "dung_sai_phep_phut",
                   "nguong_can_giai_trinh_phut", "phep_toi_da_truoc_ngay", "vang_xet_toi_da_ngay", "default_shift"],
    "web": ["session_hours", "page_size", "max_page_size", "max_upload_mb", "gate_result_seconds"],
    "evaluation": ["sample_fps", "fps_probe_frames", "video_exts", "answer_prefixes", "condition_prefixes"],
    "paths": ["gates_file", "checkpoint_runs", "eval_videos", "eval_answers", "eval_runs", "enroll_images",
              "face_gallery", "face_thumbs", "gate_runs", "check_images", "face_samples", "frontend_dist"],
}
ITEM_KEYS = ["class_name", "region", "missing_code"]  # moi mon trong ppe.items

# Tham so cua giai doan do an (DE_TAI_DO_AN.md muc 8). Thieu khoi / thieu khoa trong settings.yaml -> dung gia tri o day,
# chon de GIU HANH VI CU: cong kiem tra bao ho (khuon_mat_bao_ho), SFace, so khop trong bo nho, tat chong gia mao,
# giam sat, Zalo; dieu kien vao lam chi canh bao. Chuc nang moi (DA1-DA7) chi doc cac khoa nay.
MAC_DINH_DO_AN = {
    "gate": {"che_do": "khuon_mat_bao_ho"},
    "attendance": {"khong_vao_cuoi_ca_phut": 0, "nguong_ngay_cong": 0},  # DA7: 0 = cach tinh truoc DA7
    # ty_le_tim_mat: chi dung o luot cong chi_khuon_mat (che do cu khong doi)
    "cong_nhanh": {"trigger_frames": 2, "thoi_gian_toi_da_s": 0.8, "so_khung_toi_da": 6, "so_khung_nhan_dang": 3,
                   "dung_som": True, "cooldown_seconds": 3, "ty_le_tim_mat": 0.5},
    "camera": {"backend": "mac_dinh"},
    # face.w600k_r50_model: noi scripts/download_face_models.py tai ve; chi dung khi chon recognizer w600k_r50
    "face": {"recognizer": "sface", "engine": "onnxruntime", "auraface_model": None,
             "w600k_r50_model": "weights/face/buffalo_l/w600k_r50.onnx", "threads": 4, "lat_ngang_cong": True,
             "match_backend": "bo_nho", "top_k_mau": 50, "ef_search": 200,
             "nguong": {"sface": {"match_threshold": 0.40, "match_margin": 0.05},
                        "auraface": {"match_threshold": None, "match_margin": None},
                        "w600k_r50": {"match_threshold": None, "match_margin": None}}},
    # duong dan mac dinh = noi scripts/download_face_models.py tai ve; bat = false nen chua tai cung khong sao
    "chong_gia_mao": {"bat": False, "model": "weights/face/minifasnet/minifasnet_v2.onnx",
                      "model_v1se": "weights/face/minifasnet/minifasnet_v1se.onnx", "ty_le_cat": 2.7, "ty_le_cat_v1se": 4.0,
                      "nguong_that": 0.7, "so_khung_toi_thieu": 4, "thu_lai_giay": 30},
    "dang_ky_mat": {"so_mau_toi_thieu": 5, "rong_mat_toi_thieu_px": 80, "do_net_toi_thieu": None},
    "dieu_kien": {"che_do": "canh_bao", "bao_truoc_ngay": 30, "bat_buoc_kham_suc_khoe": True, "bat_buoc_hop_dong": False},
    "tang_ca": {"ty_le_toi_da_ngay": 0.5, "gio_toi_da_ngay_gom_ca": 12, "gio_toi_da_thang": 40, "gio_toi_da_nam": 200,
                "gio_toi_da_nam_dac_biet": 300, "cho_phep_300_gio": False, "canh_bao_ty_le": 0.8},
    "lam_dem": {"tu": "22:00", "den": "06:00"},
    "giam_sat": {"bat": False, "nguon": "1", "model": "weights/ppe_26s_sh17/weights/best.pt", "backend": "openvino",
                 "imgsz": 640, "conf": 0.35, "conf_theo_lop": {}, "fps": 5, "tracker": "bytetrack.yaml", "cua_so_giay": 3.0, "ty_le_thieu_bat": 0.7,
                 "ty_le_thieu_tat": 0.4, "min_face_px": 36, "vung_dau_theo_rong": 0.7, "so_khung_mat_toi_thieu": 3, "so_khung_mat_xet": 5,
                 "iou_cat_nhau": 0.3,
                 "chong_lap_phut": 5, "clip_truoc_giay": 5, "clip_sau_giay": 5, "luu_anh_ngay": 90, "so_nguoi_toi_da": 5,
                 "vung": None, "cao_nguoi_toi_thieu": 0.2, "mep_khung": 0.005, "cao_rong_thay_than": 1.5,
                 "so_khung_hop_le_toi_thieu": 8, "phu_cua_so": 0.8, "xoa_ma_sau_giay": 10,
                 "kiem_tra_lai_giay": 2.0, "iou_nghi_ngo": 0.1, "ty_le_sat_nhau": 0.1, "tach_ro_giay": 0.6,
                 "cho_nguoi_lai_giay": 6.0, "mat_dau_giay": 1.0,
                 "xac_nhan_thieu_giay": 3.0, "dong_sau_giay": 10.0, "gioi_han_chua_ro_moi_phut": 5, "bo_dem_mb": 32,
                 "bat_nguoi_la": True, "nguoi_la_cua_so_giay": 15, "nguoi_la_toi_thieu_giay": 10, "nguoi_la_so_lan": 10,
                 "nguoi_la_ty_le_dat_toi_da": 0.2, "nguoi_la_diem_mat": 0.90, "nguoi_la_lech_mui": 0.25,
                 "nguoi_la_dong_sau_giay": 20, "nguoi_la_noi_lai_giay": 60, "nguoi_la_moi_phut": 3,
                 "bat_chua_cham_cong": True, "chua_cham_cong_giay": 30, "vua_ra_phut": 10},
    "vi_pham": {"cua_so_ngay": 30, "dia_diem": "Phòng lab", "don_vi": "Ban chỉ huy công trường",
                "zalo": {"bat": False, "so_lan_thu": 5, "cho_anh_giay": 10, "gian_cach_chua_ro_phut": 5, "kem_anh": True,
                         "dia_chi_web": None}},
}

# Khoa nhan gia tri liet ke: sai -> ValueError neu ro khoa va cac gia tri hop le.
GIA_TRI_HOP_LE = {
    ("gate", "che_do"): ("chi_khuon_mat", "khuon_mat_bao_ho"),
    ("camera", "backend"): ("mac_dinh", "dshow", "msmf"),
    ("face", "recognizer"): ("sface", "auraface", "w600k_r50"),
    ("face", "engine"): ("onnxruntime", "openvino"),
    ("face", "match_backend"): ("bo_nho", "mariadb_vector"),
    ("dieu_kien", "che_do"): ("canh_bao", "chan"),
    ("giam_sat", "backend"): ("pytorch", "openvino"),
    ("giam_sat", "tracker"): ("bytetrack.yaml", "botsort.yaml"),
}
# Cac cong tac bat / tat: phai la true / false (YAML "flase", "co"... la chuoi, se bi coi la bat).
KHOA_DUNG_SAI = [("cong_nhanh", "dung_som"), ("chong_gia_mao", "bat"), ("face", "lat_ngang_cong"),
                 ("dieu_kien", "bat_buoc_kham_suc_khoe"),
                 ("dieu_kien", "bat_buoc_hop_dong"), ("tang_ca", "cho_phep_300_gio"), ("giam_sat", "bat"),
                 ("giam_sat", "bat_nguoi_la"), ("giam_sat", "bat_chua_cham_cong"),
                 ("vi_pham", "zalo", "bat"), ("vi_pham", "zalo", "kem_anh")]
# vi_pham.zalo.dia_chi_web: duong dan trong tin Zalo mo bang dien thoai nen khong nhan localhost; khong nhan dia chi kem mat khau
GIO_PHUT = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
DIA_CHI_WEB = re.compile(r"https?://(?!localhost\b|127\.|0\.0\.0\.0)[a-z0-9.-]+(:\d{1,5})?(/[^\s?#]*)?", re.IGNORECASE)


def _bo_sung_mac_dinh(settings: dict, mac_dinh: dict) -> None:
    """Them khoa con thieu tu mac_dinh (long nhau); khoa da co trong settings.yaml giu nguyen."""
    for key, value in mac_dinh.items():
        if key not in settings or settings[key] is None and isinstance(value, dict):
            settings[key] = copy.deepcopy(value)
        elif isinstance(value, dict) and isinstance(settings[key], dict):
            _bo_sung_mac_dinh(settings[key], value)


def _lay(settings: dict, keys: tuple):
    for k in keys:
        settings = settings[k]
    return settings


def kiem_tra_tham_so_do_an(settings: dict, path) -> None:
    """Gia tri liet ke, cong tac bat / tat, va rang buoc giua cac khoa cua tham so do an. Sai -> ValueError tieng Viet."""
    for keys, hop_le in GIA_TRI_HOP_LE.items():
        value = _lay(settings, keys)
        if value not in hop_le:
            raise ValueError(f"Cấu hình sai ({path}): {'.'.join(keys)} = {value!r}. "
                             f"Giá trị hợp lệ: {', '.join(hop_le)}")
    for keys in KHOA_DUNG_SAI:
        value = _lay(settings, keys)
        if not isinstance(value, bool):
            raise ValueError(f"Cấu hình sai ({path}): {'.'.join(keys)} = {value!r}. Giá trị hợp lệ: true, false")
    face = settings["face"]
    ten = face["recognizer"]
    if ten in ("auraface", "w600k_r50"):  # mo hinh ONNX: phai co nguong da hieu chinh va tep mo hinh
        nguong = face["nguong"].get(ten) or {}
        if nguong.get("match_threshold") is None or nguong.get("match_margin") is None:
            raise ValueError(f"Cấu hình sai ({path}): face.recognizer = '{ten}' nhưng face.nguong.{ten} chưa hiệu chỉnh "
                             "(match_threshold / match_margin = null). Chạy scripts\\hieu_chinh_nguong.py trước, hoặc "
                             "dùng recognizer: sface")
        if not face.get(f"{ten}_model"):
            raise ValueError(f"Cấu hình sai ({path}): face.recognizer = '{ten}' nhưng chưa đặt face.{ten}_model")
    for khoa, kieu, cao in (("khong_vao_cuoi_ca_phut", int, 240), ("nguong_ngay_cong", (int, float), 1)):
        v = settings["attendance"][khoa]
        if isinstance(v, bool) or not isinstance(v, kieu) or not 0 <= v <= cao:
            raise ValueError(f"Cấu hình sai ({path}): attendance.{khoa} = {v!r}. Giá trị hợp lệ: "
                             f"{'số nguyên' if kieu is int else 'số'} từ 0 đến {cao}")
    for khoa, v in (("tu", settings["lam_dem"]["tu"]), ("den", settings["lam_dem"]["den"])):  # khung tinh phut lam dem (DA7)
        if not isinstance(v, str) or not GIO_PHUT.fullmatch(v):
            raise ValueError(f"Cấu hình sai ({path}): lam_dem.{khoa} = {v!r}. Giá trị hợp lệ: giờ:phút đặt trong dấu nháy, ví dụ \"22:00\" "
                             "(thiếu dấu nháy thì YAML đọc 22:00 thành số 1320)")
    if settings["lam_dem"]["tu"] == settings["lam_dem"]["den"]:
        raise ValueError(f"Cấu hình sai ({path}): lam_dem.tu và lam_dem.den không được trùng nhau")
    ty_le = settings["cong_nhanh"]["ty_le_tim_mat"]
    if isinstance(ty_le, bool) or not isinstance(ty_le, (int, float)) or not 0 < ty_le <= 1:
        raise ValueError(f"Cấu hình sai ({path}): cong_nhanh.ty_le_tim_mat = {ty_le!r}. Giá trị hợp lệ: số trong khoảng "
                         "(0; 1], ví dụ 0.5 (tìm mặt trên ảnh thu nhỏ một nửa) hoặc 1 (ảnh đầy đủ)")
    ef = face.get("ef_search")
    if ef is not None and (isinstance(ef, bool) or not isinstance(ef, int) or not 1 <= ef <= 10000):
        raise ValueError(f"Cấu hình sai ({path}): face.ef_search = {ef!r}. Giá trị hợp lệ: số nguyên 1-10000 "
                         "(mhnsw_ef_search của MariaDB), hoặc null (để mặc định của MariaDB)")
    theo_lop = settings["giam_sat"]["conf_theo_lop"]
    if not isinstance(theo_lop, dict) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v < 1
                                             for v in theo_lop.values()):
        raise ValueError(f"Cấu hình sai ({path}): giam_sat.conf_theo_lop = {theo_lop!r}. Giá trị hợp lệ: "
                         "{tên lớp: số trong khoảng (0; 1)}, ví dụ {Hardhat: 0.30}, hoặc {} (dùng chung giam_sat.conf)")
    theo_rong = settings["giam_sat"]["vung_dau_theo_rong"]
    if isinstance(theo_rong, bool) or not isinstance(theo_rong, (int, float)) or not 0 < theo_rong <= 1:
        raise ValueError(f"Cấu hình sai ({path}): giam_sat.vung_dau_theo_rong = {theo_rong!r}. Giá trị hợp lệ: số trong khoảng "
                         "(0; 1], ví dụ 0.7 (vùng đầu dài ít nhất 0.7 lần chiều rộng khung người)")
    can, xet = (settings["giam_sat"][k] for k in ("so_khung_mat_toi_thieu", "so_khung_mat_xet"))
    if any(isinstance(v, bool) or not isinstance(v, int) for v in (can, xet)) or not 1 <= can <= xet:
        raise ValueError(f"Cấu hình sai ({path}): giam_sat.so_khung_mat_toi_thieu = {can!r}, giam_sat.so_khung_mat_xet = {xet!r}. "
                         "Giá trị hợp lệ: số nguyên từ 1, so_khung_mat_xet không nhỏ hơn so_khung_mat_toi_thieu")
    so_ngay = settings["vi_pham"]["cua_so_ngay"]
    if isinstance(so_ngay, bool) or not isinstance(so_ngay, int) or not 1 <= so_ngay <= 3650:
        raise ValueError(f"Cấu hình sai ({path}): vi_pham.cua_so_ngay = {so_ngay!r}. Giá trị hợp lệ: số nguyên từ 1 đến 3650")
    for khoa in ("don_vi", "dia_diem"):  # in tren bien ban
        v = settings["vi_pham"][khoa]
        if not isinstance(v, str) or not v.strip():
            raise ValueError(f"Cấu hình sai ({path}): vi_pham.{khoa} = {v!r}. Giá trị hợp lệ: một dòng chữ, được in trên biên bản")
    zalo = settings["vi_pham"]["zalo"]
    for khoa, kieu, thap, cao in (("so_lan_thu", int, 1, 20), ("cho_anh_giay", (int, float), 0, 120),
                                  ("gian_cach_chua_ro_phut", (int, float), 0, 1440)):
        v = zalo[khoa]
        if isinstance(v, bool) or not isinstance(v, kieu) or not thap <= v <= cao:
            raise ValueError(f"Cấu hình sai ({path}): vi_pham.zalo.{khoa} = {v!r}. Giá trị hợp lệ: "
                             f"{'số nguyên' if kieu is int else 'số'} từ {thap} đến {cao}")
    web = zalo["dia_chi_web"]
    if web is not None and not (isinstance(web, str) and DIA_CHI_WEB.fullmatch(web)):
        raise ValueError(f"Cấu hình sai ({path}): vi_pham.zalo.dia_chi_web = {web!r}. Giá trị hợp lệ: null, hoặc địa chỉ web mà "
                         "điện thoại mở được, ví dụ http://192.168.1.10:8000 (không dùng localhost, 127.0.0.1)")
    if settings["chong_gia_mao"]["bat"] and not settings["chong_gia_mao"].get("model"):
        raise ValueError(f"Cấu hình sai ({path}): chong_gia_mao.bat = true nhưng chưa đặt chong_gia_mao.model "
                         "(tệp minifasnet_v2.onnx, tải bằng scripts\\download_face_models.py)")


def project_path(p: str | Path) -> Path:
    """Duong dan tuong doi -> tuyet doi theo thu muc goc du an; duong dan tuyet doi giu nguyen."""
    p = Path(p)
    return p if p.is_absolute() else ROOT / p


def load_settings(path: str | Path = DEFAULT_SETTINGS) -> dict:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Khong tim thay file cau hinh: {path}")
    with open(path, "r", encoding="utf-8") as f:
        settings = yaml.safe_load(f) or {}

    for section, keys in REQUIRED_KEYS.items():
        missing = [k for k in keys if k not in settings.get(section, {})]
        if missing:
            raise KeyError(f"File cau hinh {path} thieu {section}.{', '.join(missing)}")
    for name, item in settings["ppe"]["items"].items():
        missing = [k for k in ITEM_KEYS if k not in item]
        if missing:
            raise KeyError(f"File cau hinh {path} thieu ppe.items.{name}.{', '.join(missing)}")
    unknown = [name for name in settings["ppe"]["required"] if name not in settings["ppe"]["items"]]
    if unknown:
        raise KeyError(f"ppe.required co mon chua khai bao trong ppe.items: {unknown}")
    _bo_sung_mac_dinh(settings, MAC_DINH_DO_AN)
    kiem_tra_tham_so_do_an(settings, path)
    settings["attendance"]["lam_dem"] = dict(settings["lam_dem"])  # cac ham tinh cong chi nhan khoi attendance

    settings["model"]["weights"] = project_path(settings["model"]["weights"])
    for key in ("detector_model", "recognizer_model"):
        settings["face"][key] = project_path(settings["face"][key])
    for section, key in (("face", "auraface_model"), ("face", "w600k_r50_model"), ("chong_gia_mao", "model"),
                         ("chong_gia_mao", "model_v1se"), ("giam_sat", "model")):
        if settings[section][key]:
            settings[section][key] = project_path(settings[section][key])
    settings["paths"] = {k: project_path(v) for k, v in settings["paths"].items()}
    return settings
