# Kết quả theo khung (2026-11-20T13:01:28)

**Nhãn:** Nhãn CVAT của người trên video chỉnh tham số (role chinh_tham_so); video2 không có thuộc tính kính, ủng nên không chấm; chọn zoom.every_n_frames (C9), 20/11/2026

Ghép người: IoU ≥ 0.5. CXĐ = Chưa xác định. "Không ghép" = hộp nhãn không ghép được người dự đoán (giữ lại, không bỏ). Số là số khung-người, không phải độ chính xác tuyệt đối.

Cấu hình: `c6_ft` = `configs/pipeline.yaml`, `zoom_n1` = `outputs/results/c5_eval/zoom_bench/pipeline_zoom_n1.yaml`, `zoom_n2` = `outputs/results/c5_eval/zoom_bench/pipeline_zoom_n2.yaml`, `zoom_n3` = `outputs/results/c5_eval/zoom_bench/pipeline_zoom_n3.yaml`

## Tổng

| Video | PPE | Cấu hình | Có đúng | /nhãn Có | Thiếu đúng | /nhãn Thiếu | Báo thiếu oan | Báo Có sai | Có→CXĐ | Thiếu→CXĐ | Thiếu trên nhãn CXĐ | Không ghép |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tổng | helmet | c6_ft | 2914 | 3165 | 444 | 508 | 13 | 23 | 202 | 34 | 0 | 43 |
| tổng | helmet | zoom_n1 | 2914 | 3165 | 444 | 508 | 13 | 23 | 202 | 34 | 0 | 43 |
| tổng | helmet | zoom_n2 | 2914 | 3165 | 444 | 508 | 13 | 23 | 202 | 34 | 0 | 43 |
| tổng | helmet | zoom_n3 | 2914 | 3165 | 444 | 508 | 13 | 23 | 202 | 34 | 0 | 43 |
| tổng | vest | c6_ft | 2430 | 2630 | 1002 | 1043 | 48 | 3 | 114 | 33 | 0 | 43 |
| tổng | vest | zoom_n1 | 2430 | 2630 | 1002 | 1043 | 48 | 3 | 114 | 33 | 0 | 43 |
| tổng | vest | zoom_n2 | 2430 | 2630 | 1002 | 1043 | 48 | 3 | 114 | 33 | 0 | 43 |
| tổng | vest | zoom_n3 | 2430 | 2630 | 1002 | 1043 | 48 | 3 | 114 | 33 | 0 | 43 |
| tổng | gloves | c6_ft | 670 | 904 | 1714 | 2072 | 0 | 0 | 234 | 332 | 159 | 43 |
| tổng | gloves | zoom_n1 | 686 | 904 | 1676 | 2072 | 0 | 1 | 218 | 369 | 130 | 43 |
| tổng | gloves | zoom_n2 | 682 | 904 | 1678 | 2072 | 0 | 1 | 222 | 367 | 156 | 43 |
| tổng | gloves | zoom_n3 | 675 | 904 | 1707 | 2072 | 0 | 0 | 229 | 339 | 133 | 43 |
| tổng | goggles | c6_ft | 349 | 438 | 2474 | 2886 | 0 | 0 | 89 | 369 | 0 | 43 |
| tổng | goggles | zoom_n1 | 357 | 438 | 2474 | 2886 | 0 | 0 | 81 | 369 | 0 | 43 |
| tổng | goggles | zoom_n2 | 353 | 438 | 2474 | 2886 | 0 | 0 | 85 | 369 | 0 | 43 |
| tổng | goggles | zoom_n3 | 353 | 438 | 2474 | 2886 | 0 | 0 | 85 | 369 | 0 | 43 |
| tổng | boots | c6_ft | 193 | 832 | 551 | 925 | 119 | 0 | 510 | 355 | 21 | 43 |
| tổng | boots | zoom_n1 | 318 | 832 | 551 | 925 | 61 | 0 | 443 | 355 | 21 | 43 |
| tổng | boots | zoom_n2 | 256 | 832 | 551 | 925 | 76 | 0 | 490 | 355 | 21 | 43 |
| tổng | boots | zoom_n3 | 237 | 832 | 551 | 925 | 76 | 0 | 509 | 355 | 21 | 43 |

