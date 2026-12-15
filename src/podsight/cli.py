"""`podsight` command line: one entry point for every task.

    podsight pipeline                      full run for every podcast (what CI runs)
    podsight step <name> --podcast <slug>  one step: rss, download, transcribe,
                                           summarize, social, index
    podsight site                          rebuild public-site/
    podsight verify [--rebuild]            offline consistency checks
    podsight telegram-push                 push the queued episodes
    podsight serve [--port 3501]           pipeline web UI
    podsight search <query>                search transcripts
    podsight backfill-transcripts          re-normalise existing transcripts
"""
from __future__ import annotations

import argparse
import importlib
import sys

STEPS = {
    "rss": "podsight.pipeline.rss",
    "download": "podsight.pipeline.download",
    "transcribe": "podsight.pipeline.transcribe",
    "summarize": "podsight.pipeline.summarize",
    "social": "podsight.pipeline.social_drafts",
    "index": "podsight.pipeline.index_jev",
}
# Commands that forward their remaining arguments to a module's main(argv).
FORWARDING = {
    "serve": "podsight.server",
    "search": "podsight.pipeline.search",
    "backfill-transcripts": "podsight.pipeline.backfill_transcripts",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="podsight", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pipeline", help="Run every step for every podcast")
    step = commands.add_parser("step", help="Run one pipeline step", add_help=False)
    step.add_argument("name", choices=sorted(STEPS))
    commands.add_parser("site", help="Rebuild the public site")
    verify = commands.add_parser("verify", help="Offline consistency checks")
    verify.add_argument("--rebuild", action="store_true",
                        help="Also build the site twice into a scratch dir and compare")
    commands.add_parser("telegram-push", help="Push the queued episodes to Telegram")
    for name in FORWARDING:
        commands.add_parser(name, add_help=False)

    args, rest = parser.parse_known_args(argv)
    if args.command == "step":
        return int(importlib.import_module(STEPS[args.name]).main(rest))
    if args.command in FORWARDING:
        return int(importlib.import_module(FORWARDING[args.command]).main(rest))
    if rest:
        parser.error(f"unrecognized arguments: {' '.join(rest)}")

    if args.command == "pipeline":
        from podsight.pipeline import orchestrator
        return orchestrator.main()
    if args.command == "site":
        from podsight.site import build
        return build.main()
    if args.command == "verify":
        from podsight import verify as verify_module
        return verify_module.run(rebuild=args.rebuild)
    from podsight.pipeline import telegram_push
    return telegram_push.main()


if __name__ == "__main__":
    sys.exit(main())
