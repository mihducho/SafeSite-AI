import { expect, test } from '@playwright/test'

// Kịch bản DA7 bước 1: báo phép trùng giờ trong hộp Thêm phép, ô "CT" (công tác không qua cổng) ở bảng công tháng và dòng của ngày đó ở
// trang công nhân, mục "Có phép nghỉ nhưng vẫn đi làm" và nút Huỷ phép, lời nhắc từ lượt quét ở cổng, câu "sắp hết ca" ở màn hình cổng.
// Chạy như xu_ly_vi_pham.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, tổ của totruong có công nhân đang làm từ trước hôm nay ít
// nhất một tuần, cổng khác 8000:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test cham_cong
// CÓ GHI vào CSDL: mỗi bài thêm phép (lý do bắt đầu bằng "Playwright") và giờ công cho một ngày vắng đã qua, xong thì huỷ đi; nhật ký vẫn còn.
// Không chạy trên CSDL thật. Lượt quét ở cổng chỉ camera tạo được, nên lời nhắc từ cổng và lượt ở màn hình cổng là GIẢ; cách máy chủ chọn ai
// để nhắc: tests/test_da7_buoc1.py.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(sap_het_ca|ngoai_gio_vao|cong_tac|nghi_phep_van_di_lam|co_mat_chua_cham_cong|nghi_ca_ngay|ra_ngoai_cong_viec|di_muon|ve_som|da_duyet|cho_duyet|vang_khong_phep|undefined|null|NaN|Invalid Date)\b/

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

/** Ở điện thoại trang không được trượt ngang (bảng tự trượt trong khung của nó). Chờ vì thanh bên thu lại có hiệu ứng */
async function vuaDienThoai(page, ten) {
  await page.setViewportSize({ width: 390, height: 844 })
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), { message: `${ten}: trượt ngang`, timeout: 5000 })
    .toBeLessThanOrEqual(0)
  await page.setViewportSize({ width: 1400, height: 900 })
}

async function goi(page, cach, duong, data) {
  const r = await page.request[cach](duong, data && { data })
  expect(r.ok(), `${cach} ${duong}: ${r.status()} ${r.ok() ? '' : await r.text()}`).toBe(true)
  return r.json()
}

const hop = (page) => page.locator('.modal').last()
const toast = (page) => page.locator('.toast-item')
const ngayVN = (iso) => iso.split('-').reverse().join('/')
const dongViec = (page, loai, cn, ngay) => page.locator('.sg-table tbody tr', { hasText: loai }).filter({ hasText: cn.ma }).filter({ hasText: ngayVN(ngay) })
const nutLoc = (page, loai) => page.getByRole('button', { name: new RegExp(`^${loai} \\(\\d+\\)$`) })

/** Một công nhân của tổ totruong và một ngày người đó vắng mà chưa có phép nào. Xong thì đang đăng nhập nhansu */
async function chuanBi(page) {
  await dangNhap(page, 'totruong')
  const cuaTo = new Set((await goi(page, 'get', '/api/cong-nhan?trang_thai=dang_lam')).ds.map((w) => w.id))
  await dangNhap(page, 'nhansu')
  for (const x of (await goi(page, 'get', '/api/viec-can-xu-ly')).ds) {
    if (x.loai !== 'vang_khong_phep' || !cuaTo.has(x.worker_id) || x.mo_ta !== 'Vắng cả ngày, chưa có phép') continue
    if ((await goi(page, 'get', `/api/phep?worker_id=${x.worker_id}&ngay=${x.ngay}`)).ds.length === 0) return { cn: { id: x.worker_id, ma: x.ma, ten: x.ho_ten }, ngay: x.ngay }
  }
  throw new Error('CSDL không còn ngày vắng nào của tổ totruong để thử')
}
const themPhep = (page, cn, ngay, loai, gio = {}) => goi(page, 'post', '/api/phep', { worker_id: cn.id, ngay, loai, ly_do: 'Playwright: phép thử', ...gio })
const huyPhep = (page, id) => goi(page, 'post', `/api/phep/${id}/huy`, { ly_do: 'Playwright: dọn' })

