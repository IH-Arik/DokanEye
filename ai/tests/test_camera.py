import time

import pytest

cv2 = pytest.importorskip("cv2")
np = pytest.importorskip("numpy")

from dokaneye_ai.camera import Camera  # noqa: E402


def test_file_plays_at_real_speed_and_drops_frames_when_slow(tmp_path):
    path = str(tmp_path / "clip.avi")
    out = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"MJPG"), 20, (32, 32))
    for _ in range(100):  # 5 s at 20 FPS
        out.write(np.zeros((32, 32, 3), np.uint8))
    out.release()
    cam = Camera(path)
    start, reads = time.time(), 0
    while time.time() - start < 1.0:
        reads += cam.read() is not None
        time.sleep(0.1)  # slow consumer, about 10 FPS
    cam.release()
    assert reads <= 12  # did not read faster than it processed
    assert 15 <= cam._frames <= 25  # but the video clock kept up: about 1 s of video passed
