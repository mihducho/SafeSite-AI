import { useEffect, useRef, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSelector } from 'react-redux'
import { Link } from 'react-router-dom'
import {
  CalendarClock, ChevronRight, ClipboardX, DoorOpen, FileWarning, ImageOff, ListTodo, LogIn, MonitorPlay, ScanFace, ShieldAlert,
  TriangleAlert, UserCheck, Users,
} from 'lucide-react'
import { layDanhSachViPham, layTongQuan, layViPhamTheoNgay } from '../api/endpoints.js'
import BieuDoCot from '../components/common/BieuDoCot.jsx'
import CheckDetailModal from '../components/common/CheckDetailModal.jsx'
import { Card, EmptyState, PageHead, Person, Pill, Skeleton, StatCard, StatusBadge } from '../components/common/ui.jsx'
import { useSoChoXacMinh } from '../hooks/useSoChoXacMinh.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { useGateEvents, useGateStatus, useWsState } from '../lib/events.js'
import { gio, ngay, thuNgay } from '../lib/format.js'
import { DIEU_KIEN, HANH_DONG, KET_QUA, MAT, VIEC, thieuText, trangThaiCong } from '../lib/labels.js'
import { Q, useQuyen } from '../lib/quyen.js'
import { selectUser } from '../store/authSlice.js'

// ─── biểu đồ cột: số lượt theo giờ hôm nay, tô theo MÀU MÀN HÌNH CỔNG (backend phân loại, giống "lượt không đạt") ──
const C_DAT = '#059669'    // xanh: đã ghi công (vào / ra / bỏ qua trùng)
const C_KHONG = '#DC2626'  // đỏ: vào thiếu bảo hộ (cổng cũ); nghi giả mạo, hồ sơ an toàn chưa đủ
const C_VANG = '#D97706'   // vàng: chưa nhận ra, nhiều người, ngoài giờ vào ca...

function HourChart({ rows, nowHour, tenDo }) {
  const used = rows.filter((r) => r.xanh + r.do + r.vang > 0).map((r) => r.gio)
  const from = Math.min(6, ...used)
  const to = Math.max(18, nowHour, ...used)
  return (
    <BieuDoCot cot={rows.filter((r) => r.gio >= from && r.gio <= to).map((r) => ({
      khoa: r.gio, nhan: <>{r.gio}h</>, nay: r.gio === nowHour,
      chu: `${r.gio} giờ: ${r.xanh} đã ghi công, ${r.do} ${tenDo.toLowerCase()}, ${r.vang} cần làm lại`,
      phan: [[C_VANG, r.vang], [C_KHONG, r.do], [C_DAT, r.xanh]],
    }))} />
  )
}

function GateCard({ last, xemLuot = true }) {
  const st = useGateStatus()
  const ws = useWsState()
  const [, sentence, tone] = trangThaiCong(st, ws)
  return (
    <Card title="Trạng thái cổng" className="h-100">
      <div className={`note ${tone === 'ok' ? 'ok' : tone === 'bad' ? 'bad' : 'warn'}`} style={{ fontWeight: 600 }}>
        <span className={`gate-pill ${tone}`} style={{ background: 'transparent', borderColor: 'transparent', padding: 0, height: 'auto' }}><i /></span>
        {sentence}
      </div>
      {xemLuot && <div className="small muted mt-3 mb-2">Lượt gần nhất</div>}
      {!xemLuot ? null : last ? (
        <div className="d-flex gap-3 align-items-center">
          {last.anh ? <img className="thumb" style={{ width: 64, height: 84 }} src={last.anh} alt="" />
            : <span className="thumb thumb--empty" style={{ width: 64, height: 84 }}><ImageOff size={18} strokeWidth={1.5} /></span>}
          <div style={{ minWidth: 0 }}>
            <div className="person__name">{last.cong_nhan?.ten ?? (MAT[last.trang_thai_mat] ?? ['Không nhận ra'])[0]}</div>
            <div className="small muted num mono-meta mb-2">{gio(last.thoi_diem)}{last.cong_nhan ? ` · ${last.cong_nhan.ma}` : ''}</div>
            <StatusBadge map={KET_QUA} value={last.ket_qua} />
          </div>
        </div>
      ) : <div className="small muted">Chưa có lượt nào.</div>}
      <Link to="/man-hinh-cong" className="btn btn-primary w-100 mt-3"><MonitorPlay size={16} strokeWidth={1.5} />Mở màn hình cổng</Link>
    </Card>
  )
}

