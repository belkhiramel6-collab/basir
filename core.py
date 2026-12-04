"""BASIR core: localisation, detection, scoring and 0/1 knapsack selection."""
import math
import os
import threading

import cv2
import numpy as np

LANGS = ("ar", "en")

# ---------- Localised object names (COCO) ----------
NAMES = {
    "person": ("person", "شخص"), "bicycle": ("bicycle", "دراجة هوائية"),
    "car": ("car", "سيارة"), "motorcycle": ("motorcycle", "دراجة نارية"),
    "airplane": ("airplane", "طائرة"), "bus": ("bus", "حافلة"),
    "train": ("train", "قطار"), "truck": ("truck", "شاحنة"),
    "boat": ("boat", "قارب"), "traffic light": ("traffic light", "إشارة مرور"),
    "fire hydrant": ("fire hydrant", "صنبور حريق"), "stop sign": ("stop sign", "علامة قف"),
    "parking meter": ("parking meter", "عداد وقوف"), "bench": ("bench", "مقعد"),
    "bird": ("bird", "طائر"), "cat": ("cat", "قطة"), "dog": ("dog", "كلب"),
    "horse": ("horse", "حصان"), "sheep": ("sheep", "خروف"), "cow": ("cow", "بقرة"),
    "elephant": ("elephant", "فيل"), "bear": ("bear", "دب"), "zebra": ("zebra", "حمار وحشي"),
    "giraffe": ("giraffe", "زرافة"), "backpack": ("backpack", "حقيبة ظهر"),
    "umbrella": ("umbrella", "مظلة"), "handbag": ("handbag", "حقيبة يد"),
    "tie": ("tie", "ربطة عنق"), "suitcase": ("suitcase", "حقيبة سفر"),
    "frisbee": ("frisbee", "قرص طائر"), "skis": ("skis", "زلاجات"),
    "snowboard": ("snowboard", "لوح تزلج"), "sports ball": ("ball", "كرة"),
    "kite": ("kite", "طائرة ورقية"), "baseball bat": ("baseball bat", "مضرب بيسبول"),
    "baseball glove": ("baseball glove", "قفاز بيسبول"), "skateboard": ("skateboard", "لوح تزلج بعجلات"),
    "surfboard": ("surfboard", "لوح ركوب الأمواج"), "tennis racket": ("tennis racket", "مضرب تنس"),
    "bottle": ("bottle", "زجاجة"), "wine glass": ("wine glass", "كأس"),
    "cup": ("cup", "فنجان"), "fork": ("fork", "شوكة"), "knife": ("knife", "سكين"),
    "spoon": ("spoon", "ملعقة"), "bowl": ("bowl", "وعاء"), "banana": ("banana", "موزة"),
    "apple": ("apple", "تفاحة"), "sandwich": ("sandwich", "شطيرة"), "orange": ("orange", "برتقالة"),
    "broccoli": ("broccoli", "بروكلي"), "carrot": ("carrot", "جزرة"), "hot dog": ("hot dog", "نقانق"),
    "pizza": ("pizza", "بيتزا"), "donut": ("donut", "دونات"), "cake": ("cake", "كعكة"),
    "chair": ("chair", "كرسي"), "couch": ("couch", "أريكة"), "potted plant": ("potted plant", "نبتة"),
    "bed": ("bed", "سرير"), "dining table": ("table", "طاولة"), "toilet": ("toilet", "مرحاض"),
    "tv": ("television", "تلفاز"), "laptop": ("laptop", "حاسوب محمول"), "mouse": ("mouse", "فأرة"),
    "remote": ("remote control", "جهاز تحكم"), "keyboard": ("keyboard", "لوحة مفاتيح"),
    "cell phone": ("phone", "هاتف"), "microwave": ("microwave", "ميكروويف"), "oven": ("oven", "فرن"),
    "toaster": ("toaster", "محمصة"), "sink": ("sink", "حوض"), "refrigerator": ("refrigerator", "ثلاجة"),
    "book": ("book", "كتاب"), "clock": ("clock", "ساعة"), "vase": ("vase", "مزهرية"),
    "scissors": ("scissors", "مقص"), "teddy bear": ("teddy bear", "دمية دب"),
    "hair drier": ("hair dryer", "مجفف شعر"), "toothbrush": ("toothbrush", "فرشاة أسنان"),
    # architecture classes (open-vocabulary door model)
    "open door": ("open door", "باب مفتوح"), "closed door": ("closed door", "باب مغلق"),
    "window": ("window", "نافذة"), "staircase": ("stairs", "درج"),
}
WORLD_CLASSES = ["open door", "closed door", "window", "staircase"]

