"""Offline tests for ledger.py, render_brief.py, send_email.py and validate_profile.py.

Run from the repository root: python -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import copy
import html
import io
import json
import os
import re
import smtplib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SCRIPTS = REPO / "skills" / "research-brief" / "scripts"
FIXTURES = HERE / "fixtures"
SAMPLE_BRIEF = FIXTURES / "brief" / "sample_brief.md"
PROFILES = FIXTURES / "profiles"
EXAMPLES = REPO / "examples" / "profiles"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ledger  # noqa: E402
import render_brief  # noqa: E402
import send_email  # noqa: E402
import validate_profile  # noqa: E402

try:
    import yaml  # noqa: F401
    HAVE_YAML = True
except ImportError:  # pragma: no cover - CI installs PyYAML
    HAVE_YAML = False

RUN_ID = "2026-11-23_2026-11-29"
ITEM_IDS = ["B1", "B2", "B3", "C1", "E1", "F1", "G1", "H1"]               # `### [ID]` headings
TITLE_ONLY_IDS = ["Bt1", "Bt2"]                                               # "Also noted (title only)"
RECORDED_IDS = ["B1", "B2", "B3", "Bt1", "Bt2", "C1", "E1", "F1", "G1", "H1"]   # what the ledger records
SQUASH = re.compile(r"[\s#*_<>\[\]()=\-]+")             # markup and layout characters
MD_LINK_TARGET = re.compile(r"\]\((?:https?://|mailto:)[^\s()<>]*(?:\([^\s()<>]*\)[^\s()<>]*)*\)")


def run_main(module, argv):
    """Call module.main(argv); return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = module.main([str(a) for a in argv])
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


def sample_text() -> str:
    return SAMPLE_BRIEF.read_text(encoding="utf-8")


def squash(text: str) -> str:
    return SQUASH.sub("", text)


def visible_html_text(document: str) -> str:
    body = document.split("<body", 1)[1].split(">", 1)[1]
    return html.unescape(re.sub(r"<[^>]+>", " ", body))


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def put_brief(self, run_id: str = RUN_ID, text: str | None = None, folder: str | None = None) -> Path:
        path = self.ws / (folder or f"runs/{run_id}") / "brief.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(sample_text() if text is None else text, encoding="utf-8")
        return path

    def ledger(self, *argv):
        return run_main(ledger, ["--workspace", self.ws, *argv])

    def ledger_json(self, *argv):
        code, out, err = self.ledger(*argv)
        self.assertEqual(code, 0, err)
        return json.loads(out)


# ---------------------------------------------------------------------------
# ledger.py
# ---------------------------------------------------------------------------

class LedgerParsingTests(unittest.TestCase):
    def setUp(self):
        self.items = {i["item_id"]: i for i in ledger.parse_brief_items(sample_text())}

    def test_items_and_sections(self):
        self.assertEqual(list(self.items), RECORDED_IDS)
        self.assertEqual(self.items["B1"]["section"], "B. New papers: Key journals")
        self.assertEqual(self.items["Bt2"]["section"], "B. New papers: Key journals")
        self.assertEqual(self.items["C1"]["section"], "C. New papers: Field journals")     # D is omitted
        self.assertEqual(self.items["E1"]["section"], "E. Conferences")
        self.assertEqual(self.items["G1"]["section"], "G. Opportunities")
        self.assertEqual(self.items["H1"]["section"], "H. Policy and reports")

    def test_doi_else_first_url(self):
        b1, b2, c1 = self.items["B1"], self.items["B2"], self.items["C1"]
        self.assertEqual(b1["doi"], "10.5555/wrb-test-0001")
        self.assertEqual(b1["url"], "https://doi.org/10.5555/wrb-test-0001")
        self.assertEqual(b2["doi"], "10.5555/isci.2026.11.004")            # from "doi:..." text
        self.assertEqual(b2["url"], "https://www.cell.com/iscience/fulltext/S2589-0042(26)00412-3")
        self.assertIsNone(c1["doi"])                                       # item with a URL only
        self.assertEqual(c1["url"], "https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4912345")
        self.assertEqual(self.items["E1"]["url"], "https://wms2027.example.org/call-for-abstracts")
        self.assertEqual(self.items["F1"]["url"], "https://www.grants.gov/search-results-detail/360123")
        self.assertEqual(self.items["G1"]["url"], "https://www.nrel.gov/workforce/internships/"
                                                  "graduate-research-internship-methane-emissions-analysis.html")
        self.assertEqual(self.items["B3"]["doi"], "10.5555/s41561-026-01234-5")   # not the title-only DOIs below it

    def test_title_only_entries(self):
        first, second = self.items["Bt1"], self.items["Bt2"]
        self.assertEqual(first["title"], "Tidal restoration and methane release from diked salt marshes")
        self.assertEqual(first["doi"], "10.5555/wrb-test-0101")
        self.assertEqual(first["url"], "https://doi.org/10.5555/wrb-test-0101")
        self.assertEqual(second["title"], "Sulfate-rich porewater limits methanogenesis in brackish marshes")
        self.assertEqual(second["doi"], "10.5555/wrb-test-0102")
        self.assertEqual(self.items["C1"]["title"].split(":")[0], "Methane from beaver-pond wetlands")

    def test_title_only_forms_sections_without_letters_and_missing_sections(self):
        text = ("# Brief\n\n## C. Field journals\n\n### [C1] Last item has no link\n- **Summary:** text\n\n"
                "### Also noted (title only)\n\n"
                "- [First title](https://doi.org/10.5555/aa) · Journal A · Online 2026-11-20\n"
                "* [Second title](https://example.org/b) · Journal B\n\n"
                "Some other paragraph with 10.5555/not-recorded.\n\n"
                "- [Not a title-only entry](https://doi.org/10.5555/zz)\n\n"
                "## K. Merged\n\nAlso noted, title only:\n\n- [Third](https://doi.org/10.5555/cc) · Journal C\n\n"
                "## Plain section\n\nAlso noted (title only):\n- [Fourth](https://doi.org/10.5555/dd)\n")
        items = {i["item_id"]: i for i in ledger.parse_brief_items(text)}
        self.assertEqual(list(items), ["C1", "Ct1", "Ct2", "Kt1", "Xt1"])
        self.assertIsNone(items["C1"]["doi"])                    # the title-only list is not part of C1
        self.assertEqual(items["Ct1"]["doi"], "10.5555/aa")
        self.assertEqual(items["Ct2"]["doi"], None)
        self.assertEqual(items["Ct2"]["url"], "https://example.org/b")
        self.assertEqual(items["Kt1"]["section"], "K. Merged")
        self.assertEqual(items["Xt1"]["section"], "Plain section")

    def test_sections_may_be_missing_and_ids_may_come_from_any_letter(self):
        text = "# Brief\n\nIntro paragraph.\n\n## J. Also this week\n\n### [J1] One\n- **Source:** <https://example.org/1>\n"
        items = ledger.parse_brief_items(text)
        self.assertEqual([(i["item_id"], i["section"]) for i in items], [("J1", "J. Also this week")])

    def test_titles_keep_every_character(self):
        self.assertEqual(self.items["B3"]["title"],
                         "Clumped-isotope source attribution: Δ¹³CH₃D and δ¹³C-CH₄ separate microbial from thermogenic methane")
        self.assertTrue(self.items["H1"]["title"].startswith("湿地甲烷通量监测指南 (Guidelines"))
        self.assertEqual(self.items["E1"]["title"], "Wetland Methane Symposium 2027, Kraków: call for abstracts")

    def test_block_ends_at_next_heading_and_title_markup_is_removed(self):
        text = ("# Brief\n\n## B. Papers\n\n### [B1] _In situ_ study of **CH4** ebullition\n"
                "- **Source:** no link here\n\n## C. Other\n\nSee https://example.org/c and 10.5555/zzz\n\n"
                "### [C1] Next one\n- **Source:** <https://example.org/x>.\n\n```\n### [X1] not an item\n```\n")
        items = ledger.parse_brief_items(text)
        self.assertEqual([i["item_id"] for i in items], ["B1", "C1"])
        self.assertEqual(items[0]["title"], "In situ study of CH4 ebullition")
        self.assertIsNone(items[0]["doi"])
        self.assertIsNone(items[0]["url"])
        self.assertEqual(items[1]["section"], "C. Other")
        self.assertEqual(items[1]["url"], "https://example.org/x")

    def test_bilingual_heading_is_filed_under_its_first_language(self):
        text = ("# Brief\n\n## B. New papers: Key journals · 新论文：重点期刊\n\n"
                "### [B1] A title\n- **Source:** <https://doi.org/10.5555/abc>\n"
                "- **摘要:** 中文摘要。\n")
        items = ledger.parse_brief_items(text)
        self.assertEqual(items[0]["section"], "B. New papers: Key journals")
        self.assertEqual(items[0]["doi"], "10.5555/abc")


