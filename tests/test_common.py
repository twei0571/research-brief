"""Offline unit tests for wrb_common.

Run from the repository root: python -m unittest discover -s tests
"""
from __future__ import annotations

import datetime as dt
import http.client
import io
import os
import sys
import unittest
import urllib.error
from types import SimpleNamespace
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "research-brief", "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import wrb_common as wc  # noqa: E402

D = dt.date


class CoverageWindowTests(unittest.TestCase):
    def span(self, run_date, mode="previous_week", week_starts="monday", days=7):
        window = wc.coverage_window(run_date, mode, week_starts, days)
        return window["start"], window["end"]

    def test_previous_week_from_every_weekday(self):
        # 2026-11-30 is a Monday: every run date in that week reports Mon 11-23 to Sun 11-29.
        for offset in range(7):
            run = D(2026, 11, 30) + dt.timedelta(days=offset)
            self.assertEqual(self.span(run), ("2026-11-23", "2026-11-29"), run)
        # A Sunday still belongs to the week that started on Monday 2026-11-23.
        self.assertEqual(self.span(D(2026, 11, 29)), ("2026-11-16", "2026-11-22"))

    def test_previous_week_with_other_week_starts(self):
        self.assertEqual(self.span(D(2026, 11, 30), week_starts="sunday"), ("2026-11-22", "2026-11-28"))
        self.assertEqual(self.span(D(2026, 11, 29), week_starts="sunday"), ("2026-11-22", "2026-11-28"))
        self.assertEqual(self.span(D(2026, 11, 28), week_starts="Sunday"), ("2026-11-15", "2026-11-21"))
        self.assertEqual(self.span(D(2026, 12, 1), week_starts="saturday"), ("2026-11-21", "2026-11-27"))

    def test_previous_week_across_year_boundary(self):
        # 2026-01-01 is a Thursday.
        self.assertEqual(self.span(D(2026, 1, 1)), ("2025-12-22", "2025-12-28"))
        # 2027-01-04 is a Monday: the previous week spans the new year.
        self.assertEqual(self.span(D(2027, 1, 4)), ("2026-12-28", "2027-01-03"))

    def test_previous_two_weeks(self):
        self.assertEqual(self.span(D(2026, 11, 30), "previous_two_weeks"), ("2026-11-16", "2026-11-29"))
        self.assertEqual(self.span(D(2026, 1, 7), "previous_two_weeks"), ("2025-12-22", "2026-01-04"))

    def test_previous_month_boundaries(self):
        self.assertEqual(self.span(D(2026, 3, 15), "previous_month"), ("2026-02-01", "2026-02-28"))
        self.assertEqual(self.span(D(2028, 3, 1), "previous_month"), ("2028-02-01", "2028-02-29"))  # leap year
        self.assertEqual(self.span(D(2026, 1, 10), "previous_month"), ("2025-12-01", "2025-12-31"))
        self.assertEqual(self.span(D(2026, 12, 31), "previous_month"), ("2026-11-01", "2026-11-30"))

    def test_last_n_days(self):
        self.assertEqual(self.span(D(2026, 12, 1), "last_n_days", days=7), ("2026-11-24", "2026-11-30"))
        self.assertEqual(self.span(D(2026, 3, 2), "last_n_days", days=3), ("2026-02-27", "2026-03-01"))
        self.assertEqual(self.span(D(2026, 1, 1), "last_n_days", days=1), ("2025-12-31", "2025-12-31"))
        with self.assertRaises(wc.ConfigError):
            wc.coverage_window(D(2026, 12, 1), "last_n_days", "monday", 0)

    def test_fields_and_invalid_mode(self):
        self.assertEqual(wc.coverage_window(D(2026, 11, 30)), {
            "start": "2026-11-23", "end": "2026-11-29", "run_date": "2026-11-30",
            "mode": "previous_week", "label": "2026-11-23 to 2026-11-29",
            "run_id": "2026-11-23_2026-11-29"})
        self.assertEqual(wc.coverage_window(D(2026, 11, 30), "Previous_Week")["mode"], "previous_week")
        with self.assertRaises(wc.ConfigError):
            wc.coverage_window(D(2026, 11, 30), "weekly")

    def test_invalid_week_starts_is_a_config_error(self):
        # A typo such as "mon" in brief.week_starts must give exit code 2, not a traceback.
        with self.assertRaises(wc.ConfigError):
            wc.coverage_window(D(2026, 11, 30), "previous_week", "mon")


