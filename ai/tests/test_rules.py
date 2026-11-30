import pytest

from dokaneye_ai.rules import Box, Keypoint, Person, RuleConfig, TheftRule, confidence_level, pocket_areas

SHELF = Box(0.60, 0.05, 1.00, 0.70)
BASKET = Box(0.00, 0.55, 0.30, 1.00)

AT_SHELF = (0.70, 0.40)
IN_BASKET = (0.15, 0.80)
IN_POCKET = (0.49, 0.58)  # next to the right hip
NEUTRAL = (0.55, 0.45)  # in front of the body, nowhere special
FPS = 10


def person(right_wrist, conf=0.9, track_id=1, side_on=False):
    sx = (0.44, 0.46) if side_on else (0.40, 0.50)
    kp = {
        "l_shoulder": Keypoint(sx[0], 0.30, 0.9),
        "r_shoulder": Keypoint(sx[1], 0.30, 0.9),
        "l_hip": Keypoint(0.42, 0.55, 0.9),
        "r_hip": Keypoint(0.48, 0.55, 0.9),
        "l_wrist": Keypoint(0.40, 0.50, 0.9),  # left hand rests by the side
        "r_wrist": Keypoint(*right_wrist, conf),
    }
    return Person(track_id, kp)


def run(rule, path, start=0.0, **kw):
    """Feed one frame per position; return all decisions."""
    out = []
    for i, pos in enumerate(path):
        out += rule.update(start + i / FPS, [person(pos, **kw)])
    return out


@pytest.fixture
def rule():
    return TheftRule(RuleConfig(shelf=SHELF, basket=BASKET))


def test_shelf_to_pocket_is_theft(rule):
    decisions = run(rule, [AT_SHELF] * 3 + [NEUTRAL] * 2 + [IN_POCKET] * 5)
    assert [(d.kind, d.wrist) for d in decisions] == [("theft", "right")]
    assert decisions[0].confidence == 0.9


def test_shelf_to_basket_is_normal(rule):
    decisions = run(rule, [AT_SHELF] * 3 + [NEUTRAL] * 2 + [IN_BASKET])
    assert [d.kind for d in decisions] == ["normal"]


def test_hand_in_pocket_without_shelf_is_ignored(rule):
    # taking out a phone or wallet
    assert run(rule, [NEUTRAL] * 3 + [IN_POCKET] * 10) == []


def test_brief_touch_of_pocket_is_ignored(rule):
    assert run(rule, [AT_SHELF] * 3 + [IN_POCKET] * 3 + [NEUTRAL] * 5) == []


def test_pocket_after_carry_timeout_is_ignored(rule):
    wait = [NEUTRAL] * (5 * FPS)  # 5 s > 4 s carry window
    assert run(rule, [AT_SHELF] * 2 + wait + [IN_POCKET] * 6) == []


def test_cooldown_blocks_repeat_alerts(rule):
    theft = [AT_SHELF] * 3 + [IN_POCKET] * 5
    assert len(run(rule, theft * 2)) == 1
    assert len(run(rule, theft, start=20.0)) == 1  # after the cooldown it alerts again


def test_low_confidence_wrist_is_ignored(rule):
    assert run(rule, [AT_SHELF] * 3 + [IN_POCKET] * 6, conf=0.2) == []


def test_basket_overlapping_pocket_counts_as_normal():
    basket_over_hip = Box(0.40, 0.50, 0.60, 0.70)
    r = TheftRule(RuleConfig(shelf=SHELF, basket=basket_over_hip))
    decisions = run(r, [AT_SHELF] * 3 + [IN_POCKET] * 6)
    assert [d.kind for d in decisions] == ["normal"]


def test_side_on_person_still_gets_pocket_area(rule):
    areas = pocket_areas(person(NEUTRAL, side_on=True).keypoints, 0.4)
    assert any(a.contains(*IN_POCKET) for a in areas)
    assert [d.kind for d in run(rule, [AT_SHELF] * 3 + [IN_POCKET] * 5, side_on=True)] == ["theft"]


def test_pocket_area_reaches_above_hip_but_not_hanging_arm():
    areas = pocket_areas(person(NEUTRAL).keypoints, 0.4)
    assert any(a.contains(0.49, 0.50) for a in areas)  # wrist just above the hip while hand enters pocket
    assert not any(a.contains(0.49, 0.66) for a in areas)  # arm hanging down by the side


def test_box_parse_rejects_bad_input():
    assert Box.parse("0.1,0.2,0.3,0.4") == Box(0.1, 0.2, 0.3, 0.4)
    with pytest.raises(ValueError):
        Box.parse("0.5,0.2,0.3,0.4")


