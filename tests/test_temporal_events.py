"""Xác nhận theo thời gian và vòng đời sự kiện (spec 5.4, 5.5)."""

from ppe import HAVE, MISSING, UNKNOWN
from ppe.events import CLOSED, PENDING, EventManager
from ppe.temporal import TemporalConfirmer

REQ = ["helmet", "vest"]
FPS = 10


def feed(tc, em, seq, tid=1, t0=0.0):
    """seq: danh sách {ppe: state} theo từng khung 0,1 giây. None = người không có mặt ở khung."""
    t = t0
    for states in seq:
        if states is None:
            em.absent(t, set())
        else:
            checks = {p: tc.update(t, tid, p, states[p]) for p in REQ}
            em.update(t, tid, checks)
        t += 1 / FPS
    return t


def setup(params):
    log = []
    return TemporalConfirmer(params=params), EventManager("cam", "s1", REQ, on_change=lambda k, e: log.append(k)), log


def test_continuous_missing_helmet_gives_one_event(temporal_params):
    tc, em, log = setup(temporal_params)
    feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 100)          # 10 giây thiếu mũ liên tục
    assert log.count("created") == 1
    assert len(em.open) == 1 and list(em.open.values())[0]["missing_items"] == ["helmet"]


def test_single_missing_frame_does_not_alert(temporal_params):
    tc, em, log = setup(temporal_params)
    seq = [{"helmet": HAVE, "vest": HAVE}] * 20 + [{"helmet": MISSING, "vest": HAVE}] + [{"helmet": HAVE, "vest": HAVE}] * 20
    feed(tc, em, seq)
    assert "created" not in log


def test_unknown_is_not_recovery(temporal_params):
    tc, em, log = setup(temporal_params)
    t = feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 30)
    feed(tc, em, [{"helmet": UNKNOWN, "vest": UNKNOWN}] * 50, t0=t)
    ev = list(em.open.values())[0]
    assert ev["event_state"] == PENDING and ev["missing_items"] == ["helmet"]


def test_recovered_closes_event(temporal_params):
    tc, em, log = setup(temporal_params)
    t = feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 30)
    feed(tc, em, [{"helmet": HAVE, "vest": HAVE}] * 30, t0=t)
    assert not em.open and em.closed[0]["close_reason"] == "recovered"
    assert em.closed[0]["missing_items"] == ["helmet"]


def test_recovered_without_auto_close_yields_pending_admin(temporal_params):
    tc = TemporalConfirmer(params=temporal_params)
    em = EventManager("cam", "s1", REQ, auto_close_on_recover=False)
    t = feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 30)
    feed(tc, em, [{"helmet": HAVE, "vest": HAVE}] * 30, t0=t)
    assert not em.open and em.closed[0]["close_reason"] == "recovered_pending_admin"
    assert em.closed[0]["missing_items"] == ["helmet"]


def test_second_missing_ppe_updates_same_event(temporal_params):
    tc, em, log = setup(temporal_params)
    t = feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 30)
    feed(tc, em, [{"helmet": MISSING, "vest": MISSING}] * 30, t0=t)
    assert log.count("created") == 1
    assert list(em.open.values())[0]["missing_items"] == ["helmet", "vest"]


def test_absent_person_pending_then_session_end(temporal_params):
    tc, em, log = setup(temporal_params)
    t = feed(tc, em, [{"helmet": MISSING, "vest": HAVE}] * 30)
    t = feed(tc, em, [None] * 10, t0=t)
    assert list(em.open.values())[0]["event_state"] == PENDING
    em.end_session(t)
    assert em.closed[0]["event_state"] == CLOSED and em.closed[0]["close_reason"] == "session_ended_unverified"


def test_min_valid_frac_blocks_sparse_missing():
    """Vài khung Thiếu lẻ giữa nhiều khung Chưa xác định: không xác nhận khi bật min_valid_frac_on."""
    from ppe import MISSING, UNKNOWN
    from ppe.temporal import TemporalConfirmer
    base = dict(T_on=5.0, T_off=2.0, n_on=15, n_off=15, theta_on=0.7, theta_off=0.7)
    seq = [(i * 0.04, MISSING if i % 6 == 0 else UNKNOWN) for i in range(120)]   # 20 Thiếu / 120 khung
    for frac, expect in ((None, True), (0.3, False)):
        tc = TemporalConfirmer(params=dict(base, min_valid_frac_on=frac))
        got = any(tc.update(t, 1, "goggles", s).missing_confirmed for t, s in seq)
        assert got == expect


def test_evidence_image_zooms_violator_without_mutating_frame():
    """Ảnh minh chứng phải zoom vào người vi phạm, loại người khác và không làm biến dạng out/frame gốc."""
    from types import SimpleNamespace
    import numpy as np
    from ppe import load_config
    from ppe.events import _draw_annotated_evidence

    cfg = load_config("configs/pipeline.yaml")
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    # Đánh dấu màu riêng tại vùng người 1 (góc dưới trái) và người 2 (góc trên phải)
    frame[500:950, 200:450] = (0, 255, 0)
    frame[120:420, 1300:1460] = (200, 180, 160)

    t1 = SimpleNamespace(track_id=1, xyxy=np.array([200.0, 500.0, 450.0, 950.0]), confident=True, det_conf=0.95, extra={})
    t2 = SimpleNamespace(track_id=2, xyxy=np.array([1300.0, 120.0, 1460.0, 420.0]), confident=True, det_conf=0.89, extra={})
    out = {
        "tracks": [t1, t2],
        "lost": [],
        "ppe": [],
        "assoc": SimpleNamespace(owned={1: {}, 2: {}}, reason={}),
        "states": {
            1: {"helmet": {"state": HAVE, "sides": {None: (HAVE, {"has": True})}}},
            2: {"helmet": {"state": MISSING, "sides": {None: (MISSING, {"has": False})}}},
        },
        "display": {},
    }
    ev = {"track_id": 2, "missing_items": ["helmet"]}

    zoom = _draw_annotated_evidence(frame, [1300.0, 120.0, 1460.0, 420.0], ev, out=out, cfg=cfg)
    zh, zw = zoom.shape[:2]
    assert zw < 1920 and zh < 1080
    # Vùng xanh của người 1 không lọt vào ảnh minh chứng của người 2
    assert not np.any((zoom[:, :, 1] == 255) & (zoom[:, :, 0] == 0) & (zoom[:, :, 2] == 0))
    # Hệ tọa độ gốc dùng cho video trực tiếp không bị sửa đổi
    assert t2.xyxy.tolist() == [1300.0, 120.0, 1460.0, 420.0]
    assert frame[500, 200].tolist() == [0, 255, 0]
