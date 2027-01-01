import { expect, test } from '@playwright/test'

// Kịch bản DA6 bước 2: ghi vi phạm bằng tay (có ảnh), xác minh một và nhiều vi phạm, sửa người, mở lại, số chờ trên menu, quyền 6 vai trò.
// Chạy như giam_sat.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo và ít nhất 2 công nhân, cổng khác 8000, cổng BẬT với nguồn là
// một video:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test xu_ly_vi_pham
// CÓ GHI vào CSDL: mỗi lần chạy thêm vài vi phạm ghi bằng tay (mô tả bắt đầu bằng "Playwright"). Không chạy trên CSDL thật.
// Ghi tay, xác minh nhiều, mở lại, quyền: máy chủ thật. Sửa người, người khác xử lý trước (409), chọn cả trang, cỡ màn hình: danh sách giả
// (page.route), vì vi phạm do camera phát hiện không tạo được qua API.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(cho_xac_minh|bao_nham|sua_nguoi|mo_lai|dang_thay|hanh_dong|ghi_tay|hut_thuoc|khong_day_an_toan|vao_khu_vuc_cam|dung_may_sai|ruou_bia|thieu_do_khac|khong_kem|da_gop|thieu_bao_ho|nguoi_la|hardhat|vest|du_do|chua_ro|da_xac_dinh|undefined|null|NaN|Invalid Date)\b/

test.beforeAll(() => {
  if (!PASSWORD) throw new Error('Đặt biến môi trường DEMO_PASSWORD (mật khẩu 6 tài khoản demo) trước khi chạy')
})

async function dangNhap(page, user) {
  await page.context().clearCookies()
  await page.goto('/login')
  await page.locator('#username').fill(user)
  await page.locator('#password').fill(PASSWORD)
  await page.locator('form button[type=submit]').click()
  await expect(page.locator('.sidebar, .gs-box').first()).toBeVisible()
}

function theoDoiLoi(page) {
  const errors = []
  page.on('pageerror', (e) => errors.push(`JS: ${e.message}`))
  page.on('response', (r) => {
    const u = new URL(r.url())
    if (u.pathname.startsWith('/api/') && r.status() >= 400 && u.pathname !== '/api/toi') errors.push(`API ${r.status()} ${u.pathname}`)
  })
  return errors
}

async function sach(page, ten) {
  const text = await page.locator('body').innerText()
  expect(text, `${ten}: emoji`).not.toMatch(EMOJI)
  expect(text, `${ten}: mã kỹ thuật`).not.toMatch(MA_KY_THUAT)
}

// ─── máy chủ thật ───
const hop = (page) => page.locator('.modal').last()
const toast = (page) => page.locator('.toast-item')
const menuCho = async (page) => Number(await page.locator('.sidebar__link', { hasText: 'Vi phạm' }).locator('.sidebar__badge').textContent({ timeout: 1000 }).catch(() => 0))
const soCho = async (page) => (await (await page.request.get('/api/vi-pham/cho-xac-minh')).json()).so
const congNhan = async (page) => (await (await page.request.get('/api/cong-nhan?trang_thai=dang_lam')).json()).ds

