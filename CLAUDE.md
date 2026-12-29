# Evenform machine: where things are

Read this first and open only the file you need. For wider questions: `graphify query "<question>"` in the repo
(`graphify update .` builds or refreshes the map of the code, free and local; if `graphify` is missing, use grep).

| Question | File |
|---|---|
| The daily run, step by step | `automation/daily-reel.md` |
| What to make next | `python engine/queue_next.py`, `ideas.md`, `strategy/content-map.md`, `strategy/hook-bank.md` |
| Script, video and caption rules for growth | `.claude/skills/evenform-growth/SKILL.md` |
| Draw a reel: voice, scenes, sound, render | `video/README.md`, `video/build.py` |
| Send a finished reel | `engine/submit.py` (checks in `engine/caption.py`, encryption in `engine/handoff.py`) |
| Bot, approvals, posting times | `engine/tick.py`, started by `.github/workflows/tick.yml`; times in `config.json` |
| Instagram, YouTube, Facebook, TikTok | `engine/instagram.py`, `engine/youtube.py`, `engine/facebook.py`, `engine/tiktok.py` |
| Numbers, lessons, other pages, daily check | `engine/stats.py`, `engine/channels.py`, `engine/learn.py`, `engine/research.py`, `engine/health.py` |
| What is waiting or published | `state/pipeline.json`, `posted.md` |
| Setup and secrets | `README.md` |

- This repo and its logs are public: no tokens, chat IDs, names, numbers from the statistics or text of the paid guide.
- Never push a change to `state/pipeline.json` while a `tick` run is active.
- Tests: `python3 -m unittest discover -s tests` and `node tests/test_bell.mjs`.
