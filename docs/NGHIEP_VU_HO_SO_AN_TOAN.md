# Nghiệp vụ hồ sơ an toàn và điều kiện vào làm (DA3)

Tài liệu này mô tả quy tắc **điều kiện vào làm** mà SafeGate dùng từ DA3 (23/12/2026, nhánh `do-an`; các quyết định khi
duyệt DA3 ngày 24/12/2026 ở `DE_TAI_DO_AN.md` mục 13) và việc cấp phát đồ bảo hộ (mục 7): một công nhân ở một
ngày được xếp **xanh**, **vàng** hoặc **đỏ** theo chứng chỉ huấn luyện, khám sức khoẻ và hợp đồng. Màu này hiện ở danh
sách công nhân, trang chi tiết, Tổng quan, Việc cần xử lý, và được xét ở cổng trước khi ghi VÀO.

- Mã nguồn: `app/services/dieu_kien.py` (quy tắc), `app/services/ho_so.py` (thêm, sửa hồ sơ), `app/routers/ho_so.py` (API).
- Ghi công ở cổng: `docs/LOGIC_CHAM_CONG.md` mục 2.1, 2.4. Việc cần xử lý: mục 14.2. Đề tài: `DE_TAI_DO_AN.md` mục 6.3.
- Test: `tests/test_ho_so_an_toan.py` (H1–H22), `tests/test_cap_phat_bao_ho.py` (B1–B7). Các ví dụ dưới đây lấy đúng từ test, **dữ liệu giả**, không phải người thật.

## 1. Căn cứ

Danh mục chứng chỉ ban đầu (`scripts/khoi_tao_danh_muc.py`) dựa trên:

- NĐ 44/2016/NĐ-CP (sửa bởi NĐ 140/2018/NĐ-CP): 6 nhóm huấn luyện an toàn, vệ sinh lao động; nhóm 3 là người làm công việc
  có yêu cầu nghiêm ngặt về an toàn, được cấp thẻ an toàn, hạn 2 năm; nhóm 4 huấn luyện định kỳ hằng năm.
- Luật An toàn, vệ sinh lao động 2015, Điều 21: khám sức khoẻ ít nhất mỗi năm một lần; nghề nặng nhọc, độc hại, nguy hiểm,
  người khuyết tật, chưa thành niên, cao tuổi: 6 tháng một lần.

**Theo quy định hiện hành, cần đối chiếu văn bản gốc.** Cán bộ sửa được danh mục trên trang "Danh mục chứng chỉ".

| Loại (danh mục ban đầu) | Tên ngắn trên màn hình | Nhóm áp dụng | Thời hạn |
|---|---|---|---|
| Huấn luyện an toàn, vệ sinh lao động nhóm 3 (thẻ an toàn) | Thẻ an toàn nhóm 3 | 3 | 24 tháng |
| Huấn luyện an toàn, vệ sinh lao động nhóm 4 | Huấn luyện an toàn nhóm 4 | 4 | 12 tháng |

Chạy lại script không tạo bản trùng (so theo tên). Danh mục rỗng thì không ai thiếu chứng chỉ.

## 2. Dữ liệu một công nhân

| Mục | Ý nghĩa |
|---|---|
| `nhom_huan_luyen` | 1–6, mặc định 4. Quyết định chứng chỉ nào bắt buộc |
| `kham_6_thang` | do nhân sự đặt (không tự suy ra từ tuổi); bật thì hạn khám tiếp = ngày khám + 6 tháng, tắt thì + 12 tháng. **Đổi cờ** thì ngày khám tiếp của **lần khám mới nhất** được tính lại ngay (kể cả khi ngày đó từng sửa tay), kết quả giữ tạm bị xoá, nhật ký ghi "đổi chu kỳ khám" (không ghi ngày, không ghi kết luận); các lần khám cũ hơn giữ nguyên |
| Chứng chỉ | loại, số hiệu, nơi cấp, ngày cấp, ngày hết hạn (mặc định ngày cấp + thời hạn của loại, sửa được), trạng thái hiệu lực / thu hồi, tệp scan |
| Khám sức khoẻ | ngày khám, nơi khám, kết luận đủ / không đủ sức khoẻ, ngày khám tiếp, tệp scan. **Dữ liệu nhạy cảm** |
| Hợp đồng | số hợp đồng, loại (xác định / không xác định thời hạn), ngày bắt đầu, ngày kết thúc, tệp scan |

