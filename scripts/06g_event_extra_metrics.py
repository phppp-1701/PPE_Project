"""Chỉ số bổ sung trên tập sự kiện (phản biện bài SSRC, 30/11/2026), tính từ kết quả đã chạy của 06e, không chạy GPU.

Với mỗi thư mục kết quả của 06e (<dir>/event_eval.json, <dir>/<video>/frames.csv):
- Cảnh báo sai mỗi giờ (FA/h) cho E (sự kiện) và mốc theo khung: false / tổng thời lượng (giờ); báo thêm (false + outside)
  và (false + dup). Thời lượng = tổng frames / fps của nhãn track (labels/work/<video>_tracks.json).
- Theo khung-người, từng PPE: khung có hộp người nhãn (track của người trong spec_A) ghép với người dự đoán IoU >= 0,5 (lớn
  nhất). Nhãn trạng thái = lượt A khi lượt A và lượt B trùng nhau (khác nhau thì bỏ, đếm riêng). Trên các khung nhãn Có/Thiếu:
  tỷ lệ Chưa xác định (CXĐ) = dự đoán CXĐ / số khung; Coverage = 1 - tỷ lệ CXĐ; Cond.Acc = dự đoán đúng / dự đoán Có hoặc Thiếu.
  Mốc theo khung dùng cùng trạng thái nên cùng tỷ lệ CXĐ.

    EV_SET=event_eval_2 python scripts/06g_event_extra_metrics.py --run r5=outputs/results/event_eval_2/r5 \
        --run noTemporal=outputs/results/ssrc_revision/runs/abl_noTemporal --out outputs/results/ssrc_revision/extra_metrics.json
"""

import argparse
import csv
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parents[1]
EV = ROOT / "data" / "videos" / os.environ.get("EV_SET", "event_eval")
LAB = EV / "labels"
PPE = ["helmet", "vest", "gloves", "goggles", "boots"]
DECIDED = ("co", "thieu")


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def at(tl, t):
    s = tl[0][1]
    for t0, v in tl:
        if t >= t0 - 1e-9:
            s = v
    return s


def frame_states(run_dir, spec_a, spec_b):
    """Đếm theo PPE: n (nhãn Có/Thiếu, ghép được), cxd, decided, correct; cùng số khung không ghép, nhãn A≠B, nhãn CXĐ."""
    c = {p: defaultdict(int) for p in PPE}
    for v, persons in spec_a.items():
        tr = json.loads((LAB / "work" / f"{v}_tracks.json").read_text(encoding="utf-8"))
        fps = tr["fps"]
        rows = defaultdict(list)
        with open(run_dir / v / "frames.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                rows[int(r["frame"])].append(r)
        for name, pa in persons.items():
            pb = spec_b.get(v, {}).get(name)
            for tid in pa["tracks"]:
                for fs, gb in tr["tracks"].get(tid, {}).items():
                    fr, t = int(fs), int(fs) / fps
                    best = max(rows.get(fr, []), key=lambda r: iou(gb, [float(r[k]) for k in ("x1", "y1", "x2", "y2")]),
                               default=None)
                    ok = best is not None and iou(gb, [float(best[k]) for k in ("x1", "y1", "x2", "y2")]) >= 0.5
                    for p in PPE:
                        la = at(pa["attrs"][p], t)
                        lb = at(pb["attrs"][p], t) if pb else la
                        x = c[p]
                        if la != lb:
                            x["label_disagree"] += 1
                            continue
                        if la not in DECIDED:
                            x["label_unknown"] += 1
                            continue
                        if not ok:
                            x["unmatched"] += 1
                            continue
                        s = best[p]
                        x["n"] += 1
                        x["cxd"] += s not in DECIDED
                        x["decided"] += s in DECIDED
                        x["correct"] += s == la
                        x[f"label_{la}"] += 1
                        x[f"false_missing"] += la == "co" and s == "thieu"
                        x[f"false_have"] += la == "thieu" and s == "co"
    out = {}
    for p, x in c.items():
        n, d = x["n"], x["decided"]
        out[p] = dict(x) | dict(cxd_rate=round(x["cxd"] / n, 4) if n else None, coverage=round(d / n, 4) if n else None,
                                cond_acc=round(x["correct"] / d, 4) if d else None)
    tot = defaultdict(int)
    for x in c.values():
        for k, val in x.items():
            tot[k] += val
    out["all"] = dict(tot) | dict(cxd_rate=round(tot["cxd"] / tot["n"], 4) if tot["n"] else None,
                                  coverage=round(tot["decided"] / tot["n"], 4) if tot["n"] else None,
                                  cond_acc=round(tot["correct"] / tot["decided"], 4) if tot["decided"] else None)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="append", required=True, help="tên=thư mục kết quả 06e")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec_a = json.loads((LAB / "work" / "spec_A.json").read_text(encoding="utf-8"))["videos"]
    spec_b = json.loads((LAB / "work" / "spec_B.json").read_text(encoding="utf-8"))["videos"]
    dur = 0.0
    for v in spec_a:
        tr = json.loads((LAB / "work" / f"{v}_tracks.json").read_text(encoding="utf-8"))
        dur += tr["frames"] / tr["fps"]
    res = dict(set=EV.name, duration_s=round(dur, 2), note="phân tích hậu kiểm, không dùng để chọn tham số", runs={})
    for item in a.run:
        name, d = item.split("=", 1)
        d = ROOT / d
        ev = json.loads((d / "event_eval.json").read_text(encoding="utf-8"))
        s = ev["summary"]
        r = dict(dir=str(d.relative_to(ROOT)).replace("\\", "/"), config=ev["config"], label_note=ev.get("label_note"))
        for k in ("E", "frame"):
            x = s[f"strict_{k}"]
            h = dur / 3600
            r[k] = dict(x) | dict(fa_per_h=round(x["false"] / h, 1), fa_outside_per_h=round((x["false"] + x["outside"]) / h, 1),
                                  fa_dup_per_h=round((x["false"] + x["dup"]) / h, 1))
        r["E_ci95_f1"] = s["strict_ci95"]["E_f1"]
        r["audit_E_f1"] = s["audit_E"]["f1"]
        r["states"] = frame_states(d, spec_a, spec_b)
        res["runs"][name] = r
        st = r["states"]["all"]
        print(f"{name}: E P {r['E']['precision']} R {r['E']['recall']} F1 {r['E']['f1']} FA/h {r['E']['fa_per_h']}; "
              f"CXĐ {st['cxd_rate']} Cov {st['coverage']} CondAcc {st['cond_acc']}", flush=True)
    out = ROOT / a.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
