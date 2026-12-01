"""Máy đề xuất hộp kính, ủng cho những người còn chưa gán ở trang 12_label_per_person.py (01/12/2026).

Người dùng yêu cầu (01/12/2026): máy vẽ trước phần còn lại, người kiểm tra từng người trên trang 12 (giữ, sửa, xóa).
Hộp đề xuất là NHÃN MÁY: không dùng bộ phát hiện đang chấm (C6-ft). Chỉ dựa vào
- cờ máy lọc trong data/ppe6/review/per_person_items.json (G/B = rõ, GK/BK = khó; Claude xem ảnh),
- YOLO11n-pose (mắt, mũi, mắt cá) trên ảnh cắt từng người,
- MobileSAM: bấm một điểm dưới mắt cá -> hộp khít chiếc giày; quá to, quá nhỏ thì dùng hộp hình học quanh mắt cá.
Kính: hộp hình học quanh hai mắt (rộng 2,2 lần khoảng cách hai mắt). Người kiểm định bắt buộc trên trang 12; khi lưu,
mỗi hộp ghi nguồn (máy đề xuất giữ nguyên / máy đề xuất đã sửa / người vẽ) để báo cáo trung thực.

Chạy: python scripts/12b_propose_per_person_boxes.py
Ghi data/ppe6/review/per_person_proposals.json (tọa độ chuẩn hóa trong vùng cắt của trang 12). Không sửa nhãn.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
ITEMS = ROOT / "data" / "ppe6" / "review" / "per_person_items.json"
DONE = ROOT / "data" / "ppe6" / "review" / "test_per_person_human.json"
OUT = ROOT / "data" / "ppe6" / "review" / "per_person_proposals.json"
KP_CONF = 0.35


def region(im, box):
    W, H = im.size
    x0, y0, x1, y1 = box
    m = 0.12 * max(x1 - x0, y1 - y0)
    a, b, c, d = max(0, x0 - m), max(0, y0 - m), min(W, x1 + m), min(H, y1 + m)
    return im.crop((int(a), int(b), int(c), int(d))), (x0 - int(a), y0 - int(b), x1 - int(a), y1 - int(b))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from ultralytics import SAM, YOLO
    it = json.loads(ITEMS.read_text(encoding="utf-8"))
    done = json.loads(DONE.read_text(encoding="utf-8"))["items"] if DONE.exists() else {}
    flags = it["machine_flags"]
    pose = YOLO(str(ROOT / "yolo11n-pose.pt"))
    sam = SAM(str(ROOT / "mobile_sam.pt"))
    out, stat = {}, dict(persons=0, boots_sam=0, boots_geo=0, goggles=0, no_pose=0)
    for pid, fl in flags.items():
        if pid in done:
            continue
        p = it["persons"][pid]
        im = ImageOps.exif_transpose(Image.open(EVAL / "images" / p["file"])).convert("RGB")
        cr, (px0, py0, px1, py1) = region(im, p["box"])
        CW, CH = cr.size
        ph, pw = py1 - py0, px1 - px0
        r = pose.predict(cr, imgsz=640, verbose=False, device=0)[0]
        kp = None
        if r.keypoints is not None and len(r.keypoints.data):
            # chọn người pose trùng hộp người gốc nhiều nhất
            bx = r.boxes.xyxy.cpu().numpy()
            ix = np.clip(np.minimum(bx[:, 2], px1) - np.maximum(bx[:, 0], px0), 0, None)
            iy = np.clip(np.minimum(bx[:, 3], py1) - np.maximum(bx[:, 1], py0), 0, None)
            ov = ix * iy / ((bx[:, 2] - bx[:, 0]) * (bx[:, 3] - bx[:, 1]) + pw * ph - ix * iy)
            if ov.max() > 0.3:
                kp = r.keypoints.data[int(ov.argmax())].cpu().numpy()
        if kp is None:
            stat["no_pose"] += 1
        boxes = []
        nb = lambda x0, y0, x1, y1: [float(max(0, x0) / CW), float(max(0, y0) / CH), float(min(CW, x1) / CW), float(min(CH, y1) / CH)]
        # --- kính ---
        if "G" in fl or "GK" in fl:
            unclear = "G" not in fl
            gb = None
            if kp is not None:
                n, le, re_ = kp[0], kp[1], kp[2]
                if le[2] > KP_CONF and re_[2] > KP_CONF:
                    d = max(abs(le[0] - re_[0]), 0.04 * pw)
                    cx, cy = (le[0] + re_[0]) / 2, (le[1] + re_[1]) / 2
                    gb = nb(cx - 1.1 * d, cy - 0.4 * d, cx + 1.1 * d, cy + 0.45 * d)
                elif n[2] > KP_CONF and max(le[2], re_[2]) > KP_CONF:
                    e = le if le[2] > re_[2] else re_
                    d = max(1.6 * abs(e[0] - n[0]), 0.9 * np.hypot(e[0] - n[0], e[1] - n[1]), 0.04 * pw)
                    cx, cy = (e[0] * 0.65 + n[0] * 0.35), e[1]
                    gb = nb(cx - 1.0 * d, cy - 0.4 * d, cx + 1.0 * d, cy + 0.45 * d)
            if gb is None:
                hs = 0.45 * pw
                cx, cy = (px0 + px1) / 2, py0 + 0.5 * hs
                gb = nb(cx - 0.35 * hs, cy - 0.12 * hs, cx + 0.35 * hs, cy + 0.12 * hs)
                unclear = True
            boxes.append(dict(cls=4, unclear=unclear, b=gb, origin="may"))
            stat["goggles"] += 1
        # --- ủng: mỗi bàn chân một hộp ---
        if "B" in fl or "BK" in fl:
            unclear = "B" not in fl
            feet = [kp[15], kp[16]] if kp is not None else []
            feet = [f for f in feet if f[2] > KP_CONF]
            if len(feet) == 2 and np.hypot(feet[0][0] - feet[1][0], feet[0][1] - feet[1][1]) < 0.03 * ph:
                feet = feet[:1]
            if not feet:
                feet = [np.array([(px0 + px1) / 2, py1 - 0.06 * ph, 1.0])]
                unclear = True
            for f in feet:
                cx, cy = float(f[0]), float(min(CH - 1, f[1] + 0.035 * ph))
                fb = None
                rs = sam.predict(cr, points=[[cx, cy]], labels=[1], verbose=False)[0]
                if rs.masks is not None and len(rs.masks.data):
                    m = rs.masks.data[0].cpu().numpy() > 0.5
                    ys, xs = np.nonzero(m)
                    if len(xs):
                        mh, mw = m.shape
                        x0, y0, x1, y1 = xs.min() * CW / mw, ys.min() * CH / mh, (xs.max() + 1) * CW / mw, (ys.max() + 1) * CH / mh
                        w, h = x1 - x0, y1 - y0
                        if 0.03 * ph < h < 0.33 * ph and 0.03 * ph < w < 0.28 * ph and y0 > f[1] - 0.25 * ph:
                            fb = nb(x0, y0, x1, y1)
                            stat["boots_sam"] += 1
                if fb is None:
                    fb = nb(cx - 0.07 * ph, f[1] - 0.04 * ph, cx + 0.07 * ph, f[1] + 0.07 * ph)
                    stat["boots_geo"] += 1
                boxes.append(dict(cls=5, unclear=unclear, b=fb, origin="may"))
        out[pid] = boxes
        stat["persons"] += 1
    OUT.write_text(json.dumps(dict(note="hộp đề xuất của máy (pose + MobileSAM + cờ máy lọc), không dùng bộ phát hiện "
                                        "đang chấm; người kiểm định trên trang 12", stat=stat, proposals=out),
                              ensure_ascii=False), encoding="utf-8")
    print(stat)


if __name__ == "__main__":
    main()
