import { expect, test } from '@playwright/test'

// Kịch bản DA5: trang Giám sát, trang Vi phạm (thiếu đồ, người lạ), thẻ Vi phạm hôm nay, lời nhắc "Có mặt nhưng chưa chấm công", menu theo
// vai trò, thông báo nổi, đăng xuất phải đóng WebSocket và luồng hình.
// Chạy như phan_quyen.spec.js: backend trên CSDL DEMO / TEST có 6 tài khoản demo, cổng khác 8000, cổng BẬT với nguồn là một video:
//   $env:SAFEGATE_URL="http://127.0.0.1:8010"; $env:DEMO_PASSWORD="<mật khẩu demo>"; npx playwright test giam_sat
// Giám sát bật hay tắt đều được. Đăng nhập, quyền, menu, luồng hình, đăng xuất dùng máy chủ thật. Danh sách vi phạm (page.route) và tin
// vi phạm (routeWebSocket) là GIẢ, vì cần đủ trường hợp hiếm: ảnh đã xoá, clip đang ghi, vi phạm đã gộp... Danh sách Việc cần xử lý ở test lời
// nhắc cũng là giả. Không ghi gì vào CSDL.

const PASSWORD = process.env.DEMO_PASSWORD
const EMOJI = /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}]/u
const MA_KY_THUAT = /\b(cho_xac_minh|bao_nham|da_xac_dinh|chua_ro|hardhat|vest|du_do|mat_dau|doi_danh_tinh|dung_chuong_trinh|mat_hinh|tat_dot_ngot|dang_chay|dang_khoi_dong|mat_camera|trung_camera|ghi_tep|csdl|dang_ghi|da_xoa|khong_ghi_duoc|khong_duoc_xem|thieu_bao_ho|nguoi_la|nhan_ra_cong_nhan|khong_ro_mat|chua_cham_cong|co_mat_chua_cham_cong|bo_qua_chua_cham_cong|da_cham_cong|loai_vi_pham|undefined|null|NaN|Invalid Date)\b/

test.beforeAll(() => {
  if (!PASSWORD) throw new Error('Đặt biến môi trường DEMO_PASSWORD (mật khẩu 6 tài khoản demo) trước khi chạy')
})