# class -> (importance 1..10, safety-critical)
IMPORTANCE = {
    "car": (9, True), "bus": (9, True), "truck": (9, True), "motorcycle": (9, True),
    "train": (9, True), "bicycle": (7, True), "knife": (8, True), "scissors": (6, True),
    "staircase": (9, True), "open door": (8, False), "closed door": (7, False), "window": (3, False),
    "person": (6, False), "dog": (6, False), "horse": (6, False), "cow": (5, False),
    "traffic light": (6, False), "stop sign": (5, False), "fire hydrant": (4, False),
    "chair": (4, False), "bench": (3, False), "dining table": (6, False), "couch": (4, False),
    "bed": (5, False), "toilet": (3, False), "potted plant": (3, False), "suitcase": (4, False),
    "backpack": (3, False), "cell phone": (3, False), "laptop": (3, False),
}
PROX_BONUS = {"near": 1.0, "medium": 0.4, "far": 0.0}

MSG = {
    "ar": {
        "rear_intro": "الكاميرا الخلفية، أمامك:", "front_intro": "الكاميرا الأمامية، حولك:",
        "rear_label": "الكاميرا الخلفية", "front_label": "الكاميرا الأمامية",
        "rear_none": "لم يتم رصد أي شيء بالكاميرا الخلفية.",
        "front_none": "لا يوجد أشخاص آخرون أو أشياء بالقرب منك.",
        "scene": "يبدو أنك في {room}.",
        "rooms": {"bedroom": "غرفة نوم", "bathroom": "حمّام", "kitchen": "مطبخ", "living": "غرفة جلوس", "office": "مكتب", "dining": "غرفة طعام"},
        "people": "يوجد {phrase}، {pos}، {prox}.",
        "pos": {"left": "على يسارك", "center": "أمامك مباشرة", "right": "على يمينك"},
        "prox": {"near": "قريب", "medium": "على مسافة متوسطة", "far": "بعيد"},
        "item": "{name}، العدد {n}، {pos}، {prox}.",
        "warn": "تحذير! ", "omitted": "وهناك {n} عناصر أخرى لم تُذكر.",
        "err_no_frames": "لم يتم استلام أي صورة.", "err_bad_image": "الصورة غير صالحة.",
        "err_bad_request": "طلب غير صالح.", "ok": "تم التحليل بنجاح.",
        "engine_basic": "تنبيه: يعمل الكشف في الوضع المبسّط، ويتعرف على الأشخاص فقط.",
        "dir": "rtl",
    },
    "en": {
        "rear_intro": "Rear camera, ahead of you:", "front_intro": "Front camera, around you:",
        "rear_label": "Rear camera", "front_label": "Front camera",
        "rear_none": "Nothing detected by the rear camera.",
        "front_none": "No other people or objects near you.",
        "scene": "It looks like you are in a {room}.",
        "rooms": {"bedroom": "bedroom", "bathroom": "bathroom", "kitchen": "kitchen", "living": "living room", "office": "office", "dining": "dining room"},
        "people": "{phrase}, {pos}, {prox}.",
        "pos": {"left": "on your left", "center": "straight ahead", "right": "on your right"},
        "prox": {"near": "close", "medium": "at medium distance", "far": "far"},
        "item": "{name}, {n} detected, {pos}, {prox}.",
        "warn": "Warning! ", "omitted": "{n} more items not mentioned.",
        "err_no_frames": "No image received.", "err_bad_image": "The image is invalid.",
        "err_bad_request": "Invalid request.", "ok": "Analysis complete.",
        "engine_basic": "Notice: detection runs in basic mode and only recognizes people.",
        "dir": "ltr",
    },
}


def norm_lang(lang):
    return lang if lang in LANGS else "en"


# ---------- Detection ----------
_model = None
_model_tried = False
_lock = threading.Lock()
_infer_lock = threading.Lock()
_hog = None
_world = None
_world_state = "pending"  # pending | ready | failed | off


ENGINE = os.environ.get("BASIR_ENGINE", "yolo").lower()      # "yolo" or "basic" (OpenCV HOG, people only, tiny RAM)
MODEL_PATH = os.environ.get("BASIR_MODEL", "yolov8n.pt")
IMGSZ = int(os.environ.get("BASIR_IMGSZ", "480"))


