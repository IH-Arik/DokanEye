"""YOLO-pose wrapper: frame in, people with named keypoints (as frame fractions) out."""

from __future__ import annotations

import logging

import cv2
import numpy as np

from dokaneye_ai.hand_check import DetectedObject
from dokaneye_ai.rules import Box, Keypoint, Person, iou

log = logging.getLogger(__name__)

# COCO-17 keypoint indices used by the rule
KEYPOINTS = {"l_shoulder": 5, "r_shoulder": 6, "l_wrist": 9, "r_wrist": 10, "l_hip": 11, "r_hip": 12}


def pick_device(device: str) -> str:
    if device != "auto":
        return device
    try:
        import torch

        return "cuda:0" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


class PoseEstimator:
    def __init__(self, model_path: str, device: str = "auto", min_person_conf: float = 0.5) -> None:
        from ultralytics import YOLO  # heavy import, only when the detector starts

        self.device = pick_device(device)
        self.model = YOLO(model_path)
        self.min_person_conf = min_person_conf
        self.model.predict(
            np.zeros((480, 640, 3), dtype=np.uint8), device=self.device, verbose=False
        )  # warm-up
        log.info("pose model %s ready on %s", model_path, self.device)

    def people(self, frame: np.ndarray) -> list[Person]:
        """Track people across frames so each keeps its id; returns [] when nobody is seen."""
        h, w = frame.shape[:2]
        result = self.model.track(frame, persist=True, device=self.device, verbose=False)[0]
        if result.keypoints is None or result.boxes is None or len(result.boxes) == 0:
            return []
        xy = result.keypoints.xy.cpu().numpy()
        conf = result.keypoints.conf
        conf = conf.cpu().numpy() if conf is not None else np.ones(xy.shape[:2])
        ids = result.boxes.id
        ids = ids.int().cpu().tolist() if ids is not None else list(range(len(xy)))
        box_conf = result.boxes.conf.cpu().tolist()
        people = []
        for i, track_id in enumerate(ids):
            if box_conf[i] < self.min_person_conf:
                continue
            kps = {
                name: Keypoint(float(xy[i, k, 0]) / w, float(xy[i, k, 1]) / h, float(conf[i, k]))
                for name, k in KEYPOINTS.items()
            }
            people.append(Person(int(track_id), kps))
        return people


class ObjectDetector:
    """YOLO (COCO) objects for layer 3: what is near the wrist — a product, a phone, nothing.

    A product in a hand is only ~15 px in a wide CCTV frame, too small for the detector, so each wrist
    is cropped and zoomed first (tested: whole frame found nothing, the wrist crop found "bottle 0.73").
    """

    CROP = 0.06  # half-size of the square crop around a wrist, as a fraction of frame width
    ZOOM_TO = 640

    def __init__(self, model_path: str, device: str = "auto", min_conf: float = 0.25) -> None:
        from ultralytics import YOLO

        self.device = pick_device(device)
        self.model = YOLO(model_path)
        self.min_conf = min_conf
        self.model.predict(np.zeros((640, 640, 3), dtype=np.uint8), device=self.device, verbose=False)
        log.info("object model %s ready on %s", model_path, self.device)

    def objects(
        self, frame: np.ndarray, people: list[Person], min_kp_conf: float = 0.4
    ) -> list[DetectedObject]:
        """Objects found in zoomed crops around every visible wrist, in frame fractions."""
        h, w = frame.shape[:2]
        half = int(self.CROP * w)
        crops, regions = [], []
        for p in people:
            for name in ("l_wrist", "r_wrist"):
                kp = p.keypoints.get(name)
                if kp is None or kp.conf < min_kp_conf:
                    continue
                cx, cy = int(kp.x * w), int(kp.y * h)
                x0, y0, x1, y1 = max(0, cx - half), max(0, cy - half), min(w, cx + half), min(h, cy + half)
                if x1 - x0 < 8 or y1 - y0 < 8:
                    continue
                crops.append(cv2.resize(frame[y0:y1, x0:x1], (self.ZOOM_TO, self.ZOOM_TO)))
                regions.append((x0, y0, x1 - x0, y1 - y0))
        if not crops:
            return []
        out = []
        for result, (x0, y0, cw, ch) in zip(
            self.model.predict(crops, device=self.device, conf=self.min_conf, verbose=False),
            regions,
            strict=True,
        ):
            sx, sy = cw / self.ZOOM_TO, ch / self.ZOOM_TO
            for (bx1, by1, bx2, by2), cls, conf in zip(
                result.boxes.xyxy.cpu().tolist(),
                result.boxes.cls.cpu().tolist(),
                result.boxes.conf.cpu().tolist(),
                strict=True,
            ):
                box = Box((x0 + bx1 * sx) / w, (y0 + by1 * sy) / h, (x0 + bx2 * sx) / w, (y0 + by2 * sy) / h)
                out.append(DetectedObject(result.names[int(cls)], box, float(conf)))
        return out


