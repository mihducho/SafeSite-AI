## Kế hoạch đã duyệt 02/01/2027

DA7 làm theo 5 bước dưới đây, thay cho cách chia hai phần A, B. **Chỗ nào khác phần A, phần B cũ thì theo mục này.**

**Bước 1. Sửa các chỗ tính công chưa chặt** (không migration, không thêm ca, không thêm tăng ca):
1. Không tự ghi giờ vào trong 30 phút cuối ca; lượt quét đó thành lời nhắc ở Việc cần xử lý.
2. Ngày công chỉ tính khi làm từ nửa ca.
3. Công tác không qua cổng: trạng thái mới "Công tác".
4. Phép trùng giờ bị từ chối; loại việc mới "Có phép nghỉ nhưng vẫn đi làm".
5. Cổng không lưu ảnh liên tục ngoài giờ.

Quy tắc đầy đủ: các chỗ ghi "DA7" trong `docs/LOGIC_CHAM_CONG.md`. Test: `tests/test_da7_buoc1.py`.

**Bước 2. Lõi (migration `0007`):**
- Nhiều ca, phân ca, ca đêm, phút làm đêm, ngày lễ, ngày ngừng việc do mưa bão cho một tổ hoặc cả công trường.
- Lưu lịch sử tổ và các đợt làm việc của công nhân, để đổi tổ không kéo công cũ sang tổ mới, đi làm lại không làm mất ngày vắng cũ và vẫn chấm bù được đợt trước.
- Lưu ngày nghỉ tuần theo từng ngày công.
- Những chỗ prompt cũ chưa nói:
  - mọi nơi tìm công theo `ca_mac_dinh(db).id` phải tìm theo công nhân và ngày;
  - chấm tay và phép của ca đêm phải nhận giờ sáng hôm sau;
  - qua nửa đêm, ca đêm chưa hết thì chưa được tính vắng;
  - "Đang có mặt" phải gồm người làm ca đêm của hôm trước.
- Ngày lễ dương lịch tự tạo: 01/01, 30/04, 01/05, 27/07, 02/09, 24/11. Tết, Giỗ Tổ và ngày nghỉ thứ hai của Quốc khánh nhập tay. **27/07 và 24/11 là ngày mới, phải đối chiếu văn bản luật trước khi đưa vào báo cáo.**

**Bước 2 đã làm ngày 02/01/2027, đã duyệt 02/01/2027.** Prompt của bước 2 có những chỗ khác mục trên hoặc khác phần A, phần B cũ. Các chỗ đó theo cột "Nay":

| Chỗ khác | Kế hoạch trên hoặc phần A, B cũ | Nay |
|---|---|---|
| Phạm vi | phần A gồm cả API, trang web, cột Excel | bước 2 chỉ có bảng, tính công, hàm nghiệp vụ, số liệu JSON, chữ và màu của trạng thái mới; phần còn lại ở bước 3 |
| `attendance.phut_tang_ca` | thêm ở `0007` | thêm ở `0008` (bước 4) |
| Khoá duy nhất của `attendance` | giữ (công nhân, ngày, ca) | (công nhân, ngày): một người một ngày một dòng |
| `is_overnight` | bắt buộc bật cho ca qua đêm | hệ thống tự đặt; khi tính thì suy từ giờ, không dựa vào cờ |
| Lịch sử tổ, đợt làm việc | lưu lịch sử | `lich_su_to`, `dot_lam_viec` chỉ giữ các đợt đã qua; đợt hiện tại vẫn ở `workers` |
| Giờ ra ở cổng | phiên mở, chưa quá hết ca + `missing_checkout_hours` | thêm: còn trong cùng ngày lịch với ngày công thì vẫn là giờ ra, như trước |
| Hai ca cùng nhận giờ vào | lấy ca bắt đầu gần nhất về phía sau | lấy ca có giờ vào gần lượt quét nhất, trước hay sau đều được |
| Giờ nhập tay và giờ của phép ca đêm | "phải nhận giờ sáng hôm sau" | giờ trước điểm giữa của khoảng trống giữa hai ca là của hôm sau |
| Trạng thái ngày không có phiên | thêm `nghi_le` | thêm cả `ngung_viec`, xét sau công tác, trước "chưa đến" |
| Phân ca cho ngày đã có phiên | từ chối khi làm đổi số liệu | ca đổi là từ chối cả lệnh, nêu rõ người và ngày |
| Ngưng dùng ca | từ chối khi ca đã phân cho ngày tương lai | từ chối cả khi phân cho hôm nay, khi là ca mặc định của tổ, khi là ca cuối cùng |
| Sửa giờ của ca | chép lại cho các dòng hôm nay | chép lại cả dòng ca đêm hôm qua chưa hết ca, và chép cả ngày nghỉ tuần |
| Ngày lễ dương lịch | trong `scripts/khoi_tao_danh_muc.py`, bốn ngày | script riêng `scripts/khoi_tao_ngay_le.py`, có thêm 24/11 (từ 2026) và 27/07 (từ 2027) |
| Kỳ vọng của test cũ (CA1) | không sửa | sửa hai con số đếm truy vấn (`tests/test_da7_buoc1.py`, `tests/test_co_mat_chua_cham_cong.py`) và một dòng kiểm khoá của `attendance` (`tests/test_migrations.py`, chủ dự án đã duyệt) |

