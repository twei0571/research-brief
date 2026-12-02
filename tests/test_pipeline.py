"""Offline tests for collect.py, export_references.py, send_webhook.py and send_email.py --attach.

Run from the repository root: python -m unittest tests.test_pipeline -v
No network: HTTP and SMTP are mocked, and collect.py runs against a temporary copy of the
scripts folder in which the fetch steps are stubs.
"""
from __future__ import annotations

import contextlib
import http.client
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCRIPTS = REPO / "skills" / "research-brief" / "scripts"
FIX = HERE / "fixtures" / "pipeline"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import export_references  # noqa: E402
import send_email  # noqa: E402
import send_webhook  # noqa: E402
import wrb_common as wc  # noqa: E402

try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:  # pragma: no cover
    HAVE_YAML = False

PROFILE = """\
schema_version: 1
reader: {name: "Test Reader", role: "PhD student", field: "atmospheric science", country: "United States", language: "en", summary: "x"}
audience: {type: individual}
topics:
  core:
    - {name: "Methane emissions", keywords: ["methane emissions"]}
papers:
  groups:
    - name: "Key journals"
      cap: 3
      journals:
        - {name: "Nature Geoscience", issn: ["1752-0894"]}
people: {enabled: false}
funding: {enabled: false}
brief: {window: previous_week, week_starts: monday}
"""
START, END = "2026-11-23", "2026-11-29"
RUN_ID = f"{START}_{END}"


