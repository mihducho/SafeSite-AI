import { expect, test } from '@playwright/test'

// Kịch bản DA7 bước 3: trang Ca làm, ca của tổ, trang Phân ca, trang Lễ, ngừng việc, phép từ ngày đến ngày, chấm bù nhiều người, giờ "(hôm sau)"
// của ca đêm, lượt kiểm tra không lưu ảnh vì trùng, dòng "Ca hôm nay" ở màn hình cổng, màn hình điện thoại 390 px.
// Chạy như cham_cong.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, ca chung là ca ban ngày nghỉ Chủ nhật, mỗi tổ có ít nhất một công
// nhân vào làm từ trước, có ngày đã qua mà hai người cùng vắng, cổng khác 8000:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test ca_lam
// CÓ GHI vào CSDL: mỗi bài tự dọn cả khi hỏng giữa chừng (xem don). Ca không xoá được nên chỉ ngưng dùng; tên ca kèm mốc thời gian nên chạy lại
// không trùng. Nhật ký vẫn còn. Không chạy trên CSDL thật. Lượt quét ở cổng chỉ camera tạo được, nên lượt trùng ảnh và lượt ở màn hình cổng là
// GIẢ; cách máy chủ tính: tests/test_da7_buoc3.py.

const PASSWORD = process.env.DEMO_PASSWORD
const MOC = Date.now().toString().slice(-9)
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(phan_ca|ca_chung|gio_cong|chu_nhat|ghi_de|nghi_ngan|phep_theo_gio|ngay_le|ngung_viec|nghi_le|nghi_tuan|nghi_phep|nghi_ca_ngay|chua_vao|thieu_gio_ra|du_cong|ngoai_gio_vao|sap_het_ca|cho_duyet|da_duyet|tu_choi|undefined|null|NaN|Invalid Date)\b/

const don = []   // việc dọn của bài đang chạy, làm ngược từ cuối lên
test.beforeAll(() => {
  if (!PASSWORD) throw new Error('Đặt biến môi trường DEMO_PASSWORD (mật khẩu 6 tài khoản demo) trước khi chạy')
})
test.afterEach(async ({ page }) => {
  if (!don.length) return
  await page.unrouteAll({ behavior: 'ignoreErrors' })
  await dangNhap(page, 'quantri')
  while (don.length) await don.pop()(page)
})

async function dangNhap(page, user) {
  await page.goto('about:blank')   // rời trang đang mở trước: máy chậm thì ảnh còn tải dở, xoá cookie rồi nó nhận 401 và bài báo lỗi oan
  await page.context().clearCookies()
  await page.goto('/login')
  await page.locator('#username').fill(user)
  await page.locator('#password').fill(PASSWORD)
  await page.locator('form button[type=submit]').click()
  await expect(page.locator('.sidebar, .gs-box').first()).toBeVisible()
}

/** Lỗi JavaScript và API trả lỗi; cho = các lỗi bài đó cố ý gây ra */
function theoDoiLoi(page, cho = []) {
  const errors = []
  page.on('pageerror', (e) => errors.push(`JS: ${e.message}`))
  page.on('response', (r) => {
    const u = new URL(r.url())
    const loi = `API ${r.status()} ${u.pathname}`
    if (u.pathname.startsWith('/api/') && r.status() >= 400 && u.pathname !== '/api/toi' && !cho.includes(loi)) errors.push(loi)
  })
  return errors
}

async function sach(page, ten) {
  const text = await page.locator('body').innerText()
  expect(text, `${ten}: emoji`).not.toMatch(EMOJI)
  expect(text, `${ten}: mã kỹ thuật`).not.toMatch(MA_KY_THUAT)
}

async function goi(page, cach, duong, data) {
  const r = await page.request[cach](duong, data && { data })
  expect(r.ok(), `${cach} ${duong}: ${r.status()} ${r.ok() ? '' : await r.text()}`).toBe(true)
  return r.json()
}

const hop = (page) => page.locator('.modal').last()
const nutHop = (page, name) => hop(page).getByRole('button', { name, exact: true })
const toast = (page, chu) => expect(page.locator('.toast-item', { hasText: chu }).first()).toBeVisible()
const dongBang = (page, chu) => page.locator('.sg-table tbody tr', { hasText: chu })
const ngayVN = (iso) => iso.split('-').reverse().join('/')
const homNay = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date())
const congNgay = (iso, n) => new Date(Date.parse(`${iso}T00:00:00Z`) + n * 864e5).toISOString().slice(0, 10)
const thuHai = (iso) => congNgay(iso, -((new Date(`${iso}T00:00:00Z`).getUTCDay() + 6) % 7))
const gioCa = (ca) => `${ca.start_time}–${ca.end_time}${ca.qua_dem ? ' (hôm sau)' : ''}`

/** Thêm một ca đêm để thử; hết bài thì ngưng. Cần quyền quản trị */
async function caThu(page) {
  const ca = await goi(page, 'post', '/api/ca', { name: `Playwright ca đêm ${MOC}-${test.info().title.length}`, start_time: '22:00', end_time: '06:00', break_start: '01:30', break_minutes: 60 })
  don.push((p) => ngungCa(p, ca.name))
  return ca
}
async function ngungCa(page, ten) {
  for (const ca of (await goi(page, 'get', '/api/ca')).ds) if (ca.name === ten && ca.dang_dung) await goi(page, 'post', `/api/ca/${ca.id}/ngung`, {})
}

