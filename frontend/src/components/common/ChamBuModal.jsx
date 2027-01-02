import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { CircleAlert, Info } from 'lucide-react'
import { chamBuNhieuNguoi } from '../../api/endpoints.js'
import { useLamMoiCong } from '../../hooks/useLamMoiCong.js'
import { gioHomSau, hhmm, thuNgay } from '../../lib/format.js'
import { chuThichNgay, trangThaiNgay } from '../../lib/labels.js'
import { toast } from '../../lib/toast.js'
import { OChon, Pill, TimeInput } from './ui.jsx'

const chuaRa = (r) => r.phien.find((p) => p.trang_thai === 'mo' || p.trang_thai === 'thieu_gio_ra')
const CACH = {
  them: { ten: 'Thêm giờ vào, giờ ra', chonSan: (r) => ['chua_vao', 'vang'].includes(r.trang_thai_ngay) },
  dong: { ten: 'Nhập giờ ra cho người chưa ra', chonSan: (r) => !!chuaRa(r) },
}

/** Vì sao không chấm bù được cho một người theo cách đang chọn; được thì null */
function viSaoKhong(r, cach, coGioRa) {
  if (r.trang_thai_ngay === 'ngoai_thoi_gian_lam_viec') return 'Ngoài thời gian làm việc'
  if (cach === 'dong') return chuaRa(r) ? null : 'Không có phiên nào chưa ra'
  return chuaRa(r) && !coGioRa ? 'Còn phiên chưa ra, phải nhập cả giờ ra' : null
}

/**
 * Chấm bù cùng một giờ cho nhiều người trong một ngày (cổng mất điện, cả tổ quên quét). ds: các dòng bảng công của ngày và tổ đang xem.
 * Máy chủ kiểm tra từng người; một người sai thì không ghi cho ai, câu lỗi nêu đủ tên.
 */
