"""Cau hinh ung dung web = configs/settings.yaml (tham so) + .env (bi mat), DE_TAI.md muc 8, 14.6.

.env nam o thu muc goc du an, KHONG dua vao git (mau: .env.example). Bien moi truong cung ten ghi de .env.
  DATABASE_URL     mysql+pymysql://safegate:mat_khau@127.0.0.1:3307/safegate?charset=utf8mb4  (MySQL 8 / MariaDB)
                   hoac sqlite:///data/safegate.db, postgresql+psycopg://user:mat_khau@localhost:5432/safegate
  SECRET_KEY       chuoi ngau nhien de ky cookie dang nhap
  ADMIN_USERNAME, ADMIN_PASSWORD   tai khoan quan tri ban dau (scripts/seed_demo.py tao)
  DEMO_PASSWORD    (tuy chon) mat khau chung cua 6 tai khoan demo (seed_demo.py --tai-khoan-demo, chi CSDL demo / test);
                   bo trong -> sinh ngau nhien, in ra man hinh 1 lan
  GATE_SOURCE      (tuy chon) ghi de nguon hinh cua cong: so webcam, URL dien thoai, file video
  GATE_ENABLED     (tuy chon) 0 = khong chay vong lap cong (chi xem web, chay test)
  GIAM_SAT_SOURCE  (tuy chon) nguon hinh giam sat phong lab: URL RTSP co mat khau chi dat o day
  GIAM_SAT_ENABLED (tuy chon) 1 = chay giam sat trong ung dung web, 0 = tat; khong dat = theo giam_sat.bat
  ZALO_BOT_TOKEN   (tuy chon) token cua Zalo Bot, kenh phu bao vi pham (DA6). Khong in ra, khong ghi log
  ZALO_CHAT_ID     (tuy chon) chat id nhan tin Zalo, mot hoac nhieu, cach nhau dau phay. Khong in ra, khong ghi log
  ZALO_ENABLED     (tuy chon) 1 = ung dung web gui tin Zalo, 0 = tat; khong dat = theo vi_pham.zalo.bat
  ZALO_DIA_CHI_WEB (tuy chon) dia chi web ma dien thoai mo duoc, de tin Zalo co duong dan; khong dat = theo vi_pham.zalo.dia_chi_web
"""
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from starlette.config import Config

from src.config import DEFAULT_SETTINGS, ROOT, load_settings

ENV_FILE = ROOT / ".env"
DEFAULT_DATABASE_URL = "sqlite:///data/safegate.db"


@dataclass
class AppConfig:
    settings: dict
    database_url: str
    secret_key: str
    admin_username: str = "admin"
    admin_password: str | None = None
    demo_password: str | None = None
    gate_source: str | None = None
    gate_enabled: bool = True
    giam_sat_source: str | None = field(default=None, repr=False)  # co the chua mat khau camera
    giam_sat_enabled: bool | None = None  # None: theo giam_sat.bat trong settings.yaml
    secret_from_env: bool = True  # False: SECRET_KEY ngau nhien moi lan chay (khoi dong lai thi phai dang nhap lai)
    zalo_bot_token: str | None = field(default=None, repr=False)
    zalo_chat_id: tuple[str, ...] = field(default=(), repr=False)
    zalo_enabled: bool | None = None      # None: theo vi_pham.zalo.bat trong settings.yaml
    zalo_dia_chi_web: str | None = None   # None: theo vi_pham.zalo.dia_chi_web


def normalize_database_url(url: str) -> str:
    """mysql:// -> mysql+pymysql:// va them charset=utf8mb4 (tieng Viet co dau, ca emoji); postgresql:// ->
    postgresql+psycopg:// (psycopg 3); SQLite duong dan tuong doi -> tinh tu thu muc goc du an."""
    url = url.strip()
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    for prefix in ("mysql://", "mariadb://"):
        if url.startswith(prefix):
            url = prefix[:-3] + "+pymysql://" + url[len(prefix):]
    if url.startswith(("mysql", "mariadb")) and "charset=" not in url:
        url += ("&" if "?" in url else "?") + "charset=utf8mb4"
    if url.startswith("sqlite:///") and url != "sqlite:///:memory:":
        path = Path(url[len("sqlite:///"):])
        if not path.is_absolute():
            url = "sqlite:///" + (ROOT / path).as_posix()
    return url


def _bat_tat(env: Config, ten: str) -> bool | None:
    """None = khong dat hoac de trong."""
    v = env(ten, default="").strip().lower()
    return v in ("1", "true", "yes", "on") if v else None


def load_app_config(env_file: str | Path = ENV_FILE, settings_path: str | Path = DEFAULT_SETTINGS) -> AppConfig:
    env_file = Path(env_file)
    env = Config(env_file if env_file.exists() else None)
    secret = env("SECRET_KEY", default="")
    gate_source = env("GATE_SOURCE", default="").strip()
    return AppConfig(
        settings=load_settings(settings_path),
        database_url=normalize_database_url(env("DATABASE_URL", default=DEFAULT_DATABASE_URL)),
        secret_key=secret or secrets.token_urlsafe(32),
        admin_username=env("ADMIN_USERNAME", default="admin"),
        admin_password=env("ADMIN_PASSWORD", default="") or None,
        demo_password=env("DEMO_PASSWORD", default="") or None,
        gate_source=gate_source or None,
        gate_enabled=env("GATE_ENABLED", cast=str, default="1").strip().lower() not in ("0", "false", "no", "off"),
        giam_sat_source=env("GIAM_SAT_SOURCE", default="").strip() or None,
        giam_sat_enabled=_bat_tat(env, "GIAM_SAT_ENABLED"),
        secret_from_env=bool(secret),
        zalo_bot_token=env("ZALO_BOT_TOKEN", default="").strip() or None,
        zalo_chat_id=tuple(dict.fromkeys(filter(None, map(str.strip, env("ZALO_CHAT_ID", default="").split(","))))),
        zalo_enabled=_bat_tat(env, "ZALO_ENABLED"),
        zalo_dia_chi_web=env("ZALO_DIA_CHI_WEB", default="").strip() or None,
    )


def mask_source(source: str | None) -> str | None:
    """An mat khau trong URL camera truoc khi hien len web (rtsp://user:pass@host -> rtsp://user:***@host)."""
    if not source or "://" not in source or "@" not in source:
        return source
    scheme, rest = source.split("://", 1)
    cred, host = rest.rsplit("@", 1)
    user = cred.split(":", 1)[0]
    return f"{scheme}://{user}:***@{host}"
