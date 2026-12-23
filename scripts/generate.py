#!/usr/bin/env python3
"""Make today's lesson.

1. Find today's trending papers in your field (Hugging Face daily papers + arXiv categories).
2. Pick one (most upvoted, or the most educational one chosen by Gemini).
3. Download its full text from arXiv.
4. Gemini pass 1: study notes with exact numbers and quotes, building blocks, models used.
5. Gemini pass 2: foundations, the textbook concepts underneath the paper, taught from the basics.
   Concepts already in the concept library (concepts/index.json) get a short recap instead.
6. Gemini pass 3: a concept-first lesson as JSON, checked and repaired once if needed, then reviewed.
7. Remove any chart number that can't be found in the paper text.
8. Optionally, Gemini writes a small interactive demo, tested in a real browser.
9. Render lessons/<date>-<slug>/index.html, add it to lessons/index.json, and log every new
   foundation in the concept library.

Usage:
  python scripts/generate.py                 # the daily run (needs GEMINI_API_KEY)
  LESSON_LLM=claude python scripts/generate.py   # the same run, written by Claude through the
                                                 # logged-in `claude` CLI (no API key needed)
  python scripts/generate.py --dry-run       # only show which paper would be picked
  python scripts/generate.py --render tests/sample_lesson.json --out /tmp/x   # render a saved lesson JSON
"""
import argparse, datetime as dt, html, json, os, pathlib, re, shutil, subprocess, sys, time
import xml.etree.ElementTree as ET

import requests, yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import prompts  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
LESSONS = ROOT / "lessons"
MANIFEST = LESSONS / "index.json"
TEMPLATE = ROOT / "template" / "lesson.html"
LIBRARY = ROOT / "concepts" / "index.json"
UA = {"User-Agent": "paper-lessons/1.0 (personal study site)"}
NS = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- papers

def hf_trending(limit=100):
    r = requests.get("https://huggingface.co/api/daily_papers", params={"limit": limit}, headers=UA, timeout=30)
    r.raise_for_status()
    out = []
    for item in r.json():
        p = item.get("paper") or {}
        if p.get("id"):
            out.append({"id": p["id"], "upvotes": p.get("upvotes", 0) or 0})
    return out


def arxiv_query(params):
    for attempt in range(6):
        try:
            r = requests.get("https://export.arxiv.org/api/query", params=params, headers=UA, timeout=60)
        except requests.RequestException as e:
            if attempt == 5:
                raise
            log("arXiv connection problem; retrying:", e)
            time.sleep(15 * (attempt + 1))
            continue
        if r.status_code == 200 or attempt == 5:
            break
        # 429 (rate limited) or 5xx: arXiv asks clients to back off; honour Retry-After if given
        wait = r.headers.get("Retry-After", "")
        wait = int(wait) if wait.isdigit() else 15 * (attempt + 1)
        log(f"arXiv answered {r.status_code}; retrying in {wait}s")
        time.sleep(min(wait, 120))
    r.raise_for_status()
    out = {}
    for e in ET.fromstring(r.content).findall("a:entry", NS):
        aid = re.sub(r"v\d+$", "", e.find("a:id", NS).text.rsplit("/abs/", 1)[-1])
        out[aid] = {
            "id": aid,
            "title": " ".join(e.find("a:title", NS).text.split()),
            "abstract": " ".join(e.find("a:summary", NS).text.split()),
            "categories": [c.get("term") for c in e.findall("a:category", NS)],
            "authors": [a.find("a:name", NS).text for a in e.findall("a:author", NS)],
        }
    return out


def arxiv_meta(ids):
    meta = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        meta.update(arxiv_query({"id_list": ",".join(chunk), "max_results": len(chunk)}))
        time.sleep(3)  # arXiv asks for a pause between API calls
    return meta


# Semantic Scholar's names for the venues config.yml lists by short name.
VENUES = {
    "CVPR": "Computer Vision and Pattern Recognition",
    "ICCV": "IEEE International Conference on Computer Vision",
    "ECCV": "European Conference on Computer Vision",
    "NeurIPS": "Neural Information Processing Systems",
    "ICLR": "International Conference on Learning Representations",
    "WACV": "IEEE Workshop/Winter Conference on Applications of Computer Vision",
    "TPAMI": "IEEE Transactions on Pattern Analysis and Machine Intelligence",
}


def s2_top_cited(venue, since, limit=40):
    """The most cited papers from one venue since a year, with arXiv ids, from Semantic Scholar."""
    params = {"venue": VENUES.get(venue, venue), "year": f"{since}-", "sort": "citationCount:desc",
              "fields": "title,venue,year,citationCount,externalIds"}
    for attempt in range(4):
        r = requests.get("https://api.semanticscholar.org/graph/v1/paper/search/bulk", params=params, headers=UA, timeout=60)
        if r.status_code != 429:
            break
        time.sleep(10 * (attempt + 1))  # the free pool is shared and often busy
    r.raise_for_status()
    out = []
    for p in r.json().get("data") or []:
        aid = (p.get("externalIds") or {}).get("ArXiv")
        if aid:
            out.append({"id": aid, "venue": venue, "citations": p.get("citationCount") or 0})
        if len(out) >= limit:
            break
    return out


