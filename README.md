# Hệ thống giám sát và cảnh báo thiếu trang bị bảo hộ cá nhân trong xưởng lao động

Khóa luận của nhóm Định Huy, Hoàng Phương.

Hệ thống đọc video từ một camera, phát hiện người và trang bị bảo hộ (6 lớp: người, mũ bảo hộ, áo phản quang, găng tay bảo hộ,
kính bảo hộ, ủng bảo hộ) bằng YOLO11s, theo dõi từng người bằng ByteTrack, kết luận mỗi người Có / Thiếu / Chưa xác định từng loại trang bị, xác nhận vi phạm theo thời gian và ghi mỗi đợt vi phạm thành một cảnh báo hiển thị trên dashboard.

## Thư mục

| Thư mục | Dùng để |
|---|---|
| `docs/` | Đặc tả hệ thống (`spec.md`) và nhật ký thực nghiệm |
| `data/` | Dữ liệu ảnh gốc, bộ dữ liệu bốn lớp, video kiểm thử |
| `configs/` | Cấu hình và ngưỡng, sửa ở đây thay vì sửa code |
| `scripts/` | Các lệnh chạy, đánh số theo thứ tự làm |
| `src/ppe/` | Code chính, mỗi file một bước xử lý |
| `backend/` | API và cơ sở dữ liệu cảnh báo |
| `dashboard/` | Trang web xem cảnh báo |
| `outputs/` | Kết quả máy sinh ra |
| `tests/` | Kiểm thử tự động |
| `samples/` | Dữ liệu mẫu nhỏ (10 ảnh test có nhãn, 2 video) để chạy thử khi không có bộ dữ liệu đầy đủ |
| `weights/` | Link tải trọng số mô hình và nơi đặt file sau khi giải nén |
| `notebooks/` | Notebook Kaggle đã chạy (giữ output) và đúng phần code mỗi notebook đã clone để chạy |

Mỗi thư mục có README riêng giải thích chi tiết.

## Nộp khóa luận

Toàn bộ repo này là thư mục `SourceCode/` trong gói nộp (`SourceCode_Demo/SourceCode/`). Đối chiếu với yêu cầu mục 4:

| Yêu cầu | Ở đâu |
|---|---|
| Mã nguồn của sản phẩm | `src/ppe/`, `scripts/`, `backend/`, `dashboard/`, `configs/`, `tests/` |
| Dữ liệu mẫu hoặc link tải dữ liệu | `samples/` (mẫu); link Google Drive dữ liệu train, đánh giá, video: `data/README.md`; link và giấy phép dữ liệu gốc: `data/raw/<bộ>/README.md` |
| Mô hình | `weights/README.md` (link tải gói trọng số, SHA256) |
| Link Google Drive (trọng số, dữ liệu train, đánh giá, video) | https://drive.google.com/drive/folders/1hypzWtDtieDNQUF50OJAVgpGMgmNX1H8?usp=drive_link |
| Phiên bản thư viện | `requirements.txt`, `requirements-lock.txt` |
| Số liệu thực nghiệm | `docs/experiments/` (nhật ký, bảng), `outputs/results/` (JSON, CSV kết quả) |
| Notebook huấn luyện đã chạy | `notebooks/training/` (notebook Kaggle giữ output, code đã chạy theo commit) |

Khi nộp, lấy đúng các file có trên git bằng `git archive --format=zip -o SourceCode.zip HEAD` rồi giải nén vào
`SourceCode_Demo/SourceCode/` (không kèm `.venv/`, dữ liệu lớn, `.pt`). `HuongDanSuDung`, `Demo.mp4` làm ở phần app demo.

Cấu hình chạy chính là `configs/pipeline.yaml` = **r6** (r5 + K1 cổng kính mặt nghiêng, `docs/experiments/2026-11-30_ssrc_unknown_fix.md`).

## Quy trình

Bỏ dữ liệu vào `data/` → chỉnh số trong `configs/` → chạy lệnh trong `scripts/` → xem kết quả ở `outputs/` → ghi số liệu vào `docs/experiments/`.

Demo camera trực tiếp (webcam laptop, dashboard, bật tắt PPE bắt buộc): xem `backend/README.md`.

## Trạng thái

- [x] Bước 0: cài môi trường (Python, PyTorch GPU, Ultralytics)
- [x] Bước 1: chuẩn bị dữ liệu ảnh (26/10 - 08/11)
- [x] Bước 2: huấn luyện YOLO11s (02/11 - 12/11) — chọn r2 (`imgsz` 960), xem `docs/experiments/2026-11-03_yolo11s_r2.md`
- [x] Bước 3: chuỗi xử lý video — detector c6_ft + zoom, ByteTrack, pose, bộ phân loại bộ phận, gán PPE, ba trạng thái,
  cửa sổ thời gian, sự kiện (`configs/pipeline.yaml`)
- [x] Bước 4: API (FastAPI, SQLite, WebSocket `/ws`) và dashboard; camera trực tiếp
- [x] Bước 5: video kiểm thử và thực nghiệm — đợt sửa tầm gần (`docs/experiments/2026-11-25_close_range_fixes.md`)
- [x] Bước 6 (phần kỹ thuật): đóng băng cấu hình `28ad782`, đánh giá cuối 26/11 (test chạy một lần, Pictor, ablation,
  holdout kiểm tra sau sửa, FR) — `docs/experiments/2026-11-25_final_evaluation_plan.md`, `outputs/results/close_eval/final2/`
- [x] Gộp `exp/ppe6` vào `main` (fast-forward, người dùng đồng ý 26/11/2026)
- [x] Đợt tối ưu 27-28/11 (người dùng giao): áo theo vai, mũ zoom, bộ phân loại đầu bản 5, phủ quyết mũ theo mặt, nối
  sự kiện, găng một tay chắc chắn, tốc độ cảnh gần (ngoại lệ); sửa lỗi chấm sự kiện E; tập video độc lập có nhãn sự kiện
  `data/videos/event_eval/`. Cấu hình cuối 4, kết quả `outputs/results/close_eval/final5/`; tổng kết
  `docs/experiments/2026-11-28_tong_ket.md`. Các commit này ở `exp/ppe6`, chưa gộp lại `main`.
- [x] Round5 (28/11, `docs/experiments/2026-11-28_round5_tong_ket.md`): r5 = cuối 4 + P3. Sửa bài SSRC (30/11-01/12):
  r6 = r5 + K1, nay là `configs/pipeline.yaml`
- [x] Sắp xếp source code để nộp (04/12/2026): `samples/`, `weights/README.md`, mục "Nộp khóa luận"
- [ ] Bước 6: viết báo cáo (người dùng)