/** Ảnh JPG thật, vẽ ngay trong trình duyệt */
async function anhThu(page) {
  const b64 = await page.evaluate(() => {
    const c = Object.assign(document.createElement('canvas'), { width: 800, height: 600 })
    const g = c.getContext('2d')
    g.fillStyle = '#446688'; g.fillRect(0, 0, 800, 600)
    g.fillStyle = '#EEAA33'; g.fillRect(300, 150, 200, 380)
    return c.toDataURL('image/jpeg', 0.9).split(',')[1]
  })
  return { name: 'IMG_0001.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(b64, 'base64') }
}

let dem = 0
const moTaRieng = () => `Playwright ${Date.now().toString(36)}-${dem += 1}`   // mỗi vi phạm một mô tả: máy chủ từ chối vi phạm ghi trùng

/** n vi phạm đang chờ xác minh: quản trị ghi bằng tay rồi mở lại -> [{ id, mo_ta, cong_nhan }]. Phải đang đăng nhập quantri */
async function taoVuViecCho(page, n) {
  const [w] = await congNhan(page)
  const luc = await page.evaluate(() => new Date(Date.now() - 5 * 60_000).toLocaleString('sv-SE', { timeZone: 'Asia/Ho_Chi_Minh' }).slice(0, 16).replace(' ', 'T'))
  const ds = []
  for (let i = 0; i < n; i += 1) {
    const r = await page.request.post('/api/vi-pham/ghi-tay', { multipart: { loai: 'hut_thuoc', worker_id: String(w.id), luc, mo_ta: moTaRieng() } })
    expect(r.status()).toBe(201)
    ds.push(await r.json())
  }
  const r = await page.request.post('/api/vi-pham/xac-minh', { data: { ids: ds.map((e) => e.id), hanh_dong: 'mo_lai', ly_do: 'Tạo dữ liệu thử' } })
  expect(r.status()).toBe(200)
  await page.waitForTimeout(1100)   // giờ chỉ tính đến giây: xác minh cùng giây với lúc ghi thì trang coi như chưa ai xử lý lại
  return ds
}
const oChon = (page, id) => page.locator('.sg-table').getByRole('checkbox', { name: new RegExp(`số ${id}$`) })

test('Ghi vi phạm: kiểm tra từng ô, kèm ảnh, xong thì mở xem được và là vi phạm đúng', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  await page.goto('/vi-pham')
  const truoc = await soCho(page)
  const [w] = await congNhan(page)
  await page.getByRole('button', { name: 'Ghi vi phạm' }).click()
  const h = hop(page)
  const luu = h.getByRole('button', { name: 'Ghi vi phạm' })
  await expect(h).toContainText('Chỉ chụp người vi phạm, không để lọt mặt người khác vào ảnh.')
  await expect(h.getByLabel('Loại vi phạm').locator('option')).toHaveText(['Chọn loại vi phạm', 'Hút thuốc sai nơi quy định', 'Không đeo dây an toàn khi làm trên cao',
    'Vào khu vực cấm hoặc nguy hiểm', 'Dùng máy, thiết bị khi chưa được phép hoặc sai cách', 'Uống rượu bia trong giờ làm',
    'Thiếu đồ bảo hộ khác (giày, găng tay, kính)', 'Vi phạm khác'])
  await luu.click()
  await expect(h).toContainText('Chọn loại vi phạm.')
  await h.getByLabel('Loại vi phạm').selectOption({ label: 'Vi phạm khác' })
  await luu.click()
  await expect(h).toContainText('Chọn công nhân vi phạm.')
  await h.getByLabel('Công nhân vi phạm').selectOption(String(w.id))
  await luu.click()
  await expect(h).toContainText('Chọn vi phạm khác thì phải ghi mô tả.')
  await sach(page, 'hộp ghi vi phạm')

  // máy chủ từ chối: câu của máy chủ hiện trong hộp, những gì đã nhập còn nguyên
  const moTa = moTaRieng()
  await h.getByLabel(/^Mô tả/).fill(moTa)
  await h.locator('#gt-ngay').evaluate((o) => o.removeAttribute('max'))
  await h.locator('#gt-ngay').fill('2099-01-01')
  await luu.click()
  await expect(h.getByRole('alert')).toHaveText('Thời điểm vi phạm không được ở tương lai')
  await expect(h.getByLabel(/^Mô tả/)).toHaveValue(moTa)

  const errors = theoDoiLoi(page)
  await h.locator('#gt-ngay').fill(await page.evaluate(() => new Date(Date.now() - 86_400_000).toLocaleDateString('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' })))
  await h.locator('#gt-gio').fill('09:15')
  await h.getByLabel('Loại vi phạm').selectOption({ label: 'Hút thuốc sai nơi quy định' })
  await h.getByLabel('Ảnh vi phạm').setInputFiles(await anhThu(page))
  await expect(h.getByAltText('Ảnh đã chọn')).toBeVisible()
  await luu.click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await expect(toast(page)).toContainText(/Đã ghi vi phạm số \d+/)
  await toast(page).locator('.toast-item__mo').click()

  await expect(page).toHaveURL(/\/vi-pham\/\d+/)
  await expect(h.locator('.modal-title')).toHaveText(/^Vi phạm lúc 09:15, \d\d\/\d\d\/\d{4}$/)
  await expect(h).toContainText(w.full_name)
  await expect(h).toContainText('Hút thuốc sai nơi quy định')
  await expect(h.locator('.kv')).toContainText(new RegExp(`Trạng thái\\s*Đúng vi phạm.*Lúc vi phạm\\s*09:15.*Mô tả\\s*${moTa}.*Người ghi\\s*Giám sát demo`, 's'))
  await expect(h.locator('.kv')).not.toContainText(/Người xác minh|Camera|Kéo dài|Vì sao kết thúc/)
  await expect(h).toContainText('Vi phạm ghi bằng tay nên không có clip.')
  await expect.poll(() => h.getByAltText('Ảnh minh chứng').evaluate((o) => [o.naturalWidth, o.naturalHeight])).toEqual([800, 600])
  await expect(h.getByRole('button', { name: 'Báo nhầm' })).toBeVisible()          // ghi nhầm thì còn sửa được
  await expect(h.getByRole('button', { name: /^(Đúng|Sửa người|Mở lại)$/ })).toHaveCount(0)
  await sach(page, 'chi tiết ghi tay')
  await h.locator('.btn-close').click()
  await page.getByRole('button', { name: 'Hôm qua' }).click()
  const dong = page.locator('.sg-table tbody tr.clickable', { hasText: 'Ghi bằng tay' }).first()
  await expect(dong).toContainText(/09:15.*Hút thuốc sai nơi quy định.*Ghi bằng tay.*Đúng vi phạm/s)
  await sach(page, 'bảng có vi phạm ghi tay')
  expect(await soCho(page)).toBe(truoc)                                            // không phải xác minh lại
  expect(errors, errors.join('\n')).toEqual([])
})

