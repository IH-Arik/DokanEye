"""YOLO-pose wrapper: frame in, people with named keypoints (as frame fractions) out."""

from __future__ import annotations

import logging

import numpy as np

from dokaneye.rules import Keypoint, Person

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
