import { useEffect, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Button, Form, Spinner } from 'react-bootstrap'
import { useSelector } from 'react-redux'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { FilterX, ListChecks, Plus, ShieldCheck } from 'lucide-react'
import { layDanhSachCongNhan, layDanhSachViPham } from '../api/endpoints.js'
import { Card, EmptyRow, EmptyState, PageHead, Pager, Segmented, SkeletonRows, StatusBadge } from '../components/common/ui.jsx'
import { LinkBienBan, TabViPham } from '../components/vipham/BienBanChung.jsx'
import GhiViPhamModal from '../components/vipham/GhiViPhamModal.jsx'
import { AnhNho, DanhSachGon, KeoDai, TenNguoi, gioViPham } from '../components/vipham/ViPhamChung.jsx'
import ViPhamDetailModal from '../components/vipham/ViPhamDetailModal.jsx'
import { TOI_DA_MOT_LAN, useXacMinh } from '../components/vipham/XacMinh.jsx'
import { useSoChoXacMinh } from '../hooks/useSoChoXacMinh.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { doiNgay, thuNgay } from '../lib/format.js'
import { DANH_TINH, DO_BAO_HO, DO_BAO_HO_TEN, LOAI_GHI_TAY, LOAI_VI_PHAM, XAC_MINH } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { showToast } from '../lib/toast.js'
import { selectUser } from '../store/authSlice.js'

const LOC = ['loai', 'cong_nhan_id', 'danh_tinh', 'mon', 'trang_thai']

/** Ô vuông để chọn; vùng bấm rộng hơn ô cho dễ bấm trên điện thoại. motPhan: mới chọn một phần (ô chọn cả trang) */
function OChon({ chon, motPhan = false, onDoi, ten, children }) {
  return (
    <label className="vp-chon" onClick={(ev) => ev.stopPropagation()}>
      <input type="checkbox" className="form-check-input" checked={chon} onChange={onDoi} aria-label={ten}
        ref={(o) => { if (o) o.indeterminate = motPhan }} />
      {children}
    </label>
  )
}

/** Dòng của bảng; xem mọi ngày thì chia nhóm theo ngày */
function cacDong(ds, chiaNgay, soCot, dongCua) {
  const ra = []
  ds.forEach((e, i) => {
    const d = e.bat_dau_luc.slice(0, 10)
    if (chiaNgay && d !== ds[i - 1]?.bat_dau_luc.slice(0, 10)) ra.push(<tr key={`d${d}`} className="group"><td colSpan={soCot}>{thuNgay(d)}</td></tr>)
    ra.push(dongCua(e))
  })
  return ra
}

/**
 * Vi phạm (DA5): camera phát hiện và người ghi bằng tay. /vi-pham/12 mở thẳng chi tiết vi phạm số 12.
 * DA6: người xác minh được thì có ô chọn nhiều vi phạm đang chờ, nút lọc nhanh Chờ xác minh và nút Ghi vi phạm.
 */