## Từng video

| Video | PPE | Cấu hình | Có đúng | /nhãn Có | Thiếu đúng | /nhãn Thiếu | Báo thiếu oan | Báo Có sai | Có→CXĐ | Thiếu→CXĐ | Thiếu trên nhãn CXĐ | Không ghép |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| video3 | helmet | c6_ft | 1202 | 1268 | 444 | 508 | 13 | 23 | 17 | 34 | 0 | 43 |
| video3 | helmet | zoom_n1 | 1202 | 1268 | 444 | 508 | 13 | 23 | 17 | 34 | 0 | 43 |
| video3 | helmet | zoom_n2 | 1202 | 1268 | 444 | 508 | 13 | 23 | 17 | 34 | 0 | 43 |
| video3 | helmet | zoom_n3 | 1202 | 1268 | 444 | 508 | 13 | 23 | 17 | 34 | 0 | 43 |
| video3 | vest | c6_ft | 1188 | 1288 | 447 | 488 | 48 | 3 | 14 | 33 | 0 | 43 |
| video3 | vest | zoom_n1 | 1188 | 1288 | 447 | 488 | 48 | 3 | 14 | 33 | 0 | 43 |
| video3 | vest | zoom_n2 | 1188 | 1288 | 447 | 488 | 48 | 3 | 14 | 33 | 0 | 43 |
| video3 | vest | zoom_n3 | 1188 | 1288 | 447 | 488 | 48 | 3 | 14 | 33 | 0 | 43 |
| video3 | gloves | c6_ft | 0 | 0 | 1093 | 1428 | 0 | 0 | 0 | 309 | 158 | 43 |
| video3 | gloves | zoom_n1 | 0 | 0 | 1087 | 1428 | 0 | 0 | 0 | 315 | 129 | 43 |
| video3 | gloves | zoom_n2 | 0 | 0 | 1088 | 1428 | 0 | 0 | 0 | 314 | 155 | 43 |
| video3 | gloves | zoom_n3 | 0 | 0 | 1088 | 1428 | 0 | 0 | 0 | 314 | 132 | 43 |
| video3 | goggles | c6_ft | 0 | 0 | 1639 | 1776 | 0 | 0 | 0 | 94 | 0 | 43 |
| video3 | goggles | zoom_n1 | 0 | 0 | 1639 | 1776 | 0 | 0 | 0 | 94 | 0 | 43 |
| video3 | goggles | zoom_n2 | 0 | 0 | 1639 | 1776 | 0 | 0 | 0 | 94 | 0 | 43 |
| video3 | goggles | zoom_n3 | 0 | 0 | 1639 | 1776 | 0 | 0 | 0 | 94 | 0 | 43 |
| video3 | boots | c6_ft | 0 | 134 | 401 | 487 | 119 | 0 | 5 | 67 | 21 | 43 |
| video3 | boots | zoom_n1 | 4 | 134 | 401 | 487 | 61 | 0 | 59 | 67 | 21 | 43 |
| video3 | boots | zoom_n2 | 1 | 134 | 401 | 487 | 76 | 0 | 47 | 67 | 21 | 43 |
| video3 | boots | zoom_n3 | 1 | 134 | 401 | 487 | 76 | 0 | 47 | 67 | 21 | 43 |
| video4 | helmet | c6_ft | 882 | 1047 | 0 | 0 | 0 | 0 | 165 | 0 | 0 | 0 |
| video4 | helmet | zoom_n1 | 882 | 1047 | 0 | 0 | 0 | 0 | 165 | 0 | 0 | 0 |
| video4 | helmet | zoom_n2 | 882 | 1047 | 0 | 0 | 0 | 0 | 165 | 0 | 0 | 0 |
| video4 | helmet | zoom_n3 | 882 | 1047 | 0 | 0 | 0 | 0 | 165 | 0 | 0 | 0 |
| video4 | vest | c6_ft | 664 | 698 | 349 | 349 | 0 | 0 | 34 | 0 | 0 | 0 |
| video4 | vest | zoom_n1 | 664 | 698 | 349 | 349 | 0 | 0 | 34 | 0 | 0 | 0 |
| video4 | vest | zoom_n2 | 664 | 698 | 349 | 349 | 0 | 0 | 34 | 0 | 0 | 0 |
| video4 | vest | zoom_n3 | 664 | 698 | 349 | 349 | 0 | 0 | 34 | 0 | 0 | 0 |
| video4 | gloves | c6_ft | 465 | 698 | 0 | 0 | 0 | 0 | 233 | 0 | 1 | 0 |
| video4 | gloves | zoom_n1 | 481 | 698 | 0 | 0 | 0 | 0 | 217 | 0 | 1 | 0 |
| video4 | gloves | zoom_n2 | 477 | 698 | 0 | 0 | 0 | 0 | 221 | 0 | 1 | 0 |
| video4 | gloves | zoom_n3 | 470 | 698 | 0 | 0 | 0 | 0 | 228 | 0 | 1 | 0 |
| video4 | goggles | c6_ft | 0 | 0 | 423 | 698 | 0 | 0 | 0 | 275 | 0 | 0 |
| video4 | goggles | zoom_n1 | 0 | 0 | 423 | 698 | 0 | 0 | 0 | 275 | 0 | 0 |
| video4 | goggles | zoom_n2 | 0 | 0 | 423 | 698 | 0 | 0 | 0 | 275 | 0 | 0 |
| video4 | goggles | zoom_n3 | 0 | 0 | 423 | 698 | 0 | 0 | 0 | 275 | 0 | 0 |
| video4 | boots | c6_ft | 193 | 698 | 0 | 0 | 0 | 0 | 505 | 0 | 0 | 0 |
| video4 | boots | zoom_n1 | 314 | 698 | 0 | 0 | 0 | 0 | 384 | 0 | 0 | 0 |
| video4 | boots | zoom_n2 | 255 | 698 | 0 | 0 | 0 | 0 | 443 | 0 | 0 | 0 |
| video4 | boots | zoom_n3 | 236 | 698 | 0 | 0 | 0 | 0 | 462 | 0 | 0 | 0 |
| video5 | helmet | c6_ft | 418 | 438 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| video5 | helmet | zoom_n1 | 418 | 438 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| video5 | helmet | zoom_n2 | 418 | 438 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| video5 | helmet | zoom_n3 | 418 | 438 | 0 | 0 | 0 | 0 | 20 | 0 | 0 | 0 |
| video5 | vest | c6_ft | 372 | 438 | 0 | 0 | 0 | 0 | 66 | 0 | 0 | 0 |
| video5 | vest | zoom_n1 | 372 | 438 | 0 | 0 | 0 | 0 | 66 | 0 | 0 | 0 |
| video5 | vest | zoom_n2 | 372 | 438 | 0 | 0 | 0 | 0 | 66 | 0 | 0 | 0 |
| video5 | vest | zoom_n3 | 372 | 438 | 0 | 0 | 0 | 0 | 66 | 0 | 0 | 0 |
| video5 | gloves | c6_ft | 0 | 0 | 415 | 438 | 0 | 0 | 0 | 23 | 0 | 0 |
| video5 | gloves | zoom_n1 | 0 | 0 | 383 | 438 | 0 | 1 | 0 | 54 | 0 | 0 |
| video5 | gloves | zoom_n2 | 0 | 0 | 384 | 438 | 0 | 1 | 0 | 53 | 0 | 0 |
| video5 | gloves | zoom_n3 | 0 | 0 | 413 | 438 | 0 | 0 | 0 | 25 | 0 | 0 |
| video5 | goggles | c6_ft | 349 | 438 | 0 | 0 | 0 | 0 | 89 | 0 | 0 | 0 |
| video5 | goggles | zoom_n1 | 357 | 438 | 0 | 0 | 0 | 0 | 81 | 0 | 0 | 0 |
| video5 | goggles | zoom_n2 | 353 | 438 | 0 | 0 | 0 | 0 | 85 | 0 | 0 | 0 |
| video5 | goggles | zoom_n3 | 353 | 438 | 0 | 0 | 0 | 0 | 85 | 0 | 0 | 0 |
| video5 | boots | c6_ft | 0 | 0 | 150 | 438 | 0 | 0 | 0 | 288 | 0 | 0 |
| video5 | boots | zoom_n1 | 0 | 0 | 150 | 438 | 0 | 0 | 0 | 288 | 0 | 0 |
| video5 | boots | zoom_n2 | 0 | 0 | 150 | 438 | 0 | 0 | 0 | 288 | 0 | 0 |
| video5 | boots | zoom_n3 | 0 | 0 | 150 | 438 | 0 | 0 | 0 | 288 | 0 | 0 |
| video6 | helmet | c6_ft | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | helmet | zoom_n1 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | helmet | zoom_n2 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | helmet | zoom_n3 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | vest | c6_ft | 206 | 206 | 206 | 206 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | vest | zoom_n1 | 206 | 206 | 206 | 206 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | vest | zoom_n2 | 206 | 206 | 206 | 206 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | vest | zoom_n3 | 206 | 206 | 206 | 206 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | gloves | c6_ft | 205 | 206 | 206 | 206 | 0 | 0 | 1 | 0 | 0 | 0 |
| video6 | gloves | zoom_n1 | 205 | 206 | 206 | 206 | 0 | 0 | 1 | 0 | 0 | 0 |
| video6 | gloves | zoom_n2 | 205 | 206 | 206 | 206 | 0 | 0 | 1 | 0 | 0 | 0 |
| video6 | gloves | zoom_n3 | 205 | 206 | 206 | 206 | 0 | 0 | 1 | 0 | 0 | 0 |
| video6 | goggles | c6_ft | 0 | 0 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | goggles | zoom_n1 | 0 | 0 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | goggles | zoom_n2 | 0 | 0 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | goggles | zoom_n3 | 0 | 0 | 412 | 412 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | boots | c6_ft | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | boots | zoom_n1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | boots | zoom_n2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| video6 | boots | zoom_n3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Sự kiện

