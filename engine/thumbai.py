"""AI thumbnails: a shocking cartoon picture from Gemini (or free Cloudflare), with our big bold title on top.

If no AI works (no key, no quota), the drawn thumbnails stay - the video is never blocked.
"""
import io, os, hashlib
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw
from . import thumb as T

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "thumbs")

STYLE = ("YouTube thumbnail illustration, 16:9 landscape. Style: bold flat 2D cartoon like a hit history explainer "
         "channel: thick clean black outlines, bright saturated colours, simple stick-figure characters with big round "
         "cream-coloured heads and VERY expressive faces (huge eyes, open mouths, sweat drops), clean simple background "
         "that shows the place and era. High contrast, instantly readable on a phone, funny and a little shocking. "
         "Put the main characters large on the LEFT 60% of the picture and keep the RIGHT 40% calm and simple "
         "(empty sky or plain wall) because a big title will be added there later. "
         "Absolutely NO text, NO letters, NO numbers, NO logos, NO watermark. Scene: ")


STYLE_WITNESS = ("YouTube thumbnail illustration, 16:9 landscape. Style: cinematic flat 2D animation still, like a "
                 "premium animated true-story documentary: clean bold outlines, simple stylised characters with round heads "
                 "and strong readable emotions, dramatic lighting (night blues, fire orange, cold light), deep shadows, "
                 "high contrast, one clear focal moment of danger, instantly readable on a phone. "
                 "Put the main character and the danger on the LEFT 60% and keep the RIGHT 40% dark and simple (night sky, "
                 "smoke, sea) because a big title will be added there later. "
                 "Absolutely NO text, NO letters, NO numbers, NO logos, NO watermark. Scene: ")


def _prompt(spec, data):
    if data.get("style") == "witness":
        scene = (spec.get("ai_prompt") or spec.get("image") or "").strip() or \
            f"an ordinary person in terrible danger during '{data.get('topic') or data.get('title', '')}'"
        return STYLE_WITNESS + scene
    scene = (spec.get("ai_prompt") or spec.get("image") or "").strip()
    if not scene:
        scene = (f"a funny, shocking moment that shows '{spec.get('text') or data.get('title')}' "
                 f"from the topic '{data.get('title', '')}', then vs now")
    return STYLE + scene


def _fit(img):
    """Crop / resize any picture to 1280x720."""
    w, h = img.size
    tr = T.W / T.H
    if w / h > tr:
        nw = int(h * tr)
        img = img.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / tr)
        img = img.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    return img.resize((T.W, T.H), Image.LANCZOS)


def _gemini(key, prompt):
    from . import gemini as G
    b = G.image(key, prompt, aspect="16:9")
    return Image.open(io.BytesIO(b)).convert("RGB")


def _cloudflare(acc, tok, prompt, seed):
    from . import ai_images as AI
    from . import net
    import json, base64
    url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{AI.FALLBACK}"
    js = json.dumps({"prompt": prompt[:2000], "steps": 8, "seed": seed}).encode()
    st, hd, b = net.request(url, "POST", {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                            js, timeout=120, retries=2)
    img = AI._decode(st, hd, b)
    AI._spend(AI.COST_FALLBACK)
    return img


def finish(img, text):
    """Our big Bangers title on the right, readable on a phone."""
    img = ImageEnhance.Color(img).enhance(1.12)
    base = img.resize((T.W * T.K, T.H * T.K), Image.LANCZOS).convert("RGBA")
    # soft dark glow behind the text area so yellow/white letters always pop
    sh = Image.new("L", base.size, 0)
    ImageDraw.Draw(sh).rectangle([int(T.W * T.K * .56), 0, T.W * T.K, int(T.H * T.K * .62)], fill=110)
    sh = sh.filter(ImageFilter.GaussianBlur(90))
    dark = Image.new("RGBA", base.size, (0, 0, 0, 255))
    base = Image.composite(dark, base, sh)
    T._text(base, text, (T.W * .975, T.H * .05, T.W * .42, T.H * .62))
    return base.convert("RGB").resize((T.W, T.H), Image.LANCZOS)


def make(data, specs, folder, settings, log=print):
    """Replace thumbnail.jpg / _B / _C with AI versions when possible. Returns number made."""
    key = (settings or {}).get("gemini_key")
    acc, tok = (settings or {}).get("cf_account"), (settings or {}).get("cf_token")
    if not settings or settings.get("ai_thumbs") is False or not (key or (acc and tok)):
        return 0
    os.makedirs(CACHE, exist_ok=True)
    made, gem_ok = 0, bool(key)
    for k, (letter, sp) in enumerate(zip("ABC", specs)):
        prompt = _prompt(sp, data)
        h = hashlib.sha1(prompt.encode()).hexdigest()[:16]
        cp = os.path.join(CACHE, h + ".png")
        img = None
        if os.path.exists(cp):
            img = Image.open(cp).convert("RGB")
        if img is None and gem_ok:
            try:
                img = _gemini(key, prompt)
            except Exception as e:
                log(f"NOTE: Gemini thumbnail nahi bana ({str(e)[:160]})")
                gem_ok = False     # don't keep trying (quota / billing)
        if img is None and acc and tok:
            try:
                img = _cloudflare(acc, tok, prompt, int(h[:6], 16))
            except Exception as e:
                log(f"NOTE: Cloudflare thumbnail nahi bana ({str(e)[:120]})")
        if img is None:
            continue
        img = _fit(img)
        img.save(cp)
        out = finish(img, sp.get("text") or data.get("thumbnail_text") or "")
        name = "thumbnail.jpg" if letter == "A" else f"thumbnail_{letter}.jpg"
        p = os.path.join(folder, name)
        if os.path.exists(p):
            os.replace(p, os.path.join(folder, f"thumbnail_{letter}_drawn.jpg"))
        out.save(p, quality=93)
        T.phone_preview(out).save(os.path.join(folder, f"thumbnail_{letter}_phone.png"))
        made += 1
    if made:
        log(f"AI thumbnails: {made}/3 ban gaye (drawn wale bhi folder mein hain).")
    return made
