import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import { Building2, CircleAlert, Pencil, Plus } from 'lucide-react'
import { layDanhSachNhaThau, suaNhaThau, taoNhaThau } from '../api/endpoints.js'
import { Card, EmptyRow, PageHead, Pill, RowMenu, SkeletonRows } from '../components/common/ui.jsx'
import { LOAI_NHA_THAU } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { toast } from '../lib/toast.js'

const trong = (v) => (v?.trim() ? v.trim() : null)

function NhaThauModal({ initial, onClose }) {
  const qc = useQueryClient()
  const sua = !!initial?.id
  const [f, setF] = useState({
    ten: initial?.ten ?? '', loai: initial?.loai ?? 'phu', ma_so_thue: initial?.ma_so_thue ?? '',
    nguoi_lien_he: initial?.nguoi_lien_he ?? '', dien_thoai: initial?.dien_thoai ?? '', ghi_chu: initial?.ghi_chu ?? '',
    dang_hoat_dong: initial?.dang_hoat_dong ?? true,
  })
  const [error, setError] = useState('')
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const luu = useMutation({
    mutationFn: (body) => (sua ? suaNhaThau(initial.id, body) : taoNhaThau(body)),
    meta: { silent: true },
    onSuccess: () => {
      toast.success(sua ? 'Đã lưu nhà thầu' : 'Đã thêm nhà thầu')
      for (const k of ['nha-thau', 'to-doi', 'cong-nhan']) qc.invalidateQueries({ queryKey: [k] })
      onClose()
    },
    onError: (err) => setError(err.message),
  })
  const submit = (e) => {
    e.preventDefault()
    if (!f.ten.trim()) { setError('Cần nhập tên nhà thầu.'); return }
    luu.mutate({
      ten: f.ten.trim(), loai: f.loai, ma_so_thue: trong(f.ma_so_thue), nguoi_lien_he: trong(f.nguoi_lien_he),
      dien_thoai: trong(f.dien_thoai), ghi_chu: trong(f.ghi_chu), dang_hoat_dong: f.dang_hoat_dong,
    })
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{sua ? 'Sửa nhà thầu' : 'Thêm nhà thầu'}</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="row g-3">
            <div className="col-12"><Form.Label htmlFor="nt-ten">Tên nhà thầu</Form.Label>
              <Form.Control id="nt-ten" maxLength={150} value={f.ten} onChange={set('ten')} autoFocus
                placeholder="vd Công ty TNHH Xây dựng An Phát" /></div>
            <div className="col-6"><Form.Label htmlFor="nt-loai">Loại</Form.Label>
              <Form.Select id="nt-loai" value={f.loai} onChange={set('loai')}>
                {Object.entries(LOAI_NHA_THAU).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
              </Form.Select></div>
            <div className="col-6"><Form.Label htmlFor="nt-mst">Mã số thuế</Form.Label>
              <Form.Control id="nt-mst" maxLength={14} inputMode="numeric" value={f.ma_so_thue} onChange={set('ma_so_thue')}
                placeholder="10 số hoặc 10 số-3 số" /></div>
            <div className="col-6"><Form.Label htmlFor="nt-lh">Người liên hệ</Form.Label>
              <Form.Control id="nt-lh" maxLength={100} value={f.nguoi_lien_he} onChange={set('nguoi_lien_he')} /></div>
            <div className="col-6"><Form.Label htmlFor="nt-dt">Điện thoại</Form.Label>
              <Form.Control id="nt-dt" maxLength={20} value={f.dien_thoai} onChange={set('dien_thoai')} /></div>
            <div className="col-12"><Form.Label htmlFor="nt-gc">Ghi chú</Form.Label>
              <Form.Control id="nt-gc" as="textarea" rows={2} maxLength={2000} value={f.ghi_chu} onChange={set('ghi_chu')} /></div>
            {sua && (
              <div className="col-12">
                <Form.Check type="switch" id="nt-hd" label="Đang hoạt động trên công trường" checked={f.dang_hoat_dong}
                  onChange={(e) => setF((p) => ({ ...p, dang_hoat_dong: e.target.checked }))} />
              </div>
            )}
          </div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
          <Button type="submit" disabled={luu.isPending}>{luu.isPending && <Spinner size="sm" />}{sua ? 'Lưu' : 'Thêm nhà thầu'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/** Nhà thầu (DA3): nhà thầu chính / phụ, gắn cho tổ đội ở trang Tổ đội; công nhân thuộc nhà thầu qua tổ đội. */
export default function NhaThauPage() {
  const co = useQuyen()
  const sua = co(Q.CONG_NHAN_SUA)
  const [modal, setModal] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['nha-thau'], queryFn: layDanhSachNhaThau })
  const ds = data?.ds ?? []
  return (
    <div className="page">
      {modal && <NhaThauModal initial={modal} onClose={() => setModal(null)} />}
      <PageHead title="Nhà thầu" sub={data ? `${ds.filter((x) => x.dang_hoat_dong).length} nhà thầu đang hoạt động` : ' '}>
        {sua && <Button onClick={() => setModal({})}><Plus size={16} strokeWidth={1.5} />Thêm nhà thầu</Button>}
      </PageHead>
      <Card flush>
        <div className="table-wrap">
          <table className="sg-table">
            <thead><tr><th>Nhà thầu</th><th>Loại</th><th>Mã số thuế</th><th>Liên hệ</th><th className="right">Tổ đội</th><th className="right">Công nhân</th><th>Trạng thái</th><th className="shrink" /></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={8} rows={3} />
                : !ds.length ? (
                  <EmptyRow colSpan={8} icon={Building2} title="Chưa có nhà thầu nào"
                    text="Thêm nhà thầu rồi gắn cho tổ đội ở trang Tổ đội để lọc công nhân theo nhà thầu."
                    action={sua && <Button onClick={() => setModal({})}><Plus size={16} strokeWidth={1.5} />Thêm nhà thầu đầu tiên</Button>} />
                ) : ds.map((x) => (
                  <tr key={x.id} className={x.dang_hoat_dong ? '' : 'muted-row'}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{x.ten}</div>
                      {x.ghi_chu && <div className="small muted note-cell" title={x.ghi_chu}>{x.ghi_chu}</div>}
                    </td>
                    <td className="nowrap">{LOAI_NHA_THAU[x.loai] ?? x.ten_loai}</td>
                    <td className="num nowrap">{x.ma_so_thue}</td>
                    <td>{x.nguoi_lien_he}{x.dien_thoai && <div className="small muted num">{x.dien_thoai}</div>}</td>
                    <td className="right num">{x.so_to}</td>
                    <td className="right num">
                      {x.so_cong_nhan ? <Link to={`/cong-nhan?nha_thau=${x.id}`}>{x.so_cong_nhan}</Link> : 0}
                    </td>
                    <td className="nowrap">{x.dang_hoat_dong ? <Pill tone="ok">Đang hoạt động</Pill> : <Pill tone="neutral">Ngừng hoạt động</Pill>}</td>
                    <td className="shrink">{sua && <RowMenu items={[{ label: 'Sửa', icon: Pencil, onClick: () => setModal(x) }]} />}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