class LedgerCommandTests(WorkspaceCase):
    def records(self):
        return ledger.read_jsonl(self.ws / "ledger" / "reported.jsonl")

    def test_add_brief_is_idempotent(self):
        brief = self.put_brief()
        code, out, err = self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")  # workspace-relative
        self.assertEqual(code, 0, err)
        self.assertIn("added: 10", out)
        path = self.ws / "ledger" / "reported.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 10)
        first = json.loads(lines[0])
        self.assertEqual(set(first), {"run_id", "item_id", "section", "title", "doi", "url", "recorded_at"})
        self.assertEqual(first["run_id"], RUN_ID)
        self.assertIn("湿地甲烷通量监测指南", path.read_text(encoding="utf-8"))   # ensure_ascii=False
        code, out, _ = self.ledger("add-brief", "--brief", brief)
        self.assertEqual(code, 0)
        self.assertIn("added: 0", out)
        self.assertEqual(len(path.read_text(encoding="utf-8").splitlines()), 10)

    def test_run_id_from_title_flag_or_error(self):
        self.put_brief(folder="drafts")
        code, out, err = self.ledger("add-brief", "--brief", self.ws / "drafts" / "brief.md")
        self.assertEqual(code, 0, err)
        self.assertEqual({r["run_id"] for r in self.records()}, {RUN_ID})
        self.ledger("add-brief", "--brief", self.ws / "drafts" / "brief.md", "--run-id", "manual-test")
        self.assertEqual(len(self.records()), 20)
        self.put_brief(folder="other", text="# Brief without dates\n\n## B. X\n\n### [B1] T\n")
        code, _, err = self.ledger("add-brief", "--brief", self.ws / "other" / "brief.md")
        self.assertEqual(code, 2)
        self.assertIn("--run-id", err)

    def test_append_starts_on_a_fresh_line_after_a_cut_off_line(self):
        path = self.ws / "ledger" / "reported.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text('{"run_id": "x", "item_id": "B9"', encoding="utf-8")     # no newline, invalid
        self.put_brief()
        code, _, err = self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        self.assertEqual(code, 0, err)
        self.assertIn("line 1 is not valid JSON", err)
        warnings = io.StringIO()
        with contextlib.redirect_stderr(warnings):
            self.assertEqual(len(self.records()), 10)
        self.assertTrue(path.read_text(encoding="utf-8").splitlines()[1].startswith('{"run_id": "2026-11-23'))

    def test_seen(self):
        self.put_brief()
        self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        result = self.ledger_json(
            "seen",
            "--doi", "https://doi.org/10.5555/WRB-TEST-0001",
            "--doi", "10.9999/never-reported",
            "--url", "http://www.papers.ssrn.com/sol3/papers.cfm?abstract_id=4912345#top",
            "--url", "https://doi.org/10.5555/ISCI.2026.11.004",
            "--title", "CLUMPED-ISOTOPE source attribution Δ¹³CH₃D and δ¹³C CH₄ separate microbial from thermogenic methane!",
            "--title", "湿地甲烷通量监测指南（Guidelines for monitoring wetland methane fluxes, fictional example）",
            "--title", "湿地甲烷指南",
        )
        self.assertEqual([r["seen"] for r in result["results"]], [True, False, True, True, True, True, False])
        ids = [[m["item_id"] for m in r["matches"]] for r in result["results"]]
        self.assertEqual(ids, [["B1"], [], ["C1"], ["B2"], ["B3"], ["H1"], []])
        self.assertEqual(result["seen_count"], 5)
        title_only = self.ledger_json("seen", "--doi", "10.5555/WRB-TEST-0101",
                                      "--title", "Sulfate rich porewater limits methanogenesis in brackish marshes")
        self.assertEqual([[m["item_id"] for m in r["matches"]] for r in title_only["results"]], [["Bt1"], ["Bt2"]])
        code, _, err = self.ledger("seen")
        self.assertEqual(code, 2)

    def test_recent_orders_runs_by_window(self):
        self.put_brief()
        older = "# Weekly Research Brief | 2026-11-16 to 2026-11-22\n\n## B. Papers\n\n### [B1] Old one\n\n### [B2] Old two\n"
        self.put_brief("2026-11-16_2026-11-22", older)
        self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        self.ledger("add-brief", "--brief", "runs/2026-11-16_2026-11-22/brief.md")   # recorded later
        one = self.ledger_json("recent", "--runs", "1")
        self.assertEqual([r["run_id"] for r in one["runs"]], [RUN_ID])
        self.assertEqual(one["item_count"], 10)
        both = self.ledger_json("recent")
        self.assertEqual([r["run_id"] for r in both["runs"]], [RUN_ID, "2026-11-16_2026-11-22"])
        self.assertEqual(both["item_count"], 12)

    def add_deadline(self, kind, name, what, date, *extra):
        code, out, err = self.ledger("deadline-add", "--kind", kind, "--name", name, "--what", what,
                                     "--date", date, "--url", "https://example.org/deadline", *extra)
        self.assertEqual(code, 0, err)
        return out

    def test_deadlines_window_latest_wins_and_expiry(self):
        self.add_deadline("conference", "WMS 2027", "Abstract submission", "2027-01-10")
        self.add_deadline("funding", "DOE SCGSR", "2027 Solicitation 1", "2026-12-20", "--checked", "2026-11-30")
        self.add_deadline("conference", "AGU26", "Abstract deadline", "2026-11-20")           # past
        self.add_deadline("funding", "NSF GRFP", "Application", "2026-12-10", "--status", "closed")
        self.add_deadline("funding", "Sloan Foundation", "Letter of inquiry", "2027-03-30")  # too far ahead
        out = self.add_deadline("conference", "WMS 2027", "Abstract submission", "2027-01-12",
                                "--status", "changed", "--notes", "Extended by two days")
        self.assertIn("Replaces the earlier record: 2027-01-10", out)
        self.assertEqual(len((self.ws / "ledger" / "deadlines.jsonl").read_text(encoding="utf-8").splitlines()), 6)

        listed = self.ledger_json("deadline-list", "--from", "2026-12-01", "--within", "45")
        rows = [(d["key"], d["date"], d["status"], d["days_left"]) for d in listed["deadlines"]]
        self.assertEqual(rows, [
            ("funding-doe-scgsr-2027-solicitation-1", "2026-12-20", "open", 19),
            ("conference-wms-2027-abstract-submission", "2027-01-12", "changed", 42),
        ])
        self.assertEqual(listed["to"], "2027-01-15")
        conferences = self.ledger_json("deadline-list", "--from", "2026-12-01", "--kind", "conference")
        self.assertEqual([d["name"] for d in conferences["deadlines"]], ["WMS 2027"])
        everything = self.ledger_json("deadline-list", "--from", "2026-12-01", "--all")
        self.assertEqual([d["date"] for d in everything["deadlines"]],
                         ["2026-11-20", "2026-12-10", "2026-12-20", "2027-01-12", "2027-03-30"])

    def test_deadline_add_rejects_bad_input(self):
        base = ["deadline-add", "--kind", "conference", "--name", "X", "--what", "Y"]
        code, _, err = self.ledger(*base, "--date", "15/01/2027", "--url", "https://example.org")
        self.assertEqual(code, 2)
        self.assertIn("YYYY-MM-DD", err)
        code, _, _ = self.ledger(*base, "--date", "2027-01-15", "--url", "example.org")
        self.assertEqual(code, 2)


    def test_deadline_kind_opportunity(self):
        self.add_deadline("opportunity", "NREL internship", "Graduate research internship", "2027-01-31")
        self.add_deadline("funding", "DOE SCGSR", "2027 Solicitation 1", "2027-01-08")
        listed = self.ledger_json("deadline-list", "--from", "2026-12-01", "--within", "70", "--kind", "opportunity")
        self.assertEqual([(d["kind"], d["key"]) for d in listed["deadlines"]],
                         [("opportunity", "opportunity-nrel-internship-graduate-research-internship")])
        code, _, err = self.ledger("deadline-add", "--kind", "scholarship", "--name", "X", "--what", "Y",
                                   "--date", "2027-01-31", "--url", "https://example.org")
        self.assertEqual(code, 2)
        self.assertIn("invalid choice", err)

    def test_deadline_add_from_file(self):
        entries = [
            {"kind": "conference", "name": 'Workshop "$(touch pwned)" `touch pwned2`', "what": "Abstract; submission",
             "date": "2027-01-10", "url": "https://example.org/cfp?a=1&b=2", "checked": "2026-11-30"},
            {"kind": "opportunity", "name": "Summer school", "what": "Application", "date": "2027-01-20",
             "url": "https://example.org/school", "notes": "Students only"},
        ]
        path = self.ws / "runs" / RUN_ID / "deadlines.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(entries), encoding="utf-8")
        code, out, err = self.ledger("deadline-add", "--from-file", f"runs/{RUN_ID}/deadlines.json")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("Recorded "), 2)
        listed = self.ledger_json("deadline-list", "--from", "2026-12-01", "--within", "60")
        self.assertEqual([d["name"] for d in listed["deadlines"]], [entries[0]["name"], "Summer school"])
        self.assertFalse((self.ws / "pwned").exists())
        ledger_file = self.ws / "ledger" / "deadlines.jsonl"
        before = ledger_file.read_text(encoding="utf-8")
        bad = {"kind": "conference", "name": "X", "what": "Y", "date": "soon", "url": "https://example.org"}
        path.write_text(json.dumps([entries[1], bad]), encoding="utf-8")
        code, _, err = self.ledger("deadline-add", "--from-file", str(path))
        self.assertEqual(code, 2)
        self.assertIn("date (entry 2)", err)
        self.assertEqual(ledger_file.read_text(encoding="utf-8"), before)      # nothing written
        code, _, err = self.ledger("deadline-add", "--from-file", str(path), "--name", "X")
        self.assertEqual(code, 2)
        self.assertIn("not both", err)
        code, _, err = self.ledger("deadline-add", "--kind", "conference", "--name", "X")
        self.assertEqual(code, 2)
        self.assertIn("missing: --what, --date, --url", err)

    def test_seen_from_file(self):
        self.put_brief()
        self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        query = {"doi": "10.5555/WRB-TEST-0001",
                 "title": ["湿地甲烷通量监测指南（Guidelines for monitoring wetland methane fluxes, fictional example）",
                           "Never reported $(whoami)"]}
        (self.ws / "seen.json").write_text(json.dumps(query, ensure_ascii=False), encoding="utf-8")
        result = self.ledger_json("seen", "--from-file", "seen.json",
                                  "--url", "https://doi.org/10.5555/ISCI.2026.11.004")
        self.assertEqual([(r["type"], r["seen"]) for r in result["results"]],
                         [("doi", True), ("url", True), ("title", True), ("title", False)])
        (self.ws / "seen.json").write_text('{"titles": ["x"]}', encoding="utf-8")
        code, _, err = self.ledger("seen", "--from-file", "seen.json")
        self.assertEqual(code, 2)
        self.assertIn("doi, url and/or title", err)

    def feedback_records(self):
        return ledger.read_jsonl(self.ws / "ledger" / "feedback.jsonl")

    def test_feedback_round_trip(self):
        self.put_brief()
        older = ("# Weekly Research Brief | 2026-11-16 to 2026-11-22\n\n## B. Papers\n\n"
                 "### [B1] Old one\n- **Source:** <https://doi.org/10.5555/old-1>\n")
        self.put_brief("2026-11-16_2026-11-22", older)
        self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        self.ledger("add-brief", "--brief", "runs/2026-11-16_2026-11-22/brief.md")
        code, out, err = self.ledger("feedback", "--run-id", "latest", "--more", "B2,C1", "--less", "h1",
                                     "--note", "fewer policy items, more methods")
        self.assertEqual(code, 0, err)
        self.assertIn("more 2 · less 1", out)
        code, _, _ = self.ledger("feedback", "--run-id", "2026-11-16_2026-11-22", "--more", "B1")
        self.assertEqual(code, 0)
        records = self.feedback_records()
        self.assertEqual(len(records), 2)
        first = records[0]
        self.assertEqual(first["run_id"], RUN_ID)                       # latest = newest window, not last recorded
        self.assertEqual([m["item_id"] for m in first["more"]], ["B2", "C1"])
        self.assertEqual(first["more"][0]["doi"], "10.5555/isci.2026.11.004")
        self.assertEqual(first["more"][1], {"item_id": "C1", "doi": None,
                                            "title": "Methane from beaver-pond wetlands: a bottom-up inventory "
                                                     "of 41 ponds in Québec and Ontario"})
        self.assertEqual([m["item_id"] for m in first["less"]], ["H1"])    # case-insensitive match, stored as recorded
        self.assertEqual(first["note"], "fewer policy items, more methods")
        self.assertEqual(set(first), {"run_id", "more", "less", "note", "recorded_at"})
        self.assertEqual(records[1]["less"], [])
        listed = self.ledger_json("feedback-list", "--runs", "1")
        self.assertEqual(listed["run_ids"], [RUN_ID])
        self.assertEqual(listed["count"], 1)
        self.assertEqual(listed["feedback"][0]["more"][0]["item_id"], "B2")
        self.assertEqual(self.ledger_json("feedback-list")["count"], 2)

    def test_feedback_rejects_bad_input_and_flags_unknown_ids(self):
        self.put_brief()
        self.ledger("add-brief", "--brief", f"runs/{RUN_ID}/brief.md")
        code, _, err = self.ledger("feedback", "--run-id", RUN_ID)
        self.assertEqual(code, 2)
        self.assertIn("--more", err)
        code, _, err = self.ledger("feedback", "--run-id", RUN_ID, "--more", "B1", "--less", "B1")
        self.assertEqual(code, 2)
        code, _, err = self.ledger("feedback", "--run-id", RUN_ID, "--more", "B1", "--less", "Z9")
        self.assertEqual(code, 1)                     # recorded, but Z9 is not in the run
        self.assertIn("Z9", err)
        self.assertIsNone(self.feedback_records()[0]["less"][0]["title"])
        empty = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(empty, ignore_errors=True))
        code, _, err = run_main(ledger, ["--workspace", empty, "feedback", "--run-id", "latest", "--more", "B1"])
        self.assertEqual(code, 2)
        self.assertIn("no latest run", err)


