"""Thu Zalo Bot truoc khi dung trong ung dung (DA6 buoc 1). Token va chat id doc tu .env: ZALO_BOT_TOKEN, ZALO_CHAT_ID.

  .venv\\Scripts\\python.exe scripts\\thu_zalo.py                 # ten bot, bot co vao nhom duoc khong
  .venv\\Scripts\\python.exe scripts\\thu_zalo.py --lay-chat-id   # cho ban nhan cho bot mot tin, in chat id
  .venv\\Scripts\\python.exe scripts\\thu_zalo.py --gui           # gui mot tin chu va mot anh tu ve toi ZALO_CHAT_ID

Khong can chay ung dung web, khong can bat vi_pham.zalo.bat. Khong in token; chat id chi in o --lay-chat-id.
Moi tin gui di deu tinh vao han muc thang cua bot.
"""
import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import AppConfig, load_app_config  # noqa: E402
from app.services.zalo import ZaloBot, ZaloError  # noqa: E402
from scripts.mariadb_cli import in_duoc_tieng_viet  # noqa: E402

LENH = r".venv\Scripts\python.exe scripts\thu_zalo.py"
CHO_TOI_DA_GIAY = 300
MOI_LAN_CHO_GIAY = 10   # ngan de Ctrl+C dung duoc sau vai giay (Windows khong ngat duoc lenh dang cho mang)
LOAI_CHAT = {"PRIVATE": "chat riêng", "GROUP": "nhóm"}


def sach(chu) -> str:
    """Ten do nguoi khac dat: bo ky tu dieu khien truoc khi in ra cua so lenh."""
    return "".join(c for c in str(chu or "không rõ") if c.isprintable())[:80]


def xem_bot(bot: ZaloBot, so_nguoi_nhan: int) -> int:
    tt = bot.thong_tin()
    vao_nhom = {True: "có", False: "không"}.get(tt.get("can_join_groups"), "không rõ")
    print(f"Tên bot: {sach(tt.get('display_name') or tt.get('account_name'))}")
    print(f"Bot vào nhóm được không (can_join_groups): {vao_nhom}")
    if so_nguoi_nhan:
        print(f"ZALO_CHAT_ID trong .env: {so_nguoi_nhan} người nhận. Gửi thử: {LENH} --gui")
    else:
        print(f"Chưa có ZALO_CHAT_ID trong .env. Lấy chat id: {LENH} --lay-chat-id")
    return 0


def chat_cua(tin: dict) -> tuple[str, str, str] | None:
    """(chat id, loai, ten nguoi nhan) cua mot su kien getUpdates; su kien khong kem chat thi None."""
    m = tin.get("message")
    chat = m.get("chat") if isinstance(m, dict) else None
    if not isinstance(chat, dict) or not chat.get("id"):
        return None
    nguoi = m.get("from")
    return str(chat["id"]), str(chat.get("chat_type") or "không rõ"), sach(nguoi.get("display_name") if isinstance(nguoi, dict) else None)


def lay_chat_id(bot: ZaloBot) -> int:
    print("Mở Zalo trên điện thoại, nhắn cho bot một tin bất kỳ (trong nhóm thì phải @nhắc tên bot).\n"
          f"Đang chờ, tối đa {CHO_TOI_DA_GIAY // 60} phút. Muốn dừng thì nhấn Ctrl+C rồi chờ vài giây.", flush=True)
    het_han = time.monotonic() + CHO_TOI_DA_GIAY
    while time.monotonic() < het_han:
        nghi = 1
        try:
            tin = bot.lay_tin(MOI_LAN_CHO_GIAY)
        except ZaloError as e:
            if not e.thu_lai:
                raise
            print(f"{e}. Đang thử lại...", flush=True)
            tin, nghi = None, 5
        if tin and (chat := chat_cua(tin)):
            ma, loai, ten = chat
            print(f"\nChat id: {ma}\nLoại: {sach(loai)} ({LOAI_CHAT.get(loai, 'loại khác')})\nNgười nhắn: {ten}\n\n"
                  "Đúng là người cần nhận cảnh báo thì chép chat id vào dòng ZALO_CHAT_ID= trong .env (nhiều chat id cách nhau dấu phẩy).\n"
                  "Muốn lấy thêm chat id khác thì chạy lại lệnh này.")
            return 0
        if tin:
            print("Nhận được một sự kiện không kèm chat id, chờ tiếp...", flush=True)
        time.sleep(nghi)
    print("Chưa thấy tin nào. Kiểm tra đã nhắn đúng bot chưa. Nếu bot từng đặt webhook thì phải xoá webhook, vì Zalo không cho "
          "dùng hai cách cùng lúc.")
    return 1


