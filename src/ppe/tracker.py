"""Bước 2: ByteTrack chỉ theo dõi hộp người (spec 5.1). Dùng BYTETracker của Ultralytics với cơ chế Fast Motion Recovery."""

from types import SimpleNamespace

import numpy as np
from ultralytics.trackers.basetrack import TrackState
from ultralytics.trackers.byte_tracker import BYTETracker

from . import Track


class _Dets:
    """Đầu vào tối thiểu BYTETracker cần: conf, cls, xywh, xyxy, hỗ trợ lọc bằng mảng bool."""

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


class _EnterpriseBYTETracker(BYTETracker):
    """Kế thừa BYTETracker giải quyết nhảy ID khi chuyển động nhanh / quán tính lớn.

    Khi người di chuyển nhanh (chạy, quay người, giật chuyển động), Kalman box có IoU ~ 0 với detection mới.
    BYTETracker mặc định đẩy track cũ vào lost_stracks và tạo track mới nhưng chưa kích hoạt (is_activated=False),
    dẫn đến khung hình chuyển động bị mất track, khung kế tiếp sinh ra ID hoàn toàn mới.
    Hook _post_first_association so khớp các detection chưa gép với track pool bằng khoảng cách tâm & tỉ lệ diện tích,
    đồng thời kích hoạt ngay track mới ở single-person scene để không bị drop 1 frame.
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
    """ByteTrack + lop on dinh ma (ID stabilizer) cho giam sat doanh nghiep."""

    def __init__(self, cfg):
        self.person_conf = cfg["detector"]["conf"]["person"]
        tcfg = dict(cfg["tracker"])
        st = tcfg.pop("stabilizer", None) or {}
        self.tracker = _EnterpriseBYTETracker(SimpleNamespace(**tcfg))
        self.stab_on = bool(st.get("enabled", True))
        self.max_gap = int(st.get("max_gap_frames", tcfg.get("track_buffer", 30)))
        self.dist_scale = float(st.get("dist_scale", 1.0))
        self.dist_grow = float(st.get("dist_grow", 0.02))      # mo rong ban kinh moi khung vang
        self.size_ratio = float(st.get("size_ratio", 2.0))
        self.vel_alpha = float(st.get("vel_alpha", 0.5))
        self.display_ids = {}      # ma noi bo ByteTrack -> ma hien thi
        self._next = 1
        self._mem = {}             # ma hien thi -> {"box", "vel", "frame"}
        self._frame = 0

    def _new_display(self, tid):
        did = self._next
        self._next += 1
        self.display_ids[int(tid)] = did
        return did

    def _display(self, tid):
        tid = int(tid)
        return self.display_ids[tid] if tid in self.display_ids else self._new_display(tid)

    @staticmethod
    def _center(b):
        return np.array([(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0])

    def _remember(self, did, box):
        box = np.asarray(box, dtype=float)
        m = self._mem.get(did)
        if m is not None:
            gap = max(1, self._frame - m["frame"])
            v = (self._center(box) - self._center(m["box"])) / gap
            m["vel"] = self.vel_alpha * v + (1 - self.vel_alpha) * m["vel"]
            m["box"], m["frame"] = box, self._frame
        else:
            self._mem[did] = {"box": box, "vel": np.zeros(2), "frame": self._frame}

    def _stabilize(self, new_rows, used):
        """new_rows: [(raw_tid, box)] cua ma noi bo chua co ma hien thi. Tra ve {raw_tid: ma hien thi cu}."""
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
                    cands.append((d / radius, raw, did))
        out, taken_raw, taken_did = {}, set(), set()
        for _, raw, did in sorted(cands):
            if raw in taken_raw or did in taken_did:
                continue
            out[raw] = did
            taken_raw.add(raw)
            taken_did.add(did)
        return out

    def lost(self):
        """Quy dao dang bi mat tam (chua qua track_buffer): [(track_id, hop du doan)]. Chi de hien thi."""
        return [(self.display_ids[int(s.track_id)], np.asarray(s.xyxy, dtype=float))
                for s in self.tracker.lost_stracks if int(s.track_id) in self.display_ids]

    def update(self, persons, frame=None):
        """Cap nhat voi hop nguoi cua khung hien tai; tra ve cac Track duoc ghep o khung nay.
        `confident` = hop nguoi dat nguong conf person (spec 5.1)."""
        self._frame += 1
        dets = _Dets([p.xyxy for p in persons], [p.conf for p in persons])
        rows = self.tracker.update(dets, frame)
        parsed = []
        for row in rows:
            x1, y1, x2, y2, tid, _score, _cls, idx = row[:8]
            parsed.append((int(tid), np.array([x1, y1, x2, y2], dtype=float), persons[int(idx)]))

        used = {self.display_ids[t] for t, _, _ in parsed if t in self.display_ids}
        fresh = [(t, b) for t, b, _ in parsed if t not in self.display_ids]
        if fresh and self.stab_on:
            for raw, did in self._stabilize(fresh, used).items():
                self.display_ids[raw] = did

        tracks = []
        for tid, box, det in parsed:
            did = self._display(tid)
            self._remember(did, box)
            tracks.append(Track(did, box, det.conf, det.conf >= self.person_conf))
        # don bo nho qua han
        for did in [d for d, m in self._mem.items() if self._frame - m["frame"] > self.max_gap]:
            del self._mem[did]
        return tracks
