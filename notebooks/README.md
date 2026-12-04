# notebooks — Notebook kết quả báo cáo và notebook Kaggle huấn luyện

## `report_results.ipynb` — Bảng số liệu và biểu đồ Chương 4 (đã chạy, giữ output)

- Đọc từ các tệp JSON / CSV kết quả đã chấm trong repo (`outputs/results/`, `outputs/train/`, `data/ppe6/c6/c6_extra/summary.json`) để tổng hợp bảng và vẽ lại biểu đồ Chương 4 (khớp `scripts/08_report_figures.ipynb`, hình PNG 200 dpi lưu vào `outputs/figures/`).
- Bảng đầu notebook đối chiếu trực tiếp từng Hình / Bảng trong báo cáo với từng cell, file kết quả và script gốc (`scripts/`).
- Giới hạn: notebook đọc lại kết quả đã chấm (không nạp trọng số `.pt`, ảnh gốc hay video để suy luận từ đầu); bước nạp dữ liệu → đánh giá nằm ở các script trong `scripts/`.

## training/ — Notebook huấn luyện (chạy trên Kaggle, giữ nguyên output)

Mỗi notebook tải về từ Kaggle, không sửa nội dung. Notebook không chứa code train: nó `git clone` repo này rồi chạy
`scripts/04_train.py` (detector) hoặc `scripts/04g_train_parts_cls.py` (bộ phân loại bộ phận). Thư mục `code_<bản>/` là
**đúng các file đã được clone và chạy**, xuất bằng `git show <commit>:<file>` từ commit mà nhánh `exp/ppe6` trỏ tới lúc chạy.

| Notebook | Huấn luyện | Input Kaggle | Code đã chạy (commit) | SHA256 `best.pt` (in ở output) | Kết quả |
|---|---|---|---|---|---|
| `c4_kaggle.ipynb` | C4: YOLO11s từ `yolo11s.pt`, 6 lớp, imgsz 960 | `khoa-luan-dataset`, `khoa-luan-ppe6-c2-final`, `khoa-luan-ppe6-c4-extra` | `code_c4/` (`ef12714`) | `98e3950d…9783b8a3` (trùng file trên máy) | Bản tiền nhiệm, Bảng 4.3, 4.4, Hình 4.1 |
| `c5_kaggle.ipynb` (+ `c5_kaggle_session_log.json`) | C5: **`c5_s960`** (GPU 0, imgsz 960) và `c5_s1280` (GPU 1), từ `yolo11s.pt`, cùng tham số C4, T4 x2 | `khoa-luan-dataset`, `khoa-luan-ppe6-c5`, `khoa-luan-ppe6-c5-extra` | `code_c5/` (`3a19e4b`) | không in (xem dưới) | **c5_s960 là bản gốc mà c6_ft tinh chỉnh từ đó**; c5_s1280 không chọn |
| `c6_kaggle.ipynb` | C6: `c6_scratch` (GPU 0, từ `yolo11s.pt`) và **`c6_ft`** (GPU 1, tinh chỉnh từ C5-s960, 40 epoch, SGD, lr0 0,002), imgsz 960, T4 x2 | `khoa-luan-dataset`, `khoa-luan-ppe6-c5`, `khoa-luan-ppe6-c6-extra` | `code_c6/` (`3a19e4b`) | c6_ft `881afaa7…3818ec8`, c6_scratch `575678ca…0c6be4` | **c6_ft đạt `c6_decision`, là detector của hệ thống** (18/11/2026) |
| `c7_m_kaggle.ipynb` | C7-m: YOLO11m, imgsz 960, DDP 2 GPU T4 | `khoa-luan-dataset`, `khoa-luan-ppe6-c5`, `khoa-luan-ppe6-c7-extra` | `code_c7_m/` (`373fa66`) | `7a8eef5d…a1ae1ea` | Không đạt `c7_decision` (ủng −0,057, kính −0,033) |
| `c8_ft_kaggle.ipynb` | C8-ft: tinh chỉnh từ c6_ft, thêm găng ngoài | `khoa-luan-ppe6-c5`, `khoa-luan-ppe6-c8-extra` | `code_c8_ft/` (`95a5be9`) | `2567b106…a3b66903` | Không đạt `c8_decision` (găng 0,674 → 0,662) |
| `c9_ft_kaggle.ipynb` | C9-ft: tinh chỉnh từ c6_ft, thêm ảnh cắt người (zoom) | `khoa-luan-ppe6-c5`, `khoa-luan-ppe6-c9-extra` | `code_c9_ft/` (`c6029c6`) | `53550044…92ba4e04` | Không đạt `c9_decision` (kính −0,059) |
| `parts_v2_kaggle.ipynb` | Bộ phân loại bộ phận bản 2, YOLO11n-cls | `khoa-luan-ppe6-parts-v2` | `code_parts_v2/` (`ded4631`) | không in; top-1 0,8976 trùng `run_info.json` | **Đang dùng cho găng** (`part_cls.weights_by_ppe.gloves`) |
| `parts_v3_kaggle.ipynb` | Bản 3 (thêm vùng thân áo) | `khoa-luan-ppe6-parts-v3` | `code_parts_v3/` (`180a23e`) | không in; top-1 0,8641 trùng | **Đang dùng làm bản mặc định** (`part_cls.weights`, cho PPE không có bản riêng) |
| `parts_v4_kaggle.ipynb` | Bản 4 (thêm vùng đầu) | `khoa-luan-ppe6-parts-v4` | `code_parts_v4/` (`474a760`) | không in; top-1 0,8391 trùng | **Đang dùng cho ủng** |
| `parts_v5_kaggle.ipynb` | Bản 5 (ảnh đầu cân bằng theo tầng) | dataset `yolo11n_cls_parts_v5` | `code_parts_v5/` (`3a19e4b`, in ở output) | không in; top-1 0,8334 trùng | **Đang dùng cho mũ** |
| `parts_v6_kaggle.ipynb` | Bộ phân loại bộ phận bản 6 (thêm ảnh kính bảo hộ), YOLO11n-cls | `yolo11n-cls-parts-v6` | `code_parts_v6/` (`55db474`) | `30c7ab37…d317a2709` (ghi ở `docs/experiments/2026-11-25_close_range_fixes.md`) | Không bật (B1: video11 kính cận báo Có sai 0 → 115 khung) |