- video3, c6_ft: 7 sự kiện: #1 người 1 2.936-65.065s boots,gloves,goggles (session_ended_unverified); #2 người 2 17.518-65.065s boots,gloves,goggles,helmet,vest (session_ended_unverified); #3 người 3 19.052-65.065s boots,gloves,goggles (session_ended_unverified); #4 người 4 35.469-65.065s boots,gloves,goggles (session_ended_unverified); #5 người 5 37.471-65.065s boots,gloves,goggles,helmet (session_ended_unverified); #6 người 6 38.839-65.065s boots,gloves,goggles,vest (session_ended_unverified); #7 người 7 54.688-65.065s boots,gloves,goggles (session_ended_unverified)
- video3, zoom_n1: 7 sự kiện: #1 người 1 2.936-65.065s gloves,goggles (session_ended_unverified); #2 người 2 17.518-65.065s boots,gloves,goggles,helmet,vest (session_ended_unverified); #3 người 3 19.052-65.065s boots,gloves,goggles (session_ended_unverified); #4 người 4 35.469-65.065s boots,gloves,goggles (session_ended_unverified); #5 người 5 37.471-65.065s boots,gloves,goggles,helmet (session_ended_unverified); #6 người 6 38.839-65.065s boots,gloves,goggles,vest (session_ended_unverified); #7 người 7 54.688-65.065s boots,gloves,goggles (session_ended_unverified)
- video3, zoom_n2: 7 sự kiện: #1 người 1 2.936-65.065s boots,gloves,goggles (session_ended_unverified); #2 người 2 17.518-65.065s boots,gloves,goggles,helmet,vest (session_ended_unverified); #3 người 3 19.052-65.065s boots,gloves,goggles (session_ended_unverified); #4 người 4 35.469-65.065s boots,gloves,goggles (session_ended_unverified); #5 người 5 37.471-65.065s boots,gloves,goggles,helmet (session_ended_unverified); #6 người 6 38.839-65.065s boots,gloves,goggles,vest (session_ended_unverified); #7 người 7 54.688-65.065s boots,gloves,goggles (session_ended_unverified)
- video3, zoom_n3: 7 sự kiện: #1 người 1 2.936-65.065s gloves,goggles (session_ended_unverified); #2 người 2 17.518-65.065s boots,gloves,goggles,helmet,vest (session_ended_unverified); #3 người 3 19.052-65.065s boots,gloves,goggles (session_ended_unverified); #4 người 4 35.469-65.065s boots,gloves,goggles (session_ended_unverified); #5 người 5 37.471-65.065s boots,gloves,goggles,helmet (session_ended_unverified); #6 người 6 38.839-65.065s boots,gloves,goggles,vest (session_ended_unverified); #7 người 7 54.688-65.065s boots,gloves,goggles (session_ended_unverified)
- video4, c6_ft: 3 sự kiện: #1 người 1 0.0-11.633s goggles (session_ended_unverified); #2 người 2 0.0-11.633s vest (session_ended_unverified); #3 người 3 6.133-11.633s goggles (session_ended_unverified)
- video4, zoom_n1: 3 sự kiện: #1 người 1 0.0-11.633s goggles (session_ended_unverified); #2 người 2 0.0-11.633s vest (session_ended_unverified); #3 người 3 6.133-11.633s goggles (session_ended_unverified)
- video4, zoom_n2: 3 sự kiện: #1 người 1 0.0-11.633s goggles (session_ended_unverified); #2 người 2 0.0-11.633s vest (session_ended_unverified); #3 người 3 6.133-11.633s goggles (session_ended_unverified)
- video4, zoom_n3: 3 sự kiện: #1 người 1 0.0-11.633s goggles (session_ended_unverified); #2 người 2 0.0-11.633s vest (session_ended_unverified); #3 người 3 6.133-11.633s goggles (session_ended_unverified)
- video5, c6_ft: 2 sự kiện: #1 người 1 0.0-7.3s boots,gloves (session_ended_unverified); #2 người 2 0.0-7.3s boots,gloves (session_ended_unverified)
- video5, zoom_n1: 2 sự kiện: #1 người 1 0.0-7.3s boots,gloves (session_ended_unverified); #2 người 2 0.0-7.3s boots,gloves (session_ended_unverified)
- video5, zoom_n2: 2 sự kiện: #1 người 1 0.0-7.3s boots,gloves (session_ended_unverified); #2 người 2 0.0-7.3s boots,gloves (session_ended_unverified)
- video5, zoom_n3: 2 sự kiện: #1 người 1 0.0-7.3s boots,gloves (session_ended_unverified); #2 người 2 0.0-7.3s boots,gloves (session_ended_unverified)
- video6, c6_ft: 2 sự kiện: #1 người 1 0.0-8.24s goggles,vest (session_ended_unverified); #2 người 2 0.0-8.24s gloves,goggles (session_ended_unverified)
- video6, zoom_n1: 2 sự kiện: #1 người 1 0.0-8.24s goggles,vest (session_ended_unverified); #2 người 2 0.0-8.24s gloves,goggles (session_ended_unverified)
- video6, zoom_n2: 2 sự kiện: #1 người 1 0.0-8.24s goggles,vest (session_ended_unverified); #2 người 2 0.0-8.24s gloves,goggles (session_ended_unverified)
- video6, zoom_n3: 2 sự kiện: #1 người 1 0.0-8.24s goggles,vest (session_ended_unverified); #2 người 2 0.0-8.24s gloves,goggles (session_ended_unverified)

