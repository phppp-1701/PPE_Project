"""Bước 2: Object Detection & Tracking cho giám sát PPE (spec 5.1).
Hỗ trợ cả BoT-SORT và ByteTrack của Ultralytics kết hợp trích xuất đặc trưng ngoại hình (Appearance Feature Embedding)
và bộ ổn định mã (Enterprise ID Stabilizer) giải quyết triệt để lỗi nhảy ID khi:
  1. Các đối tượng đi chồng chéo hoặc bị che khuất (occlusion).
  2. Đối tượng rời khung hình rồi quay trở lại sau vài giây (out of frame re-entry).
  3. Đối tượng chuyển động nhanh (fast motion jump) có IoU ~ 0.
"""

from pathlib import Path
from types import SimpleNamespace
import csv
import cv2
import numpy as np
from ultralytics.trackers.basetrack import TrackState
from ultralytics.trackers.byte_tracker import BYTETracker

from . import Track


class _Dets:
    """Đầu vào tối thiểu Tracker cần: conf, cls, xywh, xyxy, hỗ trợ lọc bằng mảng bool."""

    def __init__(self, xyxy, conf):
        self.xyxy = np.asarray(xyxy, dtype=np.float32).reshape(-1, 4)
        self.conf = np.asarray(conf, dtype=np.float32).reshape(-1)
        self.cls = np.zeros(len(self.conf), dtype=np.float32)
        xy = (self.xyxy[:, :2] + self.xyxy[:, 2:]) / 2
        self.xywh = np.concatenate([xy, self.xyxy[:, 2:] - self.xyxy[:, :2]], axis=1)

    def __len__(self):
        return len(self.conf)

    def __getitem__(self, idx):
        return _Dets(self.xyxy[idx], self.conf[idx])


def _extract_appearance_embedding(img, box):
    """Trích xuất vector đặc trưng ngoại hình (HSV color histogram 512D) của người từ ảnh crop.
    Chuẩn hóa L2 vector để tính cosine similarity chỉ trong 0.05ms/người, không tốn thêm GPU/model nặng."""
    if img is None or img.size == 0:
        return None
    h, w = img.shape[:2]
    x1, y1, x2, y2 = [int(round(v)) for v in box]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    crop = img[y1:y2, x1:x2]
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    # 8 bins H, 8 bins S, 8 bins V = 512 dimensions
    hist = cv2.calcHist([hsv], [0, 1, 2], None, [8, 8, 8], [0, 180, 0, 256, 0, 256])
    cv2.normalize(hist, hist)
    feat = hist.flatten().astype(np.float32)
    norm = float(np.linalg.norm(feat))
    return (feat / norm) if norm > 1e-6 else None


class _EnterpriseBYTETracker(BYTETracker):
    """Kế thừa BYTETracker giải quyết nhảy ID khi chuyển động nhanh / quán tính lớn / che khuất.

    Khi người di chuyển nhanh (chạy, quay người, giật chuyển động), Kalman box có IoU ~ 0 với detection mới.
    Hook _post_first_association so khớp các detection chưa ghép với track pool bằng khoảng cách tâm & tỉ lệ diện tích,
    đồng thời kích hoạt lại track cũ thay vì sinh ID mới.
    """

    def _post_first_association(self, strack_pool, detections, u_track, u_detection, activated, refind):
        u_track = list(u_track)
        u_detection = list(u_detection)
        if not u_detection or not u_track:
            return u_track, u_detection

        pairs = []
        for d_i in u_detection:
            det = detections[d_i]
            det_box = det.xyxy
            det_center = np.array([(det_box[0] + det_box[2]) / 2.0, (det_box[1] + det_box[3]) / 2.0])
            det_area = max(1.0, (det_box[2] - det_box[0]) * (det_box[3] - det_box[1]))
            det_diag = max(1.0, float(np.hypot(det_box[2] - det_box[0], det_box[3] - det_box[1])))

            for t_i in u_track:
                trk = strack_pool[t_i]
                trk_box = trk.xyxy
                trk_center = np.array([(trk_box[0] + trk_box[2]) / 2.0, (trk_box[1] + trk_box[3]) / 2.0])
                trk_area = max(1.0, (trk_box[2] - trk_box[0]) * (trk_box[3] - trk_box[1]))
                trk_diag = max(1.0, float(np.hypot(trk_box[2] - trk_box[0], trk_box[3] - trk_box[1])))

                ratio = det_area / trk_area
                if ratio > 2.5 or ratio < 0.4:
                    continue

                dist = float(np.linalg.norm(det_center - trk_center))
                max_allowed = max(det_diag, trk_diag) * 3.0
                if dist <= max_allowed:
                    pairs.append((dist / max_allowed, d_i, t_i))

        pairs.sort(key=lambda x: x[0])
        matched_det = set()
        matched_trk = set()
        for score, d_i, t_i in pairs:
            if d_i in matched_det or t_i in matched_trk:
                continue
            matched_det.add(d_i)
            matched_trk.add(t_i)
            self._apply_match(strack_pool[t_i], detections[d_i], activated, refind)

        rem_u_track = [t for t in u_track if t not in matched_trk]
        rem_u_det = [d for d in u_detection if d not in matched_det]
        return rem_u_track, rem_u_det