# ---------------------------------------------------------------------------
# render_brief.py
# ---------------------------------------------------------------------------

AUTOLINK = re.compile(r"<(https?://[^\s<>]+)>")
BARE_URL = re.compile(r"https?://[^\s<>]+")


def expected_visible(md: str) -> str:
    """The Markdown as a reader sees it in HTML: link targets gone, URL texts shortened."""
    md = MD_LINK_TARGET.sub("]", md)
    md = AUTOLINK.sub(lambda m: render_brief.link_label(m.group(1)), md)
    return BARE_URL.sub(lambda m: render_brief.link_label(m.group(0)), md)


def item_boxes(doc: str) -> list[str]:
    return re.findall(r'<div class="it">.*?</div>', doc, re.S)


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.md = sample_text()
        blocks = render_brief.parse_blocks(cls.md)
        cls.html = render_brief.render_html(blocks)
        cls.text = render_brief.render_text(blocks)
        cls.titles = re.findall(r"^### \[(\w+)\] (.+)$", cls.md, re.M)

    def test_html_document_is_email_safe(self):
        doc = self.html
        self.assertTrue(doc.startswith("<!DOCTYPE html>"))
        self.assertIn('<meta charset="utf-8">', doc)
        self.assertIn("max-width:720px", doc)
        self.assertEqual(doc.count("<h1"), 1)
        self.assertEqual(doc.count("<h2"), 8)
        self.assertEqual(doc.count("<h3"), 8)
        for forbidden in ("<table", "<img", "<link", "<script", "src=", "url(", "@import"):
            self.assertNotIn(forbidden, doc.lower())

    def test_one_style_block_and_few_inline_styles(self):
        doc = self.html
        self.assertEqual(doc.count("<style>"), 1)
        self.assertEqual(doc.count("</style>"), 1)
        self.assertLess(doc.index("</style>"), doc.index("<body"))              # in the head
        boxes = item_boxes(doc)
        self.assertEqual(len(boxes), len(ITEM_IDS))
        for box in boxes:
            self.assertLessEqual(box.count("style="), 3)
        body = doc.split("<body", 1)[1]
        self.assertLessEqual(body.count("style="), 3 * len(ITEM_IDS))
        self.assertLessEqual(body.count("style="), 8)           # in practice: body, wrapper, a few muted lines

    def test_html_items_ids_links_and_labels(self):
        doc = self.html
        visible = " ".join(visible_html_text(doc).split())
        self.assertEqual([i for i, _ in self.titles], ITEM_IDS)
        for item_id, title in self.titles:
            self.assertIn(f'<span class="id">[{item_id}]</span>', doc)
            self.assertIn(title, visible)
        self.assertIn('<a href="https://doi.org/10.5555/wrb-test-0001">10.5555/wrb-test-0001</a>', doc)  # DOI as text
        self.assertIn('<a href="https://www.cell.com/iscience/fulltext/S2589-0042(26)00412-3">Article page</a>', doc)
        self.assertIn('href="https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4912345"', doc)   # bare URL
        self.assertIn("<strong>Source:</strong>", doc)
        self.assertIn("MDL &lt; 1.25", doc)
        self.assertIn("Teachers &amp; Scientists", doc)
        self.assertRegex(doc, r'<p class="sub" style="[^"]*#57606a[^"]*"><em>Prepared for Alex')   # muted subtitle

    def test_long_urls_show_host_and_path_start(self):
        long_url = ("https://www.nrel.gov/workforce/internships/"
                    "graduate-research-internship-methane-emissions-analysis.html")
        match = re.search(r'<a href="' + re.escape(long_url) + r'">([^<]+)</a>', self.html)
        self.assertIsNotNone(match)
        label = html.unescape(match.group(1))
        self.assertLessEqual(len(label), 60)
        self.assertTrue(label.startswith("nrel.gov/workforce/internships/graduate-research"))
        self.assertEqual(render_brief.link_label("https://doi.org/10.1038/S41561-026-00456-w"),
                         "10.1038/S41561-026-00456-w")
        self.assertEqual(render_brief.link_label("https://dx.doi.org/10.5555/a(b)"), "10.5555/a(b)")
        self.assertEqual(render_brief.link_label("https://example.org/short"), "https://example.org/short")
        self.assertEqual(render_brief.link_label("mailto:a@example.org"), "mailto:a@example.org")
        query = "https://www.example.org/search/results?" + "q=" + "x" * 80
        self.assertEqual(render_brief.link_label(query), "example.org/search/results…")
        self.assertLessEqual(len(render_brief.link_label("https://example.org/" + "a" * 200)), 60)
        # a link with its own text keeps that text, even for a DOI target
        nodes = render_brief.parse_inline("[the paper](https://doi.org/10.5555/x1) and <https://doi.org/10.5555/x2>")
        self.assertEqual(render_brief.inline_html(nodes),
                         '<a href="https://doi.org/10.5555/x1">the paper</a> and '
                         '<a href="https://doi.org/10.5555/x2">10.5555/x2</a>')

    def test_readability_blocks(self):
        doc = self.html
        # lead paragraphs are plain paragraphs; the item box holds only the item
        self.assertRegex(doc, r"<h2>B\. New papers: Key journals</h2>\n<p>Two of the three papers")
        self.assertRegex(doc, r"<h2>A\. This week at a glance</h2>\n<p>Satellite retrievals")
        # "Checked, nothing new" is muted wherever it appears
        self.assertRegex(doc, r'<p class="m" style="[^"]*">Checked, nothing new: Tracked pages')
        self.assertNotIn("No new items this week", doc)
        # title-only list: label plus compact list, outside the item box, link text is the title
        self.assertIn('<p class="lb"><strong>Also noted (title only):</strong></p>\n<ul class="c"><li>'
                      '<a href="https://doi.org/10.5555/wrb-test-0101">Tidal restoration and methane release from diked salt '
                      'marshes</a> · Global Change Biology · Online 2026-11-26</li>', doc)
        self.assertLess(doc.index("</div>", doc.index("[B3]")), doc.index("Also in this group"))
        self.assertLess(doc.index("</div>", doc.index("[B3]")), doc.index("Also noted (title only)"))
        # run notes: a muted, small block at the end
        self.assertRegex(doc, r'<div class="n" style="[^"]*#57606a[^"]*">\n<h2>Run notes</h2>')
        self.assertTrue(doc.rstrip().endswith("</div>\n</div>\n</body>\n</html>"))
        self.assertGreater(doc.index('class="n"'), doc.index("[H1]"))
        # item ids are small and muted (CSS), not link-colored bold
        css = doc.split("<style>", 1)[1].split("</style>", 1)[0]
        self.assertRegex(css, r"\.id\{[^}]*font-weight:400")
        self.assertRegex(css, r"pre,\.id\{[^}]*font-size:12px")

    def test_html_preserves_every_character(self):
        self.assertEqual(squash(visible_html_text(self.html)), squash(expected_visible(self.md)))

    def test_text_layout(self):
        lines = self.text.splitlines()
        title = "Weekly Research Brief | 2026-11-23 to 2026-11-29"
        self.assertEqual(lines[:2], [title, "=" * len(title)])
        index = lines.index("B. New papers: Key journals")
        self.assertEqual(lines[index + 1], "-" * len("B. New papers: Key journals"))
        self.assertIn("[B1] Abandoned oil and gas wells as a growing methane source across the United", lines)
        self.assertTrue(any(line.startswith("    Source: Nature Climate Change · Analysis") for line in lines))
        self.assertIn("      - Abstract submission: 2027-01-15", lines)          # nested bullet under a field
        self.assertIn("Checked, nothing new: Tracked pages · Nature Climate Change Analysis articles.", lines)
        self.assertNotIn("No new items this week.", lines)
        self.assertTrue(any(line.startswith("Also in this group: 37 titles") for line in lines))   # not indented
        flat = " ".join(self.text.split())
        self.assertIn("- Tidal restoration and methane release from diked salt marshes (https://doi.org/10.5555/wrb-test-0101)"
                      " · Global Change Biology · Online 2026-11-26", flat)
        self.assertTrue(any(line.startswith("[G1] NREL graduate research internship") for line in lines))
        for line in lines:
            if len(line) > 78:
                self.assertIn("http", line)
        self.assertNotIn("**", self.text)
        self.assertNotIn("<https", self.text)

    def test_text_links_and_characters(self):
        flat = " ".join(self.text.split())
        self.assertIn("Article page (https://www.cell.com/iscience/fulltext/S2589-0042(26)00412-3)", flat)
        self.assertIn("· https://doi.org/10.5555/wrb-test-0001", flat)         # full URLs stay in the text version
        self.assertIn("https://www.nrel.gov/workforce/internships/"
                      "graduate-research-internship-methane-emissions-analysis.html", flat)
        for fragment in ("δ¹³C-CH₄", "Δσ ≈ 0.5", "0.9–1.4 Tg", "Kraków", "Québec", "湿地甲烷通量监测指南",
                         "MDL < 1.25", "Teachers & Scientists"):
            self.assertIn(fragment, flat)
        self.assertEqual(squash(self.text), squash(self.md))

    def test_hostile_content_is_escaped(self):
        md = ("# Brief <b>bold</b>\n\n## B. Papers\n\n"
              "### [B1] Attack <script>alert('x')</script> & co\n"
              "- **Source:** [click](javascript:alert(1)) · <https://example.org/a?b=1&c=2>\n"
              "- **Summary:** <img src=x onerror=alert(1)> and <!-- hidden -->\n")
        doc = render_brief.render_html(render_brief.parse_blocks(md))
        self.assertNotIn("<script", doc)
        self.assertNotIn("<img", doc)
        self.assertNotIn("<b>", doc)
        self.assertNotIn('href="javascript', doc)
        self.assertIn("&lt;script&gt;alert('x')&lt;/script&gt; &amp; co", doc)
        self.assertIn("[click](javascript:alert(1))", doc)
        self.assertIn('href="https://example.org/a?b=1&amp;c=2"', doc)
        self.assertIn("&lt;!-- hidden --&gt;", doc)
        self.assertIn("<title>Brief &lt;b&gt;bold&lt;/b&gt;</title>", doc)

    def test_inline_syntax(self):
        line = ("See <https://a.org/x>, [docs](https://b.org/y_(z)) and https://c.org/p?q=1). "
                "Also **bold _it_** and snake_case_name and \\*literal\\*.")
        nodes = render_brief.parse_inline(line)
        markup = render_brief.inline_html(nodes)
        self.assertEqual(re.findall(r'href="([^"]+)"', markup),
                         ["https://a.org/x", "https://b.org/y_(z)", "https://c.org/p?q=1"])
        self.assertIn("<strong>bold <em>it</em></strong>", markup)
        self.assertIn("snake_case_name and *literal*.", markup)
        self.assertEqual(render_brief.inline_text(nodes),
                         "See https://a.org/x, docs (https://b.org/y_(z)) and https://c.org/p?q=1). "
                         "Also bold it and snake_case_name and *literal*.")

    def test_relaxed_structure(self):
        md = ("# Weekly Research Brief | 2026-11-23 to 2026-11-29\n\n"
              "_Prepared for Alex_\n\n"
              "## This week\n\nA lead paragraph before anything else.\n\n"
              "## C. Also this week\n\nA paragraph before the first item.\n\n"
              "### [C1] Minimal item\n- **Source:** Journal · <https://doi.org/10.5555/min-1>\n- **Summary:** One line.\n\n"
              "### [C2] Item with its own fields\n- **Source:** Journal · <https://example.org/two>\n"
              "- **Why now:** an arbitrary label\n- **Cites:** your 2025 paper\n- **Summary:** Another line.\n\n"
              "A closing paragraph that is not part of C2.\n\n"
              "### Also noted (title only)\n\n- [A title](https://doi.org/10.5555/t1) · Journal · Online 2026-11-25\n\n"
              "## Run notes\n\n- Checked, nothing new: Funding.\n- Screened 10 items.\n")
        blocks = render_brief.parse_blocks(md)
        info = render_brief.check_brief(blocks)
        self.assertEqual((info["sections"], info["items"], info["warnings"]), (3, 2, []))
        doc = render_brief.render_html(blocks)
        self.assertEqual(doc.count('<div class="it">'), 2)
        self.assertIn("<h2>This week</h2>\n<p>A lead paragraph", doc)
        self.assertIn("<strong>Why now:</strong> an arbitrary label", doc)
        self.assertLess(doc.index("</div>", doc.index("[C2]")), doc.index("A closing paragraph"))
        self.assertIn('<ul class="c">', doc)                      # compact list after a heading-form label
        self.assertIn('<li class="m" style="color:#57606a">Checked, nothing new: Funding.</li>', doc)
        text = render_brief.render_text(blocks)
        self.assertIn("\nA closing paragraph that is not part of C2.\n", text)
        self.assertIn("    Why now: an arbitrary label", text)
        # glance: first section whose name says this week / at a glance
        glance = render_brief.glance_blocks(blocks, "brief.html")
        glance_text = render_brief.render_text(glance)
        self.assertIn("A lead paragraph before anything else.", glance_text)
        self.assertNotIn("Minimal item", glance_text)
        self.assertTrue(glance_text.rstrip().endswith("The full brief is attached (brief.html)."))
        self.assertEqual(render_brief.glance_blocks(render_brief.parse_blocks("# T\n"), "brief.html")[-1]["lines"],
                         ["The full brief is attached (brief.html)."])

    def test_cli_writes_all_files_and_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run_main(render_brief, ["--brief", SAMPLE_BRIEF, "--out-dir", tmp])
            self.assertEqual(code, 0, err)
            self.assertIn(f"items: {len(ITEM_IDS)}", out)
            self.assertNotIn("Warning", out)
            self.assertIn("sample_brief_glance.html", out)
            html_doc = (Path(tmp) / "sample_brief.html").read_text(encoding="utf-8")
            self.assertIn("湿地甲烷通量监测指南", html_doc)
            self.assertTrue((Path(tmp) / "sample_brief.txt").exists())
            bad = Path(tmp) / "brief.md"
            bad.write_text("# A\n\n# B\n\n## B. Papers\n\n### [C1] Wrong letter\n\n### [C1] Twice\n\n"
                           "- See [B9].\n", encoding="utf-8")
            code, out, _ = run_main(render_brief, ["--brief", bad])
            self.assertEqual(code, 0)
            for fragment in ("2 `# ` title lines", "item [C1] is in section B", "used more than once: [C1]",
                             "do not exist: [B9]"):
                self.assertIn(fragment, out)
            code, _, err = run_main(render_brief, ["--brief", Path(tmp) / "missing.md"])
            self.assertEqual(code, 2)

    def test_glance_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            brief = Path(tmp) / "brief.md"
            brief.write_text(sample_text(), encoding="utf-8")
            code, _, err = run_main(render_brief, ["--brief", brief])
            self.assertEqual(code, 0, err)
            files = {p.name for p in Path(tmp).iterdir()}
            self.assertEqual(files, {"brief.md", "brief.html", "brief.txt", "brief_glance.html", "brief_glance.txt"})
            glance_html = (Path(tmp) / "brief_glance.html").read_text(encoding="utf-8")
            glance_text = (Path(tmp) / "brief_glance.txt").read_text(encoding="utf-8")
            full_html = (Path(tmp) / "brief.html").read_text(encoding="utf-8")
            for doc in (glance_html, glance_text):
                self.assertIn("Weekly Research Brief | 2026-11-23 to 2026-11-29", doc)
                self.assertIn("A. This week at a glance", doc)
                self.assertIn("Top item:", doc)
                self.assertIn("The full brief is attached (brief.html).", doc)
                for absent in ("Abandoned oil and gas wells as a growing", "B. New papers", "Run notes", "[G1] NREL"):
                    self.assertNotIn(absent, doc)
            self.assertEqual(glance_html.count("<style>"), 1)
            self.assertLess(len(glance_html), len(full_html) / 2)
            self.assertTrue(glance_text.rstrip().endswith("The full brief is attached (brief.html)."))


