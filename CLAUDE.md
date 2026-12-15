# PodSight

Podcast -> transcript -> AI summary -> static site (podsight.tw) + Telegram channel.
Python package in `src/podsight`; shows are described only in `podcasts.yaml`.

## Commands

```bash
pip install -e ".[dev,ui]"            # once, in a venv
ruff check src tests && mypy && pytest -q && podsight verify --rebuild   # what CI runs
podsight pipeline                      # full run (needs GROQ_API_KEY, GEMINI_API_KEY)
podsight step summarize --podcast gooaye   # one step: rss download transcribe summarize social index
podsight site                          # rebuild public-site/
podsight serve --port 3501             # web UI. Ports: 3501 backend, 3500 static preview. Never 3000/8000/5173.
```

Run the CI line before every commit. `podsight --help` lists the rest.

## Where things live

| Concern | Module |
|---|---|
| Show config, paths | `config.py` (reads `podcasts.yaml`) |
| Episode identity, URLs, tracking files | `episodes.py` (`EpisodeId`) |
| Summary parsing | `topics.py`, `summary.py` |
| Steps and orchestration | `pipeline/` (`orchestrator.py` runs each step as `python -m`) |
| Site | `site/build.py`, `site/pages/*`, `site/theme.py` |
| Invariants | `verify.py` |
| Social drafts and publishers | `social/` (only Telegram runs in production) |

Data is in `data/{podcast}/`: transcripts, summaries, index, social_drafts are tracked; audio is not.

## Rules the tools enforce - do not work around them

- **Identity**: never match episodes by filename prefix or branch on a show's name. Parse with
  `EpisodeId`; per-show behaviour is a field in `podcasts.yaml`. (`tests/test_episode_id.py`)
- **Failures are loud**: steps return non-zero; `except Exception` is a lint error outside
  `pipeline/isolation.py`; no `# noqa`, no `type: ignore`, no optional imports for pipeline deps.
- **Summaries**: the write gate and `podsight verify` share `summary_problems`. A red check after
  a pipeline run means a summary layout the parser does not handle: fix `topics.py`, never
  allowlist the episode. (`tests/test_verify.py`, corpus guard in `tests/test_telegram_formatter.py`)
- **Telegram**: announce only pages that answer 200, read the URL from the draft, mark published
  only after Telegram accepts. (`tests/test_pipeline_state.py`)
- **Site build is deterministic**: no set iteration or wall-clock in output (`PODSIGHT_TODAY`).

## Rules no tool can check

- **Prompt changes** (`data/*/custom_prompt.txt`, `DEFAULT_PROMPT`): regenerate a list-heavy
  episode (gooaye EP0688) and a list-free one (EP0687). `MK 點名的清單` must appear in the first
  and stay absent in the second. New enumerated content needs its own field in the template;
  asking the model to "preserve lists" does not work.
- **Simplified -> Traditional** runs per line and only on lines with no Traditional-only
  character (`text.py`). Convert before term corrections. Never re-run a backfill over files an
  older pass touched - restore from git first.
- **Jev index** sends one window per request; batched windows all come back `none`.
- **zhaohua is not public**: gated route `/admin/`, no sitemap entry, no Telegram.
- **`public-site/` is generated**: the scheduled pipeline commits it. Do not hand-edit it.

## Deployment

GitHub Actions `auto-pipeline.yml` (02:00 and 11:00 UTC): pipeline -> commit -> wait for Vercel
-> `podsight telegram-push` -> commit tracking. The run is red if any step or invariant failed,
after committing what succeeded. `tests.yml` runs on push, PR and ~2h after each pipeline cron.
Secrets: `GROQ_API_KEY`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TYPESAFE_API_KEY` (optional).
