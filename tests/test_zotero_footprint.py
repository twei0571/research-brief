"""Offline tests for zotero_footprint.py: the HTTP layer is patched, nothing touches the network.

Fixtures (fictional data) are in tests/fixtures/zotero. Run from the repository root:
python -m unittest tests.test_zotero_footprint -v
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "research-brief" / "scripts"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "zotero"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import wrb_common as wc  # noqa: E402
import zotero_footprint as zf  # noqa: E402


def load(name: str):
    with open(FIXTURES / name, encoding="utf-8") as fh:
        return json.load(fh)


class FakeZotero:
    """Serves library_items.json in pages, honoring start and limit; records every call."""

    def __init__(self, items=None, fail_status=None):
        self.items = items if items is not None else load("library_items.json")
        self.fail_status = fail_status
        self.calls = []

    def __call__(self, url, headers, retries=3, timeout=40):
        self.calls.append((url, dict(headers)))
        if self.fail_status:
            raise wc.HttpError(self.fail_status, url, "Forbidden")
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        start, limit = int(q["start"][0]), int(q["limit"][0])
        return self.items[start:start + limit], {"total-results": str(len(self.items))}


class FakeOpenAlex:
    def __init__(self, error=None):
        self.calls = []
        self.error = error

    def __call__(self, url, params=None, **kw):
        self.calls.append((url, dict(params or {})))
        if self.error:
            raise self.error
        return load("openalex_sources.json")


def run_main(argv, zotero, openalex, env=None):
    env = {"ZOTERO_API_KEY": "", "ZOTERO_USER_ID": "", "WRB_HOME": ""} | (env or {})
    out = io.StringIO()
    with tempfile.TemporaryDirectory() as tmp, \
            mock.patch.object(zf, "zotero_get", zotero), \
            mock.patch.object(wc, "http_json", openalex), \
            mock.patch.dict(os.environ, env), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = zf.main(["--workspace", tmp, "--out-dir", tmp] + argv)
        files = {}
        for name in ("zotero_footprint.json", "zotero_footprint.md"):
            p = Path(tmp) / name
            files[name] = p.read_text(encoding="utf-8") if p.exists() else None
    return code, out.getvalue(), files


class ZoteroFootprintTests(unittest.TestCase):
    def test_paging_until_limit_and_total(self):
        z = FakeZotero()
        with mock.patch.object(zf, "PAGE_SIZE", 2):
            code, _, files = run_main(["--group-id", "42"], z, FakeOpenAlex())
        self.assertEqual(code, 0)
        starts = [urllib.parse.parse_qs(urllib.parse.urlsplit(u).query)["start"][0] for u, _ in z.calls]
        self.assertEqual(starts, ["0", "2", "4"])        # stops at Total-Results (5)
        self.assertEqual(json.loads(files["zotero_footprint.json"])["items_fetched"], 5)
        z2 = FakeZotero()
        with mock.patch.object(zf, "PAGE_SIZE", 2):
            run_main(["--group-id", "42", "--limit", "3"], z2, FakeOpenAlex())
        self.assertEqual(len(z2.calls), 2)               # 2 + 1 items, then limit reached
        self.assertIn("limit=1", z2.calls[1][0])

    def test_request_shape_and_item_type_exclusion(self):
        z = FakeZotero()
        run_main(["--group-id", "42", "--collection", "ABCD2345"], z, FakeOpenAlex())
        url, headers = z.calls[0]
        self.assertTrue(url.startswith("https://api.zotero.org/groups/42/collections/ABCD2345/items?"))
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        self.assertEqual(q["itemType"], ["-attachment || note"])
        self.assertIn("-attachment%20%7C%7C%20note", url)
        self.assertEqual((q["sort"], q["direction"], q["format"]), (["dateAdded"], ["desc"], ["json"]))
        self.assertEqual(headers["Zotero-API-Version"], "3")
        self.assertNotIn("Zotero-API-Key", headers)       # public group, no key

    def test_api_key_sources(self):
        z = FakeZotero()
        run_main(["--user-id", "7", "--api-key", "SECRETKEY"], z, FakeOpenAlex())
        self.assertEqual(z.calls[0][1]["Zotero-API-Key"], "SECRETKEY")
        self.assertIn("/users/7/items?", z.calls[0][0])
        z = FakeZotero()
        run_main([], z, FakeOpenAlex(), env={"ZOTERO_API_KEY": "ENVKEY", "ZOTERO_USER_ID": "9"})
        self.assertEqual(z.calls[0][1]["Zotero-API-Key"], "ENVKEY")
        self.assertIn("/users/9/items?", z.calls[0][0])

    def test_aggregation_and_files(self):
        items = load("library_items.json") + [load("attachment_item.json")]
        z = FakeZotero(items)
        code, out, files = run_main(["--group-id", "42"], z, FakeOpenAlex())
        self.assertEqual(code, 0)
        agg = json.loads(files["zotero_footprint.json"])["aggregates"]
        self.assertEqual(agg["analyzed"], 5)              # the attachment is ignored defensively
        venues = {v["name"]: v for v in agg["venues"]}
        self.assertEqual(venues["Fictional Journal of Energy"]["count"], 2)
        self.assertEqual(venues["Fictional Journal of Energy"]["issn"], ["1234-5678"])
        self.assertEqual(venues["Fictional Journal of Energy"]["last_year"], 2025)
        self.assertEqual(agg["no_venue"], 1)
        self.assertEqual(agg["tags"][0]["tag"], "floods")   # ties broken alphabetically: floods 2, restoration 2
        self.assertEqual({t["tag"]: t["count"] for t in agg["tags"]}, {"floods": 2, "restoration": 2, "methane": 1})
        authors = {a["name"]: a["count"] for a in agg["authors"]}
        self.assertEqual(authors["Ana Rivera"], 2)
        self.assertEqual(authors["Li Chen"], 2)
        self.assertEqual(authors["Example Consortium"], 1)
        self.assertNotIn("Ed Itor", authors)              # editors are not counted
        self.assertEqual(agg["years"][0], {"year": 2025, "count": 1})
        self.assertEqual(agg["recent_titles"][0]["title"], "Wetland restoration pathways for methane emissions")
        phrases = {k["phrase"]: k["count"] for k in agg["suggested_keywords"]}
        self.assertEqual(phrases["methane emissions"], 2)
        self.assertEqual(phrases["flood control"], 2)
        self.assertEqual(phrases["wetland restoration"], 2)
        self.assertNotIn("for methane", phrases)         # stop words break bigrams
        md = files["zotero_footprint.md"]
        self.assertIn("# Zotero footprint: groups 42", md)
        self.assertIn('`- {name: "Fictional Journal of Energy", issn: ["1234-5678"]}`', md)
        self.assertIn("## Tags", md)
        self.assertIn("## Frequently read authors", md)
        self.assertIn("https://doi.org/10.1000/a1", md)

    def test_issn_resolution_through_openalex(self):
        oa = FakeOpenAlex()
        code, _, files = run_main(["--group-id", "42"], FakeZotero(), oa)
        self.assertEqual(code, 0)
        self.assertEqual(len(oa.calls), 1)                # only the venue without an ISSN
        url, params = oa.calls[0]
        self.assertTrue(url.endswith("/sources"))
        self.assertEqual(params["search"], "Example Reviews of Policy")
        venues = {v["name"]: v for v in json.loads(files["zotero_footprint.json"])["aggregates"]["venues"]}
        v = venues["Example Reviews of Policy"]
        self.assertEqual(v["issn"], ["2222-3333", "4444-555X"])
        self.assertEqual(v["issn_source"], "openalex")
        self.assertIn("(OpenAlex)", files["zotero_footprint.md"])

    def test_issn_lookup_cap_and_budget_error(self):
        many = [{"key": f"K{i}", "data": {"key": f"K{i}", "itemType": "journalArticle", "title": f"Paper {i}",
                                           "publicationTitle": f"Venue {i}", "date": "2025"}} for i in range(30)]
        oa = FakeOpenAlex()
        run_main(["--group-id", "42"], FakeZotero(many), oa)
        self.assertEqual(len(oa.calls), zf.ISSN_LOOKUPS)
        oa = FakeOpenAlex(error=wc.HttpError(429, "https://api.openalex.org/sources", "budget"))
        code, _, files = run_main(["--group-id", "42"], FakeZotero(), oa)
        self.assertEqual(code, 1)                          # recorded, output still written
        self.assertEqual(len(oa.calls), 1)                 # stops after the first failure
        self.assertEqual(json.loads(files["zotero_footprint.json"])["errors"][0]["source"], "openalex")

    def test_zotero_error_is_partial(self):
        code, _, files = run_main(["--group-id", "42"], FakeZotero(fail_status=403), FakeOpenAlex())
        self.assertEqual(code, 1)
        data = json.loads(files["zotero_footprint.json"])
        self.assertEqual(data["items_fetched"], 0)
        self.assertEqual(data["errors"][0]["source"], "zotero")

    def test_missing_configuration_exits_2(self):
        z = FakeZotero()
        code, _, files = run_main([], z, FakeOpenAlex())
        self.assertEqual(code, 2)
        self.assertEqual(z.calls, [])
        self.assertIsNone(files["zotero_footprint.json"])
        code, _, _ = run_main(["--group-id", "abc"], z, FakeOpenAlex())
        self.assertEqual(code, 2)
        code, _, _ = run_main(["--group-id", "42", "--limit", "0"], z, FakeOpenAlex())
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