# ---------------------------------------------------------------------------
# send_email.py (smtplib is patched: no network)
# ---------------------------------------------------------------------------

SUBJECT = "Weekly Research Brief | 2026-11-23 to 2026-11-29 – α"
PASSWORD = "s3cret-app-pass"
SSL_ENV = {"WRB_SMTP_HOST": "smtp.example.org", "WRB_SMTP_PORT": "465",
           "WRB_SMTP_USER": "me@example.org", "WRB_SMTP_PASSWORD": PASSWORD}


class SendEmailBase(WorkspaceCase):
    """Brief files in a temporary workspace; smtplib.SMTP and SMTP_SSL replaced by mocks."""

    def setUp(self):
        super().setUp()
        run = self.ws / "runs" / RUN_ID
        run.mkdir(parents=True)
        self.html_file = run / "brief.html"
        self.text_file = run / "brief.txt"
        (self.ws / "profile.yaml").write_text('delivery:\n  to: ["a@example.org", "B@example.org"]\n', encoding="utf-8")
        self.html_file.write_text("<!DOCTYPE html><html><body><p>Brief – α″</p></body></html>\n", encoding="utf-8")
        self.text_file.write_text("Brief – α″\n", encoding="utf-8")

    def send(self, env: dict, *extra, to: str = "a@example.org, Reader B <b@example.org>", html: bool = True):
        clean = {k: v for k, v in os.environ.items() if not k.startswith("WRB_SMTP_")}
        clean.update(env)
        argv = (["--html", self.html_file] if html else []) + [
            "--text", self.text_file, "--subject", SUBJECT, "--to", to, "--workspace", self.ws, *extra]
        with mock.patch.dict(os.environ, clean, clear=True), \
                mock.patch("smtplib.SMTP_SSL") as ssl_cls, mock.patch("smtplib.SMTP") as plain_cls:
            for cls in (ssl_cls, plain_cls):
                cls.return_value.send_message.return_value = {}
            self.configure(ssl_cls.return_value, plain_cls.return_value)
            code, out, err = run_main(send_email, argv)
        self.assertNotIn(PASSWORD, out + err)
        return code, out, err, ssl_cls, plain_cls

    def configure(self, ssl_server, plain_server):
        """Hook for tests that make the fake server fail."""