class SceneDetector:
    """Open-vocabulary YOLO-World, one pass per check: shopping baskets and shelves, no training needed.

    Tested: "red shopping basket" 0.84 (IoU 0.88) on the demo frame; shelves/fridges found on the demo frame
    and both public CCTV videos (0.28-0.59), including the left-side shelf a fixed area had missed.
    """

    # Look-alikes listed as their own classes so YOLO-World can say "this is a bag, not a basket".
    # Tested: a green plastic shopping bag came out as "handbag" 0.63 over "blue shopping basket" 0.56.
    DISTRACTORS = ("plastic bag", "handbag", "plastic crate")

    def __init__(
        self,
        model_path: str,
        basket_prompts: tuple[str, ...],
        shelf_prompts: tuple[str, ...],
        device: str = "auto",
        basket_conf: float = 0.3,
        shelf_conf: float = 0.2,
    ) -> None:
        from ultralytics import YOLOWorld

        self.device = pick_device(device)
        self.model = YOLOWorld(model_path)
        n_basket, n_shelf = len(basket_prompts), len(shelf_prompts)
        self.basket_ids = set(range(n_basket))
        self.shelf_ids = set(range(n_basket, n_basket + n_shelf))
        distractors = self.DISTRACTORS if basket_prompts else ()
        self.model.set_classes([*basket_prompts, *shelf_prompts, *distractors])
        self.basket_conf, self.shelf_conf = basket_conf, shelf_conf
        self.model.predict(np.zeros((640, 640, 3), dtype=np.uint8), device=self.device, verbose=False)
        log.info("scene model %s ready on %s", model_path, self.device)

    def detect(self, frame: np.ndarray) -> tuple[list[Box], list[Box]]:
        """(baskets, shelves) in frame fractions; a basket that a bag/crate box explains better is dropped."""
        h, w = frame.shape[:2]
        conf = min(self.basket_conf, self.shelf_conf)
        result = self.model.predict(frame, device=self.device, conf=conf, verbose=False)[0]
        baskets, shelves, lookalikes = [], [], []
        for (x1, y1, x2, y2), cls, c in zip(
            result.boxes.xyxy.cpu().tolist(),
            result.boxes.cls.cpu().tolist(),
            result.boxes.conf.cpu().tolist(),
            strict=True,
        ):
            box = Box(max(0.0, x1 / w), max(0.0, y1 / h), min(1.0, x2 / w), min(1.0, y2 / h))
            if int(cls) in self.basket_ids:
                if c >= self.basket_conf:
                    baskets.append((box, c))
            elif int(cls) in self.shelf_ids:
                if c >= self.shelf_conf:
                    shelves.append(box)
            else:
                lookalikes.append((box, c))
        kept = [b for b, c in baskets if not any(iou(b, o) >= 0.5 and oc >= c for o, oc in lookalikes)]
        return kept, shelves
