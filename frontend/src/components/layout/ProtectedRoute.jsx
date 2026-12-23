import { useSelector, useDispatch } from 'react-redux'
import { Link, Navigate, useLocation } from 'react-router-dom'
import { LoaderCircle, ShieldOff } from 'lucide-react'
import { clearUser, selectIsAuthenticated, selectIsLoading, selectUser } from '../../store/authSlice.js'
import { dangXuat } from '../../api/endpoints.js'
import { coQuyen, trangDauTien } from '../../lib/quyen.js'
import DoiMatKhauModal from '../common/DoiMatKhauModal.jsx'
import { EmptyState } from '../common/ui.jsx'

/**
 * Bảo vệ route: chưa đăng nhập (hoặc hết phiên, 401) -> /login?next=<trang đang xem>.
 * Trong khi đang kiểm tra session (isLoading), hiển thị màn chờ.
 * Tài khoản đang dùng mật khẩu tạm (phai_doi_mat_khau): chỉ hiện hộp đổi mật khẩu, chưa vào trang nào.
 */
export default function ProtectedRoute({ children }) {
  const isAuthenticated = useSelector(selectIsAuthenticated)
  const isLoading = useSelector(selectIsLoading)
  const user = useSelector(selectUser)
  const dispatch = useDispatch()
  const location = useLocation()

  if (isLoading) {
    return <div className="boot"><LoaderCircle size={20} className="spin" />Đang kiểm tra phiên đăng nhập…</div>
  }

  if (!isAuthenticated) {
    const next = location.pathname + location.search
    return <Navigate to={next === '/' ? '/login' : `/login?next=${encodeURIComponent(next)}`} replace />
  }

  if (user?.phai_doi_mat_khau) {
    const thoat = async () => {
      try { await dangXuat() } catch { /* vẫn xoá phiên phía giao diện */ }
      dispatch(clearUser())
    }
    return <div className="boot"><DoiMatKhauModal batBuoc onDangXuat={thoat} /></div>
  }

  return children
}

/**
 * Trang cần quyền (một trong các mã). Không có quyền (vd mở thẳng địa chỉ) -> thông báo, không gọi API của trang.
 */
export function RequireQuyen({ ma, children }) {
  const user = useSelector(selectUser)
  if (coQuyen(user, ...ma)) return children
  return (
    <div className="sg-card" style={{ maxWidth: 560, margin: '48px auto' }}>
      <EmptyState icon={ShieldOff} title="Bạn không có quyền xem trang này"
        text={`Tài khoản ${user?.ten_vai_tro ? `vai trò ${user.ten_vai_tro} ` : ''}không được dùng chức năng này. Cần quyền thì liên hệ quản trị.`}
        action={<Link className="btn btn-secondary btn-sm" to={trangDauTien(user)}>Về trang của tôi</Link>} />
    </div>
  )
}
