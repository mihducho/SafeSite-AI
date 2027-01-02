import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Form, Spinner } from 'react-bootstrap'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CircleAlert, ExternalLink, FileCheck, FileText, Info, Printer, RotateCcw, Save, SearchX, Upload, X } from 'lucide-react'
import { chotBienBan, huyBienBan, layBienBan, suaBienBan, taiBanKy } from '../api/endpoints.js'
import ConfirmModal from '../components/common/ConfirmModal.jsx'
import ReasonModal from '../components/common/ReasonModal.jsx'
import { Card, EmptyState, Segmented, Skeleton, StatusBadge } from '../components/common/ui.jsx'
import { DanhSachViPham, LanThu, chonHopLe } from '../components/vipham/BienBanChung.jsx'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { ngayGio } from '../lib/format.js'
import { MUC_XU_LY, TRANG_THAI_BIEN_BAN } from '../lib/labels.js'
import { toast } from '../lib/toast.js'

// [trường, nhãn, số dòng, số chữ tối đa, gợi ý]
const O_CHU = [
  ['noi_dung', 'Nội dung nhắc nhở', 3, 4000, 'vd Luôn đội mũ bảo hộ khi vào khu vực làm việc'],
  ['y_kien_nguoi_lao_dong', 'Ý kiến của người lao động', 3, 4000, 'Để trống thì bản in chừa chỗ viết tay'],
  ['nguoi_chung_kien', 'Người chứng kiến', 1, 200, 'Họ và tên'],
]
const layForm = (b) => ({ ids: b.vi_pham.map((e) => e.id).sort((x, y) => x - y), ...Object.fromEntries(O_CHU.map(([k]) => [k, b[k] ?? ''])) })
const giong = (x, y) => JSON.stringify(x) === JSON.stringify(y)
const moiTruoc = (x, y) => (x.bat_dau_luc === y.bat_dau_luc ? y.id - x.id : x.bat_dau_luc < y.bat_dau_luc ? 1 : -1)
const MAN_RONG = '(min-width: 768px)'

/** PDF hoặc ảnh xem ngay trong trang. Điện thoại không mở được PDF nằm trong trang nên chỉ có nút mở riêng. */
function XemTep({ src, ten, laAnh = false }) {
  const [hong, setHong] = useState(false)
  const moRieng = (chu) => <a className="btn btn-secondary" href={src} target="_blank" rel="noreferrer"><ExternalLink size={16} />{chu}</a>
  if (hong) return <EmptyState icon={SearchX} title={`Không tải được ${ten.toLowerCase()}`} action={moRieng('Mở ở tab mới')} />
  if (laAnh) {
    return (
      <a href={src} target="_blank" rel="noreferrer" title="Mở ảnh gốc ở tab mới">
        <img className="bb-tep bb-tep--anh" src={src} alt={ten} onError={() => setHong(true)} />
      </a>
    )
  }
  return navigator.pdfViewerEnabled !== false && window.matchMedia(MAN_RONG).matches
    ? <iframe key={src} className="bb-tep" src={src} title={ten} />
    : <EmptyState icon={FileText} title={ten} text="Bấm để mở tệp PDF, xem và in." action={moRieng('Mở tệp PDF')} />
}

function ThongTin({ b }) {
  const aiLuc = (ai, luc) => luc && <>{ai}<div className="small muted num">{ngayGio(luc)}</div></>
  const dong = [
    ['Lý do huỷ', b.ly_do_huy],
    ['Người huỷ', aiLuc(b.nguoi_huy, b.huy_luc)],
    ['Công nhân', <><Link to={`/cong-nhan/${b.cong_nhan.id}`}>{b.cong_nhan.ten}</Link><div className="small muted num">{b.cong_nhan.ma}</div></>],
    ['Tổ đội', b.cong_nhan.to],
    ['Nhà thầu', b.cong_nhan.nha_thau],
    ['Lần thứ', b.lan_thu && `${b.lan_thu} (tính trong ${b.cua_so_ngay} ngày)`],
    ['Mức xử lý', MUC_XU_LY[b.muc_xu_ly]],
    ['Nội dung nhắc nhở', b.noi_dung],
    ['Ý kiến người lao động', b.y_kien_nguoi_lao_dong],
    ['Người chứng kiến', b.nguoi_chung_kien],
    ['Người lập', aiLuc(b.nguoi_lap, b.tao_luc)],
    ['Người chốt', aiLuc(b.nguoi_chot, b.chot_luc)],
    ['Người nhận bản ký', aiLuc(b.nguoi_nhan_ban_ky, b.ky_luc)],
  ].filter(([, v]) => v)
  return (
    <>
      <table className="kv mb-3"><tbody>{dong.map(([k, v]) => <tr key={k}><th>{k}</th><td className="vp-chu">{v}</td></tr>)}</tbody></table>
      <div className="form-group-title">Các vi phạm ({b.vi_pham.length})</div>
      <div className="bb-ds"><DanhSachViPham ds={b.vi_pham} /></div>
    </>
  )
}

