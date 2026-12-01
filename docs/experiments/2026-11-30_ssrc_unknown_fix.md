# Giảm "Chưa xác định" của kính và ủng sau phản biện SSRC — 30/11/2026

Viết trước khi sửa code và trước khi chạy. Người dùng giao (30/11/2026): giảm CXĐ thay vì chỉ ghi vào hạn chế; đồng ý
phương án K1, B1 và tiêu chí dưới đây ("Yes, go ahead").

## Chẩn đoán (đã chạy, `outputs/results/ssrc_revision/diag_unknown_r5/`, `scripts/06d_diagnose_unknown.py`)

Cấu hình r5 (`configs/pipeline.yaml`), video3-6 (nhãn người) và video9-17 (nhãn máy, chỉ đo). Không chạy holdout,
event_eval, event_eval_2. Khung-người có nhãn Có/Thiếu mà hệ thống ra CXĐ, video3-6:

- Kính: cổng khung xương (`cong_khung_xuong`) 354 khung nhãn Thiếu + 30 khung nhãn Có. Cổng kính đòi thấy cả hai mắt,
  trong khi bộ phân loại vùng mắt đã cắt được ảnh khi chỉ thấy một mắt và mũi (mặt nghiêng, `parts.eye_profile_box`).
- Ủng: vùng chân ngoài khung (`vung_ngoai_khung`, v < tau_in = 0,95) 253 khung nhãn Thiếu, 82 khung nhãn Có.
- Găng: không thấy cổ tay (khoảng 240 khung), bị che; không sửa bằng luật (không biết tay ở đâu).
- Mũ: cổng khung xương 140 khung nhãn Có, detector không có hộp mũ (người xa); mở cổng sẽ thành Thiếu oan. Không sửa bằng
  luật, gốc ở detector.

## Thay đổi thử (khóa cấu hình mới, vắng khóa = hành vi r5)

- **K1** (`keypoint_gate.goggles.profile: true`): khe kính quan sát được khi thấy hai mắt, **hoặc** thấy một mắt và mũi
  (cùng điều kiện cắt ảnh mặt nghiêng của bộ phân loại), vẫn giữ luật quay lưng (vai ngược) và bước D. Kết luận Thiếu kính
  vẫn cần bộ phân loại phiếu `neg` như cũ khi có ảnh cắt.
- **B1** (`compliance.tau_in.boots: 0.8`, r5 0,95): đặt trước, không quét lưới. Cổng mắt cá (không sát mép dưới khung) và
  luật `mat_ca_sat_day` giữ nguyên.

## Tiêu chí (khóa trước khi chạy)

So với r5 trên video3-6, nhãn người (`06b evaluate`, cùng phép chấm `outputs/results/round5/final/dev36`). Mốc r5:
kính CXĐ trên nhãn Có/Thiếu 51 + 369 = 420, Cond. Acc. 1,000, báo thiếu oan 0, Thiếu trên nhãn CXĐ 0; ủng CXĐ 86 + 355 =
441, Cond. Acc. 0,942 (1.212 / 1.287), báo thiếu oan 75, Thiếu trên nhãn CXĐ 21; Event F1 E trên V4-V6
(`06_evaluate_ablation.py`) 0,870.

Một thay đổi đạt khi, với PPE nó nhắm tới:
1. CXĐ trên khung nhãn Có/Thiếu giảm ít nhất 20% so với r5;
2. Cond. Acc. = (Có đúng + Thiếu đúng) / (Có đúng + Thiếu đúng + báo thiếu oan + báo Có sai) giảm không quá 0,01;
3. báo thiếu oan tăng không quá 5 khung;
4. Thiếu trên nhãn CXĐ tăng không quá 20 khung;
5. các PPE khác không đổi số đếm;
6. Event F1 E trên V4-V6 không thấp hơn 0,870.

Thay đổi nào đạt thì gộp thành cấu hình r6 = r5 + các thay đổi đạt. Không thay đổi nào đạt thì giữ r5. Không chỉnh giá
trị sau khi xem kết quả. Sau đó (chỉ khi có r6): chạy holdout (kiểm tra, không chọn) và event_eval_2 một lần. event_eval_2
đã được chấm với cuối 4, r5 (28/11) và 12 cấu hình hậu kiểm (30/11); r6 là lần chấm thứ 15 trên tập này và phải ghi rõ
như vậy khi báo cáo. Không chọn giữa các phương án theo số của event_eval_2 hay holdout. video9-17 là nhãn máy, chỉ dùng
chẩn đoán.

## Kết quả trên video3-6 (30/11/2026, `outputs/results/ssrc_revision/cxd_fix/`, `run_dev.sh`)

r5 chạy lại cho đúng số cũ của `round5/final/dev36` (sửa code chỉ có hiệu lực khi bật khóa).

| | CXĐ trên nhãn Có/Thiếu | Cond. Acc. | Báo thiếu oan | Thiếu trên nhãn CXĐ | PPE khác | Event F1 E V4-V6 (trễ) |
|---|---|---|---|---|---|---|
| Kính r5 | 51 + 369 = 420 | 1,000 | 0 | 0 | | 0,870 (1,86 s) |
| Kính K1 | 48 + 48 = 96 (−77%) | 0,999 (3.182/3.185) | 3 (+3) | 0 | không đổi | 0,870 (0,50 s) |
| Ủng r5 | 86 + 355 = 441 | 0,942 | 75 | 21 | | 0,870 |
| Ủng B1 | 85 + 301 = 386 (−12%) | 0,945 | 76 (+1) | 131 (+110) | không đổi | 0,870 (1,86 s) |

**K1 đạt cả 6 tiêu chí** (Thiếu kính đúng 2.474 → 2.795). **B1 không đạt** (tiêu chí 1: chỉ giảm 12%; tiêu chí 4: Thiếu
trên nhãn CXĐ +110). → **r6 = r5 + K1** (`outputs/results/ssrc_revision/cxd_fix/pipeline_r6.yaml`), B1 không bật.

## Kết quả r6 trên holdout và event_eval_2 (30/11/2026, `cxd_fix/run_eval.sh`)

- **event_eval_2** (lượt chấm thứ 15, chạy một lần, `cxd_fix/ev2_r6`, `ev2_extra_r5_r6.json`): sự kiện giống r5 (TP 11, sai 3,
  trùng 0, sót 6, P 0,786, R 0,647, F1 0,710, KTC [0,414; 1,000], FA/h 45,2, ngoài nhãn 10); độ trễ TB 1,15 → 0,62 s. Theo
  khung: CXĐ 0,366 → 0,312, Cond. Acc. 0,847 → 0,859; kính CXĐ 0,557 → 0,198, Cond. Acc. 1,000 (không báo thiếu oan); mũ,
  áo, găng không đổi. Mốc theo khung: cảnh báo sai 2.091 → 2.391 (FA/h 31.474 → 35.990).
- **Holdout** (nhãn máy, không độc lập, `cxd_fix/holdout_r6`): chỉ kính đổi. Thiếu đúng 597 → 636, báo thiếu oan 121 → 155,
  CXĐ trên nhãn Có/Thiếu 213 → 140. Accuracy 0,751 → 0,779, Coverage 0,839 → 0,892, Cond. Acc. 0,895 → 0,873.
- Bài báo SSRC dùng r6 làm cấu hình chính; các lượt loại bỏ, độ nhạy (`ssrc_revision/summary.md`) chạy trên r5 và ghi rõ như vậy.
  `configs/pipeline.yaml` chưa đổi (r6 nằm ở `outputs/results/ssrc_revision/cxd_fix/pipeline_r6.yaml`); chờ người dùng quyết định.