export default function ViPhamPage() {
  const cfg = useWebConfig()
  const { id } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const laToTruong = useSelector(selectUser)?.vai_tro === 'to_truong'   // chỉ thấy vi phạm đã rõ là người của tổ mình, nên không có người lạ
  const [params, setParams] = useSearchParams()
  const xacMinhDuoc = useQuyen()(Q.VI_PHAM_XAC_MINH)
  const soCho = useSoChoXacMinh()
  const [ghi, setGhi] = useState(false)
  const [chon, setChon] = useState(() => new Set())   // id các vi phạm đang chọn
  const boChon = () => setChon(new Set())
  const xacMinh = useXacMinh(boChon)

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
    boChon()
    setParams(p, { replace: true })
  }
  const boLoc = () => { boChon(); setParams(new URLSearchParams({ ngay: cfg.today }), { replace: true }) }
  const chiChoXacMinh = filter.ngay === '' && LOC.every((k) => filter[k] === (k === 'trang_thai' ? 'cho_xac_minh' : ''))

  const query = { ngay: filter.ngay || undefined, trang: filter.trang, so_dong: cfg.pageSize }
  for (const k of LOC) query[k] = filter[k] || undefined
  // tin vi phạm mới (WebSocket) làm mới danh sách: components/vipham/ThongBaoViPham.jsx; 60 giây một lần là phòng khi sót tin
  const { data, isLoading, isFetching, isPlaceholderData } = useQuery({
    queryKey: ['vi-pham', query], queryFn: () => layDanhSachViPham(query), placeholderData: keepPreviousData, staleTime: 0, refetchInterval: 60_000,
  })
  // Xử lý hết vi phạm của trang cuối thì trang đó không còn: về trang cuối mới, không để bảng trống
  const quaTrang = !!data?.tong && !isPlaceholderData && filter.trang > data.so_trang
  useEffect(() => { if (quaTrang) setFilter({ trang: data.so_trang }) }, [quaTrang])
  const { data: workers } = useQuery({ queryKey: ['cong-nhan', {}], queryFn: () => layDanhSachCongNhan() })

  // Chỉ chọn được vi phạm đang chờ xác minh có trên trang này: danh sách làm mới mà có vi phạm vừa được người khác xử lý thì nó tự ra khỏi phần đã chọn
  const chonDuoc = (data?.ds ?? []).filter((e) => e.hanh_dong?.includes('dung')).slice(0, TOI_DA_MOT_LAN)
  const daChon = chonDuoc.filter((e) => chon.has(e.id))
  const coCotChon = chonDuoc.length > 0
  const soCot = coCotChon ? 7 : 6
  const doiChon = (ids, bat) => setChon((cu) => {
    const moi = new Set(cu)
    ids.forEach((i) => (bat ? moi.add(i) : moi.delete(i)))
    return moi
  })
  const oChon = (e) => (chonDuoc.includes(e)
    ? <OChon chon={chon.has(e.id)} onDoi={(ev) => doiChon([e.id], ev.target.checked)} ten={`Chọn vi phạm lúc ${gioViPham(e)}, số ${e.id}`} />
    : <span className="vp-chon" />)
  const oChonHet = (chu) => (
    <OChon chon={daChon.length === chonDuoc.length} motPhan={daChon.length > 0 && daChon.length < chonDuoc.length} ten="Chọn cả trang"
      onDoi={() => doiChon(chonDuoc.map((e) => e.id), daChon.length < chonDuoc.length)}>{chu}</OChon>
  )

  const chiTiet = (e) => ({ pathname: `/vi-pham/${e.id}`, search: location.search })
  const tuDanhSach = { state: { tuDanhSach: true } }
  const mo = (e) => navigate(chiTiet(e), tuDanhSach)
  const dongChiTiet = () => (location.state?.tuDanhSach ? navigate(-1) : navigate({ pathname: '/vi-pham', search: location.search }, { replace: true }))

  const homQua = doiNgay(cfg.today, -1)
  const nhanh = filter.ngay === cfg.today ? 'hom_nay' : filter.ngay === homQua ? 'hom_qua' : filter.ngay === '' ? 'tat_ca' : null
  const dangLoc = LOC.some((k) => filter[k]) || filter.ngay !== cfg.today
  const trong = chiChoXacMinh ? { icon: ShieldCheck, title: 'Không còn vi phạm nào chờ xác minh' } : {
    icon: ShieldCheck, title: dangLoc ? 'Không có vi phạm nào khớp bộ lọc' : 'Hôm nay chưa có vi phạm nào',
    text: dangLoc ? 'Thử chọn ngày khác hoặc bỏ lọc.'
      : `Khi camera giám sát thấy ${laToTruong ? 'người trong tổ thiếu mũ hoặc áo' : 'người thiếu mũ, áo hoặc người lạ'}, vi phạm sẽ hiện ở đây.`,
  }
  // Tổng quan không đếm báo nhầm, danh sách thì có: nói rõ để hai số khác nhau không gây hiểu nhầm
  const nham = data?.so_bao_nham && filter.trang_thai !== 'bao_nham' ? `, trong đó ${data.so_bao_nham} báo nhầm` : ''
  const sub = data ? `${data.tong} vi phạm${nham}${filter.ngay ? ` · ${thuNgay(filter.ngay)}` : ' · mọi ngày'}` : ' '

  return (
    <div className="page">
      <PageHead title="Vi phạm" sub={sub}>
        {isFetching && !isLoading && <Spinner size="sm" />}
        {xacMinhDuoc && <Button onClick={() => setGhi(true)}><Plus size={16} />Ghi vi phạm</Button>}
      </PageHead>
      <TabViPham active="/vi-pham" />

      <Card flush>
        <div className="filters vp-loc">
          <Segmented ariaLabel="Chọn nhanh ngày" value={nhanh} onChange={(v) => setFilter({ ngay: v === 'hom_nay' ? cfg.today : v === 'hom_qua' ? homQua : '' })}
            options={[{ value: 'hom_nay', label: 'Hôm nay' }, { value: 'hom_qua', label: 'Hôm qua' }, { value: 'tat_ca', label: 'Mọi ngày' }]} />
          {xacMinhDuoc && (
            <Button variant="secondary" active={chiChoXacMinh} aria-pressed={chiChoXacMinh}
              onClick={() => (chiChoXacMinh ? boLoc() : setFilter({ ngay: '', ...Object.fromEntries(LOC.map((k) => [k, ''])), trang_thai: 'cho_xac_minh' }))}>
              <ListChecks size={16} />Chờ xác minh ({soCho})
            </Button>
          )}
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
            <Button variant="text" className="btn-text" onClick={boLoc}><FilterX size={16} />Bỏ lọc</Button>
          )}
        </div>
        <div className="d-md-none">
          {coCotChon && <div className="vp-dong">{oChonHet(`Chọn cả trang (${chonDuoc.length} đang chờ)`)}</div>}
          {!isLoading && (data?.ds.length ? <DanhSachGon ds={data.ds} onOpen={mo} coNgay={!filter.ngay} coTrangThai truoc={coCotChon ? oChon : undefined} />
            : <EmptyState {...trong} />)}
        </div>
        <div className="table-wrap d-none d-md-block">
          <table className="sg-table">
            <thead>
              <tr>
                {coCotChon && <th className="vp-o-chon">{oChonHet()}</th>}
                <th>Vi phạm</th><th>Công nhân</th><th>Loại vi phạm</th><th>Kéo dài</th><th>Lặp lại</th><th>Trạng thái</th>
              </tr>
            </thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={6} />
                : !data?.ds.length ? <EmptyRow colSpan={6} {...trong} />
                : cacDong(data.ds, !filter.ngay, soCot, (e) => (
                  <tr key={e.id} className="clickable" onClick={() => mo(e)}>
                    {coCotChon && <td className="vp-o-chon">{oChon(e)}</td>}
                    <td className="shrink">
                      <div className="d-flex align-items-center gap-3">
                        <AnhNho e={e} />
                        <Link to={chiTiet(e)} {...tuDanhSach} className="num" style={{ fontWeight: 600 }} onClick={(x) => x.stopPropagation()}>{gioViPham(e)}</Link>
                      </div>
                    </td>
                    <td><TenNguoi nguoi={e.cong_nhan} /></td>
                    <td>
                      {LOAI_GHI_TAY[e.loai_ghi_tay] ?? LOAI_VI_PHAM[e.loai]}
                      {e.mon_thieu.length > 0 && <div className="small muted">{e.mon_thieu.map((k) => DO_BAO_HO_TEN[k] ?? k).join(', ')}</div>}
                    </td>
                    <td><KeoDai e={e} /></td>
                    <td>{e.so_lan_lap ? `${e.so_lan_lap} lần` : <span className="muted">Không</span>}</td>
                    <td>
                      <StatusBadge map={XAC_MINH} value={e.trang_thai} />
                      {e.bien_ban && <div className="small mt-1"><LinkBienBan b={e.bien_ban} /></div>}
                    </td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {daChon.length > 0 && (
          <div className="vp-thanh" role="region" aria-label="Xử lý các vi phạm đã chọn">
            <b className="num">Đã chọn {daChon.length} vi phạm</b>
            <Button variant="text" className="btn-text" onClick={boChon}>Bỏ chọn</Button>
            <div className="vp-thanh__nut">{xacMinh.nut(daChon, true)}</div>
          </div>
        )}
        {(data?.so_trang ?? 1) > 1 && (
          <div className="sg-card__foot">
            <span>Trang {data.trang}/{data.so_trang}</span>
            <Pager page={filter.trang} pages={data.so_trang} onChange={(p) => setFilter({ trang: p })} />
          </div>
        )}
      </Card>

      <ViPhamDetailModal id={id} onHide={dongChiTiet} />
      {xacMinh.hop}
      {ghi && <GhiViPhamModal onClose={() => setGhi(false)} onXong={(e) => showToast(<><b>Đã ghi vi phạm số {e.id}</b><br />Bấm để xem.</>, 'success',
        { khoa: `ghi-vi-pham-${e.id}`, ms: 8000, khiBam: () => mo(e) })} />}
    </div>
  )
}
