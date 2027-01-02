DA6: XỬ LÝ VI PHẠM (xác minh, ghi vi phạm bằng tay, biên bản nhắc nhở, thông báo web và Zalo)

Nội dung này mình đã duyệt ngày 31/12/2026, THAY TOÀN BỘ prompt_dai_tu/PROMPT_DA6_VI_PHAM_BIEN_BAN.md (bản cũ dùng Telegram). Việc đầu tiên: chép nguyên văn khối này vào tệp đó.
Có 5 bước. Xong mỗi bước thì báo cáo rồi DỪNG chờ mình duyệt. LẦN NÀY CHỈ LÀM BƯỚC 1.

=== A. QUY TẮC CHUNG ===
- Đọc trước khi viết: DE_TAI_DO_AN.md mục 5, 6.7, 6.8, 6.9, 7, 8, 11; app/services/vi_pham.py, app/giam_sat_service.py, app/routers/giam_sat.py, app/quyen.py, app/events.py, app/services/tai_khoan.py, app/services/ho_so.py, frontend/src/components/vipham/. Prompt này sai so với code thì báo mình, không tự đoán.
- Dùng lại hàm có sẵn: ghi_nhat_ky_he_thong, loai_tep, kiem_tra_tep, tep_trong, pham_vi_to, yeu_cau, StatusBadge, ReasonModal, ConfirmModal.
- Không sửa phần AI (src/giam_sat), cổng, chấm công.
- Mọi thao tác xác minh, ghi tay, biên bản ghi một dòng nhat_ky_he_thong. Quyền thao tác: vi_pham.xac_minh. Quyền xem: vi_pham.xem, tổ trưởng chỉ thấy tổ mình.
- Giao diện: hệ thống thiết kế v2, câu tiếng Việt dễ hiểu, không lộ mã kỹ thuật, dùng được trên điện thoại.
- Test và alembic KHÔNG BAO GIỜ chạy trên CSDL thật safegate (kiểm tra tên CSDL có chữ "test"). Mình tự sao lưu và nâng cấp CSDL thật, bạn chỉ đưa lệnh.
- Test cũ giữ nguyên assert, trừ các dòng mình cho phép ở bước 1. Test không gọi Zalo thật, dùng httpx.MockTransport.
- Token và chat id Zalo chỉ nằm trong .env. Không in, không ghi log, không đưa vào tài liệu hay báo cáo. Không đọc nội dung .env ra màn hình.
- Không dùng git reset --hard, git checkout -- ., git clean -fd, git push --force. Chưa commit khi mình chưa duyệt. Không push.
- Không bịa số liệu. Chưa đo thì ghi "chưa đo".

=== B. QUYẾT ĐỊNH NGHIỆP VỤ ===
1. AI chỉ phát hiện, con người xác minh rồi mới lập biên bản.
2. chua_cham_cong là lời nhắc, không phải vi phạm: DA6 không xác minh, không lập biên bản, không thông báo, không đếm. Đi muộn, về sớm thuộc chấm công, không đưa vào danh sách ghi tay.
3. Dùng Zalo Bot thay Telegram. Web là kênh chính, Zalo là kênh phụ.
4. Giám sát an toàn ghi được vi phạm bằng tay cho lỗi camera không thấy.
5. Một biên bản gồm được nhiều vi phạm của CÙNG một người. Xác minh được nhiều vi phạm một lần.
6. Lần tái phạm = 1 + số biên bản đã chốt (cho_ky, da_ky) của người đó có vi_pham_luc trong cua_so_ngay ngày trước vi_pham_luc của biên bản này. KHÔNG đếm theo số vi phạm. Lần 1 nhac_nho; lần 2 bao_to_truong; từ lần 3 de_xuat_xu_ly. Tính lại lúc chốt rồi giữ cố định.
7. Không phạt tiền, không trừ lương, không tự kỷ luật.
8. Người chưa rõ tên có thể sinh nhiều vi phạm liền nhau (31/12: 9 vi phạm trong 7 phút). Không sửa AI, xử lý bằng gộp thông báo và xác minh nhiều.