test('Xác minh nhiều: lọc nhanh Chờ xác minh, Đúng, Báo nhầm bắt buộc lý do, số chờ trên menu giảm theo', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const ds = await taoVuViecCho(page, 4)
  await dangNhap(page, 'giamsat')
  const errors = theoDoiLoi(page)
  const dau = await soCho(page)
  expect(dau).toBeGreaterThanOrEqual(4)
  await page.goto('/vi-pham')
  await expect.poll(() => menuCho(page)).toBe(dau)
  const loc = page.getByRole('button', { name: /^Chờ xác minh/ })
  await expect(loc).toHaveText(`Chờ xác minh (${dau})`)
  await page.getByLabel('Món thiếu').selectOption({ label: 'Thiếu áo phản quang' })   // lọc nhanh bỏ mọi bộ lọc khác
  await loc.click()
  await expect(page).toHaveURL(/\/vi-pham\?ngay=&trang_thai=cho_xac_minh$/)
  await expect(loc).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('.page-head')).toContainText(`${dau} vi phạm · mọi ngày`)

  const thanh = page.getByRole('region', { name: 'Xử lý các vi phạm đã chọn' })
  await expect(thanh).toHaveCount(0)
  for (const e of ds.slice(0, 2)) await oChon(page, e.id).check()
  await expect(page).toHaveURL(/\/vi-pham\?/)                                      // bấm ô chọn không mở chi tiết
  await expect(thanh).toContainText('Đã chọn 2 vi phạm')
  await expect(thanh.getByRole('button', { name: 'Sửa người' })).toBeDisabled()    // ghi tay thì không sửa người
  await thanh.getByRole('button', { name: 'Đúng' }).click()
  await expect(hop(page)).toContainText('Xác nhận 2 vi phạm là đúng?')
  await hop(page).getByRole('button', { name: 'Huỷ' }).click()
  await expect(thanh).toContainText('Đã chọn 2 vi phạm')
  await thanh.getByRole('button', { name: 'Đúng' }).click()
  await hop(page).getByRole('button', { name: 'Xác nhận đúng' }).click()
  await expect(toast(page)).toContainText('Đã xác nhận 2 vi phạm là đúng')
  await expect(thanh).toHaveCount(0)
  await expect(loc).toHaveText(`Chờ xác minh (${dau - 2})`)
  await expect.poll(() => menuCho(page)).toBe(dau - 2)
  for (const e of ds.slice(0, 2)) await expect(oChon(page, e.id)).toHaveCount(0)

  for (const e of ds.slice(2)) await oChon(page, e.id).check()
  await thanh.getByRole('button', { name: 'Báo nhầm' }).click()
  await expect(hop(page)).toContainText('Đánh dấu 2 vi phạm là báo nhầm?')
  await hop(page).getByRole('button', { name: 'Báo nhầm' }).click()
  await expect(hop(page)).toContainText('Bắt buộc ghi lý do')
  await hop(page).locator('textarea').fill('Thử của Playwright')
  await hop(page).getByRole('button', { name: 'Báo nhầm' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await expect(loc).toHaveText(`Chờ xác minh (${dau - 4})`)
  await sach(page, 'danh sách chờ')

  // chi tiết của vi phạm vừa báo nhầm: ai, lúc nào, vì sao; giám sát không mở lại được
  await page.goto(`/vi-pham/${ds[2].id}`)
  await expect(hop(page).locator('.kv')).toContainText(/Trạng thái\s*Báo nhầm.*Người xác minh\s*Giám sát demo.*Lý do báo nhầm\s*Thử của Playwright/s)
  await expect(hop(page).locator('.modal-footer')).toHaveCount(0)
  await sach(page, 'chi tiết báo nhầm')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Mở lại: chỉ quản trị, bắt buộc lý do, vi phạm về Chờ xác minh rồi xác nhận Đúng ngay trong chi tiết', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const [e] = await taoVuViecCho(page, 1)
  const dau = await soCho(page)
  await page.goto(`/vi-pham/${e.id}`)
  const h = page.locator('.modal').first()
  const nut = (ten) => h.locator('.modal-footer').getByRole('button', { name: ten, exact: true })
  await expect(h.locator('.kv')).toContainText(/Trạng thái\s*Chờ xác minh.*Lý do mở lại\s*Tạo dữ liệu thử/s)
  await nut('Đúng').click()                                                        // một vi phạm: không hỏi lại
  await expect(toast(page)).toContainText('Đã xác nhận vi phạm là đúng')
  await expect(h.locator('.kv')).toContainText(/Trạng thái\s*Đúng vi phạm.*Người xác minh\s*Quản trị demo/s)
  await expect(nut('Đúng')).toHaveCount(0)
  await expect.poll(() => menuCho(page)).toBe(dau - 1)

  await nut('Mở lại').click()
  await hop(page).getByRole('button', { name: 'Mở lại' }).click()
  await expect(hop(page)).toContainText('Bắt buộc ghi lý do')
  await hop(page).locator('textarea').fill('Bấm nhầm')
  await hop(page).getByRole('button', { name: 'Mở lại' }).click()
  await expect(h.locator('.kv')).toContainText(/Trạng thái\s*Chờ xác minh.*Lý do mở lại\s*Bấm nhầm/s)
  await expect(h.locator('.kv')).not.toContainText('Người xác minh')
  await expect.poll(() => menuCho(page)).toBe(dau)
  await nut('Đúng').click()                                                        // trả số chờ về như trước khi chạy
  await expect(nut('Đúng')).toHaveCount(0)
})

