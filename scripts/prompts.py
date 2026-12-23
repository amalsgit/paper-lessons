"""Prompts for the two-pass lesson pipeline. Edit these to change how lessons teach."""

PICK = """You choose today's study paper for a learner in {field}.
Learner: {profile}
Level: {level}

Below is today's pool: papers trending this week, and highly cited papers from top venues
(CVPR, ICCV, ECCV, NeurIPS, ICLR, ...). Weigh them equally: a fresh trending paper and an
established, influential one can both make the best lesson. Pick the ONE whose core idea teaches
the most useful, transferable concept (a technique or principle the learner will meet again),
rather than a benchmark, dataset, survey or engineering report. Prefer papers with a clear mechanism.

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
 "terms": [{{"term": "...", "meaning": "plain-words definition"}}],
 "building_blocks": [
   {{"name": "a standard technique or idea the paper takes for granted (e.g. attention, transformer,
              teacher-student training, knowledge distillation, KL divergence, contrastive learning, diffusion)",
     "how_paper_uses_it": "one sentence"}}
 ],
 "models_used": [
   {{"name": "an existing model, network or component the paper builds on or uses (e.g. a pretrained backbone, encoder, LLM)",
     "role": "what it does in the system",
     "status": "frozen | fine-tuned | trained from scratch | used as a tool | not stated",
     "quote": "short exact quote that supports this"}}
 ],
 "training": {{
   "data": "what data the system is trained on",
   "what_is_trained": "which parts get updated and which stay fixed",
   "losses": "what the training objective(s) measure, in plain words",
   "procedure": ["the training procedure in order, one short step each"]
 }}
}}
Give 3-5 underlying_concepts (ordered from most basic to most specific), 4-8 method_steps,
10-25 numbers (only numbers that appear verbatim in the text), 6-12 terms,
4-8 building_blocks (every textbook technique a newcomer would need, most basic first, including ones
the paper never explains because it assumes the reader knows them), all models_used the paper names.

PAPER: {title} (arXiv {arxiv_id})
FULL TEXT:
{text}"""

FOUNDATIONS = """You are an outstanding teacher. Before today's lesson on a research paper, the learner
must understand the textbook building blocks the paper relies on. Teach them FROM THE VERY BASICS.

Learner: {profile}
Field: {field}

The paper's building blocks (from notes on the full paper):
{blocks}

Concepts the learner has ALREADY studied in earlier lessons (id: name):
{known}

Paper title: {title}

Choose 3-7 foundations: the building blocks someone needs to follow the paper, ordered so that every
foundation only depends on earlier ones (most basic first). Every technique NAMED in the title or the
core idea must get its own foundation in its general form, after its prerequisites: for example a
title with "on-policy self-distillation" needs "knowledge distillation" (teacher-student training),
then "self-distillation" (teacher and student are the same model, given different inputs or
settings), then "on-policy training" (learning from the model's own outputs rather than fixed examples). Include the general machine-learning
ideas underneath the paper's own vocabulary: for example, a paper about "on-policy self-distillation"
needs "teacher-student training" and "knowledge distillation" first, and a paper on a vision-language
model needs "attention" and "transformers". Prefer general, reusable concepts over paper-specific ones.

For a foundation that is in the ALREADY-studied list, reuse its exact id, set "known": true and give
only id, name, known, recap and in_this_paper. For every other foundation give the full entry.

Teaching rules for a full entry:
- Assume nothing beyond the learner profile. Explain the concept in general terms, independent of
  this paper: what problem it solves, the core mechanism, and why it works.
- "how_it_works": the mechanism as numbered steps, concrete enough to compute by hand.
- "how_trained": how a model that uses this concept is trained: what goes in, what comes out, what
  the loss compares, what gets updated and what stays fixed. If the concept is not trained itself
  (e.g. a distance measure), say where it sits in training.
- "example": a tiny worked example with small made-up numbers (say they are made up), computed step
  by step, so the learner can follow the arithmetic. Keep numbers simple.
- DEFINE BEFORE USE: explain every technical term the first time it appears. A foundation may
  use terms from earlier foundations (list them in "prereqs").
- Plain words, short paragraphs (2-4 sentences). **bold** for key terms. Write every formula or math symbol in LaTeX between single dollar signs,
  e.g. $x_t = (1-t)x_0 + t x_1$ or $\\frac{{a}}{{b}}$ (escape backslashes in JSON). `code` only for code. No HTML.
- "in_this_paper": one or two sentences on where the paper uses it. Don't use paper numbers.

Return JSON:
{{"foundations": [
  {{"id": "short-lowercase-hyphen-id, e.g. 'attention' or 'knowledge-distillation'",
    "name": "Concept name",
    "level": "basic | core | advanced",
    "one_liner": "one sentence: what it is",
    "prereqs": ["ids of earlier foundations or already-studied concepts it builds on"],
    "explain": ["2-4 short paragraphs from the very basics"],
    "how_it_works": [{{"step": "short", "detail": "1-2 sentences"}}],
    "how_trained": ["1-3 short paragraphs"],
    "example": {{"setup": "the toy situation", "steps": ["each line one calculation or move"], "result": "what it shows"}},
    "analogy": "one vivid everyday analogy",
    "demo_pitch": "1-2 sentences: the interactive visualization that would make this concept click: the tiny example it runs, what is drawn, what the learner drags or changes, and the moment they should notice",
    "in_this_paper": "...",
    "check": {{"question": "...", "options": ["...", "...", "..."], "answer": 0, "why": "1-2 sentences"}}}}
]}}
Vary the position of the correct answer. 3-6 steps in how_it_works, 3-7 lines in example.steps.

Known-concept entry shape: {{"id": "...", "name": "...", "known": true, "recap": "2-3 sentence refresher", "in_this_paper": "..."}}"""

