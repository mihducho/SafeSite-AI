import { useEffect } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useDispatch, useSelector } from 'react-redux'
import { useQueryClient } from '@tanstack/react-query'
import { setUser, clearUser, selectIsAuthenticated, selectUser } from './store/authSlice.js'
import { layThongTinToi } from './api/endpoints.js'
import { QUYEN_TRANG, coQuyen, trangDauTien } from './lib/quyen.js'

import DashboardLayout from './components/layout/DashboardLayout.jsx'
import ProtectedRoute, { RequireQuyen } from './components/layout/ProtectedRoute.jsx'
import ToastHost from './components/common/Toast.jsx'
import LoginPage from './pages/LoginPage.jsx'
import DashboardPage from './pages/DashboardPage.jsx'
import GateScreen from './pages/GateScreen.jsx'
import WorkerListPage from './pages/WorkerListPage.jsx'
import WorkerDetailPage from './pages/WorkerDetailPage.jsx'
import TeamPage from './pages/TeamPage.jsx'
import HistoryPage from './pages/HistoryPage.jsx'
import AttendancePage from './pages/AttendancePage.jsx'
import MonthlyAttendancePage from './pages/MonthlyAttendancePage.jsx'
import ShiftConfigPage from './pages/ShiftConfigPage.jsx'
import GateConfigPage from './pages/GateConfigPage.jsx'
import TodoPage from './pages/TodoPage.jsx'
import PhanCaPage from './pages/PhanCaPage.jsx'
import NgayNghiPage from './pages/NgayNghiPage.jsx'
import AccountsPage from './pages/AccountsPage.jsx'
import SystemLogPage from './pages/SystemLogPage.jsx'
import NhaThauPage from './pages/NhaThauPage.jsx'
import DanhMucChungChiPage from './pages/DanhMucChungChiPage.jsx'
import GiamSatPage from './pages/GiamSatPage.jsx'
import ViPhamPage from './pages/ViPhamPage.jsx'
import BienBanPage from './pages/BienBanPage.jsx'
import BienBanChiTietPage from './pages/BienBanChiTietPage.jsx'

/** Trang cần quyền theo lib/quyen.js (QUYEN_TRANG) */
const can = (path, el) => <RequireQuyen ma={QUYEN_TRANG[path]}>{el}</RequireQuyen>

/** "/": Tổng quan nếu được xem bảng công, không thì trang đầu tiên có quyền (vd bảo vệ -> màn hình cổng) */
function TrangChu() {
  const user = useSelector(selectUser)
  return coQuyen(user, ...QUYEN_TRANG['/']) ? <DashboardPage /> : <Navigate to={trangDauTien(user)} replace />
}

export default function App() {
  const dispatch = useDispatch()

  // Kiểm tra phiên đăng nhập (cookie session) khi ứng dụng khởi động
  useEffect(() => {
    layThongTinToi()
      .then((user) => dispatch(setUser(user)))
      .catch(() => dispatch(clearUser()))
  }, [dispatch])

  // Đăng xuất, hết phiên, bị khoá: bỏ dữ liệu đã tải, để người đăng nhập sau trong cùng tab không thấy dữ liệu của người trước
  const qc = useQueryClient()
  const daDangNhap = useSelector(selectIsAuthenticated)
  useEffect(() => { if (!daDangNhap) qc.clear() }, [daDangNhap, qc])

  return (
    <>
      <ToastHost />
      <Routes>
        {/* Công khai */}
        <Route path="/login" element={<LoginPage />} />

        {/* Màn hình cổng: toàn màn hình, không có thanh menu (mở trên màn hình đặt ở cổng) */}
        <Route path="/man-hinh-cong" element={<ProtectedRoute>{can('/man-hinh-cong', <GateScreen />)}</ProtectedRoute>} />

        {/* Cần đăng nhập, nằm trong DashboardLayout */}
        <Route path="/" element={<ProtectedRoute><DashboardLayout /></ProtectedRoute>}>
          <Route index element={<TrangChu />} />
          <Route path="cong-nhan" element={can('/cong-nhan', <WorkerListPage />)} />
          <Route path="cong-nhan/:id" element={can('/cong-nhan', <WorkerDetailPage />)} />
          <Route path="to-doi" element={can('/to-doi', <TeamPage />)} />
          <Route path="nha-thau" element={can('/nha-thau', <NhaThauPage />)} />
          <Route path="lich-su" element={can('/lich-su', <HistoryPage />)} />
          <Route path="bang-cong" element={can('/bang-cong', <AttendancePage />)} />
          <Route path="bang-cong-thang" element={can('/bang-cong-thang', <MonthlyAttendancePage />)} />
          <Route path="viec-can-xu-ly" element={can('/viec-can-xu-ly', <TodoPage />)} />
          <Route path="phan-ca" element={can('/phan-ca', <PhanCaPage />)} />
          <Route path="ngay-nghi" element={can('/ngay-nghi', <NgayNghiPage />)} />
          <Route path="cau-hinh-ca" element={can('/cau-hinh-ca', <ShiftConfigPage />)} />
          <Route path="cau-hinh-cong" element={can('/cau-hinh-cong', <GateConfigPage />)} />
          <Route path="tai-khoan" element={can('/tai-khoan', <AccountsPage />)} />
          <Route path="nhat-ky" element={can('/nhat-ky', <SystemLogPage />)} />
          <Route path="danh-muc-chung-chi" element={can('/danh-muc-chung-chi', <DanhMucChungChiPage />)} />
          <Route path="giam-sat" element={can('/giam-sat', <GiamSatPage />)} />
          <Route path="vi-pham/:id?" element={can('/vi-pham', <ViPhamPage />)} />
          <Route path="vi-pham/bien-ban" element={can('/vi-pham', <BienBanPage />)} />
          <Route path="vi-pham/bien-ban/:id" element={can('/vi-pham', <BienBanChiTietPage />)} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  )
}