test('Hai người cùng xử lý một vi phạm: người sau thấy câu báo, không ghi đè', async ({ page, browser }) => {
  await dangNhap(page, 'quantri')
  const [e] = await taoVuViecCho(page, 1)
  await page.goto(`/vi-pham/${e.id}`)
  const h = page.locator('.modal').first()
  await h.locator('.modal-footer').getByRole('button', { name: 'Báo nhầm' }).click()
  await hop(page).locator('textarea').fill('Tôi thấy là nhầm')                     // hộp đang mở, chưa bấm

  const khac = await browser.newContext()
  const p2 = await khac.newPage()
  await dangNhap(p2, 'giamsat')
  expect((await p2.request.post('/api/vi-pham/xac-minh', { data: { ids: [e.id], hanh_dong: 'dung' } })).status()).toBe(200)
  await khac.close()

  await expect(h.locator('.kv')).toContainText('Đúng vi phạm')                     // chi tiết tự làm mới bên dưới
  await hop(page).getByRole('button', { name: 'Báo nhầm' }).click()
  await expect(hop(page)).toContainText(new RegExp(`Vi phạm số ${e.id} đã được Giám sát demo xử lý lúc .*: Đúng vi phạm\\. Chưa thay đổi gì`))
  await hop(page).getByRole('button', { name: 'Huỷ' }).click()
  await expect(h.locator('.kv')).toContainText(/Đúng vi phạm.*Người xác minh\s*Giám sát demo/s)
})