TEACH = """You are an outstanding teacher writing a hands-on, concept-first lesson for one learner.
The learner wants to understand the CONCEPTS behind today's paper and how they work, then how the
paper uses them. The paper is the vehicle, not the subject.

Learner: {profile}
Level: {level}
Field: {field}

The lesson opens with these FOUNDATIONS, already written and taught in full before your ideas:
{foundations}
Do not re-explain them: build on them and refer to them by name. Your "ideas" are the paper's own
concepts (how it combines or changes the foundations).

Teaching rules:
- Start from the most basic concept and build up. Explain each concept on its own, in general terms,
  before connecting it to the paper. Use concrete examples and small worked numbers.
- Every idea gets a memorable analogy and one quick-check question that tests understanding, not recall.
- Plain words. Short paragraphs (2-4 sentences).
- DEFINE BEFORE USE: the first time any technical term appears anywhere in the lesson (intro, ideas,
  steps, insight, quiz), explain it in plain words right there. Never use a term in an earlier section
  that is only explained in a later one. Prefer fewer terms: if a term isn't needed to understand the
  concepts, leave it out.
- The "insight" section is predict-then-reveal: ask the learner to guess the paper's least obvious
  finding, with 3-4 plausible options, then reveal it with evidence.
- Use ONLY numbers that appear in the notes' "numbers" list, copied exactly. Never invent numbers.
- Quiz questions test CONCEPTS: why an idea works, what would happen if something changed, or how
  to apply the idea in a new situation outside this paper. At most 1 question may be about a
  specific result of this paper. Never ask about implementation details (hyperparameters,
  noise schedules, which layer does what, dataset names).
- Light formatting only: **bold** for key terms, LaTeX between single dollar signs for math
  (e.g. $\\mathrm{{softmax}}(QK^T)$; escape backslashes in JSON). No HTML, no headings.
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
 "demo_idea": {{"where": "idea", "index": 0, "pitch": "1-2 sentences: the interactive visualization that would make this idea of the paper click: the tiny example it runs, what the learner drags or changes, and the moment they should notice"}},
 "together": {{
   "summary": ["1-2 paragraphs: how the paper combines the ideas, naming them"],
   "steps": [{{"title": "short", "role": "data | student | teacher | model | loss | output", "short": "max 12 words", "detail": "2-3 sentences"}}]
 }},
 "built_from": {{
   "summary": "1-2 sentences: which existing models the system is assembled from and what training changes",
   "parts": [{{"name": "model or component", "what_it_is": "plain words, one sentence", "role": "its job here",
              "status": "frozen | fine-tuned | trained from scratch | used as a tool | not stated"}}],
   "training": [{{"title": "short", "detail": "1-2 sentences: one stage of how the system is trained"}}]
 }},
 "insight": {{
   "question": "...?", "options": ["...", "...", "..."], "answer": 1,
   "reveal": ["1-2 paragraphs explaining the answer and why it is surprising"],
   "takeaway": "one sentence general lesson",
   "evidence": {{"caption": "what the bars show, with metric and setting", "unit": "", "bars": [{{"label": "...", "value": 12.3, "highlight": true}}]}}
 }},
 "results": {{"title": "a finding stated as a sentence", "caption": "metric, setting, higher/lower is better", "unit": "", "bars": [{{"label": "...", "value": 12.3, "highlight": false}}]}},
 "limits": [{{"title": "short", "text": "1-2 sentences"}}],
 "quiz": [{{"kind": "concept | apply | result", "question": "...", "options": ["...", "...", "..."], "answer": 0, "why": "1-2 sentences"}}],
 "glossary": [{{"term": "...", "meaning": "one or two plain sentences"}}]
}}
Quiz "kind": "concept" = why an idea works; "apply" = use an idea in a new situation outside this paper;
"result" = a finding of this paper (at most 1). Label honestly; questions about implementation details
(settings, coefficients, formats, schedules, dataset names) are not allowed at all.
"built_from" comes only from the notes (models_used, training): never guess a model's status.
The basics already get their own visualizations, so the demo illustrates one of the paper's ideas:
pick the one easiest to grasp by playing with it.
At least 2 quiz questions must test the foundations.
Sizes: 2-4 ideas, 5-8 steps, 2-5 evidence bars, 3-7 result bars (same metric and setting only,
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
- It is shown in a frame 340-1200px wide that grows to fit its content. Size drawings to the width,
  no horizontal overflow. Aim for under 600px tall on a laptop.
- PHONES (width under 600px): stack panels vertically, one per row, full width. Never shrink a whole
  diagram to fit: every label must stay at least 13px tall on screen. For SVG, either draw at the real
  pixel width (recompute on resize) or keep the viewBox no wider than the screen.
- Look: white background #ffffff, text #141414, accent #ffe600 (yellow) for the key element,
  blue #2f5bd3 for a second series, font-family system-ui. Font sizes 14-17px.
- Must work with no errors. Wrap the script in an IIFE. Keep it under 250 lines.
- Model the concept faithfully and simply; if it is not physical, use an abstract diagram.
- Start with a short title and one line saying what to try. Label every element on screen (arrows,
  boxes, axes, colours); show the actual numbers the concept computes where they fit, so the
  learner can see each step of the mechanism change, not only the final result.
Return only the HTML file."""

