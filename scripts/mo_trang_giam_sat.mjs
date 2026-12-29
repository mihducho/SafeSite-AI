// Mo mot cua so Edge (co hien) o trang Giam sat, cho truong hop D cua scripts/do_toc_do_giam_sat.py. Dung Playwright va Edge co san.
//   node mo_trang_giam_sat.mjs <http://127.0.0.1:cong> <tai khoan tam> <thu muc ho so tam>     (mat khau: bien moi truong DO_MAT_KHAU)
// In SAN_SANG khi trang da co hinh, giu cua so toi khi stdin dong. Cua so bi dong giua chung thi thoat voi ma 1.
import { createRequire } from 'node:module'

const { chromium } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test')
const [goc, taiKhoan, hoSo] = process.argv.slice(2)

const edge = await chromium.launchPersistentContext(hoSo, { channel: 'msedge', headless: false, viewport: null, args: ['--start-maximized'] })
let xong = false
edge.on('close', () => { if (!xong) process.exit(1) })
process.stdin.on('end', async () => { xong = true; await edge.close(); process.exit(0) }).resume()

const trang = edge.pages()[0]
await trang.goto(`${goc}/login`)
await trang.fill('#username', taiKhoan)
await trang.fill('#password', process.env.DO_MAT_KHAU)
await trang.click('form button[type=submit]')
await trang.waitForSelector('.sidebar')
await trang.goto(`${goc}/giam-sat`, { waitUntil: 'domcontentloaded' })
await trang.waitForFunction(() => document.querySelector('.cam-view img')?.naturalWidth > 1, null, { timeout: 30_000 })
console.log('SAN_SANG')