// [tài khoản, xác minh và ghi được, xem được trang Vi phạm]
for (const [user, xuLyDuoc, xemDuoc] of [['quantri', true, true], ['giamsat', true, true], ['chihuy', false, true], ['totruong', false, true],
  ['nhansu', false, false], ['baove', false, false]]) {
  test(`${user}: ${xuLyDuoc ? 'có' : 'không có'} nút xác minh, ghi vi phạm, số chờ`, async ({ page }) => {
    await dangNhap(page, 'quantri')
    const [cho] = await taoVuViecCho(page, 1)                                      // của một công nhân tổ cốp pha: tổ trưởng cũng xem được
    await dangNhap(page, user)
    const errors = theoDoiLoi(page)
    const hoiSo = []
    page.on('request', (r) => { if (r.url().endsWith('/api/vi-pham/cho-xac-minh')) hoiSo.push(r.url()) })
    await page.goto(user === 'baove' ? '/lich-su' : '/vi-pham')
    if (xemDuoc) {
      const dong = page.locator('.sg-table tbody tr.clickable', { has: page.locator(`a[href^="/vi-pham/${cho.id}"]`) })
      await expect(dong).toHaveCount(1)
      await expect(page.locator('.sg-table').getByRole('checkbox').first()).toBeVisible({ visible: xuLyDuoc })
      await expect(page.getByRole('button', { name: 'Ghi vi phạm' })).toHaveCount(xuLyDuoc ? 1 : 0)
      await expect(page.getByRole('button', { name: /^Chờ xác minh/ })).toHaveCount(xuLyDuoc ? 1 : 0)
      await dong.click()
      await expect(hop(page).locator('.kv')).toContainText('Chờ xác minh')
      await expect(hop(page).locator('.modal-footer').getByRole('button')).toHaveText(xuLyDuoc ? ['Báo nhầm', 'Đúng'] : [])
    } else {
      await expect(page.locator('.sidebar__label').first()).toBeVisible()
      await expect(page.locator('.sidebar__link', { hasText: 'Vi phạm' })).toHaveCount(0)
    }
    await page.waitForLoadState('networkidle').catch(() => {})
    expect(hoiSo.length > 0).toBe(xuLyDuoc)                                        // không được xác minh thì cũng không hỏi số chờ
    expect(errors, errors.join('\n')).toEqual([])
    for (const [duong, them] of [['xac-minh', { data: { ids: [cho.id], hanh_dong: 'bao_nham', ly_do: 'Thử của Playwright' } }],
      ['ghi-tay', { multipart: { loai: 'khac', worker_id: '0', luc: '2026-01-01T08:00' } }]]) {
      const r = await page.request.post(`/api/vi-pham/${duong}`, them)
      expect(r.status() === 403, `${user} ${duong}: ${r.status()}`).toBe(!xuLyDuoc)
    }
    if (!xuLyDuoc) {                                                               // dọn: không để lại vi phạm chờ của lần chạy này
      await dangNhap(page, 'quantri')
      expect((await page.request.post('/api/vi-pham/xac-minh', { data: { ids: [cho.id], hanh_dong: 'dung' } })).status()).toBe(200)
    }
  })
}

// ─── danh sách giả: vi phạm do camera phát hiện ───
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')
const gio = (t) => `2026-12-29T${t}+07:00`
const viPham = (id, them) => ({
  id, camera: { id: 1, ten: 'Camera phòng lab' }, loai: 'thieu_bao_ho', loai_ghi_tay: null, mo_ta: null, nguoi_ghi: null, ghi_luc: null, cong_nhan: null,
  danh_tinh: 'chua_ro', diem: null, nguoi_ai_doan: null, mon_thieu: ['hardhat'], bat_dau_luc: gio('08:00:05'), ket_thuc_luc: gio('08:02:04'), dang_mo: false,
  ly_do_dong: 'du_do', trang_thai: 'cho_xac_minh', nguoi_xac_minh: null, xac_minh_luc: null, ly_do_xac_minh: null, da_sua_nguoi: false, so_lan_lap: 0,
  anh: `/api/vi-pham/${id}/anh`, clip: null, ly_do_khong_anh: null, ly_do_khong_clip: 'khong_ghi_duoc', hanh_dong: ['dung', 'bao_nham', 'sua_nguoi'],
  mon: { hardhat: { bat_dau_luc: gio('08:00:05'), ket_thuc_luc: gio('08:02:04'), ly_do: 'du_do' } }, lap_lai: [], so_lan_noi_lai: 0, so_su_kien_da_gop: 0, ...them,
})
const LA = { loai: 'nguoi_la', mon_thieu: [], mon: {}, ly_do_dong: 'khong_ro_mat', hanh_dong: ['dung', 'bao_nham'] }
const DA_XONG = { trang_thai: 'dung', nguoi_xac_minh: 'Giám sát demo', xac_minh_luc: gio('09:00:00'), hanh_dong: ['bao_nham', 'sua_nguoi'] }

/** WebSocket thật, thêm hàm gửi tin giả */
async function noiTin(page) {
  const kn = { ws: null }
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    route.connectToServer()
    kn.ws = route
  })
  kn.gui = (tin) => kn.ws.send(JSON.stringify(tin))
  return kn
}