async function dangNhap(page, user) {
  await page.goto('/login')
  await dienDangNhap(page, user)
}
async function dienDangNhap(page, user) {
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

// ─── dữ liệu giả ───
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64')
const AN = { id: 1, ma: 'CN901', ten: 'Nguyễn Văn An' }
const gio = (t) => `2026-12-29T${t}+07:00`
const viPham = (id, them) => ({
  id, camera: { id: 1, ten: 'Camera phòng lab' }, loai: 'thieu_bao_ho', cong_nhan: AN, danh_tinh: 'da_xac_dinh', diem: 0.7313,
  nguoi_ai_doan: { id: 2, ma: 'CN902', ten: 'Người bị đoán nhầm' }, mon_thieu: ['hardhat'], bat_dau_luc: gio('08:00:05'),
  ket_thuc_luc: gio('08:02:04'), dang_mo: false, ly_do_dong: 'du_do', trang_thai: 'cho_xac_minh', so_lan_lap: 0,
  anh: `/api/vi-pham/${id}/anh`, clip: `/api/vi-pham/${id}/clip`, ly_do_khong_anh: null, ly_do_khong_clip: null,
  mon: { hardhat: { bat_dau_luc: gio('08:00:05'), ket_thuc_luc: gio('08:02:04'), ly_do: 'du_do' } }, lap_lai: [],
  so_lan_noi_lai: 0, so_su_kien_da_gop: 0, ...them,
})
const DS = [
  viPham(904, {
    mon_thieu: ['hardhat', 'vest'], so_lan_lap: 2, lap_lai: [{ luc: gio('08:03:10'), mon: 'hardhat' }, { luc: gio('08:04:20'), mon: 'vest' }],
    mon: { hardhat: { bat_dau_luc: gio('08:00:05'), ket_thuc_luc: gio('08:01:00') }, vest: { bat_dau_luc: gio('08:00:30'), ket_thuc_luc: gio('08:02:04') } },
  }),
  viPham(903, {
    ket_thuc_luc: null, dang_mo: true, ly_do_dong: null, clip: null, ly_do_khong_clip: 'dang_ghi',
    mon: { hardhat: { bat_dau_luc: gio('08:00:05'), ket_thuc_luc: null } },
  }),
  viPham(902, { cong_nhan: null, danh_tinh: 'chua_ro', ly_do_dong: 'mat_dau', anh: null, clip: null, ly_do_khong_anh: 'da_xoa', ly_do_khong_clip: 'da_xoa' }),
  viPham(901, { ly_do_dong: 'tat_dot_ngot', clip: null, ly_do_khong_clip: 'khong_duoc_xem' }),
]

// người lạ: không có món nào, không có tên; đang diễn ra, nhận ra là công nhân, không còn nhìn rõ mặt
const nguoiLa = (id, them) => viPham(id, {
  loai: 'nguoi_la', cong_nhan: null, danh_tinh: 'chua_ro', diem: null, nguoi_ai_doan: null, mon_thieu: [], mon: {}, ly_do_dong: 'khong_ro_mat', ...them,
})
const DS_LA = [
  nguoiLa(923, { ket_thuc_luc: null, dang_mo: true, ly_do_dong: null }), nguoiLa(922, { ly_do_dong: 'nhan_ra_cong_nhan' }), nguoiLa(921),
]

/** Trả lời giả cho /api/vi-pham...; -> danh sách tham số mà trang đã hỏi */
async function giaApi(page, { soTrang = 1, cho = null, ds = DS } = {}) {
  const hoi = []
  await page.route((u) => /^\/api\/vi-pham(\/|$)/.test(u.pathname), async (route) => {
    const u = new URL(route.request().url())
    if (u.pathname === '/api/vi-pham/cho-xac-minh') return route.fulfill({ json: { so: 0 } })   // DA6: số chờ trên menu, không phải câu hỏi danh sách
    if (u.pathname === '/api/vi-pham/theo-ngay') return route.continue()                         // DA6: biểu đồ ở Tổng quan, lấy số của máy chủ thật
    const [, id, tep] = u.pathname.match(/^\/api\/vi-pham(?:\/(\d+))?(?:\/(anh|clip))?$/)
    if (tep === 'anh') return route.fulfill({ contentType: 'image/png', body: PNG })
    if (tep === 'clip') return undefined   // không trả lời: clip mãi ở trạng thái đang tải
    if (id) {
      const e = ds.find((x) => x.id === Number(id))
      return route.fulfill(e ? { json: e } : { status: 404, json: { detail: 'Không tìm thấy sự kiện vi phạm' } })
    }
    hoi.push(Object.fromEntries(u.searchParams))
    if (cho) await cho
    return route.fulfill({ json: { tong: ds.length * soTrang, trang: Number(u.searchParams.get('trang') ?? 1), so_dong: 20, so_trang: soTrang, ds } })
  })
  return hoi
}

/** WebSocket thật, trừ tin giám sát, vi phạm, lượt cổng: chỉ dùng tin giả gửi bằng gui() */
async function giaTin(page) {
  const kn = { ws: null, so: 0 }
  await page.routeWebSocket(/\/ws\/events$/, (route) => {
    const server = route.connectToServer()
    server.onMessage((m) => { if (!['vi_pham', 'giam_sat_trang_thai', 'luot'].includes(JSON.parse(m).loai)) route.send(m) })
    kn.ws = route
    kn.so += 1
  })
  kn.gui = (tin) => kn.ws.send(JSON.stringify(tin))
  return kn
}
const tinViPham = (id, thay_doi, them) => ({
  loai: 'vi_pham', id, thay_doi, cong_nhan: { ma: AN.ma, ten: AN.ten }, mon_thieu: ['hardhat'], bat_dau_luc: gio('08:00:05'), ket_thuc_luc: null, ...them,
})

// ─── vai trò ───
// [tài khoản, trang mở đầu sau đăng nhập (không đổi so với trước DA5), xem được Giám sát, xem được Vi phạm]
const VAI_TRO = [
  ['quantri', /\/$/, true, true], ['chihuy', /\/$/, true, true], ['giamsat', /\/$/, true, true],
  ['totruong', /\/$/, false, true], ['nhansu', /\/$/, false, false], ['baove', /\/man-hinh-cong$/, false, false],
]
for (const [user, trangDau, xemGiamSat, xemViPham] of VAI_TRO) {
  test(`${user}: menu và hai trang mới theo đúng quyền`, async ({ page }) => {
    const errors = theoDoiLoi(page)
    await dangNhap(page, user)
    await expect(page).toHaveURL(trangDau)
    await page.goto(user === 'baove' ? '/lich-su' : '/cong-nhan')
    await expect(page.locator('.sidebar__label').first()).toBeVisible()
    const menu = await page.locator('.sidebar__label').allTextContents()
    expect([menu.includes('Giám sát'), menu.includes('Vi phạm')]).toEqual([xemGiamSat, xemViPham])
    for (const [duong, ten, duoc] of [['/giam-sat', 'Giám sát', xemGiamSat], ['/vi-pham', 'Vi phạm', xemViPham]]) {
      await page.goto(duong)
      if (duoc) await expect(page.locator('.page-head h1')).toHaveText(ten)
      else await expect(page.getByText('Bạn không có quyền xem trang này')).toBeVisible()
      await sach(page, `${user} ${duong}`)
    }
    expect(errors, errors.join('\n')).toEqual([])   // trang không có quyền thì cũng không gọi API của trang đó
  })
}

// ─── trang Vi phạm ───
test('Vi phạm: bảng, bộ lọc trên địa chỉ trang, phân trang', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const errors = theoDoiLoi(page)
  const hoi = await giaApi(page, { soTrang: 3 })
  await page.goto('/vi-pham')
  const dong = page.locator('.sg-table tbody tr.clickable')
  await expect(dong).toHaveCount(4)
  await expect(dong.nth(0)).toContainText(/08:00:05.*Nguyễn Văn An.*CN901.*Mũ bảo hộ.*Áo phản quang.*1 phút 59 giây.*2 lần.*Chờ xác minh/s)
  await expect(dong.nth(1)).toContainText('Đang diễn ra')
  await expect(dong.nth(2)).toContainText('Chưa rõ danh tính')
  await sach(page, 'bảng')
  expect(await page.locator('body').innerText()).not.toMatch(/0[.,]73|Người bị đoán nhầm/)   // không lộ điểm nhận mặt, người máy đoán

  await page.getByLabel('Danh tính').selectOption({ label: 'Chưa rõ danh tính' })
  await page.getByLabel('Món thiếu').selectOption({ label: 'Thiếu áo phản quang' })
  await page.getByLabel('Trạng thái').selectOption({ label: 'Chờ xác minh' })
  await page.getByRole('button', { name: 'Mọi ngày' }).click()
  await page.locator('.pagination').getByText('2', { exact: true }).click()
  await expect(page).toHaveURL(/\/vi-pham\?ngay=&danh_tinh=chua_ro&mon=vest&trang_thai=cho_xac_minh&trang=2$/)
  await expect.poll(() => hoi.at(-1)).toEqual({ trang: '2', so_dong: '20', danh_tinh: 'chua_ro', mon: 'vest', trang_thai: 'cho_xac_minh' })
  await page.reload()   // mở lại địa chỉ: bộ lọc còn nguyên
  await expect(page.getByLabel('Món thiếu')).toHaveValue('vest')
  await dong.nth(0).click()
  await expect(page).toHaveURL(/\/vi-pham\/904\?ngay=&danh_tinh=chua_ro/)
  await page.locator('.modal .btn-close').click()
  await expect(page).toHaveURL(/\/vi-pham\?ngay=&danh_tinh=chua_ro&mon=vest&trang_thai=cho_xac_minh&trang=2$/)
  await page.getByRole('button', { name: 'Bỏ lọc' }).click()
  await expect(page.getByLabel('Món thiếu')).toHaveValue('')
  expect(errors, errors.join('\n')).toEqual([])
})

