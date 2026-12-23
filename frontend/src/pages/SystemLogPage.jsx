import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Button, Form, Spinner } from 'react-bootstrap'
import { useSearchParams } from 'react-router-dom'
import { FilterX, ScrollText } from 'lucide-react'
import { layDanhSachTaiKhoan, layNhatKyHeThong } from '../api/endpoints.js'
import { Card, EmptyRow, PageHead, Pager, SkeletonRows } from '../components/common/ui.jsx'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { gio, ngay } from '../lib/format.js'

const BO_LOC = ['tu', 'den', 'user_id', 'hanh_dong']

/**
 * Nhật ký hệ thống (chỉ quản trị): thao tác tài khoản (tạo, sửa, đổi vai trò, khoá, đặt lại / đổi mật khẩu), sửa cấu hình
 * cổng, sửa ca làm. Lọc theo ngày, người làm, loại thao tác. Nhật ký không bao giờ chứa mật khẩu.
 */
export default function SystemLogPage() {
  const cfg = useWebConfig()
  const [params, setParams] = useSearchParams()
  const loc = Object.fromEntries(BO_LOC.map((k) => [k, params.get(k) ?? '']))
  const trang = Number(params.get('trang') || 1)
  const setLoc = (patch) => {
    const next = { ...loc, ...patch }
    const p = new URLSearchParams()
    for (const k of BO_LOC) if (next[k]) p.set(k, next[k])
    if (patch.trang > 1) p.set('trang', patch.trang)
    setParams(p, { replace: true })
  }
  const query = {
    tu: loc.tu || undefined, den: loc.den || undefined, user_id: loc.user_id || undefined,
    hanh_dong: loc.hanh_dong || undefined, trang, so_dong: cfg.pageSize,
  }
  const { data, isLoading, isFetching } = useQuery({
    queryKey: ['nhat-ky-he-thong', query], queryFn: () => layNhatKyHeThong(query), placeholderData: keepPreviousData,
  })
  const { data: tk } = useQuery({ queryKey: ['tai-khoan'], queryFn: layDanhSachTaiKhoan, staleTime: 60_000 })
  const soTrang = data ? Math.max(1, Math.ceil(data.tong / data.so_dong)) : 1
  const coLoc = BO_LOC.some((k) => loc[k])

  return (
    <div className="page">
      <PageHead title="Nhật ký hệ thống" sub={data ? `${data.tong} thao tác` : ' '}>{isFetching && !isLoading && <Spinner size="sm" />}</PageHead>
      <Card flush>
        <div className="filters">
          <Form.Control type="date" value={loc.tu} max={loc.den || undefined} onChange={(e) => setLoc({ tu: e.target.value })}
            aria-label="Từ ngày" title="Từ ngày" style={{ width: 150 }} />
          <span className="muted">đến</span>
          <Form.Control type="date" value={loc.den} min={loc.tu || undefined} onChange={(e) => setLoc({ den: e.target.value })}
            aria-label="Đến ngày" title="Đến ngày" style={{ width: 150 }} />
          <Form.Select value={loc.user_id} onChange={(e) => setLoc({ user_id: e.target.value })} aria-label="Người làm" style={{ width: 200 }}>
            <option value="">Mọi người</option>
            {(tk?.ds ?? []).map((u) => <option key={u.id} value={u.id}>{u.full_name || u.username} ({u.username})</option>)}
          </Form.Select>
          <Form.Select value={loc.hanh_dong} onChange={(e) => setLoc({ hanh_dong: e.target.value })} aria-label="Loại thao tác" style={{ width: 200 }}>
            <option value="">Mọi thao tác</option>
            {Object.entries(data?.hanh_dong ?? {}).map(([k, t]) => <option key={k} value={k}>{t}</option>)}
          </Form.Select>
          {coLoc && <Button variant="text" className="btn-text" onClick={() => setParams(new URLSearchParams(), { replace: true })}><FilterX size={16} />Bỏ lọc</Button>}
        </div>
        <div className="table-wrap">
          <table className="sg-table">
            <thead><tr><th>Thời điểm</th><th>Người làm</th><th>Thao tác</th><th>Đối tượng</th><th>Trước</th><th>Sau</th></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={6} />
                : !data?.ds.length ? (
                  <EmptyRow colSpan={6} icon={ScrollText} title={coLoc ? 'Không có thao tác nào khớp bộ lọc' : 'Chưa có thao tác nào'}
                    text="Tạo, sửa, khoá tài khoản, đặt lại mật khẩu, sửa cấu hình cổng và ca làm sẽ ghi ở đây." />
                ) : data.ds.map((n) => (
                  <tr key={n.id}>
                    <td className="nowrap num mono-meta">{ngay(n.thoi_diem)} {gio(n.thoi_diem, true)}</td>
                    <td className="nowrap">{n.nguoi_lam ?? '—'}</td>
                    <td className="nowrap" style={{ fontWeight: 600 }}>{n.ten_hanh_dong}</td>
                    <td className="nowrap">{n.ten_doi_tuong}</td>
                    <td><span className="note-cell" title={n.gia_tri_cu ?? ''}>{n.gia_tri_cu ?? ''}</span></td>
                    <td><span className="note-cell" title={n.gia_tri_moi ?? ''}>{n.gia_tri_moi ?? ''}</span></td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {soTrang > 1 && (
          <div className="sg-card__foot">
            <span>Trang {trang}/{soTrang}</span>
            <Pager page={trang} pages={soTrang} onChange={(p) => setLoc({ trang: p })} />
          </div>
        )}
      </Card>
    </div>
  )
}
