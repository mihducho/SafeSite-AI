import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import { Building2, ChevronRight, CircleAlert, Clock, Pencil, Plus, UserRound, UsersRound } from 'lucide-react'
import { capNhatToDoi, datCaCuaTo, layDanhSachCa, layDanhSachNhaThau, layDanhSachToDoi, taoMoiToDoi } from '../api/endpoints.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { Avatar, Card, EmptyState, PageHead, Skeleton } from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { gioCa } from '../lib/format.js'
import { toast } from '../lib/toast.js'

// ─── Cửa sổ thêm / sửa tổ đội ──────────────────────────────────────────────────
function ToDoiModal({ initial, onClose }) {
  const qc = useQueryClient()
  const isEdit = !!initial?.id
  const [name, setName] = useState(initial?.name ?? '')
  const [nhaThauId, setNhaThauId] = useState(initial?.nha_thau_id ?? '')
  const { data: ntData } = useQuery({ queryKey: ['nha-thau'], queryFn: layDanhSachNhaThau, staleTime: 60_000 })
  // nhà thầu đang hoạt động + nhà thầu đang gắn (kể cả đã ngừng) để không mất lựa chọn cũ
  const nhaThau = (ntData?.ds ?? []).filter((x) => x.dang_hoat_dong || x.id === initial?.nha_thau_id)
  const [leader, setLeader] = useState(initial?.leader_name ?? '')
  const [error, setError] = useState('')

  const mutation = useMutation({
    mutationFn: (body) => (isEdit ? capNhatToDoi(initial.id, body) : taoMoiToDoi(body)),
    meta: { silent: true },
    onSuccess: () => {
      toast.success(isEdit ? 'Đã lưu tổ đội' : 'Đã thêm tổ đội')
      for (const k of ['to-doi', 'nha-thau', 'cong-nhan']) qc.invalidateQueries({ queryKey: [k] })
      onClose()
    },
    onError: (err) => setError(err.message),
  })
  const submit = (e) => {
    e.preventDefault()
    if (!name.trim()) { setError('Cần nhập tên tổ.'); return }
    // chỉ gửi nhà thầu khi thêm mới hoặc có đổi: tổ cũ chỉ có chữ nhà thầu (chưa gắn) giữ nguyên khi sửa tên
    const doiNhaThau = !isEdit || String(nhaThauId) !== String(initial?.nha_thau_id ?? '')
    mutation.mutate({
      name: name.trim(), leader_name: leader.trim() || null,
      ...(doiNhaThau ? { nha_thau_id: nhaThauId ? Number(nhaThauId) : null } : {}),
    })
  }

  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{isEdit ? 'Sửa tổ đội' : 'Thêm tổ đội'}</Modal.Title></Modal.Header>
        <Modal.Body>
          <Form.Group className="mb-3">
            <Form.Label htmlFor="t-name">Tên tổ</Form.Label>
            <Form.Control id="t-name" maxLength={100} value={name} onChange={(e) => setName(e.target.value)} placeholder="vd Tổ xây dựng A" autoFocus />
          </Form.Group>
          <Form.Group className="mb-3">
            <Form.Label htmlFor="t-contractor">Nhà thầu</Form.Label>
            <Form.Select id="t-contractor" value={nhaThauId} onChange={(e) => setNhaThauId(e.target.value)}>
              <option value="">Chưa gắn nhà thầu</option>
              {nhaThau.map((x) => <option key={x.id} value={x.id}>{x.ten}{x.dang_hoat_dong ? '' : ' (ngừng hoạt động)'}</option>)}
            </Form.Select>
            {initial?.contractor && !initial?.nha_thau_id && (
              <Form.Text>Đang ghi chữ: {initial.contractor}. Chọn nhà thầu trong danh sách để gắn (thêm ở trang Nhà thầu).</Form.Text>
            )}
            {!nhaThau.length && <Form.Text>Chưa có nhà thầu: thêm ở trang Nhà thầu.</Form.Text>}
          </Form.Group>
          <Form.Group>
            <Form.Label htmlFor="t-leader">Tổ trưởng</Form.Label>
            <Form.Control id="t-leader" maxLength={100} value={leader} onChange={(e) => setLeader(e.target.value)} />
          </Form.Group>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={mutation.isPending}>Huỷ</Button>
          <Button type="submit" disabled={mutation.isPending}>{mutation.isPending && <Spinner size="sm" />}{isEdit ? 'Lưu' : 'Thêm tổ đội'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/** Ca làm của một tổ: đặt ca riêng, hoặc cho tổ theo lại ca chung */
function CaCuaToModal({ team, onClose }) {
  const lamMoi = useLamMoiCong()
  const { data } = useQuery({ queryKey: ['ca'], queryFn: layDanhSachCa })
  const [caId, setCaId] = useState(team.ca_mac_dinh_id ?? '')
  const [error, setError] = useState('')
  const dangDung = (data?.ds ?? []).filter((c) => c.dang_dung)
  const chung = dangDung.find((c) => c.la_ca_he_thong)
  const luu = useMutation({
    mutationFn: () => datCaCuaTo(team.id, caId ? Number(caId) : null),
    meta: { silent: true },
    onSuccess: (r) => { toast.success(`${r.name} làm theo ${r.ten_ca_mac_dinh ?? 'ca chung'}`); lamMoi(); onClose() },
    onError: (err) => setError(err.message),
  })
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={(e) => { e.preventDefault(); luu.mutate() }} noValidate>
        <Modal.Header closeButton><Modal.Title>Ca làm của {team.name}</Modal.Title></Modal.Header>
        <Modal.Body>
          <Form.Label htmlFor="t-ca">Ca làm</Form.Label>
          <Form.Select id="t-ca" value={caId} onChange={(e) => setCaId(e.target.value)} disabled={!data} autoFocus>
            <option value="">Theo ca chung{chung ? ` (${chung.name}, ${gioCa(chung)})` : ''}</option>
            {dangDung.map((c) => <option key={c.id} value={c.id}>{c.name}, {gioCa(c)}</option>)}
          </Form.Select>
          <div className="note info mt-3"><CircleAlert size={17} strokeWidth={1.5} />
            <div>Ngày cũ không có giờ công của tổ (vắng, nghỉ tuần, nghỉ phép) cũng hiện theo ca mới. Chỉ đổi vài ngày thì dùng trang{' '}
              <Link to={`/phan-ca?to_doi=${team.id}`} className="bb-link">Phân ca</Link>.</div>
          </div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
          <Button type="submit" disabled={!data || luu.isPending}>{luu.isPending && <Spinner size="sm" />}Lưu</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

function TeamCard({ team, onEdit, onCa }) {
  return (
    <section className="sg-card d-flex flex-column">
      <div className="d-flex align-items-start gap-3 p-3 pb-2">
        <Avatar name={team.name} size={38} face={false} />
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ fontSize: 14.5, fontWeight: 600 }}>{team.name}</div>
          <div className="team-kv mt-2">
            <span><Building2 size={14} strokeWidth={1.5} />Nhà thầu</span><b>{team.ten_nha_thau ?? team.contractor}</b>
            <span><UserRound size={14} strokeWidth={1.5} />Tổ trưởng</span><b>{team.leader_name}</b>
            <span><Clock size={14} strokeWidth={1.5} />Ca làm</span>
            <b>{team.ca_mac_dinh_id ? `${team.ten_ca_mac_dinh}, ${team.gio_ca_mac_dinh}` : 'theo ca chung'}
              {onCa && <button type="button" className="nut-chu ms-2" onClick={() => onCa(team)} aria-label={`Đổi ca của ${team.name}`}>Đổi</button>}</b>
          </div>
        </div>
        {onEdit && <Button variant="text" className="btn-text btn-icon" onClick={() => onEdit(team)} aria-label={`Sửa ${team.name}`} title="Sửa"><Pencil size={16} strokeWidth={1.5} /></Button>}
      </div>
      <Link to={`/cong-nhan?to_doi=${team.id}`} className="team-foot">
        <span><b className="num">{team.so_cong_nhan ?? 0}</b> công nhân đang làm</span><ChevronRight size={16} strokeWidth={1.5} />
      </Link>
    </section>
  )
}

export default function TeamPage() {
  const [modalData, setModalData] = useState(null)   // null = đóng, {} = thêm, {id,...} = sửa
  const [doiCa, setDoiCa] = useState(null)           // tổ đang đổi ca
  const co = useQuyen()
  const sua = co(Q.CONG_NHAN_SUA)
  const { data, isLoading } = useQuery({ queryKey: ['to-doi'], queryFn: layDanhSachToDoi })
  const ds = data?.ds ?? []

  return (
    <div className="page">
      {modalData !== null && <ToDoiModal initial={modalData} onClose={() => setModalData(null)} />}
      {doiCa && <CaCuaToModal team={doiCa} onClose={() => setDoiCa(null)} />}
      <PageHead title="Tổ đội" sub={data ? `${ds.length} tổ · ${ds.reduce((s, t) => s + (t.so_cong_nhan ?? 0), 0)} công nhân đang làm` : ' '}>
        {sua && <Button onClick={() => setModalData({})}><Plus size={16} strokeWidth={1.5} />Thêm tổ đội</Button>}
      </PageHead>
      {isLoading ? <div className="grid team-grid">{[1, 2, 3].map((k) => <Card key={k}><Skeleton height={90} /></Card>)}</div>
        : !ds.length ? (
          <Card><EmptyState icon={UsersRound} title="Chưa có tổ đội nào" text="Tạo tổ đội để xếp công nhân và lọc bảng công theo tổ."
            action={sua && <Button onClick={() => setModalData({})}><Plus size={16} strokeWidth={1.5} />Thêm tổ đội đầu tiên</Button>} /></Card>
        ) : <div className="grid team-grid">{ds.map((t) => <TeamCard key={t.id} team={t} onEdit={sua ? setModalData : undefined} onCa={sua ? setDoiCa : undefined} />)}</div>}
    </div>
  )
}
