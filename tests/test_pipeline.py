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

    removed = g.ground_numbers(L, PAPER_TEXT)
    assert removed == 1, removed
    assert [b["value"] for b in L["results"]["bars"]] == [28.88, 33.04, 46.69]

    L.pop("demo_idea")
    L.update({"date": "2026-12-17", "slug": "2026-12-17-test", "model": "test",
              "paper": {"title": "360°-JEPA", "arxiv_id": "2612.22573", "url": "https://arxiv.org/abs/2612.22573", "upvotes": 159, "authors": "Zhang et al."},
              "notes": {"removed_numbers": removed}, "demo": {"idea": 0, "file": "demo.html", "caption": "Drag the slider."}})
    out = pathlib.Path(tempfile.mkdtemp()) / "lessons" / L["slug"]
    g.render(L, out)
    (out / "demo.html").write_text(DEMO)
    (out.parent.parent / "assets").mkdir()
    (out.parent.parent / "assets" / "site.css").write_text((ROOT / "assets" / "site.css").read_text())
    (out / "broken.html").write_text("<!DOCTYPE html><body><script>nope(</script><p>x</p></body>")

    res = g.browser_check([out / "index.html"], "lesson")
    assert res[str(out / "index.html")] == [], res
    res = g.browser_check([out / "demo.html", out / "broken.html"], "demo")
    assert res[str(out / "demo.html")] == [], res
    assert res[str(out / "broken.html")], "broken demo should fail"
    print("All pipeline checks passed:", out / "index.html")


if __name__ == "__main__":
    main()