test('Chi tiết: mở thẳng bằng địa chỉ, lý do không có ảnh hay clip, đóng thì ngừng tải clip', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  await giaApi(page)
  const hop = page.locator('.modal')

  await page.goto('/vi-pham/904')
  await expect(hop).toContainText('Thiếu mũ bảo hộ, áo phản quang')
  await expect(hop).toContainText(/Áo phản quang\s*08:00:30\s*08:02:04/)       // thời gian từng món
  await expect(hop).toContainText(/08:03:10 lại thiếu mũ bảo hộ/)               // các lần lặp
  // dữ liệu giả không có hanh_dong (người xem không xử lý được) nên không có nút nào; các nút xác minh: xu_ly_vi_pham.spec.js
  await expect(hop.getByRole('button', { name: /Đúng|Báo nhầm/ })).toHaveCount(0)   // DA5 chỉ xem
  await sach(page, 'chi tiết 904')
  await hop.getByRole('button', { name: 'Clip' }).click()
  await expect(hop.locator('video')).toBeVisible()
  const ngung = page.waitForEvent('requestfailed', { predicate: (r) => r.url().endsWith('/904/clip'), timeout: 10_000 })
  await hop.locator('.btn-close').click()
  await ngung
  await expect(hop).toHaveCount(0)
  await expect(page).toHaveURL(/\/vi-pham$/)

  for (const [id, cau] of [[903, 'Clip đang được ghi'], [903, 'Còn thiếu'], [902, 'Ảnh đã được xoá vì quá thời hạn lưu'], [902, 'Clip đã được xoá'],
    [901, 'Tổ trưởng chỉ xem được ảnh'], [999, 'Không tìm thấy vi phạm này']]) {
    await page.goto(`/vi-pham/${id}`)
    await expect(hop).toContainText(cau)
    await sach(page, `chi tiết ${id}`)
  }
})

