# Logic chấm công của SafeGate — v2 (theo code đang chạy)

Tài liệu này mô tả **đúng những gì code làm** trên nhánh `main` (31/10/2026, sau khi gộp `logic-v2`), sau khi cài bộ quy tắc mới:
- **Đã cài** (Phần A backend): Q1–Q16 và Q21 (phép / giải trình).
- **Cài trước một phần Q19**: chép giờ ca vào dòng công, để sửa ca không làm đổi số liệu ngày cũ (xem mục 5).
- **Đợt 2, chưa làm**: Q17 (báo nhầm có tác dụng), phần "chỉ áp dụng từ ngày mai" của Q19, Q20 (Excel có màu, ô vắng). Q18 (ngày lễ) đã có từ DA7 bước 2 (mục 11).
- **DA1 (23/12/2026, nhánh `do-an`)**: cổng chỉ khuôn mặt làm mặc định, chống giả mạo hai bước (đang tắt), điều kiện ghi công và câu thông báo mới ở mục 2; số đếm mới của Tổng quan ở mục 14.1.
- **DA2 (23/12/2026, nhánh `do-an`)**: phép có duyệt (mục 12.2), Việc cần xử lý theo vai trò và tổ, loại mới "Phép chờ duyệt" (mục 14.2). Phân quyền: `docs/bao_cao/03_API_VA_GIAO_DIEN.md` mục 6.
- **DA3 (23/12/2026, nhánh `do-an`)**: điều kiện vào làm cài thật (chứng chỉ, khám sức khoẻ, hợp đồng) trước khi ghi VÀO (mục 2.1, 2.4); Tổng quan đếm theo màu điều kiện (mục 14.1); Việc cần xử lý thêm loại hồ sơ an toàn (mục 14.2). Quy tắc chi tiết: [NGHIEP_VU_HO_SO_AN_TOAN.md](NGHIEP_VU_HO_SO_AN_TOAN.md). Khi duyệt DA3 (24/12/2026): Giám sát an toàn mở được Tổng quan (không có số liệu chấm công) và Việc cần xử lý; mục chứng chỉ cho người xem được chứng chỉ; thêm cấp phát đồ bảo hộ và loại việc "Đồ bảo hộ đến hạn thay".
- **DA7 bước 1 (02/01/2027, nhánh `do-an`)**, chưa có nhiều ca: không tự ghi giờ vào ở cuối ca (mục 3.2) và nhắc từ lượt quét ở cổng (mục 14.2); ngày công chỉ tính khi làm từ nửa ca (mục 10); công tác không qua cổng (mục 6, 7, 8, 10); phép trùng giờ bị từ chối (mục 12.2); loại việc mới "Có phép nghỉ nhưng vẫn đi làm" (mục 14.2); cổng không lưu ảnh liên tục ngoài giờ (mục 3.6). Test: `tests/test_da7_buoc1.py`.
- **DA7 bước 2 (02/01/2027, nhánh `do-an`, migration `0007_ca_lam`)**: nhiều ca, phân ca, ca qua đêm (mục 3, 4, 5); giờ nhập tay và phép của ca đêm (mục 12); phút làm đêm (mục 8); ngày lễ, ngày ngừng việc (mục 10, 11); lịch sử tổ, các đợt làm việc (mục 13); báo cáo theo tổ của từng ngày (mục 14). Test: `tests/test_da7_buoc2.py`.
  - Người chỉ theo ca mặc định, không gặp ngày lễ hay ngày ngừng việc, không đổi tổ: mọi con số giống trước.
- **DA7 bước 3 (02/01/2027, nhánh `do-an`)**, **không đổi quy tắc tính công**: API và trang web cho ca, ca của tổ, phân ca, ngày lễ, ngày ngừng việc (mục 5.3–5.6, 11); phép từ ngày đến ngày, duyệt cả đợt (mục 12.2); chấm bù nhiều người (mục 12.4); giờ của sáng hôm sau trên web, cột Excel mới (mục 14.3); lượt không có ảnh thì nói vì sao (mục 3.6). Test: `tests/test_da7_buoc3.py`, `frontend/tests/ca_lam.spec.js`.
- Bản mô tả logic cũ (trước v2): xem lịch sử git của file này (commit `4f4697f`).

Mọi ví dụ đều đã chạy thật bằng [scripts/kich_ban_cham_cong.py](../scripts/kich_ban_cham_cong.py):
- 44 kịch bản, gọi đúng các hàm nghiệp vụ, chạy trên SQLite trong bộ nhớ, với thời điểm giả lập.
- Kết quả đầy đủ ở **Phụ lục**. Ký hiệu **[KB n]** là kịch bản số n. **T1–T25, P1–P9** là các test nghiệm thu trong [tests/test_cham_cong_v2.py](../tests/test_cham_cong_v2.py).

Mỗi quy tắc ghi theo thứ tự: **Lời** · **Điều kiện / công thức** · **Code** · **Tham số** · **Test** · **Ví dụ**.

**Làm tròn** (mọi phép so sánh đều chính xác tới giây):
- Phút muộn, phút về sớm: làm tròn **lên** (`phut_len`; ví dụ 5 phút 59 giây tính là 6 phút).
- Phút làm, phút ra ngoài, phút công tác, phút phép tính công: làm tròn **xuống** (`phut_xuong`, tính trên tổng thời gian).
- Không số nào âm.
- Code: [tinh_cong.py](../app/services/tinh_cong.py).

## Tóm tắt nhanh

- **Phiên.** Mỗi lần vào **mở một phiên**, mỗi lần ra **đóng phiên đang mở** (bảng `attendance_segments`). Vào lại không còn xoá giờ ra.
- **Dòng công.** Dòng `attendance` (một dòng mỗi công nhân mỗi ngày) chỉ là **bảng tổng hợp**, tính lại từ các phiên mỗi khi phiên hoặc phép của ngày đó thay đổi.
- **Ca của từng người, từng ngày (DA7 bước 2).** Phân ca của ngày đó → ca mặc định của tổ → ca mặc định của hệ thống. Mọi nơi hỏi chung một chỗ (mục 5.1).
- **Ca đêm (DA7 bước 2).** Công thuộc về ngày **bắt đầu** ca: vào tối ngày 10, ra sáng ngày 11 là công của ngày 10 (mục 4).
- **Hướng của lượt.** Có phiên đang mở của hôm nay, hoặc của hôm qua mà chưa quá hết ca + 4 giờ (ca đêm) → **RA**; không có → **VÀO** (mục 3.1).
- **Ghi VÀO** cần đủ: nhận ra mặt (không nghi giả mạo), kết quả lượt `KHONG_KIEM_TRA` (cổng chỉ khuôn mặt, mặc định từ DA1) hoặc bảo hộ `DAT` (chế độ cũ), công nhân đang làm và đã đồng ý, thời điểm từ `bắt đầu − 60 phút` tới trước 30 phút cuối ca (DA7). Ngoài khoảng đó thì không ghi; người quét ở cuối ca hoặc sau giờ làm mà chưa có giờ công được nhắc ở Việc cần xử lý.
- **Ghi RA** cần: nhận ra mặt (không nghi giả mạo), kết quả khác `NHIEU_NGUOI`. Không xét bảo hộ.
- **Chống trùng hai chiều.** Chưa đủ 10 phút (sửa được trên trang Ca làm) kể từ lần ghi công gần nhất, kể cả lần ghi của ca hôm trước → `bo_qua_trung`.
- **Thiếu giờ ra được lưu.** Tác vụ nền đánh dấu phiên mở quá hạn. Ngày có phiên thiếu giờ ra **không được tính ngày công** cho tới khi cán bộ xử lý.
- **Trạng thái ngày.** Một hàm backend duy nhất cho bảng công ngày, tháng, Excel và API. Vắng, nghỉ tuần, nghỉ lễ, ngừng việc, chưa đến, ngoài thời gian làm việc đều do backend tính.
- **Chấm tay theo phiên.** Thêm, sửa, huỷ phiên; bắt buộc lý do; mỗi thao tác một dòng **nhật ký có giá trị cũ / mới**.
- **Ngày công** (DA7). Là 1 khi ngày có công **và** giờ làm + công tác + phép tính công từ nửa ca trở lên; ít hơn thì 0 (mục 10).
- **Phép / giải trình.** Về sớm, đi muộn, ra ngoài công việc, nghỉ cả ngày. Có phép thì **không tính vi phạm**. Công quy đổi tính theo giờ làm thực tế, trừ khi phép có tích **"tính công"** (mục 8). Phép mới không được trùng giờ với phép đang có (DA7, mục 12.2).
- **Ngày lễ, ngày ngừng việc (DA7 bước 2).** Không đi làm thì không phải vắng, ngày công 0. Có đi làm thì tính như thường (mục 11).
- **Đổi tổ, đi làm lại (DA7 bước 2).** Các ngày đã qua giữ nguyên tổ cũ, đợt làm việc cũ (mục 13).
- **Việc cần xử lý.** Ngày thiếu giờ ra; ngày đi muộn / về sớm không phép quá 15 phút; ngày vắng chưa có phép; có mặt nhưng chưa chấm công; có phép nghỉ nhưng vẫn đi làm (DA7); các loại khác ở mục 14.2.
- **Ghi đồng thời.** Khoá theo công nhân (trong tiến trình và `SELECT … FOR UPDATE`), thử lại một lần khi lỗi. Thời điểm lượt là **lúc bắt đầu lượt**. Ảnh chỉ ghi ra đĩa **sau khi commit**.

### Các lựa chọn khi cài đặt (chỗ quy tắc chưa nói rõ)

| # | Chỗ chưa rõ | Đã chọn | Lý do |
|---|---|---|---|
| C1 | `phut_chong_trung` lưu ở đâu | Cột `shifts.phut_chong_trung`; giá trị ban đầu lấy từ `attendance.default_shift.phut_chong_trung` = 10 | Sửa được trên trang Ca làm giống các thông số ca khác |
| C2 | "Số lần ra ngoài" | Chỉ đếm khoảng trống **có phút ra ngoài > 0** | Ra ăn trưa đúng giờ nghỉ (T9) không bị tính là "ra ngoài" |
| C3 | Phép `ra_ngoai_cong_viec` **không** tính công | Phần nằm trong phép không tính ra ngoài, cũng không cộng công tác | Đã có phép thì không phải vi phạm |
| C4 | Vừa đi muộn có phép vừa về sớm có phép | Trạng thái `di_muon_co_phep`; cờ `muon_co_phep`, `som_co_phep` cho biết đủ cả hai | Q10 / Q21 chỉ có một mã trạng thái chính |
| C5 | Thứ tự xét ngày không có phiên | Ngoài thời gian làm việc → nghỉ lễ → nghỉ tuần → nghỉ phép → công tác (ngày đã tới) → ngừng việc → chưa đến → chưa vào (hôm nay, hoặc ca chưa hết) → vắng. Thứ tự đầy đủ này chốt ở DA7 bước 2 | Nghỉ phép rơi vào Chủ nhật vẫn là nghỉ tuần; ngày lễ rơi vào Chủ nhật là nghỉ lễ |
| C6 | Lượt VÀO ngoài cửa sổ mà KHONG_DAT | Báo "ngoài giờ vào" (vàng), không báo thiếu bảo hộ (đỏ) | Đằng nào cũng không vào được |
| C7 | "Lượt VÀO đạt" để tính tỷ lệ | Lượt `ghi_vao` (đã ghi giờ vào) | Đối xứng với "lượt không đạt" = lượt màn hình đỏ |
| C8 | Lời nhắc "Về sớm chưa có phép" | Không hiện khi lượt ra nằm trong giờ nghỉ (11:15–12:30) hoặc trong phép ra ngoài công việc | Tránh nhắc nhầm lúc đi ăn trưa |
| C9 | Về sớm trong "Việc cần xử lý" | Chỉ xét khi ca của ngày đó đã kết thúc; bỏ qua ngày cho nghỉ việc | Ra ăn trưa / ra ngoài rồi vào lại không phải về sớm |
| C10 | `ngay_vao_lam` mặc định | API tạo công nhân đặt bằng hôm nay; công nhân cũ chưa có thì lấy ngày tạo | Q10 |
| C11 | CSDL cũ thiếu cột mới | Từ 22/12/2026 (DA0) cấu trúc CSDL đổi bằng **Alembic** (`migrations/`). Phiên bản Alembic của CSDL khác bản mới nhất (head) → ứng dụng **không khởi động**, báo "CSDL đang ở phiên bản X, cần chạy alembic upgrade head (nhớ sao lưu trước)". Đúng phiên bản mà vẫn thiếu cột → cũng không khởi động. CSDL SQLite trong bộ nhớ (test) vẫn dùng `create_all` | `create_all` không thêm cột; tránh lỗi SQL khó hiểu, và không phải xoá dữ liệu thật để thêm cột |
| C12 | Sửa ca làm đổi số liệu ngày cũ | **Cài trước phần chép giờ ca của Q19**: dòng công giữ giờ ca lúc tạo | Bản v2 tính lại khi đọc; không chép thì ngày cũ đổi theo ca mới (hồi quy so với bản cũ) |
| C13 | P1 không nói giờ vào | Test dùng 07:02 (làm 420 khớp đề) | 07:00 sẽ cho 422 phút |
| C14 | Phép đi muộn / về sớm có trả công cho giờ vắng không (chọn ngày 31/10) | Tuỳ từng phép: ô **"Có tính công"** (mặc định **không**). Có tích thì phần vắng nằm trong phép được cộng vào công quy đổi | Trả lương giờ vắng là chính sách của công ty; ghi rõ từng phép để kế toán thấy |
| C15 | (DA7) Ngày có phiên **thiếu giờ ra**, người đó lại quét ở cuối ca | Không thêm lời nhắc quét cổng | Ngày đó đã có mục "Thiếu giờ ra", nhập giờ ra là đủ |
| C16 | (DA7) Khi nào công tác làm cho đi muộn / về sớm thành "có phép" | Chỉ khi phép công tác thật sự nằm trong phần vắng đó | Chỉ xét "phần còn lại ≤ 15 phút" thì ai muộn tới 15 phút cũng thành có phép, dù không xin phép gì |
| C17 | (DA7) Khi nào tính phút công tác cuối ca | Ngày có phiên: ngay khi đã có giờ ra. Ngày không có phiên: từ lúc hết ca | Ngày có phiên vẫn tính lại sau mỗi lượt như cũ; ngày không có phiên theo quy tắc `cong_tac` (mục 10) |
| C18 | (DA7) "Bỏ qua" một lời nhắc có cả camera phòng lab và cổng | Một lần bỏ qua tắt cả hai nguồn của ngày đó | Mỗi người mỗi ngày chỉ có một mục |
| C19 | (DA7) Đặt `khong_vao_cuoi_ca_phut` = 0 | Tắt luôn lời nhắc từ cổng | Để chạy đúng như trước DA7 |
| C20 | (DA7 bước 2) Hai ca cùng nhận một lượt quét, và lượt cách đều hai giờ vào ca | Lấy ca của hôm nay | Người tới lúc đó thường là vào ca mới |
| C21 | (DA7 bước 2) Ca tối hết trước nửa đêm (14:00–22:30), có lượt quét sau nửa đêm | Giờ ra và "Đang có mặt" vẫn nhận tới hết ca + 4 giờ. Lời nhắc "Có mặt nhưng chưa chấm công" thì tính cho ngày lịch | Quy tắc của lời nhắc chỉ nói tới **ca đêm** của hôm qua |
| C22 | (DA7 bước 2) Ngày lễ mà có phép nghỉ hoặc phép công tác | Hiện "Nghỉ lễ" | Giống ngày nghỉ tuần. Người đi công tác ngày lễ cần tính công thì thêm phiên bằng tay |
| C23 | (DA7 bước 2) Có mặt vào ngày lễ, ngày ngừng việc mà không chấm công | Vẫn nhắc "Có mặt nhưng chưa chấm công" | Giống ngày nghỉ tuần: có thể người đó đi làm thật |
| C24 | (DA7 bước 2) Lọc bảng công tháng theo tổ, gặp ngày ngoài đợt làm việc | Hiện "Ngoài thời gian làm việc", không hiện "Ở tổ khác" | Hôm đó người này không thuộc tổ nào |
| C25 | (DA7 bước 2) Chuyển tổ nhầm rồi chuyển lại ngay trong ngày | Xoá dòng lịch sử vừa ghi, như chưa từng chuyển. Nhật ký hệ thống vẫn có đủ hai lần | Không để lại một đợt thừa ở tổ cũ |
| C26 | (DA7 bước 2) Xoá phân ca của ngày ngoài đợt làm việc | Cho xoá, dù **phân** ca cho ngày đó thì bị từ chối | Để dọn phân ca còn thừa của người đã nghỉ việc |
| C27 | (DA7 bước 2) Hai ca trùng tên | Từ chối, kể cả trùng với ca đã ngưng dùng | Bảng công chỉ ghi tên ca |

---

## 1. Luồng tổng quát: từ lúc một lượt kết thúc tới khi ghi CSDL

```mermaid
flowchart TD
  A["GateWorker (thread nền) — CHO: 3 khung liên tiếp có mặt trong vùng<br/>→ bat_dau_luc = giờ UTC lúc này"] --> B["KIEM_TRA ~1,5 s: bảo hộ + khuôn mặt"]
  B --> C["combine: ≥ 50% khung có ≥ 2 mặt → NHIEU_NGUOI"]
  C --> D["GateService._on_result: thời điểm lượt = bat_dau_luc"]
  D --> E["xu_ly_luot: nhận diện (đang làm + đã đồng ý + ≥ 3 mẫu)"]
  E --> F{"Nhận ra công nhân?"}
  F -- không --> G["Thêm ppe_checks (khong_ghi); COMMIT"]
  F -- có --> H["khoa_cong_nhan: commit cũ, khoá trong tiến trình, expire_all, SELECT workers … FOR UPDATE"]
  H --> I["Thêm ppe_checks; cham_cong_tu_dong: hướng, hành động, mở / đóng phiên, tính lại ngày; COMMIT"]
  I -- "IntegrityError / OperationalError" --> J["rollback, đọc lại, thử lại 1 lần"]
  J --> I
  G --> K["Ghi ảnh: file tạm → đổi tên (sau commit)"]
  I --> K
  K --> L["thong_bao_cong: màu + câu (+ dòng phụ) → WebSocket"]
  L --> M{"ghi_vao / ghi_ra / bo_qua_trung,<br/>hoặc bị từ chối vì giờ (DA7)?"}
  M -- có --> N["CHO_ROI_DI: chờ ≥ 4 s VÀ vùng trống ≥ 1 s"]
  M -- không --> O["CHO_ROI_DI: chờ ≥ 4 s rồi kiểm tra lại tại chỗ"]
```

- **Thời điểm lượt** (Q16) là lúc mặt ổn định đủ 3 khung, ghi vào `result["bat_dau_luc"]` ([src/gate/worker.py](../src/gate/worker.py) `step`). Trước đây là lúc lượt kết thúc, trễ khoảng 1,5 s. Test: T23 (hai test).
- **Ảnh** (Q16): đường dẫn tính trước; tệp chỉ được ghi **sau khi commit thành công**, ghi vào tệp tạm `.tmp` rồi đổi tên ([luot.py](../app/services/luot.py) `ghi_anh`). Commit lỗi thì không có tệp mồ côi. Lượt lặp lại bị từ chối vì giờ thì không lưu ảnh nữa (mục 3.6).
- **Lỗi khi ghi** (Q15): `IntegrityError` hoặc `OperationalError` (ví dụ deadlock trên MariaDB) → rollback, rồi thử lại **một lần** cả lượt (kể cả dòng `ppe_checks`). Lần hai vẫn lỗi thì báo lỗi; luồng cổng ghi lỗi và chạy tiếp.
- Code: [luot.py](../app/services/luot.py) `xu_ly_luot`, [cham_cong.py](../app/services/cham_cong.py) `khoa_cong_nhan`, `cham_cong_tu_dong`.

---

## 2. Điều kiện ghi công và màu màn hình cổng

Cổng có hai chế độ (`gate.che_do`, `DE_TAI_DO_AN.md` mục 6.1):
- **`chi_khuon_mat` (mặc định từ 23/12/2026, DA1):** không chạy YOLO, không kiểm tra bảo hộ ở cổng (bảo hộ chuyển sang
  giám sát phòng lab). Kết quả lượt là `KHONG_KIEM_TRA`, hoặc `NHIEU_NGUOI` theo luật nhiều mặt. Có thể bật chống giả mạo
  (`chong_gia_mao.bat`, đang **tắt**: chỉ bật khi đo ở DA1 phần E đạt, xem mục 2.3).
- **`khuon_mat_bao_ho` (chế độ cũ):** khuôn mặt + đồ bảo hộ, giữ nguyên như trước (mục 2.2). Thiếu khoá `gate.che_do`
  trong `settings.yaml` thì chạy chế độ này.

**Code:** `xu_ly_luot` (nhận diện, chống giả mạo) → `cham_cong_tu_dong` (thứ tự xét: NHIEU_NGUOI → chống trùng → có
phiên mở thì RA → cửa sổ vào → cuối ca (DA7) → kết quả lượt `DAT` hoặc `KHONG_KIEM_TRA` → đang làm và đã đồng ý → điều kiện vào làm).

### 2.1. Cổng chỉ khuôn mặt (`chi_khuon_mat`)

| Nhận diện | Không có phiên mở (VÀO) | Có phiên mở (RA) |
|---|---|---|
| `KHONG_THAY_MAT` / `KHONG_NHAN_RA` | `khong_ghi` (vàng) | `khong_ghi` (vàng) |
| `DA_NHAN_RA`, kết quả `NHIEU_NGUOI` | `khong_ghi`, hướng rỗng (vàng) | `khong_ghi`, hướng rỗng (vàng) |
| `DA_NHAN_RA`, kết quả `KHONG_KIEM_TRA` | trong cửa sổ → **`ghi_vao`**; 30 phút cuối ca → `khong_ghi`, lý do `sap_het_ca` (vàng, DA7, mục 3.2); ngoài cửa sổ → `khong_ghi`, lý do `ngoai_gio_vao` (vàng) | **`ghi_ra`** |
| `NGHI_GIA_MAO` (lần đầu nghi giả mạo) | `khong_ghi`, lý do `chua_xac_thuc` (**vàng**) | `khong_ghi`, lý do `chua_xac_thuc` (vàng) |
| `GIA_MAO` (nghi giả mạo lần hai liền nhau) | `khong_ghi`, lý do `gia_mao` (**đỏ**), lưu ảnh | `khong_ghi`, lý do `gia_mao` (đỏ): **không ghi ra** dù có phiên mở |

- **Điều kiện vào làm** (DA3, ở **cả hai chế độ cổng**; quy tắc màu: [NGHIEP_VU_HO_SO_AN_TOAN.md](NGHIEP_VU_HO_SO_AN_TOAN.md)).
  Chỉ xét ở **lượt VÀO sắp được ghi**: sau chống trùng, sau cửa sổ vào và khung cuối ca, sau kết quả lượt, sau "đang làm và đã đồng ý".
  **Lượt RA không xét** (người đỏ vẫn ra được). `dieu_kien.kiem_tra_dieu_kien_vao_lam` cho màu xanh / vàng / đỏ:
  - đỏ + `dieu_kien.che_do = chan` → `khong_ghi`, lý do `khong_du_dieu_kien` (**đỏ**);
  - đỏ + `canh_bao` (**mặc định**), hoặc vàng → **vẫn `ghi_vao`** (màn hình xanh) + dòng phụ `thong_bao_phu` + cờ
    `canh_bao_dieu_kien` = true (màn hình cổng tô **dải vàng** "Hồ sơ an toàn");
  - xanh → như trước DA3.

  Mặc định `canh_bao` nên **không chặn ai** khi chưa nhập hồ sơ. `ppe_checks.detail["dieu_kien"]` lưu `{mau, ly_do: [mã]}`
  của lượt VÀO đã xét; mọi lý do sức khoẻ thay bằng một mã chung `ho_so_suc_khoe` (không lộ kết luận). Kết quả một người ở
  một ngày được **đệm trong bộ nhớ** (tối đa 600 giây); thêm / sửa / thu hồi chứng chỉ, khám, hợp đồng, đổi nhóm huấn
  luyện thì xoá đệm của người đó, sửa danh mục chứng chỉ thì xoá đệm của mọi người. Test: H12–H15, H21
  (`tests/test_ho_so_an_toan.py`).
- Chống giả mạo chưa đủ `chong_gia_mao.so_khung_toi_thieu` khung (ví dụ mặt chỉ thấy 1–2 khung): không chắc thì không
  ghi công. Lượt coi như `KHONG_THAY_MAT`, vàng, mời nhìn thẳng camera.

### 2.2. Cổng khuôn mặt + bảo hộ (`khuon_mat_bao_ho`, chế độ cũ)

