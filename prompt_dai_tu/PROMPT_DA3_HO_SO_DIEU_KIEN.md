**DA3: nhà thầu, hồ sơ an toàn, sức khoẻ, hợp đồng và "điều kiện được vào làm".** Đây là phần "quản lý công nhân chuyên sâu" mà giảng viên yêu cầu: hệ thống không chỉ biết ai đến, mà biết **người đó có đủ điều kiện làm việc an toàn hay không**, và nhắc trước khi giấy tờ hết hạn.

**Quy tắc làm việc (bắt buộc):**
- Đọc `DE_TAI_DO_AN.md` mục 5, 6.3, 6.9, 7, 8, 11; code `app/models.py`, `app/services/cong_nhan.py`, `cham_cong.py` (điểm nối `kiem_tra_dieu_kien_vao_lam` từ DA1), `bao_cao.py` (`viec_can_xu_ly`, `tong_quan`), `app/quyen.py` (DA2), các trang công nhân, tổ đội, tổng quan.
- Test cũ (350 + DA0–DA2) vẫn OK trên SQLite và MariaDB; không sửa kỳ vọng của test cũ. Mặc định `dieu_kien.che_do: canh_bao` nên **không chặn ai** khi chưa nhập dữ liệu.
- Đổi CSDL bằng Alembic, có `downgrade`; sao lưu CSDL thật trước khi `upgrade`.
- **Dữ liệu sức khoẻ là dữ liệu nhạy cảm**: chỉ vai trò có quyền xem chi tiết; không đưa vào log, sự kiện WebSocket, màn hình cổng, Telegram, tài liệu.
- Tệp scan (chứng chỉ, giấy khám) lưu ở `data/ho_so/` (không đưa vào git), chỉ trả qua API có kiểm tra quyền. Chỉ nhận JPG, PNG, PDF; giới hạn dung lượng theo `web.max_upload_mb`.
- Chỉ một mình bạn sửa `frontend/`. Giao diện theo hệ thống thiết kế v2.
- Không dùng `git reset --hard`, `git checkout -- .`, `git clean -fd`, `git push --force`.

## 1. CSDL (migration `0004_ho_so_an_toan`)

| Bảng | Cột chính | Ghi chú |
|---|---|---|
| `nha_thau` (mới) | `id`, `ten`, `ma_so_thue` (NULL được), `loai` (`chinh` / `phu`), `nguoi_lien_he`, `dien_thoai`, `ghi_chu`, `dang_hoat_dong` | |
| `teams` | thêm `nha_thau_id` | **Chuyển dữ liệu**: mỗi giá trị khác rỗng của cột chữ `contractor` thành một dòng `nha_thau` (loại `phu`), gắn lại cho tổ. **Giữ cột `contractor`** (không xoá) |
| `workers` | thêm `ngay_sinh` (NULL được), `nhom_huan_luyen` (số 1–6, mặc định 4), `kham_6_thang` (mặc định false) | `kham_6_thang` do nhân sự đặt cho nghề nặng nhọc, độc hại, nguy hiểm, người khuyết tật, chưa thành niên, cao tuổi |
| `loai_chung_chi` (mới) | `id`, `ten`, `nhom_ap_dung` (JSON danh sách nhóm; rỗng = không bắt buộc với nhóm nào), `thoi_han_thang` (NULL = không hết hạn), `mo_ta`, `dang_dung` | |
| `chung_chi` (mới) | `id`, `worker_id`, `loai_id`, `so_hieu`, `noi_cap`, `ngay_cap`, `ngay_het_han` (NULL được), `tep_scan`, `trang_thai` (`hieu_luc` / `thu_hoi`), `ghi_chu`, `nguoi_tao`, `tao_luc` | `ngay_het_han` mặc định = `ngay_cap` + `thoi_han_thang`, sửa được |
| `kham_suc_khoe` (mới) | `id`, `worker_id`, `ngay_kham`, `noi_kham`, `ket_luan` (`du` / `khong_du`), `ghi_chu`, `tep_scan`, `ngay_kham_tiep`, `nguoi_tao`, `tao_luc` | `ngay_kham_tiep` = `ngay_kham` + 6 tháng nếu `kham_6_thang`, ngược lại 12 tháng |
| `hop_dong` (mới) | `id`, `worker_id`, `so_hop_dong`, `loai` (`xac_dinh_thoi_han` / `khong_xac_dinh_thoi_han`), `ngay_bat_dau`, `ngay_ket_thuc` (NULL được), `tep_scan`, `ghi_chu` | |

