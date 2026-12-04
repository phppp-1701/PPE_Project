"""Gán PPE theo vùng cơ thể và ba trạng thái (spec 5.2, 5.3)."""

from conftest import det, person

from ppe import HAVE, MISSING, UNKNOWN
from ppe.association import Associator
from ppe.compliance import Compliance

FRAME = (1000, 1000, 3)


def run(cfg, tracks, dets):
    a = Associator(cfg)(tracks, dets)
    return a, Compliance(cfg)(tracks, a, FRAME)


def test_one_person_full_ppe(test_cfg):
    p = person(1, 100, 100, 300, 700)          # rộng 200, cao 600
    dets = [det(1, 170, 100, 230, 160),        # mũ ở đầu
            det(2, 150, 300, 250, 450),        # áo ở thân
            det(3, 90, 450, 130, 500),         # găng trái
            det(3, 270, 450, 310, 500)]        # găng phải
    a, s = run(test_cfg, [p], dets)
    assert {k: v["state"] for k, v in s[1].items()} == {"helmet": HAVE, "vest": HAVE, "gloves": HAVE}


def test_missing_helmet_when_head_visible(test_cfg):
    p = person(1, 100, 100, 300, 700)
    _, s = run(test_cfg, [p], [det(2, 150, 300, 250, 450)])
    assert s[1]["helmet"]["state"] == MISSING
    assert s[1]["gloves"]["state"] == MISSING        # tay nhìn rõ, không có găng


def test_one_glove_is_not_both_hands(test_cfg):
    p = person(1, 100, 100, 300, 700)
    _, s = run(test_cfg, [p], [det(3, 90, 450, 130, 500), det(3, 100, 520, 140, 560)])   # hai găng cùng tay trái
    assert s[1]["gloves"]["sides"]["left"][0] == HAVE
    assert s[1]["gloves"]["sides"]["right"][0] == MISSING
    assert s[1]["gloves"]["state"] == MISSING


def test_head_outside_frame_is_unknown(test_cfg):
    p = person(1, 100, -200, 300, 400)          # đầu nằm ngoài ảnh
    _, s = run(test_cfg, [p], [])
    assert s[1]["helmet"]["state"] == UNKNOWN


def test_low_confidence_person_is_unknown(test_cfg):
    p = person(1, 100, 100, 300, 700, confident=False)
    _, s = run(test_cfg, [p], [])
    assert all(v["state"] == UNKNOWN for v in s[1].values())


def test_contested_helmet_not_assigned(test_cfg):
    a = person(1, 100, 100, 300, 700)
    b = person(2, 200, 100, 400, 700)           # hai người đứng sát, vùng đầu chồng nhau
    assoc, s = run(test_cfg, [a, b], [det(1, 230, 110, 270, 150)])
    assert not assoc.owned
    assert assoc.rejected[0][2] == "contested"
    # Bị tranh chấp -> không được kết luận Thiếu cho ai.
    assert s[1]["helmet"]["state"] != MISSING and s[2]["helmet"]["state"] != MISSING


def test_far_ppe_rejected(test_cfg):
    test_cfg["association"]["max_distance"]["helmet"] = 0.01
    a, _ = run(test_cfg, [person(1, 100, 100, 300, 700)], [det(1, 100, 100, 140, 140)])
    assert a.rejected[0][2] == "far"


def pose_cfg(cfg):
    cfg["pose"].update(enabled=True, wrist_conf=0.5, rho_x=0.2, rho_y=0.1)
    return cfg


def with_wrists(left, right):
    p = person(1, 100, 100, 300, 700)          # rộng 200, cao 600: bán trục elip 40 và 60 px
    p.extra["wrists"] = {"left": left, "right": right}
    return p


def test_pose_low_wrist_conf_is_unknown_not_missing(test_cfg):
    """Không thấy cổ tay đạt ngưỡng thì không được suy ra Thiếu găng."""
    _, s = run(pose_cfg(test_cfg), [with_wrists((120, 500, 0.2), (280, 500, 0.2))], [])
    assert s[1]["gloves"]["state"] == UNKNOWN


def test_pose_no_wrists_is_unknown(test_cfg):
    _, s = run(pose_cfg(test_cfg), [person(1, 100, 100, 300, 700)], [])
    assert s[1]["gloves"]["state"] == UNKNOWN


def test_pose_visible_hand_without_glove_is_missing(test_cfg):
    _, s = run(pose_cfg(test_cfg), [with_wrists((120, 500, 0.9), (280, 500, 0.2))], [])
    assert s[1]["gloves"]["state"] == MISSING