| Nhận diện | Kết quả bảo hộ | Không có phiên mở (VÀO) | Có phiên mở (RA) |
|---|---|---|---|
| `KHONG_THAY_MAT` / `KHONG_NHAN_RA` | bất kỳ | `khong_ghi` (vàng) | `khong_ghi` (vàng) |
| `DA_NHAN_RA` | `NHIEU_NGUOI` | `khong_ghi`, hướng rỗng (vàng) | `khong_ghi`, hướng rỗng (vàng) |
| `DA_NHAN_RA` | `DAT` | trong cửa sổ → **`ghi_vao`**; ngoài cửa sổ → `khong_ghi`, lý do `ngoai_gio_vao` (vàng) | **`ghi_ra`** |
| `DA_NHAN_RA` | `KHONG_DAT` | trong cửa sổ → `khong_ghi` (**đỏ**); ngoài → `ngoai_gio_vao` (vàng) | **`ghi_ra`** (xanh) |
| `DA_NHAN_RA` | `KHONG_XAC_DINH` | `khong_ghi` (vàng "mời đứng yên"); ngoài cửa sổ → `ngoai_gio_vao` | **`ghi_ra`** |
| `DA_NHAN_RA` | `KHONG_CO_NGUOI` | `khong_ghi` (vàng "mời đứng vào vị trí") | **`ghi_ra`** (Q4) |

Ở cả hai chế độ: đã nhận ra mặt và khác `NHIEU_NGUOI`, nếu chưa đủ `phut_chong_trung` kể từ lần ghi công gần nhất →
**`bo_qua_trung`** (xanh) trước mọi xét khác.

Trong 30 phút cuối ca (DA7), người đã nhận ra mà không có phiên mở thì mọi kết quả khác `NHIEU_NGUOI` đều là `khong_ghi`, lý do
`sap_het_ca` (vàng), không xét bảo hộ nữa.

### 2.3. Chống giả mạo hai bước (cổng chỉ khuôn mặt, khi `chong_gia_mao.bat`)

- Mỗi lượt: MiniFASNet V2 (cắt 2,7) và V1SE (cắt 4,0) chấm điểm "thật" từng khung, cộng xác suất hai mô hình rồi chia 2;
  lấy trung bình trên ít nhất `so_khung_toi_thieu` (4) khung. Trung bình < `nguong_that` → nghi giả mạo.
- **Lần đầu** nghi giả mạo: `face_status = NGHI_GIA_MAO`, lý do `chua_xac_thuc`, **vàng**, mời nhìn thẳng camera; không
  ghi công, chưa coi là giả mạo.
- **Lượt nghi giả mạo ngay sau một lượt nghi giả mạo ở cùng cổng, cách không quá `thu_lai_giay` (30) giây:**
  `face_status = GIA_MAO`, lý do `gia_mao`, **đỏ**, lưu ảnh; không ghi vào, không ghi ra. Một lượt bình thường xen giữa,
  hoặc quá 30 giây, thì tính lại từ lần đầu.
- Lượt nghi giả mạo không gắn công nhân (`worker_id` rỗng). Người giống nhất chỉ ghi vào chi tiết lượt để cán bộ xem,
  kèm ghi chú "chỉ để tham khảo, không ghi công".
- Chỉ bật mặc định khi đo ở DA1 phần E đạt: người thật bị chặn nhầm ≤ 5 % sau lần thử lại (`docs/VIEC_TREO.md`).

### 2.4. Màu và câu thông báo

**Hàm phân loại màu dùng chung** (`phan_loai_luot`, Q14):
- lý do `gia_mao` hoặc `khong_du_dieu_kien` → **đỏ**; lý do `chua_xac_thuc` → **vàng**;
- `ghi_vao`, `ghi_ra`, `bo_qua_trung` → **xanh**;
- đã nhận ra + `KHONG_DAT` + không có lý do khác → **đỏ** (chỉ có ở chế độ cũ);
- còn lại → **vàng**.

**Câu thông báo** (`thong_bao_cong`). Ở cổng chỉ khuôn mặt không câu nào nói về mũ, áo.

| Trường hợp | Câu |
|---|---|
| Vào lần đầu | "Xin chào {tên}. Đã ghi giờ vào HH:MM" |
| Vào lại | "Chào mừng trở lại {tên}. Đã ghi giờ vào HH:MM" |
| Ra | "Tạm biệt {tên}. Đã ghi giờ ra HH:MM"; có phép về sớm thì thêm " (về sớm có phép)" |
| Ra sớm quá 15 phút, không phép, không phải giờ nghỉ / công tác | câu "Tạm biệt…" + **dòng phụ** `thong_bao_phu` "Về sớm chưa có phép, vui lòng báo tổ trưởng" (vẫn xanh) |
| Trùng | "{tên}: đã ghi giờ vào HH:MM, không ghi lặp" hoặc "…đã ghi giờ ra HH:MM…" |
| Trước cửa sổ vào | "Chưa đến giờ vào ca (từ 06:00)" |
| Sau cửa sổ vào | "Đã hết giờ vào ca hôm nay" |
| 30 phút cuối ca, chưa có giờ ra nào trong khung đó (DA7) | "{tên}: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ" |
| 30 phút cuối ca, đã có giờ ra trong khung đó (DA7) | "{tên}: đã ghi giờ ra HH:MM, sắp hết ca nên không ghi giờ vào nữa" |
| Nghi giả mạo lần đầu (vàng) | "Chưa xác thực được khuôn mặt, mời nhìn thẳng camera" |
| Giả mạo (đỏ) | "Không xác thực được khuôn mặt. Mời gặp cán bộ" |
| Hồ sơ an toàn chưa đủ, chế độ chặn (đỏ), mọi lý do quyết định **không** nhạy cảm | "{tên}: {lý do, chữ đầu viết thường}. Chưa ghi công, mời gặp cán bộ an toàn", ví dụ "Nguyễn Văn An: huấn luyện an toàn nhóm 4 hết hạn ngày 31/12/2025. Chưa ghi công, mời gặp cán bộ an toàn" |
| Hồ sơ an toàn chưa đủ, chế độ chặn (đỏ), có lý do sức khoẻ | "{tên}: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công" (không nêu chi tiết sức khoẻ) |
| Đã ghi vào, hồ sơ đỏ (chế độ cảnh báo) | câu "Xin chào…" + dòng phụ "{lý do}, mời gặp cán bộ an toàn"; có lý do sức khoẻ thì "Hồ sơ an toàn chưa đủ, mời gặp cán bộ"; dải vàng |
| Đã ghi vào, hồ sơ vàng | câu "Xin chào…" + dòng phụ là lý do, ví dụ "Thẻ an toàn nhóm 3 còn 12 ngày (hết hạn 04/01/2027)"; chỉ có lý do sức khoẻ thì "Hồ sơ an toàn sắp hết hạn, mời gặp cán bộ"; dải vàng |
| Không đạt bảo hộ, lượt vào (chỉ chế độ cũ) | "{tên}: thiếu mũ bảo hộ, …. Chưa ghi công" |
| Nhiều người | "Mời từng người một" |
| Không có người | "Mời đứng vào vị trí, nhìn vào camera"; đã nhận ra mặt mà bị từ chối vì giờ thì nói câu về giờ (DA7) |
| Không thấy mặt / không nhận ra | "Chưa nhận diện được, mời nhìn thẳng camera" |
| Không xác định (chế độ cũ) | "{tên}: mời đứng yên để kiểm tra lại" |

- Màn hình cổng hiện cả **dòng phụ** `thong_bao_phu`. Ảnh chụp của lượt vừa xong chỉ hiện trong ô kết quả; danh sách hoạt
  động gần nhất không hiện ảnh; không bao giờ hiện ảnh mặt mẫu đăng ký. Lượt `ngoai_gio_vao`, `sap_het_ca`, `khong_du_dieu_kien` có nhãn "Không ghi công".
- **Ca hôm nay (DA7 bước 3):** lượt `ngoai_gio_vao` có thêm một dòng theo ca của **chính người đó**, ví dụ "Ca hôm nay: Ca đêm 22:00–06:00 (hôm sau)" (trường `ca_hom_nay` của sự kiện, chỉ có ở lượt này). Câu chính không đổi. Dòng này chỉ hiện chữ: loa chỉ đọc câu chính và `thong_bao_phu`.
- **Test:** T6, T12, T13, T16, P1, P3, P4, `ThongBaoTest` (10 trường hợp); cổng chỉ khuôn mặt: K7–K10 và
  `test_gia_mao_hai_buoc_*` trong `tests/test_cong_nhanh.py`; cuối ca: `CuoiCaTest` trong `tests/test_da7_buoc1.py`.
- **Ví dụ:** [KB 15–17], [KB 31], [KB 33] (chế độ cũ).

---

## 3. Xác định vào hay ra

### 3.1. Hướng (Q2) và ngày công của lượt
- **RA:** có phiên `mo` thuộc một trong hai ngày công sau, xét hôm nay trước:
  - **hôm nay** (cùng ngày lịch với lượt): bất kể giờ nào, như cũ;
  - **hôm qua**: khi lượt chưa quá `kết thúc ca + missing_checkout_hours`, đúng bằng vẫn là RA. Nhờ vậy ca đêm vào tối hôm trước thì sáng hôm sau ra được (DA7 bước 2).
- **VÀO:** không có phiên nào như trên. Ngày công là ngày của ca **đang nhận lượt này** (`LichCa.ngay_vao`, DA7 bước 2):
  - xét ca của hôm nay và ca của hôm qua; hôm qua phải nằm trong đợt làm việc của người đó;
  - một ca nhận lượt khi `giờ vào ca − cho vào sớm ≤ t ≤ giờ hết ca`. Cả hai ca cùng nhận thì lấy ca có giờ vào **gần lượt nhất** (cách đều: lựa chọn C20);
  - không ca nào nhận thì dùng ca của hôm nay để báo "Chưa đến giờ vào ca" hoặc "Đã hết giờ vào ca hôm nay", như cũ.
- Phiên đã thiếu giờ ra, hoặc phiên hôm qua đã quá hạn trên, không ảnh hưởng tới hướng.
- **Test:** `CaDemOCongTest` (DA7 bước 2).
- **Ví dụ:**
  - [KB 12] Hôm trước thiếu giờ ra, hôm sau 07:00 vẫn là VÀO của ngày mới.
  - [KB 39] Đêm 02/11 theo ca 22:00–06:00, sáng 03/11 theo ca 06:00–14:00 (nhận từ 05:00). Quét vào lúc 04:30 là của ngày 02/11, lúc 05:30 là của ngày 03/11.

### 3.2. Ghi VÀO (Q3)
- **Lời:** cần đủ bốn điều kiện:
  1. đã nhận ra mặt;
  2. kết quả lượt `KHONG_KIEM_TRA` (cổng chỉ khuôn mặt) hoặc bảo hộ `DAT` (chế độ cũ);
  3. công nhân đang làm và đã đồng ý;
  4. `bắt đầu ca − cho vào sớm ≤ t < kết thúc ca − khong_vao_cuoi_ca_phut` (tới giây; trước DA7 là tới hết ca). Ca ở đây là ca vừa chọn ở mục 3.1.
- Ngoài cửa sổ: `khong_ghi`, `ppe_checks.action_reason = "ngoai_gio_vao"`, màn hình vàng, **không tạo dòng công**.
- **Cuối ca (DA7, sửa điểm N1):** không có phiên mở và `kết thúc ca − 30 phút ≤ t ≤ kết thúc ca` → `khong_ghi`, lý do `sap_het_ca`, màn hình vàng, không tạo dòng công. Với ca mẫu: 16:29:59 vẫn ghi VÀO, 16:30:00 thì không. Với ca đêm 22:00–06:00: từ 05:30 sáng hôm sau.
  - **Vì sao:** người quét lúc này thường là đang ra về (sáng quên quét, hoặc đã có giờ ra). Mở phiên mới thì không ai đóng, ngày thành thiếu giờ ra.
  - Chống trùng và lượt RA vẫn xét trước như cũ. Cán bộ thêm phiên bằng tay không bị chặn.
  - Ngày đó chưa có giờ công tới lúc quét thì lượt bị từ chối thành lời nhắc ở Việc cần xử lý (mục 14.2).
  - **Tham số:** `attendance.khong_vao_cuoi_ca_phut` = 30; đặt 0 là tắt, chạy như trước DA7.
- Sau giờ kết thúc ca: vẫn là `ngoai_gio_vao`, câu "Đã hết giờ vào ca hôm nay".
- **Không còn sinh `ngoai_ca`** (giá trị vẫn giữ trong danh sách để tương thích).
- **Mở phiên:** `mo`, `nguon_vao = tu_dong`, `vao_check_id` = lượt này. Chưa có dòng ngày thì tạo dòng mới (kèm bản chép giờ ca).
- **Test:** T6 (05:30 bị từ chối; đúng 06:00:00 được ghi), T15, `test_ngoai_cua_so_vao_khong_ghi`, `CuoiCaTest` (DA7).
- **Ví dụ:** [KB 5], [KB 13], [KB 22], [KB 25].

### 3.3. Vào lại (Q1)
- **Lời:** mở **phiên mới**; các phiên trước giữ nguyên giờ ra.
- **Ví dụ:** [KB 9] gồm hai phiên 07:00–11:30 và 12:30–17:00. Test: T9, `test_vao_lai_mo_phien_moi_giu_gio_ra_cu`.

### 3.4. Ghi RA (Q4)
- **Lời:** đóng phiên đang mở: `ra_at = t`, `nguon_ra = tu_dong`, `trang_thai = dong`.
- **Không xét bảo hộ**: `KHONG_DAT`, `KHONG_XAC_DINH`, `KHONG_CO_NGUOI` đều ghi ra; chỉ `NHIEU_NGUOI` thì không.
- Lượt `NGHI_GIA_MAO` / `GIA_MAO` không ghi ra (mục 2.3).
- **Test:** T16, `test_ra_ghi_gio_ra_khong_can_bao_ho`.

### 3.5. Chống trùng hai chiều (Q5)
- **Điều kiện:** `t − mốc < phut_chong_trung` (nhỏ hơn hẳn) → `bo_qua_trung`.
  - **Mốc** = thời điểm lớn nhất trong mọi giờ vào và giờ ra của các phiên chưa huỷ thuộc ngày công hôm nay **và hôm qua** (DA7 bước 2), tính cả phiên tự động lẫn chấm tay.
  - Số phút lấy theo ca vừa chọn ở mục 3.1.
  - Lượt bị bỏ qua vẫn lưu hướng mà nó *đáng lẽ* có.
- **Tham số:** `shifts.phut_chong_trung` = 10, đổi được qua `PATCH /api/ca-lam` trong khoảng 1–120.
- **Test:** T12 (07:04 bỏ qua, 07:11 ra), T13 (17:01 bỏ qua), `test_ra_trong_10_phut_sau_khi_vao_bi_bo_qua` (07:09:59 bỏ qua, 07:10:00 ra).
- **Ví dụ:** [KB 11], [KB 26], [KB 30], [KB 31]; [KB 39] ra ca đêm lúc 06:02, hôm đó lại có ca 07:00: quét 06:05 là trùng, quét 06:30 là VÀO của ca mới.

### 3.6. Máy trạng thái cổng
- Sau lượt đã ghi, cổng chờ vùng trống ≥ 1 s. Quét lại sau vài phút chỉ xảy ra khi người đó bước ra rồi quay lại.
- **Bị từ chối vì giờ (DA7):** lượt có lý do `ngoai_gio_vao` hoặc `sap_het_ca` cũng chờ như vậy (`GateService._on_result` trả `True`), vì quét lại ngay tại chỗ vẫn không ghi được. Người chưa nhận ra, nghi giả mạo, thiếu hồ sơ vẫn được thử lại tại chỗ như cũ.
  - Hệ quả: người đến trước giờ mở cửa (06:00) mà đứng chờ sẵn trước camera thì phải bước ra rồi vào lại khi tới giờ.
- **Ảnh lặp (DA7):** cùng người, cùng lý do đó, trong 10 phút trước đã có lượt kèm ảnh (`ANH_LAP_PHUT` trong [luot.py](../app/services/luot.py)) → vẫn ghi dòng `ppe_checks` nhưng `image_path` để trống, không ghi tệp. Ảnh đã lưu trong `data/anh_luot/` chưa tự xoá theo hạn (`docs/VIEC_TREO.md` việc 23).
- **Web nói vì sao không có ảnh (DA7 bước 3):** JSON của lượt có `anh_trung_luot` `{id, gio}` là lượt có ảnh gần nhất khiến lượt này bị coi là lặp; `null` khi lượt có ảnh, hoặc không có ảnh vì lý do khác.
  - Tính **lúc đọc** (`luot.anh_trung_luot`), đúng điều kiện của `da_co_anh_gan_day`, nên lượt cũ cũng có. Cả trang thêm nhiều nhất một truy vấn. Quy tắc lưu ảnh không đổi.
  - Ô ảnh ở Tổng quan và Lịch sử kiểm tra: rê chuột thấy "Trùng lượt 19:26, không lưu thêm ảnh". Hộp chi tiết lượt ghi câu đó và có nút "Xem ảnh lượt 19:26". Không có ảnh vì lý do khác thì ghi "Lượt này không có ảnh".
- **Test:** `CongKhongLuuAnhTest`; bước 3: các test `test_20_*`, `test_21_*`.

---

## 4. Ngày công và múi giờ

- **Ngày công** = ngày **bắt đầu** ca, theo giờ Việt Nam (DA7 bước 2).
  - Ca thường: bằng ngày lịch của lượt, như cũ.
  - Ca đêm 22:00–06:00: vào 21:55 ngày 02/11, ra 06:02 ngày 03/11 đều là ngày công 02/11 [KB 37]. Ca đêm tối 31/12 là công của ngày 31/12.
- **Ca qua đêm** là ca có giờ hết ca ≤ giờ vào ca: giờ hết ca cộng một ngày. Giờ nghỉ nhỏ hơn giờ vào ca thì cũng là của hôm sau.
  - Mọi phép tính dùng thời điểm đủ cả ngày và giờ, suy từ giờ của ca (`ca.thanh_gio_ca`). Cột `shifts.is_overnight` do hệ thống tự đặt khi lưu ca, chỉ để đọc, không dùng khi tính.
- **Ngày công của một thời điểm bất kỳ** (`LichCa.ngay_cua_luc`, dùng cho các lời nhắc ở mục 14.2):
  1. ca nào nhận thời điểm đó (như mục 3.1) thì lấy ngày của ca đó;
  2. không có thì lấy ca đêm của hôm qua, nếu chưa quá hết ca + `missing_checkout_hours`;
  3. còn lại là ngày lịch.
- Số lượt ở Tổng quan và trang Lượt kiểm tra vẫn đếm theo ngày lịch.
- Người theo ca hành chính thì như cũ: cổng chỉ ghi VÀO từ 06:00 tới trước 16:30, nên 23:50 và 00:20 đều bị từ chối [KB 22].
- **Test:** `test_ngay_cong_tinh_theo_gio_viet_nam`, T15; DA7 bước 2: `CaDemOCongTest`, `test_11_ngay_cong_cua_mot_thoi_diem`. **Ví dụ:** [KB 22], [KB 37]–[KB 40].

---

## 5. Ca làm

### 5.1. Ngày đó người này theo ca nào, tổ nào (DA7 bước 2)

**Code:** lớp `LichCa` trong [ca.py](../app/services/ca.py). Đây là chỗ duy nhất trả lời các câu hỏi dưới đây. Cổng, chấm tay, phép, báo cáo, Việc cần xử lý đều hỏi ở đây, không nơi nào tự tìm ca.

| Câu hỏi | Cách trả lời |
|---|---|
| Ca của ngày | dòng `phan_ca` của người đó trong ngày đó → ca mặc định của tổ mà người đó thuộc **ngày đó** (`teams.ca_mac_dinh_id`) → ca mặc định của hệ thống, tức ca `dang_dung` có id nhỏ nhất |
| Tổ của ngày | dòng `lich_su_to` có `den_ngay` từ ngày đó trở đi và nhỏ nhất; không có thì `workers.team_id` |
| Đợt làm việc của ngày | đợt hiện tại (`ngay_vao_lam`, `ngay_nghi_viec`) nếu chứa ngày đó; không thì đợt cũ trong `dot_lam_viec` |
| Có phải ngày lễ | bảng `ngay_le`, chung cho cả công trường |
| Có ngừng việc | bảng `ngay_ngung_viec`: của riêng tổ ngày đó, không có thì của cả công trường |

- Đọc bằng **5 truy vấn**, không tăng theo số người hay số ngày.
- Mỗi người mỗi ngày có **một dòng công**, nên mọi nơi tìm công theo công nhân và ngày, không theo ca.
- Ngày **đã có phiên** (chưa huỷ) thì giữ ca đã chép trong dòng công, dù sau đó lịch đổi. Dòng chỉ còn phiên đã huỷ mà ca của ngày đã đổi thì theo ca mới, và chép lại khi có phiên mới.
- **Test:** `test_12_thu_tu_chon_ca`, `test_12_hai_ca_cung_hien_du_trong_bang_cong`, `test_6_dong_chi_con_phien_huy_thi_theo_ca_moi`, `test_18_so_truy_van_khong_tang_theo_so_nguoi_so_ngay`. **Ví dụ:** [KB 39], [KB 44].

### 5.2. Chép giờ ca vào dòng công (một phần Q19, lựa chọn C12)

- Khi tạo dòng ngày, giờ ca đang áp dụng được chép vào các cột `attendance.ca_bat_dau`, `ca_ket_thuc`, `ca_nghi_tu`, `ca_nghi_phut`, `ca_an_han`, `ca_vao_som`. DA7 bước 2 chép thêm ngày nghỉ hằng tuần của ca vào `ca_nghi_tuan` (để trống thì lấy của ca hiện tại).
- Mọi phép tính của ngày đó (muộn, về sớm, phút làm, cửa sổ vào lại, hạn thiếu giờ ra, cờ làm ngày nghỉ, Việc cần xử lý) dùng bản chép này (`gio_ca_ngay`).
- Ngày **không có dòng công** (vắng, nghỉ tuần, chưa đến…) dùng ca theo lịch **lúc xem**. Vì vậy đổi ngày nghỉ tuần của ca, hoặc đổi ca mặc định của tổ, làm đổi trạng thái các ngày cũ không có dòng công, tới khi có chốt tháng ở bước 5 (`docs/VIEC_TREO.md` việc 28). Trang web nhắc điều này ngay chỗ đổi (bước 3).

### 5.3. Sửa ca

`PATCH /api/ca/{id}` (trang Ca làm, DA7 bước 3) → `quan_ly_ca.sua_ca` → `cham_cong.sua_ca`. `PATCH /api/ca-lam` cũ, chỉ cho ca chung, vẫn giữ và đi qua cùng các hàm này.
- Kiểm tra: tên khác rỗng, không trùng ca khác; giờ vào khác giờ hết ca; ca dài tối đa 16 giờ; nghỉ 0–240; ân hạn 0–120; cho vào sớm 0–240 và không lùi sang hôm trước; chống trùng 1–120; giờ nghỉ nằm trong giờ ca.
- **Ca qua đêm** thêm, sửa ở trang Ca làm: giờ hết ca nhỏ hơn giờ vào ca thì hiểu là sáng hôm sau. Riêng `PATCH /api/ca-lam` cũ vẫn từ chối: "Giờ kết thúc ca phải sau giờ bắt đầu (trang này chưa đặt được ca qua đêm)".
- **Chép lại giờ ca và ngày nghỉ tuần** vào các dòng của hôm nay, và dòng ca đêm hôm qua **chưa hết ca** (DA7 bước 2), rồi tính lại. Ngày cũ hơn giữ nguyên.
- Đổi ngày nghỉ tuần thì dòng công cũ không đổi cờ "làm ngày nghỉ": dòng nào chưa có `ca_nghi_tuan` thì được điền theo ca trước khi sửa.
- Lựa chọn "chỉ áp dụng từ ngày mai" của Q19 để đợt 2.
- **Test:** `test_sua_ca_lam_kiem_tra_va_tinh_lai_hom_nay`, `test_sua_ca_khong_doi_so_lieu_ngay_cu`, `LuuCaTest` (DA7 bước 2). **Ví dụ:** [KB 27] Hôm qua 07:10 vẫn muộn 10 phút; hôm nay (ca 07:30) muộn 0.

### 5.4. Quản lý ca, phân ca, ngày lễ, ngày ngừng việc (DA7 bước 2; API và trang web: bước 3)

**Code:** [quan_ly_ca.py](../app/services/quan_ly_ca.py), API ở [routers/ca.py](../app/routers/ca.py). Mỗi lệnh kiểm tra hết rồi mới ghi; sai thì báo lỗi, không đổi gì. Ghi xong có đúng 1 dòng nhật ký hệ thống (thêm nhiều ngày lễ: mỗi ngày 1 dòng); lệnh không làm đổi gì thì không có dòng nào.

| Việc | API, quyền | Bị từ chối khi |
|---|---|---|
| Thêm ca, sửa ca | `POST /api/ca`, `PATCH /api/ca/{id}`; `cau_hinh.sua` | như mục 5.3 |
| Ngưng dùng ca | `POST /api/ca/{id}/ngung`; `cau_hinh.sua` | là ca cuối cùng đang dùng; đang là ca mặc định của một tổ; đã phân cho hôm nay hoặc những ngày tới; là ca chung mà thiếu hoặc sai `ca_thay_id` |
| Dùng lại ca đã ngưng | `POST /api/ca/{id}/dung-lai`; `cau_hinh.sua` | ca vẫn đang dùng |
| Đặt ca mặc định của tổ (`null`: theo ca chung) | `POST /api/to-doi/{id}/ca-mac-dinh`; `cong_nhan.sua` | ca đã ngưng dùng |
| Phân ca: nhiều người × khoảng ngày, tối đa 62 ngày, có thể bỏ ngày nghỉ tuần | `POST /api/phan-ca`; `phan_ca.sua` | ca đã ngưng dùng; có ngày ngoài đợt làm việc; có ngày đã có giờ công theo ca khác. Từ chối **cả lệnh**, câu lỗi nêu rõ người và ngày |
| Xoá phân ca | `POST /api/phan-ca/xoa`; `phan_ca.sua` | có ngày đã có giờ công mà ca của ngày đó sẽ đổi |
| Thêm ngày lễ: một ngày, hoặc một khoảng tối đa 15 ngày | `POST /api/ngay-le`; `cau_hinh.sua` | có ngày đã có trong danh sách; khi đó không thêm ngày nào |
| Thêm ngày ngừng việc, cho một tổ hoặc cả công trường | `POST /api/ngay-ngung-viec`; `cham_cong.sua` | cả công trường đã ngừng việc ngày đó; tổ đó đã có |