Ba việc cần API nên làm ở bước 3: CA13 trả mã 400, CA14 (tổ trưởng phân ca tổ khác bị từ chối), cột Excel của CA15.

Test: `tests/test_da7_buoc2.py`, 90 test. Số trong tên test là số tình huống dưới đây. Ca đêm mẫu: 22:00–06:00, nghỉ 02:00 trong 60 phút.

1. Vào 21:55 ngày 10, ra 06:02 ngày 11: công ngày 10, làm 420 phút, đêm 420 phút, không muộn, không về sớm.
2. Vào 22:20: muộn 20 phút. Ra 05:00: về sớm 60 phút, ghi vào ngày 10.
3. Quên ra: tới 10:00 chưa bị, sau 10:00 thành thiếu giờ ra của ngày 10; 21:30 ngày 11 vẫn vào ca mới được.
4. Đêm ngày 10, sáng ngày 11 (06:00–14:00): quét 05:30 là giờ vào của ngày 11, quét 04:30 là của ngày 10.
5. Ra 06:02, ngày 11 làm ca 07:00: quét 06:05 là trùng, quét 06:30 là giờ vào của ngày 11.
6. Quét 03:00, hôm trước làm ca ngày: ngoài giờ vào.
7. Ca 14:00–22:30: 30 phút làm đêm.
8. 02:00 ngày 11, ca đêm ngày 10 chưa quét: "chưa vào", không có ở Việc cần xử lý; sau 06:00 mới là vắng.
9. 02:00 đang làm ca đêm: có trong "Đang có mặt".
10. Chấm tay vào 22:10 ra 06:05; phép về sớm từ 03:00; phép ra ngoài 23:00–01:00; hai phép trùng giờ qua nửa đêm bị từ chối.
11. Quét 05:40 không có phiên: lời nhắc thuộc ngày 10.
12. Thứ tự chọn ca: phân ca, ca của tổ, ca mặc định. Hai ca khác nhau cùng hiện đủ trong bảng công.
13. Lễ không đi làm, lễ có đi làm, lễ trùng Chủ nhật. Ngừng việc một tổ, cả công trường, người đã vào rồi về.
14. Đổi tổ giữa tháng: bảng tổ cũ, bảng tổ mới, không lọc; tổ trưởng xem ngày cũ.
15. Nghỉ việc rồi đi làm lại: ngày vắng cũ còn nguyên, chấm bù đợt cũ được.
16. Đổi ngày nghỉ tuần: dòng công cũ không đổi cờ.
17. Mọi trường hợp bị từ chối khi lưu ca, phân ca, thêm lễ, thêm ngừng việc.
18. Số truy vấn không tăng theo số người hay số ngày.
19. Migration lên và xuống trên SQLite và MariaDB; số liệu cũ giữ nguyên; có cặp trùng thì dừng, chưa đổi gì.

**Bước 3. API và trang web:** ca, phân ca, ngày lễ, ngừng việc; phép từ ngày đến ngày; chấm bù cả tổ một lần; cảnh báo khi hai ca cách nhau dưới 12 giờ.
- Ngưng ca mặc định của hệ thống: trang web phải hỏi lại trước khi ngưng, nêu rõ tên và giờ của ca sẽ thay (ca đang dùng có id nhỏ nhất kế tiếp; điểm N13 trong `docs/LOGIC_CHAM_CONG.md`).

**Bước 3 đã làm ngày 02/01/2027, chờ soát.** Không có migration. Prompt của bước 3 có những chỗ khác mục trên hoặc khác phần A.5 cũ. Các chỗ đó theo cột "Nay":