def venue_candidates(cfg, done_ids):
    """Highly cited papers in the field from the configured venues, taking turns between venues."""
    venues, want = cfg.get("venues") or [], cfg.get("venue_candidates", 6)
    if not venues or want <= 0:
        return []
    since = dt.date.today().year - cfg.get("venue_years", 3) + 1
    k = dt.date.today().toordinal() % len(venues)
    venues = venues[k:] + venues[:k]   # a different venue goes first each day, so all get a turn
    lists = []
    for v in venues:
        try:
            lists.append([p for p in s2_top_cited(v, since) if p["id"] not in done_ids])
        except Exception as e:
            log(f"Semantic Scholar failed for {v}:", e)
        time.sleep(1)
    found = [p for l in lists for p in l]
    try:
        meta = arxiv_meta(list(dict.fromkeys(p["id"] for p in found))) if found else {}
    except Exception as e:  # venue papers are extras: carry on with the trending ones
        log("arXiv details for venue papers failed:", e)
        meta = {}
    cats = set(cfg["arxiv_categories"])
    lists = [[dict(meta[p["id"]], upvotes=0, venue=p["venue"], citations=p["citations"]) for p in l
              if p["id"] in meta and cats & set(meta[p["id"]]["categories"])] for l in lists]
    out, seen = [], set()
    for row in range(max(map(len, lists), default=0)):   # round robin: each venue's best, then next best...
        for l in lists:
            if row < len(l) and l[row]["id"] not in seen and len(out) < want:
                out.append(l[row]); seen.add(l[row]["id"])
    return out


def candidates(cfg, done_ids):
    """Today's pool: trending papers in the field plus highly cited papers from top venues."""
    cats = set(cfg["arxiv_categories"])
    try:
        trending = [p for p in hf_trending() if p["id"] not in done_ids and p["upvotes"] >= cfg.get("min_upvotes", 0)]
    except Exception as e:  # Hugging Face down: fall back to newest arXiv papers
        log("Hugging Face list failed:", e)
        trending = []
    meta = arxiv_meta([p["id"] for p in trending]) if trending else {}
    out = [dict(meta[p["id"]], upvotes=p["upvotes"]) for p in trending
           if p["id"] in meta and cats & set(meta[p["id"]]["categories"])]
    out.sort(key=lambda p: -p["upvotes"])
    out = out[: cfg.get("candidates", 6)]
    ids = {p["id"] for p in out}
    out += [p for p in venue_candidates(cfg, done_ids) if p["id"] not in ids]
    if not out:
        log("No trending or venue paper in the field; using the newest arXiv papers instead.")
        q = " OR ".join(f"cat:{c}" for c in cats)
        latest = arxiv_query({"search_query": q, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 20})
        out = [dict(p, upvotes=0) for p in latest.values() if p["id"] not in done_ids]
    return out


def source_label(p):
    if p.get("venue"):
        return f"{p['venue']}, {p.get('citations', 0)} citations"
    return f"trending, {p.get('upvotes', 0)} upvotes" if p.get("upvotes") else "new on arXiv"


def pick(cfg, cands):
    if not cands:
        return None, "no candidates"
    if cfg.get("selection") != "educational" or len(cands) == 1 or not has_llm(cfg):
        return cands[0], "most upvoted"
    top = cands
    listing = "\n\n".join(f"[{p['id']}] {p['title']} ({source_label(p)})\n{p['abstract'][:1200]}" for p in top)
    try:
        ans = gemini(cfg, prompts.PICK.format(field=cfg["field_name"], profile=cfg["learner_profile"],
                                              level=cfg["level"], papers=listing))
        chosen = next((p for p in top if p["id"] == str(ans.get("arxiv_id", "")).strip()), None)
        if chosen:
            return chosen, ans.get("reason", "")
    except Exception as e:
        log("Pick step failed, using most upvoted:", e)
    return cands[0], "most upvoted"


