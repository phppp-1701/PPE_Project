# weights — Trọng số mô hình

File `.pt` không đưa lên git. Tải gói trọng số rồi giải nén ở **thư mục gốc của repo**: các file sẽ tự vào đúng đường dẫn mà
`configs/pipeline.yaml` đang dùng.

Link tải: thư mục Google Drive **https://drive.google.com/drive/folders/1hypzWtDtieDNQUF50OJAVgpGMgmNX1H8?usp=drive_link**, mục `1_weights/ppe_weights_2026-12-04.zip`. Cùng thư mục có dữ liệu
train, dữ liệu đánh giá và video (xem `data/README.md`).

Gói `ppe_weights_2026-12-04.zip` (33,2 MB) gồm:

| Đường dẫn sau khi giải nén | Vai trò | SHA256 |
|---|---|---|
| `outputs/train/yolo11s_ppe6_c6_ft/weights/best.pt` | Detector YOLO11s 6 lớp (c6_ft) | `881AFAA7F858D2CF7D95D15335609851574D3A7FD59F900EC5B41B1AD3818EC8` |
| `outputs/train/yolo11n_cls_parts_v2/weights/best.pt` | Bộ phân loại tay (găng) | `A46924D05DBC095A97057DE9FD70D5222230E25ADB0B050C1E917048B1172F2D` |
| `outputs/train/yolo11n_cls_parts_v3/weights/best.pt` | Bộ phân loại bộ phận, bản mặc định | `1317CB7D00919C789CB97A2784161CD14E9065D4ECB2C61958B31EAA4B62F48C` |
| `outputs/train/yolo11n_cls_parts_v4/weights/best.pt` | Bộ phân loại chân (ủng) | `08D29990B43819B780BA89835FF5335186ACA7E3AC804CB815CAF9DEE5017526` |
| `outputs/train/yolo11n_cls_parts_v5/weights/best.pt` | Bộ phân loại đầu (mũ) | `7C66AE83A326A64D23BDEAF8751DCBBB2650D9FE6AE7F320D36D2B02E38E9D31` |
| `yolo11n-pose.pt` | YOLO11n-pose (Ultralytics, COCO), lấy vùng cơ thể | `869E83FCDFFDC7371FA4E34CD8E51C838CC729571D1635E5141E3075E9319DC0` |

SHA256 của cả gói: `8E57BDEAAB8206A65D4B32E0FB4B158A57C24B54BA979EA88DA9D1F1AB0D0A16`.

Kiểm tra sau khi tải (PowerShell): `Get-FileHash <file>`. Gói cũ `ppe_weights_2026-11-24.zip` thiếu `parts_v5`, không dùng.

Trọng số tiền huấn luyện COCO (`yolo11s.pt`, `yolo11n-cls.pt`) chỉ cần khi huấn luyện lại; Ultralytics tự tải khi cần.
