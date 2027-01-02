import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button, Form, Modal, Spinner } from 'react-bootstrap'
import { useSearchParams } from 'react-router-dom'
import { CalendarCheck, CalendarOff, CircleAlert, CloudRain, Plus, Trash2, TriangleAlert } from 'lucide-react'
import {
  layDanhSachToDoi, layNgayLe, layNgayNgungViec, taoNgayLeCoDinh, themNgayLe, themNgayNgungViec, xoaNgayLe, xoaNgayNgungViec,
} from '../api/endpoints.js'
import { HoiLai } from '../components/common/ConfirmModal.jsx'
import { ChonKy, EmptyRow, PageHead, SkeletonRows, Tabs } from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { doiThang, ngay, ngayGio, thuNgay } from '../lib/format.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { toast } from '../lib/toast.js'

const DA_QUA = 'Ngày này đã qua nên trạng thái của ngày đó trên bảng công sẽ đổi.'
const nhacDaQua = (cau) => <div className="note warn mt-3"><TriangleAlert size={17} strokeWidth={1.5} />{cau}</div>

/** "Thứ Sáu, 01/01/2027" trong bảng; màn hẹp thì ngày xuống dòng dưới */
function ThuNgay({ iso }) {
  const [thu, d] = thuNgay(iso).split(', ')
  return <><span className="nowrap">{thu},</span> <span className="nowrap">{d}</span></>
}

/** Khung cửa sổ thêm ngày lễ, ngày ngừng việc: luu() trả Promise, sai thì ném Error; lỗi hiện trong cửa sổ */
function CuaSoThem({ title, luu, onClose, children }) {
  const save = useMutation({ mutationFn: luu, meta: { silent: true }, onSuccess: onClose })
  return (
    <Modal show onHide={onClose} centered backdrop="static">
      <Form onSubmit={(e) => { e.preventDefault(); save.mutate() }} noValidate>
        <Modal.Header closeButton><Modal.Title>{title}</Modal.Title></Modal.Header>
        <Modal.Body>
          {children}
          {save.error && <div className="note bad mt-3"><CircleAlert size={17} strokeWidth={1.5} /><div>{save.error.message}</div></div>}
        </Modal.Body>
        <Modal.Footer>
          <Button variant="secondary" onClick={onClose} disabled={save.isPending}>Huỷ</Button>
          <Button type="submit" disabled={save.isPending}>{save.isPending && <Spinner size="sm" />}Thêm</Button>
        </Modal.Footer>
      </Form>
    </Modal>
  )
}

function ThemNgayLeModal({ today, lamThem, onClose }) {
  const [tu, setTu] = useState('')
  const [den, setDen] = useState('')
  const [ten, setTen] = useState('')
  const luu = async () => {
    if (!tu) throw new Error('Chọn ngày lễ.')
    if (!ten.trim()) throw new Error('Nhập tên ngày lễ.')
    await lamThem({ tu_ngay: tu, den_ngay: den || null, ten: ten.trim() })
  }
  return (
    <CuaSoThem title="Thêm ngày lễ" luu={luu} onClose={onClose}>
      <Form.Group className="mb-3"><Form.Label htmlFor="l-ten">Tên ngày lễ</Form.Label>
        <Form.Control id="l-ten" maxLength={100} value={ten} onChange={(e) => setTen(e.target.value)} placeholder="vd Tết Âm lịch" autoFocus /></Form.Group>
      <div className="row g-3">
        <div className="col-sm-6"><Form.Label htmlFor="l-tu">Từ ngày</Form.Label>
          <Form.Control id="l-tu" type="date" value={tu} onChange={(e) => setTu(e.target.value)} /></div>
        <div className="col-sm-6"><Form.Label htmlFor="l-den">Đến ngày (trống = một ngày)</Form.Label>
          <Form.Control id="l-den" type="date" value={den} min={tu || undefined} onChange={(e) => setDen(e.target.value)} /></div>
      </div>
      {tu && tu < today && nhacDaQua(den > tu ? 'Khoảng này có ngày đã qua, trạng thái của những ngày đó trên bảng công sẽ đổi.' : DA_QUA)}
    </CuaSoThem>
  )
}