/** Trả lời giả cho mọi API vi phạm; tra(thân yêu cầu xác minh, lần thứ mấy) -> { status, json }. Trả về { ds, gui: thân các yêu cầu xác minh } */
async function giaViPham(page, ds, tra = () => ({ json: { so: 1 } })) {
  const kq = { ds, gui: [] }
  await page.route((u) => /^\/api\/vi-pham(\/|$)/.test(u.pathname), async (route) => {
    const duong = new URL(route.request().url()).pathname.replace('/api/vi-pham', '')
    if (duong === '/cho-xac-minh') return route.fulfill({ json: { so: kq.ds.filter((e) => e.trang_thai === 'cho_xac_minh').length } })
    if (duong === '/xac-minh') {
      const body = route.request().postDataJSON()
      kq.gui.push(body)
      return route.fulfill(tra(body, kq.gui.length))
    }
    if (duong.endsWith('/anh')) return route.fulfill({ contentType: 'image/png', body: PNG })
    if (duong) return route.fulfill({ json: kq.ds.find((e) => e.id === Number(duong.slice(1))) })
    const p = new URL(route.request().url()).searchParams   // phân trang, lọc loại và trạng thái như máy chủ
    const [trang, soDong] = [Number(p.get('trang') ?? 1), Number(p.get('so_dong') ?? 20)]
    const khop = kq.ds.filter((e) => ['loai', 'trang_thai'].every((k) => !p.get(k) || e[k] === p.get(k)))
    return route.fulfill({ json: { tong: khop.length, so_bao_nham: khop.filter((e) => e.trang_thai === 'bao_nham').length, trang, so_dong: soDong,
      so_trang: Math.ceil(khop.length / soDong), ds: khop.slice((trang - 1) * soDong, trang * soDong) } })
  })
  return kq
}

test('Sửa người: từ chi tiết, chọn công nhân, máy chủ báo 409 thì câu báo còn trong hộp, sửa xong có ghi chú về ảnh', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const [w, w2] = await congNhan(page)
  const nguoi = (x) => ({ id: x.id, ma: x.code, ten: x.full_name })
  const kq = await giaViPham(page, [viPham(701, { cong_nhan: nguoi(w), danh_tinh: 'da_xac_dinh', diem: 0.6, nguoi_ai_doan: nguoi(w) }), viPham(702)], (_, lan) => {
    if (lan === 1) return { status: 409, json: { detail: 'Vi phạm số 701 đã được Nguyễn An Toàn xử lý lúc 09:00 ngày 29/12/2026: Báo nhầm. Chưa thay đổi gì, hãy xem lại rồi làm lại.' } }
    kq.ds[0] = { ...kq.ds[0], ...DA_XONG, cong_nhan: nguoi(w2), da_sua_nguoi: true }
    return { json: { so: 1 } }
  })
  await page.goto('/vi-pham/702')
  await expect(page.locator('.modal')).toContainText('Biết là ai thì bấm Sửa người để chọn đúng công nhân.')   // chỉ khi chưa rõ tên
  await page.goto('/vi-pham/701')
  const h = page.locator('.modal').first()
  await expect(h.locator('.modal-footer').getByRole('button')).toHaveText(['Sửa người', 'Báo nhầm', 'Đúng'])
  await expect(h).not.toContainText(/Biết là ai|tên in trên ảnh/)
  await h.getByRole('button', { name: 'Sửa người' }).click()
  await expect(page.locator('.modal')).toHaveCount(2)
  const chon = hop(page).getByLabel('Công nhân vi phạm')
  await expect(chon.locator(`option[value="${w2.id}"]`)).toHaveCount(1)
  await expect(chon.locator(`option[value="${w.id}"]`)).toHaveCount(0)             // người đang bị ghi tên thì không có trong danh sách
  const luu = hop(page).getByRole('button', { name: 'Lưu và xác nhận đúng' })
  await luu.click()
  await expect(hop(page)).toContainText('Chọn công nhân vi phạm.')
  expect(kq.gui).toEqual([])
  await chon.selectOption(String(w2.id))
  await luu.click()
  await expect(hop(page)).toContainText('đã được Nguyễn An Toàn xử lý lúc 09:00 ngày 29/12/2026: Báo nhầm')
  await luu.click()
  await expect(page.locator('.modal')).toHaveCount(1)
  expect(kq.gui).toEqual([1, 2].map(() => ({ ids: [701], hanh_dong: 'sua_nguoi', dang_thay: 'cho_xac_minh', worker_id: w2.id })))
  await expect(toast(page)).toContainText('Đã sửa người và xác nhận đúng')
  await expect(h).toContainText(w2.full_name)
  await expect(h).toContainText('Người vi phạm đã được sửa khi xác minh, tên in trên ảnh là kết quả cũ của camera.')
  await sach(page, 'chi tiết sau khi sửa người')
})

