"""Work out a researcher's footprint from OpenAlex, with ORCID as a cross-check.

Run once during setup. The agent reads footprint.md to draft the profile; this script never
writes the profile.

  python research_footprint.py --orcid 0000-0002-1825-0097 --out-dir <workspace>/setup
  python research_footprint.py --openalex-author A5023888391 --out-dir ...
  python research_footprint.py --openalex-author A5023888391,A5100000001   (one person, split records)
  python research_footprint.py --name "Jane Doe" --affiliation "University of Somewhere"
  python research_footprint.py --dois 10.1029/2026GL000001,10.1016/j.rse.2026.000001

Writes footprint.json and footprint.md to --out-dir (default: the current folder).
status: ok | candidate (one author matched by name: the footprint is computed, but the reader must
confirm it is theirs) | ambiguous (candidates listed, nothing else fetched) | not_found | error.
--dois builds the footprint from the reader's own papers when OpenAlex has no author record
(author is null, works_source "dois").

OpenAlex cost (no API key: one free budget of about $0.10 a day shared by everyone on the same
IP address): fetching one record is free, a filtered list costs $0.0001, a name search $0.001.
A run normally makes 1 to 3 OpenAlex requests (a name search adds one or two searches).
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

OPENALEX = "https://api.openalex.org"
ORCID_API = "https://pub.orcid.org/v3.0"
ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
AUTHOR_RE = re.compile(r"^A\d+$")

AUTHOR_SELECT = ("id,display_name,display_name_alternatives,orcid,works_count,cited_by_count,"
                 "summary_stats,last_known_institutions,affiliations,topics")
DOI_BATCH = 50              # DOIs per OpenAlex OR-filter
WORK_SELECT = ("id,doi,display_name,publication_year,publication_date,type,primary_location,"
               "authorships,primary_topic,keywords,cited_by_count")
INSTITUTION_SELECT = "id,display_name,display_name_acronyms,display_name_alternatives,country_code"

SEARCH_PER_PAGE = 100       # one page of name matches (a search costs the same at any page size)
CANDIDATE_REASON = "matched by name; confirm identity"
MAX_CANDIDATES = 25         # candidates listed when the name is ambiguous
MAX_CANDIDATE_INSTITUTIONS = 5
# Work types that are not counted in topics, keywords, venues and coauthors (they repeat or
# shadow the papers themselves). They are still counted in `totals.types`.
NON_PUBLICATION_TYPES = {"dataset", "software", "erratum", "paratext", "peer-review",
                         "supplementary-materials", "retraction", "grant"}
LARGE_TEAM = 50             # works with more authors are skipped for coauthor counts
RECENT_WORKS = 15
MOST_CITED = 10
MAX_TOPICS, MAX_KEYWORDS, MAX_VENUES, MAX_COAUTHORS = 40, 50, 60, 100


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def short_id(value: Any) -> str | None:
    """'https://openalex.org/A123' -> 'A123' (also accepts 'a123' and 'A123')."""
    if not value:
        return None
    tail = str(value).strip().rstrip("/").rsplit("/", 1)[-1]
    return (tail[:1].upper() + tail[1:]) if tail else None


def norm_orcid(value: Any) -> str | None:
    if not value:
        return None
    text = re.sub(r"^(https?://)?(www\.)?orcid\.org/", "", str(value).strip(), flags=re.I)
    text = text.strip("/ ").upper()
    return text if ORCID_RE.match(text) else None


_TAGS = re.compile(r"<[^>]+>")


def clean_title(text: Any) -> str | None:
    if not text:
        return None
    clean = " ".join(html.unescape(_TAGS.sub("", str(text))).split())
    return clean or None


def year_span(years: list[int]) -> str | None:
    if not years:
        return None
    return str(years[0]) if years[0] == years[-1] else f"{years[0]}-{years[-1]}"


def yaml_str(text: Any) -> str:
    return json.dumps(str(text or ""), ensure_ascii=False)


class Client:
    """Counts requests per service; every request goes through wc.http_json."""

    def __init__(self, oa_params: dict):
        self.oa_params = oa_params
        self.calls: collections.Counter = collections.Counter()
        self.openalex_cost = 0.0

    def openalex(self, path: str, params: dict | None = None) -> dict:
        self.calls["openalex"] += 1
        data = wc.http_json(f"{OPENALEX}{path}", params={**(params or {}), **self.oa_params})
        if not isinstance(data, dict):
            raise wc.HttpError(None, path, "unexpected response (not a JSON object)")
        cost = (data.get("meta") or {}).get("cost_usd")
        if isinstance(cost, (int, float)):
            self.openalex_cost += cost
        return data

    def orcid_works(self, orcid: str) -> dict:
        self.calls["orcid"] += 1
        data = wc.http_json(f"{ORCID_API}/{orcid}/works", headers={"Accept": "application/json"})
        if not isinstance(data, dict):
            raise wc.HttpError(None, orcid, "unexpected response (not a JSON object)")
        return data

    def summary(self) -> str:
        parts = []
        for service in sorted(self.calls):
            text = f"{service} {self.calls[service]}"
            if service == "openalex" and self.openalex_cost:
                text += f" (OpenAlex cost ${self.openalex_cost:.4f})"
            parts.append(text)
        return ", ".join(parts) or "none"


def error_text(exc: Exception) -> str:
    """Error message for the output files, without the API key or contact email from the URL."""
    return re.sub(r"(api_key|mailto)=[^&\s]+", r"\1=***", str(exc))[:300]


# ---------------------------------------------------------------------------
# Author records
# ---------------------------------------------------------------------------

def affiliation_list(author: dict) -> list[dict]:
    out = []
    for aff in author.get("affiliations") or []:
        inst = aff.get("institution") or {}
        if not inst.get("display_name"):
            continue
        years = sorted(y for y in (aff.get("years") or []) if isinstance(y, int))
        out.append({"name": inst["display_name"], "openalex_id": short_id(inst.get("id")),
                    "country_code": inst.get("country_code"), "years": year_span(years),
                    "last_year": years[-1] if years else None})
    out.sort(key=lambda a: -(a["last_year"] or 0))
    return out


def institution_entries(author: dict) -> list[tuple[str | None, str]]:
    """(institution id, name) for last known institutions and all listed affiliations."""
    out = []
    for inst in author.get("last_known_institutions") or []:
        out.append((short_id(inst.get("id")), inst.get("display_name") or ""))
    for aff in author.get("affiliations") or []:
        inst = aff.get("institution") or {}
        out.append((short_id(inst.get("id")), inst.get("display_name") or ""))
    return out


def matched_institution(author: dict, pattern: re.Pattern | None) -> str | None:
    if pattern is None:
        return None
    for _, name in institution_entries(author):
        if name and pattern.search(wc.norm_text(name)):
            return name
    return None


def candidate(author: dict, matched: str | None = None) -> dict:
    aid = short_id(author.get("id"))
    stats = author.get("summary_stats") or {}
    institutions = [i.get("display_name") for i in author.get("last_known_institutions") or [] if i.get("display_name")]
    return {
        "openalex_id": aid,
        "display_name": author.get("display_name"),
        "orcid": norm_orcid(author.get("orcid")),
        "works_count": author.get("works_count"),
        "cited_by_count": author.get("cited_by_count"),
        "h_index": stats.get("h_index"),
        # Records that merge many people (common names) can list dozens of institutions.
        "institutions": institutions[:MAX_CANDIDATE_INSTITUTIONS],
        "institutions_total": len(institutions),
        "affiliations": [{"name": a["name"], "years": a["years"]} for a in affiliation_list(author)[:6]],
        "top_topics": [t.get("display_name") for t in (author.get("topics") or [])[:3] if t.get("display_name")],
        "matched_affiliation": matched,
        "openalex_url": f"https://openalex.org/{aid}" if aid else None,
    }


def author_header(records: list[dict]) -> dict:
    """Merge one or more OpenAlex author records (one person split into several records)."""
    main = max(records, key=lambda r: r.get("works_count") or 0)
    ids = [short_id(r.get("id")) for r in records]
    alternatives: list[str] = []
    for r in records:
        for name in [r.get("display_name")] + list(r.get("display_name_alternatives") or []):
            if name and name not in alternatives:
                alternatives.append(name)
    institutions, seen = [], set()
    for r in records:
        for inst in r.get("last_known_institutions") or []:
            key = inst.get("id") or inst.get("display_name")
            if key and key not in seen:
                seen.add(key)
                institutions.append({"name": inst.get("display_name"), "openalex_id": short_id(inst.get("id")),
                                     "country_code": inst.get("country_code")})
    affiliations: dict[str, dict] = {}
    for r in records:
        for a in affiliation_list(r):
            affiliations.setdefault(a["name"], a)
    topics = []
    for t in main.get("topics") or []:
        topics.append({"name": t.get("display_name"), "count": t.get("count"),
                       "subfield": (t.get("subfield") or {}).get("display_name"),
                       "field": (t.get("field") or {}).get("display_name")})
    stats = main.get("summary_stats") or {}
    orcid = next((norm_orcid(r.get("orcid")) for r in records if norm_orcid(r.get("orcid"))), None)

    def total(key: str) -> int | None:
        values = [r.get(key) for r in records if isinstance(r.get(key), int)]
        return sum(values) if values else None

    return {
        "openalex_id": ids[0] if len(ids) == 1 else short_id(main.get("id")),
        "openalex_ids": ids,
        "display_name": main.get("display_name"),
        "display_name_alternatives": [n for n in alternatives if n != main.get("display_name")][:12],
        "orcid": orcid,
        "works_count": total("works_count"),
        "cited_by_count": total("cited_by_count"),
        "h_index": stats.get("h_index"),
        "i10_index": stats.get("i10_index"),
        "last_known_institutions": institutions,
        "affiliations": sorted(affiliations.values(), key=lambda a: -(a["last_year"] or 0))[:10],
        "openalex_topics": topics,
        "openalex_urls": [f"https://openalex.org/{i}" for i in ids],
    }


def search_authors(client: Client, name: str, extra_filter: str | None = None) -> tuple[list[dict], int]:
    params = {"search": name, "select": AUTHOR_SELECT, "per-page": SEARCH_PER_PAGE}
    if extra_filter:
        params["filter"] = extra_filter
    data = client.openalex("/authors", params)
    results = data.get("results") or []
    count = (data.get("meta") or {}).get("count")
    return results, count if isinstance(count, int) else len(results)


def resolve_institutions(client: Client, affiliation: str, pattern: re.Pattern | None) -> list[dict]:
    data = client.openalex("/institutions", {"search": affiliation, "select": INSTITUTION_SELECT, "per-page": 10})
    results = data.get("results") or []

    def names(inst: dict) -> list[str]:
        return ([inst.get("display_name") or ""] + list(inst.get("display_name_acronyms") or [])
                + list(inst.get("display_name_alternatives") or []))

    hits = [i for i in results if pattern and any(pattern.search(wc.norm_text(n)) for n in names(i) if n)]
    return hits or results[:1]


def resolve_by_name(client: Client, name: str, affiliation: str | None, errors: list) -> dict:
    """Return {status, records, candidates, reason, search_total, note}."""
    results, total = search_authors(client, name)
    out: dict = {"status": "ok", "records": [], "candidates": [], "reason": None,
                 "search_total": total, "note": None}
    if not results:
        out.update(status="not_found", reason="no_author_matches_the_name")
        return out
    if not affiliation:
        if len(results) == 1:
            out.update(status="candidate", reason=CANDIDATE_REASON, records=results)
        else:
            out.update(status="ambiguous", reason="several_records_match_the_name",
                       candidates=[candidate(a) for a in results[:MAX_CANDIDATES]])
        return out

    pattern = wc.keyword_pattern(affiliation)
    matched = [(a, matched_institution(a, pattern)) for a in results]
    matched = [(a, m) for a, m in matched if m]
    if not matched:
        # The institution may be written differently (an acronym) or the person may not be on the
        # first page of name matches (a common name): resolve the institution in OpenAlex.
        try:
            institutions = resolve_institutions(client, affiliation, pattern)
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": "institution search", "error": error_text(exc)})
            institutions = []
        inst_names = {short_id(i.get("id")): i.get("display_name") for i in institutions if i.get("id")}
        if inst_names:
            pool = results
            if total > len(results):
                try:
                    pool, _ = search_authors(client, name, "affiliations.institution.id:" + "|".join(sorted(inst_names)))
                except wc.HttpError as exc:
                    errors.append({"source": "openalex", "step": "name search within institution",
                                   "error": error_text(exc)})
                    pool = []
            for a in pool:
                hit = next((inst_names[i] for i, _ in institution_entries(a) if i in inst_names), None)
                if hit:
                    matched.append((a, hit))
            out["note"] = ("The affiliation was looked up as OpenAlex institution record(s): "
                           + "; ".join(n for n in inst_names.values() if n) + ".")
    if len(matched) == 1:
        out.update(status="candidate", reason=CANDIDATE_REASON, records=[matched[0][0]])
        out["matched_affiliation"] = matched[0][1]
        return out
    if len(matched) > 1:
        out.update(status="ambiguous", reason="several_records_match_the_name_and_affiliation",
                   candidates=[candidate(a, m) for a, m in matched[:MAX_CANDIDATES]])
        return out
    out.update(status="ambiguous", reason="no_record_matches_the_affiliation",
               candidates=[candidate(a) for a in results[:MAX_CANDIDATES]])
    return out


# ---------------------------------------------------------------------------
# Works and aggregation
# ---------------------------------------------------------------------------

def fetch_works(client: Client, author_ids: list[str], from_date: dt.date, max_works: int) -> tuple[list[dict], int | None]:
    """The author's works since from_date, most recent first (cursor paging, 200 per page)."""
    flt = f"author.id:{'|'.join(author_ids)},from_publication_date:{from_date.isoformat()}"
    works: list[dict] = []
    cursor: str | None = "*"
    total = None
    while cursor and len(works) < max_works:
        data = client.openalex("/works", {"filter": flt, "select": WORK_SELECT, "sort": "publication_date:desc",
                                          "per-page": min(200, max_works - len(works)), "cursor": cursor})
        meta = data.get("meta") or {}
        if total is None and isinstance(meta.get("count"), int):
            total = meta["count"]
        batch = data.get("results") or []
        works.extend(batch)
        cursor = meta.get("next_cursor")
        if not batch:
            break
    return works[:max_works], total


