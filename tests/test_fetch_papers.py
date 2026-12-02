"""Offline tests for fetch_papers.py (and the resolve_journals / window helpers it uses).

HTTP is mocked by patching wrb_common.http_json with FakeHttp, which serves the fixtures in
tests/fixtures/papers/. Run from the repository root: python -m unittest discover -s tests
"""
from __future__ import annotations

import copy
import datetime as dt
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "research-brief", "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import yaml  # noqa: E402

import fetch_papers as fp  # noqa: E402
import resolve_journals as rj  # noqa: E402
import window as win  # noqa: E402
import wrb_common as wc  # noqa: E402

FIXTURES = os.path.join(HERE, "fixtures", "papers")
START, END = "2026-11-23", "2026-11-29"
RUN_ID = f"{START}_{END}"


def fixture_json(name: str):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as fh:
        return json.load(fh)


def fixture_profile() -> dict:
    with open(os.path.join(FIXTURES, "profile.yaml"), encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class FakeHttp:
    """Stands in for wc.http_json: serves the fixtures and records every call."""

    def __init__(self, fail: dict | None = None):
        self.crossref = fixture_json("crossref_works.json")
        self.openalex = fixture_json("openalex_works.json")
        extra = fixture_json("openalex_filter_and_topics.json")
        self.openalex["search"].update(extra["search"])
        self.topic_feed = extra["topic_feed"]
        self.fail = fail or {}          # (issn, "created" | "online") -> HTTP status
        self.calls: list[tuple[str, dict]] = []

    def __call__(self, url, params=None, **kwargs):
        params = dict(params or {})
        self.calls.append((url, params))
        if url.startswith("https://api.crossref.org/journals/"):
            return self._crossref(url, params)
        if url == "https://api.openalex.org/works":
            return self._works(params)
        if url == "https://api.openalex.org/sources":
            results = self.openalex["sources"].get(params.get("search"), [])
            return {"meta": {"count": len(results), "cost_usd": 0.001}, "results": results}
        raise AssertionError(f"unexpected URL {url}")

    def _crossref(self, url, params):
        issn = url.split("/journals/")[1].split("/")[0]
        kind = "created" if "from-created-date" in params["filter"] else "online"
        if (issn, kind) in self.fail:
            raise wc.HttpError(self.fail[(issn, kind)], url, "simulated failure")
        if issn not in self.crossref:
            raise wc.HttpError(404, url, "Resource not found.")
        for page in self.crossref[issn][kind]:
            if page["cursor"] == params.get("cursor"):
                return {"status": "ok", "message-type": "work-list", "message": copy.deepcopy(page["message"])}
        raise AssertionError(f"unexpected cursor {params.get('cursor')!r} for {issn} {kind}")

    def _works(self, params):
        if "search" in params:
            for key, results in self.openalex["search"].items():
                if f'"{key}"' in params["search"]:
                    return {"meta": {"count": len(results), "cost_usd": 0.001}, "results": copy.deepcopy(results)}
            return {"meta": {"count": 0, "cost_usd": 0.001}, "results": []}
        flt = params.get("filter", "")
        if flt.startswith("primary_topic.id:"):
            return {"meta": {"count": len(self.topic_feed), "cost_usd": 0.0001},
                    "results": copy.deepcopy(self.topic_feed)}
        assert flt.startswith("doi:https://doi.org/"), flt
        wanted = {wc.normalize_doi(v) for v in flt[len("doi:"):].split("|")}
        results = [copy.deepcopy(w) for d, w in self.openalex["by_doi"].items() if d in wanted]
        return {"meta": {"count": len(results), "cost_usd": 0.0001}, "results": results}

    def calls_to(self, prefix: str) -> list[tuple[str, dict]]:
        return [c for c in self.calls if c[0].startswith(prefix)]


class FetchRun(SimpleNamespace):
    def item(self, doi: str) -> dict | None:
        doi = doi.lower()
        return next((i for i in self.doc["items"] if i["doi"] == doi), None)

    def journal(self, name: str) -> dict:
        return next(s for s in self.doc["stats"]["journals"] if s["name"] == name)


class FetchPapersTestCase(unittest.TestCase):
    def run_fetch(self, *extra: str, profile: dict | None = None, fake: FakeHttp | None = None,
                  ledger: bool = True) -> FetchRun:
        workspace = tempfile.mkdtemp(prefix="wrb_test_")
        self.addCleanup(shutil.rmtree, workspace, True)
        with open(os.path.join(workspace, "profile.yaml"), "w", encoding="utf-8") as fh:
            yaml.safe_dump(profile if profile is not None else fixture_profile(), fh, allow_unicode=True)
        if ledger:
            os.makedirs(os.path.join(workspace, "ledger"))
            shutil.copy(os.path.join(FIXTURES, "reported.jsonl"), os.path.join(workspace, "ledger", "reported.jsonl"))
        fake = fake or FakeHttp()
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(wc, "http_json", fake), redirect_stdout(out), redirect_stderr(err):
            code = fp.main(["--workspace", workspace, "--start", START, "--end", END, *extra])
        run_dir = Path(workspace) / "runs" / RUN_ID
        doc = md = None
        if (run_dir / "papers.json").exists():
            doc = json.loads((run_dir / "papers.json").read_text(encoding="utf-8"))
            md = (run_dir / "papers_screening.md").read_text(encoding="utf-8")
        return FetchRun(code=code, doc=doc, md=md, fake=fake, out=out.getvalue(), err=err.getvalue())


# ---------------------------------------------------------------------------
# Unit tests (no HTTP)
# ---------------------------------------------------------------------------

class OnlineDateTests(unittest.TestCase):
    def test_published_online_wins_when_complete(self):
        item = {"published-online": {"date-parts": [[2026, 11, 27]]},
                "created": {"date-parts": [[2026, 11, 20]], "date-time": "2026-11-20T08:00:00Z"}}
        self.assertEqual(fp.online_date(item), (dt.date(2026, 11, 27), "published-online"))

    def test_elsevier_future_issue_date_uses_doi_registration(self):
        item = {"published-print": {"date-parts": [[2027, 2]]}, "issued": {"date-parts": [[2027, 2]]},
                "created": {"date-parts": [[2026, 11, 24]], "date-time": "2026-11-24T08:35:58Z"}}
        self.assertEqual(fp.online_date(item), (dt.date(2026, 11, 24), "doi-registered"))

    def test_partial_online_date_falls_back_to_created(self):
        item = {"published-online": {"date-parts": [[2026, 11]]}, "created": {"date-parts": [[2026, 11, 25]]}}
        self.assertEqual(fp.online_date(item), (dt.date(2026, 11, 25), "doi-registered"))
        item = {"published-online": {"date-parts": [[None]]}, "created": {"date-time": "2026-11-25T23:00:00Z"}}
        self.assertEqual(fp.online_date(item), (dt.date(2026, 11, 25), "doi-registered"))

    def test_no_dates(self):
        self.assertEqual(fp.online_date({}), (None, None))


class DropReasonTests(unittest.TestCase):
    def test_corrections_and_notices(self):
        for title in ("Correction: Flaring rates", "Corrigendum to “Wetland fluxes”",
                      "Erratum for Smith et al.", "Publisher Correction: X", "Author Correction: Y",
                      "Retraction Note: Z", "Retraction: Z", "Expression of Concern: W",
                      "Withdrawal notice", "WITHDRAWN: duplicate", "  correction to: spacing",
                      "Notice of Retraction and Replacement: Lee et al.", "Error in Figure 2",
                      "Errors in Results and Table 3", "Coding Errors Affecting Results",
                      "Incorrect Data in Table 1", "Error in Author Affiliations"):
            self.assertTrue(fp.drop_reason(title).startswith("correction or notice"), title)

    def test_keeps_research_titles(self):
        for title in ("Correctional facilities and energy use", "Errata-free methane inventories",
                      "Retractable roofs for solar parks", "Methane leak risk",
                      "Editorial board diversity in energy journals",
                      "Errors in self-reported methane emissions", "Incorrect beliefs about wetlands"):
            self.assertIsNone(fp.drop_reason(title), title)

    def test_update_to_openalex_type_front_matter_and_missing_title(self):
        self.assertEqual(fp.drop_reason(None), "no title")
        self.assertEqual(fp.drop_reason(""), "no title")
        self.assertIn("update-to: retraction",
                      fp.drop_reason("Notice of duplicate publication", [{"type": "retraction"}]))
        self.assertIn("expression_of_concern",
                      fp.drop_reason("Notice", [{"type": "expression-of-concern"}]))
        self.assertIsNone(fp.drop_reason("A new version", [{"type": "new_version"}]))
        self.assertIn("OpenAlex type: erratum", fp.drop_reason("Notice about Table 3", openalex_type="erratum"))
        for title in ("Editorial Board", "Issue Editorial Masthead", "Issue Publication Information",
                      "Table of Contents", "Inside Front Cover"):
            self.assertEqual(fp.drop_reason(title), "front matter (title)", title)
        self.assertIn("paratext", fp.drop_reason("Contents continued", openalex_type="paratext"))


class CleaningTests(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(fp.clean_title(["C<sub>2</sub>H<sub>6</sub> &amp; CO<sub>2</sub> at &lt;5 ppb"]),
                         "C2H6 & CO2 at <5 ppb")
        self.assertEqual(fp.clean_title(["Part one<break/>part two", "ignored"]), "Part one part two")
        self.assertEqual(fp.clean_title("&lt;i&gt;In situ&lt;/i&gt; imaging"), "In situ imaging")
        self.assertIsNone(fp.clean_title([]))
        self.assertIsNone(fp.clean_title(None))

    def test_crossref_abstract(self):
        raw = ("<jats:title>Abstract</jats:title>\n <jats:p>CO\n  <jats:sub>2</jats:sub>\n  emissions; "
               "<jats:bold>M</jats:bold>odern grids; the <jats:italic>in situ</jats:italic> method.</jats:p>")
        self.assertEqual(fp.crossref_abstract(raw), "CO2 emissions; Modern grids; the in situ method.")
        self.assertIsNone(fp.crossref_abstract(None))


class ScoringTests(unittest.TestCase):
    PROFILE = {
        "topics": {
            "core": [{"name": "Methane", "keywords": ["methane emissions", "flaring"]}],
            "adjacent": [{"name": "Sensing", "keywords": ["satellite", "Flaring"]}],
            "exclude_keywords": ["landfill"],
        },
        "audience": {"members": [{"name": "Ana", "keywords": ["flux tower"]}]},
    }

    def score(self, title, abstract=None):
        item = {"title": title, "abstract": abstract}
        fp.score_item(item, fp.keyword_index(self.PROFILE), ["landfill"])
        return item

    def test_weights_title_and_abstract(self):
        self.assertEqual(self.score("Methane emissions outlook")["score"], 6)        # core x2
        self.assertEqual(self.score("Outlook", "on methane emissions")["score"], 3)  # core x1
        self.assertEqual(self.score("Flux towers at scale")["score"], 4)               # member x2
        self.assertEqual(self.score("Outlook", "flux tower rollout")["score"], 2)      # member x1
        self.assertEqual(self.score("Satellite drift")["score"], 2)                 # adjacent x2
        self.assertEqual(self.score("Outlook", "satellite drift")["score"], 1)      # adjacent x1
        self.assertEqual(self.score("Nothing here", "nor here")["score"], 0)

    def test_title_hit_counts_once_and_lists_are_filled(self):
        item = self.score("Flaring and flux towers", "Flaring again; satellites too.")
        self.assertEqual(item["score"], 6 + 4 + 1)
        self.assertEqual(item["matched_keywords"], ["flaring", "flux tower", "satellite"])
        self.assertEqual(item["matched_topics"], ["Methane", "Sensing"])
        self.assertEqual(item["matched_members"], ["Ana"])
        self.assertFalse(item["excluded"])

    def test_duplicate_keyword_keeps_highest_weight(self):
        index = fp.keyword_index(self.PROFILE)
        flaring = [e for e in index if wc.norm_text(e["keyword"]) == "flaring"]
        self.assertEqual(len(flaring), 1)
        self.assertEqual((flaring[0]["weight"], flaring[0]["topics"]), (3, ["Methane", "Sensing"]))

    def test_exclude_keywords(self):
        self.assertTrue(self.score("Landfill gas and flaring")["excluded"])
        self.assertTrue(self.score("Gas", "Landfill sites")["excluded"])
        self.assertFalse(self.score("Flaring gas")["excluded"])


class HelperTests(unittest.TestCase):
    def test_allocate(self):
        self.assertEqual(fp.allocate([2, 1], 10), [2, 1])
        self.assertEqual(fp.allocate([2, 1], 1), [1, 0])
        self.assertEqual(fp.allocate([100, 50, 50], 100), [50, 25, 25])
        self.assertEqual(sum(fp.allocate([7, 3, 1], 5)), 5)
        self.assertEqual(fp.allocate([3, 4], 0), [0, 0])

    def test_discovery_query(self):
        self.assertEqual(fp.discovery_query(["wetland methane", ' CH4 "fluxes" ', ""]),
                         '"wetland methane" OR "CH4 fluxes"')

    def test_resolve_ranking_and_ambiguity(self):
        cands = [
            {"display_name": "Energy Research Letters", "type": "journal", "issn": ["2000-0001"], "works_count": 90},
            {"display_name": "International Journal of Energy Research", "type": "journal",
             "issn": ["2000-0002"], "works_count": 9000},
            {"display_name": "Energy Research", "type": "repository", "issn": [], "works_count": 99999},
        ]
        ranked = rj.rank("Energy Research", cands)
        self.assertEqual(ranked[0]["display_name"], "International Journal of Energy Research")
        ambiguous, notes = rj.assess("Energy Research", ranked)
        self.assertTrue(ambiguous)
        self.assertIn("no exact name match", notes[0])
        self.assertIn("is of type 'repository'", notes[0])
        self.assertEqual(rj.assess("Energy Research", [])[1], ["no match"])
        ranked = rj.rank("energy and environmental science", [
            {"display_name": "Energy & Environmental Science", "type": "journal", "issn_l": "1754-5692",
             "issn": ["1754-5706", "1754-5692"], "works_count": 8000},
            {"display_name": "Energy", "type": "journal", "issn": ["0360-5442"], "works_count": 40000}])
        self.assertEqual(rj.ordered_issns(ranked[0]), ["1754-5692", "1754-5706"])
        self.assertEqual(rj.assess("energy and environmental science", ranked), (False, []))

    def test_resolve_yaml_snippet(self):
        best = {"display_name": "Resources Conservation and Recycling", "issn_l": "0921-3449",
                "issn": ["1879-0658", "0921-3449"], "type": "journal"}
        entries = [
            rj.yaml_entry({"query": "Resources, Conservation and Recycling", "best": best}),
            rj.yaml_entry({"query": "resources conservation and recycling", "best": best}),
            rj.yaml_entry({"query": "RCR", "best": best}),
            rj.yaml_entry({"query": "Unknown: \"Journal\"", "best": None}),
        ]
        parsed = yaml.safe_load("\n".join(line for entry in entries for line in entry))
        self.assertEqual([p["name"] for p in parsed], [
            "Resources, Conservation and Recycling", "Resources Conservation and Recycling",
            "Resources Conservation and Recycling", "Unknown: \"Journal\""])
        self.assertEqual(parsed[0]["issn"], ["0921-3449", "1879-0658"])
        self.assertEqual(parsed[3]["issn"], [])

    def test_compute_window_errors(self):
        def args(**kw):
            return SimpleNamespace(**dict({"start": None, "end": None, "date": None}, **kw))
        with self.assertRaises(wc.ConfigError):
            win.compute_window(args(start="2026-11-23"), None)
        with self.assertRaises(wc.ConfigError):
            win.compute_window(args(start="2026-11-23", end="29 Nov"), None)
        with self.assertRaises(wc.ConfigError):
            win.compute_window(args(date="2026-12-01"), {"brief": {"week_starts": "mon"}})
        self.assertEqual(win.compute_window(args(date="2026-12-01"), None)["run_id"], RUN_ID)


# ---------------------------------------------------------------------------
# End-to-end with mocked HTTP
# ---------------------------------------------------------------------------

class FetchPapersEndToEnd(FetchPapersTestCase):
    """One mocked run of the fixture profile, shared by the tests of this class."""
    _shared = None

    def setUp(self):
        if FetchPapersEndToEnd._shared is None:
            FetchPapersEndToEnd._shared = self.run_fetch()
        self.r = FetchPapersEndToEnd._shared

    def test_exit_code_and_document_shape(self):
        self.assertEqual(self.r.code, wc.EXIT_OK, self.r.err)
        doc = self.r.doc
        self.assertEqual(set(doc) >= {"window", "generated_at", "stats", "errors", "items"}, True)
        self.assertEqual((doc["window"]["start"], doc["window"]["end"], doc["window"]["mode"]),
                         (START, END, "explicit"))
        self.assertEqual(doc["errors"], [])
        self.assertTrue(set(doc["stats"]) >= {"journals", "discovery_found", "total_in_window"})
        item_keys = ["id", "group", "source", "doi", "url", "title", "journal", "issn", "publisher", "type",
                     "is_preprint", "online_date", "date_basis", "authors", "author_count", "abstract",
                     "abstract_source", "openalex_id", "topic", "oa_url", "cited_by_count", "score",
                     "matched_keywords", "matched_topics", "matched_members", "previously_reported", "excluded"]
        for item in doc["items"]:
            self.assertEqual(list(item), item_keys)
        self.assertEqual(doc["stats"]["total_in_window"], len(doc["items"]))
        self.assertEqual(len(doc["items"]), 13)
        self.assertEqual(doc["stats"]["discovery_found"], 3)

    def test_two_queries_unioned_by_doi_and_window_filter(self):
        ne = self.r.journal("Nature Geoscience")
        self.assertEqual((ne["issn_used"], ne["found"], ne["in_window"], ne["out_of_window"], ne["dropped_notices"]),
                         ("1752-0894", 7, 4, 1, 2))
        self.assertEqual(ne["query_totals"], {"created": 5, "online": 3})
        self.assertIsNone(self.r.item("10.1038/s41561-026-00002-2"))       # online 2026-12-01, created in window
        self.assertIsNone(self.r.item("10.1016/j.atmosenv.2026.000006"))   # registered 2026-11-22
        early = self.r.item("10.1038/s41561-026-00005-5")                  # registered early, online in window
        self.assertEqual((early["online_date"], early["date_basis"]), ("2026-11-27", "published-online"))
        partial = self.r.item("10.1038/s41561-026-00006-6")
        self.assertEqual((partial["online_date"], partial["date_basis"]), ("2026-11-25", "doi-registered"))
        last_day = self.r.item("10.1016/j.apenergy.2026.000002")           # 2026-11-29T23:30Z
        self.assertEqual(last_day["online_date"], END)
        dois = [i["doi"] for i in self.r.doc["items"] if i["doi"]]
        self.assertEqual(len(dois), len(set(dois)))

    def test_elsevier_item_uses_doi_registration_date(self):
        atm = self.r.item("10.1016/j.atmosenv.2026.000001")
        self.assertEqual((atm["online_date"], atm["date_basis"]), ("2026-11-26", "doi-registered"))
        self.assertEqual((atm["journal"], atm["issn"], atm["publisher"]), ("Atmospheric Environment", "1352-2310", "Elsevier BV"))

    def test_issn_fallback_after_404(self):
        atm = self.r.journal("Atmospheric Environment")
        self.assertEqual((atm["issn_used"], atm["issn_not_found"]), ("1352-2310", ["9999-9999"]))
        self.assertEqual((atm["found"], atm["in_window"], atm["out_of_window"], atm["dropped_notices"]),
                         (6, 2, 1, 3))

    def test_corrections_notices_and_front_matter_dropped(self):
        for doi in ("10.1038/s41561-026-00003-3", "10.1038/s41561-026-00004-4", "10.1016/j.atmosenv.2026.000002",
                    "10.1016/j.atmosenv.2026.000004", "10.1016/j.atmosenv.2026.000005",
                    "10.1016/j.apenergy.2026.000004", "10.1016/j.apenergy.2026.000005"):
            self.assertIsNone(self.r.item(doi), doi)
        reasons = {d["doi"]: d["reason"] for d in self.r.doc["dropped"]}
        self.assertEqual(len(reasons), 7)
        self.assertIn("update-to: retraction", reasons["10.1016/j.atmosenv.2026.000005"])
        self.assertIn("paratext", reasons["10.1016/j.apenergy.2026.000004"])
        self.assertIn("erratum", reasons["10.1016/j.apenergy.2026.000005"])
        for text in ("Author Correction", "Retraction Note", "Editorial Board", "Erratum", "Contents continued",
                     "Notice about Table 3", "Notice of duplicate", "Wind turbine blades", "Gas flaring price shocks"):
            self.assertNotIn(text, self.r.md, text)

    def test_item_fields_and_enrichment(self):
        ne1 = self.r.item("10.1038/s41561-026-00001-1")
        self.assertEqual(ne1["id"], "P001")
        self.assertEqual(ne1["url"], "https://doi.org/10.1038/s41561-026-00001-1")
        self.assertEqual(ne1["authors"], ["Ada Stone", "Bo Li", "Flux Consortium"])
        self.assertEqual(ne1["author_count"], 4)
        self.assertEqual((ne1["abstract"], ne1["abstract_source"]),
                         ("We assess flooding of well pads in coastal basins.", "crossref"))
        self.assertEqual((ne1["openalex_id"], ne1["topic"], ne1["cited_by_count"], ne1["type"]),
                         ("W4000000001", "Gas Flaring and Venting", 2, "article"))
        atm = self.r.item("10.1016/j.atmosenv.2026.000001")             # OpenAlex DOI in upper case
        self.assertEqual(atm["oa_url"], "https://www.sciencedirect.com/science/article/pii/S1352231026000011")
        self.assertEqual((atm["abstract"], atm["abstract_source"], atm["author_count"]), (None, None, 2))
        ae1 = self.r.item("10.1016/j.apenergy.2026.000001")
        self.assertEqual((ae1["abstract"], ae1["abstract_source"]),
                         ("Methane emissions constrain storage deployment.", "openalex"))
        ae3 = self.r.item("10.1016/j.apenergy.2026.000003")
        self.assertEqual((ae3["abstract"], ae3["abstract_source"]),
                         ("CO2 emissions fall when flaring-free completions replace venting.", "crossref"))
        missing = self.r.item("10.1016/j.atmosenv.2026.000003")           # not in OpenAlex
        self.assertEqual((missing["openalex_id"], missing["type"], missing["cited_by_count"], missing["authors"],
                          missing["author_count"]), (None, "journal-article", None, [], None))

    def test_scores(self):
        expected = {
            "10.1038/s41561-026-00001-1": (13, ["flaring", "wetland", "flooding"],
                                           ["Oil and gas methane", "Wetlands", "Flooding"], []),
            "10.1016/j.atmosenv.2026.000001": (12, ["wetland", "satellite", "flooding"],
                                            ["Wetlands", "Flooding"], ["Member A"]),
            "10.1038/s41561-026-00005-5": (2, ["satellite"], [], ["Member A"]),
            "10.1016/j.apenergy.2026.000001": (3, ["methane emissions"], ["Oil and gas methane"], []),
            "10.1016/j.apenergy.2026.000003": (3, ["flaring"], ["Oil and gas methane"], []),
            "10.1038/s41561-026-00006-6": (0, [], [], []),
        }
        for doi, (score, keywords, topics, members) in expected.items():
            item = self.r.item(doi)
            self.assertEqual((item["score"], item["matched_keywords"], item["matched_topics"], item["matched_members"]),
                             (score, keywords, topics, members), doi)

    def test_exclude_and_previously_reported(self):
        landfill = self.r.item("10.1016/j.atmosenv.2026.000003")
        self.assertEqual((landfill["excluded"], landfill["score"]), (True, 6))
        self.assertTrue(self.r.item("10.1016/j.apenergy.2026.000002")["previously_reported"])  # by DOI
        self.assertTrue(self.r.item("10.1038/s41561-026-00005-5")["previously_reported"])      # by title
        # Recorded in the ledger by the run of this same window: not "previously" reported.
        self.assertFalse(self.r.item("10.1038/s41561-026-00001-1")["previously_reported"])
        self.assertTrue(any("unreadable line" in w for w in self.r.doc["warnings"]))
        self.assertEqual([i["id"] for i in self.r.doc["items"][-3:]], ["P011", "P012", "P013"])
        self.assertTrue(all(i["previously_reported"] or i["excluded"] for i in self.r.doc["items"][-3:]))

    def test_ids_follow_screening_order(self):
        ids = [i["id"] for i in self.r.doc["items"]]
        self.assertEqual(ids, [f"P{n:03d}" for n in range(1, 14)])
        by_id = {i["id"]: i["doi"] for i in self.r.doc["items"]}
        self.assertEqual(by_id["P002"], "10.1016/j.atmosenv.2026.000001")
        self.assertEqual(by_id["P005"], "10.1016/j.apenergy.2026.000003")   # score tie: newer first

    def test_discovery(self):
        items = {i["doi"]: i for i in self.r.doc["items"] if i["source"] == "openalex-discovery"}
        self.assertEqual(set(items), {"10.1088/1748-9326/disc001", "10.48550/arxiv.2611.00001", "10.2139/ssrn.5000007"})
        d1 = items["10.1088/1748-9326/disc001"]
        self.assertEqual((d1["group"], d1["is_preprint"], d1["journal"], d1["issn"], d1["date_basis"], d1["score"]),
                         ("Discovery", False, "Environmental Research Letters", "1748-9326",
                          "openalex-publication-date", 6))
        self.assertEqual((d1["authors"], d1["author_count"], d1["abstract"], d1["openalex_id"]),
                         (["Dee One", "Dee Two"], 2, "We map plumes.", "W5000000001"))
        arxiv = items["10.48550/arxiv.2611.00001"]
        self.assertEqual((arxiv["group"], arxiv["is_preprint"], arxiv["type"]), ("Preprints", True, "preprint"))
        searches = self.r.doc["stats"]["discovery"]["searches"]
        self.assertEqual([s["query"] for s in searches], ['"methane emissions" OR "flaring"', '"wetland"'])

    def test_http_calls(self):
        crossref = self.r.fake.calls_to("https://api.crossref.org/")
        openalex = self.r.fake.calls_to("https://api.openalex.org/")
        self.assertEqual((len(crossref), len(openalex)), (8, 3))
        http = self.r.doc["stats"]["http"]
        self.assertEqual((http["crossref"]["calls"], http["openalex"]["calls"]), (8, 3))
        self.assertIn("HTTP calls: crossref 8", self.r.out)
        for url, params in crossref:
            self.assertEqual(params["rows"], 1000)
            self.assertIn("published-online", params["select"])
            self.assertRegex(params["filter"], r"^from-(created|online-pub)-date:2026-11-23,until-\1-date:2026-11-29$")
            self.assertNotIn("mailto", params)
        ae_cursors = [p["cursor"] for u, p in crossref if "/0306-2619/" in u and "created" in p["filter"]]
        self.assertEqual(ae_cursors, ["*", "ae-c2"])
        doi_calls = [p for u, p in openalex if u.endswith("/works") and "search" not in p]
        self.assertEqual(len(doi_calls), 1)
        self.assertEqual(doi_calls[0]["filter"].count("https://doi.org/"), 12)
        self.assertEqual(doi_calls[0]["per-page"], 200)
        for url, params in openalex:
            if "search" in params:
                self.assertEqual(params["filter"],
                                 "from_publication_date:2026-11-23,to_publication_date:2026-11-29,"
                                 "type:article|preprint|review")
                self.assertEqual(params["per-page"], 50)

    def test_screening_markdown(self):
        md = self.r.md
        lines = md.splitlines()
        self.assertEqual(lines[0], f"# Papers screening | {START} to {END}")
        self.assertIn("## Counts in the window", md)
        self.assertIn("- Key journals (cap 3): Nature Geoscience 4 · Atmospheric Environment 2", md)
        self.assertIn("- Field journals (cap 2): Applied Energy 4", md)
        self.assertLess(md.index("## Counts in the window"), md.index("## Key journals"))
        headings = [l for l in lines if l.startswith("## ")]
        self.assertEqual(headings, [
            "## Counts in the window",
            "## Warnings",
            "## Key journals (cap 3): 2 with score > 0, 2 with score 0",
            "## Field journals (cap 2): 2 with score > 0, 1 with score 0",
            "## Discovery (cap 2): 1 with score > 0, 0 with score 0",
            "## Preprints (cap 2): 2 with score > 0, 0 with score 0",
            "## Previously reported (2)",
            "## Excluded by exclude_keywords (1)",
        ])
        first = lines.index("- P001 · score 13 · Nature Geoscience · 2026-11-24 · Flaring signals in wetland methane budgets")
        self.assertEqual(lines[first + 1], "  kw: flaring, wetland, flooding")
        self.assertEqual(lines[first + 2], "  We assess flooding of well pads in coastal basins.")
        self.assertIn("  kw: wetland, satellite, flooding · members: Member A", lines)
        scored = [l for l in lines if re.match(r"^- P\d{3} · score \d+ · ", l)]
        for line in scored:
            self.assertRegex(line, r"^- P\d{3} · score \d+ · [^·]+ · \d{4}-\d{2}-\d{2}( · [a-z-]+)? · .+$")
        self.assertEqual(md.count("### Other titles in the window (score 0)"), 2)
        self.assertIn("**Nature Geoscience (2)**\n- P003 · 2026-11-28 · Thermal storage materials\n"
                      "- P004 · 2026-11-25 · Offshore wind supply chains", md)
        prev = md[md.index("## Previously reported"):md.index("## Excluded")]
        self.assertIn("Perovskite solar modules under field conditions", prev)
        self.assertIn("Heat pumps in cold climates", prev)
        self.assertIn("Landfill gas capture and flaring", md[md.index("## Excluded"):])


class FetchPapersVariants(FetchPapersTestCase):
    def test_max_titles_caps_score_zero_list(self):
        r = self.run_fetch("--max-titles", "1")
        self.assertEqual(r.code, 0)
        self.assertIn("**Nature Geoscience (2, 1 shown)**", r.md)
        self.assertIn("**Applied Energy (1, 0 shown)**", r.md)
        self.assertEqual(r.md.count("more score-0 titles not shown"), 2)
        self.assertEqual(len(r.doc["items"]), 13)   # the cap only affects the screening file

    def test_no_discovery(self):
        r = self.run_fetch("--no-discovery")
        self.assertEqual(r.code, 0)
        self.assertFalse([p for u, p in r.fake.calls if "search" in p])
        self.assertFalse([i for i in r.doc["items"] if i["source"] == "openalex-discovery"])
        self.assertIn("- Discovery: off", r.md)
        self.assertNotIn("## Discovery", r.md)

    def test_preprint_servers_filter(self):
        profile = fixture_profile()
        profile["papers"]["preprints"]["servers"] = ["arXiv"]
        r = self.run_fetch(profile=profile)
        preprints = [i["doi"] for i in r.doc["items"] if i["is_preprint"]]
        self.assertEqual(preprints, ["10.48550/arxiv.2611.00001"])

    def test_preprints_disabled(self):
        profile = fixture_profile()
        profile["papers"]["preprints"]["enabled"] = False
        r = self.run_fetch(profile=profile)
        self.assertEqual([i["doi"] for i in r.doc["items"] if i["source"] == "openalex-discovery"],
                         ["10.1088/1748-9326/disc001"])

    def test_preprints_without_general_discovery(self):
        profile = fixture_profile()
        profile["papers"]["discovery"]["enabled"] = False
        r = self.run_fetch(profile=profile)
        self.assertTrue(all(i["is_preprint"] for i in r.doc["items"] if i["source"] == "openalex-discovery"))
        self.assertEqual(len([i for i in r.doc["items"] if i["is_preprint"]]), 2)

    def test_journal_without_issn_is_resolved_by_name(self):
        profile = fixture_profile()
        profile["papers"]["groups"][0]["journals"][0] = {"name": "Nature Geoscience"}
        r = self.run_fetch(profile=profile)
        self.assertEqual(r.code, 0)
        ne = r.journal("Nature Geoscience")
        self.assertEqual((ne["issn_used"], ne["resolved_by_name"], ne["in_window"]), ("1752-0894", "Nature Geoscience", 4))
        self.assertTrue(any("resolved by name" in w and "1752-0894" in w for w in r.doc["warnings"]))
        self.assertEqual(len(r.fake.calls_to("https://api.openalex.org/sources")), 1)

    def test_failing_source_is_recorded_and_run_continues(self):
        r = self.run_fetch(fake=FakeHttp(fail={("1352-2310", "created"): 500}))
        self.assertEqual(r.code, wc.EXIT_PARTIAL)
        atm = r.journal("Atmospheric Environment")
        self.assertEqual((atm["issn_used"], atm["in_window"]), ("1352-2310", 0))
        self.assertTrue(atm["errors"] and "HTTP 500" in atm["errors"][0])
        self.assertTrue(any(e.startswith("Atmospheric Environment:") for e in r.doc["errors"]))
        self.assertEqual(r.journal("Nature Geoscience")["in_window"], 4)
        self.assertIn("## Errors", r.md)
        self.assertIn("Atmospheric Environment 0 (ERROR)", r.md)

    def test_every_issn_404(self):
        profile = fixture_profile()
        profile["papers"]["groups"][0]["journals"][1]["issn"] = ["9999-9999"]
        r = self.run_fetch(profile=profile)
        self.assertEqual(r.code, wc.EXIT_PARTIAL)
        self.assertIn("404 for every ISSN", r.journal("Atmospheric Environment")["errors"][0])

    def test_missing_profile_is_config_error(self):
        workspace = tempfile.mkdtemp(prefix="wrb_test_")
        self.addCleanup(shutil.rmtree, workspace, True)
        err = io.StringIO()
        with mock.patch.object(wc, "http_json", FakeHttp()), redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = fp.main(["--workspace", workspace, "--start", START, "--end", END])
        self.assertEqual(code, wc.EXIT_CONFIG)
        self.assertIn("Configuration error", err.getvalue())

    def test_missing_groups_is_config_error(self):
        profile = fixture_profile()
        del profile["papers"]["groups"]
        r = self.run_fetch(profile=profile)
        self.assertEqual(r.code, wc.EXIT_CONFIG)
        self.assertIsNone(r.doc)


class ScoredOnlyTests(FetchPapersTestCase):
    def profile(self) -> dict:
        profile = fixture_profile()
        profile["papers"]["groups"][0]["journals"][0]["scored_only"] = True   # Nature Geoscience
        return profile

    def test_zero_score_titles_omitted_with_one_line(self):
        r = self.run_fetch(profile=self.profile())
        self.assertEqual(r.code, 0, r.err)
        self.assertIn("**Nature Geoscience (2)**\n- 2 titles with no keyword match omitted (scored_only)", r.md)
        self.assertNotIn("Thermal storage materials", r.md)
        self.assertNotIn("Offshore wind supply chains", r.md)
        self.assertEqual(r.md.count("omitted (scored_only)"), 1)
        self.assertIn("**Applied Energy (1)**\n- P", r.md)   # other journals unchanged
        self.assertIn("Flaring signals in wetland methane budgets", r.md)   # scored items stay

    def test_papers_json_keeps_everything_and_counts(self):
        r = self.run_fetch(profile=self.profile())
        self.assertEqual(len(r.doc["items"]), 13)
        titles = {i["title"] for i in r.doc["items"]}
        self.assertIn("Thermal storage materials", titles)
        ne = r.journal("Nature Geoscience")
        self.assertEqual((ne["scored_only"], ne["scored_only_omitted"]), (True, 2))
        self.assertEqual((r.journal("Atmospheric Environment")["scored_only"], r.journal("Atmospheric Environment")["scored_only_omitted"]), (False, 0))
        self.assertEqual(r.doc["stats"]["scored_only_omitted"], 2)

    def test_scored_only_titles_do_not_use_the_max_titles_quota(self):
        r = self.run_fetch("--max-titles", "1", profile=self.profile())
        self.assertIn("**Applied Energy (1)**\n- P", r.md)
        self.assertNotIn("more score-0 titles not shown", r.md)

    def test_default_has_no_omission_line(self):
        r = self.run_fetch()
        self.assertNotIn("scored_only", r.md)
        self.assertEqual(r.doc["stats"]["scored_only_omitted"], 0)


class DiscoveryFilterTests(FetchPapersTestCase):
    def profile(self) -> dict:
        profile = fixture_profile()
        profile["topics"]["core"].append({"name": "Peatlands", "keywords": ["peat subsidence"]})
        return profile

    def storage_items(self, r: FetchRun) -> dict:
        return {i["doi"]: i for i in r.doc["items"] if i["doi"] and "synthetic.gs" in i["doi"]
                or (i["doi"] or "").startswith(("10.5281/zenodo.0000003", "10.6084/m9.figshare.0000004"))}

    def test_filter_drops_each_reason_and_keeps_good_results(self):
        r = self.run_fetch(profile=self.profile())
        kept = {i["title"] for i in r.doc["items"] if "peat subsidence" in i["title"].lower()}
        self.assertEqual(kept, {"Peat subsidence modeling under uncertainty", "Peat subsidence preprint on figshare"})
        self.assertEqual(r.doc["stats"]["discovery_dropped"],
                         {"source_not_journal": 2, "generic_repository": 1, "no_abstract_or_doi": 1,
                          "junk_title": 1})
        by_title = {d["title"]: d for d in r.doc["dropped"] if d.get("filter") == "discovery"}
        self.assertEqual(set(by_title), {
            "Peat subsidence conference proceedings", "Peat subsidence dataset description",
            "Peat subsidence note without abstract or DOI", "Top 10 peat subsidence trends",
            "Peat subsidence record without a source"})
        self.assertIn("(source_not_journal)", by_title["Peat subsidence conference proceedings"]["reason"])
        self.assertIn("(generic_repository)", by_title["Peat subsidence dataset description"]["reason"])
        self.assertIn("(no_abstract_or_doi)", by_title["Peat subsidence note without abstract or DOI"]["reason"])
        self.assertIn("(junk_title)", by_title["Top 10 peat subsidence trends"]["reason"])
        self.assertIn("(source_not_journal)", by_title["Peat subsidence record without a source"]["reason"])
        self.assertEqual(by_title["Top 10 peat subsidence trends"]["doi"], "10.5555/synthetic.gs6")
        # the notice counter and the header keep their old meaning
        base = self.run_fetch()
        self.assertEqual(r.doc["stats"]["dropped_notices"], base.doc["stats"]["dropped_notices"])
        self.assertIn("5 discovery results filtered", r.md)
        self.assertIn("Discovery filter dropped:", r.out)

    def test_figshare_preprint_is_kept_as_preprint(self):
        r = self.run_fetch(profile=self.profile())
        item = next(i for i in r.doc["items"] if i["doi"] == "10.6084/m9.figshare.0000004")
        self.assertEqual((item["group"], item["is_preprint"]), ("Preprints", True))

    def test_default_run_filters_nothing(self):
        r = self.run_fetch()
        self.assertEqual(r.doc["stats"]["discovery_dropped"], {})
        self.assertFalse([d for d in r.doc["dropped"] if d.get("filter") == "discovery"])
        self.assertNotIn("discovery results filtered", r.md)

    def test_loose_discovery_keeps_everything(self):
        r = self.run_fetch("--loose-discovery", profile=self.profile())
        kept = {i["title"] for i in r.doc["items"] if "peat subsidence" in i["title"].lower()}
        self.assertEqual(len(kept), 7)
        self.assertEqual(r.doc["stats"]["discovery_dropped"], {})
        self.assertTrue(r.doc["stats"]["loose_discovery"])
        self.assertFalse([d for d in r.doc["dropped"] if d.get("filter") == "discovery"])

    def test_junk_title_pattern(self):
        for title in ("Top 10 ways", "TOP 5 papers", "Press release: new grid", "Webinar on storage",
                      "Call for papers: special issue"):
            self.assertTrue(fp.JUNK_TITLE.match(title), title)
        for title in ("Topology of grids", "Top-down storage models", "Pressure release valves",
                      "Webinars as teaching tools"):
            self.assertFalse(fp.JUNK_TITLE.match(title), title)


class TopicFeedTests(FetchPapersTestCase):
    def profile(self, topics=("T1001", "T1002")) -> dict:
        profile = fixture_profile()
        profile["papers"]["discovery"]["openalex_topics"] = list(topics)
        return profile

    def topic_items(self, r: FetchRun) -> list[dict]:
        return [i for i in r.doc["items"] if i["source"] == "openalex-topic"]

    def test_query_is_one_call_with_the_agreed_filter(self):
        r = self.run_fetch(profile=self.profile())
        self.assertEqual(r.code, 0, r.err)
        calls = [p for u, p in r.fake.calls if p.get("filter", "").startswith("primary_topic.id:")]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["filter"],
                         "primary_topic.id:T1001|T1002,from_publication_date:2026-11-23,"
                         "to_publication_date:2026-11-29,type:article|review,primary_location.source.type:journal")
        self.assertEqual((calls[0]["sort"], calls[0]["per-page"]), ("cited_by_count:desc", 50))
        self.assertEqual(r.doc["stats"]["http"]["openalex"]["calls"], 4)   # 3 as before + 1 topic call

    def test_new_items_only_and_scored(self):
        r = self.run_fetch(profile=self.profile())
        items = {i["doi"]: i for i in self.topic_items(r)}
        # known DOI (Crossref item), listed journal (Atmospheric Environment) and the correction notice are not added
        self.assertEqual(set(items), {"10.5555/synthetic.tf1", "10.5555/synthetic.tf2",
                                      "10.5555/synthetic.tf3", "10.5555/synthetic.tf4"})
        self.assertEqual(sum(1 for i in r.doc["items"] if i["title"] == "Flaring signals in wetland methane budgets"), 1)
        self.assertEqual(items["10.5555/synthetic.tf1"]["score"], 0)       # kept at score 0
        self.assertEqual(items["10.5555/synthetic.tf2"]["score"], 8)       # flaring 6 (title) + flooding 2
        self.assertEqual(items["10.5555/synthetic.tf3"]["score"], 6)
        self.assertEqual({i["group"] for i in items.values()}, {"Topic feed"})
        self.assertEqual(items["10.5555/synthetic.tf1"]["cited_by_count"], 90)
        self.assertTrue(any(d["title"].startswith("Correction:") and d["group"] == "Topic feed" for d in r.doc["dropped"]))
        self.assertEqual(r.doc["stats"]["topic_found"], 4)
        self.assertEqual(r.doc["stats"]["topic_feed"]["topics"], ["T1001", "T1002"])
        self.assertEqual(r.doc["stats"]["discovery_found"], 3)   # unchanged

    def test_screening_section_order_and_format(self):
        r = self.run_fetch(profile=self.profile())
        self.assertIn("\n## Topic feed", r.md)
        section = r.md[r.md.index("## Topic feed:"):]
        section = section[:section.index("\n## ", 5)]
        lines = [l for l in section.splitlines() if l.startswith("- ")]
        self.assertEqual(len(lines), 4)
        ids = {i["title"]: i["id"] for i in self.topic_items(r)}
        self.assertEqual(lines, [
            f"- {ids['Flaring sites exposed to coastal flooding']} · score 8 · Journal of Synthetic Energy · 2026-11-27 · Flaring sites exposed to coastal flooding",
            f"- {ids['Flaring from stranded gas fields']} · score 6 · Journal of Synthetic Energy · 2026-11-24 · Flaring from stranded gas fields",
            f"- {ids['Offshore corrosion control in tidal arrays']} · score 0 · Journal of Synthetic Energy · 2026-11-26 · Offshore corrosion control in tidal arrays",
            f"- {ids['Seabed mapping with autonomous vehicles']} · score 0 · Journal of Synthetic Energy · 2026-11-25 · Seabed mapping with autonomous vehicles",
        ])
        # ids stay unique and the section does not duplicate under another heading
        self.assertEqual(r.md.count("Seabed mapping with autonomous vehicles"), 1)
        self.assertIn("- Topic feed: 4 new items (2 topics, 7 results)", r.md)

    def test_section_is_capped_at_twenty_lines(self):
        fake = FakeHttp()
        base = fake.topic_feed[0]
        fake.topic_feed = []
        for n in range(25):
            work = copy.deepcopy(base)
            work.update(id=f"https://openalex.org/W53{n:08d}", doi=f"https://doi.org/10.5555/synthetic.cap{n}",
                        title=f"Synthetic tidal study number {n:02d}", cited_by_count=n)
            fake.topic_feed.append(work)
        r = self.run_fetch(profile=self.profile(), fake=fake)
        section = r.md[r.md.index("## Topic feed:"):]
        section = section[:section.index("\n## ", 5)]
        self.assertEqual(len([l for l in section.splitlines() if re.match(r"^- P\d{3} · score", l)]), 20)
        self.assertIn("5 more in papers.json", section)
        self.assertIn("number 24", section)           # most cited first
        self.assertEqual(len(self.topic_items(r)), 25)

    def test_no_topics_no_call_no_section(self):
        r = self.run_fetch()
        self.assertFalse([p for u, p in r.fake.calls if p.get("filter", "").startswith("primary_topic.id:")])
        self.assertNotIn("Topic feed", r.md)
        self.assertEqual(self.topic_items(r), [])
        self.assertEqual(r.doc["stats"]["topic_found"], 0)

    def test_no_discovery_skips_topic_feed(self):
        r = self.run_fetch("--no-discovery", profile=self.profile())
        self.assertFalse([p for u, p in r.fake.calls if p.get("filter", "").startswith("primary_topic.id:")])
        self.assertNotIn("Topic feed", r.md)

    def test_invalid_topic_ids_warn_and_failure_is_recorded(self):
        r = self.run_fetch(profile=self.profile(("T1001", "not-a-topic")))
        self.assertTrue(any("not-a-topic" in w for w in r.doc["warnings"]))
        self.assertIn("primary_topic.id:T1001,", next(p["filter"] for u, p in r.fake.calls
                                                       if p.get("filter", "").startswith("primary_topic.id:")))

        class Failing(FakeHttp):
            def _works(self, params):
                if params.get("filter", "").startswith("primary_topic.id:"):
                    raise wc.HttpError(500, "https://api.openalex.org/works", "simulated failure")
                return super()._works(params)

        r = self.run_fetch(profile=self.profile(), fake=Failing())
        self.assertEqual(r.code, wc.EXIT_PARTIAL)
        self.assertTrue(any("topic feed failed" in e for e in r.doc["errors"]))
        self.assertEqual(self.topic_items(r), [])


if __name__ == "__main__":
    unittest.main()
