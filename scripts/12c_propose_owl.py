"""Máy đề xuất hộp kính, ủng bản 2 (OWLv2 + pose) cho người chưa gán ở trang 12 (01/12/2026).

Vì sao: người dùng duyệt người 1-149 thấy hộp bản 1 (12b: SAM bấm dưới mắt cá, hộp hình học quanh mắt) hay không ôm đủ
ủng, kính hoặc cắt cả ống quần. So với hộp người đã duyệt (163 hộp ủng, 24 hộp kính của người 1-149), bản 1 có IoU trung
vị với hộp người khoảng 0,41 (ủng); bản 2 chọn hộp OWLv2 ("shoe", "boot", "rubber boots", "work boots"; "safety goggles",
"safety glasses", "goggles") gần mắt cá / quanh mắt theo YOLO11n-pose: ủng IoU trung vị 0,79, 89% >= 0,5, sót 3%; kính 0,62,
71% >= 0,5. Ngưỡng chọn trên chính 148 người đó (chỉ để đề xuất cho người duyệt, không phải kết quả). OWLv2 không phải
bộ phát hiện đang chấm. Người kiểm định từng người trên trang 12 như cũ; nhãn vẫn là nhãn máy có người kiểm định.

Chạy: python scripts/12c_propose_owl.py
Ghi data/ppe6/review/per_person_proposals.json (bản 1 cất ở per_person_proposals_v1.json). Không sửa nhãn.
"""
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "data" / "ppe6" / "c5" / "eval" / "test"
REV = ROOT / "data" / "ppe6" / "review"
ITEMS = REV / "per_person_items.json"
DONE = REV / "test_per_person_human.json"
OUT = REV / "per_person_proposals.json"
OWL_MODEL = "google/owlv2-base-patch16-ensemble"
QUERIES = ["shoe", "boot", "rubber boots", "work boots", "safety goggles", "safety glasses", "goggles"]
Q_CLS = [5, 5, 5, 5, 4, 4, 4]
C = 0.35

def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return ix * iy / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy + 1e-9)
def nms(items, thr=0.5):
    keep = []
    for it in sorted(items, key=lambda x: -x[1]):
        if all(iou(it[2], k[2]) < thr for k in keep): keep.append(it)
    return keep
def select(owl, k, want_g, want_b, t_b=0.12, t_g=0.10, t_extra=0.3, g_mode='owl'):
    kp, pb = k['kp'], k['pbox']; ph, pw = pb[3] - pb[1], pb[2] - pb[0]
    out = []
    if want_b:
        bs = nms([o for o in owl if o[0] == 5 and o[1] >= t_b])
        # bỏ hộp quá to (cả chân, cả người) và hộp nằm cao hơn nửa người
        bs = [o for o in bs if (o[2][3] - o[2][1]) < 0.45 * ph and (o[2][2] - o[2][0]) < 0.6 * max(pw, 0.35 * ph) and (o[2][1] + o[2][3]) / 2 > pb[1] + 0.5 * ph]
        anks = [kp[15 + s] for s in (0, 1) if kp and kp[15 + s][2] > C] if kp else []
        used = set()
        if anks:
            for s, a in enumerate(anks):
                kn = kp[13 + (0 if a is kp[15] else 1)]
                leg = max(np.hypot(kn[0] - a[0], kn[1] - a[1]), 0.08 * ph) if kn[2] > C else 0.22 * ph
                cand = [(i, o) for i, o in enumerate(bs) if i not in used and np.hypot((o[2][0] + o[2][2]) / 2 - a[0], (o[2][1] + o[2][3]) / 2 - a[1]) < 0.8 * leg]
                if cand:
                    i, o = max(cand, key=lambda x: x[1][1]); used.add(i); out.append((5, o[2], o[1]))
            # hai mắt cá trùng một hộp: thêm hộp tốt kế tiếp gần đó
        else:
            for i, o in enumerate(sorted(bs, key=lambda x: -x[1])[:2]): out.append((5, o[2], o[1]))
        # giày/ủng khác rõ trong vùng cắt (của chính người này hoặc người bên cạnh), điểm cao
        for o in bs:
            if o[1] >= t_extra and all(iou(o[2], b) < 0.3 for c, b, _ in out if c == 5): out.append((5, o[2], o[1]))
    if want_g:
        gs = nms([o for o in owl if o[0] == 4 and o[1] >= t_g])
        eyes = [kp[i] for i in (1, 2) if kp and kp[i][2] > C] if kp else []
        if eyes:
            ex, ey = np.mean([e[0] for e in eyes]), np.mean([e[1] for e in eyes])
            cand = [o for o in gs if o[2][0] - 2 <= ex <= o[2][2] + 2 and o[2][1] - 4 <= ey <= o[2][3] + 4 and (o[2][2] - o[2][0]) < 0.7 * pw]
        else:
            cand = [o for o in gs if (o[2][1] + o[2][3]) / 2 < pb[1] + 0.3 * ph]
        if cand and g_mode != 'tmpl':
            o = max(cand, key=lambda x: x[1]); out.append((4, o[2], o[1]))
        elif kp and kp[1][2] > C and kp[2][2] > C:
            d = max(np.hypot(kp[1][0] - kp[2][0], kp[1][1] - kp[2][1]), 1.0)
            cx, cy = (kp[1][0] + kp[2][0]) / 2, (kp[1][1] + kp[2][1]) / 2 + 0.09 * d
            out.append((4, [cx - 1.3 * d, cy - 0.5 * d, cx + 1.3 * d, cy + 0.5 * d], 0.0))
    return out