def test_confidence_level():
    assert [confidence_level(s) for s in (0.3, 0.6, 0.9)] == ["low", "medium", "high"]


def walking(dx, conf=0.9):
    """Person shifted right by dx, right wrist kept at the right pocket."""
    kp = {
        "l_shoulder": Keypoint(0.40 + dx, 0.30, 0.9),
        "r_shoulder": Keypoint(0.50 + dx, 0.30, 0.9),
        "l_hip": Keypoint(0.42 + dx, 0.55, 0.9),
        "r_hip": Keypoint(0.48 + dx, 0.55, 0.9),
        "l_wrist": Keypoint(0.40 + dx, 0.50, 0.9),
        "r_wrist": Keypoint(0.49 + dx, 0.58, conf),
    }
    return Person(1, kp)


def test_walking_away_with_hand_by_hip_is_ignored(rule):
    out = []
    for i in range(3):
        out += rule.update(i / FPS, [person(AT_SHELF)])
    for i in range(8):  # body moves 0.02 per frame ≈ 0.16 of a 0.125 body size: clearly walking
        out += rule.update((3 + i) / FPS, [walking(-0.02 * (i + 1))])
    assert out == []


def test_standing_still_at_pocket_is_still_theft(rule):
    out = []
    for i in range(3):
        out += rule.update(i / FPS, [person(AT_SHELF)])
    for i in range(5):  # tiny sway, well under the limit
        out += rule.update((3 + i) / FPS, [walking(0.002 * (i % 2))])
    assert [d.kind for d in out] == ["theft"]


def test_detected_basket_counts_as_normal_without_a_fixed_zone():
    r = TheftRule(RuleConfig(shelf=SHELF))  # no fixed basket zone
    carried = Box(0.47, 0.60, 0.55, 0.72)  # basket hanging at the hip, overlapping the pocket area
    out = []
    for i, pos in enumerate([AT_SHELF] * 3 + [(0.51, 0.60)] * 6):  # wrist at the basket rim
        out += r.update(i / FPS, [person(pos)], baskets=[carried])
    assert [d.kind for d in out] == ["normal"]


def test_without_basket_the_same_motion_is_theft():
    r = TheftRule(RuleConfig(shelf=SHELF))
    out = []
    for i, pos in enumerate([AT_SHELF] * 3 + [(0.51, 0.58)] * 6):
        out += r.update(i / FPS, [person(pos)])
    assert [d.kind for d in out] == ["theft"]


def test_crate_below_the_hip_does_not_hide_a_pocket_theft():
    # Found on the demo frame: a floor crate was taken for a "blue shopping basket" (0.75) below the hip
    r = TheftRule(RuleConfig(shelf=SHELF))
    crate = Box(0.43, 0.62, 0.52, 0.79)
    out = []
    for i, pos in enumerate([AT_SHELF] * 3 + [IN_POCKET] * 6):
        out += r.update(i / FPS, [person(pos)], baskets=[crate])
    assert [d.kind for d in out] == ["theft"]


BIG_SHELF = Box(
    0.30, 0.00, 1.00, 1.00
)  # detected shelf box that also covers the shopper (seen on the demo frame)


def test_detected_shelf_works_without_a_fixed_area():
    r = TheftRule(RuleConfig())
    out = []
    for i, pos in enumerate([AT_SHELF] * 3 + [IN_POCKET] * 5):
        out += r.update(i / FPS, [person(pos)], shelves=[BIG_SHELF])
    assert [d.kind for d in out] == ["theft"]


def test_detected_shelf_over_the_body_does_not_count_as_reaching():
    # the wrist never leaves the body, it only moves to the pocket: no shelf reach, no theft
    r = TheftRule(RuleConfig())
    out = []
    for i, pos in enumerate([NEUTRAL] * 3 + [IN_POCKET] * 8):
        out += r.update(i / FPS, [person(pos)], shelves=[BIG_SHELF])
    assert out == []


def test_no_shelf_at_all_uses_reach_as_the_shelf():
    # e.g. items on a table or counter: nothing shelf-like is detected
    r = TheftRule(RuleConfig())
    assert [d.kind for d in run(r, [AT_SHELF] * 3 + [IN_POCKET] * 5)] == ["theft"]


def test_reach_fallback_can_be_switched_off():
    r = TheftRule(RuleConfig(reach_fallback=False))
    assert run(r, [AT_SHELF] * 3 + [IN_POCKET] * 6) == []