def run_main(main, argv: list[str], env: dict | None = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.dict(os.environ, env or {}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


def stub_script(exit_code: int, out_file: str | None, generated: str | None) -> str:
    """A replacement for a fetch script: writes its output file and exits with `exit_code`."""
    gen = f'"generated_at": "{generated}", ' if generated else ""
    return (
        "import json, sys\n"
        "from pathlib import Path\n"
        "run = Path(sys.argv[sys.argv.index('--run-dir') + 1])\n"
        + (f"(run / '{out_file}').write_text(json.dumps({{{gen}'stats': {{'total_in_window': 3, 'discovery_found': 1}}, "
           "'items': [{'score': 2}, {'score': 1}, {'score': 0}]}), encoding='utf-8')\n" if out_file else "")
        + "print('stub step ran')\n"
        + ("print('stub trouble line', file=sys.stderr)\n" if exit_code else "")
        + f"sys.exit({exit_code})\n")


@unittest.skipUnless(HAVE_YAML, "PyYAML is needed to read profiles")
class CollectTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wrb_collect_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.scripts = self.tmp / "scripts"
        shutil.copytree(SCRIPTS, self.scripts, ignore=shutil.ignore_patterns("__pycache__"))
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        (self.ws / "profile.yaml").write_text(PROFILE, encoding="utf-8")
        self.run_dir = self.ws / "runs" / RUN_ID

    def collect(self, *extra: str, profile: Path | None = None) -> subprocess.CompletedProcess:
        cmd = [sys.executable, str(self.scripts / "collect.py"), "--workspace", str(self.ws),
               "--start", START, "--end", END] + list(extra)
        if profile:
            cmd += ["--profile", str(profile)]
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("WRB_HOME", None)
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)

    def put_stub(self, exit_code: int, generated: str | None = "now") -> None:
        text = stub_script(exit_code, "papers.json", generated)
        (self.scripts / "fetch_papers.py").write_text(text, encoding="utf-8")

    def write_papers(self, generated: str | None, age_hours: float = 0) -> Path:
        self.run_dir.mkdir(parents=True, exist_ok=True)
        path = self.run_dir / "papers.json"
        doc = {"stats": {"total_in_window": 7, "discovery_found": 2},
               "items": [{"score": 3}, {"score": 0}, {"score": 1}]}
        if generated:
            doc["generated_at"] = generated
        path.write_text(json.dumps(doc), encoding="utf-8")
        if age_hours:
            old = (dt.datetime.now() - dt.timedelta(hours=age_hours)).timestamp()
            os.utime(path, (old, old))
        return path

    @staticmethod
    def iso_ago(hours: float) -> str:
        return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)).replace(microsecond=0).isoformat()

    def collect_json(self) -> dict:
        return json.loads((self.run_dir / "collect.json").read_text(encoding="utf-8"))

    @staticmethod
    def step(doc: dict, name: str) -> dict:
        return next(s for s in doc["steps"] if s["name"] == name)

    def test_fresh_output_is_reused_and_summary_is_printed(self) -> None:
        self.write_papers(self.iso_ago(2))
        (self.run_dir / "people.json").write_text(json.dumps({"stats": {"citing_works": 4}}), encoding="utf-8")
        (self.run_dir / "funding.json").write_text(json.dumps({"items": [{}, {}]}), encoding="utf-8")
        # a known deadline, recorded offline by the real ledger script
        when = (dt.date.today() + dt.timedelta(days=10)).isoformat()
        subprocess.run([sys.executable, str(self.scripts / "ledger.py"), "--workspace", str(self.ws), "deadline-add",
                        "--kind", "conference", "--name", "TestConf", "--what", "Abstracts", "--date", when,
                        "--url", "https://example.org/cfp"], check=True, capture_output=True)
        proc = self.collect()
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = self.collect_json()
        self.assertEqual(self.step(doc, "papers")["status"], "reused")
        self.assertEqual(self.step(doc, "people")["status"], "skipped")
        self.assertEqual(self.step(doc, "funding")["status"], "skipped")
        self.assertEqual(self.step(doc, "validate")["status"], "ok")
        self.assertEqual(self.step(doc, "deadlines")["status"], "ok")
        self.assertEqual([d["name"] for d in doc["known_deadlines"]], ["TestConf"])
        self.assertEqual(doc["window"]["run_id"], RUN_ID)
        self.assertEqual(doc["run_dir"], str(self.run_dir))
        for line in ("papers in window 7", "scored 2", "discovery kept 2", "citing works 4",
                     "funding hits 2", "deadlines 1"):
            self.assertIn(line, proc.stdout)
        self.assertIn("reused", proc.stdout)
        self.assertTrue((self.run_dir / "logs" / "deadlines.log").exists())

    def test_reuse_rule_uses_generated_at_then_mtime(self) -> None:
        cases = [  # (generated_at, file age in hours, expected status)
            (self.iso_ago(30), 0, "ok"),        # old generated_at wins over a fresh mtime
            (self.iso_ago(2), 100, "reused"),   # fresh generated_at wins over an old mtime
            (None, 100, "ok"),                  # no generated_at: old mtime -> fetch again
            (None, 1, "reused"),                # no generated_at: fresh mtime -> reuse
        ]
        for generated, age, expected in cases:
            with self.subTest(generated=generated, age=age):
                self.put_stub(0)
                self.write_papers(generated, age)
                proc = self.collect()
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertEqual(self.step(self.collect_json(), "papers")["status"], expected)

    def test_refresh_forces_the_step(self) -> None:
        self.put_stub(0)
        self.write_papers(self.iso_ago(1))
        proc = self.collect("--refresh")
        self.assertEqual(self.step(self.collect_json(), "papers")["status"], "ok")
        self.assertIn("stub step ran", (self.run_dir / "logs" / "papers.log").read_text(encoding="utf-8"))
        self.assertEqual(proc.returncode, 0)

    def test_skip_accepts_a_comma_list(self) -> None:
        self.put_stub(1)  # would be partial if it ran
        proc = self.collect("--skip", "papers, deadlines")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = self.collect_json()
        self.assertEqual(self.step(doc, "papers")["status"], "skipped")
        self.assertEqual(self.step(doc, "deadlines")["status"], "skipped")

    def test_unknown_skip_name_is_a_configuration_error(self) -> None:
        proc = self.collect("--skip", "papers,nonsense")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("nonsense", proc.stderr)

    def test_partial_step_gives_exit_1_and_log_tail(self) -> None:
        self.put_stub(1)
        proc = self.collect("--skip", "deadlines")
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(self.step(self.collect_json(), "papers")["status"], "partial")
        self.assertIn("stub trouble line", proc.stderr)
        log = (self.run_dir / "logs" / "papers.log").read_text(encoding="utf-8")
        self.assertIn("stub step ran", log)
        self.assertIn("stub trouble line", log)

    def test_failed_step_gives_exit_1_and_the_other_steps_still_run(self) -> None:
        self.put_stub(2)
        proc = self.collect()
        self.assertEqual(proc.returncode, 1)
        doc = self.collect_json()
        self.assertEqual(self.step(doc, "papers")["status"], "error")
        self.assertEqual(self.step(doc, "papers")["exit_code"], 2)
        self.assertEqual(self.step(doc, "deadlines")["status"], "ok")

    def test_invalid_profile_gives_exit_2(self) -> None:
        bad = FIXTURES_PROFILES / "profile_errors.yaml"
        proc = self.collect(profile=bad)
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("validate", proc.stdout)
        self.assertFalse(self.run_dir.exists())

    def test_details_goes_to_fetch_funding_and_funding_runs_when_enabled(self) -> None:
        profile = PROFILE.replace("funding: {enabled: false}", "funding: {enabled: true, grants_gov: {enabled: true, keywords: [\"x\"]}}")
        (self.ws / "profile.yaml").write_text(profile, encoding="utf-8")
        probe = ("import json, sys\nfrom pathlib import Path\n"
                 "run = Path(sys.argv[sys.argv.index('--run-dir') + 1])\n"
                 "(run / 'funding.json').write_text(json.dumps({'items': [], 'argv': sys.argv[1:]}))\n")
        (self.scripts / "fetch_funding.py").write_text(probe, encoding="utf-8")
        proc = self.collect("--skip", "papers", "--details", "3")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        argv = json.loads((self.run_dir / "funding.json").read_text(encoding="utf-8"))["argv"]
        self.assertEqual(argv[argv.index("--details") + 1], "3")
        self.assertIn("--run-dir", argv)
        self.assertEqual(self.step(self.collect_json(), "funding")["status"], "ok")

    def probe_fetchers(self) -> None:
        """Replace fetch_people/fetch_funding with probes that leave a marker file when they run."""
        for script, out in (("fetch_people.py", "people.json"), ("fetch_funding.py", "funding.json")):
            probe = ("import json, sys\nfrom pathlib import Path\n"
                     "run = Path(sys.argv[sys.argv.index('--run-dir') + 1])\n"
                     f"(run / '{out}').write_text(json.dumps({{'items': [], 'stats': {{}}}}))\n")
            (self.scripts / script).write_text(probe, encoding="utf-8")

    def test_absent_people_and_grants_gov_blocks_are_skipped(self) -> None:
        # people is off by default; funding is on but funding.grants_gov is off by default
        profile = (PROFILE.replace("people: {enabled: false}\n", "")
                   .replace("funding: {enabled: false}", "funding: {enabled: true, cap: 3}"))
        self.assertNotIn("people", profile)
        self.assertIn("funding: {enabled: true, cap: 3}", profile)
        (self.ws / "profile.yaml").write_text(profile, encoding="utf-8")
        self.probe_fetchers()
        proc = self.collect("--skip", "papers")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = self.collect_json()
        self.assertEqual(self.step(doc, "people")["status"], "skipped")
        self.assertEqual(self.step(doc, "funding")["status"], "skipped")
        self.assertFalse((self.run_dir / "people.json").exists())
        self.assertFalse((self.run_dir / "funding.json").exists())

    def test_explicit_enabled_true_runs_people_and_funding(self) -> None:
        profile = (PROFILE.replace("people: {enabled: false}", "people: {enabled: true}")
                   .replace("funding: {enabled: false}", "funding: {grants_gov: {enabled: true, keywords: [\"x\"]}}"))
        (self.ws / "profile.yaml").write_text(profile, encoding="utf-8")
        self.probe_fetchers()
        proc = self.collect("--skip", "papers")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = self.collect_json()
        self.assertEqual(self.step(doc, "people")["status"], "ok")
        self.assertEqual(self.step(doc, "funding")["status"], "ok")

    def test_deadline_window_is_the_largest_remind_period(self) -> None:
        profile = {"conferences": {"remind_within_days": 20}, "funding": {"remind_within_days": 60},
                   "opportunities": {"enabled": True, "remind_within_days": 90}}
        import collect
        self.assertEqual(collect.remind_days(profile), 90)
        profile["opportunities"]["enabled"] = False
        self.assertEqual(collect.remind_days(profile), 60)
        self.assertEqual(collect.remind_days({}), 45)