| Chỗ khác | Kế hoạch trên hoặc phần A.5 cũ | Nay |
|---|---|---|
| Xoá phân ca | `DELETE /api/phan-ca` | `POST /api/phan-ca/xoa`, vì lệnh có danh sách người và khoảng ngày |
| Ngưng, dùng lại ca | không nói API | `POST /api/ca/{id}/ngung` kèm `ca_thay_id`, `POST /api/ca/{id}/dung-lai` |
| Ca mặc định hệ thống | chọn được ở trang Cấu hình ca | không chọn; vẫn là ca đang dùng có id nhỏ nhất, trên web gọi là "Ca chung" |
| Cách phân ca trên web | chọn nhiều ô rồi gán ca | tích chọn người, chọn ca và khoảng ngày, xem trước số ngày và cảnh báo rồi mới ghi; bấm một ô để đổi một ngày |
| Tổ trưởng phân ca | chỉ tổ mình | chỉ tổ mình và chỉ từ hôm nay trở đi |
| Trang ngày lễ | trang "Ngày lễ" trong Cài đặt | trang "Lễ, ngừng việc" trong nhóm Chấm công, hai thẻ |
| Ngày ngừng việc | chưa nói ai nhập | người có `cham_cong.sua` (nhân sự, quản trị) |
| Ngày lễ dương lịch | chạy script | thêm nút "Thêm các ngày cố định" trên web, có gợi ý nghỉ bù và nhắc ngày còn thiếu; script vẫn dùng được |
| Phép từ ngày đến ngày | chưa nói cách lưu | mỗi ngày một dòng phép; "một đợt" nhận ra bằng các cột có sẵn, không thêm cột |
| Chấm bù cả tổ | cả tổ một lần | tối đa 100 người tuỳ chọn; thêm giờ vào, giờ ra hoặc chỉ nhập giờ ra; một người lỗi thì không ghi cho ai |
| Cột Ca, Làm đêm của Excel | chưa nói ở sheet nào | cột Ca, Làm đêm (phút), Ngày lễ ở "Chi tiet"; "Bang cong" thêm bốn cột tổng và ký hiệu L, N, P, CT |
| Màn hình cổng khi ngoài giờ vào | nói đúng giờ ca của người đó | câu chính giữ nguyên, thêm dòng phụ "Ca hôm nay: …", chỉ hiện chữ, không đọc |
| Lượt không có ảnh | chưa có trong kế hoạch | web nói lượt nào đã có ảnh, tính lúc đọc |

Test: `tests/test_da7_buoc3.py`, 58 test, số trong tên test là số tình huống dưới đây; giao diện: `frontend/tests/ca_lam.spec.js`, 12 bài.

1. Quyền: sáu vai trò × mọi API mới.
2. Thêm, sửa ca qua đêm; trùng tên, nghỉ ngoài giờ ca bị từ chối; `PATCH /api/ca-lam` vẫn từ chối ca qua đêm.
3. Ngưng ca chung: thiếu hoặc sai ca thay vào thì từ chối, không đổi gì; đúng thì ngưng.
4. Ngưng ca đang là ca của tổ hoặc đã phân cho ngày tới: từ chối. Dùng lại ca.
5. Ca của tổ: đặt, bỏ; ca hôm nay của công nhân đúng nguồn (phân ca, ca của tổ, ca chung).
6. Chuyển tổ từ ngày: bảng công tổ cũ, tổ mới đúng theo ngày; ngày sai bị từ chối.
7. CA13: phân ca cho ngày đã có công theo ca khác: 400, nêu người và ngày, không ai được phân.
8. CA14: tổ trưởng phân ca, bỏ phân ca của tổ khác, lệnh trộn hai tổ, ngày hôm qua: 403; tổ mình từ hôm nay: được.
9. Xem trước: không ghi dòng nào, không có nhật ký; số ngày bằng lúc ghi thật.
10. Nghỉ dưới 12 giờ: 11 giờ 59 có cảnh báo, đúng 12 giờ không; xét cả ngày liền trước và liền sau; qua ngày nghỉ hoặc cùng một ca thì không.
11. Cảnh báo ghi đè phân ca cũ, cảnh báo phép theo giờ.
12. Lưới phân ca: nguồn ca, ngày khoá, ngày ở tổ khác không lộ ca; số truy vấn không tăng theo số người, số ngày.
13. Ngày lễ: thêm một khoảng, trùng một ngày thì không thêm ngày nào; tạo sẵn hai lần; 30/04/2028 gợi ý bù 02/05/2028, thêm xong thì hết gợi ý; các ngày còn thiếu.
14. Ngừng việc: cả công trường, một tổ, trùng ngày; tổ trưởng: 403.
15. Phép nhiều ngày: bỏ Chủ nhật và ngày lễ; trùng một ngày thì không tạo ngày nào; quá 31 ngày, quá hạn báo trước, toàn ngày nghỉ: 400.
16. Tổ trưởng xin 5 ngày: một mục ở Việc cần xử lý; duyệt, từ chối, huỷ cả đợt; một phép sai trạng thái thì không đổi phép nào; lẫn hai công nhân: 400.
17. Chấm bù nhiều người: thêm phiên, đóng phiên, ca đêm; một người lỗi thì không ghi cho ai, lỗi nêu đủ người.
18. "(hôm sau)" trong ngày công, phép, phiên của ca đêm; ca ngày không có.
19. CA15, Excel: L, N, P, CT, vắng để trống, cột mới đúng số, 14 cột cuối giữ nguyên, số truy vấn không tăng.
20. Ảnh trùng lượt: trong 10 phút có, đúng 10 phút không, khác người, khác lý do, lượt không nhận ra thì không; danh sách thêm nhiều nhất một truy vấn.
21. Màn hình cổng: dòng phụ đúng ca của người đó, cả ca ngày và ca đêm; câu chính không đổi.

