# DokanEye AI service on CPU (Hugging Face Docker Space, or any Docker host).
# Needs ~1.8 GB RAM for the full pipeline. No camera in the cloud: the owner plays a video file from
# the web app (Live page > "Play a video file"), which reaches POST /source through the backend.
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces run the container as uid 1000
RUN useradd --create-home --uid 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1 \
    DEVICE=cpu AI_HOST=0.0.0.0 AI_PORT=7860 CAMERA_SOURCE=0 SCENE_EVERY_N=10
RUN mkdir -p /home/user/app
WORKDIR /home/user/app

# CPU build of torch first, otherwise pip pulls the multi-GB CUDA build
RUN pip install --no-cache-dir --user torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cpu
COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user dokaneye_ai ./dokaneye_ai
# download the three models and CLIP once at build time, so the service starts fast
RUN python -c "from dokaneye_ai.pose import PoseEstimator, ObjectDetector, SceneDetector; \
from dokaneye_ai.config import DEFAULT_PROMPTS as B, DEFAULT_SHELF_PROMPTS as S; \
PoseEstimator('yolo11n-pose.pt', 'cpu'); ObjectDetector('yolo11n.pt', 'cpu'); \
SceneDetector('yolov8s-worldv2.pt', tuple(B.split(',')), tuple(S.split(',')), 'cpu')"

EXPOSE 7860
CMD ["python", "-m", "dokaneye_ai"]