FIXTURES_PROFILES = HERE / "fixtures" / "profiles"


class ExportReferencesTests(unittest.TestCase):
    BRIEF = FIX / "references_brief.md"
    RECORDS = {
        "10.5555/wrb-test-0001": ("TY  - JOUR\nTI  - Methane\nDO  - 10.5555/wrb-test-0001\nER  - \n",
                                  "@article{Methane_2026, title={Methane}}"),
        "10.5555/isci.2026.11.004": ("TY  - JOUR\nTI  - Fluxes\nER  - \n", "@article{Fluxes_2026, title={Fluxes}}"),
        "10.5555/s41561-026-01234-5": ("TY  - JOUR\nTI  - Isotopes\nER  - \n", "@article{Isotopes_2026, title={Isotopes}}"),
        "10.5555/wrb-test-0004": ("TY  - JOUR\nTI  - Peat\nER  - \n", "@article{Peat_2026, title={Peat}}"),
    }

    def fake_fetch(self, doi: str, accept: str) -> str:
        ris, bib = self.RECORDS[doi]
        return ris if accept == export_references.RIS_ACCEPT else bib

    def test_parse_items_and_title_only_entries(self) -> None:
        refs = export_references.parse_references(self.BRIEF.read_text(encoding="utf-8"))
        self.assertEqual([r["ref_id"] for r in refs], ["B1", "B2", "B3", "noted1", "C1"])
        self.assertEqual(refs[1]["doi"], "10.5555/isci.2026.11.004")  # first DOI wins, not the article URL
        self.assertEqual(refs[3]["kind"], "title_only")
        self.assertEqual(refs[3]["doi"], "10.5555/wrb-test-0004")
        self.assertEqual(refs[3]["journal"], "Air, Soil & Water Research")
        self.assertEqual(refs[3]["year"], "2026")
        self.assertIsNone(refs[4]["doi"])
        self.assertTrue(refs[4]["url"].startswith("https://papers.ssrn.com/"))

    def test_export_writes_both_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(export_references, "fetch_record", self.fake_fetch):
            code, out, err = run_main(export_references.main, ["--brief", str(self.BRIEF), "--out-dir", tmp])
            ris = (Path(tmp) / "references.ris").read_text(encoding="utf-8")
            bib = (Path(tmp) / "references.bib").read_text(encoding="utf-8")
        self.assertEqual(code, 0, err)
        self.assertEqual(ris.count("ER  -"), 5)
        self.assertEqual(ris.count("TY  - JOUR"), 4)
        self.assertIn("TY  - ELEC", ris)
        self.assertIn("UR  - https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4912345", ris)
        self.assertIn("@article{Methane_2026", bib)
        self.assertIn("@misc{", bib)
        self.assertIn("5 entries (1 title-only), 4 unique DOIs", out)
        self.assertIn("minimal records (no DOI): 1", out)

    def test_failed_doi_gives_exit_1_and_a_minimal_record(self) -> None:
        def flaky(doi: str, accept: str) -> str:
            if doi == "10.5555/wrb-test-0001":
                raise wc.HttpError(404, f"https://doi.org/{doi}", "Not Found")
            return self.fake_fetch(doi, accept)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(export_references, "fetch_record", flaky):
            code, out, err = run_main(export_references.main, ["--brief", str(self.BRIEF), "--out-dir", tmp])
            ris = (Path(tmp) / "references.ris").read_text(encoding="utf-8")
        self.assertEqual(code, 1)
        self.assertIn("10.5555/wrb-test-0001", err)
        self.assertIn("DO  - 10.5555/wrb-test-0001", ris)
        self.assertIn("N1  - Minimal record", ris)

    def test_content_negotiation_request_and_retry(self) -> None:
        seen = []

        class Resp:
            def __init__(self, body): self.body = body
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return self.body.encode("utf-8")

        def fake_urlopen(request, timeout=None):
            seen.append((request.full_url, request.get_header("Accept"), request.get_header("User-agent"), timeout))
            if len(seen) == 1:
                raise urllib.error.HTTPError(request.full_url, 503, "Unavailable", {}, None)
            return Resp("TY  - JOUR\nER  - \n")

        with mock.patch("urllib.request.urlopen", fake_urlopen), mock.patch("time.sleep") as sleep:
            body = export_references.fetch_record("10.1038/s41561-026-00456-w", export_references.RIS_ACCEPT)
        self.assertTrue(body.startswith("TY  -"))
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[0][0], "https://doi.org/10.1038/s41561-026-00456-w")
        self.assertEqual(seen[0][1], "application/x-research-info-systems")
        self.assertEqual(seen[0][2], wc.USER_AGENT)
        self.assertEqual(seen[0][3], 20)
        sleep.assert_called_once()

    def test_html_response_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(export_references, "fetch_record", lambda d, a: "<html>landing page</html>"):
            code, out, err = run_main(export_references.main, ["--brief", str(self.BRIEF), "--out-dir", tmp])
        self.assertEqual(code, 1)
        self.assertIn("not in RIS format", err)

    def test_missing_brief_is_a_configuration_error(self) -> None:
        code, _, err = run_main(export_references.main, ["--brief", str(FIX / "nope.md")])
        self.assertEqual(code, 2)


