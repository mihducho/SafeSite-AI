import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Ban, CircleAlert, FileSignature, FileText, HardHat, HeartPulse, IdCard, Paperclip, Pencil, Plus } from 'lucide-react'
import {
  layBaoHo, layChungChi, layDanhMucChungChi, layHopDong, laySucKhoe, suaBaoHo, suaChungChi, suaHopDong, suaKham,
  taiTepScan, themBaoHo, themChungChi, themHopDong, themKham, thuHoiChungChi,
} from '../../api/endpoints.js'
import { useWebConfig } from '../../hooks/useWebConfig.js'
import { ngay } from '../../lib/format.js'
import { KET_LUAN_KHAM, LOAI_HOP_DONG, MON_BAO_HO, NHOM_HUAN_LUYEN } from '../../lib/labels.js'
import { Q, useQuyen } from '../../lib/quyen.js'
import { toast } from '../../lib/toast.js'
import ReasonModal from '../common/ReasonModal.jsx'
import { EmptyRow, Pill, RowMenu, SkeletonRows, StatusBadge } from '../common/ui.jsx'

/**
 * Các tab hồ sơ của trang chi tiết công nhân (DA3): Hồ sơ an toàn (chứng chỉ), Sức khoẻ (chỉ quản trị, nhân sự: dữ liệu
 * nhạy cảm), Hợp đồng, Đồ bảo hộ (mục 5). Kiểm tra dữ liệu (ngày, chồng hợp đồng, loại tệp) do backend làm, lỗi hiện
 * trong hộp nhập.
 */

/** Sau khi sửa hồ sơ: tải lại hồ sơ, điều kiện, danh sách công nhân, Việc cần xử lý, tổng quan */
function useLamMoiHoSo(workerId) {
  const qc = useQueryClient()
  return () => {
    for (const k of ['chung-chi', 'suc-khoe', 'hop-dong', 'bao-ho', 'dieu-kien']) qc.invalidateQueries({ queryKey: [k, workerId] })
    for (const k of ['cong-nhan', 'viec-can-xu-ly', 'tong-quan']) qc.invalidateQueries({ queryKey: [k] })
  }
}

const trong = (v) => (v?.trim() ? v.trim() : null)

