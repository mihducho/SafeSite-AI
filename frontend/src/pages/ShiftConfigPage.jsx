import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import {
  Ban, CalendarOff, CircleAlert, Clock, Coffee, Info, Pencil, Plus, Repeat, RotateCcw, ShieldCheck, TriangleAlert,
} from 'lucide-react'
import { dungLaiCa, layDanhSachCa, ngungCa, suaCa, themCa } from '../api/endpoints.js'
import { HoiLai } from '../components/common/ConfirmModal.jsx'
import { Card, EmptyRow, PageHead, Pill, SkeletonRows, TimeInput } from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { gioCa, gioHomSau, gioPhutChu, hhmm } from '../lib/format.js'
import { THU_TUAN } from '../lib/labels.js'
import { toast } from '../lib/toast.js'

/** Ca đang sửa (ca), hoặc ca mới: lấy sẵn ân hạn, vào sớm, chống quét trùng, ngày nghỉ của ca chung vì các ca thường chỉ khác nhau giờ làm */
function toForm(ca, chung) {
  const mau = ca ?? chung
  return {
    name: ca?.name ?? '', start_time: ca?.start_time ?? '', end_time: ca?.end_time ?? '', break_start: ca?.break_minutes ? ca.break_start : '',
    break_minutes: ca?.break_minutes ?? 0, grace_minutes: mau?.grace_minutes ?? 0, early_checkin_minutes: mau?.early_checkin_minutes ?? 0,
    phut_chong_trung: mau?.phut_chong_trung ?? 10, ngay_nghi_tuan: mau?.ngay_nghi_tuan ?? ['chu_nhat'],
  }
}

const MOT_NGAY = 1440
/** "07:30" -> 450 phút (sai dạng -> null), dùng cho thanh thời gian minh hoạ */
function toMin(v) {
  try { const s = hhmm(v, ''); if (!s) return null; const [h, m] = s.split(':').map(Number); return h * 60 + m } catch { return null }
}
const fmt = (m) => gioHomSau(`${String(Math.floor(m / 60) % 24).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`, m >= MOT_NGAY)

/**
 * Thanh thời gian minh hoạ của một ca: cho vào sớm, giờ làm (kèm ân hạn), nghỉ giữa ca. Ca trong ngày vẽ từ 0h đến 24h. Ca qua đêm vẽ từ trưa hôm
 * nay đến trưa hôm sau (sớm hơn nếu ca bắt đầu trước trưa), vạch đậm là nửa đêm.
 */
function ShiftTimeline({ form }) {
  const s = toMin(form.start_time)
  const het = toMin(form.end_time)
  const nghi = toMin(form.break_start)
  if (s == null || het == null || het === s) return <div className="small muted">Nhập giờ bắt đầu và kết thúc hợp lệ để xem minh hoạ.</div>
  const quaDem = het < s
  const e = quaDem ? het + MOT_NGAY : het
  const b = nghi != null && quaDem && nghi < s ? nghi + MOT_NGAY : nghi
  const early = Number(form.early_checkin_minutes) || 0
  const grace = Number(form.grace_minutes) || 0
  const brk = Number(form.break_minutes) || 0
  const dau = quaDem ? Math.max(0, Math.min(720, Math.floor((s - early) / 180) * 180)) : 0
  const cuoi = Math.max(dau + MOT_NGAY, Math.ceil(e / 180) * 180)
  const trong = (m) => Math.max(dau, Math.min(cuoi, m))
  const pct = (m) => `${((trong(m) - dau) / (cuoi - dau)) * 100}%`
  const doan = (a, z) => ({ left: pct(a), width: `${((trong(z) - trong(a)) / (cuoi - dau)) * 100}%` })
  const moc = Array.from({ length: (cuoi - dau) / 180 + 1 }, (_, i) => dau + i * 180)
  return (
    <div>
      <div className="d-flex column-gap-4 row-gap-1 flex-wrap mb-3" style={{ fontSize: 13 }}>
        <span>Giờ làm <b className="num mono-meta">{fmt(s)} – {fmt(e)}</b></span>
        {b != null && brk > 0 && <span>Nghỉ giữa ca <b className="num mono-meta">{fmt(b)} – {fmt(b + brk)}</b></span>}
        {early > 0 && <span>Cho vào từ <b className="num mono-meta">{fmt(Math.max(0, s - early))}</b></span>}
        {grace > 0 && <span>Tính đi muộn sau <b className="num mono-meta">{fmt(s + grace)}</b></span>}
      </div>
      <div className="timeline" role="img" aria-label={`Ca ${fmt(s)} đến ${fmt(e)}`}>
        {early > 0 && <span className="timeline__seg early" style={doan(s - early, s)} title={`Cho vào sớm từ ${fmt(Math.max(0, s - early))}`} />}
        <span className="timeline__seg work" style={doan(s, e)} title={`Giờ làm ${fmt(s)} – ${fmt(e)}`} />
        {grace > 0 && <span className="timeline__seg grace" style={doan(s, s + grace)} title={`Ân hạn đi muộn tới ${fmt(s + grace)}`} />}
        {b != null && brk > 0 && <span className="timeline__seg break" style={doan(b, b + brk)} title={`Nghỉ ${fmt(b)} – ${fmt(b + brk)}`} />}
        {quaDem && <span className="timeline__dem" style={{ left: pct(MOT_NGAY) }} title="Nửa đêm: bên phải vạch này là hôm sau" />}
      </div>
      <div className="timeline__ticks">{moc.map((m) => <span key={m} style={{ left: pct(m) }}>{quaDem ? (m / 60) % 24 : m / 60}h</span>)}</div>
      <div className="legend mt-3">
        <span><i style={{ background: '#D4D4D8' }} />Giờ làm</span>
        <span><i style={{ background: '#FDE68A' }} />Ân hạn đi muộn ({grace} phút)</span>
        <span><i style={{ background: '#FFFFFF', border: '1px solid #D4D4D8' }} />Nghỉ giữa ca ({brk} phút)</span>
        <span><i style={{ background: '#F4F4F5', border: '1px dashed #A1A1AA' }} />Cho vào sớm ({early} phút)</span>
        {quaDem && <span><i style={{ background: '#18181B' }} />Nửa đêm, sau vạch là hôm sau</span>}
      </div>
    </div>
  )
}