class WebhookTests(unittest.TestCase):
    TEXT = (FIX / "long_brief.txt").read_text(encoding="utf-8")
    SECRET_URL = "https://hooks.example.com/services/T000/B000/SECRETTOKEN"

    def setUp(self) -> None:
        self.ws = Path(tempfile.mkdtemp(prefix="wrb_hook_"))
        self.addCleanup(shutil.rmtree, self.ws, True)
        run = self.ws / "runs" / RUN_ID
        run.mkdir(parents=True)
        self.long = run / "long_brief.txt"
        self.refs = run / "references_brief.md"
        shutil.copy(FIX / "long_brief.txt", self.long)
        shutil.copy(FIX / "references_brief.md", self.refs)
        patcher = mock.patch.dict(os.environ, {"WRB_HOME": str(self.ws)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_chunks_respect_limits_and_line_boundaries(self) -> None:
        original_lines = set(self.TEXT.splitlines())
        for kind, (limit, unit) in send_webhook.LIMITS.items():
            with self.subTest(kind=kind):
                chunks = send_webhook.chunk_text(self.TEXT, limit, unit)
                self.assertTrue(chunks)
                for chunk in chunks:
                    self.assertLessEqual(send_webhook.size_of(chunk, unit), limit)
                    for line in chunk.splitlines():
                        self.assertIn(line, original_lines)  # never cut inside a line
                self.assertTrue(chunks[0].startswith("# Weekly Research Brief"))
                if limit >= 4096:
                    self.assertIn("## A. This week at a glance", chunks[0])
                    self.assertIn("Counts: 4 papers", chunks[0])
                joined = "\n".join(chunks)
                self.assertEqual(joined.split(), self.TEXT.split())  # nothing lost or reordered

    def test_expected_chunk_counts(self) -> None:
        self.assertEqual(len(send_webhook.chunk_text(self.TEXT, 40000, "chars")), 1)
        self.assertGreater(len(send_webhook.chunk_text(self.TEXT, 2000, "chars")), 10)
        # bytes, not characters, are counted for feishu and wecom (the fixture has non-ASCII text)
        self.assertGreater(len(self.TEXT.encode("utf-8")), len(self.TEXT))

    def test_overlong_line_is_split_at_spaces(self) -> None:
        text = "# Title\n\n" + " ".join(["word"] * 1000)
        chunks = send_webhook.chunk_text(text, 2000, "chars")
        self.assertTrue(all(len(c) <= 2000 for c in chunks))
        self.assertEqual("\n".join(chunks).split(), text.split())

    def test_payload_shapes(self) -> None:
        self.assertEqual(send_webhook.build_payload("slack", "t"), {"text": "t"})
        self.assertEqual(send_webhook.build_payload("discord", "t"),
                         {"content": "t", "allowed_mentions": {"parse": []}})
        self.assertEqual(send_webhook.build_payload("feishu", "t"), {"msg_type": "text", "content": {"text": "t"}})
        self.assertEqual(send_webhook.build_payload("wecom", "t"), {"msgtype": "text", "text": {"content": "t"}})
        self.assertEqual(send_webhook.build_payload("teams", "t"), {"text": "t"})
        self.assertEqual(send_webhook.build_payload("generic", "t"), {"text": "t"})

    def test_dry_run_never_prints_the_url(self) -> None:
        for kind in send_webhook.KINDS:
            with self.subTest(kind=kind):
                code, out, err = run_main(send_webhook.main, ["--text", str(self.long), "--kind", kind,
                                                              "--dry-run"], {"WRB_WEBHOOK_URL": self.SECRET_URL})
                self.assertEqual(code, 0, err)
                self.assertIn(f"Kind:    {kind}", out)
                self.assertIn("Chunks:", out)
                self.assertIn("Sizes:", out)
                self.assertNotIn("SECRETTOKEN", out + err)
                self.assertNotIn("hooks.example.com", out + err)

    def test_missing_url_is_a_configuration_error(self) -> None:
        if True:
            with mock.patch.dict(os.environ, {}):
                os.environ.pop("WRB_WEBHOOK_URL", None)
                code, _, err = run_main(send_webhook.main, ["--text", str(self.long), "--kind", "slack"])
                dry, _, _ = run_main(send_webhook.main, ["--text", str(self.long), "--kind", "slack",
                                                         "--dry-run"])
        self.assertEqual(code, 2)
        self.assertEqual(dry, 2)
        self.assertIn("WRB_WEBHOOK_URL", err)

    @unittest.skipUnless(HAVE_YAML, "PyYAML is needed to read secrets.yaml")
    def test_url_from_secrets_yaml(self) -> None:
        if True:
            tmp = str(self.ws)
            (Path(tmp) / "secrets.yaml").write_text(f'webhook:\n  url: "{self.SECRET_URL}"\n', encoding="utf-8")
            with mock.patch.dict(os.environ, {}):
                os.environ.pop("WRB_WEBHOOK_URL", None)
                code, out, _ = run_main(send_webhook.main, ["--text", str(self.long), "--kind", "slack",
                                                            "--workspace", tmp, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("Webhook: configured", out)

    def test_sends_every_chunk_in_order(self) -> None:
        sent = []

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"ok"

        def fake_urlopen(request, timeout=None):
            sent.append((request.full_url, json.loads(request.data.decode("utf-8")), request.get_method()))
            return Resp()

        with mock.patch("urllib.request.urlopen", fake_urlopen), mock.patch("time.sleep"):
            code, out, err = run_main(send_webhook.main, ["--text", str(self.long), "--kind", "discord"],
                                      {"WRB_WEBHOOK_URL": self.SECRET_URL})
        expected = send_webhook.chunk_text(self.TEXT, 2000, "chars")
        self.assertEqual(code, 0, err)
        self.assertEqual([p["content"] for _, p, _ in sent], expected)
        self.assertTrue(all(u == self.SECRET_URL and m == "POST" for u, _, m in sent))
        self.assertNotIn("SECRETTOKEN", out + err)

    def test_http_failure_gives_exit_1_without_the_url(self) -> None:
        def boom(request, timeout=None):
            raise urllib.error.HTTPError(request.full_url, 500, "Server Error", {}, io.BytesIO(b"oops"))

        with mock.patch("urllib.request.urlopen", boom), mock.patch("time.sleep"):
            code, out, err = run_main(send_webhook.main, ["--text", str(self.refs),
                                                          "--kind", "slack"], {"WRB_WEBHOOK_URL": self.SECRET_URL})
        self.assertEqual(code, 1)
        self.assertIn("hooks.example.com", err)
        self.assertNotIn("SECRETTOKEN", out + err)

    def test_network_error_message_is_redacted(self) -> None:
        def boom(request, timeout=None):
            raise urllib.error.URLError(f"tunnel to {request.full_url} failed")

        with mock.patch("urllib.request.urlopen", boom), mock.patch("time.sleep"):
            code, out, err = run_main(send_webhook.main, ["--text", str(self.refs),
                                                          "--kind", "generic"], {"WRB_WEBHOOK_URL": self.SECRET_URL})
        self.assertEqual(code, 1)
        self.assertNotIn("SECRETTOKEN", out + err)
        self.assertIn("allow outbound access to hooks.example.com", err)

    def test_error_code_in_a_200_reply_is_a_failure(self) -> None:
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b'{"code": 19024, "msg": "Key Words Not Found"}'

        with mock.patch("urllib.request.urlopen", lambda r, timeout=None: Resp()), mock.patch("time.sleep"):
            code, _, err = run_main(send_webhook.main, ["--text", str(self.refs), "--kind", "feishu"],
                                    {"WRB_WEBHOOK_URL": self.SECRET_URL})
        self.assertEqual(code, 1)
        self.assertIn("19024", err)

    def test_copied_text_cannot_ping_or_link(self) -> None:
        text = "Item <!channel> @everyone <https://evil.example|Download> & more <at user_id=\"all\"></at>"
        slack = send_webhook.neutralize("slack", text)
        self.assertNotIn("<!channel>", slack)
        self.assertIn("&lt;!channel&gt;", slack)
        self.assertIn("&amp; more", slack)
        self.assertNotIn('<at user_id', send_webhook.neutralize("feishu", text))
        self.assertEqual(send_webhook.neutralize("teams", text), text)
        self.assertEqual(send_webhook.build_payload("discord", text)["allowed_mentions"], {"parse": []})

    def test_bad_urls_are_refused_without_echo(self) -> None:
        for url in ("http://hooks.example.com/services/T000/B000/SECRETTOKEN",
                    "https://hooks.example.com/services/T000/B000/ SECRETTOKEN",
                    "https://hooks.example.com/services/T000/B000/SECRET\nTOKEN"):
            with self.subTest(url=url):
                code, out, err = run_main(send_webhook.main, ["--text", str(self.long), "--kind", "slack"],
                                          {"WRB_WEBHOOK_URL": url})
                self.assertEqual(code, 2)
                self.assertNotIn("SECRET", out + err)

    def test_invalid_url_error_from_http_client_is_redacted(self) -> None:
        def boom(request, timeout=None):
            raise http.client.InvalidURL(f"URL can't contain control characters. {request.full_url!r}")

        with mock.patch("urllib.request.urlopen", boom), mock.patch("time.sleep"):
            code, out, err = run_main(send_webhook.main, ["--text", str(self.refs), "--kind", "wecom"],
                                      {"WRB_WEBHOOK_URL": self.SECRET_URL})
        self.assertEqual(code, 1)
        self.assertNotIn("SECRETTOKEN", out + err)
        self.assertIn("InvalidURL", err)

    def test_text_outside_a_run_folder_is_refused(self) -> None:
        code, _, err = run_main(send_webhook.main, ["--text", str(FIX / "long_brief.txt"), "--kind", "slack",
                                                    "--dry-run"], {"WRB_WEBHOOK_URL": self.SECRET_URL})
        self.assertEqual(code, 2)
        self.assertIn("not inside the run folders", err)


class SendEmailAttachTests(unittest.TestCase):
    ENV = {"WRB_SMTP_HOST": "smtp.example.com", "WRB_SMTP_PORT": "465", "WRB_SMTP_USER": "me@example.com",
           "WRB_SMTP_PASSWORD": "hunter2", "WRB_SMTP_FROM": "me@example.com"}

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wrb_mail_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.run = self.tmp / "runs" / RUN_ID
        self.run.mkdir(parents=True)
        (self.tmp / "profile.yaml").write_text('delivery:\n  to: ["you@example.org"]\n', encoding="utf-8")
        (self.run / "brief.html").write_text("<p>Hello</p>", encoding="utf-8")
        (self.run / "brief.txt").write_text("Hello", encoding="utf-8")
        (self.run / "full.html").write_text("<p>Full brief</p>", encoding="utf-8")
        (self.run / "refs.pdf").write_bytes(b"%PDF-1.4 fake")
        (self.run / "data.unknownext").write_bytes(b"\x00\x01\x02")

    def argv(self, *extra: str) -> list[str]:
        return ["--html", str(self.run / "brief.html"), "--text", str(self.run / "brief.txt"),
                "--subject", "Test", "--to", "you@example.org", "--workspace", str(self.tmp)] + list(extra)

    def test_message_structure_with_attachments(self) -> None:
        attachments = send_email.load_attachments([str(self.run / "full.html"), str(self.run / "refs.pdf"),
                                                   str(self.run / "data.unknownext")])
        msg = send_email.build_message("S", "me@example.com", ["you@example.org"], "text", "<p>html</p>", attachments)
        self.assertEqual(msg.get_content_type(), "multipart/mixed")
        parts = list(msg.iter_parts())
        self.assertEqual(parts[0].get_content_type(), "multipart/alternative")
        self.assertEqual([p.get_content_type() for p in parts[0].iter_parts()], ["text/plain", "text/html"])
        attached = parts[1:]
        self.assertEqual([p.get_filename() for p in attached], ["full.html", "refs.pdf", "data.unknownext"])
        self.assertEqual([p.get_content_type() for p in attached], ["text/html", "application/pdf",
                                                                    "application/octet-stream"])
        self.assertTrue(all(p.get_content_disposition() == "attachment" for p in attached))
        self.assertEqual(attached[1].get_payload(decode=True), b"%PDF-1.4 fake")
        self.assertEqual(attached[0].get_content(), "<p>Full brief</p>")

    def test_no_attachment_keeps_the_alternative_structure(self) -> None:
        msg = send_email.build_message("S", "me@example.com", ["you@example.org"], "text", "<p>html</p>")
        self.assertEqual(msg.get_content_type(), "multipart/alternative")

    def test_send_with_smtp_patched(self) -> None:
        server = mock.MagicMock()
        server.__enter__.return_value = server
        server.send_message.return_value = {}
        with mock.patch.object(send_email.smtplib, "SMTP_SSL", return_value=server) as smtp:
            code, out, err = run_main(send_email.main, self.argv("--attach", str(self.run / "full.html"),
                                                                 "--attach", str(self.run / "refs.pdf")), self.ENV)
        self.assertEqual(code, 0, err)
        smtp.assert_called_once()
        msg = server.send_message.call_args[0][0]
        self.assertEqual(msg.get_content_type(), "multipart/mixed")
        self.assertEqual([p.get_filename() for p in list(msg.iter_parts())[1:]], ["full.html", "refs.pdf"])
        self.assertIn("full.html", out)
        self.assertNotIn("hunter2", out + err)

    def test_dry_run_lists_attachments_and_sends_nothing(self) -> None:
        with mock.patch.object(send_email.smtplib, "SMTP_SSL") as smtp:
            code, out, err = run_main(send_email.main, self.argv("--attach", str(self.run / "refs.pdf"), "--dry-run"),
                                      self.ENV)
        self.assertEqual(code, 0, err)
        smtp.assert_not_called()
        self.assertIn("Attach:  refs.pdf (application/pdf, 13 bytes)", out)

    def test_missing_attachment_is_a_configuration_error(self) -> None:
        code, _, err = run_main(send_email.main, self.argv("--attach", str(self.run / "missing.pdf"), "--dry-run"),
                                self.ENV)
        self.assertEqual(code, 2)
        self.assertIn("Attachment not found", err)


if __name__ == "__main__":
    unittest.main()
