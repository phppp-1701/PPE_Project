# Hệ thống giám sát và cảnh báo thiếu trang bị bảo hộ cá nhân trong xưởng lao động (IUH PPE)

Khóa luận tốt nghiệp của nhóm **Hoàng Đình Huy — Phạm Trương Hoàng Phương** (ĐH Công nghiệp TP.HCM — IUH).

Hệ thống nhận diện người và 5 trang bị bảo hộ cá nhân (**6 lớp**: người, mũ bảo hộ, áo phản quang, găng tay, kính bảo hộ, ủng/giày bảo hộ) bằng **YOLO11s (`c6_ft` + zoom)**, theo dõi từng đối tượng bằng **ByteTrack + bộ ổn định ID**, suy luận 3 trạng thái (**Có / Thiếu / Chưa xác định** với `YOLO11n-pose` và `YOLO11n-cls`), lọc vi phạm qua cửa sổ thời gian (`T_on = 5,0s`, `T_off = 2,0s`), ghi nhận vòng đời sự kiện và phát cảnh báo trên **Ứng dụng Desktop Windows (FastAPI + SQLite + WebSocket + pywebview)**.

## Cấu trúc thư mục

| Thư mục | Dùng để |
|---|---|
| `docs/` | Đặc tả hệ thống (`spec.md`), kế hoạch ứng dụng (`desktop_app_plan.md`) và nhật ký thực nghiệm |
| `data/` | Thông tin & link tải bộ dữ liệu (`data/README.md`), nhãn review (`data/ppe6/review/`), thư mục ảnh/video local |
| `configs/` | Cấu hình chuỗi xử lý (`pipeline.yaml`), vận hành desktop (`desktop.yaml`), camera (`live.yaml`), tracker (`botsort.yaml`) |
| `scripts/` | Các lệnh chạy thực nghiệm, đánh giá, benchmark, vẽ biểu đồ (`00`..`12c`) |
| `src/ppe/` | Lõi thuật toán theo từng bước xử lý (`detector`, `tracker`, `pose`, `parts`, `association`, `compliance`, `temporal`, `events`, `model_cache`) |
| `backend/` | Máy chủ FastAPI, CSDL SQLite (`db.py`), xử lý camera/video trực tiếp (`live.py`, `video_file.py`), dò cam & LAN discovery |
| `dashboard/` | Giao diện web/desktop (`index.html`, `css/`, `js/`, Apache ECharts offline) |
| `desktop/` | Vỏ ứng dụng desktop Windows (`main.py` với `pywebview`, `paths.py`, `assets/` Splash + logo IUH PPE, `ppe_monitor.spec`) |
| `samples/` | Dữ liệu mẫu nhỏ (10 ảnh test có nhãn YOLO, 2 video mẫu) để chạy thử nhanh |
| `weights/` | Link tải gói trọng số mô hình (`ppe_weights_2026-12-04.zip`, SHA256) và hướng dẫn giải nén |
| `notebooks/` | Notebook tái lập số liệu báo cáo (`report_results.ipynb`) và các notebook huấn luyện Kaggle giữ nguyên output (`training/`) |
| `outputs/` | Số liệu JSON/CSV kết quả thực nghiệm (`results/`, `train/`), và thư mục sinh ảnh/CSDL cục bộ khi chạy app |
| `tests/` | Bộ kiểm thử tự động (`pytest tests/`) |

## Đối chiếu gói nộp Khóa luận tốt nghiệp (`SourceCode_Demo/SourceCode/`)

| Yêu cầu | Vị trí trong source |
|---|---|
| Mã nguồn sản phẩm & thuật toán | `src/ppe/`, `backend/`, `dashboard/`, `desktop/`, `scripts/`, `configs/`, `tests/`, `run_app.bat` |
| Dữ liệu mẫu & link tải dữ liệu | `samples/` (10 ảnh + 2 video mẫu); link Google Drive dữ liệu train/val/test/video ở `data/README.md` |
| Trọng số mô hình đã huấn luyện | `weights/README.md` (link Google Drive `ppe_weights_2026-12-04.zip` + mã SHA256 từng file `.pt`) |
| Link Google Drive chung | https://drive.google.com/drive/folders/1hypzWtDtieDNQUF50OJAVgpGMgmNX1H8?usp=drive_link |
| Phiên bản thư viện | `requirements.txt`, `requirements-lock.txt` |
| Notebook tái lập kết quả báo cáo | `notebooks/report_results.ipynb` (đối chiếu từng Bảng/Hình Chương 4 ↔ cell ↔ script nguồn) |
| Notebook huấn luyện Kaggle | `notebooks/training/` (giữ nguyên output + bản chụp code `code_<bản>/` đúng commit lúc chạy) |
| Số liệu thực nghiệm & nhật ký | `outputs/results/`, `outputs/train/*/results.csv`, `docs/experiments/` |

## Chạy nhanh

### 1. Chạy Ứng dụng Desktop Windows (Demo sản phẩm)
- Tải gói trọng số từ `weights/README.md` giải nén vào thư mục gốc repo (`outputs/train/...` và `yolo11n-pose.pt`).
- Cài môi trường Python 3.12 (`requirements.txt`), sau đó chạy:
  ```bat
  run_app.bat
  ```
- Tài khoản đăng nhập demo:
  - Quản trị viên: `admin` / `1234` (toàn quyền cấu hình quy định PPE, cài đặt hệ thống, đóng/xóa sự kiện, đánh giá AI)
  - Nhân viên giám sát: `NV001` / `1234` (chỉ xem trực tiếp, nhắc nhở, xem thống kê; bị khóa sửa quy định, cài đặt và xóa dữ liệu)

### 2. Chạy thử chuỗi AI trên video mẫu & tái lập số liệu báo cáo
```bash
python scripts/05_run_video.py samples/videos/video24.mp4 --out outputs/results/video/sample_video24
pytest tests -q
```
- Mở `notebooks/report_results.ipynb` và chọn **Run All** để tái sinh toàn bộ bảng số liệu và hình Chương 4 từ các tệp kết quả đã chấm trong `outputs/results/`.
