"""Run the whole pipeline for every podcast, rebuild the site, queue Telegram.

Each step runs as a subprocess so a crash or hang in one step only stops that
podcast's chain. Telegram is pushed later by `telegram_push`, after the site
deploy is live.

Exit code: 0 when every step succeeded, 1 otherwise. The work that did succeed
is still on disk either way, so the workflow commits before it looks at the
exit code.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from podsight import config, verify
from podsight.config import PodcastConfig, podcasts
from podsight.episodes import (
    EpisodeId,
    feed_ids,
    published_ids,
    summarized_ids,
    transcribed_ids,
)

REQUIRED_ENV = ("GROQ_API_KEY", "GEMINI_API_KEY")
STEP_TIMEOUT_SECONDS = 600
TELEGRAM_BATCH_LIMIT = 5


def pending_file() -> Path:
    """Queue of episodes to announce once the site deploy is live (gitignored)."""
    return config.DATA_DIR / ".pending_telegram.json"


# (label, module, stops the chain on failure)
STEPS = (
    ("download", "podsight.pipeline.download", True),
    ("transcribe", "podsight.pipeline.transcribe", True),
    ("summarize", "podsight.pipeline.summarize", True),
    ("social drafts", "podsight.pipeline.social_drafts", False),
    ("Jev index", "podsight.pipeline.index_jev", False),
)


@dataclass
class PodcastRun:
    podcast: PodcastConfig
    new_episodes: int = 0
    transcribed: int = 0
    summarized: int = 0
    pending_telegram: list[EpisodeId] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def run_step(module: str, podcast: PodcastConfig) -> bool:
    """Run one pipeline step module for a podcast. True on exit code 0."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", module, "--podcast", podcast.slug],
            capture_output=True,
            text=True,
            timeout=STEP_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        log(f"  Timeout in {module}")
        return False

    for line in result.stdout.strip().splitlines()[-5:]:
        log(f"    | {line}")
    if result.returncode != 0:
        log(f"  ERROR in {module} (exit code {result.returncode})")
        for line in result.stderr.strip().splitlines()[-10:]:
            log(f"    ! {line}")
        return False
    return True


def episodes_needing_summary(podcast: PodcastConfig) -> set[EpisodeId]:
    """Episodes in the feed (and in the configured range) with no summary.

    Compares the feed against summaries, never against audio: transcripts and
    summaries live in git, audio does not.
    """
    wanted = feed_ids(podcast) - summarized_ids(podcast)
    return {eid for eid in wanted if _in_configured_range(podcast, eid)}


def _in_configured_range(podcast: PodcastConfig, eid: EpisodeId) -> bool:
    if eid.number is None:
        return True
    if podcast.episode_start and eid.number < podcast.episode_start:
        return False
    return not (podcast.episode_end and eid.number > podcast.episode_end)


def unpublished_episodes(podcast: PodcastConfig) -> set[EpisodeId]:
    """Episodes with a summary that were never pushed to Telegram."""
    return summarized_ids(podcast) - published_ids(podcast)


def _latest(ids: set[EpisodeId]) -> list[EpisodeId]:
    return sorted(ids, key=lambda eid: eid.sort_key)[-TELEGRAM_BATCH_LIMIT:]


def telegram_queue(podcast: PodcastConfig, new_summaries: set[EpisodeId]) -> list[EpisodeId]:
    """Episodes to announce: this run's new ones, else any never announced.

    Only public podcasts, and only episodes that get a page to link to.
    """
    if not podcast.public:
        return []
    candidates = new_summaries or unpublished_episodes(podcast)
    return _latest({eid for eid in candidates if eid.slug is not None})


def process_podcast(podcast: PodcastConfig) -> PodcastRun:
    """Run the step chain for one podcast."""
    log(f"Processing {podcast.slug}...")
    run = PodcastRun(podcast)

    if not run_step("podsight.pipeline.rss", podcast):
        run.errors.append("rss failed")

    summaries_before = summarized_ids(podcast)
    transcripts_before = transcribed_ids(podcast)
    needed = episodes_needing_summary(podcast)
    run.new_episodes = len(needed)

    if needed:
        log(f"  {len(needed)} episode(s) need processing: {[str(e) for e in _latest(needed)]}")
        for label, module, stops_chain in STEPS:
            log(f"  Step: {label}")
            if run_step(module, podcast):
                continue
            run.errors.append(f"{label} failed")
            if stops_chain:
                break
    else:
        log(f"  No new episodes for {podcast.slug}")

    new_summaries = summarized_ids(podcast) - summaries_before
    run.transcribed = len(transcribed_ids(podcast) - transcripts_before)
    run.summarized = len(new_summaries)
    if needed and not new_summaries and not run.errors:
        run.errors.append("steps succeeded but produced no summary")

    run.pending_telegram = telegram_queue(podcast, new_summaries)
    return run


def rebuild_site() -> list[str]:
    """Regenerate the public site and check it. Returns error messages."""
    log("Generating public site...")
    result = subprocess.run(
        [sys.executable, "-m", "podsight.site.build"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        return [f"site generation failed: {result.stderr.strip()[-500:]}"]
    return []


def save_pending_telegram(runs: list[PodcastRun], blocked: set[tuple[str, EpisodeId]]) -> int:
    """Write the Telegram queue, leaving out episodes the site check rejected."""
    pending = [
        {"podcast": run.podcast.slug, "episode_id": eid.key}
        for run in runs
        for eid in run.pending_telegram
        if (run.podcast.slug, eid) not in blocked
    ]
    if pending:
        pending_file().write_text(json.dumps(pending, indent=2), encoding="utf-8")
    else:
        pending_file().unlink(missing_ok=True)
    return len(pending)


def main() -> int:
    log("PodSight auto pipeline")
    missing = [name for name in REQUIRED_ENV if not os.environ.get(name)]
    if missing:
        log(f"ERROR: missing required environment variables: {', '.join(missing)}")
        return 1

    runs = [process_podcast(podcast) for podcast in podcasts().values()]
    errors = [f"{run.podcast.slug}: {error}" for run in runs for error in run.errors]

    if any(run.new_episodes for run in runs):
        errors.extend(rebuild_site())

    # Never announce an episode whose page is missing or broken.
    problems = verify.check_all()
    for problem in problems:
        log(f"  VERIFY {problem}")
    errors.extend(str(problem) for problem in problems)
    blocked = {(p.podcast, p.episode) for p in problems if p.podcast and p.episode}

    queued = save_pending_telegram(runs, blocked)

    log("Summary")
    for run in runs:
        log(f"  {run.podcast.slug}: new={run.new_episodes} transcribed={run.transcribed} "
            f"summarized={run.summarized} telegram={len(run.pending_telegram)}")
    log(f"Queued {queued} episode(s) for Telegram (pushed after the site deploys)")
    if errors:
        log(f"FAILED with {len(errors)} error(s):")
        for error in errors:
            log(f"  - {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