def test_pose_both_gloves_inside_ellipse(test_cfg):
    dets = [det(3, 110, 490, 130, 510), det(3, 270, 490, 290, 510)]
    _, s = run(pose_cfg(test_cfg), [with_wrists((120, 500, 0.9), (280, 500, 0.9))], dets)
    assert s[1]["gloves"]["state"] == HAVE


def test_pose_glove_outside_ellipse_not_assigned(test_cfg):
    a, s = run(pose_cfg(test_cfg), [with_wrists((120, 300, 0.9), (280, 300, 0.9))], [det(3, 110, 490, 130, 510)])
    assert a.rejected[0][2] == "outside" and s[1]["gloves"]["state"] == MISSING


def test_pose_clasped_hands_single_glove_box_marks_other_wrist_contested(test_cfg):
    """Khi hai cổ tay sát nhau (chắp tay), 1 khung găng tay nhỏ nằm trong cả 2 elip:
    tay gần hơn nhận găng, tay còn lại được đánh dấu contested -> UNKNOWN thay vì báo sai MISSING."""
    p = with_wrists((195, 500, 0.9), (215, 500, 0.9))
    cfg = pose_cfg(test_cfg)
    cfg["compliance"].pop("gloves_any_have", None)   # luật gộp hai tay gốc (không G1b)
    _, s = run(cfg, [p], [det(3, 190, 490, 210, 510)])
    assert s[1]["gloves"]["sides"]["left"][0] == HAVE
    assert s[1]["gloves"]["sides"]["right"][0] == UNKNOWN
    assert s[1]["gloves"]["state"] == UNKNOWN
    cfg["compliance"]["gloves_any_have"] = {"min_conf": 0.9}   # G1b (28/11/2026): một tay găng chắc chắn -> Có
    _, s = run(cfg, [p], [det(3, 190, 490, 210, 510)])
    assert s[1]["gloves"]["state"] == HAVE


def test_pose_clasped_hands_wide_glove_box_covers_both_wrists(test_cfg):
    """Khi hai cổ tay chắp sát nhau và YOLO gom thành 1 khung găng tay rộng trùm qua cả 2 cổ tay:
    cả 2 tay đều được tính là HAVE."""
    p = with_wrists((195, 500, 0.9), (215, 500, 0.9))
    _, s = run(pose_cfg(test_cfg), [p], [det(3, 180, 485, 230, 515)])
    assert s[1]["gloves"]["sides"]["left"][0] == HAVE
    assert s[1]["gloves"]["sides"]["right"][0] == HAVE
    assert s[1]["gloves"]["state"] == HAVE


def test_six_class_goggles_and_boots_truncated_feet(test_cfg):
    from ppe import load_config
    full = load_config()
    test_cfg["ppe"] = full["ppe"]
    test_cfg["required_ppe"] = full["required_ppe"]
    # Người 1 đứng trọn trong khung hình (y2=700 < 1000), đeo kính (cls 4) và đi ủng (cls 5)
    p1 = person(1, 100, 100, 300, 700)
    dets = [
        det(4, 170, 140, 230, 180),  # kính ở vùng đầu
        det(5, 120, 620, 180, 695),  # ủng trái
        det(5, 220, 620, 280, 695),  # ủng phải
    ]
    _, s1 = run(test_cfg, [p1], dets)
    assert s1[1]["goggles"]["state"] == HAVE
    assert s1[1]["boots"]["state"] == HAVE

    # Người 2 bị cắt ngang chân ở đáy khung hình (y2=1000), vùng feet (y1=1.02) tràn ra ngoài -> UNKNOWN
    p2 = person(2, 400, 400, 600, 1000)
    _, s2 = run(test_cfg, [p2], [])
    assert s2[2]["boots"]["state"] == UNKNOWN


def test_bending_person_adaptive_distance_accepts_displaced_ppe(test_cfg):
    # Người cúi gập người (rộng 200, cao 400 -> tỉ lệ aspect = 2.0 < 2.8)
    p = person(1, 100, 100, 300, 500)
    # Đặt max_distance chuẩn = 0.10
    test_cfg["association"]["max_distance"]["vest"] = 0.10
    # Tâm áo ở y = 340 -> khoảng cách chuẩn hóa tới tâm torso (290) là 0.125 > 0.10
    # Nếu không có hệ số nới rộng, áo sẽ bị từ chối do "far"
    # Nhờ nới rộng theo tư thế cúi (0.10 * (1 + 0.5*(2.8-2.0)) = 0.14 > 0.125), áo được gán cho người
    vest_det = det(2, 160, 310, 240, 370)
    a, s = run(test_cfg, [p], [vest_det])
    assert a.owned[1][("vest", None)]
    assert s[1]["vest"]["state"] == HAVE


