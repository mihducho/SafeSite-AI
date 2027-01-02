import { gioPhutChu } from '../../lib/format.js'
import { chuThichNgay, SUA_TAY_TIP, trangThaiNgay } from '../../lib/labels.js'
import { Pill } from './ui.jsx'

/** Giờ làm của một ngày công, kèm số giờ làm đêm (sau 22:00, máy chủ tính) */
export function GioLam({ r }) {
  if (!r.so_phut_lam) return null
  return <>{gioPhutChu(r.so_phut_lam)}{r.phut_lam_dem > 0 && <div className="small muted">đêm {gioPhutChu(r.phut_lam_dem)}</div>}</>
}

/** Trạng thái một ngày công DO BACKEND TÍNH + badge "Có phép" / "Làm ngày lễ" / "Sửa tay" (r = dòng bảng công của API) */
export default function DayStatus({ r }) {
  const [text, tone] = trangThaiNgay(r)
  const coPhep = r.muon_co_phep || r.som_co_phep || (r.phep?.length ?? 0) > 0
  const daNoiPhep = ['nghi_phep', 'cong_tac'].includes(r.trang_thai_ngay) || r.trang_thai_ngay?.endsWith('co_phep')
  return (
    <span className="d-inline-flex gap-1 flex-wrap">
      <Pill tone={tone} title={chuThichNgay(r)}>{text}</Pill>
      {coPhep && !daNoiPhep && <Pill tone="info" className="no-dot">Có phép</Pill>}
      {r.lam_ngay_le && <Pill tone="info" className="no-dot" title={chuThichNgay(r)}>Làm ngày lễ</Pill>}
      {r.co_sua_tay && <Pill tone="neutral" className="no-dot" title={SUA_TAY_TIP}>Sửa tay</Pill>}
    </span>
  )
}