def fetch_works_by_dois(client: Client, dois: list[str], errors: list) -> list[dict]:
    """OpenAlex records of the given DOIs (one list request per 50)."""
    works: list[dict] = []
    for i in range(0, len(dois), DOI_BATCH):
        chunk = dois[i:i + DOI_BATCH]
        try:
            data = client.openalex("/works", {"filter": "doi:" + "|".join(chunk), "select": WORK_SELECT,
                                              "per-page": DOI_BATCH})
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": "works by DOI", "error": error_text(exc)})
            continue
        works.extend(data.get("results") or [])
    return works


def parse_dois(value: str | None) -> tuple[list[str], list[str]]:
    """(normalized DOIs, values that are not DOIs) from a comma, space or pipe separated string."""
    good: list[str] = []
    bad: list[str] = []
    for part in re.split(r"[,\s|]+", value or ""):
        if not part:
            continue
        doi = wc.normalize_doi(part)
        if not doi:
            bad.append(part)
        elif doi not in good:
            good.append(doi)
    return good, bad


def dois_mode_flag(out: dict) -> bool:
    return out.get("works_source") == "dois"


def work_title(work: dict) -> str | None:
    return clean_title(work.get("display_name") or work.get("title"))


def work_summary(work: dict) -> dict:
    src = (work.get("primary_location") or {}).get("source") or {}
    return {
        "openalex_id": short_id(work.get("id")),
        "title": work_title(work),
        "publication_date": work.get("publication_date"),
        "year": work.get("publication_year"),
        "type": work.get("type"),
        "venue": src.get("display_name"),
        "doi": wc.normalize_doi(work.get("doi")),
        "cited_by_count": work.get("cited_by_count"),
    }


