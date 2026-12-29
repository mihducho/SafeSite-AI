**DA6: quy trình xử lý vi phạm — thông báo, xác minh, biên bản nhắc nhở, đếm tái phạm.** Giảng viên yêu cầu giám sát phải **báo về tổ giám sát để lập biên bản nhắc nhở**. AI chỉ phát hiện; **con người xác minh** rồi mới lập biên bản. Đây là điểm giúp hệ thống đúng thực tế và đúng luật.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 5, 6.8, 6.9, 7, 8, 11; code sau DA5 (`su_kien_vi_pham`, `app/giam_sat_service.py`, trang Vi phạm), `app/quyen.py`, `app/events.py`, `nhat_ky_he_thong` (DA2).
- **Không phạt tiền, không trừ lương, không tự kỷ luật** (Điều 127, 122, 124 BLLĐ 2019). Hệ thống chỉ lập **biên bản nhắc nhở** và **đề xuất**. Biên bản và giao diện ghi rõ điều này.
- Thư viện được thêm: `reportlab`, chọn bản **không đòi nâng Pillow** (kiểm kê DA0: 4.5.1), ghim phiên bản. Telegram gọi Bot API bằng `httpx`, không thêm thư viện Telegram.
- Token Telegram chỉ ở `.env` (`TELEGRAM_BOT_TOKEN`). Không in token ra log; log lỗi thì che token.
- Tin Telegram và WebSocket **không chứa** vector, dữ liệu sức khoẻ, số điện thoại.
- Mất mạng không được làm treo hay chậm giám sát, cổng, web: gửi Telegram chạy trong luồng riêng có hàng đợi.
- Test cũ vẫn OK trên SQLite và MariaDB. Đổi CSDL bằng Alembic, có `downgrade`; sao lưu CSDL thật trước khi `upgrade`.
- Chỉ một mình bạn sửa `frontend/`. Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. CSDL (migration `0006_bien_ban`)

- `bien_ban`: `id`, `so` (duy nhất, dạng `BB-<năm>-<4 chữ số>`, tăng dần theo năm), `su_kien_id` (duy nhất), `worker_id`, `lan_thu`, `muc_xu_ly` (`nhac_nho` / `bao_to_truong` / `de_xuat_xu_ly`), `noi_dung`, `y_kien_nguoi_lao_dong`, `nguoi_lap` (users), `nguoi_chung_kien` (chữ), `lap_luc`, `trang_thai` (`nhap` / `cho_ky` / `da_ky` / `huy`), `ly_do_huy`, `pdf_path`, `ban_ky_path`, `ky_luc`.
- `thong_bao`: `id`, `kenh` (`web` / `telegram`), `user_id` (NULL được), `chat_id` (NULL được), `loai`, `tieu_de`, `noi_dung`, `su_kien_id`, `bien_ban_id`, `trang_thai` (`cho_gui` / `da_gui` / `loi` / `da_doc`), `so_lan_thu`, `loi_cuoi`, `tao_luc`, `gui_luc`.
- `su_kien_vi_pham` đã có các cột xác minh từ DA5; thêm cột nếu thiếu.

## 2. Thông báo (`app/services/thong_bao.py`)