/** Cửa sổ thêm (ca = null) hoặc sửa một ca. chung: ca chung đang dùng, để lấy sẵn quy định cho ca mới */
function CaModal({ ca, chung, onClose }) {
  const cfg = useWebConfig()
  const lamMoi = useLamMoiCong()
  const [form, setForm] = useState(() => toForm(ca, chung))
  const [error, setError] = useState('')
  const luu = useMutation({
    mutationFn: (body) => (ca ? suaCa(ca.id, body) : themCa(body)),
    meta: { silent: true },
    onSuccess: (r) => {
      toast.success(ca ? `Đã lưu ${r.name}${r.so_dong_tinh_lai ? `, tính lại ${r.so_dong_tinh_lai} dòng bảng công` : ''}` : `Đã thêm ${r.name}`)
      lamMoi()
      onClose()
    },
    onError: (err) => setError(err.message),
  })

  const submit = (e) => {
    e.preventDefault()
    const so = (k, ten) => {
      const v = String(form[k]).trim()
      if (!/^\d+$/.test(v)) throw new Error(`${ten}: nhập số phút, không có thì nhập 0`)
      return Number(v)
    }
    const gio = (k, ten) => hhmm(form[k], ten) ?? (() => { throw new Error(`Nhập ${ten.toLowerCase()}.`) })()
    try {
      if (!form.name.trim()) throw new Error('Nhập tên ca.')
      const body = {
        name: form.name.trim(), start_time: gio('start_time', 'Giờ bắt đầu'), end_time: gio('end_time', 'Giờ kết thúc'),
        break_start: hhmm(form.break_start, 'Giờ bắt đầu nghỉ'), break_minutes: so('break_minutes', 'Số phút nghỉ'),
        grace_minutes: so('grace_minutes', 'Ân hạn đi muộn'), early_checkin_minutes: so('early_checkin_minutes', 'Cho vào sớm'),
        phut_chong_trung: so('phut_chong_trung', 'Chống quét trùng'), ngay_nghi_tuan: form.ngay_nghi_tuan,
      }
      if (body.break_minutes && !body.break_start) throw new Error('Nhập giờ bắt đầu nghỉ, hoặc để số phút nghỉ là 0.')
      setError('')
      luu.mutate(body)
    } catch (err) { setError(err.message) }
  }
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: typeof v === 'string' ? v : v.target.value }))
  const toggleThu = (k) => setForm((f) => ({
    ...f, ngay_nghi_tuan: f.ngay_nghi_tuan.includes(k) ? f.ngay_nghi_tuan.filter((x) => x !== k) : [...f.ngay_nghi_tuan, k],
  }))
  const doiNgayNghi = !!ca && THU_TUAN.some(([k]) => ca.ngay_nghi_tuan.includes(k) !== form.ngay_nghi_tuan.includes(k))

  return (
    <Modal show onHide={onClose} centered size="xl" backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{ca ? `Sửa ${ca.name}` : 'Thêm ca'}</Modal.Title></Modal.Header>
        <Modal.Body>
          <Form.Group className="mb-3" style={{ maxWidth: 420 }}>
            <Form.Label htmlFor="s-name">Tên ca</Form.Label>
            <Form.Control id="s-name" maxLength={50} value={form.name} onChange={set('name')} placeholder="vd Ca đêm" autoFocus={!ca} />
          </Form.Group>
          <div className="row g-3">
            <div className="col-lg-4">
              <div className="form-group-title"><Clock size={16} strokeWidth={1.5} />Giờ làm</div>
              <div className="row g-2">
                <div className="col-6"><Form.Label htmlFor="s-start">Giờ bắt đầu</Form.Label><TimeInput id="s-start" value={form.start_time} onChange={set('start_time')} /></div>
                <div className="col-6"><Form.Label htmlFor="s-end">Giờ kết thúc</Form.Label><TimeInput id="s-end" value={form.end_time} onChange={set('end_time')} /></div>
              </div>
            </div>
            <div className="col-lg-4">
              <div className="form-group-title"><Coffee size={16} strokeWidth={1.5} />Nghỉ giữa ca</div>
              <div className="row g-2">
                <div className="col-6"><Form.Label htmlFor="s-break-start">Giờ bắt đầu nghỉ</Form.Label><TimeInput id="s-break-start" value={form.break_start} onChange={set('break_start')} /></div>
                <div className="col-6"><Form.Label htmlFor="s-break">Số phút nghỉ</Form.Label>
                  <Form.Control id="s-break" type="number" min={0} max={240} value={form.break_minutes} onChange={set('break_minutes')} /></div>
              </div>
            </div>
            <div className="col-lg-4">
              <div className="form-group-title"><ShieldCheck size={16} strokeWidth={1.5} />Quy định</div>
              <div className="row g-2">
                <div className="col-6"><Form.Label htmlFor="s-grace">Ân hạn đi muộn (phút)</Form.Label>
                  <Form.Control id="s-grace" type="number" min={0} max={120} value={form.grace_minutes} onChange={set('grace_minutes')} /></div>
                <div className="col-6"><Form.Label htmlFor="s-early">Cho vào sớm (phút)</Form.Label>
                  <Form.Control id="s-early" type="number" min={0} max={240} value={form.early_checkin_minutes} onChange={set('early_checkin_minutes')} /></div>
              </div>
            </div>
          </div>
          <div className="my-4"><ShiftTimeline form={form} /></div>
          <div className="row g-3">
            <div className="col-lg-4">
              <div className="form-group-title"><Repeat size={16} strokeWidth={1.5} />Chống quét trùng</div>
              <Form.Label htmlFor="s-dup">Chống quét trùng (phút)</Form.Label>
              <Form.Control id="s-dup" type="number" min={1} max={120} value={form.phut_chong_trung} onChange={set('phut_chong_trung')} style={{ maxWidth: 160 }} />
              <div className="small muted mt-1">Hai lần ghi công (vào / ra) của một người cách nhau ít hơn số phút này thì bỏ qua lần sau. Thường đặt 10; khi demo đặt 1.</div>
            </div>
            <div className="col-lg-8">
              <div className="form-group-title"><CalendarOff size={16} strokeWidth={1.5} />Ngày nghỉ hằng tuần</div>
              <div className="choice-row" role="group" aria-label="Ngày nghỉ hằng tuần">
                {THU_TUAN.map(([k, ngan, ten]) => (
                  <button key={k} type="button" title={ten} aria-pressed={form.ngay_nghi_tuan.includes(k)}
                    className={`choice${form.ngay_nghi_tuan.includes(k) ? ' active' : ''}`} onClick={() => toggleThu(k)}>{ngan}</button>
                ))}
              </div>
              <div className="small muted mt-1">Ngày nghỉ không có phiên thì là "Nghỉ tuần", không tính vắng. Đi làm vào ngày nghỉ vẫn được ghi công, có đánh dấu.</div>
              {doiNgayNghi && (
                <div className="note warn mt-2"><TriangleAlert size={17} strokeWidth={1.5} />
                  <div>Những ngày cũ không có giờ công (vắng, nghỉ tuần, nghỉ phép) sẽ đổi trạng thái theo ngày nghỉ mới. Nên xuất Excel các tháng trước
                    ở trang <Link to="/bang-cong-thang" className="bb-link">Bảng công tháng</Link> rồi mới đổi.</div>
                </div>
              )}
            </div>
          </div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} />{error}</div>}
          <div className="note info mt-3">
            <Info size={17} strokeWidth={1.5} />
            <div>
              Giờ nhập dạng 24 giờ HH:MM, ví dụ 07:00. Giờ kết thúc nhỏ hơn giờ bắt đầu là ca qua đêm, hết ca sáng hôm sau. Vào sau giờ bắt
              đầu + ân hạn (tính cả giây) là đi muộn, số phút tính từ giờ bắt đầu ca. Chỉ ghi giờ vào trong khoảng từ (giờ bắt đầu − cho vào sớm)
              tới giờ kết thúc; ngoài khoảng đó màn hình cổng báo "chưa đến giờ" / "đã hết giờ vào ca".{cfg.khongVaoCuoiCa > 0 && ` Trong ${cfg.khongVaoCuoiCa} phút cuối ca cổng cũng không tự ghi giờ vào, lượt quét đó được nhắc ở Việc cần xử lý.`} Số giờ làm cộng các phiên vào – ra, trừ phần trùng giờ nghỉ.
              {ca && ' Lưu xong, bảng công hôm nay được tính lại theo ca mới; ngày cũ giữ giờ ca đã áp dụng.'}
            </div>
          </div>
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={luu.isPending}>Huỷ</Button>
          <Button type="submit" disabled={luu.isPending}>{luu.isPending && <Spinner size="sm" />}{ca ? 'Lưu ca làm' : 'Thêm ca'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

const THEO_CA_CHUNG = 'ai không được phân ca và tổ nào không có ca riêng'

/** Câu hỏi lại trước khi ngưng, dùng lại một ca. chung: ca chung hiện tại; thay: ca thay vào nếu ngưng ca chung */
function NoiDungHoi({ viec, ca, chung, thay }) {
  const ngayCu = 'Những ngày cũ không có giờ công (vắng, nghỉ tuần, nghỉ phép) cũng hiện theo ca đó.'
  if (viec === 'dung_lai') {
    return <>Dùng lại thì {ca.name} thành ca chung{chung ? <>, thay cho {chung.name}</> : ''}: {THEO_CA_CHUNG} sẽ theo <b>{ca.name}, {gioCa(ca)}</b>. {ngayCu}</>
  }
  if (!ca.la_ca_he_thong) return <>Ca này không còn để chọn khi phân ca. Giờ công và phân ca cũ theo ca này giữ nguyên, sau này dùng lại được.</>
  if (!thay) return <>Đây là ca cuối cùng đang dùng, không ngưng được.</>   // người khác vừa ngưng ca thay vào
  return (
    <>
      {ca.name} đang là ca chung: {THEO_CA_CHUNG} đều theo ca này.
      <div className="my-2" style={{ color: 'var(--text)' }}>Ca thay vào: <b>{thay.name}, {gioCa(thay)}</b></div>
      {thay.qua_dem && <>Đây là ca đêm: vào làm buổi tối, hết ca sáng hôm sau. </>}{ngayCu}
    </>
  )
}

const tenThu = (ds) => THU_TUAN.filter(([k]) => ds.includes(k)).map(([, , ten]) => ten).join(', ') || 'Không có'

/**
 * Ca làm (DA7): mọi ca, thêm, sửa (cả ca qua đêm), ngưng dùng, dùng lại. Ca chung: ca đang dùng mà ai không được phân ca, tổ không có ca riêng
 * đều theo; máy chủ chọn. Ca đặt riêng cho tổ ở trang Tổ đội, cho từng ngày ở trang Phân ca.
 */
export default function ShiftConfigPage() {
  const lamMoi = useLamMoiCong()
  const { data, isLoading } = useQuery({ queryKey: ['ca'], queryFn: layDanhSachCa })
  const [form, setForm] = useState(null)   // { ca }: ca null = thêm
  const [hoi, setHoi] = useState(null)     // { viec: 'ngung' | 'dung_lai', id }: đang hỏi lại
  const ds = data?.ds ?? []
  const chung = ds.find((c) => c.la_ca_he_thong)
  const thay = data?.ca_thay_khi_ngung
  const caHoi = ds.find((c) => c.id === hoi?.id)

  const doi = async (viec, ca) => {
    try {
      await (viec === 'ngung' ? ngungCa(ca.id, ca.la_ca_he_thong ? thay?.id : null) : dungLaiCa(ca.id))
      toast.success(`${viec === 'ngung' ? 'Đã ngưng dùng' : 'Đã dùng lại'} ${ca.name}`)
    } finally {
      lamMoi()   // kể cả khi lỗi: người khác vừa thêm hoặc ngưng ca thì ca thay vào đang hiện đã cũ
    }
  }
  const dungLai = useMutation({ mutationFn: (ca) => doi('dung_lai', ca) })

  return (
    <div className="page">
      <PageHead title="Ca làm" sub="Ca chung áp dụng cho người không được phân ca và tổ không có ca riêng. Ca của tổ đặt ở trang Tổ đội, ca của từng ngày ở trang Phân ca.">
        <Button onClick={() => setForm({ ca: null })} disabled={!data}><Plus size={16} strokeWidth={1.5} />Thêm ca</Button>
      </PageHead>
      <Card flush>
        <div className="table-wrap">
          <table className="sg-table">
            <thead><tr><th>Ca</th><th>Giờ làm</th><th>Nghỉ giữa ca</th><th>Ngày nghỉ tuần</th><th>Tổ đang dùng</th><th>Trạng thái</th><th className="shrink" /></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={7} rows={2} />
                : !ds.length ? <EmptyRow colSpan={7} icon={Clock} title="Chưa có ca nào" text="Thêm ca để cổng biết giờ vào, giờ ra." />
                  : ds.map((ca) => (
                    <tr key={ca.id} className={ca.dang_dung ? '' : 'muted-row'}>
                      <td>
                        <div className="d-flex align-items-center gap-2 nowrap">
                          <b style={{ fontWeight: 600 }}>{ca.name}</b>{ca.la_ca_he_thong && <Pill tone="info" className="no-dot">Ca chung</Pill>}
                        </div>
                        <div className="small muted nowrap">Cho vào sớm {ca.early_checkin_minutes} phút, ân hạn {ca.grace_minutes} phút</div>
                      </td>
                      <td className="nowrap num">{gioCa(ca)}<div className="small muted">giờ chuẩn {gioPhutChu(ca.phut_chuan)}</div></td>
                      <td className="nowrap num">{ca.break_minutes ? `${ca.break_minutes} phút, từ ${ca.break_start}` : 'Không nghỉ'}</td>
                      <td>{tenThu(ca.ngay_nghi_tuan)}</td>
                      <td>{[...ca.cac_to, ca.la_ca_he_thong && 'các tổ còn lại'].filter(Boolean).join(', ')}</td>
                      <td>{ca.dang_dung ? <Pill tone="ok">Đang dùng</Pill> : <Pill tone="neutral">Đã ngưng</Pill>}</td>
                      <td className="shrink">
                        <div className="d-inline-flex gap-2">
                          <Button size="sm" variant="secondary" onClick={() => setForm({ ca })}><Pencil size={15} />Sửa</Button>
                          {ca.dang_dung ? (
                            <Button size="sm" variant="secondary" onClick={() => setHoi({ viec: 'ngung', id: ca.id })} disabled={ca.la_ca_he_thong && !thay}
                              title={ca.la_ca_he_thong && !thay ? 'Đây là ca cuối cùng đang dùng, không ngưng được' : undefined}><Ban size={15} />Ngưng dùng</Button>
                          ) : (
                            <Button size="sm" variant="secondary" disabled={dungLai.isPending}
                              onClick={() => (ca.se_la_ca_chung ? setHoi({ viec: 'dung_lai', id: ca.id }) : dungLai.mutate(ca))}><RotateCcw size={15} />Dùng lại</Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
        <div className="sg-card__foot"><span>Ca đã ngưng không xoá được vì giờ công cũ còn theo ca đó.</span></div>
      </Card>

      {form && <CaModal ca={form.ca} chung={chung} onClose={() => setForm(null)} />}
      {caHoi && (
        <HoiLai title={hoi.viec === 'ngung' ? `Ngưng dùng ${caHoi.name}?` : `Dùng lại ${caHoi.name} làm ca chung?`}
          variant={caHoi.la_ca_he_thong ? 'danger' : 'primary'} nut={hoi.viec === 'ngung' ? 'Ngưng dùng' : 'Dùng lại'}
          message={<NoiDungHoi viec={hoi.viec} ca={caHoi} chung={chung} thay={thay} />} lam={() => doi(hoi.viec, caHoi)} onClose={() => setHoi(null)} />
      )}
    </div>
  )
}
