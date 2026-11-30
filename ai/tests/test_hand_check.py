from dokaneye_ai.hand_check import DetectedObject, HandCheck
from dokaneye_ai.rules import Box, Decision, Keypoint, Person

WRIST = (0.49, 0.58)
THEFT = Decision("theft", 1, "right", 10.0, 0.9)


def person():
    return Person(1, {"r_wrist": Keypoint(*WRIST, 0.9), "l_wrist": Keypoint(0.1, 0.1, 0.9)})


def obj(label, x=WRIST[0], y=WRIST[1]):
    return DetectedObject(label, Box(x - 0.02, y - 0.03, x + 0.02, y + 0.03), 0.8)


def run(objects_per_frame):
    hc = HandCheck()
    for i, objects in enumerate(objects_per_frame):
        hc.observe(5.0 + i * 0.1, [person()], objects)
    return hc


def test_object_in_hand_keeps_theft():
    assert run([[obj("bottle")]] * 5).adjust(THEFT) == THEFT


def test_phone_in_hand_vetoes_theft():
    assert run([[], [obj("cell phone")], []]).adjust(THEFT) is None


def test_empty_hand_lowers_confidence():
    assert run([[]] * 5).adjust(THEFT).confidence == 0.63


def test_object_far_from_wrist_does_not_count():
    assert run([[obj("bottle", 0.9, 0.9)]] * 5).adjust(THEFT).confidence == 0.63


def test_person_box_is_ignored():
    assert run([[obj("person")]] * 5).adjust(THEFT).confidence == 0.63


def test_normal_passes_through():
    normal = Decision("normal", 1, "right", 10.0, 0.9)
    assert HandCheck().adjust(normal) == normal


def test_old_observations_expire():
    hc = HandCheck(window_seconds=2)
    hc.observe(0.0, [person()], [obj("cell phone")])
    hc.observe(5.0, [person()], [obj("bottle")])
    assert hc.adjust(THEFT) == THEFT  # the phone was 5 s ago, outside the window


def test_iou_for_bag_vs_basket_suppression():
    from dokaneye_ai.rules import iou

    a = Box(0.0, 0.0, 0.2, 0.2)
    assert iou(a, a) == 1.0
    assert iou(a, Box(0.5, 0.5, 0.6, 0.6)) == 0.0
    assert round(iou(a, Box(0.1, 0.0, 0.3, 0.2)), 2) == 0.33