Tệp scan chỉ nhận JPG, PNG, PDF (kiểm tra nội dung tệp, không chỉ đuôi), không lớn hơn `web.max_upload_mb`; lưu ở
`data/ho_so/` (không đưa vào git) và chỉ tải được qua API có kiểm tra quyền.

## 3. Quy tắc màu

Xét **một công nhân ở một ngày** (gọi là ngày xét). `bao_truoc_ngay` mặc định 30.

### 3.1. Chứng chỉ

1. Chứng chỉ **bắt buộc** = các loại đang dùng có nhóm huấn luyện của công nhân trong "nhóm áp dụng".
2. Một chứng chỉ **còn hạn** khi: đang hiệu lực (chưa thu hồi), đã cấp (ngày cấp không sau ngày xét), và ngày hết hạn trống
   hoặc **không trước** ngày xét. Nghĩa là **còn hạn cả ngày hết hạn**.
3. Nhiều chứng chỉ cùng loại: lấy cái **hết hạn muộn nhất**.
4. Loại bắt buộc không có chứng chỉ còn hạn → **đỏ**: "{loại} hết hạn ngày …" nếu từng có, ngược lại "Chưa có chứng chỉ: {loại}".
5. Còn hạn nhưng hết hạn trong `bao_truoc_ngay` ngày tới → **vàng**: "{loại} còn N ngày (hết hạn …)".

### 3.2. Khám sức khoẻ (khi `dieu_kien.bat_buoc_kham_suc_khoe`, mặc định bật)

1. Lấy lần khám **mới nhất** có ngày khám không sau ngày xét.
2. Không có lần nào, kết luận "không đủ sức khoẻ", hoặc ngày khám tiếp **trước** ngày xét → **đỏ**.
3. Ngày khám tiếp trong `bao_truoc_ngay` ngày tới → **vàng**.
4. Mọi lý do sức khoẻ là **nhạy cảm**: chỉ Quản trị và Nhân sự (quyền `suc_khoe.chi_tiet`) thấy câu cụ thể.

### 3.3. Hợp đồng (khi `dieu_kien.bat_buoc_hop_dong`, mặc định tắt)

Không có hợp đồng phủ ngày xét → **đỏ**. Hợp đồng đang phủ (kể cả hợp đồng nối tiếp ngay sau) hết hạn trong
`bao_truoc_ngay` ngày tới → **vàng**. Hai hợp đồng của một người không được chồng thời gian.

### 3.4. Kết luận

- **Đỏ**: có ít nhất một lý do đỏ.
- **Vàng**: không đỏ, có ít nhất một lý do vàng.
- **Xanh**: còn lại.

Lý do đỏ đứng trước lý do vàng.

## 4. Ở cổng

Chỉ xét **lượt VÀO sắp được ghi**. Lượt RA không xét (người đỏ vẫn ra được). Áp dụng ở cả hai chế độ cổng.

| Màu | `dieu_kien.che_do = canh_bao` (mặc định) | `dieu_kien.che_do = chan` |
|---|---|---|
| Xanh | ghi VÀO như trước | ghi VÀO như trước |
| Vàng | ghi VÀO, dòng nhắc, dải vàng | ghi VÀO, dòng nhắc, dải vàng |
| Đỏ | ghi VÀO, dòng nhắc, dải vàng | **không ghi**, lý do `khong_du_dieu_kien`, màn hình đỏ |

Mặc định là `canh_bao` nên **không chặn ai** khi chưa nhập hồ sơ. Câu trên màn hình cổng:

- mọi lý do quyết định màu đều **không** nhạy cảm → nêu cụ thể;
- có lý do sức khoẻ → câu chung "hồ sơ an toàn chưa đủ, mời gặp cán bộ", không nói là sức khoẻ.

Màn hình cổng, sự kiện WebSocket, log và `ppe_checks.detail` **không** chứa kết luận sức khoẻ. `detail.dieu_kien` chỉ lưu
`{mau, ly_do: [mã]}`, mọi lý do sức khoẻ thay bằng mã chung `ho_so_suc_khoe`.