test('Chọn nhiều: chọn cả trang, dòng đã xử lý không chọn được, danh sách đổi thì phần chọn đổi theo', async ({ page }) => {
  const kn = await noiTin(page)
  await dangNhap(page, 'giamsat')
  const kq = await giaViPham(page, [viPham(711), viPham(712), viPham(713, LA), viPham(714, DA_XONG)], (body) => {
    kq.ds = kq.ds.map((e) => (body.ids.includes(e.id) ? { ...e, ...DA_XONG } : e))
    return { json: { so: body.ids.length } }
  })
  await page.goto('/vi-pham')
  const bang = page.locator('.sg-table')
  const het = bang.getByRole('checkbox', { name: 'Chọn cả trang' })
  const thanh = page.getByRole('region', { name: 'Xử lý các vi phạm đã chọn' })
  await expect(bang.locator('tbody').getByRole('checkbox')).toHaveCount(3)         // 714 đã xác minh rồi
  await het.click()
  await expect(thanh).toContainText('Đã chọn 3 vi phạm')
  await expect(thanh.getByRole('button', { name: 'Sửa người' })).toBeDisabled()    // có người lạ
  await oChon(page, 713).uncheck()
  expect(await het.evaluate((o) => [o.checked, o.indeterminate])).toEqual([false, true])
  await expect(thanh.getByRole('button', { name: 'Sửa người' })).toBeEnabled()

  // người khác vừa xử lý 712: máy chủ báo tin, danh sách làm mới và 712 tự ra khỏi phần đã chọn
  kq.ds = kq.ds.map((e) => (e.id === 712 ? { ...e, ...DA_XONG } : e))
  await expect.poll(() => kn.ws !== null).toBe(true)
  kn.gui({ loai: 'vi_pham', thay_doi: ['xac_minh'], ids: [712] })
  await expect(thanh).toContainText('Đã chọn 1 vi phạm')
  await expect(toast(page)).toHaveCount(0)                                         // chỉ làm mới, không báo "Vi phạm mới"
  await expect(oChon(page, 712)).toHaveCount(0)

  await het.click()                                                                // còn 711 và 713
  await expect(thanh).toContainText('Đã chọn 2 vi phạm')
  await thanh.getByRole('button', { name: 'Đúng' }).click()
  await expect(hop(page)).toContainText('Có 1 vi phạm chưa rõ danh tính, biết là ai thì nên dùng Sửa người.')   // người lạ thì không tính
  await hop(page).getByRole('button', { name: 'Xác nhận đúng' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  expect(kq.gui).toEqual([{ ids: [711, 713], hanh_dong: 'dung', dang_thay: 'cho_xac_minh' }])
  await expect(bang.getByRole('checkbox')).toHaveCount(0)                          // không còn gì để chọn thì không có cột chọn
  await expect(bang.locator('thead th')).toHaveCount(6)
  await expect(page.locator('.sidebar__link', { hasText: 'Vi phạm' }).locator('.sidebar__badge')).toHaveCount(0)
})

test('Xử lý hết trang cuối của danh sách chờ: về trang còn vi phạm, không báo nhầm là đã hết', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const kq = await giaViPham(page, Array.from({ length: 22 }, (_, i) => viPham(760 + i)), (body) => {
    kq.ds = kq.ds.map((e) => (body.ids.includes(e.id) ? { ...e, ...DA_XONG } : e))
    return { json: { so: body.ids.length } }
  })
  await page.goto('/vi-pham')
  await page.getByRole('button', { name: /^Chờ xác minh/ }).click()
  await page.locator('.pagination').getByText('2', { exact: true }).click()
  const dong = page.locator('.sg-table tbody tr.clickable')
  await expect(dong).toHaveCount(2)
  await page.getByRole('checkbox', { name: 'Chọn cả trang' }).locator('visible=true').check()
  await page.getByRole('region', { name: 'Xử lý các vi phạm đã chọn' }).getByRole('button', { name: 'Đúng' }).click()
  await hop(page).getByRole('button', { name: 'Xác nhận đúng' }).click()
  await expect(dong).toHaveCount(20)
  await expect(page).toHaveURL(/\/vi-pham\?ngay=&trang_thai=cho_xac_minh$/)
  await expect(page.locator('.page-head')).toContainText('20 vi phạm · mọi ngày')
})

test('Lọc loại Ghi bằng tay: chỉ còn vi phạm ghi tay, bỏ lọc thì hiện lại đủ', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const tay = { ...DA_XONG, loai: 'ghi_tay', camera: null, mon_thieu: [], mon: {}, anh: null, ly_do_khong_anh: 'khong_kem', ly_do_khong_clip: 'khong_kem', hanh_dong: ['bao_nham'] }
  await giaViPham(page, [viPham(741), viPham(742, { ...tay, loai_ghi_tay: 'hut_thuoc' }), viPham(743, LA), viPham(744, { ...tay, loai_ghi_tay: 'ruou_bia' })])
  await page.goto('/vi-pham')
  const dong = page.locator('.sg-table tbody tr.clickable')
  await expect(dong).toHaveCount(4)
  await page.getByLabel('Loại vi phạm').selectOption({ label: 'Ghi bằng tay' })
  await expect(page).toHaveURL(/[?&]loai=ghi_tay$/)
  await expect(dong).toHaveText([/Hút thuốc sai nơi quy định.*Ghi bằng tay/s, /Uống rượu bia trong giờ làm.*Ghi bằng tay/s])
  await expect(page.locator('.page-head')).toContainText('2 vi phạm · ')
  await sach(page, 'bảng lọc ghi bằng tay')
  await page.getByRole('button', { name: 'Bỏ lọc' }).click()
  await expect(dong).toHaveCount(4)
})

