# Logic chấm công của SafeGate — v2 (theo code đang chạy)

Tài liệu này mô tả **đúng những gì code làm** trên nhánh `main` (31/10/2026, sau khi gộp `logic-v2`), sau khi cài bộ quy tắc mới:
- **Đã cài** (Phần A backend): Q1–Q16 và Q21 (phép / giải trình).
- **Cài trước một phần Q19**: chép giờ ca vào dòng công, để sửa ca không làm đổi số liệu ngày cũ (xem mục 5).
- **Đợt 2, chưa làm**: Q17 (báo nhầm có tác dụng), Q18 (ngày lễ), phần "chỉ áp dụng từ ngày mai" của Q19, Q20 (Excel có màu, ô vắng).
- **DA1 (23/12/2026, nhánh `do-an`)**: cổng chỉ khuôn mặt làm mặc định, chống giả mạo hai bước (đang tắt), điều kiện ghi công và câu thông báo mới ở mục 2; số đếm mới của Tổng quan ở mục 14.1.
- **DA2 (23/12/2026, nhánh `do-an`)**: phép có duyệt (mục 12.2), Việc cần xử lý theo vai trò và tổ, loại mới "Phép chờ duyệt" (mục 14.2). Phân quyền: `docs/bao_cao/03_API_VA_GIAO_DIEN.md` mục 6.
- **DA3 (23/12/2026, nhánh `do-an`)**: điều kiện vào làm cài thật (chứng chỉ, khám sức khoẻ, hợp đồng) trước khi ghi VÀO (mục 2.1, 2.4); Tổng quan đếm theo màu điều kiện (mục 14.1); Việc cần xử lý thêm loại hồ sơ an toàn (mục 14.2). Quy tắc chi tiết: [NGHIEP_VU_HO_SO_AN_TOAN.md](NGHIEP_VU_HO_SO_AN_TOAN.md). Khi duyệt DA3 (24/12/2026): Giám sát an toàn mở được Tổng quan (không có số liệu chấm công) và Việc cần xử lý; mục chứng chỉ cho người xem được chứng chỉ; thêm cấp phát đồ bảo hộ và loại việc "Đồ bảo hộ đến hạn thay".
- **DA7 bước 1 (02/01/2027, nhánh `do-an`)**, chưa có nhiều ca: không tự ghi giờ vào ở cuối ca (mục 3.2) và nhắc từ lượt quét ở cổng (mục 14.2); ngày công chỉ tính khi làm từ nửa ca (mục 10); công tác không qua cổng (mục 6, 7, 8, 10); phép trùng giờ bị từ chối (mục 12.2); loại việc mới "Có phép nghỉ nhưng vẫn đi làm" (mục 14.2); cổng không lưu ảnh liên tục ngoài giờ (mục 3.6). Test: `tests/test_da7_buoc1.py`.
- Bản mô tả logic cũ (trước v2): xem lịch sử git của file này (commit `4f4697f`).

Mọi ví dụ đều đã chạy thật bằng [scripts/kich_ban_cham_cong.py](../scripts/kich_ban_cham_cong.py):
- 35 kịch bản, gọi đúng các hàm nghiệp vụ, chạy trên SQLite trong bộ nhớ, với thời điểm giả lập.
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
- **Hướng của lượt.** Trong ngày công của lượt mà có phiên đang mở → **RA**, không có → **VÀO**.
- **Ghi VÀO** cần đủ: nhận ra mặt (không nghi giả mạo), kết quả lượt `KHONG_KIEM_TRA` (cổng chỉ khuôn mặt, mặc định từ DA1) hoặc bảo hộ `DAT` (chế độ cũ), công nhân đang làm và đã đồng ý, thời điểm từ `bắt đầu − 60 phút` tới trước 30 phút cuối ca (DA7). Ngoài khoảng đó thì không ghi; người quét ở cuối ca hoặc sau giờ làm mà chưa có giờ công được nhắc ở Việc cần xử lý.
- **Ghi RA** cần: nhận ra mặt (không nghi giả mạo), kết quả khác `NHIEU_NGUOI`. Không xét bảo hộ.
- **Chống trùng hai chiều.** Chưa đủ 10 phút (sửa được trên trang Cấu hình ca) kể từ lần ghi công gần nhất → `bo_qua_trung`.
- **Thiếu giờ ra được lưu.** Tác vụ nền đánh dấu phiên mở quá hạn. Ngày có phiên thiếu giờ ra **không được tính ngày công** cho tới khi cán bộ xử lý.
- **Trạng thái ngày.** Một hàm backend duy nhất cho bảng công ngày, tháng, Excel và API. Vắng, nghỉ tuần, chưa đến, ngoài thời gian làm việc đều do backend tính.
- **Chấm tay theo phiên.** Thêm, sửa, huỷ phiên; bắt buộc lý do; mỗi thao tác một dòng **nhật ký có giá trị cũ / mới**.
- **Ngày công** (DA7). Là 1 khi ngày có công **và** giờ làm + công tác + phép tính công từ nửa ca trở lên; ít hơn thì 0 (mục 10).
- **Phép / giải trình.** Về sớm, đi muộn, ra ngoài công việc, nghỉ cả ngày. Có phép thì **không tính vi phạm**. Công quy đổi tính theo giờ làm thực tế, trừ khi phép có tích **"tính công"** (mục 8). Phép mới không được trùng giờ với phép đang có (DA7, mục 12.2).
- **Việc cần xử lý.** Ngày thiếu giờ ra; ngày đi muộn / về sớm không phép quá 15 phút; ngày vắng chưa có phép; có mặt nhưng chưa chấm công; có phép nghỉ nhưng vẫn đi làm (DA7); các loại khác ở mục 14.2.
- **Ghi đồng thời.** Khoá theo công nhân (trong tiến trình và `SELECT … FOR UPDATE`), thử lại một lần khi lỗi. Thời điểm lượt là **lúc bắt đầu lượt**. Ảnh chỉ ghi ra đĩa **sau khi commit**.

### Các lựa chọn khi cài đặt (chỗ quy tắc chưa nói rõ)

