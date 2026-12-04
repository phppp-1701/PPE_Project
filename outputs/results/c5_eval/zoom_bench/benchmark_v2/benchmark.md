# Benchmark (2026-11-20T11:44:06)

Phạm vi: Pipeline stage full (detector, tracker, pose, parts, association, compliance, temporal, events, ảnh minh chứng); không vẽ, không ghi video, không frames.csv, không backend; latency không gồm giải mã khung; GPU từ nvidia-smi lấy mẫu.

Video video3, video4, video5, video6; 2 lượt lặp; bỏ 30 khung đầu mỗi video khỏi thống kê; nvidia-smi mỗi 500 ms. Môi trường: NVIDIA GeForce RTX 3050 Laptop GPU, torch 2.11.0+cu128, ultralytics 8.4.189.

Giá trị: trung bình ± độ lệch chuẩn giữa các lượt lặp.

| Chỉ số | c6_ft | zoom_n1 | zoom_n2 | zoom_n3 | Chênh (sau − đầu) |
|---|---|---|---|---|---|
| Latency TB (ms) | 35.9 ± 0.0 | 60.5 ± 0.0 | 53.8 ± 0.0 | 51.9 ± 0.0 | +16.0 (+44.4%) |
| P95 latency, video cao nhất (ms) | 53.2 ± 0.7 | 77.4 ± 0.8 | 78.3 ± 2.9 | 76.0 ± 1.0 | +22.9 (+43.0%) |
| FPS xử lý | 27.85 ± 0.02 | 16.54 ± 0.00 | 18.60 ± 0.00 | 19.28 ± 0.01 | -8.57 (-30.8%) |
| FPS gồm giải mã | 24.81 ± 0.02 | 15.07 ± 0.00 | 16.77 ± 0.01 | 17.33 ± 0.02 | -7.48 (-30.2%) |
| GPU util TB (%) | 37.7 ± 0.1 | 35.2 ± 0.5 | 34.0 ± 0.2 | 32.5 ± 1.2 | -5.1 (-13.6%) |
| VRAM GPU tăng so với nền, đỉnh (MiB) | 272 ± 1 | 352 ± 2 | 354 ± 0 | 354 ± 0 | +82 (+29.9%) |
| PyTorch reserved đỉnh (MiB) | 184 ± 0 | 252 ± 0 | 252 ± 0 | 252 ± 0 | +68 (+37.0%) |
| PyTorch allocated đỉnh (MiB) | 151 ± 0 | 179 ± 0 | 179 ± 0 | 179 ± 0 | +28 (+18.4%) |

Thời gian trung bình từng bước (ms, gộp mọi lượt và video, có trọng số số khung):

| Bước | c6_ft | zoom_n1 | zoom_n2 | zoom_n3 |
|---|---|---|---|---|
| association | 0.05 | 0.05 | 0.05 | 0.05 |
| compliance | 0.59 | 0.60 | 0.60 | 0.60 |
| detector | 16.31 | 40.95 | 34.17 | 32.29 |
| parts | 10.47 | 10.45 | 10.44 | 10.45 |
| pose | 7.81 | 7.72 | 7.80 | 7.78 |
| temporal_events | 0.26 | 0.26 | 0.26 | 0.26 |
| tracker | 0.38 | 0.38 | 0.38 | 0.38 |

Kiểm tra: video3: cùng số khung True ([1950]), số sự kiện {'c6_ft': [7], 'zoom_n1': [7], 'zoom_n2': [7], 'zoom_n3': [7]}; video4: cùng số khung True ([349]), số sự kiện {'c6_ft': [3], 'zoom_n1': [3], 'zoom_n2': [3], 'zoom_n3': [3]}; video5: cùng số khung True ([219]), số sự kiện {'c6_ft': [2], 'zoom_n1': [2], 'zoom_n2': [2], 'zoom_n3': [2]}; video6: cùng số khung True ([206]), số sự kiện {'c6_ft': [2], 'zoom_n1': [2], 'zoom_n2': [2], 'zoom_n3': [2]}
