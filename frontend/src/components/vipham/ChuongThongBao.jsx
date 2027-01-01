import { forwardRef, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Dropdown } from 'react-bootstrap'
import { Bell, CircleAlert, FileText, TriangleAlert } from 'lucide-react'
import { docHetThongBao, docThongBao, layThongBao } from '../../api/endpoints.js'
import { ngayGio } from '../../lib/format.js'
import { TRANG_THAI_BIEN_BAN } from '../../lib/labels.js'
import { Q, useQuyen } from '../../lib/quyen.js'
import { EmptyState, Skeleton, StatusBadge } from '../common/ui.jsx'

/**
 * Chuông trên thanh trên (DA6 bước 4): thông báo của chính người đang đăng nhập, máy chủ lưu lại nên đăng nhập sau vẫn còn.
 * Khác thông báo nổi (ThongBaoViPham.jsx) là cái chỉ hiện lúc đang mở trang.
 * Khoá ['vi-pham', ...] nên tự tải lại khi có tin vi phạm từ WebSocket. Mất WebSocket thì vẫn hỏi lại mỗi phút.
 */
const KHOA = ['vi-pham', 'thong-bao']
const MOI_LAN = 20
const TRANG_VI_PHAM = /^\/vi-pham(\/\d+)?$/

const NutChuong = forwardRef(function NutChuong({ id, onClick, so, 'aria-expanded': mo }, ref) {
  return (
    <button ref={ref} id={id} type="button" className="chuong-nut" aria-expanded={mo} aria-label={so ? `Thông báo, ${so} chưa đọc` : 'Thông báo'}
      title="Thông báo" onClick={onClick}>
      <Bell size={17} strokeWidth={1.5} />
      {so > 0 && <span className="chuong-nut__so num">{so > 99 ? '99+' : so}</span>}
    </button>
  )
})

export default function ChuongThongBao() {
  const qc = useQueryClient()
  const navigate = useNavigate()
  const xacMinh = useQuyen()(Q.VI_PHAM_XAC_MINH)
  const [mo, setMo] = useState(false)
  const [soDong, setSoDong] = useState(MOI_LAN)
  const nut = useRef(null)
  const { data, isPending, isError, isPlaceholderData } = useQuery({
    queryKey: [...KHOA, soDong], queryFn: () => layThongBao(soDong), staleTime: 0, refetchInterval: 60_000, placeholderData: keepPreviousData,
    meta: { silent: true },
  })
  const taiLai = { onSettled: () => qc.invalidateQueries({ queryKey: KHOA }) }
  const doc = useMutation({ mutationFn: docThongBao, meta: { silent: true }, ...taiLai })
  const docHet = useMutation({ mutationFn: docHetThongBao, ...taiLai })
  const { chua_doc: chuaDoc = 0, tong = 0, ds = [] } = data ?? {}

  const doiMo = (x) => {
    setMo(x)
    if (!x) setSoDong(MOI_LAN)
  }
  useEffect(() => {
    if (!mo) return undefined
    // Dropdown chỉ nghe Esc khi con trỏ bàn phím còn ở trong nó, mà nút vừa bấm có thể biến mất (không còn tin chưa đọc, đã xem hết)
    const esc = (e) => { if (e.key === 'Escape') { doiMo(false); nut.current?.focus() } }
    document.addEventListener('keydown', esc)
    return () => document.removeEventListener('keydown', esc)
  }, [mo])
  const moThongBao = (tb) => {
    if (!tb.da_doc) doc.mutate(tb.id)
    doiMo(false)
    const { pathname, search } = window.location   // đang ở danh sách vi phạm thì giữ bộ lọc, như thông báo nổi
    navigate({ pathname: tb.duong_dan, search: [pathname, tb.duong_dan].every((x) => TRANG_VI_PHAM.test(x)) ? search : '' })
  }

  return (
    <Dropdown align="end" autoClose="outside" show={mo} onToggle={doiMo}>
      <Dropdown.Toggle as={NutChuong} ref={nut} so={chuaDoc} />
      <Dropdown.Menu className="chuong">
        <div className="chuong__dau">
          <b>Thông báo</b>
          {chuaDoc > 0 && (
            <Button variant="text" size="sm" onClick={() => docHet.mutate(ds[0].id)}>Đánh dấu tất cả đã đọc</Button>
          )}
        </div>
        <div className="chuong__ds">
          {isPending && <div className="p-3"><Skeleton height={40} /></div>}
          {isError && !data && <EmptyState icon={CircleAlert} title="Chưa tải được thông báo" text="Hệ thống sẽ tự thử lại." />}
          {data && ds.length === 0 && (
            <EmptyState icon={Bell} title="Chưa có thông báo nào"
              text={xacMinh ? 'Vi phạm mới do camera phát hiện sẽ hiện ở đây.' : 'Biên bản của người vi phạm nhiều lần sẽ hiện ở đây.'} />
          )}
          {ds.map((tb) => {
            const Icon = tb.loai === 'bien_ban' ? FileText : TriangleAlert
            return (
              <Dropdown.Item as="button" type="button" key={tb.id} className={`chuong__dong ${tb.da_doc ? '' : 'moi'}`} onClick={() => moThongBao(tb)}>
                <Icon size={16} />
                <span className="chuong__chu">
                  <span className="chuong__ten">{tb.tieu_de}{tb.da_huy && <StatusBadge map={TRANG_THAI_BIEN_BAN} value="huy" />}</span>
                  <span className="chuong__nd">{tb.noi_dung}</span>
                  <span className="chuong__luc num">{ngayGio(tb.luc)}{!tb.da_doc && <span className="visually-hidden">, chưa đọc</span>}</span>
                </span>
              </Dropdown.Item>
            )
          })}
          {/* máy chủ có giới hạn số dòng mỗi lần: trả về ít hơn số đã xin là hết, không còn gì để tải thêm */}
          {ds.length < tong && (ds.length >= soDong || isPlaceholderData) && (
            <Button variant="text" size="sm" className="chuong__them" onClick={() => { if (!isPlaceholderData) setSoDong(soDong + MOI_LAN) }}>Xem thêm</Button>
          )}
        </div>
      </Dropdown.Menu>
    </Dropdown>
  )
}
