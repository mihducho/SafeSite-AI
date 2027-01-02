import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Button } from 'react-bootstrap'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  BellOff, CalendarPlus, CalendarSearch, Check, CircleCheckBig, ClipboardList, DoorClosed, FileSignature, HardHat, HeartPulse, IdCard, ShieldX, X,
} from 'lucide-react'
import { boQuaChuaChamCong, huyPhep, layViecCanXuLy, xacNhanKhongPhep, xacNhanVang, xuLyNhieuPhep } from '../api/endpoints.js'
import LeaveModal from '../components/common/LeaveModal.jsx'
import ManualAttendanceModal from '../components/common/ManualAttendanceModal.jsx'
import ReasonModal from '../components/common/ReasonModal.jsx'
import { Card, EmptyRow, PageHead, Person, Pill, Segmented, SkeletonRows } from '../components/common/ui.jsx'
import { useLamMoiCong } from '../hooks/useLamMoiCong.js'
import { useWebConfig } from '../hooks/useWebConfig.js'
import { useGateEvents } from '../lib/events.js'
import { ngay, thuNgay } from '../lib/format.js'
import { VIEC } from '../lib/labels.js'
import { toast } from '../lib/toast.js'
import { Q, useQuyen } from '../lib/quyen.js'

/** Bộ lọc theo loại, mỗi loại hiện khi tài khoản xử lý được loại đó (backend cũng chỉ trả các loại này) */
const LOC = [
  ['thieu_gio_ra', [Q.CHAM_CONG_SUA]],
  ['di_muon_khong_phep', [Q.CHAM_CONG_SUA, Q.PHEP_DE_NGHI]],
  ['ve_som_khong_phep', [Q.CHAM_CONG_SUA, Q.PHEP_DE_NGHI]],
  ['vang_khong_phep', [Q.CHAM_CONG_SUA, Q.PHEP_DE_NGHI]],
  ['co_mat_chua_cham_cong', [Q.CHAM_CONG_SUA, Q.PHEP_DE_NGHI], true],   // DA5: chỉ khi có mục, vì nhiều nơi không bật giám sát
  ['phep_cho_duyet', [Q.PHEP_DUYET]],
  ['nghi_phep_van_di_lam', [Q.PHEP_DUYET], true],   // DA7
  // DA3 hồ sơ an toàn: chỉ hiện nút lọc khi có mục (backend lọc theo quyền: chứng chỉ -> chung_chi.sua, sức khoẻ ->
  // suc_khoe.chi_tiet, hợp đồng -> cong_nhan.sua)
  ['chung_chi_het_han', [Q.CHUNG_CHI_XEM], true],
  ['thieu_chung_chi', [Q.CHUNG_CHI_XEM], true],
  ['chung_chi_sap_het_han', [Q.CHUNG_CHI_XEM], true],
  ['kham_qua_han', [Q.SUC_KHOE], true],
  ['kham_khong_du', [Q.SUC_KHOE], true],
  ['kham_sap_den_han', [Q.SUC_KHOE], true],
  ['hop_dong_het_han', [Q.CONG_NHAN_SUA], true],
  ['hop_dong_sap_het_han', [Q.CONG_NHAN_SUA], true],
  ['bao_ho_den_han_thay', [Q.CHUNG_CHI_XEM], true],
]

/** Mục hồ sơ (có tab): nút mở đúng tab ở trang chi tiết công nhân */
const MO_HO_SO = {
  'ho-so-an-toan': ['Mở hồ sơ an toàn', IdCard],
  'suc-khoe': ['Mở hồ sơ sức khoẻ', HeartPulse],
  'hop-dong': ['Mở hợp đồng', FileSignature],
  'bao-ho': ['Mở đồ bảo hộ', HardHat],
}

/** Phép chờ duyệt: phép xin từ ngày đến ngày là MỘT việc, Duyệt / Từ chối áp dụng cho cả đợt. mo_ta của việc đó đã ghi số ngày, từ ngày, đến ngày */
const laDot = (x) => x.so_ngay > 1
const xuLyPhep = async (viec, x, lyDo) => {
  const { ds: [p] } = await xuLyNhieuPhep(viec, x.phep_ids, lyDo)
  return `${p.mo_ta}${laDot(x) ? `, ${x.so_ngay} ngày` : ''}`
}