def is_publication(work: dict) -> bool:
    return (work.get("type") or "") not in NON_PUBLICATION_TYPES


def aggregate(works: list[dict], own_ids: set[str]) -> dict:
    works = sorted(works, key=lambda w: w.get("publication_date") or "", reverse=True)
    types = collections.Counter(w.get("type") or "unknown" for w in works)
    pubs = [w for w in works if is_publication(w)]
    topics: dict[str, dict] = {}
    subfields: collections.Counter = collections.Counter()
    fields: collections.Counter = collections.Counter()
    keywords: collections.Counter = collections.Counter()
    keyword_names: dict[str, str] = {}
    venues: dict[str, dict] = {}
    coauthors: dict[str, dict] = {}
    no_venue = no_topic = large_team = 0

    for w in pubs:
        year = w.get("publication_year") if isinstance(w.get("publication_year"), int) else None
        topic = w.get("primary_topic") or {}
        if topic.get("id"):
            rec = topics.setdefault(topic["id"], {
                "id": short_id(topic["id"]), "name": topic.get("display_name"),
                "subfield": (topic.get("subfield") or {}).get("display_name"),
                "field": (topic.get("field") or {}).get("display_name"),
                "domain": (topic.get("domain") or {}).get("display_name"), "count": 0})
            rec["count"] += 1
            if rec["subfield"]:
                subfields[(rec["subfield"], rec["field"])] += 1
            if rec["field"]:
                fields[rec["field"]] += 1
        else:
            no_topic += 1
        seen_kw: set[str] = set()
        for kw in w.get("keywords") or []:
            name = (kw.get("display_name") or "").strip()
            key = name.casefold()
            if name and key not in seen_kw:
                seen_kw.add(key)
                keywords[key] += 1
                keyword_names.setdefault(key, name)
        src = (w.get("primary_location") or {}).get("source") or {}
        if src.get("id"):
            issn_l = src.get("issn_l")
            issns = [issn_l] if issn_l else []
            issns += [i for i in (src.get("issn") or []) if i and i not in issns]
            v = venues.setdefault(src["id"], {
                "name": src.get("display_name"), "openalex_id": short_id(src["id"]), "type": src.get("type"),
                "issn_l": issn_l, "issn": issns, "publisher": src.get("host_organization_name"),
                "count": 0, "last_year": None})
            v["count"] += 1
            if year and (v["last_year"] is None or year > v["last_year"]):
                v["last_year"] = year
        else:
            no_venue += 1
        authorships = w.get("authorships") or []
        if len(authorships) > LARGE_TEAM:
            large_team += 1
            continue
        seen_auth: set[str] = set()
        for a in authorships:
            author = a.get("author") or {}
            aid = short_id(author.get("id"))
            if not aid or aid in own_ids or aid in seen_auth:
                continue
            seen_auth.add(aid)
            c = coauthors.get(aid)
            if c is None:  # works are sorted newest first: the first sighting is the latest
                c = coauthors[aid] = {
                    "name": author.get("display_name"), "openalex_id": aid, "count": 0, "last_year": year,
                    "institutions": [i.get("display_name") for i in a.get("institutions") or []
                                     if i.get("display_name")]}
            c["count"] += 1
            if year and (c["last_year"] is None or year > c["last_year"]):
                c["last_year"] = year

    topic_list = sorted(topics.values(), key=lambda t: (-t["count"], t["name"] or ""))
    venue_list = sorted(venues.values(), key=lambda v: (-v["count"], -(v["last_year"] or 0), v["name"] or ""))
    coauthor_list = sorted(coauthors.values(), key=lambda c: (-c["count"], -(c["last_year"] or 0), c["name"] or ""))
    most_cited = sorted(pubs, key=lambda w: -(w.get("cited_by_count") or 0))[:MOST_CITED]
    return {
        "types": dict(types.most_common()),
        "analyzed": len(pubs),
        "no_topic": no_topic,
        "no_venue": no_venue,
        "large_team_works": large_team,
        "topics": topic_list[:MAX_TOPICS],
        "subfields": [{"name": s, "field": f, "count": n} for (s, f), n in subfields.most_common(15)],
        "fields": [{"name": f, "count": n} for f, n in fields.most_common(10)],
        "keywords": [{"name": keyword_names[k], "count": n} for k, n in keywords.most_common(MAX_KEYWORDS)],
        "venues": venue_list[:MAX_VENUES],
        "coauthors": coauthor_list[:MAX_COAUTHORS],
        "coauthors_total": len(coauthor_list),
        "recent_works": [work_summary(w) for w in pubs[:RECENT_WORKS]],
        "most_cited_works": [work_summary(w) for w in most_cited],
        "citations_to_analyzed_works": sum(w.get("cited_by_count") or 0 for w in pubs),
    }