- **Xem danh sách** (`GET` cùng đường dẫn): người có `cham_cong.xem`, hoặc có quyền sửa tương ứng. Xoá ngày lễ, ngày ngừng việc: `DELETE …/{id}`, quyền như lúc thêm.
- **Tổ trưởng** chỉ phân ca, xoá phân ca cho người **đang** ở tổ mình và từ hôm nay trở đi; sai thì lỗi 403. Ngày đã qua do nhân sự hoặc quản trị sửa.
- **Bấm lưu hai lần liên tiếp:** các lệnh ghi trong bảng chạy lần lượt (`_lan_luot`), nên lệnh sau thấy dữ liệu lệnh trước vừa ghi và bị từ chối bằng câu tiếng Việt, không ra lỗi 500.

- Ngưng dùng ca thì ca vẫn còn trong CSDL: dòng công và phân ca cũ không đổi.
- **Ca chung** là tên trên web của ca mặc định hệ thống. Ngưng dùng ca chung thì ca đang dùng có id nhỏ nhất kế tiếp thay vào, có thể là ca đêm:
  - API bắt buộc gửi `ca_thay_id` đúng ca sẽ thay **lúc đó**; thiếu hoặc sai thì lỗi 400 nêu tên và giờ của ca sẽ thay. Trang web hỏi lại trước khi ngưng, ghi rõ "Ca thay vào", là ca đêm thì nói rõ là ca đêm.
  - Ngược lại, dùng lại một ca có id nhỏ hơn ca chung thì ca đó thành ca chung (`se_la_ca_chung`); trang web cũng hỏi lại.
- **Test:** `QuanLyCaTest`; bước 3: `CaLamTest`, `ToDoiTest`, `PhanCaApiTest`, `NgayNghiTest`.

### 5.5. Xem trước khi phân ca (DA7 bước 3)

`POST /api/phan-ca` với `chi_xem_truoc = true` chạy đủ mọi kiểm tra như lúc ghi thật (`_lap_ke_hoach`), nhưng không ghi gì và không có nhật ký. Trả về số ngày công sẽ phân và các cảnh báo. Cảnh báo **không chặn** lệnh; câu dài thì kể tối đa 15 ngày.

| Cảnh báo | Khi nào |
|---|---|
| Ghi đè phân ca cũ | có ngày đang được phân ca khác; nêu ca nào, bao nhiêu ngày |
| Nghỉ giữa hai ca dưới 12 giờ | hai ngày liền nhau có ca **khác nhau** mà từ giờ hết ca trước tới giờ vào ca sau chưa đủ 12 giờ (`NGHI_GIUA_HAI_CA_GIO`); đúng 12 giờ thì không cảnh báo. Tính theo ca sau khi phân, xét cả ngày liền trước và liền sau khoảng ngày. Bỏ qua khi một trong hai ngày là nghỉ tuần, ngày lễ hoặc ngoài thời gian làm việc |
| Có phép theo giờ | ngày sẽ đổi ca mà đã có phép về sớm, đi muộn hoặc ra ngoài (chờ duyệt hoặc đã duyệt): giờ trong phép có thể không còn hợp với ca mới |

**Test:** `XemTruocTest`, các test `test_9_*`.

### 5.6. Lưới phân ca, ca hôm nay (DA7 bước 3)

- **Lưới:** `GET /api/phan-ca?tu=&den=&to_doi=`, tối đa 62 ngày, bỏ trống là tuần này. Mỗi người mỗi ngày một ô: ca, nguồn của ca, đã có giờ công chưa, nghỉ tuần, tên ngày lễ, lý do ngừng việc. Đọc bằng 8 truy vấn, không tăng theo số người, số ngày.
- **Nguồn của ca** (`LichCa.nguon_ca`):
  - `phan_ca`: phân ca riêng;
  - `to`: ca của tổ;
  - `ca_chung`: ca chung;
  - `gio_cong`: ngày đã có giờ công theo ca đã chép, khác ca theo lịch bây giờ.
- Ngày đã có giờ công thì khoá trên lưới. Lọc theo tổ dùng tổ của từng ngày như bảng công tháng (mục 14.3): ngày ở tổ khác chỉ ghi "ở tổ khác", không cho biết ca.
- **Ca hôm nay của một người:** `GET /api/cong-nhan/{id}` có `ca_hom_nay` (tên, giờ, nguồn); `null` khi hôm nay ngoài thời gian làm việc.
- **Test:** các test `test_12_*`, `test_5_*` trong `tests/test_da7_buoc3.py`.

---

## 6. Đi muộn (Q6)

- **Điều kiện:** giờ vào của **phiên đầu tiên** `> bắt đầu ca + ân hạn` (so sánh tới giây).
- **Công thức:** muộn = **làm tròn lên** của (giờ vào − bắt đầu ca); không trừ ân hạn.
- **Giờ vào** = lượt `DAT` đầu tiên (chưa đủ bảo hộ thì chưa tính là đã vào làm), hoặc giờ vào do chấm tay.
- **Vào lại** không ảnh hưởng: thời gian ra quá giờ nghỉ được tính vào phút ra ngoài (mục 8).
- **Phép đi muộn** (`den_gio`): muộn > 0 và giờ vào ≤ `den_gio + 15 phút` → `di_muon_co_phep`. Phút muộn vẫn ghi đúng thực tế.
- **Đi công tác đầu ca (DA7):** lấy khoảng từ đầu ca đến giờ vào, trừ giờ nghỉ, trừ phần nằm trong phép ra ngoài công việc **đã duyệt**; còn lại ≤ 15 phút thì cũng là `di_muon_co_phep` (lựa chọn C16). Xét thêm bên cạnh phép đi muộn, không thay. Ví dụ công tác 07:00–11:30, vào 12:30 → `di_muon_co_phep`, muộn 330, công tác 270, công quy đổi 1,00.
  - **Hai phép nối nhau** (sửa điểm N9): khi đã có phép ra ngoài công việc nằm trong phần vắng thì trừ thêm phép đi muộn (đầu ca đến `den_gio`) và phép về sớm (`tu_gio` đến hết ca) đã duyệt. Ví dụ đi muộn đến 09:00 và công tác 09:00–11:00, vào 11:00 → `di_muon_co_phep`. Công tác 09:30–11:00 thì còn hở 30 phút → vẫn là `di_muon`. Phút công tác và công quy đổi không đổi vì quy tắc này.
- **Ngày ngừng việc (DA7 bước 2):** đi muộn bao nhiêu cũng là có phép (mục 11).
- **Tham số:** ân hạn 5, `dung_sai_phep_phut` 15.
- **Test:** T2 (07:04 → 0), T3 (07:05:59 → **6**), T3b (07:05:00 → 0), T4, T5, P7 (phép đến 09:00, vào 08:50 → `di_muon_co_phep`, muộn 110), `CongTacTest` (DA7).
- **Ví dụ:** [KB 2]–[KB 4].

---

## 7. Về sớm (Q7)

- **Điều kiện:** **phiên cuối đã đóng** và giờ ra < kết thúc ca → về sớm = **làm tròn lên** của (kết thúc − giờ ra). Không có ân hạn.
- Phiên cuối đang mở hoặc thiếu giờ ra → về sớm = 0.
- **Phép về sớm** (`tu_gio`): giờ ra ≥ `tu_gio − 15 phút` → `ve_som_co_phep` (phút về sớm vẫn ghi thực tế). Ra sớm hơn mức đó vẫn là `ve_som`.
- **Đi công tác cuối ca (DA7):** như mục 6, với khoảng từ giờ ra đến hết ca → `ve_som_co_phep`. Ví dụ vào 07:00, ra 13:00, công tác 13:00–17:00 → `ve_som_co_phep`, về sớm 240, công tác 240, công quy đổi 1,00. Công tác 14:00–16:00 nối với phép về sớm từ 16:00, ra 14:00 → cũng là `ve_som_co_phep`.
- **Ngày ngừng việc (DA7 bước 2):** về sớm bao nhiêu cũng là có phép (mục 11).
- **Lúc ra ở cổng:** có phép thì thêm "(về sớm có phép)". Không phép và quá 15 phút thì có dòng phụ nhắc (trừ giờ nghỉ và phép công tác, lựa chọn C8).
- **Test:** T7 (16:30 → 30, `ve_som`), P1 (phép 15:00, ra 15:02 → `ve_som_co_phep`, về sớm 118, làm 420), P2 (ra 13:00 → vẫn `ve_som`), P3, P4, `test_ra_nghi_trua_khong_nhac_ve_som`, `CongTacTest` (DA7).
- **Ví dụ:** [KB 7], [KB 33].

---

## 8. Số phút làm, ra ngoài, công tác, công quy đổi (Q8, Q21)

```
phút làm   = ⌊ Σ trên các phiên ĐÃ ĐÓNG của (phiên ∩ giờ ca − phần giao với giờ nghỉ) ⌋
khoảng trống = [giờ ra phiên i, giờ vào phiên i+1] ∩ giờ ca − giờ nghỉ
phút ra ngoài = ⌊ Σ (khoảng trống − phần nằm trong phép ra_ngoai_cong_viec) ⌋
vắng đầu ca  = [bắt đầu ca, giờ vào đầu] − giờ nghỉ       (DA7; chỉ khi phiên đầu đã đóng)
vắng cuối ca = [giờ ra cuối, kết thúc ca] − giờ nghỉ      (DA7; chỉ khi phiên cuối đã đóng)
phút công tác = ⌊ Σ ((khoảng trống, vắng đầu ca, vắng cuối ca) ∩ phép ra_ngoai_cong_viec có tinh_cong) ⌋
số lần ra ngoài = số khoảng trống có phút ra ngoài > 0         (lựa chọn C2)
phần vắng trong phép = [bắt đầu ca, min(giờ vào đầu, giờ được phép đến)]   (phép di_muon có tinh_cong)
                     + [max(giờ ra cuối, giờ được phép về), kết thúc ca]   (phép ve_som có tinh_cong)
                     − giờ nghỉ − phần đã tính là công tác      (phần trừ sau: DA7)
phút phép tính công = ⌊ phần làm + phần vắng trong phép ⌋ − phút làm      (làm tròn chung, lựa chọn C14)
công quy đổi = làm tròn 2 chữ số của (phút làm + phút công tác + phút phép tính công) / phút chuẩn,
               phút chuẩn = giờ ca − giờ nghỉ (540)
phút làm đêm = ⌊ phần của phút làm nằm trong khung 22:00–06:00 ⌋      (DA7 bước 2)
```

- Phiên đang mở hoặc thiếu giờ ra **không cộng** vào phút làm. Phép tính công cũng chỉ cộng khi phiên liền kề đã đóng (phiên đầu cho phép đi muộn, phiên cuối cho phép về sớm).
- Phép **không** tích "tính công" (mặc định cho đi muộn / về sớm): chỉ đổi trạng thái thành "có phép", công quy đổi theo giờ làm thực tế.
- Chỉ phần **nằm trong phép** được cộng. Ví dụ phép về sớm từ 15:00, ra 14:50 (vẫn trong dung sai nên là có phép): 14:50–15:00 không được cộng.
- **Ngày không có phiên, đi công tác (DA7):** phút công tác = phần của phép nằm trong giờ ca, trừ giờ nghỉ; chỉ tính từ lúc hết ca (trạng thái `cong_tac`, mục 10).
- **Hai phép chồng nhau** (chỉ còn ở dữ liệu cũ, mục 12.2): phần giao chỉ tính một lần.
- Ngoài giờ ca (đến sớm, ở lại muộn) không tính. Chưa có tăng ca.
- **Phút làm đêm (DA7 bước 2):** chỉ đếm phần đã là phút làm, tức trong ca, trừ giờ nghỉ, phiên đã đóng. Khung giờ đặt ở `lam_dem` trong `settings.yaml` và vắt qua nửa đêm. Lưu ở `attendance.phut_lam_dem`, có trong JSON bảng công ngày, tháng và trong Excel (mục 14.3). Hệ thống không tính tiền làm đêm. Ví dụ:
  - ca 22:00–06:00 nghỉ 02:00 trong 60 phút, làm trọn ca: 420 phút làm, 420 phút đêm [KB 37];
  - ca 14:00–22:30: 30 phút đêm;
  - ca 04:00–12:00: 120 phút đêm, phần trước 06:00.
- **Test:** T1 (540), T2 (536), T8 (19:30 → 540), T9 (540, ra ngoài 0), T10 (450, ra ngoài 90, 1 lần), T11 (510, ra ngoài 30), P5 (420 + công tác 120, ra ngoài 0, công quy đổi 1,00), P1 (phép về sớm không tính công: 420, 0,78), P8 (phép về sớm 15:00 có tính công: ra 15:00 → 420 + 120 = 1,00; ra 14:50 → 410 + 120 = 0,98), P9 (phép đi muộn 09:00 có tính công: vào 08:50:30 → 429 + 111 = 1,00; phiên còn mở → 0; vào 09:10 → 410 + 120 = 0,98), `GioNghiTest`; DA7: `CongTacTest` (công tác cả ngày, đầu ca, cuối ca, hai phép chồng nhau); DA7 bước 2: `PhutLamDemTest`.
- **Ví dụ:** [KB 9], [KB 10] (vào lại 12:35 → làm 535, ra ngoài 5), [KB 14], [KB 29], [KB 34], [KB 35], [KB 37].

---

## 9. Thiếu giờ ra (Q9) — được LƯU

- **Điều kiện:** phiên `mo` có `now > kết thúc ca (bản chép) + missing_checkout_hours` (lớn hơn hẳn) → đổi thành `thieu_gio_ra` và tính lại ngày.
- **Ai chạy** (`danh_dau_thieu_gio_ra`, [app/main.py](../app/main.py)):
  - chạy **xong trong lúc khởi động**, sau đó mỗi `quet_thieu_gio_ra_phut` = 5 phút;
  - chạy lại nhiều lần không sai (phiên đã đánh dấu không còn `mo`);
  - mỗi công nhân xử lý dưới khoá theo công nhân.
- **Hệ quả:**
  - trạng thái ngày `thieu_gio_ra`, **ngày công 0**, phiên đó không cộng phút làm;
  - có mặt trong **Việc cần xử lý** cho tới khi cán bộ sửa giờ ra (phiên thành `dong`) hoặc huỷ phiên.
- **Hôm sau:** lượt của ngày mới không đụng vào ngày cũ.
- **Ca đêm (DA7 bước 2):** hạn tính từ giờ hết ca của sáng hôm sau. Ca 22:00–06:00 của ngày 02/11: đúng 10:00 ngày 03/11 chưa bị, 10:00:01 thành thiếu giờ ra, ghi ở ngày 02/11. Tối 03/11 vẫn vào ca mới được [KB 38].
  - Quá hạn rồi thì lượt quét không còn đóng phiên đó, dù tác vụ nền chưa chạy tới.
- **Tham số:** `missing_checkout_hours` 4, `quet_thieu_gio_ra_phut` 5.
- **Test:** T14 (21:00:00 vẫn `dang_lam`; 21:00:01 lưu `thieu_gio_ra`, làm 0, ngày công 0, có trong Việc cần xử lý; hôm sau vào bình thường; sửa giờ ra 17:00 → `du_cong` 540, 1 dòng nhật ký `sua_ra` "(thiếu giờ ra) → 17:00:00"), `test_thieu_gio_ra_sau_4_gio`; DA7 bước 2: `test_3_quen_ra`, `test_3_han_gio_ra_tinh_ca_khi_tac_vu_nen_chua_chay`.
- **Ví dụ:** [KB 12], [KB 32], [KB 38].

---

## 10. Trạng thái ngày (Q10) — một hàm duy nhất

**Code:** `tinh_cong.trang_thai_ngay`, gọi qua `cham_cong.tinh_tu_du_lieu`. Dùng chung cho bảng công ngày, bảng công tháng, Excel và mọi API.

| Ngày có phiên (chưa huỷ) | Trạng thái |
|---|---|
| có phiên `mo` | `dang_lam` |
| có phiên `thieu_gio_ra` | `thieu_gio_ra` |
| muộn không phép và về sớm không phép | `di_muon_ve_som` |
| chỉ muộn không phép / chỉ về sớm không phép | `di_muon` / `ve_som` |
| muộn có phép / về sớm có phép (không còn vi phạm nào khác) | `di_muon_co_phep` / `ve_som_co_phep` |
| còn lại | `du_cong` |

| Ngày không có phiên (xét theo thứ tự) | Trạng thái |
|---|---|
| ngoài mọi đợt làm việc: trước `ngay_vao_lam`, sau `ngay_nghi_viec`, hoặc giữa hai đợt (mục 13) | `ngoai_thoi_gian_lam_viec` |
| ngày lễ (DA7 bước 2, mục 11) | `nghi_le` |
| ngày nghỉ hằng tuần của ca; ca chưa đặt thì theo `attendance.ngay_nghi_tuan` (Chủ nhật) | `nghi_tuan` |
| có phép `nghi_ca_ngay` | `nghi_phep` |
| ngày đã tới, có phép `ra_ngoai_cong_viec` **tính công** đã duyệt, phần nằm trong giờ ca (trừ giờ nghỉ) đạt `nguong_ngay_cong` (DA7) | `cong_tac` |
| ngày ngừng việc (DA7 bước 2, mục 11) | `ngung_viec` |
| sau hôm nay | `chua_den` |
| hôm nay, hoặc ca của ngày đó **chưa hết** (DA7 bước 2) | `chua_vao` |
| đã qua | `vang` |

- **Ca chưa hết thì chưa phải vắng (DA7 bước 2):** lúc 02:00 ngày 03/11, người chưa quét vào ca đêm ngày 02/11 vẫn là `chua_vao`, không có ở Việc cần xử lý. Từ lúc hết ca, 06:00, mới là `vang` [KB 40].
- **`khac_to` ("Ở tổ khác", DA7 bước 2)** không do hàm này trả về. Bảng công tháng đặt cho ngày mà người đó ở tổ khác, khi đang lọc theo tổ (mục 14.3).

- **Ngày công = 1** khi đủ cả hai điều kiện, không thì 0:
  1. trạng thái là `du_cong`, `di_muon`, `ve_som`, `di_muon_ve_som`, `di_muon_co_phep`, `ve_som_co_phep` hoặc `cong_tac`;
  2. (DA7, sửa điểm N2) `phút làm + phút công tác + phút phép tính công ≥ nguong_ngay_cong × phút chuẩn`, ca mẫu là 0,5 × 540 = 270 phút.
- So sánh bằng **phút**, không dùng công quy đổi đã làm tròn: làm 269 phút thì công quy đổi hiện 0,50 nhưng ngày công là 0; 270 phút thì là 1. Quy tắc này không đổi trạng thái ngày, số phút và công quy đổi.
- **Công tác (DA7):** người đi công tác cả ngày không qua cổng. Trước giờ kết thúc ca của chính ngày đó, trạng thái đã là `cong_tac` nhưng ngày công, công quy đổi, phút công tác đều 0; hết ca mới tính. Phép không tích "tính công", phép chờ duyệt, hoặc phần trong ca chưa tới nửa ca: giữ như cũ (`chua_vao`, `vang`).
- **Tham số:** `attendance.nguong_ngay_cong` = 0,5; đặt 0 là làm bao nhiêu cũng tính, như trước DA7.
- **Cờ phụ:**
  - `co_sua_tay`: có phiên nguồn thủ công hoặc phiên bị huỷ;
  - `co_ra_ngoai`: phút ra ngoài > 0;
  - `lam_ngay_nghi`: có phiên vào ngày nghỉ tuần, theo ngày nghỉ đã chép trong dòng công (mục 5.2);
  - `lam_ngay_le` (DA7 bước 2): có phiên vào ngày lễ;
  - `muon_co_phep`, `som_co_phep`;
  - `can_giai_trinh`: muộn hoặc về sớm không phép quá ngưỡng.
- **Công nhân:** thêm `ngay_vao_lam` (API tạo công nhân đặt bằng hôm nay; chưa đặt thì lấy ngày tạo) và `ngay_nghi_viec`.
- **Test:** T25:
  - ngày 5/10 (trước ngày vào làm 10/10) → `ngoai_thoi_gian_lam_viec`;
  - Chủ nhật 11/10 → `nghi_tuan`;
  - 12/10 có công → `du_cong`;
  - 13/10 → `vang`;
  - hôm nay 29/10 → `chua_vao`;
  - 30/10 → `chua_den`;
  - 15 ngày vắng; P6 (`nghi_phep`).
- **Test DA7:** `NuaCaTest` (11, 240, 269 phút → 0; 270 phút → 1), `CongTacTest`; bước 2: `TrangThaiNgayTest`. **Ví dụ:** [KB 20], [KB 30] (ngày công 0), [KB 40], [KB 42], [KB 43].

---

## 11. Ngày nghỉ hằng tuần, ngày lễ, ngày ngừng việc

- **Nghỉ tuần:** theo từng ca, đặt ở trang Ca làm (`shifts.ngay_nghi_tuan`); ca chưa đặt thì theo `attendance.ngay_nghi_tuan` = `[chu_nhat]`.
  - Không có phiên → `nghi_tuan` (không tính vắng), kể cả khi có phép công tác.
  - Có phiên → tính bình thường, kèm cờ `lam_ngay_nghi`.
- **Ngày lễ (Q18, làm ở DA7 bước 2):** danh sách trong bảng `ngay_le`, chung cho cả công trường.
  - Không có phiên → `nghi_le`: ngày công 0, không phải vắng, không vào Việc cần xử lý. Ngày lễ rơi vào Chủ nhật cũng là `nghi_le`.
  - Có phiên → tính như ngày thường, kèm cờ `lam_ngay_le`; rơi vào Chủ nhật thì có cả `lam_ngay_nghi`.
  - `scripts/khoi_tao_ngay_le.py` thêm ngày lễ dương lịch cố định của năm nay và năm sau, chạy lại không nhân đôi: 01/01, 30/04, 01/05, 02/09, 24/11 (từ 2026), 27/07 (từ 2027).
  - Script chỉ nhắc, người dùng phải nhập tay: Tết Âm lịch, Giỗ Tổ Hùng Vương, ngày nghỉ thứ hai của Quốc khánh, ngày nghỉ bù khi ngày lễ trùng ngày nghỉ tuần.
  - **24/11 và 27/07 là hai ngày lễ mới: phải đối chiếu văn bản luật trước khi đưa vào báo cáo.**
  - **Trang Lễ, ngừng việc (DA7 bước 3)**, thẻ Ngày lễ: nút "Thêm các ngày cố định" làm việc như script cho năm đang xem. `GET /api/ngay-le?nam=` trả thêm hai phần nhắc:
    - `con_thieu`: ngày phải nhập tay mà năm đó chưa có. Coi là đã nhập khi có ngày lễ nào trong khoảng: Tết Âm lịch 20/01–25/02, Giỗ Tổ 25/03–29/04, ngày nghỉ thứ hai của Quốc khánh 01/09 hoặc 03/09. Ngày cố định và ngày nghỉ bù không tính.
    - `goi_y_nghi_bu`: ngày lễ rơi vào ngày nghỉ tuần của ca chung thì gợi ý ngày làm việc kế tiếp, ví dụ 30/04/2028 (Chủ nhật) → 02/05/2028. Ngày có tên bắt đầu bằng "Nghỉ bù" không đưa vào phép tính, nên thêm xong thì hết gợi ý chứ không nhảy sang ngày sau.
- **Ngày ngừng việc (DA7 bước 2):** mưa bão, chờ vật tư…, ghi cho một tổ hoặc cả công trường kèm lý do (bảng `ngay_ngung_viec`).
  - Không có phiên → `ngung_viec`: ngày công 0, không phải vắng, không vào Việc cần xử lý. Người có phép nghỉ hoặc đi công tác hôm đó thì vẫn là "Nghỉ phép", "Công tác".
  - Có phiên (đã vào rồi được cho về): đi muộn, về sớm coi là **có phép**, không đòi giải trình. Công vẫn theo phút làm thật, nên chưa tới nửa ca thì ngày công 0.
- Hai danh sách này nhập ở trang Lễ, ngừng việc (DA7 bước 3): ngày lễ do người có `cau_hinh.sua` nhập, ngày ngừng việc do người có `cham_cong.sua` nhập. Thêm hoặc xoá cho ngày đã qua thì trạng thái của ngày đó đổi; trang web nhắc trước.
- Hệ thống không tính tiền ngày lễ, ngày ngừng việc.
- **Test:** DA7 bước 2: các test `test_13_*`, `NgayLeCoDinhTest`; bước 3: `NgayNghiTest`. **Ví dụ:** [KB 21] (chưa nhập ngày lễ vào danh sách thì 02/09 tính như ngày thường), [KB 42], [KB 43].