1. Khi có sự kiện mới (`cho_xac_minh`): tạo thông báo `web` cho mọi tài khoản có quyền xác minh vi phạm; nếu `vi_pham.telegram.bat`, tạo thông báo `telegram` tới `vi_pham.telegram.chat_id_nhom`.
2. Khi sự kiện được xác minh **đúng** và mức là `bao_to_truong`: thông báo cho tổ trưởng của tổ người đó (web, và Telegram nếu tài khoản có `telegram_chat_id`); mức `de_xuat_xu_ly`: thêm ban chỉ huy.
3. Gửi Telegram: luồng nền đọc hàng `cho_gui`, gọi `sendPhoto` (ảnh minh chứng) với chú thích ngắn: thời gian, camera, món thiếu, tên (hoặc "Chưa rõ danh tính"), "Xem và xác minh: <địa chỉ web>/vi-pham/<id>". Lỗi mạng: thử lại với khoảng chờ tăng dần, tối đa N lần (cấu hình), rồi `loi` kèm lỗi (đã che token). Khởi động lại ứng dụng thì gửi tiếp hàng còn `cho_gui`.
4. Web: sự kiện WebSocket `{"loai": "thong_bao", ...}` tới đúng người (lọc theo quyền ở phía máy chủ trước khi gửi); API `GET /api/thong-bao` (của tôi, chưa đọc trước), `POST /api/thong-bao/{id}/da-doc`, `POST /api/thong-bao/da-doc-het`.
5. `scripts/thu_telegram.py`: gửi một tin thử tới nhóm đã cấu hình, in kết quả (không in token). Hướng dẫn mình tạo bot bằng BotFather, thêm bot vào nhóm và lấy `chat_id` của nhóm.

## 3. Xác minh (`app/services/vi_pham.py`)

| Thao tác | Điều kiện | Kết quả |
|---|---|---|
| **Đúng** | sự kiện `cho_xac_minh` | `dung`; nếu đã có tên thì tính lần thứ và mức (mục 4) |
| **Báo nhầm** | `cho_xac_minh`, **bắt buộc lý do** | `bao_nham`; không tính vào số lần |
| **Sửa người** | `cho_xac_minh` hoặc `dung` chưa có biên bản | đặt `worker_id` mới, `danh_tinh = da_xac_dinh`, **giữ `worker_id_ai`** để thống kê sai số; chọn người từ danh sách, ưu tiên người có mặt hôm đó |
| **Mở lại** (chỉ quản trị) | `dung` / `bao_nham` chưa có biên bản đang hiệu lực | về `cho_xac_minh`, bắt buộc lý do |

Mỗi thao tác ghi người, thời điểm, lý do vào sự kiện và một dòng `nhat_ky_he_thong`. Sự kiện `chua_cham_cong` / `nguoi_la` cũng xác minh được như trên; với `chua_cham_cong` có thêm nút "Mở ngày công" để cán bộ thêm phiên nếu người đó thật sự đang làm.

> **Quyết định của chủ dự án, 30/12/2026, thay câu trên và mục 2 với `chua_cham_cong`:** quên chấm công không phải vi phạm an toàn. Loại này xử lý ở trang Việc cần xử lý (đã làm ở DA5a bước 8: nút Thêm giờ công, Bỏ qua). DA6 **không** xác minh, **không** lập biên bản, **không** gửi thông báo web hay Telegram, **không** đếm vào số vi phạm cho loại này. Các dòng `chua_cham_cong` vẫn nằm trong bảng `su_kien_vi_pham` với `trang_thai = cho_xac_minh`, nên mọi truy vấn của DA6 phải loại chúng ra.
>
> `nguoi_la` vẫn xác minh được như trên. Người lạ giống một công nhân có thể bị gắn nhầm tên, nên màn hình xác minh phải cho xem ảnh trước khi bấm Đúng (`docs/GIAM_SAT_PHONG_LAB.md`, mục "Hạn chế đã thấy").

## 4. Lần tái phạm và mức xử lý

- `lan_thu` = số sự kiện `dung`, loại `thieu_bao_ho`, của cùng công nhân, có `bat_dau_luc` trong `vi_pham.cua_so_ngay` ngày **tính đến thời điểm sự kiện này** (kể cả sự kiện này).
- Mức: 1 → `nhac_nho`; 2 → `bao_to_truong`; ≥ 3 → `de_xuat_xu_ly`.
- Tính lại khi sửa người hoặc báo nhầm một sự kiện cũ, nhưng **không sửa biên bản đã ký**; biên bản chưa ký thì cập nhật và tạo lại PDF.
- Hàm thuần `muc_xu_ly(lan_thu)` và `dem_lan(...)` có test riêng.

