import { useState } from 'react'
import { useDispatch } from 'react-redux'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { CircleAlert, KeyRound } from 'lucide-react'
import { doiMatKhau } from '../../api/endpoints.js'
import { setUser } from '../../store/authSlice.js'
import { toast } from '../../lib/toast.js'

const TOI_THIEU = 8

/**
 * Đổi mật khẩu của chính mình. batBuoc: sau khi quản trị tạo tài khoản hoặc đặt lại mật khẩu, người dùng phải đổi
 * trước khi dùng tiếp (backend chặn mọi API khác bằng 403); hộp không đóng được, chỉ có nút Đăng xuất.
 */
export default function DoiMatKhauModal({ batBuoc = false, onClose, onDangXuat }) {
  const dispatch = useDispatch()
  const [form, setForm] = useState({ cu: '', moi: '', lai: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => { setForm((f) => ({ ...f, [k]: e.target.value })); setError('') }

  const submit = async (e) => {
    e.preventDefault()
    if (!form.cu || !form.moi) { setError('Nhập mật khẩu hiện tại và mật khẩu mới.'); return }
    if (form.moi.length < TOI_THIEU) { setError(`Mật khẩu mới phải có ít nhất ${TOI_THIEU} ký tự.`); return }
    if (form.moi !== form.lai) { setError('Hai lần nhập mật khẩu mới không giống nhau.'); return }
    if (form.moi === form.cu) { setError('Mật khẩu mới phải khác mật khẩu hiện tại.'); return }
    setBusy(true)
    try {
      const toi = await doiMatKhau(form.cu, form.moi)
      dispatch(setUser(toi))
      toast.success('Đã đổi mật khẩu')
      onClose?.()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal show onHide={batBuoc ? undefined : onClose} centered backdrop="static" keyboard={!batBuoc}>
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton={!batBuoc}>
          <Modal.Title><KeyRound size={17} strokeWidth={1.5} className="me-2" />Đổi mật khẩu</Modal.Title>
        </Modal.Header>
        <Modal.Body>
          {batBuoc && (
            <div className="note info mb-3">
              <CircleAlert size={18} />
              Tài khoản đang dùng mật khẩu tạm do quản trị cấp. Hãy đặt mật khẩu mới trước khi tiếp tục.
            </div>
          )}
          <Form.Group className="mb-3">
            <Form.Label htmlFor="mk-cu">{batBuoc ? 'Mật khẩu tạm' : 'Mật khẩu hiện tại'}</Form.Label>
            <Form.Control id="mk-cu" type="password" autoComplete="current-password" value={form.cu} onChange={set('cu')}
              autoFocus />
          </Form.Group>
          <Form.Group className="mb-3">
            <Form.Label htmlFor="mk-moi">Mật khẩu mới</Form.Label>
            <Form.Control id="mk-moi" type="password" autoComplete="new-password" value={form.moi} onChange={set('moi')} />
            <Form.Text>Ít nhất {TOI_THIEU} ký tự, khác mật khẩu hiện tại.</Form.Text>
          </Form.Group>
          <Form.Group>
            <Form.Label htmlFor="mk-lai">Nhập lại mật khẩu mới</Form.Label>
            <Form.Control id="mk-lai" type="password" autoComplete="new-password" value={form.lai} onChange={set('lai')} />
          </Form.Group>
          {error && <div className="note bad mt-3"><CircleAlert size={18} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          {batBuoc
            ? <Button variant="secondary" onClick={onDangXuat} disabled={busy}>Đăng xuất</Button>
            : <Button variant="secondary" onClick={onClose} disabled={busy}>Huỷ</Button>}
          <Button type="submit" disabled={busy}>{busy && <Spinner size="sm" />}Đổi mật khẩu</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}