def html_to_text(t):
    t = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", t)
    t = re.sub(r'(?s)<math[^>]*alttext="([^"]*)".*?</math>', lambda m: " $" + html.unescape(m.group(1)) + "$ ", t)
    t = re.sub(r"(?s)<(h[1-6])[^>]*>", "\n\n## ", t)
    t = re.sub(r"(?s)</?(p|div|tr|li|figcaption|table)[^>]*>", "\n", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    m = re.search(r"\n## *Abstract", t)
    if m:
        t = t[m.start():]
    m = re.search(r"\n## *(References|Bibliography)\b", t)
    if m:
        t = t[: m.start()]
    return t.strip()


def full_text(paper, max_chars):
    try:
        r = requests.get(f"https://arxiv.org/html/{paper['id']}", headers=UA, timeout=90)
        if r.status_code == 200 and "ltx_" in r.text:
            text = html_to_text(r.text)
            if len(text) > 5000:
                return text[:max_chars], "full text"
    except Exception as e:
        log("Full text failed:", e)
    log("No HTML full text on arXiv; teaching from the abstract only.")
    return paper["abstract"], "abstract only"


# ---------------------------------------------------------------- Gemini

USED_MODELS = []  # every model that actually answered, for the lesson footer


_EXTRA_MODELS = None


def available_flash_models():
    """Flash text models this key can use, newest first, as extra fallbacks when the configured ones are
    overloaded (each model has its own capacity). Listing models does not use the generation quota."""
    global _EXTRA_MODELS
    if _EXTRA_MODELS is None:
        _EXTRA_MODELS = []
        try:
            r = requests.get("https://generativelanguage.googleapis.com/v1beta/models", params={"pageSize": 200},
                             headers={"x-goog-api-key": os.environ.get("GEMINI_API_KEY", "")}, timeout=30)
            r.raise_for_status()
            names = [m["name"].split("/", 1)[-1] for m in r.json().get("models", [])
                     if "generateContent" in m.get("supportedGenerationMethods", [])]
            skip = re.compile(r"image|tts|audio|live|embed|thinking|exp|robotics|computer|8b|-00\d")
            ok = [n for n in names if "flash" in n and not skip.search(n)]
            ver = lambda n: [float(x) for x in re.findall(r"\d+(?:\.\d+)?", n)[:1]] or [0.0]
            _EXTRA_MODELS = sorted(ok, key=lambda n: (ver(n), "lite" not in n), reverse=True)
            log("Other Gemini models available as fallbacks: " + (", ".join(_EXTRA_MODELS) or "none"))
        except Exception as e:
            log("Could not list Gemini models:", e)
    return _EXTRA_MODELS


def models(cfg):
    m = cfg.get("gemini_models") or [cfg.get("gemini_model", "gemini-flash-latest")]
    m = [m] if isinstance(m, str) else list(m)
    if cfg.get("auto_fallback_models", True) and os.environ.get("GEMINI_API_KEY") not in (None, "", "test"):
        m += [x for x in available_flash_models() if x not in m]
    return m


def as_object(obj, key=None):
    """Models sometimes answer with a bare list instead of the object the prompt asked for."""
    if isinstance(obj, dict):
        return obj
    if isinstance(obj, list):
        if key:
            return {key: obj}
        if len(obj) == 1 and isinstance(obj[0], dict):
            return obj[0]
    return None


def backend(cfg):
    """Which model writes the lesson: "gemini" (the API, needs GEMINI_API_KEY) or "claude" (the logged-in
    `claude` CLI, used by the scheduled Claude run). The LESSON_LLM environment variable wins over config.yml."""
    return (os.environ.get("LESSON_LLM") or cfg.get("llm") or "gemini").strip().lower()


def has_llm(cfg):
    return backend(cfg) == "claude" or bool(os.environ.get("GEMINI_API_KEY"))


CLAUDE_SYSTEM = ("You write study material for a learner. Follow the user's instructions exactly. "
                 "When asked for JSON, answer with only the JSON value: no code fences, no text before or after it.")


def parse_json_answer(text, key):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return as_object(json.loads(text), key)
    except json.JSONDecodeError:
        start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
        if start < 0:
            return None
        try:
            return as_object(json.JSONDecoder().raw_decode(text[start:])[0], key)
        except json.JSONDecodeError:
            return None


def claude(cfg, prompt, json_mode=True, key=None):
    """Call Claude through the `claude` CLI in headless mode, with no tools and no project settings, so it only
    answers the prompt. Uses whatever login the CLI has (a Claude plan in the scheduled session)."""
    model = cfg.get("claude_model") or "sonnet"
    cmd = ["claude", "-p", "--model", model, "--tools", "", "--system-prompt", CLAUDE_SYSTEM,
           "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "", "--output-format", "json"]
    if cfg.get("claude_fallback_model"):
        cmd += ["--fallback-model", cfg["claude_fallback_model"]]
    if json_mode:
        prompt += "\n\nAnswer with only the JSON value."
    last = None
    for attempt in range(4):
        try:
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=1800,
                               cwd=os.environ.get("TMPDIR", "/tmp"))
        except subprocess.TimeoutExpired:
            last = "timed out"
            log("Claude timed out; retrying")
            continue
        try:
            data = json.loads(r.stdout)
        except json.JSONDecodeError:
            last = f"exit {r.returncode}: {(r.stderr or r.stdout)[:300]}"
            log(f"Claude call failed ({last}); retrying in {30 * (attempt + 1)}s")
            time.sleep(30 * (attempt + 1))
            continue
        if data.get("is_error"):
            last = str(data.get("result"))[:300]
            log(f"Claude returned an error ({last}); retrying in {60 * (attempt + 1)}s")
            time.sleep(60 * (attempt + 1))
            continue
        for m in data.get("modelUsage") or {model: 1}:
            if m not in USED_MODELS:
                USED_MODELS.append(m)
        text = data.get("result") or ""
        if not json_mode:
            return text
        obj = parse_json_answer(text, key)
        if obj is not None:
            return obj
        last = f"broken or wrongly shaped JSON: {text[:200]}"
        log("Claude returned " + last + "; asking again")
    raise RuntimeError(f"Claude kept failing: {last}")


def model_label(cfg):
    if backend(cfg) == "claude":
        return "Claude (" + ", ".join(USED_MODELS or [cfg.get("claude_model") or "sonnet"]) + ")"
    return "Gemini (" + ", ".join(USED_MODELS or models(cfg)) + ")"


def gemini(cfg, prompt, json_mode=True, temperature=0.4, key=None):
    """Ask the configured model (see backend()). With Claude this goes to claude(); the rest is the Gemini API.
    Call Gemini. JSON answers always come back as an object: a bare list is wrapped as {key: list}
    (or unwrapped if it holds a single object), and any other shape counts as a failed try. If a model is busy (429/5xx), retry briefly, then move on to the next model in
    config.yml's gemini_models list. After a full round, wait longer and try the whole list again."""
    if backend(cfg) == "claude":
        return claude(cfg, prompt, json_mode=json_mode, key=key)
    key = os.environ["GEMINI_API_KEY"]
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature}}
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    last = None
    for rnd in range(4):
        for model in models(cfg):
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            for attempt in range(2):
                try:
                    r = requests.post(url, headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                                      json=body, timeout=600)
                except requests.RequestException as e:
                    last = f"{model}: {e}"
                    log(f"{model} connection problem; retrying")
                    time.sleep(10)
                    continue
                if r.status_code in (429, 500, 502, 503, 504):
                    last = f"{model} {r.status_code}: {r.text[:200]}"
                    if attempt == 0:
                        log(f"{model} busy ({r.status_code}); retrying in 15s")
                        time.sleep(15)
                    continue
                if r.status_code in (400, 403, 404) and "model" in r.text.lower() and attempt == 0:
                    last = f"{model} {r.status_code}: {r.text[:200]}"
                    log(f"{model} is not available to this key ({r.status_code}); skipping it")
                    break
                if r.status_code != 200:
                    raise RuntimeError(f"Gemini error from {model} {r.status_code}: {r.text[:500]}")
                data = r.json()
                try:
                    parts = data["candidates"][0]["content"]["parts"]
                except (KeyError, IndexError):
                    last = f"{model} returned no text: {json.dumps(data)[:300]}"
                    continue
                text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                if model not in USED_MODELS:
                    USED_MODELS.append(model)
                if not json_mode:
                    return text
                text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
                try:
                    obj = as_object(json.loads(text), key)
                except json.JSONDecodeError as e:
                    last = f"{model} returned broken JSON: {e}"
                    continue
                if obj is None:
                    last = f"{model} returned JSON of the wrong shape: {text[:200]}"
                    continue
                return obj
            log(f"{model} unavailable; trying the next model")
        if rnd == 3:
            break
        wait = 90 * (rnd + 1)
        log(f"All models busy; waiting {wait}s before another round")
        time.sleep(wait)
    raise RuntimeError(f"Gemini kept failing: {last}")


