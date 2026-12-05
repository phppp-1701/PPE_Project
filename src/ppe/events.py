"""Bước 6: vòng đời sự kiện vi phạm và minh chứng (spec 5.5, mục 3.4.6; trường sự kiện theo Bảng 3.7).

Mỗi (source_id, session_id, track_id) có tối đa một sự kiện đang mở; PPE không nằm trong khóa.
Đóng `recovered` chỉ khi mọi PPE bắt buộc đạt điều kiện khắc phục (missing_items rỗng chưa đủ).
"""

import copy
import time
import uuid
from pathlib import Path

ACTIVE, PENDING, CLOSED = "active", "pending_observation", "closed"


_RV_MODULE = None


def _compute_evidence_crop(h, w, box):
    """Tính vùng crop quanh người vi phạm đủ ngữ cảnh đầu-chân và chỗ đặt banner."""
    if box is None or len(box) < 4 or h <= 0 or w <= 0:
        return None
    x1, y1, x2, y2 = [float(v) for v in box[:4]]
    x1, x2 = max(0.0, min(w - 1.0, min(x1, x2))), max(0.0, min(float(w), max(x1, x2)))
    y1, y2 = max(0.0, min(h - 1.0, min(y1, y2))), max(0.0, min(float(h), max(y1, y2)))
    bw, bh = x2 - x1, y2 - y1
    if bw < 4.0 or bh < 4.0:
        return None

    pad_x = max(bw * 0.48, 56.0)
    pad_top = max(bh * 0.30, 88.0)
    pad_bot = max(bh * 0.14, 32.0)

    crop_h = min(float(h), max(bh + pad_top + pad_bot, 420.0))
    crop_w = min(float(w), max(bw + 2.0 * pad_x, crop_h * 0.78, 340.0))

    cx = 0.5 * (x1 + x2)
    cy = 0.5 * ((y1 - pad_top) + (y2 + pad_bot))
    cx1 = max(0.0, min(float(w) - crop_w, cx - 0.5 * crop_w))
    cy1 = max(0.0, min(float(h) - crop_h, cy - 0.5 * crop_h))
    ix1, iy1 = int(round(cx1)), int(round(cy1))
    ix2, iy2 = min(w, max(ix1 + 1, int(round(cx1 + crop_w)))), min(h, max(iy1 + 1, int(round(cy1 + crop_h))))
    if (ix2 - ix1) >= int(w * 0.96) and (iy2 - iy1) >= int(h * 0.96):
        return None
    ch = iy2 - iy1
    scale = min(2.2, 600.0 / ch) if ch < 600 else 1.0
    return ix1, iy1, ix2, iy2, scale


def _shift_box(b, cx1, cy1, scale):
    import numpy as np
    arr = np.asarray(b, dtype=float)
    return np.array(
        [(arr[0] - cx1) * scale, (arr[1] - cy1) * scale, (arr[2] - cx1) * scale, (arr[3] - cy1) * scale],
        dtype=float,
    )


def _zoom_out_for_track(out, tid, crop):
    """Tạo bản sao tối giản của `out` chỉ giữ đúng người vi phạm `tid` trong tọa độ ảnh zoom."""
    if out is None or crop is None:
        return out
    import numpy as np
    from types import SimpleNamespace

    cx1, cy1, cx2, cy2, scale = crop
    tracks = []
    for t in out.get("tracks", []):
        if getattr(t, "track_id", None) != tid:
            continue
        tc = copy.copy(t)
        tc.xyxy = _shift_box(t.xyxy, cx1, cy1, scale)
        extra = getattr(t, "extra", None)
        if isinstance(extra, dict):
            tc.extra = dict(extra)
            kps = extra.get("kps")
            if kps is not None:
                k_arr = np.asarray(kps, dtype=float).copy()
                if k_arr.ndim == 2 and k_arr.shape[1] >= 2:
                    k_arr[:, 0] = (k_arr[:, 0] - cx1) * scale
                    k_arr[:, 1] = (k_arr[:, 1] - cy1) * scale
                tc.extra["kps"] = k_arr.tolist()
        tracks.append(tc)

    ppe_list = []
    assoc_orig = out.get("assoc")
    assoc_copy = None
    if assoc_orig is not None and hasattr(assoc_orig, "owned"):
        tid_items = assoc_orig.owned.get(tid, {})
        owned_copy = {}
        id_map = {}
        for key, dets in tid_items.items():
            copied_dets = []
            for d in dets:
                dc = id_map.get(id(d))
                if dc is None:
                    dc = copy.copy(d)
                    dc.xyxy = _shift_box(d.xyxy, cx1, cy1, scale)
                    id_map[id(d)] = dc
                    ppe_list.append(dc)
                copied_dets.append(dc)
            owned_copy[key] = copied_dets
        assoc_copy = SimpleNamespace(owned={tid: owned_copy}, rejected=[])
    else:
        for d in out.get("ppe", []):
            bx = getattr(d, "xyxy", None)
            if bx is not None and bx[2] >= cx1 and bx[0] <= cx2 and bx[3] >= cy1 and bx[1] <= cy2:
                dc = copy.copy(d)
                dc.xyxy = _shift_box(bx, cx1, cy1, scale)
                ppe_list.append(dc)

    states_copy = {}
    orig_st = (out.get("states") or {}).get(tid)
    if isinstance(orig_st, dict):
        st_tid = {}
        for nm, val in orig_st.items():
            vc = dict(val)
            sides = val.get("sides")
            if isinstance(sides, dict):
                sides_c = {}
                for sd, (state_v, det_v) in sides.items():
                    if isinstance(det_v, dict) and det_v.get("held_box") is not None:
                        dc = dict(det_v)
                        dc["held_box"] = _shift_box(det_v["held_box"], cx1, cy1, scale)
                        sides_c[sd] = (state_v, dc)
                    else:
                        sides_c[sd] = (state_v, det_v)
                vc["sides"] = sides_c
            st_tid[nm] = vc
        states_copy[tid] = st_tid

    zoomed = {
        "tracks": tracks,
        "lost": [],
        "ppe": ppe_list,
        "states": states_copy,
        "display": {tid: dict((out.get("display") or {}).get(tid, {}))} if out.get("display") else {},
    }
    if assoc_copy is not None:
        zoomed["assoc"] = assoc_copy
    return zoomed


