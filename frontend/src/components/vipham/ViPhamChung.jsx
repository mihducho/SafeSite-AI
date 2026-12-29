import { useState } from 'react'
import { ImageOff } from 'lucide-react'
import { gio, khoangThoiGian, ngay } from '../../lib/format.js'
import { CHUA_RO, KHONG_CO_ANH, moTaViPham } from '../../lib/labels.js'
import { Pill } from '../common/ui.jsx'

/** Ảnh nhỏ của một vi phạm trong bảng, danh sách */
export function AnhNho({ e }) {
  const [loi, setLoi] = useState(false)
  return e.anh && !loi
    ? <img className="thumb wide" src={`${e.anh}?nho=1`} alt="" loading="lazy" onError={() => setLoi(true)} />
    : <span className="thumb wide thumb--empty" title={KHONG_CO_ANH[e.ly_do_khong_anh] ?? 'Không tải được ảnh'}><ImageOff size={18} /></span>
}

export function TenNguoi({ nguoi }) {
  return nguoi ? (
    <span className="person__text">
      <span className="person__name">{nguoi.ten}</span>
      <span className="person__sub">{nguoi.ma}</span>
    </span>
  ) : <span className="text-warn" style={{ fontWeight: 600 }}>{CHUA_RO}</span>
}

export const KeoDai = ({ e }) => (e.dang_mo ? <Pill tone="bad">Đang diễn ra</Pill> : <span>{khoangThoiGian(e.bat_dau_luc, e.ket_thuc_luc)}</span>)

/** Danh sách gọn cho chỗ hẹp: cột phải của trang Giám sát, trang Vi phạm trên điện thoại */
export function DanhSachGon({ ds, onOpen, coNgay = false }) {
  return ds.map((e) => (
    <button key={e.id} type="button" className="vp-item" onClick={() => onOpen(e)}>
      <AnhNho e={e} />
      <span className="vp-item__chu">
        <span className="d-flex align-items-center flex-wrap gap-2 num">
          <b>{coNgay && `${ngay(e.bat_dau_luc)} `}{gio(e.bat_dau_luc, true)}</b><span className="small muted"><KeoDai e={e} /></span>
        </span>
        <TenNguoi nguoi={e.cong_nhan} />
        <span className="small text-bad">{moTaViPham(e.loai, e.mon_thieu)}</span>
      </span>
    </button>
  ))
}
