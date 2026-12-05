"""Gemini API: text (scripts), images (thumbnails) and speech (voice).

Model names change often, so the engine asks Google which models YOUR key can use and picks the
best one from a preference list. Every call falls back to the next model on quota / not-found errors.
"""
import json, os, time, base64, re
from . import net

BASE = "https://generativelanguage.googleapis.com/v1beta"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_CACHE = os.path.join(ROOT, "cache", "gemini_models.json")

TEXT_PREF = ["gemini-flash-latest", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash",
             "gemini-3-flash-preview", "gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.1-flash-lite",
             "gemini-2.5-flash", "gemini-2.5-flash-lite"]
IMAGE_PREF = ["gemini-nano-banana-2.1", "gemini-3.1-flash-image", "gemini-3-pro-image", "gemini-3.1-flash-lite-image",
              "gemini-2.5-flash-image", "gemini-2.5-flash-image-preview"]
TTS_PREF = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview",
            "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"]


class GeminiError(Exception):
    pass


class QuotaError(GeminiError):
    pass


# ------------------------------------------------------------------ models
def list_models(key, refresh=False):
    """Names of models this key can use (cached for 12 hours)."""
    try:
        if not refresh and os.path.exists(MODEL_CACHE) and time.time() - os.path.getmtime(MODEL_CACHE) < 12 * 3600:
            with open(MODEL_CACHE) as f:
                c = json.load(f)
            if c.get("models"):
                return c["models"]
    except Exception:
        pass
    names, token = [], ""
    for _ in range(5):
        url = f"{BASE}/models?pageSize=200" + (f"&pageToken={token}" if token else "")
        st, data = net.get_json(url, headers={"x-goog-api-key": key}, timeout=30, retries=1)
        if st != 200 or not isinstance(data, dict):
            break
        for m in data.get("models", []):
            n = m.get("name", "").split("/")[-1]
            if "generateContent" in (m.get("supportedGenerationMethods") or ["generateContent"]):
                names.append(n)
        token = data.get("nextPageToken") or ""
        if not token:
            break
    if names:
        try:
            os.makedirs(os.path.dirname(MODEL_CACHE), exist_ok=True)
            with open(MODEL_CACHE, "w") as f:
                json.dump({"models": names, "t": time.time()}, f)
        except Exception:
            pass
    return names


def _pick(available, prefs, must=(), never=()):
    out = [m for m in prefs if not available or m in available]
    if available:
        for m in available:   # newer names we don't know yet
            low = m.lower()
            if m not in out and all(x in low for x in must) and not any(x in low for x in never):
                out.append(m)
    return out


def text_models(key):
    av = list_models(key)
    return _pick(av, TEXT_PREF, must=("flash",), never=("image", "tts", "live", "audio", "embedding", "thinking-exp",
                                                         "native", "robotics", "computer"))


def image_models(key):
    av = list_models(key)
    return _pick(av, IMAGE_PREF, must=("image",), never=("imagen", "edit"))


def tts_models(key):
    av = list_models(key)
    return _pick(av, TTS_PREF, must=("tts",))


# ------------------------------------------------------------------ calls
def _err(st, data):
    msg = (data.get("error") or {}).get("message", "") if isinstance(data, dict) else str(data)[:200]
    return msg


def _post(model, key, body, timeout=240):
    return net.send_json(f"{BASE}/models/{model}:generateContent", body, headers={"x-goog-api-key": key},
                         timeout=timeout, retries=2)


def _classify(st, msg):
    low = msg.lower()
    if st in (400, 401, 403) and ("api key" in low or "permission" in low and "key" in low):
        raise GeminiError("Gemini key ghalat hai. aistudio.google.com se nayi key bana kar Settings mein daalein.")
    if st == 429 or "quota" in low or "resource_exhausted" in low or "billing" in low or "free tier" in low:
        return "quota"
    if st == 404 or "not found" in low or "not supported" in low or "is not available" in low:
        return "model"
    return "other"


def generate(key, prompt, temperature=0.9, json_mode=True, search=False, models=None, max_tokens=65536):
    """Text generation. Returns the text. search=True lets Gemini look things up on Google (if allowed)."""
    if not key:
        raise GeminiError("Gemini key nahi hai. Settings mein key daalein.")
    last = ""
    quota_hits = 0
    for m in (models or text_models(key)):
        for use_search in ((True, False) if search else (False,)):
            gc = {"temperature": temperature, "maxOutputTokens": max_tokens}
            if json_mode and not use_search:
                gc["responseMimeType"] = "application/json"
            body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": gc}
            if use_search:
                body["tools"] = [{"google_search": {}}]
            st, data = _post(m, key, body)
            if st == 400 and "token" in _err(st, data).lower():
                gc["maxOutputTokens"] = 8192          # older model with a smaller output limit
                st, data = _post(m, key, body)
            if st == 200:
                try:
                    parts = data["candidates"][0]["content"]["parts"]
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                    if txt.strip():
                        return txt
                    last = f"{m}: khaali jawab"
                except Exception:
                    last = f"{m}: khaali jawab ({str(data)[:120]})"
                continue
            msg = _err(st, data)
            kind = _classify(st, msg)
            if kind == "quota":
                quota_hits += 1
                last = f"{m}: free limit khatam"
                if use_search:
                    continue        # try the same model without Google search
                break
            last = f"{m}: {st} {msg[:160]}"
            if use_search:
                continue
            break
    if quota_hits:
        raise QuotaError("Gemini ka free limit abhi khatam ho gaya (429). Thori der baad dobara, ya kal. " + last)
    raise GeminiError("Gemini se jawab nahi aaya. " + last)


