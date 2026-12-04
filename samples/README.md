# samples — Dữ liệu mẫu để chạy thử

Bộ dữ liệu đầy đủ (hơn 80 GB trên máy, gồm `data/raw`, `data/ppe4`, `data/ppe6`, `data/videos`) không đưa lên git. Thư mục
này giữ một ít ảnh và video để chạy thử hệ thống sau khi tải trọng số (`weights/README.md`). Link tải và giấy phép của từng bộ
dữ liệu gốc ghi trong `data/raw/<bộ>/README.md` (và `DATA_CARD.md` nếu có); link video ở `data/videos/video_sources.csv`.

| Thư mục | Nội dung |
|---|---|
| `images/` | 10 ảnh của tập test cuối (`data/ppe6/c5/eval/test`), chọn cố định (seed 2026) để có đủ 6 lớp, từ CHV, CHVG (CC BY 4.0), Construction-PPE (AGPL-3.0). Không lấy ảnh SH17 vì thẻ dữ liệu (`data/raw/sh17/README.md`) ghi không phân phối lại. Ảnh có cạnh dài trên 1600 px được thu nhỏ về 1600 px |
| `labels/` | Nhãn YOLO của các ảnh trên, chép nguyên từ `data/ppe6/c5/eval/test/labels` (bản C5). Tọa độ chuẩn hóa nên vẫn đúng sau khi thu nhỏ ảnh. Lớp: 0 person, 1 helmet, 2 vest, 3 gloves, 4 goggles, 5 boots |
| `videos/` | `video24.mp4` (1 người đứng yên, găng, kính, không mũ, không áo phản quang) và `video12.mp4` (1 người có mũ, găng, cầm kính trên tay, không áo phản quang), lấy từ `data/videos/`, nguồn Pexels (Pexels License), chi tiết ở `data/videos/video_sources.csv` |

Lưu ý: nhãn kính và ủng của tập test đã được gán lại theo từng người (`data/ppe6/review/test_per_person_human.json`). Số liệu
trong báo cáo dùng bản gán lại đó, không dùng các file `.txt` ở đây.

## Chạy thử

```
python scripts/05_run_video.py samples/videos/video24.mp4 --out outputs/results/video/sample_video24
```

Kết quả nằm trong thư mục `--out`: `annotated.mp4` (video đã vẽ), `frames.csv`, `events.jsonl`, `summary.json`.
Đã chạy thật ngày 04/12/2026 với `configs/pipeline.yaml` (r6) trên laptop RTX 3050: 325 khung, 16,9 FPS toàn luồng, 1 sự kiện.