/** Hộp nhập dùng chung cho 3 loại hồ sơ */
function HopNhap({ title, onClose, onSubmit, pending, error, submitLabel, children }) {
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={(e) => { e.preventDefault(); onSubmit() }} noValidate>
        <Modal.Header closeButton><Modal.Title>{title}</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="row g-3">{children}</div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={pending}>Huỷ</Button>
          <Button type="submit" disabled={pending}>{pending && <Spinner size="sm" />}{submitLabel}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

function useLuu(fn, onDone, okText) {
  const [error, setError] = useState('')
  const m = useMutation({
    mutationFn: fn,
    meta: { silent: true },
    onSuccess: () => { toast.success(okText); onDone() },
    onError: (err) => setError(err.message),
  })
  return { ...m, error, setError }
}

/** Tệp scan: "Xem tệp" (mở tab mới, qua API có kiểm tra quyền) + "Tải tệp" (JPG, PNG, PDF) */
function TepScan({ url, loai, id, canEdit, onDone }) {
  const ref = useRef(null)
  const { maxUploadMb } = useWebConfig()
  const [busy, setBusy] = useState(false)
  const chon = async (e) => {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    const fd = new FormData()
    fd.append('file', f)
    setBusy(true)
    try {
      await taiTepScan(loai, id, fd)
      toast.success('Đã lưu tệp scan')
      onDone()
    } catch (err) {
      toast.error(err.message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="d-inline-flex align-items-center gap-2">
      {url ? <a href={url} target="_blank" rel="noopener noreferrer" className="d-inline-flex align-items-center gap-1">
        <FileText size={15} strokeWidth={1.5} />Xem tệp</a> : <span className="muted small">Chưa có</span>}
      {canEdit && (
        <>
          <Button size="sm" variant="text" className="btn-text" disabled={busy} onClick={() => ref.current?.click()}
            title={`Tải tệp scan JPG, PNG hoặc PDF, tối đa ${maxUploadMb} MB`}>
            {busy ? <Spinner size="sm" /> : <Paperclip size={15} strokeWidth={1.5} />}{url ? 'Thay tệp' : 'Tải tệp'}
          </Button>
          <input ref={ref} type="file" accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf" hidden onChange={chon} />
        </>
      )}
    </div>
  )
}

const ngayHan = (iso) => (iso ? ngay(iso) : 'Không thời hạn')

// ─── Hồ sơ an toàn: chứng chỉ ─────────────────────────────────────────────────
function trangThaiChungChi(c, baoTruoc) {
  if (c.trang_thai === 'thu_hoi') return ['Đã thu hồi', 'neutral']
  if (!c.con_hieu_luc) return c.con_ngay != null && c.con_ngay < 0 ? ['Hết hạn', 'bad'] : ['Chưa có hiệu lực', 'neutral']
  if (c.con_ngay != null && c.con_ngay <= baoTruoc) return [c.con_ngay === 0 ? 'Hết hạn hôm nay' : `Còn ${c.con_ngay} ngày`, 'warn']
  return ['Còn hiệu lực', 'ok']
}

function ChungChiModal({ worker, initial, loaiDs, onClose }) {
  const lamMoi = useLamMoiHoSo(worker.id)
  const sua = !!initial?.id
  const [f, setF] = useState({
    loai_id: initial?.loai_id ?? loaiDs.find((l) => l.nhom_ap_dung.includes(worker.nhom_huan_luyen))?.id ?? loaiDs[0]?.id ?? '',
    so_hieu: initial?.so_hieu ?? '', noi_cap: initial?.noi_cap ?? '', ngay_cap: initial?.ngay_cap ?? '',
    ngay_het_han: initial?.ngay_het_han ?? '', ghi_chu: initial?.ghi_chu ?? '',
  })
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const loai = loaiDs.find((l) => l.id === Number(f.loai_id))
  const luu = useLuu((body) => (sua ? suaChungChi(initial.id, body) : themChungChi(worker.id, body)), () => { lamMoi(); onClose() },
    sua ? 'Đã lưu chứng chỉ' : 'Đã thêm chứng chỉ')
  const submit = () => {
    if (!f.loai_id || !f.ngay_cap) { luu.setError('Cần chọn loại chứng chỉ và nhập ngày cấp.'); return }
    luu.mutate({
      loai_id: Number(f.loai_id), so_hieu: trong(f.so_hieu), noi_cap: trong(f.noi_cap), ngay_cap: f.ngay_cap,
      ngay_het_han: f.ngay_het_han || null, ghi_chu: trong(f.ghi_chu),
    })
  }
  return (
    <HopNhap title={sua ? 'Sửa chứng chỉ' : 'Thêm chứng chỉ'} onClose={onClose} onSubmit={submit} pending={luu.isPending}
      error={luu.error} submitLabel={sua ? 'Lưu' : 'Thêm chứng chỉ'}>
      <div className="col-12"><Form.Label htmlFor="cc-loai">Loại chứng chỉ</Form.Label>
        <Form.Select id="cc-loai" value={f.loai_id} onChange={set('loai_id')}>
          {loaiDs.map((l) => <option key={l.id} value={l.id}>{l.ten}{l.dang_dung ? '' : ' (ngừng dùng)'}</option>)}
        </Form.Select></div>
      <div className="col-6"><Form.Label htmlFor="cc-so">Số hiệu</Form.Label>
        <Form.Control id="cc-so" maxLength={50} value={f.so_hieu} onChange={set('so_hieu')} /></div>
      <div className="col-6"><Form.Label htmlFor="cc-noi">Nơi cấp</Form.Label>
        <Form.Control id="cc-noi" maxLength={150} value={f.noi_cap} onChange={set('noi_cap')} /></div>
      <div className="col-6"><Form.Label htmlFor="cc-cap">Ngày cấp</Form.Label>
        <Form.Control id="cc-cap" type="date" value={f.ngay_cap} onChange={set('ngay_cap')} /></div>
      <div className="col-6"><Form.Label htmlFor="cc-het">Ngày hết hạn</Form.Label>
        <Form.Control id="cc-het" type="date" value={f.ngay_het_han} onChange={set('ngay_het_han')} />
        {!sua && <Form.Text>{loai?.thoi_han_thang ? `Bỏ trống: ngày cấp + ${loai.thoi_han_thang} tháng` : 'Bỏ trống: không hết hạn'}</Form.Text>}
      </div>
      <div className="col-12"><Form.Label htmlFor="cc-gc">Ghi chú</Form.Label>
        <Form.Control id="cc-gc" as="textarea" rows={2} maxLength={2000} value={f.ghi_chu} onChange={set('ghi_chu')} /></div>
    </HopNhap>
  )
}

export function ChungChiTab({ worker }) {
  const co = useQuyen()
  const { dieuKien } = useWebConfig()
  const lamMoi = useLamMoiHoSo(worker.id)
  const [modal, setModal] = useState(null)   // null | {} | chứng chỉ
  const [thuHoi, setThuHoi] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['chung-chi', worker.id], queryFn: () => layChungChi(worker.id) })
  const { data: dm } = useQuery({ queryKey: ['loai-chung-chi'], queryFn: layDanhMucChungChi, staleTime: 60_000 })
  const loaiDs = dm?.ds ?? []
  const batBuoc = loaiDs.filter((l) => l.dang_dung && l.nhom_ap_dung.includes(worker.nhom_huan_luyen))
  const sua = co(Q.CHUNG_CHI_SUA)
  const active = worker.status === 'dang_lam'
  const moTaNhom = NHOM_HUAN_LUYEN.find(([n]) => n === worker.nhom_huan_luyen)?.[1]
  return (
    <>
      <div className="sg-card__body d-flex align-items-start gap-3" style={{ paddingBottom: 0 }}>
        <div className="small muted" style={{ flex: 1 }}>
          <b style={{ color: 'var(--text)' }}>Nhóm huấn luyện {worker.nhom_huan_luyen}</b>{moTaNhom ? `: ${moTaNhom}.` : '.'}{' '}
          {batBuoc.length ? <>Cần có: {batBuoc.map((l) => l.ten_hien_thi).join(', ')}.</> : 'Danh mục không có chứng chỉ bắt buộc cho nhóm này.'}
        </div>
        {sua && active && <Button size="sm" onClick={() => setModal({})} disabled={!loaiDs.length}><Plus size={16} />Thêm chứng chỉ</Button>}
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Chứng chỉ</th><th>Ngày cấp</th><th>Hết hạn</th><th>Trạng thái</th><th>Tệp scan</th><th className="shrink" /></tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={6} rows={3} />
              : !data?.ds.length ? <EmptyRow colSpan={6} icon={IdCard} title="Chưa có chứng chỉ nào"
                text={sua ? 'Bấm Thêm chứng chỉ để nhập thẻ an toàn, giấy chứng nhận huấn luyện.' : undefined} />
                : data.ds.map((c) => {
                  const [tt, tone] = trangThaiChungChi(c, dieuKien.bao_truoc_ngay)
                  const thuHoiRoi = c.trang_thai === 'thu_hoi'
                  return (
                    <tr key={c.id} className={thuHoiRoi ? 'muted-row' : ''}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{c.ten_loai}</div>
                        <div className="small muted">{[c.so_hieu && `Số ${c.so_hieu}`, c.noi_cap].filter(Boolean).join(' · ')}</div>
                        {c.ghi_chu && <div className="small muted note-cell" title={c.ghi_chu}>{c.ghi_chu}</div>}
                      </td>
                      <td className="nowrap num">{ngay(c.ngay_cap)}</td>
                      <td className="nowrap num">{ngayHan(c.ngay_het_han)}</td>
                      <td className="nowrap"><Pill tone={tone}>{tt}</Pill></td>
                      <td className="nowrap"><TepScan url={c.tep} loai="chung-chi" id={c.id} canEdit={sua && !thuHoiRoi} onDone={lamMoi} /></td>
                      <td className="shrink">
                        {sua && !thuHoiRoi && (
                          <RowMenu items={[
                            { label: 'Sửa', icon: Pencil, onClick: () => setModal(c) },
                            { label: 'Thu hồi', icon: Ban, onClick: () => setThuHoi(c), danger: true },
                          ]} />
                        )}
                      </td>
                    </tr>
                  )
                })}
          </tbody>
        </table>
      </div>
      {modal && <ChungChiModal worker={worker} initial={modal} loaiDs={loaiDs} onClose={() => setModal(null)} />}
      {thuHoi && (
        <ReasonModal title={`Thu hồi ${thuHoi.ten_loai.toLowerCase()}?`} variant="danger" confirmLabel="Thu hồi"
          message="Chứng chỉ thu hồi không còn được tính khi xét điều kiện vào làm. Thao tác ghi vào nhật ký hệ thống."
          placeholder="vd Cấp sai đối tượng"
          onConfirm={async (lyDo) => { await thuHoiChungChi(thuHoi.id, lyDo); toast.success('Đã thu hồi chứng chỉ'); lamMoi() }}
          onClose={() => setThuHoi(null)} />
      )}
    </>
  )
}

