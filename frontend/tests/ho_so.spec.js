import { mkdirSync } from 'node:fs'
import { expect, test } from '@playwright/test'

// Kịch bản DA3 (hồ sơ an toàn, điều kiện vào làm; prompt_dai_tu/PROMPT_DA3_HO_SO_DIEU_KIEN.md mục 4): trang Nhà thầu, Danh
// mục chứng chỉ, cột Điều kiện ở danh sách công nhân, thẻ điều kiện + tab Hồ sơ an toàn / Sức khoẻ / Hợp đồng, Việc cần xử
// lý có nút "Mở hồ sơ an toàn", Tổng quan có số theo màu điều kiện, màn hình cổng có dải vàng. Không lỗi JavaScript, không
// API nào trả lỗi, không emoji, không mã kỹ thuật. Chỉ đọc dữ liệu (không lưu gì).
// Sau khi DA3 được duyệt: tab Đồ bảo hộ (mục 5), giám sát an toàn có Tổng quan (không có thẻ chấm công) và Việc cần xử
// lý; ban chỉ huy thấy mục chứng chỉ nhưng chỉ có nút "Xem".
// Chạy trên CSDL DEMO có hồ sơ mẫu DA3 (công nhân CN001 vàng, CN002 đỏ vì khám quá hạn, CN003 đỏ vì thẻ hết hạn), cổng BẬT
// với nguồn video trong data/raw/cong_gia_v1/:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test ho_so
// SAFEGATE_ANH=<thư mục> (tuỳ chọn): lưu ảnh chụp (để vào runs/, không đưa vào git). Màn hình cổng: luồng hình bị làm mờ
// trước khi chụp. Dải vàng dùng một sự kiện lượt GIẢ gửi qua WebSocket (routeWebSocket, kết nối thật vẫn nối tới máy chủ):
// lượt thật cần khuôn mặt đã đăng ký, CSDL demo không có mẫu khuôn mặt. Luồng ghi công thật đã kiểm ở test H12-H15.

const PASSWORD = process.env.DEMO_PASSWORD
const ANH = process.env.SAFEGATE_ANH

const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(chung_chi_het_han|thieu_chung_chi|chung_chi_sap_het_han|kham_qua_han|kham_khong_du|kham_sap_den_han|hop_dong_het_han|hop_dong_sap_het_han|ho_so_suc_khoe|xac_dinh_thoi_han|khong_xac_dinh_thoi_han|thu_hoi|hieu_luc|khong_du|canh_bao_dieu_kien|khong_du_dieu_kien|ghi_vao|dang_lam|bao_ho_den_han_thay|ao_phan_quang|day_dai_an_toan|gang_tay|da_thay|sap_den_han|qua_han|khong_han)\b/

test.beforeAll(() => {
  if (!PASSWORD) throw new Error('Đặt biến môi trường DEMO_PASSWORD (mật khẩu tài khoản demo) trước khi chạy')
  if (ANH) mkdirSync(ANH, { recursive: true })
})

function theoDoiLoi(page) {
  const errors = []
  page.on('pageerror', (e) => errors.push(`JS: ${e.message}`))
  page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
  page.on('response', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/') && r.status() >= 400 && u.pathname !== '/api/toi') errors.push(`API ${r.status()} ${u.pathname}`)
  })
  return errors
}

async function dangNhap(page, user) {
  await page.goto('/login')
  await page.locator('#username').fill(user)
  await page.locator('#password').fill(PASSWORD)
  await page.locator('form button[type=submit]').click()
  await expect(page.locator('.sidebar, .gs-box').first()).toBeVisible()
}

async function sach(page, ten) {
  await page.waitForLoadState('networkidle').catch(() => {})
  const text = await page.locator('body').innerText()
  expect(text, `${ten}: emoji`).not.toMatch(EMOJI)
  expect(text, `${ten}: mã kỹ thuật`).not.toMatch(MA_KY_THUAT)
}

async function chup(page, ten, opts = {}) {
  if (!ANH) return
  await page.waitForLoadState('networkidle').catch(() => {})
  await page.screenshot({ path: `${ANH}/${ten}.png`, ...opts })
}

