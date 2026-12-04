"""Huấn luyện bộ phân loại ủng riêng (YOLO11n-cls) trên data/ppe6/boots_clean và chọn ngưỡng trên val (30/11/2026).

Kế hoạch, tiêu chí: docs/experiments/2026-11-30_boots_clean_cls.md. Chạy trên laptop:
    python scripts/04p_train_boots_clean_cls.py
Ghi outputs/train/yolo11n_cls_boots_clean/weights/best.pt và outputs/results/boots_clean/val_select.json (ngưỡng t_pos,
t_neg theo mục tiêu độ chính xác 0,95, như các bộ phận khác).
"""
import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("YOLO_AUTOINSTALL", "False")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "ppe6" / "boots_clean"
RUN = "yolo11n_cls_boots_clean"
OUT = ROOT / "outputs" / "results" / "boots_clean"
TARGET = 0.95


def main():
    sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    from ultralytics import YOLO
    if "--skip-train" not in sys.argv:
        YOLO("yolo11n-cls.pt").train(data=str(DATA), project=str(ROOT / "outputs" / "train"), name=RUN, exist_ok=True,
                                     imgsz=160, epochs=60, patience=15, batch=128, seed=0, deterministic=True, workers=4,
                                     fliplr=0.5, degrees=0, hsv_h=0.1, device=0, verbose=False)
    w = ROOT / "outputs" / "train" / RUN / "weights" / "best.pt"
    m = YOLO(w)
    names = m.names
    ip = {v: k for k, v in names.items()}["safety_boot"]
    ps, ys = [], []
    for cls in ("safety_boot", "not_safety_foot"):
        fs = sorted((DATA / "val" / cls).glob("*.jpg"))
        for i in range(0, len(fs), 256):
            for r in m.predict([str(f) for f in fs[i:i + 256]], imgsz=160, device=0, verbose=False):
                ps.append(float(r.probs.data[ip]))
                ys.append(cls == "safety_boot")
    ps, ys = np.array(ps), np.array(ys)
    grid = np.round(np.arange(0.50, 0.995, 0.01), 2)
    t_pos = t_neg = None
    rows = []
    for t in grid:
        pos = ps >= t
        neg = (1 - ps) >= t
        pp = float(ys[pos].mean()) if pos.any() else None
        pn = float((~ys[neg]).mean()) if neg.any() else None
        rows.append(dict(t=float(t), pos_prec=pp, pos_recall=float(pos[ys].mean()), neg_prec=pn, neg_recall=float(neg[~ys].mean())))
        if t_pos is None and pp is not None and pp >= TARGET:
            t_pos = float(t)
        if t_neg is None and pn is not None and pn >= TARGET:
            t_neg = float(t)
    acc = float(((ps >= 0.5) == ys).mean())
    bal = float(((ps[ys] >= 0.5).mean() + (ps[~ys] < 0.5).mean()) / 2)
    res = dict(weights=str(w.relative_to(ROOT)), val=dict(safety=int(ys.sum()), not_safety=int((~ys).sum())),
               acc_at_0_5=round(acc, 4), balanced_acc_at_0_5=round(bal, 4), target=TARGET, t_pos=t_pos, t_neg=t_neg,
               at_t_pos=next((r for r in rows if r["t"] == t_pos), None), at_t_neg=next((r for r in rows if r["t"] == t_neg), None),
               grid=rows)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "val_select.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "grid"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