class WindowFromArgsTests(unittest.TestCase):
    def test_explicit_window(self):
        args = SimpleNamespace(start="2026-11-23", end="2026-11-29", date="2026-12-01")
        window = wc.window_from_args(args, {"brief": {"window": "previous_month"}})
        self.assertEqual(window, {"start": "2026-11-23", "end": "2026-11-29", "run_date": "2026-12-01",
                                  "mode": "explicit", "label": "2026-11-23 to 2026-11-29",
                                  "run_id": "2026-11-23_2026-11-29"})

    def test_start_after_end(self):
        args = SimpleNamespace(start="2026-11-29", end="2026-11-23", date=None)
        with self.assertRaises(wc.ConfigError):
            wc.window_from_args(args, None)

    def test_window_from_profile(self):
        args = SimpleNamespace(start=None, end=None, date="2026-12-01")
        profile = {"brief": {"window": "previous_two_weeks", "week_starts": "monday"}}
        window = wc.window_from_args(args, profile)
        self.assertEqual((window["start"], window["end"], window["mode"]),
                         ("2026-11-16", "2026-11-29", "previous_two_weeks"))
        window = wc.window_from_args(args, {"brief": {"window": "last_n_days", "days": 3}})
        self.assertEqual((window["start"], window["end"]), ("2026-11-28", "2026-11-30"))

    def test_defaults_without_profile(self):
        window = wc.window_from_args(SimpleNamespace(start=None, end=None, date="2026-12-01"), None)
        self.assertEqual((window["start"], window["end"]), ("2026-11-23", "2026-11-29"))


class ParseDateTests(unittest.TestCase):
    def test_formats(self):
        expected = D(2026, 11, 27)
        for text in ("2026-11-27", "11/27/2026", "2026/11/27", "Nov 27, 2026", "November 27, 2026",
                     "27 November 2026", "2026-11-27T08:35:58Z", expected,
                     dt.datetime(2026, 11, 27, 8, 35)):
            self.assertEqual(wc.parse_date(text), expected, text)
        self.assertIsNone(wc.parse_date(None))
        self.assertIsNone(wc.parse_date(""))
        with self.assertRaises(ValueError):
            wc.parse_date("next Tuesday")


class KeywordTests(unittest.TestCase):
    def hits(self, text, keywords):
        return wc.keyword_hits(wc.norm_text(text), keywords)

    def test_norm_text(self):
        self.assertEqual(wc.norm_text("Wetland-Methane_CH4: “Super-emitter” plumes!"), "wetland methane ch4 super emitter plumes")
        self.assertEqual(wc.norm_text(None), "")

    def test_plurals(self):
        self.assertEqual(self.hits("Methane emissions for inventories", ["methane emission"]), ["methane emission"])
        self.assertEqual(self.hits("Restored peat bogs", ["peat bog"]), ["peat bog"])
        self.assertEqual(self.hits("Flood pulses and leak rates", ["flood pulse", "leak rate"]),
                         ["flood pulse", "leak rate"])
        self.assertEqual(self.hits("Glass boxes", ["glass box"]), ["glass box"])

    def test_hyphens_and_case(self):
        self.assertEqual(self.hits("Super-emitter plumes", ["super emitter"]), ["super emitter"])
        self.assertEqual(self.hits("Coastal salt-marsh plots", ["Salt-Marsh"]), ["Salt-Marsh"])
        self.assertEqual(self.hits("Large-scale flood defenses", ["large scale"]), ["large scale"])
        self.assertEqual(self.hits("Methane-rich plumes", ["METHANE"]), ["METHANE"])
        self.assertEqual(self.hits("Salt   marsh\nelevation", ["salt marsh"]), ["salt marsh"])

    def test_word_boundaries_and_order(self):
        self.assertEqual(self.hits("Peatland hydrology", ["peat"]), [])
        self.assertEqual(self.hits("Rewetting of fens", ["wetting"]), [])
        self.assertEqual(self.hits("Ethane and methane plumes", ["methane", "", "  ", "ethane"]),
                         ["methane", "ethane"])


class DoiTests(unittest.TestCase):
    def test_normalize_doi(self):
        cases = {
            "10.1038/S41561-026-00456-W": "10.1038/s41561-026-00456-w",
            "https://doi.org/10.1016/J.APENERGY.2026.129307": "10.1016/j.apenergy.2026.129307",
            "http://dx.doi.org/10.1021/acs.est.6c16325": "10.1021/acs.est.6c16325",
            "doi:10.1073/pnas.2512345123.": "10.1073/pnas.2512345123",
            "  DOI: 10.1111/gcb.70001; ": "10.1111/gcb.70001",
            "10.1016/S0301-4215(26)00123-4": "10.1016/s0301-4215(26)00123-4",
        }
        for raw, expected in cases.items():
            self.assertEqual(wc.normalize_doi(raw), expected, raw)
        for raw in (None, "", "not a doi", "https://example.org/paper"):
            self.assertIsNone(wc.normalize_doi(raw), raw)

    def test_doi_url_and_title_key(self):
        self.assertEqual(wc.doi_url("10.1/x"), "https://doi.org/10.1/x")
        self.assertIsNone(wc.doi_url(None))
        self.assertEqual(wc.norm_title("A Title: With Punctuation!"), "atitlewithpunctuation")


