import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button, Modal } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import { FileText, ImageOff, Info, SearchX } from 'lucide-react'
import { layChiTietViPham } from '../../api/endpoints.js'
import { gio, khoangThoiGian, ngay, ngayGio, thuNgay } from '../../lib/format.js'
import {
  CHUA_RO, DO_BAO_HO, DO_BAO_HO_TEN, KHONG_CO_ANH, KHONG_CO_CLIP, TRANG_THAI_BIEN_BAN, VI_SAO_KET_THUC, XAC_MINH, laGhiTay, moTaViPham,
} from '../../lib/labels.js'
import { Q, useQuyen } from '../../lib/quyen.js'
import { EmptyState, Pill, Segmented, Skeleton, StatusBadge } from '../common/ui.jsx'
import { LinkBienBan } from './BienBanChung.jsx'
import LapBienBanModal from './LapBienBanModal.jsx'
import { gioViPham } from './ViPhamChung.jsx'
import { useXacMinh } from './XacMinh.jsx'

/** Gỡ khỏi trang phải bỏ src rồi load(): nếu không, trình duyệt vẫn tải tiếp clip sau khi đã đóng chi tiết. */
function Clip({ src, onError }) {
  const ref = useRef(null)
  useEffect(() => {
    const v = ref.current
    v.src = src
    v.play().catch(() => { /* trình duyệt không cho tự phát, hoặc vừa đóng: người xem bấm nút phát */ })
    return () => { v.pause(); v.removeAttribute('src'); v.load() }
  }, [src])
  return <video ref={ref} className="vp-media__chinh" controls muted playsInline onError={onError} />
}

function AnhVaClip({ e }) {
  const [chon, setChon] = useState('anh')
  const [loi, setLoi] = useState({})
  const xem = e.clip && (chon === 'clip' || !e.anh) ? 'clip' : 'anh'
  const vi = loi[xem] ? (xem === 'clip' ? 'Không phát được clip này.' : 'Không tải được ảnh.')
    : !e.anh && xem === 'anh' ? KHONG_CO_ANH[e.ly_do_khong_anh] : null
  const hong = () => setLoi((x) => ({ ...x, [xem]: true }))
  return (
    <div className="vp-media">
      {e.anh && e.clip && (
        <Segmented ariaLabel="Xem ảnh hoặc clip" value={xem} onChange={setChon}
          options={[{ value: 'anh', label: 'Ảnh' }, { value: 'clip', label: 'Clip' }]} />
      )}
      {vi ? <div className="vp-media__chinh vp-media__trong"><ImageOff size={28} strokeWidth={1.5} />{vi}</div>
        : xem === 'clip' ? <Clip src={e.clip} onError={hong} />
          : <a href={e.anh} target="_blank" rel="noreferrer" title="Mở ảnh gốc ở tab mới"><img className="vp-media__chinh" src={e.anh} alt="Ảnh minh chứng" onError={hong} /></a>}
      {!e.clip && <div className="note neutral"><Info size={16} />{KHONG_CO_CLIP[e.ly_do_khong_clip]}</div>}
      {!e.anh && e.clip && <div className="note neutral"><Info size={16} />{KHONG_CO_ANH[e.ly_do_khong_anh]}</div>}
      {e.anh && e.da_sua_nguoi && (
        <div className="note neutral"><Info size={16} />Người vi phạm đã được sửa khi xác minh, tên in trên ảnh là kết quả cũ của camera.</div>
      )}
    </div>
  )
}

