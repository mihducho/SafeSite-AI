import { forwardRef, useCallback, useEffect, useState } from 'react'
import { Outlet, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useSelector } from 'react-redux'
import { useQuery } from '@tanstack/react-query'
import { Dropdown } from 'react-bootstrap'
import {
  Award, Building2, CalendarClock, CalendarDays, CalendarOff, CalendarRange, Cctv, ChevronDown, Clock, Code2, History, KeyRound, LayoutDashboard,
  LifeBuoy, ListTodo, LogOut, MonitorPlay, PanelLeftClose, PanelLeftOpen, ScrollText, Settings2, TriangleAlert, UserCog, Users, UsersRound,
} from 'lucide-react'
import { selectUser } from '../../store/authSlice.js'
import { layViecCanXuLy } from '../../api/endpoints.js'
import { dangXuatMoiTab } from '../../lib/phien.js'
import { Q, QUYEN_TRANG, coQuyen } from '../../lib/quyen.js'
import DoiMatKhauModal from '../common/DoiMatKhauModal.jsx'
import ChuongThongBao from '../vipham/ChuongThongBao.jsx'
import ThongBaoViPham from '../vipham/ThongBaoViPham.jsx'
import { useSoChoXacMinh } from '../../hooks/useSoChoXacMinh.js'
import { useWebConfig } from '../../hooks/useWebConfig.js'
import { useGateStatus, useWsState } from '../../lib/events.js'
import { dongHo } from '../../lib/format.js'
import { trangThaiCong } from '../../lib/labels.js'
import { Logo, LogoMark } from '../common/Logo.jsx'

// Mỗi mục chỉ hiện khi tài khoản có quyền của trang (lib/quyen.js QUYEN_TRANG); nhóm không còn mục nào thì ẩn.
const NAV = [
  { group: 'Chính', items: [
    { to: '/', icon: LayoutDashboard, label: 'Tổng quan', end: true },
    { to: '/man-hinh-cong', icon: MonitorPlay, label: 'Màn hình cổng' },
  ] },
  { group: 'An toàn', items: [
    { to: '/giam-sat', icon: Cctv, label: 'Giám sát' },
    { to: '/vi-pham', icon: TriangleAlert, label: 'Vi phạm', badge: 'viPham' },
  ] },
  { group: 'Quản lý', items: [
    { to: '/cong-nhan', icon: Users, label: 'Công nhân' },
    { to: '/to-doi', icon: UsersRound, label: 'Tổ đội' },
    { to: '/nha-thau', icon: Building2, label: 'Nhà thầu' },
    { to: '/lich-su', icon: History, label: 'Lịch sử kiểm tra' },
  ] },
  { group: 'Chấm công', items: [
    { to: '/bang-cong', icon: CalendarDays, label: 'Bảng công ngày' },
    { to: '/bang-cong-thang', icon: CalendarRange, label: 'Bảng công tháng' },
    { to: '/viec-can-xu-ly', icon: ListTodo, label: 'Việc cần xử lý', badge: 'viec' },
    { to: '/phan-ca', icon: CalendarClock, label: 'Phân ca' },
    { to: '/ngay-nghi', icon: CalendarOff, label: 'Lễ, ngừng việc' },
    { to: '/cau-hinh-ca', icon: Clock, label: 'Ca làm' },
  ] },
  { group: 'Hệ thống', items: [
    { to: '/cau-hinh-cong', icon: Settings2, label: 'Cấu hình cổng' },
    { to: '/tai-khoan', icon: UserCog, label: 'Tài khoản' },
    { to: '/danh-muc-chung-chi', icon: Award, label: 'Danh mục chứng chỉ' },
    { to: '/nhat-ky', icon: ScrollText, label: 'Nhật ký hệ thống' },
  ] },
]

/** Menu theo quyền của tài khoản */
function navCua(user) {
  return NAV.map(({ group, items }) => ({ group, items: items.filter((it) => coQuyen(user, ...QUYEN_TRANG[it.to])) }))
    .filter(({ items }) => items.length > 0)
}

/** Tên trang + đường dẫn nhỏ cho thanh trên, theo địa chỉ đang mở */
function pageTitle(path) {
  if (/^\/cong-nhan\/\d+/.test(path)) return ['Chi tiết công nhân', 'Quản lý / Công nhân']
  if (path.startsWith('/vi-pham/bien-ban')) return ['Biên bản', 'An toàn / Vi phạm']
  for (const { group, items } of NAV) {
    for (const it of items) {
      if (path === it.to || (!it.end && path.startsWith(`${it.to}/`))) return [it.label, group]
    }
  }
  return ['SafeGate', '']
}

function GatePill() {
  const st = useGateStatus()
  const ws = useWsState()
  const [short, long, tone] = trangThaiCong(st, ws)
  return <span className={`gate-pill ${tone}`} title={long}><i />{short}</span>
}

function TopClock() {
  const { tz } = useWebConfig()
  const [now, setNow] = useState(() => dongHo(tz))
  useEffect(() => {
    const t = setInterval(() => setNow(dongHo(tz)), 1000)
    return () => clearInterval(t)
  }, [tz])
  return <span className="topbar__clock">{now.ngay} · {now.gio}</span>
}

const UserToggle = forwardRef(function UserToggle({ onClick, user }, ref) {
  const name = user?.full_name || user?.username || 'Người dùng'
  return (
    <button ref={ref} type="button" className="user-btn" onClick={(e) => { e.preventDefault(); onClick(e) }}>
      <span className="avatar" style={{ width: 26, height: 26, fontSize: 11.5 }}>
        {name.charAt(0).toUpperCase()}
      </span>
      <span className="d-none d-lg-inline-flex user-btn__text">
        <span>{name}</span>
        <span className="user-btn__role">{[user?.ten_vai_tro, user?.to?.ten].filter(Boolean).join(' · ')}</span>
      </span>
      <ChevronDown size={15} strokeWidth={1.5} className="muted" />
    </button>
  )
})