class SendEmailTests(SendEmailBase):
    def test_ssl_sends_multipart_alternative(self):
        code, out, err, ssl_cls, plain_cls = self.send(SSL_ENV)
        self.assertEqual(code, 0, err)
        self.assertEqual(ssl_cls.call_args[0][:2], ("smtp.example.org", 465))
        plain_cls.assert_not_called()
        server = ssl_cls.return_value
        server.login.assert_called_once_with("me@example.org", PASSWORD)
        msg = server.send_message.call_args[0][0]
        self.assertEqual(server.send_message.call_args[1]["to_addrs"], ["a@example.org", "b@example.org"])
        self.assertEqual(msg.get_content_type(), "multipart/alternative")
        self.assertEqual([p.get_content_type() for p in msg.iter_parts()], ["text/plain", "text/html"])
        self.assertIn("Brief – α″", msg.get_body(("plain",)).get_content())
        self.assertIn("<p>Brief – α″</p>", msg.get_body(("html",)).get_content())
        self.assertEqual(str(msg["Subject"]), SUBJECT)
        self.assertEqual(str(msg["From"]), "me@example.org")
        self.assertIn("Sent", out)

    def test_text_only_without_html(self):
        code, _, err, ssl_cls, _ = self.send(SSL_ENV, html=False)
        self.assertEqual(code, 0, err)
        msg = ssl_cls.return_value.send_message.call_args[0][0]
        self.assertEqual(msg.get_content_type(), "text/plain")
        self.assertIn("Brief – α″", msg.get_content())

    def test_only_addresses_in_delivery_to(self):
        code, _, err, ssl_cls, plain_cls = self.send(SSL_ENV, to="a@example.org, someone@elsewhere.example")
        self.assertEqual(code, 2)
        self.assertIn("Not in delivery.to", err)
        self.assertIn("someone@elsewhere.example", err)
        ssl_cls.assert_not_called()
        plain_cls.assert_not_called()

    def test_only_files_from_a_run_folder(self):
        (self.ws / "secrets.yaml").write_text("smtp:\n  password: x\n", encoding="utf-8")
        for extra in (("--attach", self.ws / "secrets.yaml"), ("--attach", self.ws / "runs" / ".." / "secrets.yaml")):
            code, _, err, ssl_cls, plain_cls = self.send(SSL_ENV, *extra)
            self.assertEqual(code, 2)
            self.assertIn("not inside the run folders", err)
            ssl_cls.assert_not_called()
        self.text_file = self.ws / "profile.yaml"
        code, _, err, _, _ = self.send(SSL_ENV)
        self.assertEqual(code, 2)
        self.assertIn("--text", err)

    def test_starttls(self):
        env = dict(SSL_ENV, WRB_SMTP_PORT="587", WRB_SMTP_FROM="Brief Bot <bot@example.org>")
        code, _, err, ssl_cls, plain_cls = self.send(env)
        self.assertEqual(code, 0, err)
        ssl_cls.assert_not_called()
        self.assertEqual(plain_cls.call_args[0][:2], ("smtp.example.org", 587))
        server = plain_cls.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("me@example.org", PASSWORD)
        self.assertEqual(server.send_message.call_args[1]["from_addr"], "bot@example.org")

    @unittest.skipUnless(HAVE_YAML, "PyYAML is not installed")
    def test_settings_from_secrets_yaml(self):
        (self.ws / "secrets.yaml").write_text(
            "smtp:\n  host: mail.example.org\n  port: 2525\n  user: me@example.org\n"
            f"  password: \"{PASSWORD}\"\n  security: starttls\n", encoding="utf-8")
        code, _, err, ssl_cls, plain_cls = self.send({})
        self.assertEqual(code, 0, err)
        self.assertEqual(plain_cls.call_args[0][:2], ("mail.example.org", 2525))
        plain_cls.return_value.login.assert_called_once_with("me@example.org", PASSWORD)

    def test_dry_run_sends_nothing(self):
        code, out, err, ssl_cls, plain_cls = self.send(SSL_ENV, "--dry-run")
        self.assertEqual(code, 0, err)
        ssl_cls.assert_not_called()
        plain_cls.assert_not_called()
        for fragment in ("DRY RUN", "a@example.org, b@example.org", SUBJECT, "smtp.example.org:465 (ssl)",
                         "password set (hidden)", "message"):
            self.assertIn(fragment, out)

    def test_missing_settings(self):
        code, _, err, ssl_cls, plain_cls = self.send({})
        self.assertEqual(code, 2)
        self.assertIn("WRB_SMTP_HOST", err)
        self.assertIn("secrets.yaml", err)
        ssl_cls.assert_not_called()
        plain_cls.assert_not_called()
        code, out, err, _, _ = self.send({"WRB_SMTP_HOST": "smtp.example.org"}, "--dry-run")
        self.assertEqual(code, 2)
        self.assertIn("DRY RUN", out)
        self.assertIn("WRB_SMTP_FROM", err)
        code, _, err, _, _ = self.send(dict(SSL_ENV, WRB_SMTP_SECURITY="plain"))
        self.assertEqual(code, 2)
        self.assertIn("ssl or starttls", err)

    def test_bad_recipient(self):
        code, _, err, ssl_cls, _ = self.send(SSL_ENV, to="a@example.org, not-an-address")
        self.assertEqual(code, 2)
        self.assertIn("not-an-address", err)
        ssl_cls.assert_not_called()