# ---------------------------------------------------------------------------
# ORCID cross-check
# ---------------------------------------------------------------------------

def orcid_items(raw: dict) -> list[dict]:
    items = []
    for group in raw.get("group") or []:
        summaries = group.get("work-summary") or []
        if not summaries:
            continue
        s = summaries[0]
        year_text = (((s.get("publication-date") or {}).get("year") or {}).get("value")) or ""
        doi = None
        ext_ids = (((group.get("external-ids") or {}).get("external-id")) or []) + \
                  (((s.get("external-ids") or {}).get("external-id")) or [])
        for ext in ext_ids:
            if (ext.get("external-id-type") or "").lower() == "doi":
                doi = (wc.normalize_doi(ext.get("external-id-value"))
                       or wc.normalize_doi((ext.get("external-id-normalized") or {}).get("value")))
                if doi:
                    break
        items.append({
            "title": clean_title(((s.get("title") or {}).get("title") or {}).get("value")),
            "journal": clean_title((s.get("journal-title") or {}).get("value")),
            "year": int(year_text) if str(year_text).isdigit() else None,
            "doi": doi,
            "type": s.get("type"),
        })
    return items


def orcid_cross_check(raw: dict, orcid: str, source: str, from_date: dt.date, works: list[dict]) -> dict:
    items = orcid_items(raw)
    in_window = [i for i in items if i["year"] and i["year"] >= from_date.year]
    pubs = [w for w in works if is_publication(w)]
    oa_dois = {wc.normalize_doi(w.get("doi")) for w in works} - {None}
    oa_titles = {wc.norm_title(work_title(w)) for w in works} - {""}
    matched, orcid_only = [], []
    for item in in_window:
        if (item["doi"] and item["doi"] in oa_dois) or (item["title"] and wc.norm_title(item["title"]) in oa_titles):
            matched.append(item)
        else:
            orcid_only.append(item)
    orcid_dois = {i["doi"] for i in items if i["doi"]}
    orcid_titles = {wc.norm_title(i["title"]) for i in items if i["title"]}
    openalex_only = [w for w in pubs
                     if not ((wc.normalize_doi(w.get("doi")) or "") in orcid_dois
                             or wc.norm_title(work_title(w)) in orcid_titles)]
    journals = collections.Counter(i["journal"] for i in in_window if i["journal"])
    return {
        "orcid": orcid,
        "orcid_source": source,
        "works_total": len(items),
        "works_since_from_year": len(in_window),
        "from_year": from_date.year,
        "matched_in_openalex": len(matched),
        "orcid_only": sorted(orcid_only, key=lambda i: -(i["year"] or 0))[:25],
        "orcid_only_count": len(orcid_only),
        "openalex_only_count": len(openalex_only),
        "openalex_only_examples": [work_summary(w) for w in openalex_only[:10]],
        "journals": [{"name": n, "count": c} for n, c in journals.most_common(20)],
    }


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