// ─── Sức khoẻ (dữ liệu nhạy cảm) ───────────────────────────────────────────────
function KhamModal({ worker, initial, onClose }) {
  const lamMoi = useLamMoiHoSo(worker.id)
  const sua = !!initial?.id
  const [f, setF] = useState({
    ngay_kham: initial?.ngay_kham ?? '', noi_kham: initial?.noi_kham ?? '', ket_luan: initial?.ket_luan ?? 'du',
    ngay_kham_tiep: initial?.ngay_kham_tiep ?? '', ghi_chu: initial?.ghi_chu ?? '',
  })
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const luu = useLuu((body) => (sua ? suaKham(initial.id, body) : themKham(worker.id, body)), () => { lamMoi(); onClose() },
    sua ? 'Đã lưu bản ghi khám' : 'Đã thêm bản ghi khám')
  const submit = () => {
    if (!f.ngay_kham) { luu.setError('Cần nhập ngày khám.'); return }
    luu.mutate({
      ngay_kham: f.ngay_kham, noi_kham: trong(f.noi_kham), ket_luan: f.ket_luan,
      ngay_kham_tiep: f.ngay_kham_tiep || null, ghi_chu: trong(f.ghi_chu),
    })
  }
  return (
    <HopNhap title={sua ? 'Sửa bản ghi khám sức khoẻ' : 'Thêm bản ghi khám sức khoẻ'} onClose={onClose} onSubmit={submit}
      pending={luu.isPending} error={luu.error} submitLabel={sua ? 'Lưu' : 'Thêm bản ghi'}>
      <div className="col-6"><Form.Label htmlFor="k-ngay">Ngày khám</Form.Label>
        <Form.Control id="k-ngay" type="date" value={f.ngay_kham} onChange={set('ngay_kham')} /></div>
      <div className="col-6"><Form.Label htmlFor="k-kl">Kết luận</Form.Label>
        <Form.Select id="k-kl" value={f.ket_luan} onChange={set('ket_luan')}>
          {Object.entries(KET_LUAN_KHAM).map(([k, [t]]) => <option key={k} value={k}>{t}</option>)}
        </Form.Select></div>
      <div className="col-12"><Form.Label htmlFor="k-noi">Nơi khám</Form.Label>
        <Form.Control id="k-noi" maxLength={150} value={f.noi_kham} onChange={set('noi_kham')} /></div>
      <div className="col-6"><Form.Label htmlFor="k-tiep">Ngày khám tiếp theo</Form.Label>
        <Form.Control id="k-tiep" type="date" value={f.ngay_kham_tiep} onChange={set('ngay_kham_tiep')} />
        <Form.Text>Bỏ trống: ngày khám + {worker.kham_6_thang ? '6' : '12'} tháng</Form.Text></div>
      <div className="col-12"><Form.Label htmlFor="k-gc">Ghi chú</Form.Label>
        <Form.Control id="k-gc" as="textarea" rows={2} maxLength={2000} value={f.ghi_chu} onChange={set('ghi_chu')} /></div>
    </HopNhap>
  )
}