test('Người lạ: lọc theo loại, bảng, chi tiết', async ({ page }) => {
  await dangNhap(page, 'giamsat')
  const errors = theoDoiLoi(page)
  const hoi = await giaApi(page, { ds: [...DS_LA, ...DS] })
  await page.goto('/vi-pham')
  const dong = page.locator('.sg-table tbody tr.clickable')
  await expect(dong).toHaveCount(7)
  await expect(dong.nth(0)).toContainText(/08:00:05.*Chưa rõ danh tính.*Người lạ.*Đang diễn ra.*Không.*Chờ xác minh/s)
  await expect(dong.nth(0)).not.toContainText('Thiếu')
  await expect(dong.nth(3)).toContainText('Thiếu đồ bảo hộ')
  await sach(page, 'bảng có người lạ')
  const loc = page.getByLabel('Loại vi phạm')
  await expect(loc.locator('option')).toHaveText(['Mọi loại vi phạm', 'Thiếu đồ bảo hộ', 'Người lạ', 'Ghi bằng tay'])
  for (const [ten, ma] of [['Người lạ', 'nguoi_la'], ['Thiếu đồ bảo hộ', 'thieu_bao_ho']]) {
    await loc.selectOption({ label: ten })
    await expect(page).toHaveURL(new RegExp(`[?&]loai=${ma}$`))
    await expect.poll(() => hoi.at(-1).loai).toBe(ma)
  }
  await page.getByRole('button', { name: 'Bỏ lọc' }).click()
  await expect.poll(() => 'loai' in hoi.at(-1)).toBe(false)

  const hop = page.locator('.modal')
  const GHI_CHU = 'Không có trong danh sách nhận diện. Có thể là công nhân chưa đăng ký khuôn mặt.'
  for (const [id, cau, coGhiChu] of [[923, 'Đang diễn ra', true], [922, 'Nhận ra là công nhân đã đăng ký', false], [921, 'Không còn nhìn rõ mặt', true]]) {
    await page.goto(`/vi-pham/${id}`)
    await expect(hop.locator('.vp-detail')).toContainText('Người lạ')
    await expect(hop).toContainText(cau)
    await expect(hop.getByText(GHI_CHU)).toHaveCount(coGhiChu ? 1 : 0)
    await expect(hop.getByText(/Thời gian từng món|Các lần lặp lại|Thiếu/)).toHaveCount(0)
    await sach(page, `chi tiết người lạ ${id}`)
  }
  expect(errors, errors.join('\n')).toEqual([])
})

test('Người lạ được nối lại khi trang đang mở: vẫn một dòng, trở về "Đang diễn ra", không báo lại', async ({ page }) => {
  const ds = [nguoiLa(921)]
  await giaApi(page, { ds })
  const kn = await giaTin(page)
  await dangNhap(page, 'giamsat')
  await page.goto('/vi-pham')
  const dong = page.locator('.sg-table tbody tr.clickable')
  await expect(dong).toHaveCount(1)
  await expect(dong).toContainText('1 phút 59 giây')
  await expect.poll(() => kn.so).toBeGreaterThan(0)
  const doi = (thay_doi, them) => {
    ds[0] = nguoiLa(921, them)
    kn.gui(tinViPham(921, thay_doi, { loai_vi_pham: 'nguoi_la', cong_nhan: null, mon_thieu: [], ket_thuc_luc: ds[0].ket_thuc_luc }))
  }
  doi(['mo_lai'], { ket_thuc_luc: null, dang_mo: true, ly_do_dong: null })
  await expect(dong).toContainText('Đang diễn ra')
  await expect(dong).toHaveCount(1)
  await dong.click()                                                   // chi tiết đang mở cũng đổi theo
  const hop = page.locator('.modal')
  await expect(hop).toContainText('Đang diễn ra')
  doi(['dong'], { ket_thuc_luc: gio('08:05:05'), ly_do_dong: 'nhan_ra_cong_nhan' })
  await expect(hop).toContainText(/Kéo dài\s*5 phút.*Nhận ra là công nhân đã đăng ký/s)
  await sach(page, 'chi tiết sau khi đóng')
  await hop.locator('.btn-close').click()
  await expect(dong).toHaveCount(1)
  await expect(dong).toContainText('5 phút')
  await expect(page.locator('.toast-item')).toHaveCount(0)
})

// ─── trang Giám sát ───
test('Giám sát: câu tình trạng, cảnh báo chậm, mất máy chủ thì gỡ hình rồi tự nối lại', async ({ page }) => {
  await giaApi(page)
  const kn = await giaTin(page)
  // lần hỏi tình trạng đầu tiên trả lời thật muộn: không được đè lên tin mới hơn đã nhận qua WebSocket
  let traLoi
  const muon = new Promise((ok) => { traLoi = ok })
  await page.route(/\/api\/giam-sat\/trang-thai$/, async (route) => {
    await muon
    await route.fulfill({ json: { trang_thai: 'dang_khoi_dong', mat_camera: false, van_de: [], khung_giay: null, so_nguoi: 0 } })
  })
  await dangNhap(page, 'giamsat')
  await page.goto('/giam-sat')
  await expect(page.locator('.vp-item')).toHaveCount(4)
  const tt = page.locator('.sg-card', { hasText: 'Tình trạng' })
  const bao = (them) => kn.gui({ loai: 'giam_sat_trang_thai', trang_thai: 'dang_chay', mat_camera: false, van_de: [], khung_giay: 4.3, so_nguoi: 2, ...them })
  await expect.poll(() => kn.so).toBeGreaterThan(0)
  bao()
  await expect(tt).toContainText(/Giám sát đang chạy.*4,3 khung\/giây.*Số người trong hình\s*2/s)
  await expect(tt.locator('.note.warn')).toHaveCount(0)
  const cauCu = page.waitForResponse(/\/api\/giam-sat\/trang-thai$/)
  traLoi()
  await cauCu
  await page.waitForTimeout(300)                                       // đủ để trang xử lý xong câu trả lời cũ
  await expect(tt).toContainText('Giám sát đang chạy')
  bao({ khung_giay: 2.4 })
  await expect(tt.locator('.note.warn')).toContainText('Máy đang xử lý chậm')
  for (const [them, cau] of [
    [{ mat_camera: true, van_de: ['mat_camera'], khung_giay: null }, 'Mất kết nối camera, đang tự thử lại'], [{ trang_thai: 'tat' }, 'Giám sát đang tắt'],
    [{ trang_thai: 'loi', van_de: ['loi'] }, 'Giám sát gặp lỗi, đang tự thử lại'], [{ trang_thai: 'loi', van_de: ['trung_camera'] }, 'trùng với camera của cổng'],
    [{ trang_thai: 'dang_khoi_dong' }, 'Giám sát đang khởi động'], [{ van_de: ['csdl', 'ghi_tep'] }, 'Cơ sở dữ liệu đang lỗi'],
  ]) {
    bao(them)
    await expect(tt).toContainText(cau)
    await sach(page, cau)
  }
  // bấm một vi phạm: mở chi tiết ngay trên trang này
  await page.locator('.vp-item').first().click()
  await expect(page.locator('.modal')).toContainText('08:03:10')
  await page.locator('.modal .btn-close').click()
  await expect(page).toHaveURL(/\/giam-sat$/)

  const hinh = page.getByAltText('Hình trực tiếp camera giám sát')
  await expect(hinh).toHaveCount(1)
  const cu = await hinh.getAttribute('src')
  await kn.ws.close()
  await expect(tt).toContainText('Mất kết nối tới máy chủ')
  await expect(hinh).toHaveCount(0)                                   // không để khung cuối đứng yên
  await expect(hinh).toHaveCount(1, { timeout: 10_000 })
  expect(await hinh.getAttribute('src')).not.toBe(cu)
  await expect(tt).toContainText('Giám sát đang khởi động')           // hỏi lại máy chủ, không giữ tình trạng trước lúc mất
})

