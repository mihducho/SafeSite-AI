import { Link, useNavigate } from 'react-router-dom'
import { FileText, Info, TriangleAlert } from 'lucide-react'
import { ngay, ngayGio } from '../../lib/format.js'
import { MUC_XU_LY, TRANG_THAI_BIEN_BAN, laGhiTay, moTaViPham } from '../../lib/labels.js'
import { Pill, StatusBadge, Tabs } from '../common/ui.jsx'
import { AnhNho, TenNguoi, gioViPham } from './ViPhamChung.jsx'
import { TOI_DA_MOT_LAN } from './XacMinh.jsx'

const TRANG = [{ key: '/vi-pham', label: 'Vi phạm', icon: TriangleAlert }, { key: '/vi-pham/bien-ban', label: 'Biên bản', icon: FileText }]

/** Chuyển giữa hai trang Vi phạm và Biên bản (cùng một mục trên menu) */
export function TabViPham({ active }) {
  const navigate = useNavigate()
  return <div className="bb-tab"><Tabs active={active} tabs={TRANG} onChange={(k) => navigate(k)} /></div>
}

/** Bản nháp chưa có số */
export const tenBienBan = (b) => b.so ?? 'Bản nháp'

export const lucBienBan = (b) => (b.chot_luc ? `Chốt ${ngayGio(b.chot_luc)}` : `Tạo ${ngayGio(b.tao_luc)}`)

/** Danh sách biên bản gọn: trang Biên bản trên điện thoại, tab Vi phạm của công nhân. khongTen: cả danh sách là của một người */
export const DanhSachBienBan = ({ ds, khongTen = false }) => ds.map((b) => (
  <Link key={b.id} to={`/vi-pham/bien-ban/${b.id}`} className="vp-item">
    <span className="vp-item__chu">
      <span className="d-flex align-items-center flex-wrap gap-2 num">
        <b>{tenBienBan(b)}</b><StatusBadge map={TRANG_THAI_BIEN_BAN} value={b.trang_thai} />
      </span>
      {!khongTen && <TenNguoi nguoi={b.cong_nhan} />}
      <span className="small muted num">{b.so_vi_pham} vi phạm{b.lan_thu ? ` · lần thứ ${b.lan_thu}` : ''} · {lucBienBan(b)}</span>
    </span>
  </Link>
))

/** Ở một vi phạm đã nằm trong biên bản: bấm để mở biên bản đó */
export const LinkBienBan = ({ b }) => (
  <Link to={`/vi-pham/bien-ban/${b.id}`} className="bb-link num" title="Mở biên bản" onClick={(ev) => ev.stopPropagation()}>{b.so ?? 'Bản nháp biên bản'}</Link>
)

export const chonHopLe = (ds) => ds.length > 0 && ds.length <= TOI_DA_MOT_LAN

/** Lần thứ mấy và mức xử lý là theo vi phạm mới nhất trong số được chọn (máy chủ tính sẵn cho từng vi phạm) */
export function LanThu({ ds, cuaSo }) {
  if (!ds.length) return <div className="note warn"><Info size={16} />Chọn ít nhất một vi phạm.</div>
  if (!chonHopLe(ds)) return <div className="note warn"><Info size={16} />Một biên bản có tối đa {TOI_DA_MOT_LAN} vi phạm, hãy bỏ bớt.</div>
  const e = ds.reduce((m, x) => (x.bat_dau_luc > m.bat_dau_luc ? x : m))
  return (
    <div className="note info"><Info size={16} />
      <span>Đây sẽ là <b>lần thứ {e.lan_thu}</b> bị lập biên bản trong {cuaSo} ngày. Mức xử lý: {MUC_XU_LY[e.muc_xu_ly]}.</span>
    </div>
  )
}

const AiThay = ({ e }) => (laGhiTay(e) ? `${e.nguoi_ghi} ghi bằng tay` : `${e.camera?.ten ?? 'Camera'}${e.da_sua_nguoi ? ', đã sửa người' : ''}`)

/** Các vi phạm của một biên bản. Có onDoi(vi phạm, bật) thì là danh sách để chọn, không thì mỗi dòng mở chi tiết vi phạm. */
export function DanhSachViPham({ ds, chon, onDoi }) {
  return ds.map((e) => {
    const chu = (
      <span className="vp-item__chu">
        <span className="d-flex align-items-center flex-wrap gap-2 num">
          <b>{gioViPham(e)}</b><span className="small muted">{ngay(e.bat_dau_luc)}</span>{e.dang_mo && <Pill tone="bad">Đang diễn ra</Pill>}
        </span>
        <span className="small text-bad">{moTaViPham(e.loai, e.mon_thieu, e.loai_ghi_tay)}</span>
        {e.mo_ta && <span className="small vp-chu">{e.mo_ta}</span>}
        <span className="small muted"><AiThay e={e} /></span>
      </span>
    )
    return onDoi ? (
      <label key={e.id} className="vp-dong bb-chon">
        <span className="vp-chon">
          <input type="checkbox" className="form-check-input" checked={chon.includes(e.id)} onChange={(ev) => onDoi(e, ev.target.checked)}
            aria-label={`Chọn vi phạm lúc ${gioViPham(e)} ngày ${ngay(e.bat_dau_luc)}, số ${e.id}`} />
        </span>
        <AnhNho e={e} />{chu}
      </label>
    ) : <Link key={e.id} to={`/vi-pham/${e.id}`} className="vp-item" title="Xem ảnh, clip của vi phạm này">{chu}</Link>
  })
}
