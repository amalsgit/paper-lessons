# Paper lessons

A daily, hands-on lesson on the **concepts** behind a trending research paper in your field.
Every lesson is saved on a website you own, with a searchable archive, a concept library of
everything you've learned from the basics up, and a growing glossary.

**How it works, every morning:**

1. GitHub Actions builds a pool of papers in your field: the top trending ones on Hugging Face Papers,
   plus the most cited recent papers from CVPR, ICCV, ECCV, NeurIPS, ICLR, WACV and TPAMI
   (via Semantic Scholar; all fetched from arXiv). Change the venues in `config.yml`.
2. Gemini picks the one that teaches the most useful concept, and reads its **full text**.
3. Gemini writes study notes (with exact numbers and quotes, the models the paper builds on and
   how it is trained). Then it teaches the **basics** the paper takes for granted (for example
   attention, teacher-student training, distillation), from scratch and in order: how each works
   step by step, how it's trained, and a small worked example with numbers. A basic you met in an
   earlier lesson gets a short refresher and a link instead of a repeat.
   Then comes a concept-first lesson on the paper's own ideas: analogies and quick checks, a step-through of how the paper uses them, a guess-the-finding
   question, what the system is built from (which parts are frozen, fine-tuned or trained from
   scratch) and how it's trained, a quiz and flashcards.
4. Any chart number that can't be found in the paper is removed.
5. Gemini also writes interactive demos, each tested in a real browser (a broken one is left out):
   one for an idea of the paper, and a **visualization for each basic concept**. Concept
   visualizations are saved in the concept library (`concepts/demos/`) and reused by every lesson
   that teaches that concept; up to `concept_demos` new ones are made per run. To fill in older
   concepts sooner: Actions → Daily lesson → Run workflow, with "concept_demos" set to a number.
6. **Videos to watch**: the run reads real YouTube search results for each basic concept and for the
   paper, and Gemini picks up to two good explainers per concept (plus a talk or walkthrough of the
   paper if one exists). Every concept also links to a YouTube search. Concept picks are saved in the
   library and reused; turn this off with `videos: false` in `config.yml`.
7. The lesson is added to the site, and every new basic is logged in the concept library
   (`concepts/index.json`, shown on `concepts.html`). GitHub Pages publishes the site.

Costs nothing within Gemini's free tier and GitHub's free plan for public repositories.

## Written by Claude (the default daily run)

A scheduled Claude Code task runs every morning at about 00:41 UTC (06:11 in India). It runs
`scripts/claude_daily.sh` in a cloud session, which makes the lesson with **Claude** through the
session's logged-in `claude` CLI (your Claude plan's usage, no API key), commits it to `main` and
pushes. The push re-publishes the site. The Gemini workflow below still runs later in the morning as a
backup and does nothing once the day's lesson exists.

- Models: `claude_model` (the lesson text) and `claude_demo_model` (the visualizations) in `config.yml`.
- Visualizations: with Claude they are **rich**: a guided step-through of the mechanism, real numbers
  computed on a tiny example, things to drag, animation, a with/without comparison and a
  predict-then-reveal challenge (`demo_style`, prompt `DEMO_RICH` in `scripts/prompts.py`). Each run
  also remakes `upgrade_demos` older simple visualizations in the rich style.
- To run it by hand: `scripts/claude_daily.sh` (extra arguments go to `generate.py`, for example
  `--paper 2412.01234 --replace`).

## One-time setup for the Gemini backup (about 10 minutes)

1. **Get a Gemini API key** at https://aistudio.google.com/apikey (free).
2. **Add it to this repository:** Settings → Secrets and variables → Actions → New repository secret.
   Name: `GEMINI_API_KEY`, value: your key.
3. **Turn on the website:** Settings → Pages → Build and deployment → Source: **GitHub Actions**.
4. **Run it once by hand:** Actions tab → *Daily lesson* → *Run workflow*. After a few minutes your
   site is at `https://<your-username>.github.io/paper-lessons/`.

After that it runs at 04:17, 07:17 and 09:17 UTC as a backup to the Claude run (each does nothing once
the day's lesson exists). A failed run publishes nothing,
and GitHub emails you about it.

## Changing things

| To change | Edit |
|---|---|
| Field, level, what you already know | `config.yml` |
| How the paper is picked (`educational` or `top`) | `config.yml` → `selection` |
| Gemini models (main and backup) | `config.yml` → `gemini_models` |
| Turn the custom demo on or off | `config.yml` → `demo` |
| Time of day | `.github/workflows/daily.yml` → `cron` |
| How lessons teach | `scripts/prompts.py` |
| How lessons look | `template/lesson.html`, `assets/site.css` |

## Files

```
index.html               the archive home page
concepts.html            the concept library: every basic taught, in full, with where you met it
concepts/index.json      the concept library's data (added to by each lesson)
concepts/demos/          one interactive visualization per concept
glossary.html            every term from every lesson
lessons/index.json       list of lessons (the home page and glossary read this)
lessons/<date>-<name>/   one lesson: index.html, lesson.json, optional demo.html
template/lesson.html     the page every generated lesson uses
assets/concept.js        how a concept is drawn (shared by lessons and the library)
scripts/generate.py      the daily pipeline (Gemini or Claude)
scripts/claude_daily.sh  the scheduled Claude run: make the lesson, commit, push
scripts/prompts.py       the instructions given to Gemini
scripts/check_pages.cjs  opens pages in a headless browser and reports errors
tests/                   offline test of the pipeline (no API key needed)
```

## Running it on your own computer

```bash
pip install -r requirements.txt
npm install && npx playwright install chromium
python scripts/generate.py --dry-run          # which paper would be picked today
GEMINI_API_KEY=... python scripts/generate.py # make today's lesson
python tests/test_pipeline.py                 # offline test
python -m http.server                         # then open http://localhost:8000
```

Lessons are written by AI and can contain mistakes; each one links to its paper.
Quiz progress is stored only in your browser.