test('Thêm phép trùng giờ: hộp Thêm phép nói rõ phép đang có, sửa giờ thì thêm được', async ({ page }) => {
  const { cn, ngay } = await chuanBi(page)
  const cu = await themPhep(page, cn, ngay, 'di_muon', { den_gio: '09:00' })
  const errors = theoDoiLoi(page, ['API 400 /api/phep'])
  await page.goto('/viec-can-xu-ly?loai=vang_khong_phep')
  await dongViec(page, 'Vắng chưa có phép', cn, ngay).getByRole('button', { name: 'Thêm phép' }).click()
  const h = hop(page)
  await h.getByRole('button', { name: 'Ra ngoài vì công việc' }).click()
  await h.getByLabel('Từ giờ').fill('08:00')
  await h.getByLabel('Đến giờ').fill('10:00')
  await h.getByLabel('Lý do (bắt buộc)').fill('Playwright: đi lấy vật tư')
  await h.getByRole('button', { name: 'Thêm phép' }).click()
  await expect(h.locator('.note.bad')).toHaveText(`Ngày ${ngayVN(ngay)} đã có phép trùng giờ: Đi muộn đến 09:00 (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước`)
  await sach(page, 'hộp Thêm phép')
  await expect(toast(page)).toHaveCount(0)   // lỗi chỉ hiện trong hộp, những gì đã nhập còn nguyên
  await expect(h.getByLabel('Lý do (bắt buộc)')).toHaveValue('Playwright: đi lấy vật tư')

  await h.getByLabel('Từ giờ').fill('09:00')   // chỉ chạm nhau thì được
  await h.getByRole('button', { name: 'Thêm phép' }).click()
  await expect(toast(page)).toContainText('Đã thêm phép: Ra ngoài công việc 09:00–10:00')
  await expect(page.locator('.modal')).toHaveCount(0)
  const { ds } = await goi(page, 'get', `/api/phep?worker_id=${cn.id}&ngay=${ngay}`)
  expect(ds.map((p) => p.mo_ta).sort()).toEqual(['Ra ngoài công việc 09:00–10:00', 'Đi muộn đến 09:00'])
  for (const p of ds) await huyPhep(page, p.id)
  expect(ds.some((p) => p.id === cu.id)).toBe(true)
  expect(errors, errors.join('\n')).toEqual([])
})

test('Công tác không qua cổng: ô CT ở bảng công tháng, dòng Công tác ở bảng công ngày và trang công nhân', async ({ page }) => {
  const { cn, ngay } = await chuanBi(page)
  const errors = theoDoiLoi(page)
  const ca = await goi(page, 'get', '/api/ca-lam')
  const [nam, thang, d] = ngay.split('-').map(Number)
  const dong = page.locator('table.month tbody tr', { hasText: cn.ma })
  const o = dong.locator('td.mday').nth(d - 1).locator('.mcell')
  const ngayCong = dong.locator('td.r6')
  const moThang = async () => {
    await page.goto('/bang-cong-thang')
    const nhan = page.locator('.day-picker__label')
    await expect(nhan).toBeVisible()
    if ((await nhan.innerText()).trim() !== `Tháng ${thang}/${nam}`) await page.getByRole('button', { name: 'Tháng trước' }).click()
    await expect(nhan).toHaveText(`Tháng ${thang}/${nam}`)
    await expect(page.locator('.page-head')).not.toContainText('đang cập nhật')
  }
  const dongTab = page.locator('.sg-table tbody tr', { hasText: ngayVN(ngay) })
  const moTab = async () => {   // tab Bảng công (30 ngày) ở trang công nhân, chờ tải xong
    await page.goto(`/cong-nhan/${cn.id}?tab=cong`)
    await expect(page.locator('.sg-table tbody').locator('.pill, .empty').first()).toBeVisible()
  }

  await moTab()
  await expect(dongTab).toHaveCount(0)   // ngày vắng không có dòng
  await moThang()
  await expect(o).toHaveClass(/vang/)
  const truoc = Number(await ngayCong.innerText())
  const p = await themPhep(page, cn, ngay, 'ra_ngoai_cong_viec', { tu_gio: ca.start_time, den_gio: ca.end_time })
  await moThang()
  await expect(o).toHaveText('CT')
  await expect(o).toHaveClass(/congtac/)
  const chuThich = await o.getAttribute('title')
  for (const x of [`${ngayVN(ngay)}: Công tác`, /\nCông tác \d+ phút/, `Phép: Ra ngoài công việc ${ca.start_time}–${ca.end_time}`]) expect(chuThich).toMatch(x)
  await expect(ngayCong).toHaveText(String(truoc + 1))
  await expect(page.locator('.legend')).toContainText('Công tác')
  await expect(page.locator('th.r6')).toHaveAttribute('title', /từ 50% giờ chuẩn của ca; ít hơn thì tính 0$/)
  await sach(page, 'bảng công tháng')
  await vuaDienThoai(page, 'bảng công tháng')

  await o.click()   // ngày công tác không có giờ vào, giờ ra nhưng vẫn mở được
  await expect(page).toHaveURL(new RegExp(`/bang-cong\\?ngay=${ngay}&cn=${cn.id}$`))
  const r = page.locator('table.day-table tbody tr.clickable', { hasText: cn.ma })
  await expect(r.locator('.pill')).toHaveText(['Công tác'])
  await expect(r.locator('td.num.right')).toHaveText('1,00')
  await sach(page, 'bảng công ngày')

  await moTab()
  await expect(dongTab.locator('td:not(.shrink)')).toHaveText([new RegExp(`, ${ngayVN(ngay)}$`), 'Chưa có phiên nào trong ngày.', '', '', '1,00', 'Công tác'])
  await sach(page, 'tab Bảng công')
  await vuaDienThoai(page, 'tab Bảng công')

  await huyPhep(page, p.id)
  await moTab()
  await expect(dongTab).toHaveCount(0)
  await moThang()
  await expect(o).toHaveClass(/vang/)
  await expect(ngayCong).toHaveText(String(truoc))
  expect(errors, errors.join('\n')).toEqual([])
})

