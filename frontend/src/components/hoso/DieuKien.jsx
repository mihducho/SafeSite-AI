import { useQuery } from '@tanstack/react-query'
import { CircleAlert, CircleCheck, TriangleAlert } from 'lucide-react'
import { layDieuKien } from '../../api/endpoints.js'
import { DIEU_KIEN } from '../../lib/labels.js'
import { Card, Pill, Skeleton } from '../common/ui.jsx'

/**
 * Điều kiện vào làm hôm nay (DA3): màu và lý do do BACKEND tính (app/services/dieu_kien.py), giao diện chỉ hiện.
 * Người không có quyền xem sức khoẻ nhận lý do sức khoẻ ở dạng chung "Hồ sơ sức khoẻ cần cập nhật".
 */

/** Nhãn Đủ điều kiện / Sắp hết hạn / Chưa đủ điều kiện; rê chuột để xem lý do */
export function DieuKienPill({ dk }) {
  if (!dk) return null
  const [text, tone] = DIEU_KIEN[dk.mau] ?? [dk.mau, 'neutral']
  const lyDo = (dk.ly_do ?? []).map((x) => x.cau)
  return (
    <Pill tone={tone} title={lyDo.length ? lyDo.join('\n') : 'Đủ chứng chỉ và hồ sơ theo danh mục đang áp dụng'}>
      {text}
    </Pill>
  )
}

/** Một dòng lý do: đỏ = chưa đủ, vàng = sắp hết hạn */
export function LyDoList({ lyDo }) {
  return (
    <ul className="list-unstyled mb-0 d-flex flex-column gap-2">
      {lyDo.map((x) => (
        <li key={`${x.ma}-${x.cau}`} className={`d-flex gap-2 align-items-start ${x.muc === 'do' ? 'text-bad' : 'text-warn'}`}
          style={{ fontSize: 13.5, lineHeight: 1.45 }}>
          {x.muc === 'do' ? <CircleAlert size={16} strokeWidth={1.75} style={{ flexShrink: 0, marginTop: 1 }} />
            : <TriangleAlert size={16} strokeWidth={1.75} style={{ flexShrink: 0, marginTop: 1 }} />}
          <span>{x.cau}</span>
        </li>
      ))}
    </ul>
  )
}

/** Thẻ điều kiện vào làm trên trang chi tiết công nhân */
export function DieuKienCard({ worker }) {
  const active = worker.status === 'dang_lam'
  const { data, isLoading } = useQuery({
    queryKey: ['dieu-kien', worker.id], queryFn: () => layDieuKien(worker.id), enabled: active,
  })
  if (!active) return null
  const lyDo = data?.ly_do ?? []
  return (
    <Card title="Điều kiện vào làm" sub="hôm nay" end={data && <DieuKienPill dk={data} />}>
      {isLoading || !data ? <Skeleton height={48} />
        : lyDo.length ? <LyDoList lyDo={lyDo} />
          : (
            <div className="d-flex gap-2 align-items-start text-ok" style={{ fontSize: 13.5 }}>
              <CircleCheck size={16} strokeWidth={1.75} style={{ flexShrink: 0, marginTop: 1 }} />
              <span>Đủ chứng chỉ và hồ sơ theo danh mục đang áp dụng.</span>
            </div>
          )}
      {data && (
        <div className="small muted mt-3">
          {data.che_do === 'chan'
            ? 'Cổng đang ở chế độ chặn: người chưa đủ điều kiện không được ghi giờ vào.'
            : 'Cổng đang ở chế độ cảnh báo: vẫn ghi giờ vào, màn hình cổng nhắc gặp cán bộ an toàn.'}
        </div>
      )}
    </Card>
  )
}
