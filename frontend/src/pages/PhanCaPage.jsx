import { useState } from 'react'
import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { useSelector } from 'react-redux'
import { Link, useSearchParams } from 'react-router-dom'
import { CalendarClock, CircleAlert, CircleCheck, Lock, Pin, TriangleAlert, Users } from 'lucide-react'
import { boPhanCa, layDanhSachToDoi, layLuoiPhanCa, phanCa } from '../api/endpoints.js'
import { Card, ChonKy, EmptyState, OChon, PageHead, Skeleton } from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { dauTuan, doiNgay, gioCa, laChuNhat, ngay, thuNgan, thuNgay } from '../lib/format.js'
import { NGUON_CA } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { toast } from '../lib/toast.js'
import { selectUser } from '../store/authSlice.js'

const SO_MAU = 8   // số màu ca trong styles/global.css (.mau-ca-0 đến .mau-ca-7)
const KE_TEN = 6

const keTen = (nguoi) => nguoi.slice(0, KE_TEN).map((x) => `${x.ho_ten} (${x.ma})`).join(', ')
  + (nguoi.length > KE_TEN ? ` và ${nguoi.length - KE_TEN} người khác` : '')
const khoang = (tu, den) => (tu === den ? `ngày ${ngay(tu)}` : `từ ${ngay(tu)} đến ${ngay(den)}`)

/** Một ô của lưới: ca của một người trong một ngày. onClick có khi người xem được phân ca */
function OCa({ o, ten, mau, ca, onClick }) {
  if (o.ngoai_thoi_gian) return <span className="o-ca o-ca--trong" title="Ngoài thời gian làm việc">–</span>
  if (o.khac_to) return <span className="o-ca o-ca--trong">ở tổ khác</span>
  const rieng = o.nguon === 'phan_ca'
  const chuThich = [o.nghi_tuan && 'Nghỉ tuần', o.ten_ngay_le, o.ngung_viec && 'Ngừng việc'].filter(Boolean)
  const tip = [
    `${o.ca} ${ca ? gioCa(ca) : `${o.bat_dau}–${o.ket_thuc}`}, ${NGUON_CA[o.nguon]}`, o.da_co_cong && 'Đã có giờ công nên không đổi ca được',
    o.ten_ngay_le && `Ngày lễ: ${o.ten_ngay_le}`, o.ngung_viec && `Ngừng việc: ${o.ngung_viec}`,
  ].filter(Boolean).join('\n')
  const The = onClick ? 'button' : 'span'
  return (
    <The className={`o-ca mau-ca-${mau}${rieng ? ' rieng' : ''}`} title={tip} {...(onClick ? { type: 'button', onClick, 'aria-label': `${ten}: ${o.ca}` } : {})}>
      <span className="o-ca__ten"><span>{o.ca}</span>{rieng && <Pin size={12} />}{o.da_co_cong && <Lock size={12} />}</span>
      <span className="o-ca__gio">{o.bat_dau}–{o.ket_thuc}</span>
      {chuThich.length > 0 && <span className="o-ca__chu">{chuThich.join(', ')}</span>}
    </The>
  )
}

function KhoangNgay({ tu, den, onTu, onDen, tuNgayDuoc }) {
  return (
    <div className="row g-3">
      <div className="col-6"><Form.Label htmlFor="c-tu">Từ ngày</Form.Label>
        <Form.Control id="c-tu" type="date" value={tu} min={tuNgayDuoc} onChange={(e) => onTu(e.target.value)} /></div>
      <div className="col-6"><Form.Label htmlFor="c-den">Đến ngày</Form.Label>
        <Form.Control id="c-den" type="date" value={den} min={tu || tuNgayDuoc} onChange={(e) => onDen(e.target.value)} /></div>
    </div>
  )
}

/** Gửi lệnh phân ca, bỏ phân ca; lỗi của máy chủ hiện ngay trong hộp */
function useLenh(mutationFn, onSuccess, setError) {
  return useMutation({ mutationFn, meta: { silent: true }, onMutate: () => setError(''), onSuccess, onError: (err) => setError(err.message) })
}

