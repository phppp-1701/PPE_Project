# Benchmark (2026-11-20T11:18:43)

Phạm vi: Pipeline stage full (detector, tracker, pose, parts, association, compliance, temporal, events, ảnh minh chứng); không vẽ, không ghi video, không frames.csv, không backend; latency không gồm giải mã khung; GPU từ nvidia-smi lấy mẫu.

Video video3, video4, video5, video6; 3 lượt lặp; bỏ 30 khung đầu mỗi video khỏi thống kê; nvidia-smi mỗi 500 ms. Môi trường: NVIDIA GeForce RTX 3050 Laptop GPU, torch 2.11.0+cu128, ultralytics 8.4.189.

Giá trị: trung bình ± độ lệch chuẩn giữa các lượt lặp.

| Chỉ số | c6_ft | c6_ft_zoom | Chênh (sau − đầu) |
|---|---|---|---|
| Latency TB (ms) | 36.3 ± 0.4 | 187.3 ± 0.1 | +151.0 (+415.8%) |
| P95 latency, video cao nhất (ms) | 54.5 ± 0.5 | 339.9 ± 4.0 | +285.4 (+524.1%) |
| FPS xử lý | 27.54 ± 0.32 | 5.34 ± 0.00 | -22.20 (-80.6%) |
| FPS gồm giải mã | 24.58 ± 0.26 | 5.16 ± 0.00 | -19.41 (-79.0%) |
| GPU util TB (%) | 36.3 ± 0.6 | 29.5 ± 0.5 | -6.8 (-18.8%) |
| VRAM GPU tăng so với nền, đỉnh (MiB) | 273 ± 1 | 668 ± 18 | +395 (+144.8%) |
| PyTorch reserved đỉnh (MiB) | 184 ± 0 | 578 ± 0 | +394 (+214.1%) |
| PyTorch allocated đỉnh (MiB) | 151 ± 0 | 502 ± 0 | +350 (+231.3%) |

Thời gian trung bình từng bước (ms, gộp mọi lượt và video, có trọng số số khung):

| Bước | c6_ft | c6_ft_zoom |
|---|---|---|
| association | 0.05 | 0.06 |
| compliance | 0.59 | 0.70 |
| detector | 16.40 | 164.96 |
| parts | 10.65 | 11.98 |
| pose | 7.92 | 8.79 |
| temporal_events | 0.26 | 0.33 |
| tracker | 0.38 | 0.43 |

Kiểm tra: video3: cùng số khung True ([1950]), số sự kiện {'c6_ft': [7], 'c6_ft_zoom': [7]}; video4: cùng số khung True ([349]), số sự kiện {'c6_ft': [3], 'c6_ft_zoom': [3]}; video5: cùng số khung True ([219]), số sự kiện {'c6_ft': [2], 'c6_ft_zoom': [2]}; video6: cùng số khung True ([206]), số sự kiện {'c6_ft': [2], 'c6_ft_zoom': [2]}
