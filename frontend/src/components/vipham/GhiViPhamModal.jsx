import { useEffect, useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Camera, CircleAlert, Info, X } from 'lucide-react'
import { ghiViPham } from '../../api/endpoints.js'
import { useWebConfig } from '../../hooks/useWebConfig.js'
import { dongHo, hhmm } from '../../lib/format.js'
import { LOAI_GHI_TAY } from '../../lib/labels.js'
import { TimeInput } from '../common/ui.jsx'
import { ChonCongNhan } from './ViPhamChung.jsx'

/** Ghi vi phạm camera không thấy. Ghi xong là vi phạm đúng, không phải xác minh lại. onXong(vi phạm vừa ghi) */
export default function GhiViPhamModal({ onClose, onXong }) {
  const { tz, today, maxUploadMb } = useWebConfig()
  const qc = useQueryClient()
  const oTep = useRef(null)
  const [form, setForm] = useState(() => ({ loai: '', worker_id: '', ngay: today, gio: dongHo(tz).gio.slice(0, 5), mo_ta: '' }))
  const [anh, setAnh] = useState(null)   // { tep, url }
  const [error, setError] = useState('')
  useEffect(() => () => { if (anh) URL.revokeObjectURL(anh.url) }, [anh])
  const dat = (k) => (v) => { setForm((f) => ({ ...f, [k]: v })); setError('') }
  const khac = form.loai === 'khac'

  const luu = useMutation({
    mutationFn: ghiViPham,
    meta: { silent: true },
    onSuccess: (e) => {
      qc.invalidateQueries({ queryKey: ['vi-pham'] })
      onXong(e)
      onClose()
    },
    onError: (err) => setError(err.message),
  })

  const chonAnh = (ev) => {
    const tep = ev.target.files?.[0]
    ev.target.value = ''   // chọn lại đúng tệp cũ vẫn nhận
    if (!tep) return
    if (tep.size > maxUploadMb * 1024 * 1024) { setError(`Ảnh lớn hơn ${maxUploadMb} MB, hãy chọn ảnh khác.`); return }
    setAnh({ tep, url: URL.createObjectURL(tep) })
    setError('')
  }

  const submit = (ev) => {
    ev.preventDefault()
    try {
      if (!form.loai) throw new Error('Chọn loại vi phạm.')
      if (!form.worker_id) throw new Error('Chọn công nhân vi phạm.')
      const gio = hhmm(form.gio, 'Giờ')
      if (!form.ngay || !gio) throw new Error('Nhập ngày và giờ vi phạm.')
      if (khac && !form.mo_ta.trim()) throw new Error('Chọn vi phạm khác thì phải ghi mô tả.')
      const fd = new FormData()
      fd.append('loai', form.loai)
      fd.append('worker_id', form.worker_id)
      fd.append('luc', `${form.ngay}T${gio}`)
      if (form.mo_ta.trim()) fd.append('mo_ta', form.mo_ta.trim())
      if (anh) fd.append('anh', anh.tep)
      setError('')
      luu.mutate(fd)
    } catch (err) { setError(err.message) }
  }

  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>Ghi vi phạm</Modal.Title></Modal.Header>
        <Modal.Body>
          <p className="muted mb-3">Dùng cho vi phạm mà camera không thấy. Ghi xong là vi phạm đúng, không phải xác minh lại.</p>
          <div className="row g-3">
            <Form.Group className="col-12">
              <Form.Label htmlFor="gt-loai">Loại vi phạm</Form.Label>
              <Form.Select id="gt-loai" value={form.loai} onChange={(e) => dat('loai')(e.target.value)} autoFocus>
                <option value="">Chọn loại vi phạm</option>
                {Object.entries(LOAI_GHI_TAY).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
              </Form.Select>
            </Form.Group>
            <Form.Group className="col-12">
              <Form.Label htmlFor="gt-cong-nhan">Công nhân vi phạm</Form.Label>
              <ChonCongNhan id="gt-cong-nhan" value={form.worker_id} onChange={dat('worker_id')} />
            </Form.Group>
            <Form.Group className="col-7">
              <Form.Label htmlFor="gt-ngay">Ngày</Form.Label>
              <Form.Control id="gt-ngay" type="date" max={today} value={form.ngay} onChange={(e) => dat('ngay')(e.target.value)} />
            </Form.Group>
            <Form.Group className="col-5">
              <Form.Label htmlFor="gt-gio">Giờ</Form.Label>
              <TimeInput id="gt-gio" value={form.gio} onChange={dat('gio')} />
            </Form.Group>
            <Form.Group className="col-12">
              <Form.Label htmlFor="gt-mo-ta">Mô tả {khac ? '(bắt buộc)' : '(không bắt buộc)'}</Form.Label>
              <Form.Control id="gt-mo-ta" as="textarea" rows={2} maxLength={1000} value={form.mo_ta} onChange={(e) => dat('mo_ta')(e.target.value)}
                placeholder="vd Hút thuốc cạnh kho sơn, đã nhắc tại chỗ" />
            </Form.Group>
            <div className="col-12">
              <div className="form-label">Ảnh (không bắt buộc)</div>
              <div className="d-flex align-items-center gap-2 flex-wrap">
                {anh && <img className="thumb wide" src={anh.url} alt="Ảnh đã chọn" />}
                <Button variant="secondary" onClick={() => oTep.current?.click()}><Camera size={16} />{anh ? 'Đổi ảnh' : 'Chụp hoặc chọn ảnh'}</Button>
                {anh && <Button variant="text" className="btn-text" onClick={() => setAnh(null)}><X size={16} />Bỏ ảnh</Button>}
                <input ref={oTep} type="file" accept="image/jpeg,image/png" hidden onChange={chonAnh} aria-label="Ảnh vi phạm" />
              </div>
              <div className="note neutral mt-2"><Info size={16} />Chỉ chụp người vi phạm, không để lọt mặt người khác vào ảnh.</div>
            </div>
          </div>
          {error && <div className="note bad mt-3" role="alert"><CircleAlert size={18} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
          <Button type="submit" disabled={luu.isPending}>{luu.isPending && <Spinner size="sm" />}Ghi vi phạm</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}
