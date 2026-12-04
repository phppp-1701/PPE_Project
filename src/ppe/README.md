# src/ppe — Code chính

Mỗi file ứng với một bước xử lý:

| File | Việc |
|---|---|
| `__init__.py` | Kiểu dữ liệu dùng chung (`Det`, `Track`, ba trạng thái), đọc `configs/pipeline.yaml`, báo lỗi khi tham số còn null |
| `detector.py` | Chạy YOLO11s, trả về hộp người và PPE; `ppe_source` = `full` (PPE dò cả khung), `crop` (PPE dò trên ảnh cắt từng người) hoặc `auto` (ảnh cắt cho người nhỏ, cả khung cho người lớn); `zoom` (C9, tùy chọn): dò lại găng, kính, ủng trên ảnh cắt người lớn ở 640 rồi gộp với PPE cả khung bằng NMS |
| `tracker.py` | Chạy ByteTrack cho hộp người |
| `pose.py` | Tìm cổ tay bằng YOLO11n-pose trên ảnh cắt từng người (bật/tắt ở `configs/pipeline.yaml` mục `pose`) |
| `parts.py` | Bước kiểm tra thứ hai cho găng, ủng, kính: cắt ảnh tay, chân, mắt theo keypoint, phân loại bằng YOLO11n-cls (bật ở mục `part_cls`) |
| `model_cache.py` | Cache model YOLO dùng chung giữa các camera khi chạy nhiều nguồn đồng thời: load một bản theo đường dẫn trọng số, predict khoá theo model. Không đổi kết quả nhận diện |
| `association.py` | Gán mũ, áo, găng cho đúng người theo vùng cơ thể |
| `compliance.py` | Kết luận Có / Thiếu / Chưa xác định (cờ `compliance.unknown_as_missing` trong `pipeline.py`: chỉ cho ablation hậu kiểm SSRC, coi Chưa xác định là Thiếu; mặc định tắt) |
| `display.py` | Lớp hiển thị (A2, 25/11/2026): làm mượt ô trạng thái PPE vẽ trên người (`display.hold_s`); chỉ để vẽ, không đổi kết quả |
| `temporal.py` | Cửa sổ thời gian xác nhận vi phạm, khắc phục |
| `events.py` | Mở, cập nhật, đóng sự kiện cảnh báo |
| `pipeline.py` | Nối các bước trên thành một luồng; `set_required` đổi PPE bắt buộc khi đang chạy (camera trực tiếp): đóng sự kiện đang mở với lý do `policy_changed`, đếm lại từ đầu |

Người dùng không cần chạy trực tiếp các file này; các script trong `scripts/` gọi chúng.