class SendEmailFailureTests(SendEmailBase):
    """The fake server rejects the login or one recipient."""

    failure = "auth"

    def configure(self, ssl_server, plain_server):
        if self.failure == "auth":
            ssl_server.login.side_effect = smtplib.SMTPAuthenticationError(
                535, f"5.7.8 Username and Password not accepted for {PASSWORD}".encode())
        else:
            ssl_server.send_message.return_value = {"b@example.org": (550, b"5.1.1 No such user")}

    def test_auth_failure_points_to_app_passwords(self):
        self.failure = "auth"
        code, _, err, _, _ = self.send(SSL_ENV)
        self.assertEqual(code, 2)
        self.assertIn("app password", err)

    def test_partial_refusal_is_exit_1(self):
        self.failure = "refused"
        code, out, err, _, _ = self.send(SSL_ENV)
        self.assertEqual(code, 1)
        self.assertIn("b@example.org", err)
        self.assertIn("a@example.org", out)


# ---------------------------------------------------------------------------
# validate_profile.py
# ---------------------------------------------------------------------------

@unittest.skipUnless(HAVE_YAML, "PyYAML is not installed")
class ValidateProfileTests(unittest.TestCase):
    def check(self, path):
        code, out, err = run_main(validate_profile, ["--profile", path, "--json"])
        return code, json.loads(out)

    def test_example_profiles_have_no_errors(self):
        examples = sorted(EXAMPLES.glob("*.yaml"))
        self.assertTrue(examples)
        for path in examples:
            code, result = self.check(path)
            self.assertEqual(result["errors"], [], path.name)
            self.assertEqual(code, 0, path.name)
        code, result = self.check(EXAMPLES / "pollinator-ecology.yaml")
        self.assertTrue(result["valid"])

    def test_every_error_rule(self):
        code, result = self.check(PROFILES / "profile_errors.yaml")
        self.assertEqual(code, 2)
        self.assertFalse(result["valid"])
        found = {(e["path"], e["code"]) for e in result["errors"]}
        expected = {
            ("schema_version", "unsupported_schema_version"),
            ("reader.identity.orcid", "bad_orcid"),
            ("reader.identity.openalex_author_id", "bad_openalex_author_id"),
            ("reader.identity.homepage", "bad_url"),
            ("topics.core[0].keywords", "core_topic_without_keywords"),
            ("papers.groups[0].cap", "non_positive_cap"),
            ("papers.groups[1].cap", "non_positive_cap"),
            ("papers.groups[1].journals[3].issn[0]", "bad_issn"),
            ("papers.discovery.cap", "non_positive_cap"),
            ("watch[0].url", "bad_url"),
            ("watch[0].cap", "non_positive_cap"),
            ("people.follow_authors[0].openalex_author_id", "bad_openalex_author_id"),
            ("conferences.watch_list[0].url", "bad_url"),
            ("funding.sources[0].url", "bad_url"),
            ("brief.window", "bad_window"),
            ("brief.week_starts", "bad_week_starts"),
            ("delivery.to[0]", "bad_email"),
            ("delivery.to", "missing_recipients"),
        }
        self.assertEqual(expected - found, set())
        self.assertEqual(found - expected, set())

    def test_missing_required_sections(self):
        code, result = self.check(PROFILES / "profile_missing_required.yaml")
        self.assertEqual(code, 2)
        self.assertEqual({e["code"] for e in result["errors"]},
                         {"missing_schema_version", "missing_core_topics", "missing_paper_groups",
                          "missing_recipients"})

    def test_every_warning_rule(self):
        code, result = self.check(PROFILES / "profile_warnings.yaml")
        self.assertEqual(code, 0)
        self.assertEqual(result["errors"], [])
        self.assertEqual({(w["path"], w["code"]) for w in result["warnings"]}, {
            ("topics.core[0].keywords[1]", "short_keyword"),
            ("papers.groups[0].journals[1].issn", "journal_without_issn"),
            ("people.citations_of_my_work", "citations_without_identity"),
        })

    def test_too_many_journals_and_keywords(self):
        profile = yaml.safe_load((EXAMPLES / "pollinator-ecology.yaml").read_text(encoding="utf-8"))
        big = copy.deepcopy(profile)
        big["papers"]["groups"][0]["journals"] = [{"name": f"Journal {n}", "issn": ["1752-0894"]} for n in range(41)]
        big["topics"]["core"][0]["keywords"] = [f"specific keyword {n}" for n in range(61)]
        report = validate_profile.validate(big)
        self.assertEqual(report.errors, [])
        self.assertEqual({w["code"] for w in report.warnings}, {"too_many_journals", "too_many_keywords"})
        # The shipped example is warning-free; without scored_only its high-volume journals warn.
        self.assertEqual(validate_profile.validate(profile).warnings, [])
        loud = copy.deepcopy(profile)
        for group in loud["papers"]["groups"]:
            for journal in group["journals"]:
                journal.pop("scored_only", None)
        self.assertEqual({w["code"] for w in validate_profile.validate(loud).warnings}, {"high_volume_journal"})

    def test_human_output_and_unreadable_profile(self):
        code, out, _ = run_main(validate_profile, ["--profile", PROFILES / "profile_errors.yaml"])
        self.assertEqual(code, 2)
        self.assertIn("ERRORS (18)", out)
        self.assertIn("WARNINGS (0)", out)
        self.assertIn("  - papers.groups[1].journals[3].issn[0]: '0306-261' (Typo Journal) is not an ISSN", out)
        code, out, _ = run_main(validate_profile, ["--profile", PROFILES / "does-not-exist.yaml", "--json"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out)["errors"][0]["code"], "unreadable_profile")
        with tempfile.TemporaryDirectory() as tmp:
            legacy = Path(tmp) / "profile.yaml"
            legacy.write_bytes("schema_version: 1\nreader: {name: \"数据\"}\n".encode("gbk"))
            code, _, err = run_main(validate_profile, ["--profile", legacy])
            self.assertEqual(code, 2)
            self.assertIn("not UTF-8", err)

    def schedule_report(self, schedule, window=None):
        profile = yaml.safe_load((EXAMPLES / "pollinator-ecology.yaml").read_text(encoding="utf-8"))
        profile["schedule"] = schedule
        profile.setdefault("brief", {}).pop("window", None)
        if window is not None:
            profile["brief"]["window"] = window
        return validate_profile.validate(profile)

    def mismatch_warnings(self, report):
        return [w for w in report.warnings if w["code"] == "window_cadence_mismatch"]

    def test_second_language(self):
        def report_for(second, primary="en"):
            profile = yaml.safe_load((EXAMPLES / "oil-gas-methane.yaml").read_text(encoding="utf-8"))
            profile["reader"]["language"] = primary
            profile["brief"]["second_language"] = second
            return validate_profile.validate(profile)

        def found(items):
            return [(i["path"], i["code"]) for i in items if i["path"] == "brief.second_language"]

        for ok in ("zh-CN", "es", "pt-BR", "", None):
            report = report_for(ok)
            self.assertEqual(found(report.errors), [], ok)
            self.assertEqual(found(report.warnings), [], ok)
        for bad in ("Chinese (simplified)", 5, "zh_CN"):
            report = report_for(bad)
            self.assertEqual(found(report.errors), [("brief.second_language", "bad_language")], bad)
        report = report_for("EN")
        self.assertEqual(found(report.warnings), [("brief.second_language", "same_language")])
        report = report_for("en", primary="zh-CN")
        self.assertEqual(found(report.warnings), [])

    def test_openalex_ids_and_follow_by_orcid(self):
        def report_for(reader_ids=None, follow=None):
            profile = yaml.safe_load((EXAMPLES / "oil-gas-methane.yaml").read_text(encoding="utf-8"))
            profile["reader"].setdefault("identity", {})["openalex_author_id"] = reader_ids
            profile.setdefault("people", {})["follow_authors"] = follow or []
            return validate_profile.validate(profile)

        def found(items, prefix):
            return [(i["path"], i["code"]) for i in items if i["path"].startswith(prefix)]

        for ok in ("A5023888391", "A5023888391, A5000000002", ["A5023888391", "A5000000002"], "", None):
            report = report_for(ok)
            self.assertEqual(found(report.errors, "reader.identity"), [], ok)
        for bad in ("A5023888391, 5000000002", ["https://openalex.org/A5023888391"], {"id": "A1"}):
            report = report_for(bad)
            self.assertEqual(len(found(report.errors, "reader.identity.openalex_author_id")), 1, bad)
        report = report_for(follow=[{"name": "By ORCID", "orcid": "0000-0002-1825-0097"},
                                    {"name": "Nothing"},
                                    {"name": "Bad ORCID", "orcid": "https://orcid.org/0000-0002-1825-0097"}])
        self.assertEqual(found(report.warnings, "people.follow_authors"),
                         [("people.follow_authors[1].openalex_author_id", "follow_author_without_id")])
        self.assertEqual(found(report.errors, "people.follow_authors"),
                         [("people.follow_authors[2].orcid", "bad_orcid")])

    def test_window_and_cadence_that_agree_do_not_warn(self):
        for cadence, window in (("daily", "last_n_days"), ("weekly", "previous_week"),
                                ("biweekly", "previous_two_weeks"), ("monthly", "previous_month"),
                                ("Weekly", "PREVIOUS_WEEK")):
            report = self.schedule_report({"cadence": cadence}, window)
            self.assertEqual(report.errors, [], (cadence, window))
            self.assertEqual(report.warnings, [], (cadence, window))

    def test_window_and_cadence_that_disagree_warn(self):
        for cadence, window in (("weekly", "previous_month"), ("daily", "previous_week"),
                                ("biweekly", "previous_week"), ("monthly", "last_n_days")):
            report = self.schedule_report({"cadence": cadence}, window)
            self.assertEqual(report.errors, [], (cadence, window))
            found = self.mismatch_warnings(report)
            self.assertEqual([(w["path"], w["code"]) for w in found],
                             [("brief.window", "window_cadence_mismatch")], (cadence, window))
            self.assertEqual(found[0]["message"], "brief.window overrides schedule.cadence; remove brief.window "
                                                  "to let the cadence decide, or make them agree")

    def test_window_or_cadence_alone_does_not_warn(self):
        report = self.schedule_report({"cadence": "monthly"})            # cadence only
        self.assertEqual(self.mismatch_warnings(report), [])
        report = self.schedule_report({"day": "monday"}, "previous_month")  # window only
        self.assertEqual(self.mismatch_warnings(report), [])
        report = self.schedule_report({}, "last_n_days")
        self.assertEqual(self.mismatch_warnings(report), [])

    def test_schedule_valid_blocks(self):
        for schedule in (
            {"cadence": "weekly", "day": "monday", "time": "07:30", "timezone": "America/New_York"},
            {"cadence": "biweekly", "day": "Friday", "time": "23:59"},
            {"cadence": "monthly", "day": 1, "time": "00:00"},
            {"cadence": "monthly", "day": 28},
            {"cadence": "monthly", "day": "first monday"},
            {"cadence": "daily", "time": "06:00", "timezone": "Asia/Shanghai"},
            {"cadence": "daily", "day": "ignored for daily"},
            {"day": "tuesday"},
            {},
        ):
            report = self.schedule_report(schedule)
            self.assertEqual(report.errors, [], schedule)
            self.assertEqual(report.warnings, [], schedule)

    def test_schedule_bad_cadence(self):
        for cadence in ("fortnightly", 7, True):
            report = self.schedule_report({"cadence": cadence})
            self.assertEqual({(e["path"], e["code"]) for e in report.errors},
                             {("schedule.cadence", "bad_cadence")}, cadence)

    def test_schedule_bad_day(self):
        for schedule in (
            {"cadence": "weekly", "day": "mon"},
            {"cadence": "weekly", "day": 1},
            {"day": "first monday"},
            {"cadence": "monthly", "day": 0},
            {"cadence": "monthly", "day": 29},
            {"cadence": "monthly", "day": "monday"},
            {"cadence": "monthly", "day": "second monday"},
            {"cadence": "monthly", "day": True},
        ):
            report = self.schedule_report(schedule)
            self.assertEqual({(e["path"], e["code"]) for e in report.errors},
                             {("schedule.day", "bad_schedule_day")}, schedule)

    def test_schedule_bad_time_timezone_and_unknown_key(self):
        for time in ("7:30", "24:00", "07:60", "0730", "07:30 am", 450):
            report = self.schedule_report({"time": time})
            self.assertEqual({(e["path"], e["code"]) for e in report.errors},
                             {("schedule.time", "bad_schedule_time")}, time)
        # Unquoted 7:30 is read by YAML 1.1 as the number 450; the message says to quote it.
        report = self.schedule_report(yaml.safe_load("time: 7:30"))
        self.assertIn("quotes", report.errors[0]["message"])
        for timezone in ("", "  ", 5):
            report = self.schedule_report({"timezone": timezone})
            self.assertEqual({e["code"] for e in report.errors}, {"bad_schedule_timezone"}, timezone)
        report = self.schedule_report({"cadence": "weekly", "hour": 7})
        self.assertEqual(report.errors, [])
        self.assertEqual({(w["path"], w["code"]) for w in report.warnings}, {("schedule.hour", "unknown_key")})
        report = self.schedule_report("weekly")
        self.assertEqual({(e["path"], e["code"]) for e in report.errors}, {("schedule", "wrong_type")})

    def test_new_keys_are_accepted(self):
        code, result = self.check(PROFILES / "profile_new_valid.yaml")
        self.assertEqual(code, 0)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["warnings"], [])

    def test_every_new_error_rule(self):
        code, result = self.check(PROFILES / "profile_new_errors.yaml")
        self.assertEqual(code, 2)
        found = {(e["path"], e["code"]) for e in result["errors"]}
        expected = {
            ("reader.identity.works[1]", "bad_doi"),
            ("reader.identity.works[2]", "bad_doi"),
            ("papers.groups[0].journals[0].scored_only", "wrong_type"),
            ("papers.discovery.openalex_topics[1]", "bad_openalex_topic"),
            ("papers.discovery.openalex_topics[2]", "bad_openalex_topic"),
            ("opportunities.enabled", "wrong_type"),
            ("opportunities.cap", "non_positive_cap"),
            ("opportunities.remind_within_days", "non_positive_days"),
            ("opportunities.kinds[1]", "bad_opportunity_kind"),
            ("opportunities.kinds[2]", "bad_opportunity_kind"),
            ("opportunities.sources[0].url", "bad_url"),
            ("opportunities.sources[1]", "wrong_type"),
            ("opportunities.search_terms[1]", "wrong_type"),
            ("brief.verification", "bad_verification"),
            ("brief.translate_labels", "wrong_type"),
            ("delivery.body", "bad_delivery_body"),
            ("delivery.attach_references", "wrong_type"),
            ("delivery.webhook.kind", "bad_webhook_kind"),
        }
        self.assertEqual(expected - found, set())
        self.assertEqual(found - expected, set())
        self.assertEqual(result["warnings"], [])        # an invalid kind is an error, not also a warning

    def test_every_new_warning_rule(self):
        code, result = self.check(PROFILES / "profile_new_warnings.yaml")
        self.assertEqual(code, 0)
        self.assertEqual(result["errors"], [])
        self.assertEqual({(w["path"], w["code"]) for w in result["warnings"]}, {
            ("papers.groups[0].journals[0]", "high_volume_journal"),
            ("papers.groups[0].journals[1]", "high_volume_journal"),
            ("people.citations_of_my_work", "citations_without_identity"),
            ("delivery.webhook.kind", "webhook_without_kind"),
        })

    def test_citations_are_fine_with_works_alone_and_every_mega_journal_is_known(self):
        base = {"schema_version": 1, "topics": {"core": [{"name": "t", "keywords": ["wetland methane fluxes"]}]},
                "papers": {"groups": [{"name": "g", "cap": 3, "journals": []}]},
                "people": {"citations_of_my_work": True}}
        codes = lambda p: {w["code"] for w in validate_profile.validate(p).warnings}   # noqa: E731
        self.assertIn("citations_without_identity", codes(base))
        with_works = copy.deepcopy(base)
        with_works["reader"] = {"identity": {"works": ["10.5555/abc"]}}
        self.assertNotIn("citations_without_identity", codes(with_works))
        self.assertEqual(sorted(validate_profile.MEGA_JOURNALS), sorted([
            "2041-1723", "0027-8424", "2045-2322", "1932-6203", "2375-2548", "2589-0042", "2405-8440",
            "2071-1050", "1996-1073", "1660-4601", "2076-3417"]))
        for issn in validate_profile.MEGA_JOURNALS:
            profile = copy.deepcopy(base)
            profile["papers"]["groups"][0]["journals"] = [{"name": "X", "issn": [issn]}]
            self.assertIn("high_volume_journal", codes(profile), issn)
            profile["papers"]["groups"][0]["journals"][0]["scored_only"] = True
            self.assertNotIn("high_volume_journal", codes(profile), issn)

    def test_webhook_method_and_example_profiles_with_new_keys_off(self):
        profile = {"schema_version": 1, "topics": {"core": [{"name": "t", "keywords": ["wetland methane fluxes"]}]},
                   "papers": {"groups": [{"name": "g", "cap": 3, "journals": []}]},
                   "delivery": {"method": "webhook", "webhook": {"kind": "feishu"}}}
        report = validate_profile.validate(profile)
        self.assertEqual(report.errors, [])
        self.assertNotIn("webhook_without_kind", {w["code"] for w in report.warnings})
        profile["delivery"]["method"] = "carrier-pigeon"
        self.assertEqual([e["code"] for e in validate_profile.validate(profile).errors], ["bad_delivery_method"])

    def test_check_digits(self):
        self.assertTrue(validate_profile.issn_checksum_ok("1752-0894"))
        self.assertTrue(validate_profile.issn_checksum_ok("0013-936X"))
        self.assertFalse(validate_profile.issn_checksum_ok("1752-0895"))
        self.assertTrue(validate_profile.orcid_checksum_ok("0000-0002-1825-0097"))
        self.assertFalse(validate_profile.orcid_checksum_ok("0000-0002-1825-0098"))


# ---------------------------------------------------------------------------
# The scripts as programs
# ---------------------------------------------------------------------------

class CommandLineTests(unittest.TestCase):
    def run_script(self, name, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8", timeout=120)

    def test_help_works_for_every_script(self):
        for name in ("ledger.py", "render_brief.py", "send_email.py", "validate_profile.py"):
            proc = self.run_script(name, "--help")
            self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("myaccount.google.com/apppasswords", self.run_script("send_email.py", "--help").stdout)

    @unittest.skipUnless(HAVE_YAML, "PyYAML is not installed")
    def test_validate_example_profile(self):
        proc = self.run_script("validate_profile.py", "--profile", EXAMPLES / "pollinator-ecology.yaml")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("ERRORS (0)", proc.stdout)


if __name__ == "__main__":
    unittest.main()