export function SucKhoeTab({ worker }) {
  const lamMoi = useLamMoiHoSo(worker.id)
  const [modal, setModal] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['suc-khoe', worker.id], queryFn: () => laySucKhoe(worker.id) })
  const active = worker.status === 'dang_lam'
  const con = data?.con_ngay
  return (
    <>
      <div className="sg-card__body d-flex align-items-start gap-3" style={{ paddingBottom: 0 }}>
        <div className="small muted" style={{ flex: 1 }}>
          Khám định kỳ {data?.kham_6_thang ? '6 tháng' : '12 tháng'} một lần.{' '}
          {data?.ngay_kham_tiep
            ? <>Lần khám tiếp theo: <b className="num" style={{ color: con < 0 ? 'var(--bad)' : 'var(--text)' }}>{ngay(data.ngay_kham_tiep)}</b>
                {con < 0 ? ` (quá hạn ${-con} ngày)` : con === 0 ? ' (hôm nay)' : ` (còn ${con} ngày)`}.</>
            : 'Chưa có lần khám nào.'}
          <div className="mt-1">Dữ liệu sức khoẻ là dữ liệu nhạy cảm: chỉ quản trị và nhân sự xem được, không hiện ở màn hình cổng.</div>
        </div>
        {active && <Button size="sm" onClick={() => setModal({})}><Plus size={16} />Thêm bản ghi khám</Button>}
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Ngày khám</th><th>Nơi khám</th><th>Kết luận</th><th>Khám tiếp theo</th><th>Tệp scan</th><th className="shrink" /></tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={6} rows={3} />
              : !data?.ds.length ? <EmptyRow colSpan={6} icon={HeartPulse} title="Chưa có bản ghi khám sức khoẻ" />
                : data.ds.map((k) => (
                  <tr key={k.id}>
                    <td className="nowrap num" style={{ fontWeight: 600 }}>{ngay(k.ngay_kham)}</td>
                    <td>{k.noi_kham}{k.ghi_chu && <div className="small muted note-cell" title={k.ghi_chu}>{k.ghi_chu}</div>}</td>
                    <td className="nowrap"><StatusBadge map={KET_LUAN_KHAM} value={k.ket_luan} /></td>
                    <td className="nowrap num">{ngay(k.ngay_kham_tiep)}</td>
                    <td className="nowrap"><TepScan url={k.tep} loai="suc-khoe" id={k.id} canEdit onDone={lamMoi} /></td>
                    <td className="shrink"><RowMenu items={[{ label: 'Sửa', icon: Pencil, onClick: () => setModal(k) }]} /></td>
                  </tr>
                ))}
          </tbody>
        </table>
      </div>
      {modal && <KhamModal worker={worker} initial={modal} onClose={() => setModal(null)} />}
    </>
  )
}