test('Nhân sự: nhà thầu, danh mục, cột điều kiện, tab hồ sơ, việc cần xử lý, tổng quan', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)

  await page.goto('/nha-thau')
  await expect(page.locator('.page-head h1')).toHaveText('Nhà thầu')
  await expect(page.locator('table tbody tr')).not.toHaveCount(0)
  await sach(page, '/nha-thau')

  await page.goto('/danh-muc-chung-chi')
  await expect(page.locator('.page-head h1')).toHaveText('Danh mục chứng chỉ')
  await expect(page.getByText('cần đối chiếu văn bản gốc').first()).toBeVisible()
  await expect(page.locator('table tbody tr')).toHaveCount(2)
  await sach(page, '/danh-muc-chung-chi')

  // danh sách công nhân: cột Điều kiện, nhãn theo màu, lọc "Chưa đủ điều kiện"
  await page.goto('/cong-nhan')
  await expect(page.locator('table thead th', { hasText: 'Điều kiện' })).toBeVisible()
  await expect(page.locator('table tbody .pill', { hasText: 'Sắp hết hạn' })).toHaveCount(1)
  await expect(page.locator('table tbody .pill', { hasText: 'Chưa đủ điều kiện' })).toHaveCount(2)
  await expect(page.getByText('Khám sức khoẻ quá hạn').first()).toBeVisible()   // nhân sự xem được chi tiết sức khoẻ
  await sach(page, '/cong-nhan')
  await chup(page, 'danh_sach_cong_nhan_dieu_kien')
  await page.getByLabel('Điều kiện vào làm').selectOption('do')
  await expect(page.locator('table tbody tr.clickable')).toHaveCount(2)

  // chi tiết: mở thẳng tab Hồ sơ an toàn (như nút ở Việc cần xử lý), thẻ điều kiện, tab Sức khoẻ, Hợp đồng
  await page.goto('/cong-nhan?q=CN001')
  await page.locator('table tbody tr.clickable').first().click()
  await expect(page).toHaveURL(/\/cong-nhan\/\d+/)
  const id = page.url().match(/\/cong-nhan\/(\d+)/)[1]
  await page.goto(`/cong-nhan/${id}?tab=ho-so-an-toan`)
  await expect(page.getByRole('tab', { name: /Hồ sơ an toàn/ })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByText('Thẻ an toàn nhóm 3 còn').first()).toBeVisible()        // thẻ điều kiện (vàng)
  await expect(page.locator('.sg-table tbody tr', { hasText: 'nhóm 3' })).toHaveCount(1)
  await sach(page, 'tab Hồ sơ an toàn')
  await chup(page, 'tab_ho_so_an_toan', { fullPage: true })
  await page.getByRole('tab', { name: /Sức khoẻ/ }).click()
  await expect(page.getByText('Dữ liệu sức khoẻ là dữ liệu nhạy cảm')).toBeVisible()
  await expect(page.locator('.sg-table tbody tr')).toHaveCount(1)
  await sach(page, 'tab Sức khoẻ')
  await page.getByRole('tab', { name: /Hợp đồng/ }).click()
  await expect(page.locator('.sg-table tbody tr', { hasText: 'Đang hiệu lực' })).toHaveCount(1)
  await sach(page, 'tab Hợp đồng')
  // Đồ bảo hộ (mục 5): lần cũ của cùng món "Đã thay", áo phản quang còn 8 ngày, giày không theo dõi hạn
  await page.getByRole('tab', { name: /Đồ bảo hộ/ }).click()
  await expect(page.locator('.sg-table tbody tr')).toHaveCount(4)
  await expect(page.locator('.sg-table tbody .pill', { hasText: 'Đã thay' })).toHaveCount(1)
  await expect(page.locator('.sg-table tbody .pill', { hasText: 'Còn 8 ngày' })).toHaveCount(1)
  await expect(page.locator('.sg-table tbody .pill', { hasText: 'Không theo dõi hạn' })).toHaveCount(1)
  await page.getByRole('button', { name: /Cấp phát/ }).click()
  await expect(page.locator('.modal')).toContainText('Cấp phát đồ bảo hộ')
  await expect(page.locator('#bh-mon option')).toHaveCount(6)
  await sach(page, 'hộp cấp phát')
  await page.locator('.modal').getByRole('button', { name: 'Huỷ' }).click()
  await sach(page, 'tab Đồ bảo hộ')
  await chup(page, 'tab_do_bao_ho', { fullPage: true })
  await page.getByRole('tab', { name: /Hồ sơ an toàn/ }).click()
  await page.locator('.sg-table tbody .row-menu-btn').first().click()
  await page.locator('.dropdown-item', { hasText: 'Sửa' }).click()
  await expect(page.locator('.modal')).toContainText('Sửa chứng chỉ')
  await page.locator('.modal').getByRole('button', { name: 'Huỷ' }).click()

  // Việc cần xử lý: mục hồ sơ, nút mở đúng tab
  await page.goto('/viec-can-xu-ly')
  await expect(page.getByRole('button', { name: /Mở hồ sơ an toàn/ }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: /Mở hồ sơ sức khoẻ/ })).toHaveCount(1)
  await sach(page, '/viec-can-xu-ly')
  await chup(page, 'viec_can_xu_ly_ho_so', { fullPage: true })
  await expect(page.getByRole('button', { name: /Mở đồ bảo hộ/ })).toHaveCount(2)  // áo phản quang An, dây đai Cường
  await page.getByRole('button', { name: /Mở đồ bảo hộ/ }).first().click()
  await expect(page).toHaveURL(/tab=bao-ho/)
  await expect(page.getByRole('tab', { name: /Đồ bảo hộ/ })).toHaveAttribute('aria-selected', 'true')
  await page.goto('/viec-can-xu-ly')
  await page.getByRole('button', { name: /Mở hồ sơ an toàn/ }).first().click()
  await expect(page).toHaveURL(/tab=ho-so-an-toan/)
  await expect(page.getByRole('tab', { name: /Hồ sơ an toàn/ })).toHaveAttribute('aria-selected', 'true')

  // Tổng quan: số theo màu điều kiện, danh sách sắp hết hạn
  await page.goto('/')
  await expect(page.getByText('Điều kiện vào làm hôm nay')).toBeVisible()
  await expect(page.getByText('Sắp hết hạn').first()).toBeVisible()
  await sach(page, '/')

  expect(errors, errors.join('\n')).toEqual([])
})

