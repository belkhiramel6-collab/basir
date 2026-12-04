(() => {
const $ = id => document.getElementById(id);
const sleep = ms => new Promise(r => setTimeout(r, ms));

const UI = {
  ar: {
    title: "بصير", tagline: "مساعدك البصري الذكي", start: "ابدأ المساعدة", stop: "إيقاف المساعدة",
    repeat: "أعد القراءة", mic_off: "الأوامر الصوتية: متوقفة", mic_on: "الأوامر الصوتية: تعمل", other_lang: "English",
    ready: "جاهز. اضغط على ابدأ المساعدة.", cap_rear: "التقاط من الكاميرا الخلفية...", cap_front: "التقاط من الكاميرا الأمامية...",
    analyzing: "جارٍ التحليل...", speaking: "جارٍ القراءة بصوت عالٍ...", stopped: "تم إيقاف المساعدة.",
    no_camera: "تعذر الوصول إلى الكاميرا. يرجى السماح باستخدام الكاميرا.", single_cam: "الكاميرا الأمامية غير متاحة، سأستخدم الكاميرا الخلفية فقط.",
    net_err: "تعذر الاتصال بالخادم. سأحاول مرة أخرى.", mic_denied: "تم رفض إذن الميكروفون. الصوت يعمل، استخدم الأزرار.",
    mic_unsupported: "الأوامر الصوتية غير مدعومة في هذا المتصفح. استخدم الأزرار.", lang_changed: "تم تغيير اللغة إلى العربية.",
    nothing: "لا توجد نتائج بعد.", rear: "الكاميرا الخلفية", front: "الكاميرا الأمامية", started: "بدأت المساعدة."
  },
  en: {
    title: "BASIR", tagline: "Your intelligent visual assistant", start: "Start assistance", stop: "Stop assistance",
    repeat: "Repeat", mic_off: "Voice commands: off", mic_on: "Voice commands: on", other_lang: "العربية",
    ready: "Ready. Tap Start assistance.", cap_rear: "Capturing from the rear camera...", cap_front: "Capturing from the front camera...",
    analyzing: "Analyzing...", speaking: "Speaking aloud...", stopped: "Assistance stopped.",
    no_camera: "Cannot access the camera. Please allow camera permission.", single_cam: "Front camera unavailable, using the rear camera only.",
    net_err: "Cannot reach the server. Retrying.", mic_denied: "Microphone permission denied. Speech still works, use the buttons.",
    mic_unsupported: "Voice commands are not supported in this browser. Use the buttons.", lang_changed: "Language changed to English.",
    nothing: "No results yet.", rear: "Rear camera", front: "Front camera", started: "Assistance started."
  }
};
const CMDS = {
  ar: ["arabic", "عربي", "العربية", "بالعربية"],
  en: ["english", "إنجليزي", "انجليزي", "الإنجليزية", "الانجليزية", "بالإنجليزية", "بالانجليزية"],
  stop: ["stop", "pause", "توقف", "قف", "أوقف", "اوقف", "إيقاف"],
  repeat: ["repeat", "again", "أعد", "اعد", "كرر"],
  start: ["start", "begin", "ابدأ", "ابدا", "ابدء", "شغل"]
};

let lang = localStorage.getItem("basir_lang") || ((navigator.language || "").startsWith("ar") ? "ar" : "en");
let active = false, listening = false, frontOk = true, lastSpeech = [], speechGen = 0;
let stream = null, audioResolve = null, unlocked = false, rec = null, speaking = false, statusKey = "ready";
const audioEl = $("ttsAudio"), video = $("video");
const T = k => UI[lang][k];

/* ---------- UI ---------- */
function applyLang() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-i]").forEach(e => e.textContent = T(e.dataset.i));
  $("btnLang").textContent = T("other_lang");
  $("btnStart").textContent = active ? T("stop") : T("start");
  $("btnMic").textContent = listening ? T("mic_on") : T("mic_off");
  $("btnStart").classList.toggle("on", active);
  $("btnMic").classList.toggle("on", listening);
  $("status").textContent = T(statusKey);
  document.title = T("title");
  if (!$("results").children.length) $("results").innerHTML = "";
}
function setStatus(k) { statusKey = k; $("status").textContent = T(k); }
function render(data) {
  const box = $("results"); box.innerHTML = "";
  (data.segments || []).forEach(s => {
    const d = document.createElement("div"); d.className = "seg";
    const h = document.createElement("h2"); h.textContent = s.camera_label; d.appendChild(h);
    if (s.items.length) {
      const ul = document.createElement("ul");
      s.items.forEach(i => { const li = document.createElement("li"); li.textContent = i.text; if (i.critical) li.className = "crit"; ul.appendChild(li); });
      d.appendChild(ul);
    } else { const p = document.createElement("div"); p.textContent = s.text; d.appendChild(p); }
    box.appendChild(d);
  });
  if (data.notice) { const n = document.createElement("div"); n.className = "seg"; n.textContent = data.notice; box.appendChild(n); }
}

