import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { CircleAlert, ShieldCheck } from 'lucide-react'
import { layDanhSachViPham, layTrangThaiGiamSat, STREAM_GIAM_SAT_URL } from '../api/endpoints.js'
import { Card, EmptyState, LiveStream, PageHead, Skeleton } from '../components/common/ui.jsx'
import { DanhSachGon } from '../components/vipham/ViPhamChung.jsx'
import ViPhamDetailModal from '../components/vipham/ViPhamDetailModal.jsx'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { useGateEvents, useWsState } from '../lib/events.js'
import { soVN } from '../lib/format.js'
import { trangThaiGiamSat } from '../lib/labels.js'

const KHOA_TT = ['giam-sat-trang-thai']
const THU_LAI_MS = 2000
const CHAM = 3            // khung/giây: dưới mức này mũ, áo hay ra "chưa rõ" (docs/GIAM_SAT_PHONG_LAB.md, mục Tham số)
const SO_DONG = 50

/** Mỗi lần mở là một địa chỉ khác, để trình duyệt không dùng lại ảnh cuối của lần trước */
function LuongHinh({ onError }) {
  const [src] = useState(() => `${STREAM_GIAM_SAT_URL}?t=${Date.now()}`)
  return <LiveStream src={src} alt="Hình trực tiếp camera giám sát" onError={onError} />
}

/** Máy chủ vẽ sẵn khung người, tên, món thiếu; giám sát tắt hay mất camera thì máy chủ gửi ảnh thông báo. */
function HinhTrucTiep() {
  const mat = useWsState() === 'mat'      // mất máy chủ: gỡ hình, nếu không khung cuối đứng yên như hình thật; nối lại thì mở luồng mới
  const [lan, setLan] = useState(0)
  const hen = useRef(null)
  useEffect(() => () => clearTimeout(hen.current), [])
  const thuLai = () => {
    clearTimeout(hen.current)
    hen.current = setTimeout(() => setLan((n) => n + 1), THU_LAI_MS)
  }
  return (
    <div className="cam-view">
      <span className="cam-view__cho">{mat ? 'Mất kết nối tới máy chủ, đang kết nối lại…' : 'Đang chờ hình…'}</span>
      {!mat && <LuongHinh key={lan} onError={thuLai} />}
    </div>
  )
}

function TinhTrang() {
  const qc = useQueryClient()
  const ws = useWsState()
  const { data: st } = useQuery({
    queryKey: KHOA_TT, queryFn: layTrangThaiGiamSat, staleTime: 0, refetchInterval: 60_000, meta: { silent: true },
  })
  useGateEvents((ev) => {
    if (ev.loai === 'giam_sat_trang_thai') {
      qc.cancelQueries({ queryKey: KHOA_TT })    // câu trả lời hỏi từ trước mà tới sau thì đã cũ, không để đè lên tin này
      qc.setQueryData(KHOA_TT, (cu) => ({ ...cu, ...ev }))
    }
    if (ev.loai === 'noi_lai') qc.invalidateQueries({ queryKey: KHOA_TT })
  })
  const [cau, tone] = trangThaiGiamSat(st, ws)
  const chay = st?.trang_thai === 'dang_chay' && !st.mat_camera && ws !== 'mat'
  const canhBao = [
    chay && st.khung_giay != null && st.khung_giay < CHAM && 'Máy đang xử lý chậm, có thể không kết luận được ai thiếu mũ, áo.',
    st?.van_de?.includes('csdl') && 'Cơ sở dữ liệu đang lỗi, vi phạm mới có thể hiện chậm. Hệ thống tự thử lại.',
    st?.van_de?.includes('ghi_tep') && 'Chưa ghi được ảnh hoặc clip của một vi phạm, đang thử lại.',
  ].filter(Boolean)
  return (
    <Card title="Tình trạng">
      <div className={`note ${tone}`} role="status" style={{ fontWeight: 600 }}>{cau}</div>
      {chay && (
        <table className="kv mt-2">
          <tbody>
            <tr><th>Tốc độ xử lý</th><td>{st.khung_giay == null ? 'Đang đo' : `${soVN(st.khung_giay, 1)} khung/giây`}</td></tr>
            <tr><th>Số người trong hình</th><td>{st.so_nguoi}</td></tr>
          </tbody>
        </table>
      )}
      {canhBao.map((c) => <div key={c} className="note warn mt-2"><CircleAlert size={16} />{c}</div>)}
    </Card>
  )
}

function ViPhamHomNay({ onOpen }) {
  const { today } = useWebConfig()
  const query = { ngay: today, so_dong: SO_DONG }
  const { data, isLoading } = useQuery({
    queryKey: ['vi-pham', query], queryFn: () => layDanhSachViPham(query), staleTime: 0, refetchInterval: 60_000,
  })
  return (
    <Card flush title="Vi phạm hôm nay" sub={data ? String(data.tong - (data.so_bao_nham ?? 0)) : ''} end={<Link to="/vi-pham" className="btn btn-text btn-sm">Xem tất cả</Link>}>
      {isLoading ? <div className="sg-card__body"><Skeleton height={54} /><Skeleton height={54} style={{ marginTop: 12 }} /></div>
        : !data?.ds.length ? <EmptyState icon={ShieldCheck} title="Hôm nay chưa có vi phạm nào" text="Vi phạm mới sẽ tự hiện ở đây." />
          : <div className="vp-list"><DanhSachGon ds={data.ds} onOpen={(e) => onOpen(e.id)} /></div>}
    </Card>
  )
}

/** Giám sát phòng lab (DA5): hình trực tiếp, tình trạng, vi phạm hôm nay. */
export default function GiamSatPage() {
  const [id, setId] = useState(null)
  return (
    <div className="page">
      <PageHead title="Giám sát" sub="Camera phòng lab, cập nhật trực tiếp" />
      <div className="grid grid-2-1 start">
        <Card flush title="Hình trực tiếp" className="cam-card"
          end={<div className="legend"><span><i style={{ background: '#00C800' }} />Đủ mũ, áo</span><span><i style={{ background: '#FF0000' }} />Thiếu</span><span><i style={{ background: '#828282' }} />Chưa rõ</span></div>}>
          <HinhTrucTiep />
        </Card>
        <div className="stack">
          <TinhTrang />
          <ViPhamHomNay onOpen={setId} />
        </div>
      </div>
      <ViPhamDetailModal id={id} onHide={() => setId(null)} />
    </div>
  )
}