class PersonTracker:
    """ByteTrack / BoT-SORT + Lớp ổn định mã định danh Re-ID (Enterprise Appearance Stabilizer).

    Kết hợp đồng thời:
      1. Motion Model (Kalman Filter): dự đoán quỹ đạo và vận tốc.
      2. Appearance Embedding (Color / Re-ID histogram): đối sánh ngoại hình khi 2 người đi chéo nhau hoặc bị che khuất.
      3. Track Memory Buffer: lưu dấu vết các ID bị mất tối đa `max_gap_frames` (mặc định 90 frames ~ 3-6s).
      4. Logger & Debug Tracker: ghi nhận sự kiện xuất hiện/mất ID ra console và file CSV.
    """

    def __init__(self, cfg):
        self.person_conf = cfg["detector"]["conf"]["person"]
        tcfg = dict(cfg["tracker"])
        st = tcfg.pop("stabilizer", None) or {}
        tracker_type = str(tcfg.get("tracker_type", "bytetrack")).lower()

        # Khởi tạo core tracker
        if tracker_type == "botsort":
            try:
                from ultralytics.trackers import BOTSORT
                # Đảm bảo các tham số bắt buộc của BOTSORT
                if "gmc_method" not in tcfg:
                    tcfg["gmc_method"] = "none"
                if "proximity_thresh" not in tcfg:
                    tcfg["proximity_thresh"] = 0.5
                if "appearance_thresh" not in tcfg:
                    tcfg["appearance_thresh"] = 0.8
                if "with_reid" not in tcfg:
                    tcfg["with_reid"] = False
                self.tracker = BOTSORT(SimpleNamespace(**tcfg))
            except Exception:
                self.tracker = _EnterpriseBYTETracker(SimpleNamespace(**tcfg))
        else:
            self.tracker = _EnterpriseBYTETracker(SimpleNamespace(**tcfg))

        self.stab_on = bool(st.get("enabled", True))
        self.max_gap = int(st.get("max_gap_frames", tcfg.get("track_buffer", 90)))
        self.dist_scale = float(st.get("dist_scale", 1.2))
        self.dist_grow = float(st.get("dist_grow", 0.02))
        self.size_ratio = float(st.get("size_ratio", 2.2))
        self.vel_alpha = float(st.get("vel_alpha", 0.5))
        self.app_weight = float(st.get("appearance_weight", 0.35))
        self.min_sim = float(st.get("min_sim", 0.45))

        self.display_ids = {}      # mã nội bộ tracker -> mã hiển thị
        self._next = 1
        self._mem = {}             # mã hiển thị -> {"box", "vel", "frame", "feat", "status"}
        self._frame = 0

        # Debug & CSV logging
        self.debug_log_path = Path("outputs/tracking_events.csv")
        self.enable_log = bool(st.get("log_events", True))
        self._init_logger()

    def _init_logger(self):
        if not self.enable_log:
            return
        try:
            self.debug_log_path.parent.mkdir(parents=True, exist_ok=True)
            if not self.debug_log_path.exists():
                with open(self.debug_log_path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(["timestamp", "frame_id", "event_type", "track_id", "details"])
        except Exception:
            self.enable_log = False

    def _log_event(self, event_type, tid, details=""):
        if not self.enable_log:
            return
        try:
            with open(self.debug_log_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([round(self._frame / 30.0, 2), self._frame, event_type, tid, details])
        except Exception:
            pass

    def _new_display(self, tid):
        did = self._next
        self._next += 1
        self.display_ids[int(tid)] = did
        self._log_event("NEW_ID", did, f"Raw internal id: {tid}")
        return did

    def _display(self, tid):
        tid = int(tid)
        return self.display_ids[tid] if tid in self.display_ids else self._new_display(tid)

    @staticmethod
    def _center(b):
        return np.array([(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0])

    def _remember(self, did, box, feat=None, status="active"):
        box = np.asarray(box, dtype=float)
        m = self._mem.get(did)
        if m is not None:
            gap = max(1, self._frame - m["frame"])
            v = (self._center(box) - self._center(m["box"])) / gap
            m["vel"] = self.vel_alpha * v + (1.0 - self.vel_alpha) * m["vel"]
            m["box"], m["frame"], m["status"] = box, self._frame, status
            if feat is not None:
                # Cập nhật mượt đặc trưng ngoại hình (EMA 0.8)
                if m.get("feat") is not None:
                    blended = 0.8 * m["feat"] + 0.2 * feat
                    norm = float(np.linalg.norm(blended))
                    m["feat"] = blended / norm if norm > 1e-6 else feat
                else:
                    m["feat"] = feat
        else:
            self._mem[did] = {"box": box, "vel": np.zeros(2), "frame": self._frame, "feat": feat, "status": status}

    def _stabilize(self, new_rows, used, frame_img=None):
        """new_rows: [(raw_tid, box)] của mã nội bộ chưa có mã hiển thị.
        Tìm xem có phải là ID cũ vừa bị che khuất hoặc vừa quay lại khung hình không."""
        cands = []
        for did, m in self._mem.items():
            gap = self._frame - m["frame"]
            if did in used or gap <= 0 or gap > self.max_gap:
                continue
            b = m["box"]
            diag = float(np.hypot(b[2] - b[0], b[3] - b[1])) or 1.0
            pred = self._center(b) + m["vel"] * gap
            radius = diag * self.dist_scale * (1.0 + self.dist_grow * gap)
            area_old = max(1.0, (b[2] - b[0]) * (b[3] - b[1]))

            for raw, box in new_rows:
                area_new = max(1.0, (box[2] - box[0]) * (box[3] - box[1]))
                r = area_new / area_old
                if r > self.size_ratio ** 2 or r < 1.0 / self.size_ratio ** 2:
                    continue
                d = float(np.linalg.norm(self._center(box) - pred))
                if d <= radius:
                    norm_dist = d / radius

                    # Tính similarity đặc trưng ngoại hình nếu có ảnh
                    sim = 1.0
                    if frame_img is not None and m.get("feat") is not None:
                        new_feat = _extract_appearance_embedding(frame_img, box)
                        if new_feat is not None:
                            cos_sim = float(np.dot(m["feat"], new_feat))
                            if cos_sim < self.min_sim:
                                continue  # Khác biệt màu sắc trang phục / ngoại hình -> bỏ qua không gán nhầm
                            sim = cos_sim

                    # Điểm kết hợp: khoảng cách không gian + độ tương đồng ngoại hình
                    # score càng nhỏ càng ưu tiên ghép
                    cost = (1.0 - self.app_weight) * norm_dist + self.app_weight * (1.0 - sim)
                    cands.append((cost, raw, did))

        out, taken_raw, taken_did = {}, set(), set()
        for _, raw, did in sorted(cands):
            if raw in taken_raw or did in taken_did:
                continue
            out[raw] = did
            taken_raw.add(raw)
            taken_did.add(did)
            self._log_event("RECOVERED_ID", did, f"Recovered raw ID {raw} after gap")
        return out

    def lost(self):
        """Quỹ đạo đang bị mất tạm (chưa quá track_buffer): [(track_id, hộp dự đoán)]."""
        return [(self.display_ids[int(s.track_id)], np.asarray(s.xyxy, dtype=float))
                for s in self.tracker.lost_stracks if int(s.track_id) in self.display_ids]

    def update(self, persons, frame=None):
        """Cập nhật với hộp người của khung hiện tại; trả về các Track được ghép ở khung này.
        Mỗi Track được bổ sung metadata: `det_conf`, `status` ("active" hoặc "recovered")."""
        self._frame += 1
        dets = _Dets([p.xyxy for p in persons], [p.conf for p in persons])
        rows = self.tracker.update(dets, frame)
        parsed = []
        for row in rows:
            x1, y1, x2, y2, tid, _score, _cls, idx = row[:8]
            parsed.append((int(tid), np.array([x1, y1, x2, y2], dtype=float), persons[int(idx)]))

        used = {self.display_ids[t] for t, _, _ in parsed if t in self.display_ids}
        fresh = [(t, b) for t, b, _ in parsed if t not in self.display_ids]
        recovered_ids = set()
        if fresh and self.stab_on:
            stabs = self._stabilize(fresh, used, frame_img=frame)
            for raw, did in stabs.items():
                self.display_ids[raw] = did
                recovered_ids.add(did)

        tracks = []
        for tid, box, det in parsed:
            did = self._display(tid)
            feat = _extract_appearance_embedding(frame, box) if frame is not None else None
            status = "recovered" if did in recovered_ids else "active"
            self._remember(did, box, feat=feat, status=status)

            tr = Track(did, box, det.conf, det.conf >= self.person_conf)
            tr.extra["track_status"] = status
            tr.extra["det_conf"] = float(det.conf)
            tracks.append(tr)

        # Ghi nhận các ID vừa bị mất
        for did in [d for d, m in self._mem.items() if self._frame - m["frame"] == 1]:
            self._log_event("LOST_ID", did, f"Track {did} disappeared from frame")

        # Dọn bộ nhớ quá hạn
        for did in [d for d, m in self._mem.items() if self._frame - m["frame"] > self.max_gap]:
            self._log_event("EXPIRED_ID", did, f"Track {did} expired after {self.max_gap} frames")
            del self._mem[did]

        return tracks
