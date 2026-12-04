---
title: BASIR
emoji: 👁️
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
---

# BASIR — بصير

Bilingual (Arabic RTL / English LTR) visual assistant: dual-camera capture (rear then front),
object detection, 0/1 knapsack prioritisation within a reading-time budget, and guaranteed spoken output.

## Run locally (Windows/Linux/macOS)
    python -m venv venv && venv\Scripts\activate     (Linux/macOS: source venv/bin/activate)
    pip install -r requirements.txt
    python app.py        # HTTPS with a self-signed cert -> open https://<your-ip>:5000 and accept the warning

## Run on ANY server
The app only needs three environment variables (all optional):

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | 5000 | Port to listen on (cloud platforms set it for you) |
| `HOST` | 0.0.0.0 | Interface to bind |
| `BASIR_USE_SSL` | auto | `auto`: self-signed HTTPS only when `PORT` is not set; `0` behind an HTTPS proxy; `1` force |
| `BASIR_ENGINE` | yolo | `yolo` = full detection (~1.5 GB RAM) · `basic` = people only (~300 MB RAM) |
| `BASIR_DOORS` | 1 | `0` disables the door/window/stairs model |
| `BASIR_MODEL` / `BASIR_IMGSZ` / `BASIR_THREADS` | yolov8n.pt / 480 / 2 | Detection tuning |

Phones need **HTTPS** for the camera/mic; every cloud platform below provides it automatically.

- **Docker (Render, Railway, Fly.io, Cloud Run, Koyeb, VPS):** `docker build -t basir .` then `docker run -p 8080:8080 basir`.
  Lite image: `docker build --build-arg INSTALL_YOLO=0 -t basir .`
- **Render:** push to GitHub → New → Blueprint (uses `render.yaml`).
- **Heroku-style (Procfile + Aptfile):** `web: gunicorn app:app ...` is already provided.
- **Plain VPS:** `gunicorn app:app --bind 0.0.0.0:8000 --workers 1 --threads 4 --timeout 180` behind Nginx/Caddy with HTTPS.

## API
- `POST /api/analyze` `{lang:"ar"|"en", frames:[{camera:"rear"|"front", image:"data:image/jpeg;base64,..."}]}`
- `GET /api/tts/audio?lang=ar|en&text=...` → playable audio
- `GET /api/health`