/** Giá trị điền sẵn của hộp Thêm phép theo loại việc. */
const phepMacDinh = (x) => {
  if (x.loai === 'vang_khong_phep') return { loai: 'nghi_ca_ngay', ngay: x.ngay }
  if (x.loai === 'di_muon_khong_phep') return { loai: 'di_muon', ngay: x.ngay, den_gio: x.gio_vao ?? '' }
  return { loai: 've_som', ngay: x.ngay, tu_gio: x.gio_ra ?? '' }
}

/**
 * Việc cần xử lý (Q9, Q14, Q21): ngày thiếu giờ ra; ngày đi muộn / về sớm chưa có phép quá ngưỡng; ngày vắng chưa có phép;
 * phép chờ duyệt (DA2); người có mặt nhưng chưa chấm công (DA5, DA7: chỉ là lời nhắc, tổ trưởng xem để nhắc người của tổ);
 * có phép nghỉ nhưng vẫn đi làm (DA7) (do backend xét theo quyền và tổ của người xem, giao diện không tự tính). Mỗi mục có
 * nút xử lý nhanh theo quyền; xử lý xong (nhập giờ ra, thêm giờ công, thêm phép, xác nhận không phép, duyệt / từ chối /
 * huỷ phép, bỏ qua) thì mục tự biến mất.
 */