def region(im, box):
    W, H = im.size
    x0, y0, x1, y1 = box
    m = 0.12 * max(x1 - x0, y1 - y0)
    a, b = int(max(0, x0 - m)), int(max(0, y0 - m))
    return im.crop((a, b, int(min(W, x1 + m)), int(min(H, y1 + m)))), [x0 - a, y0 - b, x1 - a, y1 - b]


def pose_kp(pose, cr, pb):
    r = pose.predict(cr, imgsz=640, verbose=False, device=0)[0]
    if r.keypoints is None or not len(r.keypoints.data):
        return None
    bx = r.boxes.xyxy.cpu().numpy()
    ix = np.clip(np.minimum(bx[:, 2], pb[2]) - np.maximum(bx[:, 0], pb[0]), 0, None)
    iy = np.clip(np.minimum(bx[:, 3], pb[3]) - np.maximum(bx[:, 1], pb[1]), 0, None)
    ov = ix * iy / ((bx[:, 2] - bx[:, 0]) * (bx[:, 3] - bx[:, 1]) + (pb[2] - pb[0]) * (pb[3] - pb[1]) - ix * iy)
    return r.keypoints.data[int(ov.argmax())].cpu().numpy().tolist() if ov.max() > 0.3 else None


def owl_boxes(proc, model, cr):
    res = []
    for part in ("all", "low", "head"):
        if part == "all":
            sub, oy = cr, 0
        elif part == "low":
            oy = int(cr.height * 0.55)
            sub = cr.crop((0, oy, cr.width, cr.height))
        else:
            oy = 0
            sub = cr.crop((0, 0, cr.width, int(min(cr.height, max(cr.width * 0.9, cr.height * 0.3)))))
        inp = proc(text=[QUERIES], images=sub, return_tensors="pt").to("cuda")
        inp["pixel_values"] = inp["pixel_values"].half()
        with torch.no_grad():
            o = model(**inp)
        s = max(sub.size)
        r = proc.post_process_grounded_object_detection(o, threshold=0.08, target_sizes=torch.tensor([[s, s]]).cuda())[0]
        for b, sc, lb in zip(r["boxes"].tolist(), r["scores"].tolist(), r["labels"].tolist()):
            c = Q_CLS[lb]
            if (part == "low" and c != 5) or (part == "head" and c != 4):
                continue
            b = [min(max(b[0], 0), cr.width), min(max(b[1] + oy, 0), cr.height), min(max(b[2], 0), cr.width), min(max(b[3] + oy, 0), cr.height)]
            if b[2] - b[0] >= 3 and b[3] - b[1] >= 3:
                res.append([c, sc, b, part])
    return res


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from transformers import Owlv2ForObjectDetection, Owlv2Processor
    from ultralytics import YOLO
    it = json.loads(ITEMS.read_text(encoding="utf-8"))
    done = json.loads(DONE.read_text(encoding="utf-8"))["items"] if DONE.exists() else {}
    if OUT.exists() and not (REV / "per_person_proposals_v1.json").exists():
        shutil.copy(OUT, REV / "per_person_proposals_v1.json")
    proc = Owlv2Processor.from_pretrained(OWL_MODEL, use_fast=True)
    model = Owlv2ForObjectDetection.from_pretrained(OWL_MODEL, dtype=torch.float16).to("cuda").eval()
    pose = YOLO(str(ROOT / "yolo11n-pose.pt"))
    out, stat = {}, dict(persons=0, boots=0, goggles=0, goggles_template=0)
    for pid, fl in it["machine_flags"].items():
        if pid in done:
            continue
        p = it["persons"][pid]
        im = ImageOps.exif_transpose(Image.open(EVAL / "images" / p["file"])).convert("RGB")
        cr, pb = region(im, p["box"])
        k = dict(kp=pose_kp(pose, cr, pb), pbox=pb)
        wg, wb = ("G" in fl or "GK" in fl), ("B" in fl or "BK" in fl)
        sel = select(owl_boxes(proc, model, cr), k, wg, wb)
        boxes = []
        for c, b, sc in sel:
            unclear = ("G" not in fl) if c == 4 else ("B" not in fl)
            boxes.append(dict(cls=c, unclear=unclear, origin="may", b=[b[0] / cr.width, b[1] / cr.height, b[2] / cr.width, b[3] / cr.height]))
            stat["boots" if c == 5 else "goggles"] += 1
            stat["goggles_template"] += int(c == 4 and sc == 0.0)
        out[pid] = boxes
        stat["persons"] += 1
    OUT.write_text(json.dumps(dict(note="hộp đề xuất bản 2 của máy (OWLv2 + pose + cờ máy lọc), không dùng bộ phát hiện đang "
                                        "chấm; người kiểm định trên trang 12", stat=stat, proposals=out), ensure_ascii=False), encoding="utf-8")
    print(stat)


if __name__ == "__main__":
    main()
