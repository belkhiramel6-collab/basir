"""Server-side TTS producing playable audio (WAV via espeak-ng) for Arabic and English."""
import functools
import io
import math
import shutil
import struct
import subprocess
import wave

VOICES = {"ar": "ar", "en": "en-us"}


def _espeak(lang, text):
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "-v", VOICES[lang], "-s", "145", "--stdout"],
                           input=text.encode("utf-8"), capture_output=True, timeout=25)
        if r.returncode == 0 and len(r.stdout) > 44:
            return r.stdout
    except Exception:
        pass
    return None


def _gtts(lang, text):
    try:
        from gtts import gTTS
        buf = io.BytesIO()
        gTTS(text=text, lang=lang).write_to_fp(buf)
        return buf.getvalue() or None
    except Exception:
        return None


def _beep():
    rate = 16000
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(2 * math.pi * 660 * i / rate)))
                               for i in range(rate // 4)))
    return buf.getvalue()


@functools.lru_cache(maxsize=256)
def synth(lang, text):
    """Returns (bytes, mimetype). Order: espeak-ng WAV -> gTTS MP3 -> short beep WAV."""
    data = _espeak(lang, text)
    if data:
        return data, "audio/wav"
    data = _gtts(lang, text)
    if data:
        return data, "audio/mpeg"
    return _beep(), "audio/wav"
