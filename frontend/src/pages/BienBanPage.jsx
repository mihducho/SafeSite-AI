import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Button, Form, Spinner } from 'react-bootstrap'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { FileText, FilterX } from 'lucide-react'
import { layDanhSachBienBan, layDanhSachCongNhan } from '../api/endpoints.js'
import { Card, EmptyRow, EmptyState, PageHead, Pager, SkeletonRows, StatusBadge } from '../components/common/ui.jsx'
import { TabViPham, tenBienBan } from '../components/vipham/BienBanChung.jsx'
import { TenNguoi } from '../components/vipham/ViPhamChung.jsx'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { ngay, ngayGio } from '../lib/format.js'
import { MUC_XU_LY, TRANG_THAI_BIEN_BAN } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'

const LOC = ['so', 'trang_thai', 'cong_nhan_id', 'tu', 'den']

/** Biên bản nhắc nhở (DA6): danh sách, lọc theo số, trạng thái, công nhân, ngày vi phạm. Lập mới thì bắt đầu từ một vi phạm đúng. */
export default function BienBanPage() {
  const cfg = useWebConfig()
  const navigate = useNavigate()
  const lapDuoc = useQuyen()(Q.VI_PHAM_XAC_MINH)
  const [params, setParams] = useSearchParams()
  const filter = { ...Object.fromEntries(LOC.map((k) => [k, params.get(k) ?? ''])), trang: Number(params.get('trang') || 1) }
  const setFilter = (patch) => {
    const next = { ...filter, trang: 1, ...patch }
    const p = new URLSearchParams()
    for (const k of LOC) if (next[k]) p.set(k, next[k])
    if (next.trang > 1) p.set('trang', next.trang)
    setParams(p, { replace: true })
  }
  const dangLoc = LOC.some((k) => filter[k])

  // Ô tìm theo số: gõ xong một lát mới hỏi máy chủ
  const [so, setSo] = useState(filter.so)
  useEffect(() => { setSo(filter.so) }, [filter.so])
  useEffect(() => {
    if (so.trim() === filter.so) return undefined
    const t = setTimeout(() => setFilter({ so: so.trim() }), 300)
    return () => clearTimeout(t)
  }, [so])

  const query = { trang: filter.trang, so_dong: cfg.pageSize, ...Object.fromEntries(LOC.map((k) => [k, filter[k] || undefined])) }
  const { data, isLoading, isFetching, isPlaceholderData } = useQuery({
    queryKey: ['vi-pham', 'bien-ban', query], queryFn: () => layDanhSachBienBan(query), placeholderData: keepPreviousData, staleTime: 0, refetchInterval: 60_000,
  })
  const quaTrang = !!data?.tong && !isPlaceholderData && filter.trang > data.so_trang
  useEffect(() => { if (quaTrang) setFilter({ trang: data.so_trang }) }, [quaTrang])
  const { data: workers } = useQuery({ queryKey: ['cong-nhan', {}], queryFn: () => layDanhSachCongNhan() })

  const trong = dangLoc ? { icon: FileText, title: 'Không có biên bản nào khớp bộ lọc', text: 'Thử đổi hoặc bỏ lọc.' } : {
    icon: FileText, title: 'Chưa có biên bản nào',
    text: lapDuoc ? 'Mở một vi phạm đã xác nhận đúng rồi bấm Lập biên bản.' : 'Biên bản do giám sát an toàn lập sẽ hiện ở đây.',
  }
  const mo = (b) => `/vi-pham/bien-ban/${b.id}`
  const luc = (b) => (b.chot_luc ? `Chốt ${ngayGio(b.chot_luc)}` : `Tạo ${ngayGio(b.tao_luc)}`)

  return (
    <div className="page">
      <PageHead title="Biên bản" sub={data ? `${data.tong} biên bản` : ' '}>{isFetching && !isLoading && <Spinner size="sm" />}</PageHead>
      <TabViPham active="/vi-pham/bien-ban" />
      <Card flush>
        <div className="filters vp-loc">
          <Form.Control value={so} maxLength={20} onChange={(e) => setSo(e.target.value)} placeholder="Tìm theo số" aria-label="Số biên bản" />
          <Form.Select value={filter.trang_thai} onChange={(e) => setFilter({ trang_thai: e.target.value })} aria-label="Trạng thái">
            <option value="">Mọi trạng thái</option>
            {Object.entries(TRANG_THAI_BIEN_BAN).map(([k, [t]]) => <option key={k} value={k}>{t}</option>)}
          </Form.Select>
          <Form.Select value={filter.cong_nhan_id} onChange={(e) => setFilter({ cong_nhan_id: e.target.value })} aria-label="Công nhân">
            <option value="">Mọi công nhân</option>
            {(workers?.ds ?? []).map((w) => <option key={w.id} value={w.id}>{w.full_name} ({w.code})</option>)}
          </Form.Select>
          <div className="bb-ngay">
            <span>Ngày vi phạm</span>
            <Form.Control type="date" aria-label="Từ ngày" value={filter.tu} max={filter.den || undefined} onChange={(e) => setFilter({ tu: e.target.value })} />
            đến
            <Form.Control type="date" aria-label="Đến ngày" value={filter.den} min={filter.tu || undefined} onChange={(e) => setFilter({ den: e.target.value })} />
          </div>
          {dangLoc && <Button variant="text" className="btn-text" onClick={() => setParams(new URLSearchParams(), { replace: true })}><FilterX size={16} />Bỏ lọc</Button>}
        </div>
        <div className="d-md-none">
          {!isLoading && (data?.ds.length ? data.ds.map((b) => (
            <Link key={b.id} to={mo(b)} className="vp-item">
              <span className="vp-item__chu">
                <span className="d-flex align-items-center flex-wrap gap-2 num">
                  <b>{tenBienBan(b)}</b><StatusBadge map={TRANG_THAI_BIEN_BAN} value={b.trang_thai} />
                </span>
                <TenNguoi nguoi={b.cong_nhan} />
                <span className="small muted num">{b.so_vi_pham} vi phạm{b.lan_thu ? ` · lần thứ ${b.lan_thu}` : ''} · {luc(b)}</span>
              </span>
            </Link>
          )) : <EmptyState {...trong} />)}
        </div>
        <div className="table-wrap d-none d-md-block">
          <table className="sg-table">
            <thead><tr><th>Số</th><th>Công nhân</th><th>Vi phạm</th><th>Lần thứ</th><th>Người lập</th><th>Trạng thái</th></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={6} /> : !data?.ds.length ? <EmptyRow colSpan={6} {...trong} /> : data.ds.map((b) => (
                <tr key={b.id} className="clickable" onClick={() => navigate(mo(b))}>
                  <td className="shrink">
                    <Link to={mo(b)} className="num" style={{ fontWeight: 600 }} onClick={(x) => x.stopPropagation()}>{tenBienBan(b)}</Link>
                    <div className="small muted num">{luc(b)}</div>
                  </td>
                  <td><TenNguoi nguoi={b.cong_nhan} /></td>
                  <td>{b.so_vi_pham} vi phạm<div className="small muted num">Mới nhất {ngay(b.vi_pham_luc)}</div></td>
                  <td>{b.lan_thu ? <>Lần {b.lan_thu}<div className="small muted">{MUC_XU_LY[b.muc_xu_ly]}</div></> : <span className="muted">Chưa tính</span>}</td>
                  <td>{b.nguoi_lap}</td>
                  <td><StatusBadge map={TRANG_THAI_BIEN_BAN} value={b.trang_thai} /></td>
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
    </div>
  )
}
