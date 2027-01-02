import { useMutation } from '@tanstack/react-query'
import { Modal, Button, Spinner } from 'react-bootstrap'
import { CircleAlert, TriangleAlert } from 'lucide-react'

/** Hỏi lại rồi làm luôn: lam() trả Promise, xong thì đóng; lỗi của máy chủ hiện ngay trong hộp */
export function HoiLai({ title, message, nut, variant = 'danger', lam, onClose }) {
  const chay = useMutation({ mutationFn: lam, meta: { silent: true }, onSuccess: onClose })
  return (
    <ConfirmModal show title={title} variant={variant} confirmLabel={nut} loading={chay.isPending} onConfirm={() => chay.mutate()} onCancel={onClose}
      message={<>{message}{chay.error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} /><div>{chay.error.message}</div></div>}</>} />
  )
}

/**
 * Hộp xác nhận dùng chung (thay cho window.confirm của trình duyệt).
 *
 * @param {{
 *   show: boolean,
 *   title?: string,
 *   message: import('react').ReactNode,
 *   onConfirm: () => void,
 *   onCancel: () => void,
 *   variant?: 'danger' | 'primary' | 'success',
 *   confirmLabel?: string,
 *   cancelLabel?: string,
 *   loading?: boolean,
 * }} props
 */
export default function ConfirmModal({
  show,
  title = 'Xác nhận',
  message,
  onConfirm,
  onCancel,
  variant = 'primary',
  confirmLabel = 'Xác nhận',
  cancelLabel = 'Huỷ',
  loading = false,
}) {
  const danger = variant === 'danger'
  const Icon = danger ? TriangleAlert : CircleAlert
  return (
    <Modal show={show} onHide={onCancel} centered backdrop="static">
      <Modal.Body className="d-flex gap-3" style={{ paddingTop: 18 }}>
        <span className={`stat__icon ${danger ? 'tone-bad' : 'tone-primary'}`}><Icon size={18} strokeWidth={1.5} /></span>
        <div>
          <div style={{ fontSize: 15, fontWeight: 600, marginBottom: 4 }}>{title}</div>
          <div className="muted" style={{ fontSize: 13.5, lineHeight: 1.55 }}>{message}</div>
        </div>
      </Modal.Body>
      <Modal.Footer>
        <Button variant="secondary" onClick={onCancel} disabled={loading}>{cancelLabel}</Button>
        <Button variant={variant} onClick={onConfirm} disabled={loading}>
          {loading && <Spinner size="sm" />}{confirmLabel}
        </Button>
      </Modal.Footer>
    </Modal>
  )
}