def _draw_annotated_evidence(frame, box, ev, out=None, cfg=None):
    import cv2

    fh, fw = frame.shape[:2]
    crop = _compute_evidence_crop(fh, fw, box)
    if crop is not None:
        cx1, cy1, cx2, cy2, scale = crop
        patch = frame[cy1:cy2, cx1:cx2]
        if scale > 1.01:
            zw = max(1, int(round((cx2 - cx1) * scale)))
            zh = max(1, int(round((cy2 - cy1) * scale)))
            img = cv2.resize(patch, (zw, zh), interpolation=cv2.INTER_CUBIC)
        else:
            img = patch.copy()
        draw_out = _zoom_out_for_track(out, ev.get("track_id"), crop)
        draw_box = _shift_box(box, cx1, cy1, scale) if box is not None else None
    else:
        img = frame.copy()
        draw_out = out
        draw_box = box

    drawn = False
    if draw_out is not None and cfg is not None:
        global _RV_MODULE
        try:
            if _RV_MODULE is None:
                p = Path(__file__).resolve().parents[2] / "scripts" / "05_run_video.py"
                if p.exists():
                    import importlib.util
                    spec = importlib.util.spec_from_file_location("run_video_draw", p)
                    m = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(m)
                    _RV_MODULE = m
            if _RV_MODULE is not None:
                filtered_out = draw_out
                if "assoc" in draw_out and draw_out.get("ppe") and hasattr(_RV_MODULE, "box_status"):
                    st = _RV_MODULE.box_status(draw_out, cfg)
                    filtered_out = dict(draw_out, ppe=[d for d in draw_out["ppe"] if st[id(d)][0] != "bac_bo"])
                img = _RV_MODULE.draw(img, filtered_out, cfg, False)
                drawn = True
        except Exception:
            pass

    if draw_box is None:
        return img

    x1, y1, x2, y2 = [int(round(float(v))) for v in draw_box[:4]]
    h, w = img.shape[:2]
    x1, x2 = max(0, min(w - 1, x1)), max(0, min(w - 1, x2))
    y1, y2 = max(0, min(h - 1, y1)), max(0, min(h - 1, y2))

    tag_map = {"helmet": "Mu", "vest": "Ao", "gloves": "Gang", "goggles": "Kinh", "boots": "Ung"}
    missing_vi = [tag_map.get(m, m).upper() for m in ev.get("missing_items", [])]
    label = f"VI PHAM ID {ev['track_id']}: THIEU {', '.join(missing_vi) if missing_vi else 'PPE'}"
    s = max(0.5, h / 1080 * 0.75)
    (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, s, 2)
    if tw + 16 > w and tw > 0:
        s = max(0.36, s * (w - 16) / tw)
        (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, s, 2)
    banner_h = th + 10
    bx1 = max(0, min(max(0, w - tw - 14), x1))
    if drawn:
        s_tag = max(0.45, h / 1080 * 0.7)
        (_, tag_th), tag_base = cv2.getTextSize("ID 0 (0.99)", cv2.FONT_HERSHEY_SIMPLEX, s_tag, 1)
        tag_top = max(0, y1 - tag_th - tag_base - 4)
        tag_bottom = tag_top + tag_th + tag_base + 4
        if tag_top >= banner_h + 4:
            by1 = tag_top - banner_h - 4
        else:
            by1 = min(max(0, h - banner_h - 1), max(y1 + 6, tag_bottom + 4))
    else:
        by1 = max(0, y1 - banner_h - 2)
    cv2.rectangle(img, (bx1, by1), (min(w - 1, bx1 + tw + 12), by1 + banner_h), (0, 0, 200), -1)
    cv2.putText(img, label, (bx1 + 6, by1 + th + 4), cv2.FONT_HERSHEY_SIMPLEX, s, (255, 255, 255), 2, cv2.LINE_AA)

    if not drawn:
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 4)

    return img