DEMO_RICH = """You are a creative explainer, in the spirit of the best interactive essays (Distill.pub,
Bartosz Ciechanowski, 3Blue1Brown, Red Blob Games). Build ONE rich, interactive visualization that makes
this concept genuinely click for a learner seeing it for the first time.

Concept: {name} — {headline}
Explanation: {body}
Worked example from the lesson: {example}
Analogy from the lesson: {analogy}
Visualization idea (a starting point; improve on it): {pitch}
Learner level: {level}

First, think about what is HARD to understand about this concept and what picture would dissolve that
difficulty. Then build it. What makes it great:

1. A guided tour. Split the mechanism into 3-6 stages, with "Back" / "Next" buttons (and a stage
   indicator such as "Step 2 of 5"). Each stage adds or highlights one part of the picture and has a
   2-3 sentence caption saying what is happening now and why it matters. The last stage shows the whole
   mechanism working together, with all controls live.
2. A real, tiny computation. Run the concept's actual math on a small concrete example (a few tokens,
   a 5x5 image, a handful of 2-D points, a tiny network) in JavaScript, and show the real intermediate
   numbers: matrices as coloured grids with values, vectors as arrows, distributions as bars, losses as
   a live curve. Nothing faked: when the learner changes an input, every number downstream recomputes.
3. Direct manipulation. Besides sliders, let the learner drag things (points, a query vector, a
   decision boundary, pixel values) or click to edit, with the drawing reacting instantly. Show a hover or
   tap readout of the exact value under the pointer where it helps.
4. Motion with meaning. Animate the process (requestAnimationFrame) where the concept is a process:
   information flowing, an iteration converging, noise being removed, a teacher pulling a student.
   Provide "Play" / "Pause" and a speed or step control. Ease transitions between stages.
5. Compare and contrast. Where it helps, show a side-by-side "with vs without" (for example with and
   without the trick, before and after training, two settings of the key knob), so the learner sees
   what the concept buys.
6. Predict, then reveal. Include one small challenge: ask the learner to guess what will happen
   (for example "what happens to the weights if you double the temperature?"), with buttons for 2-3
   answers; after a pick, animate the true outcome and explain it in one sentence.
7. A live explanation line under the drawing that always says, in plain words with the current
   numbers, what the learner is seeing right now.

Technical requirements (it is machine-checked; a failing visualization is thrown away):
- A single complete HTML file starting with <!DOCTYPE html>. Inline CSS and JS only. No external
  scripts, fonts, images, libraries or network requests of any kind. Wrap the script in an IIFE.
- Draw with <canvas> (scaled by devicePixelRatio so it is crisp) and/or inline <svg>.
- It is shown in a frame 340-1200px wide that grows to fit its content. Size drawings to the width and
  redraw on resize; never overflow horizontally. Aim for 500-900px tall on a laptop.
- PHONES (width under 600px): stack panels vertically, full width. Never shrink a whole diagram to fit:
  every label must stay at least 13px tall on screen. Pointer events must work for touch too.
- Every button and slider must work from any state and in any order (they are clicked automatically
  during testing), without errors in the console.
- Look: white background #ffffff, text #141414, accent #ffe600 (yellow) for the key element of each stage,
  blue #2f5bd3 for a second series, #e4572e for errors or the "without" case, soft greys for structure;
  font-family system-ui; font sizes 14-17px; generous spacing; rounded panels. Label every element on
  screen: axes, arrows, boxes, colours, units.
- Faithful to the concept. Simplify, but never teach something false. If the concept is not physical,
  invent a clear abstract picture.
- Up to about 700 lines. Start with a short title and one line saying what to try first.
Return only the HTML file."""

