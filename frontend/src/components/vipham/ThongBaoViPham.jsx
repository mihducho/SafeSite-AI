import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useGateEvents } from '../../lib/events.js'
import { gio } from '../../lib/format.js'
import { CHUA_RO, moTaViPham } from '../../lib/labels.js'
import { dongToast, showToast } from '../../lib/toast.js'

/**
 * Tin vi phạm từ WebSocket: hiện thông báo nổi cho vi phạm mới (bấm vào mở chi tiết) và làm mới dữ liệu vi phạm đang có.
 * Gắn trong DashboardLayout nên chỉ chạy ở các trang quản lý. KHÔNG hiện ở Màn hình cổng: màn hình đó nhiều người nhìn thấy.
 */
const HIEN_MS = 10_000
const DA_BAO = 'sg-vi-pham-da-bao'
const LA_TOAST = /^vi-pham-/

/** Mỗi vi phạm chỉ báo một lần trong một tab, kể cả khi tải lại trang -> true nếu chưa báo lần nào */
function danhDauDaBao(ma) {
  let ds = []
  try { ds = JSON.parse(sessionStorage.getItem(DA_BAO)) ?? [] } catch { /* không đọc được: coi như chưa báo */ }
  if (ds.includes(ma)) return false
  try { sessionStorage.setItem(DA_BAO, JSON.stringify([...ds, ma].slice(-200))) } catch { /* không lưu được: bỏ qua */ }
  return true
}

export default function ThongBaoViPham() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const hen = useRef(null)

  const lamMoi = () => {   // gộp nhiều tin liền nhau
    clearTimeout(hen.current)
    hen.current = setTimeout(() => qc.invalidateQueries({ queryKey: ['vi-pham'] }), 300)
  }

  useGateEvents((ev) => {
    if (ev.loai === 'noi_lai') lamMoi()
    if (ev.loai !== 'vi_pham') return
    lamMoi()
    const khoa = `vi-pham-${ev.id}`
    if (ev.thay_doi.includes('gop')) {   // vừa được gộp vào vi phạm khác của cùng người: không còn để mở
      dongToast((t) => t.khoa === khoa)
      return
    }
    // tổ trưởng không nhận tin lúc chưa rõ danh tính, nên tin đầu tiên của họ có thể là "danh_tinh"
    if (!ev.thay_doi.some((x) => x === 'mo' || x === 'danh_tinh') || !danhDauDaBao(`${ev.id}|${ev.bat_dau_luc}`)) return
    const ai = ev.cong_nhan ? `${ev.cong_nhan.ma} ${ev.cong_nhan.ten}` : CHUA_RO
    showToast(<><b>Vi phạm mới: {ai}</b><br />{moTaViPham(ev.loai_vi_pham, ev.mon_thieu)}, lúc {gio(ev.bat_dau_luc, true)}</>, 'warning', {
      khoa, ms: HIEN_MS,
      khiBam: () => {   // đang ở trang Vi phạm thì giữ bộ lọc
        const { pathname, search } = window.location
        navigate({ pathname: `/vi-pham/${ev.id}`, search: /^\/vi-pham(\/\d+)?$/.test(pathname) ? search : '' })
      },
    })
  })
  useEffect(() => () => {
    clearTimeout(hen.current)
    dongToast((t) => LA_TOAST.test(t.khoa))   // sang Màn hình cổng hoặc đăng xuất: gỡ luôn thông báo đang hiện
  }, [])
  return null
}
