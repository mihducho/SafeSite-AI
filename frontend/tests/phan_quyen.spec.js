import { mkdirSync } from 'node:fs'
import { expect, test } from '@playwright/test'

// Kịch bản phân quyền (DA2): đăng nhập lần lượt 6 tài khoản demo (scripts/seed_demo.py --tai-khoan-demo, CHỈ trên CSDL
// demo / test), kiểm tra menu đúng ma trận quyền (DE_TAI_DO_AN.md mục 5), trang mở đầu tiên đúng vai trò, mở thẳng địa chỉ
// trang không có quyền -> báo không có quyền; không có lỗi JavaScript và không API nào trả lỗi (giao diện không gọi API
// mà vai trò không được dùng). Chỉ đọc dữ liệu.
// Chạy (PowerShell, backend chạy trên CSDL demo, cổng BẬT với nguồn hình có khung, ví dụ GATE_SOURCE là một video trong
// data/raw/cong_gia_v1/: tắt cổng thì /api/cong/anh-hien-tai trả 503 và test hỏng, như giao_dien.spec.js):
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test phan_quyen
// SAFEGATE_ANH=<thư mục> (tuỳ chọn): lưu ảnh chụp trang Tài khoản và menu của 3 vai trò (để vào runs/, không đưa vào git).

const PASSWORD = process.env.DEMO_PASSWORD
const ANH = process.env.SAFEGATE_ANH

// DA3 thêm 2 mục: Nhà thầu (nhóm Quản lý, quyền xem công nhân), Danh mục chứng chỉ (nhóm Hệ thống, quyền xem chứng chỉ)
const MENU_DAY_DU = ['Tổng quan', 'Màn hình cổng', 'Công nhân', 'Tổ đội', 'Nhà thầu', 'Lịch sử kiểm tra', 'Bảng công ngày',
  'Bảng công tháng', 'Việc cần xử lý']
const DM = 'Danh mục chứng chỉ'
// DA5 thêm nhóm An toàn ngay sau Màn hình cổng. Không ghi thẳng vào MENU_DAY_DU: tổ trưởng chỉ có Vi phạm, nhân sự không có mục nào
const AN_TOAN = ['Giám sát', 'Vi phạm']
// DA7 thêm 2 mục ngay sau Việc cần xử lý: Phân ca (ai xem được bảng công), Lễ, ngừng việc (quản trị, nhân sự)
const PC = 'Phân ca'
const NGAY_NGHI = 'Lễ, ngừng việc'
const themAnToan = (menu, muc = AN_TOAN) => menu.flatMap((m) => (m === 'Màn hình cổng' ? [m, ...muc] : [m]))

// [tài khoản, tên vai trò, trang mở đầu, menu, trang cấm (mở thẳng địa chỉ), trang để chụp menu]
const VAI_TRO = [
  ['quantri', 'Quản trị', '/', [...themAnToan(MENU_DAY_DU), PC, NGAY_NGHI, 'Ca làm', 'Cấu hình cổng', 'Tài khoản', DM, 'Nhật ký hệ thống'], null, '/'],
  ['chihuy', 'Ban chỉ huy', '/', [...themAnToan(MENU_DAY_DU), PC, DM], '/tai-khoan', '/'],
  // DA3 được duyệt: giám sát an toàn mở được Tổng quan (không có thẻ chấm công) và Việc cần xử lý (mục hồ sơ an toàn)
  ['giamsat', 'Giám sát an toàn', '/', ['Tổng quan', 'Màn hình cổng', ...AN_TOAN, 'Công nhân', 'Tổ đội', 'Nhà thầu', 'Việc cần xử lý', DM],
    '/bang-cong', '/'],
  ['totruong', 'Tổ trưởng', '/', [...themAnToan(MENU_DAY_DU, ['Vi phạm']), PC, DM], '/cau-hinh-cong', '/'],
  ['nhansu', 'Nhân sự', '/', [...MENU_DAY_DU, PC, NGAY_NGHI, DM], '/nhat-ky', '/'],
  ['baove', 'Bảo vệ', '/man-hinh-cong', ['Màn hình cổng', 'Lịch sử kiểm tra'], '/bang-cong', '/lich-su'],
]
const CHUP_MENU = new Set(['totruong', 'baove', 'nhansu'])