def works_text(n: int, prefix: str = "") -> str:
    return f"{n} {prefix}work{'' if n == 1 else 's'}"


def fmt_int(value: Any) -> str:
    return f"{value:,}" if isinstance(value, int) else "n/a"


def render_candidates_md(out: dict) -> list[str]:
    q = out["query"]
    lines = ["# Research footprint: author not resolved", ""]
    searched = f'Name searched: "{q.get("name")}"'
    if q.get("affiliation"):
        searched += f' · affiliation filter: "{q["affiliation"]}"'
    lines.append(searched + f" · OpenAlex name matches: {fmt_int(out.get('search_total'))}.")
    reason = {
        "several_records_match_the_name":
            "Several OpenAlex author records match the name; no affiliation was given to narrow them.",
        "several_records_match_the_name_and_affiliation":
            "Several records match both the name and the affiliation. OpenAlex sometimes splits one "
            "person into several records; more than one of these may be the reader.",
        "no_record_matches_the_affiliation":
            "No record matches the affiliation; the best name matches are listed.",
    }.get(out.get("reason") or "", "")
    if reason:
        lines += ["", reason]
    if out.get("note"):
        lines += ["", out["note"]]
    lines += ["", "Ask the reader which record is theirs (never pick for them), then rerun with "
              "`--openalex-author <id>` (several ids of one person: `--openalex-author A1,A2`) or `--orcid`.", ""]
    for n, c in enumerate(out.get("candidates") or [], 1):
        head = f"{n}. **{c['display_name']}** · `{c['openalex_id']}`"
        if c.get("orcid"):
            head += f" · ORCID {c['orcid']}"
        head += f" · {fmt_int(c.get('works_count'))} works · {fmt_int(c.get('cited_by_count'))} citations"
        lines.append(head)
        if c.get("institutions"):
            more = (c.get("institutions_total") or 0) - len(c["institutions"])
            lines.append(f"   - Last known: {'; '.join(c['institutions'])}" + (f" (and {more} more)" if more > 0 else ""))
        earlier = [f"{a['name']} ({a['years']})" if a.get("years") else a["name"] for a in c.get("affiliations") or []]
        if earlier:
            lines.append(f"   - Affiliations: {'; '.join(earlier)}")
        if c.get("top_topics"):
            lines.append(f"   - Top topics: {'; '.join(c['top_topics'])}")
        if c.get("matched_affiliation"):
            lines.append(f"   - Matched affiliation: {c['matched_affiliation']}")
    return lines