| # | Chỗ chưa rõ | Đã chọn | Lý do |
|---|---|---|---|
| C1 | `phut_chong_trung` lưu ở đâu | Cột `shifts.phut_chong_trung`; giá trị ban đầu lấy từ `attendance.default_shift.phut_chong_trung` = 10 | Sửa được trên trang Cấu hình ca giống các thông số ca khác |
| C2 | "Số lần ra ngoài" | Chỉ đếm khoảng trống **có phút ra ngoài > 0** | Ra ăn trưa đúng giờ nghỉ (T9) không bị tính là "ra ngoài" |
| C3 | Phép `ra_ngoai_cong_viec` **không** tính công | Phần nằm trong phép không tính ra ngoài, cũng không cộng công tác | Đã có phép thì không phải vi phạm |
| C4 | Vừa đi muộn có phép vừa về sớm có phép | Trạng thái `di_muon_co_phep`; cờ `muon_co_phep`, `som_co_phep` cho biết đủ cả hai | Q10 / Q21 chỉ có một mã trạng thái chính |
| C5 | Thứ tự xét ngày không có phiên | Ngoài thời gian làm việc → nghỉ tuần → nghỉ phép → chưa đến → công tác (DA7) → chưa vào (hôm nay) → vắng | Nghỉ phép rơi vào Chủ nhật vẫn là nghỉ tuần |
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
- **Test:** T6, T12, T13, T16, P1, P3, P4, `ThongBaoTest` (10 trường hợp); cổng chỉ khuôn mặt: K7–K10 và
  `test_gia_mao_hai_buoc_*` trong `tests/test_cong_nhanh.py`; cuối ca: `CuoiCaTest` trong `tests/test_da7_buoc1.py`.
- **Ví dụ:** [KB 15–17], [KB 31], [KB 33] (chế độ cũ).

---

## 3. Xác định vào hay ra

### 3.1. Hướng (Q2)
- **Điều kiện:** ngày công của lượt (mục 4) có phiên `mo` → **RA**; không có → **VÀO**.
- Phiên mở của **ngày khác**, kể cả phiên thiếu giờ ra, không ảnh hưởng.
- **Ví dụ:** [KB 12] Hôm trước thiếu giờ ra, hôm sau 07:00 vẫn là VÀO của ngày mới.

### 3.2. Ghi VÀO (Q3)
- **Lời:** cần đủ bốn điều kiện:
  1. đã nhận ra mặt;
  2. kết quả lượt `KHONG_KIEM_TRA` (cổng chỉ khuôn mặt) hoặc bảo hộ `DAT` (chế độ cũ);
  3. công nhân đang làm và đã đồng ý;
  4. `bắt đầu ca − cho vào sớm ≤ t < kết thúc ca − khong_vao_cuoi_ca_phut` (tới giây; trước DA7 là tới hết ca).
- Ngoài cửa sổ: `khong_ghi`, `ppe_checks.action_reason = "ngoai_gio_vao"`, màn hình vàng, **không tạo dòng công**.
- **Cuối ca (DA7, sửa điểm N1):** không có phiên mở và `kết thúc ca − 30 phút ≤ t ≤ kết thúc ca` → `khong_ghi`, lý do `sap_het_ca`, màn hình vàng, không tạo dòng công. Với ca mẫu: 16:29:59 vẫn ghi VÀO, 16:30:00 thì không.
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
  - **Mốc** = thời điểm lớn nhất trong mọi giờ vào và giờ ra của các phiên chưa huỷ trong ngày, tính cả phiên tự động lẫn chấm tay.
  - Lượt bị bỏ qua vẫn lưu hướng mà nó *đáng lẽ* có.
- **Tham số:** `shifts.phut_chong_trung` = 10, đổi được qua `PATCH /api/ca-lam` trong khoảng 1–120.
- **Test:** T12 (07:04 bỏ qua, 07:11 ra), T13 (17:01 bỏ qua), `test_ra_trong_10_phut_sau_khi_vao_bi_bo_qua` (07:09:59 bỏ qua, 07:10:00 ra).
- **Ví dụ:** [KB 11], [KB 26], [KB 30], [KB 31].

### 3.6. Máy trạng thái cổng
- Sau lượt đã ghi, cổng chờ vùng trống ≥ 1 s. Quét lại sau vài phút chỉ xảy ra khi người đó bước ra rồi quay lại.
- **Bị từ chối vì giờ (DA7):** lượt có lý do `ngoai_gio_vao` hoặc `sap_het_ca` cũng chờ như vậy (`GateService._on_result` trả `True`), vì quét lại ngay tại chỗ vẫn không ghi được. Người chưa nhận ra, nghi giả mạo, thiếu hồ sơ vẫn được thử lại tại chỗ như cũ.
  - Hệ quả: người đến trước giờ mở cửa (06:00) mà đứng chờ sẵn trước camera thì phải bước ra rồi vào lại khi tới giờ.
- **Ảnh lặp (DA7):** cùng người, cùng lý do đó, trong 10 phút trước đã có lượt kèm ảnh (`ANH_LAP_PHUT` trong [luot.py](../app/services/luot.py)) → vẫn ghi dòng `ppe_checks` nhưng `image_path` để trống, không ghi tệp. Ảnh đã lưu trong `data/anh_luot/` chưa tự xoá theo hạn (`docs/VIEC_TREO.md` việc 23).
- **Test:** `CongKhongLuuAnhTest`.

---

## 4. Ngày công và múi giờ

- **Ngày công** = ngày lịch theo giờ Việt Nam của thời điểm lượt (`ngay_cong`). Không đổi so với bản cũ.
- Vì chỉ ghi VÀO từ 06:00 tới trước 16:30 (trước DA7: tới 17:00), **không còn phiên nào bắt đầu quanh nửa đêm**: 23:50 và 00:20 đều bị từ chối.
- **Ca qua đêm:** chưa hỗ trợ (`sua_ca` chặn giờ kết thúc ≤ giờ bắt đầu).
- **Test:** `test_ngay_cong_tinh_theo_gio_viet_nam`, T15. **Ví dụ:** [KB 22].

---

## 5. Ca làm

- **Một ca:** dòng có id nhỏ nhất của bảng `shifts` (`ca_mac_dinh`). Chưa có `shift_assignments`, chưa có tăng ca, chưa có nhiều ca.
- **Chép giờ ca vào dòng công** (một phần Q19, lựa chọn C12):
  - Khi tạo dòng ngày, giờ ca đang áp dụng được chép vào các cột `attendance.ca_bat_dau`, `ca_ket_thuc`, `ca_nghi_tu`, `ca_nghi_phut`, `ca_an_han`, `ca_vao_som`.
  - Mọi phép tính của ngày đó (muộn, về sớm, phút làm, cửa sổ vào lại, hạn thiếu giờ ra, Việc cần xử lý) dùng bản chép này (`gio_ca_ngay`).
  - Ngày chưa có dòng công (vắng, chưa đến…) dùng ca hiện tại.
- **Sửa ca** (`PATCH /api/ca-lam` → `sua_ca`):
  - Kiểm tra: tên khác rỗng; kết thúc > bắt đầu; nghỉ 0–240; ân hạn 0–120; cho vào sớm 0–240; chống trùng 1–120; giờ nghỉ nằm trong giờ ca.
  - **Chép lại giờ ca vào các dòng của hôm nay** rồi tính lại. Ngày cũ giữ nguyên.
  - Lựa chọn "chỉ áp dụng từ ngày mai" của Q19 để đợt 2.
- **Test:** `test_sua_ca_lam_kiem_tra_va_tinh_lai_hom_nay`, `test_sua_ca_khong_doi_so_lieu_ngay_cu`. **Ví dụ:** [KB 27] Hôm qua 07:10 vẫn muộn 10 phút; hôm nay (ca 07:30) muộn 0.