export default function TodoPage() {
  const navigate = useNavigate()
  const co = useQuyen()
  const [params] = useSearchParams()
  const cfg = useWebConfig()
  const lamMoi = useLamMoiCong()
  const [loc, setLoc] = useState(() => params.get('loai') ?? '')
  const [tuChoi, setTuChoi] = useState(null)
  const [dayModal, setDayModal] = useState(null)   // { item }
  const [leave, setLeave] = useState(null)
  const [confirm, setConfirm] = useState(null)
  const [boQua, setBoQua] = useState(null)
  const [huy, setHuy] = useState(null)   // phép nghỉ cần huỷ vì ngày đó vẫn đi làm
  const { data, isLoading } = useQuery({ queryKey: ['viec-can-xu-ly'], queryFn: layViecCanXuLy, refetchInterval: 60_000 })
  // lượt bị từ chối vì sắp hết ca / hết giờ cũng có thể thành lời nhắc mới
  useGateEvents((ev) => { if (ev.loai === 'luot' && (ev.ghi_cong || ['sap_het_ca', 'ngoai_gio_vao'].includes(ev.ly_do_ghi))) lamMoi() })

  const ds = data?.ds ?? []
  const rows = loc ? ds.filter((x) => x.loai === loc) : ds
  const dem = (k) => ds.filter((x) => x.loai === k).length
  const worker = (x) => ({ id: x.worker_id, ma: x.ma, ten: x.ho_ten })
  const moNgay = (x) => navigate(`/bang-cong?ngay=${x.ngay}&cn=${x.worker_id}`)
  const locDuoc = LOC.filter(([k, ma, chiKhiCo]) => co(...ma) && (!chiKhiCo || dem(k) > 0 || loc === k))
  const duyet = async (x) => {
    try {
      toast.success(`Đã duyệt phép của ${x.ho_ten}: ${await xuLyPhep('duyet', x)}`)
      lamMoi()
    } catch (err) {
      toast.error(err.message)
    }
  }

  return (
    <div className="page">
      <PageHead title="Việc cần xử lý" sub={data ? `${ds.length} việc` : ' '} />
      <div className="d-flex align-items-center gap-2 flex-wrap mb-3">
        <Segmented ariaLabel="Lọc theo loại" value={loc} onChange={setLoc} options={[
          { value: '', label: `Tất cả (${ds.length})` },
          ...locDuoc.map(([k]) => ({ value: k, label: `${VIEC[k][0]} (${dem(k)})` })),
        ]} />
      </div>
      <Card flush>
        <div className="table-wrap">
          <table className="sg-table">
            <thead><tr><th>Loại</th><th>Công nhân</th><th>Ngày</th><th>Nội dung</th><th className="right shrink">Xử lý</th></tr></thead>
            <tbody>
              {isLoading ? <SkeletonRows cols={5} rows={4} />
                : !rows.length ? (
                  <EmptyRow colSpan={5} icon={CircleCheckBig} title="Không có việc nào cần xử lý"
                    text="Ngày thiếu giờ ra, ngày đi muộn / về sớm, ngày vắng chưa có phép, người có mặt nhưng chưa chấm công, người có phép nghỉ nhưng vẫn đi làm, phép chờ duyệt và hồ sơ an toàn hết hạn / sắp hết hạn sẽ hiện ở đây." />
                ) : rows.map((x) => {
                  const [ten, tone] = VIEC[x.loai] ?? [x.ten_loai, 'neutral']
                  return (
                    <tr key={`${x.loai}-${x.worker_id}-${x.ngay}-${x.phep_id ?? ''}-${x.mo_ta}`}>
                      <td className="nowrap"><Pill tone={tone}>{ten}</Pill></td>
                      <td><Person name={x.ho_ten} code={x.ma} workerId={x.worker_id} to={`/cong-nhan/${x.worker_id}`} /></td>
                      <td className="nowrap num">
                        {x.tab ? (x.han ? <><div className="small muted">Hạn</div>{thuNgay(x.han)}</> : 'Hôm nay') : thuNgay(x.ngay)}
                        {laDot(x) && <div>đến {ngay(x.den_ngay)}</div>}
                      </td>
                      <td className="viec-noi">
                        {x.mo_ta}
                        {x.nguoi_de_nghi && <div className="small muted">Người đề nghị: {x.nguoi_de_nghi}</div>}
                      </td>
                      <td className="right shrink">
                        <div className="viec-nut d-inline-flex gap-2 align-items-center justify-content-end">
                          {x.tab ? (() => {
                            // chỉ xem chứng chỉ (ban chỉ huy, tổ trưởng): "Xem", tab không có nút thêm / sửa / thu hồi
                            const chiXem = !co(Q.CHUNG_CHI_SUA)
                            const [nhan, Icon] = x.tab === 'ho-so-an-toan' && chiXem ? ['Xem hồ sơ an toàn', IdCard]
                              : x.tab === 'bao-ho' && chiXem ? ['Xem đồ bảo hộ', HardHat]
                                : MO_HO_SO[x.tab] ?? ['Mở hồ sơ', IdCard]
                            return <Button size="sm" onClick={() => navigate(`/cong-nhan/${x.worker_id}?tab=${x.tab}`)}><Icon size={15} />{nhan}</Button>
                          })() : x.loai === 'phep_cho_duyet' ? (
                            <>
                              <Button size="sm" onClick={() => duyet(x)}><Check size={15} />Duyệt{laDot(x) ? ' cả đợt' : ''}</Button>
                              <Button size="sm" variant="secondary" onClick={() => setTuChoi(x)}><X size={15} />Từ chối{laDot(x) ? ' cả đợt' : ''}</Button>
                            </>
                          ) : x.loai === 'nghi_phep_van_di_lam' ? (
                            <Button size="sm" onClick={() => setHuy(x)}><X size={15} />Huỷ phép</Button>
                          ) : x.loai === 'thieu_gio_ra' ? (
                            co(Q.CHAM_CONG_SUA) && <Button size="sm" onClick={() => setDayModal(x)}><DoorClosed size={15} />Nhập giờ ra</Button>
                          ) : x.loai === 'co_mat_chua_cham_cong' ? (
                            co(Q.CHAM_CONG_SUA) && (
                              <>
                                <Button size="sm" onClick={() => setDayModal(x)}><CalendarPlus size={15} />Thêm giờ công</Button>
                                <Button size="sm" variant="secondary" onClick={() => setBoQua(x)}><BellOff size={15} />Bỏ qua</Button>
                              </>
                            )
                          ) : (
                            <>
                              {co(Q.PHEP_DE_NGHI) && <Button size="sm" onClick={() => setLeave(x)}><ClipboardList size={15} />Thêm phép</Button>}
                              {co(Q.CHAM_CONG_SUA) && <Button size="sm" variant="secondary" onClick={() => setConfirm(x)}><ShieldX size={15} />Xác nhận không phép</Button>}
                            </>
                          )}
                          {co(Q.CHAM_CONG_XEM) && !x.tab && (
                            <Button size="sm" variant="secondary" className="btn-icon" title="Mở ngày công" aria-label="Mở ngày công"
                              onClick={() => moNgay(x)}><CalendarSearch size={15} /></Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
            </tbody>
          </table>
        </div>
        <div className="sg-card__foot"><span>Đi muộn / về sớm chưa có phép chỉ hiện khi quá {cfg.nguongGiaiTrinh} phút; về sớm chỉ xét khi ca của ngày đó đã kết thúc. Vắng chưa có phép xét trong {cfg.vangXetToiDa} ngày gần nhất, đến hôm qua. Có mặt nhưng chưa chấm công là lời nhắc từ camera phòng lab, hoặc từ lượt quét ở cổng lúc cuối ca và sau giờ làm; tự mất khi đã có giờ công.</span></div>
      </Card>

      {dayModal && (
        <ManualAttendanceModal worker={worker(dayModal)} ngay={dayModal.ngay} focusSegmentId={dayModal.segment_id}
          onClose={() => setDayModal(null)} />
      )}
      {leave && (
        <LeaveModal worker={worker(leave)} onClose={() => setLeave(null)} defaults={phepMacDinh(leave)} />
      )}
      {tuChoi && (
        <ReasonModal title={`Từ chối phép của ${tuChoi.ho_ten}${laDot(tuChoi) ? `, cả ${tuChoi.so_ngay} ngày` : ` ngày ${ngay(tuChoi.ngay)}`}?`} confirmLabel="Từ chối phép" variant="danger"
          message={<>{tuChoi.mo_ta}. Phép bị từ chối không có tác dụng, ngày công giữ nguyên; người đề nghị xem được lý do.</>}
          placeholder="vd Đang cao điểm đổ bê tông, đề nghị đổi sang ngày khác"
          onConfirm={async (lyDo) => { toast.success(`Đã từ chối phép: ${await xuLyPhep('tu_choi', tuChoi, lyDo)}`); lamMoi() }}
          onClose={() => setTuChoi(null)} />
      )}
      {huy && (
        <ReasonModal title={`Huỷ phép nghỉ của ${huy.ho_ten} ngày ${ngay(huy.ngay)}?`} variant="danger" confirmLabel="Huỷ phép" cancelLabel="Đóng"
          message={<>{huy.mo_ta}. Công của ngày này tính theo giờ vào, giờ ra nên không đổi. Lý do được ghi vào nhật ký.</>}
          placeholder="vd Đã đi làm, không nghỉ nữa"
          onConfirm={async (lyDo) => { await huyPhep(huy.phep_id, lyDo); toast.success(`Đã huỷ phép nghỉ của ${huy.ho_ten}`); lamMoi() }}
          onClose={() => setHuy(null)} />
      )}
      {boQua && (
        <ReasonModal title={`Bỏ qua lời nhắc của ${boQua.ho_ten} ngày ${ngay(boQua.ngay)}?`} confirmLabel="Bỏ qua"
          message={<>{boQua.mo_ta}. Ngày này không nhắc lại nữa. Bảng công giữ nguyên, lý do được ghi vào nhật ký.</>}
          placeholder="vd Vào lấy đồ rồi về, hôm đó không làm việc"
          onConfirm={async (lyDo) => { await boQuaChuaChamCong(boQua.worker_id, boQua.ngay, lyDo); toast.success('Đã bỏ qua lời nhắc'); lamMoi() }}
          onClose={() => setBoQua(null)} />
      )}
      {confirm?.loai === 'vang_khong_phep' ? (
        <ReasonModal title={`Xác nhận ${confirm.ho_ten} vắng không phép ngày ${ngay(confirm.ngay)}?`} required={false} confirmLabel="Xác nhận không phép"
          message="Ngày này rời khỏi danh sách Việc cần xử lý, vẫn tính là vắng (ngày công 0) và ghi vào nhật ký."
          placeholder="vd Đã gọi điện, không có lý do nghỉ"
          onConfirm={async (lyDo) => { await xacNhanVang(confirm.worker_id, confirm.ngay, lyDo); toast.success('Đã xác nhận vắng không phép'); lamMoi() }}
          onClose={() => setConfirm(null)} />
      ) : confirm && (
        <ReasonModal title={`Xác nhận ${confirm.ho_ten} không có phép?`} required={false} confirmLabel="Xác nhận không phép"
          message={<>{confirm.mo_ta} ({thuNgay(confirm.ngay)}). Ngày này rời khỏi danh sách Việc cần xử lý, vẫn tính là đi muộn / về sớm không phép và ghi vào nhật ký.</>}
          placeholder="vd Đã nhắc nhở, không có giấy phép"
          onConfirm={async (lyDo) => { await xacNhanKhongPhep(confirm.attendance_id, lyDo); toast.success('Đã xác nhận không phép'); lamMoi() }}
          onClose={() => setConfirm(null)} />
      )}
    </div>
  )
}