test('Ban chỉ huy: không có tab Sức khoẻ, lý do sức khoẻ ở dạng chung', async ({ page }) => {
  await dangNhap(page, 'chihuy')
  const errors = theoDoiLoi(page)
  await page.goto('/cong-nhan')
  await expect(page.locator('table thead th', { hasText: 'Điều kiện' })).toBeVisible()
  await expect(page.getByText('Hồ sơ sức khoẻ cần cập nhật').first()).toBeVisible()
  await expect(page.getByText('Khám sức khoẻ quá hạn')).toHaveCount(0)
  await sach(page, '/cong-nhan (ban chỉ huy)')
  await page.goto('/cong-nhan?q=CN002')
  await page.locator('table tbody tr.clickable').first().click()
  await expect(page.getByRole('tab', { name: /Hồ sơ an toàn/ })).toBeVisible()
  await expect(page.getByRole('tab', { name: /Sức khoẻ/ })).toHaveCount(0)
  await expect(page.getByRole('tab', { name: /Hợp đồng/ })).toHaveCount(0)
  await expect(page.getByText('Hồ sơ sức khoẻ cần cập nhật').first()).toBeVisible()
  await sach(page, 'chi tiết (ban chỉ huy)')
  await page.getByRole('tab', { name: /Đồ bảo hộ/ }).click()
  await expect(page.getByRole('button', { name: /Cấp phát/ })).toHaveCount(0)              // chỉ xem
  // Việc cần xử lý: mục chứng chỉ, đồ bảo hộ (nút "Xem"), không có mục sức khoẻ
  await page.goto('/viec-can-xu-ly')
  await expect(page.getByRole('button', { name: /Xem hồ sơ an toàn/ }).first()).toBeVisible()
  await expect(page.getByRole('button', { name: /Xem đồ bảo hộ/ })).toHaveCount(2)
  await expect(page.getByRole('button', { name: /Mở hồ sơ an toàn/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /sức khoẻ/ })).toHaveCount(0)
  await sach(page, '/viec-can-xu-ly (ban chỉ huy)')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Giám sát an toàn: tổng quan không có thẻ chấm công, việc cần xử lý, hồ sơ an toàn', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const errors = theoDoiLoi(page)
  await page.goto('/')
  await expect(page.getByText('Điều kiện vào làm hôm nay')).toBeVisible()
  await expect(page.getByText('Công nhân đang làm').first()).toBeVisible()
  await expect(page.getByText('Trạng thái cổng')).toBeVisible()
  for (const the of ['Đã vào hôm nay', 'Đang có mặt', 'Lượt kiểm tra theo giờ hôm nay', 'Lượt kiểm tra mới nhất', 'Lượt gần nhất']) {
    await expect(page.getByText(the, { exact: true })).toHaveCount(0)
  }
  await sach(page, '/ (giám sát)')
  await chup(page, 'tong_quan_giam_sat')
  await page.goto('/viec-can-xu-ly')
  await expect(page.getByRole('button', { name: /Mở hồ sơ an toàn/ }).first()).toBeVisible()  // giám sát sửa được
  await expect(page.getByRole('button', { name: /Mở đồ bảo hộ/ })).toHaveCount(2)
  await expect(page.getByRole('button', { name: /sức khoẻ/ })).toHaveCount(0)
  await expect(page.getByRole('button', { name: /Nhập giờ ra|Thêm phép|Duyệt/ })).toHaveCount(0)
  await sach(page, '/viec-can-xu-ly (giám sát)')
  await page.goto('/cong-nhan?q=CN003')
  await page.locator('table tbody tr.clickable').first().click()
  await expect(page.getByRole('tab', { name: /Hồ sơ an toàn/ })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('button', { name: /Thêm chứng chỉ/ })).toBeVisible()      // giám sát sửa được chứng chỉ
  await expect(page.locator('.sg-table tbody .pill', { hasText: 'Hết hạn' })).toHaveCount(1)
  await sach(page, 'chi tiết (giám sát)')
  expect(errors, errors.join('\n')).toEqual([])
})