Danh mục ban đầu (`scripts/khoi_tao_danh_muc.py`, chạy lại không nhân đôi; cán bộ sửa được trên web):
- "Huấn luyện an toàn, vệ sinh lao động nhóm 3 (thẻ an toàn)": nhóm [3], 24 tháng.
- "Huấn luyện an toàn, vệ sinh lao động nhóm 4": nhóm [4], 12 tháng.
Căn cứ: `DE_TAI_DO_AN.md` mục 6.3. Ghi trên trang danh mục: "Theo quy định hiện hành, cần đối chiếu văn bản gốc."

## 2. Điều kiện vào làm (`app/services/dieu_kien.py`)

1. **Hàm thuần** `danh_gia(du_lieu, ngay, cau_hinh) -> DieuKien(mau, ly_do: list[LyDo], han_gan_nhat)`; `LyDo` có `ma`, `cau` (tiếng Việt), `nhay_cam` (true với lý do sức khoẻ). Quy tắc `DE_TAI_DO_AN.md` mục 6.3:
   - chứng chỉ bắt buộc = các loại có `nhom_huan_luyen` của công nhân trong `nhom_ap_dung`; "còn hạn" khi `hieu_luc` và (`ngay_het_han` NULL hoặc ≥ ngày xét); nhiều chứng chỉ cùng loại thì lấy cái hết hạn muộn nhất;
   - sức khoẻ (khi `bat_buoc_kham_suc_khoe`): lấy lần khám **mới nhất** trước hoặc bằng ngày xét; không có, `khong_du`, hoặc `ngay_kham_tiep` < ngày xét → đỏ;
   - hợp đồng (khi `bat_buoc_hop_dong`): không có hợp đồng phủ ngày xét → đỏ;
   - vàng khi không đỏ nhưng có hạn rơi vào `bao_truoc_ngay` ngày tới;
   - câu ví dụ: "Thẻ an toàn nhóm 3 hết hạn ngày 05/01/2027", "Thẻ an toàn nhóm 3 còn 10 ngày (hết hạn 01/01/2027)", "Chưa có chứng chỉ: Huấn luyện … nhóm 4", "Khám sức khoẻ quá hạn" (nhạy cảm), "Hợp đồng hết hạn ngày …".
2. **Bản theo lô** `danh_gia_nhieu(db, worker_ids, ngay)`: đọc chứng chỉ, khám, hợp đồng của nhiều người bằng vài truy vấn gộp (dùng cho danh sách công nhân, tổng quan, Việc cần xử lý). Đếm số truy vấn trong test.
3. **Ở cổng** (cài thật điểm nối `kiem_tra_dieu_kien_vao_lam` của DA1), chỉ xét lượt VÀO sẽ được ghi:
   - đỏ + `che_do = chan` → `khong_ghi`, `action_reason = khong_du_dieu_kien`, màn hình đỏ. Câu: lý do không nhạy cảm thì nêu cụ thể ("{tên}: thẻ an toàn nhóm 3 hết hạn ngày 05/01/2027. Chưa ghi công, mời gặp cán bộ an toàn"); lý do nhạy cảm thì chỉ "{tên}: hồ sơ an toàn chưa đủ. Chưa ghi công, mời gặp cán bộ";
   - đỏ + `canh_bao`, hoặc vàng → **vẫn ghi VÀO** (màn hình xanh), `thong_bao_phu` là lời nhắc (cùng quy tắc nhạy cảm), sự kiện có cờ `canh_bao_dieu_kien` để màn hình cổng tô dải màu vàng;
   - lượt RA không xét điều kiện;
   - lưu `mau` và mã lý do (không lưu câu sức khoẻ) vào `ppe_checks.detail`;
   - kết quả của một công nhân trong một ngày được đệm trong bộ nhớ, **xoá đệm** khi chứng chỉ, khám, hợp đồng, nhóm huấn luyện của người đó thay đổi.

