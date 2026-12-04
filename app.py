"""BASIR - bilingual intelligent visual assistant (Flask backend + static mobile frontend)."""
import base64
import io
import os
import threading

import cv2
import numpy as np
from flask import Flask, jsonify, request, send_file, send_from_directory
from werkzeug.middleware.proxy_fix import ProxyFix

import core
import tts

app = Flask(__name__, static_folder="static", static_url_path="/static")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024


def _decode(data_url):
    try:
        raw = base64.b64decode(data_url.split(",", 1)[-1])
        img = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        return img
    except Exception:
        return None


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "doors_model": core.doors_state()})


@app.route("/api/analyze", methods=["POST"])
def analyze():
    body = request.get_json(silent=True) or {}
    lang = core.norm_lang(body.get("lang"))
    m = core.MSG[lang]
    if not isinstance(body.get("frames"), list):
        return jsonify({"lang": lang, "dir": m["dir"], "error": m["err_bad_request"]}), 400
    frames = []
    for f in body["frames"][:2]:
        cam = "front" if f.get("camera") == "front" else "rear"
        img = _decode(f.get("image", ""))
        if img is not None:
            frames.append({"camera": cam, "image": img})
    if not frames:
        msg = m["err_no_frames"] if not body["frames"] else m["err_bad_image"]
        return jsonify({"lang": lang, "dir": m["dir"], "error": msg}), 400
    return jsonify(core.analyze(frames, lang))


@app.route("/api/tts/audio")
def tts_audio():
    lang = core.norm_lang(request.args.get("lang"))
    text = (request.args.get("text") or "").strip()[:600]
    if not text:
        return jsonify({"lang": lang, "error": core.MSG[lang]["err_bad_request"]}), 400
    data, mime = tts.synth(lang, text)
    resp = send_file(io.BytesIO(data), mimetype=mime, conditional=True, max_age=3600)
    resp.headers["Accept-Ranges"] = "bytes"  # required by iOS Safari for media playback
    return resp


# Load the detection model in the background so the first request is not slow.
threading.Thread(target=core.warmup, daemon=True).start()


def _use_ssl():
    """BASIR_USE_SSL=1/0 forces it. Default 'auto': HTTPS self-signed only when run locally
    (no PORT variable); cloud platforms set PORT and terminate HTTPS themselves."""
    v = os.environ.get("BASIR_USE_SSL", "auto").strip().lower()
    if v == "auto":
        return "PORT" not in os.environ
    return v not in ("0", "false", "no", "off")


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    ctx = None
    if _use_ssl():
        try:
            import cryptography  # noqa: F401  (needed for the self-signed certificate)
            ctx = "adhoc"
        except ImportError:
            print("cryptography not installed: serving plain HTTP (phone camera needs HTTPS).")
    app.run(host=host, port=port, ssl_context=ctx, threaded=True)