export default function ChamBuModal({ ngay, tenTo, ds, onClose }) {
  const lamMoi = useLamMoiCong()
  const [cach, setCach] = useState('them')
  const [chon, setChon] = useState(() => new Set(ds.filter(CACH.them.chonSan).map((r) => r.worker_id)))
  const [vao, setVao] = useState('')
  const [ra, setRa] = useState('')
  const [lyDo, setLyDo] = useState('')
  const [error, setError] = useState('')
  const coGioRa = !!ra.trim()
  const xep = [...ds].sort((a, b) => CACH[cach].chonSan(b) - CACH[cach].chonSan(a))   // người chọn sẵn lên đầu, còn lại giữ thứ tự bảng công
  const hop = ds.filter((r) => !viSaoKhong(r, cach, coGioRa))
  const daChon = hop.filter((r) => chon.has(r.worker_id))
  const doi = (ids, bat) => setChon((cu) => {
    const moi = new Set(cu)
    ids.forEach((i) => (bat ? moi.add(i) : moi.delete(i)))
    return moi
  })
  const doiCach = (k) => { setCach(k); setChon(new Set(ds.filter(CACH[k].chonSan).map((r) => r.worker_id))); setError('') }
  // ca đêm trong số người đã chọn: giờ nhập trước mốc là của sáng hôm sau (mốc do máy chủ trả)
  const caDem = [...new Set(daChon.filter((r) => r.ca_gio.moc_hom_sau).map((r) => `${r.ca}: giờ trước ${r.ca_gio.moc_hom_sau} là của sáng hôm sau.`))]

  const luu = useMutation({
    mutationFn: chamBuNhieuNguoi,
    meta: { silent: true },
    onSuccess: (r) => { toast.success(`Đã chấm bù cho ${r.so_nguoi} người`); lamMoi(); onClose() },
    onError: (err) => setError(err.message),
  })
  const submit = (e) => {
    e.preventDefault()
    try {
      const gio_vao = cach === 'them' ? hhmm(vao, 'Giờ vào') : null
      const gio_ra = hhmm(ra, 'Giờ ra')
      if (cach === 'them' && !gio_vao) throw new Error('Nhập giờ vào.')
      if (cach === 'dong' && !gio_ra) throw new Error('Nhập giờ ra.')
      if (!lyDo.trim()) throw new Error('Bắt buộc ghi lý do khi chấm công thủ công.')
      setError('')
      luu.mutate({ worker_ids: daChon.map((r) => r.worker_id), ngay, gio_vao, gio_ra, ly_do: lyDo.trim() })
    } catch (err) { setError(err.message) }
  }

  return (
    <Modal show onHide={onClose} centered size="lg" scrollable backdrop="static">
      <Modal.Header closeButton><Modal.Title>Chấm bù nhiều người</Modal.Title></Modal.Header>
      <Modal.Body>
        <Form id="cham-bu" onSubmit={submit} noValidate>
          <div className="small muted mb-3">{thuNgay(ngay)} · {tenTo ?? 'Tất cả tổ'}</div>
          <div className="choice-row mb-3" role="group" aria-label="Cách chấm bù">
            {Object.entries(CACH).map(([k, { ten }]) => (
              <button key={k} type="button" className={`choice${cach === k ? ' active' : ''}`} aria-pressed={cach === k} onClick={() => doiCach(k)}>{ten}</button>
            ))}
          </div>
          <div className="row g-3 mb-3">
            {cach === 'them' && <div className="col-6 col-sm-3"><Form.Label htmlFor="b-vao">Giờ vào</Form.Label><TimeInput id="b-vao" value={vao} onChange={setVao} autoFocus /></div>}
            <div className="col-6 col-sm-3"><Form.Label htmlFor="b-ra">Giờ ra{cach === 'them' ? ' (trống = đang làm)' : ''}</Form.Label><TimeInput id="b-ra" value={ra} onChange={setRa} /></div>
            <div className={cach === 'them' ? 'col-sm-6' : 'col-sm-9'}><Form.Label htmlFor="b-ly-do">Lý do (bắt buộc)</Form.Label>
              <Form.Control id="b-ly-do" maxLength={500} value={lyDo} onChange={(e) => setLyDo(e.target.value)} placeholder="vd Cổng mất điện cả buổi sáng" /></div>
          </div>
          {caDem.length > 0 && <div className="note info mb-3"><Info size={17} strokeWidth={1.5} /><div>{caDem.map((cau) => <div key={cau}>{cau}</div>)}</div></div>}
          {error && <div className="note bad mb-3" role="alert"><CircleAlert size={17} strokeWidth={1.5} /><div>{error}</div></div>}
          <div className="bb-ds cb-ds">
            <div className="vp-dong">
              <OChon chon={hop.length > 0 && daChon.length === hop.length} motPhan={daChon.length > 0 && daChon.length < hop.length} tat={!hop.length} ten="Chọn tất cả"
                onDoi={() => doi(hop.map((r) => r.worker_id), daChon.length < hop.length)}><b className="num">Đã chọn {daChon.length}/{hop.length} người</b></OChon>
            </div>
            {xep.map((r) => {
              const khong = viSaoKhong(r, cach, coGioRa)
              const [chu, tone] = trangThaiNgay(r)
              const mo = chuaRa(r)
              return (
                <div key={r.worker_id} className={`vp-dong cb-dong${khong ? ' khong' : ''}`}>
                  <OChon chon={!khong && chon.has(r.worker_id)} tat={!!khong} onDoi={(e) => doi([r.worker_id], e.target.checked)} ten={`Chọn ${r.ho_ten}`}>
                    <span className="person__text">
                      <span className="person__name">{r.ho_ten}</span>
                      <span className="person__sub">{[r.ma, r.to_doi, r.ca].filter(Boolean).join(' · ')}</span>
                    </span>
                  </OChon>
                  <span className="cb-dong__phu">
                    <Pill tone={tone} title={chuThichNgay(r)}>{chu}</Pill>
                    {(khong || mo) && <span className="small muted">{khong ?? `vào ${gioHomSau(mo.vao, mo.vao_hom_sau)}`}</span>}
                  </span>
                </div>
              )
            })}
          </div>
        </Form>
      </Modal.Body>
      <Modal.Footer>
        <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
        <Button type="submit" form="cham-bu" disabled={!daChon.length || luu.isPending}>{luu.isPending && <Spinner size="sm" />}Chấm bù {daChon.length} người</Button>
      </Modal.Footer>
    </Modal>
  )
}
