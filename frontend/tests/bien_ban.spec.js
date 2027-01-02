import { expect, test } from '@playwright/test'

// Kịch bản DA6 bước 3: biên bản nhắc nhở. Lập từ một vi phạm, sửa bản nháp, xem PDF, chốt lấy số, tải bản đã ký, huỷ, quyền 6 vai trò.
// Chạy như xu_ly_vi_pham.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, công nhân ở ít nhất 2 tổ (một người thuộc tổ của totruong), cổng khác 8000:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test bien_ban
// CÓ GHI vào CSDL: mỗi lần chạy thêm vài vi phạm ghi bằng tay (mô tả bắt đầu bằng "Playwright") và vài biên bản. Không chạy trên CSDL thật.
// Chữ in trong PDF, đếm lần, cấp số khi nhiều người chốt cùng lúc: tests/test_bien_ban.py. Vi phạm đang diễn ra chỉ camera tạo được nên ở đây dùng dữ liệu giả.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = new RegExp(`\\b(${['cho_ky', 'da_ky', 'nhap', 'nhac_nho', 'bao_to_truong', 'de_xuat_xu_ly', 'phien_ban', 'ban_ky', 'bien_ban', 'vi_pham', 'hanh_dong',
  'ghi_tay', 'hut_thuoc', 'khac', 'hardhat', 'vest', 'undefined', 'null', 'NaN', 'Invalid Date'].join('|')})\\b`)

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

const hop = (page) => page.locator('.modal').last()
const toast = (page) => page.locator('.toast-item')
const thay = (page, cau) => expect(toast(page).filter({ hasText: cau })).toBeVisible()
const nut = (page, ten) => page.locator('.bb-nut').getByRole('button', { name: ten, exact: true })
const oChon = (o, id) => o.getByRole('checkbox', { name: new RegExp(`số ${id}$`) })
const khungPdf = (page) => page.locator('iframe.bb-tep')

// ─── dữ liệu thử qua API ───
async function goi(page, cach, duong, them) {
  const r = await page.request[cach](duong, them)
  expect(r.ok(), `${cach} ${duong}: ${r.status()} ${r.ok() ? '' : await r.text()}`).toBe(true)
  return r.json()
}
const congNhan = async (page) => (await goi(page, 'get', '/api/cong-nhan?trang_thai=dang_lam')).ds

let dem = 0
/** n vi phạm đúng của một người, ghi bằng tay, cùng một ngày (lùi `lui` ngày), cách nhau 1 phút, cũ trước -> [{ id, mo_ta, bat_dau_luc }] */
async function ghi(page, w, n, lui = 1, them = '') {
  const ngay = await page.evaluate((k) => new Date(Date.now() - k * 86_400_000).toLocaleDateString('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }), lui)
  const ds = []
  for (let i = 0; i < n; i += 1) {
    dem += 1
    const mo_ta = `Playwright ${Date.now().toString(36)}-${dem}${them}`
    ds.push(await goi(page, 'post', '/api/vi-pham/ghi-tay', { multipart: { loai: 'hut_thuoc', worker_id: String(w.id), luc: `${ngay}T09:${10 + i}`, mo_ta } }))
  }
  return ds
}

/** Mỗi người chỉ có một bản nháp: bỏ bản của lần chạy trước còn sót */
async function boNhapCu(page, w) {
  for (const b of (await goi(page, 'get', `/api/bien-ban?trang_thai=nhap&cong_nhan_id=${w.id}`)).ds) {
    const { phien_ban } = await goi(page, 'get', `/api/bien-ban/${b.id}`)
    await goi(page, 'post', `/api/bien-ban/${b.id}/huy`, { data: { phien_ban, ly_do: 'Dọn dữ liệu thử' } })
  }
}
const lapNhap = (page, ds) => goi(page, 'post', '/api/bien-ban', { data: { vi_pham_ids: ds.map((e) => e.id) } })
const chot = (page, b) => goi(page, 'post', `/api/bien-ban/${b.id}/chot`, { data: { phien_ban: b.phien_ban } })

/** Ảnh chụp tờ giấy đã ký, vẽ ngay trong trình duyệt */
async function anhKy(page) {
  const b64 = await page.evaluate(() => {
    const c = Object.assign(document.createElement('canvas'), { width: 620, height: 877 })
    const g = c.getContext('2d')
    g.fillStyle = '#FAFAFA'; g.fillRect(0, 0, 620, 877)
    g.fillStyle = '#333333'; g.fillRect(60, 80, 420, 12); g.fillRect(60, 760, 120, 4)
    return c.toDataURL('image/jpeg', 0.9).split(',')[1]
  })
  return { name: 'IMG_0001.jpg', mimeType: 'image/jpeg', buffer: Buffer.from(b64, 'base64') }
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

test('Cả luồng: gợi ý vi phạm cùng ngày, sửa bản nháp, xem PDF, chốt lấy số, tải bản đã ký, tìm lại theo số', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await boNhapCu(page, w)
  const [a, b, c] = await ghi(page, w, 3)
  const errors = theoDoiLoi(page)

  // từ một vi phạm đúng: gợi ý sẵn vi phạm cùng ngày, nói trước là lần thứ mấy
  await page.goto(`/vi-pham/${b.id}`)
  await hop(page).getByRole('button', { name: 'Lập biên bản' }).click()
  await expect(page.locator('.modal')).toHaveCount(2)
  const h = hop(page)
  for (const e of [a, b, c]) await expect(oChon(h, e.id)).toBeChecked()
  await expect(h).toContainText(w.full_name)
  const goiY = (await goi(page, 'get', `/api/bien-ban/goi-y?vi_pham_id=${b.id}`)).ds
  const lan = (e) => goiY.find((x) => x.id === e.id).lan_thu
  await expect(h.locator('.note')).toContainText(`Đây sẽ là lần thứ ${lan(c)} bị lập biên bản trong 30 ngày. Mức xử lý: `)
  for (const e of goiY) await oChon(h, e.id).uncheck()
  await expect(h.locator('.note')).toHaveText('Chọn ít nhất một vi phạm.')
  await expect(h.getByRole('button', { name: 'Tạo bản nháp' })).toBeDisabled()
  for (const e of [a, b]) await h.locator('label', { hasText: e.mo_ta }).click()     // bấm cả dòng, không chỉ ô vuông
  await sach(page, 'hộp lập biên bản')
  await h.getByRole('button', { name: 'Tạo bản nháp' }).click()

  // bản nháp: PDF xem ngay trong trang, sửa rồi phải lưu mới chốt được
  await expect(page).toHaveURL(/\/vi-pham\/bien-ban\/\d+$/)
  await expect(page.locator('.modal, .modal-backdrop')).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Bản nháp biên bản' })).toContainText('Bản nháp')
  await thay(page, 'Đã tạo bản nháp biên bản')
  await expect(page.locator('.page')).toContainText('Vi phạm đưa vào biên bản (2)')
  await expect(oChon(page, a.id)).toBeChecked()
  await expect(oChon(page, c.id)).not.toBeChecked()                                  // vẫn hiện để thêm vào
  const src1 = await khungPdf(page).getAttribute('src')
  const pdf = await page.request.get(src1)
  expect([pdf.status(), pdf.headers()['content-type'], (await pdf.body()).subarray(0, 5).toString()]).toEqual([200, 'application/pdf', '%PDF-'])

  await expect(nut(page, 'Lưu bản nháp')).toBeDisabled()
  await expect(nut(page, 'Chốt để in')).toBeEnabled()
  await oChon(page, c.id).check()
  await expect(page.locator('.bb-trang .note.info')).toContainText(`lần thứ ${lan(c)} `)
  await page.getByLabel(/^Nội dung nhắc nhở/).fill('Không hút thuốc trong khu vực thi công.')
  await expect(nut(page, 'Chốt để in')).toBeDisabled()
  await expect(page.locator('.page')).toContainText('Lưu bản nháp trước, xem lại bản in rồi chốt.')
  await expect(page.locator('.bb-xem')).toContainText('Chưa có phần đang sửa')
  await sach(page, 'bản nháp đang sửa')
  // gõ thêm trong lúc đang lưu: phần gõ thêm không mất, vẫn là phần chưa lưu
  await page.route(`**${new URL(page.url()).pathname.replace('/vi-pham', '/api')}`, async (r) => {
    if (r.request().method() === 'PATCH') await new Promise((xong) => { setTimeout(xong, 600) })
    return r.continue()
  })
  await nut(page, 'Lưu bản nháp').click()
  await page.getByLabel(/^Ý kiến của người lao động/).fill('Tôi xin nhận lỗi.')
  await thay(page, 'Đã lưu bản nháp')
  await expect(page.getByLabel(/^Ý kiến của người lao động/)).toHaveValue('Tôi xin nhận lỗi.')
  await expect(nut(page, 'Chốt để in')).toBeDisabled()
  await expect(page.getByRole('alert').filter({ hasText: 'Người khác' })).toHaveCount(0)
  await nut(page, 'Lưu bản nháp').click()
  await expect(nut(page, 'Chốt để in')).toBeEnabled()
  await expect(page.locator('.page')).toContainText('Vi phạm đưa vào biên bản (3)')
  await expect(khungPdf(page)).not.toHaveAttribute('src', src1)                      // nội dung đổi thì khung PDF tải lại
  await expect(page.locator('.bb-xem')).not.toContainText('Chưa có phần đang sửa')

  await nut(page, 'Chốt để in').click()
  await expect(hop(page)).toContainText(`${w.code} ${w.full_name}, 3 vi phạm, lần thứ ${lan(c)}: `)
  await hop(page).getByRole('button', { name: 'Huỷ' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await nut(page, 'Chốt để in').click()
  await hop(page).getByRole('button', { name: 'Chốt để in' }).click()

  // đã chốt: có số, không còn ô nhập, mở để in được
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(/^Biên bản BB-\d{4}-\d{4}Chờ ký$/)
  const so = (await page.getByRole('heading', { level: 1 }).textContent()).match(/BB-\d{4}-\d{4}/)[0]
  await thay(page, `Đã chốt biên bản ${so}`)
  await expect(page.locator('.page').locator('textarea, input[type=checkbox]')).toHaveCount(0)
  await expect(page.locator('.kv')).toContainText(new RegExp(`Lần thứ\\s*${lan(c)} \\(tính trong 30 ngày\\)`
    + '.*Nội dung nhắc nhở\\s*Không hút thuốc trong khu vực thi công\\..*Người chốt\\s*Giám sát demo', 's'))
  await expect(page.getByRole('link', { name: 'Mở để in' })).toHaveAttribute('href', /\/api\/bien-ban\/\d+\/pdf\?v=/)
  await sach(page, 'biên bản chờ ký')
  const url = page.url()
  expect(errors, errors.join('\n')).toEqual([])

  // tải bản đã ký: sai loại thì máy chủ từ chối, biên bản vẫn chờ ký
  const oTep = page.getByLabel('Bản đã ký', { exact: true })
  await oTep.setInputFiles({ name: 'ghi-chu.pdf', mimeType: 'application/pdf', buffer: Buffer.from('không phải PDF') })
  await expect(hop(page)).toContainText('Lưu xong thì không đổi tệp, không huỷ biên bản được nữa.')
  await hop(page).getByRole('button', { name: 'Lưu bản đã ký' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await thay(page, 'Chỉ nhận tệp JPG, PNG hoặc PDF')
  await oTep.setInputFiles({ name: 'to-qua.jpg', mimeType: 'image/jpeg', buffer: Buffer.alloc(40 * 1024 * 1024, 1) })
  await thay(page, /Tệp lớn hơn \d+ MB/)
  await expect(page.locator('.modal')).toHaveCount(0)
  await oTep.setInputFiles(await anhKy(page))
  await expect(hop(page).getByAltText('Bản đã ký vừa chọn')).toBeVisible()
  await sach(page, 'hỏi trước khi lưu bản đã ký')
  await hop(page).getByRole('button', { name: 'Lưu bản đã ký' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(`Biên bản ${so}Đã ký`)
  await expect(page.locator('.bb-nut')).toHaveCount(0)                               // đã ký: không sửa, không huỷ
  await expect.poll(() => page.getByAltText('Bản đã ký', { exact: true }).evaluate((o) => o.naturalWidth)).toBe(620)
  await page.getByRole('button', { name: 'Bản in' }).click()
  await expect(khungPdf(page)).toHaveAttribute('title', 'Bản in')
  await sach(page, 'biên bản đã ký')

  // từ vi phạm thấy số, bấm mở được; không lập thêm được nữa
  await page.goto(`/vi-pham/${a.id}`)
  await expect(hop(page).locator('.kv')).toContainText(new RegExp(`Biên bản\\s*${so}\\s*Đã ký`))
  await expect(page.locator('.modal-footer')).toHaveCount(0)
  await hop(page).getByRole('link', { name: so }).click()
  await expect(page).toHaveURL(url)
  await expect(page.locator('.modal, .modal-backdrop')).toHaveCount(0)
  expect(await page.evaluate(() => document.body.style.overflow)).not.toBe('hidden') // trang cuộn được sau khi rời hộp thoại

  // danh sách: tìm theo số, lọc trạng thái, bỏ lọc
  await page.getByRole('link', { name: 'Danh sách biên bản' }).click()
  await page.getByLabel('Số biên bản').fill(so.slice(-4))
  await expect(page).toHaveURL(new RegExp(`so=${so.slice(-4)}$`))
  const dong = page.locator('.sg-table tbody tr.clickable', { hasText: so })
  await expect(dong).toContainText(new RegExp(`${w.full_name}.*3 vi phạm.*Lần ${lan(c)}.*Giám sát demo.*Đã ký`, 's'))
  await page.getByLabel('Trạng thái').selectOption({ label: 'Chờ ký' })
  await expect(dong).toHaveCount(0)
  await page.getByRole('button', { name: 'Bỏ lọc' }).click()
  await expect(page.getByLabel('Số biên bản')).toHaveValue('')
  await expect(dong).toHaveCount(1)
  await sach(page, 'danh sách biên bản')
  await page.getByRole('tab', { name: 'Vi phạm' }).click()
  await expect(page).toHaveURL(/\/vi-pham$/)
})

test('Huỷ: bản nháp có sẵn thì mở để thêm, huỷ bắt buộc lý do, số đã cấp không dùng lại, vi phạm lập lại được', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const [, w] = await congNhan(page)
  await boNhapCu(page, w)
  const [a, b] = await ghi(page, w, 2, 2)
  const d = await lapNhap(page, [a])
  const errors = theoDoiLoi(page)

  await page.goto(`/vi-pham/${b.id}`)
  await hop(page).getByRole('button', { name: 'Lập biên bản' }).click()
  await expect(hop(page)).toContainText('Người này đang có một bản nháp chưa chốt.')
  await expect(hop(page).getByRole('button', { name: 'Tạo bản nháp' })).toHaveCount(0)
  await hop(page).getByRole('link', { name: 'Mở bản nháp' }).click()
  await expect(page).toHaveURL(new RegExp(`/vi-pham/bien-ban/${d.id}$`))
  await expect(page.locator('.modal, .modal-backdrop')).toHaveCount(0)
  await oChon(page, b.id).check()
  await nut(page, 'Lưu bản nháp').click()
  await expect(page.locator('.page')).toContainText('Vi phạm đưa vào biên bản (2)')

  await nut(page, 'Huỷ bản nháp').click()
  await hop(page).getByRole('button', { name: 'Huỷ bản nháp' }).click()
  await expect(hop(page)).toContainText('Bắt buộc ghi lý do')
  await hop(page).locator('textarea').fill('Chọn nhầm vi phạm')
  await hop(page).getByRole('button', { name: 'Huỷ bản nháp' }).click()
  await expect(page.locator('.kv')).toContainText(/Lý do huỷ\s*Chọn nhầm vi phạm.*Người huỷ\s*Giám sát demo/s)
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Đã huỷ')
  await expect(page.locator('.bb-nut, .bb-xem')).toHaveCount(0)                      // bản nháp đã huỷ thì không có gì để in
  await sach(page, 'bản nháp đã huỷ')

  // lập lại từ đúng vi phạm đó, chốt rồi huỷ: biên bản giữ số, in có chữ đã huỷ
  const d1 = await chot(page, await lapNhap(page, [a]))
  await page.goto(`/vi-pham/bien-ban/${d1.id}`)
  await nut(page, 'Huỷ biên bản').click()
  await expect(hop(page)).toContainText(`Số ${d1.so} không dùng lại. Các vi phạm trong này lập được biên bản khác.`)
  await hop(page).getByRole('button', { name: 'Đóng' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await nut(page, 'Huỷ biên bản').click()
  await hop(page).locator('textarea').fill('Ghi sai tên')
  await hop(page).getByRole('button', { name: 'Huỷ biên bản' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(`Biên bản ${d1.so}Đã huỷ`)
  await expect(khungPdf(page)).toBeVisible()
  await sach(page, 'biên bản đã huỷ')
  await page.goto(`/vi-pham/${a.id}`)
  await expect(hop(page).getByRole('button', { name: 'Lập biên bản' })).toBeVisible()
  await expect(hop(page).locator('.kv')).not.toContainText('Biên bản')
  const d2 = await chot(page, await lapNhap(page, [a, b]))
  expect(Number(d2.so.slice(-4))).toBe(Number(d1.so.slice(-4)) + 1)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Huỷ bản nháp mà trang tải lại chậm: chữ trong hộp giữ nguyên tới lúc đóng', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await boNhapCu(page, w)
  const d = await lapNhap(page, await ghi(page, w, 1, 4))
  await page.goto(`/vi-pham/bien-ban/${d.id}`)
  await nut(page, 'Huỷ bản nháp').click()
  await hop(page).locator('textarea').fill('Chọn nhầm vi phạm')
  let tha
  const choTha = new Promise((r) => { tha = r })
  await page.route(`**/api/bien-ban/${d.id}`, async (r) => { await choTha; await r.continue() })   // giữ lần tải lại sau khi huỷ
  await hop(page).getByRole('button', { name: 'Huỷ bản nháp' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Đã huỷ')
  await expect(hop(page)).toContainText(/Huỷ bản nháp này\?\s*Các vi phạm trong này lập được biên bản khác\./)
  await sach(page, 'hộp đang chờ đóng')
  tha()
  await expect(page.locator('.modal')).toHaveCount(0)
})

test('Chốt xong mà trang tải lại chậm: hộp bản đã ký mở trong lúc đó không bị đóng theo hộp chốt', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await boNhapCu(page, w)
  const d = await lapNhap(page, await ghi(page, w, 1, 4))
  await page.goto(`/vi-pham/bien-ban/${d.id}`)
  await nut(page, 'Chốt để in').click()
  let tha
  const choTha = new Promise((r) => { tha = r })
  await page.route(`**/api/bien-ban/${d.id}`, async (r) => { await choTha; await r.continue() })   // giữ lần tải lại sau khi chốt
  await hop(page).getByRole('button', { name: 'Chốt để in' }).click()
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Chờ ký')
  await page.getByLabel('Bản đã ký', { exact: true }).setInputFiles(await anhKy(page))
  await expect(hop(page)).toContainText('Lưu bản đã ký?')
  tha()
  await hop(page).getByRole('button', { name: 'Lưu bản đã ký' }).click()                           // nút mở khoá khi trang tải lại xong
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Đã ký')
  await expect(page.locator('.modal')).toHaveCount(0)
})

test('Hai người cùng mở một bản nháp: phần đang gõ không mất, không ghi đè, người kia chốt thì hết sửa', async ({ page, browser }) => {
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await boNhapCu(page, w)
  const [a] = await ghi(page, w, 1, 3)
  const d = await lapNhap(page, [a])
  await page.goto(`/vi-pham/bien-ban/${d.id}`)
  const noiDung = page.getByLabel(/^Nội dung nhắc nhở/)
  await noiDung.fill('Tôi đang gõ dở')

  const khac = await browser.newContext()
  const p2 = await khac.newPage()
  await dangNhap(p2, 'quantri')
  const sua = (phien_ban, them) => goi(p2, 'patch', `/api/bien-ban/${d.id}`, { data: { phien_ban, ...them } })
  const d2 = await sua(d.phien_ban, { noi_dung: 'Người khác vừa ghi' })              // máy chủ báo tin, trang này tự tải lại
  await expect(page.getByRole('alert')).toContainText('Người khác vừa sửa bản nháp này nên chưa lưu được phần bạn đang sửa.')
  await expect(noiDung).toHaveValue('Tôi đang gõ dở')
  await expect(nut(page, 'Lưu bản nháp')).toBeDisabled()
  await expect(nut(page, 'Chốt để in')).toBeDisabled()
  await sach(page, 'người khác vừa sửa')
  await page.getByRole('button', { name: 'Bỏ phần đang sửa, xem bản mới' }).click()
  await expect(noiDung).toHaveValue('Người khác vừa ghi')
  await expect(nut(page, 'Chốt để in')).toBeEnabled()

  // đang hỏi chốt thì người kia lại sửa: máy chủ không cho chốt bản chưa xem
  await page.route('**/ws/**', (r) => r.abort())
  await page.route(`**/api/bien-ban/${d.id}`, (r) => r.fulfill({ json: d2 }))        // trang này chưa kịp biết tin
  await nut(page, 'Chốt để in').click()
  const d3 = await sua(d2.phien_ban, { nguoi_chung_kien: 'Lê Văn Tám' })
  await hop(page).getByRole('button', { name: 'Chốt để in' }).click()
  await thay(page, 'Biên bản vừa thay đổi so với bản bạn đang xem. Hãy xem lại rồi làm lại.')
  await page.unroute(`**/api/bien-ban/${d.id}`)
  await page.reload()
  await expect(page.getByLabel(/^Người chứng kiến/)).toHaveValue('Lê Văn Tám')

  // đang gõ thì người kia chốt: không còn ô nhập, nói rõ vì sao phần đang gõ không lưu được
  await noiDung.fill('Chưa kịp lưu')
  const { so } = await chot(p2, d3)
  await khac.close()
  await expect(page.getByRole('heading', { level: 1 })).toHaveText(`Biên bản ${so}Chờ ký`)
  await expect(page.locator('.page').locator('textarea')).toHaveCount(0)
  await expect(page.getByRole('alert')).toContainText('Người khác vừa chốt hoặc huỷ bản nháp này nên phần bạn đang sửa không lưu được.')
  await page.getByRole('button', { name: 'Bỏ phần đang sửa, xem bản mới' }).click()
  await expect(page.locator('.page .note.warn')).toHaveCount(0)
  await expect(page.locator('.kv')).not.toContainText('Chưa kịp lưu')
})

test('Có vi phạm còn đang diễn ra: chưa cho chốt và nói rõ vì sao, hết thì chốt được ngay', async ({ page }) => {
  const kn = await noiTin(page)
  await dangNhap(page, 'giamsat')
  const [w] = await congNhan(page)
  await boNhapCu(page, w)
  const [a] = await ghi(page, w, 1, 4)
  const d = await lapNhap(page, [a])
  const cau = `Vi phạm số ${a.id} còn đang diễn ra nên chưa chốt được. Chờ camera ghi nhận xong, hoặc bỏ vi phạm đó ra khỏi biên bản.`
  const that = await goi(page, 'get', `/api/bien-ban/${d.id}`)
  const tuCamera = { loai: 'thieu_bao_ho', loai_ghi_tay: null, mon_thieu: ['hardhat'], camera: { id: 1, ten: 'Camera phòng lab' }, dang_mo: true, ket_thuc_luc: null }
  let tra = { ...that, chua_chot_duoc: cau, vi_pham: that.vi_pham.map((e) => ({ ...e, ...tuCamera })) }
  await page.route(`**/api/bien-ban/${d.id}`, (r) => r.fulfill({ json: tra }))
  await page.goto(`/vi-pham/bien-ban/${d.id}`)
  await expect(page.locator('.page')).toContainText(cau)
  await expect(page.locator('.bb-ds')).toContainText(/Đang diễn ra.*Thiếu mũ bảo hộ.*Camera phòng lab/s)
  await expect(nut(page, 'Chốt để in')).toBeDisabled()
  await sach(page, 'bản nháp có vi phạm đang diễn ra')
  tra = that
  await kn.gui({ loai: 'vi_pham', thay_doi: ['dong'], ids: [a.id] })
  await expect(nut(page, 'Chốt để in')).toBeEnabled()
  await expect(toast(page)).toHaveCount(0)                                           // chỉ làm mới, không báo "Vi phạm mới"

  // người có rất nhiều vi phạm: một biên bản tối đa 50
  tra = { ...that, co_the_them: Array.from({ length: 50 }, (_, i) => ({ ...that.vi_pham[0], id: 900_000 + i })) }
  await kn.gui({ loai: 'vi_pham', thay_doi: ['xac_minh'], ids: [900_000] })
  const o = page.locator('.bb-chon input')
  await expect(o).toHaveCount(51)
  await o.evaluateAll((ds) => ds.forEach((x) => x.checked || x.click()))
  await expect(page.locator('.page')).toContainText('Một biên bản có tối đa 50 vi phạm, hãy bỏ bớt.')
  await expect(nut(page, 'Lưu bản nháp')).toBeDisabled()
  await o.last().uncheck()
  await expect(nut(page, 'Lưu bản nháp')).toBeEnabled()
})

// [tài khoản, lập và sửa được, xem được]
for (const [user, suaDuoc, xemDuoc] of [['quantri', true, true], ['giamsat', true, true], ['chihuy', false, true], ['totruong', false, true],
  ['nhansu', false, false], ['baove', false, false]]) {
  test(`${user}: ${suaDuoc ? 'lập, sửa, chốt, huỷ được' : xemDuoc ? 'chỉ xem được' : 'không xem được'} biên bản`, async ({ page }) => {
    await dangNhap(page, 'totruong')
    const cuaTo = new Set((await congNhan(page)).map((x) => x.id))
    await dangNhap(page, 'quantri')
    const ds = await congNhan(page)
    const [w, w2] = [ds.find((x) => cuaTo.has(x.id)), ds.find((x) => !cuaTo.has(x.id))]
    const lap = async (x) => { await boNhapCu(page, x); return lapNhap(page, await ghi(page, x, 1, 5)) }
    const nhap = await lap(w)
    const [v] = nhap.vi_pham
    const khacTo = await chot(page, await lap(w2))                                   // biên bản của người ngoài tổ của totruong

    await dangNhap(page, user)
    const errors = theoDoiLoi(page)
    await page.goto('/vi-pham/bien-ban')
    const dong = (b) => page.locator(`.sg-table tbody tr.clickable:has(a[href="/vi-pham/bien-ban/${b.id}"])`)
    if (xemDuoc) {
      await expect(dong(nhap)).toHaveCount(1)
      await expect(dong(khacTo)).toHaveCount(user === 'totruong' ? 0 : 1)
      await dong(nhap).click()
      await expect(khungPdf(page)).toBeVisible()
      await expect(page.locator('.bb-nut').getByRole('button')).toHaveText(suaDuoc ? ['Huỷ bản nháp', 'Lưu bản nháp', 'Chốt để in'] : [])
      await expect(page.locator('.page').locator('textarea')).toHaveCount(suaDuoc ? 2 : 0)
      await sach(page, `${user}: bản nháp`)
      await page.goto(`/vi-pham/${v.id}`)
      await expect(hop(page).locator('.kv')).toContainText(/Biên bản\s*Bản nháp biên bản/)
    } else {
      await expect(page.locator('.sidebar__label').first()).toBeVisible()
      await expect(page.getByRole('heading', { name: 'Biên bản' })).toHaveCount(0)
    }
    await page.waitForLoadState('networkidle').catch(() => {})
    expect(errors, errors.join('\n')).toEqual([])
    if (user === 'totruong') {
      await page.goto(`/vi-pham/bien-ban/${khacTo.id}`)
      await expect(page.locator('.page')).toContainText('Biên bản này không thuộc tổ của bạn')
    }

    // gọi thẳng API, kể cả đường dẫn tệp: cũng phải bị chặn
    const ma = async (cach, duong, them) => (await page.request[cach](`/api/bien-ban${duong}`, them)).status()
    for (const duong of ['', `/${nhap.id}`, `/${nhap.id}/pdf`]) expect(await ma('get', duong), `${user} xem ${duong}`).toBe(xemDuoc ? 200 : 403)
    for (const duong of [`/${khacTo.id}`, `/${khacTo.id}/pdf`, `/${khacTo.id}/ban-ky`]) {
      const duoc = xemDuoc && user !== 'totruong'
      expect(await ma('get', duong), `${user} xem ${duong}`).toBe(!duoc ? 403 : duong.endsWith('ban-ky') ? 404 : 200)   // 404: chưa có bản ký
    }
    const phien_ban = 'x'.repeat(16)                                                 // dấu sai: người có quyền thì 409, không đổi gì
    for (const [cach, duong, them] of [['post', '', { data: { vi_pham_ids: [0] } }], ['patch', `/${nhap.id}`, { data: { phien_ban } }],
      ['post', `/${nhap.id}/chot`, { data: { phien_ban } }], ['post', `/${nhap.id}/huy`, { data: { phien_ban, ly_do: 'thử' } }],
      ['post', `/${khacTo.id}/ban-ky`, { multipart: { phien_ban, file: await anhKy(page) } }], ['get', `/goi-y?vi_pham_id=${v.id}`]]) {
      expect(await ma(cach, duong, them), `${user} ${cach} ${duong}`).toBe(suaDuoc ? 409 : 403)
    }
  })
}

for (const [ten, width, height] of [['1366x768', 1366, 768], ['điện thoại', 390, 844]]) {
  test(`${ten}: lập, sửa, chốt, xem biên bản dùng được và không tràn ngang`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await dangNhap(page, 'giamsat')
    const [w] = await congNhan(page)
    await boNhapCu(page, w)
    const dai = `, ${'mô tả rất dài để thử xuống dòng '.repeat(4)}${'x'.repeat(80)}`
    const ds = await ghi(page, w, 3, 6, dai)
    const errors = theoDoiLoi(page)
    const khongTran = async (o) => {
      const thua = await page.evaluate((o) => [document.documentElement, ...document.querySelectorAll(o)].map((x) => x.scrollWidth - x.clientWidth),
        '.modal-content, .modal-body, .bb-ds, .sg-card')
      expect(thua, o).toEqual(thua.map(() => 0))
    }
    await page.goto(`/vi-pham/${ds[0].id}`)
    await hop(page).getByRole('button', { name: 'Lập biên bản' }).click()
    await expect(oChon(hop(page), ds[2].id)).toBeChecked()
    await khongTran('hộp lập biên bản')
    await expect(hop(page).getByRole('button', { name: 'Tạo bản nháp' })).toBeInViewport({ ratio: 1 })
    await hop(page).getByRole('button', { name: 'Tạo bản nháp' }).click()
    await expect(page).toHaveURL(/\/vi-pham\/bien-ban\/\d+$/)
    await page.getByLabel(/^Ý kiến của người lao động/).fill(`Tôi xin nhận lỗi.\n${'y'.repeat(120)}`)
    await nut(page, 'Lưu bản nháp').click()
    await expect(nut(page, 'Chốt để in')).toBeEnabled()
    if (width < 768) {                                                               // điện thoại không xem được PDF trong trang: nút mở riêng
      await expect(khungPdf(page)).toHaveCount(0)
      await expect(page.getByRole('link', { name: 'Mở tệp PDF' })).toHaveAttribute('href', /\/pdf\?v=/)
    } else {
      await expect(khungPdf(page)).toBeVisible()
      const o = await khungPdf(page).boundingBox()
      expect(o.width).toBeGreaterThan(500)
    }
    await khongTran('bản nháp')
    await sach(page, `${ten}: bản nháp`)
    await nut(page, 'Chốt để in').click()
    await hop(page).getByRole('button', { name: 'Chốt để in' }).click()
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Chờ ký')
    await expect(page.getByRole('button', { name: 'Tải bản đã ký lên' })).toBeVisible()
    await khongTran('chờ ký')
    await page.getByRole('link', { name: 'Danh sách biên bản' }).click()
    const dong = page.locator(width < 768 ? 'a.vp-item' : 'tr.clickable').first()
    await expect(dong).toContainText(/BB-\d{4}-\d{4}/)
    await khongTran('danh sách')
    await sach(page, `${ten}: danh sách`)
    expect(errors, errors.join('\n')).toEqual([])
  })
}
