#!/usr/bin/env python3
"""Run the data-collection steps of a weekly run in one command.

Steps, in order: validate (profile check) -> window (coverage window, creates the run folder)
-> papers (fetch_papers.py) -> people (fetch_people.py) -> funding (fetch_funding.py)
-> deadlines (ledger.py deadline-list). Each step is a subprocess of the same Python
interpreter; its stdout and stderr go to <run>/logs/<step>.log. A step whose output file
is less than 24 hours old (by its generated_at, else the file's modification time) is
reused unless --refresh is given. Writes <run>/collect.json and prints one line per step.

Exit codes: 0 all steps ok, 1 a step failed or was partial, 2 the profile is invalid or
the configuration is wrong.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

SCRIPT_DIR = Path(__file__).resolve().parent
STEP_NAMES = ["validate", "window", "papers", "people", "funding", "deadlines"]
SKIPPABLE = ["papers", "people", "funding", "deadlines"]
REUSE_HOURS = 24
LOG_TAIL = 15
DEFAULT_REMIND = {"conferences": 30, "funding": 45, "opportunities": 45}
OUTPUT_FILES = {"papers": "papers.json", "people": "people.json", "funding": "funding.json"}

EPILOG = """\
Example:
  python collect.py --workspace ~/.research-brief
  python collect.py --start 2026-11-23 --end 2026-11-29 --refresh --skip people