def _get_model():
    global _model, _model_tried
    with _lock:
        if not _model_tried:
            _model_tried = True
            if ENGINE != "basic":
                try:
                    import torch
                    torch.set_num_threads(int(os.environ.get("BASIR_THREADS", "2")))
                    from ultralytics import YOLO
                    _model = YOLO(MODEL_PATH)
                except Exception:
                    _model = None
    return _model


def _load_world():
    """Optional open-vocabulary model for doors/windows/stairs (best effort, never blocks the app)."""
    global _world, _world_state
    if ENGINE == "basic" or os.environ.get("BASIR_DOORS", "1") == "0":
        _world_state = "off"
        return
    try:
        from ultralytics import YOLOWorld
        m = YOLOWorld(os.environ.get("BASIR_WORLD_MODEL", "yolov8s-worldv2.pt"))
        m.set_classes(WORLD_CLASSES)
        _world, _world_state = m, "ready"
    except Exception:
        _world_state = "failed"


def doors_state():
    return _world_state


def warmup():
    _get_model()
    _load_world()


def engine_is_basic():
    return _get_model() is None


def detect(img, camera="rear"):
    """Return [{name, box:(x1,y1,x2,y2) normalised, conf}] for a BGR image."""
    h, w = img.shape[:2]
    out = []
    model = _get_model()
    if model is not None:
        runs = [(model, 0.35)]
        if camera == "rear" and _world is not None:
            runs.append((_world, 0.30))
        for mdl, conf in runs:
            with _infer_lock:
                res = mdl.predict(img, imgsz=IMGSZ, conf=conf, verbose=False)[0]
            for b in res.boxes:
                name = res.names[int(b.cls[0])]
                x1, y1, x2, y2 = b.xyxy[0].tolist()
                out.append({"name": name, "box": (x1 / w, y1 / h, x2 / w, y2 / h), "conf": float(b.conf[0])})
        return out
    global _hog
    if _hog is None:
        _hog = cv2.HOGDescriptor()
        _hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
    scale = 480.0 / w if w > 480 else 1.0
    small = cv2.resize(img, (int(w * scale), int(h * scale))) if scale != 1.0 else img
    sh, sw = small.shape[:2]
    rects, weights = _hog.detectMultiScale(small, winStride=(8, 8), padding=(8, 8), scale=1.05)
    for (x, y, rw, rh), wt in zip(rects, np.ravel(weights)):
        if wt >= 0.5:
            out.append({"name": "person", "box": (x / sw, y / sh, (x + rw) / sw, (y + rh) / sh), "conf": float(wt)})
    return out


# ---------- Scoring ----------
def _proximity(area):
    return "near" if area > 0.25 else ("medium" if area > 0.06 else "far")


def _position(cx):
    return "left" if cx < 0.33 else ("right" if cx > 0.66 else "center")


def _duration_tenths(text):
    return max(5, math.ceil((0.45 * len(text.split()) + 0.4) * 10))


FLIP = {"left": "right", "right": "left", "center": "center"}


def _area(d):
    return (d["box"][2] - d["box"][0]) * (d["box"][3] - d["box"][1])


def _others_phrase(n, lang):
    if lang == "en":
        return "1 other person" if n == 1 else f"{n} other people"
    if n == 1:
        return "شخص آخر"
    if n == 2:
        return "شخصان آخران"
    return f"{n} أشخاص آخرين" if n <= 10 else f"{n} شخصاً آخر"


def infer_room(dets):
    c = {}
    for d in dets:
        c[d["name"]] = c.get(d["name"], 0) + 1
    if c.get("bed"):
        return "bedroom"
    if c.get("toilet"):
        return "bathroom"
    if any(c.get(k) for k in ("refrigerator", "oven", "microwave", "toaster")):
        return "kitchen"
    if c.get("couch") or c.get("tv"):
        return "living"
    if c.get("laptop") or c.get("keyboard"):
        return "office"
    if c.get("dining table") and c.get("chair"):
        return "dining"
    return None


def _item(camera, name, count, pos, prox, critical, value, text):
    return {"camera": camera, "name": name, "count": count, "position": pos, "distance": prox,
            "critical": critical, "text": text, "value": round(value, 2), "weight": _duration_tenths(text)}