Kết quả một người ở một ngày được đệm trong bộ nhớ (tối đa 600 giây). Thêm, sửa, thu hồi chứng chỉ, khám, hợp đồng, hoặc
đổi nhóm huấn luyện thì xoá đệm của người đó ngay; sửa danh mục thì xoá đệm của mọi người.

## 5. Ai thấy gì

| Vai trò | Màu điều kiện | Chứng chỉ, đồ bảo hộ | Sức khoẻ | Hợp đồng | Việc cần xử lý (mục hồ sơ) |
|---|---|---|---|---|---|
| Quản trị, Nhân sự | có, đủ lý do | xem, sửa | xem, sửa | xem, sửa | mọi loại |
| Giám sát an toàn | có; lý do sức khoẻ ở dạng chung "Hồ sơ sức khoẻ cần cập nhật" | xem, sửa | không | không | chứng chỉ, đồ bảo hộ |
| Ban chỉ huy | như Giám sát an toàn | xem | không | không | chứng chỉ, đồ bảo hộ (nút "Xem") |
| Tổ trưởng | như trên, chỉ tổ mình | xem tổ mình | không | không | chứng chỉ, đồ bảo hộ của tổ mình (nút "Xem") |
| Bảo vệ | có quyền `dieu_kien.xem` nhưng không vào được danh sách công nhân; chỉ thấy dải vàng ở màn hình cổng | không | không | không | không mở được trang |

Giám sát an toàn mở được Tổng quan (quyết định duyệt DA3): chỉ thấy số công nhân, Việc cần xử lý, trạng thái cổng, điều
kiện vào làm và danh sách sắp hết hạn; các thẻ chấm công, lượt cổng vẫn ẩn (backend không trả số liệu đó).

Mỗi thao tác thêm, sửa, thu hồi ghi nhật ký hệ thống; với sức khoẻ chỉ ghi "đã thêm / sửa bản ghi khám sức khoẻ".

## 6. Ví dụ (H1–H14)

Ngày xét 06/10/2026, `bao_truoc_ngay` = 30, bắt buộc khám, không bắt buộc hợp đồng. Người nhóm 3, đã khám còn hạn, trừ khi
ví dụ nói khác.

| Mã | Tình huống | Kết quả |
|---|---|---|
| H1 | Thẻ nhóm 3 còn 60 ngày | **Xanh**, không lý do |
| H2 | Thẻ nhóm 3 còn 10 ngày | **Vàng**: "Thẻ an toàn nhóm 3 còn 10 ngày (hết hạn 16/10/2026)". Còn 31 ngày thì xanh |
| H3 | Thẻ hết hạn hôm qua (05/10/2026) | **Đỏ**: "Thẻ an toàn nhóm 3 hết hạn ngày 05/10/2026" |
| H4 | Thẻ hết hạn đúng 06/10/2026 | Còn hạn hôm nay, **vàng**: "Thẻ an toàn nhóm 3 hết hạn hôm nay (06/10/2026)"; xét 07/10 thì đỏ |
| H5 | Hai thẻ cùng loại: một hết hạn 200 ngày trước, một còn 100 ngày | **Xanh** (theo thẻ hết hạn muộn nhất) |
| H6 | Thẻ còn hạn nhưng đã thu hồi | **Đỏ**: "Chưa có chứng chỉ: Thẻ an toàn nhóm 3". Thẻ có ngày cấp sau ngày xét cũng chưa tính |
| H7 | Nhóm 4, chỉ có thẻ nhóm 3 | **Đỏ**: "Chưa có chứng chỉ: Huấn luyện an toàn nhóm 4" |
| H8 | Nhóm 1 (danh mục không có loại nào cho nhóm 1) | Không xét chứng chỉ; **xanh** |
| H9 | Khám 01/06/2026, bật khám 6 tháng → hạn khám tiếp 01/12/2026 | Xét 01/12: **vàng**; xét 02/12: **đỏ** (nhạy cảm). Ở cổng chế độ chặn: "Nguyễn Văn An: hồ sơ an toàn chưa đủ, mời gặp cán bộ. Chưa ghi công" |
| H10 | Lần khám mới nhất kết luận không đủ | **Đỏ** (nhạy cảm). Nếu lần cũ không đủ nhưng lần mới nhất đủ: xanh |
| H11 | Chưa khám, tắt `bat_buoc_kham_suc_khoe` | Không xét khám; **xanh** |
| H12 | Ở cổng, đỏ, chế độ chặn | **Không ghi**, lý do `khong_du_dieu_kien`. Thiếu khám: câu chung như H9. Chỉ thiếu chứng chỉ: "Nguyễn Văn An: chưa có chứng chỉ: Huấn luyện an toàn nhóm 4. Chưa ghi công, mời gặp cán bộ an toàn" |
| H13 | Ở cổng, đỏ, chế độ cảnh báo | **Ghi VÀO** (màn hình xanh), dòng nhắc "Hồ sơ an toàn chưa đủ, mời gặp cán bộ" (có lý do sức khoẻ), dải vàng. Người vàng: dòng nhắc "Huấn luyện an toàn nhóm 4 còn 10 ngày (hết hạn 16/10/2026)" |
| H14 | Lượt RA của người đỏ, chế độ chặn | Vẫn **ghi RA**; lượt RA không lưu `dieu_kien` |

