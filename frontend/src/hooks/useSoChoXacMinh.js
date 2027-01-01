import { useQuery } from '@tanstack/react-query'
import { laySoChoXacMinh } from '../api/endpoints.js'
import { Q, useQuyen } from '../lib/quyen.js'

/**
 * Số vi phạm chờ xác minh của mọi ngày (menu, nút lọc nhanh của trang Vi phạm). Chỉ hỏi khi tài khoản xác minh được, người khác -> 0.
 * Khoá ['vi-pham', ...] nên tự làm mới cùng các danh sách vi phạm (components/vipham/ThongBaoViPham.jsx).
 */
export function useSoChoXacMinh() {
  const enabled = useQuyen()(Q.VI_PHAM_XAC_MINH)
  const { data } = useQuery({
    queryKey: ['vi-pham', 'cho-xac-minh'], queryFn: laySoChoXacMinh, enabled, staleTime: 0, refetchInterval: 60_000, meta: { silent: true },
  })
  return enabled ? data?.so ?? 0 : 0
}
