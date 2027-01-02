import { Fragment, useEffect, useRef, useState } from 'react'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import {
  ArrowLeft, CalendarDays, Camera, Check, CircleAlert, CircleCheck, ClipboardList, FileClock, FileSignature, HardHat, HeartPulse,
  History, IdCard, Images, Pencil, PencilLine, Plus, RefreshCw, ScanFace, ShieldCheck, Trash2, TriangleAlert, Upload, UserRoundCheck, UserX, X,
} from 'lucide-react'
import {
  capNhatCongNhan, chupMauMat, diLamLai, ghiNhanDongY, layBangCongCongNhan, layChiTietCongNhan, layDanhSachMauMat, layDanhSachPhep,
  layDanhSachToDoi, layLichSuLuot, layNoiDungDongY, nghiViec, taiLenMauMat, taoLaiMauMat, xoaMauMat, xoaTatCaMauMat, xuLyNhieuPhep,
} from '../api/endpoints.js'
import CheckDetailModal from '../components/common/CheckDetailModal.jsx'
import CheckTable from '../components/common/CheckTable.jsx'
import ConfirmModal from '../components/common/ConfirmModal.jsx'
import DayStatus, { GioLam } from '../components/common/DayStatus.jsx'
import LeaveModal from '../components/common/LeaveModal.jsx'
import ManualAttendanceModal from '../components/common/ManualAttendanceModal.jsx'
import ReasonModal from '../components/common/ReasonModal.jsx'
import SessionList from '../components/common/SessionList.jsx'
import { DieuKienCard } from '../components/hoso/DieuKien.jsx'
import { BaoHoTab, ChungChiTab, HopDongTab, SucKhoeTab } from '../components/hoso/HoSoTabs.jsx'
import ViPhamTab from '../components/vipham/ViPhamTab.jsx'
import {
  Avatar, Card, EmptyRow, EmptyState, LiveStream, Meter, Pager, Pill, RowMenu, Skeleton, SkeletonRows, StatusBadge, Tabs,
} from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { useGateEvents } from '../lib/events.js'
import { gio, gioCa, ngay, soVN, thuNgay } from '../lib/format.js'
import { CONG_NHAN, NGUON_CA, NHOM_HUAN_LUYEN, TRANG_THAI_PHEP } from '../lib/labels.js'
import { toast } from '../lib/toast.js'
import { Q, useQuyen } from '../lib/quyen.js'

