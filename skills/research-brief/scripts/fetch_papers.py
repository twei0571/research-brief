#!/usr/bin/env python3
"""Fetch the papers of the coverage window, enrich them and score them for screening.

Usage:
  python fetch_papers.py [--workspace W] [--profile P] [--start S --end E | --date D]
                         [--run-dir DIR] [--no-discovery] [--loose-discovery] [--max-titles 400]

1. Journals (Crossref, docs/DESIGN.md §6): per journal two queries, DOI registration date
   (`from-created-date`) and online publication date (`from-online-pub-date`), unioned by DOI.
   Online date = `published-online` when it has a full Y-M-D, else the DOI registration date
   (Elsevier, Cell Press and RSC deposit no online date). Only items whose online date is in
   the window are kept. Dropped and listed under "dropped" in papers.json: items without a
   title, corrections and notices (title pattern of DESIGN.md §7, Crossref update-to, OpenAlex
   type erratum/retraction) and front matter (whole titles such as "Editorial Board", OpenAlex
   type paratext).
2. Enrichment (OpenAlex, DOIs in batches of 50): abstract when Crossref has none, OpenAlex id,
   primary topic, type, citation count, open-access URL.
3. Discovery (OpenAlex search, one call per core topic) outside the listed journals. Runs when
   papers.discovery.enabled or papers.preprints.enabled; non-preprints are kept only with
   discovery enabled, preprints only with preprints enabled (and papers.preprints.servers).
   Discovery filter (default on, --loose-discovery turns it off): keeps a result only when its
   primary source is a journal, or a repository and the work is a preprint; drops results with
   neither abstract nor DOI, generic repositories (Zenodo, figshare, repository sources with a
   non-preprint work) and junk titles (Top 10..., press release, webinar, call for papers).
   Counts by reason: stats.discovery_dropped; the titles are listed under "dropped".
   Topic feed (papers.discovery.openalex_topics = OpenAlex topic ids): one OpenAlex list call
   for new journal articles of those topics, most cited first; new items get source
   "openalex-topic", group "Topic feed", are scored and kept even at score 0.
4. Score (core keyword 3, team-member keyword 2, adjacent keyword 1; x2 in the title, x1 in the
   abstract only), exclude_keywords, previously reported items (ledger/reported.jsonl; records
   of the same run_id are ignored so that re-running a window does not hide its own items).

Journals with `scored_only: true` list only their keyword-matched items in papers_screening.md
(one line gives the number of omitted titles); papers.json keeps every item.

Writes papers.json and papers_screening.md to the run folder and prints a short summary,
including the number of HTTP calls per service and the cost OpenAlex reports.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402
import resolve_journals as rj  # noqa: E402
import window as win  # noqa: E402

CROSSREF_WORKS = "https://api.crossref.org/journals/{issn}/works"
OPENALEX_WORKS = "https://api.openalex.org/works"
CROSSREF_ROWS = 1000
CROSSREF_MAX_PAGES = 20            # safety net: 20,000 items per journal and query
CROSSREF_SELECT = ("DOI,title,container-title,ISSN,publisher,type,created,published-online,"
                   "published-print,issued,author,abstract,update-to")
OPENALEX_BATCH = 50                # OR-filter limit for doi:a|b|...
OPENALEX_PER_PAGE = 200
ENRICH_SELECT = "id,doi,type,cited_by_count,abstract_inverted_index,primary_topic,open_access"
DISCOVERY_SELECT = ("id,doi,title,publication_date,type,primary_location,authorships,"
                    "abstract_inverted_index,primary_topic,cited_by_count,open_access")
DISCOVERY_PER_PAGE = 50
DISCOVERY_TYPES = "article|preprint|review"
DISCOVERY_GROUP = "Discovery"
PREPRINT_GROUP = "Preprints"
TOPIC_GROUP = "Topic feed"
TOPIC_TYPES = "article|review"
TOPIC_PER_PAGE = 50
TOPIC_LINES = 20                   # lines in the "Topic feed" section of papers_screening.md
TOPIC_ID = re.compile(r"^T\d+$")
WEIGHTS = {"core": 3, "member": 2, "adjacent": 1}
ABSTRACT_CHARS = 280
MIN_TITLE_KEY = 15                 # shorter normalized titles ("Editorial") never match the ledger

NOTICE_TITLE = re.compile(
    r"^(correction|corrigendum|erratum|publisher correction|author correction|"
    r"retraction( note)?|notice of retraction|expression of concern|withdrawal|withdrawn|"
    r"coding errors? affecting|"
    r"(errors?|incorrect (data|values?|wording)) in (the )?(figures?|tables?|text|results|abstract|"
    r"methods|discussion|byline|author|affiliations?|key points|supplement|data|title|visual abstract))\b",
    re.I)
# Crossmark: the item itself is a notice that updates another work.
NOTICE_UPDATE_TYPES = {"correction", "corrigendum", "erratum", "retraction", "partial_retraction",
                       "expression_of_concern", "withdrawal", "removal", "addendum", "clarification"}
NOTICE_OPENALEX_TYPES = {"erratum", "retraction"}
# Front matter is not a paper: whole-title matches only, plus OpenAlex type "paratext".
FRONT_MATTER_TITLE = re.compile(
    r"^(editorial boards?|(issue )?(editorial )?masthead|issue publication information|issue information|"
    r"table of contents|contents|front matter|back matter|(inside )?(front|back) cover|cover (image|picture)|"
    r"title page|full issue pdf|graphical abstract toc)\.?$", re.I)
FRONT_MATTER_OPENALEX_TYPES = {"paratext"}
# Discovery filter (DESIGN section 10.3)
JUNK_TITLE = re.compile(r"^(top \d+|press release|webinar|call for papers)\b", re.I)
GENERIC_REPOSITORY_NAME = re.compile(r"zenodo|figshare", re.I)
DISCOVERY_DROP_LABELS = {
    "junk_title": "title is a listicle, press release, webinar or call for papers",
    "source_not_journal": "primary source is neither a journal nor a preprint repository",
    "generic_repository": "generic repository record that is not a preprint",
    "no_abstract_or_doi": "neither abstract nor DOI",
}
PLAIN_TYPES = {"article", "journal-article"}
FULL_DETAIL_MIN = 10               # scored items shown with abstract per section: max(10, 4 x cap)

_TAG = re.compile(r"<[^>]+>")
_BREAK_TAG = re.compile(r"<(?:br|break)\s*/?>", re.I)
_ESCAPED_INLINE = re.compile(r"</?(?:i|b|em|strong|sub|sup|sc|scp|u|italic|bold)>", re.I)
# Inline JATS/HTML/MathML tags inside a word ("CO<jats:sub>2</jats:sub>", drop caps) are removed
# before wc.strip_markup, which turns every tag into a space ("CO 2" would miss a "CO2" keyword).
_INLINE_TAG = re.compile(
    r"</?(?:jats:|mml:)?(?:i|b|em|strong|sub|sup|sc|scp|u|italic|bold|underline|monospace|"
    r"inline-formula|math|mi|mn|mo|ms|msub|msup|msubsup|mrow|mtext|mfrac|span)\b[^>]*>", re.I)
_BEFORE_SUBSUP = re.compile(r"\s+(?=<(?:jats:)?su[bp]\b)", re.I)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def clean_title(value: Any) -> str | None:
    """Crossref/OpenAlex title -> one plain line. Inline tags (<i>, <sub>, MathML) are removed
    without adding spaces, so CO<sub>2</sub> stays CO2."""
    if isinstance(value, list):
        value = next((v for v in value if v), None)
    if not value:
        return None
    text = _BREAK_TAG.sub(" ", str(value))
    text = _TAG.sub("", text)
    text = html.unescape(text)
    text = _ESCAPED_INLINE.sub("", text)
    text = " ".join(text.split())
    return text or None


def crossref_abstract(value: Any) -> str | None:
    """Crossref JATS abstract -> plain text (inline tags first, then wc.strip_markup)."""
    if not value:
        return None
    # Pretty-printed JATS puts <sub>/<sup> on their own lines; they belong to the previous token.
    text = _BEFORE_SUBSUP.sub("", str(value))
    return wc.strip_markup(_INLINE_TAG.sub("", text))


def _date_from_parts(field: Any) -> dt.date | None:
    """Crossref {'date-parts': [[Y, M, D]]} -> date, only when all three parts are present."""
    if not isinstance(field, dict):
        return None
    parts = (field.get("date-parts") or [[]])[0] or []
    if len(parts) < 3 or any(p is None for p in parts[:3]):
        return None
    try:
        return dt.date(int(parts[0]), int(parts[1]), int(parts[2]))
    except (TypeError, ValueError):
        return None


def online_date(item: dict) -> tuple[dt.date | None, str | None]:
    """(date, basis): `published-online` with a full Y-M-D, else the DOI registration date."""
    date = _date_from_parts(item.get("published-online"))
    if date:
        return date, "published-online"
    created = item.get("created")
    date = _date_from_parts(created)
    if date is None and isinstance(created, dict) and created.get("date-time"):
        try:
            date = wc.parse_date(created["date-time"])
        except ValueError:
            date = None
    return (date, "doi-registered") if date else (None, None)


def drop_reason(title: str | None, update_to: Any = None, openalex_type: str | None = None) -> str | None:
    """Why an item is dropped (no title, correction/notice, front matter), or None to keep it."""
    if not title:
        return "no title"
    if NOTICE_TITLE.match(title.strip()):
        return "correction or notice (title)"
    for upd in update_to or []:
        kind = str((upd or {}).get("type") or "").lower().replace("-", "_").replace(" ", "_")
        if kind in NOTICE_UPDATE_TYPES:
            return f"correction or notice (Crossref update-to: {kind})"
    if openalex_type in NOTICE_OPENALEX_TYPES:
        return f"correction or notice (OpenAlex type: {openalex_type})"
    if FRONT_MATTER_TITLE.match(title.strip()):
        return "front matter (title)"
    if openalex_type in FRONT_MATTER_OPENALEX_TYPES:
        return f"front matter (OpenAlex type: {openalex_type})"
    return None


def crossref_author_name(author: dict) -> str | None:
    if not isinstance(author, dict):
        return None
    name = " ".join(p for p in (author.get("given"), author.get("family")) if p)
    return (name or author.get("name") or "").strip() or None


def short_id(value: str | None) -> str | None:
    return rj.short_openalex_id(value)


def in_window(date_text: str | None, start: dt.date, end: dt.date) -> bool:
    if not date_text:
        return False
    try:
        date = wc.parse_date(date_text)
    except ValueError:
        return False
    return date is not None and start <= date <= end


def as_list(value: Any) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

def profile_groups(profile: dict, warnings: list[str]) -> tuple[list[dict], list[dict]]:
    """Return (groups [{name, cap}], journals [{group, name, issns}])."""
    groups = wc.get_path(profile, "papers.groups")
    if not isinstance(groups, list) or not groups:
        raise wc.ConfigError("papers.groups is missing or empty in the profile")
    metas: list[dict] = []
    journals: list[dict] = []
    for gi, group in enumerate(groups, 1):
        if not isinstance(group, dict):
            raise wc.ConfigError(f"papers.groups[{gi}] must be a mapping with name and journals")
        gname = str(group.get("name") or f"Group {gi}").strip()
        metas.append({"name": gname, "cap": group.get("cap")})
        entries = as_list(group.get("journals"))
        if not entries:
            warnings.append(f"Group {gname!r} lists no journals")
        for entry in entries:
            if isinstance(entry, str):
                entry = {"name": entry}
            if not isinstance(entry, dict):
                warnings.append(f"Group {gname!r}: ignoring journal entry {entry!r}")
                continue
            name = str(entry.get("name") or "").strip()
            issns: list[str] = []
            for value in as_list(entry.get("issn")):
                text = str(value or "").strip().upper()
                if not text:
                    continue
                if rj.ISSN_RE.match(text):
                    if text not in issns:
                        issns.append(text)
                else:
                    warnings.append(f"{name or gname}: ignoring malformed ISSN {value!r}")
            if not name and not issns:
                warnings.append(f"Group {gname!r}: ignoring a journal without name and ISSN")
                continue
            journals.append({"group": gname, "name": name or issns[0], "issns": issns,
                             "scored_only": entry.get("scored_only") is True})
    return metas, journals


def keyword_index(profile: dict) -> list[dict]:
    """One entry per distinct normalized keyword: highest weight wins; topics and members of
    every occurrence are kept for matched_topics / matched_members."""
    index: dict[str, dict] = {}

    def add(keyword: Any, weight: int, topic: str | None = None, member: str | None = None) -> None:
        text = str(keyword or "").strip()
        key = wc.norm_text(text)
        if not key:
            return
        entry = index.setdefault(key, {"keyword": text, "weight": weight, "topics": [], "members": []})
        entry["weight"] = max(entry["weight"], weight)
        if topic and topic not in entry["topics"]:
            entry["topics"].append(topic)
        if member and member not in entry["members"]:
            entry["members"].append(member)

    def add_topics(kind: str) -> None:
        for topic in as_list(wc.get_path(profile, f"topics.{kind}", [])):
            if isinstance(topic, dict):
                for kw in as_list(topic.get("keywords")):
                    add(kw, WEIGHTS[kind], topic=str(topic.get("name") or "").strip() or None)

    # Order = weight order (core, team member, adjacent); it is the order of matched_keywords.
    add_topics("core")
    for member in as_list(wc.get_path(profile, "audience.members", [])):
        if isinstance(member, dict):
            for kw in as_list(member.get("keywords")):
                add(kw, WEIGHTS["member"], member=str(member.get("name") or "").strip() or None)
    add_topics("adjacent")
    return list(index.values())


def score_item(item: dict, index: list[dict], excludes: list[str]) -> None:
    """Fill score, matched_keywords, matched_topics, matched_members and excluded."""
    title = wc.norm_text(item.get("title"))
    abstract = wc.norm_text(item.get("abstract"))
    score = 0
    keywords: list[str] = []
    topics: list[str] = []
    members: list[str] = []
    for entry in index:
        if wc.keyword_hits(title, [entry["keyword"]]):
            score += 2 * entry["weight"]
        elif abstract and wc.keyword_hits(abstract, [entry["keyword"]]):
            score += entry["weight"]
        else:
            continue
        keywords.append(entry["keyword"])
        topics.extend(t for t in entry["topics"] if t not in topics)
        members.extend(m for m in entry["members"] if m not in members)
    item["score"] = score
    item["matched_keywords"] = keywords
    item["matched_topics"] = topics
    item["matched_members"] = members
    item["excluded"] = bool(excludes) and bool(
        wc.keyword_hits(title, excludes) or (abstract and wc.keyword_hits(abstract, excludes)))


def load_reported(workspace: Path, current_run_id: str, warnings: list[str]) -> tuple[set, set]:
    """DOIs and normalized titles from ledger/reported.jsonl, excluding the current run (a
    re-run of the same window must not hide what that brief itself reported)."""
    dois: set = set()
    titles: set = set()
    path = workspace / "ledger" / "reported.jsonl"
    if not path.exists():
        return dois, titles
    bad = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if not isinstance(rec, dict) or rec.get("run_id") == current_run_id:
                continue
            doi = wc.normalize_doi(rec.get("doi")) or wc.normalize_doi(rec.get("url"))
            if doi:
                dois.add(doi)
            key = wc.norm_title(rec.get("title"))
            if len(key) >= MIN_TITLE_KEY:
                titles.add(key)
    if bad:
        warnings.append(f"{path}: skipped {bad} unreadable line(s)")
    return dois, titles


# ---------------------------------------------------------------------------
# Items
# ---------------------------------------------------------------------------

def new_item(**fields: Any) -> dict:
    """ITEM in the field order of docs/DESIGN.md §7."""
    item = {
        "id": None, "group": None, "source": None, "doi": None, "url": None, "title": None,
        "journal": None, "issn": None, "publisher": None, "type": None, "is_preprint": False,
        "online_date": None, "date_basis": None, "authors": [], "author_count": None,
        "abstract": None, "abstract_source": None, "openalex_id": None, "topic": None,
        "oa_url": None, "cited_by_count": None, "score": 0, "matched_keywords": [],
        "matched_topics": [], "matched_members": [], "previously_reported": False,
        "excluded": False,
    }
    item.update(fields)
    return item


def crossref_item(raw: dict, journal: dict, issn: str, date: dt.date, basis: str,
                  title: str) -> dict:
    doi = wc.normalize_doi(raw.get("DOI"))
    authors = raw.get("author")
    names = [n for n in (crossref_author_name(a) for a in (authors or [])) if n]
    abstract = crossref_abstract(raw.get("abstract"))
    return new_item(
        group=journal["group"], source="crossref", doi=doi,
        url=wc.doi_url(doi) or raw.get("URL"), title=title, journal=journal["name"],
        issn=issn, publisher=raw.get("publisher"), type=raw.get("type"), is_preprint=False,
        online_date=date.isoformat(), date_basis=basis, authors=names[:3],
        author_count=len(authors) if isinstance(authors, list) else None,
        abstract=abstract, abstract_source="crossref" if abstract else None,
    )


def openalex_item(work: dict, group: str, is_preprint: bool) -> dict:
    doi = wc.normalize_doi(work.get("doi"))
    loc = work.get("primary_location") or {}
    src = loc.get("source") or {}
    authorships = work.get("authorships")
    names = [((a or {}).get("author") or {}).get("display_name") for a in (authorships or [])]
    names = [n for n in names if n]
    abstract = wc.openalex_abstract(work.get("abstract_inverted_index"))
    topic = (work.get("primary_topic") or {}).get("display_name")
    return new_item(
        group=group, source="openalex-discovery", doi=doi,
        url=wc.doi_url(doi) or loc.get("landing_page_url") or work.get("id"),
        title=clean_title(work.get("title")), journal=src.get("display_name"),
        issn=src.get("issn_l"), publisher=src.get("host_organization_name"),
        type=work.get("type"), is_preprint=is_preprint,
        online_date=work.get("publication_date"), date_basis="openalex-publication-date",
        authors=names[:3], author_count=len(authorships) if isinstance(authorships, list) else None,
        abstract=abstract, abstract_source="openalex" if abstract else None,
        openalex_id=short_id(work.get("id")), topic=topic,
        oa_url=(work.get("open_access") or {}).get("oa_url"),
        cited_by_count=work.get("cited_by_count"),
    )


# ---------------------------------------------------------------------------
# Crossref
# ---------------------------------------------------------------------------

def crossref_query(api: rj.ApiClient, issn: str, filt: str) -> tuple[list[dict], int, bool]:
    """All items of one journal query; rows=1000, cursor paging when total > 1000.
    Returns (items, total_results, truncated)."""
    url = CROSSREF_WORKS.format(issn=urllib.parse.quote(issn, safe=""))
    params = {"filter": filt, "rows": CROSSREF_ROWS, "select": CROSSREF_SELECT, "cursor": "*"}
    items: list[dict] = []
    total = 0
    pages = 0
    while True:
        data = api.get("crossref", url, params)
        msg = (data or {}).get("message") or {}
        batch = msg.get("items") or []
        total = int(msg.get("total-results") or 0)
        items.extend(i for i in batch if isinstance(i, dict))
        pages += 1
        cursor = msg.get("next-cursor")
        if not batch or not cursor or len(items) >= total:
            return items, total, False
        if pages >= CROSSREF_MAX_PAGES:
            return items, total, True
        params = dict(params, cursor=cursor)


def fetch_journal(api: rj.ApiClient, journal: dict, start: dt.date, end: dt.date,
                  errors: list[str], warnings: list[str]) -> tuple[dict, list[dict], list[dict]]:
    """Returns (stats entry, kept items, dropped notices) for one journal."""
    stat: dict = {"name": journal["name"], "group": journal["group"], "issn_used": None,
                  "found": 0, "in_window": 0, "errors": [], "out_of_window": 0,
                  "dropped_notices": 0, "scored_only": bool(journal.get("scored_only")),
                  "scored_only_omitted": 0}

    def fail(message: str) -> None:
        text = f"{journal['name']}: {message}"
        stat["errors"].append(message)
        errors.append(text)

    issns = list(journal["issns"])
    if not issns:
        resolved = rj.resolve_name(api, journal["name"])
        issns = rj.ordered_issns(resolved.get("best"))
        if issns:
            best = resolved["best"]
            note = f" ({'; '.join(resolved['notes'])})" if resolved.get("notes") else ""
            warnings.append(
                f"{journal['name']}: no ISSN in the profile; resolved by name to "
                f"{best.get('display_name')!r}, ISSN {', '.join(issns)}{note}. "
                f"Add issn: [{', '.join(json.dumps(i) for i in issns)}] to the profile.")
            stat["resolved_by_name"] = best.get("display_name")
        else:
            fail("no ISSN in the profile and the name could not be resolved"
                 + (f" ({'; '.join(resolved['errors'])})" if resolved.get("errors") else ""))
            return stat, [], []

    s, e = start.isoformat(), end.isoformat()
    queries = [("created", f"from-created-date:{s},until-created-date:{e}"),
               ("online", f"from-online-pub-date:{s},until-online-pub-date:{e}")]
    raw: dict[str, dict] = {}

    def merge(batch: list[dict]) -> None:
        for item in batch:
            doi = wc.normalize_doi(item.get("DOI"))
            if doi and doi not in raw:
                raw[doi] = item

    def query(label: str, filt: str, issn: str) -> None:
        items, total, truncated = crossref_query(api, issn, filt)
        merge(items)
        stat.setdefault("query_totals", {})[label] = total
        if truncated:
            warnings.append(f"{journal['name']}: Crossref {label} query stopped after "
                            f"{len(items)} of {total} items")

    # Query 1 decides the ISSN: the first one that does not return 404.
    label, filt = queries[0]
    for issn in issns:
        try:
            query(label, filt, issn)
        except wc.HttpError as exc:
            if exc.status == 404:
                stat.setdefault("issn_not_found", []).append(issn)
                continue
            stat["issn_used"] = issn
            fail(f"Crossref {label}-date query failed: {exc}")
            break
        except Exception as exc:  # unexpected network exception from the HTTP layer
            stat["issn_used"] = issn
            fail(f"Crossref {label}-date query failed: {exc!r}")
            break
        stat["issn_used"] = issn
        break
    if stat["issn_used"] is None:
        fail(f"Crossref returned 404 for every ISSN ({', '.join(issns)})")
        return stat, [], []

    label, filt = queries[1]
    try:
        query(label, filt, stat["issn_used"])
    except Exception as exc:
        fail(f"Crossref {label}-date query failed: {exc}")

    stat["found"] = len(raw)
    kept: list[dict] = []
    dropped: list[dict] = []
    for doi, item in raw.items():
        date, basis = online_date(item)
        if date is None or not (start <= date <= end):
            stat["out_of_window"] += 1
            continue
        title = clean_title(item.get("title"))
        reason = drop_reason(title, item.get("update-to"))
        if reason:
            dropped.append({"doi": doi, "title": title, "group": journal["group"],
                            "journal": journal["name"], "reason": reason})
            continue
        kept.append(crossref_item(item, journal, stat["issn_used"], date, basis, title))
    return stat, kept, dropped


# ---------------------------------------------------------------------------
# OpenAlex
# ---------------------------------------------------------------------------

def enrich(api: rj.ApiClient, items: list[dict], errors: list[str]) -> int:
    """Add OpenAlex fields by DOI (batches of 50). Returns the number of items matched."""
    by_doi: dict[str, dict] = {}
    for item in items:
        doi = item.get("doi")
        # ',' separates filters and '|' separates values in OpenAlex filters.
        if doi and "," not in doi and "|" not in doi:
            by_doi.setdefault(doi, item)
    dois = list(by_doi)
    matched = 0
    for pos in range(0, len(dois), OPENALEX_BATCH):
        chunk = dois[pos:pos + OPENALEX_BATCH]
        params = {"filter": "doi:" + "|".join("https://doi.org/" + d for d in chunk),
                  "per-page": OPENALEX_PER_PAGE, "select": ENRICH_SELECT}
        try:
            data = api.get("openalex", OPENALEX_WORKS, params)
        except Exception as exc:
            errors.append(f"OpenAlex DOI lookup failed for {len(chunk)} items: {exc}")
            continue
        for work in data.get("results") or []:
            item = by_doi.get(wc.normalize_doi((work or {}).get("doi")))
            if item is None or item.get("openalex_id"):
                continue
            matched += 1
            item["openalex_id"] = short_id(work.get("id"))
            item["topic"] = (work.get("primary_topic") or {}).get("display_name")
            item["cited_by_count"] = work.get("cited_by_count")
            item["oa_url"] = (work.get("open_access") or {}).get("oa_url")
            if work.get("type"):
                item["type"] = work["type"]
            if not item.get("abstract"):
                abstract = wc.openalex_abstract(work.get("abstract_inverted_index"))
                if abstract:
                    item["abstract"] = abstract
                    item["abstract_source"] = "openalex"
    return matched


def discovery_query(keywords: list[str]) -> str:
    phrases = [" ".join(str(k).replace('"', " ").split()) for k in keywords]
    return " OR ".join(f'"{p}"' for p in phrases if p)


def matches_server(src: dict, servers: list[str]) -> bool:
    names = " ".join(str(src.get(k) or "") for k in ("display_name", "host_organization_name")).casefold()
    return any(s in names for s in servers)


def discovery_filter_reason(item: dict, work: dict, src: dict) -> str | None:
    """Why a discovery result is not worth screening (key of DISCOVERY_DROP_LABELS), or None."""
    title = (item.get("title") or "").strip()
    if JUNK_TITLE.match(title):
        return "junk_title"
    is_preprint_work = work.get("type") == "preprint"
    src_type = str(src.get("type") or "").lower()
    name = " ".join(str(src.get(k) or "") for k in ("display_name", "host_organization_name"))
    if not is_preprint_work and (src_type == "repository" or GENERIC_REPOSITORY_NAME.search(name)):
        return "generic_repository"
    if src_type != "journal" and not (src_type == "repository" and is_preprint_work):
        return "source_not_journal"
    if not item.get("abstract") and not item.get("doi"):
        return "no_abstract_or_doi"
    return None


def filtered_entry(item: dict, why: str) -> dict:
    return {"doi": item.get("doi"), "title": item.get("title"), "group": item.get("group"),
            "journal": item.get("journal"), "filter": "discovery",
            "reason": f"discovery filter ({why}): {DISCOVERY_DROP_LABELS[why]}"}


def topic_feed(api: rj.ApiClient, profile: dict, start: dt.date, end: dt.date, known_dois: set,
               known_titles: set, journal_issns: set, index: list[dict], excludes: list[str],
               errors: list[str], warnings: list[str], dropped: list[dict]) -> tuple[list[dict], dict]:
    """Keyword-free recall: one OpenAlex list call for new journal articles of the profile's
    papers.discovery.openalex_topics, most cited first. Returns (items, stats)."""
    ids: list[str] = []
    for raw in as_list(wc.get_path(profile, "papers.discovery.openalex_topics", [])):
        tid = (short_id(str(raw)) or "").strip().upper() if raw else ""
        if TOPIC_ID.match(tid):
            if tid not in ids:
                ids.append(tid)
        elif str(raw or "").strip():
            warnings.append(f"papers.discovery.openalex_topics: ignoring {raw!r} (expected an id like T10020)")
    stats: dict = {"topics": ids, "returned": 0, "available": None, "kept": 0, "filter": None}
    if not ids:
        return [], stats
    flt = (f"primary_topic.id:{'|'.join(ids)},from_publication_date:{start.isoformat()},"
           f"to_publication_date:{end.isoformat()},type:{TOPIC_TYPES},primary_location.source.type:journal")
    stats["filter"] = flt
    try:
        data = api.get("openalex", OPENALEX_WORKS, {"filter": flt, "sort": "cited_by_count:desc",
                                                    "per-page": TOPIC_PER_PAGE, "select": DISCOVERY_SELECT})
    except Exception as exc:
        errors.append(f"OpenAlex topic feed failed: {exc}")
        stats["error"] = str(exc)
        return [], stats
    stats["available"] = (data.get("meta") or {}).get("count")
    items: list[dict] = []
    for work in data.get("results") or []:
        if not isinstance(work, dict):
            continue
        stats["returned"] += 1
        src = (work.get("primary_location") or {}).get("source") or {}
        src_issns = {str(i).upper() for i in as_list(src.get("issn")) + [src.get("issn_l")] if i}
        if src_issns & journal_issns:
            continue  # listed journal: the Crossref channel is authoritative
        item = openalex_item(work, TOPIC_GROUP, False)
        item["source"] = "openalex-topic"
        reason = drop_reason(item["title"], openalex_type=item["type"])
        if reason:
            dropped.append({"doi": item["doi"], "title": item["title"], "group": TOPIC_GROUP,
                            "journal": item["journal"], "reason": reason})
            continue
        tkey = wc.norm_title(item["title"])
        if (item["doi"] and item["doi"] in known_dois) or (len(tkey) >= MIN_TITLE_KEY and tkey in known_titles):
            continue
        if not in_window(item["online_date"], start, end):
            continue
        score_item(item, index, excludes)
        if item["doi"]:
            known_dois.add(item["doi"])
        if len(tkey) >= MIN_TITLE_KEY:
            known_titles.add(tkey)
        items.append(item)
    stats["kept"] = len(items)
    return items, stats


def discover(api: rj.ApiClient, profile: dict, start: dt.date, end: dt.date,
             known_dois: set, known_titles: set, journal_issns: set, index: list[dict],
             excludes: list[str], errors: list[str], loose: bool = False,
             dropped: list[dict] | None = None) -> tuple[list[dict], dict]:
    """OpenAlex keyword search per core topic. Returns (items, stats). Unless `loose`, results
    failing discovery_filter_reason are appended to `dropped` and counted in stats["filtered"]."""
    disc_on = bool(wc.get_path(profile, "papers.discovery.enabled", True))
    pre_on = bool(wc.get_path(profile, "papers.preprints.enabled", True))
    servers = [str(s).strip().casefold() for s in as_list(wc.get_path(profile, "papers.preprints.servers", []))
               if str(s or "").strip()]
    stats: dict = {"searches": [], "returned": 0, "kept": 0, "filtered": {}}
    items: list[dict] = []
    seen: set = set()
    flt = (f"from_publication_date:{start.isoformat()},to_publication_date:{end.isoformat()},"
           f"type:{DISCOVERY_TYPES}")
    for topic in as_list(wc.get_path(profile, "topics.core", [])):
        if not isinstance(topic, dict):
            continue
        keywords = [str(k) for k in as_list(topic.get("keywords")) if str(k or "").strip()]
        if not keywords:
            continue
        name = str(topic.get("name") or "").strip()
        query = discovery_query(keywords)
        entry = {"topic": name, "query": query, "available": None, "returned": 0, "kept": 0}
        stats["searches"].append(entry)
        try:
            data = api.get("openalex", OPENALEX_WORKS, {"search": query, "filter": flt,
                                                        "per-page": DISCOVERY_PER_PAGE,
                                                        "select": DISCOVERY_SELECT})
        except Exception as exc:
            errors.append(f"OpenAlex discovery search failed for topic {name!r}: {exc}")
            entry["error"] = str(exc)
            continue
        entry["available"] = (data.get("meta") or {}).get("count")
        for work in data.get("results") or []:
            if not isinstance(work, dict):
                continue
            entry["returned"] += 1
            wid = work.get("id")
            if wid in seen:
                continue
            seen.add(wid)
            stats["returned"] += 1
            src = (work.get("primary_location") or {}).get("source") or {}
            is_pre = work.get("type") == "preprint" or src.get("type") == "repository"
            if is_pre and (not pre_on or (servers and not matches_server(src, servers))):
                continue
            if not is_pre and not disc_on:
                continue
            src_issns = {str(i).upper() for i in as_list(src.get("issn")) + [src.get("issn_l")] if i}
            if src_issns & journal_issns:
                continue  # listed journal: the Crossref channel is authoritative
            item = openalex_item(work, PREPRINT_GROUP if is_pre else DISCOVERY_GROUP, is_pre)
            if drop_reason(item["title"], openalex_type=item["type"]):
                continue
            tkey = wc.norm_title(item["title"])
            if (item["doi"] and item["doi"] in known_dois) or (len(tkey) >= MIN_TITLE_KEY and tkey in known_titles):
                continue
            if not in_window(item["online_date"], start, end):
                continue
            if not loose:
                why = discovery_filter_reason(item, work, src)
                if why:
                    stats["filtered"][why] = stats["filtered"].get(why, 0) + 1
                    if dropped is not None:
                        dropped.append(filtered_entry(item, why))
                    continue
            score_item(item, index, excludes)
            if item["score"] <= 0:
                continue
            if item["doi"]:
                known_dois.add(item["doi"])
            if len(tkey) >= MIN_TITLE_KEY:
                known_titles.add(tkey)
            items.append(item)
            entry["kept"] += 1
    stats["kept"] = len(items)
    return items, stats


# ---------------------------------------------------------------------------
# Ordering and the screening file
# ---------------------------------------------------------------------------

def allocate(counts: list[int], budget: int) -> list[int]:
    """Split a line budget across buckets in proportion to their sizes (largest remainder)."""
    total = sum(counts)
    if total <= budget:
        return list(counts)
    raw = [c * budget / total for c in counts]
    alloc = [min(c, int(r)) for c, r in zip(counts, raw)]
    left = budget - sum(alloc)
    for i in sorted(range(len(counts)), key=lambda k: raw[k] - int(raw[k]), reverse=True):
        if left <= 0:
            break
        if alloc[i] < counts[i]:
            alloc[i] += 1
            left -= 1
    return alloc


def _date_key(item: dict) -> int:
    try:
        date = wc.parse_date(item.get("online_date"))
    except ValueError:
        date = None
    return -(date.toordinal() if date else 0)


def order_items(items: list[dict], group_names: list[str], journal_rank: dict) -> list[dict]:
    """Screening order, used for the ids: per group, scored items by score, then score-0
    items by journal and date; previously reported and excluded items last."""
    gpos = {g: i for i, g in enumerate(group_names)}

    def jrank(item: dict) -> int:
        return journal_rank.get((item["group"], item.get("journal")), 10 ** 6)

    ordered: list[dict] = []
    for group in group_names:
        active = [i for i in items if i["group"] == group
                  and not i["previously_reported"] and not i["excluded"]]
        scored = sorted((i for i in active if i["score"] > 0),
                        key=lambda i: (-i["score"], _date_key(i), jrank(i), i.get("title") or ""))
        zero = sorted((i for i in active if i["score"] <= 0),
                      key=lambda i: (jrank(i), _date_key(i), i.get("title") or ""))
        ordered.extend(scored + zero)
    rest = sorted((i for i in items if i["previously_reported"] or i["excluded"]),
                  key=lambda i: (gpos.get(i["group"], 99), -i["score"], _date_key(i)))
    ordered.extend(rest)
    for n, item in enumerate(ordered, 1):
        item["id"] = f"P{n:03d}"
    return ordered


def _type_tag(item: dict) -> str:
    kind = item.get("type")
    return f" · {kind}" if kind and kind not in PLAIN_TYPES else ""


def scored_lines(item: dict) -> list[str]:
    head = (f"- {item['id']} · score {item['score']} · {item.get('journal') or '?'} · "
            f"{item.get('online_date') or '?'}{_type_tag(item)} · {item.get('title')}")
    detail = "  kw: " + (", ".join(item["matched_keywords"]) or "-")
    if item["matched_members"]:
        detail += " · members: " + ", ".join(item["matched_members"])
    abstract = wc.truncate(item.get("abstract"), ABSTRACT_CHARS)
    return [head, detail, "  " + (abstract or "(no abstract)")]


def scored_short_line(item: dict) -> str:
    return (f"- {item['id']} · score {item['score']} · {item.get('journal') or '?'} · "
            f"{item.get('online_date') or '?'}{_type_tag(item)} · {item.get('title')} · kw: "
            + (", ".join(item["matched_keywords"]) or "-"))


def title_line(item: dict, with_journal: bool = True) -> str:
    journal = f"{item.get('journal') or '?'} · " if with_journal else ""
    return (f"- {item['id']} · {journal}{item.get('online_date') or '?'}"
            f"{_type_tag(item)} · {item.get('title')}")


def topic_section(g_items: list[dict]) -> list[str]:
    """"Topic feed" section: scored items first (score, then citations), then the rest by
    citations; at most TOPIC_LINES lines."""
    if not g_items:
        return []
    ranked = sorted(g_items, key=lambda i: (i["score"] <= 0, -i["score"], -(i.get("cited_by_count") or 0),
                                            i.get("title") or ""))
    scored = sum(1 for i in g_items if i["score"] > 0)
    lines = ["", f"## Topic feed: {len(g_items)} new journal papers in the profile's OpenAlex topics, "
                 f"{scored} with score > 0", "",
             "Keyword-free recall, most cited first within the same score; the date is the OpenAlex "
             "publication date. Details are in papers.json by id.", ""]
    for item in ranked[:TOPIC_LINES]:
        lines.append(f"- {item['id']} · score {item['score']} · {item.get('journal') or '?'} · "
                     f"{item.get('online_date') or '?'} · {item.get('title')}")
    if len(ranked) > TOPIC_LINES:
        lines.append(f"- ... {len(ranked) - TOPIC_LINES} more in papers.json (source openalex-topic)")
    return lines


def render_screening(doc: dict, group_metas: list[dict], journal_rank: dict, max_titles: int,
                     caps: dict) -> str:
    """caps: section name -> cap (journal groups, Discovery, Preprints)."""
    window, stats, items = doc["window"], doc["stats"], doc["items"]
    active = [i for i in items if not i["previously_reported"] and not i["excluded"]]
    scored_n = sum(1 for i in active if i["score"] > 0)
    prev = [i for i in items if i["previously_reported"]]
    excl = [i for i in items if i["excluded"] and not i["previously_reported"]]
    n_filtered = sum(1 for d in doc.get("dropped") or [] if d.get("filter") == "discovery")
    n_notices = len(doc.get("dropped") or []) - n_filtered
    scored_only = {(js["group"], js["name"]) for js in stats["journals"] if js.get("scored_only")}
    lines = [
        f"# Papers screening | {window['start']} to {window['end']}",
        "",
        f"{len(items)} items in the window · {scored_n} with score > 0 · {len(prev)} previously "
        f"reported · {len(excl)} excluded · {n_notices} dropped (corrections, "
        f"notices, front matter)"
        + (f" · {n_filtered} discovery results filtered" if n_filtered else "")
        + f" · generated {doc['generated_at']}",
        "Date = online publication date when deposited, else DOI registration date (Elsevier, "
        "Cell Press). Score = core keyword 3, team member 2, adjacent 1; doubled in the title. "
        "Full records (authors, DOI, URL, full abstract) are in papers.json by id.",
        "",
        "## Counts in the window",
    ]
    for meta in group_metas:
        parts = []
        for js in stats["journals"]:
            if js["group"] != meta["name"]:
                continue
            text = f"{js['name']} {js['in_window']}"
            if js["errors"]:
                text += " (ERROR)"
            parts.append(text)
        cap = f" (cap {meta['cap']})" if meta.get("cap") else ""
        lines.append(f"- {meta['name']}{cap}: " + (" · ".join(parts) or "no journals"))
    disc = stats.get("discovery") or {}
    if disc.get("enabled"):
        n_disc = sum(1 for i in items if i["group"] == DISCOVERY_GROUP)
        n_pre = sum(1 for i in items if i["group"] == PREPRINT_GROUP)
        lines.append(f"- Discovery: {n_disc} · Preprints: {n_pre} (kept from {disc.get('returned', 0)} "
                     f"search results, {len(disc.get('searches') or [])} searches)")
    else:
        lines.append("- Discovery: off")
    topics = stats.get("topic_feed") or {}
    if topics.get("topics"):
        lines.append(f"- Topic feed: {sum(1 for i in items if i['group'] == TOPIC_GROUP)} new items "
                     f"({len(topics['topics'])} topics, {topics.get('returned', 0)} results)")
    if doc["errors"]:
        lines += ["", "## Errors"] + [f"- {e}" for e in doc["errors"]]
    if doc.get("warnings"):
        lines += ["", "## Warnings"] + [f"- {w}" for w in doc["warnings"]]

    # Score-0 title budget: proportional per (group, journal).
    group_names = [m["name"] for m in group_metas] + [DISCOVERY_GROUP, PREPRINT_GROUP, TOPIC_GROUP]
    zero_buckets: dict = {}
    for item in active:
        if item["score"] <= 0 and item["group"] != TOPIC_GROUP:
            zero_buckets.setdefault((item["group"], item.get("journal")), []).append(item)
    keys = sorted(zero_buckets, key=lambda k: (group_names.index(k[0]) if k[0] in group_names else 99,
                                               journal_rank.get(k, 10 ** 6)))
    listed = [k for k in keys if k not in scored_only]
    quota = dict(zip(listed, allocate([len(zero_buckets[k]) for k in listed], max(0, max_titles))))

    for group in group_names:
        g_items = [i for i in active if i["group"] == group]
        if group == TOPIC_GROUP:
            lines += topic_section(g_items)
            continue
        if not g_items and group in (DISCOVERY_GROUP, PREPRINT_GROUP):
            continue
        scored = [i for i in g_items if i["score"] > 0]
        zero = [i for i in g_items if i["score"] <= 0]
        cap = caps.get(group)
        cap_text = f" (cap {cap})" if cap else ""
        lines += ["", f"## {group}{cap_text}: {len(scored)} with score > 0, {len(zero)} with score 0", ""]
        full_n = max(FULL_DETAIL_MIN, 4 * cap) if isinstance(cap, int) and cap > 0 else FULL_DETAIL_MIN
        for item in scored[:full_n]:
            lines += scored_lines(item)
        if len(scored) > full_n:
            lines += ["", "Further items with score > 0 (abstracts in papers.json):", ""]
            lines += [scored_short_line(i) for i in scored[full_n:]]
        if not scored:
            lines.append("No items with score > 0.")
        if zero:
            lines += ["", "### Other titles in the window (score 0)"]
            omitted = 0
            for key in keys:
                if key[0] != group:
                    continue
                bucket = zero_buckets[key]
                if key in scored_only:
                    lines += ["", f"**{key[1] or '?'} ({len(bucket)})**",
                              f"- {len(bucket)} titles with no keyword match omitted (scored_only)"]
                    continue
                shown = quota.get(key, 0)
                label = f"{key[1] or '?'} ({len(bucket)}" + (f", {shown} shown)" if shown < len(bucket) else ")")
                lines += ["", f"**{label}**"] + [title_line(i, with_journal=False) for i in bucket[:shown]]
                omitted += len(bucket) - shown
            if omitted:
                lines.append(f"- ... {omitted} more score-0 titles not shown (--max-titles {max_titles}); "
                             "they are in papers.json")

    lines += ["", f"## Previously reported ({len(prev)})", ""]
    lines += [title_line(i) + f" · score {i['score']}" for i in prev] or ["None."]
    lines += ["", f"## Excluded by exclude_keywords ({len(excl)})", ""]
    lines += [title_line(i) + f" · score {i['score']}" for i in excl] or ["None."]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch, enrich and score the papers of the window.")
    wc.add_common_args(parser)
    parser.add_argument("--no-discovery", action="store_true",
                        help="Skip the OpenAlex keyword search (discovery and preprints)")
    parser.add_argument("--loose-discovery", action="store_true",
                        help="Turn the discovery filter off (keep non-journal sources, records "
                             "without abstract and DOI, generic repositories, junk titles)")
    parser.add_argument("--max-titles", type=int, default=400,
                        help="Maximum number of score-0 titles listed in papers_screening.md (default 400)")
    return parser


def run(args: Any) -> int:
    t0 = time.monotonic()
    workspace = wc.workspace_dir(args.workspace)
    profile = wc.load_profile(workspace, args.profile)
    window = win.compute_window(args, profile)
    start, end = dt.date.fromisoformat(window["start"]), dt.date.fromisoformat(window["end"])
    if args.run_dir:
        run_dir = Path(args.run_dir).expanduser().resolve()
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir = wc.ensure_run_dir(workspace, window["run_id"])

    errors: list[str] = []
    warnings: list[str] = []
    group_metas, journals = profile_groups(profile, warnings)
    index = keyword_index(profile)
    if not index:
        warnings.append("The profile has no topic keywords; every item scores 0")
    excludes = [str(k) for k in as_list(wc.get_path(profile, "topics.exclude_keywords", [])) if str(k or "").strip()]
    api = rj.ApiClient(workspace, profile)

    # 1. Journals (Crossref)
    journal_stats: list[dict] = []
    items: list[dict] = []
    dropped: list[dict] = []
    seen_dois: set = set()
    for journal in journals:
        stat, kept, notices = fetch_journal(api, journal, start, end, errors, warnings)
        journal_stats.append(stat)
        dropped.extend(notices)
        for item in kept:
            if item["doi"] in seen_dois:
                continue  # same DOI under two profile entries: keep the first
            seen_dois.add(item["doi"])
            items.append(item)

    # 2. Enrichment (OpenAlex by DOI), then drop what only the OpenAlex type identifies.
    enriched = enrich(api, items, errors) if items else 0
    kept_items = []
    for item in items:
        reason = drop_reason(item["title"], openalex_type=item.get("type"))
        if reason:
            dropped.append({"doi": item["doi"], "title": item["title"], "group": item["group"],
                            "journal": item["journal"], "reason": reason})
        else:
            kept_items.append(item)
    items = kept_items

    # 3. Discovery (OpenAlex search)
    disc_on = bool(wc.get_path(profile, "papers.discovery.enabled", True))
    pre_on = bool(wc.get_path(profile, "papers.preprints.enabled", True))
    discovery_stats: dict = {"enabled": False}
    topic_stats: dict = {"topics": []}
    discovery_dropped: list[dict] = []
    known_dois = {i["doi"] for i in items if i["doi"]}
    known_titles = {k for k in (wc.norm_title(i["title"]) for i in items) if len(k) >= MIN_TITLE_KEY}
    journal_issns = {i for j in journals for i in j["issns"]}
    journal_issns |= {s["issn_used"] for s in journal_stats if s.get("issn_used")}
    if not args.no_discovery and (disc_on or pre_on):
        found, discovery_stats = discover(api, profile, start, end, known_dois, known_titles,
                                          journal_issns, index, excludes, errors,
                                          loose=args.loose_discovery, dropped=discovery_dropped)
        discovery_stats["enabled"] = True
        items.extend(found)
    if not args.no_discovery and disc_on:
        found, topic_stats = topic_feed(api, profile, start, end, known_dois, known_titles,
                                        journal_issns, index, excludes, errors, warnings, dropped)
        items.extend(found)
    n_notices = len(dropped)
    dropped.extend(discovery_dropped)
    discovery_dropped_counts = dict(discovery_stats.get("filtered") or {})

    # 4. Score, ledger, order
    reported_dois, reported_titles = load_reported(workspace, window["run_id"], warnings)
    for item in items:
        if item["source"] == "crossref":
            score_item(item, index, excludes)
        tkey = wc.norm_title(item["title"])
        item["previously_reported"] = bool(
            (item["doi"] and item["doi"] in reported_dois)
            or (len(tkey) >= MIN_TITLE_KEY and tkey in reported_titles))
    for stat in journal_stats:
        stat["in_window"] = sum(1 for i in items if i["source"] == "crossref"
                                and i["group"] == stat["group"] and i["journal"] == stat["name"])
        stat["dropped_notices"] = sum(1 for d in dropped
                                      if d["group"] == stat["group"] and d["journal"] == stat["name"])
    journal_rank = {(j["group"], j["name"]): n for n, j in enumerate(journals)}
    group_names = [m["name"] for m in group_metas] + [DISCOVERY_GROUP, PREPRINT_GROUP, TOPIC_GROUP]
    for stat in journal_stats:
        if stat.get("scored_only"):
            stat["scored_only_omitted"] = sum(
                1 for i in items if i["source"] == "crossref" and i["group"] == stat["group"]
                and i["journal"] == stat["name"] and i["score"] <= 0
                and not i["previously_reported"] and not i["excluded"])
    items = order_items(items, group_names, journal_rank)

    runtime = round(time.monotonic() - t0, 1)
    doc = {
        "window": window,
        "generated_at": wc.now_iso(),
        "stats": {
            "journals": journal_stats,
            "discovery_found": sum(1 for i in items if i["source"] == "openalex-discovery"),
            "topic_found": sum(1 for i in items if i["source"] == "openalex-topic"),
            "total_in_window": len(items),
            "discovery": discovery_stats,
            "discovery_dropped": discovery_dropped_counts,
            "loose_discovery": bool(args.loose_discovery),
            "topic_feed": topic_stats,
            "scored_only_omitted": sum(s["scored_only_omitted"] for s in journal_stats),
            "enriched_by_openalex": enriched,
            "abstracts": {"crossref": sum(1 for i in items if i["abstract_source"] == "crossref"),
                          "openalex": sum(1 for i in items if i["abstract_source"] == "openalex"),
                          "missing": sum(1 for i in items if not i["abstract"])},
            "dropped_notices": n_notices,
            "http": api.stats(),
            "runtime_s": runtime,
        },
        "errors": errors,
        "warnings": warnings,
        "dropped": dropped,
        "items": items,
    }
    json_path = run_dir / "papers.json"
    md_path = run_dir / "papers_screening.md"
    wc.write_json(json_path, doc)
    caps = {m["name"]: m.get("cap") for m in group_metas}
    caps[DISCOVERY_GROUP] = wc.get_path(profile, "papers.discovery.cap")
    caps[PREPRINT_GROUP] = wc.get_path(profile, "papers.preprints.cap")
    screening = render_screening(doc, group_metas, journal_rank, args.max_titles, caps)
    md_path.write_text(screening, encoding="utf-8")

    # Summary
    print(f"Papers {window['label']} ({window['mode']})")
    for meta in group_metas:
        parts = [f"{s['name']} {s['in_window']}" + (" (ERROR)" if s["errors"] else "")
                 for s in journal_stats if s["group"] == meta["name"]]
        print(f"  {meta['name']}: " + (" · ".join(parts) or "no journals"))
    if discovery_stats.get("enabled"):
        print(f"  Discovery: {doc['stats']['discovery_found']} kept "
              f"({sum(1 for i in items if i['is_preprint'])} preprints) from "
              f"{discovery_stats.get('returned', 0)} results of {len(discovery_stats.get('searches') or [])} searches")
    else:
        print("  Discovery: off")
    scored = sum(1 for i in items if i["score"] > 0 and not i["previously_reported"] and not i["excluded"])
    abstracts = doc["stats"]["abstracts"]
    if topic_stats.get("topics"):
        print(f"  Topic feed: {doc['stats']['topic_found']} new items from {topic_stats.get('returned', 0)} "
              f"results ({len(topic_stats['topics'])} topics)")
    if discovery_dropped_counts:
        print("  Discovery filter dropped: " + ", ".join(f"{k} {v}" for k, v in sorted(discovery_dropped_counts.items())))
    if doc["stats"]["scored_only_omitted"]:
        print(f"  scored_only: {doc['stats']['scored_only_omitted']} score-0 titles omitted from the screening file")
    print(f"  In window: {len(items)} items, {scored} with score > 0, "
          f"{sum(1 for i in items if i['previously_reported'])} previously reported, "
          f"{sum(1 for i in items if i['excluded'])} excluded; {n_notices} dropped "
          "(corrections, notices, front matter)")
    print(f"  Abstracts: crossref {abstracts['crossref']}, openalex {abstracts['openalex']}, "
          f"missing {abstracts['missing']}")
    print(f"  HTTP calls: {api.summary()}")
    print(f"  Runtime: {runtime} s")
    print(f"  Wrote {json_path}")
    print(f"  Wrote {md_path}")
    for warning in warnings:
        print(f"  Warning: {warning}")
    for error in errors:
        wc.eprint(f"Error: {error}")
    return wc.EXIT_PARTIAL if errors else wc.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
