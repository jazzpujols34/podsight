# PodSight 聲見

**Turn podcast audio into structured, searchable intelligence — automatically.**

PodSight is a fully automated pipeline that transcribes, summarizes, and publishes Taiwan finance podcasts. New episodes are detected via RSS, transcribed with Whisper, summarized by Gemini AI, published to a beautiful static site, and pushed to Telegram — all running on GitHub Actions, twice daily, zero human intervention.

**Live site:** [podsight.tw](https://podsight.tw)  |  **Telegram:** [@podsight](https://t.me/podsight)

<p align="center">
  <img src="docs/screenshots/front-1.png" alt="PodSight Landing Page" width="700">
</p>

## How It Works

```
RSS Feed --> Download MP3 --> Whisper Transcription --> Gemini Summary --> Static Site --> Telegram
```

Every day at 10 AM and 7 PM (Taiwan time), GitHub Actions:

1. **Fetches RSS feeds** for all configured podcasts
2. **Detects new episodes** by comparing RSS against existing summaries
3. **Downloads audio** and **transcribes** via Groq Whisper API
4. **Generates AI summaries** with Gemini — structured with key topics, stock mentions, market insights
5. **Tags each transcript** with companies, topics and views per ~60s window via [TypeSafe](https://typesafe.ai) Jev (optional; skipped without `TYPESAFE_API_KEY`)
6. **Builds a static site** with individual episode pages (deployed to Vercel)
7. **Pushes to Telegram** after verifying the Vercel deployment is live

A separate `Tests` workflow runs the pytest suite on every push and about two hours after each pipeline run.

## Public Site

The generated site features a dark-themed, mobile-friendly design with episode cards and detailed summary pages.

<p align="center">
  <img src="docs/screenshots/front-2.png" alt="Episode Cards" width="700">
</p>

Each episode page includes a one-line summary, structured topic breakdowns, stock mentions, and actionable insights — all extracted by AI from the full transcript.

<p align="center">
  <img src="docs/screenshots/front-show-1.png" alt="Episode Detail - Top" width="700">
  <br>
  <img src="docs/screenshots/front-show-2.png" alt="Episode Detail - Topics" width="700">
</p>

## Telegram Channel

Summaries are automatically pushed to the [@podsight](https://t.me/podsight) Telegram channel with direct links to the full summary page.

<p align="center">
  <img src="docs/screenshots/tg-1.png" alt="Telegram Posts" width="350">
  &nbsp;&nbsp;
  <img src="docs/screenshots/tg-2.png" alt="Telegram Channel" width="350">
</p>

## Web Dashboard

A local admin dashboard for managing the pipeline, browsing episodes, editing summaries, and searching across all transcripts.

<p align="center">
  <img src="docs/screenshots/back-1.png" alt="Dashboard - Pipeline Controls" width="700">
</p>

<p align="center">
  <img src="docs/screenshots/back-2.png" alt="Dashboard - Summary Editor" width="700">
</p>

## Podcasts Currently Tracked

| Podcast | Host | Schedule | Episodes |
|---------|------|----------|----------|
| [股癌 Gooaye](https://podsight.tw/gooaye/) | 謝孟恭 (MK) | Wed / Sat | 90+ summaries |
| [游庭皓的財經皓角](https://podsight.tw/yutinghao/) | 游庭皓 | Daily ~9 AM | 200+ summaries |
| 兆華與股惑仔 (private, not listed) | 兆華 | Daily afternoon | 190+ summaries |

Adding a new podcast is a single entry in `podcasts.yaml` — no code changes needed.

## Quick Start

### Prerequisites

- Python 3.11+
- FFmpeg (`brew install ffmpeg` on macOS)

### Setup

```bash
git clone https://github.com/jazzpujols34/podsight.git
cd podsight

python -m venv venv
source venv/bin/activate
pip install -e ".[dev,ui]"
cp .env.example .env      # then fill in the keys you use
```

Required keys: `GROQ_API_KEY` (transcription) and `GEMINI_API_KEY` (summaries).
Telegram and Jev keys are optional.

### Commands

```bash
podsight pipeline                          # detect and process new episodes for every podcast
podsight step rss --podcast gooaye         # one step: rss, download, transcribe, summarize, social, index
podsight site                              # rebuild public-site/
podsight verify --rebuild                  # offline checks of the corpus and the site
podsight serve --port 3501                 # web dashboard at http://localhost:3501
podsight search "台積電" --ep 620-630      # search transcripts (--summary, --company, --topic)
```

### Checks

```bash
ruff check src tests && mypy && pytest -q && podsight verify --rebuild
```

CI runs exactly this on every push, and again after each scheduled pipeline run.

## Adding a New Podcast

Add an entry to `podcasts.yaml`:

```yaml
podcasts:
  my_podcast:
    name: "My Podcast"
    host: "Host Name"
    rss_url: "https://example.com/feed.xml"
    id_scheme: number            # number: titles carry EP123. date: titles start with 2026/1/12
    public: true                 # false: processed, but gated and never announced
    episode_pattern: 'EP(\d+)'   # how to read the number from a title (number scheme only)
    max_episodes: 30             # optional cap on feed entries kept
```

The pipeline processes it on the next run. Its pages need a theme entry in
`src/podsight/site/theme.py`.

## Project Structure

```
src/podsight/
├── cli.py              # `podsight` command
├── config.py           # podcasts.yaml -> typed config, paths
├── episodes.py         # EpisodeId: one identity for files, URLs, tracking
├── topics.py           # the topic parser shared by the site and social drafts
├── summary.py          # summary sections + the publishability rule
├── text.py             # transcript normalisation (Simplified -> Traditional, term fixes)
├── verify.py           # corpus and site invariants
├── pipeline/           # rss, download, transcribe, summarize, social_drafts, index_jev,
│                       # orchestrator, telegram_push
├── site/               # static site generator (build.py, pages/, theme.py)
├── social/             # draft model, formatters, publishers
└── server.py           # FastAPI dashboard backend
ui/                     # dashboard frontend
data/{podcast}/         # episodes.json, transcripts/, summaries/, index/, social_drafts/
public-site/            # generated site, deployed by Vercel
tests/                  # pytest + Hypothesis, with a small real-data corpus in fixtures/
podcasts.yaml           # the only place a podcast is described
pyproject.toml          # dependencies and tool configuration
```

## Deployment

The production setup uses three services:

| Service | Purpose | Trigger |
|---------|---------|---------|
| **GitHub Actions** | Runs pipeline twice daily (10 AM + 7 PM Taiwan) | Cron schedule |
| **Vercel** | Hosts the static site | Auto-deploy on git push |
| **Telegram Bot** | Pushes summaries to [@podsight](https://t.me/podsight) | After Vercel deploy is verified |

GitHub Actions secrets needed: `GROQ_API_KEY`, `GEMINI_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`. Optional: `TYPESAFE_API_KEY`.

## Tech Stack

- **Transcription:** [Groq](https://groq.com/) Whisper API (whisper-large-v3)
- **Summarization:** [Google Gemini](https://ai.google.dev/) with custom prompts per podcast
- **Transcript tagging:** [TypeSafe](https://typesafe.ai) Jev (optional)
- **Backend:** Python, FastAPI
- **Frontend:** Vanilla HTML/CSS/JS SPA (no framework)
- **Static Site:** Custom HTML generator with Lucide icons, dark theme
- **CI/CD:** GitHub Actions (pipeline, ruff, mypy, pytest, `podsight verify`)
- **Hosting:** Vercel (static site)
- **Distribution:** Telegram Bot API

## License

MIT — Pipeline code is open source. Podcast content belongs to respective creators.