def render_md(out: dict) -> str:
    if out["status"] == "ambiguous":
        return "\n".join(render_candidates_md(out)) + "\n"
    a = out.get("author")
    lines: list[str] = []
    if not a and out.get("aggregates"):
        a = {"display_name": "from the reader's own papers (DOIs)", "openalex_ids": [], "orcid": None,
             "works_count": None, "cited_by_count": None, "h_index": None}
    if not a:
        heading = "lookup failed" if out["status"] == "error" else "author not found"
        lines += [f"# Research footprint: {heading}", ""]
        lines += [f"- Query: {json.dumps({k: v for k, v in out['query'].items() if v}, ensure_ascii=False)}"]
        for e in out.get("errors") or []:
            lines.append(f"- Error ({e.get('source')}, {e.get('step')}): {e.get('error')}")
        if out.get("orcid_works"):
            lines += [""] + render_orcid_md(out["orcid_works"], only_orcid=True)
        return "\n".join(lines) + "\n"

    agg = out["aggregates"]
    t = out["totals"]
    dois_mode = out.get("works_source") == "dois"
    lines += [f"# Research footprint: {a['display_name']}", ""]
    if out["status"] == "candidate":
        c = out["candidates"][0]
        lines += ["**Unconfirmed: matched by name only.** Show the reader this record and ask whether it is "
                  "theirs before using any of it.", ""]
        lines.append(f"- **Candidate:** {c['display_name']} · `{c['openalex_id']}`"
                     + (f" · ORCID {c['orcid']}" if c.get("orcid") else "")
                     + f" · {fmt_int(c.get('works_count'))} works")
        if c.get("institutions"):
            lines.append(f"- **Last known institutions:** {'; '.join(c['institutions'])}")
        if c.get("top_topics"):
            lines.append(f"- **Top topics (OpenAlex profile):** {'; '.join(c['top_topics'])}")
        lines.append("")
    lines.append(f"_Generated {out['generated_at']} from OpenAlex"
                 + (" and ORCID" if out.get("orcid_works") else "")
                 + (f"; {t['works_fetched']} papers given by DOI._" if dois_mode
                    else f"; works published since {t['from_date']}._"))
    lines.append("")
    if dois_mode:
        lines.append("- **Source:** the reader's own papers, looked up by DOI (no OpenAlex author record used).")
    else:
        ids = ", ".join(f"`{i}`" for i in a["openalex_ids"])
        lines.append(f"- **OpenAlex author id{'s' if len(a['openalex_ids']) > 1 else ''}:** {ids} "
                     f"(for `reader.identity.openalex_author_id`)")
        lines.append(f"- **ORCID:** {a['orcid'] or 'not linked in OpenAlex'}")
    if a.get("display_name_alternatives"):
        lines.append(f"- **Also listed as:** {'; '.join(a['display_name_alternatives'])}")
    if a.get("last_known_institutions"):
        lines.append("- **Last known institutions:** " + "; ".join(
            f"{i['name']} ({i['country_code']})" if i.get("country_code") else str(i["name"])
            for i in a["last_known_institutions"]))
    if a.get("affiliations"):
        lines.append("- **Affiliations:** " + "; ".join(
            f"{x['name']} ({x['years']})" if x.get("years") else x["name"] for x in a["affiliations"]))
    if not dois_mode:
        lines.append(f"- **All time (OpenAlex):** {fmt_int(a.get('works_count'))} works · "
                     f"{fmt_int(a.get('cited_by_count'))} citations · h-index {a.get('h_index') if a.get('h_index') is not None else 'n/a'}")
    excluded = {k: v for k, v in agg["types"].items() if k in NON_PUBLICATION_TYPES}
    since = "given by DOI" if dois_mode else f"since {t['from_date']}"
    analyzed = (f"- **Analyzed:** {agg['analyzed']} works {since} "
                f"({t['works_fetched']} fetched of {fmt_int(t['works_in_openalex'])} in OpenAlex")
    analyzed += ")" if not excluded else "; not counted: " + ", ".join(f"{k} {v}" for k, v in excluded.items()) + ")"
    lines.append(analyzed)
    if t.get("truncated"):
        lines.append(f"- **Note:** only the {t['works_fetched']} most recent works were fetched (--max-works).")

    lines += ["", "## Research topics", "",
              "OpenAlex primary topic of each analyzed work (subfield · field):", ""]
    for n, topic in enumerate(agg["topics"][:15], 1):
        lines.append(f"{n}. {topic['name']} — {works_text(topic['count'])} ({topic['subfield']} · {topic['field']})"
                     f" · `{topic['id']}`")
    if not agg["topics"]:
        lines.append("No topics recorded.")
    else:
        ids = ", ".join(yaml_str(t["id"]) for t in agg["topics"][:3])
        lines += ["", "Paste into `papers.discovery` for a keyword-free topic feed (top 3):",
                  f"`openalex_topics: [{ids}]`"]
    if agg["fields"]:
        lines += ["", "**Fields:** " + " · ".join(f"{f['name']} {f['count']}" for f in agg["fields"])]
    if agg["subfields"]:
        lines.append("**Subfields:** " + " · ".join(f"{s['name']} {s['count']}" for s in agg["subfields"][:10]))

    lines += ["", "## Suggested keywords", "",
              "OpenAlex keywords of the analyzed works, with the number of works:", ""]
    lines.append(" · ".join(f"{k['name']} ({k['count']})" for k in agg["keywords"][:30]) or "None recorded.")

    journals = [v for v in agg["venues"] if v.get("type") == "journal"]
    others = [v for v in agg["venues"] if v.get("type") != "journal"]
    lines += ["", "## Venues", "", "Journals, with the line to paste into `papers.groups[].journals`:", ""]
    for n, v in enumerate(journals[:25], 1):
        pub = f" · {v['publisher']}" if v.get("publisher") else ""
        lines.append(f"{n}. {v['name']} — {works_text(v['count'])}, last {v['last_year'] or 'n/a'}{pub}")
        issn = ", ".join(yaml_str(i) for i in v["issn"])
        lines.append(f"   `- {{name: {yaml_str(v['name'])}, issn: [{issn}]}}`")
    if not journals:
        lines.append("No journal venues recorded.")
    if others:
        lines += ["", "Other venues (repositories, conference series, books): "
                  + "; ".join(f"{v['name']} ({v['count']}, {v.get('type') or 'type n/a'})" for v in others[:15])]
    if agg["no_venue"]:
        lines.append(f"Works without a recorded venue: {agg['no_venue']}")

    lines += ["", "## Frequent coauthors", "",
              "Candidates for `people.follow_authors` (ask the reader before adding anyone)"
              + (f"; {agg['large_team_works']} works with more than {LARGE_TEAM} authors are not counted" if agg["large_team_works"] else "")
              + ":", ""]
    for n, c in enumerate(agg["coauthors"][:20], 1):
        inst = f" · {'; '.join(c['institutions'])}" if c.get("institutions") else ""
        lines.append(f"{n}. {c['name']} — {works_text(c['count'], 'joint ')}, last {c['last_year'] or 'n/a'}{inst} · "
                     f"`- {{name: {yaml_str(c['name'])}, openalex_author_id: \"{c['openalex_id']}\"}}`")
    if not agg["coauthors"]:
        lines.append("No coauthors recorded.")

    lines += ["", f"## {RECENT_WORKS} most recent works", ""]
    for n, w in enumerate(agg["recent_works"], 1):
        lines.append(f"{n}. " + work_line(w))
    lines += ["", "## Most cited works" + ("" if dois_mode else f" since {t['from_date']}"), ""]
    for n, w in enumerate(agg["most_cited_works"], 1):
        lines.append(f"{n}. " + work_line(w))

    if out.get("orcid_works"):
        lines += [""] + render_orcid_md(out["orcid_works"])
    notes = list(out.get("notes") or [])
    for e in out.get("errors") or []:
        notes.append(f"Error ({e.get('source')}, {e.get('step')}): {e.get('error')}")
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    return "\n".join(lines) + "\n"


def work_line(w: dict) -> str:
    parts = [w.get("publication_date") or str(w.get("year") or "n.d."), w.get("title") or "(untitled)"]
    if w.get("venue"):
        parts.append(w["venue"])
    if w.get("type"):
        parts.append(w["type"])
    parts.append(f"cited {w.get('cited_by_count') or 0}")
    if w.get("doi"):
        parts.append(f"https://doi.org/{w['doi']}")
    return " · ".join(parts)


