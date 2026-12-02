"""Offline tests for research_footprint.py, fetch_people.py and fetch_funding.py.

wc.http_json is replaced by a fake that routes each request to a fixture from
tests/fixtures/people and tests/fixtures/funding (fictional data); nothing touches the network.
Run from the repository root: python -m unittest discover -s tests
"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "research-brief" / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import wrb_common as wc  # noqa: E402
import research_footprint as rf  # noqa: E402
import fetch_people as fp  # noqa: E402
import fetch_funding as ff  # noqa: E402

OA = "https://openalex.org/"
# --date pins the run date (deadlines are counted from it) so the tests do not depend on today.
WINDOW = ["--start", "2026-11-23", "--end", "2026-11-29", "--date", "2026-11-29"]
RUN_ID = "2026-11-23_2026-11-29"


def load(*parts: str):
    with open(FIXTURES.joinpath(*parts), encoding="utf-8") as fh:
        return json.load(fh)


class FakeHttp:
    """Stands in for wc.http_json: routes each request to a response and records every call."""

    def __init__(self):
        self.routes = []
        self.calls = []

    def add(self, predicate, response):
        self.routes.append((predicate, response))

    def __call__(self, url, params=None, data=None, headers=None, method=None, retries=3, timeout=40,
                 safe=":|,/"):
        params = dict(params or {})
        self.calls.append({"url": url, "params": params, "data": copy.deepcopy(data), "headers": headers})
        for predicate, response in self.routes:
            if predicate(url, params, data):
                result = response(url, params, data) if callable(response) else response
                if isinstance(result, Exception):
                    raise result
                return copy.deepcopy(result)
        raise AssertionError(f"Unexpected request: {url} {params} {data}")

    def matching(self, fragment: str):
        return [c for c in self.calls if fragment in c["url"]]


def run_main(module, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = module.main(argv)
    return code, out.getvalue(), err.getvalue()


def write_profile(workspace: Path, **sections) -> None:
    profile = {
        "schema_version": 1,
        "reader": {"identity": sections.pop("identity", {})},
        "topics": {"core": [{"name": "Methane", "keywords": ["methane emissions", "flaring"]}],
                   "adjacent": [{"name": "Floods", "keywords": ["flood resilience", "levee"]}]},
        "papers": {"groups": [{"name": "Key journals", "journals": [{"name": "J", "issn": ["1354-1013"]}]}]},
    }
    profile.update(sections)
    # JSON is valid YAML, so the profile loader reads it as is.
    (workspace / "profile.yaml").write_text(json.dumps(profile, indent=1), encoding="utf-8")


def write_ledger(workspace: Path, records: list) -> None:
    (workspace / "ledger").mkdir(parents=True, exist_ok=True)
    with open(workspace / "ledger" / "reported.jsonl", "w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        self.fake = FakeHttp()
        for patcher in (mock.patch.object(wc, "http_json", self.fake),
                        mock.patch.dict(os.environ, {"OPENALEX_API_KEY": "", "WRB_HOME": ""})):
            patcher.start()
            self.addCleanup(patcher.stop)

    def read_json(self, *parts):
        return json.loads(self.ws.joinpath(*parts).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# research_footprint.py
# ---------------------------------------------------------------------------

class FootprintTests(Base):
    def setUp(self):
        super().setUp()
        search = load("people", "author_search_alex_rivera.json")
        records = {short: rec for rec in search["results"] for short in [rec["id"].rsplit("/", 1)[-1]]}
        f = self.fake
        f.add(lambda u, p, d: u.endswith("/authors/orcid:0000-0002-1825-0097"), load("people", "author_A5000000001.json"))
        f.add(lambda u, p, d: "/authors/A" in u, lambda u, p, d: records[u.rsplit("/", 1)[-1]])
        f.add(lambda u, p, d: u.endswith("/authors") and "search" in p and "filter" not in p, search)
        f.add(lambda u, p, d: u.endswith("/institutions"), load("people", "institution_search_uex.json"))
        f.add(lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("author.id:"),
              load("people", "works_footprint.json"))
        f.add(lambda u, p, d: u.startswith("https://pub.orcid.org/"), load("people", "orcid_works.json"))

    def run_fp(self, *args):
        out_dir = self.ws / "setup"
        code, out, err = run_main(rf, list(args) + ["--out-dir", str(out_dir), "--workspace", str(self.ws)])
        data = json.loads((out_dir / "footprint.json").read_text(encoding="utf-8")) if (out_dir / "footprint.json").exists() else None
        md = (out_dir / "footprint.md").read_text(encoding="utf-8") if (out_dir / "footprint.md").exists() else ""
        return code, data, md, out + err

    def test_orcid_path_aggregates_topics_venues_coauthors(self):
        code, data, md, log = self.run_fp("--orcid", "https://orcid.org/0000-0002-1825-0097", "--years", "30")
        self.assertEqual(code, 0, log)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["author"]["openalex_ids"], ["A5000000001"])
        self.assertEqual(data["author"]["orcid"], "0000-0002-1825-0097")
        agg = data["aggregates"]
        self.assertEqual(agg["analyzed"], 6)                     # the dataset is not counted
        self.assertEqual(agg["types"]["dataset"], 1)
        self.assertEqual({t["name"]: t["count"] for t in agg["topics"]},
                         {"Wetland Methane Fluxes and Hydrology": 3, "Satellite Remote Sensing of Methane Emissions": 2})
        self.assertEqual(agg["topics"][0]["subfield"], "Global and Planetary Change")
        self.assertEqual(agg["topics"][0]["field"], "Environmental Science")
        self.assertEqual(agg["no_topic"], 1)
        venues = agg["venues"]
        self.assertEqual([v["name"] for v in venues], ["Global Change Biology",
                                                       "Remote Sensing of Environment",
                                                       "arXiv (Cornell University)"])
        self.assertEqual(venues[0]["issn"], ["1354-1013", "1365-2486"])   # ISSN-L first
        self.assertEqual((venues[0]["count"], venues[0]["openalex_id"], venues[0]["type"]), (2, "S9000000001", "journal"))
        self.assertEqual(agg["no_venue"], 1)
        self.assertEqual([(c["name"], c["openalex_id"], c["count"], c["last_year"]) for c in agg["coauthors"]],
                         [("Priya Natarajan", "A5000000011", 3, 2026), ("Sam Chen", "A5000000010", 3, 2026),
                          ("Lee Morgan", "A5000000012", 2, 2025)])
        keywords = {k["name"]: k["count"] for k in agg["keywords"]}
        self.assertEqual((keywords["flaring"], keywords["methane emissions"], keywords["flood risk"]), (2, 2, 1))
        recent = agg["recent_works"]
        self.assertEqual([w["openalex_id"] for w in recent],
                         ["W2000000001", "W2000000002", "W2000000003", "W2000000004", "W2000000006", "W2000000007"])
        self.assertEqual(recent[2]["title"], "Venting scenarios for offshore platforms")   # markup removed
        self.assertEqual(recent[0]["doi"], "10.1111/gcb.2026.0001")
        self.assertEqual(agg["most_cited_works"][0]["openalex_id"], "W2000000007")
        # ORCID cross-check: DOI match is case-insensitive, title match when there is no DOI.
        orcid = data["orcid_works"]
        self.assertEqual((orcid["orcid_source"], orcid["works_total"], orcid["works_since_from_year"]), ("argument", 5, 4))
        self.assertEqual(orcid["matched_in_openalex"], 3)
        self.assertEqual([i["title"] for i in orcid["orcid_only"]], ["A conference paper only on ORCID"])
        self.assertEqual(orcid["openalex_only_count"], 3)
        self.assertEqual(orcid["journals"][0], {"name": "Global Change Biology", "count": 2})
        # One free author lookup, one works page, one ORCID request.
        self.assertEqual(data["http_calls"], {"openalex": 2, "orcid": 1})
        works_call = self.fake.matching("api.openalex.org/works")[0]["params"]
        self.assertTrue(works_call["filter"].startswith("author.id:A5000000001,from_publication_date:"))
        self.assertEqual((works_call["per-page"], works_call["cursor"], works_call["sort"]), (200, "*", "publication_date:desc"))
        self.assertIn("primary_topic", works_call["select"])
        orcid_call = self.fake.matching("pub.orcid.org")[0]
        self.assertEqual(orcid_call["url"], "https://pub.orcid.org/v3.0/0000-0002-1825-0097/works")
        self.assertEqual(orcid_call["headers"], {"Accept": "application/json"})
        # footprint.md carries ready-to-paste profile lines.
        self.assertIn('`- {name: "Global Change Biology", issn: ["1354-1013", "1365-2486"]}`', md)
        self.assertIn('`- {name: "Sam Chen", openalex_author_id: "A5000000010"}`', md)
        for heading in ("## Research topics", "## Suggested keywords", "## Venues", "## Frequent coauthors",
                        "## 15 most recent works", "## ORCID cross-check"):
            self.assertIn(heading, md)

    def test_ambiguous_name_with_shared_affiliation_lists_all_records(self):
        code, data, md, log = self.run_fp("--name", "Alex Rivera", "--affiliation", "University of Example")
        self.assertEqual(code, 0, log)
        self.assertEqual(data["status"], "ambiguous")
        self.assertEqual(data["reason"], "several_records_match_the_name_and_affiliation")
        self.assertEqual([c["openalex_id"] for c in data["candidates"]], ["A5000000001", "A5000000002"])
        first = data["candidates"][0]
        self.assertEqual(first["institutions"], ["University of Example"])
        self.assertEqual((first["works_count"], first["orcid"]), (120, "0000-0002-1825-0097"))
        self.assertEqual(first["top_topics"][0], "Wetland Methane Fluxes and Hydrology")
        self.assertEqual(first["matched_affiliation"], "University of Example")
        self.assertEqual(first["affiliations"][0], {"name": "University of Example", "years": "2024-2026"})
        self.assertEqual(len(self.fake.calls), 1)               # one name search, then stop
        self.assertIsNone(data["aggregates"])
        self.assertIn("author not resolved", md)
        self.assertIn("`A5000000002`", md)

    def test_ambiguous_without_affiliation(self):
        code, data, _, log = self.run_fp("--name", "Alex Rivera")
        self.assertEqual(code, 0, log)
        self.assertEqual((data["status"], data["reason"]), ("ambiguous", "several_records_match_the_name"))
        self.assertEqual(len(data["candidates"]), 3)

    def test_affiliation_narrows_to_one_record(self):
        for affiliation, expected in (("Other Institute of Technology", "A5000000003"), ("Old College", "A5000000001")):
            with self.subTest(affiliation=affiliation):
                self.fake.calls.clear()
                code, data, _, log = self.run_fp("--name", "Alex Rivera", "--affiliation", affiliation, "--years", "30")
                self.assertEqual(data["status"], "candidate", log)      # name-based: never "ok"
                self.assertEqual(data["author"]["openalex_ids"], [expected])
                self.assertEqual(len(self.fake.matching("api.openalex.org/works")), 1)

    def test_single_name_match_is_a_candidate_with_the_full_footprint(self):
        code, data, md, log = self.run_fp("--name", "Alex Rivera", "--affiliation", "Old College", "--years", "30")
        self.assertEqual(code, 0, log)
        self.assertEqual((data["status"], data["reason"]), ("candidate", "matched by name; confirm identity"))
        cand = data["candidates"]
        self.assertEqual(len(cand), 1)
        self.assertEqual(cand[0]["openalex_id"], "A5000000001")
        for key in ("display_name", "institutions", "orcid", "works_count", "top_topics"):
            self.assertIn(key, cand[0])
        self.assertEqual(cand[0]["orcid"], "0000-0002-1825-0097")
        self.assertEqual(data["works_source"], "author")
        self.assertEqual(data["aggregates"]["analyzed"], 6)       # footprint aggregates are present
        self.assertTrue(data["aggregates"]["topics"])
        self.assertEqual(data["author"]["openalex_ids"], ["A5000000001"])
        self.assertIn("Unconfirmed: matched by name only", md)
        self.assertIn("## Research topics", md)
        self.assertIsNone(data["orcid_works"])                    # no cross-check before confirmation
        # ORCID and OpenAlex-id resolution keep status ok
        self.assertEqual(self.run_fp("--openalex-author", "A5000000001", "--years", "30")[1]["status"], "ok")
        self.assertEqual(self.run_fp("--orcid", "0000-0002-1825-0097", "--years", "30")[1]["status"], "ok")

    def test_topic_ids_and_paste_line_in_markdown(self):
        code, data, md, log = self.run_fp("--orcid", "0000-0002-1825-0097", "--years", "30")
        ids = [t["id"] for t in data["aggregates"]["topics"]]
        self.assertEqual(ids, ["T9000000001", "T9000000002"])
        self.assertIn("(Global and Planetary Change · Environmental Science) · `T9000000001`", md)
        self.assertIn('`openalex_topics: ["T9000000001", "T9000000002"]`', md)

    def test_footprint_from_dois_without_an_author_record(self):
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("doi:"),
                                    load("people", "works_by_doi_footprint.json")))
        code, data, md, log = self.run_fp("--dois", "https://doi.org/10.1111/GCB.2026.0001, 10.1016/j.rse.2026.0002,10.9999/missing")
        self.assertEqual(code, 0, log)
        self.assertEqual((data["status"], data["works_source"]), ("ok", "dois"))
        self.assertIsNone(data["author"])
        self.assertEqual(data["aggregates"]["analyzed"], 2)
        self.assertEqual(data["totals"]["works_fetched"], 2)
        self.assertTrue(any("10.9999/missing" in n for n in data["notes"]))
        call = self.fake.matching("api.openalex.org/works")[0]["params"]
        self.assertEqual(call["filter"], "doi:10.1111/gcb.2026.0001|10.1016/j.rse.2026.0002|10.9999/missing")
        self.assertIn("primary_topic", call["select"])
        self.assertEqual(self.fake.matching("pub.orcid.org"), [])
        self.assertIn("openalex_topics:", md)
        self.assertIn("## Research topics", md)
        self.assertNotIn("OpenAlex author id", md)
        self.assertEqual(len(self.fake.calls), 1)

    def test_dois_are_batched_by_fifty(self):
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works"),
                                    {"meta": {"count": 0, "next_cursor": None}, "results": []}))
        dois = ",".join(f"10.5555/x.{k}" for k in range(120))
        code, data, md, log = self.run_fp("--dois", dois)
        self.assertEqual(data["status"], "not_found")
        self.assertEqual([len(c["params"]["filter"].split("|")) for c in self.fake.calls], [50, 50, 20])

    def test_bad_doi_is_a_configuration_error(self):
        code, data, _, log = self.run_fp("--dois", "not-a-doi")
        self.assertEqual(code, 2)
        self.assertEqual(self.fake.calls, [])

    def test_affiliation_acronym_resolved_through_institution_record(self):
        code, data, _, log = self.run_fp("--name", "Alex Rivera", "--affiliation", "UEx")
        self.assertEqual(data["status"], "ambiguous", log)
        self.assertEqual([c["openalex_id"] for c in data["candidates"]], ["A5000000001", "A5000000002"])
        # every name match was already on the first page, so no second author search
        self.assertEqual([c["url"].rsplit("/", 1)[-1] for c in self.fake.calls], ["authors", "institutions"])

    def test_several_ids_of_one_person_are_merged(self):
        code, data, _, log = self.run_fp("--openalex-author", "A5000000001,https://openalex.org/A5000000002", "--years", "30")
        self.assertEqual(code, 0, log)
        self.assertEqual(data["author"]["openalex_ids"], ["A5000000001", "A5000000002"])
        self.assertEqual(data["author"]["works_count"], 123)
        works_filter = self.fake.matching("api.openalex.org/works")[0]["params"]["filter"]
        self.assertTrue(works_filter.startswith("author.id:A5000000001|A5000000002,"))
        self.assertIsNotNone(data["orcid_works"])               # ORCID linked in OpenAlex
        self.assertEqual(data["orcid_works"]["orcid_source"], "openalex")

    def test_large_team_works_are_not_counted_for_coauthors(self):
        works = load("people", "works_footprint.json")["results"]
        big = copy.deepcopy(works[0])
        big["id"] = OA + "W2999999999"
        big["authorships"] = [{"author": {"id": f"{OA}A59{k:08d}", "display_name": f"Member {k}"}} for k in range(60)]
        agg = rf.aggregate(works + [big], {"A5000000001"})
        self.assertEqual(agg["large_team_works"], 1)
        self.assertNotIn("Member 1", [c["name"] for c in agg["coauthors"]])
        self.assertEqual(agg["coauthors_total"], 3)

    def test_bad_orcid_is_a_configuration_error(self):
        code, data, _, log = self.run_fp("--orcid", "1234")
        self.assertEqual(code, 2)
        self.assertIn("ORCID", log)
        self.assertEqual(self.fake.calls, [])

    def test_unknown_orcid_still_reports_orcid_works(self):
        self.fake.routes.insert(0, (lambda u, p, d: "/authors/orcid:" in u,
                                    wc.HttpError(404, "https://api.openalex.org/authors/orcid:x", "Not Found")))
        code, data, md, _ = self.run_fp("--orcid", "0000-0002-1825-0097", "--years", "30")
        self.assertEqual(code, 1)
        self.assertEqual(data["status"], "not_found")
        self.assertEqual(data["orcid_works"]["works_total"], 5)
        self.assertIn("author not found", md)

    def test_api_key_is_not_written_to_outputs(self):
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works"),
                                    wc.HttpError(500, "https://api.openalex.org/works?api_key=SECRET123&filter=x", "boom")))
        with mock.patch.dict(os.environ, {"OPENALEX_API_KEY": "SECRET123"}):
            code, data, md, _ = self.run_fp("--orcid", "0000-0002-1825-0097", "--years", "30")
        self.assertEqual(code, 1)
        self.assertEqual(self.fake.calls[0]["params"]["api_key"], "SECRET123")
        text = (self.ws / "setup" / "footprint.json").read_text(encoding="utf-8") + md
        self.assertNotIn("SECRET123", text)
        self.assertEqual(data["errors"][0]["step"], "works")


# ---------------------------------------------------------------------------
# fetch_people.py
# ---------------------------------------------------------------------------

def own_works(n: int) -> list:
    return [{"id": f"{OA}W1{k:09d}", "doi": f"https://doi.org/10.5555/own.{k}", "display_name": f"Own work {k}",
             "publication_year": 2010 + k % 15, "cited_by_count": 1000 - k} for k in range(1, n + 1)]


class PeopleTests(Base):
    def setUp(self):
        super().setUp()
        self.cites_calls = []
        self.own = own_works(120)
        authors = {"A5000000001": "Alex Rivera", "A5100000001": "Sam Chen", "A5100000002": "Priya Natarajan"}
        f = self.fake
        f.add(lambda u, p, d: u.endswith("/authors/orcid:0000-0002-1825-0097"), load("people", "author_A5000000001.json"))
        f.add(lambda u, p, d: "/authors/A" in u,
              lambda u, p, d: {"id": OA + u.rsplit("/", 1)[-1], "display_name": authors[u.rsplit("/", 1)[-1]], "works_count": 9})
        f.add(lambda u, p, d: u.endswith("/works") and p.get("filter") == "author.id:A5000000001", self.own_page)
        f.add(lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("cites:"), self.citing_page)
        f.add(lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("author.id:A5100000001|A5100000002,"),
              load("people", "followed_works.json"))

    def own_page(self, url, params, data):
        per, cursor = int(params["per-page"]), params.get("cursor", "*")
        start = 0 if cursor == "*" else int(cursor)
        nxt = str(start + per) if start + per < len(self.own) else None
        return {"meta": {"count": len(self.own), "next_cursor": nxt, "cost_usd": 0.0001},
                "results": self.own[start:start + per]}

    def citing_page(self, url, params, data):
        cites, rest = params["filter"].split(",", 1)
        self.assertEqual(rest, "from_publication_date:2026-11-23,to_publication_date:2026-11-29")
        ids = cites[len("cites:"):].split("|")
        self.assertLessEqual(len(ids), 50)
        self.cites_calls.append(ids)
        results = [w for w in load("people", "citing_works.json")["results"]
                   if {r.rsplit("/", 1)[-1] for r in w["referenced_works"]} & set(ids)]
        return {"meta": {"count": len(results), "next_cursor": None, "cost_usd": 0.0001}, "results": results}

    def profile(self, identity=None, citations=True, follow=None):
        write_profile(self.ws, identity=identity if identity is not None else {"openalex_author_id": "A5000000001"},
                      people={"enabled": True, "citations_of_my_work": citations, "cap": 5,
                              "follow_authors": follow if follow is not None else [
                                  {"name": "Sam Chen", "openalex_author_id": "A5100000001"},
                                  {"name": "Priya Natarajan", "openalex_author_id": "https://openalex.org/A5100000002"},
                                  {"name": "No Id Person"}]})

    def run_people(self, *extra):
        code, out, err = run_main(fp, ["--workspace", str(self.ws)] + WINDOW + list(extra))
        return code, self.read_json("runs", RUN_ID, "people.json"), out + err

    def test_citations_are_batched_and_intersected_with_own_works(self):
        self.profile()
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual([len(ids) for ids in self.cites_calls], [50, 50, 20])
        self.assertEqual(sorted(i for ids in self.cites_calls for i in ids), sorted(f"W1{k:09d}" for k in range(1, 121)))
        self.assertEqual(data["reader"], {"openalex_author_id": "A5000000001", "openalex_author_ids": ["A5000000001"],
                                          "display_name": "Alex Rivera", "works_source": "author",
                                          "works_considered": 120, "works_total": 120})
        citations = data["citations"]
        self.assertEqual([c["openalex_id"] for c in citations], ["W9000000002", "W9000000001", "W9000000003"])
        two = citations[1]                                       # found in batches 1 and 2, listed once
        self.assertEqual([c["openalex_id"] for c in two["cites"]], ["W1000000001", "W1000000075"])
        self.assertEqual(two["cites"][0], {"openalex_id": "W1000000001", "title": "Own work 1", "year": 2011})
        self.assertEqual((two["doi"], two["url"]), ("10.1016/j.enpol.2026.900001", "https://doi.org/10.1016/j.enpol.2026.900001"))
        self.assertEqual((two["authors"], two["author_count"], two["venue"]), (["Robin Diaz", "Kim Okafor"], 2, "Energy Policy"))
        self.assertEqual(two["abstract"], "We use flaring intensity data.")
        self.assertFalse(two["self_citation"])
        self.assertTrue(citations[0]["self_citation"])
        self.assertEqual(citations[2]["url"], OA + "W9000000003")   # no DOI: OpenAlex page
        for key in ("openalex_id", "doi", "url", "title", "venue", "publication_date", "type", "authors",
                    "author_count", "abstract", "previously_reported", "cites"):
            self.assertIn(key, two)
        own_call = self.fake.matching("api.openalex.org/works")[0]["params"]
        self.assertEqual((own_call["sort"], own_call["per-page"]), ("cited_by_count:desc", 200))
        self.assertEqual(data["stats"]["http_calls"], {"openalex": 8})   # 3 lookups, own works, 3 cites, followed
        self.assertTrue(any("No Id Person" in w for w in data["warnings"]))

    def test_followed_authors_are_grouped(self):
        self.profile(citations=False)
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertIsNone(data["reader"])
        self.assertEqual(data["citations"], [])
        groups = {g["author"]["openalex_author_id"]: g for g in data["followed"]}
        self.assertEqual(list(groups), ["A5100000001", "A5100000002"])
        self.assertEqual(groups["A5100000001"]["author"]["name"], "Sam Chen")
        self.assertEqual([(w["openalex_id"], w["author_position"]) for w in groups["A5100000001"]["works"]],
                         [("W9100000002", "middle"), ("W9100000001", "first")])
        self.assertEqual([(w["openalex_id"], w["author_position"]) for w in groups["A5100000002"]["works"]],
                         [("W9100000003", "first"), ("W9100000002", "last")])
        flt = self.fake.matching("api.openalex.org/works")[0]["params"]["filter"]
        self.assertEqual(flt, "author.id:A5100000001|A5100000002,from_publication_date:2026-11-23,"
                              "to_publication_date:2026-11-29")
        self.assertEqual(data["stats"]["followed_works"], 3)

    def test_identity_by_orcid_and_paging_of_own_works(self):
        self.own = own_works(250)
        self.profile(identity={"orcid": "0000-0002-1825-0097"}, follow=[])
        code, data, log = self.run_people("--max-own-works", "250")
        self.assertEqual(code, 0, log)
        self.assertTrue(self.fake.calls[0]["url"].endswith("/authors/orcid:0000-0002-1825-0097"))
        self.assertEqual(data["reader"]["openalex_author_id"], "A5000000001")
        own_calls = [c["params"] for c in self.fake.matching("api.openalex.org/works") if c["params"]["filter"] == "author.id:A5000000001"]
        self.assertEqual([(c["per-page"], c["cursor"]) for c in own_calls], [(200, "*"), (50, "200")])
        self.assertEqual(len(self.cites_calls), 5)
        self.assertEqual(data["reader"]["works_considered"], 250)

    def test_previously_reported_ignores_the_current_run(self):
        self.profile()
        write_ledger(self.ws, [
            {"run_id": "2026-11-16_2026-11-22", "item_id": "D1", "title": "x", "doi": "10.1016/j.enpol.2026.900001", "url": None},
            {"run_id": RUN_ID, "item_id": "D2", "title": "New paper by Priya Natarajan", "doi": None,
             "url": "https://doi.org/10.1038/s41561-026-910003"},
        ])
        code, data, log = self.run_people()
        flags = {c["openalex_id"]: c["previously_reported"] for c in data["citations"]}
        self.assertEqual(flags, {"W9000000001": True, "W9000000002": False, "W9000000003": False})
        priya = [g for g in data["followed"] if g["author"]["openalex_author_id"] == "A5100000002"][0]
        self.assertFalse(priya["works"][0]["previously_reported"])

    def test_non_papers_are_skipped_unless_all_types(self):
        followed = load("people", "followed_works.json")
        dataset = copy.deepcopy(followed["results"][0])
        dataset.update(id=OA + "W9100000009", type="dataset", display_name="Data for: New paper by Sam Chen")
        followed["results"].append(dataset)
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works")
                                    and p.get("filter", "").startswith("author.id:A5100000001|"), followed))
        self.profile(citations=False)
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        ids = [w["openalex_id"] for g in data["followed"] for w in g["works"]]
        self.assertNotIn("W9100000009", ids)
        self.assertEqual(data["stats"]["skipped_non_papers"], {"dataset": 1})
        self.assertEqual(data["stats"]["followed_works"], 3)
        self.assertFalse(any("merged" in w for w in data["warnings"]))
        code, data, log = self.run_people("--all-types")
        self.assertIn("W9100000009", [w["openalex_id"] for g in data["followed"] for w in g["works"]])
        self.assertEqual(data["stats"]["skipped_non_papers"], {})

    def test_no_identity_warns_without_requests(self):
        self.profile(identity={}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual(self.fake.calls, [])
        self.assertTrue(any("reader.identity" in w for w in data["warnings"]))

    def doi_routes(self, citing="citing_works_newcomer.json"):
        """DOI lookups return the two newcomer works (the third DOI in a profile is not found)."""
        self.doi_calls = []

        def doi_page(u, p, d):
            self.doi_calls.append(p["filter"])
            return load("people", "works_by_doi_own.json")

        def cites_page(u, p, d):
            self.cites_calls.append(p["filter"].split(",", 1)[0][len("cites:"):].split("|"))
            return load("people", citing)

        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("doi:"), doi_page))
        self.fake.routes.insert(1, (lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("cites:"), cites_page))

    def test_identity_works_only_no_author_record(self):
        self.doi_routes()
        self.profile(identity={"works": ["https://doi.org/10.5555/NEWCOMER.0001", "10.5555/newcomer.0002",
                                         "10.5555/newcomer.0001"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual(self.doi_calls, ["doi:10.5555/newcomer.0001|10.5555/newcomer.0002"])   # de-duplicated
        self.assertEqual(self.cites_calls, [["W3000000001", "W3000000002"]])
        self.assertEqual(data["reader"], {"openalex_author_id": None, "openalex_author_ids": [],
                                          "display_name": None, "works_source": "dois",
                                          "works_considered": 2, "works_total": 2})
        self.assertEqual([c["openalex_id"] for c in data["citations"]], ["W9300000001"])
        cited = data["citations"][0]["cites"]
        self.assertEqual(cited, [{"openalex_id": "W3000000002", "title": "Flood pulses in fictional marshes", "year": 2026}])
        self.assertFalse(data["citations"][0]["self_citation"])
        self.assertEqual(self.fake.matching("/authors"), [])            # no author lookup at all
        self.assertEqual(data["warnings"], [])
        self.assertEqual(data["stats"]["http_calls"], {"openalex": 2})

    def test_identity_works_and_author_are_unioned(self):
        self.doi_routes()
        self.fake.routes.insert(2, (lambda u, p, d: u.endswith("/works") and p.get("filter") == "author.id:A5000000001",
                                    {"meta": {"count": 1, "next_cursor": None}, "results": self.own[:1]}))
        self.profile(identity={"openalex_author_id": "A5000000001", "works": ["10.5555/newcomer.0001"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual(self.cites_calls, [["W1000000001", "W3000000001", "W3000000002"]])
        self.assertEqual((data["reader"]["works_source"], data["reader"]["works_considered"],
                          data["reader"]["works_total"]), ("author+dois", 3, 3))
        self.assertEqual(data["reader"]["openalex_author_ids"], ["A5000000001"])
        self.assertEqual(data["citations"][0]["cites"][0]["openalex_id"], "W3000000002")

    def test_author_record_without_works_falls_back_to_dois(self):
        self.doi_routes()
        self.fake.routes.insert(2, (lambda u, p, d: u.endswith("/works") and p.get("filter") == "author.id:A5000000001",
                                    {"meta": {"count": 0, "next_cursor": None}, "results": []}))
        self.profile(identity={"openalex_author_id": "A5000000001", "works": ["10.5555/newcomer.0001"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual((data["reader"]["works_source"], data["reader"]["works_considered"]), ("dois", 2))
        self.assertTrue(any("lists no works" in w for w in data["warnings"]))

    def test_author_404_with_dois_is_a_warning_and_exit_zero(self):
        self.doi_routes()
        self.fake.routes.insert(0, (lambda u, p, d: "/authors/" in u,
                                    wc.HttpError(404, "https://api.openalex.org/authors/A5000000001", "Not Found")))
        self.profile(identity={"openalex_author_id": "A5000000001", "works": ["10.5555/newcomer.0001"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual(data["errors"], [])
        self.assertTrue(any("no author record" in w for w in data["warnings"]), data["warnings"])
        self.assertEqual(data["reader"]["works_source"], "dois")

    def test_author_404_without_working_dois_stays_an_error(self):
        self.fake.routes.insert(0, (lambda u, p, d: "/authors/" in u,
                                    wc.HttpError(404, "https://api.openalex.org/authors/A5000000001", "Not Found")))
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("doi:"),
                                    {"meta": {"count": 0}, "results": []}))
        self.profile(identity={"openalex_author_id": "A5000000001", "works": ["10.5555/ghost.1"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 1, log)
        self.assertTrue(data["errors"])

    def test_doi_not_found_in_openalex_warns(self):
        self.doi_routes()
        self.profile(identity={"works": ["10.5555/newcomer.0001", "10.5555/newcomer.0002", "10.5555/ghost.9"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertTrue(any("10.5555/ghost.9" in w and "not found" in w for w in data["warnings"]), data["warnings"])
        self.assertEqual(data["reader"]["works_considered"], 2)

    def test_no_doi_found_means_no_citation_check(self):
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/works") and p.get("filter", "").startswith("doi:"),
                                    {"meta": {"count": 0}, "results": []}))
        self.profile(identity={"works": ["10.5555/ghost.1", "not a doi"]}, follow=[])
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertEqual(data["citations"], [])
        self.assertTrue(any("not a DOI" in w for w in data["warnings"]))
        self.assertTrue(any("none of the DOIs" in w for w in data["warnings"]))
        self.assertFalse([c for c in self.fake.calls if c["params"].get("filter", "").startswith("cites:")])

    def test_absent_people_block_is_disabled(self):
        write_profile(self.ws, identity={"openalex_author_id": "A5000000001"})   # no people block
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertIn("people disabled", log)
        self.assertEqual(self.fake.calls, [])
        self.assertEqual((data["reader"], data["citations"], data["followed"], data["errors"]), (None, [], [], []))
        for key in ("window", "generated_at", "reader", "citations", "followed", "stats", "warnings", "errors"):
            self.assertIn(key, data)
        self.assertTrue(any("not set" in w for w in data["warnings"]), data["warnings"])

    def test_people_block_without_enabled_is_disabled(self):
        write_profile(self.ws, identity={"openalex_author_id": "A5000000001"},
                      people={"citations_of_my_work": True, "follow_authors": []})
        code, data, log = self.run_people()
        self.assertEqual(code, 0, log)
        self.assertIn("people disabled", log)
        self.assertEqual(self.fake.calls, [])

    def test_malformed_identity_is_a_configuration_error(self):
        self.profile(identity={"openalex_author_id": "W123"})
        code, _, err = run_main(fp, ["--workspace", str(self.ws)] + WINDOW)
        self.assertEqual(code, 2)
        self.assertEqual(self.fake.calls, [])


# ---------------------------------------------------------------------------
# fetch_funding.py
# ---------------------------------------------------------------------------

class FundingHelperTests(unittest.TestCase):
    def test_grants_gov_dates_to_iso(self):
        cases = {"08/07/2026": "2026-08-07", "2/3/2027": "2027-02-03", "01/01/2099": "2099-01-01",
                 "2027-01-15-00-00-00": "2027-01-15", "Jan 15, 2027 12:00:00 AM EST": "2027-01-15",
                 "": None, None: None, "13/45/2026": None, "rolling": None}
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(ff.gg_date(raw), expected)

    def test_award_amounts_and_placeholders(self):
        self.assertEqual(ff.money("1,500,000"), 1500000)
        self.assertEqual(ff.money("150000.00"), 150000)
        self.assertEqual(ff.money(2000000), 2000000)
        for placeholder in ("0", "1", "none", "", None):
            self.assertIsNone(ff.money(placeholder))
        self.assertEqual(ff.count("1"), 1)
        self.assertIsNone(ff.count("0"))

    def test_multi_word_keywords_are_quoted(self):
        self.assertEqual(ff.grants_query("methane  emissions"), '"methane emissions"')
        self.assertEqual(ff.grants_query("flaring"), "flaring")
        self.assertEqual(ff.grants_query('"already quoted"'), '"already quoted"')
        self.assertEqual(ff.grants_query("solar OR wind"), "solar OR wind")
        self.assertEqual(ff.grants_query("methane emissions", any_word=True), "methane emissions")


class FundingTests(Base):
    def setUp(self):
        super().setUp()
        searches = {'"methane emissions"': load("funding", "search_methane_emissions.json"),
                    '"flood resilience"': load("funding", "search_flood_resilience.json")}
        details = {100001: load("funding", "fetch_100001_synopsis.json"), 100005: load("funding", "fetch_100005_forecast.json")}
        f = self.fake
        f.add(lambda u, p, d: u.endswith("/search2"), lambda u, p, d: searches[d["keyword"]])
        f.add(lambda u, p, d: u.endswith("/fetchOpportunity"),
              lambda u, p, d: details.get(d["opportunityId"]) or {
                  "errorcode": 0, "data": {"id": d["opportunityId"], "docType": "synopsis",
                                           "synopsis": {"awardCeiling": "none", "synopsisDesc": "Short."}}})

    def profile(self, **funding):
        settings = {"enabled": True, "cap": 4, "remind_within_days": 45, "eligibility": "PhD student",
                    "grants_gov": {"enabled": True, "keywords": ["methane emissions", "flood resilience"]}}
        settings.update(funding)
        write_profile(self.ws, funding=settings)

    def run_funding(self, *extra):
        code, out, err = run_main(ff, ["--workspace", str(self.ws)] + WINDOW + list(extra))
        return code, self.read_json("runs", RUN_ID, "funding.json"), out + err

    def test_union_flags_drop_and_details(self):
        self.profile()
        code, data, log = self.run_funding("--details", "5")
        self.assertEqual(code, 0, log)
        items = {i["id"]: i for i in data["items"]}
        # union by id across keywords; 100003 and 100007 closed before the window end (2026-11-29)
        self.assertEqual(data["stats"]["unique_opportunities"], 8)
        self.assertEqual(data["stats"]["dropped_closed"], 2)
        self.assertNotIn("100003", items)
        self.assertNotIn("100007", items)
        self.assertEqual(items["100001"]["found_by"], ["methane emissions", "flood resilience"])
        # order: new or closing soon first, then title keyword hits
        self.assertEqual([i["id"] for i in data["items"]], ["100008", "100001", "100006", "100002", "100005", "100004"])
        one = items["100001"]
        self.assertEqual(one["title"], "Methane Emissions Monitoring Research & Development")
        self.assertEqual((one["open_date"], one["close_date"]), ("2026-11-25", "2026-12-10"))
        self.assertEqual((one["new_in_window"], one["closes_within_days"]), (True, 11))
        self.assertEqual(one["matched_keywords"], ["methane emissions"])
        self.assertEqual(one["url"], "https://www.grants.gov/search-results-detail/100001")
        self.assertEqual((one["agency"], one["agency_code"], one["status"], one["doc_type"], one["number"]),
                         ("Example Office of Energy", "DOE-EX", "posted", "synopsis", "EX-FOA-0001"))
        self.assertEqual((items["100006"]["closes_within_days"], items["100006"]["new_in_window"]), (0, False))
        self.assertIsNone(items["100002"]["closes_within_days"])          # 47 days > 45
        self.assertEqual((items["100004"]["close_date"], items["100004"]["closes_within_days"]), (None, None))
        self.assertTrue(items["100008"]["new_in_window"])                 # opened on the window start
        self.assertEqual(items["100008"]["matched_keywords"], ["flood resilience", "levee"])
        # details: synopsis block
        d = one["details"]
        self.assertEqual((d["award_ceiling"], d["award_floor"], d["estimated_total_funding"], d["expected_awards"]),
                         (1500000, None, 12000000, 8))
        self.assertEqual((d["cost_sharing"], d["doc_type"], d["agency"], d["parent_agency"]),
                         (True, "synopsis", "Example Office of Energy", "Department of Energy"))
        self.assertEqual(d["eligibility"], "Institutions of higher education and national laboratories.")
        self.assertTrue(d["description"].startswith("The Example Office will fund research on methane emissions & monitoring."))
        self.assertLessEqual(len(d["description"]), 600)
        self.assertEqual((d["posted_date"], d["close_date"], d["last_updated"]), ("2026-11-25", "2026-12-10", "2026-11-25"))
        self.assertEqual(d["applicant_types"], ["Private institutions of higher education"])
        self.assertEqual(d["cfda"], [{"number": "81.000", "program": "Example Energy Research"}])
        self.assertEqual(d["more_info_url"], "https://example.org/foa-0001")
        # details: forecast block, placeholders are null
        f = items["100005"]["details"]
        self.assertEqual((f["doc_type"], f["award_ceiling"], f["award_floor"], f["expected_awards"]), ("forecast", None, None, None))
        self.assertEqual(f["estimated_total_funding"], 10000000)
        self.assertEqual((f["estimated_post_date"], f["estimated_close_date"]), ("2026-12-14", "2027-02-16"))
        self.assertEqual(f["description"], "Purpose Applied research on drones for safer leak surveys.")
        self.assertIsNone(f["close_date"])
        self.assertIsNone(items["100004"]["details"])                     # beyond --details 5
        # requests: two searches, five detail lookups
        searches = self.fake.matching("/search2")
        self.assertEqual([c["data"] for c in searches],
                         [{"keyword": '"methane emissions"', "oppStatuses": "forecasted|posted", "rows": 50},
                          {"keyword": '"flood resilience"', "oppStatuses": "forecasted|posted", "rows": 50}])
        self.assertEqual([c["data"]["opportunityId"] for c in self.fake.matching("/fetchOpportunity")],
                         [100008, 100001, 100006, 100002, 100005])
        self.assertEqual(data["stats"]["http_calls"], {"grants.gov": 7})
        self.assertEqual((data["stats"]["new_in_window"], data["stats"]["closing_soon"]), (2, 2))
        self.assertTrue(any("60 hits" in w for w in data["warnings"]))
        self.assertEqual(data["source"], "grants.gov")
        self.assertEqual(data["keywords"], ["methane emissions", "flood resilience"])

    def test_any_word_sends_keywords_unquoted(self):
        self.profile(grants_gov={"enabled": True, "keywords": ["methane emissions"]})
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/search2"), load("funding", "search_flood_resilience.json")))
        code, data, log = self.run_funding("--any-word", "--details", "0")
        self.assertEqual(code, 0, log)
        self.assertEqual(self.fake.matching("/search2")[0]["data"]["keyword"], "methane emissions")
        self.assertEqual(self.fake.matching("/fetchOpportunity"), [])

    def test_previously_reported_by_url_or_title(self):
        self.profile()
        write_ledger(self.ws, [
            {"run_id": "2026-11-16_2026-11-22", "item_id": "F1", "title": "Something else",
             "url": "https://www.grants.gov/search-results-detail/100002/"},
            {"run_id": "2026-11-09_2026-11-15", "item_id": "F2", "title": "Chemical Process Systems", "url": None},
            {"run_id": RUN_ID, "item_id": "F1", "title": "x", "url": "https://www.grants.gov/search-results-detail/100001"},
        ])
        code, data, log = self.run_funding("--details", "0")
        flags = {i["id"]: i["previously_reported"] for i in data["items"]}
        self.assertEqual((flags["100002"], flags["100004"], flags["100001"]), (True, True, False))

    def test_failed_keyword_is_recorded_and_others_continue(self):
        self.profile()
        self.fake.routes.insert(0, (lambda u, p, d: u.endswith("/search2") and d["keyword"] == '"methane emissions"',
                                    wc.HttpError(None, ff.SEARCH_URL, "TLS handshake failed")))
        code, data, log = self.run_funding("--details", "0")
        self.assertEqual(code, 1)
        self.assertEqual(len(data["errors"]), 1)
        self.assertEqual({i["id"] for i in data["items"]}, {"100001", "100002", "100008"})

    def test_absent_grants_gov_block_skips_the_search(self):
        write_profile(self.ws, funding={"enabled": True, "cap": 4, "remind_within_days": 45})
        code, data, log = self.run_funding()
        self.assertEqual(code, 0, log)
        self.assertEqual((data["items"], self.fake.calls, data["errors"]), ([], [], []))
        self.assertTrue(any("Grants.gov not searched" in w for w in data["warnings"]), data["warnings"])
        for key in ("window", "generated_at", "source", "keywords", "stats", "warnings", "errors", "items"):
            self.assertIn(key, data)

    def test_absent_funding_block_skips_the_search(self):
        write_profile(self.ws)
        code, data, log = self.run_funding()
        self.assertEqual(code, 0, log)
        self.assertEqual((data["items"], self.fake.calls), ([], []))
        self.assertTrue(data["warnings"])

    def test_grants_gov_without_enabled_skips_the_search(self):
        self.profile(grants_gov={"keywords": ["methane emissions"]})
        code, data, log = self.run_funding()
        self.assertEqual(code, 0, log)
        self.assertEqual((data["items"], self.fake.calls), ([], []))

    def test_disabled_writes_empty_output(self):
        self.profile(enabled=False)
        code, data, log = self.run_funding()
        self.assertEqual(code, 0, log)
        self.assertEqual((data["items"], self.fake.calls), ([], []))
        self.assertTrue(data["warnings"])


if __name__ == "__main__":
    unittest.main()