## So sánh với cấu hình mốc

### c6_ft_vs_zoom_n1
- video3: sự kiện KHÁC: [{"index": 1, "field": "missing_items", "a": ["boots", "gloves", "goggles"], "b": ["gloves", "goggles"]}, {"index": 1, "field": "missing_history", "a": [[3.403, ["boots", "goggles"]], [4.838, ["boots", "gloves", "goggles"]], [11.311, ["boots", "gloves", "goggles"]], [65.065, ["boots", "gloves", "goggles"]]], "b": [[3.403, ["goggles"]], [8.342, ["gloves", "goggles"]], [11.311, ["gloves", "goggles"]], [65.065, ["gloves", "goggles"]]]}] (7 / 7); dòng frames.csv 1746 / 1746, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1746; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'chua_xac_dinh|thieu->chua_xac_dinh': 29, 'thieu|thieu->chua_xac_dinh': 6}
  - boots (nhãn|mốc->bản kia): {'co|thieu->chua_xac_dinh': 54, 'co|thieu->co': 4}
- video4: sự kiện giống nhau (3 / 3); dòng frames.csv 1047 / 1047, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1047; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 18, 'co|co->chua_xac_dinh': 2}
  - boots (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 121}
- video5: sự kiện giống nhau (2 / 2); dòng frames.csv 438 / 438, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 438; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'thieu|chua_xac_dinh->co': 1, 'thieu|thieu->chua_xac_dinh': 32}
  - goggles (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 8}