/* ---------- Speech (guaranteed audible) ---------- */
const SILENT = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";
function unlock() {
  if (unlocked) return; unlocked = true;
  try { speechSynthesis.resume(); const u = new SpeechSynthesisUtterance(" "); u.volume = 0; speechSynthesis.speak(u); } catch (e) {}
  try { audioEl.src = SILENT; audioEl.play().catch(() => {}); } catch (e) {}
}
["pointerdown", "touchend", "click"].forEach(ev => document.addEventListener(ev, unlock, { passive: true }));
if ("speechSynthesis" in window) { speechSynthesis.getVoices(); speechSynthesis.onvoiceschanged = () => speechSynthesis.getVoices(); }

function pickVoice(l) {
  if (!("speechSynthesis" in window)) return null;
  const vs = speechSynthesis.getVoices();
  const prefs = l === "ar" ? ["ar-sa", "ar-dz", "ar"] : ["en-us", "en-gb", "en"];
  for (const p of prefs) {
    const v = vs.find(v => v.lang.replace("_", "-").toLowerCase().startsWith(p));
    if (v) return v;
  }
  return null;
}
function speakNative(text, l) {
  return new Promise(res => {
    const v = pickVoice(l);
    if (!v) return res(false);
    let started = false, done = false, wd, endWd;
    const fin = ok => { if (done) return; done = true; clearTimeout(wd); clearTimeout(endWd); res(ok); };
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v; u.lang = v.lang; u.rate = 0.95;
    u.onstart = () => { started = true; endWd = setTimeout(() => { try { speechSynthesis.cancel(); } catch (e) {} fin(true); }, 4000 + text.length * 150); };
    u.onend = () => fin(started);
    u.onerror = e => fin(e.error === "canceled" || e.error === "interrupted");
    wd = setTimeout(() => { fin(false); try { speechSynthesis.cancel(); } catch (e) {} }, 2500);
    try { speechSynthesis.cancel(); speechSynthesis.resume(); speechSynthesis.speak(u); } catch (e) { fin(false); }
  });
}
function speakAudio(text, l) {
  return new Promise(res => {
    const end = () => { audioResolve = null; res(); };
    audioResolve = end;
    audioEl.onended = end; audioEl.onerror = end;
    audioEl.src = "/api/tts/audio?lang=" + l + "&text=" + encodeURIComponent(text);
    audioEl.play().catch(end);
  });
}
function cancelSpeech() {
  speechGen++;
  try { speechSynthesis.cancel(); } catch (e) {}
  try { audioEl.pause(); } catch (e) {}
  if (audioResolve) audioResolve();
}
async function say(texts) {
  const gen = ++speechGen, l = lang;
  speaking = true; pauseRec();
  try {
    for (const t of texts) {
      if (gen !== speechGen || !t) break;
      const ok = await speakNative(t, l);
      if (!ok && gen === speechGen) await speakAudio(t, l);
    }
  } finally { speaking = false; if (gen === speechGen || !speaking) resumeRec(); }
}

/* ---------- Cameras ---------- */
async function openCam(facing) {
  try { return await navigator.mediaDevices.getUserMedia({ video: { facingMode: { exact: facing } }, audio: false }); }
  catch (e) { return await navigator.mediaDevices.getUserMedia({ video: { facingMode: facing }, audio: false }); }
}
function closeCam() { if (stream) { stream.getTracks().forEach(t => t.stop()); stream = null; } }
async function showCam(facing) {
  closeCam(); stream = await openCam(facing); video.srcObject = stream; await video.play().catch(() => {});
  $("camTag").textContent = T(facing === "user" ? "front" : "rear");
}
async function grab(facing) {
  await showCam(facing); await sleep(600);
  const w = Math.min(640, video.videoWidth || 640), h = Math.round(w * (video.videoHeight || 480) / (video.videoWidth || 640));
  const c = document.createElement("canvas"); c.width = w; c.height = h;
  c.getContext("2d").drawImage(video, 0, 0, w, h);
  return c.toDataURL("image/jpeg", 0.7);
}