test('Có phép nghỉ nhưng vẫn đi làm: đúng người thấy, Huỷ phép bắt buộc lý do, xong thì mục tự mất', async ({ page }) => {
  const LOAI = 'Có phép nghỉ nhưng vẫn đi làm'
  const { cn, ngay } = await chuanBi(page)
  const p = await themPhep(page, cn, ngay, 'nghi_ca_ngay')
  const { phien } = await goi(page, 'post', '/api/phien', { worker_id: cn.id, ngay, gio_vao: '07:00', gio_ra: '17:00', ly_do: 'Playwright: vẫn đi làm' })
  const errors = theoDoiLoi(page)
  for (const [user, thay] of [['totruong', 0], ['giamsat', 0], ['chihuy', 1], ['nhansu', 1]]) {
    await dangNhap(page, user)
    await page.goto('/viec-can-xu-ly')
    await expect(page.locator('.page-head')).toContainText(/\d+ việc/)
    await expect(dongViec(page, LOAI, cn, ngay), user).toHaveCount(thay)
    await expect(nutLoc(page, LOAI), user).toHaveCount(thay)
  }
  await nutLoc(page, LOAI).click()
  const dong = dongViec(page, LOAI, cn, ngay)
  await expect(dong).toContainText('Có phép nghỉ cả ngày, nhưng đã vào làm lúc 07:00')
  await expect(dong.getByRole('button')).toHaveText(['Huỷ phép', ''])   // nút thứ hai chỉ có hình: Mở ngày công
  await sach(page, 'Việc cần xử lý')
  await vuaDienThoai(page, 'Việc cần xử lý')

  await dong.getByRole('button', { name: 'Huỷ phép' }).click()
  const h = hop(page)
  await expect(h).toContainText(`Huỷ phép nghỉ của ${cn.ten} ngày ${ngayVN(ngay)}?`)
  await h.getByRole('button', { name: 'Huỷ phép' }).click()
  await expect(h.locator('.note.bad')).toHaveText('Bắt buộc ghi lý do.')
  await h.getByLabel('Lý do (bắt buộc)').fill('Playwright: hôm đó vẫn đi làm')
  await h.getByRole('button', { name: 'Huỷ phép' }).click()
  await expect(toast(page)).toContainText(`Đã huỷ phép nghỉ của ${cn.ten}`)
  await expect(page.locator('.modal')).toHaveCount(0)
  await expect(dong).toHaveCount(0)
  const sau = await goi(page, 'get', `/api/bang-cong/cong-nhan/${cn.id}/${ngay}`)
  expect([sau.phep.length, sau.ngay_cong, sau.trang_thai_ngay]).toEqual([0, 1, 'du_cong'])   // công của ngày không đổi
  expect((await goi(page, 'get', `/api/phep?worker_id=${cn.id}&ngay=${ngay}&ca_huy=true`)).ds.find((x) => x.id === p.id).trang_thai).toBe('huy')
  await goi(page, 'post', `/api/phien/${phien.id}/huy`, { ly_do: 'Playwright: dọn' })
  expect(errors, errors.join('\n')).toEqual([])
})

