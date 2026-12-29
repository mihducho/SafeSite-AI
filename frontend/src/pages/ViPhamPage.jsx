import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Button, Form, Spinner } from 'react-bootstrap'
import { useSelector } from 'react-redux'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { FilterX, ShieldCheck } from 'lucide-react'
import { layDanhSachCongNhan, layDanhSachViPham } from '../api/endpoints.js'
import { Card, EmptyRow, EmptyState, PageHead, Pager, Segmented, SkeletonRows, StatusBadge } from '../components/common/ui.jsx'
import { AnhNho, DanhSachGon, KeoDai, TenNguoi } from '../components/vipham/ViPhamChung.jsx'
import ViPhamDetailModal from '../components/vipham/ViPhamDetailModal.jsx'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { doiNgay, gio, thuNgay } from '../lib/format.js'
import { DANH_TINH, DO_BAO_HO, DO_BAO_HO_TEN, LOAI_VI_PHAM, XAC_MINH } from '../lib/labels.js'
import { selectUser } from '../store/authSlice.js'

const LOC = ['loai', 'cong_nhan_id', 'danh_tinh', 'mon', 'trang_thai']

/** Dòng của bảng; xem mọi ngày thì chia nhóm theo ngày */
function cacDong(ds, chiaNgay, dongCua) {
  const ra = []
  ds.forEach((e, i) => {
    const d = e.bat_dau_luc.slice(0, 10)
    if (chiaNgay && d !== ds[i - 1]?.bat_dau_luc.slice(0, 10)) ra.push(<tr key={`d${d}`} className="group"><td colSpan={6}>{thuNgay(d)}</td></tr>)
    ra.push(dongCua(e))
  })
  return ra
}