class AbstractTests(unittest.TestCase):
    def test_openalex_abstract(self):
        inverted = {"cells.": [5], "Perovskite": [0], "solar": [1, 4], "and": [3], "wind": [2]}
        self.assertEqual(wc.openalex_abstract(inverted), "Perovskite solar wind and solar cells.")
        self.assertIsNone(wc.openalex_abstract(None))
        self.assertIsNone(wc.openalex_abstract({}))

    def test_strip_markup(self):
        raw = ("<jats:title>Abstract</jats:title>\n  <jats:p>Methane &amp; ethane   emissions\n"
               "  rise.</jats:p>")
        self.assertEqual(wc.strip_markup(raw), "Methane & ethane emissions rise.")
        self.assertEqual(wc.strip_markup("<p>Summary: Wetlands store carbon.</p>"), "Wetlands store carbon.")
        self.assertEqual(wc.strip_markup("<jats:p>Two</jats:p><jats:p>paragraphs</jats:p>"), "Two paragraphs")
        self.assertIsNone(wc.strip_markup(None))
        self.assertIsNone(wc.strip_markup("<p> </p>"))

    def test_truncate(self):
        self.assertEqual(wc.truncate("abcdef", 4), "abc…")
        self.assertEqual(wc.truncate("abc", 4), "abc")
        self.assertEqual(wc.truncate(None, 4), "")


class _Response:
    def __init__(self, body: bytes):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _urlopen_sequence(outcomes):
    calls = []

    def fake(request, timeout=None):
        calls.append(request.full_url)
        outcome = outcomes[len(calls) - 1]
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    return fake, calls


class HttpJsonTests(unittest.TestCase):
    URL = "https://api.example.org/works"

    def http_error(self, code):
        return urllib.error.HTTPError(self.URL, code, "error", {}, io.BytesIO(b"detail"))

    def test_retries_on_503_and_keeps_filters_readable(self):
        fake, calls = _urlopen_sequence([self.http_error(503), _Response(b'{"ok": 1}')])
        with mock.patch.object(wc.urllib.request, "urlopen", fake), mock.patch.object(wc.time, "sleep"):
            data = wc.http_json(self.URL, params={"filter": "doi:https://doi.org/10.1/a|https://doi.org/10.1/b",
                                                  "search": '"wetland methane" OR "peatland"', "empty": ""})
        self.assertEqual(data, {"ok": 1})
        self.assertEqual(len(calls), 2)
        self.assertIn("filter=doi:https://doi.org/10.1/a|https://doi.org/10.1/b", calls[0])
        self.assertIn("search=%22wetland+methane%22+OR+%22peatland%22", calls[0])
        self.assertNotIn("empty=", calls[0])

    def test_404_is_not_retried(self):
        fake, calls = _urlopen_sequence([self.http_error(404)])
        with mock.patch.object(wc.urllib.request, "urlopen", fake), mock.patch.object(wc.time, "sleep"):
            with self.assertRaises(wc.HttpError) as ctx:
                wc.http_json(self.URL)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(len(calls), 1)

    def test_gives_up_after_retries(self):
        fake, calls = _urlopen_sequence([self.http_error(500)] * 3)
        with mock.patch.object(wc.urllib.request, "urlopen", fake), mock.patch.object(wc.time, "sleep"):
            with self.assertRaises(wc.HttpError) as ctx:
                wc.http_json(self.URL)
        self.assertEqual((ctx.exception.status, len(calls)), (500, 3))

    def test_errors_while_reading_the_body_are_retried(self):
        # Exceptions raised while reading the response body (http.client.IncompleteRead,
        # ssl.SSLError, socket.timeout on Python 3.9) are retried and converted to HttpError.
        class Broken(_Response):
            def read(self):
                raise http.client.IncompleteRead(b"")

        fake, calls = _urlopen_sequence([Broken(b""), _Response(b'{"ok": 1}')])
        with mock.patch.object(wc.urllib.request, "urlopen", fake), mock.patch.object(wc.time, "sleep"):
            self.assertEqual(wc.http_json(self.URL), {"ok": 1})


