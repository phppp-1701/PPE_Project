# data — Dữ liệu (không đưa lên Git)

- `raw/`: bốn bộ dữ liệu tải về, giữ nguyên bản gốc.
- `ppe4/`: bộ dữ liệu đã đổi về bốn lớp, làm sạch và chia tập; đây là dữ liệu để huấn luyện.
- `ppe6/`: thử nghiệm 6 lớp thêm kính, ủng bảo hộ (nhánh `exp/ppe6`).
- `videos/`: video kiểm thử lấy trên Internet và nhãn CVAT.

## Tải dữ liệu

Link thư mục Google Drive: **https://drive.google.com/drive/folders/1hypzWtDtieDNQUF50OJAVgpGMgmNX1H8?usp=drive_link**. Thư mục `PPE_KLTN_Data/` gồm (chi tiết trong `README.txt`, mã kiểm tra
trong `SHA256SUMS.txt` của thư mục đó):

| Mục | Dung lượng | Nội dung | Giải nén vào |
|---|---|---|---|
| `1_weights/` | 33 MB | Trọng số hệ thống (`weights/README.md`) | thư mục gốc repo |
| `2_data_train/` | 4,9 GB | Đúng các gói đã làm Input Kaggle cho notebook huấn luyện (`notebooks/training/`): ảnh chính `ppe4_main_960`, gói C5, bộ phụ C5, C6, ảnh cắt bộ phận bản 2-5 | tạo Kaggle dataset, hoặc thư mục tùy chọn rồi truyền cho `scripts/04_train.py` |
| `3_data_eval/` | 4,4 GB | Val, test 6 lớp đã sửa nhãn (C5) và nhãn kính/ủng test gán lại theo từng người | `data/ppe6/c5/` |
| `4_videos/` | 860 MB | Video kiểm thử, `event_eval`, `event_eval_2`, `holdout` kèm nhãn (không gồm `cam0.mp4`) | `data/` |

Dữ liệu gốc (SH17, CHV, Construction-PPE, Pictor-PPE, các bộ bổ sung) không đóng gói lại: link tải và giấy phép ở
`raw/<bộ>/README.md` (và `DATA_CARD.md` nếu có). Ảnh SH17 có trong các gói 2, 3 theo giấy phép CC BY-NC-SA 4.0 (phi thương
mại, ghi nguồn, giữ cùng giấy phép).