def anh_thu() -> bytes:
    """Anh JPG tu ve: nen toi, mot dong chu, khong co nguoi that."""
    import cv2

    from src.giam_sat.ve import anh_bao  # keo theo torch: chi nhap khi can
    return cv2.imencode(".jpg", anh_bao("SafeGate: ảnh thử, không có người thật"))[1].tobytes()


def gui_thu(bot: ZaloBot, nguoi_nhan: tuple[str, ...]) -> int:
    anh, da_gui, loi = anh_thu(), 0, 0
    for i, chat_id in enumerate(nguoi_nhan, 1):
        ten = f"Người nhận {i}/{len(nguoi_nhan)}"
        try:
            bot.gui_chu(chat_id, f"SafeGate: tin thử lúc {datetime.now():%H:%M ngày %d/%m/%Y}. Thấy tin này là Zalo Bot đã gửi được.")
            da_gui += 1
            print(f"{ten}: đã gửi tin chữ", flush=True)
            co_anh = bot.gui(chat_id, "SafeGate: ảnh thử do chương trình vẽ, không có người thật.", anh)
            da_gui += 1
            print(f"{ten}: " + ("đã gửi ảnh" if co_anh else "Zalo không nhận ảnh, đã gửi lại dạng chữ"), flush=True)
            loi += not co_anh
        except ZaloError as e:
            print(f"{ten}: {e}", flush=True)
            loi += 1
    print(f"Đã gửi {da_gui} tin, tính vào hạn mức tháng của bot. Mở Zalo trên điện thoại để xem.")
    return 1 if loi else 0


def main(argv: list[str] | None = None, cfg: AppConfig | None = None, transport=None) -> int:
    """cfg, transport: chi de test."""
    in_duoc_tieng_viet()
    ap = argparse.ArgumentParser(description="Thu Zalo Bot. Khong tham so: xem ten bot va bot co vao nhom duoc khong.")
    chon = ap.add_mutually_exclusive_group()
    chon.add_argument("--lay-chat-id", action="store_true", help="Cho ban nhan cho bot mot tin, in chat id va loai (rieng / nhom).")
    chon.add_argument("--gui", action="store_true", help="Gui mot tin chu va mot anh tu ve toi cac chat id trong ZALO_CHAT_ID.")
    args = ap.parse_args(argv)
    cfg = cfg or load_app_config()
    if not cfg.zalo_bot_token:
        print("Chưa có ZALO_BOT_TOKEN trong .env. Thêm một dòng ZALO_BOT_TOKEN=<token Zalo đã gửi>, bỏ dấu < >.")
        return 1
    if args.gui and not cfg.zalo_chat_id:
        print(f"Chưa có ZALO_CHAT_ID trong .env. Lấy chat id: {LENH} --lay-chat-id")
        return 1
    try:
        bot = ZaloBot(cfg.zalo_bot_token, transport)
        if args.lay_chat_id:
            return lay_chat_id(bot)
        if args.gui:
            return gui_thu(bot, cfg.zalo_chat_id)
        return xem_bot(bot, len(cfg.zalo_chat_id))
    except ZaloError as e:
        print(f"Lỗi: {e}")
    except KeyboardInterrupt:
        print("Đã dừng.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