**Bước 4. Tăng ca (migration `0008`):** như phần B. Thêm: có tăng ca đã duyệt thì hạn "thiếu giờ ra" tính từ lúc hết tăng ca.

**Bước 5. Chốt bảng công tháng, đóng DA7:**
- Nhân sự hoặc quản trị chốt tháng đã qua, lưu bản sao số liệu. Chốt rồi không sửa công, phép của tháng đó. Chỉ quản trị mở lại, bắt buộc lý do, có nhật ký. Trước khi chốt liệt kê việc còn sót.
- Dữ liệu demo, tài liệu, đóng DA7.

**Không làm:** tính lương, đếm ngày phép năm, chế độ ốm đau.

> Ghi chú lúc làm bước 1: kịch bản 5, 20, 25, 28, 30 của `scripts/kich_ban_cham_cong.py` đã đổi kết quả. Từ bước 2, chỗ nào phần A yêu cầu "36 kịch bản giống hệt" thì so với `docs/bao_cao/ket_qua_goc/kich_ban_cham_cong_ket_qua_da7_b1.txt`, không so với bản cũ.
>
> Ghi chú lúc làm bước 2: script có thêm kịch bản 37 đến 44 (ca đêm, lễ, ngừng việc, đổi tổ), 36 kịch bản cũ không đổi kết quả. Từ bước 3 so với `docs/bao_cao/ket_qua_goc/kich_ban_cham_cong_ket_qua_da7_b2.txt`; kịch bản 23 có số ngẫu nhiên, mỗi lần chạy một khác.
>
> Ghi chú lúc làm bước 3: so với `…_da7_b2.txt`, chỉ kịch bản 28 khác, và chỉ ở phần in Excel: thêm bốn cột tổng, ba cột chi tiết và dòng chú thích ký hiệu; mọi cột cũ giữ nguyên số. Chưa ghi tệp kết quả mới vào `docs/bao_cao` (để tới DA8), nên bước 4 vẫn so với `…_da7_b2.txt`, trừ phần in Excel của kịch bản 28.

---

**DA7: nhiều ca, phân ca, ca qua đêm, ngày lễ, tăng ca theo giới hạn luật.** Hiện hệ thống chỉ có **một ca** (`ca_mac_dinh`), chưa có ca đêm, ngày lễ, tăng ca (`docs/LOGIC_CHAM_CONG.md` mục 5, 11, điểm N8). Công trường thật làm theo ca, có đổ bê tông ban đêm, có tăng ca; luật giới hạn số giờ tăng ca. Đây là phần nghiệp vụ chấm công chuyên sâu.

Giai đoạn này đụng vào **lõi tính công** đang chạy đúng với 350 test và 36 kịch bản. Làm **hai phần, dừng giữa hai phần**:
- **Phần A:** nhiều ca, phân ca, ca qua đêm, làm đêm, ngày lễ.
- **Phần B:** đăng ký, duyệt tăng ca và tính phút tăng ca.

**Quy tắc làm việc (bắt buộc):**
- Đọc kỹ `docs/LOGIC_CHAM_CONG.md` (toàn bộ, nhất là mục 2–11, 14, 15, 16, 18), `DE_TAI_DO_AN.md` mục 5, 6.5, 7, 8; code `app/services/{cham_cong,tinh_cong,bao_cao,phep}.py`, `app/models.py`, `scripts/kich_ban_cham_cong.py`, `tests/test_cham_cong*.py`, `tests/test_vang_chua_phep.py`, các trang Cấu hình ca, Bảng công ngày / tháng.
- **Hồi quy là rủi ro lớn nhất.** Công nhân chỉ có ca mặc định, không có ca đêm, không có ngày lễ, không có tăng ca thì **mọi con số phải giống hệt trước**: toàn bộ test cũ (T1–T25, P1–P9, V1–V12…) OK trên SQLite và MariaDB, **không sửa kỳ vọng**; `scripts/kich_ban_cham_cong.py` chạy ra kết quả giống phụ lục của `LOGIC_CHAM_CONG.md` (so tự động, mục A.6).
- Trạng thái ngày vẫn do **một hàm duy nhất** (`trang_thai_ngay`) tính; giao diện không tự suy ra.
- Mọi phép tính giờ dùng **mốc ngày-giờ tuyệt đối** theo giờ Việt Nam; so sánh tới giây; quy tắc làm tròn giữ như cũ.
- Đổi CSDL bằng Alembic, có `downgrade`; sao lưu CSDL thật trước khi `upgrade`.
- Hệ thống **không tính tiền** tăng ca, làm đêm, ngày lễ; chỉ xuất số phút.
- Chỉ một mình bạn sửa `frontend/`. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