function NgayLeTab() {
  const { today } = useWebConfig()
  const suaDuoc = useQuyen()(Q.CAU_HINH)
  const lamMoi = useLamMoiCong()
  const namNay = Number(today.slice(0, 4))
  const [nam, setNam] = useState(namNay)
  const [them, setThem] = useState(false)
  const [hoi, setHoi] = useState(null)   // props của HoiLai
  const { data, isLoading } = useQuery({ queryKey: ['ngay-le', nam], queryFn: () => layNgayLe(nam) })
  const chay = useMutation({ mutationFn: (viec) => viec() })   // việc không cần hỏi lại; lỗi hiện thành thông báo
  const soCot = suaDuoc ? 3 : 2

  const lamThem = async (body) => {
    const { ds } = await themNgayLe(body)
    toast.success(ds.length > 1 ? `Đã thêm ${ds.length} ngày: ${ds[0].ten}` : `Đã thêm ${ds[0].ten}, ${ngay(ds[0].ngay)}`)
    setNam(Number(ds[0].ngay.slice(0, 4)))
    lamMoi()
  }
  const themNghiBu = (g) => {
    const lam = () => lamThem({ tu_ngay: g.ngay, ten: g.ten })
    if (g.ngay >= today) chay.mutate(lam)
    else setHoi({ title: `Thêm ${g.ten} (${thuNgay(g.ngay)})?`, message: DA_QUA, nut: 'Thêm', variant: 'primary', lam })
  }
  const themCoDinh = () => {
    const lam = async () => {
      const { ds } = await taoNgayLeCoDinh(nam)
      toast.success(ds.length ? `Đã thêm ${ds.length} ngày lễ cố định của năm ${nam}` : `Năm ${nam} đã có đủ các ngày lễ cố định`)
      lamMoi()
    }
    if (nam > namNay) chay.mutate(lam)
    else setHoi({ title: `Thêm các ngày lễ cố định của năm ${nam}?`, nut: 'Thêm', variant: 'primary', lam,
      message: 'Chỉ thêm những ngày lễ dương lịch còn thiếu. Ngày nào đã qua thì trạng thái của ngày đó trên bảng công sẽ đổi.' })
  }
  const xoa = (x) => setHoi({
    title: `Xoá ngày lễ ${x.ten} (${thuNgay(x.ngay)})?`, nut: 'Xoá',
    message: x.ngay < today ? `${DA_QUA} Người không đi làm hôm đó có thể thành vắng.` : 'Ngày này sẽ tính như ngày làm việc bình thường.',
    lam: async () => { await xoaNgayLe(x.id); toast.success(`Đã xoá ${x.ten}, ${ngay(x.ngay)}`); lamMoi() },
  })

  return (
    <>
      <div className="filters">
        <ChonKy ky="Năm" onLui={() => setNam(nam - 1)} onToi={() => setNam(nam + 1)}>Năm {nam}</ChonKy>
        <Button variant="secondary" onClick={() => setNam(namNay)} disabled={nam === namNay}>Năm nay</Button>
        {suaDuoc && (
          <div className="d-flex gap-2 flex-wrap ms-sm-auto">
            <Button variant="secondary" onClick={themCoDinh} disabled={!data || chay.isPending}><CalendarCheck size={16} />Thêm các ngày cố định</Button>
            <Button onClick={() => setThem(true)}><Plus size={16} />Thêm ngày lễ</Button>
          </div>
        )}
      </div>
      {(data?.con_thieu.length > 0 || data?.goi_y_nghi_bu.length > 0) && (
        <div className="d-flex flex-column gap-2 p-3">
          {data.con_thieu.length > 0 && (
            <div className="note warn"><TriangleAlert size={17} strokeWidth={1.5} />
              <div>Năm {nam} chưa có: {data.con_thieu.join('; ')}. Các ngày này đổi theo năm nên phải nhập tay, theo thông báo nghỉ lễ của năm đó.</div></div>
          )}
          {data.goi_y_nghi_bu.map((g) => (
            <div key={g.ngay_le} className="note info align-items-center flex-wrap">
              <span style={{ flex: '1 1 260px' }}>{g.ten_le} ({thuNgay(g.ngay_le)}) trùng ngày nghỉ hằng tuần. Nghỉ bù: <b>{thuNgay(g.ngay)}</b></span>
              {suaDuoc && <Button size="sm" variant="secondary" onClick={() => themNghiBu(g)} disabled={chay.isPending}><Plus size={15} />Thêm</Button>}
            </div>
          ))}
        </div>
      )}
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Ngày</th><th>Tên ngày lễ</th>{suaDuoc && <th className="shrink" />}</tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={soCot} rows={4} />
              : !data?.ds.length ? <EmptyRow colSpan={soCot} icon={CalendarOff} title={`Năm ${nam} chưa có ngày lễ nào`} />
                : data.ds.map((x) => (
                  <tr key={x.id}>
                    <td className="num" style={{ fontWeight: 600 }}><ThuNgay iso={x.ngay} /></td>
                    <td>{x.ten}</td>
                    {suaDuoc && <td className="shrink"><Button size="sm" variant="secondary" onClick={() => xoa(x)} aria-label={`Xoá ${x.ten} ${ngay(x.ngay)}`}><Trash2 size={15} />Xoá</Button></td>}
                  </tr>
                ))}
          </tbody>
        </table>
      </div>
      <div className="sg-card__foot"><span>Ngày lễ không đi làm thì hiện là nghỉ lễ, không tính vắng. Có đi làm thì vẫn tính công và đánh dấu làm ngày lễ.
        {!suaDuoc && ' Danh sách ngày lễ do quản trị nhập.'}</span></div>
      {them && <ThemNgayLeModal today={today} lamThem={lamThem} onClose={() => setThem(false)} />}
      {hoi && <HoiLai {...hoi} onClose={() => setHoi(null)} />}
    </>
  )
}