// ─── Hợp đồng ──────────────────────────────────────────────────────────────────
function trangThaiHopDong(h, baoTruoc) {
  if (!h.hieu_luc_hom_nay) return h.con_ngay != null && h.con_ngay < 0 ? ['Đã hết hạn', 'neutral'] : ['Chưa bắt đầu', 'neutral']
  if (h.con_ngay != null && h.con_ngay <= baoTruoc) return [h.con_ngay === 0 ? 'Hết hạn hôm nay' : `Còn ${h.con_ngay} ngày`, 'warn']
  return ['Đang hiệu lực', 'ok']
}

function HopDongModal({ worker, initial, onClose }) {
  const lamMoi = useLamMoiHoSo(worker.id)
  const sua = !!initial?.id
  const [f, setF] = useState({
    so_hop_dong: initial?.so_hop_dong ?? '', loai: initial?.loai ?? 'xac_dinh_thoi_han',
    ngay_bat_dau: initial?.ngay_bat_dau ?? '', ngay_ket_thuc: initial?.ngay_ket_thuc ?? '', ghi_chu: initial?.ghi_chu ?? '',
  })
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const luu = useLuu((body) => (sua ? suaHopDong(initial.id, body) : themHopDong(worker.id, body)), () => { lamMoi(); onClose() },
    sua ? 'Đã lưu hợp đồng' : 'Đã thêm hợp đồng')
  const xacDinh = f.loai === 'xac_dinh_thoi_han'
  const submit = () => {
    if (!f.ngay_bat_dau) { luu.setError('Cần nhập ngày bắt đầu.'); return }
    luu.mutate({
      so_hop_dong: trong(f.so_hop_dong), loai: f.loai, ngay_bat_dau: f.ngay_bat_dau,
      ngay_ket_thuc: f.ngay_ket_thuc || null, ghi_chu: trong(f.ghi_chu),
    })
  }
  return (
    <HopNhap title={sua ? 'Sửa hợp đồng' : 'Thêm hợp đồng'} onClose={onClose} onSubmit={submit} pending={luu.isPending}
      error={luu.error} submitLabel={sua ? 'Lưu' : 'Thêm hợp đồng'}>
      <div className="col-6"><Form.Label htmlFor="hd-so">Số hợp đồng</Form.Label>
        <Form.Control id="hd-so" maxLength={50} value={f.so_hop_dong} onChange={set('so_hop_dong')} /></div>
      <div className="col-6"><Form.Label htmlFor="hd-loai">Loại</Form.Label>
        <Form.Select id="hd-loai" value={f.loai} onChange={set('loai')}>
          {Object.entries(LOAI_HOP_DONG).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
        </Form.Select></div>
      <div className="col-6"><Form.Label htmlFor="hd-bd">Ngày bắt đầu</Form.Label>
        <Form.Control id="hd-bd" type="date" value={f.ngay_bat_dau} onChange={set('ngay_bat_dau')} /></div>
      <div className="col-6"><Form.Label htmlFor="hd-kt">Ngày kết thúc</Form.Label>
        <Form.Control id="hd-kt" type="date" value={f.ngay_ket_thuc} onChange={set('ngay_ket_thuc')} />
        <Form.Text>{xacDinh ? 'Bắt buộc với hợp đồng xác định thời hạn' : 'Bỏ trống nếu không xác định thời hạn'}</Form.Text></div>
      <div className="col-12"><Form.Label htmlFor="hd-gc">Ghi chú</Form.Label>
        <Form.Control id="hd-gc" as="textarea" rows={2} maxLength={2000} value={f.ghi_chu} onChange={set('ghi_chu')} /></div>
    </HopNhap>
  )
}

export function HopDongTab({ worker }) {
  const { dieuKien } = useWebConfig()
  const lamMoi = useLamMoiHoSo(worker.id)
  const [modal, setModal] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['hop-dong', worker.id], queryFn: () => layHopDong(worker.id) })
  return (
    <>
      <div className="sg-card__body d-flex align-items-start gap-3" style={{ paddingBottom: 0 }}>
        <div className="small muted" style={{ flex: 1 }}>
          Các hợp đồng không được chồng thời gian. {dieuKien.bat_buoc_hop_dong
            ? 'Công trường đang yêu cầu hợp đồng còn hiệu lực khi xét điều kiện vào làm.'
            : 'Công trường chưa bật yêu cầu hợp đồng khi xét điều kiện vào làm.'}
        </div>
        <Button size="sm" onClick={() => setModal({})}><Plus size={16} />Thêm hợp đồng</Button>
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Hợp đồng</th><th>Bắt đầu</th><th>Kết thúc</th><th>Trạng thái</th><th>Tệp scan</th><th className="shrink" /></tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={6} rows={2} />
              : !data?.ds.length ? <EmptyRow colSpan={6} icon={FileSignature} title="Chưa có hợp đồng nào" />
                : data.ds.map((h) => {
                  const [tt, tone] = trangThaiHopDong(h, dieuKien.bao_truoc_ngay)
                  return (
                    <tr key={h.id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{h.so_hop_dong ? `Số ${h.so_hop_dong}` : 'Chưa ghi số'}</div>
                        <div className="small muted">{LOAI_HOP_DONG[h.loai] ?? h.ten_loai}</div>
                      </td>
                      <td className="nowrap num">{ngay(h.ngay_bat_dau)}</td>
                      <td className="nowrap num">{ngayHan(h.ngay_ket_thuc)}</td>
                      <td className="nowrap"><Pill tone={tone}>{tt}</Pill></td>
                      <td className="nowrap"><TepScan url={h.tep} loai="hop-dong" id={h.id} canEdit onDone={lamMoi} /></td>
                      <td className="shrink"><RowMenu items={[{ label: 'Sửa', icon: Pencil, onClick: () => setModal(h) }]} /></td>
                    </tr>
                  )
                })}
          </tbody>
        </table>
      </div>
      {modal && <HopDongModal worker={worker} initial={modal} onClose={() => setModal(null)} />}
    </>
  )
}