---

## PHẦN A. Nhiều ca, phân ca, ca qua đêm, ngày lễ

### A.1. CSDL (migration `0007_ca_lam`)
- `shifts`: thêm `dang_dung` (mặc định true); `is_overnight` dùng thật (ca có giờ kết thúc ≤ giờ bắt đầu bắt buộc bật cờ này).
- `teams`: thêm `ca_mac_dinh_id` (NULL được).
- `phan_ca` (mới): `id`, `worker_id`, `ngay`, `shift_id`, `nguoi_tao`, `tao_luc`; **duy nhất (`worker_id`, `ngay`)**.
- `ngay_le` (mới): `id`, `ngay` (duy nhất), `ten`.
- `attendance`: thêm `phut_lam_dem`, `phut_tang_ca` (mặc định 0; `phut_tang_ca` dùng ở phần B).

### A.2. Ca của một ngày (`app/services/ca.py`)
1. `ca_cua_ngay(worker, ngay)` theo thứ tự `DE_TAI_DO_AN.md` mục 6.5: `phan_ca` → ca mặc định của tổ → ca `dang_dung` có id nhỏ nhất. Bản theo lô cho bảng công (truy vấn gộp).
2. **Khoảng ca tuyệt đối** của (công nhân, ngày công): bắt đầu = ngày + giờ bắt đầu; kết thúc = ngày + giờ kết thúc, **cộng 1 ngày nếu ca qua đêm**; giờ nghỉ giữa ca cũng quy ra mốc tuyệt đối (có thể sau nửa đêm).
3. Khi tạo dòng `attendance`, chép giờ ca như hiện nay (lựa chọn C12) và `shift_id` là ca của ngày đó.

### A.3. Xác định ngày công và hướng của một lượt ở thời điểm t
Viết thành **hàm thuần**, có bảng test riêng:
1. **RA:** công nhân có phiên `mo` mà `t` chưa quá kết thúc ca của ngày công phiên đó + `missing_checkout_hours` → lượt là RA của phiên đó (dù `t` đã sang ngày lịch khác). Thay cho quy tắc cũ "phiên mở trong ngày công của lượt".
2. **VÀO:** xét các ca ứng viên: ca của ngày lịch của `t`, và ca của **ngày hôm trước** nếu là ca qua đêm. Chọn ca có cửa sổ vào `[bắt đầu − cho vào sớm, kết thúc]` chứa `t`; ngày công = ngày bắt đầu của ca đó. Hai cửa sổ cùng chứa `t` thì chọn ca **bắt đầu gần `t` nhất** về phía sau, ghi vào báo cáo cách chọn. Không cửa sổ nào chứa `t` → `ngoai_gio_vao` như cũ.
3. **Chống trùng:** mốc là lần ghi công gần nhất của công nhân, **kể cả của ngày công trước** (ca đêm ra lúc sáng sớm), không chỉ trong ngày công của lượt. Tránh trường hợp vừa ra ca đêm lúc 06:02 đã bị mở phiên ca ngày lúc 06:05 (điểm N1).
4. Với ca thường không qua đêm, kết quả phải **trùng** quy tắc cũ (mục 3–4 của `LOGIC_CHAM_CONG.md`).

### A.4. Tính công
1. Muộn, về sớm, phút làm, ra ngoài, công tác, công quy đổi, thiếu giờ ra, Việc cần xử lý: dùng khoảng ca tuyệt đối của ngày công. Phút chuẩn = độ dài ca − nghỉ.
2. **`phut_lam_dem`** = phần phút làm (đã tính như mục 8 của `LOGIC_CHAM_CONG.md`) nằm trong các khung `lam_dem.tu`–`lam_dem.den` (22:00–06:00, khung có thể vắt qua nửa đêm). Làm tròn xuống như phút làm.
3. **Ngày lễ:** thứ tự xét ngày không có phiên (lựa chọn C5) thêm `nghi_le` **ngay sau** `ngoai_thoi_gian_lam_viec`; ngày lễ có phiên thì tính bình thường, cờ `lam_ngay_le`. Ngày công của `nghi_le` là 0 như nghỉ tuần (hệ thống không tính lương). Việc cần xử lý không coi ngày lễ là vắng.
4. Ca qua đêm và ngày lễ: ngày công là **ngày bắt đầu ca**, nên ca đêm bắt đầu tối 31/12 thuộc ngày 31/12.