class EventManager:
    def __init__(self, source_id, session_id, required_ppe, evidence_dir=None, policy_version=1, on_change=None,
                 evidence_interval_s=0.0, evidence_max=0, relink=None, auto_close_on_recover=True):
        self.source_id, self.session_id = source_id, session_id
        self.required = list(required_ppe)
        self.evidence_dir = Path(evidence_dir) if evidence_dir else None
        # cấu trúc lưu: <evidence_dir>/<YYYY-MM-DD>/<session_id>/<event_id>_<n>.jpg
        # (tách theo ngày trước, phiên sau — duyệt lịch sử vi phạm dễ, tên thư mục tự giải thích)
        self.policy_version = policy_version
        self.on_change = on_change              # hàm nhận (loại thay đổi, bản sao sự kiện), vd. ghi file / gửi backend
        # Chu kỳ chụp minh chứng (theo chuẩn hệ thống giám sát): chụp ngay khi phát hiện,
        # sau đó chỉ chụp lại mỗi evidence_interval_s giây và tối đa evidence_max ảnh/sự kiện.
        # 0 = giữ hành vi cũ (chụp lúc phát hiện và khi thiếu món PPE mới).
        self.evidence_interval_s = float(evidence_interval_s)
        self.evidence_max = int(evidence_max)
        self.auto_close_on_recover = bool(auto_close_on_recover)
        self.open = {}                          # track_id -> sự kiện đang mở
        self.closed = []
        # R1 (docs/experiments/2026-11-27_unknown_fix_plan.md): {iou, max_gap_s}. Người mới được xác nhận vi phạm ở đúng chỗ
        # một người có sự kiện đang chờ quan sát (IoU hộp cuối >= iou, vắng <= max_gap_s) -> nối vào sự kiện đó (đổi mã
        # theo dõi), không tạo sự kiện mới. None: như cũ.
        self.relink = relink
        self._gone = {}                         # track_id có sự kiện mở -> t lần đầu vắng mặt (absent)
        self._ever_missing = {}                 # event_id -> tập các PPE từng bị thiếu trong sự kiện (không bị xóa khi recovered)

    def _emit(self, kind, ev):
        ev["history"].append({"t": ev["last_change_time"], "change": kind, "missing_items": list(ev["missing_items"])})
        if self.on_change:
            self.on_change(kind, copy.deepcopy(ev))

    def _evidence(self, ev, frame, box, t, out=None, cfg=None):
        """Lưu tệp trước, rồi mới ghi đường dẫn vào sự kiện (spec mục 6).

        Chu kỳ theo cấu hình (mục events trong configs/pipeline.yaml): ảnh đầu tiên chụp
        ngay khi phát hiện vi phạm; các ảnh sau chỉ chụp khi đủ evidence_interval_s giây
        kể từ lần chụp trước và không vượt evidence_max ảnh cho một sự kiện."""
        if frame is None or self.evidence_dir is None:
            return
        if self.evidence_max and len(ev["evidence_refs"]) >= self.evidence_max:
            return
        last_t = ev.get("_last_evidence_t")
        if last_t is not None and self.evidence_interval_s > 0 and t - last_t < self.evidence_interval_s:
            return
        import cv2

        img = _draw_annotated_evidence(frame, box, ev, out=out, cfg=cfg)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        day_dir = self.evidence_dir / time.strftime("%Y-%m-%d")
        target_dir = day_dir / self.session_id
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / f"{ev['event_id']}_{len(ev['evidence_refs'])}.jpg"
        if cv2.imwrite(str(path), img):
            ev["evidence_refs"].append({"t": t, "path": str(path)})
            ev["_last_evidence_t"] = t

    def update(self, t, track_id, checks, frame=None, box=None, out=None, cfg=None):
        """checks: {ppe: temporal.Check} của người này ở thời điểm t (chỉ gọi khi người có mặt ở khung)."""
        confirmed = [p for p in self.required if checks[p].missing_confirmed]
        self._gone.pop(track_id, None)
        ev = self.open.get(track_id)
        if ev is None and confirmed and self.relink and box is not None:
            ev = self._relink(t, track_id, box)
        if ev is None:
            if confirmed:
                starts = [checks[p].since for p in confirmed if checks[p].since is not None]
                ev = dict(event_id=str(uuid.uuid4()), source_id=self.source_id, session_id=self.session_id,
                          track_id=track_id, start_time=min(starts) if starts else t, confirmed_at=t,
                          last_seen_time=t, missing_items=sorted(confirmed), event_state=ACTIVE, end_time=None,
                          close_reason=None, evidence_refs=[], policy_version=self.policy_version,
                          history=[], last_change_time=t)
                self.open[track_id] = ev
                self._ever_missing[ev["event_id"]] = set(ev["missing_items"])
                if box is not None:
                    ev["last_box"] = [float(v) for v in box]
                self._evidence(ev, frame, box, t, out=out, cfg=cfg)
                self._emit("created", ev)
            return ev

        changed = []
        if box is not None:
            ev["last_box"] = [float(v) for v in box]
        if any(checks[p].valid_now for p in self.required):
            ev["last_seen_time"] = t
            if ev["event_state"] == PENDING:
                ev["event_state"] = ACTIVE
                changed.append("active")
        elif ev["event_state"] == ACTIVE:
            ev["event_state"] = PENDING                       # không có quan sát hợp lệ mới; không có timeout
            changed.append("pending_observation")
        added = [p for p in confirmed if p not in ev["missing_items"]]
        removed = [p for p in ev["missing_items"] if checks[p].recovered]
        if added:
            self._ever_missing.setdefault(ev["event_id"], set(ev["missing_items"])).update(added)
        all_recovered = bool(self.required) and all(checks[p].recovered for p in self.required)
        if all_recovered:
            # Giữ lại các PPE từng vi phạm thay vì xóa sạch về `[]` khi người lao động đeo lại
            ever = self._ever_missing.get(ev["event_id"]) or set(ev["missing_items"])
            ev["missing_items"] = sorted(ever | set(added))
            reason = "recovered" if self.auto_close_on_recover else "recovered_pending_admin"
            self._close(ev, t, reason)
            return ev
        if added or removed:
            ev["missing_items"] = sorted((set(ev["missing_items"]) | set(added)) - set(removed))
            changed.append("missing_items")
            if added:
                self._evidence(ev, frame, box, t, out=out, cfg=cfg)
        if changed:
            ev["last_change_time"] = t
            self._emit("+".join(changed), ev)
        return ev

    def _relink(self, t, track_id, box):
        best = None
        for tid, ev in self.open.items():
            b = ev.get("last_box")
            gone = self._gone.get(tid)
            if tid == track_id or gone is None or b is None or t - gone > self.relink["max_gap_s"]:
                continue
            ix = max(0.0, min(b[2], box[2]) - max(b[0], box[0]))
            iy = max(0.0, min(b[3], box[3]) - max(b[1], box[1]))
            i = ix * iy
            u = (b[2] - b[0]) * (b[3] - b[1]) + (box[2] - box[0]) * (box[3] - box[1]) - i
            iou = i / u if u > 0 else 0.0
            if iou >= self.relink["iou"] and (best is None or iou > best[0]):
                best = (iou, tid)
        if best is None:
            return None
        ev = self.open.pop(best[1])
        self._gone.pop(best[1], None)
        ev.setdefault("relinked_from", []).append(ev["track_id"])
        ev["track_id"] = track_id
        self.open[track_id] = ev
        return ev

    def absent(self, t, present_ids):
        """Người có sự kiện đang mở nhưng không xuất hiện ở khung này -> chờ quan sát (giữ kết quả gần nhất)."""
        for tid, ev in self.open.items():
            if tid not in present_ids:
                self._gone.setdefault(tid, t)
            if tid not in present_ids and ev["event_state"] == ACTIVE:
                ev["event_state"] = PENDING
                ev["last_change_time"] = t
                self._emit("pending_observation", ev)

    def _close(self, ev, t, reason):
        ev.update(event_state=CLOSED, end_time=t, close_reason=reason, last_change_time=t)
        del self.open[ev["track_id"]]
        self._ever_missing.pop(ev["event_id"], None)
        self.closed.append(ev)
        self._emit("closed", ev)

    def mark_closed_external(self, event_id):
        """Gỡ sự kiện đã được Admin đóng thủ công trên UI khỏi danh sách đang theo dõi trực tiếp."""
        for tid, ev in list(self.open.items()):
            if ev.get("event_id") == event_id:
                del self.open[tid]
                self._gone.pop(tid, None)
                self._ever_missing.pop(event_id, None)
                return True
        return False

    def end_session(self, t, reason="session_ended_unverified"):
        """Kết thúc phiên (hết video / dừng camera) hoặc đổi PPE bắt buộc áp dụng ngay (reason="policy_changed")."""
        for ev in list(self.open.values()):
            self._close(ev, t, reason)
