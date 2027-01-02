import { useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'

const CAC_BANG = ['ngay-cong', 'bang-cong-ngay', 'bang-cong-thang', 'bang-cong-cn', 'phep', 'viec-can-xu-ly', 'tong-quan',
  'phan-ca', 'ca', 'to-doi', 'worker', 'ngay-le', 'ngay-ngung-viec']

/**
 * Sau mỗi thao tác chấm công (phiên, phép, xác nhận không phép) hoặc đổi ca, phân ca, ngày lễ, ngày ngừng việc, tổ: tải lại mọi bảng có thể
 * đổi số liệu. Bảng không đang mở thì chỉ bị đánh dấu cũ, lần mở sau mới tải.
 */
export function useLamMoiCong() {
  const qc = useQueryClient()
  return useCallback(() => {
    for (const key of CAC_BANG) qc.invalidateQueries({ queryKey: [key] })
  }, [qc])
}
