# Benchmark (2026-11-20T12:12:13)

Phạm vi: Pipeline stage full (detector, tracker, pose, parts, association, compliance, temporal, events, ảnh minh chứng); không vẽ, không ghi video, không frames.csv, không backend; latency không gồm giải mã khung; GPU từ nvidia-smi lấy mẫu.

Video video3, video4, video5, video6; 2 lượt lặp; bỏ 30 khung đầu mỗi video khỏi thống kê; nvidia-smi mỗi 500 ms. Môi trường: NVIDIA GeForce RTX 3050 Laptop GPU, torch 2.11.0+cu128, ultralytics 8.4.189.

Giá trị: trung bình ± độ lệch chuẩn giữa các lượt lặp.

| Chỉ số | c6_ft | zoom_n1 | zoom_n2 | zoom_n3 | Chênh (sau − đầu) |
|---|---|---|---|---|---|
| Latency TB (ms) | 36.0 ± 0.2 | 49.5 ± 0.2 | 42.8 ± 0.2 | 40.6 ± 0.0 | +4.5 (+12.5%) |
| P95 latency, video cao nhất (ms) | 54.4 ± 0.8 | 91.1 ± 1.7 | 83.3 ± 0.3 | 80.3 ± 0.1 | +25.9 (+47.6%) |
| FPS xử lý | 27.74 ± 0.12 | 20.19 ± 0.08 | 23.36 ± 0.09 | 24.65 ± 0.02 | -3.09 (-11.2%) |
| FPS gồm giải mã | 24.73 ± 0.12 | 18.73 ± 0.06 | 21.46 ± 0.10 | 22.55 ± 0.00 | -2.18 (-8.8%) |
| GPU util TB (%) | 36.6 ± 0.4 | 43.0 ± 0.4 | 40.9 ± 0.9 | 39.3 ± 0.7 | +2.6 (+7.2%) |
| VRAM GPU tăng so với nền, đỉnh (MiB) | 272 ± 1 | 296 ± 1 | 294 ± 1 | 295 ± 0 | +22 (+8.3%) |
| PyTorch reserved đỉnh (MiB) | 184 ± 0 | 198 ± 0 | 198 ± 0 | 198 ± 0 | +14 (+7.6%) |
| PyTorch allocated đỉnh (MiB) | 151 ± 0 | 170 ± 0 | 170 ± 0 | 170 ± 0 | +18 (+12.2%) |

Thời gian trung bình từng bước (ms, gộp mọi lượt và video, có trọng số số khung):

| Bước | c6_ft | zoom_n1 | zoom_n2 | zoom_n3 |
|---|---|---|---|---|
| association | 0.05 | 0.06 | 0.05 | 0.05 |
| compliance | 0.59 | 0.60 | 0.60 | 0.59 |
| detector | 16.31 | 29.80 | 23.07 | 20.86 |
| parts | 10.57 | 10.51 | 10.53 | 10.51 |
| pose | 7.84 | 7.84 | 7.86 | 7.87 |
| temporal_events | 0.26 | 0.26 | 0.26 | 0.26 |
| tracker | 0.38 | 0.41 | 0.39 | 0.39 |

Kiểm tra: video3: cùng số khung True ([1950]), số sự kiện {'c6_ft': [7], 'zoom_n1': [7], 'zoom_n2': [7], 'zoom_n3': [7]}; video4: cùng số khung True ([349]), số sự kiện {'c6_ft': [3], 'zoom_n1': [3], 'zoom_n2': [3], 'zoom_n3': [3]}; video5: cùng số khung True ([219]), số sự kiện {'c6_ft': [2], 'zoom_n1': [2], 'zoom_n2': [2], 'zoom_n3': [2]}; video6: cùng số khung True ([206]), số sự kiện {'c6_ft': [2], 'zoom_n1': [2], 'zoom_n2': [2], 'zoom_n3': [2]}