### A.5. Nghiệp vụ, API, giao diện
1. API (quyền theo `DE_TAI_DO_AN.md` mục 5): `GET/POST /api/ca`, `PATCH /api/ca/{id}` (giữ `GET/PATCH /api/ca-lam` cũ cho ca mặc định, để giao diện cũ và test cũ chạy); `GET /api/phan-ca?tu=&den=&to_doi=`, `POST /api/phan-ca` (nhiều công nhân × khoảng ngày × ca, có tuỳ chọn bỏ ngày nghỉ tuần), `DELETE /api/phan-ca` (theo công nhân và ngày); `GET/POST/DELETE /api/ngay-le`. Tổ trưởng chỉ phân ca tổ mình.
2. Kiểm tra (400, câu tiếng Việt): ca qua đêm mà giờ nghỉ nằm ngoài khoảng ca; phân ca cho ngày **đã có phiên** mà ca mới làm đổi số liệu ngày đó → từ chối, nêu rõ "ngày đã có công, huỷ phiên hoặc giữ ca cũ"; phân ca ngoài khoảng làm việc của công nhân; tắt ca đang được phân cho ngày tương lai.
3. Sửa giờ của một ca: như hiện nay, chép lại cho các dòng **hôm nay** dùng ca đó; ngày cũ giữ nguyên.
4. `scripts/khoi_tao_danh_muc.py` thêm ngày lễ **dương lịch cố định** của năm hiện tại và năm sau: 01/01, 30/04, 01/05, 02/09. Ngày lễ âm lịch (Tết Nguyên đán, Giỗ Tổ Hùng Vương) và ngày nghỉ liền kề 02/09 do quản trị nhập theo thông báo hằng năm; trang Ngày lễ ghi nhắc điều này.
5. Giao diện:
   - **Cấu hình ca**: danh sách nhiều ca (thanh minh hoạ ca, ca qua đêm vẽ vắt qua nửa đêm), thêm, sửa, ngưng dùng; chọn ca mặc định hệ thống;
   - **Tổ đội**: chọn ca mặc định của tổ;
   - trang mới **Phân ca** (`/phan-ca`): lưới theo tuần, hàng là công nhân (lọc tổ), cột là ngày, ô là tên ca (màu theo ca); chọn nhiều ô rồi gán ca; ô có công rồi thì khoá;
   - trang **Ngày lễ** (trong Cài đặt);
   - Bảng công ngày / tháng, Excel: cột **Ca**, **Làm đêm (giờ)**; trạng thái "Nghỉ lễ", cờ "Làm ngày lễ"; màn hình cổng nói đúng giờ ca của người đó khi từ chối ngoài giờ vào.

### A.6. Test bắt buộc phần A

| Mã | Tình huống | Mong đợi |
|---|---|---|
| CA1 | Toàn bộ test cũ | OK, không sửa kỳ vọng |
| CA2 | `kich_ban_cham_cong.py` | Kết quả 36 kịch bản trùng phụ lục cũ (so tự động bằng script) |
| CA3 | Thứ tự chọn ca: có phân ca cá nhân / chỉ có ca của tổ / không có gì | Đúng ca |
| CA4 | Ca đêm 22:00–06:00, vào 21:55 ngày 10, ra 06:02 ngày 11 | Ngày công 10; làm 480 phút trừ nghỉ; không về sớm; `phut_lam_dem` đúng |
| CA5 | Ca đêm, vào 22:20 | Muộn 20 phút (ân hạn 5) |
| CA6 | Ca đêm, ra 05:00 ngày 11 | Về sớm 60 phút, ghi vào ngày 10 |
| CA7 | Ca đêm, phiên mở quá 06:00 + 4 giờ | `thieu_gio_ra` ở ngày 10, không ảnh hưởng ngày 11 |
| CA8 | Ngày 10 ca đêm, ngày 11 ca ngày 07:00–17:00; quét 06:30 ngày 11 sau khi đã ra lúc 06:02 | VÀO ngày 11 (cửa sổ từ 06:00), không đụng ngày 10 |
| CA8b | Như CA8 nhưng quét 06:05 | `bo_qua_trung` (mốc là giờ ra 06:02 của ngày 10) |
| CA9 | Quét 03:00 không có phiên mở, hôm trước ca ngày | `ngoai_gio_vao` |
| CA10 | Ca ngày có vài phút sau 22:00 (ví dụ ca 14:00–22:30) | `phut_lam_dem` = 30 |
| CA11 | Ngày lễ không có phiên / có phiên / rơi vào Chủ nhật | `nghi_le` / tính bình thường + `lam_ngay_le` / `nghi_le` |
| CA12 | Ngày lễ trong cửa sổ xét vắng | Không thành `vang_khong_phep` |
| CA13 | Phân ca cho ngày đã có công | 400, câu đúng |
| CA14 | Tổ trưởng phân ca tổ khác | 403 |
| CA15 | Bảng công tháng, Excel có cột Ca, Làm đêm | Đúng số, đọc theo lô (số truy vấn không tăng theo số người × số ngày) |
| CA16 | Migration `0007` | Upgrade / downgrade trên SQLite và MariaDB; dữ liệu cũ không đổi |