/** Ô nhập của bản nháp. Vi phạm: gồm cả các vi phạm đúng khác của người này để thêm vào. */
function NhapForm({ b, form, dat }) {
  const tatCa = [...b.vi_pham, ...b.co_the_them].sort(moiTruoc)
  return (
    <>
      <div className="mb-3">
        <Link to={`/cong-nhan/${b.cong_nhan.id}`} style={{ fontSize: 16, fontWeight: 700 }}>{b.cong_nhan.ten}</Link>
        <div className="small muted num">{[b.cong_nhan.ma, b.cong_nhan.to, b.cong_nhan.nha_thau].filter(Boolean).join(' · ')}</div>
      </div>
      <div className="form-group-title">Vi phạm đưa vào biên bản ({form.ids.length})</div>
      <div className="bb-ds mb-3">
        <DanhSachViPham ds={tatCa} chon={form.ids}
          onDoi={(e, bat) => dat('ids', bat ? [...form.ids, e.id].sort((x, y) => x - y) : form.ids.filter((i) => i !== e.id))} />
      </div>
      <div className="mb-3"><LanThu ds={tatCa.filter((e) => form.ids.includes(e.id))} cuaSo={b.cua_so_ngay} /></div>
      {O_CHU.map(([k, nhan, dong, dai, goiY]) => (
        <Form.Group key={k} className="mb-3">
          <Form.Label htmlFor={`bb-${k}`}>{nhan} (không bắt buộc)</Form.Label>
          <Form.Control id={`bb-${k}`} {...(dong > 1 ? { as: 'textarea', rows: dong } : {})} maxLength={dai} value={form[k]} placeholder={goiY}
            onChange={(ev) => dat(k, ev.target.value)} />
        </Form.Group>
      ))}
    </>
  )
}