class SecondPassFixTests(unittest.TestCase):
    """Behaviors added after the first integration review."""

    URL = "https://api.example.org/works"

    def test_singular_and_plural_forms_match_both_ways(self):
        hits = wc.keyword_hits(wc.norm_text("Restoration of degraded estuaries and two analyses of policies"),
                               ["estuary", "analysis", "policy", "degraded estuary restoration"])
        self.assertEqual(hits, ["estuary", "analysis", "policy"])
        self.assertEqual(wc.keyword_hits(wc.norm_text("A new wetland in Virginia"), ["wetlands"]),
                         ["wetlands"])
        self.assertEqual(wc.keyword_hits(wc.norm_text("Processes at scale"), ["process"]), ["process"])
        self.assertEqual(wc.keyword_hits(wc.norm_text("statuette"), ["status"]), [])

    def test_doi_forms(self):
        self.assertEqual(wc.normalize_doi("doi.org/10.1038/ABC"), "10.1038/abc")
        self.assertEqual(wc.normalize_doi("https://www.doi.org/10.1038/abc"), "10.1038/abc")
        self.assertEqual(wc.normalize_doi("(doi:10.1000/xyz)."), "10.1000/xyz")
        self.assertEqual(wc.normalize_doi("10.1016/S0140-6736(20)30183-5"), "10.1016/s0140-6736(20)30183-5")
        self.assertEqual(wc.normalize_doi("https://doi.org/10.1002%2Fjie.1"), "10.1002/jie.1")
        self.assertIsNone(wc.normalize_doi("https://example.org/10.1/x"))

    def test_markup_removal(self):
        self.assertEqual(wc.strip_markup("<jats:p>CO<jats:sub>2</jats:sub> emissions</jats:p>"), "CO2 emissions")
        self.assertEqual(wc.strip_markup('<p><span class="dropcap">M</span>odern grids</p>'), "Modern grids")
        self.assertEqual(wc.strip_markup("&lt;p&gt;Escaped markup&lt;/p&gt;"), "Escaped markup")
        self.assertEqual(wc.strip_markup("x < y > z"), "x < y > z")
        self.assertEqual(wc.clean_title("Summary of <i>in situ</i> results"), "Summary of in situ results")

    def test_secrets_are_redacted_from_errors(self):
        error = urllib.error.HTTPError(self.URL, 403, "forbidden", {}, io.BytesIO(b"bad key"))
        fake, _ = _urlopen_sequence([error])
        with mock.patch.object(wc.urllib.request, "urlopen", fake):
            with self.assertRaises(wc.HttpError) as ctx:
                wc.http_json(self.URL, params={"api_key": "SECRET123", "mailto": "me@example.org"})
        self.assertNotIn("SECRET123", str(ctx.exception))
        self.assertNotIn("me@example.org", str(ctx.exception))
        self.assertIn("api_key=REDACTED", str(ctx.exception))

    def test_exhausted_budget_is_not_retried(self):
        error = urllib.error.HTTPError(self.URL, 429, "too many", {},
                                       io.BytesIO(b"You have exhausted your daily budget"))
        fake, calls = _urlopen_sequence([error, _Response(b'{"ok": 1}')])
        with mock.patch.object(wc.urllib.request, "urlopen", fake), mock.patch.object(wc.time, "sleep"):
            with self.assertRaises(wc.HttpError) as ctx:
                wc.http_json(self.URL)
        self.assertEqual((ctx.exception.status, len(calls)), (429, 1))

    def test_cadence_drives_the_window_unless_brief_window_is_set(self):
        run = SimpleNamespace(start=None, end=None, date="2026-12-01")
        self.assertEqual(wc.window_from_args(run, {})["mode"], "previous_week")
        self.assertEqual(wc.window_from_args(run, {"schedule": {"cadence": "daily"}})["label"],
                         "2026-11-30 to 2026-11-30")
        self.assertEqual(wc.window_from_args(run, {"schedule": {"cadence": "biweekly"}})["label"],
                         "2026-11-16 to 2026-11-29")
        self.assertEqual(wc.window_from_args(run, {"schedule": {"cadence": "Monthly"}})["label"],
                         "2026-11-01 to 2026-11-30")
        explicit = {"schedule": {"cadence": "daily"}, "brief": {"window": "previous_week"}}
        self.assertEqual(wc.window_from_args(run, explicit)["mode"], "previous_week")
        with self.assertRaises(wc.ConfigError):
            wc.window_from_args(run, {"schedule": {"cadence": "fortnightly"}})

    def test_lone_start_or_bad_date_is_a_config_error(self):
        with self.assertRaises(wc.ConfigError):
            wc.window_from_args(SimpleNamespace(start="2026-11-23", end=None, date=None), {})
        with self.assertRaises(wc.ConfigError):
            wc.window_from_args(SimpleNamespace(start=None, end=None, date="not-a-date"), {})


if __name__ == "__main__":
    unittest.main()
