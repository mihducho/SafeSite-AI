// Thông báo nhỏ (toast) dùng chung cả ứng dụng: gọi được từ bất kỳ đâu (kể cả ngoài component, vd module gọi API).
// ToastHost (components/common/Toast.jsx) gắn một lần trong App để hiển thị.

let nextId = 0
let items = []
const subscribers = new Set()

const emit = () => subscribers.forEach((fn) => fn(items))

export function removeToast(id) {
  items = items.filter((t) => t.id !== id)
  emit()
}

/** Đóng các toast thoả điều kiện: dongToast((t) => t.khoa === '...') */
export function dongToast(dieuKien) {
  items = items.filter((t) => !dieuKien(t))
  emit()
}

/** khoa: hai toast cùng khoá là một; khiBam: bấm vào toast thì gọi (toast đóng luôn); ms: hiện trong bao lâu */
export function showToast(message, type = 'info', { khoa = `${type}:${message}`, khiBam, ms = type === 'error' ? 6000 : 3500 } = {}) {
  if (!message) return
  // cùng một lỗi lặp lại liên tục (vd mất mạng) thì không chồng nhiều toast giống nhau
  if (items.some((t) => t.khoa === khoa)) return
  const t = { id: ++nextId, message, type, khoa, khiBam }
  items = [...items, t]
  emit()
  setTimeout(() => removeToast(t.id), ms)
}

export const toast = {
  success: (m) => showToast(m, 'success'),
  error: (m) => showToast(m, 'error'),
  warning: (m) => showToast(m, 'warning'),
  info: (m) => showToast(m, 'info'),
}

export function subscribeToasts(fn) {
  subscribers.add(fn)
  fn(items)
  return () => subscribers.delete(fn)
}