## 3. Nghiệp vụ và API

Quyền theo `DE_TAI_DO_AN.md` mục 5 (dùng `yeu_cau` của DA2). Mỗi thao tác thêm, sửa, thu hồi ghi `nhat_ky_he_thong` (với sức khoẻ chỉ ghi "đã thêm / sửa bản ghi khám", không ghi kết luận).

| Nhóm | API |
|---|---|
| Nhà thầu | `GET/POST /api/nha-thau`, `PATCH /api/nha-thau/{id}`; tổ đội nhận `nha_thau_id` |
| Danh mục chứng chỉ | `GET/POST /api/loai-chung-chi`, `PATCH /api/loai-chung-chi/{id}` |
| Chứng chỉ | `GET/POST /api/cong-nhan/{id}/chung-chi`, `PATCH /api/chung-chi/{id}`, `POST /api/chung-chi/{id}/thu-hoi` {ly_do}, `GET /api/chung-chi/{id}/tep` |
| Sức khoẻ | `GET/POST /api/cong-nhan/{id}/suc-khoe`, `PATCH /api/suc-khoe/{id}`, `GET /api/suc-khoe/{id}/tep` (quyền xem chi tiết sức khoẻ) |
| Hợp đồng | `GET/POST /api/cong-nhan/{id}/hop-dong`, `PATCH /api/hop-dong/{id}`, `GET /api/hop-dong/{id}/tep` |
| Điều kiện | `GET /api/cong-nhan/{id}/dieu-kien?ngay=` ; danh sách công nhân trả thêm `dieu_kien` {mau, ly_do}; người **không** có quyền xem sức khoẻ nhận lý do nhạy cảm dưới dạng chung "Hồ sơ sức khoẻ cần cập nhật" |

Kiểm tra dữ liệu (400, câu tiếng Việt): ngày hết hạn trước ngày cấp; ngày khám ở tương lai; hợp đồng kết thúc trước bắt đầu; hai hợp đồng chồng thời gian; tệp sai loại hoặc quá lớn; nhóm huấn luyện ngoài 1–6.

**Việc cần xử lý** thêm các loại (lọc theo quyền và tổ, truy vấn gộp): `chung_chi_het_han`, `chung_chi_sap_het_han`, `thieu_chung_chi`, `kham_qua_han`, `kham_sap_den_han` (hai loại này chỉ hiện với người xem được sức khoẻ), `hop_dong_het_han`, `hop_dong_sap_het_han`. Chỉ xét công nhân đang làm.

**Tổng quan** thêm: số công nhân đang làm theo màu điều kiện hôm nay; danh sách 10 mục sắp hết hạn gần nhất (không có mục sức khoẻ với người không có quyền).

## 4. Giao diện

1. Trang **Nhà thầu** (`/nha-thau`): bảng, thêm, sửa, số tổ và số công nhân đang làm của từng nhà thầu. Trang Tổ đội: chọn nhà thầu bằng ô chọn.
2. **Danh sách công nhân:** cột "Điều kiện" (Đủ điều kiện / Sắp hết hạn / Chưa đủ điều kiện, theo màu trạng thái của hệ thống thiết kế), rê chuột thấy lý do; lọc theo điều kiện và theo nhà thầu.
3. **Chi tiết công nhân:**
   - đầu trang: thẻ điều kiện hôm nay với lý do;
   - phần hồ sơ thêm ngày sinh, nhóm huấn luyện (ô chọn 1–6 có mô tả ngắn từng nhóm), "Khám 6 tháng một lần";
   - tab mới **Hồ sơ an toàn**: danh sách chứng chỉ (loại, số hiệu, ngày cấp, hết hạn, còn bao nhiêu ngày, trạng thái, xem scan), thêm / sửa / thu hồi;
   - tab mới **Sức khoẻ** (chỉ hiện với người có quyền): các lần khám, lần khám tiếp theo, thêm / sửa;
   - tab mới **Hợp đồng**.
4. **Cài đặt → Danh mục chứng chỉ:** sửa tên, nhóm áp dụng, thời hạn.
5. **Màn hình cổng:** dải nhắc màu vàng dưới ô kết quả khi có `canh_bao_dieu_kien`; câu đỏ khi bị chặn.
6. **Việc cần xử lý:** ô lọc cho các loại mới; nút "Mở hồ sơ an toàn" đưa tới đúng tab.
7. `npm run build`; Playwright mở các trang mới không lỗi console.