// ─── thông báo nổi ───
test('Vi phạm mới: báo một lần, bấm vào mở chi tiết, không hiện ở Màn hình cổng', async ({ page }) => {
  await giaApi(page)
  const kn = await giaTin(page)
  await dangNhap(page, 'giamsat')
  await page.goto('/cong-nhan')
  await expect(page.locator('.page-head h1')).toBeVisible()
  await expect.poll(() => kn.so).toBeGreaterThan(0)
  const toast = page.locator('.toast-item')

  kn.gui(tinViPham(904, ['mo'], { cong_nhan: null }))
  await expect(toast).toContainText(/Vi phạm mới: Chưa rõ danh tính.*Thiếu mũ bảo hộ, lúc 08:00:05/s)
  kn.gui(tinViPham(904, ['danh_tinh', 'anh']))                         // cùng vi phạm: không báo thêm
  kn.gui(tinViPham(903, ['mo'], { mon_thieu: ['hardhat', 'vest'] }))
  await expect(toast).toHaveCount(2)
  kn.gui(tinViPham(903, ['gop']))                                      // vừa được gộp: không còn để mở
  await expect(toast).toHaveCount(1)
  await toast.locator('.toast-item__mo').click()
  await expect(page).toHaveURL(/\/vi-pham\/904$/)
  await expect(page.locator('.modal')).toContainText('Nguyễn Văn An')
  await expect(toast).toHaveCount(0)
  await page.reload()                                                  // tải lại trang cũng không báo lại
  await expect.poll(() => kn.so).toBeGreaterThan(1)
  await expect(page.locator('.modal')).toContainText('Nguyễn Văn An')
  kn.gui(tinViPham(904, ['danh_tinh']))
  await page.locator('.modal .btn-close').click()

  kn.gui(tinViPham(910, ['mo'], { cong_nhan: { ma: 'CN905', ten: 'Trần Thị Bình' } }))
  await expect(toast.filter({ hasText: 'CN905 Trần Thị Bình' })).toHaveCount(1)
  await expect(toast).toHaveCount(1)                                   // không có thông báo thứ hai cho 904
  await page.locator('.sidebar__link', { hasText: 'Màn hình cổng' }).click()
  await expect(page.locator('.gs-box')).toBeVisible()
  await expect(toast).toHaveCount(0)                                   // đang hiện dở cũng gỡ
  kn.gui(tinViPham(911, ['mo']))
  kn.gui({ loai: 'luot', id: 1, mau: 'vang', thong_bao: 'Tin sau cùng', thieu: [], gio: '08:01' })
  await expect(page.locator('.gs-box')).toContainText('Tin sau cùng')  // tin vi phạm đã tới trước tin này
  await expect(toast).toHaveCount(0)
  await expect(page.locator('body')).not.toContainText('Vi phạm')
})