---

## 6. Đi muộn (Q6)

- **Điều kiện:** giờ vào của **phiên đầu tiên** `> bắt đầu ca + ân hạn` (so sánh tới giây).
- **Công thức:** muộn = **làm tròn lên** của (giờ vào − bắt đầu ca); không trừ ân hạn.
- **Giờ vào** = lượt `DAT` đầu tiên (chưa đủ bảo hộ thì chưa tính là đã vào làm), hoặc giờ vào do chấm tay.
- **Vào lại** không ảnh hưởng: thời gian ra quá giờ nghỉ được tính vào phút ra ngoài (mục 8).
- **Phép đi muộn** (`den_gio`): muộn > 0 và giờ vào ≤ `den_gio + 15 phút` → `di_muon_co_phep`. Phút muộn vẫn ghi đúng thực tế.
- **Đi công tác đầu ca (DA7):** lấy khoảng từ đầu ca đến giờ vào, trừ giờ nghỉ, trừ phần nằm trong phép ra ngoài công việc **đã duyệt**; còn lại ≤ 15 phút thì cũng là `di_muon_co_phep` (lựa chọn C16). Xét thêm bên cạnh phép đi muộn, không thay. Ví dụ công tác 07:00–11:30, vào 12:30 → `di_muon_co_phep`, muộn 330, công tác 270, công quy đổi 1,00.
  - **Hai phép nối nhau** (sửa điểm N9): khi đã có phép ra ngoài công việc nằm trong phần vắng thì trừ thêm phép đi muộn (đầu ca đến `den_gio`) và phép về sớm (`tu_gio` đến hết ca) đã duyệt. Ví dụ đi muộn đến 09:00 và công tác 09:00–11:00, vào 11:00 → `di_muon_co_phep`. Công tác 09:30–11:00 thì còn hở 30 phút → vẫn là `di_muon`. Phút công tác và công quy đổi không đổi vì quy tắc này.
- **Tham số:** ân hạn 5, `dung_sai_phep_phut` 15.
- **Test:** T2 (07:04 → 0), T3 (07:05:59 → **6**), T3b (07:05:00 → 0), T4, T5, P7 (phép đến 09:00, vào 08:50 → `di_muon_co_phep`, muộn 110), `CongTacTest` (DA7).
- **Ví dụ:** [KB 2]–[KB 4].

---

## 7. Về sớm (Q7)

