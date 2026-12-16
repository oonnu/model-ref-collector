from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .collector import PRESETS, VIEWS, Options, collect, expand_views
from .sources import ALL_SOURCES

DEFAULT_SOURCES = ["openverse", "wikimedia", "pexels", "unsplash", "pixabay", "google"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="refcollect",
        description="Collect openly-licensed reference photos for 3D character modeling.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="search and download reference photos")
    s.add_argument("query", help='what to search, e.g. "knight armor" or "female runner"')
    s.add_argument("-v", "--views", nargs="*", default=[],
                   help="views to collect: front side back three-quarter top closeup pose, "
                        "presets: turnaround basic (Korean aliases: 정면 측면 후면 ...)")
    s.add_argument("-n", "--per-view", type=int, default=10, help="images per view (default 10)")
    s.add_argument("-s", "--sources", nargs="*", default=None,
                   help=f"sources to use (default: all available). choices: {' '.join(ALL_SOURCES)}")
    s.add_argument("--min-width", type=int, default=0, help="minimum image width in px")
    s.add_argument("--min-height", type=int, default=0, help="minimum image height in px")
    s.add_argument("--orientation", choices=["any", "portrait", "landscape", "square"],
                   default="any")
    s.add_argument("-o", "--out", type=Path, default=Path("references"),
                   help="output folder (default ./references)")
    s.add_argument("--dry-run", action="store_true", help="list what would be downloaded")

    sub.add_parser("sources", help="show sources and whether API keys are set")
    sub.add_parser("views", help="list available views and presets")
    sub.add_parser("gui", help="open the desktop window (GUI)")
    return p


def cmd_sources() -> int:
    for name, cls in ALL_SOURCES.items():
        src = cls()
        if cls.key_env is None:
            state = "ready (no key needed)"
        elif src.available:
            state = f"ready ({cls.key_env} set)"
        else:
            state = f"skipped: set {cls.key_env}  -> {cls.signup_url}"
        print(f"{name:10} {state}")
    return 0


def cmd_views() -> int:
    for k, v in VIEWS.items():
        print(f"{k:14} '{v}'")
    for k, v in PRESETS.items():
        print(f"{k:14} = {' + '.join(v)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "sources":
        return cmd_sources()
    if args.cmd == "views":
        return cmd_views()
    if args.cmd == "gui":
        from .gui import main as gui_main
        return gui_main()

    names = args.sources or DEFAULT_SOURCES
    unknown = [n for n in names if n not in ALL_SOURCES]
    if unknown:
        print(f"unknown source(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    sources = []
    for n in names:
        src = ALL_SOURCES[n]()
        if src.available:
            sources.append(src)
        elif args.sources:
            print(f"warning: {n} needs {src.key_env}; skipping", file=sys.stderr)
    if not sources:
        print("no usable sources", file=sys.stderr)
        return 2

    views = expand_views(args.views)
    bad = [v for v in views if v not in VIEWS]
    if bad:
        print(f"note: custom view text used as-is: {', '.join(bad)}", file=sys.stderr)
    opt = Options(query=args.query, views=views, per_view=args.per_view,
                  min_width=args.min_width, min_height=args.min_height,
                  orientation=args.orientation, out_dir=args.out, dry_run=args.dry_run)
    rep = collect(opt, sources)
    print(f"\ndone: {rep.downloaded} downloaded, {rep.duplicates} duplicates skipped, "
          f"{rep.filtered} filtered, {rep.failed} failed -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