test('Thông báo nổi: đúng câu cho từng loại vi phạm', async ({ page }) => {
  await giaApi(page, { ds: [...DS_LA, ...DS] })
  const kn = await giaTin(page)
  await dangNhap(page, 'giamsat')
  await page.goto('/cong-nhan')
  await expect(page.locator('.page-head h1')).toBeVisible()
  await expect.poll(() => kn.so).toBeGreaterThan(0)
  const toast = page.locator('.toast-item')
  kn.gui(tinViPham(904, ['mo'], { loai_vi_pham: 'thieu_bao_ho', mon_thieu: ['hardhat', 'vest'] }))
  await expect(toast).toContainText(/Vi phạm mới: CN901 Nguyễn Văn An.*Thiếu mũ bảo hộ, áo phản quang, lúc 08:00:05/s)
  kn.gui(tinViPham(923, ['mo'], { loai_vi_pham: 'nguoi_la', cong_nhan: null, mon_thieu: [] }))
  const la = toast.filter({ hasText: 'Người lạ' })
  await expect(la).toContainText(/Vi phạm mới: Chưa rõ danh tính.*Người lạ, lúc 08:00:05/s)
  await expect(la).not.toContainText('Thiếu')
  await sach(page, 'thông báo nổi')
  await la.locator('.toast-item__mo').click()
  await expect(page).toHaveURL(/\/vi-pham\/923$/)
  await expect(page.locator('.modal .vp-detail')).toContainText('Người lạ')
})

test('Tổ trưởng: tin đầu tiên là lúc có danh tính thì vẫn được báo', async ({ page }) => {
  await giaApi(page)
  const kn = await giaTin(page)
  await dangNhap(page, 'totruong')
  await expect.poll(() => kn.so).toBeGreaterThan(0)
  await expect(page.locator('.page-head h1')).toBeVisible()
  kn.gui(tinViPham(901, ['anh', 'clip']))                              // không phải vi phạm mới
  kn.gui(tinViPham(904, ['danh_tinh']))
  await expect(page.locator('.toast-item')).toHaveCount(1)
  await expect(page.locator('.toast-item')).toContainText('Nguyễn Văn An')
})

// ─── thẻ Vi phạm hôm nay ở Tổng quan ───
const homNay = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date())
const the = (page, ten) => page.locator('.stat', { has: page.locator('.stat__label', { hasText: new RegExp(`^${ten}$`) }) })
for (const [user, cau] of [['quantri', 'thiếu mũ, áo hoặc người lạ'], ['chihuy', 'thiếu mũ, áo hoặc người lạ'], ['giamsat', 'thiếu mũ, áo hoặc người lạ'],
  ['totruong', 'của công nhân trong tổ']]) {
  test(`${user}: thẻ Vi phạm hôm nay đếm đúng, tự cập nhật, bấm vào mở trang Vi phạm`, async ({ page }) => {
    const ds = [...DS]
    const hoi = await giaApi(page, { ds })
    const kn = await giaTin(page)
    await dangNhap(page, user)
    const errors = theoDoiLoi(page)
    await page.goto('/')
    const so = the(page, 'Vi phạm hôm nay').locator('.stat__value')
    await expect(so).toHaveText('4')
    await expect(the(page, 'Vi phạm hôm nay')).toContainText(cau)
    expect(hoi.at(-1)).toEqual({ ngay: homNay(), so_dong: '1' })
    await expect.poll(() => kn.so).toBeGreaterThan(0)
    ds.unshift(nguoiLa(930))
    kn.gui(tinViPham(930, ['mo'], { loai_vi_pham: 'nguoi_la', cong_nhan: null, mon_thieu: [] }))
    await expect(so).toHaveText('5')
    ds.length = 0
    kn.gui(tinViPham(930, ['gop']))
    await expect(so).toHaveText('0')
    await expect(the(page, 'Vi phạm hôm nay')).toContainText('chưa có vi phạm nào')
    await sach(page, `${user} Tổng quan`)
    await the(page, 'Vi phạm hôm nay').click()
    await expect(page).toHaveURL(/\/vi-pham$/)
    await expect(page.locator('.page-head h1')).toHaveText('Vi phạm')
    expect(errors, errors.join('\n')).toEqual([])
  })
}

test('Nhân sự: không có thẻ Vi phạm hôm nay, không hỏi API vi phạm', async ({ page }) => {
  const hoi = await giaApi(page)
  await dangNhap(page, 'nhansu')
  await page.goto('/')
  await expect(the(page, 'Công nhân đang làm')).toBeVisible()
  await page.waitForLoadState('networkidle')
  await expect(the(page, 'Vi phạm hôm nay')).toHaveCount(0)
  expect(hoi).toEqual([])
})

// ─── Việc cần xử lý: có mặt nhưng chưa chấm công ───
/** Trả lời giả cho Việc cần xử lý, dùng một công nhân có thật trong CSDL demo; -> { w, ds, gui: thân các yêu cầu bỏ qua } */
async function giaViec(page) {
  const w = (await (await page.request.get('/api/cong-nhan')).json()).ds[0]
  const viec = (loai, mo_ta, them) => ({
    loai, ten_loai: '', attendance_id: null, worker_id: w.id, ma: w.code, ho_ten: w.full_name, ngay: homNay(), mo_ta, phut: null, gio_vao: null,
    gio_ra: null, segment_id: null, phien_vao: null, ...them,
  })
  const kq = { w, gui: [], ds: [
    viec('co_mat_chua_cham_cong', 'Camera phòng lab thấy lần đầu 08:12, lần cuối 09:40, chưa có giờ vào'),
    viec('vang_khong_phep', 'Vắng cả ngày, chưa có phép (camera phòng lab có thấy trong ngày)', { ngay: '2026-12-28' }),
  ] }
  await page.route(/\/api\/viec-can-xu-ly$/, (route) => route.fulfill({ json: { tong: kq.ds.length, ds: kq.ds } }))
  await page.route(/\/api\/viec-can-xu-ly\/bo-qua-chua-cham-cong$/, (route) => {
    kq.gui.push(route.request().postDataJSON())
    if (kq.gui.length === 1) return route.fulfill({ status: 400, json: { detail: 'Lời nhắc hôm nay đã được bỏ qua' } })
    kq.ds.shift()
    return route.fulfill({ json: {} })
  })
  return kq
}
const NHAC = 'Có mặt nhưng chưa chấm công'

