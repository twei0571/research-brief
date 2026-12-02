"""Build dist/research-brief.zip for uploading the skill to the Claude apps.

The archive contains one top-level folder named after the skill (the apps require the
folder name to match the skill name), without caches. Run from anywhere:

    python tools/build_skill_zip.py
"""
from __future__ import annotations

import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = "research-brief"
SKILL_DIR = ROOT / "skills" / SKILL
OUT = ROOT / "dist" / f"{SKILL}.zip"
SKIP_PARTS = {"__pycache__", ".pytest_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


def main() -> int:
    if not (SKILL_DIR / "SKILL.md").exists():
        print(f"SKILL.md not found in {SKILL_DIR}", file=sys.stderr)
        return 2
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(
        p for p in SKILL_DIR.rglob("*")
        if p.is_file() and not (set(p.parts) & SKIP_PARTS) and p.suffix not in SKIP_SUFFIXES
    )
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            zf.write(path, Path(SKILL) / path.relative_to(SKILL_DIR))
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.1f} KB, {len(files)} files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