def render_orcid_md(o: dict, only_orcid: bool = False) -> list[str]:
    lines = ["## ORCID cross-check" if not only_orcid else "## ORCID works", ""]
    lines.append(f"- ORCID {o['orcid']} ({'given' if o['orcid_source'] == 'argument' else 'linked in OpenAlex'}): "
                 f"{o['works_total']} works, {o['works_since_from_year']} dated {o['from_year']} or later.")
    if not only_orcid:
        lines.append(f"- Found in OpenAlex (by DOI or title): {o['matched_in_openalex']}; only on ORCID: "
                     f"{o['orcid_only_count']}; only in OpenAlex: {o['openalex_only_count']} "
                     "(not yet added to ORCID, or attributed to this person by OpenAlex by mistake).")
    if o.get("journals"):
        lines.append("- Journals on ORCID since " + str(o["from_year"]) + ": "
                     + "; ".join(f"{j['name']} ({j['count']})" for j in o["journals"][:15]))
    if o.get("orcid_only"):
        lines += ["", "Works only on ORCID:" if not only_orcid else "Works on ORCID:", ""]
        for i in o["orcid_only"][:15]:
            bits = [str(i.get("year") or "n.d."), i.get("title") or "(untitled)"]
            if i.get("journal"):
                bits.append(i["journal"])
            if i.get("doi"):
                bits.append(f"https://doi.org/{i['doi']}")
            lines.append("- " + " · ".join(bits))
    if o.get("openalex_only_examples") and not only_orcid:
        lines += ["", "Examples only in OpenAlex:", ""]
        for w in o["openalex_only_examples"][:8]:
            lines.append("- " + work_line(w))
    return lines


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_author_ids(values: list[str] | None) -> list[str]:
    ids: list[str] = []
    for value in values or []:
        for part in re.split(r"[,\s|]+", value.strip()):
            if not part:
                continue
            aid = short_id(part)
            if not aid or not AUTHOR_RE.match(aid):
                raise wc.ConfigError(f"{part!r} is not an OpenAlex author id (A followed by digits)")
            if aid not in ids:
                ids.append(aid)
    return ids


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Draft a research footprint (topics, venues, coauthors) "
                                                 "from OpenAlex and ORCID.")
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--orcid", help="ORCID iD (0000-0000-0000-0000 or an orcid.org link)")
    who.add_argument("--openalex-author", action="append",
                     help="OpenAlex author id (A123...); several ids of one person: A1,A2 or repeat the option")
    who.add_argument("--name", help='Full name, e.g. "Jane Doe"')
    who.add_argument("--dois", help="DOIs of the reader's own papers (comma separated): builds the footprint "
                                    "from those works when OpenAlex has no author record")
    parser.add_argument("--affiliation", help="Institution name (substring) to narrow a --name search")
    parser.add_argument("--years", type=int, default=6,
                        help="Analyze works published since 1 January of (this year - YEARS) (default 6)")
    parser.add_argument("--max-works", type=int, default=300, help="Maximum works to fetch, most recent first (default 300)")
    parser.add_argument("--out-dir", help="Output folder (default: current folder)")
    wc.add_common_args(parser, window=False)
    return parser


def load_optional_profile(workspace: Path, profile_arg: str | None) -> dict:
    """The profile is optional here (setup runs before it exists); only the contact email is used."""
    path = wc.profile_path(workspace, profile_arg)
    if profile_arg or path.exists():
        return wc.load_profile(workspace, profile_arg)
    return {}


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    args = build_parser().parse_args(argv)
    try:
        if args.years < 1 or args.max_works < 1:
            raise wc.ConfigError("--years and --max-works must be at least 1")
        orcid = None
        if args.orcid:
            orcid = norm_orcid(args.orcid)
            if not orcid:
                raise wc.ConfigError(f"{args.orcid!r} is not an ORCID iD (0000-0000-0000-000X)")
        author_ids = parse_author_ids(args.openalex_author)
        dois: list[str] = []
        if args.dois is not None:
            dois, bad = parse_dois(args.dois)
            if bad:
                raise wc.ConfigError(f"not a DOI: {', '.join(bad)}")
            if not dois:
                raise wc.ConfigError("--dois is empty")
        if args.name is not None and not args.name.strip():
            raise wc.ConfigError("--name is empty")
        if args.affiliation and not args.name:
            raise wc.ConfigError("--affiliation only applies to --name")
        workspace = wc.workspace_dir(args.workspace)
        profile = load_optional_profile(workspace, args.profile)
        client = Client(wc.openalex_params(workspace, profile))
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG

    out_dir = Path(args.out_dir).expanduser().resolve() if args.out_dir else Path.cwd()
    today = dt.date.today()
    from_date = dt.date(today.year - args.years, 1, 1)
    out: dict = {
        "generated_at": wc.now_iso(),
        "status": "ok",
        "query": {"orcid": orcid, "openalex_author": author_ids or None, "name": args.name,
                  "affiliation": args.affiliation, "dois": dois or None, "years": args.years,
                  "max_works": args.max_works},
        "works_source": None,
        "author": None,
        "candidates": [],
        "totals": None,
        "aggregates": None,
        "orcid_works": None,
        "notes": [],
        "errors": [],
        "http_calls": {},
    }
    errors = out["errors"]
    records: list[dict] = []

    # 1. Resolve the author.
    try:
        if orcid:
            try:
                records = [client.openalex(f"/authors/orcid:{orcid}", {"select": AUTHOR_SELECT})]
            except wc.HttpError as exc:
                if exc.status == 404:
                    out["status"] = "not_found"
                    out["notes"].append(f"OpenAlex has no author record for ORCID {orcid}.")
                else:
                    raise
        elif author_ids:
            for aid in author_ids:
                try:
                    records.append(client.openalex(f"/authors/{aid}", {"select": AUTHOR_SELECT}))
                except wc.HttpError as exc:
                    if exc.status != 404:
                        raise
                    out["notes"].append(f"OpenAlex has no author record {aid}.")
            if not records:
                out["status"] = "not_found"
        elif dois:
            pass    # no author record: the works are fetched by DOI below
        else:
            res = resolve_by_name(client, args.name.strip(), (args.affiliation or "").strip() or None, errors)
            out["search_total"] = res["search_total"]
            if res.get("note"):
                out["note"] = res["note"]
            if res["status"] in ("ok", "candidate"):
                records = res["records"]
                out["status"] = res["status"]
                if res["status"] == "candidate":
                    out["reason"] = res["reason"]
                    out["candidates"] = [candidate(records[0], res.get("matched_affiliation"))]
                if res.get("matched_affiliation"):
                    out["notes"].append(f"Matched affiliation: {res['matched_affiliation']}.")
            else:
                out["status"] = res["status"]
                out["reason"] = res["reason"]
                out["candidates"] = res["candidates"]
    except wc.HttpError as exc:
        out["status"] = "error"
        errors.append({"source": "openalex", "step": "author lookup", "error": error_text(exc)})

    # 2. Works and aggregates.
    works: list[dict] = []
    if dois and out["status"] == "ok":
        works = fetch_works_by_dois(client, dois, errors)
        found = {wc.normalize_doi(w.get("doi")) for w in works} - {None}
        missing = [d for d in dois if d not in found]
        if not works:
            out["status"] = "not_found"
            out["notes"].append("OpenAlex has none of the given DOIs.")
        else:
            out["works_source"] = "dois"
            for d in missing:
                out["notes"].append(f"DOI {d} was not found in OpenAlex; skipped.")
    if (records and out["status"] in ("ok", "candidate")) or (dois and works):
        if records:
            header = author_header(records)
            out["author"] = header
            own_ids = set(header["openalex_ids"])
            out["works_source"] = "author"
            try:
                works, total = fetch_works(client, header["openalex_ids"], from_date, args.max_works)
            except wc.HttpError as exc:
                errors.append({"source": "openalex", "step": "works", "error": error_text(exc)})
                total = None
        else:
            own_ids, total = set(), len(works)
        agg = aggregate(works, own_ids)
        out["aggregates"] = agg
        out["totals"] = {
            "from_date": None if dois_mode_flag(out) else from_date.isoformat(),
            "works_in_openalex": total,
            "works_fetched": len(works),
            "works_analyzed": agg["analyzed"],
            "truncated": bool(total and total > len(works)) and bool(records),
            "types": agg["types"],
            "citations_to_analyzed_works": agg["citations_to_analyzed_works"],
            "works_without_venue": agg["no_venue"],
            "works_without_topic": agg["no_topic"],
        }
        if agg["large_team_works"]:
            out["notes"].append(f"{agg['large_team_works']} works with more than {LARGE_TEAM} authors were not "
                                "counted for coauthors.")
        if len(records) > 1:
            out["notes"].append("Merged OpenAlex records: " + ", ".join(header["openalex_ids"]) + ".")

    # 3. ORCID cross-check (also useful on its own when OpenAlex does not know the ORCID).
    cross_orcid, source = (orcid, "argument") if orcid else ((out["author"] or {}).get("orcid"), "openalex")
    if cross_orcid and out["status"] in ("ok", "not_found") and out["works_source"] != "dois":
        try:
            raw = client.orcid_works(cross_orcid)
            out["orcid_works"] = orcid_cross_check(raw, cross_orcid, source, from_date, works)
        except wc.HttpError as exc:
            errors.append({"source": "orcid", "step": "works", "error": error_text(exc)})

    out["http_calls"] = dict(client.calls)
    out["openalex_cost_usd"] = round(client.openalex_cost, 6)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / "footprint.json", out_dir / "footprint.md"
    wc.write_json(json_path, out)
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(render_md(out))

    print_summary(out, client, json_path, md_path)
    if out["status"] in ("not_found", "error") or errors:
        return wc.EXIT_PARTIAL
    return wc.EXIT_OK


