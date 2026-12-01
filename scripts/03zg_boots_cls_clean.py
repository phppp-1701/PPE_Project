"""Bộ dữ liệu phân loại ủng SẠCH (chỉ nhãn gốc, không nhãn máy) cho bộ phân loại ảnh cắt bàn chân riêng (30/11/2026).

Người dùng chọn (30/11/2026): bộ phát hiện giữ nguyên; ủng/giày bảo hộ phân biệt với giày thường bằng một bộ phân loại
riêng, học chỉ từ hai bộ giày ngoài với nhãn gốc của tác giả:
- data/raw/safety_shoe_vf (Public Domain): 1 safety-shoe -> safety_boot, 0 no_safety-shoe -> not_safety_foot;
- data/raw/safety_shoes_nc (CC BY 4.0): 0 Safety-shoes, 4 safety_shoe -> safety_boot; 2 not_safety_shoe -> not_safety_foot;
  bỏ 1 'd', 3 person.
- data/raw/construction_ppe_v2 (người dùng duyệt thêm 30/11/2026): 3 boots -> safety_boot, 9 no_boots -> not_safety_foot
  (nhãn gốc; no_boots chủ yếu giày thể thao, giày vải đang mang), bỏ ảnh trùng cảnh đánh giá.
Không dùng boxes.csv / decisions (nhãn máy), không dùng SH17, CHV.

Ảnh cắt mô phỏng ảnh cắt bàn chân của pipeline (vuông quanh mắt cá, cạnh 1,6 x cẳng chân, ppe.parts.extend_box): không có
pose trên ảnh cận chân, nên lấy theo hộp giày: tâm x = tâm hộp, tâm y = mép trên hộp + a x cao hộp (mắt cá ở phần trên
giày), cạnh = c x cạnh dài hộp; train lấy a, c ngẫu nhiên và xê dịch, val cố định (a 0,3, c 2,4). Tăng cường giống video
như 03y (nhòe, tối, nén, trắng đen) chỉ ở train. Chia train/val theo ẢNH GỐC (tên trước `_jpg.rf.` / `_png.rf.`), 15%
nhóm vào val, để các bản tăng cường của Roboflow không nằm ở cả hai phần.

Chạy: python scripts/03zg_boots_cls_clean.py
Ghi data/ppe6/boots_clean/{train,val}/{safety_boot,not_safety_foot}/*.jpg và summary.json. Không sửa data/raw.
"""
import json
import random
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "ppe6" / "boots_clean"
SRC = {
    "vf": (ROOT / "data" / "raw" / "safety_shoe_vf", {1: "safety_boot", 0: "not_safety_foot"}),
    "nc": (ROOT / "data" / "raw" / "safety_shoes_nc", {0: "safety_boot", 4: "safety_boot", 2: "not_safety_foot"}),
}
# Người dùng duyệt 30/11/2026: thêm Construction-PPE bản mới (nhãn gốc của tác giả, ảnh công trường, giày đang mang):
# 3 boots -> safety_boot, 9 no_boots -> not_safety_foot; bỏ ảnh trùng cảnh đánh giá (external/cppe2/eval_overlap.txt).
CPPE2 = ROOT / "data" / "raw" / "construction_ppe_v2"
CPPE2_MAP = {3: "safety_boot", 9: "not_safety_foot"}
SEED = 20261130
VAL_FRAC = 0.15
MIN_BOX_PX = 12            # hộp giày nhỏ hơn mức này (cạnh dài, ảnh gốc) thì bỏ
SAVE_PX = 224
TRAIN_COPIES = {"safety_boot": 1, "not_safety_foot": 4}   # giày thường ít hơn khoảng 8 lần: cắt nhiều bản xê dịch hơn
GROUP_RE = re.compile(r"^(?P<g>.+?)_(?:jpg|jpeg|png)\.rf\.[0-9a-f]+$", re.I)


def group_of(stem):
    m = GROUP_RE.match(stem)
    return m.group("g") if m else stem


def items():
    out = []
    for src, (root, cmap) in SRC.items():
        for split in ("train", "valid", "test"):
            for lab in sorted((root / split / "labels").glob("*.txt")):
                imgs = list((root / split / "images").glob(lab.stem + ".*"))
                if not imgs:
                    continue
                for line in lab.read_text(encoding="utf-8").splitlines():
                    t = line.split()
                    if len(t) != 5 or int(t[0]) not in cmap:
                        continue
                    out.append(dict(src=src, img=imgs[0], cls=cmap[int(t[0])], box=[float(x) for x in t[1:]],
                                    group=f"{src}:{group_of(lab.stem)}"))
    bad = set((ROOT / "data" / "ppe6" / "external" / "cppe2" / "eval_overlap.txt").read_text(encoding="utf-8").split())
    for lab in sorted((CPPE2 / "labels").rglob("*.txt")):
        imgs = list((CPPE2 / "images" / lab.parent.name).glob(lab.stem + ".*"))
        if not imgs or "cppe2__" + imgs[0].name in bad:
            continue
        for line in lab.read_text(encoding="utf-8").splitlines():
            t = line.split()
            if len(t) == 5 and int(t[0]) in CPPE2_MAP:
                out.append(dict(src="cppe2", img=imgs[0], cls=CPPE2_MAP[int(t[0])], box=[float(x) for x in t[1:]],
                                group=f"cppe2:{lab.stem}"))
    return out


