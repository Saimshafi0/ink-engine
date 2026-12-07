"""Scene check ("Director"): look at every shot before the video is made.

1) rules: things the engine can check itself (missing props, symbols on the ground, empty scenes...)
2) contact sheets: one small picture per shot with its line under it (for you, and for Gemini vision)
3) Gemini director (optional): Gemini looks at the sheets, says which shots don't match their line,
   and gives a fixed shot JSON that the engine applies.
"""
import os, re, json, io, base64, textwrap
from PIL import Image, ImageDraw
from . import shots as S, draw as D, render as R, script as SC

TW, TH = 480, 270


def keyframe(shot, W=TW, H=TH):
    """What the shot looks like once everything has appeared."""
    src = R.ShotSource(shot, W, H, seed=3, timing=None)
    st = R.frame_states(shot, 2, None, 3)
    img = src.compose(src.get(*st[0]), 60)
    return img.convert("RGB").resize((W, H), Image.LANCZOS)


def sheets(data, out_dir, per=12, cols=3):
    """Numbered contact sheets: picture + its spoken line. Returns list of (path, [shot numbers])."""
    os.makedirs(out_dir, exist_ok=True)
    flat = [(si, k, sh) for si, sc in enumerate(data["scenes"]) for k, sh in enumerate(sc["shots"])]
    texts = []
    for sc in data["scenes"]:
        texts += SC.shot_texts(sc)
    out = []
    f = D.font("oswald", 17, "Medium")
    fh = D.font("oswald", 22, "Bold")
    for b in range(0, len(flat), per):
        chunk = flat[b:b + per]
        rows = (len(chunk) + cols - 1) // cols
        cell_h = TH + 78
        sheet = Image.new("RGB", (cols * (TW + 12) + 12, rows * (cell_h + 12) + 12), (40, 40, 44))
        d = ImageDraw.Draw(sheet)
        nums = []
        for i, (si, k, sh) in enumerate(chunk):
            n = b + i + 1
            nums.append(n)
            x = 12 + (i % cols) * (TW + 12)
            y = 12 + (i // cols) * (cell_h + 12)
            try:
                im = keyframe(sh)
            except Exception as e:
                im = Image.new("RGB", (TW, TH), (255, 200, 200))
                ImageDraw.Draw(im).text((10, 10), f"ERROR {e}"[:60], fill=(0, 0, 0))
            sheet.paste(im, (x, y))
            d.rectangle([x, y + TH, x + TW, y + cell_h], fill=(255, 255, 255))
            d.rectangle([x, y, x + 46, y + 30], fill=(220, 40, 40))
            d.text((x + 23, y + 15), str(n), font=fh, fill=(255, 255, 255), anchor="mm")
            line = texts[b + i] if b + i < len(texts) else sh.get("say", "")
            for j, l in enumerate(textwrap.wrap(f"[{sh.get('type')}] {line}", 52)[:3]):
                d.text((x + 6, y + TH + 4 + j * 23), l, font=f, fill=(20, 20, 20))
        p = os.path.join(out_dir, f"sheet_{b // per + 1:02d}.jpg")
        sheet.save(p, quality=85)
        out.append((p, nums))
    return out


# ------------------------------------------------------------------ rules
WORD = re.compile(r"[A-Za-z][A-Za-z\-']+")
HOMONYMS = set("ring bat seal pen club bank spring watch match nail ruler pitcher fan iron tie bow bark letter "
               "pee urine glass cup jar water".split())


def lint(data):
    """Problems the engine can see without AI. Returns list of (shot_no, message). Also fixes what it safely can."""
    from .anyprop import known, exact, ABSTRACT
    issues = []
    n = 0
    for sc in data["scenes"]:
        for sh in sc["shots"]:
            n += 1
            t = S.norm_type(sh.get("type"))
            say = sh.get("say", "")
            if t == "draw":
                ppl = sh.get("people") if isinstance(sh.get("people"), list) else []
                props = sh.get("props") if isinstance(sh.get("props"), list) else []
                if not ppl and not props:
                    issues.append((n, "khaali scene: koi banda ya cheez nahi"))
                    nouns = [exact(w) for w in WORD.findall(say)]
                    nouns = [x for x in nouns if x][:2]
                    if nouns:
                        sh["props"] = nouns
                    else:
                        sh["people"] = [{"pose": "explain", "face": "neutral"}]
                for p in props:
                    if not known(p):
                        issues.append((n, f"prop '{p}' ki tasveer nahi"))
                # the line names a thing that is not on screen -> add it
                shown = " ".join([str(p) for p in props] + [str(x.get("hold", "")) for x in ppl if isinstance(x, dict)]).lower()
                said = [w.lower() for w in WORD.findall(say)]
                said = [D.prop_name(w) for w in said if D.prop_name(w) and w not in ABSTRACT]
                held = " ".join(R.prop_words(x.get("hold")) for x in ppl if isinstance(x, dict) and x.get("hold"))
                said = [x for x in said if x not in shown and x not in ("person", "people", "doctor", "king")
                        and R.match_time(R.prop_words(x), [(R._norm_word(w), 0) for w in held.replace("_", " ").split()]) is None]
                said = [x for x in said if x not in HOMONYMS]
                if data.get("style") == "witness":
                    said = []                 # story scripts choose their own props; don't add extra ones
                if said and not props and not any(R.match_time(R.prop_words(p), [(R._norm_word(w), 0) for w in say.split()])
                                                        is not None for p in props):
                    sh.setdefault("props", []).append(said[0])
                    issues.append((n, f"line mein '{said[0]}' hai, screen par nahi tha -> add kiya"))
            if t == "me" and len((sh.get("text") or "")) > 28:
                sh["text"] = " ".join(sh["text"].split()[:4])
                issues.append((n, "narrator text bohat lamba tha -> chhota kiya"))
    return issues


# ------------------------------------------------------------------ Gemini director
DIRECTOR = """You are the art director of a stick-figure history YouTube channel. Each numbered picture below is one shot
of the video; under it is the line the narrator says while it is on screen.
For EVERY shot decide: does the picture clearly show what the line says, and does anything look off
(wrong object, object that makes no sense, two suns, empty frame, overlapping things, wrong era, unreadable text,
a person that should be a woman but isn't, a symbol lying on the ground)?
Only report shots that are really off. For each, give a FIXED shot in this JSON format (same "say"!):
{SHOT_DOC}
Return ONLY JSON: {{"fixes": [{{"n": 12, "problem": "short reason", "shot": {{...full fixed shot...}}}}]}}
The current shot JSON for these numbers is:
{CURRENT}"""


def director(data, key, work_dir, log=print, max_calls=40):
    """Gemini looks at contact sheets and fixes bad shots. Returns number of fixed shots."""
    from . import gemini as G, prompts as PR
    sh_list = [sh for sc in data["scenes"] for sh in sc["shots"]]
    fixed = 0
    calls = 0
    for path, nums in sheets(data, work_dir):
        if calls >= max_calls:
            break
        cur = {n: sh_list[n - 1] for n in nums}
        prompt = DIRECTOR.format(SHOT_DOC=PR.SHOT_DOC, CURRENT=json.dumps(cur, ensure_ascii=False)[:20000])
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        try:
            txt = G.generate_with_image(key, prompt, b64, "image/jpeg")
            calls += 1
            js = SC.parse_json_text(txt)
        except G.QuotaError as e:
            log(f"NOTE: Director ruk gaya (Gemini limit): {str(e)[:100]}")
            break
        except Exception as e:
            log(f"NOTE: Director sheet skip: {str(e)[:120]}")
            continue
        for fx in (js.get("fixes") or []) if isinstance(js, dict) else []:
            try:
                n = int(fx.get("n"))
                new = fx.get("shot")
                if n not in nums or not (1 <= n <= len(sh_list)) or not isinstance(new, dict):
                    continue
                old = sh_list[n - 1]
                new["say"] = old.get("say", new.get("say", ""))
                new["type"] = S.norm_type(new.get("type") or old.get("type"))
                old.clear()
                old.update(new)
                fixed += 1
                log(f"Director: shot {n} theek kiya ({str(fx.get('problem', ''))[:80]})")
            except Exception:
                continue
    return fixed