/**
 * Phân một ca cho những người đã chọn trong một khoảng ngày. Hai bước: máy chủ kiểm tra, báo số ngày công và các cảnh báo; xem xong mới ghi.
 * o: mở từ một ô của lưới thì chỉ ngày đó (tu = den), và bỏ được phân ca riêng của ngày đó.
 */
function PhanCaModal({ nguoi, tu: tu0, den: den0, o, cacCa, tuNgayDuoc, onClose, onXong }) {
  const [caId, setCaId] = useState(cacCa.some((c) => c.id === o?.ca_id) ? o.ca_id : '')
  const [tu, setTu] = useState(tu0)
  const [den, setDen] = useState(den0)
  const [boNghi, setBoNghi] = useState(false)
  const [xem, setXem] = useState(null)   // kết quả kiểm tra: { so_ngay_cong, canh_bao }
  const [error, setError] = useState('')
  const ca = cacCa.find((c) => c.id === Number(caId))
  const worker_ids = nguoi.map((x) => x.worker_id)
  const gui = useLenh((chiXem) => phanCa({ worker_ids, tu, den, shift_id: ca.id, bo_ngay_nghi_tuan: boNghi, chi_xem_truoc: chiXem }),
    (r) => (r.da_ghi ? onXong(`Đã phân ${ca.name} cho ${nguoi.length} người, ${r.so_ngay_cong} ngày công`) : setXem(r)), setError)
  const bo = useLenh(() => boPhanCa({ worker_ids, tu, den }), () => onXong(`Đã bỏ phân ca, ngày ${ngay(tu)} theo ${o.neu_bo_phan_ca}`), setError)
  const ban = gui.isPending || bo.isPending
  const submit = (e) => {
    e.preventDefault()
    if (!ca) { setError('Chọn ca cần phân.'); return }
    if (!tu || !den) { setError('Chọn từ ngày và đến ngày.'); return }
    gui.mutate(!xem)
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>{o ? `Ca làm ${thuNgay(tu)}` : `Phân ca cho ${nguoi.length} người`}</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="small muted mb-3">{keTen(nguoi)}</div>
          {xem ? (
            <>
              <div className="form-static mb-3">{ca.name}, {gioCa(ca)}</div>
              {xem.so_ngay_cong
                ? <p className="mb-3">Sẽ phân <b className="num">{xem.so_ngay_cong} ngày công</b>, {khoang(tu, den)}{boNghi ? ', bỏ ngày nghỉ hằng tuần' : ''}.</p>
                : <div className="note neutral"><CircleAlert size={17} strokeWidth={1.5} />Những ngày này đã được phân đúng ca này rồi, không có gì để ghi.</div>}
              {xem.canh_bao.map((c) => <div key={c.loai} className="note warn mt-2"><TriangleAlert size={17} strokeWidth={1.5} /><div>{c.cau}</div></div>)}
              {xem.so_ngay_cong > 0 && !xem.canh_bao.length && <div className="note ok"><CircleCheck size={17} strokeWidth={1.5} />Kiểm tra xong, không có cảnh báo.</div>}
            </>
          ) : (
            <>
              <Form.Label htmlFor="c-ca">Ca</Form.Label>
              <Form.Select id="c-ca" value={caId} onChange={(e) => setCaId(e.target.value)} className="mb-3" autoFocus>
                <option value="">Chọn ca</option>
                {cacCa.map((c) => <option key={c.id} value={c.id}>{c.name}, {gioCa(c)}</option>)}
              </Form.Select>
              {!o && (
                <>
                  <KhoangNgay tu={tu} den={den} onTu={setTu} onDen={setDen} tuNgayDuoc={tuNgayDuoc} />
                  <Form.Check id="c-bo-nghi" className="mt-3" checked={boNghi} onChange={(e) => setBoNghi(e.target.checked)} label="Bỏ ngày nghỉ hằng tuần" />
                </>
              )}
              {o?.neu_bo_phan_ca && (
                <div className="note neutral align-items-center flex-wrap">
                  <span style={{ flex: '1 1 220px' }}>Ngày này đang được phân ca riêng. Bỏ phân ca thì về <b>{o.neu_bo_phan_ca}</b>.</span>
                  <Button size="sm" variant="secondary" onClick={() => bo.mutate()} disabled={ban}>{bo.isPending && <Spinner size="sm" />}Bỏ phân ca</Button>
                </div>
              )}
            </>
          )}
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} /><div>{error}</div></div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={xem ? () => { setXem(null); setError('') } : onClose} disabled={ban}>{xem ? 'Quay lại' : 'Huỷ'}</Button>
          <Button type="submit" disabled={ban || xem?.so_ngay_cong === 0}>{gui.isPending && <Spinner size="sm" />}{xem ? 'Phân ca' : 'Kiểm tra rồi phân ca'}</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

function BoPhanCaModal({ nguoi, tu: tu0, den: den0, tuNgayDuoc, onClose, onXong }) {
  const [tu, setTu] = useState(tu0)
  const [den, setDen] = useState(den0)
  const [error, setError] = useState('')
  const bo = useLenh(() => boPhanCa({ worker_ids: nguoi.map((x) => x.worker_id), tu, den }), (r) => onXong(`Đã bỏ phân ca ${r.so_ngay_cong} ngày công`), setError)
  const submit = (e) => {
    e.preventDefault()
    if (!tu || !den) { setError('Chọn từ ngày và đến ngày.'); return }
    bo.mutate()
  }
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={submit} noValidate>
        <Modal.Header closeButton><Modal.Title>Bỏ phân ca của {nguoi.length} người</Modal.Title></Modal.Header>
        <Modal.Body>
          <div className="small muted mb-3">{keTen(nguoi)}</div>
          <KhoangNgay tu={tu} den={den} onTu={setTu} onDen={setDen} tuNgayDuoc={tuNgayDuoc} />
          <div className="note info mt-3"><CircleAlert size={17} strokeWidth={1.5} />Những ngày đang được phân ca riêng sẽ theo lại ca của tổ, hoặc ca chung nếu tổ không có ca riêng.</div>
          {error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} /><div>{error}</div></div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={bo.isPending}>Huỷ</Button>
          <Button type="submit" variant="danger" disabled={bo.isPending}>{bo.isPending && <Spinner size="sm" />}Bỏ phân ca</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

/** Ô của ngày đã có giờ công: chỉ nói vì sao không đổi được */
function OKhoaModal({ nguoi, iso, o, onClose }) {
  const co = useQuyen()
  return (
    <Modal show onHide={onClose} centered>
      <Modal.Header closeButton><Modal.Title>Ca làm {thuNgay(iso)}</Modal.Title></Modal.Header>
      <Modal.Body>
        <div className="small muted mb-3">{keTen([nguoi])}</div>
        <div className="note neutral"><Lock size={17} strokeWidth={1.5} />
          <div>Ngày này đã có giờ công theo <b>{o.ca} {o.bat_dau}–{o.ket_thuc}</b> nên không đổi ca được.
            {co(Q.CHAM_CONG_SUA) && <> Nếu ghi nhầm ca, huỷ các phiên của ngày ở <Link to={`/bang-cong?ngay=${iso}&cn=${nguoi.worker_id}`} className="bb-link">Bảng công ngày</Link> rồi
              phân lại.</>}</div>
        </div>
      </Modal.Body>
      <Modal.Footer><Button variant="secondary" onClick={onClose}>Đóng</Button></Modal.Footer>
    </Modal>
  )
}

/**
 * Phân ca (DA7): lưới một tuần, mỗi người một hàng, mỗi ngày một ô ghi ca của người đó. Ca, nguồn của ca, ngày đã có giờ công do máy chủ trả.
 * Chọn người rồi phân hoặc bỏ phân một khoảng ngày; bấm một ô để đổi riêng ngày đó. Tổ trưởng chỉ phân cho tổ mình, từ hôm nay trở đi.
 */
export default function PhanCaPage() {
  const { today } = useWebConfig()
  const user = useSelector(selectUser)
  const suaDuoc = useQuyen()(Q.PHAN_CA)
  const lamMoi = useLamMoiCong()
  const [params, setParams] = useSearchParams()
  const [chon, setChon] = useState(() => new Set())   // id công nhân đang chọn
  const [hop, setHop] = useState(null)   // { loai: 'phan' | 'bo' | 'o' | 'khoa', nguoi, iso, o }

  const tuan = dauTuan(Date.parse(params.get('tuan')) ? params.get('tuan') : today)
  const cuoiTuan = doiNgay(tuan, 6)
  const tuanNay = dauTuan(today)
  const toDoi = params.get('to_doi') ?? ''
  const di = (patch) => {
    const p = Object.entries({ tuan, to_doi: toDoi, ...patch }).filter(([k, v]) => v && !(k === 'tuan' && v === tuanNay))
    setParams(new URLSearchParams(p), { replace: true })
  }
  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['phan-ca', tuan, toDoi], queryFn: () => layLuoiPhanCa({ tu: tuan, den: cuoiTuan, to_doi: toDoi || undefined }), placeholderData: keepPreviousData,
  })
  const { data: teams } = useQuery({ queryKey: ['to-doi'], queryFn: layDanhSachToDoi, staleTime: 60_000 })

  const ds = data?.ds ?? []
  const cacCa = [...(data?.cac_ca ?? []), ...(data?.ca_da_ngung ?? [])]
  const mauCa = Object.fromEntries(cacCa.map((c, i) => [c.id, i % SO_MAU]))
  const cacNgay = Array.from({ length: 7 }, (_, i) => doiNgay(tuan, i))
  const daChon = ds.filter((r) => chon.has(r.worker_id))
  const doiChon = (ids, bat) => setChon((cu) => {
    const moi = new Set(cu)
    ids.forEach((i) => (bat ? moi.add(i) : moi.delete(i)))
    return moi
  })

  const tuNgayDuoc = user?.to ? today : undefined   // tổ trưởng: ngày đã qua do nhân sự, quản trị sửa
  const tu0 = tuan <= today && (today <= cuoiTuan || tuNgayDuoc) ? today : tuan
  const den0 = cuoiTuan < tu0 ? tu0 : cuoiTuan
  const bam = (r, iso, o) => {
    if (!suaDuoc || (tuNgayDuoc && iso < tuNgayDuoc)) return undefined
    return () => setHop({ loai: o.da_co_cong ? 'khoa' : 'o', nguoi: [r], iso, o })
  }
  const dong = () => setHop(null)
  const xong = (cau) => { toast.success(cau); lamMoi(); if (hop.loai !== 'o') setChon(new Set()); dong() }   // đổi một ô thì giữ người đang chọn

  return (
    <div className="page">
      <PageHead title="Phân ca" sub={data ? `${ds.length} công nhân${isFetching ? ' · đang cập nhật…' : ''}` : ' '} />
      <div className="d-flex align-items-center gap-2 flex-wrap mb-3">
        <ChonKy ky="Tuần" onLui={() => di({ tuan: doiNgay(tuan, -7) })} onToi={() => di({ tuan: doiNgay(tuan, 7) })}>{ngay(tuan).slice(0, 5)} – {ngay(cuoiTuan)}</ChonKy>
        <Button variant="secondary" onClick={() => di({ tuan: tuanNay })} disabled={tuan === tuanNay}>Tuần này</Button>
        <Form.Select value={toDoi} onChange={(e) => di({ to_doi: e.target.value })} aria-label="Tổ đội" style={{ width: 200 }}>
          <option value="">Tất cả tổ</option>
          {(teams?.ds ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
        </Form.Select>
      </div>
      {cacCa.length > 0 && (
        <div className="legend mb-3">
          {cacCa.map((c) => <span key={c.id} className={`mau-ca-${mauCa[c.id]}`}><i style={{ background: 'var(--ca)' }} />{c.name} {gioCa(c)}</span>)}
          <span><Pin size={12} />Phân ca riêng</span>
          <span><Lock size={12} />Đã có giờ công</span>
        </div>
      )}

      <Card flush>
        {isLoading ? <div className="sg-card__body"><Skeleton height={240} /></div>
          : !ds.length ? <EmptyState icon={Users} title="Tuần này không có công nhân nào" text="Chọn tuần khác hoặc tổ khác." />
            : (
              <div className="table-wrap">
                <table className="sg-table luoi">
                  <thead>
                    <tr>
                      <th className="luoi__ten">
                        {suaDuoc ? (
                          <OChon chon={daChon.length === ds.length} motPhan={daChon.length > 0 && daChon.length < ds.length} ten="Chọn tất cả"
                            onDoi={() => doiChon(ds.map((r) => r.worker_id), daChon.length < ds.length)}>Chọn tất cả</OChon>
                        ) : 'Công nhân'}
                      </th>
                      {cacNgay.map((d) => (
                        <th key={d} className={`${laChuNhat(d) ? 'sun' : ''}${d === today ? ' today' : ''}`}>{thuNgan(d)} <span className="num">{ngay(d).slice(0, 5)}</span></th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {ds.map((r) => {
                      const ten = (
                        <span className="person__text">
                          <span className="person__name">{r.ho_ten}</span>
                          <span className="person__sub">{[r.ma, r.to_doi].filter(Boolean).join(' · ')}</span>
                        </span>
                      )
                      return (
                        <tr key={r.worker_id}>
                          <td className="luoi__ten">
                            {suaDuoc ? <OChon chon={chon.has(r.worker_id)} onDoi={(e) => doiChon([r.worker_id], e.target.checked)} ten={`Chọn ${r.ho_ten}`}>{ten}</OChon> : ten}
                          </td>
                          {cacNgay.map((d) => (
                            <td key={d}>{r.ngay[d] && (
                              <OCa o={r.ngay[d]} ten={`${r.ho_ten}, ${thuNgay(d)}`} mau={mauCa[r.ngay[d].ca_id]} ca={cacCa.find((c) => c.id === r.ngay[d].ca_id)}
                                onClick={bam(r, d, r.ngay[d])} />
                            )}</td>
                          ))}
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
        {suaDuoc && ds.length > 0 && (
          <div className="vp-thanh" role="region" aria-label="Phân ca cho người đã chọn">
            {daChon.length ? <b className="num">Đã chọn {daChon.length} người</b> : <span className="muted small">Tích chọn người để phân ca nhiều ngày, hoặc bấm một ô để đổi ca ngày đó.</span>}
            {daChon.length > 0 && <Button variant="text" className="btn-text" onClick={() => setChon(new Set())}>Bỏ chọn</Button>}
            <div className="vp-thanh__nut">
              <Button variant="secondary" disabled={!daChon.length} onClick={() => setHop({ loai: 'bo', nguoi: daChon })}>Bỏ phân ca</Button>
              <Button disabled={!daChon.length} onClick={() => setHop({ loai: 'phan', nguoi: daChon })}><CalendarClock size={16} />Phân ca</Button>
            </div>
          </div>
        )}
      </Card>

      {hop?.loai === 'phan' && <PhanCaModal nguoi={hop.nguoi} tu={tu0} den={den0} cacCa={data.cac_ca} tuNgayDuoc={tuNgayDuoc} onClose={dong} onXong={xong} />}
      {hop?.loai === 'o' && <PhanCaModal nguoi={hop.nguoi} tu={hop.iso} den={hop.iso} o={hop.o} cacCa={data.cac_ca} onClose={dong} onXong={xong} />}
      {hop?.loai === 'bo' && <BoPhanCaModal nguoi={hop.nguoi} tu={tu0} den={den0} tuNgayDuoc={tuNgayDuoc} onClose={dong} onXong={xong} />}
      {hop?.loai === 'khoa' && <OKhoaModal nguoi={hop.nguoi[0]} iso={hop.iso} o={hop.o} onClose={dong} />}
    </div>
  )
}