=== C. CHỖ DỄ HỎNG, MÌNH ĐÃ THẤY TRONG CODE ===
1. HangChoGhi._ghi ghi đè worker_id, danh_tinh, diem, nguoi_ai_doan mỗi khi sự kiện đổi, và xoá dòng khi gộp. Vi phạm đã được người xác minh thì giám sát KHÔNG được ghi đè các trường đó và KHÔNG được xoá dòng (giữ dòng, đóng lại). Giờ kết thúc, ảnh, clip vẫn cập nhật bình thường.
2. don_minh_chung xoá tệp quá hạn ở hai chỗ: theo dòng CSDL và theo tên tệp trong thư mục ngày cũ. Không sửa hàm này. Lúc lập biên bản thì CHÉP ảnh sang data/bien_ban để giữ cùng biên bản.
3. data/bien_ban chưa có trong .gitignore. Phải thêm trước khi tạo tệp đầu tiên.
4. httpx ghi URL ra log ở mức INFO, mà URL Zalo chứa token. Phải tắt log đó và che token trong mọi câu lỗi. Có test.
5. su_kien_json dùng e.camera.ten: vi phạm ghi tay không có camera nên phải xử lý None.
6. Web chạy ở localhost, điện thoại không mở được đường dẫn đó.

=== BƯỚC 1: ĐÓNG DA5, GỬI THỬ ZALO ===
1a. Ghi kết quả lần thử thứ hai vào docs/GIAM_SAT_PHONG_LAB.md, việc 22 của docs/VIEC_TREO.md, đánh dấu DA5 đã đóng trong DE_TAI_DO_AN.md:
- 31/12/2026, 00:31-00:41, camera Imou, tắt cổng, CN008 và CÙNG người chưa đăng ký như buổi 30/12.
- Người lạ ở trong hình 00:33:22-00:40:08, có đứng, có ngồi gần camera. Báo sau khoảng 11 giây, một sự kiện người lạ, nối lại 3 lần, không lần nào bị gắn tên.
- Đo lại 7 clip chỉ có người đó, 338 lần so khớp: cao nhất 0,23, ngưỡng 0,31.
- Ảnh che đúng mặt. Nhắc chưa chấm công đúng.
- Hạn chế: cả hai buổi chỉ có một người lạ; người đó sinh 9 vi phạm thiếu đồ trong 7 phút. Việc 22 vẫn mở phần "thử thêm người khác", không chặn DA6.
1b. Đổi Telegram thành Zalo ở các tài liệu đang dùng: DE_TAI_DO_AN.md (mục 2, 3, 4, 6.8, 6.9, 7, 8, 12; thêm quyết định vào mục 13, gồm cách đếm lần tái phạm mới và vi phạm ghi tay), prompt_dai_tu/00_HUONG_DAN_SU_DUNG.md. Không sửa DE_TAI.md cũ và prompt các giai đoạn đã xong.
1c. Cấu hình: thay vi_pham.telegram bằng
  zalo: {bat: false, so_lan_thu: 5, cho_anh_giay: 10, gian_cach_chua_ro_phut: 5, kem_anh: true, dia_chi_web: null}
