import store from '../store/index.js'
import { clearUser } from '../store/authSlice.js'
import { dangXuat } from '../api/endpoints.js'

/**
 * Đăng xuất. Phiên nằm trong cookie, chung cho mọi tab của trình duyệt, và máy chủ không biết WebSocket hay luồng hình nào đang mở
 * bằng phiên đó. Nên mọi tab phải tự thoát: xoá người dùng -> về trang đăng nhập -> các trang bị gỡ, WebSocket và luồng hình đóng.
 */
const kenh = 'BroadcastChannel' in window ? new BroadcastChannel('safegate-phien') : null
if (kenh) kenh.onmessage = (e) => { if (e.data === 'dang_xuat') store.dispatch(clearUser()) }

export async function dangXuatMoiTab() {
  try { await dangXuat() } catch { /* lỗi mạng: vẫn thoát ở giao diện */ }
  kenh?.postMessage('dang_xuat')
  store.dispatch(clearUser())
}