- video6: sự kiện giống nhau (2 / 2); dòng frames.csv 412 / 412, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 412; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
### c6_ft_vs_zoom_n2
- video3: sự kiện KHÁC: [{"index": 1, "field": "missing_history", "a": [[3.403, ["boots", "goggles"]], [4.838, ["boots", "gloves", "goggles"]], [11.311, ["boots", "gloves", "goggles"]], [65.065, ["boots", "gloves", "goggles"]]], "b": [[3.403, ["boots", "goggles"]], [5.038, ["boots", "gloves", "goggles"]], [11.311, ["boots", "gloves", "goggles"]], [65.065, ["boots", "gloves", "goggles"]]]}] (7 / 7); dòng frames.csv 1746 / 1746, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1746; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'chua_xac_dinh|thieu->chua_xac_dinh': 3, 'thieu|thieu->chua_xac_dinh': 5}
  - boots (nhãn|mốc->bản kia): {'co|thieu->chua_xac_dinh': 42, 'co|thieu->co': 1}
- video4: sự kiện giống nhau (3 / 3); dòng frames.csv 1047 / 1047, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1047; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 12}
  - boots (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 62}
- video5: sự kiện giống nhau (2 / 2); dòng frames.csv 438 / 438, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 438; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'thieu|chua_xac_dinh->co': 1, 'thieu|thieu->chua_xac_dinh': 31}
  - goggles (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 4}