có kiểm tra giá trị. .env.example thêm ZALO_BOT_TOKEN và ZALO_CHAT_ID (một hoặc nhiều, cách nhau dấu phẩy), để trống. Mình cho phép đổi tên khoá telegram thành zalo trong các assert của tests/test_cau_hinh_do_an.py, không nới điều kiện nào.
1d. Lớp gọi Zalo nhỏ, dùng httpx, và scripts/thu_zalo.py:
- Không tham số: getMe, in tên bot và can_join_groups (có vào nhóm được không).
- --lay-chat-id: getUpdates, chờ mình nhắn cho bot, in chat id, loại PRIVATE hay GROUP.
- --gui: gửi một tin chữ và một ảnh tự vẽ (không có người thật) tới ZALO_CHAT_ID.
Dữ kiện từ tài liệu Zalo: https://bot-api.zaloplatforms.com/bot<TOKEN>/<hàm>; sendMessage JSON chat_id, text (1-2000 ký tự); sendPhoto multipart chat_id, photo, caption (JPEG/PNG/WebP, tối đa 10 MB); getUpdates JSON timeout, kết quả là MỘT đối tượng, chat id ở result.message.chat.id, 408 = chưa có tin mới; trả về ok, result, description, error_code. Trong nhóm, bot chỉ nhận tin khi được @nhắc tên hoặc trả lời tin của bot. Đọc lại https://bot.zaloplatforms.com/docs/ trước khi viết.
Lỗi thử lại được: mạng, 403 (tài liệu ghi là lỗi hệ thống), 408, 503. Lỗi không thử lại: 400, 401, 404, 410, 422, 423, 429 (hết hạn mức tháng). 424 (ảnh lỗi): gửi lại dạng chữ một lần.
1e. Báo cáo bước 1: tệp đã đổi, số test trước và sau, và hướng dẫn TỪNG LỆNH cho mình: điền .env, lấy chat id, gửi thử.

=== BƯỚC 2: XÁC MINH VÀ GHI VI PHẠM BẰNG TAY (máy chủ + giao diện) ===
2a. MỘT migration 0006_xu_ly_vi_pham cho cả DA6, có downgrade, thử trên SQLite và MariaDB test:
- users: đổi tên telegram_chat_id thành zalo_chat_id (CSDL thật không có giá trị nào), nhận chữ và số; sửa API và trang Tài khoản theo.
- su_kien_vi_pham: camera_id cho phép NULL; thêm loai_ghi_tay, mo_ta, nguoi_ghi, ly_do_xac_minh, bien_ban_id. loai thêm giá trị ghi_tay.
- bien_ban: so (duy nhất, NULL khi còn nháp), worker_id (SET NULL), vi_pham_luc, lan_thu, muc_xu_ly, noi_dung, y_kien_nguoi_lao_dong, nguoi_chung_kien, trang_thai (nhap / cho_ky / da_ky / huy), ly_do_huy, nguoi_lap, tao_luc, chot_luc, ky_luc, thong_tin (JSON chụp mã, tên, tổ, nhà thầu, danh sách vi phạm lúc chốt), anh, pdf, ban_ky.
- thong_bao: kenh (web / zalo), user_id, chat_id, loai, tieu_de, noi_dung, duong_dan, su_kien_id và bien_ban_id (xoá theo), trang_thai, so_lan_thu, thu_lai_luc, loi_cuoi, tao_luc, xong_luc.
- downgrade: nếu đang có vi phạm ghi tay thì dừng và báo rõ, không tự xoá.
2b. POST /api/vi-pham/xac-minh {ids (1-50), hanh_dong, worker_id?, ly_do?}, làm được tất cả hoặc không làm gì:
- dung: từ cho_xac_minh.
- bao_nham: từ cho_xac_minh hoặc dung, bắt buộc lý do.
- sua_nguoi: chỉ loại thieu_bao_ho; chọn đúng công nhân và xác nhận Đúng luôn; giữ nguyên nguoi_ai_doan.
- mo_lai: chỉ quản trị, bắt buộc lý do, về cho_xac_minh.
- Vi phạm đã nằm trong biên bản chưa huỷ: không đổi được gì. Người khác vừa xử lý trước: 409, câu dễ hiểu.
- nguoi_la: chỉ Đúng hoặc Báo nhầm.
2c. POST /api/vi-pham/ghi-tay (multipart): loại, công nhân (bắt buộc), thời điểm (không ở tương lai), mô tả, ảnh (không bắt buộc). Trạng thái là dung ngay. Loại: hút thuốc sai nơi quy định; không đeo dây an toàn khi làm trên cao; vào khu vực cấm hoặc nguy hiểm; dùng máy, thiết bị khi chưa được phép hoặc sai cách; uống rượu bia trong giờ làm; thiếu đồ bảo hộ khác (giày, găng tay, kính); khác (bắt buộc mô tả). Ảnh giải mã rồi lưu lại JPG để bỏ thông tin vị trí, đặt trong data/giam_sat theo đúng kiểu tên hiện có. Nhắc người dùng chỉ chụp người vi phạm.
2d. Giao diện: nút Đúng, Báo nhầm, Sửa người trong chi tiết; ô chọn nhiều dòng trong bảng và thanh thao tác; nút "Ghi vi phạm"; nút lọc nhanh "Chờ xác minh (N)" gồm mọi ngày; số chờ trên menu Vi phạm. Thẻ "Vi phạm hôm nay" không tính báo nhầm. Bộ lọc mặc định của trang giữ như cũ.
2e. Test: từng hành động và từng chặn; bấm trùng; quyền 6 vai trò; giám sát cập nhật và gộp sự kiện SAU khi đã xác minh không làm mất kết quả; vi phạm không camera; chua_cham_cong bị từ chối; migration; Playwright cho luồng xác minh nhiều và ghi tay.

