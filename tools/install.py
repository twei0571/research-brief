"""Install the research-brief skill into the user skill folders of one or more AI agents.

    python tools/install.py                        # ~/.agents/skills and ~/.claude/skills
    python tools/install.py --target all           # every folder listed below
    python tools/install.py --target gemini,cursor --link
    python tools/install.py --dry-run              # show what would happen, change nothing

Targets (each gets <folder>/research-brief):

    agents   ~/.agents/skills    Codex, Gemini CLI, Copilot, Cursor, OpenCode, Amp, Windsurf, Goose
    claude   ~/.claude/skills    Claude Code
    copilot  ~/.copilot/skills   GitHub Copilot
    gemini   ~/.gemini/skills    Gemini CLI
    cursor   ~/.cursor/skills    Cursor

The default (no --target) is agents + claude, which covers every agent above. --target may be
repeated or comma-separated. The skill is copied by default; --link makes a symlink to this
repository instead (a directory junction on Windows when symlinks need privileges), so a
git pull updates it. An existing different folder is left alone unless --force, which moves
it to <agent folder>/skill-backups/research-brief.bak-YYYYMMDD-HHMMSS, for example
~/.claude/skill-backups/ (nothing is ever deleted). Backups stay outside the skills folder,
because agents load every folder there as a skill.

Exit codes: 0 all targets ok, 1 a target was skipped or failed, 2 bad arguments or the skill
folder is missing. Stdlib only, Python 3.9+.
"""
from __future__ import annotations

import argparse
import datetime as dt
import filecmp
import importlib.util
import os
import shutil
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = "research-brief"
SKILL_DIR = ROOT / "skills" / SKILL

TARGETS = {
    "agents": Path(".agents") / "skills",
    "claude": Path(".claude") / "skills",
    "copilot": Path(".copilot") / "skills",
    "gemini": Path(".gemini") / "skills",
    "cursor": Path(".cursor") / "skills",
}
DEFAULT_TARGETS = ["agents", "claude"]
SKIP_NAMES = {"__pycache__", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}
IGNORE = shutil.ignore_patterns(*SKIP_NAMES, *(f"*{s}" for s in SKIP_SUFFIXES))

NEXT_STEPS = (
    "Next steps:\n"
    "  Restart your agent or start a new session; then say 'Set up my research brief'.\n"
    "  Requirements: Python 3.9+ with PyYAML (python -m pip install pyyaml)."
)