// ─── Sửa thông tin (cửa sổ) ───────────────────────────────────────────────────
function EditModal({ worker, teams, onClose }) {
  const qc = useQueryClient()
  const lamMoi = useLamMoiCong()
  const co = useQuyen()
  const { today } = useWebConfig()
  const xemSucKhoe = co(Q.SUC_KHOE)   // cờ khám 6 tháng gợi ý tình trạng sức khoẻ: chỉ quản trị, nhân sự thấy / sửa
  const [form, setForm] = useState({
    code: worker.code, full_name: worker.full_name, phone: worker.phone ?? '', trade: worker.trade ?? '', team_id: worker.team_id ?? '',
    ngay_sinh: worker.ngay_sinh ?? '', nhom_huan_luyen: worker.nhom_huan_luyen ?? 4, kham_6_thang: !!worker.kham_6_thang,
  })
  const [tuNgay, setTuNgay] = useState(worker.ngay_vao_lam > today ? worker.ngay_vao_lam : today)   // ngày đầu ở tổ mới, chỉ dùng khi đổi tổ
  const doiTo = String(form.team_id) !== String(worker.team_id ?? '')
  const [error, setError] = useState('')
  const save = useMutation({
    mutationFn: (body) => capNhatCongNhan(worker.id, body),
    meta: { silent: true },
    onSuccess: () => {
      toast.success('Đã lưu thông tin')
      for (const k of ['dieu-kien', 'chung-chi', 'suc-khoe']) qc.invalidateQueries({ queryKey: [k, worker.id] })
      qc.invalidateQueries({ queryKey: ['cong-nhan'] })
      lamMoi()   // đổi tổ thì ca, bảng công của người này cũng đổi
      onClose()
    },
    onError: (err) => setError(err.message),
  })
  const set = (f) => (e) => setForm((p) => ({ ...p, [f]: e.target.value }))
  const submit = (e) => {
    e.preventDefault()
    if (!form.code.trim() || !form.full_name.trim()) { setError('Cần nhập mã công nhân và họ tên.'); return }
    if (doiTo && !tuNgay) { setError('Chọn ngày chuyển tổ.'); return }
    save.mutate({
      code: form.code.trim(), full_name: form.full_name.trim(), phone: form.phone.trim() || null,
      trade: form.trade.trim() || null, team_id: form.team_id ? Number(form.team_id) : null,
      ngay_sinh: form.ngay_sinh || null, nhom_huan_luyen: Number(form.nhom_huan_luyen),
      ...(xemSucKhoe ? { kham_6_thang: form.kham_6_thang } : {}), ...(doiTo ? { chuyen_to_tu_ngay: tuNgay } : {}),
    })
  }
  const moTaNhom = NHOM_HUAN_LUYEN.find(([n]) => n === Number(form.nhom_huan_luyen))?.[1]
  return (
    <Modal show onHide={onClose} centered size="lg">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>Sửa thông tin công nhân</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="row g-3">
            <div className="col-5"><Form.Label htmlFor="i-code">Mã công nhân</Form.Label>
              <Form.Control id="i-code" maxLength={20} value={form.code} onChange={set('code')} /></div>
            <div className="col-7"><Form.Label htmlFor="i-name">Họ tên</Form.Label>
              <Form.Control id="i-name" maxLength={100} value={form.full_name} onChange={set('full_name')} autoFocus /></div>
            <div className="col-6"><Form.Label htmlFor="i-phone">Điện thoại</Form.Label>
              <Form.Control id="i-phone" maxLength={20} value={form.phone} onChange={set('phone')} /></div>
            <div className="col-6"><Form.Label htmlFor="i-trade">Nghề</Form.Label>
              <Form.Control id="i-trade" maxLength={50} value={form.trade} onChange={set('trade')} /></div>
            <div className="col-12"><Form.Label htmlFor="i-team">Tổ đội</Form.Label>
              <Form.Select id="i-team" value={form.team_id} onChange={set('team_id')}>
                <option value="">Chưa xếp tổ</option>
                {teams.map((t) => <option key={t.id} value={t.id}>{t.name}{t.ten_nha_thau ? ` (${t.ten_nha_thau})` : ''}</option>)}
              </Form.Select></div>
            {doiTo && (
              <div className="col-12"><Form.Label htmlFor="i-tu-ngay">{form.team_id ? 'Ở tổ mới từ ngày' : 'Không còn ở tổ cũ từ ngày'}</Form.Label>
                <Form.Control id="i-tu-ngay" type="date" value={tuNgay} onChange={(e) => setTuNgay(e.target.value)} style={{ maxWidth: 200 }} />
                <Form.Text>Ngày trước đó vẫn tính {worker.team_id ? `ở ${worker.team_name}` : 'là chưa xếp tổ'}, cả trên bảng công và ca làm.</Form.Text></div>
            )}
            <div className="col-5"><Form.Label htmlFor="i-sinh">Ngày sinh</Form.Label>
              <Form.Control id="i-sinh" type="date" value={form.ngay_sinh} onChange={set('ngay_sinh')} /></div>
            <div className="col-7"><Form.Label htmlFor="i-nhom">Nhóm huấn luyện an toàn</Form.Label>
              <Form.Select id="i-nhom" value={form.nhom_huan_luyen} onChange={set('nhom_huan_luyen')}>
                {NHOM_HUAN_LUYEN.map(([n, moTa]) => <option key={n} value={n}>Nhóm {n}: {moTa}</option>)}
              </Form.Select>
              <Form.Text>{moTaNhom ? `Quyết định chứng chỉ bắt buộc (Danh mục chứng chỉ). ` : ''}Theo quy định hiện hành, cần đối chiếu văn bản gốc.</Form.Text></div>
            {xemSucKhoe && (
              <div className="col-12">
                <Form.Check id="i-kham6" checked={form.kham_6_thang} onChange={(e) => setForm((p) => ({ ...p, kham_6_thang: e.target.checked }))}
                  label="Khám 6 tháng một lần (nghề nặng nhọc, độc hại, người khuyết tật, người chưa thành niên, người cao tuổi)" />
              </div>
            )}
          </div>
          {error && <div className="note bad mt-3"><CircleAlert size={18} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={save.isPending}>Huỷ</Button>
          <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner size="sm" />}Lưu thông tin</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

// ─── Thẻ hồ sơ ─────────────────────────────────────────────────────────────────
function ProfileCard({ worker, onEdit, onQuit, onRejoin }) {
  const co = useQuyen()
  const ca = worker.ca_hom_nay
  const active = worker.status === 'dang_lam'
  const rows = [
    ['Mã công nhân', worker.code],
    ['Tổ đội', worker.team_name],
    ...(worker.ten_nha_thau ? [['Nhà thầu', worker.ten_nha_thau]] : []),
    ['Nghề', worker.trade],
    ['Ngày sinh', worker.ngay_sinh ? ngay(worker.ngay_sinh) : ''],
    ['Nhóm huấn luyện', worker.nhom_huan_luyen ? `Nhóm ${worker.nhom_huan_luyen}` : ''],
    ...(worker.kham_6_thang != null ? [['Chu kỳ khám', worker.kham_6_thang ? '6 tháng một lần' : '12 tháng một lần']] : []),
    ['Điện thoại', worker.phone],
    ...(ca ? [['Ca hôm nay', <>{ca.name}, {gioCa(ca)}<div className="small muted">{NGUON_CA[ca.nguon]}</div></>]] : []),
    ['Ngày vào làm', worker.ngay_vao_lam ? ngay(worker.ngay_vao_lam) : ''],
    ...(worker.ngay_nghi_viec ? [['Ngày nghỉ việc', ngay(worker.ngay_nghi_viec)]] : []),
  ]
  return (
    <Card>
      <div className="d-flex flex-column align-items-center text-center pb-3 mb-2" style={{ borderBottom: '1px solid var(--line)' }}>
        <Avatar name={worker.full_name} workerId={worker.id} size={84} />
        <div style={{ fontSize: 18, fontWeight: 700, marginTop: 10 }}>{worker.full_name}</div>
        <div className="muted num mono-meta mb-2">{worker.code}</div>
        <StatusBadge map={CONG_NHAN} value={worker.status} />
      </div>
      <table className="kv"><tbody>
        {rows.map(([k, v]) => <tr key={k}><th>{k}</th><td>{v}</td></tr>)}
      </tbody></table>
      {co(Q.CONG_NHAN_SUA) && (
        <div className="d-flex flex-column gap-2 mt-3">
          <Button variant="secondary" onClick={onEdit}><Pencil size={17} />Sửa thông tin</Button>
          {active
            ? <Button variant="text-danger" className="btn-text-danger" onClick={onQuit}><UserX size={17} />Cho nghỉ việc</Button>
            : <Button variant="secondary" onClick={onRejoin}><UserRoundCheck size={17} />Cho đi làm lại</Button>}
        </div>
      )}
    </Card>
  )
}

// ─── Tab Khuôn mặt: đồng ý + chụp / tải mẫu + lưới ảnh ────────────────────────
function FaceTab({ worker }) {
  const qc = useQueryClient()
  const cfg = useWebConfig()
  const fileRef = useRef(null)
  const [agree, setAgree] = useState(false)
  const [captureMsg, setCaptureMsg] = useState(null)   // { ok, text }
  const [uploadMsg, setUploadMsg] = useState([])
  const [confirm, setConfirm] = useState(null)         // { kind: 'one', id } | { kind: 'all' }
  const [regenMsg, setRegenMsg] = useState(null)       // kết quả "Tạo lại từ ảnh mẫu": { tao, da_co, loi }

  const { data: consentText } = useQuery({ queryKey: ['dong-y-noi-dung'], queryFn: layNoiDungDongY, staleTime: Infinity })
  const { data: mau, isLoading } = useQuery({ queryKey: ['mau-mat', worker.id], queryFn: () => layDanhSachMauMat(worker.id) })

  const samples = mau?.ds ?? []
  const count = mau?.so_mau ?? 0                        // chỉ mẫu của mô hình nhận dạng đang dùng
  const MIN = mau?.toi_thieu ?? cfg.minSamples          // ít hơn số này: cổng chưa nhận diện được
  const MAX = mau?.toi_da ?? cfg.maxSamples
  const DK = mau?.toi_thieu_dang_ky ?? cfg.mauDangKyToiThieu   // số mẫu nên có khi đăng ký
  const oldCount = mau?.so_mau_cu ?? 0                  // mẫu của mô hình cũ: không dùng để nhận diện
  const active = worker.status === 'dang_lam'
  const consented = !!worker.consent_at
  const canEnroll = active && consented
  const full = count >= MAX

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['mau-mat', worker.id] })
    qc.invalidateQueries({ queryKey: ['worker', worker.id] })
    qc.invalidateQueries({ queryKey: ['cong-nhan'] })
  }
  const consent = useMutation({
    mutationFn: () => ghiNhanDongY(worker.id),
    onSuccess: () => { toast.success('Đã ghi nhận đồng ý đăng ký khuôn mặt'); refresh() },
  })
  const capture = useMutation({
    mutationFn: () => chupMauMat(worker.id),
    meta: { silent: true },                         // lỗi hiện ngay dưới khung xem trước (rõ hơn toast)
    onSuccess: (r) => { setCaptureMsg({ ok: true, text: `Đã chụp mẫu, chất lượng ${soVN(r.mau.quality)}. Hiện có ${r.so_mau} mẫu${r.so_mau < DK ? `, cần thêm ${DK - r.so_mau}` : ''}.` }); refresh() },
    onError: (err) => setCaptureMsg({ ok: false, text: err.message }),
  })
  const upload = useMutation({
    mutationFn: (files) => {
      const fd = new FormData()
      files.forEach((f) => fd.append('files', f))
      return taiLenMauMat(worker.id, fd)
    },
    meta: { silent: true },
    onSuccess: (r) => { setUploadMsg(r.ket_qua); refresh() },
    onError: (err) => setUploadMsg([{ ten: 'Tải lên', ok: false, ly_do: err.message }]),
  })
  const remove = useMutation({
    mutationFn: (c) => (c.kind === 'all' ? xoaTatCaMauMat(worker.id) : xoaMauMat(c.id)),
    onSuccess: (r, c) => {
      toast.success(c.kind === 'all' ? `Đã xoá ${r.so_mau_da_xoa ?? ''} mẫu khuôn mặt` : 'Đã xoá mẫu')
      setConfirm(null)
      refresh()
    },
    onError: () => setConfirm(null),
  })
  const regen = useMutation({
    mutationFn: () => taoLaiMauMat(worker.id),
    meta: { silent: true },
    onSuccess: (r) => { setRegenMsg(r); refresh() },
    onError: (err) => setRegenMsg({ tao: 0, da_co: 0, loi: [err.message] }),
  })
  const onFiles = (e) => {
    const files = Array.from(e.target.files)
    e.target.value = ''
    if (files.length) upload.mutate(files)
  }

  return (
    <div className="sg-card__body stack">
      {!active && <div className="note neutral"><CircleAlert size={18} />Công nhân đã nghỉ việc nên không đăng ký khuôn mặt. Cho đi làm lại để đăng ký từ đầu.</div>}

      {/* (1) Đồng ý: bắt buộc trước khi lấy dữ liệu sinh trắc học */}
      <section>
        <div className="d-flex align-items-center gap-2 mb-2">
          <ShieldCheck size={18} className="muted" /><b>Đồng ý đăng ký khuôn mặt</b>
          {consented && <Pill tone="ok" icon={CircleCheck}>Đã đồng ý</Pill>}
        </div>
        <div className="p-3 rounded small" style={{ background: 'var(--surface-soft)', border: '1px solid var(--line)', lineHeight: 1.65, whiteSpace: 'pre-line' }}>
          {consentText?.noi_dung ?? <Skeleton height={40} />}
        </div>
        {consented ? (
          <div className="small muted mt-2">
            Ghi nhận lúc <b className="num" style={{ color: 'var(--text)' }}>{gio(worker.consent_at)} {ngay(worker.consent_at)}</b>
            {worker.consent_by_name && <> bởi <b style={{ color: 'var(--text)' }}>{worker.consent_by_name}</b></>}
          </div>
        ) : active && (
          <div className="d-flex align-items-center gap-3 flex-wrap mt-2">
            <Form.Check id="consent-check" checked={agree} onChange={(e) => setAgree(e.target.checked)}
              label="Công nhân đã đọc và đồng ý với nội dung trên" />
            <Button variant="secondary" size="sm" disabled={!agree || consent.isPending} onClick={() => consent.mutate()}>
              {consent.isPending && <Spinner size="sm" />}Ghi nhận đồng ý
            </Button>
          </div>
        )}
      </section>

      {/* (2) Xem trước camera cổng + chụp / tải ảnh */}
      {canEnroll && (
        <section className="d-flex gap-4 flex-wrap">
          <div style={{ flex: '0 0 auto' }}>
            {!full ? <LiveStream className="portrait" style={{ height: 'min(46vh, 460px)', width: 'calc(min(46vh, 460px) * 0.5625)' }} alt="Hình trực tiếp camera cổng" />
              : <div className="portrait d-flex align-items-center justify-content-center" style={{ height: 260, width: 146, color: '#94A3B8' }}>Đã đủ {MAX} mẫu</div>}
          </div>
          <div style={{ flex: "1 1 240px", minWidth: 240 }}>
            <b>Chụp mẫu từ camera cổng</b>
            <p className="small muted mt-1">Công nhân đứng vào vùng kiểm tra, nhìn thẳng camera. Mỗi lần chụp đổi góc mặt một chút; nên có cả mẫu đội mũ và không đội mũ.</p>
            <div className="d-flex gap-2 flex-wrap">
              <Button disabled={full || capture.isPending} onClick={() => { setCaptureMsg(null); capture.mutate() }}>
                {capture.isPending ? <Spinner size="sm" /> : <Camera size={18} />}{capture.isPending ? 'Đang chụp…' : 'Chụp mẫu'}
              </Button>
              <Button variant="secondary" disabled={full || upload.isPending} onClick={() => fileRef.current?.click()}>
                {upload.isPending ? <Spinner size="sm" /> : <Upload size={18} />}Tải ảnh lên
              </Button>
              <input ref={fileRef} type="file" accept="image/*" multiple hidden onChange={onFiles} />
            </div>
            {captureMsg && (
              <div className={`note ${captureMsg.ok ? 'ok' : 'bad'} mt-3`}>
                {captureMsg.ok ? <CircleCheck size={18} /> : <CircleAlert size={18} />}{captureMsg.text}
              </div>
            )}
            {uploadMsg.length > 0 && (
              <ul className="list-unstyled small mt-3 mb-0 d-flex flex-column gap-1">
                {uploadMsg.map((x, i) => (
                  <li key={i} className={`d-flex gap-2 ${x.ok ? 'text-ok' : 'text-bad'}`}>
                    {x.ok ? <CircleCheck size={16} /> : <CircleAlert size={16} />}<span>{x.ten}{x.ok ? '' : `: ${x.ly_do}`}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="small muted mt-3 mb-0">Ảnh tải lên: mỗi ảnh đúng 1 khuôn mặt, rõ, đủ sáng (tối đa {cfg.maxUploadMb} MB). Hệ thống chỉ lưu vector và ảnh mặt 112×112, không lưu ảnh gốc.</p>
          </div>
        </section>
      )}
      {active && !consented && <div className="note warn"><CircleAlert size={18} />Cần ghi nhận đồng ý của công nhân trước khi chụp hoặc tải ảnh khuôn mặt.</div>}

      {/* (3) Tiến độ + (4) lưới ảnh mẫu */}
      <section>
        <div className="d-flex align-items-center gap-3 mb-2">
          <b>Ảnh mẫu</b>
          <span className="small muted num">
            {count < DK ? `${count}/${DK} mẫu cho mô hình đang dùng, cần thêm ${DK - count}`
              : `${count} mẫu cho mô hình đang dùng, đã đủ ${DK} mẫu`} · tối đa {MAX}
          </span>
          {count > 0 && (
            <Button variant="text-danger" size="sm" className="btn-text-danger ms-auto" onClick={() => setConfirm({ kind: 'all' })}>
              <Trash2 size={16} />Xoá tất cả
            </Button>
          )}
        </div>
        <Meter value={Math.min(count, DK)} max={DK} warn={count < DK} style={{ marginBottom: 16 }} />
        {count < MIN && active && consented && (
          <div className="note warn mb-3"><CircleAlert size={18} />Cổng chưa nhận diện được công nhân này: cần ít nhất {MIN} mẫu.</div>
        )}
        {oldCount > 0 && (
          <div className="note neutral mb-3 d-flex align-items-center gap-2 flex-wrap">
            <CircleAlert size={18} />
            <span style={{ flex: '1 1 260px' }}>
              Có {oldCount} mẫu của mô hình nhận dạng cũ, không dùng để nhận diện. Có thể tạo lại mẫu cho mô hình đang dùng từ
              chính các ảnh mẫu này.
            </span>
            {active && (
              <Button variant="secondary" size="sm" disabled={regen.isPending} onClick={() => { setRegenMsg(null); regen.mutate() }}>
                {regen.isPending ? <Spinner size="sm" /> : <RefreshCw size={16} />}Tạo lại từ ảnh mẫu
              </Button>
            )}
          </div>
        )}
        {regenMsg && (
          <div className={`note ${regenMsg.loi?.length ? 'warn' : 'ok'} mb-3`}>
            {regenMsg.loi?.length ? <CircleAlert size={18} /> : <CircleCheck size={18} />}
            <div>
              Đã tạo {regenMsg.tao} mẫu mới{regenMsg.da_co ? `, ${regenMsg.da_co} mẫu đã có từ trước` : ''}.
              {regenMsg.loi?.length > 0 && <ul className="mb-0 mt-1 ps-3">{regenMsg.loi.map((t) => <li key={t}>{t}</li>)}</ul>}
            </div>
          </div>
        )}
        {isLoading ? <Skeleton width={112} height={112} />
          : samples.length ? (
            <div className="face-grid">
              {samples.map((s) => (
                <figure key={s.id} className={`face${s.mo_hinh_cu ? ' face--old' : ''}`}
                  title={s.mo_hinh_cu ? 'Mẫu của mô hình nhận dạng cũ, không dùng để nhận diện' : undefined}>
                  <img src={s.anh} alt={`Mẫu ${s.id}`} />
                  <button type="button" title="Xoá mẫu này" aria-label="Xoá mẫu này" onClick={() => setConfirm({ kind: 'one', id: s.id })}><X size={14} /></button>
                  <figcaption>
                    {s.mo_hinh_cu ? 'Mô hình cũ' : s.source === 'camera' ? 'Camera' : 'Tải lên'} · {soVN(s.quality)}
                    {(s.diem_that != null || s.do_net != null) && (
                      <span className="face__meta">
                        {[s.diem_that != null && `thật ${soVN(s.diem_that)}`, s.do_net != null && `nét ${soVN(s.do_net, 0)}`]
                          .filter(Boolean).join(' · ')}
                      </span>
                    )}
                  </figcaption>
                </figure>
              ))}
            </div>
          ) : <EmptyState icon={Images} title="Chưa có ảnh mẫu" text={canEnroll ? 'Chụp từ camera cổng hoặc tải ảnh lên để đăng ký.' : undefined} />}
      </section>

      <ConfirmModal
        show={!!confirm}
        title={confirm?.kind === 'all' ? 'Xoá toàn bộ dữ liệu khuôn mặt?' : 'Xoá mẫu khuôn mặt này?'}
        message={confirm?.kind === 'all'
          ? <>Toàn bộ mẫu khuôn mặt (vector và ảnh mẫu) của <b>{worker.full_name}</b> sẽ bị xoá. Công nhân không được nhận diện ở cổng
              cho tới khi đăng ký lại.</>
          : 'Mẫu này sẽ bị xoá khỏi dữ liệu nhận diện.'}
        variant="danger"
        confirmLabel="Xoá"
        loading={remove.isPending}
        onConfirm={() => remove.mutate(confirm)}
        onCancel={() => setConfirm(null)}
      />
    </div>
  )
}

// ─── Tab Lịch sử kiểm tra ──────────────────────────────────────────────────────
function HistoryTab({ workerId, onOpen, onManual }) {
  const cfg = useWebConfig()
  const [page, setPage] = useState(1)
  const query = { cong_nhan_id: workerId, trang: page, so_dong: cfg.pageSize }
  const { data, isLoading } = useQuery({
    queryKey: ['lich-su-luot', query], queryFn: () => layLichSuLuot(query), placeholderData: keepPreviousData,
  })
  return (
    <>
      <div className="table-wrap no-max"><CheckTable ds={data?.ds} loading={isLoading} onOpen={onOpen} onManual={onManual}
        emptyTitle="Chưa có lượt kiểm tra nào" emptyText="Lượt của công nhân này ở cổng sẽ hiện ở đây." /></div>
      {(data?.so_trang ?? 1) > 1 && (
        <div className="sg-card__foot"><span>{data.tong} lượt</span><Pager page={page} pages={data.so_trang} onChange={setPage} /></div>
      )}
    </>
  )
}

// ─── Tab Bảng công 30 ngày: mỗi ngày các phiên vào – ra ──────────────────────────
function SheetTab({ workerId, onOpenDay, onOpenCheck }) {
  const co = useQuyen()
  const { data, isLoading } = useQuery({ queryKey: ['bang-cong-cn', workerId, 30], queryFn: () => layBangCongCongNhan(workerId, 30) })
  return (
    <div className="table-wrap no-max">
      <table className="sg-table">
        <thead><tr><th>Ngày</th><th>Phiên vào – ra</th><th>Giờ làm</th><th>Ra ngoài</th><th className="right">Công</th><th>Trạng thái</th><th className="shrink" /></tr></thead>
        <tbody>
          {isLoading ? <SkeletonRows cols={7} />
            : !data?.ds.length ? <EmptyRow colSpan={7} icon={CalendarDays} title="Chưa có ngày công nào trong 30 ngày gần nhất" />
              : data.ds.map((r) => (
                <tr key={r.ngay}>
                  <td className="nowrap num" style={{ fontWeight: 600 }}>{thuNgay(r.ngay)}</td>
                  <td><SessionList phien={r.phien} compact onOpenCheck={onOpenCheck} /></td>
                  <td className="nowrap num"><GioLam r={r} /></td>
                  <td className="nowrap">{r.so_lan_ra_ngoai > 0 ? `${r.phut_ra_ngoai} phút` : ''}</td>
                  <td className="right num">{soVN(r.cong_quy_doi)}</td>
                  <td><DayStatus r={r} /></td>
                  <td className="shrink">
                    <RowMenu items={[
                      co(Q.CHAM_CONG_SUA) && { label: 'Chấm công thủ công', icon: PencilLine, onClick: () => onOpenDay(r.ngay, 'phien') },
                      { label: 'Nhật ký sửa', icon: FileClock, onClick: () => onOpenDay(r.ngay, 'nhat_ky') },
                    ]} />
                  </td>
                </tr>
              ))}
        </tbody>
      </table>
    </div>
  )
}

// ─── Tab Phép: danh sách phép của công nhân, thêm / huỷ (kèm lý do) ───────────────
/** Gộp phép theo đợt (phép từ ngày đến ngày, máy chủ trả dot), đợt mới nhất trước; trong một đợt xếp từ ngày đầu. Phép một ngày là đợt có 1 phép */
function gomDot(ds) {
  const dot = new Map()
  for (const p of ds) dot.set(p.dot, [p, ...(dot.get(p.dot) ?? [])])
  return [...dot.values()]
}

function LeaveTab({ worker }) {
  const lamMoi = useLamMoiCong()
  const co = useQuyen()
  const [add, setAdd] = useState(false)
  const [moDot, setMoDot] = useState(null)   // đợt đang mở ra từng ngày
  const [hoi, setHoi] = useState(null)       // { viec: 'huy' | 'tu_choi', cac: [phép] }: đang hỏi lý do
  const duyetQ = co(Q.PHEP_DUYET)
  const duocHuy = (p) => (p.trang_thai === 'cho_duyet' ? co(Q.PHEP_DE_NGHI, Q.PHEP_DUYET) : p.trang_thai === 'da_duyet' && duyetQ)
  const lam = async (viec, cac, lyDo) => {
    await xuLyNhieuPhep(viec, cac.map((p) => p.id), lyDo)
    const soNgay = cac.length > 1 ? ` ${cac.length} ngày` : ''
    toast.success({ duyet: `Đã duyệt phép${soNgay}: ${cac[0].mo_ta}`, tu_choi: `Đã từ chối phép${soNgay}`, huy: `Đã huỷ phép${soNgay}` }[viec])
    lamMoi()
  }
  const { data, isLoading } = useQuery({
    queryKey: ['phep', { worker_id: worker.id }], queryFn: () => layDanhSachPhep({ worker_id: worker.id, ca_huy: true }),
  })
  return (
    <>
      <div className="sg-card__body d-flex align-items-center gap-2" style={{ paddingBottom: 0 }}>
        <span className="small muted">
          Phép về sớm, đi muộn, ra ngoài vì công việc, nghỉ cả ngày. {duyetQ ? 'Phép bạn thêm được duyệt luôn.' : 'Phép bạn thêm chờ ban chỉ huy hoặc nhân sự duyệt.'} Chỉ phép đã duyệt tính vào ngày công.
        </span>
        {co(Q.PHEP_DE_NGHI) && (
          <Button size="sm" className="ms-auto" onClick={() => setAdd(true)} disabled={worker.status !== 'dang_lam'}><Plus size={16} />Thêm phép</Button>
        )}
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Ngày</th><th>Phép</th><th>Lý do</th><th>Trạng thái</th><th className="shrink" /></tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={5} rows={3} />
              : !data?.ds.length ? <EmptyRow colSpan={5} icon={ClipboardList} title="Chưa có phép nào" text="Bấm Thêm phép để ghi phép về sớm, đi muộn, công tác hoặc nghỉ." />
                : gomDot(data.ds).map((cac) => {
                  const [p] = cac
                  const nhieu = cac.length > 1
                  const caDot = nhieu ? ' cả đợt' : ''
                  const mo = nhieu && moDot === p.dot
                  return (
                    <Fragment key={p.dot}>
                      <tr className={p.trang_thai === 'huy' || p.trang_thai === 'tu_choi' ? 'muted-row' : ''}>
                        <td className="nowrap num" style={{ fontWeight: 600 }}>
                          {thuNgay(p.ngay)}
                          {nhieu && (
                            <>
                              <div>đến {ngay(cac.at(-1).ngay)}</div>
                              <button type="button" className="nut-chu small" aria-expanded={mo} onClick={() => setMoDot(mo ? null : p.dot)}>
                                {cac.length} ngày, {mo ? 'thu gọn' : 'xem từng ngày'}
                              </button>
                            </>
                          )}
                        </td>
                        <td>{p.mo_ta}</td>
                        <td>
                          <span className="note-cell" title={p.ly_do}>{p.ly_do}</span>
                          {p.trang_thai === 'tu_choi' && p.ly_do_tu_choi && <div className="small text-bad">Lý do từ chối: {p.ly_do_tu_choi}</div>}
                        </td>
                        <td className="nowrap">
                          <StatusBadge map={TRANG_THAI_PHEP} value={p.trang_thai} />
                          <div className="small muted mt-1" style={{ whiteSpace: 'normal', minWidth: 110 }}>
                            {p.trang_thai === 'cho_duyet' ? `Đề nghị: ${p.ten_nguoi_tao ?? ''}`
                              : p.ten_nguoi_duyet ? `${p.trang_thai === 'tu_choi' ? 'Từ chối' : 'Duyệt'}: ${p.ten_nguoi_duyet}` : ''}
                          </div>
                        </td>
                        <td className="shrink">
                          <div className={`d-inline-flex ${nhieu ? 'flex-column gap-1' : 'gap-2'}`}>
                            {p.trang_thai === 'cho_duyet' && duyetQ && (
                              <>
                                <Button size="sm" onClick={() => lam('duyet', cac).catch((err) => toast.error(err.message))}><Check size={15} />Duyệt{caDot}</Button>
                                <Button size="sm" variant="secondary" onClick={() => setHoi({ viec: 'tu_choi', cac })}><X size={15} />Từ chối{caDot}</Button>
                              </>
                            )}
                            {duocHuy(p) && (
                              <Button size="sm" variant="secondary" onClick={() => setHoi({ viec: 'huy', cac })}><Trash2 size={15} />Huỷ{caDot}</Button>
                            )}
                          </div>
                        </td>
                      </tr>
                      {mo && cac.map((x) => (
                        <tr key={x.id}>
                          <td className="nowrap num" style={{ paddingLeft: 30 }}>{thuNgay(x.ngay)}</td>
                          <td colSpan={3}>{x.mo_ta}</td>
                          <td className="shrink">
                            {duocHuy(x) && <Button size="sm" variant="secondary" onClick={() => setHoi({ viec: 'huy', cac: [x] })}><Trash2 size={15} />Huỷ ngày này</Button>}
                          </td>
                        </tr>
                      ))}
                    </Fragment>
                  )
                })}
          </tbody>
        </table>
      </div>
      {add && <LeaveModal worker={{ id: worker.id, ma: worker.code, ten: worker.full_name }} defaults={{ ngay: '' }} onClose={() => setAdd(false)} />}
      {hoi && <HoiLyDoPhep {...hoi} onConfirm={(lyDo) => lam(hoi.viec, hoi.cac, lyDo)} onClose={() => setHoi(null)} />}
    </>
  )
}

/** Hỏi lý do trước khi huỷ hoặc từ chối một phép, hoặc cả đợt phép */
function HoiLyDoPhep({ viec, cac, onConfirm, onClose }) {
  const huy = viec === 'huy'
  const khoang = cac.length > 1 ? `, ${cac.length} ngày từ ${ngay(cac[0].ngay)} đến ${ngay(cac.at(-1).ngay)}` : ` ngày ${ngay(cac[0].ngay)}`
  const message = !huy ? 'Phép bị từ chối không có tác dụng, ngày công giữ nguyên.'
    : cac[0].trang_thai === 'cho_duyet' ? 'Phép chưa được duyệt nên ngày công không đổi.'
      : `${cac.length > 1 ? 'Những ngày' : 'Ngày'} công đó được tính lại như chưa có phép.`
  return (
    <ReasonModal title={`${huy ? 'Huỷ' : 'Từ chối'}${cac.length > 1 ? ' cả đợt' : ''} phép ${cac[0].mo_ta.toLowerCase()}${khoang}?`} variant="danger"
      confirmLabel={huy ? 'Huỷ phép' : 'Từ chối phép'} cancelLabel="Đóng" message={`${message} Thao tác ghi vào nhật ký.`} onConfirm={onConfirm} onClose={onClose} />
  )
}

// ─── trang ─────────────────────────────────────────────────────────────────────
export default function WorkerDetailPage() {
  const { id } = useParams()
  const workerId = Number(id)
  const qc = useQueryClient()
  const lamMoi = useLamMoiCong()
  const co = useQuyen()
  const [params, setParams] = useSearchParams()
  const { capPhatBaoHo } = useWebConfig()
  // tab theo quyền: Khuôn mặt (dữ liệu sinh trắc) chỉ quản trị / nhân sự; lượt, bảng công cần quyền xem chấm công
  // DA3: Hồ sơ an toàn (chứng chỉ), Sức khoẻ (chỉ quản trị, nhân sự), Hợp đồng (người sửa được công nhân), Đồ bảo hộ
  // (mục 5, cờ cap_phat_bao_ho.bat, quyền xem chứng chỉ);
  // DA6: Vi phạm (quyền xem vi phạm; tổ trưởng chỉ mở được công nhân tổ mình)
  // ?tab=ho-so-an-toan | suc-khoe | hop-dong | bao-ho mở thẳng tab (nút "Mở hồ sơ an toàn" ở Việc cần xử lý)
  const tabs = [
    co(Q.MAU_MAT) && { key: 'mat', label: 'Khuôn mặt', icon: ScanFace },
    co(Q.CHUNG_CHI_XEM) && { key: 'ho-so-an-toan', label: 'Hồ sơ an toàn', icon: IdCard },
    co(Q.SUC_KHOE) && { key: 'suc-khoe', label: 'Sức khoẻ', icon: HeartPulse },
    co(Q.CONG_NHAN_SUA) && { key: 'hop-dong', label: 'Hợp đồng', icon: FileSignature },
    capPhatBaoHo && co(Q.CHUNG_CHI_XEM) && { key: 'bao-ho', label: 'Đồ bảo hộ', icon: HardHat },
    co(Q.VI_PHAM_XEM) && { key: 'vi-pham', label: 'Vi phạm', icon: TriangleAlert },
    co(Q.CHAM_CONG_XEM) && { key: 'luot', label: 'Lịch sử kiểm tra', icon: History },
    co(Q.CHAM_CONG_XEM) && { key: 'cong', label: 'Bảng công', icon: CalendarDays },
    co(Q.CHAM_CONG_XEM, Q.PHEP_DUYET) && { key: 'phep', label: 'Phép', icon: ClipboardList },
  ].filter(Boolean)
  const [tab, setTab] = useState(() => (tabs.some((t) => t.key === params.get('tab')) ? params.get('tab') : tabs[0]?.key ?? null))
  const themThamSo = (k, v) => { const p = new URLSearchParams(params); p.set(k, v); setParams(p, { replace: true }) }
  const doiTab = (k) => { setTab(k); themThamSo('tab', k) }   // tab nằm trên địa chỉ: mở một biên bản rồi bấm Quay lại thì vẫn ở tab này
  const [confirm, setConfirm] = useState(null)   // 'nghi' | 'lai'
  const [checkId, setCheckId] = useState(null)
  const [manual, setManual] = useState(null)
  const [dayModal, setDayModal] = useState(null)   // { ngay, tab }
  const editing = params.get('sua') === '1'      // từ danh sách: menu "Sửa thông tin"

  const { data: worker, isLoading, isError } = useQuery({
    queryKey: ['worker', workerId], queryFn: () => layChiTietCongNhan(workerId), enabled: !!workerId,
  })
  const { data: teamData } = useQuery({ queryKey: ['to-doi'], queryFn: layDanhSachToDoi, staleTime: 60_000 })
  const { data: checkCount } = useQuery({
    queryKey: ['lich-su-luot', { cong_nhan_id: workerId, so_dong: 1 }], queryFn: () => layLichSuLuot({ cong_nhan_id: workerId, so_dong: 1 }),
    enabled: co(Q.CHAM_CONG_XEM),
  })
  useGateEvents((ev) => {
    if (ev.loai === 'luot' && ev.cong_nhan?.id === workerId) {
      qc.invalidateQueries({ queryKey: ['lich-su-luot'] })
      qc.invalidateQueries({ queryKey: ['bang-cong-cn', workerId] })
    }
  })
  useEffect(() => { if (worker) document.title = `${worker.full_name} · SafeGate` }, [worker])

  const action = useMutation({
    mutationFn: (kind) => (kind === 'nghi' ? nghiViec(workerId) : diLamLai(workerId)),
    onSuccess: (r, kind) => {
      toast.success(kind === 'nghi' ? `Đã cho nghỉ việc, xoá ${r.so_mau_da_xoa ?? 0} mẫu khuôn mặt`
        : 'Đã nhận lại công nhân. Cần ghi nhận đồng ý và đăng ký khuôn mặt lại.')
      setConfirm(null)
      qc.invalidateQueries({ queryKey: ['worker', workerId] })
      qc.invalidateQueries({ queryKey: ['mau-mat', workerId] })
      qc.invalidateQueries({ queryKey: ['cong-nhan'] })
      lamMoi()
    },
    onError: () => setConfirm(null),
  })
  const closeEdit = () => { const p = new URLSearchParams(params); p.delete('sua'); setParams(p, { replace: true }) }

  if (isError) {
    return (
      <div className="page">
        <Card><EmptyState icon={ScanFace} title="Không tìm thấy công nhân" action={<Link to="/cong-nhan" className="btn btn-secondary"><ArrowLeft size={17} />Về danh sách</Link>} /></Card>
      </div>
    )
  }

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <Link to="/cong-nhan" className="btn btn-text btn-sm mb-2" style={{ marginLeft: -8 }}><ArrowLeft size={16} />Danh sách công nhân</Link>
          <h1>{worker ? worker.full_name : <Skeleton width={240} height={28} />}</h1>
          <p>{worker ? `${worker.code}${worker.team_name ? ` · ${worker.team_name}` : ''}` : ' '}</p>
        </div>
      </div>

      <div className="grid grid-1-2" style={{ alignItems: 'start' }}>
        {isLoading || !worker ? <Card><Skeleton height={320} /></Card>
          : (
            <div className="d-flex flex-column" style={{ gap: 16, minWidth: 0 }}>
              <ProfileCard worker={worker} onEdit={() => themThamSo('sua', '1')}
                onQuit={() => setConfirm('nghi')} onRejoin={() => setConfirm('lai')} />
              {co(Q.DIEU_KIEN_XEM) && <DieuKienCard worker={worker} />}
            </div>
          )}
        <section className="sg-card">
          {tabs.length > 0 && (
            <Tabs active={tab} onChange={doiTab}
              tabs={tabs.map((t) => (t.key === 'luot' ? { ...t, count: checkCount?.tong } : t))} />
          )}
          {!worker ? <div className="sg-card__body"><Skeleton height={300} /></div>
            : !tab ? (
              <EmptyState icon={ShieldCheck} title="Chỉ xem được hồ sơ"
                text="Vai trò của bạn không xem được khuôn mặt, lượt kiểm tra hay bảng công của công nhân." />
            )
            : tab === 'mat' ? <FaceTab worker={worker} />
              : tab === 'ho-so-an-toan' ? <ChungChiTab worker={worker} />
              : tab === 'suc-khoe' ? <SucKhoeTab worker={worker} />
              : tab === 'hop-dong' ? <HopDongTab worker={worker} />
              : tab === 'bao-ho' ? <BaoHoTab worker={worker} />
              : tab === 'vi-pham' ? <ViPhamTab key={workerId} workerId={workerId} />
              : tab === 'luot' ? <HistoryTab workerId={workerId} onOpen={setCheckId} onManual={co(Q.CHAM_CONG_SUA) ? setManual : undefined} />
                : tab === 'phep' ? <LeaveTab worker={worker} />
                  : <SheetTab workerId={workerId} onOpenCheck={setCheckId} onOpenDay={(d, t2) => setDayModal({ ngay: d, tab: t2 })} />}
        </section>
      </div>

      {worker && editing && <EditModal worker={worker} teams={teamData?.ds ?? []} onClose={closeEdit} />}
      <CheckDetailModal id={checkId} onHide={() => setCheckId(null)} />
      {manual && (
        <ManualAttendanceModal worker={manual.cong_nhan} ngay={manual.thoi_diem.slice(0, 10)}
          gioVao={manual.huong !== 'ra' ? gio(manual.thoi_diem) : ''} gioRa={manual.huong === 'ra' ? gio(manual.thoi_diem) : ''}
          note={`từ lượt lúc ${gio(manual.thoi_diem, true)}`} onClose={() => setManual(null)} />
      )}
      {worker && dayModal && (
        <ManualAttendanceModal worker={{ id: worker.id, ma: worker.code, ten: worker.full_name }} ngay={dayModal.ngay}
          tab={dayModal.tab} onClose={() => setDayModal(null)} />
      )}
      {worker && (
        <ConfirmModal
          show={!!confirm}
          title={confirm === 'nghi' ? `Cho ${worker.full_name} nghỉ việc?` : `Nhận lại ${worker.full_name}?`}
          message={confirm === 'nghi'
            ? <>Hệ thống sẽ <b>xoá toàn bộ dữ liệu khuôn mặt</b> (vector và ảnh mẫu) của người này và không nhận diện ở cổng nữa.
                Nếu người này <b>đang có phiên mở</b> (đang ở công trường), phiên đó <b>được đóng tại thời điểm này</b> và ghi vào nhật ký.
                Ngày nghỉ việc là hôm nay; lịch sử kiểm tra và bảng công vẫn được giữ.</>
            : 'Công nhân sẽ trở lại trạng thái đang làm. Cần ghi nhận đồng ý và đăng ký khuôn mặt lại từ đầu.'}
          variant={confirm === 'nghi' ? 'danger' : 'primary'}
          confirmLabel={confirm === 'nghi' ? 'Cho nghỉ việc' : 'Cho đi làm lại'}
          loading={action.isPending}
          onConfirm={() => action.mutate(confirm)}
          onCancel={() => setConfirm(null)}
        />
      )}
    </div>
  )
}
