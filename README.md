# Paper lessons

A daily, hands-on lesson on the **concepts** behind a trending research paper in your field.
Every lesson is saved on a website you own, with a searchable archive and a growing glossary.

**How it works, every morning:**

1. GitHub Actions finds the top trending papers in your field on Hugging Face Papers and arXiv.
2. Gemini picks the one that teaches the most useful concept, and reads its **full text**.
3. Gemini writes study notes (with exact numbers and quotes), then a concept-first lesson: ideas
   with analogies and quick checks, a step-through of how the paper uses them, a guess-the-finding
   question, a quiz and flashcards.
4. Any chart number that can't be found in the paper is removed.
5. Gemini also writes one small interactive demo. It's tested in a real browser; if it breaks,
   the lesson is published without it.
6. The lesson is added to the site, which GitHub Pages publishes.

Costs nothing within Gemini's free tier and GitHub's free plan for public repositories.

## One-time setup (about 10 minutes)

1. **Get a Gemini API key** at https://aistudio.google.com/apikey (free).
2. **Add it to this repository:** Settings → Secrets and variables → Actions → New repository secret.
   Name: `GEMINI_API_KEY`, value: your key.
3. **Turn on the website:** Settings → Pages → Build and deployment → Source: **GitHub Actions**.
4. **Run it once by hand:** Actions tab → *Daily lesson* → *Run workflow*. After a few minutes your
   site is at `https://<your-username>.github.io/paper-lessons/`.

After that it runs every day at 01:17 UTC. If Gemini is overloaded, it tries again at 04:17 and
07:17 UTC (those runs do nothing once the day's lesson exists). A failed run publishes nothing,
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
glossary.html            every term from every lesson
lessons/index.json       list of lessons (the home page and glossary read this)
lessons/<date>-<name>/   one lesson: index.html, lesson.json, optional demo.html
template/lesson.html     the page every generated lesson uses
scripts/generate.py      the daily pipeline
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