## 5. Nếu kịp: cấp phát đồ bảo hộ

Bảng `cap_phat_bao_ho` (`worker_id`, `mon` (`mu`, `ao_phan_quang`, `giay`, `gang_tay`, `day_dai_an_toan`, `khac`), `co`, `so_luong`, `ngay_cap`, `han_thay`, `da_ky_nhan`, `ghi_chu`), migration riêng `0004b`. Tab "Đồ bảo hộ" ở chi tiết công nhân; Việc cần xử lý `bao_ho_den_han_thay`. Làm sau khi phần 1–4 xong và mình đã duyệt.

## 6. Test bắt buộc

| Mã | Tình huống | Mong đợi |
|---|---|---|
| H1 | Nhóm 3, thẻ nhóm 3 còn hạn 60 ngày, khám còn hạn | Xanh |
| H2 | Thẻ còn 10 ngày | Vàng, câu "còn 10 ngày" |
| H3 | Thẻ hết hạn hôm qua | Đỏ |
| H4 | Thẻ hết hạn đúng ngày xét | Còn hạn (tính cả ngày hết hạn) |
| H5 | Hai thẻ cùng loại, một hết hạn một còn hạn | Theo thẻ hết hạn muộn nhất |
| H6 | Thẻ bị thu hồi | Coi như không có |
| H7 | Nhóm 4, chỉ có thẻ nhóm 3 | Đỏ "Chưa có chứng chỉ … nhóm 4" |
| H8 | Nhóm 1, không loại nào áp dụng | Không xét chứng chỉ |
| H9 | Khám 01/06, `kham_6_thang` → hạn 01/12; xét 02/12 | Đỏ, lý do nhạy cảm |
| H10 | Khám mới nhất `khong_du` | Đỏ |
| H11 | `bat_buoc_kham_suc_khoe = false` | Không xét khám |
| H12 | Cổng, đỏ, `chan` | `khong_ghi`, `khong_du_dieu_kien`, câu không lộ sức khoẻ |
| H13 | Cổng, đỏ, `canh_bao` | `ghi_vao`, có `thong_bao_phu`, cờ `canh_bao_dieu_kien` |
| H14 | Cổng, lượt RA của người đỏ + `chan` | Vẫn `ghi_ra` |
| H15 | Sửa chứng chỉ rồi quét ngay | Đệm được xoá, kết quả mới |
| H16 | Migration: hai tổ cùng `contractor` "Cty A", một tổ rỗng | 1 nhà thầu "Cty A" gắn cho 2 tổ; cột `contractor` còn nguyên; downgrade được |
| H17 | Ban chỉ huy gọi API sức khoẻ; danh sách công nhân với lý do sức khoẻ | 403; lý do hiện dạng chung |
| H18 | Việc cần xử lý: thẻ sắp hết hạn, khám quá hạn, theo vai trò | Đúng loại; người không có quyền không thấy mục sức khoẻ |
| H19 | `danh_gia_nhieu` 50 công nhân | Số truy vấn cố định, không tăng theo số người |
| H20 | Kiểm tra dữ liệu (ngày sai, tệp sai loại, hợp đồng chồng) | 400 đúng câu |
| H21 | Sự kiện WebSocket, `ppe_checks.detail`, log | Không có kết luận sức khoẻ |

## 7. Báo cáo cuối DA3 (rồi dừng chờ mình xác nhận)

- Tệp đã đổi; migration; đã sao lưu và `upgrade` CSDL thật chưa.
- Số test trước / sau; Playwright; ảnh: danh sách công nhân có cột Điều kiện, tab Hồ sơ an toàn, màn hình cổng có dải nhắc, Việc cần xử lý.
- Cập nhật `docs/LOGIC_CHAM_CONG.md` mục 2 (điều kiện ghi VÀO mới) và 14.2; tạo `docs/NGHIEP_VU_HO_SO_AN_TOAN.md` (quy tắc mục 2 kèm ví dụ H1–H14). Commit.