const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(cho_duyet|da_duyet|tu_choi|phep_cho_duyet|quan_tri|ban_chi_huy|giam_sat_an_toan|to_truong|nhan_su|bao_ve|KHONG_DAT|ghi_vao|ghi_ra|dang_lam|thieu_gio_ra|cham_cong\.xem|cong_nhan\.xem|chung_chi_het_han|thieu_chung_chi|kham_qua_han|ho_so_suc_khoe|xac_dinh_thoi_han|thu_hoi|hieu_luc|nguoi_la|nhan_ra_cong_nhan|khong_ro_mat|chua_cham_cong|co_mat_chua_cham_cong|bo_qua_chua_cham_cong|da_cham_cong|loai_vi_pham)\b/

test.beforeAll(() => {
  if (!PASSWORD) throw new Error('Đặt biến môi trường DEMO_PASSWORD (mật khẩu 6 tài khoản demo) trước khi chạy')
  if (ANH) mkdirSync(ANH, { recursive: true })
})

for (const [user, tenVaiTro, trangDau, menu, trangCam, trangMenu] of VAI_TRO) {
  test(`${tenVaiTro}: menu đúng ma trận, trang cấm báo không có quyền`, async ({ page }) => {
    const errors = []
    page.on('pageerror', (e) => errors.push(`JS: ${e.message}`))
    page.on('response', (r) => {
      const u = new URL(r.url())
      if (u.pathname.startsWith('/api/') && r.status() >= 400 && u.pathname !== '/api/toi') errors.push(`API ${r.status()} ${u.pathname}`)
    })

    await page.goto('/login')
    await page.locator('#username').fill(user)
    await page.locator('#password').fill(PASSWORD)
    await page.locator('form button[type=submit]').click()
    await expect(page).toHaveURL(new RegExp(`${trangDau === '/' ? '/$' : trangDau}`))

    // menu bên trái đúng ma trận quyền; thanh trên ghi vai trò (tổ trưởng: kèm tên tổ)
    await page.goto(trangMenu)
    await expect(page.locator('.sidebar__link .sidebar__label')).toHaveText(menu)
    await expect(page.locator('.user-btn__role')).toContainText(tenVaiTro)
    if (user === 'totruong') await expect(page.locator('.user-btn__role')).toContainText('Tổ cốp pha')
    if (ANH && CHUP_MENU.has(user)) {
      await page.waitForLoadState('networkidle').catch(() => {})
      await page.screenshot({ path: `${ANH}/menu_${user}.png`, clip: { x: 0, y: 0, width: 1400, height: 900 } })
    }

    // mở từng trang trong menu (trừ màn hình cổng): tiêu đề hiện, không lỗi, không mã kỹ thuật
    for (const ten of menu.filter((m) => m !== 'Màn hình cổng')) {
      await page.locator('.sidebar__link', { hasText: ten }).click()
      await expect(page.locator('.page-head h1').first()).toBeVisible()
      await page.waitForLoadState('networkidle').catch(() => {})
      const text = await page.locator('body').innerText()
      expect(text, `${user} ${ten}: emoji`).not.toMatch(EMOJI)
      expect(text, `${user} ${ten}: mã kỹ thuật`).not.toMatch(MA_KY_THUAT)
    }

    // mở thẳng địa chỉ trang không có quyền -> thông báo, trang đó không gọi API (không có 403 nào)
    if (trangCam) {
      await page.goto(trangCam)
      await expect(page.getByText('Bạn không có quyền xem trang này')).toBeVisible()
    }
    if (user === 'quantri' && ANH) {
      await page.goto('/tai-khoan')
      await expect(page.locator('table tbody tr').first()).toBeVisible()
      await page.waitForLoadState('networkidle').catch(() => {})
      await page.screenshot({ path: `${ANH}/trang_tai_khoan.png`, fullPage: true })
    }

    // màn hình cổng: mọi vai trò đều mở được
    await page.goto('/man-hinh-cong')
    await expect(page.locator('.gs-box')).toBeVisible()

    expect(errors, errors.join('\n')).toEqual([])
  })
}
