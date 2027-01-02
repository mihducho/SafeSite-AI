import { expect, test } from '@playwright/test'

// Kịch bản DA6 bước 4: chuông thông báo trên thanh trên, và dòng giải thích dưới ô Zalo chat id.
// Chạy như bien_ban.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, công nhân thuộc tổ của totruong, cổng khác 8000:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test thong_bao
// CÓ GHI vào CSDL: test biên bản thêm vài vi phạm ghi bằng tay (mô tả bắt đầu bằng "Playwright") và 3 biên bản. Không chạy trên CSDL thật.
// Thông báo vi phạm chỉ camera tạo được nên ở đây danh sách của chuông là GIẢ, trừ test biên bản. Ai được báo, gộp, tin Zalo:
// tests/test_thong_bao.py, tests/test_gui_zalo.py.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = new RegExp(`\\b(${['vi_pham', 'chua_ro', 'bien_ban', 'chua_doc', 'da_doc', 'da_huy', 'cho_gui', 'thieu_bao_ho', 'nguoi_la', 'hardhat', 'vest',
  'undefined', 'null', 'NaN', 'Invalid Date'].join('|')})\\b`)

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

async function goi(page, cach, duong, them) {
  const r = await page.request[cach](duong, them)
  expect(r.ok(), `${cach} ${duong}: ${r.status()} ${r.ok() ? '' : await r.text()}`).toBe(true)
  return r.json()
}

const chuong = (page) => page.locator('.chuong-nut')
const so = (page) => page.locator('.chuong-nut__so')
const bang = (page) => page.locator('.chuong.show')
const dong = (page) => page.locator('.chuong__dong')
const demChuaDoc = (page, n) => (n ? expect(so(page)).toHaveText(n > 99 ? '99+' : String(n)) : expect(so(page)).toHaveCount(0))

async function sach(page, ten) {
  const text = await bang(page).innerText()
  expect(text, `${ten}: emoji`).not.toMatch(EMOJI)
  expect(text, `${ten}: mã kỹ thuật`).not.toMatch(MA_KY_THUAT)
}

/** n thông báo giả, mới nhất trước; `dau` thông báo đầu là chưa đọc */
const danhSachGia = (n, dau = n) => Array.from({ length: n }, (_, i) => ({
  id: 9000 - i, loai: 'vi_pham', tieu_de: i % 2 ? 'Người lạ' : 'Thiếu mũ bảo hộ, áo phản quang', da_doc: i >= dau, da_huy: false,
  noi_dung: i % 2 ? 'Chưa rõ danh tính, Camera phòng lab' : 'CN902 Trần Thị Bình, Camera phòng lab', duong_dan: `/vi-pham/${9000 - i}`,
  luc: `2026-12-${String(28 - (i % 28)).padStart(2, '0')}T09:05:00+07:00`,
}))

/** API của chuông giả, làm đúng như máy chủ: tối đa 200 dòng mỗi lần. kho.loi: cách gọi nào ('GET', 'POST') trả lỗi 500.
 *  kho.truocKhiGhi(): việc xảy ra ở máy chủ ngay trước khi lệnh đánh dấu tới nơi */
async function gia(page, ds) {
  const kho = { ds, goi: [], loi: [], truocKhiGhi: () => {} }
  await page.route((u) => u.pathname.startsWith('/api/thong-bao'), async (r) => {
    const yc = r.request()
    const { pathname, searchParams } = new URL(yc.url())
    kho.goi.push(yc.method() === 'GET' ? `GET ${searchParams.get('so_dong')}` : `${pathname} ${yc.postData() ?? ''}`.trim())
    if (kho.loi.includes(yc.method())) return r.fulfill({ status: 500, json: {} })
    if (yc.method() === 'GET') {
      const ds1 = kho.ds.slice(0, Math.min(Number(searchParams.get('so_dong')), 200))
      return r.fulfill({ json: { chua_doc: kho.ds.filter((x) => !x.da_doc).length, tong: kho.ds.length, ds: ds1 } })
    }
    kho.truocKhiGhi()
    const den = pathname.endsWith('/da-doc-het') ? yc.postDataJSON().den_id : null
    const id = Number(pathname.match(/\/(\d+)\/da-doc$/)?.[1])
    kho.ds = kho.ds.map((x) => ((den === null ? x.id === id : x.id <= den) ? { ...x, da_doc: true } : x))
    return r.fulfill({ json: { ok: true } })
  })
  return kho
}

/** WebSocket thật, thêm hàm gửi tin giả */
async function noiTin(page) {
  const kn = { ws: null }
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    route.connectToServer()
    kn.ws = route
  })
  kn.gui = async (tin) => {
    await expect.poll(() => kn.ws !== null).toBe(true)
    kn.ws.send(JSON.stringify(tin))
  }
  return kn
}

test('Chuông chỉ có ở vai trò nhận được thông báo, không có ở Màn hình cổng', async ({ page }) => {
  const hoi = []
  page.on('request', (r) => { if (r.url().includes('/api/thong-bao')) hoi.push(r.url()) })
  for (const [user, co, trang] of [['quantri', 1, '/'], ['chihuy', 1, '/'], ['giamsat', 1, '/'], ['totruong', 1, '/'], ['nhansu', 0, '/'], ['baove', 0, '/lich-su']]) {
    await dangNhap(page, user)
    hoi.length = 0
    await page.goto(trang)
    await expect(page.locator('.user-btn')).toBeVisible()
    await page.waitForLoadState('networkidle')
    await expect(chuong(page), user).toHaveCount(co)
    expect(hoi.length > 0, `${user} hỏi API thông báo`).toBe(Boolean(co))
    hoi.length = 0
    await page.goto('/man-hinh-cong')
    await expect(page.locator('.gs-box').first()).toBeVisible()
    await page.waitForTimeout(500)
    await expect(chuong(page)).toHaveCount(0)
    expect(hoi, `${user} ở Màn hình cổng`).toEqual([])
  }
})

test('Biên bản: tổ trưởng, ban chỉ huy thấy ngay trên chuông, bấm mở đúng biên bản, huỷ thì ghi Đã huỷ', async ({ page, browser }) => {
  const [tt, ch] = await Promise.all(['totruong', 'chihuy'].map(async (user) => {
    const p = await (await browser.newContext()).newPage()
    await dangNhap(p, user)
    await p.goto('/')
    return p
  }))
  const errors = [theoDoiLoi(tt), theoDoiLoi(ch)]
  const [w] = (await goi(tt, 'get', '/api/cong-nhan?trang_thai=dang_lam')).ds            // tổ trưởng chỉ thấy tổ mình
  const dem = async (p) => (await goi(p, 'get', '/api/thong-bao')).chua_doc
  let [nTt, nCh] = [await dem(tt), await dem(ch)]

  await dangNhap(page, 'giamsat')
  for (const b of (await goi(page, 'get', `/api/bien-ban?trang_thai=nhap&cong_nhan_id=${w.id}`)).ds) {   // bản nháp còn sót của lần chạy trước
    const { phien_ban } = await goi(page, 'get', `/api/bien-ban/${b.id}`)
    await goi(page, 'post', `/api/bien-ban/${b.id}/huy`, { data: { phien_ban, ly_do: 'Dọn dữ liệu thử' } })
  }
  const homQua = await page.evaluate(() => new Date(Date.now() - 86_400_000).toLocaleDateString('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }))
  let b
  for (let i = 0; i < 3; i += 1) {   // trước 09:15: xu_ly_vi_pham.spec.js cần vi phạm của nó là cái mới nhất của hôm qua
    const e = await goi(page, 'post', '/api/vi-pham/ghi-tay', { multipart: { loai: 'hut_thuoc', worker_id: String(w.id), luc: `${homQua}T08:${20 + i}`,
      mo_ta: `Playwright chuông ${Date.now().toString(36)}-${i}` } })
    const nhap = await goi(page, 'post', '/api/bien-ban', { data: { vi_pham_ids: [e.id] } })
    b = await goi(page, 'post', `/api/bien-ban/${nhap.id}/chot`, { data: { phien_ban: nhap.phien_ban } })
    nTt += b.lan_thu >= 2
    nCh += b.lan_thu >= 3
    await demChuaDoc(tt, nTt)                                                              // trang đang mở tự cập nhật, không tải lại
    await demChuaDoc(ch, nCh)
  }
  expect(b.lan_thu).toBeGreaterThanOrEqual(3)

  await chuong(tt).click()
  const dau = dong(tt).first()
  await expect(dau).toHaveClass(/moi/)
  await expect(dau).toContainText(new RegExp(`Biên bản ${b.so}\\s*${w.code} ${w.full_name}, .+\\s*Lần thứ ${b.lan_thu} trong 30 ngày\\. Nhắc nhở, báo ban chỉ huy`))
  await sach(tt, 'chuông của tổ trưởng')
  await dau.click()
  await expect(tt).toHaveURL(new RegExp(`/vi-pham/bien-ban/${b.id}$`))
  await expect(tt.getByRole('heading', { level: 1 })).toContainText(`Biên bản ${b.so}`)
  await expect(bang(tt)).toHaveCount(0)
  await demChuaDoc(tt, nTt - 1)
  await tt.reload()                                                                        // đã đọc là lưu ở máy chủ
  await demChuaDoc(tt, nTt - 1)
  await demChuaDoc(ch, nCh)                                                                // người khác vẫn chưa đọc

  // huỷ sau khi đã báo: danh sách đang mở tự ghi thêm
  await chuong(tt).click()
  await expect(dong(tt).first()).not.toHaveClass(/moi/)
  await expect(dong(tt).first()).not.toContainText('Đã huỷ')
  const { phien_ban } = await goi(page, 'get', `/api/bien-ban/${b.id}`)
  await goi(page, 'post', `/api/bien-ban/${b.id}/huy`, { data: { phien_ban, ly_do: 'Playwright' } })
  await expect(dong(tt).first()).toContainText(`Biên bản ${b.so}Đã huỷ`)
  await expect(dong(tt).nth(1)).not.toContainText('Đã huỷ')

  await chuong(ch).click()
  await expect(dong(ch).first()).toContainText('Đã huỷ')
  await bang(ch).getByRole('button', { name: 'Đánh dấu tất cả đã đọc' }).click()
  await demChuaDoc(ch, 0)
  await expect(ch.locator('.chuong__dong.moi')).toHaveCount(0)
  await expect(bang(ch)).toBeVisible()                                                     // đánh dấu xong vẫn mở để xem
  await ch.reload()
  await expect(chuong(ch)).toBeVisible()
  await ch.waitForLoadState('networkidle')
  await demChuaDoc(ch, 0)
  expect(errors.flat(), errors.flat().join('\n')).toEqual([])
  await Promise.all([tt, ch].map((p) => p.context().close()))
})

test('Danh sách: chưa đọc in đậm, Xem thêm tới giới hạn, tin mới đến khi đang mở, đánh dấu tất cả tới tin mới nhất đang thấy', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const kn = await noiTin(page)
  const kho = await gia(page, danhSachGia(230, 120))
  await page.goto('/vi-pham')
  await expect(so(page)).toHaveText('99+')
  await expect(page.getByRole('button', { name: 'Thông báo, 120 chưa đọc' })).toBeVisible()
  await chuong(page).click()
  await expect(dong(page)).toHaveCount(20)
  await expect(dong(page).first()).toHaveText(/Thiếu mũ bảo hộ, áo phản quang\s*CN902 Trần Thị Bình, Camera phòng lab\s*28\/12\/2026 09:05, chưa đọc/)
  await expect(dong(page).first().locator('.chuong__ten')).toHaveCSS('font-weight', '600')
  await sach(page, 'danh sách')

  // tin mới đến khi danh sách đang mở: hiện lên đầu, không cần làm gì
  kho.ds = [{ ...kho.ds[1], id: 9001, duong_dan: '/vi-pham/9001' }, ...kho.ds]
  await kn.gui({ loai: 'vi_pham', thay_doi: ['dong'], id: 9001 })
  await expect(page.getByRole('button', { name: 'Thông báo, 121 chưa đọc' })).toBeVisible()
  await expect(dong(page).first()).toContainText('Người lạ')
  await expect(page.locator('.toast-item')).toHaveCount(0)

  const them = bang(page).getByRole('button', { name: 'Xem thêm' })
  for (let n = 40; n <= 200; n += 20) {
    await them.click()
    await expect(dong(page)).toHaveCount(n)
  }
  await expect(dong(page).nth(150).locator('.chuong__ten')).toHaveCSS('font-weight', '400')
  await them.click()                                                                       // máy chủ không đưa quá 200 dòng
  await expect(them).toHaveCount(0)
  await expect(dong(page)).toHaveCount(200)

  // máy chủ lỗi: báo lỗi, không tự coi là đã đọc
  const het = bang(page).getByRole('button', { name: 'Đánh dấu tất cả đã đọc' })
  kho.loi = ['POST']
  await het.click()
  await expect(page.locator('.toast-item')).toHaveCount(1)
  await expect(page.locator('.toast-item')).toContainText('Lỗi máy chủ')
  kho.loi = []
  await expect(dong(page).first()).toHaveClass(/moi/)
  // tin 9002 đến máy chủ đúng lúc bấm, trang chưa kịp biết: nó vẫn là chưa đọc
  kho.truocKhiGhi = () => { kho.ds = [{ ...kho.ds[0], id: 9002 }, ...kho.ds] }
  await het.click()
  await expect(so(page)).toHaveText('1')
  expect(kho.goi).toContain('/api/thong-bao/da-doc-het {"den_id":9001}')
  await expect(page.locator('.chuong__dong.moi')).toHaveCount(1)

  // đóng bằng phím Esc ngay sau khi nút vừa bấm biến mất, mở lại thì về 20 dòng
  kho.truocKhiGhi = () => {}
  await het.click()
  await expect(het).toHaveCount(0)
  await page.keyboard.press('Escape')
  await expect(bang(page)).toHaveCount(0)
  await expect(chuong(page)).toBeFocused()
  await chuong(page).click()
  await expect(dong(page)).toHaveCount(20)
  await page.locator('.page-head').first().click({ position: { x: 5, y: 5 } })
  await expect(bang(page)).toHaveCount(0)
})

test('Bấm một vi phạm: mở đúng vi phạm, giữ bộ lọc khi đang ở trang Vi phạm, ở trang khác thì không', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const [e] = (await goi(page, 'get', '/api/vi-pham?so_dong=1')).ds
  const kho = await gia(page, danhSachGia(3, 2).map((x, i) => (i ? x : { ...x, duong_dan: `/vi-pham/${e.id}` })))
  for (const [tu, den] of [['/vi-pham?ngay=tat_ca&loai=thieu_bao_ho', `/vi-pham/${e.id}?ngay=tat_ca&loai=thieu_bao_ho`], ['/cong-nhan?q=an', `/vi-pham/${e.id}`]]) {
    kho.ds = kho.ds.map((x, i) => ({ ...x, da_doc: i === 2 }))
    await page.goto(tu)
    await demChuaDoc(page, 2)
    await chuong(page).click()
    await dong(page).first().click()
    await expect(page).toHaveURL(new RegExp(`${den.replace(/[?]/g, '\\?')}$`))
    await expect(page.locator('.modal')).toBeVisible()
    await expect(bang(page)).toHaveCount(0)
    await demChuaDoc(page, 1)
  }
  expect(kho.goi.filter((x) => x.includes('/9000/da-doc'))).toHaveLength(2)
  // bấm thông báo đã đọc: chỉ mở, không đánh dấu lại
  await page.goto('/')
  await chuong(page).click()
  await dong(page).nth(2).click()
  await expect(page).toHaveURL(/\/vi-pham\/8998$/)
  expect(kho.goi.filter((x) => x.includes('/8998/da-doc'))).toEqual([])
})

test('Chưa có thông báo, chưa tải được thông báo: nói rõ, không hiện thông báo lỗi nổi', async ({ page }) => {
  for (const [user, cau] of [['giamsat', 'Vi phạm mới do camera phát hiện sẽ hiện ở đây.'], ['totruong', 'Biên bản của người vi phạm nhiều lần sẽ hiện ở đây.']]) {
    await dangNhap(page, user)
    const kho = await gia(page, [])
    await page.goto('/')
    await chuong(page).click()
    await expect(bang(page)).toContainText(new RegExp(`Chưa có thông báo nào\\s*${cau}`))
    await expect(bang(page).getByRole('button')).toHaveCount(0)
    await expect(so(page)).toHaveCount(0)
    kho.loi = ['GET']
    await page.reload()
    await chuong(page).click()
    await expect(bang(page)).toContainText(/Chưa tải được thông báo\s*Hệ thống sẽ tự thử lại\./)
    await expect(page.locator('.toast-item')).toHaveCount(0)
    await page.unrouteAll()
  }
})

for (const [ten, width, height] of [['điện thoại nhỏ', 360, 640], ['điện thoại', 390, 844], ['máy tính bảng', 768, 1024]]) {
  test(`${ten}: bảng thông báo nằm gọn trong màn hình, bấm được bằng tay`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await dangNhap(page, 'quantri')
    const dai = { loai: 'bien_ban', tieu_de: 'Biên bản BB-2026-0012', da_huy: true, duong_dan: '/vi-pham/bien-ban/1',
      noi_dung: 'CN902 Nguyễn Trần Thị Hoàng Phương Thảo, Tổ hoàn thiện và cơ điện khu B\nLần thứ 4 trong 30 ngày. Nhắc nhở, báo ban chỉ huy và đề xuất xử lý theo nội quy lao động.' }
    await gia(page, danhSachGia(130).map((x, i) => (i ? x : { ...x, ...dai })))
    for (const trang of ['/', '/vi-pham', '/bang-cong-thang']) {
      await page.goto(trang)
      await expect(so(page)).toHaveText('99+')
      const [chu, phai] = await Promise.all(['.topbar__title', '.topbar__right'].map((s) => page.locator(s).boundingBox()))
      expect(chu.x + chu.width, `${trang}: tên trang không bị đè`).toBeLessThanOrEqual(phai.x)
      expect(phai.x + phai.width).toBeLessThanOrEqual(width)
    }
    await chuong(page).click()
    await expect(dong(page).first()).toContainText('Đã huỷ')
    await expect(async () => {
      const o = await bang(page).boundingBox()
      expect(o.x).toBeGreaterThanOrEqual(0)
      expect(o.x + o.width).toBeLessThanOrEqual(width)
      const nut = await chuong(page).boundingBox()
      expect(o.y).toBeGreaterThanOrEqual(nut.y + nut.height)
      expect(o.y + o.height).toBeLessThanOrEqual(height)
    }).toPass()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0)
    expect((await dong(page).nth(1).boundingBox()).height).toBeGreaterThanOrEqual(44)
    await dong(page).last().scrollIntoViewIfNeeded()
    await bang(page).getByRole('button', { name: 'Xem thêm' }).click()
    await expect(dong(page)).toHaveCount(40)
    await sach(page, ten)
  })
}

test('Form tài khoản: dưới ô Zalo chat id nói rõ dùng cho ai, lấy ở đâu', async ({ page }) => {
  await dangNhap(page, 'quantri')
  await page.goto('/tai-khoan')
  await page.getByRole('button', { name: 'Thêm tài khoản' }).click()
  const nhom = page.locator('.modal .col-12', { has: page.getByLabel(/^Zalo chat id/) })
  await expect(nhom).toContainText('Để nhận tin biên bản: tổ trưởng nhận từ lần 2, ban chỉ huy nhận từ lần 3. Không phải số điện thoại, lấy bằng scripts\\thu_zalo.py.')
  await expect(page.getByPlaceholder(/sau này/)).toHaveCount(0)
})