---

## 12. Chấm công thủ công, phép, xác nhận không phép

### 12.1. Theo phiên (Q11)

| Thao tác | API | Hàm |
|---|---|---|
| Thêm phiên (giờ ra để trống = phiên mở) | `POST /api/phien` {worker_id, ngay, gio_vao, gio_ra?, ly_do} | `them_phien` |
| Sửa giờ vào / giờ ra (kể cả đóng phiên mở hoặc phiên thiếu giờ ra) | `PATCH /api/phien/{id}` {gio_vao?, gio_ra?, ly_do} | `sua_phien` |
| Huỷ phiên | `POST /api/phien/{id}/huy` {ly_do} | `huy_phien` |
| Chấm bù cùng một giờ cho nhiều người (DA7 bước 3, mục 12.4) | `POST /api/phien/nhieu-nguoi` {worker_ids, ngay, gio_vao?, gio_ra?, ly_do} | `cham_bu_nhieu_nguoi` |
| Giao diện cũ: sửa giờ vào **phiên đầu** / giờ ra **phiên cuối** | `POST /api/cham-cong-thu-cong` (giữ nguyên) | `cham_thu_cong` |

**Từ chối** (lỗi 400, câu tiếng Việt):
- lý do rỗng;
- thời điểm **lớn hơn hiện tại** (xét cả giờ);
- giờ ra ≤ giờ vào (**bằng nhau cũng từ chối**);
- phiên chồng lấn phiên khác cùng ngày công (phiên chưa có giờ ra coi như kéo dài mãi). DA7 bước 2: xét cả phiên của ngày liền trước và ngày liền sau, vì ca đêm lấn sang ngày khác; phiên của **ngày khác** mà chưa có giờ ra thì bỏ qua, không chặn việc chấm tay;
- ngày nằm ngoài mọi đợt làm việc (mục 13);
- đã có phiên mở mà thêm phiên mở nữa;
- sửa phiên đã huỷ;
- giờ mới giống giờ đang có.

**Giờ nhập tay của ca đêm (DA7 bước 2).** Ô nhập chỉ có giờ:phút, nên phải biết đó là giờ của ngày công hay của sáng hôm sau. Mốc chia là **điểm giữa** của khoảng trống từ giờ hết ca đến giờ vào ca kế tiếp: giờ nhỏ hơn mốc là của sáng hôm sau, còn lại là của ngày công.

| Ca | Khoảng trống | Giờ trước mốc này là của sáng hôm sau |
|---|---|---|
| 22:00–06:00 | 06:00 → 22:00 | 14:00 |
| 18:00–06:00 | 06:00 → 18:00 | 12:00 |
| ca thường | – | không có: luôn cùng ngày, như cũ |

- Ví dụ [KB 40]: nhập vào 22:10, ra 06:05 cho ngày 02/11 là từ 22:10 ngày 02/11 đến 06:05 ngày 03/11.
- Một hàm duy nhất, `ca.thoi_diem`, dùng cho cả chấm tay và phép (mục 12.2).
- Nhập ngược (vào 06:05, ra 22:10) thì câu lỗi nhắc thêm mốc chia: "Giờ ra phải sau giờ vào (ca qua đêm: giờ trước 14:00 là của sáng hôm sau)".
- Trên web (DA7 bước 3), hộp Ngày công và hộp Chấm bù nhắc sẵn mốc này cho ca đêm, lấy từ `ca_gio.moc_hom_sau` của máy chủ (mục 14.3).

**Nhật ký** `nhat_ky_cham_cong`: mỗi thay đổi một dòng (`them_phien`, `sua_vao`, `sua_ra`, `huy_phien`) gồm giá trị cũ, giá trị mới (`HH:MM:SS`), lý do, người sửa, thời điểm. Giờ của sáng hôm sau ghi thêm "(hôm sau)", ví dụ `22:10:00–06:05:00 (hôm sau)` (DA7 bước 2).
- Xem nhật ký: `GET /api/bang-cong/{attendance_id}/nhat-ky`, hoặc `GET /api/bang-cong/cong-nhan/{worker_id}/{ngay}` (trả kèm phiên, phép, nhật ký).
- `attendance.note`, `updated_by`, `updated_at` giữ thông tin lần sửa tay gần nhất. **Lượt tự động không ghi đè** các trường này.

**Test:** T17, T18 (6 trường hợp từ chối, không ghi nhật ký), T19, `ChamThuCongTest`, `ApiV2Test`; DA7 bước 2: `ChamTayPhepCaDemTest`. **Ví dụ:** [KB 18], [KB 19], [KB 24], [KB 25], [KB 38], [KB 40].

### 12.2. Phép / giải trình (Q21)

- **Bảng `phep`:** loại `ve_som` (cần `tu_gio`), `di_muon` (cần `den_gio`), `ra_ngoai_cong_viec` (cần `tu_gio < den_gio`), `nghi_ca_ngay`.
- **`tinh_cong`:** mặc định **có** cho `ra_ngoai_cong_viec`, **không** cho `ve_som` / `di_muon`; trên giao diện là ô "Có tính công". Cách cộng: mục 8. Mô tả phép có thêm "(tính công)", ví dụ "Về sớm từ 15:00 (tính công)".
- **Ràng buộc:**
  - lý do bắt buộc;
  - ngày ≤ hôm nay + `phep_toi_da_truoc_ngay` (30); không giới hạn quá khứ;
  - ngày nằm trong một đợt làm việc, kể cả đợt cũ (mục 13).
- **Không trùng giờ (DA7):** mỗi phép là một khoảng giờ trong ngày: nghỉ cả ngày = cả ngày; đi muộn = đầu ngày đến `den_gio`; về sớm = `tu_gio` đến hết ngày; ra ngoài = `tu_gio` đến `den_gio`. Phép mới chồng lên phép `cho_duyet` hoặc `da_duyet` khác cùng ngày của người đó → lỗi 400, ví dụ `Ngày 30/10/2026 đã có phép trùng giờ: Đi muộn đến 09:00 (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước`.
  - Hai khoảng chỉ chạm nhau thì được: đi muộn đến 09:00 cùng ra ngoài 09:00–11:00. Hôm đó vào lúc 11:00 là đi muộn **có phép**, vì hai phép nối nhau che hết phần vắng (mục 6, 7).
  - Kiểm tra bên trong `khoa_cong_nhan`, chỉ lúc **thêm** phép. Phép đã huỷ, bị từ chối không tính. Phép cũ đã chồng nhau giữ nguyên.
- **Phép của ca đêm (DA7 bước 2):** giờ của phép hiểu giống giờ nhập tay ở mục 12.1, cho mọi chỗ: tính trạng thái, kiểm trùng, kiểm "đến giờ phải sau từ giờ". Với ca 22:00–06:00 [KB 41]:
  - về sớm từ 03:00 là 03:00 sáng hôm sau;
  - ra ngoài 23:00–01:00 được nhận, mô tả trong nhật ký và trên web là `Ra ngoài công việc 23:00–01:00 (hôm sau)`;
  - 23:00–01:00 và 00:30–02:00 là trùng giờ;
  - "đầu ngày", "hết ngày" ở quy tắc trùng giờ là 24 giờ tính từ mốc chia: từ 14:00 đến 14:00 hôm sau.
- **Công tác cả ngày (DA7):** nhập phép "Ra ngoài vì công việc" theo giờ ca, ví dụ 07:00–17:00, có tích "Có tính công". Không cần quét cổng (mục 10); lúc về có đi ngang cổng ở cuối ca thì cũng không bị nhắc (mục 14.2). Ngày đó hiện "Công tác" ở bảng công ngày và tab Bảng công của trang chi tiết công nhân, hiện "CT" ở bảng công tháng và Excel.
- **Trạng thái (DA2):** `cho_duyet` → `da_duyet` hoặc `tu_choi`; `cho_duyet` hoặc `da_duyet` → `huy`.
  - Người tạo có quyền `phep.duyet` (Quản trị, Nhân sự): phép là `da_duyet` ngay, như trước DA2 (P1–P9 không đổi).
  - Người tạo chỉ có `phep.de_nghi` (Tổ trưởng, chỉ công nhân tổ mình): phép là `cho_duyet`.
  - Duyệt (`phep.duyet`: Quản trị, Ban chỉ huy, Nhân sự): lưu `nguoi_duyet`, `thoi_diem_duyet`; ngày công tính lại (ví dụ vắng thành nghỉ phép).
  - Từ chối: bắt buộc lý do (`ly_do_tu_choi`); ngày công không đổi.
  - Huỷ: người có `phep.duyet` huỷ được phép chờ duyệt và đã duyệt; tổ trưởng chỉ huỷ được phép đang chờ duyệt (403 với phép đã duyệt).
  - Duyệt hoặc từ chối phép không ở trạng thái chờ duyệt: lỗi 400 `Phép này không ở trạng thái chờ duyệt (đang là: …)`.
- **Phép từ ngày đến ngày (DA7 bước 3):** `POST /api/phep/nhieu-ngay`, thân như một phép nhưng có `tu_ngay`, `den_ngay`; tối đa 31 ngày. Vẫn **mỗi ngày một dòng** `phep`; quyền, trạng thái chờ duyệt, hạn báo trước như một phép.
  - Tự bỏ ngày nghỉ hằng tuần (theo ca của từng ngày) và ngày lễ, trả về trong `bo_qua`. Không còn ngày nào thì báo lỗi.
  - Một ngày trùng phép khác hoặc ngoài thời gian làm việc thì không tạo ngày nào; câu lỗi nêu rõ các ngày.
- **Một đợt (DA7 bước 3)** là các phép cùng công nhân, người tạo, thời điểm tạo, loại, giờ và trạng thái (`phep.khoa_dot`); không có cột riêng trong CSDL. Phép của một lệnh từ ngày đến ngày dùng chung một thời điểm tạo.
  - `POST /api/phep/nhieu` {hanh_dong: `duyet` / `tu_choi` / `huy`, ids, ly_do} xử lý nhiều phép của **một** công nhân. Quyền từng hành động như API một phép. Một phép sai trạng thái thì không đổi phép nào.
  - Huỷ riêng một ngày thì ngày đó rời đợt, vì trạng thái khác; các ngày còn lại vẫn là một đợt.
- **Chỉ `da_duyet` có tác dụng:** trạng thái ngày, số phút, công quy đổi, bảng công ngày, tháng, Excel, Việc cần xử lý chỉ đọc phép đã duyệt (`cham_cong.phep_cua_ngay`, `bao_cao._phep(trang_thai=da_duyet)`). Phép chờ duyệt chỉ để hiện: bảng công ngày và hộp Ngày công trả thêm trường `phep_cho_duyet`; ô vắng, đi muộn, về sớm có phép chờ duyệt vẫn là việc cần xử lý (mục 14.2).
- **Nhật ký:** mỗi bước một dòng `nhat_ky_cham_cong` (`them_phep`, `duyet_phep`, `tu_choi_phep`, `huy_phep`), phép chờ duyệt ghi thêm "(chờ duyệt)"; sau đó tính lại ngày đó nếu đã có dòng công.
- **API:** `POST /api/phep`, `POST /api/phep/nhieu-ngay`, `POST /api/phep/nhieu`, `POST /api/phep/{id}/huy`, `POST /api/phep/{id}/duyet`, `POST /api/phep/{id}/tu-choi` {ly_do}, `GET /api/phep?worker_id=&ngay=&tu=&den=&trang_thai=` (không gửi `trang_thai`: mọi trạng thái trừ đã huỷ; mỗi phép có `dot`, các phép cùng đợt có cùng giá trị).
- **Ảnh hưởng:** mục 6, 7, 8, 10.
- **Test:** P1–P9, `test_huy_phep_va_kiem_tra`, `test_bao_cao_thang_tach_co_phep_khong_phep`; DA2: Q10–Q13 trong `tests/test_phan_quyen.py` (phép chờ duyệt không tính công, duyệt thì vắng thành nghỉ phép, từ chối bắt buộc lý do, tổ trưởng không huỷ được phép đã duyệt); DA7: `PhepTrungTest`, `CongTacTest`; DA7 bước 2: `ChamTayPhepCaDemTest`; bước 3: `PhepNhieuNgayTest`, `DotPhepTest`. **Ví dụ:** [KB 33], [KB 34], [KB 35], [KB 41].

### 12.3. Xác nhận không phép
`POST /api/viec-can-xu-ly/xac-nhan-khong-phep` có hai cách gọi, lý do đều không bắt buộc.

**Ngày đi muộn / về sớm:** {attendance_id, ly_do?} (hàm `xac_nhan_khong_phep`):
- đặt `attendance.da_xac_nhan_khong_phep`;
- ghi nhật ký `xac_nhan_khong_phep`;
- ngày đó rời khỏi Việc cần xử lý.

**Ngày vắng:** {worker_id, ngay, ly_do?} (hàm `xac_nhan_vang`, chạy dưới `khoa_cong_nhan`):
- ngày vắng thường không có dòng `attendance`, nên **không** dùng cờ ở trên và **không** tạo dòng `attendance` rỗng;
- cách lưu duy nhất là một dòng `nhat_ky_cham_cong`: `hanh_dong = xac_nhan_vang`, `worker_id`, `ngay`, `attendance_id = NULL`, `ly_do`, `user_id`. Ngày đã có dòng này là đã xác nhận. **Không đổi cấu trúc CSDL;**
- ngày **vẫn là `vang`**, ngày công 0, bảng tháng vẫn đếm là vắng; chỉ rời khỏi danh sách;
- từ chối (lỗi 400, không ghi nhật ký), xét theo thứ tự:
  - trạng thái ngày khác `vang`: `Ngày {dd/mm/yyyy} không phải ngày vắng (đang là: {trạng thái}), không xác nhận được`; ca đêm hôm qua chưa hết ca thì vẫn là `chua_vao` nên cũng bị từ chối;
  - đã xác nhận: `Ngày {dd/mm/yyyy} đã được xác nhận vắng không phép`;
  - ngoài cửa sổ xét (mục 14.2): `Ngày {dd/mm/yyyy} nằm ngoài khoảng xét vắng ({từ} – {đến})`;
- thiếu cả `attendance_id` lẫn `worker_id` + `ngay`: `Cần gửi attendance_id, hoặc worker_id và ngay`.

Xác nhận được giữ lại khi ngày đổi trạng thái rồi quay về: đã xác nhận, sau đó thêm phép nghỉ cả ngày rồi huỷ phép, thì mục **không** hiện lại.

Test: `test_xac_nhan_khong_phep_roi_khoi_danh_sach`, V6, V7, V9, V11. **Ví dụ:** [KB 36].

### 12.4. Chấm bù nhiều người (DA7 bước 3)

`POST /api/phien/nhieu-nguoi` {worker_ids, ngay, gio_vao?, gio_ra?, ly_do}, quyền `cham_cong.sua`, mỗi lần 1–100 người. Dùng khi cổng mất điện hoặc cả tổ quên quét. Trên web là nút "Chấm bù nhiều người" ở Bảng công ngày.
- Có `gio_vao`: thêm một phiên cho từng người; `gio_ra` trống là phiên đang mở.
- Không có `gio_vao`: `gio_ra` đóng phiên đang mở hoặc thiếu giờ ra của từng người. Người không có phiên như vậy là lỗi.
- Kiểm tra từng người như chấm tay một người (mục 12.1). Có người sai thì **không ghi cho ai**; câu lỗi nêu mã và tên từng người, lỗi giống nhau gom lại. Mỗi người một dòng nhật ký.
- **Test:** `ChamBuTest`.

---

## 13. Nghỉ việc, đi làm lại, đổi tổ (Q12, Q13)

- **Cho nghỉ việc** (`POST /api/cong-nhan/{id}/nghi-viec`), làm dưới khoá theo công nhân:
  - lưu `ngay_nghi_viec` = hôm nay;
  - **đóng mọi phiên đang mở tại thời điểm thao tác** (`nguon_ra = thu_cong`, nhật ký `dong_khi_nghi_viec`);
  - xoá mẫu khuôn mặt.
- Các ngày sau ngày nghỉ việc → `ngoai_thoi_gian_lam_viec`. Ngày nghỉ việc **không** bị đưa vào Việc cần xử lý vì "về sớm" (lựa chọn C9). Ngày đó làm chưa tới nửa ca thì ngày công 0 (DA7, mục 10), công quy đổi vẫn theo phút thực tế.
  - Cho nghỉ giữa ca đêm, ví dụ lúc 02:00 ngày 03/11: `ngay_nghi_viec` là 03/11, phiên vừa đóng vẫn là công của ngày 02/11 và không bị coi là về sớm.
- **Đi làm lại:** ghi đợt vừa rồi vào `dot_lam_viec` (DA7 bước 2), xoá `ngay_nghi_viec`, `ngay_vao_lam` = hôm nay, xoá thông tin đồng ý (phải đồng ý và đăng ký mặt lại).
  - Các ngày của đợt cũ giữ nguyên: vắng vẫn là vắng, vẫn chấm bù và thêm phép được. Khoảng giữa hai đợt là `ngoai_thoi_gian_lam_viec`.
  - Sửa `ngay_vao_lam` thì không được lùi vào đợt cũ.
- **Đổi tổ (DA7 bước 2)**, hàm `cong_nhan.sua_cong_nhan`:
  - mặc định tính **từ hôm nay**. Đợt ở tổ cũ ghi vào `lich_su_to`, đến hết hôm qua; các ngày đó vẫn theo ca, ngày ngừng việc và bảng công của tổ cũ;
  - chọn được ngày khác, từ ngày đầu ở tổ hiện tại đến hôm nay: trường `chuyen_to_tu_ngay` của `PATCH /api/cong-nhan/{id}`, trên web là ô "Ở tổ mới từ ngày" (DA7 bước 3). Chọn đúng ngày đầu thì coi là sửa nhầm: cả đợt tính cho tổ mới, không ghi lịch sử;
  - gửi lại đúng tổ đang có thì không ghi gì. Mỗi lần đổi có 1 dòng nhật ký hệ thống "Đổi tổ của công nhân".
- **Hai bảng `lich_su_to`, `dot_lam_viec` chỉ lưu các đợt đã qua.** Tổ hiện tại và đợt hiện tại vẫn ở bảng `workers`; không có dòng lịch sử nào nghĩa là dùng cột hiện tại.
- **So khớp mặt** (Q13): chỉ công nhân **đang làm + đã đồng ý + ≥ 3 mẫu**. Ghi nhận đồng ý thì xoá bộ nhớ đệm nhận diện.
- **Test:** T20 (đóng phiên lúc 10:00, làm 180, lượt sau `KHONG_NHAN_RA`, không có Việc cần xử lý), T21; DA7 bước 2: `LichSuToTest`, `test_10_cho_nghi_viec_giua_ca_dem`; bước 3: `test_6_chuyen_to_tu_ngay`. **Ví dụ:** [KB 20], [KB 44].

---

## 14. Báo cáo

### 14.1. Tổng quan (`GET /api/tong-quan`)

| Con số | Định nghĩa |
|---|---|
| `so_cong_nhan` | công nhân đang làm |
| `da_vao` | công nhân có dòng công hôm nay với giờ vào, cộng người vào ca từ **hôm qua** mà phiên còn mở và chưa quá hạn thiếu giờ ra (DA7 bước 2: ca đêm) |
| `dang_co_mat` | công nhân có **phiên `mo`** hôm nay, cộng người của hôm qua như dòng trên |
| `so_luot` | mọi lượt hôm nay |
| `luot_dat` | lượt `ghi_vao` hôm nay (lựa chọn C7) |
| `luot_khong_dat` | chỉ ở chế độ cũ (cổng chỉ khuôn mặt: `null`): lượt **màn hình đỏ** vì thiếu bảo hộ, tức lượt VÀO của người đã nhận ra bị `KHONG_DAT`, trong cửa sổ vào. Không gộp giả mạo và không đủ điều kiện |
| `ty_le_dat` | `luot_dat / (luot_dat + luot_khong_dat)`, làm tròn 3 chữ số; cổng chỉ khuôn mặt: `null` |
| `nghi_gia_mao`, `chua_xac_thuc` (DA1) | số lượt `GIA_MAO` (đỏ) và số lượt nghi giả mạo lần đầu phải thử lại (vàng) |
| `khong_du_dieu_kien` (DA1) | số lượt bị chặn vì hồ sơ an toàn chưa đủ |
| `che_do` (DA1) | chế độ cổng, để giao diện chọn thẻ |
| (DA3) người **không** có `cham_cong.xem` | Giám sát an toàn (quyết định duyệt DA3): API mở bằng `chung_chi.xem`, chỉ trả `ngay`, `che_do`, `so_cong_nhan`, `viec_can_xu_ly` và hai khoá điều kiện dưới đây; không trả số liệu chấm công, lượt cổng (không chạy các truy vấn đó). Giao diện ẩn các thẻ chấm công |
| `dieu_kien_hom_nay` (DA3) | số công nhân **đang làm** theo màu điều kiện hôm nay `{xanh, vang, do}`; tổ trưởng: tổ mình. Chỉ người có quyền `dieu_kien.xem` |
| `sap_het_han` (DA3) | tối đa 10 mục vàng gần hạn nhất (chứng chỉ, khám, hợp đồng; hạn trong `dieu_kien.bao_truoc_ngay` ngày tới), mỗi mục có `tab` để mở đúng tab hồ sơ. Mỗi mục chỉ hiện với người có quyền của loại đó (như bảng ở 14.2): không có mục sức khoẻ với người không có `suc_khoe.chi_tiet`, không có mục hợp đồng với người không có `cong_nhan.sua` |
| `viec_can_xu_ly` (mới) | số mục Việc cần xử lý |
| `luot_theo_gio` | mỗi giờ: `dat` / `khong_dat` / `khac` (theo kết quả bảo hộ, như cũ) + **mới** `xanh` / `do` / `vang` (theo màu màn hình) |

Test: T24 (vào KHONG_DAT + người lạ KHONG_DAT + ra KHONG_DAT → `luot_khong_dat` = 1), `test_tong_quan_dem_luot_theo_gio_hom_nay`; DA7 bước 2: `test_9_dang_lam_ca_dem_qua_nua_dem_thi_dang_co_mat`. **Ví dụ:** [KB 37] (02:00, hai người đang làm ca đêm).

### 14.2. Việc cần xử lý (`GET /api/viec-can-xu-ly`)

Mỗi mục gồm: loại, công nhân, ngày, mô tả, `attendance_id`.
- `thieu_gio_ra`: ngày có phiên thiếu giờ ra.
- `di_muon_khong_phep`: muộn > `nguong_can_giai_trinh_phut` (15), không phép, chưa xác nhận.
- `ve_som_khong_phep`: tương tự, và **chỉ khi ca của ngày đó đã kết thúc**, không phải ngày cho nghỉ việc.
- `vang_khong_phep`: mô tả `Vắng cả ngày, chưa có phép`, `attendance_id` thường null (khác null khi mọi phiên của ngày đã bị huỷ). Vào danh sách khi **đủ cả**:
  1. trạng thái ngày do `trang_thai_ngay` tính ra (mục 10) là `vang`; hàm này đã tự loại ngày có phiên, nghỉ tuần, nghỉ lễ, ngừng việc, có phép nghỉ cả ngày, công tác, ngoài thời gian làm việc, hôm nay và ca chưa hết (`chua_vao`), tương lai (`chua_den`);
  2. ngày nằm trong cửa sổ từ `hôm nay − vang_xet_toi_da_ngay` (31) đến **hôm qua**; đặt 0 là tắt loại việc này;
  3. chưa có dòng nhật ký `xac_nhan_vang` (mục 12.3).

  Công nhân chưa đăng ký khuôn mặt vẫn xét bình thường. Công nhân xét: đang làm, cộng người nghỉ việc từ đầu cửa sổ trở đi.