- **Điều kiện:** **phiên cuối đã đóng** và giờ ra < kết thúc ca → về sớm = **làm tròn lên** của (kết thúc − giờ ra). Không có ân hạn.
- Phiên cuối đang mở hoặc thiếu giờ ra → về sớm = 0.
- **Phép về sớm** (`tu_gio`): giờ ra ≥ `tu_gio − 15 phút` → `ve_som_co_phep` (phút về sớm vẫn ghi thực tế). Ra sớm hơn mức đó vẫn là `ve_som`.
- **Đi công tác cuối ca (DA7):** như mục 6, với khoảng từ giờ ra đến hết ca → `ve_som_co_phep`. Ví dụ vào 07:00, ra 13:00, công tác 13:00–17:00 → `ve_som_co_phep`, về sớm 240, công tác 240, công quy đổi 1,00. Công tác 14:00–16:00 nối với phép về sớm từ 16:00, ra 14:00 → cũng là `ve_som_co_phep`.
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
```

- Phiên đang mở hoặc thiếu giờ ra **không cộng** vào phút làm. Phép tính công cũng chỉ cộng khi phiên liền kề đã đóng (phiên đầu cho phép đi muộn, phiên cuối cho phép về sớm).
- Phép **không** tích "tính công" (mặc định cho đi muộn / về sớm): chỉ đổi trạng thái thành "có phép", công quy đổi theo giờ làm thực tế.
- Chỉ phần **nằm trong phép** được cộng. Ví dụ phép về sớm từ 15:00, ra 14:50 (vẫn trong dung sai nên là có phép): 14:50–15:00 không được cộng.
- **Ngày không có phiên, đi công tác (DA7):** phút công tác = phần của phép nằm trong giờ ca, trừ giờ nghỉ; chỉ tính từ lúc hết ca (trạng thái `cong_tac`, mục 10).
- **Hai phép chồng nhau** (chỉ còn ở dữ liệu cũ, mục 12.2): phần giao chỉ tính một lần.
- Ngoài giờ ca (đến sớm, ở lại muộn) không tính. Chưa có tăng ca.
- **Test:** T1 (540), T2 (536), T8 (19:30 → 540), T9 (540, ra ngoài 0), T10 (450, ra ngoài 90, 1 lần), T11 (510, ra ngoài 30), P5 (420 + công tác 120, ra ngoài 0, công quy đổi 1,00), P1 (phép về sớm không tính công: 420, 0,78), P8 (phép về sớm 15:00 có tính công: ra 15:00 → 420 + 120 = 1,00; ra 14:50 → 410 + 120 = 0,98), P9 (phép đi muộn 09:00 có tính công: vào 08:50:30 → 429 + 111 = 1,00; phiên còn mở → 0; vào 09:10 → 410 + 120 = 0,98), `GioNghiTest`; DA7: `CongTacTest` (công tác cả ngày, đầu ca, cuối ca, hai phép chồng nhau).
- **Ví dụ:** [KB 9], [KB 10] (vào lại 12:35 → làm 535, ra ngoài 5), [KB 14], [KB 29], [KB 34], [KB 35].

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
- **Tham số:** `missing_checkout_hours` 4, `quet_thieu_gio_ra_phut` 5.
- **Test:** T14 (21:00:00 vẫn `dang_lam`; 21:00:01 lưu `thieu_gio_ra`, làm 0, ngày công 0, có trong Việc cần xử lý; hôm sau vào bình thường; sửa giờ ra 17:00 → `du_cong` 540, 1 dòng nhật ký `sua_ra` "(thiếu giờ ra) → 17:00:00"), `test_thieu_gio_ra_sau_4_gio`.
- **Ví dụ:** [KB 12], [KB 32].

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
| trước `ngay_vao_lam` hoặc sau `ngay_nghi_viec` | `ngoai_thoi_gian_lam_viec` |
| thứ trong `attendance.ngay_nghi_tuan` (Chủ nhật) | `nghi_tuan` |
| có phép `nghi_ca_ngay` | `nghi_phep` |
| sau hôm nay | `chua_den` |
| có phép `ra_ngoai_cong_viec` **tính công** đã duyệt, phần nằm trong giờ ca (trừ giờ nghỉ) đạt `nguong_ngay_cong` (DA7) | `cong_tac` |
| hôm nay | `chua_vao` |
| đã qua | `vang` |

- **Ngày công = 1** khi đủ cả hai điều kiện, không thì 0:
  1. trạng thái là `du_cong`, `di_muon`, `ve_som`, `di_muon_ve_som`, `di_muon_co_phep`, `ve_som_co_phep` hoặc `cong_tac`;
  2. (DA7, sửa điểm N2) `phút làm + phút công tác + phút phép tính công ≥ nguong_ngay_cong × phút chuẩn`, ca mẫu là 0,5 × 540 = 270 phút.
- So sánh bằng **phút**, không dùng công quy đổi đã làm tròn: làm 269 phút thì công quy đổi hiện 0,50 nhưng ngày công là 0; 270 phút thì là 1. Quy tắc này không đổi trạng thái ngày, số phút và công quy đổi.
- **Công tác (DA7):** người đi công tác cả ngày không qua cổng. Trước giờ kết thúc ca của chính ngày đó, trạng thái đã là `cong_tac` nhưng ngày công, công quy đổi, phút công tác đều 0; hết ca mới tính. Phép không tích "tính công", phép chờ duyệt, hoặc phần trong ca chưa tới nửa ca: giữ như cũ (`chua_vao`, `vang`).
- **Tham số:** `attendance.nguong_ngay_cong` = 0,5; đặt 0 là làm bao nhiêu cũng tính, như trước DA7.
- **Cờ phụ:**
  - `co_sua_tay`: có phiên nguồn thủ công hoặc phiên bị huỷ;
  - `co_ra_ngoai`: phút ra ngoài > 0;
  - `lam_ngay_nghi`: có phiên vào ngày nghỉ tuần;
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
- **Test DA7:** `NuaCaTest` (11, 240, 269 phút → 0; 270 phút → 1), `CongTacTest`. **Ví dụ:** [KB 20], [KB 30] (ngày công 0).

---

## 11. Ngày nghỉ, ngày lễ, Chủ nhật

- **Nghỉ tuần:** `attendance.ngay_nghi_tuan` = `[chu_nhat]`.
  - Không có phiên → `nghi_tuan` (không tính vắng), kể cả khi có phép công tác.
  - Có phiên → tính bình thường, kèm cờ `lam_ngay_nghi`.
- **Ngày lễ:** **chưa có** (Q18, đợt 2). Ngày 02/09 vẫn tính như ngày thường; không có phiên thì là `vang`.
- **Ví dụ:** [KB 21].

---

## 12. Chấm công thủ công, phép, xác nhận không phép

### 12.1. Theo phiên (Q11)

| Thao tác | API | Hàm |
|---|---|---|
| Thêm phiên (giờ ra để trống = phiên mở) | `POST /api/phien` {worker_id, ngay, gio_vao, gio_ra?, ly_do} | `them_phien` |
| Sửa giờ vào / giờ ra (kể cả đóng phiên mở hoặc phiên thiếu giờ ra) | `PATCH /api/phien/{id}` {gio_vao?, gio_ra?, ly_do} | `sua_phien` |
| Huỷ phiên | `POST /api/phien/{id}/huy` {ly_do} | `huy_phien` |
| Giao diện cũ: sửa giờ vào **phiên đầu** / giờ ra **phiên cuối** | `POST /api/cham-cong-thu-cong` (giữ nguyên) | `cham_thu_cong` |

**Từ chối** (lỗi 400, câu tiếng Việt):
- lý do rỗng;
- thời điểm **lớn hơn hiện tại** (xét cả giờ);
- giờ ra ≤ giờ vào (**bằng nhau cũng từ chối**);
- phiên chồng lấn phiên khác (phiên chưa có giờ ra coi như kéo dài mãi);
- ngày nằm ngoài [ngày vào làm, ngày nghỉ việc];
- đã có phiên mở mà thêm phiên mở nữa;
- sửa phiên đã huỷ;
- giờ mới giống giờ đang có.

**Nhật ký** `nhat_ky_cham_cong`: mỗi thay đổi một dòng (`them_phien`, `sua_vao`, `sua_ra`, `huy_phien`) gồm giá trị cũ, giá trị mới (`HH:MM:SS`), lý do, người sửa, thời điểm.
- Xem nhật ký: `GET /api/bang-cong/{attendance_id}/nhat-ky`, hoặc `GET /api/bang-cong/cong-nhan/{worker_id}/{ngay}` (trả kèm phiên, phép, nhật ký).
- `attendance.note`, `updated_by`, `updated_at` giữ thông tin lần sửa tay gần nhất. **Lượt tự động không ghi đè** các trường này.

**Test:** T17, T18 (6 trường hợp từ chối, không ghi nhật ký), T19, `ChamThuCongTest`, `ApiV2Test`. **Ví dụ:** [KB 18], [KB 19], [KB 24], [KB 25].

### 12.2. Phép / giải trình (Q21)

- **Bảng `phep`:** loại `ve_som` (cần `tu_gio`), `di_muon` (cần `den_gio`), `ra_ngoai_cong_viec` (cần `tu_gio < den_gio`), `nghi_ca_ngay`.
- **`tinh_cong`:** mặc định **có** cho `ra_ngoai_cong_viec`, **không** cho `ve_som` / `di_muon`; trên giao diện là ô "Có tính công". Cách cộng: mục 8. Mô tả phép có thêm "(tính công)", ví dụ "Về sớm từ 15:00 (tính công)".
- **Ràng buộc:**
  - lý do bắt buộc;
  - ngày ≤ hôm nay + `phep_toi_da_truoc_ngay` (30); không giới hạn quá khứ;
  - ngày nằm trong khoảng làm việc.
- **Không trùng giờ (DA7):** mỗi phép là một khoảng giờ trong ngày: nghỉ cả ngày = cả ngày; đi muộn = đầu ngày đến `den_gio`; về sớm = `tu_gio` đến hết ngày; ra ngoài = `tu_gio` đến `den_gio`. Phép mới chồng lên phép `cho_duyet` hoặc `da_duyet` khác cùng ngày của người đó → lỗi 400, ví dụ `Ngày 30/10/2026 đã có phép trùng giờ: Đi muộn đến 09:00 (đã duyệt). Chọn giờ khác, hoặc huỷ phép đó trước`.
  - Hai khoảng chỉ chạm nhau thì được: đi muộn đến 09:00 cùng ra ngoài 09:00–11:00. Hôm đó vào lúc 11:00 là đi muộn **có phép**, vì hai phép nối nhau che hết phần vắng (mục 6, 7).
  - Kiểm tra bên trong `khoa_cong_nhan`, chỉ lúc **thêm** phép. Phép đã huỷ, bị từ chối không tính. Phép cũ đã chồng nhau giữ nguyên.
- **Công tác cả ngày (DA7):** nhập phép "Ra ngoài vì công việc" theo giờ ca, ví dụ 07:00–17:00, có tích "Có tính công". Không cần quét cổng (mục 10); lúc về có đi ngang cổng ở cuối ca thì cũng không bị nhắc (mục 14.2). Ngày đó hiện "Công tác" ở bảng công ngày và tab Bảng công của trang chi tiết công nhân, hiện "CT" ở bảng công tháng và Excel.
- **Trạng thái (DA2):** `cho_duyet` → `da_duyet` hoặc `tu_choi`; `cho_duyet` hoặc `da_duyet` → `huy`.
  - Người tạo có quyền `phep.duyet` (Quản trị, Nhân sự): phép là `da_duyet` ngay, như trước DA2 (P1–P9 không đổi).
  - Người tạo chỉ có `phep.de_nghi` (Tổ trưởng, chỉ công nhân tổ mình): phép là `cho_duyet`.
  - Duyệt (`phep.duyet`: Quản trị, Ban chỉ huy, Nhân sự): lưu `nguoi_duyet`, `thoi_diem_duyet`; ngày công tính lại (ví dụ vắng thành nghỉ phép).
  - Từ chối: bắt buộc lý do (`ly_do_tu_choi`); ngày công không đổi.
  - Huỷ: người có `phep.duyet` huỷ được phép chờ duyệt và đã duyệt; tổ trưởng chỉ huỷ được phép đang chờ duyệt (403 với phép đã duyệt).
  - Duyệt hoặc từ chối phép không ở trạng thái chờ duyệt: lỗi 400 `Phép này không ở trạng thái chờ duyệt (đang là: …)`.
- **Chỉ `da_duyet` có tác dụng:** trạng thái ngày, số phút, công quy đổi, bảng công ngày, tháng, Excel, Việc cần xử lý chỉ đọc phép đã duyệt (`cham_cong.phep_cua_ngay`, `bao_cao._phep(trang_thai=da_duyet)`). Phép chờ duyệt chỉ để hiện: bảng công ngày và hộp Ngày công trả thêm trường `phep_cho_duyet`; ô vắng, đi muộn, về sớm có phép chờ duyệt vẫn là việc cần xử lý (mục 14.2).
- **Nhật ký:** mỗi bước một dòng `nhat_ky_cham_cong` (`them_phep`, `duyet_phep`, `tu_choi_phep`, `huy_phep`), phép chờ duyệt ghi thêm "(chờ duyệt)"; sau đó tính lại ngày đó nếu đã có dòng công.
- **API:** `POST /api/phep`, `POST /api/phep/{id}/huy`, `POST /api/phep/{id}/duyet`, `POST /api/phep/{id}/tu-choi` {ly_do}, `GET /api/phep?worker_id=&ngay=&tu=&den=&trang_thai=` (không gửi `trang_thai`: mọi trạng thái trừ đã huỷ).
- **Ảnh hưởng:** mục 6, 7, 8, 10.
- **Test:** P1–P9, `test_huy_phep_va_kiem_tra`, `test_bao_cao_thang_tach_co_phep_khong_phep`; DA2: Q10–Q13 trong `tests/test_phan_quyen.py` (phép chờ duyệt không tính công, duyệt thì vắng thành nghỉ phép, từ chối bắt buộc lý do, tổ trưởng không huỷ được phép đã duyệt); DA7: `PhepTrungTest`, `CongTacTest`. **Ví dụ:** [KB 33], [KB 34], [KB 35].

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
  - trạng thái ngày khác `vang`: `Ngày {dd/mm/yyyy} không phải ngày vắng (đang là: {trạng thái}), không xác nhận được`;
  - đã xác nhận: `Ngày {dd/mm/yyyy} đã được xác nhận vắng không phép`;
  - ngoài cửa sổ xét (mục 14.2): `Ngày {dd/mm/yyyy} nằm ngoài khoảng xét vắng ({từ} – {đến})`;
- thiếu cả `attendance_id` lẫn `worker_id` + `ngay`: `Cần gửi attendance_id, hoặc worker_id và ngay`.

Xác nhận được giữ lại khi ngày đổi trạng thái rồi quay về: đã xác nhận, sau đó thêm phép nghỉ cả ngày rồi huỷ phép, thì mục **không** hiện lại.

Test: `test_xac_nhan_khong_phep_roi_khoi_danh_sach`, V6, V7, V9, V11. **Ví dụ:** [KB 36].

---

## 13. Nghỉ việc / đi làm lại (Q12, Q13)

- **Cho nghỉ việc** (`POST /api/cong-nhan/{id}/nghi-viec`), làm dưới khoá theo công nhân:
  - lưu `ngay_nghi_viec` = hôm nay;
  - **đóng mọi phiên đang mở tại thời điểm thao tác** (`nguon_ra = thu_cong`, nhật ký `dong_khi_nghi_viec`);
  - xoá mẫu khuôn mặt.
- Các ngày sau ngày nghỉ việc → `ngoai_thoi_gian_lam_viec`. Ngày nghỉ việc **không** bị đưa vào Việc cần xử lý vì "về sớm" (lựa chọn C9). Ngày đó làm chưa tới nửa ca thì ngày công 0 (DA7, mục 10), công quy đổi vẫn theo phút thực tế.
- **Đi làm lại:** xoá `ngay_nghi_viec`, `ngay_vao_lam` = hôm nay, xoá thông tin đồng ý (phải đồng ý và đăng ký mặt lại).
- **So khớp mặt** (Q13): chỉ công nhân **đang làm + đã đồng ý + ≥ 3 mẫu**. Ghi nhận đồng ý thì xoá bộ nhớ đệm nhận diện.
- **Test:** T20 (đóng phiên lúc 10:00, làm 180, lượt sau `KHONG_NHAN_RA`, không có Việc cần xử lý), T21. **Ví dụ:** [KB 20].

---

## 14. Báo cáo

### 14.1. Tổng quan (`GET /api/tong-quan`)

| Con số | Định nghĩa |
|---|---|
| `so_cong_nhan` | công nhân đang làm |
| `da_vao` | công nhân có dòng công hôm nay với giờ vào |
| `dang_co_mat` | công nhân có **phiên `mo`** hôm nay |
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

Test: T24 (vào KHONG_DAT + người lạ KHONG_DAT + ra KHONG_DAT → `luot_khong_dat` = 1), `test_tong_quan_dem_luot_theo_gio_hom_nay`.

### 14.2. Việc cần xử lý (`GET /api/viec-can-xu-ly`)

Mỗi mục gồm: loại, công nhân, ngày, mô tả, `attendance_id`.
- `thieu_gio_ra`: ngày có phiên thiếu giờ ra.
- `di_muon_khong_phep`: muộn > `nguong_can_giai_trinh_phut` (15), không phép, chưa xác nhận.
- `ve_som_khong_phep`: tương tự, và **chỉ khi ca của ngày đó đã kết thúc**, không phải ngày cho nghỉ việc.
- `vang_khong_phep`: mô tả `Vắng cả ngày, chưa có phép`, `attendance_id` thường null (khác null khi mọi phiên của ngày đã bị huỷ). Vào danh sách khi **đủ cả**:
  1. trạng thái ngày do `trang_thai_ngay` tính ra (mục 10) là `vang`; hàm này đã tự loại ngày có phiên, nghỉ tuần, có phép nghỉ cả ngày, ngoài thời gian làm việc, hôm nay (`chua_vao`), tương lai (`chua_den`);
  2. ngày nằm trong cửa sổ từ `hôm nay − vang_xet_toi_da_ngay` (31) đến **hôm qua**; đặt 0 là tắt loại việc này;
  3. chưa có dòng nhật ký `xac_nhan_vang` (mục 12.3).

  Công nhân chưa đăng ký khuôn mặt vẫn xét bình thường. Công nhân xét: đang làm, cộng người nghỉ việc từ đầu cửa sổ trở đi.
- `co_mat_chua_cham_cong` (DA5a, 30/12/2026): camera phòng lab nhận ra công nhân nhưng lúc đó chưa có giờ vào. **Chỉ là lời nhắc, không phải vi phạm, không đổi công.** Mỗi công nhân mỗi ngày một mục, `attendance_id` null, mô tả `Camera phòng lab thấy lúc 08:12, chưa có giờ vào` (nhiều lần: `thấy lần đầu .., lần cuối ..`). Nguồn: dòng `su_kien_vi_pham` loại `chua_cham_cong` (`docs/GIAM_SAT_PHONG_LAB.md`).
  - Cửa sổ: từ `hôm nay − vang_xet_toi_da_ngay` đến **hôm nay** (ngày vắng thì chỉ đến hôm qua).
  - Mỗi lần thấy được bỏ ra khi có phiên chưa huỷ, vào trước khi hết ngày đó, và ra **sau** lúc bắt đầu thấy hoặc chưa có giờ ra. Mô tả chỉ kể các lần còn lại; không còn lần nào thì mục biến mất.
  - Phiên của **ngày khác** không làm mất mục, trừ phiên còn mở hoặc kéo dài qua lúc đó (ca đêm).
  - Mục vắng cùng người, cùng ngày có thêm " (camera phòng lab có thấy trong ngày)" để cán bộ không xác nhận nhầm.
  - **Nguồn thứ hai (DA7): lượt quét ở cổng** (`cham_cong.quet_cong_chua_cham_cong`). Lấy lượt `ppe_checks` đã nhận ra công nhân nhưng bị từ chối với lý do `sap_het_ca` hoặc `ngoai_gio_vao`, thời điểm từ `kết thúc ca − khong_vao_cuoi_ca_phut` đến `kết thúc ca + missing_checkout_hours` (ca mẫu: 16:30–21:00), trong cùng cửa sổ ngày.
    - Không nhắc khi ngày đó có phiên chưa huỷ đang mở (hoặc thiếu giờ ra), hoặc có giờ ra từ 16:30 trở đi. Vì vậy người quét lúc 17:00:23, cán bộ nhập giờ ra 17:00 là mục mất.
    - Cũng không nhắc khi ngày đó có phép ra ngoài công việc **đã duyệt** mà `den_gio` từ 16:30 trở đi: người đó đi công tác tới cuối ca, coi như đã có giờ cuối ca. Ví dụ công tác 07:00–17:00, hoặc làm sáng rồi công tác 13:00–17:00, quét lúc 16:45. Công tác 08:00–10:00, hoặc phép còn chờ duyệt, thì vẫn nhắc.
    - Mô tả: `Quét ở cổng lúc 17:00, chưa có giờ vào`; ngày đã có phiên: `Quét ở cổng lúc 17:00, sau giờ ra 11:30`. Có cả hai nguồn thì gộp vào một mục: `Camera phòng lab thấy lúc 08:12, quét ở cổng lúc 17:00, chưa có giờ vào`.
    - Mục vắng và mục về sớm cùng người, cùng ngày có thêm " (có quét ở cổng lúc 17:00)".
- `nghi_phep_van_di_lam` (DA7), tên "Có phép nghỉ nhưng vẫn đi làm": phép nghỉ cả ngày **đã duyệt** mà ngày đó có giờ vào, từ `hôm nay − vang_xet_toi_da_ngay` đến hôm nay. Mô tả `Có phép nghỉ cả ngày, nhưng đã vào làm lúc 07:02`, kèm `phep_id`. Công của ngày vẫn tính theo phiên, không đổi.
- `phep_cho_duyet` (DA2): mỗi phép đang chờ duyệt một mục, mô tả `<mô tả phép>. Lý do: <lý do>`, kèm `phep_id`, `nguoi_de_nghi`. Giao diện có nút Duyệt, Từ chối.
- **Phép chờ duyệt chưa có tác dụng:** ngày vắng, đi muộn, về sớm có phép chờ duyệt **vẫn** là mục cần xử lý, mô tả thêm " (có phép đang chờ duyệt)". Duyệt phép thì mục biến mất (ngày thành nghỉ phép hoặc có phép); từ chối thì mục còn nguyên, bỏ phần ghi thêm.
- **Theo vai trò (DA2):** mỗi người chỉ nhận loại việc mình xử lý được; tổ trưởng chỉ công nhân tổ mình.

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
- **Hiệu năng:** API này được gọi ở mọi trang (số trên menu), nên phiên, phép, nhật ký xác nhận của cả cửa sổ được đọc bằng các truy vấn gộp; mỗi công nhân × mỗi ngày chỉ còn tính trong bộ nhớ. Số truy vấn không tăng theo số công nhân và số ngày (V12). DA2 thêm một truy vấn phép chờ duyệt; để giữ giới hạn của V12, hai truy vấn ngày công (thiếu giờ ra; đi muộn, về sớm) gộp làm một. `selectinload` của SQLAlchemy gộp 500 khoá một lần, nên trên 500 dòng công mỗi 500 dòng thêm một truy vấn nạp phiên. DA7 thêm lượt quét ở cổng (1 truy vấn, có lượt nào thì thêm 6) và phép nghỉ vẫn đi làm (1 truy vấn), đều cố định. Thời gian đo: `docs/bao_cao/05_KIEM_THU.md` mục 6.
- Báo nhầm (Q17) chưa có.

Test: V1–V5, V8–V10, V12; DA2: Q14 (`test_q14_viec_can_xu_ly_theo_vai_tro`); DA3: H18; DA7: `NhacTuCongTest`, `QuyenVaToTest`. **Ví dụ:** [KB 36].

### 14.3. Bảng công ngày / tháng / Excel

- **Bảng công ngày** (`GET /api/bang-cong`):
  - giữ đủ các trường cũ (`gio_vao`, `gio_ra`, `di_muon_phut`, `ve_som_phut`, `so_phut_lam`, `trang_thai` cũ, `thieu_gio_ra`, `ghi_chu`);
  - thêm `attendance_id`, `trang_thai_ngay`, `ten_trang_thai`, `ngay_cong`, `cong_quy_doi`, `so_lan_ra_ngoai`, `phut_ra_ngoai`, `phut_cong_tac`, `phut_phep_tinh_cong`, các cờ, `phien` (danh sách phiên), `phep`.
  - Danh sách công nhân: đang làm, cộng thêm người có công trong ngày, cộng thêm người nghỉ việc từ ngày đó trở đi.
- **Bảng công tháng** (`GET /api/bang-cong/thang`):
  - `ngay` giữ như cũ (các ngày có dòng công), cộng các ngày `cong_tac` (DA7: thường không có dòng công);
  - **mới** `trang_thai_ngay` {ngày: mã} cho **mọi ngày** trong tháng;
  - **mới** `da_xac_nhan_vang` [các ngày]: ngày vắng đã xác nhận không phép, chỉ để hiện trên ô ngày; vẫn đếm là vắng;
  - cột tổng: `so_ngay_cong` (theo quy tắc mục 10), `tong_phut`, `so_lan_muon`, và các cột mới `so_lan_muon_khong_phep`, `so_lan_muon_co_phep`, `so_lan_ve_som_khong_phep`, `so_lan_ve_som_co_phep`, `so_ngay_nghi_phep`, `so_ngay_vang`, `so_ngay_thieu_gio_ra`, `tong_phut_ra_ngoai`, `tong_phut_cong_tac`, `tong_phut_phep_tinh_cong`, `tong_cong_quy_doi`.
- **Excel:**
  - sheet "Bang cong": giữ vị trí các cột ngày, thêm 14 cột tổng (từ "Số ngày công" tới "Công quy đổi", có "Giờ phép tính công"); ô ngày công tác ghi "CT" (DA7);
  - sheet "Chi tiet": trạng thái **bằng chữ tiếng Việt**, thêm Số phiên, Ra ngoài, Công tác, Phép tính công, Công quy đổi; ngày công tác cũng có một dòng (DA7);
  - tô màu ô và ô vắng (Q20) chưa làm.
- **Test:** T25, P6, `test_bao_cao_thang_tach_co_phep_khong_phep`, `test_bang_cong_thang_va_excel`, `BangThangTest` (DA7). **Ví dụ:** [KB 28].

---

## 15. Ràng buộc dữ liệu và đồng thời (Q15)

- **Ràng buộc trong CSDL:**
  - `attendance` duy nhất `(worker_id, work_date, shift_id)`;
  - `attendance_segments` không có ràng buộc duy nhất, việc "mỗi ngày tối đa một phiên mở" được bảo đảm bằng khoá;
  - khoá ngoại: phiên → dòng công (xoá theo), → lượt (rỗng khi xoá lượt); nhật ký → dòng công / phiên / phép (rỗng khi xoá).
- **Khoá theo công nhân** (`khoa_cong_nhan`), bao quanh mọi lượt của người đã nhận ra, mọi thao tác chấm tay, phép, nghỉ việc và tác vụ nền:
  1. commit giao dịch cũ;
  2. khoá trong tiến trình (`RLock` theo công nhân);
  3. `expire_all()` (session dùng `expire_on_commit=False` nên phải đọc lại);
  4. `SELECT id FROM workers WHERE id = ? FOR UPDATE` (MariaDB / PostgreSQL; SQLite bỏ qua);
  5. lỗi → rollback.

  Mọi lần đọc trong giao dịch diễn ra **sau** khi đã giữ khoá, nên MariaDB (REPEATABLE READ) thấy dữ liệu mới nhất.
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
| `attendance.missing_checkout_hours` | 4 | settings.yaml | hạn thiếu giờ ra (9); giờ muộn nhất của lời nhắc quét cổng (14.2) |
| `attendance.quet_thieu_gio_ra_phut` | 5 | settings.yaml | chu kỳ tác vụ nền (9) |
| `attendance.timezone` | Asia/Ho_Chi_Minh | settings.yaml | ngày công (4) |
| `attendance.ngay_nghi_tuan` | [chu_nhat] | settings.yaml | trạng thái `nghi_tuan` (10, 11) |
| `attendance.dung_sai_phep_phut` | 15 | settings.yaml | phép về sớm / đi muộn, lời nhắc lúc ra (6, 7) |
| `attendance.nguong_can_giai_trinh_phut` | 15 | settings.yaml | Việc cần xử lý, lời nhắc lúc ra (7, 14) |
| `attendance.phep_toi_da_truoc_ngay` | 30 | settings.yaml | tạo phép trước (12.2) |
| `attendance.vang_xet_toi_da_ngay` | 31 (0 = tắt) | settings.yaml | cửa sổ xét "Vắng chưa có phép" (12.3, 14.2), các lời nhắc và "Có phép nghỉ nhưng vẫn đi làm" (14.2) |
| `attendance.khong_vao_cuoi_ca_phut` (DA7) | 30 (0 = tắt; số nguyên 0–240) | settings.yaml | không tự ghi VÀO ở cuối ca, lời nhắc quét cổng (3.2, 14.2) |
| `attendance.nguong_ngay_cong` (DA7) | 0,5 (0 = như trước DA7; từ 0 đến 1) | settings.yaml | ngày công, trạng thái `cong_tac` (10) |
| `attendance.default_shift.*` (gồm `phut_chong_trung` 10) | 07:00–17:00, nghỉ 11:30 / 60, ân hạn 5, vào sớm 60, chống trùng 10 | settings.yaml | chỉ khi `seed_demo.py` tạo ca |
| `shifts.*` | như trên | CSDL, trang Cấu hình ca | mọi phép tính; được **chép vào dòng công** lúc tạo |
| `shifts.phut_chong_trung` | 10 (sửa 1–120) | CSDL, `PATCH /api/ca-lam` | chống trùng (3.5) |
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

**Test cũ không xét loại việc mới:** `app_helpers.SETTINGS` đặt `vang_xet_toi_da_ngay = 0`, vì công nhân trong test vào làm từ 01/01/2026 nên ngày nào cũng là ngày vắng. Khi đặt 31, đúng 9 test cũ so danh sách chính xác sẽ khác kết quả, và phần khác chỉ là các mục `vang_khong_phep` thêm vào (đã chạy kiểm tra ngày 02/11/2026). Thân các test cũ không sửa. Kịch bản 1–35 của `scripts/kich_ban_cham_cong.py` cũng đặt 0; kịch bản 36 dùng giá trị của `settings.yaml`.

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
| 7 | Qua nửa đêm, ca qua đêm | **Đã chặn** (ngoài cửa sổ không ghi); ca đêm vẫn chưa có | T15, [KB 22] |
| 8 | Ngoài ca vẫn ghi, muộn vô lý | **Đã sửa** (Q3) | T6, [KB 13] |
| 9 | Thiếu giờ ra vẫn tính ngày công | **Đã sửa** (Q9) | T14, [KB 12] |
| 10 | "Lượt không đạt" đếm sai | **Đã sửa** (Q14) | T24, [KB 28] |
| 11 | Không có tăng ca, lễ, vắng ở backend | **Một phần**: vắng, nghỉ tuần, nghỉ phép ở backend (Q10, Q21). Lễ (Q18) và tăng ca chưa | T25, P6, [KB 8], [KB 21] |
| 12 | Nghỉ việc khi đang có mặt | **Đã sửa** (Q12) | T20, [KB 20] |
| 13 | Sửa ca đổi số liệu | **Đã sửa** phần chép giờ ca (một phần Q19) | [KB 27] |
| 14 | Ghi đồng thời | **Đã sửa** (Q15) | T22, T22b (MariaDB) |
| 15 | NHIEU_NGUOI / KHONG_CO_NGUOI chặn lượt RA | **Một phần**: KHONG_CO_NGUOI ghi ra được; NHIEU_NGUOI vẫn chặn (theo Q4) | T16 |
| 16 | Làm tròn, mốc | **Đã chốt** (Q6, Q7): làm tròn lên, so sánh tới giây | T3 |
| 17 | Minh chứng lệch | **Một phần**: ảnh ghi sau commit; mỗi phiên có `vao_check_id` / `ra_check_id` | T23 |
| 18 | Excel | **Một phần**: chữ tiếng Việt, cột mới (Q21). Màu ô (Q20) chưa | [KB 28] |
| 19 | Thời điểm lượt | **Đã sửa** (Q16) | T23 |
| 20 | Cột thừa `is_overnight` / `is_overtime` | **Chưa** | — |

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
| N8 | Chưa có: Q17, Q18, Q19 ("từ ngày mai"), Q20, tăng ca, ca đêm, chống giả mạo | — | — | Đợt 2 / đồ án |
| N9 | (DA7) Phép đi muộn và phép công tác **nối nhau** không cộng dồn: phép đi muộn đến 09:00, công tác 09:00–11:00, đến lúc 11:00 thì ngày vẫn là "Đi muộn" không phép. Mỗi loại phép xét riêng | Thấp | mục 6 | **Đã sửa 02/01/2027 (DA7 bước 1):** trừ cả phép đi muộn, về sớm khỏi phần vắng rồi mới so với 15 phút (mục 6, 7) |
| N10 | (DA7) Tab "Bảng công 30 ngày" ở trang chi tiết công nhân chỉ liệt kê ngày có dòng công, nên **không có ngày công tác**. Bảng công ngày, bảng công tháng, Excel có đủ | Thấp | — | **Đã sửa 02/01/2027 (DA7 bước 1):** tab liệt kê thêm ngày công tác (`bao_cao.bang_cong_gan_day`); ngày vắng, ngày chỉ có phép nghỉ vẫn không liệt kê |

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

```
Ca: Ca hành chính 07:00–17:00, nghỉ 11:30 (60 phút), ân hạn 5 phút, cho vào sớm 60 phút, chống quét trùng 10 phút | missing_checkout_hours 4 | nghỉ tuần ['chu_nhat'] | Asia/Ho_Chi_Minh
Ngày chính: 02/11/2026 (Thứ Hai). Cột: [thời điểm] người đứng trước camera | kết quả bảo hộ | kết quả nhận diện | hướng | hành động | màu + câu trên màn hình cổng; ↳ = dòng công sau lượt.
Trạng thái ngày: dang_lam = Đang làm, thieu_gio_ra = Thiếu giờ ra, du_cong = Đủ công, di_muon = Đi muộn, ve_som = Về sớm, di_muon_ve_som = Đi muộn, về sớm, di_muon_co_phep = Đi muộn có phép, ve_som_co_phep = Về sớm có phép, chua_vao = Chưa vào, vang = Vắng, nghi_tuan = Nghỉ tuần, chua_den = Chưa đến, ngoai_thoi_gian_lam_viec = Ngoài thời gian làm việc, nghi_phep = Nghỉ phép, cong_tac = Công tác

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
  ! GHI CHÚ: 02/09 (Quốc khánh) vẫn tính như ngày thường: chưa có bảng ngày lễ (Q18, đợt 2). Chủ nhật có cờ 'làm ngày nghỉ'.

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
  → EXCEL sheet 'Bang cong': 47 cột = Mã, Họ tên, Tổ đội, 1..30, Số ngày công, Tổng giờ làm, Số lần đi muộn, Muộn không phép, Muộn có phép, Về sớm không phép, Về sớm có phép, Ngày nghỉ phép, Ngày vắng, Ngày thiếu giờ ra, Giờ ra ngoài, Giờ công tác, Giờ phép tính công, Công quy đổi
    CN001: ngày 1–4 = [None, '9:00', '0:00', '2:00'] | tổng = [1, '11:00', 0, 0, 0, 1, 0, 0, 0, 1, '0:00', '0:00', '0:00', 1.22]
    CN002: ngày 1–4 = [None, '8:40', '9:00', '0:00'] | tổng = [2, '17:40', 2, 2, 0, 0, 0, 0, 0, 0, '0:00', '0:00', '0:00', 1.96]
    CN003: ngày 1–4 = [None, None, None, None] | tổng = [0, '0:00', 0, 0, 0, 0, 0, 0, 1, 0, '0:00', '0:00', '0:00', 0]
  → EXCEL sheet 'Chi tiet': cột ['Ngày', 'Mã', 'Họ tên', 'Tổ đội', 'Giờ vào', 'Giờ ra', 'Đi muộn (phút)', 'Về sớm (phút)', 'Số giờ làm', 'Trạng thái', 'Số phiên', 'Ra ngoài (phút)', 'Công tác (phút)', 'Phép tính công (phút)', 'Công quy đổi', 'Ghi chú']
    ['02/11/2026', 'CN001', 'Nguyễn Văn An', None, '07:00', '17:00', 0, 0, '9:00', 'Đủ công', 1, 0, 0, 0, 1]
    ['03/11/2026', 'CN001', 'Nguyễn Văn An', None, '07:00', None, 0, 0, '0:00', 'Thiếu giờ ra', 1, 0, 0, 0, 0]
    ['04/11/2026', 'CN001', 'Nguyễn Văn An', None, '07:00', '09:00', 0, 480, '2:00', 'Về sớm', 1, 0, 0, 0, 0.22]
    ['02/11/2026', 'CN002', 'Trần Thị Bình', None, '07:20', '17:00', 20, 0, '8:40', 'Đi muộn', 1, 0, 0, 0, 0.96]
    ['03/11/2026', 'CN002', 'Trần Thị Bình', None, '07:00', '17:00', 0, 0, '9:00', 'Đủ công', 1, 0, 0, 0, 1]
    ['04/11/2026', 'CN002', 'Trần Thị Bình', None, '07:07', None, 7, 0, '0:00', 'Đang làm', 1, 0, 0, 0, 0]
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
```