## 5. Biên bản PDF (`app/services/bien_ban.py`)

1. Chỉ lập cho sự kiện `dung` đã có công nhân; mỗi sự kiện tối đa một biên bản đang hiệu lực. Cấp `so` trong giao dịch có khoá để không trùng khi hai người bấm cùng lúc.
2. Font: **Be Vietnam Pro** dạng TTF (Regular, Bold) đặt ở `assets/fonts/` cùng tệp giấy phép OFL (tải từ kho Google Fonts chính thức; hướng dẫn mình nếu máy bạn không tải được). Đăng ký font với ReportLab; mọi chữ tiếng Việt hiển thị đúng dấu.
3. Bố cục khổ A4:
   - góc trái: `vi_pham.don_vi`; góc phải: "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM / Độc lập – Tự do – Hạnh phúc";
   - tiêu đề "BIÊN BẢN NHẮC NHỞ VI PHẠM AN TOÀN LAO ĐỘNG", số biên bản;
   - thời gian, địa điểm (`vi_pham.dia_diem`), thành phần: người lập (họ tên, vai trò), người vi phạm (mã, họ tên, tổ, nhà thầu), người chứng kiến;
   - nội dung: thời điểm phát hiện, món bảo hộ thiếu, cách phát hiện ("camera giám sát, đã được {người xác minh} xác minh lúc …"), **ảnh minh chứng**;
   - "Đây là lần vi phạm thứ {n} trong {cua_so_ngay} ngày" và mức xử lý bằng lời: nhắc nhở; nhắc nhở và báo tổ trưởng; báo ban chỉ huy, đề xuất xem xét xử lý theo nội quy lao động;
   - ý kiến của người lao động (để trống nhiều dòng nếu chưa nhập);
   - dòng ghi chú: "Biên bản này dùng để nhắc nhở và ghi nhận vi phạm, không phải quyết định xử lý kỷ luật. Việc xử lý kỷ luật (nếu có) thực hiện theo trình tự của Bộ luật Lao động.";
   - ba cột ký: Người lập, Người vi phạm, Người chứng kiến (ký, ghi rõ họ tên).
4. Trạng thái: `nhap` (sửa được nội dung, ý kiến, người chứng kiến; PDF tạo lại mỗi lần sửa) → **Chốt để in** → `cho_ky` (không sửa nội dung nữa) → **Tải bản đã ký** (PDF hoặc ảnh, kiểm tra loại và dung lượng) → `da_ky`. Huỷ được ở `nhap` / `cho_ky`, bắt buộc lý do. Mọi bước ghi `nhat_ky_he_thong`.
5. Ảnh, clip của sự kiện có biên bản hiệu lực **không bị tác vụ xoá theo hạn** (DA5 mục 3.6) xoá.
6. API: `POST /api/vi-pham/{id}/xac-minh` {hanh_dong: dung / bao_nham / sua_nguoi / mo_lai, worker_id?, ly_do?}, `POST /api/vi-pham/{id}/bien-ban`, `PATCH /api/bien-ban/{id}`, `POST /api/bien-ban/{id}/chot`, `POST /api/bien-ban/{id}/ban-ky` (tệp), `POST /api/bien-ban/{id}/huy`, `GET /api/bien-ban` (lọc), `GET /api/bien-ban/{id}/pdf`, `GET /api/bien-ban/{id}/ban-ky`. Quyền theo `DE_TAI_DO_AN.md` mục 5.

## 6. Giao diện

