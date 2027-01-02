import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { FileText, Info, ShieldCheck } from 'lucide-react'
import { layDanhSachBienBan, layDanhSachViPham, layLanThu } from '../../api/endpoints.js'
import { MUC_XU_LY } from '../../lib/labels.js'
import { EmptyState, Pager, Skeleton } from '../common/ui.jsx'
import { DanhSachBienBan } from './BienBanChung.jsx'
import { DanhSachGon } from './ViPhamChung.jsx'
import ViPhamDetailModal from './ViPhamDetailModal.jsx'

const SO_DONG = 5

/** Một danh sách có phân trang. loai nằm trong khoá ['vi-pham', ...] nên có tin vi phạm là tự làm mới (ThongBaoViPham.jsx) */
function DanhSach({ loai, lay, loc, ten, donVi, trong, children }) {
  const [trang, setTrang] = useState(1)
  const query = { ...loc, trang, so_dong: SO_DONG }
  const { data, isPlaceholderData } = useQuery({
    queryKey: ['vi-pham', loai, query], queryFn: () => lay(query), placeholderData: keepPreviousData, staleTime: 0, refetchInterval: 60_000,
  })
  // vừa bấm Báo nhầm dòng duy nhất của trang cuối thì trang đó không còn: về trang cuối mới
  const trangCuoi = Math.max(1, data?.so_trang ?? 1)
  const quaTrang = !!data && !isPlaceholderData && trang > trangCuoi
  useEffect(() => { if (quaTrang) setTrang(trangCuoi) }, [quaTrang, trangCuoi])
  return (
    <section>
      <div className="sg-card__head"><h2>{ten}</h2>{data && <span className="sub">{data.tong} {donVi}</span>}</div>
      {!data ? <div className="sg-card__body"><Skeleton height={54} /><Skeleton height={54} style={{ marginTop: 12 }} /></div>
        : data.ds.length ? children(data.ds) : <EmptyState {...trong} />}
      {trangCuoi > 1 && (
        <div className="sg-card__foot"><span>Trang {trang}/{trangCuoi}</span><Pager page={trang} pages={trangCuoi} onChange={setTrang} /></div>
      )}
    </section>
  )
}

/** Đã bị lập mấy biên bản, hôm nay vi phạm tiếp thì là lần thứ mấy (máy chủ tính, cùng cách với lúc chốt biên bản) */
function LanToi({ workerId }) {
  const { data } = useQuery({ queryKey: ['vi-pham', 'lan-thu', workerId], queryFn: () => layLanThu(workerId), staleTime: 0, refetchInterval: 60_000 })
  if (!data) return <Skeleton height={42} />
  return (
    <div className={`note ${data.so_da_chot ? 'warn' : 'neutral'}`}><Info size={16} />
      <span>
        {data.so_da_chot ? <><b>{data.so_da_chot} biên bản</b> đã chốt trong {data.cua_so_ngay} ngày qua.</> : `Không có biên bản nào đã chốt trong ${data.cua_so_ngay} ngày qua.`}
        {' '}Nếu hôm nay vi phạm{data.so_da_chot ? ' tiếp' : ''} thì là <b>lần thứ {data.lan_toi}</b>. Mức xử lý: {MUC_XU_LY[data.muc_xu_ly]}.
      </span>
    </div>
  )
}

/** Chi tiết công nhân, tab Vi phạm (DA6): vi phạm và biên bản của một người. Không hiện báo nhầm và lời nhắc chưa chấm công: không phải lỗi của họ. */
export default function ViPhamTab({ workerId }) {
  const [xem, setXem] = useState(null)   // id vi phạm đang mở
  return (
    <>
      <div className="sg-card__body"><LanToi workerId={workerId} /></div>
      <div className="vp-tab">
        <DanhSach loai="cua-mot-nguoi" lay={layDanhSachViPham} loc={{ cong_nhan_id: workerId, bo_bao_nham: true }} ten="Vi phạm" donVi="vi phạm"
          trong={{ icon: ShieldCheck, title: 'Chưa có vi phạm nào', text: 'Vi phạm báo nhầm không hiện ở đây.' }}>
          {(ds) => <DanhSachGon ds={ds} coNgay coTrangThai khongTen onOpen={(e) => setXem(e.id)} />}
        </DanhSach>
        <DanhSach loai="bien-ban" lay={layDanhSachBienBan} loc={{ cong_nhan_id: workerId }} ten="Biên bản" donVi="biên bản"
          trong={{ icon: FileText, title: 'Chưa có biên bản nào' }}>
          {(ds) => <DanhSachBienBan ds={ds} khongTen />}
        </DanhSach>
      </div>
      <ViPhamDetailModal id={xem} onHide={() => setXem(null)} />
    </>
  )
}
