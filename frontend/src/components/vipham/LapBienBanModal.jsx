import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, Modal, Spinner } from 'react-bootstrap'
import { Link, useNavigate } from 'react-router-dom'
import { CircleAlert, FileText, Info } from 'lucide-react'
import { lapBienBan, layGoiYBienBan } from '../../api/endpoints.js'
import { toast } from '../../lib/toast.js'
import { Skeleton } from '../common/ui.jsx'
import { DanhSachViPham, LanThu, chonHopLe } from './BienBanChung.jsx'

/** Bấm Lập biên bản ở một vi phạm: chọn sẵn các vi phạm đúng cùng ngày của người đó, cho biết trước là lần thứ mấy, rồi tạo bản nháp. */
export default function LapBienBanModal({ viPhamId, onClose }) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [bo, setBo] = useState([])   // id các vi phạm người dùng bỏ ra
  // khoá riêng, không thuộc ['vi-pham']: lập xong thì các màn hình tải lại, còn gợi ý này không hỏi lại nữa (vi phạm đã nằm trong biên bản)
  const { data: g, error, refetch } = useQuery({
    queryKey: ['goi-y-bien-ban', viPhamId], queryFn: () => layGoiYBienBan(viPhamId), staleTime: 0, gcTime: 0, retry: false, meta: { silent: true },
  })
  const lap = useMutation({
    mutationFn: lapBienBan,
    meta: { silent: true },
    onSuccess: (b) => {
      qc.invalidateQueries({ queryKey: ['vi-pham'] })
      toast.success('Đã tạo bản nháp biên bản')
      navigate(`/vi-pham/bien-ban/${b.id}`)
    },
    onError: () => refetch(),   // thường do người khác vừa lập trước: lấy lại danh sách, hoặc bản nháp để mở
  })
  const chon = (g?.ds ?? []).filter((e) => !bo.includes(e.id))
  const loi = error?.message ?? lap.error?.message
  return (
    <Modal show onHide={onClose} centered scrollable backdrop="static">
      <Modal.Header closeButton><Modal.Title>Lập biên bản nhắc nhở</Modal.Title></Modal.Header>
      <Modal.Body>
        {!g && !error && <><Skeleton height={20} /><Skeleton height={90} style={{ marginTop: 14 }} /></>}
        {g && (
          <>
            <div className="mb-3"><b>{g.cong_nhan.ten}</b> <span className="muted num">{g.cong_nhan.ma}</span></div>
            {g.ban_nhap_id ? (
              <div className="note info"><Info size={16} />
                Người này đang có một bản nháp chưa chốt. Mở bản nháp đó để thêm vi phạm này, hoặc huỷ nó nếu không dùng nữa.
              </div>
            ) : (
              <>
                <div className="form-group-title">Vi phạm đúng trong ngày, chưa nằm trong biên bản nào</div>
                <div className="bb-ds mb-3">
                  <DanhSachViPham ds={g.ds} chon={chon.map((e) => e.id)} onDoi={(e, bat) => setBo((x) => (bat ? x.filter((i) => i !== e.id) : [...x, e.id]))} />
                </div>
                <LanThu ds={chon} cuaSo={g.cua_so_ngay} />
              </>
            )}
          </>
        )}
        {loi && <div className="note bad mt-3" role="alert"><CircleAlert size={18} />{loi}</div>}
      </Modal.Body>
      <Modal.Footer>
        <Button variant="secondary" onClick={onClose} disabled={lap.isPending}>Đóng</Button>
        {g?.ban_nhap_id ? <Link className="btn btn-primary" to={`/vi-pham/bien-ban/${g.ban_nhap_id}`}><FileText size={16} />Mở bản nháp</Link> : (
          <Button disabled={!chonHopLe(chon) || lap.isPending} onClick={() => lap.mutate(chon.map((e) => e.id))}>
            {lap.isPending ? <Spinner size="sm" /> : <FileText size={16} />}Tạo bản nháp
          </Button>
        )}
      </Modal.Footer>
    </Modal>
  )
}
