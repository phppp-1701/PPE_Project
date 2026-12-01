# Bộ phân loại ủng riêng từ nhãn gốc (30/11/2026)

Viết trước khi huấn luyện. Người dùng chọn (30/11/2026): giữ bộ phát hiện C6-ft; quyết định ủng/giày bảo hộ dựa vào một
bộ phân loại ảnh cắt bàn chân riêng, học chỉ từ nhãn gốc (không nhãn máy). Nếu kết quả tốt thì viết lại báo cáo, bài báo;
nếu không thì giữ hướng cũ (r6).

## Dữ liệu (`scripts/03zg_boots_cls_clean.py` → `data/ppe6/boots_clean/`)

Nhãn gốc của tác giả bộ dữ liệu, không dùng `boxes.csv`/decisions (nhãn máy), không SH17, CHV:
- Safety_shoe (Vertical Farming, Public Domain): safety-shoe → `safety_boot`, no_safety-shoe → `not_safety_foot`.
- Safety Shoes Detection (Nedrick Chandra, CC BY 4.0): Safety-shoes, safety_shoe → `safety_boot`; not_safety_shoe →
  `not_safety_foot`.
- Construction-PPE bản mới (người dùng duyệt thêm 30/11 vì "giày thường" của hai bộ trên gần như toàn chân trần, dép):
  boots → `safety_boot`, no_boots → `not_safety_foot` (chủ yếu giày thể thao, giày vải đang mang); bỏ ảnh trùng cảnh đánh giá.

8.679 hộp `safety_boot`, 1.454 hộp `not_safety_foot`. Chia theo ảnh gốc (bản tăng cường Roboflow cùng một ảnh gốc ở
cùng phần), 15% nhóm vào val. Ảnh cắt mô phỏng ảnh cắt bàn chân của pipeline (vuông quanh mắt cá: tâm y = mép trên hộp
giày + a x cao hộp, cạnh = c x cạnh dài hộp; train a ∈ [0,1; 0,5], c ∈ [1,6; 3,4], xê dịch, tăng cường giống video;
`not_safety_foot` 4 bản mỗi hộp; val a 0,3, c 2,4). Crop: train safety 7.358 / not 4.968; val safety 1.303 / not 212.

## Huấn luyện (`scripts/04p_train_boots_clean_cls.py`)

YOLO11n-cls, imgsz 160, 60 epoch, patience 15, batch 128, seed 0, fliplr 0,5, hsv_h 0,1 (như parts.train bản 6), laptop
RTX 3050. Ngưỡng chọn trên val ảnh cắt theo cùng mục tiêu các bộ phận khác: t_pos = p nhỏ nhất để độ chính xác của
"có ủng" ≥ 0,95; t_neg = (1 − p) nhỏ nhất để độ chính xác của "không ủng" ≥ 0,95 (lưới 0,50–0,99). Không đạt thì để null.

## Tích hợp (cấu hình r7 = r6 + bộ phân loại ủng mới)

`part_cls.weights_by_ppe.boots` = trọng số mới; `part_cls.thresholds.boots` = {t_pos, t_neg}; `part_cls.veto` thêm boots
(phiếu `neg` bỏ hộp ủng của detector). Ủng vào nhánh có phiếu phân loại của Định nghĩa 1 (Có khi có hộp hoặc phiếu pos;
Thiếu chỉ khi phiếu neg, không hộp, khe quan sát được). Không đổi gì khác.

## Tiêu chí (khóa trước khi huấn luyện), video3-6 nhãn người, so với r6

Mốc r6 (= r5 cho ủng, `ssrc_revision/cxd_fix/dev36`): ủng Có đúng 661/832, Thiếu đúng 551/925, báo thiếu oan 75, báo Có
sai 0, CXĐ trên nhãn Có/Thiếu 86 + 355 = 441, Thiếu trên nhãn CXĐ 21; Event F1 E V4-V6 0,870. r7 đạt khi:
1. số khung ủng kết luận đúng (Có đúng + Thiếu đúng) tăng ít nhất 5% (≥ 1.273);
2. Cond. Acc. ủng giảm không quá 0,01 (≥ 0,932);
3. báo Có sai của ủng (bỏ sót vi phạm) tăng không quá 5 khung;
4. Thiếu trên nhãn CXĐ tăng không quá 20 khung;
5. các PPE khác không đổi số đếm;
6. Event F1 E trên V4-V6 không thấp hơn 0,870.
Đạt thì chạy holdout (kiểm tra) và event_eval_2 một lần (ghi lượt chấm thứ mấy). Không đạt thì giữ r6, không chỉnh tham
số rồi thử lại trên cùng video.

## Kết quả (30/11/2026, chạy trên thư mục thử nghiệm riêng, nay đã xóa)

r7 **không đạt** tiêu chí 1-3 trên video3-6 (nhãn người): số khung ủng kết luận đúng giảm từ 1.212 xuống 913, báo Có sai
tăng từ 0 lên 191 khung (bộ phân loại gọi giày thể thao là ủng bảo hộ), Cond. Acc. ủng giảm từ 0,942 xuống 0,823. Không
chạy holdout và event_eval_2. Người dùng quyết định (30/11/2026): dừng hướng này, giữ r6 và bộ phát hiện C6-ft; xóa thư
mục và nhánh thử nghiệm (exp/boots-clean), không commit kết quả. Lưu ý: `03zg_boots_cls_clean.py` trong nhánh này còn lỗi
trùng tên ảnh cắt (`img.stem[:60]`), bản sửa (tên theo md5) nằm ở thư mục đã xóa; sửa lại trước khi dùng.
