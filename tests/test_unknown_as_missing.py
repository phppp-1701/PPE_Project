"""Cờ compliance.unknown_as_missing (ablation hậu kiểm SSRC, 30/11/2026): bật thì Chưa xác định thành Thiếu; tắt giữ nguyên."""

from types import SimpleNamespace

from ppe import HAVE, MISSING, UNKNOWN
from ppe.pipeline import Pipeline


class _Det:
    feet, zoom_model, weak = None, None, []

    def __call__(self, frame):
        return [], []


class _Comp:
    weak = []

    def __call__(self, *a):
        return {1: {"helmet": {"state": UNKNOWN}, "vest": {"state": HAVE}}}


def _pipe(flag):
    p = Pipeline.__new__(Pipeline)          # không nạp mô hình
    p.stage, p.pose, p.parts, p.display = 3, None, None, None
    p.required = ["helmet", "vest"]
    p.unknown_as_missing = flag
    tr = SimpleNamespace(track_id=1)
    p.detector = _Det()
    p.tracker = SimpleNamespace(update=lambda persons, frame: [tr], lost=lambda: [])
    p.associator = lambda tracks, ppe, shape: None
    p.compliance = _Comp()
    return p


def test_flag_off_keeps_unknown():
    st = _pipe(False).process(SimpleNamespace(shape=(10, 10, 3)), 0.0)["states"][1]
    assert st["helmet"]["state"] == UNKNOWN and st["vest"]["state"] == HAVE


def test_flag_on_turns_unknown_into_missing():
    st = _pipe(True).process(SimpleNamespace(shape=(10, 10, 3)), 0.0)["states"][1]
    assert st["helmet"]["state"] == MISSING and st["vest"]["state"] == HAVE