/** Một công nhân và một thứ Hai (từ tuần sau) mà cả tuần đó và ba ngày đầu tuần kế đều là ngày làm việc thường: theo ca ban ngày, chưa phân ca, không lễ, không phép */
async function tuanTrong(page) {
  const dau = congNgay(thuHai(homNay()), 7)
  const { ds, cac_ca: cacCa } = await goi(page, 'get', `/api/phan-ca?tu=${dau}&den=${congNgay(dau, 55)}`)
  const banNgay = new Set(cacCa.filter((c) => !c.qua_dem).map((c) => c.id))
  const thuong = (o) => o && banNgay.has(o.ca_id) && o.nguon !== 'phan_ca' && !o.da_co_cong && !o.nghi_tuan && !o.ten_ngay_le && !o.ngung_viec
  for (const r of ds) {
    const coPhep = new Set((await goi(page, 'get', `/api/phep?worker_id=${r.worker_id}`)).ds.map((p) => p.ngay))
    for (let t2 = dau; t2 <= congNgay(dau, 42); t2 = congNgay(t2, 7)) {
      const ngayLam = [0, 1, 2, 3, 4, 5, 7, 8, 9].map((n) => congNgay(t2, n))
      if (r.ngay[congNgay(t2, 6)]?.nghi_tuan && ngayLam.every((d) => thuong(r.ngay[d]) && !coPhep.has(d))) {
        return { cn: { id: r.worker_id, ma: r.ma, ten: r.ho_ten, to: r.to_doi }, t2, caCu: cacCa.find((c) => c.id === r.ngay[t2].ca_id) }
      }
    }
  }
  throw new Error('CSDL không có công nhân nào rảnh một tuần rưỡi liền')
}

/** Ngày đã qua gần nhất (trước hôm qua, để ca đêm của ngày đó cũng hết rồi) có ít nhất soNguoi người vắng */
async function ngayVang(page, soNguoi) {
  for (let n = 2; n <= 25; n++) {
    const ngay = congNgay(homNay(), -n)
    const vang = (await goi(page, 'get', `/api/bang-cong?ngay=${ngay}`)).ds.filter((r) => r.trang_thai_ngay === 'vang')
    if (vang.length >= soNguoi) return { ngay, vang: vang.slice(0, soNguoi) }
  }
  throw new Error(`CSDL không còn ngày nào có ${soNguoi} người vắng`)
}
async function huyPhien(page, ngay, ids) {
  for (const r of (await goi(page, 'get', `/api/bang-cong?ngay=${ngay}`)).ds) {
    if (ids.includes(r.worker_id)) for (const s of r.phien) if (s.trang_thai !== 'huy') await goi(page, 'post', `/api/phien/${s.id}/huy`, { ly_do: 'Playwright: dọn' })
  }
}