// ─── Đồ bảo hộ (DA3 mục 5) ─────────────────────────────────────────────────────
/** Trạng thái một lần cấp (backend tính): lần mới nhất của món theo hạn thay; lần cũ của cùng món: đã thay */
function trangThaiBaoHo(b) {
  if (b.trang_thai === 'da_thay') return ['Đã thay', 'neutral']
  if (b.trang_thai === 'khong_han') return ['Không theo dõi hạn', 'neutral']
  if (b.trang_thai === 'qua_han') return ['Quá hạn thay', 'bad']
  if (b.trang_thai === 'sap_den_han') return [b.con_ngay === 0 ? 'Đến hạn thay hôm nay' : `Còn ${b.con_ngay} ngày`, 'warn']
  return ['Còn hạn', 'ok']
}

function BaoHoModal({ worker, initial, onClose }) {
  const lamMoi = useLamMoiHoSo(worker.id)
  const { today } = useWebConfig()
  const sua = !!initial?.id
  const [f, setF] = useState({
    mon: initial?.mon ?? 'mu', co: initial?.co ?? '', so_luong: String(initial?.so_luong ?? 1),
    ngay_cap: initial?.ngay_cap ?? today, han_thay: initial?.han_thay ?? '', da_ky_nhan: initial?.da_ky_nhan ?? false,
    ghi_chu: initial?.ghi_chu ?? '',
  })
  const set = (k) => (e) => setF((p) => ({ ...p, [k]: e.target.value }))
  const luu = useLuu((body) => (sua ? suaBaoHo(initial.id, body) : themBaoHo(worker.id, body)), () => { lamMoi(); onClose() },
    sua ? 'Đã lưu lần cấp phát' : 'Đã ghi cấp phát đồ bảo hộ')
  const submit = () => {
    const n = Number(f.so_luong)
    if (!f.ngay_cap) { luu.setError('Cần nhập ngày cấp.'); return }
    if (!Number.isInteger(n) || n < 1 || n > 100) { luu.setError('Số lượng phải từ 1 đến 100.'); return }
    luu.mutate({
      mon: f.mon, co: trong(f.co), so_luong: n, ngay_cap: f.ngay_cap, han_thay: f.han_thay || null,
      da_ky_nhan: f.da_ky_nhan, ghi_chu: trong(f.ghi_chu),
    })
  }
  return (
    <HopNhap title={sua ? 'Sửa lần cấp phát' : 'Cấp phát đồ bảo hộ'} onClose={onClose} onSubmit={submit} pending={luu.isPending}
      error={luu.error} submitLabel={sua ? 'Lưu' : 'Ghi cấp phát'}>
      <div className="col-6"><Form.Label htmlFor="bh-mon">Món</Form.Label>
        <Form.Select id="bh-mon" value={f.mon} onChange={set('mon')}>
          {Object.entries(MON_BAO_HO).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
        </Form.Select></div>
      <div className="col-3"><Form.Label htmlFor="bh-co">Cỡ</Form.Label>
        <Form.Control id="bh-co" maxLength={20} value={f.co} onChange={set('co')} /></div>
      <div className="col-3"><Form.Label htmlFor="bh-sl">Số lượng</Form.Label>
        <Form.Control id="bh-sl" type="number" min={1} max={100} value={f.so_luong} onChange={set('so_luong')} /></div>
      <div className="col-6"><Form.Label htmlFor="bh-ngay">Ngày cấp</Form.Label>
        <Form.Control id="bh-ngay" type="date" value={f.ngay_cap} max={today} onChange={set('ngay_cap')} /></div>
      <div className="col-6"><Form.Label htmlFor="bh-han">Hạn thay</Form.Label>
        <Form.Control id="bh-han" type="date" value={f.han_thay} onChange={set('han_thay')} />
        <Form.Text>Bỏ trống nếu không theo dõi hạn thay</Form.Text></div>
      <div className="col-12">
        <Form.Check id="bh-ky" type="checkbox" label="Công nhân đã ký nhận" checked={f.da_ky_nhan}
          onChange={(e) => setF((p) => ({ ...p, da_ky_nhan: e.target.checked }))} /></div>
      <div className="col-12"><Form.Label htmlFor="bh-gc">Ghi chú</Form.Label>
        <Form.Control id="bh-gc" as="textarea" rows={2} maxLength={2000} value={f.ghi_chu} onChange={set('ghi_chu')} /></div>
    </HopNhap>
  )
}

export function BaoHoTab({ worker }) {
  const co = useQuyen()
  const sua = co(Q.CHUNG_CHI_SUA)
  const active = worker.status === 'dang_lam'
  const [modal, setModal] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['bao-ho', worker.id], queryFn: () => layBaoHo(worker.id) })
  return (
    <>
      <div className="sg-card__body d-flex align-items-start gap-3" style={{ paddingBottom: 0 }}>
        <div className="small muted" style={{ flex: 1 }}>
          Lần cấp mới nhất của mỗi món thay cho các lần trước. Món sắp đến hạn thay hoặc đã quá hạn hiện ở Việc cần xử lý.
        </div>
        {sua && active && <Button size="sm" onClick={() => setModal({})}><Plus size={16} />Cấp phát</Button>}
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Món</th><th className="right">Số lượng</th><th>Ngày cấp</th><th>Hạn thay</th><th>Trạng thái</th><th>Ký nhận</th>{sua && <th className="shrink" />}</tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={sua ? 7 : 6} rows={2} />
              : !data?.ds.length ? <EmptyRow colSpan={sua ? 7 : 6} icon={HardHat} title="Chưa có lần cấp phát nào" />
                : data.ds.map((b) => {
                  const [tt, tone] = trangThaiBaoHo(b)
                  return (
                    <tr key={b.id} className={b.la_moi_nhat ? '' : 'muted'}>
                      <td>
                        <div className="nowrap" style={{ fontWeight: 600 }}>{MON_BAO_HO[b.mon] ?? b.ten_mon}</div>
                        {(b.co || b.ghi_chu) && <div className="small muted">{[b.co && `Cỡ ${b.co}`, b.ghi_chu].filter(Boolean).join(' · ')}</div>}
                      </td>
                      <td className="right num">{b.so_luong}</td>
                      <td className="nowrap num">{ngay(b.ngay_cap)}</td>
                      <td className="nowrap num">{b.han_thay ? ngay(b.han_thay) : 'Không theo dõi'}</td>
                      <td className="nowrap"><Pill tone={tone}>{tt}</Pill></td>
                      <td className="nowrap">{b.da_ky_nhan ? 'Đã ký' : <span className="text-warn">Chưa ký</span>}</td>
                      {sua && <td className="shrink"><RowMenu items={[{ label: 'Sửa', icon: Pencil, onClick: () => setModal(b) }]} /></td>}
                    </tr>
                  )
                })}
          </tbody>
        </table>
      </div>
      {modal && <BaoHoModal worker={worker} initial={modal} onClose={() => setModal(null)} />}
    </>
  )
}