def test_trench_buried_feet_marked_unknown_via_ankles(test_cfg):
    from ppe import load_config
    full = load_config()
    test_cfg["ppe"] = full["ppe"]
    test_cfg["required_ppe"] = full["required_ppe"]
    # Người đứng trong rãnh / hố (y2=700 < 1000, không chạm đáy khung hình)
    p = person(1, 100, 100, 300, 700)
    # Cổ chân ở rất gần đáy bounding box (cách đáy 15px < 0.065 * 600 = 39px)
    p.extra["ankles"] = {"max_y": 688.0, "conf": 0.85}
    _, s = run(test_cfg, [p], [])
    # Dù không chạm đáy ảnh nhưng cổ chân sát đáy hộp người -> chân bị vùi/khuất rãnh -> UNKNOWN
    assert s[1]["boots"]["state"] == UNKNOWN



def _six(test_cfg):
    from ppe import load_config
    full = load_config()
    test_cfg["ppe"] = full["ppe"]
    test_cfg["required_ppe"] = full["required_ppe"]
    test_cfg["compliance"]["keypoint_gate"] = full["compliance"]["keypoint_gate"]
    test_cfg["compliance"]["have_hold_s"] = full["compliance"]["have_hold_s"]
    return pose_cfg(test_cfg)


def _kps(p, eyes=0.9, head=0.9, ankle_y=680.0, ankle=0.9):
    k = [(200.0, 150.0, head)] + [(190.0, 140.0, eyes), (210.0, 140.0, eyes)] + [(180.0, 145.0, head), (220.0, 145.0, head)]
    k += [(200.0, 400.0, 0.9)] * 10 + [(170.0, ankle_y, ankle), (230.0, ankle_y, ankle)]
    p.extra["kps"] = k
    p.extra["wrists"] = {"left": (120.0, 450.0, 0.9), "right": (280.0, 450.0, 0.9)}
    return p


def test_gate_back_turned_goggles_unknown_not_missing(test_cfg):
    """Người quay lưng (không thấy hai mắt): không được báo Thiếu kính."""
    cfg = _six(test_cfg)
    _, s = run(cfg, [_kps(person(1, 100, 100, 300, 700), eyes=0.1)], [])
    assert s[1]["goggles"]["state"] == UNKNOWN
    _, s = run(cfg, [_kps(person(1, 100, 100, 300, 700), eyes=0.9)], [])
    assert s[1]["goggles"]["state"] == MISSING


def test_gate_goggles_profile_k1(test_cfg):
    """K1 (SSRC 30/11/2026): một mắt + mũi. Không bật khóa profile: Chưa xác định như r5; bật: khe kính quan sát được."""
    import copy
    cfg = _six(copy.deepcopy(test_cfg))
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["kps"][2] = (210.0, 140.0, 0.1)          # mắt phải không thấy, mũi và mắt trái thấy
    cfg["compliance"]["keypoint_gate"] = copy.deepcopy(cfg["compliance"]["keypoint_gate"])
    cfg["compliance"]["keypoint_gate"]["goggles"]["profile"] = False   # r5; configs/pipeline.yaml nay là r6 (bật)
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN
    cfg["compliance"]["keypoint_gate"]["goggles"]["profile"] = True
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == MISSING
    p.extra["kps"][0] = (200.0, 150.0, 0.1)          # không thấy mũi: vẫn Chưa xác định khi bật profile
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN


def test_gate_head_out_of_frame_helmet_unknown(test_cfg):
    """Đầu chạm mép trên khung: không được báo Thiếu mũ."""
    cfg = _six(test_cfg)
    _, s = run(cfg, [_kps(person(1, 100, 0, 300, 600))], [])
    assert s[1]["helmet"]["state"] == UNKNOWN


def test_gate_ankles_not_visible_boots_unknown(test_cfg):
    cfg = _six(test_cfg)
    _, s = run(cfg, [_kps(person(1, 100, 100, 300, 700), ankle=0.2)], [])
    assert s[1]["boots"]["state"] == UNKNOWN


