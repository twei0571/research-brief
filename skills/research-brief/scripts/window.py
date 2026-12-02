#!/usr/bin/env python3
"""Print the coverage window of a run and, with --write, create the run folder.

Usage:
  python window.py [--workspace W] [--profile P] [--date D] [--start S --end E]
                   [--run-dir DIR] [--write]

Prints the window as JSON (start, end, run_date, mode, label, run_id). With --write it also
creates the run folder (default <workspace>/runs/<run_id>) and writes window.json there; the
printed JSON then also carries "run_dir". The window comes from --start/--end when both are
given, otherwise from the profile's brief.window / brief.week_starts / brief.days (defaults:
previous_week, weeks starting on Monday) and --date (default: today).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Print the coverage window of a weekly run.")
    wc.add_common_args(parser)
    parser.add_argument("--write", action="store_true",
                        help="Create the run folder and write window.json there")
    return parser


def load_profile_optional(workspace: Path, profile_arg: str | None) -> dict | None:
    """The window only needs brief.*; without a profile the defaults apply.

    An explicit --profile must exist. The default <workspace>/profile.yaml may be missing.
    """
    if profile_arg:
        return wc.load_profile(workspace, profile_arg)
    path = wc.profile_path(workspace)
    return wc.load_yaml(path) if path.exists() else None


def compute_window(args: Any, profile: dict | None) -> dict:
    """wc.window_from_args with user-facing checks (all problems become ConfigError)."""
    start, end = getattr(args, "start", None), getattr(args, "end", None)
    if bool(start) != bool(end):
        raise wc.ConfigError("Give both --start and --end, or neither")
    week_starts = wc.get_path(profile or {}, "brief.week_starts", "monday")
    if str(week_starts).lower() not in wc.WEEKDAYS:
        raise wc.ConfigError(f"brief.week_starts must be one of {wc.WEEKDAYS}, got {week_starts!r}")
    days = wc.get_path(profile or {}, "brief.days", 7)
    try:
        int(days)
    except (TypeError, ValueError):
        raise wc.ConfigError(f"brief.days must be a whole number, got {days!r}") from None
    try:
        return wc.window_from_args(args, profile)
    except ValueError as exc:  # malformed --start/--end/--date
        raise wc.ConfigError(f"Bad date in --start/--end/--date (use YYYY-MM-DD): {exc}") from None


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    args = build_parser().parse_args(argv)
    try:
        workspace = wc.workspace_dir(args.workspace)
        profile = load_profile_optional(workspace, args.profile)
        if profile is None and not (args.start and args.end):
            wc.eprint(f"Note: no profile at {wc.profile_path(workspace)}; "
                      "using the default window (previous_week, weeks start on Monday).")
        window = compute_window(args, profile)
        printed = dict(window)
        if args.write:
            if args.run_dir:
                run_dir = Path(args.run_dir).expanduser().resolve()
                run_dir.mkdir(parents=True, exist_ok=True)
            else:
                run_dir = wc.ensure_run_dir(workspace, window["run_id"])
            wc.write_json(run_dir / "window.json", window)
            printed["run_dir"] = str(run_dir)
        print(json.dumps(printed, ensure_ascii=False, indent=2))
        return wc.EXIT_OK
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