/** Sự kiện vi phạm (DA5, chỉ xem). /vi-pham/12 mở thẳng chi tiết vi phạm số 12. */
export default function ViPhamPage() {
  const cfg = useWebConfig()
  const { id } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const laToTruong = useSelector(selectUser)?.vai_tro === 'to_truong'   // chỉ thấy vi phạm đã rõ là người của tổ mình, nên không có người lạ
  const [params, setParams] = useSearchParams()

  // Bộ lọc nằm trên địa chỉ trang như Lịch sử kiểm tra: không có "ngay" = hôm nay, "ngay=" (rỗng) = mọi ngày
  const filter = {
    ngay: params.has('ngay') ? params.get('ngay') : (params.has('cong_nhan_id') ? '' : cfg.today),
    ...Object.fromEntries(LOC.map((k) => [k, params.get(k) ?? ''])),
    trang: Number(params.get('trang') || 1),
  }
  const setFilter = (patch) => {
    const next = { ...filter, trang: 1, ...patch }
    const p = new URLSearchParams({ ngay: next.ngay })
    for (const k of LOC) if (next[k]) p.set(k, next[k])
    if (next.trang > 1) p.set('trang', next.trang)
    setParams(p, { replace: true })
  }

  const query = { ngay: filter.ngay || undefined, trang: filter.trang, so_dong: cfg.pageSize }
  for (const k of LOC) query[k] = filter[k] || undefined
  // tin vi phạm mới (WebSocket) làm mới danh sách: components/vipham/ThongBaoViPham.jsx; 60 giây một lần là phòng khi sót tin
  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['vi-pham', query], queryFn: () => layDanhSachViPham(query), placeholderData: keepPreviousData, staleTime: 0, refetchInterval: 60_000,
  })
  const { data: workers } = useQuery({ queryKey: ['cong-nhan', {}], queryFn: () => layDanhSachCongNhan() })

  const chiTiet = (e) => ({ pathname: `/vi-pham/${e.id}`, search: location.search })
  const tuDanhSach = { state: { tuDanhSach: true } }
  const mo = (e) => navigate(chiTiet(e), tuDanhSach)
  const dongChiTiet = () => (location.state?.tuDanhSach ? navigate(-1) : navigate({ pathname: '/vi-pham', search: location.search }, { replace: true }))

  const homQua = doiNgay(cfg.today, -1)
  const nhanh = filter.ngay === cfg.today ? 'hom_nay' : filter.ngay === homQua ? 'hom_qua' : filter.ngay === '' ? 'tat_ca' : null
  const dangLoc = LOC.some((k) => filter[k]) || filter.ngay !== cfg.today
  const trong = {
    icon: ShieldCheck, title: dangLoc ? 'Không có vi phạm nào khớp bộ lọc' : 'Hôm nay chưa có vi phạm nào',
    text: dangLoc ? 'Thử chọn ngày khác hoặc bỏ lọc.'
      : `Khi camera giám sát thấy ${laToTruong ? 'người trong tổ thiếu mũ hoặc áo' : 'người thiếu mũ, áo hoặc người lạ'}, vi phạm sẽ hiện ở đây.`,
  }
  const sub = data ? `${data.tong} vi phạm${filter.ngay ? ` · ${thuNgay(filter.ngay)}` : ' · mọi ngày'}` : ' '

  return (
    <div className="page">
      <PageHead title="Vi phạm" sub={sub}>{isFetching && !isLoading && <Spinner size="sm" />}</PageHead>

      <Card flush>
        <div className="filters vp-loc">
          <Segmented ariaLabel="Chọn nhanh ngày" value={nhanh} onChange={(v) => setFilter({ ngay: v === 'hom_nay' ? cfg.today : v === 'hom_qua' ? homQua : '' })}
            options={[{ value: 'hom_nay', label: 'Hôm nay' }, { value: 'hom_qua', label: 'Hôm qua' }, { value: 'tat_ca', label: 'Mọi ngày' }]} />
          <Form.Control type="date" value={filter.ngay} onChange={(e) => setFilter({ ngay: e.target.value })} aria-label="Ngày" />
          {!laToTruong && (
            <Form.Select value={filter.loai} onChange={(e) => setFilter({ loai: e.target.value })} aria-label="Loại vi phạm">
              <option value="">Mọi loại vi phạm</option>
              {Object.entries(LOAI_VI_PHAM).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
            </Form.Select>
          )}
          <Form.Select value={filter.cong_nhan_id} onChange={(e) => setFilter({ cong_nhan_id: e.target.value })} aria-label="Công nhân">
            <option value="">Mọi công nhân</option>
            {(workers?.ds ?? []).map((w) => <option key={w.id} value={w.id}>{w.full_name} ({w.code})</option>)}
          </Form.Select>
          {!laToTruong && (
            <Form.Select value={filter.danh_tinh} onChange={(e) => setFilter({ danh_tinh: e.target.value })} aria-label="Danh tính">
              <option value="">Mọi danh tính</option>
              {Object.entries(DANH_TINH).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
            </Form.Select>
          )}
          <Form.Select value={filter.mon} onChange={(e) => setFilter({ mon: e.target.value })} aria-label="Món thiếu">
            <option value="">Mọi món thiếu</option>
            {Object.entries(DO_BAO_HO).map(([k, t]) => <option key={k} value={k}>Thiếu {t}</option>)}
          </Form.Select>
          <Form.Select value={filter.trang_thai} onChange={(e) => setFilter({ trang_thai: e.target.value })} aria-label="Trạng thái">
            <option value="">Mọi trạng thái</option>
            {Object.entries(XAC_MINH).map(([k, [t]]) => <option key={k} value={k}>{t}</option>)}
          </Form.Select>
          {dangLoc && (
            <Button variant="text" className="btn-text" onClick={() => setParams(new URLSearchParams({ ngay: cfg.today }), { replace: true })}>
              <FilterX size={16} />Bỏ lọc
            </Button>
          )}
        </div>
        <div className="d-md-none">
          {!isLoading && (data?.ds.length ? <DanhSachGon ds={data.ds} onOpen={mo} coNgay={!filter.ngay} /> : <EmptyState {...trong} />)}
        </div>
        <div className="table-wrap d-none d-md-block">
          <table className="sg-table">
            <thead>
              <tr>
                <th>Vi phạm</th><th>Công nhân</th><th>Loại vi phạm</th><th>Kéo dài</th><th>Lặp lại</th><th>Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={6} />
                : !data?.ds.length ? <EmptyRow colSpan={6} {...trong} />
                : cacDong(data.ds, !filter.ngay, (e) => (
                  <tr key={e.id} className="clickable" onClick={() => mo(e)}>
                    <td className="shrink">
                      <div className="d-flex align-items-center gap-3">
                        <AnhNho e={e} />
                        <Link to={chiTiet(e)} {...tuDanhSach} className="num" style={{ fontWeight: 600 }} onClick={(x) => x.stopPropagation()}>{gio(e.bat_dau_luc, true)}</Link>
                      </div>
                    </td>
                    <td><TenNguoi nguoi={e.cong_nhan} /></td>
                    <td>
                      {LOAI_VI_PHAM[e.loai]}
                      {e.mon_thieu.length > 0 && <div className="small muted">{e.mon_thieu.map((k) => DO_BAO_HO_TEN[k] ?? k).join(', ')}</div>}
                    </td>
                    <td><KeoDai e={e} /></td>
                    <td>{e.so_lan_lap ? `${e.so_lan_lap} lần` : <span className="muted">Không</span>}</td>
                    <td><StatusBadge map={XAC_MINH} value={e.trang_thai} /></td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {(data?.so_trang ?? 1) > 1 && (
          <div className="sg-card__foot">
            <span>Trang {data.trang}/{data.so_trang}</span>
            <Pager page={filter.trang} pages={data.so_trang} onChange={(p) => setFilter({ trang: p })} />
          </div>
        )}
      </Card>

      <ViPhamDetailModal id={id} onHide={dongChiTiet} />
    </div>
  )
}