for (const user of ['quantri', 'nhansu']) {
  test(`${user}: nhắc chưa chấm công có nút Thêm giờ công, Bỏ qua (bắt buộc lý do)`, async ({ page }) => {
    await dangNhap(page, user)
    const { w, gui } = await giaViec(page)
    await page.goto('/viec-can-xu-ly')
    const dong = page.locator('.sg-table tbody tr')
    await expect(dong).toHaveCount(2)
    await page.getByRole('button', { name: `${NHAC} (1)` }).click()      // bộ lọc theo loại
    await expect(dong).toHaveCount(1)
    await expect(dong).toContainText(/Có mặt nhưng chưa chấm công.*thấy lần đầu 08:12, lần cuối 09:40/s)
    await expect(dong.getByRole('button')).toHaveText(['Thêm giờ công', 'Bỏ qua', ''])   // nút cuối: Mở ngày công, chỉ có hình
    await sach(page, 'Việc cần xử lý')
    expect(await page.locator('.page').innerText()).not.toMatch(/vi phạm/i)

    await dong.getByRole('button', { name: 'Thêm giờ công' }).click()
    await expect(page.locator('.day-modal')).toContainText(w.full_name)
    await expect(page.locator('.day-modal').getByRole('button', { name: 'Thêm phiên' })).toBeVisible()
    await page.locator('.day-modal .btn-close').click()
    await expect(page.locator('.modal')).toHaveCount(0)

    await dong.getByRole('button', { name: 'Bỏ qua' }).click()
    const hop = page.locator('.modal')
    const nut = hop.getByRole('button', { name: 'Bỏ qua' })
    expect(await hop.innerText()).not.toMatch(/vi phạm/i)
    await nut.click()
    await expect(hop).toContainText('Bắt buộc ghi lý do')
    expect(gui).toEqual([])
    await hop.locator('textarea').fill('Vào lấy đồ rồi về')
    await nut.click()
    await expect(hop).toContainText('Lời nhắc hôm nay đã được bỏ qua')  // máy chủ từ chối: hiện câu của máy chủ, hộp vẫn mở
    await nut.click()
    await expect(hop).toHaveCount(0)
    expect(gui.at(-1)).toEqual({ worker_id: w.id, ngay: homNay(), ly_do: 'Vào lấy đồ rồi về' })
    await page.getByRole('button', { name: /^Tất cả/ }).click()
    await expect(dong).toHaveCount(1)                                   // mục đã rời danh sách
    await expect(dong).toContainText('Vắng cả ngày')
  })
}

test('Tổ trưởng: chỉ xem lời nhắc chưa chấm công, không có nút xử lý', async ({ page }) => {
  await dangNhap(page, 'totruong')
  await giaViec(page)
  await page.goto('/viec-can-xu-ly')
  const nhac = page.locator('.sg-table tbody tr', { hasText: NHAC })
  await expect(nhac).toHaveCount(1)
  await expect(nhac.getByRole('button')).toHaveText([''])                // chỉ có Mở ngày công
  await expect(page.locator('.sg-table tbody tr', { hasText: 'Vắng cả ngày' }).getByRole('button', { name: 'Thêm phép' })).toBeVisible()
  await sach(page, 'Việc cần xử lý (tổ trưởng)')
})

test('Không có lời nhắc nào thì không hiện ô lọc của loại này', async ({ page }) => {
  await dangNhap(page, 'nhansu')
  const kq = await giaViec(page)
  kq.ds.shift()
  await page.goto('/viec-can-xu-ly')
  await expect(page.locator('.sg-table tbody tr')).toHaveCount(1)
  await expect(page.getByRole('button', { name: new RegExp(NHAC) })).toHaveCount(0)
})