- `co_mat_chua_cham_cong` (DA5a, 30/12/2026): camera phòng lab nhận ra công nhân nhưng lúc đó chưa có giờ vào. **Chỉ là lời nhắc, không phải vi phạm, không đổi công.** Mỗi công nhân mỗi ngày một mục, `attendance_id` null, mô tả `Camera phòng lab thấy lúc 08:12, chưa có giờ vào` (nhiều lần: `thấy lần đầu .., lần cuối ..`). Nguồn: dòng `su_kien_vi_pham` loại `chua_cham_cong` (`docs/GIAM_SAT_PHONG_LAB.md`).
  - Cửa sổ: từ `hôm nay − vang_xet_toi_da_ngay` đến **hôm nay** (ngày vắng thì chỉ đến hôm qua).
  - **Ngày của lời nhắc là ngày công** của lúc đó (mục 4), cho cả camera lẫn cổng (DA7 bước 2). Người có ca đêm ngày 02/11 mà quét lúc 05:40 ngày 03/11, chưa có phiên nào, thì nhắc ở ngày 02/11 [KB 40].
  - Mỗi lần thấy được bỏ ra khi có phiên chưa huỷ, của ngày công đó hoặc ngày công liền trước, mà giờ ra **sau** lúc bắt đầu thấy hoặc phiên còn mở. Phiên thiếu giờ ra thì chỉ tính khi là của chính ngày đó. Mô tả chỉ kể các lần còn lại; không còn lần nào thì mục biến mất.
  - Phiên của **ngày khác** không làm mất mục, trừ phiên còn mở hoặc kéo dài qua lúc đó (ca đêm).
  - Mục vắng cùng người, cùng ngày có thêm " (camera phòng lab có thấy trong ngày)" để cán bộ không xác nhận nhầm.
  - **Nguồn thứ hai (DA7): lượt quét ở cổng** (`cham_cong.quet_cong_chua_cham_cong`). Lấy lượt `ppe_checks` đã nhận ra công nhân nhưng bị từ chối với lý do `sap_het_ca` hoặc `ngoai_gio_vao`, thời điểm từ `kết thúc ca − khong_vao_cuoi_ca_phut` đến `kết thúc ca + missing_checkout_hours` (ca mẫu: 16:30–21:00; ca đêm 22:00–06:00: 05:30–10:00 sáng hôm sau), trong cùng cửa sổ ngày.
    - Không nhắc khi ngày đó có phiên chưa huỷ đang mở (hoặc thiếu giờ ra), hoặc có giờ ra từ 16:30 trở đi. Vì vậy người quét lúc 17:00:23, cán bộ nhập giờ ra 17:00 là mục mất.
    - Cũng không nhắc khi ngày đó có phép ra ngoài công việc **đã duyệt** mà `den_gio` từ 16:30 trở đi: người đó đi công tác tới cuối ca, coi như đã có giờ cuối ca. Ví dụ công tác 07:00–17:00, hoặc làm sáng rồi công tác 13:00–17:00, quét lúc 16:45. Công tác 08:00–10:00, hoặc phép còn chờ duyệt, thì vẫn nhắc.
    - Phép công tác tới cuối ca nhưng chưa đủ nửa ca (ví dụ 15:00–17:00) thì ngày vẫn là vắng. Không có mục nhắc riêng, nhưng mục Vắng **vẫn ghi** " (có quét ở cổng lúc 17:00)" để cán bộ không xác nhận nhầm (DA7 bước 2; bước 1 bỏ sót chỗ này).
    - Mô tả: `Quét ở cổng lúc 17:00, chưa có giờ vào`; ngày đã có phiên: `Quét ở cổng lúc 17:00, sau giờ ra 11:30`. Có cả hai nguồn thì gộp vào một mục: `Camera phòng lab thấy lúc 08:12, quét ở cổng lúc 17:00, chưa có giờ vào`.
    - Mục vắng và mục về sớm cùng người, cùng ngày có thêm " (có quét ở cổng lúc 17:00)".
- `nghi_phep_van_di_lam` (DA7), tên "Có phép nghỉ nhưng vẫn đi làm": phép nghỉ cả ngày **đã duyệt** mà ngày đó có giờ vào, từ `hôm nay − vang_xet_toi_da_ngay` đến hôm nay. Mô tả `Có phép nghỉ cả ngày, nhưng đã vào làm lúc 07:02`, kèm `phep_id`. Công của ngày vẫn tính theo phiên, không đổi.
- `phep_cho_duyet` (DA2): mỗi **đợt** phép đang chờ duyệt một mục (mục 12.2; phép một ngày là đợt có một phép), mô tả `<mô tả phép>. Lý do: <lý do>`, kèm `phep_id`, `nguoi_de_nghi`. Giao diện có nút Duyệt, Từ chối.
  - DA7 bước 3: đợt nhiều ngày thì `ngay` là ngày đầu, `phep_id` là phép đầu, mô tả thêm số ngày, ví dụ `Nghỉ cả ngày, 4 ngày từ 05/01/2027 đến 08/01/2027. Lý do: Về quê`. Mục nào cũng có `den_ngay`, `so_ngay`, `phep_ids`; Duyệt, Từ chối áp dụng cho cả đợt.
- Giờ trong mô tả là của sáng hôm sau (ca đêm) thì ghi thêm "(hôm sau)" (DA7 bước 3).
- **Phép chờ duyệt chưa có tác dụng:** ngày vắng, đi muộn, về sớm có phép chờ duyệt **vẫn** là mục cần xử lý, mô tả thêm " (có phép đang chờ duyệt)". Duyệt phép thì mục biến mất (ngày thành nghỉ phép hoặc có phép); từ chối thì mục còn nguyên, bỏ phần ghi thêm.
- **Theo vai trò (DA2):** mỗi người chỉ nhận loại việc mình xử lý được; tổ trưởng chỉ công nhân **hiện** ở tổ mình, kể cả việc của những ngày người đó còn ở tổ khác.

  | Loại | Quyền để thấy | Vai trò |
  |---|---|---|
  | `thieu_gio_ra` | `cham_cong.sua` | Quản trị, Nhân sự |
  | `di_muon_khong_phep`, `ve_som_khong_phep`, `vang_khong_phep` | `cham_cong.sua` hoặc `phep.de_nghi` | Quản trị, Nhân sự, Tổ trưởng (để đề nghị phép) |
  | `co_mat_chua_cham_cong` (DA5a) | `cham_cong.sua` hoặc `phep.de_nghi` | Quản trị, Nhân sự; Tổ trưởng chỉ xem để nhắc người của tổ |
  | `phep_cho_duyet` | `phep.duyet` | Quản trị, Ban chỉ huy, Nhân sự |
  | `nghi_phep_van_di_lam` (DA7) | `phep.duyet` | Quản trị, Ban chỉ huy, Nhân sự |

  Không có quyền nào ở trên và không có `chung_chi.xem` (từ DA3 chỉ còn Bảo vệ): API trả 403, menu không có trang Việc cần xử lý. Gọi hàm không truyền người xem (`nguoi_xem=None`): mọi mục, mọi tổ, như trước DA2.
- **Hồ sơ an toàn (DA3):** chỉ công nhân **đang làm**, xét **hôm nay**, bằng truy vấn gộp (`dieu_kien.danh_gia_nhieu`, tối đa 5 truy vấn cho mọi người). Mỗi lý do của điều kiện vào làm thành một mục; `ngay` = hạn liên quan (không có hạn thì hôm nay), kèm `han`, `muc` (do / vang), `tab` (tab cần mở ở trang chi tiết công nhân). Giao diện có nút "Mở hồ sơ an toàn" (hoặc "Mở hồ sơ sức khoẻ", "Mở hợp đồng", "Mở đồ bảo hộ"); người chỉ xem chứng chỉ (Ban chỉ huy, Tổ trưởng) thấy "Xem hồ sơ an toàn", "Xem đồ bảo hộ", tab không có nút thêm, sửa, thu hồi.

  | Loại | Từ lý do | Quyền để thấy | Vai trò |
  |---|---|---|---|
  | `chung_chi_het_han`, `thieu_chung_chi`, `chung_chi_sap_het_han` | chứng chỉ bắt buộc của nhóm huấn luyện | `chung_chi.xem` (nút sửa: `chung_chi.sua`) | Quản trị, Nhân sự, Giám sát an toàn, Ban chỉ huy, Tổ trưởng (tổ mình) |
  | `kham_qua_han` (gồm cả "chưa có hồ sơ khám"), `kham_khong_du`, `kham_sap_den_han` | khám sức khoẻ (khi `bat_buoc_kham_suc_khoe`) | `suc_khoe.chi_tiet` | Quản trị, Nhân sự |
  | `hop_dong_het_han` (gồm cả "chưa có hợp đồng"), `hop_dong_sap_het_han` | hợp đồng (khi `bat_buoc_hop_dong`) | `cong_nhan.sua` | Quản trị, Nhân sự |
  | `bao_ho_den_han_thay` (DA3 mục 5) | lần cấp **mới nhất** của mỗi món đồ bảo hộ có hạn thay trong `dieu_kien.bao_truoc_ngay` ngày tới (vàng) hoặc đã qua (đỏ); khi `cap_phat_bao_ho.bat` | `chung_chi.xem` (nút sửa: `chung_chi.sua`) | như dòng chứng chỉ |

  Người không có quyền xem sức khoẻ **không** nhận mục sức khoẻ (hàm bỏ hẳn phần xét khám cho người đó). Quyết định duyệt DA3: mục chứng chỉ và đồ bảo hộ hiện với người **xem** được chứng chỉ (tổ trưởng: tổ mình), Giám sát an toàn mở được trang này (trước đó 403, Q14 đã sửa theo). `kham_khong_du` là loại thêm so với prompt DA3, đã được duyệt (khám mới nhất kết luận không đủ sức khoẻ).
- **Cách xử lý có mặt nhưng chưa chấm công** (cần `cham_cong.sua`):
  - "Thêm giờ công": thêm phiên (ngày đã có phiên thì sửa giờ ra) như chấm công tay, mục tự biến mất;
  - "Bỏ qua" (`POST /api/viec-can-xu-ly/bo-qua-chua-cham-cong`, bắt buộc lý do): chỉ ghi một dòng nhật ký `bo_qua_chua_cham_cong`, bảng công không đổi, ngày đó không nhắc lại nữa.
- **Cách xử lý có phép nghỉ nhưng vẫn đi làm (DA7):** nút "Huỷ phép" (`POST /api/phep/{id}/huy`, bắt buộc lý do). Huỷ phép, hoặc huỷ hết phiên của ngày đó, thì mục tự mất.
- **Cách xử lý ngày vắng:**
  - thêm phép nghỉ cả ngày (đã duyệt): ngày thành `nghi_phep`, mục biến mất; huỷ phép khi ngày chưa được xác nhận thì mục **hiện lại**. Tổ trưởng thêm phép thì phép chờ duyệt, mục còn đến khi được duyệt;
  - xác nhận không phép (mục 12.3);
  - mở ngày công và thêm phiên: ngày có phiên nên rời danh sách.
- **Hiệu năng:** API này được gọi ở mọi trang (số trên menu), nên phiên, phép, nhật ký xác nhận của cả cửa sổ được đọc bằng các truy vấn gộp; mỗi công nhân × mỗi ngày chỉ còn tính trong bộ nhớ. Số truy vấn không tăng theo số công nhân và số ngày (V12). DA2 thêm một truy vấn phép chờ duyệt; để giữ giới hạn của V12, hai truy vấn ngày công (thiếu giờ ra; đi muộn, về sớm) gộp làm một. `selectinload` của SQLAlchemy gộp 500 khoá một lần, nên trên 500 dòng công mỗi 500 dòng thêm một truy vấn nạp phiên. DA7 thêm lượt quét ở cổng (1 truy vấn, có lượt nào thì thêm 5) và phép nghỉ vẫn đi làm (1 truy vấn), đều cố định. DA7 bước 2 thêm 5 truy vấn đọc lịch ca (mục 5.1); để vẫn trong giới hạn 15 của V12, các truy vấn đọc ngày công, công nhân và phép được gộp lại, nên V12 còn 14 truy vấn (bước 1: 15). Thời gian đo: `docs/bao_cao/05_KIEM_THU.md` mục 6.
- Báo nhầm (Q17) chưa có.

Test: V1–V5, V8–V10, V12; DA2: Q14 (`test_q14_viec_can_xu_ly_theo_vai_tro`); DA3: H18; DA7: `NhacTuCongTest`, `QuyenVaToTest`; DA7 bước 2: các test `test_8_*`, `test_11_*`, `test_no_buoc_1_*`; bước 3: `test_16_ca_dot_la_mot_muc_viec_can_xu_ly`, `test_18_viec_can_xu_ly_cua_ca_dem`. **Ví dụ:** [KB 36], [KB 40], [KB 43].

### 14.3. Bảng công ngày / tháng / Excel

- **Bảng công ngày** (`GET /api/bang-cong`):
  - giữ đủ các trường cũ (`gio_vao`, `gio_ra`, `di_muon_phut`, `ve_som_phut`, `so_phut_lam`, `trang_thai` cũ, `thieu_gio_ra`, `ghi_chu`);
  - thêm `attendance_id`, `trang_thai_ngay`, `ten_trang_thai`, `ngay_cong`, `cong_quy_doi`, `so_lan_ra_ngoai`, `phut_ra_ngoai`, `phut_cong_tac`, `phut_phep_tinh_cong`, các cờ, `phien` (danh sách phiên), `phep`.
  - DA7 bước 2 thêm `phut_lam_dem`, `lam_ngay_le`, `ten_ngay_le` (null: không phải ngày lễ), `ngung_viec` (lý do; null: không ngừng việc). `ca`, `to_doi` là ca và tổ của **ngày đó**.
  - **Giờ của sáng hôm sau (DA7 bước 3).** Các trường giờ cũ vẫn là `HH:MM`; thêm `gio_vao_hom_sau`, `gio_ra_hom_sau`, mỗi phiên thêm `vao_hom_sau`, `ra_hom_sau`, để mọi chỗ trên web ghi "06:05 (hôm sau)". Khối `ca_gio` có `bat_dau`, `ket_thuc`, `qua_dem`, `moc_hom_sau` (mốc chia giờ nhập tay ở mục 12.1; ca thường là `null`).
  - Danh sách công nhân: đang làm, cộng thêm người có công trong ngày, cộng thêm người nghỉ việc từ ngày đó trở đi.
  - Lọc theo tổ: người ở tổ đó **vào ngày đó**, kể cả người nay đã chuyển đi (DA7 bước 2).
- **Chi tiết một ngày** (`GET /api/bang-cong/cong-nhan/{worker_id}/{ngay}`): tổ trưởng mở được cả ngày mà công nhân, nay đã chuyển đi, còn ở tổ mình (DA7 bước 2). Mọi quyền khác vẫn theo tổ hiện tại.
- **Bảng công tháng** (`GET /api/bang-cong/thang`):
  - `ngay` giữ như cũ (các ngày có dòng công), cộng các ngày `cong_tac` (DA7: thường không có dòng công);
  - **mới** `trang_thai_ngay` {ngày: mã} cho **mọi ngày** trong tháng;
  - **mới** `da_xac_nhan_vang` [các ngày]: ngày vắng đã xác nhận không phép, chỉ để hiện trên ô ngày; vẫn đếm là vắng;
  - cột tổng: `so_ngay_cong` (theo quy tắc mục 10), `tong_phut`, `so_lan_muon`, và các cột mới `so_lan_muon_khong_phep`, `so_lan_muon_co_phep`, `so_lan_ve_som_khong_phep`, `so_lan_ve_som_co_phep`, `so_ngay_nghi_phep`, `so_ngay_vang`, `so_ngay_thieu_gio_ra`, `tong_phut_ra_ngoai`, `tong_phut_cong_tac`, `tong_phut_phep_tinh_cong`, `tong_cong_quy_doi`;
  - DA7 bước 2 thêm cột tổng `tong_phut_lam_dem`, `so_ngay_nghi_le`, `so_ngay_lam_le`, `so_ngay_ngung_viec`; `ca` là tên các ca có trong bảng, ví dụ "Ca hành chính, Ca đêm";
  - **lọc theo tổ dùng tổ của từng ngày (DA7 bước 2):** ai có ít nhất một ngày ở tổ đó trong tháng thì có trong bảng, kể cả người đã chuyển đi. Ngày ở tổ khác là `khac_to` ("Ở tổ khác"): không có ô công, không cộng vào tổng. Nhờ vậy số của hai tổ cộng lại bằng đúng số khi không lọc [KB 44]. Không lọc thì đủ cả tháng.
- **Excel:**
  - sheet "Bang cong": giữ vị trí các cột ngày, thêm 14 cột tổng (từ "Số ngày công" tới "Công quy đổi", có "Giờ phép tính công"); ô ngày công tác ghi "CT" (DA7);
  - sheet "Chi tiet": trạng thái **bằng chữ tiếng Việt**, thêm Số phiên, Ra ngoài, Công tác, Phép tính công, Công quy đổi; ngày công tác cũng có một dòng (DA7);
  - tô màu ô và ô vắng (Q20) chưa làm;
  - DA7 bước 3, sheet "Bang cong": ngày không có giờ làm ghi `L` (nghỉ lễ), `N` (ngừng việc), `P` (nghỉ phép), `CT` (công tác); vắng, nghỉ tuần, ngày chưa tới để trống. Bốn cột tổng mới "Giờ làm đêm", "Ngày nghỉ lễ", "Ngày làm lễ", "Ngày ngừng việc" đứng **trước** 14 cột cũ. Dòng dưới cùng là chú thích các ký hiệu;
  - DA7 bước 3, sheet "Chi tiet": thêm cột Ca, Làm đêm (phút), Ngày lễ; giờ của sáng hôm sau ghi "06:05 (hôm sau)".
- **Test:** T25, P6, `test_bao_cao_thang_tach_co_phep_khong_phep`, `test_bang_cong_thang_va_excel`, `BangThangTest` (DA7); DA7 bước 2: `test_12_hai_ca_cung_hien_du_trong_bang_cong`, `test_13_tong_cua_thang`, các test `test_14_*`; bước 3: `HomSauTest`. **Ví dụ:** [KB 28], [KB 42]–[KB 44].

---

## 15. Ràng buộc dữ liệu và đồng thời (Q15)

- **Ràng buộc trong CSDL:**
  - `attendance` duy nhất `(worker_id, work_date)`: mỗi người mỗi ngày một dòng công. Từ `0007_ca_lam`; trước đó có thêm `shift_id`;
  - `phan_ca` duy nhất `(worker_id, ngay)`, `ngay_le` duy nhất `ngay` (DA7 bước 2);
  - `attendance_segments` không có ràng buộc duy nhất, việc "mỗi ngày tối đa một phiên mở" được bảo đảm bằng khoá;
  - khoá ngoại: phiên → dòng công (xoá theo), → lượt (rỗng khi xoá lượt); nhật ký → dòng công / phiên / phép (rỗng khi xoá).
- **Khoá theo công nhân** (`khoa_cong_nhan`), bao quanh mọi lượt của người đã nhận ra, mọi thao tác chấm tay, phép, nghỉ việc, đi làm lại, sửa hồ sơ công nhân (có đổi tổ), phân ca và tác vụ nền:
  1. commit giao dịch cũ;
  2. khoá trong tiến trình (`RLock` theo công nhân);
  3. `expire_all()` (session dùng `expire_on_commit=False` nên phải đọc lại);
  4. `SELECT id FROM workers WHERE id = ? FOR UPDATE` (MariaDB / PostgreSQL; SQLite bỏ qua);
  5. lỗi → rollback.

  Mọi lần đọc trong giao dịch diễn ra **sau** khi đã giữ khoá, nên MariaDB (REPEATABLE READ) thấy dữ liệu mới nhất.
  Phân ca và xoá phân ca (DA7 bước 2) giữ khoá của **mọi người** trong lệnh cùng lúc, lấy theo thứ tự id để hai lệnh không chờ lẫn nhau. Chấm bù nhiều người (bước 3) cũng vậy.
- **Khoá chung của quản lý ca** (`quan_ly_ca._lan_luot`, DA7 bước 3): các lệnh ghi ca, ca của tổ, phân ca, ngày lễ, ngày ngừng việc chạy lần lượt trong tiến trình, luôn lấy khoá này **trước** khoá theo công nhân.
- **Thử lại:** `xu_ly_luot` gặp `IntegrityError` / `OperationalError` → rollback, chạy lại cả lượt một lần.
- **Đã kiểm chứng (T22)**, mỗi lần 5 vòng × 2 trường hợp (ngày chưa có dòng công; vào lại sau trưa khi đã có dòng công), với độ trễ giả 0,2 s để nới rộng cửa sổ tranh chấp:
  - **SQLite** (tệp) và **MariaDB** `test_safegate`: luôn 1 `ghi_vao` + 1 `bo_qua_trung`, đủ 2 lượt, 1 phiên mở.
  - T22b (bỏ khoá trong tiến trình, như hai tiến trình khác nhau, chỉ còn `FOR UPDATE`): cũng đạt trên cả hai.
  - **Thử ngược trên MariaDB:**
    - bỏ **cả khoá lẫn thử lại** → T22 **trượt** (`IntegrityError`), vậy test bắt được lỗi;
    - chỉ bỏ khoá, giữ thử lại → MariaDB phát hiện deadlock, lần thử lại vẫn cho kết quả đúng.

---

## 16. Bảng tham số

| Tham số | Giá trị | Nơi đặt | Dùng ở |
|---|---|---|---|
| `attendance.missing_checkout_hours` | 4 | settings.yaml | hạn thiếu giờ ra (9); hạn nhận giờ ra và tính có mặt của ca hôm qua (3.1, 14.1); giờ muộn nhất của lời nhắc quét cổng (14.2) |
| `attendance.quet_thieu_gio_ra_phut` | 5 | settings.yaml | chu kỳ tác vụ nền (9) |
| `attendance.timezone` | Asia/Ho_Chi_Minh | settings.yaml | ngày công (4) |
| `attendance.ngay_nghi_tuan` | [chu_nhat] | settings.yaml | trạng thái `nghi_tuan` khi ca chưa đặt ngày nghỉ riêng (10, 11) |
| `attendance.dung_sai_phep_phut` | 15 | settings.yaml | phép về sớm / đi muộn, lời nhắc lúc ra (6, 7) |
| `attendance.nguong_can_giai_trinh_phut` | 15 | settings.yaml | Việc cần xử lý, lời nhắc lúc ra (7, 14) |
| `attendance.phep_toi_da_truoc_ngay` | 30 | settings.yaml | tạo phép trước (12.2) |
| `attendance.vang_xet_toi_da_ngay` | 31 (0 = tắt) | settings.yaml | cửa sổ xét "Vắng chưa có phép" (12.3, 14.2), các lời nhắc và "Có phép nghỉ nhưng vẫn đi làm" (14.2) |
| `attendance.khong_vao_cuoi_ca_phut` (DA7) | 30 (0 = tắt; số nguyên 0–240) | settings.yaml | không tự ghi VÀO ở cuối ca, lời nhắc quét cổng (3.2, 14.2) |
| `attendance.nguong_ngay_cong` (DA7) | 0,5 (0 = như trước DA7; từ 0 đến 1) | settings.yaml | ngày công, trạng thái `cong_tac` (10) |
| `lam_dem.tu` / `lam_dem.den` (DA7 bước 2) | "22:00" / "06:00", phải viết trong dấu nháy | settings.yaml | phút làm đêm (8) |
| `attendance.default_shift.*` (gồm `phut_chong_trung` 10) | 07:00–17:00, nghỉ 11:30 / 60, ân hạn 5, vào sớm 60, chống trùng 10 | settings.yaml | chỉ khi `seed_demo.py` tạo ca |
| `shifts.*` | như trên | CSDL, trang Ca làm | mọi phép tính; được **chép vào dòng công** lúc tạo |
| `shifts.phut_chong_trung` | 10 (sửa 1–120) | CSDL, trang Ca làm | chống trùng (3.5) |
| `teams.ca_mac_dinh_id`, bảng `phan_ca` (DA7 bước 2) | trống | CSDL, trang Tổ đội, trang Phân ca | ca của từng người, từng ngày (5.1) |
| bảng `ngay_le`, `ngay_ngung_viec` (DA7 bước 2) | trống; `scripts/khoi_tao_ngay_le.py` thêm ngày lễ cố định | CSDL, trang Lễ, ngừng việc | trạng thái `nghi_le`, `ngung_viec` (10, 11) |
| `NGHI_GIUA_HAI_CA_GIO` (DA7 bước 3) | 12 giờ | hằng số trong `quan_ly_ca.py` | cảnh báo khi phân ca (5.5) |
| Giới hạn một lệnh (DA7 bước 3) | phân ca, lưới phân ca 62 ngày; ngày lễ 15 ngày; phép 31 ngày; chấm bù 100 người | hằng số trong code | 5.4, 5.6, 12.2, 12.4 |
| `face.match_threshold` / `match_margin` / `min_samples` | 0,40 / 0,05 / 3 | settings.yaml | nhận diện (+ đã đồng ý) |
| `gate.*`, `checkpoint.*` | như cũ | settings.yaml | không đổi |
| `dieu_kien.che_do` | `canh_bao` (`chan` = chặn ghi VÀO khi đỏ) | settings.yaml | điều kiện vào làm (2.1) |
| `dieu_kien.bao_truoc_ngay` | 30 | settings.yaml | ngưỡng "sắp hết hạn" (vàng), Tổng quan, Việc cần xử lý (2.1, 14) |
| `dieu_kien.bat_buoc_kham_suc_khoe` / `bat_buoc_hop_dong` | true / false | settings.yaml | có xét khám, hợp đồng không (2.1, 14.2) |
| `cap_phat_bao_ho.bat` | true | settings.yaml | tab Đồ bảo hộ, API cấp phát, loại việc `bao_ho_den_han_thay` (14.2); tắt: API 404, không có mục |
| `DATABASE_URL` | MariaDB | `.env` | khoá `FOR UPDATE` |

`duplicate_minutes` đã **bỏ** (thay bằng `shifts.phut_chong_trung`). Tệp cấu hình cũ thiếu hai khoá DA7 thì `src/config.py` dùng 0, tức cách tính trước DA7.

---

## 17. Độ phủ test

Tổng cộng **350 test**, đạt trên **SQLite** và **MariaDB** (`test_safegate`), chạy ngày 02/11/2026. Nhánh `do-an`
khi đóng DA3 (24/12/2026): **527 test** đạt trên SQLite (12 bỏ qua: test chỉ chạy trên MariaDB) và trên MariaDB (1 bỏ qua).
Hai test cũ đôi khi không đạt (K15 trên MariaDB, Q3 chạy ngay sau nửa đêm) đã sửa ngày 27/12/2026 (`docs/VIEC_TREO.md`
mục 7, 8): K15 do chỉ mục vector bỏ sót (sửa mã, `face.ef_search`), Q3 và Q5 do test tạo lượt theo giờ thật (cố định giờ
trong test). Sau đó: **528 test** (thêm test kiểm tra `face.ef_search`).