# ---------------------------------------------------------------- checks

def check_lesson(L):
    err = []
    def opts_ok(o, where):
        if not isinstance(o, dict):
            err.append(f"{where} is missing"); return
        ops = o.get("options")
        if not isinstance(ops, list) or len(ops) < 2:
            err.append(f"{where}.options needs 2+ options")
        elif not isinstance(o.get("answer"), int) or not 0 <= o["answer"] < len(ops):
            err.append(f"{where}.answer must be a valid 0-based index")
    for k in ("title", "subtitle", "intro", "ideas", "quiz", "glossary"):
        if not L.get(k):
            err.append(f"'{k}' is missing or empty")
    ideas = L.get("ideas") or []
    if not 2 <= len(ideas) <= 5:
        err.append("need 3-4 ideas")
    for i, d in enumerate(ideas):
        if not d.get("name") or not d.get("body"):
            err.append(f"ideas[{i}] needs name and body")
        opts_ok(d.get("check"), f"ideas[{i}].check")
    for i, q in enumerate(L.get("quiz") or []):
        if not q.get("question"):
            err.append(f"quiz[{i}].question missing")
        opts_ok(q, f"quiz[{i}]")
    for i, f in enumerate(L.get("foundations") or []):
        if not f.get("id") or not f.get("name"):
            err.append(f"foundations[{i}] needs id and name")
        elif f.get("known"):
            if not f.get("recap"):
                err.append(f"foundations[{i}] (known) needs a recap")
        else:
            for k in ("explain", "how_it_works", "how_trained", "example"):
                if not f.get(k):
                    err.append(f"foundations[{i}].{k} is missing")
            opts_ok(f.get("check"), f"foundations[{i}].check")
    if L.get("insight"):
        opts_ok(L["insight"], "insight")
    for i, g in enumerate(L.get("glossary") or []):
        if not g.get("term") or not g.get("meaning"):
            err.append(f"glossary[{i}] needs term and meaning")
    return err


def foundations_list(ans):
    """The foundations list from a model's answer, whatever key it used; more than 7 are cut to 7
    (they come in teaching order, so the last ones are the least basic)."""
    F = ans.get("foundations")
    if F is None:
        F = next((v for v in ans.values() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)), None)
    if isinstance(F, dict):
        F = [dict(v, name=v.get("name", k)) if isinstance(v, dict) else v for k, v in F.items()]
    if isinstance(F, list):
        F = [f for f in F if isinstance(f, dict)][:7]
    return F


def check_foundations(F):
    if not isinstance(F, list) or not 2 <= len(F) <= 7 or not all(isinstance(f, dict) for f in F):
        n = len(F) if isinstance(F, list) else type(F).__name__
        return [f"need 3-7 foundations (got {n})"]
    return [e for e in check_lesson({"foundations": F}) if e.startswith("foundations")]


def tidy_quiz(L):
    """Keep concept and apply questions, at most one 'result' question, and drop detail questions."""
    keep, results, dropped = [], 0, 0
    for q in L.get("quiz") or []:
        kind = str(q.get("kind", "concept")).lower()
        if kind == "result" and results == 0:
            results += 1
        elif kind not in ("concept", "apply"):
            dropped += 1
            continue
        keep.append(q)
    if len(keep) >= 4:
        L["quiz"] = keep
        return dropped
    return 0


def number_variants(v):
    try:
        f = float(str(v).replace(",", ""))
    except ValueError:
        return {str(v)}
    out = {str(v)}
    for d in range(0, 4):  # same value written with different decimals (78.2 / 78.20), never rounded
        s = f"{f:.{d}f}"
        if abs(float(s) - f) < 1e-9:
            out.add(s)
            if f >= 1000:
                out.add(f"{f:,.{d}f}")
    return out


def found_in(text, v):
    flat = text.replace("{,}", ",").replace("\\,", "")
    for s in number_variants(v):
        if re.search(r"(?<![\d.])" + re.escape(s) + r"(?![\d])", flat):
            return True
    return False


def ground_numbers(L, text):
    """Drop any bar whose number is not in the paper. Returns how many were removed."""
    removed = 0
    for key in ("results",):
        if L.get(key) and isinstance(L[key].get("bars"), list):
            keep = [b for b in L[key]["bars"] if found_in(text, b.get("value"))]
            removed += len(L[key]["bars"]) - len(keep)
            L[key]["bars"] = keep
            if len(keep) < 2:
                L[key] = None
    ev = (L.get("insight") or {}).get("evidence")
    if ev and isinstance(ev.get("bars"), list):
        keep = [b for b in ev["bars"] if found_in(text, b.get("value"))]
        removed += len(ev["bars"]) - len(keep)
        ev["bars"] = keep
        if not keep:
            L["insight"]["evidence"] = None
    return removed


def browser_check(paths, kind):
    """Open pages in headless Chromium; returns {path: [problems]}."""
    cmd = ["node", str(ROOT / "scripts" / "check_pages.cjs"), kind, *map(str, paths)]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {str(x): [f"checker failed: {p.stderr[-500:]}"] for x in paths}


# ---------------------------------------------------------------- render

def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return "-".join(s.split("-")[:6]) or "lesson"