**Hết phần A: chạy toàn bộ test, báo cáo, commit, dừng chờ mình xác nhận.**

---

## PHẦN B. Tăng ca

### B.1. CSDL (migration `0008_tang_ca`)
`dang_ky_tang_ca`: `id`, `worker_id`, `ngay` (ngày công), `tu`, `den` (ngày-giờ tuyệt đối, `den` > `tu`), `ly_do`, `trang_thai` (`cho_duyet` / `da_duyet` / `tu_choi` / `huy`), `nguoi_de_nghi`, `nguoi_duyet`, `thoi_diem_duyet`, `ly_do_tu_choi`, `tao_luc`. Chỉ mục (`worker_id`, `ngay`).

### B.2. Quy tắc
1. Khoảng tăng ca **không được chồng** lên khoảng ca của chính ngày công đó (tăng ca là trước giờ ca hoặc sau giờ ca), và không chồng khoảng tăng ca khác chưa huỷ của cùng người.
2. **Đề nghị:** tổ trưởng (tổ mình), nhân sự, quản trị; có thể cho nhiều công nhân cùng lúc. Người đề nghị có quyền duyệt thì vẫn phải bấm duyệt (tăng ca cần quyết định rõ ràng).
3. **Duyệt** (ban chỉ huy, quản trị): kiểm tra giới hạn ở `DE_TAI_DO_AN.md` mục 6.5 theo **số giờ đã duyệt** (kế hoạch) của công nhân:
   - ngày: phút tăng ca ≤ `ty_le_toi_da_ngay` × phút chuẩn của ca; phút chuẩn + phút tăng ca ≤ `gio_toi_da_ngay_gom_ca` × 60;
   - tháng (theo tháng của ngày công) ≤ `gio_toi_da_thang`;
   - năm (theo năm của ngày công) ≤ `gio_toi_da_nam`, hoặc `gio_toi_da_nam_dac_biet` khi `cho_phep_300_gio`;
   - vượt bất kỳ giới hạn nào → **không cho duyệt**, 400 với câu nêu đủ số: "Không duyệt được: tăng ca tháng 01/2027 của Nguyễn Văn An sẽ là 42 giờ, vượt giới hạn 40 giờ (đã duyệt 38 giờ)";
   - đạt `canh_bao_ty_le` của giới hạn nào đó → duyệt được, trả kèm cảnh báo.
   Viết phần kiểm tra thành **hàm thuần** `kiem_tra_gioi_han(...)` trả danh sách vi phạm và cảnh báo.
4. **Tính phút tăng ca thực tế:** `phut_tang_ca` của ngày = phần các phiên **đã đóng** nằm trong các khoảng tăng ca `da_duyet` của ngày công đó (làm tròn xuống). Thời gian ngoài ca **không** nằm trong tăng ca được duyệt vẫn không tính như hiện nay. Phút tăng ca trong khung đêm cũng cộng vào `phut_lam_dem`.
5. **Cửa sổ VÀO** mở rộng: có khoảng tăng ca `da_duyet` bắt đầu trước giờ ca → được VÀO từ đầu khoảng đó (trừ `early_checkin_minutes` không áp dụng thêm). Lượt RA sau giờ ca trong khoảng tăng ca thì không tính là "về sớm".
6. **Đi muộn** vẫn so với giờ bắt đầu **ca**, không so với giờ tăng ca.
7. Huỷ hoặc từ chối tăng ca đã có phiên → tính lại ngày. Mỗi thao tác một dòng `nhat_ky_cham_cong` (`de_nghi_tang_ca`, `duyet_tang_ca`, `tu_choi_tang_ca`, `huy_tang_ca`).

