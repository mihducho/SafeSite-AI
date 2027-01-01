import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Check, CircleAlert, RotateCcw, UserPen, X } from 'lucide-react'
import { xacMinhViPham } from '../../api/endpoints.js'
import { toast } from '../../lib/toast.js'
import ConfirmModal from '../common/ConfirmModal.jsx'
import ReasonModal from '../common/ReasonModal.jsx'
import { ChonCongNhan } from './ViPhamChung.jsx'

export const TOI_DA_MOT_LAN = 50   // giống app/services/xu_ly_vi_pham.py

const XONG = {
  dung: (n) => (n > 1 ? `Đã xác nhận ${n} vi phạm là đúng` : 'Đã xác nhận vi phạm là đúng'),
  bao_nham: (n) => (n > 1 ? `Đã đánh dấu ${n} vi phạm là báo nhầm` : 'Đã đánh dấu báo nhầm'),
  sua_nguoi: (n) => (n > 1 ? `Đã sửa người của ${n} vi phạm và xác nhận đúng` : 'Đã sửa người và xác nhận đúng'),
  mo_lai: () => 'Đã mở lại, vi phạm đang chờ xác minh',
}

/** Lỗi của máy chủ hiện ngay trong hộp, như ReasonModal */
function SuaNguoiModal({ ds, onConfirm, onClose }) {
  const [workerId, setWorkerId] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const submit = async (ev) => {
    ev.preventDefault()
    if (!workerId) { setError('Chọn công nhân vi phạm.'); return }
    setBusy(true)
    setError('')
    try {
      await onConfirm(Number(workerId))
      onClose()
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>Sửa người vi phạm</Modal.Title></Modal.Header>
        <Modal.Body>
          <p className="muted mb-3">
            {ds.length > 1 ? `${ds.length} vi phạm đã chọn sẽ được xác nhận là đúng và tính cho cùng một người.`
              : 'Chọn đúng người trong ảnh. Vi phạm được xác nhận là đúng và tính cho người này.'}
          </p>
          <Form.Label htmlFor="sn-cong-nhan">Công nhân vi phạm</Form.Label>
          <ChonCongNhan id="sn-cong-nhan" value={workerId} onChange={(v) => { setWorkerId(v); setError('') }}
            tru={ds.length === 1 ? ds[0].cong_nhan?.id : undefined} />
          {error && <div className="note bad mt-3"><CircleAlert size={18} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={busy}>Huỷ</Button>
          <Button type="submit" disabled={busy}>{busy && <Spinner size="sm" />}Lưu và xác nhận đúng</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/**
 * Xác minh vi phạm, dùng chung cho chi tiết (một vi phạm) và danh sách (nhiều vi phạm đã chọn). Bấm được nút nào là do máy chủ quyết định
 * (hanh_dong của từng vi phạm). -> { nut(ds, nhieu): các nút, hop: hộp thoại đang mở }.
 * Đặt `hop` ở chỗ luôn còn trên trang: người khác vừa xử lý trước thì danh sách làm mới, các nút biến mất, nhưng câu báo lỗi trong hộp phải còn.
 */
export function useXacMinh(onXong) {
  const qc = useQueryClient()
  const [mo, setMo] = useState(null)            // { hanhDong, ds }: ds giữ nguyên từ lúc bấm
  const [dangGui, setDangGui] = useState(false)
  const dong = () => setMo(null)

  const gui = async (hanhDong, ds, them) => {
    setDangGui(true)
    try {
      await xacMinhViPham({ ids: ds.map((e) => e.id), hanh_dong: hanhDong, dang_thay: ds[0].trang_thai, ...them })
      toast.success(XONG[hanhDong](ds.length))
      onXong?.()
    } finally {
      setDangGui(false)
      qc.invalidateQueries({ queryKey: ['vi-pham'] })   // cả khi lỗi: người khác vừa xử lý thì phải thấy kết quả mới
    }
  }
  const guiDung = (ds) => gui('dung', ds).catch((err) => toast.error(err.message)).then(dong)

  const nut = (ds, nhieu = false) => {
    const duoc = (h) => ds.length > 0 && ds.every((e) => e.hanh_dong?.includes(h))
    const hoi = (hanhDong) => () => setMo({ hanhDong, ds })
    return (
      <>
        {duoc('mo_lai') && <Button variant="secondary" disabled={dangGui} onClick={hoi('mo_lai')}><RotateCcw size={16} />Mở lại</Button>}
        {(nhieu || duoc('sua_nguoi')) && (
          <Button variant="secondary" disabled={dangGui || !duoc('sua_nguoi')} onClick={hoi('sua_nguoi')}
            title={duoc('sua_nguoi') ? undefined : 'Chỉ sửa người được khi mọi vi phạm đã chọn là thiếu đồ bảo hộ'}><UserPen size={16} />Sửa người</Button>
        )}
        {duoc('bao_nham') && <Button variant="secondary" disabled={dangGui} onClick={hoi('bao_nham')}><X size={16} />Báo nhầm</Button>}
        {duoc('dung') && (
          <Button disabled={dangGui} onClick={ds.length > 1 ? hoi('dung') : () => guiDung(ds)}>
            {dangGui && !mo ? <Spinner size="sm" /> : <Check size={16} />}Đúng
          </Button>
        )}
      </>
    )
  }

  const n = mo?.ds.length ?? 0
  const chuaRo = mo?.ds.filter((e) => e.loai === 'thieu_bao_ho' && !e.cong_nhan).length ?? 0
  const hop = !mo ? null
    : mo.hanhDong === 'dung' ? (
      <ConfirmModal show title={`Xác nhận ${n} vi phạm là đúng?`} confirmLabel="Xác nhận đúng" loading={dangGui} onCancel={dong} onConfirm={() => guiDung(mo.ds)}
        message={<>Hãy chắc là đã xem ảnh của từng vi phạm.{chuaRo > 0 && ` Có ${chuaRo} vi phạm chưa rõ danh tính, biết là ai thì nên dùng Sửa người.`}</>} />
    ) : mo.hanhDong === 'sua_nguoi' ? (
      <SuaNguoiModal ds={mo.ds} onClose={dong} onConfirm={(workerId) => gui('sua_nguoi', mo.ds, { worker_id: workerId })} />
    ) : mo.hanhDong === 'bao_nham' ? (
      <ReasonModal title={n > 1 ? `Đánh dấu ${n} vi phạm là báo nhầm?` : 'Đánh dấu báo nhầm?'} confirmLabel="Báo nhầm" placeholder="vd Mũ bị che khuất nên camera nhìn nhầm"
        message="Vi phạm báo nhầm không được tính nhưng vẫn giữ lại để xem. Chỉ quản trị mở lại được." onClose={dong}
        onConfirm={(lyDo) => gui('bao_nham', mo.ds, { ly_do: lyDo })} />
    ) : (
      <ReasonModal title="Mở lại để xác minh lại?" confirmLabel="Mở lại" placeholder="vd Chọn nhầm người" onClose={dong}
        message="Vi phạm trở về Chờ xác minh. Nếu đã sửa người thì tên về lại như camera nhận lúc đầu."
        onConfirm={(lyDo) => gui('mo_lai', mo.ds, { ly_do: lyDo })} />
    )
  return { nut, hop }
}