Các test còn lại: H15 (sửa chứng chỉ rồi quét ngay: đệm được xoá), H16 (migration), H17 (Ban chỉ huy không xem được sức
khoẻ), H18 (Việc cần xử lý theo vai trò), H19 (số truy vấn không tăng theo số người), H20 (kiểm tra dữ liệu, tệp), H21
(không lộ kết luận sức khoẻ ở sự kiện, `detail`, log), H22 (đổi "khám 6 tháng" tính lại lần khám mới nhất).

## 7. Cấp phát đồ bảo hộ (DA3 mục 5)

Bảng `cap_phat_bao_ho` (migration `0004b_cap_phat_bao_ho`), tab "Đồ bảo hộ" ở trang chi tiết công nhân. Không ảnh hưởng
màu điều kiện vào làm.

- Mỗi lần cấp một dòng: món (mũ bảo hộ, áo phản quang, giày bảo hộ, găng tay bảo hộ, dây đai an toàn, khác), cỡ, số
  lượng (1–100), ngày cấp (không ở tương lai), hạn thay (bỏ trống = không theo dõi; có thì phải sau ngày cấp), đã ký
  nhận, ghi chú. Công nhân đã nghỉ việc không cấp phát được. Thêm, sửa ghi nhật ký hệ thống.
- **Lần cấp mới nhất của cùng món thay cho các lần trước** (lần cũ: "Đã thay"). Món "khác" tính chung một nhóm.
- Việc cần xử lý "Đồ bảo hộ đến hạn thay": lần mới nhất của mỗi món có hạn thay trong `dieu_kien.bao_truoc_ngay` ngày
  tới (vàng) hoặc đã qua (đỏ). Ví dụ: "Áo phản quang cỡ XL: còn 8 ngày đến hạn thay (…)", "Dây đai an toàn: quá hạn
  thay (hạn …)". Cấp một chiếc mới thì mục biến mất.
- **Quyền: theo quyền Chứng chỉ, huấn luyện an toàn** (quyết định 27/12/2026, dòng "Cấp phát đồ bảo hộ" ở mục 5 của
  `DE_TAI_DO_AN.md`). Cùng là hồ sơ an toàn, cùng người quản lý, nên không có mã quyền riêng:
  - xem tab Đồ bảo hộ và mục "Đồ bảo hộ đến hạn thay": `chung_chi.xem` (Quản trị, Ban chỉ huy, Giám sát an toàn,
    Nhân sự; Tổ trưởng chỉ công nhân tổ mình);
  - cấp phát, sửa: `chung_chi.sua` (Quản trị, Giám sát an toàn, Nhân sự);
  - Bảo vệ: không có (403). Test B3.
- Test: B1–B7 (`tests/test_cap_phat_bao_ho.py`).

## 8. Cấu hình (`configs/settings.yaml`)

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `dieu_kien.che_do` | `canh_bao` | `chan`: đỏ thì không ghi VÀO |
| `dieu_kien.bao_truoc_ngay` | 30 | số ngày trước hạn thì vàng; dùng cả cho hạn thay đồ bảo hộ |
| `dieu_kien.bat_buoc_kham_suc_khoe` | true | có xét khám sức khoẻ không |
| `dieu_kien.bat_buoc_hop_dong` | false | có xét hợp đồng không |
| `cap_phat_bao_ho.bat` | true | tắt: ẩn tab Đồ bảo hộ, API trả 404, không có mục Việc cần xử lý |