test('Ca làm: thêm ca đêm, sửa giờ, ngưng rồi dùng lại; trùng tên thì báo lỗi ngay trong hộp', async ({ page }) => {
  const ten = `Playwright ca đêm ${MOC}`
  don.push((p) => ngungCa(p, ten))
  await dangNhap(page, 'quantri')
  const errors = theoDoiLoi(page, ['API 400 /api/ca'])
  await page.goto('/cau-hinh-ca')
  const them = async (tenCa) => {
    await page.getByRole('button', { name: 'Thêm ca' }).click()
    const h = hop(page)
    await h.getByLabel('Tên ca').fill(tenCa)
    await h.getByLabel('Giờ bắt đầu', { exact: true }).fill('22:00')
    await h.getByLabel('Giờ kết thúc').fill('06:00')
    await h.getByLabel('Giờ bắt đầu nghỉ').fill('01:30')
    await h.getByLabel('Số phút nghỉ').fill('60')
    await expect(h).toContainText('22:00 – 06:00 (hôm sau)')
    await expect(h.locator('.timeline__dem')).toBeVisible()   // thanh minh hoạ có vạch nửa đêm
    await nutHop(page, 'Thêm ca').click()
  }
  await them(ten)
  await toast(page, `Đã thêm ${ten}`)
  const dong = dongBang(page, ten)
  for (const chu of ['22:00–06:00 (hôm sau)', 'giờ chuẩn 7 giờ', '60 phút, từ 01:30', 'Chủ nhật', 'Đang dùng']) await expect(dong).toContainText(chu)
  await expect(dong).not.toContainText('Ca chung')

  await them(ten.toUpperCase())
  await expect(hop(page).locator('.note.bad')).toContainText(`Đã có ca tên ${ten.toUpperCase()}`)
  await expect(hop(page).getByLabel('Giờ kết thúc')).toHaveValue('06:00')   // những gì đã nhập còn nguyên
  await sach(page, 'hộp Thêm ca')
  await nutHop(page, 'Huỷ').click()

  await dong.getByRole('button', { name: 'Sửa' }).click()
  await hop(page).getByLabel('Giờ kết thúc').fill('05:30')
  await nutHop(page, 'Lưu ca làm').click()
  await toast(page, `Đã lưu ${ten}`)
  await expect(dong).toContainText('22:00–05:30 (hôm sau)')

  await dong.getByRole('button', { name: 'Ngưng dùng' }).click()
  await nutHop(page, 'Ngưng dùng').click()
  await toast(page, `Đã ngưng dùng ${ten}`)
  await expect(dong).toContainText('Đã ngưng')
  await dong.getByRole('button', { name: 'Dùng lại' }).click()
  await toast(page, `Đã dùng lại ${ten}`)
  await expect(dong).toContainText('Đang dùng')
  await sach(page, 'trang Ca làm')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Ngưng ca chung: hỏi lại, nêu ca sẽ thay vào; bấm Huỷ thì không đổi gì', async ({ page }) => {
  await dangNhap(page, 'quantri')
  await caThu(page)
  const truoc = await goi(page, 'get', '/api/ca')
  const chung = truoc.ds.find((c) => c.la_ca_he_thong)
  const thay = truoc.ca_thay_khi_ngung
  const errors = theoDoiLoi(page)
  await page.goto('/cau-hinh-ca')
  const dong = page.locator('.sg-table tbody tr').filter({ has: page.locator('.pill', { hasText: 'Ca chung' }) })
  await expect(dong).toHaveCount(1)
  await expect(dong).toContainText(chung.name)
  await dong.getByRole('button', { name: 'Ngưng dùng' }).click()
  await expect(hop(page)).toContainText(`Ngưng dùng ${chung.name}?`)
  await expect(hop(page)).toContainText(`Ca thay vào: ${thay.name}, ${gioCa(thay)}`)
  if (thay.qua_dem) await expect(hop(page)).toContainText('Đây là ca đêm')
  await expect(hop(page)).toContainText(/Những ngày cũ không có giờ công .*hiện theo ca đó/)
  await sach(page, 'hộp ngưng ca chung')
  await nutHop(page, 'Huỷ').click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await expect(dong).toContainText(chung.name)
  expect(await goi(page, 'get', '/api/ca')).toEqual(truoc)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Ca của tổ: đổi ở trang Tổ đội thì thẻ công nhân hiện ca mới; chuyển tổ thì hỏi từ ngày nào', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const ca = await caThu(page)
  const { cn, caCu } = await tuanTrong(page)
  const to = (await goi(page, 'get', '/api/to-doi')).ds.find((t) => t.name === cn.to)
  don.push((p) => goi(p, 'post', `/api/to-doi/${to.id}/ca-mac-dinh`, { shift_id: to.ca_mac_dinh_id }))
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  await page.goto('/to-doi')
  const nut = page.getByRole('button', { name: `Đổi ca của ${cn.to}` })
  await nut.click()
  await expect(hop(page)).toContainText('Ngày cũ không có giờ công của tổ')
  await expect(hop(page).getByRole('link', { name: 'Phân ca' })).toHaveAttribute('href', new RegExp(`/phan-ca\\?to_doi=${to.id}$`))
  await hop(page).getByLabel('Ca làm').selectOption(String(ca.id))
  await nutHop(page, 'Lưu').click()
  await toast(page, `${cn.to} làm theo ${ca.name}`)
  await expect(page.locator('.sg-card, .team-card, article, section').filter({ has: nut }).last()).toContainText(`${ca.name}, 22:00–06:00 (hôm sau)`)

  await page.goto(`/cong-nhan/${cn.id}`)
  const the = page.locator('.sg-card', { hasText: 'Ca hôm nay' }).first()
  const nguon = (await goi(page, 'get', `/api/cong-nhan/${cn.id}`)).ca_hom_nay
  await expect(the).toContainText(`${nguon.name}, ${gioCa(nguon)}`)
  if (nguon.nguon === 'to') await expect(the).toContainText('ca của tổ')

  await page.getByRole('button', { name: 'Sửa thông tin' }).click()   // chỉ xem ô ngày, không lưu
  const toKhac = (await goi(page, 'get', '/api/to-doi')).ds.find((t) => t.id !== to.id)
  await expect(hop(page).getByLabel('Ở tổ mới từ ngày')).toHaveCount(0)
  await hop(page).getByLabel('Tổ đội').selectOption(String(toKhac.id))
  await expect(hop(page).getByLabel('Ở tổ mới từ ngày')).toHaveValue(homNay())
  await hop(page).getByLabel('Tổ đội').selectOption(String(to.id))
  await expect(hop(page).getByLabel('Ở tổ mới từ ngày')).toHaveCount(0)
  await nutHop(page, 'Huỷ').click()

  await page.goto('/to-doi')
  await nut.click()
  await hop(page).getByLabel('Ca làm').selectOption('')
  await expect(hop(page).getByLabel('Ca làm').locator('option').first()).toHaveText(/^Theo ca chung \(/)
  await nutHop(page, 'Lưu').click()
  await toast(page, `${cn.to} làm theo ca chung`)
  expect((await goi(page, 'get', `/api/cong-nhan/${cn.id}`)).ca_hom_nay.name).toBe(caCu.name)
  await sach(page, 'trang Tổ đội')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Phân ca: xem trước có cảnh báo nghỉ dưới 12 giờ và chưa ghi gì; phân xong thì bỏ được từng ô', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const ca = await caThu(page)
  const { cn, t2, caCu } = await tuanTrong(page)
  const [t3, t4, t5] = [1, 2, 3].map((n) => congNgay(t2, n))
  don.push((p) => goi(p, 'post', '/api/phan-ca/xoa', { worker_ids: [cn.id], tu: t2, den: congNgay(t2, 6) }))
  const nguonCa = async () => {
    const { ds } = await goi(page, 'get', `/api/phan-ca?tu=${t3}&den=${t4}`)
    return Object.values(ds.find((r) => r.worker_id === cn.id).ngay).map((o) => o.nguon)
  }
  await dangNhap(page, 'nhansu')
  const truoc = await nguonCa()
  const errors = theoDoiLoi(page)
  await page.goto(`/phan-ca?tuan=${t2}`)
  const dong = page.locator('.luoi tbody tr', { hasText: cn.ma })
  const o = (iso) => dong.getByRole('button', { name: new RegExp(`, ${ngayVN(iso)}: `) })
  await expect(o(t3)).toContainText(caCu.name)
  await dong.getByRole('checkbox').check()
  const thanh = page.locator('.vp-thanh')
  await expect(thanh).toContainText('Đã chọn 1 người')
  await thanh.getByRole('button', { name: 'Phân ca', exact: true }).click()
  const h = hop(page)
  await h.getByLabel('Ca', { exact: true }).selectOption({ label: `${ca.name}, 22:00–06:00 (hôm sau)` })
  await h.getByLabel('Từ ngày').fill(t3)
  await h.getByLabel('Đến ngày').fill(t4)
  await nutHop(page, 'Kiểm tra rồi phân ca').click()
  await expect(h).toContainText(`Sẽ phân 2 ngày công, từ ${ngayVN(t3)} đến ${ngayVN(t4)}`)
  await expect(h.locator('.note.warn')).toContainText(`Nghỉ giữa hai ca dưới 12 giờ: ${cn.ma} ${cn.ten} ngày ${ngayVN(t5)} (${ca.name} hôm trước hết 06:00, ${caCu.name} vào ${caCu.start_time}, nghỉ `)
  await sach(page, 'xem trước phân ca')
  expect(await nguonCa()).toEqual(truoc)   // mới xem trước, chưa ghi

  await nutHop(page, 'Quay lại').click()
  await expect(h.getByLabel('Từ ngày')).toHaveValue(t3)
  await nutHop(page, 'Kiểm tra rồi phân ca').click()
  await nutHop(page, 'Phân ca').click()
  await toast(page, `Đã phân ${ca.name} cho 1 người, 2 ngày công`)
  await expect(page.locator('.modal')).toHaveCount(0)
  for (const d of [t3, t4]) await expect(o(d)).toHaveClass(/rieng/)
  await expect(o(t3)).toContainText(ca.name)
  await expect(o(t5)).not.toHaveClass(/rieng/)

  await o(t3).click()
  await expect(h).toContainText(`Bỏ phân ca thì về ${caCu.name} ${gioCa(caCu)}`)
  await nutHop(page, 'Bỏ phân ca').click()
  await toast(page, `Đã bỏ phân ca, ngày ${ngayVN(t3)} theo ${caCu.name}`)
  await expect(o(t3)).toContainText(caCu.name)
  await expect(o(t3)).not.toHaveClass(/rieng/)
  await expect(o(t4)).toHaveClass(/rieng/)
  await sach(page, 'trang Phân ca')

  await dangNhap(page, 'totruong')   // tổ trưởng: ngày đã qua chỉ xem
  await page.goto(`/phan-ca?tuan=${congNgay(thuHai(homNay()), -7)}`)
  await expect(page.locator('.o-ca').first()).toBeVisible()
  await expect(page.locator('button.o-ca')).toHaveCount(0)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Ngày lễ: các ngày cố định, gợi ý nghỉ bù, thêm một khoảng, trùng ngày thì báo lỗi; nhân sự chỉ xem', async ({ page }) => {
  const NAM = 2028   // 30/04/2028 là Chủ nhật nên phải nghỉ bù
  await dangNhap(page, 'quantri')
  const cu = new Set((await goi(page, 'get', `/api/ngay-le?nam=${NAM}`)).ds.map((x) => x.id))
  don.push(async (p) => {
    for (const x of (await goi(p, 'get', `/api/ngay-le?nam=${NAM}`)).ds) if (!cu.has(x.id)) await goi(p, 'delete', `/api/ngay-le/${x.id}`)
  })
  const errors = theoDoiLoi(page, ['API 400 /api/ngay-le'])
  const moNam = async () => {
    await page.goto('/ngay-nghi')
    const nhan = page.locator('.day-picker__label')
    for (let i = 0; i < 20 && (await nhan.innerText()).trim() !== `Năm ${NAM}`; i++) {
      await page.getByRole('button', { name: Number((await nhan.innerText()).replace(/\D/g, '')) < NAM ? 'Năm sau' : 'Năm trước' }).click()
    }
    await expect(nhan).toHaveText(`Năm ${NAM}`)
  }
  await moNam()
  await page.getByRole('button', { name: 'Thêm các ngày cố định' }).click()
  await toast(page, new RegExp(`năm ${NAM}`, 'i'))
  await expect(dongBang(page, `Chủ Nhật, 30/04/${NAM}`)).toContainText('Ngày Chiến thắng')
  const goiY = page.locator('.note.info', { hasText: 'Nghỉ bù' })
  await expect(goiY).toContainText(`Ngày Chiến thắng (Chủ Nhật, 30/04/${NAM}) trùng ngày nghỉ hằng tuần. Nghỉ bù: Thứ Ba, 02/05/${NAM}`)
  await goiY.getByRole('button', { name: 'Thêm' }).click()
  await toast(page, `Đã thêm Nghỉ bù Ngày Chiến thắng, 02/05/${NAM}`)
  await expect(goiY).toHaveCount(0)   // có ngày bù rồi thì hết gợi ý, không nhảy sang ngày sau
  await expect(dongBang(page, `02/05/${NAM}`)).toContainText('Nghỉ bù Ngày Chiến thắng')

  const conThieu = page.locator('.note.warn')
  await expect(conThieu).toContainText('Tết Âm lịch')
  const them = async (tu, den) => {
    await page.getByRole('button', { name: 'Thêm ngày lễ' }).click()
    await hop(page).getByLabel('Tên ngày lễ').fill('Playwright Tết')
    await hop(page).getByLabel('Từ ngày').fill(tu)
    await hop(page).getByLabel('Đến ngày (trống = một ngày)').fill(den)
    await nutHop(page, 'Thêm').click()
  }
  await them(`${NAM}-01-25`, `${NAM}-01-28`)
  await toast(page, 'Đã thêm 4 ngày: Playwright Tết')
  await expect(dongBang(page, 'Playwright Tết')).toHaveCount(4)
  await expect(conThieu).not.toContainText('Tết Âm lịch')
  await them(`${NAM}-01-28`, `${NAM}-01-30`)   // một ngày đã có thì không thêm ngày nào
  await expect(hop(page).locator('.note.bad')).toContainText(`28/01/${NAM}`)
  await sach(page, 'hộp Thêm ngày lễ')
  await nutHop(page, 'Huỷ').click()
  await expect(dongBang(page, 'Playwright Tết')).toHaveCount(4)
  await page.getByRole('button', { name: `Xoá Playwright Tết 25/01/${NAM}` }).click()
  await expect(hop(page)).toContainText('Ngày này sẽ tính như ngày làm việc bình thường')
  await nutHop(page, 'Xoá').click()
  await toast(page, `Đã xoá Playwright Tết, 25/01/${NAM}`)
  await expect(dongBang(page, 'Playwright Tết')).toHaveCount(3)
  await sach(page, 'thẻ Ngày lễ')

  await dangNhap(page, 'nhansu')
  await moNam()
  await expect(dongBang(page, 'Playwright Tết')).toHaveCount(3)
  await expect(page.locator('.sg-card__foot')).toContainText('Danh sách ngày lễ do quản trị nhập')
  for (const ten of ['Thêm ngày lễ', 'Thêm các ngày cố định', /^Xoá/]) await expect(page.getByRole('button', { name: ten })).toHaveCount(0)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Ngừng việc: thêm cho một tổ kèm lý do, lưới phân ca ghi ngừng việc, xoá có hỏi lại', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const { cn, t2 } = await tuanTrong(page)
  const thang = t2.slice(0, 7)
  don.push(async (p) => {
    for (const x of (await goi(p, 'get', `/api/ngay-ngung-viec?thang=${thang}`)).ds) if (x.ly_do.startsWith('Playwright')) await goi(p, 'delete', `/api/ngay-ngung-viec/${x.id}`)
  })
  const errors = theoDoiLoi(page)
  await page.goto('/ngay-nghi?the=ngung-viec')
  await page.getByRole('button', { name: 'Thêm ngày ngừng việc' }).click()
  const h = hop(page)
  await h.getByLabel('Ngày', { exact: true }).fill(t2)
  await h.getByLabel('Áp dụng cho').selectOption({ label: cn.to })
  await nutHop(page, 'Thêm').click()
  await expect(h.locator('.note.bad')).toHaveText('Nhập lý do ngừng việc.')
  await h.getByLabel('Lý do').fill('Playwright: mưa bão')
  await nutHop(page, 'Thêm').click()
  await toast(page, `Đã thêm ngày ngừng việc ${ngayVN(t2)}, ${cn.to.toLowerCase()}`)
  const dong = dongBang(page, 'Playwright: mưa bão')   // trang tự mở tháng của ngày vừa thêm
  await expect(dong).toContainText(ngayVN(t2))
  await expect(dong).toContainText(cn.to)
  await sach(page, 'thẻ Ngừng việc')

  await page.goto(`/phan-ca?tuan=${t2}`)
  const o = page.locator('.luoi tbody tr', { hasText: cn.ma }).getByRole('button', { name: new RegExp(`, ${ngayVN(t2)}: `) })
  await expect(o).toContainText('Ngừng việc')
  await expect(o).toHaveAttribute('title', /Ngừng việc: Playwright: mưa bão/)

  await page.goto('/ngay-nghi?the=ngung-viec')
  const nhan = page.locator('.day-picker__label')
  for (let i = 0; i < 3 && (await nhan.innerText()).trim() !== `Tháng ${Number(thang.slice(5))}/${thang.slice(0, 4)}`; i++) await page.getByRole('button', { name: 'Tháng sau' }).click()
  await dong.getByRole('button', { name: `Xoá ngày ngừng việc ${ngayVN(t2)}` }).click()
  await expect(hop(page)).toContainText(`${cn.to}: Playwright: mưa bão. Ngày này sẽ tính như ngày làm việc bình thường`)
  await nutHop(page, 'Xoá').click()
  await toast(page, `Đã xoá ngày ngừng việc ${ngayVN(t2)}`)
  await expect(dong).toHaveCount(0)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Phép từ ngày đến ngày: tổ trưởng gửi một lần, Việc cần xử lý có một mục, duyệt cả đợt, huỷ được từng ngày', async ({ page }) => {
  await dangNhap(page, 'totruong')
  const { cn, t2 } = await tuanTrong(page)
  const [tu, den] = [congNgay(t2, 5), congNgay(t2, 8)]   // thứ Bảy tới thứ Ba tuần sau: 3 ngày làm việc và một Chủ nhật
  const lyDo = `Playwright ${MOC}: về quê`   // phép đã huỷ của lần chạy trước vẫn nằm trong danh sách, cùng người, cùng ngày
  const phepThu = async (p, trangThai) => (await goi(p, 'get', `/api/phep?worker_id=${cn.id}`)).ds
    .filter((x) => x.ngay >= tu && x.ngay <= den && x.ly_do.startsWith('Playwright') && trangThai.includes(x.trang_thai))
  don.push(async (p) => { for (const x of await phepThu(p, ['cho_duyet', 'da_duyet'])) await goi(p, 'post', `/api/phep/${x.id}/huy`, { ly_do: 'Playwright: dọn' }) })
  const errors = theoDoiLoi(page)
  const moTab = () => page.goto(`/cong-nhan/${cn.id}?tab=phep`)
  await moTab()
  await page.getByRole('button', { name: 'Thêm phép' }).click()
  const h = hop(page)
  await h.getByRole('button', { name: 'Nghỉ cả ngày' }).click()
  await h.getByLabel('Từ ngày').fill(tu)
  await expect(h).not.toContainText('Mỗi ngày một phép')
  await h.getByLabel('Đến ngày (trống = một ngày)').fill(den)
  await expect(h).toContainText('Ngày nghỉ hằng tuần và ngày lễ trong khoảng này được bỏ ra')
  await h.getByLabel('Lý do (bắt buộc)').fill(lyDo)
  await nutHop(page, 'Thêm phép').click()
  await toast(page, 'Đã gửi đề nghị phép 3 ngày, bỏ 1 ngày nghỉ, chờ duyệt')
  const dot = (ngayDau) => dongBang(page, new RegExp(`${ngayVN(ngayDau)}\\s*đến ${ngayVN(den)}`)).filter({ hasText: lyDo })
  await expect(dot(tu)).toContainText('Chờ duyệt')
  await expect(dot(tu).getByRole('button', { name: '3 ngày, xem từng ngày' })).toBeVisible()
  await expect(dot(tu).getByRole('button', { name: /^Duyệt/ })).toHaveCount(0)   // tổ trưởng không tự duyệt

  await dangNhap(page, 'nhansu')
  await page.goto('/viec-can-xu-ly')
  const viec = dongBang(page, 'Phép chờ duyệt').filter({ hasText: cn.ma }).filter({ hasText: ngayVN(tu) })
  await expect(viec).toHaveCount(1)
  await expect(viec).toContainText(`Nghỉ cả ngày, 3 ngày từ ${ngayVN(tu)} đến ${ngayVN(den)}. Lý do: ${lyDo}`)
  await expect(viec.getByRole('button')).toHaveText(['Duyệt cả đợt', 'Từ chối cả đợt', ''])   // nút thứ ba chỉ có hình: Mở ngày công
  await sach(page, 'Việc cần xử lý')
  await viec.getByRole('button', { name: 'Từ chối cả đợt' }).click()
  await expect(hop(page)).toContainText(`Từ chối phép của ${cn.ten}, cả 3 ngày?`)
  await hop(page).getByRole('button', { name: /^(Huỷ|Đóng)$/ }).click()
  await viec.getByRole('button', { name: 'Duyệt cả đợt' }).click()
  await toast(page, `Đã duyệt phép của ${cn.ten}: Nghỉ cả ngày, 3 ngày`)
  await expect(viec).toHaveCount(0)
  const daDuyet = await phepThu(page, ['da_duyet'])
  expect([daDuyet.length, new Set(daDuyet.map((x) => x.dot)).size]).toEqual([3, 1])

  await moTab()
  await dot(tu).getByRole('button', { name: '3 ngày, xem từng ngày' }).click()
  await page.getByRole('button', { name: 'Huỷ ngày này' }).first().click()
  await hop(page).getByLabel('Lý do (bắt buộc)').fill('Playwright: về sớm một ngày')
  await nutHop(page, 'Huỷ phép').click()
  await toast(page, 'Đã huỷ phép')
  const conLai = congNgay(t2, 7)   // thứ Hai
  await expect(dot(conLai).getByRole('button', { name: /^2 ngày, / })).toBeVisible()
  await sach(page, 'tab Phép')
  await dot(conLai).getByRole('button', { name: 'Huỷ cả đợt' }).click()
  await hop(page).getByLabel('Lý do (bắt buộc)').fill('Playwright: không nghỉ nữa')
  await nutHop(page, 'Huỷ phép').click()
  await toast(page, 'Đã huỷ phép 2 ngày')
  expect(await phepThu(page, ['cho_duyet', 'da_duyet'])).toEqual([])
  expect(errors, errors.join('\n')).toEqual([])
})

test('Chấm bù nhiều người: thêm giờ vào rồi nhập giờ ra cho hai người; một người sai thì không ghi cho ai', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const { ngay, vang: hai } = await ngayVang(page, 2)
  const ids = hai.map((r) => r.worker_id)
  don.push((p) => huyPhien(p, ngay, ids))
  const errors = theoDoiLoi(page, ['API 400 /api/phien/nhieu-nguoi'])
  await page.goto(`/bang-cong?ngay=${ngay}`)
  const mo = () => page.getByRole('button', { name: 'Chấm bù nhiều người' }).click()
  const h = hop(page)
  const nguoi = (r) => h.locator('.cb-dong', { hasText: r.ma })
  const chonHai = async () => {   // bỏ hết người chọn sẵn rồi tích đúng hai người
    await h.getByLabel('Chọn tất cả').check()
    await h.getByLabel('Chọn tất cả').uncheck()
    for (const r of hai) await nguoi(r).getByRole('checkbox').check()
    await expect(h).toContainText('Đã chọn 2/')
  }
  const hangBang = (r) => page.locator('table.day-table tbody tr.clickable', { hasText: r.ma })

  await mo()
  await expect(h).toContainText(ngayVN(ngay))
  for (const r of hai) await expect(nguoi(r).getByRole('checkbox')).toBeChecked()   // người vắng được chọn sẵn
  await chonHai()
  await nutHop(page, 'Chấm bù 2 người').click()
  await expect(h.locator('.note.bad')).toHaveText('Nhập giờ vào.')
  await h.getByLabel('Giờ vào').fill('07:00')
  await nutHop(page, 'Chấm bù 2 người').click()
  await expect(h.locator('.note.bad')).toHaveText('Bắt buộc ghi lý do khi chấm công thủ công.')
  await h.getByLabel('Lý do (bắt buộc)').fill('Playwright: cổng mất điện')
  await sach(page, 'hộp Chấm bù nhiều người')
  await nutHop(page, 'Chấm bù 2 người').click()
  await toast(page, 'Đã chấm bù cho 2 người')
  for (const r of hai) {
    await expect(hangBang(r)).toContainText('07:00')
    await expect(hangBang(r)).toContainText(/Đang làm|Thiếu giờ ra/)   // ngày đã qua: tác vụ nền đổi sang Thiếu giờ ra sau một lúc
  }

  await mo()
  await nutHop(page, 'Nhập giờ ra cho người chưa ra').click()
  for (const r of hai) {
    await expect(nguoi(r).getByRole('checkbox')).toBeChecked()
    await expect(nguoi(r)).toContainText('vào 07:00')
  }
  const khongHop = h.locator('.cb-dong.khong')
  for (let i = 0; i < await khongHop.count(); i++) {
    await expect(khongHop.nth(i).getByRole('checkbox')).toBeDisabled()
    await expect(khongHop.nth(i)).toContainText(/Không có phiên nào chưa ra|Ngoài thời gian làm việc/)
  }
  await chonHai()
  await expect(h.getByLabel('Giờ vào')).toHaveCount(0)
  await h.getByLabel('Giờ ra').fill('17:00')
  await h.getByLabel('Lý do (bắt buộc)').fill('Playwright: cổng mất điện')
  await nutHop(page, 'Chấm bù 2 người').click()
  await expect(page.locator('.modal')).toHaveCount(0)
  for (const r of hai) await expect(hangBang(r)).toContainText('17:00')

  await mo()   // thêm phiên đè lên phiên đã có: lỗi nêu cả hai người, không ghi cho ai
  await chonHai()
  await h.getByLabel('Giờ vào').fill('08:00')
  await h.getByLabel('Giờ ra (trống = đang làm)').fill('09:00')
  await h.getByLabel('Lý do (bắt buộc)').fill('Playwright: thử trùng giờ')
  await nutHop(page, 'Chấm bù 2 người').click()
  await expect(h.locator('.note.bad')).toContainText('Chưa ghi cho ai.')
  for (const r of hai) await expect(h.locator('.note.bad')).toContainText(`${r.ma} ${r.ho_ten}`)
  await nutHop(page, 'Huỷ').click()
  const sau = (await goi(page, 'get', `/api/bang-cong?ngay=${ngay}`)).ds.filter((r) => ids.includes(r.worker_id))
  expect(sau.map((r) => r.phien.filter((s) => s.trang_thai !== 'huy').map((s) => `${s.vao}-${s.ra}`))).toEqual([['07:00-17:00'], ['07:00-17:00']])
  expect(errors, errors.join('\n')).toEqual([])
})