/* ---------- Cycle: rear -> front -> back to rear ---------- */
async function cycle() {
  const frames = [];
  setStatus("cap_rear");
  try { frames.push({ camera: "rear", image: await grab("environment") }); } catch (e) {}
  if (frontOk) {
    setStatus("cap_front");
    try { frames.push({ camera: "front", image: await grab("user") }); }
    catch (e) { frontOk = false; setStatus("single_cam"); }
    try { await showCam("environment"); } catch (e) {}
  }
  if (!frames.length) { active = false; applyLang(); await say([T("no_camera")]); return; }
  setStatus("analyzing");
  let data;
  try {
    const r = await fetch("/api/analyze", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ lang, frames }) });
    data = await r.json();
  } catch (e) { setStatus("net_err"); await say([T("net_err")]); return; }
  if (data.lang !== lang) return; // language switched mid-request
  if (data.error) { $("status").textContent = data.error; await say([data.error]); return; }
  render(data); lastSpeech = data.speech; $("status").textContent = data.status;
  await say(lastSpeech);
}
async function loop() {
  while (active) { await cycle(); if (active) await sleep(1500); }
}
async function startAssist() {
  unlock(); active = true; applyLang();
  say([T("started")]).then(() => {});
  await sleep(300);
  loop();
}
function stopAssist() { active = false; cancelSpeech(); closeCam(); setStatus("stopped"); applyLang(); say([T("stopped")]); }

/* ---------- Language ---------- */
function setLang(l) {
  if (l === lang) return;
  lang = l; localStorage.setItem("basir_lang", l);
  cancelSpeech(); lastSpeech = []; $("results").innerHTML = "";
  applyLang();
  if (listening) startRec();
  say([T("lang_changed")]);
}

/* ---------- Voice commands ---------- */
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
function has(t, list) { return list.some(w => t.includes(w)); }
function handleCmd(raw) {
  const t = raw.toLowerCase().trim();
  if (has(t, CMDS.ar)) return setLang("ar");
  if (has(t, CMDS.en)) return setLang("en");
  if (has(t, CMDS.stop)) return active && stopAssist();
  if (has(t, CMDS.repeat)) return lastSpeech.length && say(lastSpeech);
  if (has(t, CMDS.start)) return !active && startAssist();
}
function pauseRec() { if (rec) { rec.onend = null; try { rec.abort(); } catch (e) {} rec = null; } }
function resumeRec() { if (listening && !rec) startRec(); }
function startRec() {
  if (!SR) { listening = false; applyLang(); setStatus("mic_unsupported"); say([T("mic_unsupported")]); return; }
  pauseRec();
  rec = new SR(); rec.lang = lang === "ar" ? "ar-SA" : "en-US"; rec.continuous = true; rec.interimResults = false;
  rec.onresult = e => handleCmd(e.results[e.results.length - 1][0].transcript);
  rec.onerror = e => {
    if (e.error === "not-allowed" || e.error === "service-not-allowed") {
      listening = false; rec = null; applyLang(); setStatus("mic_denied"); say([T("mic_denied")]); // speech output keeps working
    }
  };
  rec.onend = () => { rec = null; if (listening && !speaking) setTimeout(resumeRec, 300); };
  try { rec.start(); } catch (e) {}
}

/* ---------- Wiring ---------- */
$("btnStart").onclick = () => active ? stopAssist() : startAssist();
$("btnRepeat").onclick = () => { unlock(); lastSpeech.length ? say(lastSpeech) : say([T("nothing")]); };
$("btnLang").onclick = () => { unlock(); setLang(lang === "ar" ? "en" : "ar"); };
$("btnMic").onclick = () => {
  unlock(); listening = !listening; applyLang();
  listening ? startRec() : pauseRec();
};
applyLang();
})();