// ─── đăng xuất ───
test('Đăng xuất: mọi tab đóng WebSocket và luồng hình; người sau không thấy dữ liệu của người trước', async ({ context }) => {
  // Playwright coi luồng MJPEG là "đã xong" ngay sau khung đầu, nên hỏi thẳng trình duyệt: dữ liệu có còn chảy về tab này không
  const mo = async () => {
    const page = await context.newPage()
    const kn = { page, ws: null, so: 0, luc: 0 }
    page.on('websocket', (w) => { kn.ws = w })
    const cdp = await context.newCDPSession(page)
    await cdp.send('Network.enable')
    cdp.on('Network.dataReceived', () => { kn.so += 1; kn.luc = Date.now() })
    return kn
  }
  const dangChay = async (t) => {
    const cu = t.so
    await expect.poll(() => t.so, { timeout: 15_000 }).toBeGreaterThan(cu + 5)
  }
  const daDung = (t) => expect.poll(() => Date.now() - t.luc, { timeout: 15_000 }).toBeGreaterThan(2500)   // đang phát thì tối đa 1 giây có một ảnh
  const a = await mo()
  const b = await mo()
  await dangNhap(a.page, 'quantri')
  await a.page.goto('/giam-sat')
  await b.page.goto('/man-hinh-cong')
  for (const t of [a, b]) {
    await dangChay(t)
    expect(t.ws.isClosed()).toBe(false)
  }
  await giaApi(a.page)
  await a.page.locator('.sidebar__link', { hasText: 'Vi phạm' }).click()
  await expect(a.page.locator('.sg-table tbody tr.clickable')).toHaveCount(4)
  await daDung(a)                                                      // rời trang Giám sát là đóng luồng hình
  await a.page.locator('.sidebar__link', { hasText: 'Giám sát' }).click()
  await dangChay(a)

  await a.page.locator('.user-btn').click()
  await a.page.getByRole('button', { name: /Đăng xuất/ }).click()
  for (const t of [a, b]) {
    await expect(t.page).toHaveURL(/\/login/)
    await expect.poll(() => t.ws.isClosed()).toBe(true)
    await daDung(t)
  }

  // đăng nhập tài khoản khác trong cùng tab, không tải lại trang: máy chủ chưa trả lời thì chưa được thấy gì
  let traLoi
  await a.page.unrouteAll()
  await giaApi(a.page, { cho: new Promise((ok) => { traLoi = ok }) })
  await dienDangNhap(a.page, 'totruong')
  await a.page.locator('.sidebar__link', { hasText: 'Vi phạm' }).click()
  await expect(a.page.locator('.page-head h1')).toHaveText('Vi phạm')
  await expect(a.page.locator('.sg-table tbody .skeleton').first()).toBeVisible()
  await expect(a.page.locator('.sg-table tbody tr.clickable')).toHaveCount(0)
  traLoi()
  await expect(a.page.locator('.sg-table tbody tr.clickable')).toHaveCount(4)
  await expect(a.page.getByLabel('Danh tính')).toHaveCount(0)          // tổ trưởng chỉ thấy vi phạm đã rõ người
})

// ─── cỡ màn hình ───
for (const [ten, width, height] of [['1366x768', 1366, 768], ['điện thoại', 390, 844]]) {
  test(`${ten}: hai trang mới không tràn ngang`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    await dangNhap(page, 'giamsat')
    await giaApi(page)
    for (const [duong, cho] of [['/giam-sat', '.vp-item'], ['/vi-pham', width < 768 ? '.vp-item' : 'tr.clickable'], ['/vi-pham/904', '.modal .vp-detail']]) {
      await page.goto(duong)
      await expect(page.locator(cho).first()).toBeVisible()
      const thua = await page.evaluate(() => [document.documentElement, document.querySelector('.modal-body')].map((x) => (x ? x.scrollWidth - x.clientWidth : 0)))
      expect(thua, duong).toEqual([0, 0])
    }
    if (width > 1000) {   // hình trực tiếp nằm trọn trong màn hình, không phải cuộn
      await page.goto('/giam-sat')
      const o = await page.locator('.cam-view').boundingBox()
      expect(o.y + o.height).toBeLessThan(height)
    }
  })

  test(`${ten}: Tổng quan và Việc cần xử lý không tràn ngang`, async ({ page }) => {
    await page.setViewportSize({ width, height })
    for (const [user, soThe] of [['quantri', 7], ['nhansu', 6], ['giamsat', 3]]) {
      await dangNhap(page, user)
      await giaApi(page, { ds: [...DS_LA, ...DS] })
      await giaViec(page)
      for (const [duong, cho] of [['/', '.stat__value'], ['/viec-can-xu-ly', '.sg-table tbody tr']]) {
        await page.goto(duong)
        await expect(page.locator(cho).first()).toBeVisible()
        await page.waitForLoadState('networkidle')
        expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), `${user} ${duong}`).toBe(0)
      }
      // các thẻ xếp kín hàng: hàng nào cũng chạm mép phải của lưới, thẻ cùng hàng cao bằng nhau
      await page.goto('/')
      await expect(page.locator('.stat__value')).toHaveCount(soThe)
      const hang = await page.evaluate(() => {
        const cac = [...document.querySelectorAll('.stat')].map((x) => x.getBoundingClientRect())
        const mep = Math.max(...cac.map((r) => r.right))
        return Object.values(Object.groupBy(cac, (r) => Math.round(r.top)))
          .map((h) => [Math.round(mep - Math.max(...h.map((r) => r.right))), Math.round(Math.max(...h.map((r) => r.height)) - Math.min(...h.map((r) => r.height)))])
      })
      expect(hang, user).toEqual(hang.map(() => [0, 0]))
      await page.unrouteAll({ behavior: 'ignoreErrors' })
      await page.context().clearCookies()
    }
  })
}