SHA256 `c6_ft` trong output notebook trùng với file detector trong gói trọng số (`weights/README.md`) và trong
`configs/pipeline.yaml`: mô hình hệ thống dùng chính là mô hình notebook C6 train ra.

Lý do kết quả từng bản: `docs/experiments/2026-11-16_c5_detector_plan.md` (C6-C9), bảng 4.3 của báo cáo.

### Cách xác định commit

Giờ trong output notebook là giờ UTC của Kaggle. Đổi sang giờ Việt Nam (+7) để có lúc bắt đầu chạy, rồi lấy commit cuối của
`exp/ppe6` trước lúc đó (`git log main --first-parent`). Các file train (`04_train.py`, `04f_check_run.py`, `ppe6_data.py`,
`train.yaml`) chỉ đổi một lần sau ngày 16/11, ở `373fa66` (18/11 14:18):

- C5 (17/11 08:28) và C6 (khoảng 02:50 ngày 18/11) chạy trước `373fa66`, nên dùng bản `3a19e4b`.
- C7, C8, C9 dùng bản từ `373fa66` (giống hệt bản hiện tại; giữa các commit chỉ thêm mục mới vào `configs/ppe6.yaml`, không
  ảnh hưởng train). Giờ bắt đầu C9 sát hai commit 15:14, 15:16 ngày 20/11 nhưng các file train ở các commit này giống nhau.

Notebook sửa `configs/train.yaml` bằng `sed` trước khi train (đổi `model`, `epochs`, `optimizer`, ...). Tham số thật đã dùng
được `04_train.py` ghi vào `outputs/train/<tên run>/run_info.json` (có trên git), đường cong học ở `results.csv` cùng thư mục.

Nhánh `exp/ppe6` đã xóa (30/11/2026) nhưng mọi commit trên vẫn nằm trong lịch sử `main`. Muốn chạy lại: thay
`git clone -b exp/ppe6 ...` bằng `git clone ... && git checkout <commit>`.

Bộ phân loại (`04g`) không in SHA256: đối chiếu bằng top-1 và recall từng lớp in ở output với
`outputs/train/yolo11n_cls_parts_v<bản>/run_info.json` (trùng cả bốn bản). Mục `run_name` trong `configs/ppe6.yaml` của mỗi
commit đúng bằng bản đã train, khớp cách chọn commit.

Giờ bắt đầu (giờ Việt Nam) dùng để chọn commit: C4 10/11 18:03; bản 2 13/11 18:00; bản 3 13/11 22:06; bản 4 14/11 13:35;
bản 5 notebook tự in `git log -1` (`3a19e4b`).

C5 (`c5_kaggle.ipynb` = version 17 của notebook `khoaluanppe`, bắt đầu 17/11 08:28 giờ Việt Nam): Kaggle ghi "canceled after
43211.6s (timeout exceeded)" vì `c5_s1280` chưa xong khi hết 12 giờ (đang epoch 52/53). `c5_s960` đã xong trước đó: output
in `Xong: /kaggle/working/runs/yolo11s_ppe6_c5_s960` lúc 10:05 UTC. Kaggle vẫn lưu output (210,65 MB) của version bị hủy;
trọng số trên máy tải từ output đó (17/11 21:31 giờ Việt Nam, sau lúc hủy). Bước `04f_check_run` nằm sau vòng chờ nên chưa
chạy, vì vậy notebook không in SHA256. `c5_kaggle_session_log.json` là log phiên Kaggle (nút Download Logs, mảng
`{stream_name, time, data}`); đổi đuôi `.log` thành `.json` vì `.gitignore` bỏ qua `*.log`. Kết quả lượt chạy:
`outputs/train/yolo11s_ppe6_c5_s960/run_info.json`, `results.csv`. Version 16 (C5 lỗi ngay, không có `best.pt`) không đưa vào.