def augment(crop, rng):
    a = dict(prob=0.35, blur_px=(5, 15), dark=(0.35, 0.8), jpeg=(20, 60), gray=0.15)   # như configs/ppe6.yaml parts.aug
    if rng.random() < a["prob"]:
        n = rng.randint(*a["blur_px"])
        k = np.zeros((n, n), np.float32)
        k[n // 2, :] = 1.0 / n
        k = cv2.warpAffine(k, cv2.getRotationMatrix2D((n / 2 - 0.5, n / 2 - 0.5), rng.uniform(0, 180), 1.0), (n, n))
        crop = cv2.filter2D(crop, -1, k / max(k.sum(), 1e-6))
    if rng.random() < a["prob"]:
        crop = np.clip(crop.astype(np.float32) * rng.uniform(*a["dark"]), 0, 255).astype(np.uint8)
    if rng.random() < a["prob"]:
        ok, buf = cv2.imencode(".jpg", crop, [cv2.IMWRITE_JPEG_QUALITY, rng.randint(*a["jpeg"])])
        crop = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if rng.random() < a["gray"]:
        crop = cv2.cvtColor(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR)
    return crop


def cut(im, box, a, c, shift=(0.0, 0.0)):
    H, W = im.shape[:2]
    cx, cy, bw, bh = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    side = c * max(bw, bh)
    x = cx + shift[0] * side
    y = (cy - bh / 2) + a * bh + shift[1] * side
    x0, y0, x1, y1 = int(round(x - side / 2)), int(round(y - side / 2)), int(round(x + side / 2)), int(round(y + side / 2))
    # như ppe.parts.cut: phần ngoài ảnh đệm đen (pipeline cắt theo khung, chân sát mép cũng bị cắt)
    pad = max(0, -x0, -y0, x1 - W, y1 - H)
    if pad:
        im = cv2.copyMakeBorder(im, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        x0, y0, x1, y1 = x0 + pad, y0 + pad, x1 + pad, y1 + pad
    crop = im[y0:y1, x0:x1]
    if max(crop.shape[:2]) > SAVE_PX:
        f = SAVE_PX / max(crop.shape[:2])
        crop = cv2.resize(crop, (round(crop.shape[1] * f), round(crop.shape[0] * f)), interpolation=cv2.INTER_AREA)
    return crop


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    rng = random.Random(SEED)
    its = items()
    groups = sorted({it["group"] for it in its})
    rng.shuffle(groups)
    val_groups = set(groups[: int(len(groups) * VAL_FRAC)])
    if OUT.exists():
        shutil.rmtree(OUT)
    cnt = Counter()
    skipped = Counter()
    by_img = defaultdict(list)
    for it in its:
        by_img[it["img"]].append(it)
    for img, lst in sorted(by_img.items()):
        im = cv2.imdecode(np.fromfile(str(img), dtype=np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            skipped["unreadable"] += len(lst)
            continue
        H, W = im.shape[:2]
        for k, it in enumerate(lst):
            if max(it["box"][2] * W, it["box"][3] * H) < MIN_BOX_PX:
                skipped["small"] += 1
                continue
            part = "val" if it["group"] in val_groups else "train"
            d = OUT / part / it["cls"]
            d.mkdir(parents=True, exist_ok=True)
            if part == "val":
                crops = [cut(im, it["box"], 0.3, 2.4)]
            else:
                crops = []
                for _ in range(TRAIN_COPIES[it["cls"]]):
                    c = cut(im, it["box"], rng.uniform(0.1, 0.5), rng.uniform(1.6, 3.4),
                            (rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)))
                    crops.append(augment(c, rng))
            for j, c in enumerate(crops):
                name = f"{it['src']}_{img.stem[:60]}_{k}_{j}.jpg"
                cv2.imencode(".jpg", c, [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tofile(str(d / name))
                cnt[(part, it["cls"], it["src"])] += 1
    summ = dict(note="nhãn gốc hai bộ giày; không nhãn máy", seed=SEED, val_frac=VAL_FRAC, groups=len(groups),
                val_groups=len(val_groups), boxes=Counter(it["cls"] for it in its), skipped=skipped,
                crops={"|".join(k): v for k, v in sorted(cnt.items())})
    (OUT / "summary.json").write_text(json.dumps(summ, ensure_ascii=False, indent=1, default=dict), encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1, default=dict))


if __name__ == "__main__":
    main()