DA7 bước 1 (02/01/2027, nhánh `do-an`): **1144 test** (1096 có từ trước, 48 mới) đạt trên SQLite (21 bỏ qua). Trên MariaDB
`test_safegate`: cả bộ 1141 test đạt (1 bỏ qua) trước khi sửa N9, N10 và lời nhắc của người đi công tác; sửa xong chạy lại sáu
tệp liên quan, 185 test đạt. Giao diện: 98 bài Playwright đạt.

DA7 bước 2 (02/01/2027, nhánh `do-an`): **1234 test** (1144 có từ trước, 90 mới) đạt trên SQLite (23 bỏ qua: test chỉ chạy trên
MariaDB) và trên MariaDB `test_safegate` (1 bỏ qua). Giao diện: 98 bài Playwright đạt.

DA7 bước 3 (02/01/2027, nhánh `do-an`): **1292 test** (1234 có từ trước, 58 mới) đạt trên SQLite (23 bỏ qua: test chỉ chạy trên
MariaDB) và trên MariaDB `test_safegate` (1 bỏ qua). Giao diện: 110 bài Playwright đạt (98 cũ, 12 mới).

| Nhóm | Test |
|---|---|
| Vào / ra, phiên, chống trùng | T1–T13, T3b, `VaoRaTest` |
| Ngoài cửa sổ, thiếu giờ ra, không ghi | T6, T14, T15, T16 |
| Chấm tay, nhật ký, từ chối | T17, T18, T19, `ChamThuCongTest` |
| Nghỉ việc, đồng ý | T20, T21 |
| Ghi đồng thời (SQLite + MariaDB) | T22, T22b |
| Thời điểm lượt | T23 (worker + GateService) |
| Tổng quan, tháng, Excel | T24, T25, `BaoCaoTest`, `test_bang_cong_thang_va_excel` |
| Phép | P1–P9, huỷ phép, xác nhận không phép, tách có / không phép trong báo cáo tháng |
| Vắng chưa có phép | V1–V12 (`tests/test_vang_chua_phep.py`), xem bảng dưới |
| Ca: chép giờ ca, sửa ca | `test_sua_ca_khong_doi_so_lieu_ngay_cu`, `test_sua_ca_lam_kiem_tra_va_tinh_lai_hom_nay` |
| API mới, CSDL cũ thiếu cột | `ApiV2Test` |
| Phiên bản CSDL (Alembic) | M1–M5 (`tests/test_migrations.py`) |
| Hồ sơ an toàn, điều kiện vào làm (DA3) | H1–H22 (`tests/test_ho_so_an_toan.py`); ví dụ H1–H14: [NGHIEP_VU_HO_SO_AN_TOAN.md](NGHIEP_VU_HO_SO_AN_TOAN.md) mục 6 |
| Cấp phát đồ bảo hộ (DA3 mục 5) | B1–B7 (`tests/test_cap_phat_bao_ho.py`) |
| Cuối ca, nửa ca, công tác, phép trùng, cổng không lưu ảnh lặp (DA7 bước 1) | 48 test trong `tests/test_da7_buoc1.py`; giao diện: `frontend/tests/cham_cong.spec.js` |
| Nhiều ca, ca đêm, phút làm đêm, ngày lễ, ngừng việc, đổi tổ, đi làm lại, quản lý ca, migration `0007` (DA7 bước 2) | 90 test trong `tests/test_da7_buoc2.py`. Số trong tên test là số tình huống ở `prompt_dai_tu/PROMPT_DA7_CA_TANG_CA.md` |
| API và trang web của ca, phân ca, lễ, ngừng việc; phép nhiều ngày; chấm bù nhiều người; giờ hôm sau; Excel; ảnh trùng lượt (DA7 bước 3) | 58 test trong `tests/test_da7_buoc3.py`. Số trong tên test là số tình huống bước 3 ở `prompt_dai_tu/PROMPT_DA7_CA_TANG_CA.md`. Giao diện: 12 bài trong `frontend/tests/ca_lam.spec.js` |
| Script khôi phục CSDL in tiếng Việt | `tests/test_sao_luu_csdl.py` |
| Giao diện hiện tại (Playwright, bản build giao diện v2) | đạt trên máy chủ thử của nhánh này |

**V1–V12** (thời điểm giả lập, hôm nay 14/10/2026, ca mẫu 07:00–17:00, nghỉ tuần Chủ nhật):

| Mã | Tình huống | Kết quả |
|---|---|---|
| V1 | Có công 12/10, không có gì 13/10 | 13/10 có mục `vang_khong_phep`, 12/10 không; số ở Tổng quan tính cả loại mới |
| V2 | 11/10 là Chủ nhật, không đi làm | Không có mục |
| V3 | 13/10 có phép nghỉ cả ngày | Không có mục, `nghi_phep` |
| V4 | Ngày trước `ngay_vao_lam`, sau `ngay_nghi_viec` | Không có mục |
| V5 | Hôm nay chưa có phiên | Không có mục, `chua_vao` |
| V6 | Xác nhận không phép 13/10 | Rời danh sách; vẫn `vang`, ngày công 0; bảng tháng đếm 1 ngày vắng; đúng 1 dòng `xac_nhan_vang`; không tạo dòng `attendance` |
| V7 | Xác nhận lần hai, ngày không phải vắng, ngày ngoài cửa sổ | Từ chối bằng câu tiếng Việt, API trả 400, không ghi nhật ký |
| V8 | Thêm phiên thủ công 07:00–17:00 cho 13/10 | Rời danh sách, `du_cong` |
| V9 | Thêm rồi huỷ phép nghỉ cả ngày | Chưa xác nhận: mục hiện lại. Đã xác nhận: không hiện lại |
| V10 | Ngày vắng cũ hơn cửa sổ | Không có mục; vẫn là `vang` trong bảng công; tham số quyết định đúng biên |
| V11 | API kiểu cũ {attendance_id} | Hoạt động như trước |
| V12 | 20 công nhân × 31 ngày | Số truy vấn bằng với 2 công nhân × 7 ngày, tối đa 15 |

**Test cũ không xét loại việc mới:** `app_helpers.SETTINGS` đặt `vang_xet_toi_da_ngay = 0`, vì công nhân trong test vào làm từ 01/01/2026 nên ngày nào cũng là ngày vắng. Khi đặt 31, đúng 9 test cũ so danh sách chính xác sẽ khác kết quả, và phần khác chỉ là các mục `vang_khong_phep` thêm vào (đã chạy kiểm tra ngày 02/11/2026). Thân các test cũ không sửa. Kịch bản 1–35 của `scripts/kich_ban_cham_cong.py` cũng đặt 0; kịch bản 36 dùng giá trị của `settings.yaml`. Các kịch bản mới của DA7 bước 2: 40, 42, 43 dùng giá trị của `settings.yaml`, còn lại đặt 0.

**Test cũ và điều kiện vào làm (DA3):** `tests/fakes.py` đặt `dieu_kien.bat_buoc_kham_suc_khoe = false` và
`app_helpers` đặt thư mục tệp scan tạm, nên test cũ (không có hồ sơ) vẫn thấy mọi người xanh như trước. Thân và kỳ vọng
các test cũ không sửa. Test DA3 tự bật lại khám sức khoẻ khi cần.

**Test cũ đã sửa có chủ đích** (hành vi thay đổi theo quy tắc mới):

| Test | Thay đổi | Quy tắc |
|---|---|---|
| `test_ra_trong_2_phut_sau_khi_vao_bi_bo_qua` → `test_ra_trong_10_phut_…` | 2 phút → 10 phút | Q5 |
| `test_vao_lai_sau_khi_ra_giu_gio_vao_dau_cap_nhat_gio_ra` → `test_vao_lai_mo_phien_moi_giu_gio_ra_cu` | giữ giờ ra 11:30; làm 540 → 510; ra ngoài 30; câu "Chào mừng trở lại" | Q1, Q8 |
| `test_ngoai_ca` → `test_ngoai_cua_so_vao_khong_ghi` | 05:30 và 18:00 không ghi (trước: ghi + `ngoai_ca`) | Q3 |
| `GioNghiTest.worked` | dùng hàm thuần `thoi_gian_lam` (bỏ `tinh_cong(attendance)`) | Q8 |
| `test_bang_cong_ngay_va_tong_quan`, `test_thieu_gio_ra_sau_4_gio` | gọi tác vụ đánh dấu thiếu giờ ra trước khi đọc | Q9 |
| `test_sua_ca_lam_kiem_tra_va_tinh_lai_hom_nay` | tạo dòng công kèm phiên | Q1 |
| `test_tong_quan_dem_luot_theo_gio_hom_nay` | chỉ so trường cũ, thêm kiểm tra xanh / đỏ / vàng; ca cả ngày | Q14, Q3 |
| `test_luot_vao_ghi_cong_va_phat_su_kien`, `test_tong_quan_co_ty_le_dat_…`, `test_cong_nhan_co_ten_…` | dùng ca cả ngày (test chạy theo **giờ thật**, cửa sổ vào làm kết quả phụ thuộc giờ chạy) | Q3 |
| `app_helpers.add_worker` | ngày vào làm cố định 01/01/2026 | Q10, Q11 |
| `test_q2_moi_vai_tro_goi_api_dai_dien_dung_ma_tran` (bảng API đại diện), `test_q14_viec_can_xu_ly_theo_vai_tro` | `/api/tong-quan`, `/api/viec-can-xu-ly` thêm `chung_chi.xem`; Giám sát an toàn ở Q14: 403 → danh sách rỗng | quyết định duyệt DA3 (DE_TAI_DO_AN.md mục 13) |
| `test_bang_cong_thang_va_excel` | `so_ngay_cong` 2 → 1: một trong hai ngày chỉ làm 240 / 540 phút | DA7 bước 1, mục 10 |
| `test_4_di_cong_tac_toi_cuoi_ca_thi_khong_nhac` (`test_da7_buoc1.py`), `test_so_truy_van_khong_tang_theo_so_cong_nhan` (`test_co_mat_chua_cham_cong.py`) | số truy vấn 7 → 11 và 3 → 9, vì phải đọc thêm lịch ca. Vẫn cố định theo số người, số ngày | DA7 bước 2, mục 5.1 |
| `test_M4_show_create_table_giong_create_all` (`test_migrations.py`) | khoá duy nhất của `attendance` bỏ `shift_id` | DA7 bước 2, mục 15 |

---

## 18. Điểm hổng: trạng thái sau v2

### 18.1. Các điểm của bản cũ

| # | Vấn đề (bản cũ) | Trạng thái | Bằng chứng |
|---|---|---|---|
| 1 | Khoảng ra ngoài giữa ca không bị trừ | **Đã sửa** (Q1, Q8) | T10, T11, [KB 14], [KB 29] |
| 2 | Vào lại xoá giờ ra | **Đã sửa** (Q1, Q5) | T9, T13, [KB 26] |
| 3 | Chấm tay thiếu kiểm soát | **Đã sửa phần lớn** (Q11): chặn giờ tương lai, nhật ký cũ / mới, huỷ phiên, lượt tự động không ghi đè. Còn: chưa có duyệt nhiều cấp (TTTN một vai trò) | T18, T19, [KB 24] |
| 4 | Không chống giả mạo khuôn mặt | **Chưa** (ngoài phạm vi, đồ án) | — |
| 5 | Báo nhầm không có tác dụng | **Chưa** (Q17, đợt 2) | — |
| 6 | Quét lại sau 2 phút bị coi là RA | **Đã sửa một phần**: chống trùng 10 phút, sửa được; sau 10 phút vẫn là RA (theo quy tắc) | T12, [KB 30] |
| 7 | Qua nửa đêm, ca qua đêm | **Đã sửa** (DA7 bước 2): công của ca đêm thuộc ngày bắt đầu ca. Người theo ca ngày mà quét quanh nửa đêm thì vẫn bị từ chối | T15, [KB 22], [KB 37]–[KB 41] |
| 8 | Ngoài ca vẫn ghi, muộn vô lý | **Đã sửa** (Q3) | T6, [KB 13] |
| 9 | Thiếu giờ ra vẫn tính ngày công | **Đã sửa** (Q9) | T14, [KB 12] |
| 10 | "Lượt không đạt" đếm sai | **Đã sửa** (Q14) | T24, [KB 28] |
| 11 | Không có tăng ca, lễ, vắng ở backend | **Một phần**: vắng, nghỉ tuần, nghỉ phép (Q10, Q21), ngày lễ, ngừng việc (DA7 bước 2) đã ở backend. Tăng ca chưa (DA7 bước 4) | T25, P6, [KB 8], [KB 42], [KB 43] |
| 12 | Nghỉ việc khi đang có mặt | **Đã sửa** (Q12) | T20, [KB 20] |
| 13 | Sửa ca đổi số liệu | **Đã sửa** phần chép giờ ca (một phần Q19) | [KB 27] |
| 14 | Ghi đồng thời | **Đã sửa** (Q15) | T22, T22b (MariaDB) |
| 15 | NHIEU_NGUOI / KHONG_CO_NGUOI chặn lượt RA | **Một phần**: KHONG_CO_NGUOI ghi ra được; NHIEU_NGUOI vẫn chặn (theo Q4) | T16 |
| 16 | Làm tròn, mốc | **Đã chốt** (Q6, Q7): làm tròn lên, so sánh tới giây | T3 |
| 17 | Minh chứng lệch | **Một phần**: ảnh ghi sau commit; mỗi phiên có `vao_check_id` / `ra_check_id` | T23 |
| 18 | Excel | **Một phần**: chữ tiếng Việt, cột mới (Q21); ký hiệu L, N, P, CT và dòng chú thích (DA7 bước 3). Màu ô (Q20) chưa | [KB 28] |
| 19 | Thời điểm lượt | **Đã sửa** (Q16) | T23 |
| 20 | Cột thừa `is_overnight` / `is_overtime` | **Một phần**: `is_overnight` do hệ thống tự đặt khi lưu ca, chỉ để đọc (DA7 bước 2). `is_overtime` vẫn chưa dùng | `test_17_tao_ca` |

### 18.2. Điểm còn lại hoặc mới phát hiện (**chưa sửa**, trừ dòng ghi "Đã sửa")

| # | Vấn đề | Mức | Bằng chứng | Hướng sửa |
|---|---|---|---|---|
| N1 | **Lượt VÀO muộn trong ngày sau khi người đó đã rời đi** mở phiên mới, rồi thành thiếu giờ ra, **ngày công 0** cho tới khi cán bộ xử lý. Ví dụ: đến 05:30 bị từ chối, 17:00 ra về lại được ghi là VÀO; hoặc đã chấm tay giờ ra 16:30, 16:40 đi ngang camera | Trung bình | [KB 5], [KB 25] | **Đã sửa 02/01/2027 (DA7 bước 1):** 30 phút cuối ca không tự ghi giờ vào (mục 3.2), lượt đó thành lời nhắc ở Việc cần xử lý (mục 14.2) |
| N2 | **Ngày công = 1 cho mọi ngày về sớm**, kể cả chỉ làm 11 phút (đúng Q10) | Trung bình | [KB 30] | **Đã sửa 02/01/2027 (DA7 bước 1):** ngày công chỉ tính khi làm từ nửa ca (mục 10) |
| N3 | Trong ngày, lúc đang ra ăn trưa (đã quét ra), trạng thái hiện "Về sớm" | Thấp | [KB 28] (04/11) | Hôm nay trước giờ kết thúc ca, các phiên đều đóng → "đang ra ngoài" |
| N4 | Thiếu giờ ra được lưu trễ tối đa 5 phút (chu kỳ tác vụ nền) | Thấp | mục 9 | Chấp nhận, hoặc giảm chu kỳ |
| N5 | Lời nhắc "Về sớm chưa có phép" hiện cả khi chỉ ra ngoài một lát (ví dụ 07:30) | Thấp | [KB 14] | Chấp nhận (chỉ là lời nhắc), hoặc chỉ nhắc sau 15:00 |
| N6 | API cũ `/api/cham-cong-thu-cong` chỉ sửa phiên đầu / cuối | Thấp | mục 12.1 | Giao diện Phần B dùng API theo phiên |
| N7 | Màn hình cổng (frontend) chưa hiện `thong_bao_phu` | Thấp | — | Phần B |
| N8 | Chưa có: Q17, Q19 ("từ ngày mai"), Q20, tăng ca, chống giả mạo. Ngày lễ (Q18) và ca đêm đã có từ DA7 bước 2 | — | — | Đợt 2 / đồ án |
| N9 | (DA7) Phép đi muộn và phép công tác **nối nhau** không cộng dồn: phép đi muộn đến 09:00, công tác 09:00–11:00, đến lúc 11:00 thì ngày vẫn là "Đi muộn" không phép. Mỗi loại phép xét riêng | Thấp | mục 6 | **Đã sửa 02/01/2027 (DA7 bước 1):** trừ cả phép đi muộn, về sớm khỏi phần vắng rồi mới so với 15 phút (mục 6, 7) |
| N10 | (DA7) Tab "Bảng công 30 ngày" ở trang chi tiết công nhân chỉ liệt kê ngày có dòng công, nên **không có ngày công tác**. Bảng công ngày, bảng công tháng, Excel có đủ | Thấp | — | **Đã sửa 02/01/2027 (DA7 bước 1):** tab liệt kê thêm ngày công tác (`bao_cao.bang_cong_gan_day`); ngày vắng, ngày chỉ có phép nghỉ vẫn không liệt kê |
| N11 | (DA7 bước 2) Đổi ngày nghỉ tuần của ca, hoặc đổi ca mặc định của tổ, làm đổi trạng thái các ngày cũ **không có dòng công**, ví dụ vắng thành nghỉ tuần. Ngày đã có dòng công thì không đổi | Trung bình | mục 5.2 | Chốt công tháng ở bước 5 |
| N12 | (DA7 bước 2) Trên web, phiên của ca đêm hiện `22:10 – 06:05`, không ghi "(hôm sau)". Nhật ký và câu lỗi thì có ghi | Thấp | — | **Đã sửa 02/01/2027 (DA7 bước 3):** mọi chỗ hiện giờ phiên và giờ của phép đều ghi "(hôm sau)" (mục 14.3) |
| N13 | (DA7 bước 2) Ngưng dùng ca mặc định của hệ thống thì ca đang dùng có id nhỏ nhất kế tiếp tự thay, có thể là ca đêm | Thấp | mục 5.4 | **Đã sửa 02/01/2027 (DA7 bước 3):** API bắt buộc xác nhận đúng ca thay vào, trang web hỏi lại và nêu tên, giờ của ca đó (mục 5.4) |
| N14 | (DA7 bước 3) Nút "Chấm thủ công" ở Lịch sử kiểm tra mở ngày công theo **ngày lịch** của lượt. Lượt sáng sớm của người làm ca đêm thuộc ngày công hôm trước, nên hộp mở sai ngày | Thấp | mục 3.1 | Máy chủ trả thêm ngày công của lượt. Tạm thời mở từ Bảng công ngày hoặc Việc cần xử lý (`docs/VIEC_TREO.md` việc 29) |

---

## 19. Khác biệt với `DE_TAI.md`

`DE_TAI.md` **mục 7** (gồm Ca làm) và **mục 16** đã cập nhật theo v2. Còn khác:
- **Mục 10 (CSDL):** chưa liệt kê bảng `attendance_segments`, `phep`, `nhat_ky_cham_cong` và các cột mới của `workers`, `shifts`, `attendance`, `ppe_checks`.
- **Mục 15 (tham số):** còn ghi `duplicate_minutes: 2` (đã thay bằng `shifts.phut_chong_trung` = 10) và chưa có các tham số mới.
- **Mục 5 bước 6:** chưa có các câu thông báo mới (vào lại, trùng sau khi ra, ngoài giờ vào, về sớm có phép, dòng phụ).
- **Mục 6.3 / 8:** chưa nói thời điểm lượt là lúc bắt đầu lượt.

---

## Phụ lục: kết quả chạy `scripts/kich_ban_cham_cong.py` (nhánh `main`, 31/10/2026)

- Chạy bằng `.venv\Scripts\python.exe scripts\kich_ban_cham_cong.py`.
- Ngày chính là Thứ Hai 02/11/2026. Mỗi kịch bản dùng một CSDL SQLite mới trong bộ nhớ; [KB 23] dùng tệp SQLite tạm.
- [KB 1]–[KB 35] là bản chạy ngày 31/10, đặt `vang_xet_toi_da_ngay = 0` để danh sách chỉ hiện việc của ngày đang minh hoạ; chạy lại ngày 03/11/2026 vẫn giống hệt. [KB 36] thêm ngày 03/11/2026, dùng giá trị của `settings.yaml`.
- Mỗi lần chạy lại, kết quả giống hệt, **trừ [KB 23]**: thread nào thắng là ngẫu nhiên. Luôn 1 `ghi_vao` + 1 `bo_qua_trung`, nhưng số lần mỗi bên thắng thay đổi.
- **DA7 bước 1 (02/01/2027):** [KB 5], [KB 20], [KB 25], [KB 28], [KB 30] và dòng tên trạng thái ở dưới đã thay bằng kết quả chạy lại sau khi sửa. Các kịch bản khác chạy lại không đổi nên giữ bản cũ. Bản chạy lại đầy đủ (có thêm dòng nhắc hồ sơ an toàn của DA3): [kich_ban_cham_cong_ket_qua_da7_b1.txt](bao_cao/ket_qua_goc/kich_ban_cham_cong_ket_qua_da7_b1.txt).
- **DA7 bước 2 (02/01/2027):** thêm [KB 37]–[KB 44] (ca đêm, ngày lễ, ngừng việc, đổi tổ); thay dòng tên trạng thái ở dưới và câu ghi chú của [KB 21]. [KB 1]–[KB 36] chạy lại giống hệt bước 1, trừ [KB 23] (ngẫu nhiên) và câu ghi chú đó. Các kịch bản mới chép ở đây cũng bỏ dòng nhắc hồ sơ an toàn. Bản chạy đầy đủ: [kich_ban_cham_cong_ket_qua_da7_b2.txt](bao_cao/ket_qua_goc/kich_ban_cham_cong_ket_qua_da7_b2.txt).
- **DA7 bước 3 (02/01/2027):** phần in Excel của [KB 28] ở dưới đã thay: thêm 4 cột tổng, 3 cột chi tiết và dòng chú thích (mục 14.3), mọi số ở các cột cũ không đổi. 43 kịch bản còn lại chạy lại giống hệt bước 2, trừ [KB 23] (ngẫu nhiên).