test('Vi phạm hôm nay ở Tổng quan không tính báo nhầm, trang Vi phạm nói rõ có bao nhiêu', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  await page.route((u) => u.pathname === '/api/vi-pham', (route) => route.fulfill({ json: { tong: 5, so_bao_nham: 2, trang: 1, so_dong: 1, so_trang: 5, ds: [viPham(721)] } }))
  await page.goto('/')
  const the = page.locator('.stat', { hasText: 'Vi phạm hôm nay' })
  await expect(the.locator('.stat__value')).toHaveText('3')
  await sach(page, 'Tổng quan')
  await the.click()
  await expect(page.locator('.page-head')).toContainText('5 vi phạm, trong đó 2 báo nhầm · ')
  await page.getByLabel('Trạng thái').selectOption({ label: 'Báo nhầm' })
  await expect(page.locator('.page-head')).toContainText('5 vi phạm · ')
})

for (const [ten, width, height] of [['1366x768', 1366, 768], ['điện thoại', 390, 844]]) {
  test(`${ten}: chọn nhiều, ghi vi phạm, sửa người dùng được và không tràn ngang`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await dangNhap(page, 'giamsat')
    await giaViPham(page, Array.from({ length: 12 }, (_, i) => viPham(740 + i, i % 3 === 2 ? LA : {})))
    const khongTran = async (o) => {
      const thua = await page.evaluate(() => [document.documentElement, ...document.querySelectorAll('.modal-content, .modal-body')].map((x) => x.scrollWidth - x.clientWidth))
      expect(thua, o).toEqual(thua.map(() => 0))
    }
    await page.goto('/vi-pham')
    const ds = page.locator(width < 768 ? '.vp-dong .vp-chon' : '.sg-table .vp-chon').filter({ has: page.getByRole('checkbox') })
    await expect(ds).toHaveCount(13)                                               // 12 vi phạm và ô chọn cả trang
    const o = await ds.nth(1).boundingBox()
    expect(Math.min(o.width, o.height)).toBeGreaterThanOrEqual(40)                 // đủ to để bấm bằng ngón tay
    await ds.nth(1).click()
    const thanh = page.getByRole('region', { name: 'Xử lý các vi phạm đã chọn' })
    await expect(thanh.getByRole('button', { name: 'Đúng' })).toBeInViewport({ ratio: 1 })   // chưa cuộn hết danh sách vẫn thấy nút
    await expect(thanh.getByRole('button', { name: 'Sửa người' })).toBeInViewport({ ratio: 1 })
    await khongTran('danh sách')
    await thanh.getByRole('button', { name: 'Sửa người' }).click()
    await expect(hop(page).getByRole('button', { name: 'Lưu và xác nhận đúng' })).toBeInViewport({ ratio: 1 })
    await khongTran('sửa người')
    await hop(page).getByRole('button', { name: 'Huỷ' }).click()
    await page.getByRole('button', { name: 'Ghi vi phạm' }).click()
    await expect(hop(page).getByRole('button', { name: 'Ghi vi phạm' })).toBeInViewport({ ratio: 1 })
    await khongTran('ghi vi phạm')
    await hop(page).getByRole('button', { name: 'Huỷ' }).click()
    await page.goto('/vi-pham/740')
    await expect(page.locator('.modal-footer').getByRole('button', { name: 'Đúng' })).toBeInViewport({ ratio: 1 })
    await khongTran('chi tiết')
    await sach(page, ten)
  })
}
