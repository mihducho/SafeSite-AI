# Hướng dẫn dùng bộ prompt đại tu SafeGate

## Bộ này gồm gì

| Tệp | Dùng để làm gì |
|---|---|
| `DE_TAI_DO_AN.md` | Đặc tả đồ án sau góp ý của cô: phạm vi, công nghệ, 6 vai trò, quy tắc nghiệp vụ, bảng CSDL mới, tham số. **Chép vào gốc dự án** trước khi bắt đầu. Mọi prompt đều dựa vào tệp này. |
| `PROMPT_DA0` … `PROMPT_DA8` | 9 giai đoạn, làm lần lượt. Mỗi tệp là một lần giao việc cho trợ lý code. |
| `train_yolo26s_colab.ipynb` | Notebook train YOLO26s trên Colab (cùng dataset, cùng tham số với YOLO11s), có ô so sánh hai mô hình. |
| `train_yolo26s_ghep_sh17_colab.ipynb` | Notebook train YOLO26s trên bộ ghép 3 lớp (bộ cũ + Ultralytics Construction-PPE + SH17), có kiểm tra lớp, xoay EXIF, ảnh gần trùng, train tiếp khi Colab ngắt, so sánh các mô hình trên 4 tập test. |
| `train_yolo26s_ghep_colab.ipynb` | (Tuỳ chọn, đã thay bằng notebook SH17) Bộ ghép chỉ gồm bộ cũ + Ultralytics. |

## Trước khi bắt đầu

1. Chép `DE_TAI_DO_AN.md` vào gốc dự án `SafeSite-AI/`.
2. Chép `ppe_monitor.py` (script cũ của bạn) vào `SafeSite-AI/_tham_khao/`, DA5 sẽ tham khảo.
3. Chuẩn bị đồ: webcam USB + gậy hoặc chân đèn cao khoảng 2 m; 2–3 bộ mũ bảo hộ và áo phản quang; vài ảnh khuôn mặt in ra giấy (để thử chống giả mạo).
4. Tài khoản Zalo (để tạo Zalo Bot ở DA6). Không có cũng được: Zalo chỉ là kênh phụ.

## Cách giao việc cho trợ lý code

- **Mỗi giai đoạn mở một phiên chat mới**, gõ: "Đọc `DE_TAI_DO_AN.md` rồi làm theo tệp `PROMPT_DAx_….md`" (chép prompt vào dự án), hoặc dán nguyên nội dung prompt.
- Trợ lý sẽ **dừng ở cuối mỗi giai đoạn** để bạn duyệt. DA1 và DA7 có thêm một điểm dừng ở giữa.
- Trợ lý sẽ nhờ bạn làm vài việc bằng tay: đứng trước camera để đo, cắm webcam, gán nhãn ảnh, chạy Colab, tạo Zalo Bot. Làm theo hướng dẫn của nó.

## Thứ tự

| Bước | Giai đoạn | Việc của bạn |
|---|---|---|
| 1 | DA0 Chuẩn bị | Cắm webcam USB khi được hỏi; đứng trước camera 10 lượt để đo mốc "trước đại tu" |
| 2 | DA4 phần notebook (song song) | Ngay sau DA0, mở `train_yolo26s_colab.ipynb` trên Colab (T4 GPU) và để chạy khoảng 2–3 giờ trong lúc làm DA1–DA3. Tải thư mục `ppe_26s` và tệp `so_sanh_yolo11s_yolo26s.csv` về |
| 3 | DA1 Khuôn mặt | Thử chống giả mạo bằng ảnh trên điện thoại; đăng ký mẫu; **quyết ngưỡng** khi trợ lý đưa số đo |
| 4 | DA2 Phân quyền | Kiểm tra menu của từng vai trò |
| 5 | DA3 Hồ sơ, điều kiện | Nhập thử vài chứng chỉ, lần khám |
| 6 | DA4 YOLO26 (bản 3) | Đưa 3 thư mục `ppe_s`, `ppe_26s`, `ppe_26s_sh17` vào `weights/`; 8 video phòng lab đã quay 28/12 (xong, không xét ánh sáng); gửi `PROMPT_DA4_DOI_TAP_LAB.md` cho trợ lý; gán nhãn tập `lab_test` khoảng 120 ảnh (Person gợi ý sẵn, mũ và áo vẽ tay) |
| 7 | DA5 Giám sát lab | Quay một video thử 2–3 người theo kịch bản trợ lý đưa |
| 8 | DA6 Vi phạm, biên bản | Tạo Zalo Bot trong ứng dụng Zalo (tìm "Zalo Bot Manager"), nhắn cho bot một tin, điền `.env`, gửi thử bằng `scripts/thu_zalo.py`; xem PDF biên bản mẫu |
| 9 | DA7 Ca, tăng ca | Duyệt kết quả so kịch bản chấm công cũ (phải giống hệt) |
| 10 | DA8 Đánh giá, tài liệu, demo | Xin chữ ký đồng ý, quay các bộ dữ liệu, chạy thử demo hai lần |

Thứ tự này đặt phân quyền trước các module mới để trang mới có quyền ngay từ đầu, và đặt ca / tăng ca gần cuối vì nó đụng vào lõi tính công đang chạy đúng.

## Duyệt một giai đoạn: kiểm tra những gì

1. Dòng tổng kết test trên **SQLite và MariaDB** đều `OK`, số test không giảm.
2. Trợ lý đã **sao lưu CSDL thật** trước khi `alembic upgrade` (có tệp trong `backups/`).
3. Tự mở web thử đúng chức năng mới; đăng nhập bằng vai trò khác để thử quyền.
4. Số đo có tệp gốc trong `docs/bao_cao/ket_qua_goc/`; không có số "ước lượng".
5. `git status` không có `.env`, ảnh, video, trọng số mô hình.
6. Đồng ý thì nhắn "OK, commit và sang giai đoạn sau"; chưa ổn thì nói rõ chỗ sai, bảo sửa trước.

## Nếu thiếu thời gian

Phần **nên giữ** để đáp ứng đủ ba ý của cô: DA0, DA1, DA2, DA3, DA5, DA6, DA8.
Phần **có thể rút gọn**: DA4 (giữ YOLO11s, chỉ xuất OpenVINO), DA7 phần B (tăng ca), mục "nếu kịp" của DA3.