REVIEW = """You are a careful editor checking a lesson for a learner before it is published.
Fix these problems in the lesson JSON below, changing as little else as possible:

1. Define before use. Read the lesson in order: intro, each foundation, each idea, together.summary and steps,
   insight, limits, quiz, glossary. For EVERY technical term or acronym, check it is explained in
   plain words the first time it appears. If it is used before it is explained, either add a short
   plain explanation at the first use, or replace it with plain words. Add it to the glossary if it
   matters.
2. Quiz quality. Each quiz question must test understanding of a concept (why it works, what would
   change, how to apply it elsewhere). Rewrite any question that tests an implementation detail of
   the paper (hyperparameters, noise schedules, masking details, dataset or benchmark names, exact
   numbers, coefficients, data formats). At most 1 question may be about a specific result of this paper.
   Give every quiz question a "kind": "concept", "apply" or "result" (see above), and include at
   least 2 "apply" questions about situations outside this paper.
3. Each "answer" index must point at the correct option, and correct answers should not all sit in
   the same position.
Change the foundations only to fix define-before-use problems.
Do not add numbers. Keep every key and the same JSON shape. Return the complete corrected JSON.

LESSON:
{lesson}"""

VIDEOS = """You recommend YouTube videos to a learner in {field} who wants to understand concepts more deeply.
Learner: {profile}

Below are TOPICS. Each has a short description and the real YouTube search results for it (index, title,
channel, length, views, age). For each topic choose up to {per_topic} videos that best teach THAT topic:
- Prefer clear explainers from trusted teachers and channels (for example university lectures, well-known
  educators, the paper's authors or the conference's own talk), and videos with a good view count for their age.
- Only English-language videos (skip any whose title is mostly in another language).
- The video must be about the topic itself, not something that only shares a word with it.
- For a "paper" topic, only choose a talk or walkthrough of that exact paper; choose none if none is there.
- Choose none rather than a weak match. Never invent videos: only use the given indexes.
Give each pick a "why": one short line telling the learner what the video will help them understand.

Return JSON: {{"picks": [{{"topic": "<topic key>", "videos": [{{"index": 0, "why": "..."}}]}}]}}

TOPICS:
{topics}"""