def configure_stdout() -> None:
    """Make stdout/stderr UTF-8 so non-ASCII paths never crash on Windows."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="install.py",
        description="Install the research-brief skill for one or more AI agents.",
    )
    parser.add_argument(
        "--target", action="append", default=None, metavar="NAME",
        help="agents, claude, copilot, gemini, cursor or all; repeat or comma-separate "
             "(default: agents and claude)",
    )
    parser.add_argument("--link", action="store_true",
                        help="symlink (junction on Windows) to this repository instead of copying")
    parser.add_argument("--force", action="store_true",
                        help="replace a different existing install after backing it up")
    parser.add_argument("--dry-run", action="store_true",
                        help="print what would happen and change nothing")
    parser.add_argument("--home", metavar="DIR", help="home folder to install under (default: yours)")
    return parser


def parse_targets(values: list[str] | None, parser: argparse.ArgumentParser) -> list[str]:
    if not values:
        return list(DEFAULT_TARGETS)
    chosen: list[str] = []
    for value in values:
        for name in (part.strip().lower() for part in value.split(",")):
            if not name:
                continue
            if name == "all":
                names = list(TARGETS)
            elif name in TARGETS:
                names = [name]
            else:
                parser.error(f"unknown target {name!r}; choose from {', '.join(TARGETS)} or all")
            chosen.extend(n for n in names if n not in chosen)
    if not chosen:
        parser.error("--target needs at least one name")
    return chosen


# ---------------------------------------------------------------------------
# Inspecting an existing destination
# ---------------------------------------------------------------------------

def is_link(path: Path) -> bool:
    """True for a symlink or a Windows junction (or any other reparse point)."""
    if os.path.islink(path):
        return True
    try:
        attrs = getattr(os.lstat(path), "st_file_attributes", 0)
    except OSError:
        return False
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def same_path(a: Path, b: Path) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def skill_files(folder: Path) -> dict[str, Path]:
    files = {}
    for path in folder.rglob("*"):
        rel = path.relative_to(folder)
        if set(rel.parts) & SKIP_NAMES or path.suffix in SKIP_SUFFIXES or not path.is_file():
            continue
        files[rel.as_posix()] = path
    return files


def identical_copy(dest: Path, source: Path) -> bool:
    if not dest.is_dir():
        return False
    ours, theirs = skill_files(source), skill_files(dest)
    if set(ours) != set(theirs):
        return False
    return all(filecmp.cmp(ours[k], theirs[k], shallow=False) for k in ours)


def existing_state(dest: Path, source: Path) -> str:
    """'absent', 'link' (to source), 'copy' (identical) or 'different' (incl. dangling links)."""
    if not os.path.lexists(dest):
        return "absent"
    if is_link(dest):
        if os.path.exists(dest) and same_path(dest, source):
            return "link"
        return "different"
    if identical_copy(dest, source):
        return "copy"
    return "different"


# ---------------------------------------------------------------------------
# Changing things
# ---------------------------------------------------------------------------

BACKUP_DIR = "skill-backups"


def backup_path(dest: Path) -> Path:
    """<agent folder>/skill-backups/<name>.bak-<stamp>: next to the skills folder, not inside
    it, so the agent does not load the backup as a second copy of the skill."""
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = dest.parent.parent / BACKUP_DIR
    candidate = folder / f"{dest.name}.bak-{stamp}"
    n = 1
    while os.path.lexists(candidate):
        candidate = folder / f"{dest.name}.bak-{stamp}-{n}"
        n += 1
    return candidate


def make_link(dest: Path, source: Path) -> str:
    """Create dest -> source; return 'symlink' or 'junction'. Raises OSError on failure."""
    try:
        os.symlink(source, dest, target_is_directory=True)
        return "symlink"
    except OSError:
        if os.name != "nt":
            raise
    # Windows without the symlink privilege: a directory junction needs none. _winapi creates it
    # directly, so no command line (and no cmd.exe parsing of & or ^ in a path) is involved.
    import _winapi  # Windows-only module of the standard library
    try:
        _winapi.CreateJunction(str(source), str(dest))
    except OSError as exc:
        raise OSError(f"could not create a symlink or junction: {exc}") from None
    if not os.path.exists(dest):
        raise OSError("could not create a symlink or junction")
    return "junction"


def install_one(dest: Path, source: Path, link: bool, force: bool, dry_run: bool) -> tuple[bool, str]:
    """Install into dest. Returns (ok, action text)."""
    state = existing_state(dest, source)
    if state == "link":
        return True, "already installed (link to this repository)"
    if state == "copy":
        return True, "already installed"

    backup = None
    if state == "different":
        if not force:
            return False, ("skipped: a different research-brief is already there; "
                           "rerun with --force to replace it (the old one is kept as a backup)")
        backup = backup_path(dest)

    if dry_run:
        what = "link" if link else "install copy"
        if backup is not None:
            return True, f"would replace, backup at {backup} (then {what})"
        return True, f"would {what}"

    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if backup is not None:
            backup.parent.mkdir(parents=True, exist_ok=True)
            os.rename(dest, backup)
        if link:
            kind = make_link(dest, source)
            done = f"linked ({kind} to {source})"
        else:
            shutil.copytree(source, dest, ignore=IGNORE)
            done = "installed copy"
    except OSError as exc:
        text = f"failed: {exc}"
        if backup is not None and os.path.lexists(backup):
            text += f" (the previous install is at {backup})"
        return False, text
    if backup is not None:
        return True, f"replaced, backup at {backup} ({done})"
    return True, done


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        targets = parse_targets(args.target, parser)
    except SystemExit as exc:  # argparse: 2 on bad arguments, 0 for --help
        return exc.code if isinstance(exc.code, int) else 2

    source = Path(SKILL_DIR)
    if not (source / "SKILL.md").is_file():
        print(f"Skill folder not found: {source} (expected SKILL.md there). "
              "Run this script from a full checkout of the repository.", file=sys.stderr)
        return 2

    home = Path(args.home).expanduser() if args.home else Path.home()
    if args.dry_run:
        print("Dry run: nothing will be changed.")
    print(f"Source: {source}")

    all_ok = True
    width = max(len(t) for t in targets)
    for name in targets:
        dest = home / TARGETS[name] / SKILL
        ok, action = install_one(dest, source, args.link, args.force, args.dry_run)
        all_ok = all_ok and ok
        print(f"  {name:<{width}}  {dest}: {action}")

    if importlib.util.find_spec("yaml") is None:
        print("Warning: PyYAML is not installed for this Python; the skill's scripts need it "
              "(python -m pip install pyyaml).")
    print(NEXT_STEPS)
    return 0 if all_ok else 1


if __name__ == "__main__":
    configure_stdout()
    sys.exit(main())
