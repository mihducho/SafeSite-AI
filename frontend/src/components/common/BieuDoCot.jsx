/**
 * Biểu đồ cột chồng của trang Tổng quan: lượt kiểm tra theo giờ, vi phạm theo ngày.
 * cot = [{ khoa, nhan, chu, nay, phan: [[màu, số], ...] }]; nhan: chữ dưới cột; chu: cả câu của cột (rê chuột, trình đọc màn hình);
 * nay: cột đang diễn ra, chữ đậm; phan: phần ghi trước nằm trên. coSo: ghi tổng trên đầu cột, dùng khi ít cột.
 */
export default function BieuDoCot({ cot, coSo = false }) {
  const tong = (c) => c.phan.reduce((t, [, so]) => t + so, 0)
  const peak = Math.max(1, ...cot.map(tong))
  const top = peak <= 4 ? 4 : Math.ceil(peak / 4) * 4          // trục dọc chia 4 vạch số nguyên
  const ticks = [top, (top * 3) / 4, top / 2, top / 4, 0]
  return (
    <div className={`chart${coSo ? ' co-so' : ''}`}>
      <div className="chart__y">{ticks.map((v) => <span key={v}>{v}</span>)}</div>
      <div className="chart__plot">
        <div className="chart__gridbox">
          {ticks.map((v) => <i key={v} className={`chart__grid${v === 0 ? ' base' : ''}`} style={{ bottom: `${(v / top) * 100}%` }} />)}
        </div>
        <div className="chart__bars">
          {cot.map((c) => {
            const cao = `${(tong(c) / top) * 100}%`
            return (
              <div key={c.khoa} className="chart__col" role="img" aria-label={c.chu} title={c.chu}>
                {coSo && <span className="chart__so" style={{ bottom: cao }}>{tong(c)}</span>}
                <div className="chart__stack" style={{ height: cao }}>
                  {c.phan.map(([mau, so]) => so > 0 && <span key={mau} style={{ background: mau, flexGrow: so }} />)}
                </div>
                <span className={`chart__x${c.nay ? ' now' : ''}`}>{c.nhan}</span>
              </div>
            )
          })}
        </div>
      </div>
    </div>
  )
}