test('Ca đêm trên bảng công: giờ ra ghi "(hôm sau)", giờ làm đêm, hộp Ngày công nhắc giờ của sáng hôm sau', async ({ page }) => {
  await dangNhap(page, 'quantri')
  const ca = await caThu(page)
  const { ngay, vang: [cn] } = await ngayVang(page, 1)
  const thang = { worker_ids: [cn.worker_id], tu: ngay, den: ngay }
  don.push((p) => goi(p, 'post', '/api/phan-ca/xoa', thang))
  don.push((p) => huyPhien(p, ngay, [cn.worker_id]))   // chạy trước: ngày còn giờ công thì không bỏ phân ca được
  await goi(page, 'post', '/api/phan-ca', { ...thang, shift_id: ca.id })
  await goi(page, 'post', '/api/phien', { worker_id: cn.worker_id, ngay, gio_vao: '22:00', gio_ra: '06:05', ly_do: 'Playwright: ca đêm' })
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  await page.goto(`/bang-cong?ngay=${ngay}`)
  const dong = page.locator('table.day-table tbody tr.clickable', { hasText: cn.ma })
  for (const chu of [ca.name, '22:00', '06:05 (hôm sau)', 'đêm 7 giờ']) await expect(dong).toContainText(chu)
  await dong.click()
  await expect(page.locator('.expand-body')).toContainText('06:05 (hôm sau)')
  await page.locator('.expand-body').getByRole('button', { name: 'Chấm công thủ công' }).click()
  await expect(hop(page)).toContainText(`${ca.name}, 22:00–06:00 (hôm sau). Giờ trước 14:00 là của sáng hôm sau`)
  await expect(hop(page)).toContainText('trong đó đêm 7 giờ')
  await expect(hop(page).locator('.segment, .seg-list, .modal-body').last()).toContainText('06:05 (hôm sau)')
  await sach(page, 'hộp Ngày công')
  await hop(page).getByRole('button', { name: 'Close' }).click()

  await page.goto('/bang-cong-thang')
  const [nam, th, d] = ngay.split('-').map(Number)
  const nhan = page.locator('.day-picker__label')
  await expect(nhan).toHaveText(/^Tháng \d+\/\d+$/)
  if ((await nhan.innerText()).trim() !== `Tháng ${th}/${nam}`) await page.getByRole('button', { name: 'Tháng trước' }).click()
  await expect(nhan).toHaveText(`Tháng ${th}/${nam}`)
  await expect(page.locator('.page-head')).not.toContainText('đang cập nhật')
  const hang = page.locator('table.month tbody tr', { hasText: cn.ma })
  const o = hang.locator('td.mday').nth(d - 1).locator('.mcell')
  for (const chu of [`${ca.name} 22:00–06:00 (hôm sau)`, 'Phiên 1: 22:00 – 06:05 (hôm sau)', 'Trong đó làm đêm 7 giờ']) await expect(o).toHaveAttribute('title', new RegExp(chu.replace(/[()]/g, '\\$&')))
  await expect(hang.locator('td.r5')).toHaveAttribute('title', /^Trong đó làm đêm /)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Lượt không lưu ảnh vì trùng: rê chuột thấy lý do, hộp chi tiết mở được lượt có ảnh', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  const ANH = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'
  const luot = (id, gio, them) => ({
    id, thoi_diem: `${homNay()}T${gio}:00+07:00`, gio, cong_id: 1, cong_nhan: { id: 1, ma: 'CN001', ten: 'Nguyễn Văn An' }, trang_thai_mat: 'DA_NHAN_RA', diem: 0.6,
    ket_qua: 'KHONG_KIEM_TRA', thieu: [], ty_le_co_mat: {}, ly_do: null, thoi_gian_ms: 900, huong: 'vao', hanh_dong: 'khong_ghi', ly_do_ghi: 'ngoai_gio_vao', anh: null,
    anh_trung_luot: null, danh_gia: null, chi_tiet: {}, ...them,
  })
  const gia = [luot(900003, '19:40', {}), luot(900002, '19:29', { anh_trung_luot: { id: 900001, gio: '19:26' } }), luot(900001, '19:26', { anh: ANH })]
  await page.route(/\/api\/luot\?/, async (r) => {   // danh sách thật, thêm ba lượt giả lên đầu
    const d = await (await r.fetch()).json()
    await r.fulfill({ json: { ...d, tong: d.tong + gia.length, ds: [...gia, ...d.ds] } })
  })
  await page.route(/\/api\/luot\/90000\d$/, (r) => r.fulfill({ json: gia.find((x) => r.request().url().endsWith(`/${x.id}`)) }))
  await page.goto('/lich-su')
  const dong = (gio) => page.locator('.sg-table tbody tr', { hasText: gio }).filter({ hasText: 'CN001' }).first()
  await expect(dong('19:29').locator('.thumb--empty')).toHaveAttribute('title', 'Trùng lượt 19:26, không lưu thêm ảnh')
  await expect(dong('19:40').locator('.thumb--empty')).toHaveAttribute('title', 'Lượt này không có ảnh')
  await expect(dong('19:26').locator('.thumb--empty')).toHaveCount(0)

  await dong('19:29').click()
  const h = hop(page)
  await expect(h).toContainText('Lượt kiểm tra lúc 19:29')
  await expect(h).toContainText('Trùng lượt 19:26, không lưu thêm ảnh')
  await sach(page, 'hộp chi tiết lượt')
  await nutHop(page, 'Xem ảnh lượt 19:26').click()
  await expect(h).toContainText('Lượt kiểm tra lúc 19:26')
  await expect(h.locator(`img[src="${ANH}"]`)).toBeVisible()
  await nutHop(page, 'Quay lại lượt 19:29').click()
  await expect(h).toContainText('Lượt kiểm tra lúc 19:29')
  await h.getByRole('button', { name: 'Close' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)
  await dong('19:40').click()
  await expect(h).toContainText('Lượt này không có ảnh')
  await expect(h.getByRole('button', { name: /^Xem ảnh lượt/ })).toHaveCount(0)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Màn hình cổng: lượt ngoài giờ vào hiện thêm "Ca hôm nay", loa không đọc dòng đó', async ({ page }) => {
  let ws = null
  await page.addInitScript(() => {   // loa giả: ghi lại câu định đọc
    window.daDoc = []
    window.SpeechSynthesisUtterance = class { constructor(chu) { this.text = chu } }
    Object.assign(window.speechSynthesis, { getVoices: () => [{ lang: 'vi-VN', name: 'vi' }], speak: (u) => window.daDoc.push(u.text) })
  })
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    const server = route.connectToServer()
    server.onMessage((m) => { if (JSON.parse(m).loai !== 'luot') route.send(m) })   // giữ lại lượt thật của video
    ws = route
  })
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  await page.goto('/man-hinh-cong')
  await expect.poll(() => ws !== null).toBe(true)
  await expect(page.locator('.gs-status')).not.toHaveText(/Đang kết nối/, { timeout: 10_000 })
  ws.send(JSON.stringify({
    loai: 'luot', id: 900010, mau: 'vang', thong_bao: 'Vũ Thị Hạnh: đã hết giờ vào ca hôm nay', thong_bao_phu: null, ca_hom_nay: 'Ca hôm nay: Ca đêm 22:00–06:00 (hôm sau)',
    cong_nhan: { id: 1, ma: 'CN001', ten: 'Vũ Thị Hạnh' }, hanh_dong: 'khong_ghi', huong: 'vao', ly_do_ghi: 'ngoai_gio_vao', gio: '09:12', thoi_diem: new Date().toISOString(),
    ket_qua: 'KHONG_KIEM_TRA', thieu: [], trang_thai_mat: 'DA_NHAN_RA', diem: 0.6, anh: null, ghi_cong: false, vao_lai: false, som_co_phep: false, canh_bao_dieu_kien: false, mau_dieu_kien: null,
  }))
  await expect(page.locator('.gs-ca')).toHaveText('Ca hôm nay: Ca đêm 22:00–06:00 (hôm sau)')
  await expect(page.locator('.gs-box')).toContainText('Đã hết giờ vào ca hôm nay')
  await expect.poll(() => page.evaluate(() => window.daDoc)).toEqual(['Vũ Thị Hạnh: đã hết giờ vào ca hôm nay'])
  await sach(page, 'màn hình cổng')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Điện thoại 390 px: các trang và hộp mới không trượt ngang', async ({ page }) => {
  await dangNhap(page, 'quantri')
  await page.setViewportSize({ width: 390, height: 844 })
  const errors = theoDoiLoi(page)
  const thua = (chon) => page.evaluate((c) => { const e = document.querySelector(c); return e.scrollWidth - e.clientWidth }, chon)
  for (const [duong, tieuDe, nut] of [
    ['/cau-hinh-ca', 'Ca làm', 'Thêm ca'], ['/to-doi', 'Tổ đội', /^Đổi ca của/], ['/phan-ca', 'Phân ca', null], ['/ngay-nghi', 'Lễ, ngừng việc', 'Thêm ngày lễ'],
    ['/ngay-nghi?the=ngung-viec', 'Lễ, ngừng việc', 'Thêm ngày ngừng việc'], ['/bang-cong', 'Bảng công ngày', 'Chấm bù nhiều người'],
  ]) {
    await page.goto(duong)
    await expect(page.locator('.page-head h1').first()).toHaveText(tieuDe)
    if (nut) await page.getByRole('button', { name: nut }).first().click()
    else {   // trang Phân ca: tích một người rồi mở hộp
      await page.locator('.luoi tbody').getByRole('checkbox').first().check()
      await page.locator('.vp-thanh').getByRole('button', { name: 'Phân ca', exact: true }).click()
    }
    await expect(hop(page).locator('.modal-body')).toBeVisible()
    await expect.poll(() => thua('html'), { message: `${duong}: trang trượt ngang`, timeout: 5000 }).toBeLessThanOrEqual(0)
    expect(await thua('.modal .modal-body'), `${duong}: hộp trượt ngang`).toBeLessThanOrEqual(0)
    await sach(page, duong)
    await nutHop(page, 'Huỷ').click()
    await expect(page.locator('.modal')).toHaveCount(0)
  }
  expect(errors, errors.join('\n')).toEqual([])
})