```
Ca: Ca hành chính 07:00–17:00, nghỉ 11:30 (60 phút), ân hạn 5 phút, cho vào sớm 60 phút, chống quét trùng 10 phút | missing_checkout_hours 4 | nghỉ tuần ['chu_nhat'] | Asia/Ho_Chi_Minh
Ngày chính: 02/11/2026 (Thứ Hai). Cột: [thời điểm] người đứng trước camera | kết quả bảo hộ | kết quả nhận diện | hướng | hành động | màu + câu trên màn hình cổng; ↳ = dòng công sau lượt.
Trạng thái ngày: dang_lam = Đang làm, thieu_gio_ra = Thiếu giờ ra, du_cong = Đủ công, di_muon = Đi muộn, ve_som = Về sớm, di_muon_ve_som = Đi muộn, về sớm, di_muon_co_phep = Đi muộn có phép, ve_som_co_phep = Về sớm có phép, chua_vao = Chưa vào, vang = Vắng, nghi_tuan = Nghỉ tuần, chua_den = Chưa đến, ngoai_thoi_gian_lam_viec = Ngoài thời gian làm việc, nghi_phep = Nghỉ phép, cong_tac = Công tác, nghi_le = Nghỉ lễ, ngung_viec = Ngừng việc, khac_to = Ở tổ khác

=== #1. Vào 06:55 đạt, ra 17:00 (T1) ===
  [02/11 06:55:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 06:55"
                ↳ bảng công CN001 02/11: phiên [06:55–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [06:55–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 06:55 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 06:55–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #2. Vào 07:04 (trong ân hạn), ra 17:00 (T2) — thêm: người thứ hai vào 07:05:59 (T3) ===
  [02/11 07:04:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:04"
                ↳ bảng công CN001 02/11: phiên [07:04–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:05:59]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 07:05"
                ↳ bảng công CN002 02/11: phiên [07:05–– mo] · muộn 6 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:04–17:00 dong] · muộn 0 · về sớm 0 · làm 536 · ra ngoài 0
  [02/11 17:00:30]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Trần Thị Bình. Đã ghi giờ ra 17:00"
                ↳ bảng công CN002 02/11: phiên [07:05–17:00 dong] · muộn 6 · về sớm 0 · làm 534 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 0.99
      vào 07:04 | ra 17:00 | muộn 0 | về sớm 0 | làm 536 phút (8:56) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:04–17:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐI MUỘN (di_muon), ngày công 1, công quy đổi 0.99
      vào 07:05 | ra 17:00 | muộn 6 | về sớm 0 | làm 534 phút (8:54) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:05–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #3. Vào 07:06, ra 17:00 (T4) ===
  [02/11 07:06:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:06"
                ↳ bảng công CN001 02/11: phiên [07:06–– mo] · muộn 6 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:06–17:00 dong] · muộn 6 · về sớm 0 · làm 534 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐI MUỘN (di_muon), ngày công 1, công quy đổi 0.99
      vào 07:06 | ra 17:00 | muộn 6 | về sớm 0 | làm 534 phút (8:54) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:06–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #4. 07:02 không đạt (thiếu mũ), 07:10 đạt, ra 17:00 (T5) ===
  [02/11 07:02:00]          CN001 | bảo hộ KHONG_DAT (thieu_mu)       | mặt → CN001          | hướng vao | khong_ghi    | ĐỎ: "Nguyễn Văn An: thiếu mũ bảo hộ. Chưa ghi công"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [02/11 07:10:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:10"
                ↳ bảng công CN001 02/11: phiên [07:10–– mo] · muộn 10 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:10–17:00 dong] · muộn 10 · về sớm 0 · làm 530 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐI MUỘN (di_muon), ngày công 1, công quy đổi 0.98
      vào 07:10 | ra 17:00 | muộn 10 | về sớm 0 | làm 530 phút (8:50) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:10–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #5. Vào 05:30 (sớm hơn cửa sổ cho vào sớm), ra 17:00 (T6) ===
  [02/11 05:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Chưa đến giờ vào ca (từ 06:00)"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Nguyễn Văn An: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [02/11 21:00:01] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: CHƯA VÀO (chua_vao), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  (không có gì bất thường)

=== #6. Vào 06:10 (trong cửa sổ cho vào sớm), ra 17:00 ===
  [02/11 06:10:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 06:10"
                ↳ bảng công CN001 02/11: phiên [06:10–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [06:10–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 06:10 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 06:10–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #7. Vào 07:00, ra 16:30 (về sớm) (T7) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 16:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 16:30" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN001 02/11: phiên [07:00–16:30 dong] · muộn 0 · về sớm 30 · làm 510 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM (ve_som), ngày công 1, công quy đổi 0.94
      vào 07:00 | ra 16:30 | muộn 0 | về sớm 30 | làm 510 phút (8:30) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–16:30 (dong, vào tu_dong, ra tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): CN001 2026-11-02 Về sớm 30 phút, chưa có phép
  (không có gì bất thường)

=== #8. Vào 07:00, ra 19:30 (ở lại muộn, không có ca tăng ca) (T8) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 19:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 19:30"
                ↳ bảng công CN001 02/11: phiên [07:00–19:30 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 19:30 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–19:30 (dong, vào tu_dong, ra tu_dong)
  ! GHI CHÚ: 2 giờ 30 phút ở lại sau 17:00 vẫn không được ghi nhận ở đâu (chưa có tăng ca); chỉ còn giờ ra 19:30.

=== #9. Vào 07:00, ra 11:30, vào lại 12:30 (đạt), ra 17:00 (T9) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 11:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 11:30"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong] · muộn 0 · về sớm 330 · làm 270 · ra ngoài 0
  [02/11 12:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 12:30"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 12:30–– mo] · muộn 0 · về sớm 0 · làm 270 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 12:30–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–11:30 (dong, vào tu_dong, ra tu_dong); 12:30–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #10. Như #9 nhưng vào lại 12:30 KHÔNG ĐẠT, 12:35 đạt ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 11:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 11:30"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong] · muộn 0 · về sớm 330 · làm 270 · ra ngoài 0
  [02/11 12:30:00]          CN001 | bảo hộ KHONG_DAT (thieu_mu)       | mặt → CN001          | hướng vao | khong_ghi    | ĐỎ: "Nguyễn Văn An: thiếu mũ bảo hộ. Chưa ghi công"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong] · muộn 0 · về sớm 330 · làm 270 · ra ngoài 0
  [02/11 12:35:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 12:35"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 12:35–– mo] · muộn 0 · về sớm 0 · làm 270 · ra ngoài 5
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 12:35–17:00 dong] · muộn 0 · về sớm 0 · làm 535 · ra ngoài 5
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 0.99
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 535 phút (8:55) | ra ngoài 5 phút (1 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–11:30 (dong, vào tu_dong, ra tu_dong); 12:35–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #11. Vào 07:00, quét lại 07:01, quét 07:04 ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:01:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ vào 07:00, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:04:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ vào 07:00, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 09:00: ĐANG LÀM (dang_lam), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–? (mo, vào tu_dong)
  (không có gì bất thường)

=== #12. Vào 07:00, không quét ra; tác vụ nền lúc 20:00, 21:00, 21:00:01, 21:30, sáng hôm sau; hôm sau vào 07:00 ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 20:00:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 20:00: ĐANG LÀM (dang_lam), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–? (mo, vào tu_dong)
  [02/11 21:00:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 21:00: ĐANG LÀM (dang_lam), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–? (mo, vào tu_dong)
  [02/11 21:00:01] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 1 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 21:00: THIẾU GIỜ RA (thieu_gio_ra), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: CÓ
      phiên: 07:00–? (thieu_gio_ra, vào tu_dong)
  [02/11 21:30:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 21:30: THIẾU GIỜ RA (thieu_gio_ra), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: CÓ
      phiên: 07:00–? (thieu_gio_ra, vào tu_dong)
  [03/11 06:00:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 06:00: THIẾU GIỜ RA (thieu_gio_ra), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: CÓ
      phiên: 07:00–? (thieu_gio_ra, vào tu_dong)
  (sáng hôm sau)
  [03/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 03/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 03/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 03/11 (Thứ Ba), xem lúc 03/11 18:00: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG THÁNG 11: số ngày công 1 | ngày thiếu giờ ra 1 | tổng phút 540
  → VIỆC CẦN XỬ LÝ (lúc 03/11 18:00): CN001 2026-11-02 Phiên vào 07:00 chưa có giờ ra
  (không có gì bất thường)

=== #13. Vào 22:00, ra 23:30 (ngoài khung ca) (T15) ===
  [02/11 22:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Đã hết giờ vào ca hôm nay"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [02/11 23:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Đã hết giờ vào ca hôm nay"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  → số dòng attendance: 0
  (không có gì bất thường)

=== #14. Vào 07:00, ra 07:30, vào 08:00, ra 17:00 (T11) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 07:30" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN001 02/11: phiên [07:00–07:30 dong] · muộn 0 · về sớm 570 · làm 30 · ra ngoài 0
  [02/11 08:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 08:00"
                ↳ bảng công CN001 02/11: phiên [07:00–07:30 dong, 08:00–– mo] · muộn 0 · về sớm 0 · làm 30 · ra ngoài 30
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–07:30 dong, 08:00–17:00 dong] · muộn 0 · về sớm 0 · làm 510 · ra ngoài 30
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 0.94
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 510 phút (8:30) | ra ngoài 30 phút (1 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–07:30 (dong, vào tu_dong, ra tu_dong); 08:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #15. Người lạ (không nhận ra) đạt bảo hộ (T16) ===
  [02/11 07:00:00]       người lạ | bảo hộ DAT                        | mặt → KHONG_NHAN_RA  | hướng –   | khong_ghi    | VÀNG: "Chưa nhận diện được, mời nhìn thẳng camera"
  → ppe_checks: worker_id=None, face_status=KHONG_NHAN_RA, result=DAT, action=khong_ghi, direction=None, gần nhất=CN001 (điểm 0.0299)
  → số dòng attendance: 0
  (không có gì bất thường)

=== #16. Nhận ra đúng người nhưng NHIEU_NGUOI, rồi KHONG_XAC_DINH (T16) ===
  [02/11 07:00:00]          CN001 | bảo hộ NHIEU_NGUOI                | mặt → CN001          | hướng –   | khong_ghi    | VÀNG: "Mời từng người một"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [02/11 07:01:00]          CN001 | bảo hộ KHONG_XAC_DINH             | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Nguyễn Văn An: mời đứng yên để kiểm tra lại"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  (thêm: vào thật lúc 07:02, rồi lượt ra NHIEU_NGUOI 17:00, lượt ra KHONG_XAC_DINH 17:01)
  [02/11 07:02:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:02"
                ↳ bảng công CN001 02/11: phiên [07:02–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ NHIEU_NGUOI                | mặt → CN001          | hướng –   | khong_ghi    | VÀNG: "Mời từng người một"
                ↳ bảng công CN001 02/11: phiên [07:02–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:01:00]          CN001 | bảo hộ KHONG_XAC_DINH             | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:01"
                ↳ bảng công CN001 02/11: phiên [07:02–17:01 dong] · muộn 0 · về sớm 0 · làm 538 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:02 | ra 17:01 | muộn 0 | về sớm 0 | làm 538 phút (8:58) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:02–17:01 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #17. Lượt ra với kết quả KHONG_CO_NGUOI (T16) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ KHONG_CO_NGUOI             | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #18. Chấm tay giờ vào 07:00 khi chưa có bản ghi, sau đó quét tự động ra 17:00 (T17) ===
  [02/11 08:00] CHẤM TAY CN001 ngày 02/11: giờ vào 07:00:00, giờ ra (giữ), lý do "Camera cổng hỏng buổi sáng, tổ trưởng xác nhận" → chấp nhận
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay
      phiên: 07:00–17:00 (dong, vào thu_cong, ra tu_dong)
  → attendance: ppe_check_id=None, updated_by=1, updated_at=08:00
  → NHẬT KÝ: 02/11 08:00 them_phien: – → 07:00:00–(trống) | lý do "Camera cổng hỏng buổi sáng, tổ trưởng xác nhận" | người sửa 1
  (không có gì bất thường)

=== #19. Đã quét vào 07:00, chấm tay sửa giờ vào 06:50; rồi sửa giờ ra trước giờ vào / bằng giờ vào (T18, T19) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 09:00] CHẤM TAY CN001 ngày 02/11: giờ vào 06:50:00, giờ ra (giữ), lý do "Đến từ 06:50, camera nhận chậm" → chấp nhận
                ↳ bảng công CN001 02/11: phiên [06:50–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 09:05] CHẤM TAY CN001 ngày 02/11: giờ vào (giữ), giờ ra 06:40:00, lý do "Thử nhập giờ ra trước giờ vào" → TỪ CHỐI: Giờ ra phải sau giờ vào
  [02/11 09:10] CHẤM TAY CN001 ngày 02/11: giờ vào (giữ), giờ ra 06:50:00, lý do "Thử nhập giờ ra bằng giờ vào" → TỪ CHỐI: Giờ ra phải sau giờ vào
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 09:15: ĐANG LÀM (dang_lam), ngày công 0, công quy đổi 0.0
      vào 06:50 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay
      phiên: 06:50–? (mo, vào thu_cong)
  → NHẬT KÝ: 02/11 09:00 sua_vao: 07:00:00 → 06:50:00 | lý do "Đến từ 06:50, camera nhận chậm" | người sửa 1
  (không có gì bất thường)

=== #20. Cho nghỉ việc lúc 10:00 khi đang có mặt, rồi quét ra 17:00 (T20) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 10:00] CHO NGHỈ VIỆC CN001 → status=nghi_viec, ngày nghỉ việc 02/11, đã xoá 3 mẫu khuôn mặt
                ↳ bảng công CN001 02/11: phiên [07:00–10:00 dong] · muộn 0 · về sớm 420 · làm 180 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → KHONG_NHAN_RA  | hướng –   | khong_ghi    | VÀNG: "Chưa nhận diện được, mời nhìn thẳng camera"
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM (ve_som), ngày công 0, công quy đổi 0.33
      vào 07:00 | ra 10:00 | muộn 0 | về sớm 420 | làm 180 phút (3:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay
      phiên: 07:00–10:00 (dong, vào tu_dong, ra thu_cong)
  → BẢNG CÔNG CN001 ngày 03/11 (Thứ Ba), xem lúc 03/11 23:59: không có dòng nào (không hiện trong bảng công ngày)
  → NHẬT KÝ: 02/11 10:00 dong_khi_nghi_viec: (trống) → 10:00:00 | lý do "Cho nghỉ việc" | người sửa 1
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): không có
  (không có gì bất thường)

=== #21. Quét vào ngày Chủ nhật và ngày 02/09 (Quốc khánh) ===
  (01/11/2026 là Chủ nhật)
  [01/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 01/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [01/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 01/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 01/11 (Chủ nhật), xem lúc 01/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm ngày nghỉ
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (02/09/2026 là Thứ Tư)
  [02/09 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/09: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/09 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/09: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/09 (Thứ Tư), xem lúc 02/09 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  ! GHI CHÚ: 02/09 (Quốc khánh) tính như ngày thường vì kịch bản này chưa nhập ngày lễ vào danh sách (có nhập: kịch bản 42). Chủ nhật có cờ 'làm ngày nghỉ'.

=== #22. Vào 23:50, ra 00:20 hôm sau (qua nửa đêm) (T15) ===
  [02/11 23:50:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Đã hết giờ vào ca hôm nay"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  [03/11 00:20:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Chưa đến giờ vào ca (từ 06:00)"
                ↳ bảng công CN001 03/11: chưa có bản ghi
  → số dòng attendance: 0
  (không có gì bất thường)

=== #23. Hai lượt của cùng một người cách nhau 0,5 giây, gọi song song từ 2 thread (T22) ===
  Chạy 10 lần (mỗi lần CSDL mới), 2 thread bắt đầu cùng lúc (Barrier), mỗi thread 1 session riêng:
     8 lần: A → ghi_vao, B → bo_qua_trung | 1 dòng attendance, 1 phiên, 2 lượt
     2 lần: A → bo_qua_trung, B → ghi_vao | 1 dòng attendance, 1 phiên, 2 lượt
  (Mọi lượt chạy dưới khoá theo công nhân + SELECT ... FOR UPDATE; test T22 chạy cả trên MariaDB.)

=== #24. Chấm tay giờ ra 17:00 lúc 09:00 cùng ngày (T18) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 09:00] CHẤM TAY CN001 ngày 02/11: giờ vào (giữ), giờ ra 17:00:00, lý do "Nhập trước giờ ra cho cả tổ" → TỪ CHỐI: Không chấm công cho thời điểm chưa tới (17:00 02/11/2026)
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 09:01: ĐANG LÀM (dang_lam), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–? (mo, vào tu_dong)
  (không có gì bất thường)

=== #25. Chấm tay giờ ra 16:30, sau đó công nhân đi ngang camera 16:35 và 16:40 ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 16:35] CHẤM TAY CN001 ngày 02/11: giờ vào (giữ), giờ ra 16:30:00, lý do "Về sớm có phép, quên quét" → chấp nhận
                ↳ bảng công CN001 02/11: phiên [07:00–16:30 dong] · muộn 0 · về sớm 30 · làm 510 · ra ngoài 0
  [02/11 16:35:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ ra 16:30, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–16:30 dong] · muộn 0 · về sớm 30 · làm 510 · ra ngoài 0
  [02/11 16:40:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Nguyễn Văn An: đã ghi giờ ra 16:30, sắp hết ca nên không ghi giờ vào nữa"
                ↳ bảng công CN001 02/11: phiên [07:00–16:30 dong] · muộn 0 · về sớm 30 · làm 510 · ra ngoài 0
  [02/11 21:01:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM (ve_som), ngày công 1, công quy đổi 0.94
      vào 07:00 | ra 16:30 | muộn 0 | về sớm 30 | làm 510 phút (8:30) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay
      phiên: 07:00–16:30 (dong, vào tu_dong, ra thu_cong)
  (không có gì bất thường)

=== #26. Ra 17:00 rồi 17:01 quay lại đứng trước camera ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  [02/11 17:01:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ ra 17:00, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (biến thể: Bình ra 17:00, 17:01 quay lại nhưng đã tháo mũ)
  [02/11 17:00:30]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Trần Thị Bình. Đã ghi giờ ra 17:00"
                ↳ bảng công CN002 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 539 · ra ngoài 0
  [02/11 17:01:30]          CN002 | bảo hộ KHONG_DAT (thieu_mu)       | mặt → CN002          | hướng vao | bo_qua_trung | XANH: "Trần Thị Bình: đã ghi giờ ra 17:00, không ghi lặp"
                ↳ bảng công CN002 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 539 · ra ngoài 0
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 539 phút (8:59) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #27. Sửa giờ bắt đầu ca giữa ngày (07:00 → 07:30) ===
  [01/11 07:10:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:10"
                ↳ bảng công CN001 01/11: phiên [07:10–– mo] · muộn 10 · về sớm 0 · làm 0 · ra ngoài 0
  [01/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 01/11: phiên [07:10–17:00 dong] · muộn 10 · về sớm 0 · làm 530 · ra ngoài 0
  [02/11 07:10:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:10"
                ↳ bảng công CN001 02/11: phiên [07:10–– mo] · muộn 10 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 09:00] SỬA CA: bắt đầu 07:00 → 07:30 (sua_ca tính lại 1 dòng của hôm nay)
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:10–17:00 dong] · muộn 0 · về sớm 0 · làm 510 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 01/11 (Chủ nhật), xem lúc 02/11 18:00: ĐI MUỘN (di_muon), ngày công 1, công quy đổi 0.98
      vào 07:10 | ra 17:00 | muộn 10 | về sớm 0 | làm 530 phút (8:50) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm ngày nghỉ
      phiên: 07:10–17:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 18:00: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:10 | ra 17:00 | muộn 0 | về sớm 0 | làm 510 phút (8:30) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:10–17:00 (dong, vào tu_dong, ra tu_dong)
  (giờ ca được chép vào dòng công lúc tạo dòng: ngày cũ giữ ca cũ, hôm nay tính lại theo ca mới)
  (không có gì bất thường)

=== #28. Báo cáo: tổng quan, Việc cần xử lý, bảng công tháng, Excel trên 3 ngày dữ liệu (T24, T25) ===
  (02/11) An 07:00–17:00, ra đã tháo mũ; Bình muộn 07:20–17:00
  (03/11) An vào 07:00, không quét ra; Bình được chấm tay 07:00–17:00
  [03/11 18:00] CHẤM TAY CN002 ngày 03/11: giờ vào 07:00:00, giờ ra 17:00:00, lý do "Quên quét cả ngày" → chấp nhận
                ↳ bảng công CN002 03/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  [03/11 21:05:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 1 phiên
  (04/11, hôm nay, xem lúc 10:00) các lượt:
  [04/11 06:58:00]          CN001 | bảo hộ KHONG_DAT (thieu_mu)       | mặt → CN001          | hướng vao | khong_ghi    | ĐỎ: "Nguyễn Văn An: thiếu mũ bảo hộ. Chưa ghi công"
                ↳ bảng công CN001 04/11: chưa có bản ghi
  [04/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 04/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [04/11 07:05:00]       người lạ | bảo hộ KHONG_DAT (thieu_mu)       | mặt → KHONG_NHAN_RA  | hướng –   | khong_ghi    | VÀNG: "Chưa nhận diện được, mời nhìn thẳng camera"
  [04/11 07:06:00]          CN002 | bảo hộ KHONG_XAC_DINH             | mặt → CN002          | hướng vao | khong_ghi    | VÀNG: "Trần Thị Bình: mời đứng yên để kiểm tra lại"
                ↳ bảng công CN002 04/11: chưa có bản ghi
  [04/11 07:07:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 07:07"
                ↳ bảng công CN002 04/11: phiên [07:07–– mo] · muộn 7 · về sớm 0 · làm 0 · ra ngoài 0
  [04/11 09:00:00]          CN001 | bảo hộ KHONG_DAT (thieu_mu, thieu_ao) | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 09:00" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN001 04/11: phiên [07:00–09:00 dong] · muộn 0 · về sớm 480 · làm 120 · ra ngoài 0
  → TỔNG QUAN 04/11 10:00: số công nhân 3 | đã vào 2 | đang có mặt 1 | số lượt 6 | lượt đạt (đã ghi vào) 2 | lượt không đạt (màn hình đỏ) 1 | tỷ lệ đạt 0.667 | việc cần xử lý 2
    lượt theo giờ (xanh, đỏ, vàng): {6: (0, 1, 0), 7: (2, 0, 2), 9: (1, 0, 0)}
  → VIỆC CẦN XỬ LÝ (lúc 04/11 10:00): CN001 2026-11-03 Phiên vào 07:00 chưa có giờ ra; CN002 2026-11-02 Đi muộn 20 phút, chưa có phép
  → BẢNG CÔNG THÁNG 11/2026 (xem 04/11 10:00):
    CN001: ngày công 1 | tổng phút 660 | muộn không phép 0 | vắng 0 | thiếu giờ ra 1 | công quy đổi 1.22 | ngày 1–5: 1:nghi_tuan 2:du_cong 3:thieu_gio_ra 4:ve_som 5:chua_den
    CN002: ngày công 2 | tổng phút 1060 | muộn không phép 2 | vắng 0 | thiếu giờ ra 0 | công quy đổi 1.96 | ngày 1–5: 1:nghi_tuan 2:di_muon 3:du_cong 4:dang_lam 5:chua_den
    CN003: ngày công 0 | tổng phút 0 | muộn không phép 0 | vắng 1 | thiếu giờ ra 0 | công quy đổi 0.0 | ngày 1–5: 1:ngoai_thoi_gian_lam_viec 2:ngoai_thoi_gian_lam_viec 3:vang 4:chua_vao 5:chua_den
  → EXCEL sheet 'Bang cong': 51 cột = Mã, Họ tên, Tổ đội, 1..30, Giờ làm đêm, Ngày nghỉ lễ, Ngày làm lễ, Ngày ngừng việc, Số ngày công, Tổng giờ làm, Số lần đi muộn, Muộn không phép, Muộn có phép, Về sớm không phép, Về sớm có phép, Ngày nghỉ phép, Ngày vắng, Ngày thiếu giờ ra, Giờ ra ngoài, Giờ công tác, Giờ phép tính công, Công quy đổi
    CN001: ngày 1–4 = [None, '9:00', '0:00', '2:00'] | tổng = ['0:00', 0, 0, 0, 1, '11:00', 0, 0, 0, 1, 0, 0, 0, 1, '0:00', '0:00', '0:00', 1.22]
    CN002: ngày 1–4 = [None, '8:40', '9:00', '0:00'] | tổng = ['0:00', 0, 0, 0, 2, '17:40', 2, 2, 0, 0, 0, 0, 0, 0, '0:00', '0:00', '0:00', 1.96]
    CN003: ngày 1–4 = [None, None, None, None] | tổng = ['0:00', 0, 0, 0, 0, '0:00', 0, 0, 0, 0, 0, 0, 1, 0, '0:00', '0:00', '0:00', 0]
    Chú thích: giờ:phút = giờ làm trong ngày; L = nghỉ lễ; N = ngừng việc; P = nghỉ phép; CT = đi công tác; ô trống = vắng, nghỉ hằng tuần hoặc chưa tới ngày; ô tô màu = đi muộn.
  → EXCEL sheet 'Chi tiet': cột ['Ngày', 'Mã', 'Họ tên', 'Tổ đội', 'Ca', 'Giờ vào', 'Giờ ra', 'Đi muộn (phút)', 'Về sớm (phút)', 'Số giờ làm', 'Làm đêm (phút)', 'Trạng thái', 'Ngày lễ', 'Số phiên', 'Ra ngoài (phút)', 'Công tác (phút)', 'Phép tính công (phút)', 'Công quy đổi', 'Ghi chú']
    ['02/11/2026', 'CN001', 'Nguyễn Văn An', None, 'Ca hành chính', '07:00', '17:00', 0, 0, '9:00', 0, 'Đủ công', None, 1, 0, 0, 0, 1]
    ['03/11/2026', 'CN001', 'Nguyễn Văn An', None, 'Ca hành chính', '07:00', None, 0, 0, '0:00', 0, 'Thiếu giờ ra', None, 1, 0, 0, 0, 0]
    ['04/11/2026', 'CN001', 'Nguyễn Văn An', None, 'Ca hành chính', '07:00', '09:00', 0, 480, '2:00', 0, 'Về sớm', None, 1, 0, 0, 0, 0.22]
    ['02/11/2026', 'CN002', 'Trần Thị Bình', None, 'Ca hành chính', '07:20', '17:00', 20, 0, '8:40', 0, 'Đi muộn', None, 1, 0, 0, 0, 0.96]
    ['03/11/2026', 'CN002', 'Trần Thị Bình', None, 'Ca hành chính', '07:00', '17:00', 0, 0, '9:00', 0, 'Đủ công', None, 1, 0, 0, 0, 1]
    ['04/11/2026', 'CN002', 'Trần Thị Bình', None, 'Ca hành chính', '07:07', None, 7, 0, '0:00', 0, 'Đang làm', None, 1, 0, 0, 0, 0]
  (không có gì bất thường)

=== #29. Ra ăn trưa 11:30, 14:00 mới vào lại (T10) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 11:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 11:30"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong] · muộn 0 · về sớm 330 · làm 270 · ra ngoài 0
  [02/11 14:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 14:00"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 14:00–– mo] · muộn 0 · về sớm 0 · làm 270 · ra ngoài 90
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–11:30 dong, 14:00–17:00 dong] · muộn 0 · về sớm 0 · làm 450 · ra ngoài 90
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 0.83
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 450 phút (7:30) | ra ngoài 90 phút (1 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–11:30 (dong, vào tu_dong, ra tu_dong); 14:00–17:00 (dong, vào tu_dong, ra tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): không có
  (không có gì bất thường)

=== #30. (v2) Vào 07:00, quét lại 07:04 và 07:11 (T12) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:04:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ vào 07:00, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:11:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 07:11" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN001 02/11: phiên [07:00–07:11 dong] · muộn 0 · về sớm 589 · làm 11 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM (ve_som), ngày công 0, công quy đổi 0.02
      vào 07:00 | ra 07:11 | muộn 0 | về sớm 589 | làm 11 phút (0:11) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–07:11 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #31. (v2) Ra 17:00, quét lại 17:01 và 17:20 (T13) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  [02/11 17:01:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | bo_qua_trung | XANH: "Nguyễn Văn An: đã ghi giờ ra 17:00, không ghi lặp"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  [02/11 17:20:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Đã hết giờ vào ca hôm nay"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #32. (v2) Thiếu giờ ra được lưu, hôm sau cán bộ sửa (T14) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 21:00:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  [02/11 21:00:01] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 1 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 21:05: THIẾU GIỜ RA (thieu_gio_ra), ngày công 0, công quy đổi 0.0
      vào 07:00 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: CÓ
      phiên: 07:00–? (thieu_gio_ra, vào tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 21:05): CN001 2026-11-02 Phiên vào 07:00 chưa có giờ ra
  (sáng hôm sau: vào 07:00; 09:00 cán bộ sửa giờ ra hôm trước thành 17:00)
  [03/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 03/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 09:00] SỬA PHIÊN hôm trước: giờ ra 17:00, lý do "Tổ trưởng xác nhận" → chấp nhận
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 09:05: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay
      phiên: 07:00–17:00 (dong, vào tu_dong, ra thu_cong)
  → NHẬT KÝ: 03/11 09:00 sua_ra: (thiếu giờ ra) → 17:00:00 | lý do "Tổ trưởng xác nhận" | người sửa 1
  → VIỆC CẦN XỬ LÝ (lúc 03/11 09:05): không có
  (không có gì bất thường)

=== #33. (v2) Phép về sớm có trước / thêm sau (P1, P3) ===
  [02/11 06:00] THÊM PHÉP CN001: về sớm từ 15:00 → chấp nhận
  [02/11 07:02:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:02"
                ↳ bảng công CN001 02/11: phiên [07:02–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:03:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 07:03"
                ↳ bảng công CN002 02/11: phiên [07:03–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 15:02:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 15:02 (về sớm có phép)"
                ↳ bảng công CN001 02/11: phiên [07:02–15:02 dong] · muộn 0 · về sớm 118 · làm 420 · ra ngoài 0
  [02/11 16:30:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Trần Thị Bình. Đã ghi giờ ra 16:30" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN002 02/11: phiên [07:03–16:30 dong] · muộn 0 · về sớm 30 · làm 507 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:30: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 1, công quy đổi 0.78
      vào 07:02 | ra 15:02 | muộn 0 | về sớm 118 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:02–15:02 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:30: VỀ SỚM (ve_som), ngày công 1, công quy đổi 0.94
      vào 07:03 | ra 16:30 | muộn 0 | về sớm 30 | làm 507 phút (8:27) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:03–16:30 (dong, vào tu_dong, ra tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): CN002 2026-11-02 Về sớm 30 phút, chưa có phép
  [02/11 17:40] THÊM PHÉP CN002 (sau): về sớm từ 16:30 → chấp nhận
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:45: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 1, công quy đổi 0.94
      vào 07:03 | ra 16:30 | muộn 0 | về sớm 30 | làm 507 phút (8:27) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:03–16:30 (dong, vào tu_dong, ra tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:45): không có
  (không có gì bất thường)

=== #34. (v2) Phép ra ngoài công việc 09:00–11:00 tính công (P5) ===
  [02/11 06:00] THÊM PHÉP: ra ngoài công việc 09:00–11:00 (tính công) → chấp nhận
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 09:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 09:00"
                ↳ bảng công CN001 02/11: phiên [07:00–09:00 dong] · muộn 0 · về sớm 480 · làm 120 · ra ngoài 0
  [02/11 11:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 11:00"
                ↳ bảng công CN001 02/11: phiên [07:00–09:00 dong, 11:00–– mo] · muộn 0 · về sớm 0 · làm 120 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–09:00 dong, 11:00–17:00 dong] · muộn 0 · về sớm 0 · làm 420 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 120 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:00–09:00 (dong, vào tu_dong, ra tu_dong); 11:00–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #35. Phép về sớm / đi muộn có tính công và không tính công (P8, P9) ===
  [02/11 06:00] THÊM PHÉP CN001: về sớm từ 15:00, CÓ tính công → chấp nhận
  [02/11 06:00] THÊM PHÉP CN002: về sớm từ 15:00, không tính công → chấp nhận
  [02/11 06:00] THÊM PHÉP CN003: đi muộn đến 09:00, CÓ tính công → chấp nhận
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 07:01:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 07:01"
                ↳ bảng công CN002 02/11: phiên [07:01–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 08:50:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng vao | ghi_vao      | XANH: "Xin chào Lê Văn Cường. Đã ghi giờ vào 08:50"
                ↳ bảng công CN003 02/11: phiên [08:50–– mo] · muộn 110 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 15:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 15:00 (về sớm có phép)"
                ↳ bảng công CN001 02/11: phiên [07:00–15:00 dong] · muộn 0 · về sớm 120 · làm 420 · ra ngoài 0
  [02/11 15:01:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Trần Thị Bình. Đã ghi giờ ra 15:01 (về sớm có phép)"
                ↳ bảng công CN002 02/11: phiên [07:01–15:01 dong] · muộn 0 · về sớm 119 · làm 420 · ra ngoài 0
  [02/11 17:00:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Lê Văn Cường. Đã ghi giờ ra 17:00"
                ↳ bảng công CN003 02/11: phiên [08:50–17:00 dong] · muộn 110 · về sớm 0 · làm 430 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 15:00 | muộn 0 | về sớm 120 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 120 | thiếu giờ ra: không
      phiên: 07:00–15:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 1, công quy đổi 0.78
      vào 07:01 | ra 15:01 | muộn 0 | về sớm 119 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
      phiên: 07:01–15:01 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN003 ngày 02/11 (Thứ Hai), xem lúc 02/11 23:59: ĐI MUỘN CÓ PHÉP (di_muon_co_phep), ngày công 1, công quy đổi 1.0
      vào 08:50 | ra 17:00 | muộn 110 | về sớm 0 | làm 430 phút (7:10) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 110 | thiếu giờ ra: không
      phiên: 08:50–17:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #36. Nghỉ không báo 1 ngày → Việc cần xử lý → xác nhận không phép → biến mất, bảng tháng vẫn đếm vắng (V1, V6, V7) ===
  [02/11 07:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 07:00"
                ↳ bảng công CN001 02/11: phiên [07:00–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 17:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 17:00"
                ↳ bảng công CN001 02/11: phiên [07:00–17:00 dong] · muộn 0 · về sớm 0 · làm 540 · ra ngoài 0
  (ngày 03/11 không có lượt nào, không báo, không có phép; xem lúc 04/11 12:00)
  → BẢNG CÔNG CN001 ngày 03/11 (Thứ Ba), xem lúc 04/11 12:00: VẮNG (vang), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → VIỆC CẦN XỬ LÝ (lúc 04/11 12:00): CN001 2026-11-03 Vắng cả ngày, chưa có phép
  → BẢNG CÔNG THÁNG 11: số ngày vắng 1 | số ngày công 1 | ngày vắng đã xác nhận []
  [04/11 12:00] XÁC NHẬN VẮNG KHÔNG PHÉP ngày 03/11 (lần 1) → chấp nhận
  [04/11 12:00] XÁC NHẬN VẮNG KHÔNG PHÉP ngày 03/11 (lần 2) → TỪ CHỐI: Ngày 03/11/2026 đã được xác nhận vắng không phép
  → VIỆC CẦN XỬ LÝ (lúc 04/11 12:00): không có
  → BẢNG CÔNG THÁNG 11: số ngày vắng 1 | số ngày công 1 | ngày vắng đã xác nhận [3]
  → BẢNG CÔNG CN001 ngày 03/11 (Thứ Ba), xem lúc 04/11 12:00: VẮNG (vang), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → NHẬT KÝ: 04/11 12:00 xac_nhan_vang: – → vắng cả ngày, không phép | lý do "Xác nhận không phép" | người sửa 1
  (không có gì bất thường)

=== #37. (DA7) Ca đêm: vào 21:55, ra 06:02 hôm sau; người thứ hai vào 22:20, ra 05:00 ===
  (ca đêm 22:00–06:00, nghỉ 02:00 trong 60 phút)
  [02/11 21:55:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 21:55"
                ↳ bảng công CN001 02/11: phiên [21:55–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 22:20:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 22:20"
                ↳ bảng công CN002 02/11: phiên [22:20–– mo] · muộn 20 · về sớm 0 · làm 0 · ra ngoài 0
  → TỔNG QUAN lúc 03/11 02:00: đã vào 2 | đang có mặt 2 (CN001 vào 21:55, CN002 vào 22:20)
  [03/11 05:00:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Trần Thị Bình. Đã ghi giờ ra 05:00" + "Về sớm chưa có phép, vui lòng báo tổ trưởng"
                ↳ bảng công CN002 02/11: phiên [22:20–05:00 dong] · muộn 20 · về sớm 60 · làm 340 · ra ngoài 0
  [03/11 06:02:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 06:02"
                ↳ bảng công CN001 02/11: phiên [21:55–06:02 dong] · muộn 0 · về sớm 0 · làm 420 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 12:00: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 21:55 | ra 06:02 | muộn 0 | về sớm 0 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm đêm 420 phút
      phiên: 21:55–06:02 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 03/11 12:00: ĐI MUỘN, VỀ SỚM (di_muon_ve_som), ngày công 1, công quy đổi 0.81
      vào 22:20 | ra 05:00 | muộn 20 | về sớm 60 | làm 340 phút (5:40) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm đêm 340 phút
      phiên: 22:20–05:00 (dong, vào tu_dong, ra tu_dong)
  → VIỆC CẦN XỬ LÝ (lúc 03/11 12:00): CN002 2026-11-02 Về sớm 60 phút, chưa có phép; CN002 2026-11-02 Đi muộn 20 phút, chưa có phép
  (không có gì bất thường)

=== #38. (DA7) Ca đêm quên quét ra: 10:00 chưa bị, 10:00:01 thiếu giờ ra; 21:30 vào ca mới được; sửa giờ ra 06:05 ===
  (ca đêm 22:00–06:00, nghỉ 02:00 trong 60 phút)
  [02/11 21:55:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 21:55"
                ↳ bảng công CN001 02/11: phiên [21:55–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 10:00:00] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 0 phiên
  [03/11 10:00:01] TÁC VỤ NỀN đánh dấu thiếu giờ ra → 1 phiên
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 10:05: THIẾU GIỜ RA (thieu_gio_ra), ngày công 0, công quy đổi 0.0
      vào 21:55 | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: CÓ
      phiên: 21:55–? (thieu_gio_ra, vào tu_dong)
  [03/11 21:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 21:30"
                ↳ bảng công CN001 03/11: phiên [21:30–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 22:30] SỬA PHIÊN ngày 02/11: giờ ra 06:05, lý do "Tổ trưởng xác nhận" → chấp nhận
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 22:30: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 21:55 | ra 06:05 | muộn 0 | về sớm 0 | làm 420 phút (7:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay | làm đêm 420 phút
      phiên: 21:55–06:05 (dong, vào tu_dong, ra thu_cong)
  → NHẬT KÝ: 03/11 22:30 sua_ra: (thiếu giờ ra) → 06:05:00 (hôm sau) | lý do "Tổ trưởng xác nhận" | người sửa 1
  (không có gì bất thường)

=== #39. (DA7) Ca đêm, sáng hôm sau có ca khác: quét 04:30, 05:30; ra 06:02 rồi quét 06:05, 06:30 ===
  (ca đêm 22:00–06:00, nghỉ 02:00 trong 60 phút)
  (đêm 02/11 cả ba theo ca đêm; ngày 03/11 CN001 và CN002 ca sáng 06:00–14:00, CN003 ca hành chính 07:00–17:00)
  [02/11 21:55:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng vao | ghi_vao      | XANH: "Xin chào Lê Văn Cường. Đã ghi giờ vào 21:55"
                ↳ bảng công CN003 02/11: phiên [21:55–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 04:30:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 04:30"
                ↳ bảng công CN001 02/11: phiên [04:30–– mo] · muộn 390 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 05:30:00]          CN002 | bảo hộ DAT                        | mặt → CN002          | hướng vao | ghi_vao      | XANH: "Xin chào Trần Thị Bình. Đã ghi giờ vào 05:30"
                ↳ bảng công CN002 03/11: phiên [05:30–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [03/11 06:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 06:00"
                ↳ bảng công CN001 02/11: phiên [04:30–06:00 dong] · muộn 390 · về sớm 0 · làm 90 · ra ngoài 0
  [03/11 06:02:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Lê Văn Cường. Đã ghi giờ ra 06:02"
                ↳ bảng công CN003 02/11: phiên [21:55–06:02 dong] · muộn 0 · về sớm 0 · làm 420 · ra ngoài 0
  [03/11 06:05:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng vao | bo_qua_trung | XANH: "Lê Văn Cường: đã ghi giờ ra 06:02, không ghi lặp"
                ↳ bảng công CN003 03/11: chưa có bản ghi
  [03/11 06:30:00]          CN003 | bảo hộ DAT                        | mặt → CN003          | hướng vao | ghi_vao      | XANH: "Xin chào Lê Văn Cường. Đã ghi giờ vào 06:30"
                ↳ bảng công CN003 03/11: phiên [06:30–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  ! GHI CHÚ: 04:30 chỉ nằm trong khung ca đêm (ca sáng nhận từ 05:00) nên là vào muộn của ngày 02/11; 05:30 nằm trong cả hai khung thì lấy ca có giờ vào gần hơn: ca sáng ngày 03/11.

=== #40. (DA7) Ca đêm chưa quét: 02:00 chưa vào, 06:00 mới là vắng; quét 05:40 thì nhắc; chấm tay 22:10–06:05 ===
  (ca đêm 22:00–06:00, nghỉ 02:00 trong 60 phút)
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 02:00: CHƯA VÀO (chua_vao), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → VIỆC CẦN XỬ LÝ (lúc 03/11 02:00): không có
  [03/11 05:40:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | khong_ghi    | VÀNG: "Nguyễn Văn An: sắp hết ca, chưa ghi giờ vào. Mời gặp cán bộ"
                ↳ bảng công CN001 02/11: chưa có bản ghi
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 06:00: VẮNG (vang), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → VIỆC CẦN XỬ LÝ (lúc 03/11 06:00): CN001 2026-11-02 Vắng cả ngày, chưa có phép (có quét ở cổng lúc 05:40); CN001 2026-11-02 Quét ở cổng lúc 05:40, chưa có giờ vào
  [03/11 08:00] CHẤM TAY CN001 ngày 02/11: giờ vào 22:10:00, giờ ra 06:05:00, lý do "Camera hỏng" → chấp nhận
                ↳ bảng công CN001 02/11: phiên [22:10–06:05 dong] · muộn 10 · về sớm 0 · làm 410 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 08:00: ĐI MUỘN (di_muon), ngày công 1, công quy đổi 0.98
      vào 22:10 | ra 06:05 | muộn 10 | về sớm 0 | làm 410 phút (6:50) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | sửa tay | làm đêm 410 phút
      phiên: 22:10–06:05 (dong, vào thu_cong, ra thu_cong)
  → VIỆC CẦN XỬ LÝ (lúc 03/11 08:00): không có
  → NHẬT KÝ: 03/11 08:00 them_phien: – → 22:10:00–06:05:00 (hôm sau) | lý do "Camera hỏng" | người sửa 1
  (không có gì bất thường)

=== #41. (DA7) Phép của ca đêm: ra ngoài 23:00–01:00, về sớm từ 03:00, phép trùng giờ qua nửa đêm ===
  (ca đêm 22:00–06:00, nghỉ 02:00 trong 60 phút)
  [02/11 08:00] THÊM PHÉP: ra ngoài công việc 23:00–01:00 (tính công) → chấp nhận
  [02/11 08:00] THÊM PHÉP: ra ngoài công việc 00:30–02:00 → TỪ CHỐI: Ngày 02/11/2026 đã có phép trùng giờ: Ra ngoài công việc 23:00–01:00 (hôm sau) (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước
  [02/11 08:00] THÊM PHÉP: ra ngoài công việc 01:00–23:00 → TỪ CHỐI: Phép ra ngoài công việc cần từ giờ và đến giờ, đến giờ phải sau từ giờ (ca qua đêm: giờ trước 14:00 là của sáng hôm sau)
  [02/11 08:00] THÊM PHÉP: về sớm từ 03:00 → chấp nhận
  [02/11 21:55:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 21:55"
                ↳ bảng công CN001 02/11: phiên [21:55–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [02/11 23:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 23:00"
                ↳ bảng công CN001 02/11: phiên [21:55–23:00 dong] · muộn 0 · về sớm 420 · làm 60 · ra ngoài 0
  [03/11 01:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Chào mừng trở lại Nguyễn Văn An. Đã ghi giờ vào 01:00"
                ↳ bảng công CN001 02/11: phiên [21:55–23:00 dong, 01:00–– mo] · muộn 0 · về sớm 0 · làm 60 · ra ngoài 0
  [03/11 03:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 03:00 (về sớm có phép)"
                ↳ bảng công CN001 02/11: phiên [21:55–23:00 dong, 01:00–03:00 dong] · muộn 0 · về sớm 180 · làm 120 · ra ngoài 0
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 03/11 12:00: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 1, công quy đổi 0.57
      vào 21:55 | ra 03:00 | muộn 0 | về sớm 180 | làm 120 phút (2:00) | ra ngoài 0 phút (0 lần) | công tác 120 | phép tính công 0 | thiếu giờ ra: không | làm đêm 120 phút
      phiên: 21:55–23:00 (dong, vào tu_dong, ra tu_dong); 01:00–03:00 (dong, vào tu_dong, ra tu_dong)
  (không có gì bất thường)

=== #42. (DA7) Ngày lễ: nghỉ, đi làm, lễ trùng Chủ nhật ===
  (ngày lễ cố định năm 2026: 01/01 Tết Dương lịch; 30/04 Ngày Chiến thắng; 01/05 Ngày Quốc tế lao động; 02/09 Quốc khánh; 24/11 Ngày Văn hóa Việt Nam)
  (thêm 06/09 "Ngày lễ thử" là Chủ nhật. CN001 đi làm cả hai ngày lễ, CN002 nghỉ; 03/09–05/09 cả hai đi làm đủ)
  → BẢNG CÔNG CN001 ngày 02/09 (Thứ Tư), xem lúc 02/09 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm ngày lễ (Quốc khánh)
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/09 (Thứ Tư), xem lúc 02/09 23:59: NGHỈ LỄ (nghi_le), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → BẢNG CÔNG CN001 ngày 06/09 (Chủ nhật), xem lúc 06/09 23:59: ĐỦ CÔNG (du_cong), ngày công 1, công quy đổi 1.0
      vào 07:00 | ra 17:00 | muộn 0 | về sớm 0 | làm 540 phút (9:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | làm ngày nghỉ | làm ngày lễ (Ngày lễ thử)
      phiên: 07:00–17:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 06/09 (Chủ nhật), xem lúc 06/09 23:59: NGHỈ LỄ (nghi_le), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không
  → VIỆC CẦN XỬ LÝ (lúc 07/09 12:00): không có
  → BẢNG CÔNG THÁNG 09/2026, tất cả tổ (xem 07/09 12:00), ca: Ca hành chính
    CN001: ngày công 5 | tổng phút 2700 | nghỉ lễ 0 | làm ngày lễ 2 | ngừng việc 0 | vắng 0
           02 Đủ công | 03 Đủ công | 04 Đủ công | 05 Đủ công | 06 Đủ công
    CN002: ngày công 3 | tổng phút 1620 | nghỉ lễ 2 | làm ngày lễ 0 | ngừng việc 0 | vắng 0
           02 Nghỉ lễ | 03 Đủ công | 04 Đủ công | 05 Đủ công | 06 Nghỉ lễ
  (không có gì bất thường)

=== #43. (DA7) Ngừng việc: cả công trường (có người đã vào rồi về), riêng một tổ ===
  (02/11 mưa bão: CN001, CN002 tổ cốp pha vào rồi về lúc 10:00; CN003 tổ cốt thép không tới)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): CN002 2026-11-02 Về sớm 419 phút, chưa có phép; CN002 2026-11-02 Đi muộn 20 phút, chưa có phép; CN001 2026-11-02 Về sớm 420 phút, chưa có phép
  [02/11 17:30] GHI NGỪNG VIỆC 02/11 cả công trường: Mưa bão → chấp nhận
  [02/11 17:30] GHI NGỪNG VIỆC 02/11 Tổ cốt thép: Mưa bão → TỪ CHỐI: Ngày 02/11/2026 cả công trường đã ngừng việc, không cần thêm riêng tổ
  → BẢNG CÔNG CN001 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:30: VỀ SỚM CÓ PHÉP (ve_som_co_phep), ngày công 0, công quy đổi 0.33
      vào 07:00 | ra 10:00 | muộn 0 | về sớm 420 | làm 180 phút (3:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | ngừng việc (Mưa bão)
      phiên: 07:00–10:00 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN002 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:30: ĐI MUỘN CÓ PHÉP (di_muon_co_phep), ngày công 0, công quy đổi 0.3
      vào 07:20 | ra 10:01 | muộn 20 | về sớm 419 | làm 161 phút (2:41) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | ngừng việc (Mưa bão)
      phiên: 07:20–10:01 (dong, vào tu_dong, ra tu_dong)
  → BẢNG CÔNG CN003 ngày 02/11 (Thứ Hai), xem lúc 02/11 17:30: NGỪNG VIỆC (ngung_viec), ngày công 0, công quy đổi 0.0
      vào – | ra – | muộn 0 | về sớm 0 | làm 0 phút (0:00) | ra ngoài 0 phút (0 lần) | công tác 0 | phép tính công 0 | thiếu giờ ra: không | ngừng việc (Mưa bão)
  → VIỆC CẦN XỬ LÝ (lúc 02/11 17:30): không có
  [03/11 17:30] GHI NGỪNG VIỆC 03/11 Tổ cốp pha: Chờ vật tư → chấp nhận
  (03/11 không ai tới; xem sáng 04/11)
  → VIỆC CẦN XỬ LÝ (lúc 04/11 06:00): CN003 2026-11-03 Vắng cả ngày, chưa có phép
  → BẢNG CÔNG THÁNG 11/2026, tất cả tổ (xem 04/11 06:00), ca: Ca hành chính
    CN001: ngày công 0 | tổng phút 180 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 1 | vắng 0
           02 Về sớm có phép | 03 Ngừng việc
    CN002: ngày công 0 | tổng phút 161 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 1 | vắng 0
           02 Đi muộn có phép | 03 Ngừng việc
    CN003: ngày công 0 | tổng phút 0 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 1 | vắng 1
           02 Ngừng việc | 03 Vắng
  (không có gì bất thường)

=== #44. (DA7) Đổi tổ giữa tháng: bảng tổ cũ, bảng tổ mới, không lọc; ca mặc định của tổ mới ===
  (Tổ cốt thép có ca mặc định 06:00–14:00. CN001 làm ở Tổ cốp pha 02/11, 03/11 theo ca hành chính; CN002 chỉ đi làm 02/11)
  [04/11 05:00] CHUYỂN CN001 sang Tổ cốt thép (lần 1) → chấp nhận
  [04/11 05:00] CHUYỂN CN001 sang Tổ cốt thép (lần 2, gửi lại đúng tổ đó) → chấp nhận
  → LỊCH SỬ TỔ: Tổ cốp pha 02/11–03/11; từ 04/11 là tổ hiện tại
  [04/11 05:50:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng vao | ghi_vao      | XANH: "Xin chào Nguyễn Văn An. Đã ghi giờ vào 05:50"
                ↳ bảng công CN001 04/11: phiên [05:50–– mo] · muộn 0 · về sớm 0 · làm 0 · ra ngoài 0
  [04/11 14:00:00]          CN001 | bảo hộ DAT                        | mặt → CN001          | hướng ra  | ghi_ra       | XANH: "Tạm biệt Nguyễn Văn An. Đã ghi giờ ra 14:00"
                ↳ bảng công CN001 04/11: phiên [05:50–14:00 dong] · muộn 0 · về sớm 0 · làm 420 · ra ngoài 0
  → BẢNG CÔNG THÁNG 11/2026, tất cả tổ (xem 04/11 18:00), ca: Ca hành chính, Ca sáng
    CN001: ngày công 3 | tổng phút 1500 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 0 | vắng 0
           02 Đủ công | 03 Đủ công | 04 Đủ công
    CN002: ngày công 1 | tổng phút 540 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 0 | vắng 1
           02 Đủ công | 03 Vắng | 04 Chưa vào
  → BẢNG CÔNG THÁNG 11/2026, Tổ cốp pha (xem 04/11 18:00), ca: Ca hành chính
    CN001: ngày công 2 | tổng phút 1080 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 0 | vắng 0
           02 Đủ công | 03 Đủ công | 04 Ở tổ khác
    CN002: ngày công 1 | tổng phút 540 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 0 | vắng 1
           02 Đủ công | 03 Vắng | 04 Chưa vào
  → BẢNG CÔNG THÁNG 11/2026, Tổ cốt thép (xem 04/11 18:00), ca: Ca sáng
    CN001: ngày công 1 | tổng phút 420 | nghỉ lễ 0 | làm ngày lễ 0 | ngừng việc 0 | vắng 0
           02 Ở tổ khác | 03 Ở tổ khác | 04 Đủ công
  (không có gì bất thường)
```