/**
 * DA5: số vi phạm bắt đầu trong hôm nay, không tính báo nhầm (backend: tổ trưởng chỉ đếm tổ mình; không gồm có mặt nhưng chưa chấm công).
 * Có tin vi phạm thì components/vipham/ThongBaoViPham.jsx làm mới mọi truy vấn ['vi-pham', ...], kể cả số này.
 */
function ViPhamCard() {
  const { today } = useWebConfig()
  const laToTruong = useSelector(selectUser)?.vai_tro === 'to_truong'
  const query = { ngay: today, so_dong: 1 }
  const { data, isLoading } = useQuery({
    queryKey: ['vi-pham', query], queryFn: () => layDanhSachViPham(query), staleTime: 0, refetchInterval: 60_000,
  })
  const so = data && data.tong - (data.so_bao_nham ?? 0)
  return (
    <Link to="/vi-pham" className="stat-link" aria-label="Mở trang Vi phạm">
      <StatCard icon={TriangleAlert} tone={so ? 'bad' : 'ok'} label="Vi phạm hôm nay" value={so} loading={isLoading}
        sub={data ? (!so ? 'chưa có vi phạm nào' : laToTruong ? 'của công nhân trong tổ' : 'thiếu mũ, áo hoặc người lạ, lỗi khác') : ''} />
    </Link>
  )
}

// loại vi phạm của biểu đồ 7 ngày, từ dưới lên. Ba màu cạnh nhau vẫn phân biệt được khi mù màu và đủ đậm trên nền trắng (đã đo)
const LOAI_TRONG_NGAY = [['thieu_bao_ho', 'Thiếu mũ hoặc áo', '#B91C1C'], ['nguoi_la', 'Người lạ', '#D97706'], ['ghi_tay', 'Ghi bằng tay', '#2563EB']]

/**
 * DA6: vi phạm đã xác minh là Đúng trong 7 ngày gần nhất, tính theo ngày xảy ra, hôm nay ở cuối (máy chủ đếm; tổ trưởng chỉ đếm tổ mình).
 * Tự làm mới khi có tin vi phạm như ViPhamCard.
 */
function ViPham7NgayCard() {
  const laToTruong = useSelector(selectUser)?.vai_tro === 'to_truong'
  const soCho = useSoChoXacMinh()
  const { data } = useQuery({ queryKey: ['vi-pham', 'theo-ngay'], queryFn: layViPhamTheoNgay, staleTime: 0, refetchInterval: 60_000 })
  const ds = data?.ds ?? []
  const so = ds.reduce((t, d) => t + LOAI_TRONG_NGAY.reduce((n, [k]) => n + d[k], 0), 0)
  return (
    <Card className="chart-card" title="Vi phạm đã xác minh, 7 ngày qua" sub={data ? `${so} vi phạm đúng${laToTruong ? ' của tổ' : ''}` : ' '}
      end={<div className="legend">{LOAI_TRONG_NGAY.map(([k, ten, mau]) => <span key={k}><i style={{ background: mau }} />{ten}</span>)}</div>}>
      {!data ? <Skeleton height={220} /> : (
        <BieuDoCot coSo cot={ds.map((d, i) => ({
          khoa: d.ngay, nhan: ngay(d.ngay).slice(0, 5), nay: i === ds.length - 1,
          chu: `${thuNgay(d.ngay)}: ${LOAI_TRONG_NGAY.map(([k, ten]) => `${d[k]} ${ten.toLowerCase()}`).join(', ')}`,
          phan: LOAI_TRONG_NGAY.map(([k, , mau]) => [mau, d[k]]).reverse(),
        }))} />
      )}
      {soCho > 0 && (
        <Link to="/vi-pham?ngay=&trang_thai=cho_xac_minh" className="note warn mt-3">
          <TriangleAlert size={16} />Còn {soCho} vi phạm chờ xác minh, chưa tính ở đây<ChevronRight size={16} className="ms-auto" />
        </Link>
      )}
    </Card>
  )
}

