FROM python:3.11-slim
# INSTALL_YOLO=1 -> full detection (~1.5 GB RAM). INSTALL_YOLO=0 -> lite build (people only, ~300 MB RAM)
ARG INSTALL_YOLO=1
# Port 7860 is the Hugging Face Spaces default; Render/Railway/Fly/Cloud Run override $PORT.
ENV PYTHONUNBUFFERED=1 BASIR_USE_SSL=0 HOST=0.0.0.0 PORT=7860 HOME=/home/user YOLO_CONFIG_DIR=/tmp/Ultralytics
RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng libglib2.0-0 git \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user && mkdir /app && chown user /app
WORKDIR /app
COPY requirements.txt requirements-lite.txt ./
RUN if [ "$INSTALL_YOLO" = "1" ]; then \
      pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
      && pip install --no-cache-dir -r requirements.txt \
      && (pip install --no-cache-dir git+https://github.com/ultralytics/CLIP.git || true); \
    else \
      pip install --no-cache-dir -r requirements-lite.txt && touch /etc/basir_lite; \
    fi
USER user
COPY --chown=user . .
# Pre-download weights (COCO + door model). Failures are tolerated at build time.
RUN if [ "$INSTALL_YOLO" = "1" ]; then python -c "from ultralytics import YOLO, YOLOWorld; YOLO('yolov8n.pt'); YOLOWorld('yolov8s-worldv2.pt').set_classes(['open door','closed door','window','staircase'])" || true; fi
EXPOSE 7860
CMD ["sh", "-c", "[ -f /etc/basir_lite ] && export BASIR_ENGINE=basic; exec gunicorn app:app --bind ${HOST}:${PORT} --workers 1 --threads 4 --timeout 180"]