- video6: sự kiện giống nhau (2 / 2); dòng frames.csv 412 / 412, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 412; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
### c6_ft_vs_zoom_n3
- video3: sự kiện KHÁC: [{"index": 1, "field": "missing_items", "a": ["boots", "gloves", "goggles"], "b": ["gloves", "goggles"]}, {"index": 1, "field": "missing_history", "a": [[3.403, ["boots", "goggles"]], [4.838, ["boots", "gloves", "goggles"]], [11.311, ["boots", "gloves", "goggles"]], [65.065, ["boots", "gloves", "goggles"]]], "b": [[3.403, ["goggles"]], [8.342, ["gloves", "goggles"]], [11.311, ["gloves", "goggles"]], [65.065, ["gloves", "goggles"]]]}] (7 / 7); dòng frames.csv 1746 / 1746, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1746; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'chua_xac_dinh|thieu->chua_xac_dinh': 26, 'thieu|thieu->chua_xac_dinh': 5}
  - boots (nhãn|mốc->bản kia): {'co|thieu->chua_xac_dinh': 42, 'co|thieu->co': 1}
- video4: sự kiện giống nhau (3 / 3); dòng frames.csv 1047 / 1047, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 1047; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 5}
  - boots (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 43}
- video5: sự kiện giống nhau (2 / 2); dòng frames.csv 438 / 438, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 438; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
  - gloves (nhãn|mốc->bản kia): {'thieu|thieu->chua_xac_dinh': 2}
  - goggles (nhãn|mốc->bản kia): {'co|chua_xac_dinh->co': 4}
- video6: sự kiện giống nhau (2 / 2); dòng frames.csv 412 / 412, chỉ ở mốc 0, chỉ ở bản kia 0, cùng hộp 412; Có mới trên người không có nhãn {'helmet': 0, 'vest': 0, 'gloves': 0, 'goggles': 0, 'boots': 0}
