#!/usr/bin/env python3
"""Offline test of everything except the Gemini calls: checks, number grounding, rendering, browser check.
Run: python tests/test_pipeline.py"""
import json, pathlib, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import generate as g  # noqa: E402

PAPER_TEXT = "rotated mIoU 28.88 ... shared-rotation 33.04 ... 360-JEPA reaches 46.69 ... +13.06 of the +13.65-point gain"
DEMO = """<!DOCTYPE html><html><body style="font-family:system-ui">
<label>Latitude <input type="range" id="s" min="0" max="85" value="30"></label> <span id="o"></span>
<canvas id="c" width="320" height="160" style="width:100%;max-width:320px"></canvas>
<script>(()=>{const c=document.getElementById('c').getContext('2d'),s=document.getElementById('s');
const d=()=>{const k=1/Math.cos(s.value*Math.PI/180);c.clearRect(0,0,320,160);c.fillStyle='#ffe600';
c.beginPath();c.ellipse(160,80,Math.min(150,20*k),20,0,0,7);c.fill();document.getElementById('o').textContent='stretched '+k.toFixed(1)+'x'};
s.addEventListener('input',d);d()})();</script></body></html>"""


def main():
    L = json.loads((ROOT / "tests" / "sample_lesson.json").read_text())
    assert g.check_lesson(L) == [], g.check_lesson(L)

    bad = json.loads(json.dumps(L)); bad["quiz"][0]["answer"] = 9; del bad["glossary"]
    errs = g.check_lesson(bad)
    assert any("quiz[0]" in e for e in errs) and any("glossary" in e for e in errs), errs

    # venue pool: round robin between venues, done and off-field papers dropped (network faked)
    fake = {"CVPR": [("1", 900), ("2", 800), ("3", 700)], "ICLR": [("4", 950), ("5", 500)], "TPAMI": []}
    real = g.s2_top_cited, g.arxiv_meta, g.time.sleep
    g.s2_top_cited = lambda v, since: [{"id": i, "venue": v, "citations": c} for i, c in fake[v]]
    g.arxiv_meta = lambda ids: {i: {"id": i, "title": i, "abstract": "", "authors": ["A"],
                                    "categories": ["cs.LG"] if i == "4" else ["cs.CV"]} for i in ids}
    g.time.sleep = lambda s: None
    try:
        got = g.venue_candidates({"venues": ["CVPR", "ICLR", "TPAMI"], "venue_candidates": 3, "arxiv_categories": ["cs.CV"]}, {"1"})
    finally:
        g.s2_top_cited, g.arxiv_meta, g.time.sleep = real
    assert sorted(p["id"] for p in got) == ["2", "3", "5"] and [p["id"] for p in got if p["venue"] == "CVPR"] == ["2", "3"], got
    assert g.source_label(next(p for p in got if p["id"] == "2")) == "CVPR, 800 citations"

    q = {"question": "?", "options": ["a", "b"], "answer": 0}
    T ={"quiz": [dict(q, kind="concept"), dict(q, kind="apply"), dict(q, kind="result"), dict(q, kind="result"),
                  dict(q, kind="detail"), dict(q, kind="apply")]}
    assert g.tidy_quiz(T) == 2 and [x["kind"] for x in T["quiz"]] == ["concept", "apply", "result", "apply"], T

    # foundations: validated, linked to the concept library, logged, and unlogged on replace
    assert g.check_foundations(L["foundations"]) == []
    broken = [dict(L["foundations"][0], how_trained=[])]
    assert g.check_foundations(broken * 3) and g.check_foundations("nope")
    lib = [{"id": "attention", "name": "Attention", "one_liner": "weighted averaging", "explain": ["full text"],
            "lessons": [{"slug": "old", "date": "2026-12-01", "title": "Old", "in_this_paper": ""}]}]
    F = g.link_known(json.loads(json.dumps(L["foundations"])), lib)
    assert F[1]["full"]["explain"] == ["full text"] and "lessons" not in F[1]["full"], F[1]
    ghost = g.link_known([{"id": "x", "name": "Not in library", "known": True, "recap": "r"}], lib)
    assert ghost[0]["known"] is False and g.check_foundations(ghost * 3), "a fake 'known' concept must need a full entry"
    T = {"slug": "new", "date": "2026-12-18", "title": "New", "foundations": F}
    assert g.log_concepts(T, lib) == 1 and len(lib) == 2
    assert [u["slug"] for u in g.find_concept(lib, {"id": "attention"})["lessons"]] == ["old", "new"]
    assert g.find_concept(lib, {"name": "Teacher-student training"})["first_seen"] == "new"
    lib = g.unlog_lesson("new", lib)
    assert [c["id"] for c in lib] == ["attention"], lib
    L["foundations"] = F

    removed = g.ground_numbers(L, PAPER_TEXT)
    assert removed == 1, removed
    assert [b["value"] for b in L["results"]["bars"]] == [28.88, 33.04, 46.69]

    # concept visualizations: today's concepts first, saved in the library, attached when rendering (Gemini faked)
    real_root, real_build = g.ROOT, g.build_demo
    g.ROOT = pathlib.Path(tempfile.mkdtemp())
    def fake_build(cfg, name, headline, body, pitch, path, **k):
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text("<!DOCTYPE html><p>viz</p>"); return name != "Broken"
    g.build_demo = fake_build
    try:
        vlib = [{"id": "a", "name": "A", "explain": ["x"]}, {"id": "b", "name": "Broken", "explain": ["x"]},
                {"id": "c", "name": "C", "explain": ["x"], "demo_pitch": "drag it"}]
        made = g.concept_demos({"demo": True}, vlib, first=["c"], limit=2)
        assert made == ["c", "a"], made
        assert vlib[2]["demo"] == "demos/c.html" and vlib[2]["demo_caption"] == "drag it", vlib[2]
        vout = g.ROOT / "lessons" / "x"
        VL = {"title": "t", "foundations": [{"id": "c", "name": "C"}, {"id": "b", "name": "Broken"}]}
        g.render(VL, vout, vlib)
        assert VL["foundations"][0]["concept_demo"]["file"] == "../../concepts/demos/c.html", VL
        assert "concept_demo" not in VL["foundations"][1]
        # Rich style: an older simple visualization is remade; if the remake fails, the old one is kept.
        rich = {"demo": True, "demo_style": "rich"}
        old_b = g.ROOT / "concepts" / "demos" / "b.html"
        old_b.write_text("old")
        olds = [{"id": "a2", "name": "A2", "explain": ["x"], "demo": "demos/a.html"},
                {"id": "b", "name": "Broken", "explain": ["x"], "demo": "demos/b.html"},
                {"id": "r", "name": "R", "explain": ["x"], "demo": "demos/c.html", "demo_style": "rich"}]
        assert g.concept_demos(rich, olds, limit=5) == ["a2"]
        assert olds[0]["demo_style"] == "rich" and old_b.read_text() == "old" and olds[1]["demo"] == "demos/b.html"
    finally:
        g.ROOT, g.build_demo = real_root, real_build

    L.pop("demo_idea")
    L.update({"date": "2026-12-17", "slug": "2026-12-17-test", "model": "test",
              "paper": {"title": "360°-JEPA", "arxiv_id": "2612.22573", "url": "https://arxiv.org/abs/2612.22573", "upvotes": 159, "authors": "Zhang et al."},
              "notes": {"removed_numbers": removed}, "demo": {"where": "foundation", "index": 0, "file": "demo.html", "caption": "Drag the slider."}})
    out = pathlib.Path(tempfile.mkdtemp()) / "lessons" / L["slug"]
    g.render(L, out)
    (out / "demo.html").write_text(g.add_height_reporter(DEMO.replace("<body ", '<body><div style="height:900px">tall demo</div><span ', 1)))
    tiny = '<!DOCTYPE html><body><input type=range><svg width=300 height=100 viewBox="0 0 2000 600">' + \
        "".join(f'<text x="{i*150}" y="300" font-size="40">label{i}</text>' for i in range(12)) + "</svg></body>"
    (out / "tiny.html").write_text(tiny)
    (out.parent.parent / "assets").mkdir()
    for f in ("site.css", "concept.js"):
        (out.parent.parent / "assets" / f).write_text((ROOT / "assets" / f).read_text())
    (out / "broken.html").write_text("<!DOCTYPE html><body><script>nope(</script><p>x</p></body>")

    res = g.browser_check([out / "index.html"], "lesson")
    assert res[str(out / "index.html")] == [], res
    res = g.browser_check([out / "demo.html", out / "broken.html", out / "tiny.html"], "demo")
    assert res[str(out / "demo.html")] == [], res
    assert res[str(out / "broken.html")], "broken demo should fail"
    assert any("smaller than 11px" in x for x in res[str(out / "tiny.html")]), res

    # the lesson page grows the demo frame to fit the demo
    import subprocess
    js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch();const p=await b.newPage();
      await p.goto('file://{out}/index.html');await p.locator('iframe.demo').scrollIntoViewIfNeeded();await p.waitForTimeout(1500);
      console.log(await p.locator('iframe.demo').evaluate(f=>f.getBoundingClientRect().height));await b.close()}})();"""
    h = float(subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT).stdout.strip() or 0)
    assert h > 900, f"demo frame did not grow to fit (height {h})"

    # a busy model falls back to the next one
    import os
    os.environ.setdefault("GEMINI_API_KEY", "test")
    calls, real_post, real_sleep = [], g.requests.post, g.time.sleep
    class R:
        def __init__(s, code, body): s.status_code, s._b, s.text = code, body, json.dumps(body)
        def json(s): return s._b
    def post(url, **k):
        m = url.split("/models/")[1].split(":")[0]; calls.append(m)
        if m == "gone":
            return R(404, {"error": {"message": "models/gone is not found for API version v1beta"}})
        return R(503, {}) if m == "main" else R(200, {"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]})
    g.requests.post, g.time.sleep = post, (lambda s: None)
    try:
        assert g.gemini({"gemini_models": ["main", "backup"]}, "hi") == {"ok": 1} and calls[-1] == "backup", calls
        calls.clear()   # a retired model is skipped, not fatal
        assert g.gemini({"gemini_models": ["gone", "backup"]}, "hi") == {"ok": 1} and calls == ["gone", "backup"], calls
    finally:
        g.requests.post, g.time.sleep = real_post, real_sleep
    # The Claude backend: the CLI's JSON envelope is unwrapped, fenced or chatty JSON is parsed,
    # and an error answer is retried.
    answers, seen = [{"is_error": True, "result": "overloaded"},
                     {"is_error": False, "result": 'Here it is:\n```json\n{"ok": 2}\n```',
                      "modelUsage": {"claude-sonnet-x": {}}}], []
    real_run = g.subprocess.run
    class P:
        def __init__(s, out): s.stdout, s.stderr, s.returncode = out, "", 0
    def run(cmd, **k):
        seen.append(cmd)
        return P(json.dumps(answers.pop(0)))
    g.subprocess.run, g.time.sleep = run, (lambda s: None)
    os.environ["LESSON_LLM"] = "claude"
    try:
        cfg = {"claude_model": "opus"}
        assert g.gemini(cfg, "hi") == {"ok": 2}, answers
        assert seen[-1][:4] == ["claude", "-p", "--model", "opus"] and "--tools" in seen[-1]
        assert g.model_label(cfg).startswith("Claude (") and "claude-sonnet-x" in g.model_label(cfg)
        assert g.has_llm(cfg)
    finally:
        g.subprocess.run, g.time.sleep = real_run, real_sleep
        del os.environ["LESSON_LLM"]
        g.USED_MODELS.clear()
    assert g.parse_json_answer('{"a": [1]} trailing words', None) == {"a": [1]}
    # A model answering with a bare list (seen from the lite model) is reshaped, not a crash.
    assert g.as_object({"a": 1}) == {"a": 1}
    assert g.as_object([{"id": "x"}], "foundations") == {"foundations": [{"id": "x"}]}
    assert g.as_object([{"title": "t"}]) == {"title": "t"}
    assert g.as_object([1, 2]) is None and g.as_object("text") is None
    # Videos: Gemini may only choose among real search results; bad indexes are dropped.
    real_search, real_gem = g.youtube_search, g.gemini
    res = [{"id": f"vid{i}xxxxx", "title": f"T{i}", "channel": "C", "length": "9:00", "views": "1 view", "age": "1y"} for i in range(3)]
    g.youtube_search = lambda q, **k: res
    g.gemini = lambda cfg, prompt, **k: {"picks": [{"topic": "a", "videos": [{"index": "1", "why": "good"}, {"index": 7}]},
                                                  {"topic": "paper", "videos": []}]}
    try:
        lib = [{"id": "a", "name": "A"}, {"id": "b", "name": "B", "videos": [{"id": "old"}]}]
        Lv = {"paper": {"title": "P"}}
        assert g.find_videos({"field_name": "x", "learner_profile": "y"}, lib, Lv) == 1
        assert lib[0]["videos"] == [{"id": "vid1xxxxx", "title": "T1", "channel": "C", "length": "9:00", "why": "good"}]
        assert lib[1]["videos"] == [{"id": "old"}] and "videos_checked" not in lib[1] and Lv["videos"] == []
    finally:
        g.youtube_search, g.gemini = real_search, real_gem
    # Foundations under another key, as a dict, or too many are still usable.
    assert g.foundations_list({"basics": [{"name": "a"}, {"name": "b"}]}) == [{"name": "a"}, {"name": "b"}]
    assert g.foundations_list({"foundations": {"a": {"x": 1}}}) == [{"x": 1, "name": "a"}]
    assert len(g.foundations_list({"foundations": [{"name": str(i)} for i in range(9)]})) == 7
    print("All pipeline checks passed:", out / "index.html")


if __name__ == "__main__":
    main()