def generate_with_image(key, prompt, b64, mime="image/jpeg", temperature=0.4):
    """Text answer about a picture (Gemini looks at the image). JSON mode."""
    last, quota = "", False
    for m in text_models(key):
        body = {"contents": [{"role": "user", "parts": [{"inlineData": {"mimeType": mime, "data": b64}}, {"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "responseMimeType": "application/json", "maxOutputTokens": 32768}}
        st, data = _post(m, key, body)
        if st == 200:
            try:
                parts = data["candidates"][0]["content"]["parts"]
                txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                if txt.strip():
                    return txt
            except Exception:
                pass
            last = f"{m}: khaali jawab"
            continue
        msg = _err(st, data)
        kind = _classify(st, msg)
        if kind == "quota":
            quota = True
        last = f"{m}: {st} {msg[:120]}"
    if quota:
        raise QuotaError("Gemini limit khatam. " + last)
    raise GeminiError("Gemini ne tasveer check nahi ki. " + last)


def image(key, prompt, aspect="16:9", models=None):
    """Returns PNG/JPEG bytes. Image models may need billing on the Google account."""
    if not key:
        raise GeminiError("Gemini key nahi hai.")
    last, quota = "", False
    for m in (models or image_models(key)):
        bodies = [
            {"contents": [{"parts": [{"text": prompt}]}],
             "generationConfig": {"responseModalities": ["IMAGE"], "responseFormat": {"image": {"aspectRatio": aspect}}}},
            {"contents": [{"parts": [{"text": prompt}]}],
             "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": aspect}}},
            {"contents": [{"parts": [{"text": prompt + f" Aspect ratio {aspect}, wide landscape."}]}],
             "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}},
        ]
        for body in bodies:
            st, data = _post(m, key, body, timeout=180)
            if st == 200:
                try:
                    for p in data["candidates"][0]["content"]["parts"]:
                        inl = p.get("inlineData") or p.get("inline_data")
                        if inl and inl.get("data") and not p.get("thought"):
                            return base64.b64decode(inl["data"])
                except Exception:
                    pass
                last = f"{m}: tasveer nahi aayi"
                continue
            msg = _err(st, data)
            kind = _classify(st, msg)
            if kind == "quota":
                quota = True
                last = f"{m}: {msg[:140]}"
                break
            if kind == "model":
                last = f"{m}: model nahi mila"
                break
            last = f"{m}: {st} {msg[:140]}"   # bad request: try the next request shape
    if quota:
        raise QuotaError("Gemini image ke liye free limit nahi (Google image models aksar billing maangte hain). " + last)
    raise GeminiError("Gemini se tasveer nahi bani. " + last)


def speech(key, text, voice="Charon", style="", models=None):
    """Returns raw 16-bit mono PCM at 24 kHz (bytes)."""
    if not key:
        raise GeminiError("Gemini key nahi hai.")
    last, quota = "", False
    for m in (models or tts_models(key)):
        bodies = [
            {"contents": [{"role": "user", "parts": [dict({"text": text}, **({"speech_metadata": {"style": style}} if style else {}))]}],
             "generationConfig": {"responseModalities": ["AUDIO"],
                                  "responseFormat": {"audio": {"mimeType": "AUDIO_L16", "sampleRate": 24000}},
                                  "speechConfig": {"voiceConfig": {"voice": voice}}}},
            {"contents": [{"parts": [{"text": (f"Say this {style}: " if style else "") + text}]}],
             "generationConfig": {"responseModalities": ["AUDIO"],
                                  "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
        ]
        for body in bodies:
            st, data = _post(m, key, body, timeout=240)
            if st == 200:
                try:
                    for p in data["candidates"][0]["content"]["parts"]:
                        inl = p.get("inlineData") or p.get("inline_data")
                        if inl and inl.get("data"):
                            raw = base64.b64decode(inl["data"])
                            if raw[:4] == b"RIFF":          # WAV: skip the header
                                i = raw.find(b"data")
                                raw = raw[i + 8:] if i > 0 else raw[44:]
                            return raw
                except Exception:
                    pass
                last = f"{m}: awaaz nahi aayi"
                continue
            msg = _err(st, data)
            kind = _classify(st, msg)
            if kind == "quota":
                quota = True
                last = f"{m}: {msg[:140]}"
                break
            if kind == "model":
                last = f"{m}: model nahi mila"
                break
            last = f"{m}: {st} {msg[:140]}"
    if quota:
        raise QuotaError("Gemini awaaz ka free limit khatam. " + last)
    raise GeminiError("Gemini awaaz nahi bani. " + last)


def test_key(key):
    try:
        st, data = net.get_json(f"{BASE}/models?pageSize=5", headers={"x-goog-api-key": key}, timeout=20, retries=1)
        return st == 200
    except Exception:
        return False


def parse_json(txt):
    from .script import parse_json_text
    return parse_json_text(txt)