=== BƯỚC 3: BIÊN BẢN PDF (máy chủ + giao diện) ===
3a. Thư viện reportlab==4.5.1 (bản 5.2.0 đòi nâng Pillow, không dùng). Font Be Vietnam Pro: BeVietnamPro-Regular.ttf (133 KB), BeVietnamPro-Bold.ttf (140 KB), OFL.txt (4 KB) từ https://github.com/google/fonts/tree/main/ofl/bevietnampro, đặt ở assets/fonts/. Hỏi mình trước khi tải và cài.
3b. Luồng: chọn các vi phạm Đúng của cùng một người -> nháp (sửa được, PDF có chữ BẢN NHÁP) -> Chốt để in (cấp số BB-<năm>-<4 chữ số> theo giờ Việt Nam, lưu PDF, khoá nội dung) -> tải bản đã ký (PDF, JPG, PNG) -> da_ky. Huỷ được khi nhap hoặc cho_ky, bắt buộc lý do; số đã cấp không dùng lại; các vi phạm được lập biên bản lại. Mỗi người tối đa một bản nháp. Hai người chốt cùng lúc không trùng số.
3c. Khi bấm Lập biên bản từ một vi phạm: gợi ý sẵn các vi phạm Đúng khác của người đó trong cùng ngày, người dùng bỏ chọn được. Cho thấy trước "đây sẽ là lần thứ N".
3d. Nội dung A4: đơn vị, quốc hiệu, tiêu đề "BIÊN BẢN NHẮC NHỞ VI PHẠM AN TOÀN LAO ĐỘNG", số, thời gian, địa điểm, thành phần, người vi phạm (mã, tên, tổ, nhà thầu), danh sách vi phạm và cách phát hiện (camera, ai xác minh lúc nào; hoặc ai ghi nhận trực tiếp), ảnh nếu có, lần thứ và mức xử lý bằng lời, ý kiến người lao động, ba chỗ ký, và câu: "Biên bản này dùng để nhắc nhở và ghi nhận vi phạm, không phải quyết định xử lý kỷ luật. Việc xử lý kỷ luật (nếu có) thực hiện theo trình tự của Bộ luật Lao động."
3e. API /api/bien-ban (tạo, danh sách có lọc, xem, sửa, chốt, tải bản ký, huỷ, xem PDF, xem bản ký). Trang Biên bản, xem PDF ngay trong trang.
3f. Test: đếm lần (mốc 30 ngày, bản nháp và bản huỷ không tính, 9 vi phạm trong một biên bản = 1 lần); trùng số; sửa sau khi chốt bị chặn; khác người bị chặn; tệp sai loại, quá lớn; chữ trong PDF đúng dấu; quyền; ảnh biên bản còn sau khi dọn ảnh quá hạn; Playwright cả luồng.
Báo cáo kèm một PDF mẫu với người giả.

