import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Form } from 'react-bootstrap'
import { ImageOff } from 'lucide-react'
import { layDanhSachCongNhan } from '../../api/endpoints.js'
import { gio, khoangThoiGian, ngay } from '../../lib/format.js'
import { CHUA_RO, KHONG_CO_ANH, XAC_MINH, laGhiTay, moTaViPham } from '../../lib/labels.js'
import { Pill, StatusBadge } from '../common/ui.jsx'

/** Giờ của vi phạm; ghi bằng tay thì chỉ có giờ phút */
export const gioViPham = (e) => gio(e.bat_dau_luc, !laGhiTay(e))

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

export const KeoDai = ({ e }) => (laGhiTay(e) ? <span className="muted">Ghi bằng tay</span>
  : e.dang_mo ? <Pill tone="bad">Đang diễn ra</Pill> : <span>{khoangThoiGian(e.bat_dau_luc, e.ket_thuc_luc)}</span>)

/**
 * Danh sách gọn cho chỗ hẹp: cột phải của trang Giám sát, trang Vi phạm trên điện thoại, tab Vi phạm của công nhân. truoc(e): phần đứng trước
 * mỗi dòng (ô chọn). Trạng thái chỉ hiện khi đã xử lý, trừ khi coTrangThai. khongTen: cả danh sách là của một người.
 */
export function DanhSachGon({ ds, onOpen, coNgay = false, coTrangThai = false, khongTen = false, truoc }) {
  return ds.map((e) => {
    const dong = (
      <button key={e.id} type="button" className="vp-item" onClick={() => onOpen(e)}>
        <AnhNho e={e} />
        <span className="vp-item__chu">
          <span className="d-flex align-items-center flex-wrap gap-2 num">
            <b>{coNgay && `${ngay(e.bat_dau_luc)} `}{gioViPham(e)}</b><span className="small muted"><KeoDai e={e} /></span>
            {(coTrangThai || e.trang_thai !== 'cho_xac_minh') && <StatusBadge map={XAC_MINH} value={e.trang_thai} />}
          </span>
          {!khongTen && <TenNguoi nguoi={e.cong_nhan} />}
          <span className="small text-bad">{moTaViPham(e.loai, e.mon_thieu, e.loai_ghi_tay)}</span>
          {e.bien_ban && <span className="small muted num">{e.bien_ban.so ? `Biên bản ${e.bien_ban.so}` : 'Bản nháp biên bản'}</span>}
        </span>
      </button>
    )
    return truoc ? <div key={e.id} className="vp-dong">{truoc(e)}{dong}</div> : dong
  })
}

/** Chọn một công nhân đang làm. tru: id người không hiện */
export function ChonCongNhan({ id, value, onChange, tru }) {
  const { data } = useQuery({ queryKey: ['cong-nhan', { trang_thai: 'dang_lam' }], queryFn: () => layDanhSachCongNhan({ trang_thai: 'dang_lam' }) })
  return (
    <Form.Select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">Chọn công nhân</option>
      {(data?.ds ?? []).filter((w) => w.id !== tru).map((w) => <option key={w.id} value={w.id}>{w.code} – {w.full_name}</option>)}
    </Form.Select>
  )
}