Steps: validate, window, papers, people, funding, deadlines. --skip takes a comma list of
papers, people, funding, deadlines. Results: <run>/collect.json and <run>/logs/<step>.log.
"""


def run_step_process(script: str, args: list[str], timeout: int = 1800) -> tuple[int, str, str]:
    """Run a sibling script; returns (exit code, stdout, stderr)."""
    cmd = [sys.executable, str(SCRIPT_DIR / script)] + args
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return 124, "", f"Timed out after {timeout} s"
    except OSError as exc:
        return 127, "", f"Cannot start {script}: {exc}"
    return (proc.returncode, proc.stdout.decode("utf-8", "replace"),
            proc.stderr.decode("utf-8", "replace"))


def generated_age_hours(path: Path) -> float | None:
    """Age of an output file in hours, from its generated_at (else its mtime); None if absent."""
    if not path.is_file():
        return None
    stamp = None
    try:
        data = wc.read_json(path)
        if isinstance(data, dict) and data.get("generated_at"):
            stamp = dt.datetime.fromisoformat(str(data["generated_at"]).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=dt.timezone.utc)
    except (OSError, ValueError):
        stamp = None
    if stamp is None:
        stamp = dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.timezone.utc)
    return (dt.datetime.now(dt.timezone.utc) - stamp).total_seconds() / 3600


def parse_skip(value: str | None) -> set[str]:
    names = {part.strip().lower() for part in (value or "").split(",") if part.strip()}
    bad = sorted(names - set(SKIPPABLE))
    if bad:
        raise wc.ConfigError(f"--skip: unknown step {', '.join(bad)}; choose from {', '.join(SKIPPABLE)}")
    return names


def remind_days(profile: dict) -> int:
    """Largest remind_within_days among conferences, funding and (when enabled) opportunities."""
    values = []
    for block, default in DEFAULT_REMIND.items():
        if block == "opportunities" and not wc.get_path(profile, "opportunities.enabled", False):
            continue
        raw = wc.get_path(profile, f"{block}.remind_within_days", default)
        try:
            values.append(int(raw))
        except (TypeError, ValueError):
            values.append(default)
    return max(values) if values else 45


def tail(text: str, n: int = LOG_TAIL) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines[-n:])


def summary_lines(stdout: str, limit: int = 12) -> list[str]:
    return [ln.rstrip() for ln in stdout.splitlines() if ln.strip()][:limit]


def status_from_code(code: int) -> str:
    return "ok" if code == 0 else "partial" if code == 1 else "error"


class Runner:
    def __init__(self, run_dir: Path | None):
        self.run_dir = run_dir
        self.steps: list[dict] = []

    def log(self, name: str, stdout: str, stderr: str) -> None:
        if self.run_dir is None:
            return
        logs = self.run_dir / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        text = stdout + (("\n--- stderr ---\n" + stderr) if stderr.strip() else "")
        (logs / f"{name}.log").write_text(text, encoding="utf-8")

    def record(self, name: str, status: str, code: int | None, seconds: float, lines: list[str]) -> dict:
        step = {"name": name, "status": status, "exit_code": code, "seconds": round(seconds, 1),
                "summary": lines}
        self.steps.append(step)
        return step

    def run(self, name: str, script: str, args: list[str]) -> tuple[dict, str]:
        t0 = time.monotonic()
        code, out, err = run_step_process(script, args)
        seconds = time.monotonic() - t0
        self.log(name, out, err)
        step = self.record(name, status_from_code(code), code, seconds, summary_lines(out))
        if code != 0:
            shown = tail((out + "\n" + err))
            wc.eprint(f"[{name}] exit code {code}; last lines of the output:")
            for line in shown.splitlines():
                wc.eprint("    " + line)
        return step, out


def common_args(args: argparse.Namespace, run_dir: Path | None = None, window: bool = True) -> list[str]:
    out: list[str] = []
    if args.workspace:
        out += ["--workspace", args.workspace]
    if args.profile:
        out += ["--profile", args.profile]
    if window:
        for flag, value in (("--start", args.start), ("--end", args.end), ("--date", args.date)):
            if value:
                out += [flag, value]
    if run_dir is not None:
        out += ["--run-dir", str(run_dir)]
    return out


def counts_line(run_dir: Path, deadlines: list) -> list[str]:
    papers = wc.read_json(run_dir / "papers.json", None) if (run_dir / "papers.json").exists() else None
    people = wc.read_json(run_dir / "people.json", None) if (run_dir / "people.json").exists() else None
    funding = wc.read_json(run_dir / "funding.json", None) if (run_dir / "funding.json").exists() else None
    parts = []
    if isinstance(papers, dict):
        items = papers.get("items") or []
        stats = papers.get("stats") or {}
        parts.append(f"papers in window {stats.get('total_in_window', len(items))}")
        parts.append(f"scored {sum(1 for i in items if (i.get('score') or 0) > 0)}")
        kept = stats.get("discovery_found")
        parts.append(f"discovery kept {kept if kept is not None else 0}")
    if isinstance(people, dict):
        stats = people.get("stats") or {}
        parts.append(f"citing works {stats.get('citing_works', len(people.get('citations') or []))}")
    if isinstance(funding, dict):
        parts.append(f"funding hits {len((funding.get('items') or []))}")
    parts.append(f"deadlines {len(deadlines)}")
    return parts


def collect(args: argparse.Namespace) -> int:
    skip = parse_skip(args.skip)
    if args.details is not None and args.details < 0:
        raise wc.ConfigError("--details must be zero or more")
    runner = Runner(None)
    t_all = time.monotonic()

    # 1. validate (the run folder does not exist yet, so its log is written after the window step)
    vargs = ["--profile", args.profile] if args.profile else (["--workspace", args.workspace] if args.workspace else [])
    t0 = time.monotonic()
    code, v_out, v_err = run_step_process("validate_profile.py", vargs)
    v_seconds = time.monotonic() - t0
    v_step = runner.record("validate", "ok" if code == 0 else "error", code, v_seconds, summary_lines(v_out))
    if code != 0:
        wc.eprint("[validate] the profile has errors; last lines of the output:")
        for line in tail(v_out + "\n" + v_err).splitlines():
            wc.eprint("    " + line)
        print_summary(runner.steps, None, [])
        return wc.EXIT_CONFIG

    # 2. window --write
    t0 = time.monotonic()
    code, w_out, w_err = run_step_process(
        "window.py", ["--write"] + common_args(args, Path(args.run_dir).expanduser() if args.run_dir else None))
    w_seconds = time.monotonic() - t0
    window = None
    if code == 0:
        try:
            window = json.loads(w_out)
        except ValueError:
            window = None
    if window is None or not window.get("run_dir"):
        runner.record("window", "error", code, w_seconds, summary_lines(w_out))
        wc.eprint("[window] failed; last lines of the output:")
        for line in tail(w_out + "\n" + w_err).splitlines():
            wc.eprint("    " + line)
        print_summary(runner.steps, None, [])
        return wc.EXIT_CONFIG
    run_dir = Path(window["run_dir"])
    runner.run_dir = run_dir
    runner.log("validate", v_out, v_err)
    runner.log("window", w_out, w_err)
    runner.record("window", "ok", code, w_seconds,
                  [f"window {window.get('start')} to {window.get('end')} ({window.get('mode')})",
                   f"run dir {run_dir}"])

    profile = wc.load_profile(wc.workspace_dir(args.workspace), args.profile)
    base = common_args(args, run_dir)

    def fetch(name: str, script: str, extra: list[str], enabled: bool, off_reason: str) -> None:
        output = run_dir / OUTPUT_FILES[name]
        if name in skip:
            runner.record(name, "skipped", None, 0.0, ["skipped by --skip"])
            return
        if not enabled:
            runner.record(name, "skipped", None, 0.0, [off_reason])
            return
        age = generated_age_hours(output)
        if age is not None and age < REUSE_HOURS and not args.refresh:
            runner.record(name, "reused", None, 0.0,
                          [f"{output.name} is {age:.1f} h old; reused (use --refresh to fetch again)"])
            return
        runner.run(name, script, extra + base)

    fetch("papers", "fetch_papers.py", [], True, "")
    # Defaults (profile-schema.md): people off, funding on, funding.grants_gov off (US-only).
    fetch("people", "fetch_people.py", [], bool(wc.get_path(profile, "people.enabled", False)),
          "people.enabled is false or not set")
    funding_on = bool(wc.get_path(profile, "funding.enabled", True)
                      and wc.get_path(profile, "funding.grants_gov.enabled", False))
    funding_extra = ["--details", str(args.details)] if args.details is not None else []
    fetch("funding", "fetch_funding.py", funding_extra, funding_on,
          "funding.enabled is false or funding.grants_gov.enabled is false or not set")

    # deadlines
    deadlines: list = []
    if "deadlines" in skip:
        runner.record("deadlines", "skipped", None, 0.0, ["skipped by --skip"])
    else:
        within = remind_days(profile)
        dargs = (["--workspace", args.workspace] if args.workspace else []) + ["deadline-list", "--within", str(within)]
        if args.date:  # replaying a past week: count deadlines from that run date, not from today
            dargs += ["--from", args.date]
        t0 = time.monotonic()
        code, out, err = run_step_process("ledger.py", dargs)
        seconds = time.monotonic() - t0
        runner.log("deadlines", out, err)
        try:
            data = json.loads(out)
            deadlines = data.get("deadlines") or []
            status = status_from_code(code)
            lines = [f"{len(deadlines)} known deadlines within {within} days"]
        except ValueError:
            status, lines = "error", summary_lines(out)
            if code == 0:
                code = 1
        runner.record("deadlines", status, code, seconds, lines)
        if status == "error":
            wc.eprint("[deadlines] failed; last lines of the output:")
            for line in tail(out + "\n" + err).splitlines():
                wc.eprint("    " + line)

    result = {"window": window, "run_dir": str(run_dir), "steps": runner.steps, "known_deadlines": deadlines}
    wc.write_json(run_dir / "collect.json", result)
    print_summary(runner.steps, run_dir, deadlines)
    print(f"  Total {time.monotonic() - t_all:.1f} s · wrote {run_dir / 'collect.json'}")
    return wc.EXIT_PARTIAL if any(s["status"] in ("partial", "error") for s in runner.steps) else wc.EXIT_OK


def print_summary(steps: list[dict], run_dir: Path | None, deadlines: list) -> None:
    print("Collect:")
    for s in steps:
        note = ""
        if s["status"] in ("partial", "error") and s["exit_code"] is not None:
            note = f" (exit {s['exit_code']})"
        print(f"  {s['name']:<10} {s['status']:<8} {s['seconds']:>6.1f} s{note}")
    if run_dir is not None:
        print("  Counts: " + " · ".join(counts_line(run_dir, deadlines)))


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="collect.py",
        description="Validate the profile, compute the window and fetch papers, people, funding and "
                    "known deadlines in one command.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG)
    wc.add_common_args(parser)
    parser.add_argument("--refresh", action="store_true",
                        help="Fetch again even when an output file is less than 24 hours old")
    parser.add_argument("--details", type=int, metavar="N",
                        help="Funding: fetch full details for the N best items (passed to fetch_funding.py)")
    parser.add_argument("--skip", help="Comma list of steps to skip: papers, people, funding, deadlines")
    args = parser.parse_args(argv)
    try:
        return collect(args)
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