// Sự kiện lượt GIẢ (không phải dữ liệu thật, không ảnh): đã ghi giờ vào nhưng hồ sơ sắp hết hạn -> dải vàng;
// bị chặn vì hồ sơ (chế độ chặn) -> ô đỏ, câu chung, nhãn "Không ghi công".
const luotGia = (id, them) => ({
  loai: 'luot', id, mau: 'xanh', thong_bao: 'Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:02', thong_bao_phu: null,
  cong_nhan: { id: 1, ma: 'CN001', ten: 'Nguyễn Văn An' }, hanh_dong: 'ghi_vao', huong: 'vao', ly_do_ghi: null, gio: '07:02',
  thoi_diem: new Date().toISOString(), ket_qua: 'KHONG_KIEM_TRA', thieu: [], trang_thai_mat: 'DA_NHAN_RA', diem: 0.6, anh: null,
  ghi_cong: true, vao_lai: false, som_co_phep: false, canh_bao_dieu_kien: false, mau_dieu_kien: 'xanh', ...them,
})

test('Màn hình cổng: dải vàng hồ sơ an toàn, câu chặn không lộ sức khoẻ', async ({ page }) => {
  let ws = null
  // kết nối thật vẫn tới máy chủ (trạng thái cổng thật); lượt thật của video bị giữ lại trong test này để ô kết quả chỉ
  // hiện lượt giả (video không có người đã đăng ký khuôn mặt, lượt thật là "chưa nhận diện được")
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    const server = route.connectToServer()
    server.onMessage((m) => {
      try { if (JSON.parse(m).loai === 'luot') return } catch { /* không phải JSON: chuyển nguyên */ }
      route.send(m)
    })
    ws = route
  })
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  await page.goto('/man-hinh-cong')
  await expect(page.locator('.gs-box')).toBeVisible()
  await expect.poll(() => ws !== null).toBe(true)
  await expect(page.locator('.gs-status')).not.toHaveText(/Đang kết nối/, { timeout: 10_000 })

  ws.send(JSON.stringify(luotGia(900001, {
    thong_bao_phu: 'Thẻ an toàn nhóm 3 còn 12 ngày (hết hạn 04/01/2027)', canh_bao_dieu_kien: true, mau_dieu_kien: 'vang',
  })))
  await expect(page.locator('.gs-band')).toContainText('Thẻ an toàn nhóm 3 còn 12 ngày')
  await expect(page.locator('.gs-band')).toContainText('Hồ sơ an toàn')
  await expect(page.locator('.gs-warn')).toHaveCount(0)
  await sach(page, 'màn hình cổng (dải vàng)')
  if (ANH) {
    await page.addStyleTag({ content: '.gs-viewport, .gs-cam, .gs-photo { filter: blur(28px) !important; }' })
    await chup(page, 'man_hinh_cong_dai_vang')
  }

  ws.send(JSON.stringify(luotGia(900002, {
    mau: 'do', thong_bao: 'Nguyễn Văn An: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công', hanh_dong: 'khong_ghi',
    ly_do_ghi: 'khong_du_dieu_kien', ghi_cong: false, mau_dieu_kien: 'do',
  })))
  await expect(page.locator('.gs-box')).toContainText('Hồ sơ an toàn chưa đủ, mời gặp cán bộ')
  await expect(page.locator('.gs-box')).toContainText('Không ghi công')
  await expect(page.locator('.gs-band')).toHaveCount(0)
  await sach(page, 'màn hình cổng (bị chặn)')
  expect(errors, errors.join('\n')).toEqual([])
})
