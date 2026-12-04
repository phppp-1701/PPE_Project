# Kết quả theo khung (2026-11-30T18:25:53)

**Nhãn:** nhãn máy hai lượt, chưa người kiểm định; KHÔNG ĐỘC LẬP (đã xem nhiều lần)

Ghép người: IoU ≥ 0.5. CXĐ = Chưa xác định. "Không ghép" = hộp nhãn không ghép được người dự đoán (giữ lại, không bỏ). Số là số khung-người, không phải độ chính xác tuyệt đối.

Cấu hình: `r6` = `outputs/results/ssrc_revision/cxd_fix/pipeline_r6.yaml`

## Tổng

| Video | PPE | Cấu hình | Có đúng | /nhãn Có | Thiếu đúng | /nhãn Thiếu | Báo thiếu oan | Báo Có sai | Có→CXĐ | Thiếu→CXĐ | Thiếu trên nhãn CXĐ | Không ghép |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tổng | helmet | r6 | 1773 | 2394 | 100 | 853 | 21 | 57 | 591 | 696 | 7 | 40 |
| tổng | vest | r6 | 1061 | 1565 | 778 | 809 | 119 | 2 | 371 | 29 | 1219 | 40 |
| tổng | gloves | r6 | 126 | 220 | 268 | 369 | 0 | 1 | 94 | 100 | 254 | 40 |
| tổng | goggles | r6 | 432 | 590 | 636 | 781 | 155 | 0 | 3 | 137 | 244 | 40 |
| tổng | boots | r6 | 0 | 0 | 121 | 141 | 0 | 0 | 0 | 18 | 10 | 40 |

## Từng video

| Video | PPE | Cấu hình | Có đúng | /nhãn Có | Thiếu đúng | /nhãn Thiếu | Báo thiếu oan | Báo Có sai | Có→CXĐ | Thiếu→CXĐ | Thiếu trên nhãn CXĐ | Không ghép |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| holdout/h1 | helmet | r6 | 380 | 398 | 0 | 0 | 0 | 0 | 13 | 0 | 0 | 5 |
| holdout/h1 | vest | r6 | 350 | 398 | 0 | 0 | 0 | 0 | 43 | 0 | 0 | 5 |
| holdout/h1 | gloves | r6 | 0 | 0 | 89 | 180 | 0 | 1 | 0 | 90 | 91 | 5 |
| holdout/h1 | goggles | r6 | 0 | 0 | 245 | 250 | 0 | 0 | 0 | 0 | 147 | 5 |
| holdout/h1 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| holdout/h2 | helmet | r6 | 0 | 0 | 0 | 241 | 0 | 3 | 0 | 238 | 0 | 2 |
| holdout/h2 | vest | r6 | 241 | 257 | 0 | 0 | 7 | 0 | 9 | 0 | 23 | 2 |
| holdout/h2 | gloves | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 19 | 2 |
| holdout/h2 | goggles | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 |
| holdout/h2 | boots | r6 | 0 | 0 | 121 | 141 | 0 | 0 | 0 | 18 | 0 | 2 |
| holdout/h3 | helmet | r6 | 12 | 459 | 0 | 0 | 0 | 0 | 447 | 0 | 0 | 0 |
| holdout/h3 | vest | r6 | 0 | 0 | 459 | 459 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h3 | gloves | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h3 | goggles | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h3 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
| holdout/h4 | helmet | r6 | 511 | 558 | 0 | 0 | 7 | 0 | 40 | 0 | 7 | 0 |
| holdout/h4 | vest | r6 | 347 | 404 | 0 | 0 | 0 | 0 | 57 | 0 | 168 | 0 |
| holdout/h4 | gloves | r6 | 126 | 220 | 0 | 0 | 0 | 0 | 94 | 0 | 0 | 0 |
| holdout/h4 | goggles | r6 | 0 | 0 | 26 | 157 | 0 | 0 | 0 | 131 | 11 | 0 |
| holdout/h4 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h5 | helmet | r6 | 438 | 439 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24 |
| holdout/h5 | vest | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 438 | 24 |
| holdout/h5 | gloves | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24 |
| holdout/h5 | goggles | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24 |
| holdout/h5 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 24 |
| holdout/h7 | helmet | r6 | 142 | 250 | 0 | 0 | 14 | 0 | 91 | 0 | 0 | 9 |
| holdout/h7 | vest | r6 | 123 | 506 | 0 | 0 | 112 | 0 | 262 | 0 | 0 | 9 |
| holdout/h7 | gloves | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 141 | 9 |
| holdout/h7 | goggles | r6 | 0 | 0 | 73 | 82 | 0 | 0 | 0 | 6 | 61 | 9 |
| holdout/h7 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| holdout/h8 | helmet | r6 | 290 | 290 | 15 | 22 | 0 | 2 | 0 | 5 | 0 | 0 |
| holdout/h8 | vest | r6 | 0 | 0 | 319 | 350 | 0 | 2 | 0 | 29 | 0 | 0 |
| holdout/h8 | gloves | r6 | 0 | 0 | 179 | 189 | 0 | 0 | 0 | 10 | 3 | 0 |
| holdout/h8 | goggles | r6 | 0 | 0 | 292 | 292 | 0 | 0 | 0 | 0 | 25 | 0 |
| holdout/h8 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h9 | helmet | r6 | 0 | 0 | 85 | 590 | 0 | 52 | 0 | 453 | 0 | 0 |
| holdout/h9 | vest | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 590 | 0 |
| holdout/h9 | gloves | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| holdout/h9 | goggles | r6 | 432 | 590 | 0 | 0 | 155 | 0 | 3 | 0 | 0 | 0 |
| holdout/h9 | boots | r6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Sự kiện

- holdout/h1, r6: 4 sự kiện: #1 người 1 0.0-13.267s gloves,goggles (session_ended_unverified); #2 người 2 0.433-13.267s goggles,helmet,vest (session_ended_unverified); #3 người 3 4.133-13.267s gloves,goggles,helmet,vest (session_ended_unverified); #4 người 5 10.967-13.267s goggles,vest (session_ended_unverified)
- holdout/h2, r6: 2 sự kiện: #1 người 1 0.067-9.4s boots (session_ended_unverified); #2 người 2 5.133-9.4s boots,goggles,helmet,vest (session_ended_unverified)
- holdout/h3, r6: 1 sự kiện: #1 người 1 0.0-15.3s vest (session_ended_unverified)
- holdout/h4, r6: 2 sự kiện: #1 người 1 0.0-8.08s goggles (session_ended_unverified); #2 người 2 0.0-8.08s vest (session_ended_unverified)
- holdout/h5, r6: 1 sự kiện: #1 người 1 0.45-7.758s vest (session_ended_unverified)
- holdout/h7, r6: 1 sự kiện: #1 người 1 0.0-9.142s  (session_ended_unverified)
- holdout/h8, r6: 1 sự kiện: #1 người 1 0.0-11.678s gloves,goggles,vest (session_ended_unverified)
- holdout/h9, r6: 1 sự kiện: #1 người 1 0.0-23.72s vest (session_ended_unverified)

## So sánh với cấu hình mốc

