"""Offline tests for tools/install.py. Every run installs under a temporary --home.

Run from the repository root: python -m unittest tests.test_install -v
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
INSTALL_PY = HERE.parent / "tools" / "install.py"

_spec = importlib.util.spec_from_file_location("wrb_install", INSTALL_PY)
install = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(install)

SOURCE = Path(install.SKILL_DIR)


def remove_link(path: Path) -> None:
    """Remove a symlink or junction itself, never what it points to."""
    try:
        os.unlink(path)
    except OSError:
        os.rmdir(path)


def links_supported(tmp: Path) -> bool:
    """True if this platform lets the current user create a directory symlink or junction."""
    target = tmp / "probe-target"
    target.mkdir()
    probe = tmp / "probe-link"
    try:
        install.make_link(probe, target)
    except OSError:
        return False
    finally:
        if os.path.lexists(probe):
            remove_link(probe)
        target.rmdir()
    return True


class InstallTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name) / "home"
        self.home.mkdir()

    def tearDown(self):
        # Remove links first so cleanup can never reach into the repository's skill folder.
        for name in install.TARGETS:
            dest = self.dest(name)
            if os.path.lexists(dest) and install.is_link(dest):
                remove_link(dest)
        self._tmp.cleanup()

    def dest(self, name: str) -> Path:
        return self.home / install.TARGETS[name] / install.SKILL

    def backups(self, name: str) -> list[Path]:
        """Backups for a target; also checks that none was left inside the skills folder."""
        self.assertEqual(list(self.dest(name).parent.glob("research-brief.bak-*")), [])
        return list((self.dest(name).parent.parent / install.BACKUP_DIR).glob("research-brief.bak-*"))

    def run_install(self, *args: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = install.main(["--home", str(self.home), *args])
        return code, out.getvalue() + err.getvalue()

    def installed(self) -> set[str]:
        return {name for name in install.TARGETS if os.path.lexists(self.dest(name))}

    # -- targets ------------------------------------------------------------

    def test_default_targets_agents_and_claude(self):
        code, out = self.run_install()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.installed(), {"agents", "claude"})
        for name in ("agents", "claude"):
            self.assertTrue((self.dest(name) / "SKILL.md").is_file())
            self.assertIn(f"{self.dest(name)}: installed copy", out)
        self.assertIn("Set up my research brief", out)
        self.assertIn("python -m pip install pyyaml", out)

    def test_target_all_installs_five(self):
        code, out = self.run_install("--target", "all")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.installed(), set(install.TARGETS))
        self.assertEqual(len(self.installed()), 5)

    def test_comma_and_repeated_targets(self):
        code, out = self.run_install("--target", "gemini, cursor", "--target", "copilot",
                                     "--target", "GEMINI")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.installed(), {"gemini", "cursor", "copilot"})
        self.assertEqual(out.count(": installed copy"), 3)

    def test_unknown_target_is_exit_2(self):
        code, _ = self.run_install("--target", "agents,emacs")
        self.assertEqual(code, 2)
        self.assertEqual(self.installed(), set())

    def test_copy_skips_caches(self):
        self.run_install("--target", "claude")
        names = {p.name for p in self.dest("claude").rglob("*")}
        self.assertNotIn("__pycache__", names)
        self.assertFalse(any(n.endswith(".pyc") for n in names))

    # -- existing destinations ---------------------------------------------

    def test_second_run_is_already_installed(self):
        self.run_install()
        # A cache written by running the installed scripts does not count as a difference.
        cache = self.dest("agents") / "scripts" / "__pycache__"
        cache.mkdir(parents=True, exist_ok=True)
        (cache / "x.cpython-311.pyc").write_bytes(b"\0")
        code, out = self.run_install()
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count(": already installed"), 2)

    def test_modified_destination_without_force_is_skipped(self):
        self.run_install("--target", "claude")
        skill_md = self.dest("claude") / "SKILL.md"
        skill_md.write_text("edited by hand\n", encoding="utf-8")
        code, out = self.run_install("--target", "claude")
        self.assertEqual(code, 1, out)
        self.assertIn("skipped", out)
        self.assertIn("--force", out)
        self.assertEqual(skill_md.read_text(encoding="utf-8"), "edited by hand\n")
        self.assertEqual(self.backups("claude"), [])

    def test_extra_file_counts_as_different(self):
        self.run_install("--target", "agents")
        (self.dest("agents") / "notes.txt").write_text("mine", encoding="utf-8")
        code, out = self.run_install("--target", "agents")
        self.assertEqual(code, 1, out)

    def test_force_backs_up_and_reinstalls(self):
        self.run_install("--target", "claude")
        (self.dest("claude") / "SKILL.md").write_text("edited by hand\n", encoding="utf-8")
        code, out = self.run_install("--target", "claude", "--force")
        self.assertEqual(code, 0, out)
        self.assertIn("replaced, backup at", out)
        backups = self.backups("claude")
        self.assertEqual(len(backups), 1)
        self.assertRegex(backups[0].name, r"^research-brief\.bak-\d{8}-\d{6}$")
        self.assertEqual((backups[0] / "SKILL.md").read_text(encoding="utf-8"), "edited by hand\n")
        self.assertEqual((self.dest("claude") / "SKILL.md").read_bytes(),
                         (SOURCE / "SKILL.md").read_bytes())
        code, out = self.run_install("--target", "claude", "--force")
        self.assertEqual(code, 0, out)
        self.assertIn("already installed", out)

    def test_dry_run_changes_nothing(self):
        code, out = self.run_install("--target", "all", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("Dry run", out)
        self.assertEqual(out.count(": would install copy"), 5)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_dry_run_with_force_keeps_existing(self):
        self.run_install("--target", "agents")
        (self.dest("agents") / "SKILL.md").write_text("edited\n", encoding="utf-8")
        code, out = self.run_install("--target", "agents", "--force", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("would replace, backup at", out)
        self.assertEqual((self.dest("agents") / "SKILL.md").read_text(encoding="utf-8"), "edited\n")
        self.assertEqual(self.backups("agents"), [])

    # -- links ----------------------------------------------------------------

    def test_link_resolves_to_source(self):
        if not links_supported(Path(self._tmp.name)):
            self.skipTest("this platform cannot create directory symlinks or junctions")
        code, out = self.run_install("--target", "claude", "--link")
        self.assertEqual(code, 0, out)
        self.assertIn("linked", out)
        dest = self.dest("claude")
        self.assertTrue(install.is_link(dest))
        self.assertTrue(install.same_path(dest, SOURCE))
        self.assertTrue((dest / "SKILL.md").is_file())
        code, out = self.run_install("--target", "claude", "--link")
        self.assertEqual(code, 0, out)
        self.assertIn("already installed (link", out)

    @unittest.skipUnless(os.name == "nt", "directory junctions are Windows-only")
    def test_link_falls_back_to_junction_on_windows(self):
        with mock.patch.object(install.os, "symlink", side_effect=OSError("no privilege")):
            code, out = self.run_install("--target", "cursor", "--link")
        self.assertEqual(code, 0, out)
        self.assertIn("junction", out)
        dest = self.dest("cursor")
        self.assertFalse(os.path.islink(dest))  # a junction, not a symlink
        self.assertTrue(install.is_link(dest))
        self.assertTrue(install.same_path(dest, SOURCE))
        self.assertTrue((dest / "SKILL.md").is_file())
        code, out = self.run_install("--target", "cursor", "--link")
        self.assertEqual(code, 0, out)
        self.assertIn("already installed (link", out)

    def test_dangling_link_counts_as_different(self):
        tmp = Path(self._tmp.name)
        if not links_supported(tmp):
            self.skipTest("this platform cannot create directory symlinks or junctions")
        gone = tmp / "gone"
        gone.mkdir()
        dest = self.dest("agents")
        dest.parent.mkdir(parents=True)
        install.make_link(dest, gone)
        gone.rmdir()
        code, out = self.run_install("--target", "agents")
        self.assertEqual(code, 1, out)
        self.assertIn("skipped", out)
        code, out = self.run_install("--target", "agents", "--force")
        self.assertEqual(code, 0, out)
        self.assertTrue((dest / "SKILL.md").is_file())
        backups = self.backups("agents")
        self.assertEqual(len(backups), 1)
        self.assertTrue(install.is_link(backups[0]))
        remove_link(backups[0])

    # -- missing source ---------------------------------------------------

    def test_missing_source_is_exit_2(self):
        missing = Path(self._tmp.name) / "no-such-checkout" / "skills" / install.SKILL
        with mock.patch.object(install, "SKILL_DIR", missing):
            code, out = self.run_install()
        self.assertEqual(code, 2, out)
        self.assertIn("Skill folder not found", out)
        self.assertEqual(self.installed(), set())

    def test_script_runs_as_a_program(self):
        """Smoke test the command line itself (dry run, temp home)."""
        result = subprocess.run(
            [sys.executable, str(INSTALL_PY), "--dry-run",
             "--home", str(self.home)],
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("would install copy", result.stdout)
        self.assertEqual(list(self.home.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