### B.3. API và giao diện
1. API: `GET /api/tang-ca` (lọc ngày, tháng, tổ, trạng thái), `POST /api/tang-ca` (nhiều công nhân), `POST /api/tang-ca/{id}/duyet`, `POST /api/tang-ca/{id}/tu-choi`, `POST /api/tang-ca/{id}/huy`, `GET /api/cong-nhan/{id}/tang-ca/tong` (đã duyệt và thực tế: ngày, tháng, năm so với giới hạn).
2. Việc cần xử lý: loại `tang_ca_cho_duyet` (cho người có quyền duyệt).
3. Giao diện:
   - trang **Tăng ca** (`/tang-ca`): đăng ký (chọn tổ, nhiều công nhân, ngày, từ giờ, đến giờ có thể sang ngày sau, lý do), danh sách chờ duyệt có cột "Đã dùng tháng / năm" dạng thanh so với giới hạn, Duyệt / Từ chối; cảnh báo vàng khi ≥ 80%, nút Duyệt tắt và hiện câu lỗi khi vượt;
   - Bảng công ngày / tháng, Excel: cột **Tăng ca (giờ)**; tháng có tổng tăng ca tháng và **lũy kế năm**;
   - Chi tiết công nhân: thẻ "Tăng ca năm nay x / 200 giờ".
4. Tổng quan: 5 công nhân có giờ tăng ca năm cao nhất so với giới hạn.

### B.4. Test bắt buộc phần B

| Mã | Tình huống | Mong đợi |
|---|---|---|
| TC1 | Ca 07:00–17:00 (nghỉ 60), tăng ca 17:00–19:00, ra 19:10 | `phut_tang_ca` 120; phút làm trong ca giữ nguyên 540 |
| TC2 | Không có tăng ca duyệt, ra 19:10 | `phut_tang_ca` 0 (như cũ) |
| TC3 | Ca 540 phút chuẩn, tăng ca 17:00–21:00 (240 phút) | Giờ ca + tăng ca = 13 giờ > 12 → không duyệt được, câu nêu số |
| TC3b | Ca 4 giờ 08:00–12:00 (240 phút chuẩn), tăng ca 13:00–15:30 (150 phút) | Vượt 50% (120 phút) → không duyệt được |
| TC4 | Tháng đã duyệt 38 giờ, đề nghị thêm 4 giờ | Không duyệt được, câu đúng như mẫu |
| TC5 | Tháng đã duyệt 30 giờ, thêm 3 giờ (33 ≥ 80% × 40) | Duyệt được, có cảnh báo |
| TC6 | Năm 199 giờ, thêm 2 giờ; bật `cho_phep_300_gio` | Không duyệt được; bật cờ thì được |
| TC7 | Khoảng tăng ca chồng giờ ca / chồng tăng ca khác | 400 |
| TC8 | Tăng ca 05:00–07:00 đã duyệt, quét vào 05:02 | VÀO được; muộn tính theo 07:00 (= 0); `phut_tang_ca` ≈ 118 |
| TC9 | Ca 14:00–22:00, tăng ca 22:00–23:30 đã duyệt, ra 23:35 | `phut_tang_ca` 90; 90 phút đó cộng vào `phut_lam_dem` |
| TC10 | Huỷ tăng ca đã có phiên | Ngày tính lại, `phut_tang_ca` 0, có nhật ký |
| TC11 | Tổ trưởng đề nghị tổ khác; tổ trưởng tự duyệt | 403 |
| TC12 | `kiem_tra_gioi_han` hàm thuần, các biên (đúng bằng giới hạn) | Bằng giới hạn thì được, hơn 1 phút thì không |
| TC13 | Bảng công tháng, Excel | Cột tăng ca, lũy kế năm đúng |
| TC14 | Migration `0008` | Upgrade / downgrade trên SQLite và MariaDB |
| TC15 | Toàn bộ test cũ và CA1–CA16 | OK |

### B.5. Báo cáo cuối DA7 (rồi dừng chờ mình xác nhận)
Tệp đã đổi; migration; kết quả so `kich_ban_cham_cong.py`; thêm vào script đó các kịch bản mới (ca đêm, ngày lễ, tăng ca được duyệt / bị chặn) và dán kết quả; cập nhật `docs/LOGIC_CHAM_CONG.md` (mục 3, 4, 5, 8, 10, 11, 14, 16 và bảng độ phủ test; ghi đã xong N8 phần ca, tăng ca, lễ); ảnh trang Phân ca, Tăng ca, Bảng công tháng; số test trước / sau; Playwright. Commit.