function ThemNgungViecModal({ macDinh, today, onClose, onXong }) {
  const [d, setD] = useState(macDinh)
  const [to, setTo] = useState('')
  const [lyDo, setLyDo] = useState('')
  const { data: teams } = useQuery({ queryKey: ['to-doi'], queryFn: layDanhSachToDoi, staleTime: 60_000 })
  const luu = async () => {
    if (!d) throw new Error('Chọn ngày ngừng việc.')
    if (!lyDo.trim()) throw new Error('Nhập lý do ngừng việc.')
    onXong(await themNgayNgungViec({ ngay: d, team_id: to ? Number(to) : null, ly_do: lyDo.trim() }))
  }
  return (
    <CuaSoThem title="Thêm ngày ngừng việc" luu={luu} onClose={onClose}>
      <div className="row g-3 mb-3">
        <div className="col-sm-6"><Form.Label htmlFor="n-ngay">Ngày</Form.Label>
          <Form.Control id="n-ngay" type="date" value={d} onChange={(e) => setD(e.target.value)} /></div>
        <div className="col-sm-6"><Form.Label htmlFor="n-to">Áp dụng cho</Form.Label>
          <Form.Select id="n-to" value={to} onChange={(e) => setTo(e.target.value)}>
            <option value="">Cả công trường</option>
            {(teams?.ds ?? []).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </Form.Select></div>
      </div>
      <Form.Label htmlFor="n-ly-do">Lý do</Form.Label>
      <Form.Control id="n-ly-do" maxLength={200} value={lyDo} onChange={(e) => setLyDo(e.target.value)} placeholder="vd Mưa bão, chờ vật tư" autoFocus />
      {d && d < today && nhacDaQua(DA_QUA)}
    </CuaSoThem>
  )
}

function NgungViecTab() {
  const { today } = useWebConfig()
  const suaDuoc = useQuyen()(Q.CHAM_CONG_SUA)
  const lamMoi = useLamMoiCong()
  const thangNay = today.slice(0, 7)
  const [thang, setThang] = useState(thangNay)
  const [them, setThem] = useState(false)
  const [hoi, setHoi] = useState(null)
  const { data, isLoading } = useQuery({ queryKey: ['ngay-ngung-viec', thang], queryFn: () => layNgayNgungViec(thang) })
  const [y, m] = thang.split('-')
  const soCot = suaDuoc ? 5 : 4
  const choAi = (x) => x.ten_to ?? 'Cả công trường'

  const xoa = (x) => setHoi({
    title: `Xoá ngày ngừng việc ${thuNgay(x.ngay)}?`, nut: 'Xoá',
    message: <>{choAi(x)}: {x.ly_do}. {x.ngay < today ? `${DA_QUA} Người không đi làm hôm đó có thể thành vắng.` : 'Ngày này sẽ tính như ngày làm việc bình thường.'}</>,
    lam: async () => { await xoaNgayNgungViec(x.id); toast.success(`Đã xoá ngày ngừng việc ${ngay(x.ngay)}`); lamMoi() },
  })
  const daThem = (x) => { toast.success(`Đã thêm ngày ngừng việc ${ngay(x.ngay)}, ${choAi(x).toLowerCase()}`); setThang(x.ngay.slice(0, 7)); lamMoi() }

  return (
    <>
      <div className="filters">
        <ChonKy ky="Tháng" onLui={() => setThang(doiThang(thang, -1))} onToi={() => setThang(doiThang(thang, 1))}>Tháng {Number(m)}/{y}</ChonKy>
        <Button variant="secondary" onClick={() => setThang(thangNay)} disabled={thang === thangNay}>Tháng này</Button>
        {suaDuoc && <Button className="ms-sm-auto" onClick={() => setThem(true)}><Plus size={16} />Thêm ngày ngừng việc</Button>}
      </div>
      <div className="table-wrap no-max">
        <table className="sg-table">
          <thead><tr><th>Ngày</th><th>Áp dụng cho</th><th>Lý do</th><th>Người nhập</th>{suaDuoc && <th className="shrink" />}</tr></thead>
          <tbody>
            {isLoading ? <SkeletonRows cols={soCot} rows={3} />
              : !data?.ds.length ? <EmptyRow colSpan={soCot} icon={CloudRain} title={`Tháng ${Number(m)}/${y} không có ngày ngừng việc`} />
                : data.ds.map((x) => (
                  <tr key={x.id}>
                    <td className="num" style={{ fontWeight: 600 }}><ThuNgay iso={x.ngay} /></td>
                    <td className="nowrap">{choAi(x)}</td>
                    <td>{x.ly_do}</td>
                    <td className="nowrap">{x.nguoi_tao}<div className="small muted num">{ngayGio(x.tao_luc)}</div></td>
                    {suaDuoc && <td className="shrink"><Button size="sm" variant="secondary" onClick={() => xoa(x)} aria-label={`Xoá ngày ngừng việc ${ngay(x.ngay)}`}><Trash2 size={15} />Xoá</Button></td>}
                  </tr>
                ))}
          </tbody>
        </table>
      </div>
      <div className="sg-card__foot"><span>Ngày ngừng việc không đi làm thì không tính vắng, ngày công 0. Ai có đi làm vẫn tính công như thường.</span></div>
      {them && <ThemNgungViecModal macDinh={thang === thangNay ? today : `${thang}-01`} today={today} onClose={() => setThem(false)} onXong={daThem} />}
      {hoi && <HoiLai {...hoi} onClose={() => setHoi(null)} />}
    </>
  )
}

/** Lễ, ngừng việc (DA7): ngày lễ (quản trị sửa, nhân sự xem) và ngày ngừng việc của cả công trường hoặc một tổ. Các ngày này không đi làm thì không tính vắng. */
export default function NgayNghiPage() {
  const [params, setParams] = useSearchParams()
  const the = params.get('the') === 'ngung-viec' ? 'ngung-viec' : 'ngay-le'
  return (
    <div className="page">
      <PageHead title="Lễ, ngừng việc" sub="Ngày lễ, ngày ngừng việc: ai không đi làm thì không tính vắng" />
      <section className="sg-card">
        <Tabs active={the} onChange={(k) => setParams(k === 'ngay-le' ? {} : { the: k }, { replace: true })}
          tabs={[{ key: 'ngay-le', label: 'Ngày lễ', icon: CalendarOff }, { key: 'ngung-viec', label: 'Ngừng việc', icon: CloudRain }]} />
        {the === 'ngay-le' ? <NgayLeTab /> : <NgungViecTab />}
      </section>
    </div>
  )
}