test('Lời nhắc từ lượt quét ở cổng: nhân sự thêm giờ công hoặc bỏ qua, tổ trưởng chỉ xem', async ({ page }) => {
  const LOAI = 'Có mặt nhưng chưa chấm công'
  const { cn, ngay } = await chuanBi(page)
  const errors = theoDoiLoi(page)
  const kho = { con: true, boQua: [] }
  await page.route('**/api/viec-can-xu-ly', async (r) => {   // danh sách thật, thêm một mục giả
    const d = await (await r.fetch()).json()
    const muc = { loai: 'co_mat_chua_cham_cong', ten_loai: LOAI, attendance_id: null, worker_id: cn.id, ma: cn.ma, ho_ten: cn.ten, ngay,
      mo_ta: 'Quét ở cổng lúc 17:00, chưa có giờ vào', phut: null, gio_vao: null, gio_ra: null, segment_id: null, phien_vao: null }
    await r.fulfill({ json: { tong: d.tong + Number(kho.con), ds: kho.con ? [muc, ...d.ds] : d.ds } })
  })
  await page.route('**/api/viec-can-xu-ly/bo-qua-chua-cham-cong', async (r) => {
    kho.boQua.push(r.request().postDataJSON())
    kho.con = false
    await r.fulfill({ json: {} })
  })

  await dangNhap(page, 'totruong')
  await page.goto('/viec-can-xu-ly')
  const dong = dongViec(page, LOAI, cn, ngay)
  await expect(dong).toContainText('Quét ở cổng lúc 17:00, chưa có giờ vào')
  await expect(dong.getByRole('button')).toHaveText([''])   // chỉ có Mở ngày công

  await dangNhap(page, 'nhansu')
  await page.goto('/viec-can-xu-ly')
  await nutLoc(page, LOAI).click()
  await expect(dong.getByRole('button')).toHaveText(['Thêm giờ công', 'Bỏ qua', ''])
  await expect(page.locator('.sg-card__foot')).toContainText('lời nhắc từ camera phòng lab, hoặc từ lượt quét ở cổng lúc cuối ca và sau giờ làm')
  await sach(page, 'Việc cần xử lý')
  await dong.getByRole('button', { name: 'Thêm giờ công' }).click()
  await expect(hop(page)).toContainText(cn.ten)
  await expect(hop(page)).toContainText(ngayVN(ngay))
  await hop(page).getByRole('button', { name: 'Close' }).click()
  await expect(page.locator('.modal')).toHaveCount(0)

  await dong.getByRole('button', { name: 'Bỏ qua' }).click()
  await expect(hop(page)).toContainText('Quét ở cổng lúc 17:00, chưa có giờ vào. Ngày này không nhắc lại nữa.')
  await hop(page).getByLabel('Lý do (bắt buộc)').fill('Ghé lấy đồ rồi về')
  await hop(page).getByRole('button', { name: 'Bỏ qua' }).click()
  await expect(toast(page)).toContainText('Đã bỏ qua lời nhắc')
  await expect(dong).toHaveCount(0)
  expect(kho.boQua).toEqual([{ worker_id: cn.id, ngay, ly_do: 'Ghé lấy đồ rồi về' }])
  expect(errors, errors.join('\n')).toEqual([])
})

test('Màn hình cổng: sắp hết ca thì không ghi giờ vào, nói rõ lý do', async ({ page }) => {
  let ws = null
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    const server = route.connectToServer()
    server.onMessage((m) => { if (JSON.parse(m).loai !== 'luot') route.send(m) })   // lượt thật của video bị giữ lại: ô kết quả chỉ hiện lượt giả
    ws = route
  })
  await dangNhap(page, 'nhansu')
  const errors = theoDoiLoi(page)
  await page.goto('/man-hinh-cong')
  await expect.poll(() => ws !== null).toBe(true)
  await expect(page.locator('.gs-status')).not.toHaveText(/Đang kết nối/, { timeout: 10_000 })
  const gui = (id, cau, ly_do_ghi) => ws.send(JSON.stringify({
    loai: 'luot', id, mau: 'vang', thong_bao: cau, thong_bao_phu: null, cong_nhan: { id: 1, ma: 'CN001', ten: 'Nguyễn Văn An' }, hanh_dong: 'khong_ghi',
    huong: 'vao', ly_do_ghi, gio: '17:00', thoi_diem: new Date().toISOString(), ket_qua: 'KHONG_KIEM_TRA', thieu: [], trang_thai_mat: 'DA_NHAN_RA', diem: 0.6,
    anh: null, ghi_cong: false, vao_lai: false, som_co_phep: false, canh_bao_dieu_kien: false, mau_dieu_kien: null,
  }))
  const o = page.locator('.gs-box')
  for (const [id, cau, hien, lyDo] of [
    [900001, 'Nguyễn Văn An: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ', 'Sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ', 'sap_het_ca'],
    [900002, 'Nguyễn Văn An: đã ghi giờ ra 16:40, sắp hết ca nên không ghi giờ vào nữa', 'Đã ghi giờ ra 16:40, sắp hết ca nên không ghi giờ vào nữa', 'sap_het_ca'],
    [900003, 'Đã hết giờ vào ca hôm nay', 'Đã hết giờ vào ca hôm nay', 'ngoai_gio_vao'],
  ]) {
    gui(id, cau, lyDo)
    await expect(o).toContainText(hien)
    await expect(o).toContainText('Nguyễn Văn An')
    await expect(o).toContainText('Không ghi công')
  }
  await sach(page, 'màn hình cổng')
  expect(errors, errors.join('\n')).toEqual([])
})
