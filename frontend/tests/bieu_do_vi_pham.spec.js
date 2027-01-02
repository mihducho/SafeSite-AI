import { expect, test } from '@playwright/test'

// Kịch bản DA6 bước 5: biểu đồ vi phạm 7 ngày ở Tổng quan, tab Vi phạm ở chi tiết công nhân (lần thứ mấy, vi phạm, biên bản).
// Chạy như bien_ban.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, công nhân ở ít nhất 2 tổ (một người thuộc tổ của totruong), cổng khác 8000:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test bieu_do_vi_pham
// CÓ GHI vào CSDL: mỗi lần chạy thêm khoảng 10 vi phạm ghi bằng tay (mô tả bắt đầu bằng "Playwright") và 2 biên bản. Không chạy trên CSDL thật.
// Đếm theo ngày quanh nửa đêm, đếm lần, quyền của API: tests/test_bieu_do_vi_pham.py.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = new RegExp(`\\b(${['cho_xac_minh', 'bao_nham', 'ghi_tay', 'hut_thuoc', 'thieu_bao_ho', 'nguoi_la', 'cho_ky', 'da_ky', 'nhac_nho', 'bao_to_truong', 'de_xuat_xu_ly',
  'hardhat', 'vest', 'undefined', 'null', 'NaN', 'Invalid Date'].join('|')})\\b`)
const MUC = { nhac_nho: 'Nhắc nhở.', bao_to_truong: 'Nhắc nhở và báo tổ trưởng.', de_xuat_xu_ly: 'Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động.' }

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

async function goi(page, cach, duong, them) {
  const r = await page.request[cach](duong, them)
  expect(r.ok(), `${cach} ${duong}: ${r.status()} ${r.ok() ? '' : await r.text()}`).toBe(true)
  return r.json()
}
const congNhan = async (page) => (await goi(page, 'get', '/api/cong-nhan?trang_thai=dang_lam')).ds

let dem = 0
/** n vi phạm đúng của một người, ghi bằng tay lùi `lui` ngày (không ghi vào hôm qua: xu_ly_vi_pham.spec.js cần vi phạm của nó là mới nhất), cũ trước */
async function ghi(page, w, n, lui) {
  const ngay = await page.evaluate((k) => new Date(Date.now() - k * 86_400_000).toLocaleDateString('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }), lui)
  const ds = []
  for (let i = 0; i < n; i += 1) {
    dem += 1
    const mo_ta = `Playwright ${Date.now().toString(36)}-${dem}`
    ds.push(await goi(page, 'post', '/api/vi-pham/ghi-tay', { multipart: { loai: 'hut_thuoc', worker_id: String(w.id), luc: `${ngay}T09:${20 + i}`, mo_ta } }))
  }
  return ds
}
/** Quản trị mở lại rồi đánh dấu báo nhầm */
async function baoNham(quanTri, e) {
  for (const hanh_dong of ['mo_lai', 'bao_nham']) await goi(quanTri, 'post', '/api/vi-pham/xac-minh', { data: { ids: [e.id], hanh_dong, ly_do: 'Dữ liệu thử' } })
}
async function trangKhac(browser, user) {
  const p = await (await browser.newContext()).newPage()
  await dangNhap(p, user)
  return p
}

// ─── biểu đồ 7 ngày ở Tổng quan ───
const the = (page) => page.locator('.sg-card', { has: page.getByRole('heading', { name: 'Vi phạm đã xác minh, 7 ngày qua' }) })
const cot = (page) => the(page).locator('.chart__col')
const cho = (page) => the(page).getByRole('link', { name: /chờ xác minh/ })
const tongNgay = (d) => d.thieu_bao_ho + d.nguoi_la + d.ghi_tay
const ngayThang = (iso) => iso.split('-').slice(1).reverse().join('/')

for (const [user, xacMinhDuoc] of [['quantri', true], ['chihuy', false], ['giamsat', true], ['totruong', false]]) {
  test(`${user}: biểu đồ 7 ngày khớp danh sách vi phạm đúng, ${xacMinhDuoc ? 'có' : 'không có'} dòng chờ xác minh`, async ({ page }) => {
    await dangNhap(page, user)
    const errors = theoDoiLoi(page)
    await page.goto('/')
    const { ds } = await goi(page, 'get', '/api/vi-pham/theo-ngay')
    const homNay = await page.evaluate(() => new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }))
    expect([ds.length, ds.at(-1).ngay]).toEqual([7, homNay])
    for (const d of ds) expect((await goi(page, 'get', `/api/vi-pham?ngay=${d.ngay}&trang_thai=dung&so_dong=1`)).tong, d.ngay).toBe(tongNgay(d))

    await expect(cot(page).locator('.chart__x')).toHaveText(ds.map((d) => ngayThang(d.ngay)))
    await expect(cot(page).locator('.chart__so')).toHaveText(ds.map((d) => String(tongNgay(d))))
    await expect(the(page).locator('.chart__x.now')).toHaveText([ngayThang(homNay)])
    await expect(the(page).locator('.legend span')).toHaveText(['Thiếu mũ hoặc áo', 'Người lạ', 'Ghi bằng tay'])
    await expect(the(page).locator('.sub')).toHaveText(`${ds.reduce((t, d) => t + tongNgay(d), 0)} vi phạm đúng${user === 'totruong' ? ' của tổ' : ''}`)
    await sach(page, user)

    if (xacMinhDuoc) {
      const { so } = await goi(page, 'get', '/api/vi-pham/cho-xac-minh')
      expect(so).toBeGreaterThan(0)
      await cho(page).click()
      await expect(page).toHaveURL(/\/vi-pham\?ngay=&trang_thai=cho_xac_minh$/)
      await expect(page.locator('.page-head')).toContainText(`${so} vi phạm · mọi ngày`)
      await expect(page.getByRole('button', { name: /^Chờ xác minh/ })).toHaveAttribute('aria-pressed', 'true')
    } else await expect(cho(page)).toHaveCount(0)
    expect(errors, errors.join('\n')).toEqual([])
  })
}

test('Nhân sự: không có biểu đồ vi phạm, không có tab Vi phạm, không hỏi API vi phạm', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const hoi = []
  page.on('request', (r) => { if (/\/api\/(vi-pham|bien-ban)/.test(r.url())) hoi.push(r.url()) })
  const errors = theoDoiLoi(page)
  const [w] = await congNhan(page)
  await page.goto('/')
  await expect(page.locator('.stat__value').first()).toBeVisible()
  await expect(the(page)).toHaveCount(0)
  await page.goto(`/cong-nhan/${w.id}?tab=vi-pham`)
  await expect(page.getByRole('tab', { name: /Khuôn mặt/ })).toHaveAttribute('aria-selected', 'true')
  await expect(page.getByRole('tab', { name: 'Vi phạm' })).toHaveCount(0)
  await page.waitForLoadState('networkidle')
  expect([hoi, errors]).toEqual([[], []])
})

test('Cột vẽ đúng số: cao theo số vi phạm, ba màu đúng thứ tự, ngày không có vi phạm vẫn có cột', async ({ page }) => {
  const so = [[1, 2, 1], [0, 0, 0], [0, 0, 8], [3, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 0]]
  const ds = so.map(([thieu_bao_ho, nguoi_la, ghi_tay], i) => ({ ngay: new Date(Date.UTC(2026, 11, 27 + i)).toISOString().slice(0, 10), thieu_bao_ho, nguoi_la, ghi_tay }))
  await page.route('**/api/vi-pham/theo-ngay', (r) => r.fulfill({ json: { ds } }))
  await dangNhap(page, 'giamsat')
  await page.goto('/')
  await expect(the(page).locator('.chart__y span')).toHaveText(['8', '6', '4', '2', '0'])
  await expect(cot(page).locator('.chart__so')).toHaveText(['4', '0', '8', '3', '1', '2', '0'])
  const cau = (ngay, [a, b, c]) => `${ngay}: ${a} thiếu mũ hoặc áo, ${b} người lạ, ${c} ghi bằng tay`
  const THU = ['Chủ Nhật, 27/12/2026', 'Thứ Hai, 28/12/2026', 'Thứ Ba, 29/12/2026', 'Thứ Tư, 30/12/2026', 'Thứ Năm, 31/12/2026', 'Thứ Sáu, 01/01/2027', 'Thứ Bảy, 02/01/2027']
  for (const [i, ngay] of THU.entries()) {
    await expect(cot(page).nth(i)).toHaveAttribute('title', cau(ngay, so[i]))
    await expect(the(page).getByRole('img', { name: cau(ngay, so[i]) })).toBeVisible()
  }
  const { mauCuaChuThich, ve } = await the(page).evaluate((o) => {
    const mau = (x) => getComputedStyle(x).backgroundColor
    const cao = (x) => x.getBoundingClientRect().height
    return {
      mauCuaChuThich: [...o.querySelectorAll('.legend i')].map(mau),
      ve: [...o.querySelectorAll('.chart__col')].map((c) => ({
        tong: cao(c.querySelector('.chart__stack')) / cao(c), phan: [...c.querySelectorAll('.chart__stack span')].map((x) => [mau(x), cao(x)]),
      })),
    }
  })
  expect(new Set(mauCuaChuThich).size).toBe(3)
  for (const [i, c] of ve.entries()) {
    expect(c.tong, `cột ${i}`).toBeCloseTo(so[i].reduce((a, b) => a + b) / 8, 2)
    // từ trên xuống: ghi bằng tay, người lạ, thiếu đồ; loại nào bằng 0 thì không có
    expect(c.phan.map(([m]) => m), `cột ${i}`).toEqual([2, 1, 0].filter((k) => so[i][k]).map((k) => mauCuaChuThich[k]))
  }
  const [tren, giua, duoi] = ve[0].phan.map(([, h]) => h)   // 1 ghi bằng tay, 2 người lạ, 1 thiếu đồ
  expect([Math.abs(tren - duoi) < 1, Math.abs(giua / tren - 2) < 0.1]).toEqual([true, true])
})

test('Không lấy được số liệu thì báo lỗi và để trống, không vẽ như thể không có vi phạm nào', async ({ page }) => {
  await page.route('**/api/vi-pham/theo-ngay', (r) => r.fulfill({ status: 500, json: { detail: 'Lỗi thử của biểu đồ' } }))
  await dangNhap(page, 'giamsat')
  await page.goto('/')
  await expect(page.locator('.toast-stack')).toContainText('Lỗi thử của biểu đồ')
  await expect(the(page).locator('.skeleton')).toBeVisible()
  await expect(the(page).locator('.chart')).toHaveCount(0)
  await expect(the(page)).not.toContainText('vi phạm đúng')
})

test('Biểu đồ tự cập nhật khi có vi phạm đúng, báo nhầm thì không tính nữa', async ({ page, browser }) => {
  const quanTri = await trangKhac(browser, 'quantri')
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await page.goto('/')
  const so = cot(page).nth(3).locator('.chart__so')   // cột thứ tư = 3 ngày trước
  const truoc = (await goi(page, 'get', '/api/vi-pham/theo-ngay')).ds[3].ghi_tay
  const tong = Number(await so.textContent())
  await page.evaluate(() => { window.chuaTaiLai = true })
  const [e] = await ghi(quanTri, w, 1, 3)
  await expect(so).toHaveText(String(tong + 1), { timeout: 10_000 })
  await expect(cot(page).nth(3)).toHaveAttribute('title', new RegExp(` ${truoc + 1} ghi bằng tay$`))
  await baoNham(quanTri, e)
  await expect(so).toHaveText(String(tong), { timeout: 10_000 })
  expect(await page.evaluate(() => window.chuaTaiLai)).toBe(true)
})

// ─── tab Vi phạm ở chi tiết công nhân ───
const tab = (page) => page.getByRole('tab', { name: 'Vi phạm', exact: true })
const khoi = (page, ten) => page.locator('.vp-tab > section', { has: page.getByRole('heading', { name: ten, exact: true }) })
const dong = (page, ten) => khoi(page, ten).locator('.vp-item')
const cauLan = ({ so_da_chot, lan_toi, muc_xu_ly }) => (so_da_chot ? `${so_da_chot} biên bản đã chốt trong 30 ngày qua. Nếu hôm nay vi phạm tiếp`
  : 'Không có biên bản nào đã chốt trong 30 ngày qua. Nếu hôm nay vi phạm') + ` thì là lần thứ ${lan_toi}. Mức xử lý: ${MUC[muc_xu_ly]}`

test('Tab Vi phạm: lần thứ mấy, hai danh sách chia trang, mở đúng vi phạm, đúng biên bản, quay lại vẫn ở tab này, tự cập nhật', async ({ page, browser }) => {
  const quanTri = await trangKhac(browser, 'quantri')
  const w = (await congNhan(quanTri)).at(-1)
  const DS = `/api/vi-pham?cong_nhan_id=${w.id}&bo_bao_nham=true&so_dong=5`
  for (const b of (await goi(quanTri, 'get', `/api/bien-ban?trang_thai=nhap&cong_nhan_id=${w.id}`)).ds) {   // bản nháp còn sót của lần chạy trước
    const { phien_ban } = await goi(quanTri, 'get', `/api/bien-ban/${b.id}`)
    await goi(quanTri, 'post', `/api/bien-ban/${b.id}/huy`, { data: { phien_ban, ly_do: 'Dọn dữ liệu thử' } })
  }
  const daCo = (await goi(quanTri, 'get', DS)).tong
  const ds = await ghi(quanTri, w, 6 - (daCo % 5), 4)       // trang cuối còn đúng 1 vi phạm
  const so = daCo + ds.length

  await dangNhap(page, 'giamsat')
  const errors = theoDoiLoi(page)
  await page.goto(`/cong-nhan/${w.id}`)
  await tab(page).click()
  await expect(page).toHaveURL(/\?tab=vi-pham$/)
  const lan = await goi(page, 'get', `/api/bien-ban/lan-thu?cong_nhan_id=${w.id}`)
  await expect(page.locator('.sg-card .note', { hasText: 'Mức xử lý' })).toHaveText(cauLan(lan))
  await expect(khoi(page, 'Vi phạm').locator('.sub')).toHaveText(`${so} vi phạm`)
  await expect(dong(page, 'Vi phạm')).toHaveCount(5)
  await expect(khoi(page, 'Vi phạm')).toContainText(`Trang 1/${Math.ceil(so / 5)}`)
  await expect(page.locator('.vp-tab')).not.toContainText(w.full_name)      // cả tab là của một người: không lặp lại tên
  await sach(page, 'tab Vi phạm')

  // trang cuối, mở đúng vi phạm đó. Ghi bằng tay: giờ phút, có mô tả. Camera thấy: có cả giây, không có mô tả nên xem giờ kết thúc và tên camera
  const cuoi = (await goi(page, 'get', `${DS}&trang=${Math.ceil(so / 5)}`)).ds
  expect(cuoi.length).toBe(1)
  const ghiTay = cuoi[0].loai === 'ghi_tay'
  const gio = (iso) => iso.slice(11, ghiTay ? 16 : 19)
  await khoi(page, 'Vi phạm').getByRole('button', { name: String(Math.ceil(so / 5)), exact: true }).click()
  await expect(dong(page, 'Vi phạm')).toHaveCount(1)
  await dong(page, 'Vi phạm').click()
  await expect(page.locator('.modal-title')).toHaveText(`Vi phạm lúc ${gio(cuoi[0].bat_dau_luc)}, ${cuoi[0].bat_dau_luc.slice(0, 10).split('-').reverse().join('/')}`)
  for (const chu of ghiTay ? [cuoi[0].mo_ta] : [gio(cuoi[0].ket_thuc_luc), cuoi[0].camera.ten]) await expect(page.locator('.modal .kv')).toContainText(chu)
  await page.locator('.modal .btn-close').click()
  await expect(page.locator('.modal')).toHaveCount(0)

  // người khác đánh dấu báo nhầm: vi phạm tự biến mất, trang cuối không còn nên về trang trước
  await baoNham(quanTri, cuoi[0])
  await expect(khoi(page, 'Vi phạm').locator('.sub')).toHaveText(`${so - 1} vi phạm`, { timeout: 10_000 })
  await expect(dong(page, 'Vi phạm')).toHaveCount(5)

  // người khác chốt biên bản: danh sách biên bản và câu lần thứ mấy tự đổi. Lập từ vi phạm mới nhất: lần chạy sau, vi phạm cũ nhất phải còn mở lại được
  const e = ds.findLast((x) => x.id !== cuoi[0].id) ?? (await ghi(quanTri, w, 1, 4))[0]
  const nhap = await goi(quanTri, 'post', '/api/bien-ban', { data: { vi_pham_ids: [e.id] } })
  await expect(dong(page, 'Biên bản').first()).toContainText('Bản nháp', { timeout: 10_000 })
  await expect(page.locator('.sg-card .note', { hasText: 'Mức xử lý' })).toHaveText(cauLan(lan))           // bản nháp chưa tính
  const b = await goi(quanTri, 'post', `/api/bien-ban/${nhap.id}/chot`, { data: { phien_ban: nhap.phien_ban } })
  await expect(dong(page, 'Biên bản').first()).toContainText(new RegExp(`${b.so}.*Chờ ký.*1 vi phạm · lần thứ ${b.lan_thu} · Chốt `, 's'), { timeout: 10_000 })
  const lanMoi = await goi(page, 'get', `/api/bien-ban/lan-thu?cong_nhan_id=${w.id}`)
  expect(lanMoi.so_da_chot).toBe(lan.so_da_chot + 1)
  await expect(page.locator('.sg-card .note', { hasText: 'Mức xử lý' })).toHaveText(cauLan(lanMoi))
  await sach(page, 'tab Vi phạm có biên bản')

  // mở biên bản rồi quay lại: vẫn ở tab Vi phạm
  await dong(page, 'Biên bản').first().click()
  await expect(page).toHaveURL(new RegExp(`/vi-pham/bien-ban/${b.id}$`))
  await expect(page.getByRole('heading', { level: 1 })).toContainText(b.so)
  await page.goBack()
  await expect(tab(page)).toHaveAttribute('aria-selected', 'true')
  await expect(dong(page, 'Biên bản').first()).toContainText(b.so)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Tab Vi phạm theo vai trò: tổ trưởng chỉ mở được tổ mình và không có nút xử lý, quản trị sửa thông tin xong vẫn ở tab này', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const tatCa = await congNhan(page)
  await dangNhap(page, 'totruong')
  const [w, ...conLai] = await congNhan(page)
  const khac = tatCa.find((x) => ![w, ...conLai].some((y) => y.id === x.id))
  await dangNhap(page, 'giamsat')
  const [e] = await ghi(page, w, 1, 4)
  for (const user of ['totruong', 'chihuy']) {
    await dangNhap(page, user)
    await page.goto(`/cong-nhan/${w.id}?tab=vi-pham`)
    await expect(tab(page)).toHaveAttribute('aria-selected', 'true')
    const { ds, tong } = await goi(page, 'get', `/api/vi-pham?cong_nhan_id=${w.id}&bo_bao_nham=true&so_dong=5`)
    await expect(khoi(page, 'Vi phạm').locator('.sub')).toHaveText(`${tong} vi phạm`)
    await expect(dong(page, 'Vi phạm')).toHaveCount(ds.length)
    await dong(page, 'Vi phạm').first().click()
    await expect(page.locator('.modal .vp-detail')).toBeVisible()
    await expect(page.locator('.modal-footer')).toHaveCount(0)
    await page.locator('.modal .btn-close').click()
  }
  await dangNhap(page, 'totruong')
  await page.goto(`/cong-nhan/${khac.id}?tab=vi-pham`)
  await expect(page.getByText('Không tìm thấy công nhân')).toBeVisible()
  await expect(tab(page)).toHaveCount(0)
  const r = await page.request.get(`/api/bien-ban/lan-thu?cong_nhan_id=${khac.id}`)
  expect([r.status(), (await r.json()).detail]).toEqual([403, 'Công nhân này không thuộc tổ của bạn'])
  expect((await goi(page, 'get', `/api/vi-pham?cong_nhan_id=${khac.id}`)).tong).toBe(0)

  await dangNhap(page, 'quantri')
  await page.goto(`/cong-nhan/${w.id}`)
  await tab(page).click()
  await page.getByRole('button', { name: 'Sửa thông tin' }).click()
  await expect(page).toHaveURL(/tab=vi-pham&sua=1$/)
  await page.locator('.modal').getByRole('button', { name: 'Huỷ' }).click()
  await expect(page).toHaveURL(/\?tab=vi-pham$/)
  await baoNham(page, e)
})

for (const [ten, width, height] of [['1366x768', 1366, 768], ['1920x1080', 1920, 1080], ['điện thoại 390', 390, 844], ['điện thoại 360', 360, 640]]) {
  test(`${ten}: biểu đồ và tab Vi phạm không tràn ngang, chữ không đè lên nhau`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    const khongTran = async (o) => expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), o).toBe(0)
    for (const user of ['giamsat', 'quantri']) {
      await dangNhap(page, user)
      await page.goto('/')
      await expect(cot(page)).toHaveCount(7)
      await khongTran(`${user} Tổng quan`)
      const o = await cot(page).evaluateAll((cs) => cs.map((c) => { const r = c.querySelector('.chart__x').getBoundingClientRect(); return [r.left, r.right, r.height] }))
      for (let i = 0; i < 7; i += 1) {
        expect(o[i][2], `${user} nhãn ${i} một dòng`).toBeLessThan(24)
        if (i) expect(o[i][0], `${user} nhãn ${i} không đè nhãn trước`).toBeGreaterThanOrEqual(o[i - 1][1])
      }
    }
    const [w] = await congNhan(page)
    await page.goto(`/cong-nhan/${w.id}?tab=vi-pham`)
    await expect(dong(page, 'Vi phạm').first()).toBeVisible()
    await expect(khoi(page, 'Biên bản').locator('.sub')).toBeVisible()
    await khongTran('tab Vi phạm')
    expect((await dong(page, 'Vi phạm').first().boundingBox()).height).toBeGreaterThanOrEqual(44)
    const [v, b] = [await khoi(page, 'Vi phạm').boundingBox(), await khoi(page, 'Biên bản').boundingBox()]
    if (width < 768) expect(b.y).toBeGreaterThanOrEqual(v.y + v.height)     // điện thoại: xếp dọc
    else expect(b.x).toBeGreaterThanOrEqual(v.x + v.width)
    const tran = await page.locator('.vp-tab').evaluate((o) => [...o.querySelectorAll('.vp-item, .vp-item__chu')].filter((x) => x.scrollWidth > x.clientWidth).length)
    expect(tran, 'chữ tràn khỏi dòng').toBe(0)
  })
}