def test_have_hold_short_dropout_not_missing(test_cfg):
    """Vừa thấy Có kính, mất phát hiện 1 khung sau đó không thành Thiếu; quá thời gian giữ thì thành Thiếu.
    Không có F2: trong thời gian giữ là Chưa xác định; có F2 (ppe_memory, cấu hình thật bật cho kính): vẫn Có."""
    import copy
    for mem, mid in ((False, UNKNOWN), (True, HAVE)):
        cfg = _six(copy.deepcopy(test_cfg))
        if not mem:
            cfg["compliance"].pop("ppe_memory", None)
        else:
            cfg["compliance"]["ppe_memory"] = {"hold_conf": 0.1, "hold_iou": 0.5}
        comp, assoc = Compliance(cfg), Associator(cfg)
        p = _kps(person(1, 100, 100, 300, 700))
        g = det(4, 170, 130, 230, 160)
        assert comp([p], assoc([p], [g]), FRAME, None, 0.0)[1]["goggles"]["state"] == HAVE
        assert comp([p], assoc([p], []), FRAME, None, 0.5)[1]["goggles"]["state"] == mid
        assert comp([p], assoc([p], []), FRAME, None, 5.0)[1]["goggles"]["state"] == MISSING


def _parts(test_cfg, fallback=True):
    """Bật luật bộ phân loại bộ phận với ngưỡng giả (chỉ để kiểm tra luật, không phải ngưỡng đã chọn)."""
    cfg = _six(test_cfg)
    thr = {"t_pos": 0.9, "t_neg": 0.9}
    cfg["part_cls"] = {"enabled": True, "fallback_old_rule": fallback,
                       "thresholds": {"gloves": thr, "boots": thr, "goggles": thr}}
    return cfg


def test_parts_missing_only_when_classifier_sure(test_cfg):
    """Không có hộp kính: bộ phân loại chắc không kính -> Thiếu; không chắc -> Chưa xác định (không suy từ thiếu hộp)."""
    cfg = _parts(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("goggles", None): 0.02}
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == MISSING
    p.extra["parts"] = {("goggles", None): 0.4}
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN


def test_parts_detector_have_wins(test_cfg):
    """Bản 2: detector thấy kính là Có dù bộ phân loại nói không; bộ phân loại chắc có, detector không -> Có."""
    cfg = _parts(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("goggles", None): 0.02}
    _, s = run(cfg, [p], [det(4, 170, 130, 230, 160)])
    assert s[1]["goggles"]["state"] == HAVE
    p.extra["parts"] = {("goggles", None): 0.97}
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == HAVE


def test_parts_boots_one_foot_bare_missing(test_cfg):
    cfg = _parts(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("boots", "15"): 0.97, ("boots", "16"): 0.03}
    _, s = run(cfg, [p], [])
    assert s[1]["boots"]["state"] == MISSING