=== BƯỚC 4: THÔNG BÁO WEB VÀ ZALO ===
4a. Chuông trên thanh trên: số chưa đọc, danh sách, bấm mở đúng trang, đánh dấu đã đọc. WebSocket chỉ báo "có thông báo mới", trình duyệt tự gọi API lấy của mình.
4b. Vi phạm mới từ camera: báo người có quyền xác minh (web) và ZALO_CHAT_ID (Zalo). Chốt biên bản lần 2: báo tổ trưởng của người đó. Từ lần 3: báo thêm ban chỉ huy. Hai loại sau gửi cả Zalo nếu tài khoản có zalo_chat_id.
4c. Người chưa rõ tên và người lạ: mỗi camera tối đa một thông báo trong gian_cach_chua_ro_phut phút, cho cả web và Zalo.
4d. Zalo chạy luồng riêng, đọc hàng chờ trong CSDL, không làm chậm giám sát, cổng, web. Chờ cho_anh_giay giây để có ảnh rồi mới gửi; không có ảnh thì gửi chữ. Nội dung lấy từ CSDL lúc gửi. Mất mạng thì thử lại với khoảng chờ tăng dần. Tin chờ quá 24 giờ thì bỏ, ghi lỗi. Tắt cờ zalo.bat thì không tạo tin Zalo nào.
4e. Tin Zalo chỉ có: giờ, camera, lỗi vi phạm, tên hoặc "Chưa rõ danh tính", ảnh đã làm mờ người khác, số vi phạm; có đường dẫn khi đặt dia_chi_web. Không gửi clip, điểm, số điện thoại, dữ liệu sức khoẻ.
4f. Test: đúng người nhận; gộp người chưa rõ; mất mạng, hết hạn mức, ảnh lỗi; khởi động lại gửi tiếp; log không có token; sự kiện bị gộp trước khi gửi.
4g. (Bổ sung ngày 31/12/2026, lúc duyệt bước 1.) Thêm hai biến tuỳ chọn vào .env, giống GIAM_SAT_ENABLED: ZALO_ENABLED (1 = bật, 0 = tắt, không đặt = theo vi_pham.zalo.bat) và ZALO_DIA_CHI_WEB (không đặt = theo vi_pham.zalo.dia_chi_web). settings.yaml vẫn để bat: false. .env.example có hai dòng này, để trống. Có test. Đến bước 4 mới viết code.

=== BƯỚC 5: HOÀN THIỆN VÀ ĐÓNG DA6 ===
- Chi tiết công nhân: tab Vi phạm (số biên bản trong 30 ngày, danh sách vi phạm và biên bản).
- Tổng quan: số chờ xác minh và biểu đồ 7 ngày (chỉ vi phạm Đúng), dùng kiểu biểu đồ có sẵn, không thêm thư viện.
- Dữ liệu demo cho 6 vai trò trên CSDL demo, không đụng CSDL thật.
- Cập nhật docs (quy trình xử lý vi phạm, API, nghiệp vụ, hạn chế); căn cứ pháp lý ghi "cần đối chiếu văn bản gốc".
- Kịch bản thử thật cho mình: thiếu mũ -> nhận Zalo -> xác minh -> biên bản -> tải bản ký.
- (Bổ sung ngày 02/01/2027, lúc duyệt bước 4.) docs/bao_cao/cong_cu/demo_server.py phải tắt Zalo: tệp này đọc .env thật, nên khi ZALO_ENABLED=1 dữ liệu demo có thể bị gửi lên Zalo thật.
- (Bổ sung ngày 02/01/2027, lúc duyệt bước 4.) Dòng chú thích dưới ô Zalo chat id ở trang Tài khoản: ghi rõ tổ trưởng nhận từ lần 2, ban chỉ huy nhận từ lần 3. Sửa cả chỗ kiểm tra dòng này trong frontend/tests/thong_bao.spec.js.

=== BÁO CÁO CUỐI MỖI BƯỚC ===
Tệp đã đổi; số test trước và sau trên SQLite và MariaDB test; Playwright (nếu có sửa giao diện); cách mình tự thử, từng lệnh một; việc nhỏ bạn tự quyết; chỗ chưa làm được; tên commit đề xuất. Rồi DỪNG.