def print_summary(out: dict, client: Client, json_path: Path, md_path: Path) -> None:
    status = out["status"]
    if status == "ambiguous":
        print(f"Research footprint: AMBIGUOUS ({out.get('reason')}); {len(out['candidates'])} candidates listed.")
        for c in out["candidates"][:8]:
            inst = "; ".join((c.get("institutions") or [])[:2]) or "no institution"
            if (c.get("institutions_total") or 0) > 2:
                inst += f" (+{c['institutions_total'] - 2})"
            print(f"  {c['openalex_id']}  {c['display_name']} · {inst} · {fmt_int(c.get('works_count'))} works")
        print("  Ask the reader which record is theirs, then rerun with --openalex-author <id>[,<id>] or --orcid.")
    elif out.get("aggregates"):
        a, agg, t = out["author"], out["aggregates"], out["totals"]
        if a is None:
            print("Research footprint: built from the reader's own papers (DOIs); no author record.")
            print(f"  {t['works_fetched']} works fetched, {t['works_analyzed']} analyzed")
        else:
            label = "CANDIDATE (matched by name; confirm identity with the reader)" if status == "candidate" else "OK"
            print(f"Research footprint {label}: {a['display_name']} ({', '.join(a['openalex_ids'])})"
                  + (f", ORCID {a['orcid']}" if a.get("orcid") else ""))
            print(f"  Works since {t['from_date']}: {fmt_int(t['works_in_openalex'])} in OpenAlex, "
                  f"{t['works_fetched']} fetched, {t['works_analyzed']} analyzed")
        print("  Top topics: " + "; ".join(f"{x['name']} ({x['count']})" for x in agg["topics"][:5]))
        print("  Top venues: " + "; ".join(f"{v['name']} ({v['count']})" for v in agg["venues"][:6]))
        print("  Frequent coauthors: " + "; ".join(f"{c['name']} ({c['count']})" for c in agg["coauthors"][:5]))
        o = out.get("orcid_works")
        if o:
            print(f"  ORCID cross-check: {o['works_since_from_year']} ORCID works since {o['from_year']}, "
                  f"{o['matched_in_openalex']} found in OpenAlex, {o['orcid_only_count']} only on ORCID")
    else:
        print(f"Research footprint: {status.upper()}; no author resolved.")
    print(f"  HTTP requests: {client.summary()}")
    print(f"  Wrote {json_path}")
    print(f"  Wrote {md_path}")
    for e in out["errors"]:
        wc.eprint(f"  Error ({e.get('source')}, {e.get('step')}): {e.get('error')}")


if __name__ == "__main__":
    sys.exit(main())
