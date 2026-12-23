#!/usr/bin/env bash
# The daily lesson, written by Claude instead of Gemini. Run by the scheduled Claude Code task:
# it uses the session's logged-in `claude` CLI (your Claude plan), so no API key is needed.
# Makes today's lesson, commits it to main and pushes; the push re-publishes the GitHub Pages site.
# Extra arguments go to generate.py (for example --paper 2412.01234 or --replace).
set -euo pipefail
cd "$(dirname "$0")/.."

git checkout main
git pull --ff-only origin main
pip install -q -r requirements.txt
# Playwright: the cloud session already has it with Chromium; elsewhere, install it.
node -e "require('playwright')" 2>/dev/null || { npm install --no-audit --no-fund && npx playwright install chromium; }

LESSON_LLM=claude python scripts/generate.py "$@"

git add -A lessons concepts
if git diff --cached --quiet; then echo "No new lesson today."; exit 0; fi
git -c user.name="paper-lessons bot" -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -q -m "Lesson for $(date -u +%F) (Claude)"
for i in 1 2 3 4; do
  git push origin main && exit 0
  echo "Push failed; trying again in $((i * 15))s"; sleep $((i * 15))
  git pull --rebase origin main
done
exit 1