def render(L, out_dir, lib=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    lib = load_library() if lib is None else lib
    for f in L.get("foundations") or []:   # each basic's visualization lives in the concept library
        c = find_concept(lib, f)
        if c and c.get("demo") and (ROOT / "concepts" / c["demo"]).exists():
            f["concept_demo"] = {"file": "../../concepts/" + c["demo"], "caption": c.get("demo_caption", "")}
        else:
            f.pop("concept_demo", None)
        if c and c.get("videos"):
            f["videos"] = c["videos"]
        else:
            f.pop("videos", None)
    data = json.dumps(L, ensure_ascii=False, indent=1).replace("</", "<\\/")
    page = TEMPLATE.read_text().replace("__TITLE__", html.escape(L["title"])).replace("__DATA__", data)
    (out_dir / "index.html").write_text(page)
    (out_dir / "lesson.json").write_text(json.dumps(L, ensure_ascii=False, indent=1))


# ---------------------------------------------------------------- concept library
# concepts/index.json logs every foundation ever taught, in full, with the lessons that used it.
# Later lessons recap a known concept and link to it instead of teaching it again.

CONCEPT_FIELDS = ("id", "name", "level", "one_liner", "prereqs", "explain", "how_it_works", "how_trained",
                  "example", "analogy", "check", "demo_pitch", "demo", "demo_caption",
                  "videos", "videos_checked")
CONCEPT_DEMOS = ROOT / "concepts" / "demos"


def load_library():
    return json.loads(LIBRARY.read_text()) if LIBRARY.exists() else []


def save_library(lib):
    LIBRARY.parent.mkdir(parents=True, exist_ok=True)
    lib.sort(key=lambda c: c["name"].lower())
    LIBRARY.write_text(json.dumps(lib, ensure_ascii=False, indent=1) + "\n")


def concept_key(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def find_concept(lib, f):
    keys = {concept_key(f.get("id", "")), concept_key(f.get("name", ""))} - {""}
    return next((c for c in lib if {concept_key(c["id"]), concept_key(c["name"])} & keys), None)


def known_concepts_text(lib):
    return "\n".join(f"{c['id']}: {c['name']} — {c.get('one_liner', '')}" for c in lib) or "(none yet)"


def link_known(F, lib):
    """Give each 'known' foundation the library's id and full entry, so the lesson can show it."""
    if not isinstance(F, list) or not all(isinstance(f, dict) for f in F):
        return F
    for f in F:
        f["id"] = concept_key(f.get("id") or f.get("name"))
        f["how_it_works"] = [s if isinstance(s, dict) else {"step": "", "detail": str(s)}
                             for s in f.get("how_it_works") or []]
        if not f["how_it_works"]:
            del f["how_it_works"]
        c = find_concept(lib, f)
        if f.get("known") and c:
            f["id"], f["name"] = c["id"], c["name"]
            f["full"] = {k: c[k] for k in CONCEPT_FIELDS if k in c}
        elif f.get("known"):
            f["known"] = False   # not really in the library: check_lesson will ask for the full entry
        elif c:
            f["id"] = c["id"]
    return F


def log_concepts(L, lib):
    """Add this lesson's foundations to the library, or note that this lesson used them again."""
    new = 0
    for f in L.get("foundations") or []:
        c = find_concept(lib, f)
        if not c:
            if f.get("known"):
                continue
            c = {k: f[k] for k in CONCEPT_FIELDS if k in f}
            c.update(first_seen=L["slug"], lessons=[])
            lib.append(c)
            new += 1
        c["lessons"] = [u for u in c.get("lessons", []) if u["slug"] != L["slug"]] + [
            {"slug": L["slug"], "date": L["date"], "title": L["title"], "in_this_paper": f.get("in_this_paper", "")}]
    return new


def unlog_lesson(slug, lib):
    for c in lib:
        c["lessons"] = [u for u in c.get("lessons", []) if u["slug"] != slug]
    return [c for c in lib if c["lessons"]]


def manifest_entry(L):
    return {"slug": L["slug"], "date": L["date"], "path": f"lessons/{L['slug']}/", "title": L["title"],
            "subtitle": L.get("subtitle", ""), "paper_title": L["paper"]["title"], "arxiv_id": L["paper"]["arxiv_id"],
            "minutes": L.get("minutes"), "tags": L.get("tags", []), "model": L.get("model"),
            "glossary": L.get("glossary", []), "concepts": [f["id"] for f in L.get("foundations") or []]}


# ---------------------------------------------------------------- main

HEIGHT_REPORTER = """<script>(()=>{const s=()=>parent.postMessage({type:'demo-height',h:Math.ceil(document.documentElement.scrollHeight)},'*');
addEventListener('load',s);addEventListener('resize',s);new ResizeObserver(s).observe(document.documentElement);setTimeout(s,300)})();</script>"""


def add_height_reporter(code):
    """Let the lesson page size the demo frame to fit, so nothing is cut off."""
    i = code.lower().rfind("</body>")
    return code[:i] + HEIGHT_REPORTER + code[i:] if i >= 0 else code + HEIGHT_REPORTER


def concept_body(item):
    if item.get("body"):
        return item["body"]
    steps = [s if isinstance(s, str) else f"{s.get('step', '')}: {s.get('detail', '')}" for s in item.get("how_it_works") or []]
    return (item.get("explain") or []) + steps


def demo_style(cfg):
    """"rich" = the elaborate guided visualizations (the default when Claude writes them), "simple" = the short ones."""
    return (cfg.get("demo_style") or ("rich" if backend(cfg) == "claude" else "simple")).lower()


def as_text(v):
    if isinstance(v, dict):
        return " ".join(f"{k}: {as_text(x)}" for k, x in v.items())
    if isinstance(v, list):
        return " ".join(as_text(x) for x in v)
    return str(v or "")


def build_demo(cfg, name, headline, body, pitch, path, example=None, analogy=None):
    """Ask the model for an interactive demo and keep it only if it works in a real browser."""
    if demo_style(cfg) == "rich":
        prompt = prompts.DEMO_RICH.format(name=name, headline=headline, body=as_text(body), pitch=pitch,
                                          level=cfg["level"], example=as_text(example) or "(none given)",
                                          analogy=as_text(analogy) or "(none given)")
        if backend(cfg) == "claude" and cfg.get("claude_demo_model"):
            cfg = {**cfg, "claude_model": cfg["claude_demo_model"]}
    else:
        prompt = prompts.DEMO.format(name=name, headline=headline, body=" ".join(body), pitch=pitch, level=cfg["level"])
    path.parent.mkdir(parents=True, exist_ok=True)
    small_text_only = lambda ps: ps and all("smaller than 11px" in x for x in ps)
    for attempt in range(3):
        try:
            code = gemini(cfg, prompt, json_mode=False, temperature=0.5)
        except Exception as e:
            log(f"Demo generation failed ({name}):", e)
            return False
        m = re.search(r"```(?:html)?\s*(<!DOCTYPE.*?)```", code, re.S | re.I)
        code = m.group(1) if m else re.sub(r"^```(?:html)?\s*|\s*```$", "", code.strip())
        if not code.lstrip().lower().startswith("<!doctype html"):
            code = "<!DOCTYPE html>\n" + code
        path.write_text(add_height_reporter(code))
        problems = browser_check([path], "demo").get(str(path), ["no result"])
        if not problems:
            log(f"Demo for {name} passed the browser check.")
            return True
        log(f"Demo problems ({name}):", problems)
        if attempt == 2 and small_text_only(problems):
            log("Keeping the demo: it works, only some labels are small on phones.")
            return True
        prompt += "\n\nYour previous version had these problems; fix them:\n- " + "\n- ".join(problems) + \
                  "\n\nPrevious version:\n" + code[:60000]
    path.unlink(missing_ok=True)
    log(f"Demo for {name} dropped.")
    return False


def make_demo(cfg, L, out_dir):
    """One demo for the paper's own idea (the basics get theirs from the concept library)."""
    di = L.pop("demo_idea", None)
    if not cfg.get("demo") or not isinstance(di, dict) or not L.get("ideas"):
        return None
    i = di.get("index", di.get("idea", 0)) if di.get("where") != "foundation" else 0
    if not isinstance(i, int) or not 0 <= i < len(L["ideas"]):
        i = 0
    item = L["ideas"][i]
    if build_demo(cfg, item["name"], item.get("headline", ""), concept_body(item), di.get("pitch", ""), out_dir / "demo.html",
                  example=item.get("example") or item.get("worked_example"), analogy=item.get("analogy")):
        return {"where": "idea", "index": i, "file": "demo.html", "caption": di.get("pitch") or "Try it."}
    log("The lesson is published without an idea demo.")
    return None


GENERIC_PITCH = ("The single most illuminating interactive visualization of this concept: show its mechanism "
                 "step by step on a tiny example, and let the learner change the input and watch every step update.")


def needs_upgrade(cfg, c):
    """With rich visualizations on, an older simple one is remade (upgrade_demos per run, see config.yml)."""
    return demo_style(cfg) == "rich" and c.get("demo_style") != "rich"


def concept_demos(cfg, lib, first=(), limit=3):
    """Give library concepts their own visualization, today's lesson's first. Returns the ids that got one."""
    if not cfg.get("demo") or limit <= 0:
        return []
    order = [c for i in first for c in lib if c["id"] == i] + [c for c in lib if c["id"] not in first]
    made, tries = [], 0
    for c in order:
        if len(made) >= limit or tries >= limit + 2:   # don't spend the day's quota on demos that keep failing
            break
        if c.get("demo") and (ROOT / "concepts" / c["demo"]).exists() and not needs_upgrade(cfg, c):
            continue
        if not c.get("explain"):
            continue
        rel, tries = f"demos/{c['id']}.html", tries + 1
        target = ROOT / "concepts" / rel
        old = target.read_bytes() if target.exists() else None
        if build_demo(cfg, c["name"], c.get("one_liner", ""), concept_body(c), c.get("demo_pitch") or GENERIC_PITCH,
                      target, example=c.get("example"), analogy=c.get("analogy")):
            c["demo"], c["demo_caption"] = rel, c.get("demo_pitch") or "Try it: change the controls and watch each step."
            c["demo_style"] = demo_style(cfg)
            made.append(c["id"])
        elif old is not None:   # the new one failed its checks: keep the old visualization
            target.write_bytes(old)
            c["demo"], c["demo_style"] = rel, c.get("demo_style") or "simple"
    return made


# ---------------------------------------------------------------- videos
# Real YouTube search results (read from the public results page, no key needed); Gemini only chooses
# among them, so every link is a real video. Concept picks are saved in the library and reused.

YT_UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36",
         "Accept-Language": "en-US,en;q=0.9"}


def seconds(t):
    n = 0
    for part in str(t or "").split(":"):
        if not part.isdigit():
            return 0
        n = n * 60 + int(part)
    return n


def youtube_search(query, limit=8, min_s=120, max_s=5400):
    r = requests.get("https://www.youtube.com/results", params={"search_query": query, "hl": "en", "gl": "US"},
                     headers=YT_UA, cookies={"CONSENT": "YES+1"}, timeout=30)
    r.raise_for_status()
    m = re.search(r"var ytInitialData = (\{.*?\});</script>", r.text, re.S)
    if not m:
        return []
    found = []
    def walk(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                found.append(o["videoRenderer"])
                return
            for x in o.values():
                walk(x)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(json.loads(m.group(1)))
    out = []
    for v in found:
        text = lambda k: (v.get(k) or {}).get("simpleText") or "".join(x.get("text", "") for x in (v.get(k) or {}).get("runs", []))
        length = text("lengthText")
        if not v.get("videoId") or not min_s <= seconds(length) <= max_s:   # skips shorts, live streams, 10-hour courses
            continue
        out.append({"id": v["videoId"], "title": text("title"), "channel": text("ownerText"), "length": length,
                    "views": text("viewCountText"), "age": text("publishedTimeText")})
        if len(out) >= limit:
            break
    return out


def choose_videos(cfg, topics, per_topic=2):
    """topics: {key: (description, search results)}. Returns {key: [chosen videos with a 'why']}."""
    topics = {k: v for k, v in topics.items() if v[1]}
    if not topics:
        return {}
    listing = "\n\n".join(f"[{k}] {desc}\n" + "\n".join(
        f"  {i}. {r['title']} | {r['channel']} | {r['length']} | {r['views']} | {r['age']}" for i, r in enumerate(res))
        for k, (desc, res) in topics.items())
    ans = gemini(cfg, prompts.VIDEOS.format(field=cfg["field_name"], profile=cfg["learner_profile"],
                                            per_topic=per_topic, topics=listing), temperature=0.2, key="picks")
    out, keys = {}, {k.lower(): k for k in topics}
    for p in ans.get("picks") or []:
        if not isinstance(p, dict):
            continue
        k = keys.get(str(p.get("topic", "")).strip("[] ").lower()) or (next(iter(topics)) if len(topics) == 1 else None)
        if not k:
            continue
        res, seen = topics[k][1], set()
        for v in p.get("videos") or []:
            i = v.get("index") if isinstance(v, dict) else v
            try:
                i = int(str(i).strip())   # some models answer "0" instead of 0
            except ValueError:
                continue
            if 0 <= i < len(res) and i not in seen and len(seen) < per_topic:
                seen.add(i)
                out.setdefault(k, []).append({k2: res[i][k2] for k2 in ("id", "title", "channel", "length")}
                                             | {"why": str(v.get("why", "")) if isinstance(v, dict) else ""})
    log("Videos chosen: " + ", ".join(f"{k} {len(out.get(k, []))}" for k in topics))
    return out


def find_videos(cfg, lib, L=None, first=(), limit=8, recheck_days=30):
    """Pick videos for library concepts that have none yet (today's first), and for the lesson's paper.
    One Gemini call in all. Returns the number of concepts that got videos."""
    if not cfg.get("videos", True):
        return 0
    today = dt.date.today()
    def due(c):
        if c.get("videos"):
            return False
        try:
            return (today - dt.date.fromisoformat(c.get("videos_checked", ""))).days >= recheck_days
        except ValueError:
            return True
    order = [c for i in first for c in lib if c["id"] == i] + [c for c in lib if c["id"] not in first]
    todo = [c for c in order if due(c)][:limit]
    topics = {}
    for c in todo:
        try:
            topics[c["id"]] = (f"Concept: {c['name']} — {c.get('one_liner', '')}", youtube_search(f"{c['name']} explained"))
        except Exception as e:
            log(f"YouTube search failed for {c['name']}: {e}")
        time.sleep(1)
    if L is not None and "videos" not in L:
        try:
            topics["paper"] = (f"Paper: \"{L['paper']['title']}\" (talks or walkthroughs of this exact paper)",
                               youtube_search(L["paper"]["title"]))
        except Exception as e:
            log(f"YouTube search failed for the paper: {e}")
    try:
        picks = choose_videos(cfg, topics)
    except Exception as e:
        log("Choosing videos failed:", e)
        return 0
    for c in todo:
        if c["id"] in topics:
            c["videos_checked"] = today.isoformat()
            if picks.get(c["id"]):
                c["videos"] = picks[c["id"]]
    if L is not None and "paper" in topics:
        L["videos"] = picks.get("paper", [])
    return sum(1 for c in todo if picks.get(c["id"]))


def rerender_all(lib):
    for j in sorted(LESSONS.glob("*/lesson.json")):
        render(json.loads(j.read_text()), j.parent, lib)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--render", help="render a saved lesson JSON without calling Gemini")
    ap.add_argument("--out", help="output folder for --render")
    ap.add_argument("--date", help="lesson date, YYYY-MM-DD (default: today, UTC)")
    ap.add_argument("--paper", help="use this arXiv id instead of picking a trending paper")
    ap.add_argument("--replace", action="store_true", help="delete the lesson already made for this date and make it again")
    ap.add_argument("--concept-demos", type=int, metavar="N",
                    help="only make visualizations for up to N library concepts that lack one, then re-render lessons")
    a = ap.parse_args()
    cfg = yaml.safe_load((ROOT / "config.yml").read_text())
    if a.concept_demos is not None:   # library extras only: visualizations (up to N) and videos
        lib = load_library()
        made = concept_demos(cfg, lib, limit=a.concept_demos)
        log(f"Videos found for {find_videos(cfg, lib, limit=40)} concept(s).")
        for j in sorted(LESSONS.glob("*/lesson.json")):   # talks about each past paper
            L = json.loads(j.read_text())
            if not L.get("videos") and "paper" in L:
                L.pop("videos", None)
                find_videos(cfg, [], L)
                j.write_text(json.dumps(L, ensure_ascii=False, indent=1))
        save_library(lib)
        rerender_all(lib)
        log(f"Made {len(made)} concept visualization(s): {', '.join(made) or 'none'}")
        return

    if a.render:
        L = json.loads(pathlib.Path(a.render).read_text())
        out = pathlib.Path(a.out or (LESSONS / L["slug"]))
        render(L, out)
        print(out / "index.html")
        return

    manifest = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []
    today = a.date or dt.datetime.now(dt.timezone.utc).date().isoformat()
    lib = load_library()
    if a.replace and not a.dry_run:
        for e in [e for e in manifest if e["date"] == today]:
            log(f"Replacing {e['slug']}")
            shutil.rmtree(LESSONS / e["slug"], ignore_errors=True)
            lib = unlog_lesson(e["slug"], lib)
        save_library(lib)
        manifest = [e for e in manifest if e["date"] != today]
        MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    done_ids = {e.get("arxiv_id") for e in manifest}
    if any(e["date"] == today for e in manifest) and not a.dry_run:
        log(f"There is already a lesson for {today}; nothing to do.")
        return

    if a.paper:
        pid = re.sub(r"v\d+$", "", a.paper.strip().rsplit("/", 1)[-1])
        meta = arxiv_meta([pid])
        if pid not in meta:
            raise SystemExit(f"arXiv has no paper {pid}")
        votes = 0
        try:
            votes = next((p["upvotes"] for p in hf_trending() if p["id"] == pid), 0)
        except Exception:
            pass
        cands, paper, reason = [], dict(meta[pid], upvotes=votes), "chosen by hand"
    else:
        cands = candidates(cfg, done_ids)
        paper, reason = pick(cfg, cands)
    if not paper:
        log("No new paper found today.")
        return
    log(f"Picked {paper['id']} ({source_label(paper)}): {paper['title']} — {reason}")
    if a.dry_run:
        for p in cands:
            print(f"{source_label(p):<34}  {p['id']}  {p['title'][:80]}")
        return

    text, source = full_text(paper, cfg.get("max_paper_chars", 150000))
    log(f"Paper text: {len(text):,} characters ({source})")
    common = dict(title=paper["title"], arxiv_id=paper["id"])

    notes = gemini(cfg, prompts.EXTRACT.format(text=text, **common), temperature=0.2)
    log("Notes ready.")

    blocks = {k: notes.get(k) for k in ("core_idea", "underlying_concepts", "building_blocks", "models_used", "training")}
    found_prompt = prompts.FOUNDATIONS.format(profile=cfg["learner_profile"], field=cfg["field_name"], title=paper["title"],
                                              blocks=json.dumps(blocks, ensure_ascii=False, indent=1),
                                              known=known_concepts_text(lib))
    def ask_foundations(prompt, temperature):
        return link_known(foundations_list(gemini(cfg, prompt, temperature=temperature, key="foundations")), lib)
    F = ask_foundations(found_prompt, 0.4)
    errors = check_foundations(F)
    if errors:
        log("Fixing foundations:", errors)
        if isinstance(F, list) and len(F) >= 2:
            F = ask_foundations(prompts.FIX.format(errors="\n".join(errors), previous=json.dumps({"foundations": F}, ensure_ascii=False)), 0.2)
        else:   # nothing usable to fix: ask again from scratch
            F = ask_foundations(found_prompt, 0.6)
        errors = check_foundations(F)
        if errors:
            raise SystemExit("Foundations still invalid: " + "; ".join(errors) + " — got: " + json.dumps(F, ensure_ascii=False)[:600])
    log("Foundations: " + ", ".join(f["name"] + (" (recap)" if f.get("known") else "") for f in F))

    summary = "\n".join(f"- {f['name']}: {f.get('one_liner') or f.get('recap', '')}" for f in F)
    teach = prompts.TEACH.format(profile=cfg["learner_profile"], level=cfg["level"], field=cfg["field_name"], foundations=summary,
                                 notes=json.dumps(notes, ensure_ascii=False, indent=1), text=text[:60000], **common)
    L = gemini(cfg, teach, temperature=0.5)
    L["foundations"] = F
    errors = check_lesson(L)
    if errors:
        log("Fixing lesson:", errors)
        L = gemini(cfg, prompts.FIX.format(errors="\n".join(errors), previous=json.dumps(L, ensure_ascii=False)),
                   temperature=0.2)
        if [f.get("id") for f in L.get("foundations") or []] != [f["id"] for f in F]:
            L["foundations"] = F
        errors = check_lesson(L)
        if errors:
            raise SystemExit("Lesson still invalid: " + "; ".join(errors))

    try:
        reviewed = gemini(cfg, prompts.REVIEW.format(lesson=json.dumps(L, ensure_ascii=False)), temperature=0.2)
        reviewed["foundations"] = link_known(reviewed.get("foundations") or F, lib)
        if not check_lesson(reviewed) and [f["id"] for f in reviewed["foundations"]] == [f["id"] for f in F]:
            L = reviewed
            log("Review pass done.")
        else:
            log("Review pass returned an invalid lesson; keeping the original.")
    except Exception as e:
        log("Review pass failed; keeping the original:", e)

    dropped = tidy_quiz(L)
    if dropped:
        log(f"Removed {dropped} quiz question(s) about details rather than concepts.")
    removed = ground_numbers(L, text)
    L["tags"] = sorted({str(t).strip().lower() for t in L.get("tags") or [] if str(t).strip()})[:5]
    authors = paper["authors"]
    L.update({
        "date": today,
        "slug": f"{today}-{slugify(L['title'])}",
        "model": model_label(cfg),
        "paper": {"title": paper["title"], "arxiv_id": paper["id"], "url": f"https://arxiv.org/abs/{paper['id']}",
                  "upvotes": paper["upvotes"], "venue": paper.get("venue"), "citations": paper.get("citations"),
                  "authors": (authors[0] + " et al.") if len(authors) > 2 else " and ".join(authors)},
        "notes": {"removed_numbers": removed, "source": source, "why_this_paper": reason},
    })
    out = LESSONS / L["slug"]
    out.mkdir(parents=True, exist_ok=True)
    L["demo"] = make_demo(cfg, L, out)
    render(L, out)

    problems = browser_check([out / "index.html"], "lesson").get(str(out / "index.html"), ["no result"])
    if problems:
        raise SystemExit("Lesson page failed the browser check: " + "; ".join(problems))

    manifest = [e for e in manifest if e["slug"] != L["slug"]] + [manifest_entry(L)]
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    new = log_concepts(L, lib)
    save_library(lib)
    log(f"Concept library: {new} new concept(s), {len(lib)} in total.")
    ids = [f["id"] for f in L.get("foundations") or []]
    made = concept_demos(cfg, lib, first=ids, limit=cfg.get("concept_demos", 3))
    if demo_style(cfg) == "rich" and cfg.get("upgrade_demos", 0):   # remake a few older simple ones each day
        made += concept_demos(cfg, [c for c in lib if c.get("demo") and needs_upgrade(cfg, c)],
                              limit=cfg["upgrade_demos"])
    got = find_videos(cfg, lib, L, first=ids)
    log(f"Videos: {got} concept(s), {len(L.get('videos') or [])} about the paper.")
    save_library(lib)
    render(L, out, lib)   # saves the paper's videos into lesson.json before every page is re-rendered
    rerender_all(lib)
    log(f"Concept visualizations made: {', '.join(made) or 'none'}")
    log(f"Published {out.relative_to(ROOT)} ({removed} unverified numbers removed, demo: {'yes' if L['demo'] else 'no'})")


if __name__ == "__main__":
    main()