/**
 * DA3: công nhân đang làm theo màu điều kiện vào làm hôm nay (bấm -> danh sách công nhân đã lọc) và 10 mục hồ sơ sắp hết
 * hạn gần nhất (backend bỏ mục sức khoẻ với người không có quyền xem sức khoẻ).
 */
function DieuKienCards({ dem, sapHetHan }) {
  return (
    <div className="grid grid-1-2 mb-3">
      <Card title="Điều kiện vào làm hôm nay" sub="công nhân đang làm">
        <div className="d-flex flex-column gap-2">
          {['xanh', 'vang', 'do'].map((m) => {
            const [text, tone] = DIEU_KIEN[m]
            return (
              <Link key={m} to={`/cong-nhan?dieu_kien=${m}`} className="d-flex align-items-center gap-2 py-1"
                style={{ color: 'var(--text)', textDecoration: 'none' }}>
                <Pill tone={tone}>{text}</Pill>
                <b className="num ms-auto" style={{ fontSize: 18 }}>{dem[m] ?? 0}</b>
                <ChevronRight size={16} strokeWidth={1.5} className="muted" />
              </Link>
            )
          })}
        </div>
      </Card>
      <Card title="Sắp hết hạn" sub={sapHetHan.length ? `${sapHetHan.length} mục gần nhất` : ''} flush>
        {!sapHetHan.length ? <EmptyState icon={CalendarClock} title="Không có hồ sơ sắp hết hạn" text="Chứng chỉ, lần khám, hợp đồng sắp hết hạn sẽ hiện ở đây." />
          : (
            <div className="table-wrap no-max"><table className="sg-table">
              <tbody>
                {sapHetHan.map((x) => (
                  <tr key={`${x.worker_id}-${x.loai}-${x.mo_ta}`}>
                    <td><Person name={x.ho_ten} code={x.ma} workerId={x.worker_id} to={`/cong-nhan/${x.worker_id}?tab=${x.tab}`} /></td>
                    <td>
                      <Pill tone={(VIEC[x.loai] ?? [])[1] ?? 'warn'}>{(VIEC[x.loai] ?? [x.ten_loai])[0]}</Pill>
                      <div className="small muted mt-1">{x.mo_ta}</div>
                    </td>
                    <td className="right nowrap num">
                      {ngay(x.han)}
                      <div className="small muted">{x.so_ngay === 0 ? 'hôm nay' : `còn ${x.so_ngay} ngày`}</div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table></div>
          )}
      </Card>
    </div>
  )
}

// ─── trang ─────────────────────────────────────────────────────────────────────
export default function DashboardPage() {
  const qc = useQueryClient()
  const { tz, chiKhuonMat } = useWebConfig()
  const [checkId, setCheckId] = useState(null)
  const lastTop = useRef(null)
  const [newIds, setNewIds] = useState([])
  const reloadTimer = useRef(null)

  const co = useQuyen()
  // Không có quyền xem bảng công (giám sát an toàn, quyết định duyệt DA3): backend không trả số liệu chấm công, lượt
  // cổng; trang chỉ có số công nhân, Việc cần xử lý, điều kiện vào làm và trạng thái cổng.
  const xemCong = co(Q.CHAM_CONG_XEM)
  const xemViPham = co(Q.VI_PHAM_XEM)
  const { data, isLoading } = useQuery({ queryKey: ['tong-quan'], queryFn: layTongQuan, refetchInterval: 60_000 })

  // lượt mới (WebSocket) -> tải lại số liệu (gộp nhiều sự kiện liền nhau)
  useGateEvents((ev) => {
    if (ev.loai !== 'luot') return
    clearTimeout(reloadTimer.current)
    reloadTimer.current = setTimeout(() => qc.invalidateQueries({ queryKey: ['tong-quan'] }), 300)
  })
  useEffect(() => () => clearTimeout(reloadTimer.current), [])

  const luot = data?.luot_moi_nhat ?? []
  useEffect(() => {
    if (!luot.length) return
    if (lastTop.current !== null) setNewIds(luot.filter((c) => c.id > lastTop.current).map((c) => c.id))
    lastTop.current = luot[0].id
  }, [luot])

  const nowHour = Number(new Intl.DateTimeFormat('en-GB', { hour: '2-digit', hour12: false, timeZone: tz }).format(new Date()))
  const d = data ?? {}
  // Cổng chỉ khuôn mặt (backend trả che_do): không có "không đạt bảo hộ"; nghi giả mạo và hồ sơ chưa đủ là số riêng
  const chi = data ? d.che_do === 'chi_khuon_mat' : chiKhuonMat
  const tenDo = chi ? 'Bị từ chối' : 'Không đạt'

  // số thẻ -> lưới; 7 thẻ thì chia 4 cột, thẻ cuối rộng gấp đôi cho kín hàng (màn hình hẹp 2 cột cũng kín)
  const soThe = (chi ? 6 : 5) + (xemViPham ? 1 : 0)
  const viecCard = (
    <Link to="/viec-can-xu-ly" className={`stat-link${soThe === 7 && xemCong ? ' rong-2' : ''}`} aria-label="Mở danh sách Việc cần xử lý">
      <StatCard icon={ListTodo} tone={d.viec_can_xu_ly ? 'warn' : 'ok'} label="Việc cần xử lý" value={d.viec_can_xu_ly}
        loading={isLoading} sub={data ? (d.viec_can_xu_ly ? (xemCong ? 'thiếu giờ ra, muộn / sớm / vắng chưa có phép, chưa chấm công, phép chờ duyệt, hồ sơ an toàn' : 'hồ sơ an toàn, đồ bảo hộ') : 'không có việc tồn') : ''} />
    </Link>
  )

  if (!xemCong) {
    return (
      <div className="page">
        <PageHead title="Tổng quan hôm nay" sub={data ? thuNgay(data.ngay) : ' '} />
        <div className="grid grid-2-1 start mb-3">
          <div>
            <div className="grid grid-3 mb-3">
              <StatCard icon={Users} tone="neutral" label="Công nhân đang làm" value={d.so_cong_nhan} loading={isLoading}
                sub="trong danh sách đang làm việc" />
              {xemViPham && <ViPhamCard />}
              {viecCard}
            </div>
            {xemViPham && <ViPham7NgayCard />}
          </div>
          <div><GateCard xemLuot={false} /></div>
        </div>
        {d.dieu_kien_hom_nay && <DieuKienCards dem={d.dieu_kien_hom_nay} sapHetHan={d.sap_het_han ?? []} />}
      </div>
    )
  }

  return (
    <div className="page">
      <PageHead title="Tổng quan hôm nay" sub={data ? thuNgay(data.ngay) : ' '} />

      <div className={`grid grid-${soThe === 7 ? 4 : soThe} mb-3`}>
        <StatCard icon={Users} tone="neutral" label="Công nhân đang làm" value={d.so_cong_nhan} loading={isLoading}
          sub="trong danh sách đang làm việc" />
        <StatCard icon={LogIn} tone="ok" label="Đã vào hôm nay" value={d.da_vao} loading={isLoading}
          sub={data ? `${d.da_vao}/${d.so_cong_nhan} công nhân` : ''} />
        <StatCard icon={UserCheck} tone="primary" label="Đang có mặt" value={d.dang_co_mat} loading={isLoading}
          sub={data ? (d.da_vao ? `${d.da_vao - d.dang_co_mat} người đã ra về` : 'chưa ai vào') : ''} />
        {chi ? (
          <>
            <StatCard icon={ShieldAlert} tone={d.nghi_gia_mao ? 'bad' : 'neutral'} label="Nghi giả mạo" value={d.nghi_gia_mao}
              loading={isLoading}
              sub={data ? `${d.chua_xac_thuc} lượt phải thử lại · trong ${d.so_luot} lượt` : ''} />
            <StatCard icon={FileWarning} tone={d.khong_du_dieu_kien ? 'warn' : 'neutral'} label="Không đủ điều kiện"
              value={d.khong_du_dieu_kien} loading={isLoading} sub={data ? 'hồ sơ an toàn chưa đủ, chưa ghi công' : ''} />
          </>
        ) : (
          <StatCard icon={ClipboardX} tone="bad" label="Lượt không đạt hôm nay" value={d.luot_khong_dat} loading={isLoading}
            sub={data ? `vào thiếu bảo hộ · trong ${d.so_luot} lượt` : ''} />
        )}
        {xemViPham && <ViPhamCard />}
        {viecCard}
      </div>

      {d.dieu_kien_hom_nay && <DieuKienCards dem={d.dieu_kien_hom_nay} sapHetHan={d.sap_het_han ?? []} />}

      <div className="grid grid-2-1 mb-3">
        <Card title="Lượt kiểm tra theo giờ hôm nay"
          end={<div className="legend"><span><i style={{ background: C_DAT }} />Đã ghi công</span><span><i style={{ background: C_KHONG }} />{tenDo}</span><span><i style={{ background: C_VANG }} />Cần làm lại</span></div>}>
          {isLoading ? <Skeleton height={220} /> : <HourChart rows={d.luot_theo_gio ?? []} nowHour={nowHour} tenDo={tenDo} />}
        </Card>
        <GateCard last={luot[0]} />
      </div>

      <div className="grid grid-2-1 start">
        <Card title="Lượt kiểm tra mới nhất" sub="cập nhật trực tiếp" flush
          end={<Link to="/lich-su" className="btn btn-text btn-sm">Xem tất cả</Link>}>
          {isLoading ? <div className="sg-card__body"><Skeleton height={44} /><Skeleton height={44} style={{ marginTop: 12 }} /></div>
            : !luot.length ? <EmptyState icon={ScanFace} title="Chưa có lượt kiểm tra nào" text="Lượt kiểm tra ở cổng sẽ hiện ở đây ngay khi có người đứng vào." />
              : (
                <div className="table-wrap no-max"><table className="sg-table">
                  <tbody>
                    {luot.map((c) => (
                      <tr key={c.id} className={`clickable${newIds.includes(c.id) ? ' flash' : ''}`} onClick={() => setCheckId(c.id)}>
                        <td className="shrink">
                          {c.anh ? <img className="thumb" src={c.anh} alt="" loading="lazy" /> : <span className="thumb thumb--empty"><ImageOff size={17} strokeWidth={1.5} /></span>}
                        </td>
                        <td>
                          {c.cong_nhan
                            ? <div className="person__text"><span className="person__name">{c.cong_nhan.ten}</span><span className="person__sub num">{c.cong_nhan.ma}</span></div>
                            : <span className={MAT[c.trang_thai_mat]?.[1] === 'bad' ? 'text-bad' : 'text-warn'} style={{ fontWeight: 600 }}>
                              {(MAT[c.trang_thai_mat] ?? ['Không nhận ra'])[0]}</span>}
                        </td>
                        <td>
                          <StatusBadge map={KET_QUA} value={c.ket_qua} />
                          {c.thieu.length > 0 && <div className="small text-bad mt-1">{thieuText(c.thieu)}</div>}
                        </td>
                        <td className="muted nowrap">{(HANH_DONG[c.hanh_dong] ?? [''])[0]}</td>
                        <td className="right num mono-meta" style={{ fontWeight: 600 }}>{gio(c.thoi_diem, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table></div>
              )}
        </Card>
        <div>
          {xemViPham && <div className="mb-3"><ViPham7NgayCard /></div>}
          <Card title="Đang có mặt" sub={data ? `${d.dang_co_mat_ds.length} người` : ''} flush>
            {isLoading ? <div className="sg-card__body"><Skeleton height={40} /></div>
              : !d.dang_co_mat_ds.length ? <EmptyState icon={DoorOpen} title="Chưa có ai đang có mặt" text={chi ? 'Công nhân được nhận ra ở cổng sẽ được ghi giờ vào và hiện ở đây.' : 'Công nhân qua cổng đủ bảo hộ sẽ được ghi giờ vào và hiện ở đây.'} />
                : (
                  <div className="table-wrap no-max"><table className="sg-table">
                    <tbody>
                      {d.dang_co_mat_ds.map((p) => (
                        <tr key={p.worker_id}>
                          <td><Person name={p.ho_ten} code={p.ma} sub={p.to_doi} workerId={p.worker_id} to={`/cong-nhan/${p.worker_id}`} /></td>
                          <td className="right num"><Pill tone="ok">vào {p.gio_vao}</Pill></td>
                        </tr>
                      ))}
                    </tbody>
                  </table></div>
                )}
          </Card>
        </div>
      </div>
      <CheckDetailModal id={checkId} onHide={() => setCheckId(null)} />
    </div>
  )
}