/** Chỉ có ở vi phạm thiếu đồ */
function MonVaLapLai({ e }) {
  return (
    <>
      <div className="form-group-title">Thời gian từng món</div>
      <table className="sg-table mb-3">
        <thead><tr><th>Món thiếu</th><th>Từ</th><th>Đến</th></tr></thead>
        <tbody>
          {Object.entries(e.mon).map(([k, m]) => (
            <tr key={k}>
              <td>{DO_BAO_HO_TEN[k] ?? k}</td>
              <td className="num">{gio(m.bat_dau_luc, true)}</td>
              <td className="num">{m.ket_thuc_luc ? gio(m.ket_thuc_luc, true) : 'Còn thiếu'}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="form-group-title">Các lần lặp lại</div>
      {e.lap_lai.length ? (
        <ul className="vp-lap">
          {e.lap_lai.map((x) => <li key={`${x.luc}-${x.mon}`}><span className="num">{gio(x.luc, true)}</span> lại thiếu {DO_BAO_HO[x.mon] ?? x.mon}</li>)}
        </ul>
      ) : <div className="small muted">Không có. Nếu người này lại thiếu cùng món trong thời gian ngắn thì ghi thêm vào đây.</div>}
    </>
  )
}

const NguoiVaLuc = ({ ai, luc }) => <>{ai}<div className="small muted num">{ngayGio(luc)}</div></>

function ThongTin({ e }) {
  const dong = [
    ['Trạng thái', <StatusBadge map={XAC_MINH} value={e.trang_thai} />],
    ['Biên bản', e.bien_ban && (
      <span className="d-inline-flex align-items-center flex-wrap gap-2">
        <LinkBienBan b={e.bien_ban} />{e.bien_ban.so && <StatusBadge map={TRANG_THAI_BIEN_BAN} value={e.bien_ban.trang_thai} />}
      </span>
    )],
    // ghi bằng tay là đúng ngay, nên chỉ hiện dòng này khi có người xử lý lại sau đó
    ['Người xác minh', e.xac_minh_luc && e.xac_minh_luc !== e.ghi_luc && <NguoiVaLuc ai={e.nguoi_xac_minh} luc={e.xac_minh_luc} />],
    [e.trang_thai === 'bao_nham' ? 'Lý do báo nhầm' : 'Lý do mở lại', e.ly_do_xac_minh],
    ...(laGhiTay(e) ? [
      ['Lúc vi phạm', gioViPham(e)],
      ['Mô tả', e.mo_ta],
      ['Người ghi', <NguoiVaLuc ai={e.nguoi_ghi} luc={e.ghi_luc} />],
    ] : [
      ['Bắt đầu', gio(e.bat_dau_luc, true)],
      ['Kết thúc', e.dang_mo ? <Pill tone="bad">Đang diễn ra</Pill> : gio(e.ket_thuc_luc, true)],
      ['Kéo dài', e.dang_mo ? '' : khoangThoiGian(e.bat_dau_luc, e.ket_thuc_luc)],
      ['Vì sao kết thúc', e.dang_mo ? '' : VI_SAO_KET_THUC[e.ly_do_dong]],
      ['Camera', e.camera?.ten],
    ]),
  ].filter(([, v]) => v)
  return (
    <div style={{ minWidth: 0 }}>
      <div className="mb-3">
        <div style={{ fontSize: 18, fontWeight: 700 }}>
          {e.cong_nhan ? <Link to={`/cong-nhan/${e.cong_nhan.id}`}>{e.cong_nhan.ten}</Link> : CHUA_RO}
        </div>
        <div className="muted num mono-meta">{[e.cong_nhan?.ma, thuNgay(e.bat_dau_luc)].filter(Boolean).join(' · ')}</div>
        <div className="text-bad mt-1" style={{ fontWeight: 600 }}>{moTaViPham(e.loai, e.mon_thieu, e.loai_ghi_tay)}</div>
      </div>
      {!e.cong_nhan && e.hanh_dong?.includes('sua_nguoi') && (
        <div className="note info mb-3"><Info size={16} />
          Biết là ai thì bấm Sửa người để chọn đúng công nhân.{e.trang_thai === 'dung' && ' Rõ là ai mới lập được biên bản.'}
        </div>
      )}
      {e.loai === 'nguoi_la' && e.ly_do_dong !== 'nhan_ra_cong_nhan' && (
        <div className="note neutral mb-3"><Info size={16} />Không có trong danh sách nhận diện. Có thể là công nhân chưa đăng ký khuôn mặt.</div>
      )}
      <table className="kv mb-3"><tbody>{dong.map(([k, v]) => <tr key={k}><th>{k}</th><td className="vp-chu">{v}</td></tr>)}</tbody></table>

      {Object.keys(e.mon).length > 0 && <MonVaLapLai e={e} />}
    </div>
  )
}

/** Chi tiết một vi phạm: ảnh, clip, thời gian từng món, các lần lặp; người xác minh được thì có nút xác minh, lập biên bản. */
export default function ViPhamDetailModal({ id, onHide }) {
  const { data: e, error } = useQuery({
    queryKey: ['vi-pham', 'chi-tiet', id], queryFn: () => layChiTietViPham(id), enabled: !!id,
    staleTime: 0, refetchInterval: 60_000, retry: false, meta: { silent: true },
  })
  const xacMinh = useXacMinh()
  const [lap, setLap] = useState(null)   // id vi phạm đang mở hộp Lập biên bản
  useEffect(() => setLap(null), [id])
  const lapDuoc = useQuyen()(Q.VI_PHAM_XAC_MINH) && e?.trang_thai === 'dung' && !!e.cong_nhan && !e.bien_ban
  const khongCo = error?.response?.status === 404 || error?.response?.status === 422
  return (<>
    <Modal show={!!id} onHide={onHide} size="xl" centered scrollable>
      <Modal.Header closeButton>
        <Modal.Title>{e && !error ? `Vi phạm lúc ${gioViPham(e)}, ${ngay(e.bat_dau_luc)}` : 'Vi phạm'}</Modal.Title>
      </Modal.Header>
      <Modal.Body>
        {error ? <EmptyState icon={SearchX} title={khongCo ? 'Không tìm thấy vi phạm này' : 'Không mở được vi phạm này'}
          text={khongCo ? 'Có thể nó đã được gộp vào một vi phạm khác của cùng người.' : error.message} />
          : !e ? <div className="vp-detail"><Skeleton height={320} /><div><Skeleton height={20} /><Skeleton height={20} style={{ marginTop: 14 }} /></div></div>
            : <div className="vp-detail" key={e.id}><AnhVaClip e={e} /><ThongTin e={e} /></div>}
      </Modal.Body>
      {!error && (e?.hanh_dong?.length > 0 || lapDuoc) && (
        <Modal.Footer>
          {xacMinh.nut([e])}
          {lapDuoc && <Button onClick={() => setLap(e.id)}><FileText size={16} />Lập biên bản</Button>}
        </Modal.Footer>
      )}
    </Modal>
    {xacMinh.hop}
    {lap && <LapBienBanModal viPhamId={lap} onClose={() => setLap(null)} />}
  </>)
}
