import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Award, CircleAlert, Info, Pencil, Plus } from 'lucide-react'
import { layDanhMucChungChi, suaLoaiChungChi, taoLoaiChungChi } from '../api/endpoints.js'
import { Card, EmptyRow, PageHead, Pill, RowMenu, SkeletonRows } from '../components/common/ui.jsx'
import { CAN_DOI_CHIEU, NHOM_HUAN_LUYEN } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { toast } from '../lib/toast.js'

const trong = (v) => (v?.trim() ? v.trim() : null)

function LoaiModal({ initial, onClose }) {
  const qc = useQueryClient()
  const sua = !!initial?.id
  const [f, setF] = useState({
    ten: initial?.ten ?? '', ten_ngan: initial?.ten_ngan ?? '', nhom_ap_dung: initial?.nhom_ap_dung ?? [],
    thoi_han_thang: initial?.thoi_han_thang ?? '', mo_ta: initial?.mo_ta ?? '', dang_dung: initial?.dang_dung ?? true,
  })
  const [error, setError] = useState('')
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const doiNhom = (n) => setF((p) => ({
    ...p, nhom_ap_dung: p.nhom_ap_dung.includes(n) ? p.nhom_ap_dung.filter((x) => x !== n) : [...p.nhom_ap_dung, n].sort(),
  }))
  const luu = useMutation({
    mutationFn: (body) => (sua ? suaLoaiChungChi(initial.id, body) : taoLoaiChungChi(body)),
    meta: { silent: true },
    onSuccess: () => {
      toast.success(sua ? 'Đã lưu loại chứng chỉ' : 'Đã thêm loại chứng chỉ')
      for (const k of ['loai-chung-chi', 'cong-nhan', 'dieu-kien', 'viec-can-xu-ly', 'tong-quan']) qc.invalidateQueries({ queryKey: [k] })
      onClose()
    },
    onError: (err) => setError(err.message),
  })
  const submit = (e) => {
    e.preventDefault()
    if (!f.ten.trim()) { setError('Cần nhập tên loại chứng chỉ.'); return }
    const han = String(f.thoi_han_thang).trim()
    if (han && !/^\d+$/.test(han)) { setError('Thời hạn là số tháng (số nguyên), bỏ trống nếu không hết hạn.'); return }
    luu.mutate({
      ten: f.ten.trim(), ten_ngan: trong(f.ten_ngan), nhom_ap_dung: f.nhom_ap_dung, thoi_han_thang: han ? Number(han) : null,
      mo_ta: trong(f.mo_ta), dang_dung: f.dang_dung,
    })
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static" size="lg">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{sua ? 'Sửa loại chứng chỉ' : 'Thêm loại chứng chỉ'}</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="row g-3">
            <div className="col-12"><Form.Label htmlFor="l-ten">Tên</Form.Label>
              <Form.Control id="l-ten" maxLength={200} value={f.ten} onChange={set('ten')} autoFocus /></div>
            <div className="col-md-8"><Form.Label htmlFor="l-ngan">Tên ngắn</Form.Label>
              <Form.Control id="l-ngan" maxLength={60} value={f.ten_ngan} onChange={set('ten_ngan')} placeholder="vd Thẻ an toàn nhóm 3" />
              <Form.Text>Dùng trong câu nhắc ở màn hình cổng và danh sách lý do. Bỏ trống: dùng tên đầy đủ.</Form.Text></div>
            <div className="col-md-4"><Form.Label htmlFor="l-han">Thời hạn (tháng)</Form.Label>
              <Form.Control id="l-han" inputMode="numeric" maxLength={3} value={f.thoi_han_thang} onChange={set('thoi_han_thang')} />
              <Form.Text>Bỏ trống: không hết hạn</Form.Text></div>
            <div className="col-12">
              <Form.Label>Bắt buộc với nhóm huấn luyện</Form.Label>
              <div className="d-flex flex-column gap-1">
                {NHOM_HUAN_LUYEN.map(([n, moTa]) => (
                  <Form.Check key={n} id={`l-nhom-${n}`} checked={f.nhom_ap_dung.includes(n)} onChange={() => doiNhom(n)}
                    label={<><b>Nhóm {n}</b>: {moTa}</>} />
                ))}
              </div>
              <Form.Text>Không chọn nhóm nào: loại này chỉ để lưu, không xét khi vào làm.</Form.Text>
            </div>
            <div className="col-12"><Form.Label htmlFor="l-mota">Mô tả, căn cứ</Form.Label>
              <Form.Control id="l-mota" as="textarea" rows={3} maxLength={2000} value={f.mo_ta} onChange={set('mo_ta')} /></div>
            {sua && (
              <div className="col-12">
                <Form.Check type="switch" id="l-dung" label="Đang dùng (bỏ chọn: không xét loại này khi vào làm)" checked={f.dang_dung}
                  onChange={(e) => setF((p) => ({ ...p, dang_dung: e.target.checked }))} />
              </div>
            )}
          </div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
          <Button type="submit" disabled={luu.isPending}>{luu.isPending && <Spinner size="sm" />}{sua ? 'Lưu' : 'Thêm loại'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/** Danh mục chứng chỉ (DA3): loại chứng chỉ, nhóm huấn luyện bắt buộc, thời hạn. Sửa: quyền chung_chi.sua. */
export default function DanhMucChungChiPage() {
  const co = useQuyen()
  const sua = co(Q.CHUNG_CHI_SUA)
  const [modal, setModal] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['loai-chung-chi'], queryFn: layDanhMucChungChi })
  const ds = data?.ds ?? []
  return (
    <div className="page">
      {modal && <LoaiModal initial={modal} onClose={() => setModal(null)} />}
      <PageHead title="Danh mục chứng chỉ" sub="Loại chứng chỉ bắt buộc theo nhóm huấn luyện, dùng khi xét điều kiện vào làm">
        {sua && <Button onClick={() => setModal({})}><Plus size={16} strokeWidth={1.5} />Thêm loại</Button>}
      </PageHead>
      <div className="note neutral mb-3"><Info size={17} strokeWidth={1.5} />{data?.ghi_chu ?? CAN_DOI_CHIEU} Thời hạn và nhóm áp dụng do cán bộ an toàn của công trường quyết định.</div>
      <Card flush>
        <div className="table-wrap">
          <table className="sg-table">
            <thead><tr><th>Loại chứng chỉ</th><th>Nhóm bắt buộc</th><th>Thời hạn</th><th>Trạng thái</th><th className="shrink" /></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={5} rows={2} />
                : !ds.length ? (
                  <EmptyRow colSpan={5} icon={Award} title="Danh mục trống"
                    text="Thêm loại chứng chỉ, ví dụ thẻ an toàn nhóm 3 (24 tháng), huấn luyện nhóm 4 (12 tháng)." />
                ) : ds.map((x) => (
                  <tr key={x.id} className={x.dang_dung ? '' : 'muted-row'}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{x.ten}</div>
                      {x.ten_ngan && <div className="small muted">Tên ngắn: {x.ten_ngan}</div>}
                      {x.mo_ta && <div className="small muted mt-1" style={{ maxWidth: 560 }}>{x.mo_ta}</div>}
                    </td>
                    <td className="nowrap">{x.nhom_ap_dung.length ? x.nhom_ap_dung.map((n) => `Nhóm ${n}`).join(', ') : 'Không bắt buộc'}</td>
                    <td className="nowrap num">{x.thoi_han_thang ? `${x.thoi_han_thang} tháng` : 'Không hết hạn'}</td>
                    <td className="nowrap">{x.dang_dung ? <Pill tone="ok">Đang dùng</Pill> : <Pill tone="neutral">Ngừng dùng</Pill>}</td>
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