export default function DashboardLayout() {
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem('sg-sidebar') === 'thu-gon' } catch { return false }
  })
  const [mobileOpen, setMobileOpen] = useState(false)
  const [doiMk, setDoiMk] = useState(false)
  const user = useSelector(selectUser)
  const nav = navCua(user)
  const navigate = useNavigate()
  const location = useLocation()
  const [title, crumb] = pageTitle(location.pathname)
  // badge số việc cần xử lý trên menu (cùng khoá với trang Việc cần xử lý: xử lý xong là số tự giảm)
  // chỉ gọi khi có quyền xem trang đó (backend lọc mục theo quyền và tổ)
  const { data: viec } = useQuery({ queryKey: ['viec-can-xu-ly'], queryFn: layViecCanXuLy, refetchInterval: 60_000,
    enabled: coQuyen(user, ...QUYEN_TRANG['/viec-can-xu-ly']), meta: { silent: true } })
  const badges = { viec: [viec?.tong ?? 0, 'việc'], viPham: [useSoChoXacMinh(), 'vi phạm chờ xác minh'] }

  useEffect(() => { setMobileOpen(false) }, [location.pathname])   // đổi trang trên màn hình hẹp -> đóng menu
  useEffect(() => { document.title = `${title} · SafeGate` }, [title])

  const toggle = () => {
    if (window.innerWidth <= 900) { setMobileOpen((v) => !v); return }
    setCollapsed((v) => {
      try { localStorage.setItem('sg-sidebar', v ? 'mo-rong' : 'thu-gon') } catch { /* không lưu được: bỏ qua */ }
      return !v
    })
  }

  const handleLogout = useCallback(async () => {
    await dangXuatMoiTab()
    navigate('/login', { replace: true })
  }, [navigate])

  return (
    <div className={`app${collapsed ? ' collapsed' : ''}${mobileOpen ? ' mobile-open' : ''}`}>
      <div className="side-backdrop" onClick={() => setMobileOpen(false)} />
      <aside className="sidebar">
        <NavLink to="/" className="sidebar__brand" title="SafeGate">
          {collapsed ? <LogoMark size={30} /> : <Logo size={30} />}
        </NavLink>
        <nav className="sidebar__nav">
          {nav.map(({ group, items }) => (
            <div key={group}>
              <div className="sidebar__group">{group}</div>
              {items.map(({ to, icon: Icon, label, end, badge }) => {
                const [so, chu] = badges[badge] ?? [0]
                return (
                  <NavLink key={to} to={to} end={end} className="sidebar__link" title={collapsed ? label : undefined}>
                    <Icon size={16} strokeWidth={1.5} />
                    <span className="sidebar__label">{label}</span>
                    {so > 0 && <span className="sidebar__badge num" title={`${so} ${chu}`}>{so}</span>}
                  </NavLink>
                )
              })}
            </div>
          ))}
        </nav>
        {/* giao diện cũ và trang thử API: chỉ quản trị (backend trả 403 với vai trò khác) */}
        {user?.vai_tro === 'quan_tri' && (
          <div className="sidebar__foot">
            <a href="/cu/" title="Giao diện Jinja2 cũ, dùng khi giao diện này gặp sự cố"><LifeBuoy size={15} strokeWidth={1.5} /><span>Giao diện dự phòng</span></a>
            {coQuyen(user, Q.CAU_HINH) && <a href="/docs" target="_blank" rel="noreferrer" title="Thử API"><Code2 size={15} strokeWidth={1.5} /><span>API</span></a>}
          </div>
        )}
      </aside>

      <div className="main">
        <header className="topbar">
          <button className="btn btn-text btn-icon" onClick={toggle} aria-label="Thu gọn / mở rộng menu">
            {collapsed ? <PanelLeftOpen size={17} strokeWidth={1.5} /> : <PanelLeftClose size={17} strokeWidth={1.5} />}
          </button>
          <div className="topbar__title">
            <b>{title}</b>
            {crumb && <span className="topbar__crumb">{crumb}</span>}
          </div>
          <div className="topbar__right">
            <GatePill />
            <TopClock />
            {coQuyen(user, Q.VI_PHAM_XEM) && <ChuongThongBao />}
            <Dropdown align="end">
              <Dropdown.Toggle as={UserToggle} user={user} />
              <Dropdown.Menu>
                <div className="px-2 py-1 mb-1" style={{ borderBottom: '1px solid var(--line)' }}>
                  <div style={{ fontWeight: 600 }}>{user?.full_name || user?.username}</div>
                  <div className="small muted">{user?.ten_vai_tro || 'Tài khoản'} · {user?.username}</div>
                  {user?.to && <div className="small muted">{user.to.ten}</div>}
                </div>
                <Dropdown.Item as="button" onClick={() => setDoiMk(true)}><KeyRound size={15} strokeWidth={1.5} />Đổi mật khẩu</Dropdown.Item>
                <Dropdown.Item as="button" onClick={handleLogout}><LogOut size={15} strokeWidth={1.5} />Đăng xuất</Dropdown.Item>
              </Dropdown.Menu>
            </Dropdown>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
        {doiMk && <DoiMatKhauModal onClose={() => setDoiMk(false)} />}
        <ThongBaoViPham />
      </div>
    </div>
  )
}