def test_parts_no_crop_fallback(test_cfg):
    """Không có ảnh cắt: fallback_old_rule true -> luật cũ (Thiếu); false -> Chưa xác định."""
    p = _kps(person(1, 100, 100, 300, 700))
    _, s = run(_parts(test_cfg, fallback=True), [p], [])
    assert s[1]["goggles"]["state"] == MISSING
    _, s = run(_parts(test_cfg, fallback=False), [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN


def test_part_boxes_geometry():
    from ppe.parts import part_boxes
    k = [(0.0, 0.0, 0.0)] * 17
    k[1], k[2] = (90.0, 100.0, 0.9), (110.0, 100.0, 0.9)          # hai mắt cách 20
    k[7], k[9] = (300.0, 300.0, 0.9), (300.0, 400.0, 0.9)        # khuỷu, cổ tay trái COCO (x lớn hơn -> "right")
    k[8], k[10] = (100.0, 300.0, 0.9), (100.0, 400.0, 0.2)       # cổ tay phải COCO thấp tin cậy -> bỏ
    k[13], k[15] = (200.0, 600.0, 0.9), (200.0, 700.0, 0.9)      # gối, mắt cá
    g = {"hand": {"k": 0.5, "s": 1.0}, "foot": {"k": 0.2, "s": 0.5}, "eye": {"s": 2.0}}
    out = {(n, s): b for n, s, b in part_boxes(k, g, 0.5)}
    assert out[("gloves", "right")] == (300.0, 450.0, 100.0)
    assert out[("boots", "15")] == (200.0, 720.0, 50.0)
    assert out[("goggles", None)] == (100.0, 100.0, 40.0)
    assert ("gloves", "left") not in out


def test_parts_vote_window_smooths_single_frame(test_cfg):
    """Gộp phiếu: một khung lẻ p thấp sau nhiều khung p cao không đủ để báo Thiếu."""
    cfg = _parts(test_cfg)
    cfg["part_cls"]["vote_window_s"] = 1.0
    comp, assoc = Compliance(cfg), Associator(cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    for i, q in enumerate([0.6, 0.6, 0.6, 0.02]):
        p.extra["parts"] = {("goggles", None): q}
        st = comp([p], assoc([p], []), FRAME, None, i * 0.1)[1]["goggles"]["state"]
    assert st == UNKNOWN
    for i in range(20):
        p.extra["parts"] = {("goggles", None): 0.02}
        st = comp([p], assoc([p], []), FRAME, None, 0.4 + i * 0.1)[1]["goggles"]["state"]
    assert st == MISSING


def test_gate_back_turned_shoulders_reversed_goggles_unknown(test_cfg):
    """Pose đoán ra hai mắt nhưng vai bị ngược (quay lưng): không báo Thiếu kính."""
    cfg = _six(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["kps"][5], p.extra["kps"][6] = (150.0, 250.0, 0.9), (250.0, 250.0, 0.9)   # vai trái bên trái ảnh
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN
    p.extra["kps"][5], p.extra["kps"][6] = (250.0, 250.0, 0.9), (150.0, 250.0, 0.9)   # nhìn về camera
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == MISSING


def test_parts_veto_goggles(test_cfg):
    """Kính thường: detector thấy kính nhưng bộ phân loại chắc không phải kính BH -> Thiếu khi có phủ quyết."""
    cfg = _parts(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("goggles", None): 0.02}
    _, s = run(cfg, [p], [det(4, 170, 130, 230, 160)])
    assert s[1]["goggles"]["state"] == HAVE
    cfg["part_cls"]["veto"] = ["goggles"]
    _, s = run(cfg, [p], [det(4, 170, 130, 230, 160)])
    assert s[1]["goggles"]["state"] == MISSING


def test_parts_veto_goggles_skipped_for_sure_box(test_cfg):
    """F3 (2026-11-25): hộp kính có conf >= part_cls.veto_max_conf thì không bị phủ quyết; dưới mức thì vẫn phủ quyết."""
    cfg = _parts(test_cfg)
    cfg["part_cls"]["veto"] = ["goggles"]
    cfg["part_cls"]["veto_max_conf"] = {"goggles": 0.6}
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("goggles", None): 0.02}
    _, s = run(cfg, [p], [det(4, 170, 130, 230, 160, conf=0.7)])
    assert s[1]["goggles"]["state"] == HAVE
    _, s = run(cfg, [p], [det(4, 170, 130, 230, 160, conf=0.5)])
    assert s[1]["goggles"]["state"] == MISSING


def test_parts_min_person_px_uses_old_rule_for_small_people(test_cfg):
    """Người thấp hơn min_person_px: bỏ qua bộ phân loại, dùng luật cũ (không hộp kính -> Thiếu)."""
    cfg = _parts(test_cfg)
    p = _kps(person(1, 100, 100, 300, 700))   # cao 600 px
    p.extra["parts"] = {("goggles", None): 0.4}   # bộ phân loại không chắc -> Chưa xác định
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == UNKNOWN
    cfg["part_cls"]["min_person_px"] = {"goggles": 700}
    _, s = run(cfg, [p], [])
    assert s[1]["goggles"]["state"] == MISSING


def test_observe_from_crop_gloves(test_cfg):
    """Cổ tay dưới pose.wrist_conf nhưng bộ phân loại đã cắt được ảnh tay và chắc là tay trần: Thiếu khi bật observe_from_crop."""
    cfg = _parts(test_cfg)
    cfg["part_cls"]["kp_conf"] = 0.5
    cfg["pose"]["wrist_conf"] = 0.8
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["wrists"] = {"left": (120.0, 450.0, 0.6), "right": (280.0, 450.0, 0.6)}   # < wrist_conf
    p.extra["parts"] = {("gloves", "left"): 0.01, ("gloves", "right"): 0.01}
    _, s = run(cfg, [p], [])
    assert s[1]["gloves"]["state"] == UNKNOWN
    cfg["part_cls"]["observe_from_crop"] = ["gloves"]
    _, s = run(cfg, [p], [])
    assert s[1]["gloves"]["state"] == MISSING


def test_part_boxes_head_back_view():
    """Nhìn từ sau: chỉ thấy tai và hai vai vẫn cắt được vùng đầu."""
    from ppe.parts import part_boxes
    k = [(0.0, 0.0, 0.0)] * 17
    k[3], k[4] = (90.0, 100.0, 0.9), (130.0, 100.0, 0.9)        # hai tai
    k[5], k[6] = (60.0, 200.0, 0.9), (160.0, 200.0, 0.9)        # vai, rộng 100
    out = {n: b for n, s, b in part_boxes(k, {"hand": {"k": 0, "s": 1}, "foot": {"k": 0, "s": 1}, "eye": {"s": 2},
                                              "head": {"k": 0.3, "s": 1.0}}, 0.5)}
    assert out["helmet"] == (110.0, 70.0, 100.0)


def _helmet_v4(test_cfg):
    """Mục part_cls thật trong configs/pipeline.yaml (mũ bản 4: ngưỡng, phủ quyết như khi chạy), không phải ngưỡng giả."""
    import copy

    from ppe import load_config
    cfg = _six(test_cfg)
    cfg["part_cls"] = copy.deepcopy(load_config()["part_cls"])
    assert "helmet" in cfg["part_cls"]["thresholds"]
    return cfg


def _helmet_p(p_have):
    """Người nhìn rõ đầu (keypoint đầu 0,9; đầu không chạm mép trên) với xác suất có mũ của bộ phân loại.
    Khóa ("helmet", None) như PartClassifier ghi (part_boxes trả side None cho vùng đầu)."""
    p = _kps(person(1, 100, 100, 300, 700))
    p.extra["parts"] = {("helmet", None): p_have}
    return p


def test_helmet_v4_unsure_no_box_is_unknown(test_cfg):
    """(a) Không có hộp mũ, bộ phân loại không chắc (t_neg < p < t_pos) -> Chưa xác định, không báo Thiếu.
    Cùng đầu vào, luật cũ (mũ không dùng bộ phân loại) báo Thiếu: đây là trường hợp video3 f1129, f1131."""
    cfg = _helmet_v4(test_cfg)
    thr = cfg["part_cls"]["thresholds"]["helmet"]
    p_unsure = (1 - thr["t_neg"] + thr["t_pos"]) / 2       # giữa hai ngưỡng
    assert 1 - p_unsure < thr["t_neg"] and p_unsure < thr["t_pos"]
    _, s = run(cfg, [_helmet_p(p_unsure)], [])
    assert s[1]["helmet"]["state"] == UNKNOWN
    assert s[1]["helmet"]["sides"][None][1]["vote"] == "unsure"
    old = _helmet_v4(test_cfg)
    del old["part_cls"]["thresholds"]["helmet"]
    _, s = run(old, [_helmet_p(p_unsure)], [])
    assert s[1]["helmet"]["state"] == MISSING
    _, s = run(cfg, [_helmet_p(0.05)], [])                 # bộ phân loại chắc không mũ -> vẫn báo Thiếu được
    assert s[1]["helmet"]["state"] == MISSING


def test_helmet_v4_sure_no_box_is_have(test_cfg):
    """(b) Không có hộp mũ, bộ phân loại chắc có mũ (p >= t_pos) -> Có."""
    cfg = _helmet_v4(test_cfg)
    p = cfg["part_cls"]["thresholds"]["helmet"]["t_pos"]
    _, s = run(cfg, [_helmet_p(min(1.0, p + 0.01))], [])
    assert s[1]["helmet"]["state"] == HAVE
    assert s[1]["helmet"]["sides"][None][1]["has"] is False


def test_helmet_v4_detector_box_not_vetoed(test_cfg):
    """(c) Có hộp mũ của detector, bộ phân loại chắc không mũ -> vẫn Có: mũ không nằm trong part_cls.veto."""
    cfg = _helmet_v4(test_cfg)
    assert "helmet" not in (cfg["part_cls"].get("veto") or [])
    _, s = run(cfg, [_helmet_p(0.02)], [det(1, 170, 100, 230, 160)])
    assert s[1]["helmet"]["sides"][None][1]["vote"] == "neg"
    assert s[1]["helmet"]["sides"][None][1]["has"] is True     # hộp mũ đã gán cho người này
    assert s[1]["helmet"]["state"] == HAVE
    cfg["part_cls"]["veto"] = list(cfg["part_cls"]["veto"]) + ["helmet"]   # đối chứng: nếu mũ bị phủ quyết thì không còn Có
    _, s = run(cfg, [_helmet_p(0.02)], [det(1, 170, 100, 230, 160)])
    assert s[1]["helmet"]["state"] != HAVE