def build_items(dets, camera, lang):
    m = MSG[lang]
    mirror = camera == "front"  # selfie frames are mirrored relative to the user's own left/right
    items = []
    if mirror:
        # The largest person in the front frame is the phone holder: never announce them.
        persons = [d for d in dets if d["name"] == "person"]
        if persons:
            user = max(persons, key=_area)
            if _area(user) >= 0.06:
                dets = [d for d in dets if d is not user]
        sides = {}
        for d in [d for d in dets if d["name"] == "person"]:
            sides.setdefault(_position((d["box"][0] + d["box"][2]) / 2), []).append(d)
        for side, ds in sides.items():
            pos = FLIP[side]
            prox = _proximity(max(_area(d) for d in ds))
            phrase = _others_phrase(len(ds), lang)
            text = m["people"].format(phrase=phrase, pos=m["pos"][pos], prox=m["prox"][prox])
            items.append(_item(camera, phrase, len(ds), m["pos"][pos], m["prox"][prox], False,
                               6 * (1 + PROX_BONUS[prox]) + 0.3 * (len(ds) - 1), text))
        dets = [d for d in dets if d["name"] != "person"]
    groups = {}
    for d in dets:
        groups.setdefault(d["name"], []).append(d)
    for cls, ds in groups.items():
        nearest = max(ds, key=_area)
        prox = _proximity(_area(nearest))
        side = _position((nearest["box"][0] + nearest["box"][2]) / 2)
        pos = FLIP[side] if mirror else side
        base, crit_cls = IMPORTANCE.get(cls, (2, False))
        critical = crit_cls and prox != "far"
        value = base * (1 + PROX_BONUS[prox]) + 0.3 * (len(ds) - 1) + (5 if critical else 0)
        name = NAMES.get(cls, (cls, cls))[0 if lang == "en" else 1]
        text = m["item"].format(name=name, n=len(ds), pos=m["pos"][pos], prox=m["prox"][prox])
        if critical:
            text = m["warn"] + text
        items.append(_item(camera, name, len(ds), m["pos"][pos], m["prox"][prox], critical, value, text))
    return items


# ---------- 0/1 Knapsack ----------
def knapsack(items, budget_seconds):
    """Reserve critical hazards first, then solve 0/1 knapsack on the rest.
    Weights are reading times in tenths of a second."""
    cap = int(budget_seconds * 10)
    chosen, used = [], 0
    for it in sorted((i for i in items if i["critical"]), key=lambda i: -i["value"]):
        if not chosen or used + it["weight"] <= cap:  # the top hazard is always announced
            chosen.append(it)
            used += it["weight"]
    rest = [i for i in items if not i["critical"]]
    rem = cap - used
    n = len(rest)
    if n and rem > 0:
        dp = [[0.0] * (rem + 1) for _ in range(n + 1)]
        for k in range(1, n + 1):
            w, v = rest[k - 1]["weight"], rest[k - 1]["value"]
            for c in range(rem + 1):
                dp[k][c] = dp[k - 1][c]
                if w <= c and dp[k - 1][c - w] + v > dp[k][c]:
                    dp[k][c] = dp[k - 1][c - w] + v
        c = rem
        for k in range(n, 0, -1):
            if dp[k][c] != dp[k - 1][c]:
                chosen.append(rest[k - 1])
                c -= rest[k - 1]["weight"]
    return chosen


def analyze(frames, lang, budget_seconds=24):
    """frames: [{camera:'rear'|'front', image: BGR ndarray}] -> localised result dict."""
    m = MSG[lang]
    all_items, present, scenes = [], [], {}
    for f in frames:
        cam = f["camera"]
        present.append(cam)
        dets = detect(f["image"], cam)
        if cam == "rear":
            room = infer_room(dets)
            if room:
                scenes[cam] = m["scene"].format(room=m["rooms"][room])
        all_items += build_items(dets, cam, lang)
    picked = knapsack(all_items, budget_seconds)
    omitted = len(all_items) - len(picked)
    segments, speech = [], []
    for cam in ("rear", "front"):  # rear camera is always narrated first
        if cam not in present:
            continue
        sel = sorted((i for i in picked if i["camera"] == cam), key=lambda i: (not i["critical"], -i["value"]))
        parts = [m[cam + "_intro"]] if (sel or scenes.get(cam)) else []
        if scenes.get(cam):
            parts.append(scenes[cam])
        parts += [i["text"] for i in sel]
        text = " ".join(parts) if parts else m[cam + "_none"]
        segments.append({
            "camera": cam, "camera_label": m[cam + "_label"], "text": text, "scene": scenes.get(cam, ""),
            "items": [{k: i[k] for k in ("name", "count", "position", "distance", "critical", "text")} for i in sel],
        })
        speech.append(text)
    if omitted > 0:
        speech.append(m["omitted"].format(n=omitted))
    return {"lang": lang, "dir": m["dir"], "status": m["ok"], "segments": segments,
            "speech": speech, "notice": m["engine_basic"] if engine_is_basic() else ""}