function ChiTiet({ id }) {
  const qc = useQueryClient()
  const { maxUploadMb } = useWebConfig()
  const oTep = useRef(null)
  const khoa = ['vi-pham', 'bien-ban', 'chi-tiet', id]
  const { data: b, error } = useQuery({
    queryKey: khoa, queryFn: () => layBienBan(id), staleTime: 0, refetchInterval: 60_000, retry: false, meta: { silent: true },
  })
  const [sua, setSua] = useState(null)      // phần đang sửa, chưa lưu: { goc: nội dung lúc bắt đầu sửa, moi }
  const [hoi, setHoi] = useState(null)      // hộp đang mở: 'chot' | 'huy' | { tep, url } (bản ký vừa chọn)
  const [xem, setXem] = useState('ban_ky')  // có bản ký thì mở bản ký trước
  useEffect(() => () => { if (hoi?.url) URL.revokeObjectURL(hoi.url) }, [hoi])

  // Mọi thao tác trả về biên bản mới. Lỗi (thường là người khác vừa đổi) thì tải lại để thấy bản mới, phần đang sửa vẫn còn.
  // daGui: nội dung vừa gửi lưu; đã gõ thêm trong lúc chờ thì phần gõ thêm vẫn là phần đang sửa.
  const gui = useMutation({
    mutationFn: ({ viec }) => viec(),
    meta: { silent: true },
    onSuccess: (moi, { xong, daGui }) => {
      qc.setQueryData(khoa, moi)
      setSua((s) => (s && daGui && !giong(s.moi, daGui) ? { goc: layForm(moi), moi: s.moi } : null))
      toast.success(xong(moi))
    },
    onSettled: () => qc.invalidateQueries({ queryKey: ['vi-pham'] }),
  })
  // Xong thì chỉ đóng đúng hộp vừa bấm: trong lúc chờ tải lại mà đã mở hộp khác (chọn bản đã ký) thì hộp đó không bị đóng theo.
  const guiRoiDong = (viec, xong) => gui.mutateAsync({ viec, xong }).catch((err) => toast.error(err.message)).then(() => setHoi((h) => (h === hoi ? null : h)))

  if (!b) {
    const ma = error?.response?.status
    return (
      <div className="page">
        <Card>{error ? <EmptyState icon={SearchX} title={ma === 404 || ma === 422 ? 'Không tìm thấy biên bản này' : error.message}
          action={<Link to="/vi-pham/bien-ban" className="btn btn-secondary"><ArrowLeft size={16} />Danh sách biên bản</Link>} /> : <Skeleton height={320} />}</Card>
      </div>
    )
  }

  const lam = (h) => b.hanh_dong.includes(h)
  const hienTai = layForm(b)
  const form = sua?.moi ?? hienTai
  const dat = (k, v) => setSua((s) => ({ goc: s?.goc ?? hienTai, moi: { ...(s?.moi ?? hienTai), [k]: v } }))
  const chuaLuu = !!sua && !giong(sua.moi, sua.goc)
  const nguoiKhacSua = chuaLuu && (!lam('sua') || !giong(sua.goc, hienTai))   // cả khi họ vừa chốt hoặc huỷ: bản nháp không còn sửa được

  const luu = () => {
    const { ids, ...chu } = form
    const body = { phien_ban: b.phien_ban, ...Object.fromEntries(Object.entries(chu).filter(([k, v]) => v !== hienTai[k])) }
    if (!giong(ids, hienTai.ids)) body.vi_pham_ids = ids
    gui.mutate({ viec: () => suaBienBan(id, body), xong: () => 'Đã lưu bản nháp', daGui: form }, { onError: (err) => toast.error(err.message) })
  }
  const luuBanKy = () => {
    const fd = new FormData()
    fd.append('file', hoi.tep)
    fd.append('phien_ban', b.phien_ban)
    guiRoiDong(() => taiBanKy(id, fd), () => 'Đã lưu bản đã ký')
  }
  const chonTep = (ev) => {
    const tep = ev.target.files?.[0]
    ev.target.value = ''   // chọn lại đúng tệp cũ vẫn nhận
    if (!tep) return
    if (tep.size > maxUploadMb * 1024 * 1024) { toast.error(`Tệp lớn hơn ${maxUploadMb} MB, hãy chọn tệp khác.`); return }
    setHoi({ tep, url: tep.type.startsWith('image/') ? URL.createObjectURL(tep) : null })
  }

  const nhap = b.trang_thai === 'nhap'
  const ten = b.so ? `Biên bản ${b.so}` : 'Bản nháp biên bản'
  const tepKy = b.ban_ky && xem === 'ban_ky'
  const src = tepKy ? b.ban_ky : b.pdf
  const viSaoChuaChot = b.chua_chot_duoc ?? (chuaLuu ? 'Lưu bản nháp trước, xem lại bản in rồi chốt.' : null)
  return (
    <div className="page">
      <div className="page-head">
        <div>
          <Link to="/vi-pham/bien-ban" className="btn btn-text btn-sm mb-2" style={{ marginLeft: -8 }}><ArrowLeft size={16} />Danh sách biên bản</Link>
          <h1 className="d-flex align-items-center flex-wrap gap-2">{ten}<StatusBadge map={TRANG_THAI_BIEN_BAN} value={b.trang_thai} /></h1>
        </div>
      </div>

      <div className={src ? 'bb-trang' : ''}>
        <Card title={lam('sua') ? 'Nội dung biên bản' : 'Thông tin biên bản'}>
          {lam('tai_ban_ky') && <div className="note info mb-3"><Info size={16} />In biên bản, lấy đủ chữ ký rồi tải bản đã ký lên (ảnh chụp hoặc tệp PDF).</div>}
          {lam('sua') ? <NhapForm b={b} form={form} dat={dat} /> : <ThongTin b={b} />}
          {nguoiKhacSua && (
            <div className="note warn mb-3" role="alert"><CircleAlert size={16} />
              <div>
                {lam('sua') ? 'Người khác vừa sửa bản nháp này nên chưa lưu được phần bạn đang sửa.'
                  : 'Người khác vừa chốt hoặc huỷ bản nháp này nên phần bạn đang sửa không lưu được.'}
                <div>
                  <Button size="sm" variant="secondary" className="mt-2" onClick={() => setSua(null)}><RotateCcw size={15} />Bỏ phần đang sửa, xem bản mới</Button>
                </div>
              </div>
            </div>
          )}
          {lam('chot') && viSaoChuaChot && !nguoiKhacSua && <div className="note neutral mb-3"><Info size={16} />{viSaoChuaChot}</div>}
          {b.hanh_dong.length > 0 && (
            <div className="bb-nut">
              <Button variant="secondary" disabled={gui.isPending} onClick={() => setHoi('huy')}><X size={16} />{nhap ? 'Huỷ bản nháp' : 'Huỷ biên bản'}</Button>
              {lam('sua') && (
                <Button variant="secondary" disabled={!chuaLuu || nguoiKhacSua || !chonHopLe(form.ids) || gui.isPending} onClick={luu}>
                  {gui.isPending && !hoi ? <Spinner size="sm" /> : <Save size={16} />}Lưu bản nháp
                </Button>
              )}
              {lam('chot') && <Button disabled={!!viSaoChuaChot || gui.isPending} onClick={() => setHoi('chot')}><FileCheck size={16} />Chốt để in</Button>}
              {lam('tai_ban_ky') && (
                <>
                  <Button disabled={gui.isPending} onClick={() => oTep.current?.click()} title={`JPG, PNG hoặc PDF, tối đa ${maxUploadMb} MB`}>
                    <Upload size={16} />Tải bản đã ký lên
                  </Button>
                  <input ref={oTep} type="file" accept="image/jpeg,image/png,application/pdf" hidden onChange={chonTep} aria-label="Bản đã ký" />
                </>
              )}
            </div>
          )}
        </Card>

        {src && (
          <section className="sg-card bb-xem">
            <div className="sg-card__head">
              {b.ban_ky ? (
                <Segmented ariaLabel="Xem bản đã ký hoặc bản in" value={xem} onChange={setXem}
                  options={[{ value: 'ban_ky', label: 'Bản đã ký' }, { value: 'pdf', label: 'Bản in' }]} />
              ) : <h2>Bản in</h2>}
              {!tepKy && nhap && chuaLuu && <span className="sub">Chưa có phần đang sửa</span>}
              <div className="end"><a className="btn btn-secondary btn-sm" href={src} target="_blank" rel="noreferrer">
                {b.trang_thai === 'cho_ky' ? <><Printer size={15} />Mở để in</> : <><ExternalLink size={15} />Mở ở tab mới</>}</a></div>
            </div>
            <XemTep key={src} src={src} ten={tepKy ? 'Bản đã ký' : 'Bản in'} laAnh={tepKy && b.loai_ban_ky !== 'pdf'} />
          </section>
        )}
      </div>

      <ConfirmModal show={hoi === 'chot'} title="Chốt biên bản để in?" confirmLabel="Chốt để in" loading={gui.isPending} onCancel={() => setHoi(null)}
        onConfirm={() => guiRoiDong(() => chotBienBan(id, b.phien_ban), (moi) => `Đã chốt biên bản ${moi.so}`)}
        message={<>{b.cong_nhan.ma} {b.cong_nhan.ten}, {b.vi_pham.length} vi phạm, lần thứ {b.lan_thu}: {MUC_XU_LY[b.muc_xu_ly]}.
          <br />Chốt xong biên bản có số và không sửa được nữa. Nếu sai thì phải huỷ rồi lập biên bản khác.</>} />
      {hoi?.tep && (
        <ConfirmModal show title="Lưu bản đã ký?" confirmLabel="Lưu bản đã ký" loading={gui.isPending} onCancel={() => setHoi(null)} onConfirm={luuBanKy}
          message={<>{hoi.url && <img className="bb-xem-truoc" src={hoi.url} alt="Bản đã ký vừa chọn" />}<span className="vp-chu">Tệp: {hoi.tep.name}</span>
            <br />Hãy chắc là đúng tệp và đủ chữ ký. Lưu xong thì không đổi tệp, không huỷ biên bản được nữa.</>} />
      )}
      {hoi === 'huy' && (   // chữ theo số biên bản, không theo trạng thái: huỷ xong, hộp còn mở chờ tải lại thì chữ không đổi
        <ReasonModal title={b.so ? `Huỷ biên bản ${b.so}?` : 'Huỷ bản nháp này?'} message={`${b.so ? `Số ${b.so} không dùng lại. ` : ''}Các vi phạm trong này lập được biên bản khác.`}
          placeholder="vd Chọn nhầm vi phạm" variant="danger" confirmLabel={b.so ? 'Huỷ biên bản' : 'Huỷ bản nháp'} cancelLabel="Đóng" onClose={() => setHoi(null)}
          onConfirm={(lyDo) => gui.mutateAsync({ viec: () => huyBienBan(id, b.phien_ban, lyDo), xong: () => (nhap ? 'Đã huỷ bản nháp' : 'Đã huỷ biên bản') })} />
      )}
    </div>
  )
}

/** Một biên bản: bản nháp thì sửa và chốt ở đây; đã chốt thì xem, in, tải bản ký lên. key: sang biên bản khác thì bỏ phần đang sửa của biên bản cũ. */
export default function BienBanChiTietPage() {
  const { id } = useParams()
  return <ChiTiet key={id} id={id} />
}