1. **Chuông thông báo** trên thanh trên: số chưa đọc, danh sách, bấm mở đúng trang; nhận mới qua WebSocket, có thông báo góc màn hình.
2. **Trang Vi phạm**: bảng có cột "Lần thứ" (khi đã đúng), lọc theo trạng thái (mặc định "Chờ xác minh"). Chi tiết: ảnh lớn, clip, danh tính và điểm, người AI đoán; nút **Đúng**, **Báo nhầm** (hộp lý do), **Sửa người** (ô tìm công nhân, nhóm "Có mặt hôm nay" lên đầu), **Lập biên bản**.
3. **Lập / sửa biên bản**: form ý kiến người lao động, người chứng kiến; xem trước PDF ngay trong trang; nút In; Chốt để in; Tải bản đã ký; Huỷ.
4. Trang **Biên bản** (`/bien-ban`): bảng số, ngày, người, tổ, lần thứ, mức, trạng thái; lọc theo tháng, tổ, trạng thái.
5. **Chi tiết công nhân**, tab mới **Vi phạm**: số lần trong 30 ngày, danh sách sự kiện và biên bản.
6. **Tổng quan**: vi phạm hôm nay, chờ xác minh, biểu đồ 7 ngày theo món, theo tổ (chỉ sự kiện đúng).
7. `npm run build`; thêm kịch bản Playwright (CSDL demo có sẵn sự kiện giả): đăng nhập Giám sát an toàn → xác minh Đúng → lập biên bản → chốt → tải bản ký → trạng thái "Đã ký".

## 7. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| VP1 | Đúng một sự kiện của A (lần đầu trong 30 ngày) | `lan_thu = 1`, `nhac_nho` |
| VP2 | A có sự kiện đúng cách 10 ngày và 25 ngày trước | `lan_thu = 3`, `de_xuat_xu_ly` |
| VP3 | Sự kiện cũ 31 ngày trước | Không tính |
| VP4 | Sự kiện bị báo nhầm | Không tính |
| VP5 | Báo nhầm không lý do | 400, không đổi |
| VP6 | Sửa người từ "chưa rõ" sang A | `worker_id = A`, `worker_id_ai` giữ nguyên (rỗng), `da_xac_dinh` |
| VP7 | Sửa người khi AI đoán B | `worker_id_ai = B` giữ lại |
| VP8 | Lập biên bản cho sự kiện chưa xác minh / chưa có người | 400 |
| VP9 | Hai yêu cầu lập biên bản cùng lúc (năm mới) | Một biên bản, số `BB-<năm>-0001`, không trùng |
| VP10 | PDF tạo ra | Mở được; trích chữ có đúng "BIÊN BẢN NHẮC NHỞ", tên có dấu, số biên bản, câu "không phải quyết định xử lý kỷ luật" |
| VP11 | Sửa biên bản ở `cho_ky` | 400 |
| VP12 | Tải bản ký sai loại / quá lớn | 400 |
| VP13 | Sửa người ở sự kiện cũ làm đổi số lần của biên bản chưa ký / đã ký | Chưa ký: cập nhật và tạo lại PDF; đã ký: giữ nguyên |
| VP14 | Thông báo khi có sự kiện mới | Đúng người có quyền; tổ trưởng chỉ nhận tổ mình |
| VP15 | Telegram lỗi mạng (giả lập bằng `httpx.MockTransport`) | Thử lại rồi `loi`; giám sát không bị chặn; log không có token |
| VP16 | Telegram thành công | Gọi `sendPhoto` đúng `chat_id`, chú thích không có dữ liệu cấm |
| VP17 | Tác vụ xoá theo hạn | Không xoá ảnh, clip của sự kiện có biên bản hiệu lực |
| VP18 | Quyền: tổ trưởng xác minh / lập biên bản; bảo vệ xem vi phạm | 403 |
| VP19 | Migration `0006` | Upgrade / downgrade trên SQLite và MariaDB |

## 8. Báo cáo cuối DA6 (rồi dừng chờ mình xác nhận)

Tệp đã đổi; migration; một tệp PDF biên bản mẫu (từ CSDL demo, người giả) để mình xem; ảnh chụp các màn hình mới; kết quả gửi Telegram thử; số test trước / sau; Playwright. Cập nhật `docs/GIAM_SAT_PHONG_LAB.md` (quy trình xác minh, biên bản, mức xử lý; căn cứ pháp lý kèm câu "cần đối chiếu văn bản gốc"). Commit.
