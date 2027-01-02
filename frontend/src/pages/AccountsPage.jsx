import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { useSelector } from 'react-redux'
import { CircleAlert, Copy, KeyRound, Lock, LockOpen, Pencil, UserCog, UserPlus } from 'lucide-react'
import {
  datLaiMatKhau, khoaTaiKhoan, layDanhSachTaiKhoan, layDanhSachToDoi, moKhoaTaiKhoan, suaTaiKhoan, taoTaiKhoan,
} from '../api/endpoints.js'
import ConfirmModal from '../components/common/ConfirmModal.jsx'
import { Avatar, Card, EmptyRow, PageHead, Pill, RowMenu, SkeletonRows } from '../components/common/ui.jsx'
import { ngayGio } from '../lib/format.js'
import { VAI_TRO } from '../lib/labels.js'
import { toast } from '../lib/toast.js'
import { selectUser } from '../store/authSlice.js'

const EMPTY = { username: '', full_name: '', vai_tro: 'nhan_su', team_id: '', zalo_chat_id: '' }

/** Thêm / sửa tài khoản. initial = null: thêm; { id, ... }: sửa (không đổi tên đăng nhập). */
function TaiKhoanModal({ initial, teams, onClose, onCreated }) {
  const qc = useQueryClient()
  const isEdit = !!initial?.id
  const [form, setForm] = useState(() => (isEdit ? {
    username: initial.username, full_name: initial.full_name ?? '', vai_tro: initial.vai_tro,
    team_id: initial.team_id ? String(initial.team_id) : '', zalo_chat_id: initial.zalo_chat_id ?? '',
  } : EMPTY))
  const [error, setError] = useState('')
  const set = (k) => (e) => { setForm((f) => ({ ...f, [k]: e.target.value })); setError('') }
  const laToTruong = form.vai_tro === 'to_truong'

  const save = useMutation({
    mutationFn: (body) => (isEdit ? suaTaiKhoan(initial.id, body) : taoTaiKhoan(body)),
    meta: { silent: true },
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ['tai-khoan'] })
      qc.invalidateQueries({ queryKey: ['nhat-ky-he-thong'] })
      if (isEdit) {
        toast.success('Đã lưu tài khoản')
        onClose()
      } else {
        onCreated(r)   // hiện mật khẩu tạm một lần
      }
    },
    onError: (err) => setError(err.message),
  })

  const submit = (e) => {
    e.preventDefault()
    if (!isEdit && !form.username.trim()) { setError('Nhập tên đăng nhập.'); return }
    if (!form.full_name.trim()) { setError('Nhập họ tên.'); return }
    if (laToTruong && !form.team_id) { setError('Tài khoản tổ trưởng phải gắn với một tổ.'); return }
    const body = {
      full_name: form.full_name.trim(), vai_tro: form.vai_tro, team_id: laToTruong ? Number(form.team_id) : null,
      zalo_chat_id: form.zalo_chat_id.trim() || null,
    }
    if (!isEdit) body.username = form.username.trim()
    save.mutate(body)
  }

  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{isEdit ? `Sửa tài khoản ${initial.username}` : 'Thêm tài khoản'}</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="row g-3">
            {!isEdit && (
              <Form.Group className="col-sm-6">
                <Form.Label htmlFor="tk-username">Tên đăng nhập</Form.Label>
                <Form.Control id="tk-username" value={form.username} onChange={set('username')} maxLength={50} autoComplete="off"
                  placeholder="vd totruong.copha" autoFocus />
                <Form.Text>Chữ không dấu, số và . _ -</Form.Text>
              </Form.Group>
            )}
            <Form.Group className={isEdit ? 'col-12' : 'col-sm-6'}>
              <Form.Label htmlFor="tk-name">Họ tên</Form.Label>
              <Form.Control id="tk-name" value={form.full_name} onChange={set('full_name')} maxLength={100} autoFocus={isEdit} />
            </Form.Group>
            <Form.Group className="col-sm-6">
              <Form.Label htmlFor="tk-role">Vai trò</Form.Label>
              <Form.Select id="tk-role" value={form.vai_tro} onChange={set('vai_tro')}>
                {Object.entries(VAI_TRO).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
              </Form.Select>
            </Form.Group>
            <Form.Group className="col-sm-6">
              <Form.Label htmlFor="tk-team">Tổ {laToTruong ? '(bắt buộc)' : ''}</Form.Label>
              <Form.Select id="tk-team" value={laToTruong ? form.team_id : ''} onChange={set('team_id')} disabled={!laToTruong}>
                <option value="">{laToTruong ? 'Chọn tổ' : 'Chỉ dùng cho tổ trưởng'}</option>
                {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
              </Form.Select>
            </Form.Group>
            <Form.Group className="col-12">
              <Form.Label htmlFor="tk-zalo">Zalo chat id (không bắt buộc)</Form.Label>
              <Form.Control id="tk-zalo" value={form.zalo_chat_id} onChange={set('zalo_chat_id')} maxLength={50} autoComplete="off" />
              <Form.Text>Để nhận tin biên bản: tổ trưởng nhận từ lần 2, ban chỉ huy nhận từ lần 3. Không phải số điện thoại, lấy bằng scripts\thu_zalo.py.</Form.Text>
            </Form.Group>
          </div>
          {!isEdit && (
            <div className="note info mt-3"><CircleAlert size={18} />Hệ thống tạo mật khẩu tạm và chỉ hiện một lần. Người dùng phải đổi mật khẩu ở lần đăng nhập đầu.</div>
          )}
          {error && <div className="note bad mt-3"><CircleAlert size={18} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={save.isPending}>Huỷ</Button>
          <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner size="sm" />}{isEdit ? 'Lưu' : 'Tạo tài khoản'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/** Hiện mật khẩu tạm MỘT lần (không lưu ở đâu trên giao diện), có nút sao chép. */
function MatKhauTamModal({ data, onClose }) {
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(data.mat_khau_tam)
      toast.success('Đã sao chép mật khẩu tạm')
    } catch {
      toast.error('Không sao chép được, hãy chọn và chép bằng tay')
    }
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Modal.Header closeButton><Modal.Title><KeyRound size={17} strokeWidth={1.5} className="me-2" />Mật khẩu tạm</Modal.Title></Modal.Header>
      <Modal.Body>
        <p className="mb-2">Tài khoản <b>{data.tai_khoan.username}</b> ({data.tai_khoan.full_name}):</p>
        <div className="temp-pass">
          <code className="num" aria-label="Mật khẩu tạm">{data.mat_khau_tam}</code>
          <Button size="sm" variant="secondary" onClick={copy}><Copy size={15} />Sao chép</Button>
        </div>
        <div className="note warn mt-3">
          <CircleAlert size={18} />
          Mật khẩu này chỉ hiện một lần. Gửi trực tiếp cho người dùng; họ phải đổi mật khẩu ngay khi đăng nhập.
        </div>
      </Modal.Body>
      <Modal.Footer><Button onClick={onClose}>Đã ghi lại</Button></Modal.Footer>
    </Modal>
  )
}

/** Trang Tài khoản (chỉ quản trị): danh sách, thêm, sửa, khoá / mở khoá, đặt lại mật khẩu. */
export default function AccountsPage() {
  const qc = useQueryClient()
  const me = useSelector(selectUser)
  const [modal, setModal] = useState(undefined)    // undefined = đóng, null = thêm, {..} = sửa
  const [matKhau, setMatKhau] = useState(null)     // { tai_khoan, mat_khau_tam }
  const [confirm, setConfirm] = useState(null)     // { kind: khoa | mo_khoa | dat_lai, u }
  const { data, isLoading } = useQuery({ queryKey: ['tai-khoan'], queryFn: layDanhSachTaiKhoan })
  const { data: teamData } = useQuery({ queryKey: ['to-doi'], queryFn: layDanhSachToDoi, staleTime: 60_000 })
  const ds = data?.ds ?? []

  const action = useMutation({
    mutationFn: ({ kind, u }) => (kind === 'khoa' ? khoaTaiKhoan(u.id) : kind === 'mo_khoa' ? moKhoaTaiKhoan(u.id) : datLaiMatKhau(u.id)),
    onSuccess: (r, { kind, u }) => {
      qc.invalidateQueries({ queryKey: ['tai-khoan'] })
      qc.invalidateQueries({ queryKey: ['nhat-ky-he-thong'] })
      setConfirm(null)
      if (kind === 'dat_lai') setMatKhau(r)
      else toast.success(kind === 'khoa' ? `Đã khoá ${u.username}` : `Đã mở khoá ${u.username}`)
    },
    onError: () => setConfirm(null),
  })

  const hoatDong = ds.filter((u) => u.hoat_dong).length
  const LOI_XAC_NHAN = {
    khoa: (u) => [`Khoá tài khoản ${u.username}?`, 'Người này bị đăng xuất ngay ở thao tác kế tiếp và không đăng nhập được cho tới khi mở khoá.', 'danger', 'Khoá tài khoản'],
    mo_khoa: (u) => [`Mở khoá tài khoản ${u.username}?`, 'Người này đăng nhập lại được bằng mật khẩu hiện có.', 'primary', 'Mở khoá'],
    dat_lai: (u) => [`Đặt lại mật khẩu của ${u.username}?`, 'Mật khẩu hiện tại hết tác dụng. Hệ thống tạo mật khẩu tạm (hiện một lần); người dùng phải đổi khi đăng nhập.', 'primary', 'Đặt lại mật khẩu'],
  }
  const xn = confirm ? LOI_XAC_NHAN[confirm.kind](confirm.u) : null

  return (
    <div className="page">
      <PageHead title="Tài khoản" sub={data ? `${ds.length} tài khoản · ${hoatDong} đang hoạt động` : ' '}>
        <Button onClick={() => setModal(null)}><UserPlus size={18} />Thêm tài khoản</Button>
      </PageHead>
      <Card flush>
        <div className="table-wrap">
          <table className="sg-table">
            <thead>
              <tr><th>Người dùng</th><th>Vai trò</th><th>Tổ</th><th>Trạng thái</th><th>Đổi mật khẩu lần cuối</th><th className="shrink" /></tr>
            </thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={6} rows={4} />
                : !ds.length ? <EmptyRow colSpan={6} icon={UserCog} title="Chưa có tài khoản nào" />
                  : ds.map((u) => (
                    <tr key={u.id} className={u.hoat_dong ? '' : 'muted-row'}>
                      <td>
                        <span className="person">
                          <Avatar name={u.full_name || u.username} face={false} />
                          <span className="person__text">
                            <span className="person__name">{u.full_name || u.username}{u.id === me?.id && <span className="muted"> (bạn)</span>}</span>
                            <span className="person__sub num">{u.username}</span>
                          </span>
                        </span>
                      </td>
                      <td className="nowrap">{u.ten_vai_tro}</td>
                      <td className="nowrap">{u.ten_to ?? ''}</td>
                      <td className="nowrap">
                        {u.hoat_dong ? <Pill tone="ok">Đang hoạt động</Pill> : <Pill tone="bad">Đã khoá</Pill>}
                        {u.hoat_dong && u.phai_doi_mat_khau && <div className="small text-warn mt-1">Chưa đổi mật khẩu tạm</div>}
                      </td>
                      <td className="nowrap num">{u.doi_mat_khau_luc ? ngayGio(u.doi_mat_khau_luc) : <span className="muted">Chưa đổi</span>}</td>
                      <td className="shrink">
                        <RowMenu items={[
                          { label: 'Sửa thông tin', icon: Pencil, onClick: () => setModal(u) },
                          { label: 'Đặt lại mật khẩu', icon: KeyRound, onClick: () => setConfirm({ kind: 'dat_lai', u }) },
                          u.id !== me?.id && (u.hoat_dong
                            ? { label: 'Khoá tài khoản', icon: Lock, danger: true, onClick: () => setConfirm({ kind: 'khoa', u }) }
                            : { label: 'Mở khoá', icon: LockOpen, onClick: () => setConfirm({ kind: 'mo_khoa', u }) }),
                        ]} />
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
        <div className="sg-card__foot">
          <span>Quyền của từng vai trò theo bảng phân quyền của hệ thống. Tổ trưởng chỉ thấy công nhân của tổ mình. Không khoá hay hạ vai trò được tài khoản quản trị cuối cùng.</span>
        </div>
      </Card>

      {modal !== undefined && (
        <TaiKhoanModal initial={modal} teams={teamData?.ds ?? []} onClose={() => setModal(undefined)}
          onCreated={(r) => { setModal(undefined); setMatKhau(r) }} />
      )}
      {matKhau && <MatKhauTamModal data={matKhau} onClose={() => setMatKhau(null)} />}
      {confirm && (
        <ConfirmModal show title={xn[0]} message={xn[1]} variant={xn[2]} confirmLabel={xn[3]} loading={action.isPending}
          onConfirm={() => action.mutate(confirm)} onCancel={() => setConfirm(null)} />
      )}
    </div>
  )
}
