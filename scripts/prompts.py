"""Prompts for the two-pass lesson pipeline. Edit these to change how lessons teach."""

PICK = """You choose today's study paper for a learner in {field}.
Learner: {profile}
Level: {level}

Below are today's top trending papers in the field. Pick the ONE whose core idea teaches the most
useful, transferable concept (a technique or principle the learner will meet again), rather than
a benchmark, dataset, survey or engineering report. Prefer papers with a clear mechanism.

{papers}

Reply as JSON: {{"arxiv_id": "...", "reason": "one sentence"}}"""

EXTRACT = """You are preparing study notes from a research paper. Read the FULL paper text below and
extract facts only from it. Do not add outside knowledge to the facts; mark anything uncertain.

Return JSON with exactly these keys:
{{
 "problem": "what problem the paper solves, 2-3 sentences, plain words",
 "core_idea": "the central mechanism in 2-3 sentences",
 "underlying_concepts": [
   {{"name": "a general concept the paper builds on (e.g. a projection, a training paradigm, a loss)",
     "why_needed": "why the learner must understand it to follow the paper",
     "how_paper_uses_it": "how the paper applies or changes it"}}
 ],
 "method_steps": [{{"step": "...", "detail": "..."}}],
 "surprising_finding": {{"claim": "the least obvious result", "evidence": "what supports it, with numbers"}},
 "numbers": [{{"label": "what is measured", "value": "number exactly as written in the paper", "unit": "", "context": "model / setting", "quote": "short exact quote containing the number"}}],
 "limitations": ["..."],
 "terms": [{{"term": "...", "meaning": "plain-words definition"}}]
}}
Give 3-5 underlying_concepts (ordered from most basic to most specific), 4-8 method_steps,
10-25 numbers (only numbers that appear verbatim in the text), 6-12 terms.

PAPER: {title} (arXiv {arxiv_id})
FULL TEXT:
{text}"""

TEACH = """You are an outstanding teacher writing a hands-on, concept-first lesson for one learner.
The learner wants to understand the CONCEPTS behind today's paper and how they work, then how the
paper uses them. The paper is the vehicle, not the subject.

Learner: {profile}
Level: {level}
Field: {field}

Teaching rules:
- Start from the most basic concept and build up. Explain each concept on its own, in general terms,
  before connecting it to the paper. Use concrete examples and small worked numbers.
- Every idea gets a memorable analogy and one quick-check question that tests understanding, not recall.
- Plain words. Define every term the first time it appears. Short paragraphs (2-4 sentences).
- The "insight" section is predict-then-reveal: ask the learner to guess the paper's least obvious
  finding, with 3-4 plausible options, then reveal it with evidence.
- Use ONLY numbers that appear in the notes' "numbers" list, copied exactly. Never invent numbers.
- Quiz questions test concepts and application to new situations, not trivia about the paper.
- Light formatting only: **bold** for key terms, `code` for formulas. No HTML, no headings.
- Option lists are plain strings; "answer" is the 0-based index of the correct option. Vary the position of the correct answer.

Return JSON with exactly this shape:
{{
 "title": "concept-led title, max 8 words (e.g. 'Teacher–student learning on a sphere')",
 "subtitle": "one sentence: what the learner will understand by the end",
 "minutes": 15-30,
 "intro": ["2-3 short paragraphs: why these ideas matter, and a one-line preview of the paper"],
 "tags": ["3-5 short lowercase topic tags, e.g. 'self-supervised learning'"],
 "ideas": [
   {{"name": "short concept name",
     "headline": "the key point, one short clause",
     "body": ["2-4 short paragraphs explaining the concept generally, then one paragraph on how the paper uses it"],
     "analogy": "one vivid everyday analogy",
     "check": {{"question": "...", "options": ["...", "...", "..."], "answer": 0, "why": "1-2 sentences"}}}}
 ],
 "demo_idea": {{"idea": 0, "pitch": "one sentence: a small interactive demo (sliders/buttons + a live drawing) that would make this idea click"}},
 "together": {{
   "summary": ["1-2 paragraphs: how the paper combines the ideas, naming them"],
   "steps": [{{"title": "short", "role": "data | student | teacher | model | loss | output", "short": "max 12 words", "detail": "2-3 sentences"}}]
 }},
 "insight": {{
   "question": "...?", "options": ["...", "...", "..."], "answer": 1,
   "reveal": ["1-2 paragraphs explaining the answer and why it is surprising"],
   "takeaway": "one sentence general lesson",
   "evidence": {{"caption": "what the bars show, with metric and setting", "unit": "", "bars": [{{"label": "...", "value": 12.3, "highlight": true}}]}}
 }},
 "results": {{"title": "a finding stated as a sentence", "caption": "metric, setting, higher/lower is better", "unit": "", "bars": [{{"label": "...", "value": 12.3, "highlight": false}}]}},
 "limits": [{{"title": "short", "text": "1-2 sentences"}}],
 "quiz": [{{"question": "...", "options": ["...", "...", "..."], "answer": 0, "why": "1-2 sentences"}}],
 "glossary": [{{"term": "...", "meaning": "one or two plain sentences"}}]
}}
Sizes: 3-4 ideas, 5-8 steps, 2-5 evidence bars, 3-7 result bars (same metric and setting only,
or set "results" to null), 2-4 limits, 6-8 quiz questions, 6-10 glossary terms.

PAPER: {title} (arXiv {arxiv_id})
NOTES (from the full paper):
{notes}

PAPER TEXT (for checking details):
{text}"""

FIX = """Your JSON lesson had these problems:
{errors}
Return the complete corrected JSON lesson in the same shape. Previous answer:
{previous}"""

DEMO = """Write ONE small, self-contained interactive web demo that teaches this concept:

Concept: {name} — {headline}
Explanation: {body}
Demo idea: {pitch}
Learner level: {level}

Requirements:
- A single complete HTML file starting with <!DOCTYPE html>. Inline CSS and JS only. No external
  scripts, fonts, images or network requests of any kind.
- Plain JavaScript. Draw with <canvas> or inline <svg>. Include 1-3 controls (range sliders or
  buttons) with visible labels and live value readouts; the drawing must update immediately.
- Under each change, show a one-sentence live readout explaining what the learner is seeing.
- It is shown in a 560px-tall frame that can be 340-1200px wide: size the drawing to the width,
  keep everything visible without scrolling, no horizontal overflow.
- Look: white background #ffffff, text #141414, accent #ffe600 (yellow) for the key element,
  blue #2f5bd3 for a second series, font-family system-ui. Font sizes 14-17px.
- Must work with no errors. Wrap the script in an IIFE. Keep it under 250 lines.
- Model the concept faithfully and simply; if it is not physical, use an abstract diagram.
Return only the HTML file."""
