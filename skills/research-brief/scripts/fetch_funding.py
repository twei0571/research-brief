"""US federal funding opportunities from Grants.gov (search2, then fetchOpportunity for details).

  python fetch_funding.py [--workspace W] [--profile P] [--start S --end E] [--date D]
                          [--run-dir R] [--details 10] [--any-word]

Writes <run dir>/funding.json (DESIGN.md §7).

- One search2 request per `funding.grants_gov.keywords` entry (statuses forecasted|posted,
  50 rows), union by opportunity id. Deadlines are counted from the run date (the day the
  reader gets the brief, `--date` or today): opportunities that closed before it are dropped,
  and `closes_within_days` is the number of days from the run date to the close date.
- Multi-word keywords are sent as quoted phrases ("methane emissions"). Unquoted, Grants.gov
  matches any of the words and returns hundreds of mostly unrelated hits, so the 50 rows
  returned can miss phrase matches that the quoted search finds.
  `--any-word` sends keywords as written. Keywords that already contain quotes or AND/OR/NOT
  are always sent as written.
- `--details N`: fetchOpportunity for the N best items (new in the window or closing soon
  first, then most title keyword hits, then found by most keyword searches). Award amounts of 0 or 1 and "none" are placeholders
  on Grants.gov and are reported as null.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

SEARCH_URL = "https://api.grants.gov/v1/api/search2"
FETCH_URL = "https://api.grants.gov/v1/api/fetchOpportunity"
DETAIL_PAGE = "https://www.grants.gov/search-results-detail/{id}"
STATUSES = "forecasted|posted"
ROWS = 50
EXCERPT = 600
MIN_TITLE_KEY = 12
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun",
                                       "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def gg_date(value: Any) -> str | None:
    """Grants.gov date -> ISO YYYY-MM-DD, or None.

    Accepts '08/07/2026' (search2), '2026-08-07-00-00-00' (fetchOpportunity *Str fields) and
    'Aug 07, 2026 12:00:00 AM EDT' (fetchOpportunity). Never raises.
    """
    if value is None:
        return None
    text = str(value).strip()
    parts = None
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", text)
    if m:
        parts = (int(m.group(3)), int(m.group(1)), int(m.group(2)))
    else:
        m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})", text)
        if m:
            parts = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
        else:
            m = re.match(r"^([A-Za-z]{3})[a-z]*\.? (\d{1,2}), (\d{4})", text)
            if m and m.group(1).lower() in MONTHS:
                parts = (int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
    if not parts:
        return None
    try:
        return dt.date(*parts).isoformat()
    except ValueError:
        return None


def money(value: Any) -> int | None:
    """'2000000', '2,000,000', '150000.00' -> int. 'none', '' and the placeholders 0 and 1 -> None."""
    number = _number(value)
    return number if number is not None and number > 1 else None


def count(value: Any) -> int | None:
    number = _number(value)
    return number if number is not None and number > 0 else None


def _number(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(round(value))
    try:
        return int(round(float(str(value).replace(",", "").replace("$", "").strip())))
    except ValueError:
        return None


_TAGS = re.compile(r"<[^>]+>")


def clean_title(text: Any) -> str | None:
    if not text:
        return None
    clean = " ".join(html.unescape(_TAGS.sub("", str(text))).split())
    return clean or None


def text_or_none(value: Any, limit: int = EXCERPT) -> str | None:
    clean = wc.strip_markup(value) if isinstance(value, str) else None
    return wc.truncate(clean, limit) if clean else None


def norm_url(url: Any) -> str | None:
    if not url:
        return None
    text = re.sub(r"^https?://(www\.)?", "", str(url).strip().strip("<>"), flags=re.I).rstrip("/")
    return text.lower() or None


def error_text(exc: Exception) -> str:
    return re.sub(r"(api_key|mailto)=[^&\s]+", r"\1=***", str(exc))[:300]


def grants_query(keyword: str, any_word: bool = False) -> str:
    """Quote multi-word keywords so Grants.gov matches the phrase, not any of the words."""
    text = " ".join(str(keyword).split())
    if any_word or len(text.split()) < 2 or '"' in text or re.search(r"\b(AND|OR|NOT)\b", text):
        return text
    return f'"{text}"'


def dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for item in items:
        key = wc.norm_text(item)
        if key and key not in seen:
            seen.add(key)
            out.append(item)
    return out


class Client:
    """Counts requests per service; every request goes through wc.http_json."""

    def __init__(self) -> None:
        self.calls: collections.Counter = collections.Counter()

    def post(self, url: str, body: dict) -> dict:
        self.calls["grants.gov"] += 1
        data = wc.http_json(url, data=body)
        if not isinstance(data, dict):
            raise wc.HttpError(None, url, "unexpected response (not a JSON object)")
        code = data.get("errorcode")
        if code not in (0, "0", None):
            raise wc.HttpError(None, url, f"errorcode {code}: {data.get('msg')}")
        return data

    def summary(self) -> str:
        return ", ".join(f"{s} {n}" for s, n in sorted(self.calls.items())) or "none"


class Reported:
    """Items sent in earlier briefs (ledger/reported.jsonl), matched by URL or title.

    Records of the current run are ignored, so rebuilding this week's brief does not hide
    this week's items.
    """

    def __init__(self, workspace: Path, current_run_id: str | None, warnings: list):
        self.urls: set[str] = set()
        self.titles: set[str] = set()
        path = workspace / "ledger" / "reported.jsonl"
        if not path.exists():
            return
        try:
            with open(path, encoding="utf-8") as fh:
                lines = fh.readlines()
        except OSError as exc:
            warnings.append(f"Could not read {path}: {exc}")
            return
        for line in lines:
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if not isinstance(rec, dict) or (current_run_id and rec.get("run_id") == current_run_id):
                continue
            url = norm_url(rec.get("url"))
            if url:
                self.urls.add(url)
            title = wc.norm_title(rec.get("title"))
            if len(title) >= MIN_TITLE_KEY:
                self.titles.add(title)

    def seen(self, url: str | None, title: str | None) -> bool:
        if url and norm_url(url) in self.urls:
            return True
        key = wc.norm_title(title)
        return len(key) >= MIN_TITLE_KEY and key in self.titles


# ---------------------------------------------------------------------------
# Details (fetchOpportunity)
# ---------------------------------------------------------------------------

def map_details(data: dict) -> dict:
    """Map a fetchOpportunity `data` object. Posted opportunities carry their fields in
    `synopsis`, forecasted ones in `forecast`. Absent fields are null."""
    block = data.get("synopsis") or data.get("forecast") or {}
    top = data.get("topAgencyDetails") or block.get("topAgencyDetails") or {}
    # The structured agency record first: synopsis.agencyName sometimes holds a contact person.
    agency = (data.get("agencyDetails") or block.get("agencyDetails") or {}).get("agencyName") or block.get("agencyName")
    description = wc.strip_markup(block.get("synopsisDesc") or block.get("forecastDesc"))

    def names(key: str) -> list[str]:
        return [x.get("description") for x in block.get(key) or [] if isinstance(x, dict) and x.get("description")]

    def date_field(name: str) -> str | None:
        return gg_date(block.get(name + "Str")) or gg_date(block.get(name))

    return {
        "doc_type": data.get("docType") or ("forecast" if data.get("forecast") and not data.get("synopsis") else
                                            "synopsis" if data.get("synopsis") else None),
        "agency": clean_title(agency),
        "parent_agency": clean_title(top.get("agencyName")),
        "award_ceiling": money(block.get("awardCeiling")),
        "award_floor": money(block.get("awardFloor")),
        "estimated_total_funding": money(block.get("estimatedFunding")),
        "expected_awards": count(block.get("numberOfAwards")),
        "cost_sharing": block.get("costSharing") if isinstance(block.get("costSharing"), bool) else None,
        "eligibility": text_or_none(block.get("applicantEligibilityDesc")),
        "applicant_types": names("applicantTypes"),
        "funding_instruments": names("fundingInstruments"),
        "categories": names("fundingActivityCategories"),
        "description": wc.truncate(description, EXCERPT) if description else None,
        "posted_date": date_field("postingDate"),
        "close_date": date_field("responseDate"),
        "close_date_note": text_or_none(block.get("responseDateDesc")),
        "estimated_post_date": date_field("estSynopsisPostingDate"),
        "estimated_close_date": date_field("estApplicationResponseDate"),
        "estimated_close_note": text_or_none(block.get("estApplicationResponseDateDesc")),
        "more_info_url": block.get("fundingDescLinkUrl") or None,
        "cfda": [{"number": c.get("cfdaNumber"), "program": c.get("programTitle")}
                 for c in data.get("cfdas") or [] if isinstance(c, dict)],
        "last_updated": gg_date(block.get("lastUpdatedDate")),
    }


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def priority(item: dict) -> tuple:
    """New in the window or closing soon first, then most title keyword hits, then found by most
    keyword searches, then closing soonest, then most recently opened."""
    flagged = item["new_in_window"] or item["closes_within_days"] is not None
    days = item["closes_within_days"]
    opened = -dt.date.fromisoformat(item["open_date"]).toordinal() if item["open_date"] else 0
    return (0 if flagged else 1, -len(item["matched_keywords"]), -len(item["found_by"]),
            days if days is not None else 10 ** 6, opened, item["id"])


def build_items(hits: dict, found_by: dict, window: dict, remind: int, match_keywords: list[str],
                reported: Reported) -> tuple[list[dict], int]:
    start, end = dt.date.fromisoformat(window["start"]), dt.date.fromisoformat(window["end"])
    # Deadlines matter from the day the reader gets the brief, not from the window end.
    reference = dt.date.fromisoformat(window.get("run_date") or window["end"])
    items, dropped = [], 0
    for oid, hit in hits.items():
        open_date, close_date = gg_date(hit.get("openDate")), gg_date(hit.get("closeDate"))
        if close_date and dt.date.fromisoformat(close_date) < reference:
            dropped += 1
            continue
        title = clean_title(hit.get("title"))
        url = DETAIL_PAGE.format(id=oid)
        days = (dt.date.fromisoformat(close_date) - reference).days if close_date else None
        items.append({
            "id": oid,
            "number": hit.get("number"),
            "title": title,
            "agency": clean_title(hit.get("agency")),
            "agency_code": hit.get("agencyCode"),
            "open_date": open_date,
            "close_date": close_date,
            "status": hit.get("oppStatus"),
            "doc_type": hit.get("docType"),
            "url": url,
            "matched_keywords": wc.keyword_hits(wc.norm_text(title), match_keywords),
            "new_in_window": bool(open_date and start <= dt.date.fromisoformat(open_date) <= end),
            "closes_within_days": days if days is not None and 0 <= days <= remind else None,
            "details": None,
            "previously_reported": reported.seen(url, title),
            "found_by": found_by.get(oid, []),
            "cfda": [c for c in hit.get("cfdaList") or [] if c],
        })
    items.sort(key=priority)
    return items, dropped


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(description="Find US federal funding opportunities on Grants.gov.")
    wc.add_common_args(parser)
    parser.add_argument("--details", type=int, default=10,
                        help="Fetch full details for this many of the best items (default 10; 0 = none)")
    parser.add_argument("--any-word", action="store_true",
                        help="Send multi-word keywords unquoted (Grants.gov then matches any of the words)")
    args = parser.parse_args(argv)
    warnings: list[str] = []
    try:
        if args.details < 0:
            raise wc.ConfigError("--details must be 0 or more")
        workspace = wc.workspace_dir(args.workspace)
        profile = wc.load_profile(workspace, args.profile)
        window = wc.window_from_args(args, profile)
        try:
            remind = int(wc.get_path(profile, "funding.remind_within_days", 45))
        except (TypeError, ValueError):
            raise wc.ConfigError("funding.remind_within_days must be a whole number of days") from None
        raw_keywords = wc.get_path(profile, "funding.grants_gov.keywords", []) or []
        if not isinstance(raw_keywords, list):
            raise wc.ConfigError("funding.grants_gov.keywords must be a list")
        keywords = dedupe([" ".join(str(k).split()) for k in raw_keywords if str(k).strip()])
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG

    run_dir = Path(args.run_dir).expanduser().resolve() if args.run_dir else wc.ensure_run_dir(workspace, window["run_id"])
    client = Client()
    errors: list[dict] = []
    stats: dict = {"queries": [], "unique_opportunities": 0, "dropped_closed": 0, "items": 0, "new_in_window": 0,
                   "closing_soon": 0, "details_fetched": 0, "remind_within_days": remind}
    out: dict = {"window": window, "generated_at": wc.now_iso(), "source": "grants.gov", "keywords": keywords,
                 "errors": errors, "warnings": warnings, "stats": stats, "items": []}
    reported = Reported(workspace, window.get("run_id"), warnings)

    # funding is on by default, the Grants.gov search (US-only) is off unless grants_gov.enabled: true
    enabled = wc.get_path(profile, "funding.enabled", True) and wc.get_path(profile, "funding.grants_gov.enabled", False)
    if not enabled:
        warnings.append("funding.enabled is false or funding.grants_gov.enabled is false or not set; "
                        "Grants.gov not searched.")
    elif not keywords:
        warnings.append("funding.grants_gov.keywords is empty; nothing fetched.")
    else:
        hits: dict[str, dict] = {}
        found_by: dict[str, list[str]] = collections.defaultdict(list)
        for keyword in keywords:
            query = grants_query(keyword, args.any_word)
            entry: dict = {"keyword": keyword, "query": query, "hit_count": None, "returned": 0}
            try:
                data = client.post(SEARCH_URL, {"keyword": query, "oppStatuses": STATUSES, "rows": ROWS}).get("data") or {}
                opp_hits = data.get("oppHits") or []
                entry["hit_count"] = data.get("hitCount")
                entry["returned"] = len(opp_hits)
                for msg in data.get("errorMsgs") or []:
                    warnings.append(f"Grants.gov, keyword {keyword!r}: {msg}")
                if isinstance(entry["hit_count"], int) and entry["hit_count"] > len(opp_hits):
                    warnings.append(f"Grants.gov, keyword {keyword!r}: {entry['hit_count']} hits; read the first "
                                    f"{len(opp_hits)} (most relevant first).")
                for hit in opp_hits:
                    oid = str(hit.get("id") or "").strip()
                    if not oid:
                        continue
                    hits.setdefault(oid, hit)
                    if keyword not in found_by[oid]:
                        found_by[oid].append(keyword)
            except wc.HttpError as exc:
                entry["error"] = error_text(exc)
                errors.append({"source": "grants.gov", "step": f"search {query}", "error": entry["error"]})
            stats["queries"].append(entry)

        match_keywords = dedupe(keywords + [k for group in ("core", "adjacent")
                                            for topic in (wc.get_path(profile, f"topics.{group}", []) or [])
                                            if isinstance(topic, dict)
                                            for k in (topic.get("keywords") or []) if isinstance(k, str)])
        items, dropped = build_items(hits, found_by, window, remind, match_keywords, reported)
        stats.update(unique_opportunities=len(hits), dropped_closed=dropped, items=len(items),
                     new_in_window=sum(1 for i in items if i["new_in_window"]),
                     closing_soon=sum(1 for i in items if i["closes_within_days"] is not None))

        for item in items[:args.details]:
            body_id: Any = int(item["id"]) if item["id"].isdigit() else item["id"]
            try:
                data = client.post(FETCH_URL, {"opportunityId": body_id}).get("data")
                if not isinstance(data, dict) or not data:
                    raise wc.HttpError(None, FETCH_URL, "no data in the response")
                item["details"] = map_details(data)
                stats["details_fetched"] += 1
            except wc.HttpError as exc:
                errors.append({"source": "grants.gov", "step": f"details {item['id']}", "error": error_text(exc)})
        out["items"] = items

    stats["http_calls"] = dict(client.calls)
    path = run_dir / "funding.json"
    wc.write_json(path, out)

    print(f"Funding (Grants.gov): {window['label']}")
    for q in stats["queries"]:
        result = q.get("error") or f"{q['hit_count']} hits, {q['returned']} read"
        print(f"  {q['query']}: {result}")
    if enabled and keywords:
        print(f"  Opportunities: {stats['unique_opportunities']} unique, {stats['dropped_closed']} dropped "
              f"(closed before {window.get('run_date') or window['end']}), {stats['items']} kept")
        print(f"  New in the window: {stats['new_in_window']} · closing within {remind} days: "
              f"{stats['closing_soon']} · details fetched: {stats['details_fetched']}")
    print(f"  HTTP requests: {client.summary()}")
    print(f"  Wrote {path}")
    for w in warnings:
        print(f"  Note: {w}")
    for e in errors:
        wc.eprint(f"  Error ({e['source']}, {e['step']}): {e['error']}")
    return wc.EXIT_PARTIAL if errors else wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
