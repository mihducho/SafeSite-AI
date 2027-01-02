import { useQuery } from '@tanstack/react-query'
import { layCauHinhWeb } from '../api/endpoints.js'
import { homNay, MUI_GIO_MAC_DINH } from '../lib/format.js'

/**
 * Tham số giao diện lấy từ backend (settings.yaml qua /api/cau-hinh-web). Trong lúc chờ tải, dùng giá trị tạm
 * (loaded = false) để trang vẫn vẽ được.
 */
export function useWebConfig() {
  const { data } = useQuery({ queryKey: ['cau-hinh-web'], queryFn: layCauHinhWeb, staleTime: 5 * 60_000 })
  const tz = data?.mui_gio ?? MUI_GIO_MAC_DINH
  return {
    loaded: !!data,
    tz,
    today: homNay(tz),                                  // tính lại mỗi lần vẽ: qua nửa đêm vẫn đúng ngày
    minSamples: data?.mau_toi_thieu ?? 3,
    maxSamples: data?.mau_toi_da ?? 10,
    resultSeconds: data?.giay_hien_ket_qua ?? 5,
    pageSize: data?.so_dong_trang ?? 20,
    maxUploadMb: data?.tai_len_toi_da_mb ?? 10,
    nguongGiaiTrinh: data?.nguong_giai_trinh_phut ?? 15,   // đi muộn / về sớm không phép quá số phút này -> Việc cần xử lý
    vangXetToiDa: data?.vang_xet_toi_da_ngay ?? 31,        // ngày vắng trong số ngày gần nhất này -> Việc cần xử lý
    // DA7: ngày chỉ tính là ngày công khi làm từ bấy nhiêu phần của ca (0 = làm bao nhiêu cũng tính)
    nguongNgayCong: data?.nguong_ngay_cong ?? 0.5,
    khongVaoCuoiCa: data?.khong_vao_cuoi_ca_phut ?? 30,    // DA7: số phút cuối ca cổng không tự ghi giờ vào (0 = tắt)
    // Chế độ cổng (gate.che_do): khuon_mat_bao_ho (cũ: khuôn mặt + đồ bảo hộ) | chi_khuon_mat (DA1: chỉ khuôn mặt)
    cheDoCong: data?.che_do_cong ?? 'khuon_mat_bao_ho',
    chiKhuonMat: data?.che_do_cong === 'chi_khuon_mat',
    mauDangKyToiThieu: data?.mau_dang_ky_toi_thieu ?? 5,   // số mẫu nên có khi đăng ký (dang_ky_mat.so_mau_toi_thieu)
    // DA3 điều kiện vào làm: che_do canh_bao (vẫn ghi công, cổng nhắc) | chan (chưa đủ thì không ghi giờ vào)
    dieuKien: { che_do: 'canh_bao', bao_truoc_ngay: 30, ...(data?.dieu_kien ?? {}) },
    // DA3 mục 5: cấp phát đồ bảo hộ (cap_phat_bao_ho.bat); tắt -> ẩn tab Đồ bảo hộ
    capPhatBaoHo: data?.cap_phat_bao_ho?.bat ?? false,
  }
}
