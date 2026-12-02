#!/usr/bin/env python3
"""Check profile.yaml against the schema (DESIGN.md section 5).

Errors (exit code 2): missing schema_version / topics.core / papers.groups, a core topic
without keywords, caps that are not positive whole numbers, an invalid brief.window or
brief.week_starts, malformed ISSN, ORCID or OpenAlex author ids, URLs that do not start
with http(s), and delivery by gmail/smtp without a valid recipient.
Also checked (DESIGN.md 10.2, 10.10): reader.identity.works (DOIs), journals[].scored_only,
papers.discovery.openalex_topics (T123), brief.verification (strict | standard),
brief.translate_labels, brief.second_language, delivery.method webhook, delivery.body (full | glance),
delivery.attach_references, delivery.webhook.kind, and the whole `opportunities` block.
Schedule block (DESIGN.md 10.12): schedule.cadence (daily | weekly | biweekly | monthly),
schedule.day (weekday; monthly: 1-28 or "first <weekday>"), schedule.time (HH:MM) and
schedule.timezone; unknown keys inside `schedule` warn.
Warnings: journals without ISSN, more than 40 journals, keywords of three characters or
fewer, more than 60 topic keywords in total, citations_of_my_work without an identity or
identity.works, a high-volume (mega-journal) listed without scored_only, and delivery by
webhook without webhook.kind, and brief.window set to a window that disagrees with
schedule.cadence (window_cadence_mismatch; daily -> last_n_days, weekly -> previous_week,
biweekly -> previous_two_weeks, monthly -> previous_month).

Every problem names its YAML path (list indexes start at 0), e.g.
papers.groups[1].journals[3].issn[0].
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from email.utils import parseaddr
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

ISSN = re.compile(r"^\d{4}-\d{3}[\dXx]$")
ORCID = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
OPENALEX_AUTHOR = re.compile(r"^A\d+$")
LANGUAGE_TAG = re.compile(r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*$")
OPENALEX_TOPIC = re.compile(r"^T\d+$")
URL = re.compile(r"^https?://\S+$", re.I)
EMAIL = re.compile(r"^[^@\s<>(),;:\"]+@[^@\s<>(),;:\"]+\.[^@\s<>(),;:\"]+$")

MAX_JOURNALS = 40
MAX_KEYWORDS = 60
SHORT_KEYWORD = 3
KNOWN_TOP_LEVEL = ("schema_version", "reader", "audience", "topics", "papers", "watch", "people",
                   "conferences", "funding", "policy", "opportunities", "brief", "delivery", "services",
                   "schedule")
DELIVERY_METHODS = ("auto", "gmail", "smtp", "webhook", "file")
DELIVERY_BODIES = ("full", "glance")
WEBHOOK_KINDS = ("slack", "discord", "teams", "feishu", "wecom", "generic")
VERIFICATION_MODES = ("strict", "standard")
OPPORTUNITY_KINDS = ("fellowships", "internships", "jobs", "awards", "summer_schools")
# High-volume journals: ISSN -> name (DESIGN.md 10.2). They should be listed with scored_only: true.
MEGA_JOURNALS = {
    "2041-1723": "Nature Communications", "0027-8424": "PNAS", "2045-2322": "Scientific Reports",
    "1932-6203": "PLOS ONE", "2375-2548": "Science Advances", "2589-0042": "iScience",
    "2405-8440": "Heliyon", "2071-1050": "Sustainability", "1996-1073": "Energies",
    "1660-4601": "IJERPH", "2076-3417": "Applied Sciences",
}
DELIVERY_FORMATS = ("html", "text")
AUDIENCE_TYPES = ("individual", "team")
CADENCES = ("daily", "weekly", "biweekly", "monthly")
SCHEDULE_KEYS = ("cadence", "day", "time", "timezone")
TIME_OF_DAY = re.compile(r"^(\d{2}):(\d{2})$")


class Report:
    def __init__(self) -> None:
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def error(self, path: str, code: str, message: str) -> None:
        self.errors.append({"path": path, "code": code, "message": message})

    def warn(self, path: str, code: str, message: str) -> None:
        self.warnings.append({"path": path, "code": code, "message": message})


# ---------------------------------------------------------------------------
# Small checks
# ---------------------------------------------------------------------------

def _kind(value: Any) -> str:
    if isinstance(value, bool):
        return "true/false"
    if isinstance(value, (int, float)):
        return "a number"
    return {dict: "a mapping", list: "a list", str: "text"}.get(type(value), type(value).__name__)


def _text(parent: Any, key: str) -> str:
    value = parent.get(key) if isinstance(parent, dict) else None
    return "" if value is None else str(value).strip()


def _mapping(r: Report, parent: Any, key: str, path: str) -> dict | None:
    if not isinstance(parent, dict) or parent.get(key) is None:
        return None
    value = parent[key]
    if not isinstance(value, dict):
        r.error(path, "wrong_type", f"must be a mapping of keys and values, got {_kind(value)}")
        return None
    return value


def _list(r: Report, parent: Any, key: str, path: str, example: str = "") -> list | None:
    if not isinstance(parent, dict) or parent.get(key) is None:
        return None
    value = parent[key]
    if not isinstance(value, list):
        hint = f" such as {example}" if example else ""
        r.error(path, "wrong_type", f"must be a list{hint}, got {_kind(value)}")
        return None
    return value


def _whole_number(r: Report, parent: Any, key: str, path: str, code: str = "non_positive_cap",
                  allow_zero: bool = False) -> None:
    if not isinstance(parent, dict) or parent.get(key) is None:
        return
    value = parent[key]
    ok = isinstance(value, int) and not isinstance(value, bool) and (value >= 0 if allow_zero else value > 0)
    if not ok:
        what = "zero or a positive whole number" if allow_zero else "a positive whole number"
        r.error(path, code, f"must be {what}, got {value!r}")


def _boolean(r: Report, parent: Any, key: str, path: str) -> None:
    if isinstance(parent, dict) and parent.get(key) is not None and not isinstance(parent[key], bool):
        r.error(path, "wrong_type", f"must be true or false, got {_kind(parent[key])} {parent[key]!r}")


def _choice(r: Report, parent: Any, key: str, path: str, allowed: tuple, code: str) -> str | None:
    """Validate an enumerated text value; returns the lower-case value when valid."""
    value = parent.get(key) if isinstance(parent, dict) else None
    if value is None:
        return None
    if not isinstance(value, str) or value.strip().lower() not in allowed:
        r.error(path, code, f"must be one of {', '.join(allowed)}; got {value!r}")
        return None
    return value.strip().lower()


def _url(r: Report, parent: Any, key: str, path: str, required: bool = False) -> None:
    value = parent.get(key) if isinstance(parent, dict) else None
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            r.error(path, "missing_url", "a web address (https://...) is required")
        return
    if not isinstance(value, str) or not URL.match(value.strip()):
        r.error(path, "bad_url", f"{value!r} must start with http:// or https://")


def issn_checksum_ok(issn: str) -> bool:
    digits = issn.replace("-", "").upper()
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1)))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


def orcid_checksum_ok(orcid: str) -> bool:
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    check = (12 - total % 11) % 11
    return digits[-1] == ("X" if check == 10 else str(check))


def _issn(r: Report, value: Any, path: str, journal: str) -> None:
    if not isinstance(value, str) or not ISSN.match(value.strip()):
        r.error(path, "bad_issn", f"{value!r} ({journal}) is not an ISSN; the form is 1234-567X "
                                  "(four digits, a hyphen, three digits and a digit or X)")
    elif not issn_checksum_ok(value.strip()):
        r.warn(path, "issn_checksum", f"{value.strip()} ({journal}) fails the ISSN check digit; probably a typo")


def _email_ok(value: Any) -> bool:
    return isinstance(value, str) and bool(EMAIL.match(parseaddr(value.strip())[1]))


def _keywords(r: Report, parent: Any, key: str, path: str) -> list[str]:
    """Valid keywords of a list; also warns about short ones."""
    values = _list(r, parent, key, path, example='["methane", "wetlands"]')
    good: list[str] = []
    for i, kw in enumerate(values or []):
        kp = f"{path}[{i}]"
        if not isinstance(kw, str) or not kw.strip():
            r.error(kp, "bad_keyword", f"each keyword must be non-empty text (quote numbers), got {kw!r}")
            continue
        good.append(kw)
        if len(kw.strip()) <= SHORT_KEYWORD:
            r.warn(kp, "short_keyword", f"{kw!r} has three characters or fewer and may match unrelated "
                                        "text; use a more specific phrase")
    return good


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

def _author_ids(r: Report, raw: Any, path: str) -> list[str]:
    """OpenAlex author ids: one id, or several (a YAML list, or separated by commas) when OpenAlex
    has split the reader into more than one author record."""
    if raw is None or raw == "":
        return []
    if isinstance(raw, list):
        values = [str(v).strip() for v in raw if v is not None and str(v).strip()]
    elif isinstance(raw, (str, int)):
        values = [v for v in re.split(r"[,\s|]+", str(raw)) if v]
    else:
        r.error(path, "wrong_type", f"must be an OpenAlex author id or a list of them, got {_kind(raw)}")
        return []
    ids = []
    for value in values:
        if OPENALEX_AUTHOR.match(value):
            ids.append(value)
        else:
            r.error(path, "bad_openalex_author_id",
                    f"{value!r} is not an OpenAlex author id; write A followed by digits, e.g. A5023888391, "
                    "without https://openalex.org/ (several ids: a list, or separated by commas)")
    return ids


def _check_reader(r: Report, profile: dict) -> tuple[bool, bool]:
    """Checks reader.identity; returns (an ORCID or OpenAlex author id is set, valid works DOIs are set)."""
    reader = _mapping(r, profile, "reader", "reader")
    identity = _mapping(r, reader, "identity", "reader.identity") if reader else None
    orcid = _text(identity, "orcid")
    if orcid:
        if not ORCID.match(orcid):
            r.error("reader.identity.orcid", "bad_orcid",
                    f"{orcid!r} is not an ORCID iD; write the 16-digit form, e.g. 0000-0002-1825-0097, "
                    "without https://orcid.org/")
        elif not orcid_checksum_ok(orcid):
            r.warn("reader.identity.orcid", "orcid_checksum", f"{orcid} fails the ORCID check digit; probably a typo")
    authors = _author_ids(r, identity.get("openalex_author_id") if isinstance(identity, dict) else None,
                          "reader.identity.openalex_author_id")
    for key in ("google_scholar_url", "homepage"):
        _url(r, identity, key, f"reader.identity.{key}")
    works = 0
    for i, doi in enumerate(_list(r, identity, "works", "reader.identity.works",
                                  example='["10.1029/2026GL000001"]') or []):
        if not isinstance(doi, str) or not wc.normalize_doi(doi):
            r.error(f"reader.identity.works[{i}]", "bad_doi",
                    f"{doi!r} is not a DOI; write it like 10.1029/2026GL000001")
        else:
            works += 1
    return bool(orcid or authors), works > 0


def _check_audience(r: Report, profile: dict) -> int:
    audience = _mapping(r, profile, "audience", "audience")
    if not audience:
        return 0
    kind = audience.get("type")
    if kind is not None and (not isinstance(kind, str) or kind.lower() not in AUDIENCE_TYPES):
        r.error("audience.type", "bad_audience_type", f"must be individual or team, got {kind!r}")
    count = 0
    for i, member in enumerate(_list(r, audience, "members", "audience.members") or []):
        path = f"audience.members[{i}]"
        if not isinstance(member, dict):
            r.error(path, "wrong_type", f"each member must be a mapping with name, focus and keywords, got {_kind(member)}")
            continue
        count += len(_keywords(r, member, "keywords", f"{path}.keywords"))
    return count


def _check_topics(r: Report, profile: dict) -> int:
    topics = _mapping(r, profile, "topics", "topics")
    raw_core = topics.get("core") if topics else None
    if raw_core is None or raw_core == []:
        r.error("topics.core", "missing_core_topics", "at least one core topic with keywords is required")
    count = 0
    for group in ("core", "adjacent"):
        for i, topic in enumerate(_list(r, topics, group, f"topics.{group}") or []):
            path = f"topics.{group}[{i}]"
            if not isinstance(topic, dict):
                r.error(path, "wrong_type", f"each topic must be a mapping with name and keywords, got {_kind(topic)}")
                continue
            name = _text(topic, "name")
            if not name:
                r.warn(f"{path}.name", "topic_without_name", "the topic has no name")
            raw = topic.get("keywords")
            if raw is None or raw == [] or raw == "":
                if group == "core":
                    r.error(f"{path}.keywords", "core_topic_without_keywords",
                            f"core topic {name or i!r} has no keywords; add at least one")
                else:
                    r.warn(f"{path}.keywords", "adjacent_topic_without_keywords",
                           f"adjacent topic {name or i!r} has no keywords, so it has no effect")
                continue
            count += len(_keywords(r, topic, "keywords", f"{path}.keywords"))
    if topics:
        _keywords(r, topics, "exclude_keywords", "topics.exclude_keywords")
    return count


def _check_papers(r: Report, profile: dict) -> None:
    papers = _mapping(r, profile, "papers", "papers")
    raw_groups = papers.get("groups") if papers else None
    if raw_groups is None or raw_groups == []:
        r.error("papers.groups", "missing_paper_groups",
                "at least one journal group is required (each group becomes one section of the brief)")
    journals_total = 0
    for gi, group in enumerate(_list(r, papers, "groups", "papers.groups") or []):
        gpath = f"papers.groups[{gi}]"
        if not isinstance(group, dict):
            r.error(gpath, "wrong_type", f"each group must be a mapping with name, cap and journals, got {_kind(group)}")
            continue
        gname = _text(group, "name")
        if not gname:
            r.warn(f"{gpath}.name", "group_without_name", "the group has no name (it becomes a section heading)")
        _whole_number(r, group, "cap", f"{gpath}.cap")
        journals = _list(r, group, "journals", f"{gpath}.journals")
        if not group.get("journals"):
            r.warn(f"{gpath}.journals", "group_without_journals", f"group {gname or gi!r} lists no journals")
        for ji, journal in enumerate(journals or []):
            jpath = f"{gpath}.journals[{ji}]"
            if isinstance(journal, str):
                jname, issn = journal.strip(), None
            elif isinstance(journal, dict):
                jname, issn = _text(journal, "name"), journal.get("issn")
            else:
                r.error(jpath, "wrong_type", f"each journal must be a mapping with name and issn, got {_kind(journal)}")
                continue
            journals_total += 1
            label = jname or f"journal {ji}"
            scored_only = isinstance(journal, dict) and journal.get("scored_only") is True
            if isinstance(journal, dict):
                _boolean(r, journal, "scored_only", f"{jpath}.scored_only")
            if not jname:
                r.warn(f"{jpath}.name", "journal_without_name", "the journal has no name")
            if issn is None or issn == "" or issn == []:
                r.warn(f"{jpath}.issn", "journal_without_issn",
                       f"{label} has no ISSN, so fetch_papers.py must look it up by name on every run; "
                       "run resolve_journals.py once and paste the ISSN")
            elif isinstance(issn, list):
                for k, value in enumerate(issn):
                    _issn(r, value, f"{jpath}.issn[{k}]", label)
            else:
                _issn(r, issn, f"{jpath}.issn", label)
            issns = [str(v).strip() for v in (issn if isinstance(issn, list) else [issn]) if v]
            mega = any(v in MEGA_JOURNALS for v in issns)
            if mega and not scored_only:
                r.warn(jpath, "high_volume_journal",
                       f"{label} is a high-volume journal; consider scored_only: true so the "
                       "screening file lists only keyword-matched titles")
    if journals_total > MAX_JOURNALS:
        r.warn("papers.groups", "too_many_journals",
               f"{journals_total} journals in total (more than {MAX_JOURNALS}); every journal costs two "
               "Crossref queries per run, so runs become slow")
    preprints = _mapping(r, papers, "preprints", "papers.preprints") if papers else None
    _whole_number(r, preprints, "cap", "papers.preprints.cap")
    for i, server in enumerate(_list(r, preprints, "servers", "papers.preprints.servers") or []):
        if not isinstance(server, str) or not server.strip():
            r.error(f"papers.preprints.servers[{i}]", "wrong_type", f"must be a server name such as arXiv, got {server!r}")
    discovery = _mapping(r, papers, "discovery", "papers.discovery") if papers else None
    _whole_number(r, discovery, "cap", "papers.discovery.cap")
    for i, topic in enumerate(_list(r, discovery, "openalex_topics", "papers.discovery.openalex_topics",
                                    example='["T10123"]') or []):
        if not isinstance(topic, str) or not OPENALEX_TOPIC.match(topic.strip()):
            r.error(f"papers.discovery.openalex_topics[{i}]", "bad_openalex_topic",
                    f"{topic!r} is not an OpenAlex topic id; write T followed by digits, e.g. T10123")


def _check_watch(r: Report, profile: dict) -> None:
    for i, page in enumerate(_list(r, profile, "watch", "watch") or []):
        path = f"watch[{i}]"
        if not isinstance(page, dict):
            r.error(path, "wrong_type", f"each watch entry must be a mapping with name, url, rule and cap, got {_kind(page)}")
            continue
        _url(r, page, "url", f"{path}.url", required=True)
        if not _text(page, "rule"):
            r.warn(f"{path}.rule", "watch_without_rule", "no rule; say what to report from this page")
        _whole_number(r, page, "cap", f"{path}.cap")


def _check_people(r: Report, profile: dict, has_identity: bool, has_works: bool) -> None:
    people = _mapping(r, profile, "people", "people")
    if not people:
        return
    _whole_number(r, people, "cap", "people.cap")
    if people.get("citations_of_my_work") is True and not has_identity and not has_works:
        r.warn("people.citations_of_my_work", "citations_without_identity",
               "is true, but reader.identity has no orcid, no openalex_author_id and no works (DOIs "
               "of your papers), so citations of your work cannot be found")
    for i, author in enumerate(_list(r, people, "follow_authors", "people.follow_authors") or []):
        path = f"people.follow_authors[{i}]"
        if not isinstance(author, dict):
            r.error(path, "wrong_type", f"each author must be a mapping with name and openalex_author_id, got {_kind(author)}")
            continue
        author_id = _text(author, "openalex_author_id")
        author_orcid = _text(author, "orcid")
        name = _text(author, "name") or f"author {i}"
        if author_orcid and not ORCID.match(author_orcid):
            r.error(f"{path}.orcid", "bad_orcid",
                    f"{author_orcid!r} is not an ORCID iD; write the 16-digit form, e.g. 0000-0002-1825-0097, "
                    "without https://orcid.org/")
        if not author_id and not author_orcid:
            r.warn(f"{path}.openalex_author_id", "follow_author_without_id",
                   f"{name} has no OpenAlex author id or ORCID and cannot be followed "
                   "(find the id with research_footprint.py --name)")
        elif author_id and not OPENALEX_AUTHOR.match(author_id):
            r.error(f"{path}.openalex_author_id", "bad_openalex_author_id",
                    f"{author_id!r} is not an OpenAlex author id; write A followed by digits, e.g. A5023888391")


def _check_named_sources(r: Report, parent: Any, key: str, path: str) -> None:
    for i, source in enumerate(_list(r, parent, key, path) or []):
        if isinstance(source, dict):
            _url(r, source, "url", f"{path}[{i}].url")
        elif not isinstance(source, str):
            r.error(f"{path}[{i}]", "wrong_type", f"must be a name or a mapping with name and url, got {_kind(source)}")


def _check_events_and_money(r: Report, profile: dict) -> None:
    conferences = _mapping(r, profile, "conferences", "conferences")
    if conferences:
        _whole_number(r, conferences, "cap", "conferences.cap")
        _whole_number(r, conferences, "remind_within_days", "conferences.remind_within_days", "non_positive_days")
        _check_named_sources(r, conferences, "watch_list", "conferences.watch_list")
    funding = _mapping(r, profile, "funding", "funding")
    if funding:
        _whole_number(r, funding, "cap", "funding.cap")
        _whole_number(r, funding, "remind_within_days", "funding.remind_within_days", "non_positive_days")
        grants = _mapping(r, funding, "grants_gov", "funding.grants_gov")
        if grants:
            _keywords(r, grants, "keywords", "funding.grants_gov.keywords")
        _check_named_sources(r, funding, "sources", "funding.sources")
    policy = _mapping(r, profile, "policy", "policy")
    if policy:
        _whole_number(r, policy, "cap", "policy.cap")
        _check_named_sources(r, policy, "sources", "policy.sources")


def _check_opportunities(r: Report, profile: dict) -> None:
    block = _mapping(r, profile, "opportunities", "opportunities")
    if not block:
        return
    _boolean(r, block, "enabled", "opportunities.enabled")
    _whole_number(r, block, "cap", "opportunities.cap")
    _whole_number(r, block, "remind_within_days", "opportunities.remind_within_days", "non_positive_days")
    for i, kind in enumerate(_list(r, block, "kinds", "opportunities.kinds",
                                   example="[fellowships, internships]") or []):
        if not isinstance(kind, str) or kind.strip().lower() not in OPPORTUNITY_KINDS:
            r.error(f"opportunities.kinds[{i}]", "bad_opportunity_kind",
                    f"must be one of {', '.join(OPPORTUNITY_KINDS)}; got {kind!r}")
    for i, source in enumerate(_list(r, block, "sources", "opportunities.sources") or []):
        path = f"opportunities.sources[{i}]"
        if isinstance(source, dict):
            if not _text(source, "name"):
                r.warn(f"{path}.name", "source_without_name", "the source has no name")
            _url(r, source, "url", f"{path}.url")
        elif not isinstance(source, str):
            r.error(path, "wrong_type", f"must be a name or a mapping with name and url, got {_kind(source)}")
    for i, term in enumerate(_list(r, block, "search_terms", "opportunities.search_terms",
                                   example='["methane emissions internship"]') or []):
        if not isinstance(term, str) or not term.strip():
            r.error(f"opportunities.search_terms[{i}]", "wrong_type", f"must be non-empty text, got {term!r}")


def _check_brief(r: Report, profile: dict) -> None:
    brief = _mapping(r, profile, "brief", "brief")
    if not brief:
        return
    window = brief.get("window")
    if window is not None and (not isinstance(window, str) or window.lower() not in wc.WINDOW_MODES):
        r.error("brief.window", "bad_window", f"must be one of {', '.join(wc.WINDOW_MODES)}; got {window!r}")
    week_starts = brief.get("week_starts")
    if week_starts is not None and (not isinstance(week_starts, str) or week_starts.lower() not in wc.WEEKDAYS):
        r.error("brief.week_starts", "bad_week_starts", f"must be a weekday name such as monday; got {week_starts!r}")
    _choice(r, brief, "verification", "brief.verification", VERIFICATION_MODES, "bad_verification")
    _boolean(r, brief, "translate_labels", "brief.translate_labels")
    second = brief.get("second_language")
    if second not in (None, ""):
        if not isinstance(second, str) or not LANGUAGE_TAG.match(second.strip()):
            r.error("brief.second_language", "bad_language",
                    f"must be a language tag such as zh-CN, es or fr; got {second!r}")
        else:
            reader = profile.get("reader") if isinstance(profile.get("reader"), dict) else {}
            primary = str(reader.get("language") or "en").strip()
            if second.strip().lower() == primary.lower():
                r.warn("brief.second_language", "same_language",
                       f"is the same as reader.language ({primary}), so the brief is not bilingual; "
                       "remove it or choose another language")
    _whole_number(r, brief, "days", "brief.days", "non_positive_days")
    _whole_number(r, brief, "at_a_glance_bullets", "brief.at_a_glance_bullets", "bad_number", allow_zero=True)
    words = brief.get("length_words")
    if words is not None:
        ok = (isinstance(words, list) and len(words) == 2
              and all(isinstance(w, int) and not isinstance(w, bool) and w > 0 for w in words)
              and words[0] <= words[1])
        if not ok:
            r.error("brief.length_words", "bad_length_words", f"must be [minimum, maximum], e.g. [800, 2000]; got {words!r}")


def _check_delivery(r: Report, profile: dict) -> None:
    delivery = _mapping(r, profile, "delivery", "delivery")
    if delivery:
        method = "auto"
        raw_method = delivery.get("method")
        if raw_method is not None:
            if not isinstance(raw_method, str) or raw_method.strip().lower() not in DELIVERY_METHODS:
                r.error("delivery.method", "bad_delivery_method",
                        f"must be one of {', '.join(DELIVERY_METHODS)}; got {raw_method!r}")
            else:
                method = raw_method.strip().lower()
        raw_to = delivery.get("to")
        valid = 0
        if isinstance(raw_to, str):
            parts = [p for p in re.split(r"[,;]", raw_to) if p.strip()]
            for part in parts:
                if _email_ok(part):
                    valid += 1
                else:
                    r.error("delivery.to", "bad_email", f"{part.strip()!r} is not a valid email address")
        elif isinstance(raw_to, list):
            for i, value in enumerate(raw_to):
                if _email_ok(value):
                    valid += 1
                else:
                    r.error(f"delivery.to[{i}]", "bad_email", f"{value!r} is not a valid email address")
        elif raw_to is not None:
            r.error("delivery.to", "wrong_type", f"must be a list of email addresses, got {_kind(raw_to)}")
        if method in ("gmail", "smtp") and not valid:
            r.error("delivery.to", "missing_recipients",
                    f"delivery.method is {method}, which needs at least one valid email address in delivery.to")
        _choice(r, delivery, "body", "delivery.body", DELIVERY_BODIES, "bad_delivery_body")
        _boolean(r, delivery, "attach_references", "delivery.attach_references")
        webhook = _mapping(r, delivery, "webhook", "delivery.webhook")
        kind = _choice(r, webhook, "kind", "delivery.webhook.kind", WEBHOOK_KINDS, "bad_webhook_kind")
        if method == "webhook" and kind is None and not (webhook and webhook.get("kind") is not None):
            r.warn("delivery.webhook.kind", "webhook_without_kind",
                   "delivery.method is webhook but webhook.kind is not set; choose "
                   + ", ".join(WEBHOOK_KINDS) + " (generic is the fallback)")
        fmt = delivery.get("format")
        if fmt is not None and (not isinstance(fmt, str) or fmt.strip().lower() not in DELIVERY_FORMATS):
            r.error("delivery.format", "bad_delivery_format", f"must be html or text; got {fmt!r}")
    services = _mapping(r, profile, "services", "services")
    contact = _text(services, "contact_email")
    if contact and not _email_ok(contact):
        r.error("services.contact_email", "bad_email", f"{contact!r} is not a valid email address")


def _check_schedule(r: Report, profile: dict) -> None:
    block = _mapping(r, profile, "schedule", "schedule")
    if not block:
        return
    for key in block:
        if key not in SCHEDULE_KEYS:
            r.warn(f"schedule.{key}", "unknown_key",
                   f"unknown key in schedule; it is ignored (known: {', '.join(SCHEDULE_KEYS)})")
    cadence = _choice(r, block, "cadence", "schedule.cadence", CADENCES, "bad_cadence") or "weekly"
    day = block.get("day")
    if day is not None and cadence != "daily":
        text = day.strip().lower() if isinstance(day, str) else ""
        words = text.split()
        if cadence == "monthly":
            ok = ((isinstance(day, int) and not isinstance(day, bool) and 1 <= day <= 28)
                  or (len(words) == 2 and words[0] == "first" and words[1] in wc.WEEKDAYS))
            expected = 'a day of the month from 1 to 28, or "first <weekday>" such as "first monday"'
        else:
            ok = text in wc.WEEKDAYS
            expected = "a weekday name such as monday"
        if not ok:
            r.error("schedule.day", "bad_schedule_day", f"with cadence {cadence}, must be {expected}; got {day!r}")
    time = block.get("time")
    if time is not None:
        match = TIME_OF_DAY.match(time.strip()) if isinstance(time, str) else None
        if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
            hint = " (put the time in quotes, e.g. \"07:30\")" if not isinstance(time, str) else ""
            r.error("schedule.time", "bad_schedule_time",
                    f"must be a local time HH:MM from 00:00 to 23:59{hint}; got {time!r}")
    timezone = block.get("timezone")
    if timezone is not None and (not isinstance(timezone, str) or not timezone.strip()):
        r.error("schedule.timezone", "bad_schedule_timezone",
                f"must be a time zone name such as America/New_York; got {timezone!r}")


def _check_window_cadence(r: Report, profile: dict) -> None:
    """Warn when an explicit brief.window disagrees with schedule.cadence (the window wins)."""
    window = wc.get_path(profile, "brief.window")
    cadence = wc.get_path(profile, "schedule.cadence")
    if not (isinstance(window, str) and isinstance(cadence, str)):
        return
    expected = wc.CADENCE_WINDOWS.get(cadence.strip().lower())
    if expected and window.strip().lower() in wc.WINDOW_MODES and window.strip().lower() != expected[0]:
        r.warn("brief.window", "window_cadence_mismatch",
               "brief.window overrides schedule.cadence; remove brief.window to let the cadence decide, "
               "or make them agree")


def validate(profile: dict) -> Report:
    r = Report()
    for key in profile:
        if key not in KNOWN_TOP_LEVEL:
            r.warn(str(key), "unknown_key", "unknown top-level key; it is ignored (a typo?)")
    version = profile.get("schema_version")
    if version is None or version == "":
        r.error("schema_version", "missing_schema_version", "missing; the profile must start with `schema_version: 1`")
    elif isinstance(version, bool) or str(version).strip() != "1":
        r.error("schema_version", "unsupported_schema_version",
                f"this version of the skill reads schema_version 1; got {version!r}")
    has_identity, has_works = _check_reader(r, profile)
    keyword_total = _check_audience(r, profile) + _check_topics(r, profile)
    if keyword_total > MAX_KEYWORDS:
        r.warn("topics", "too_many_keywords",
               f"{keyword_total} topic and team keywords in total (more than {MAX_KEYWORDS}); "
               "screening gets noisy, keep the most specific ones")
    _check_papers(r, profile)
    _check_watch(r, profile)
    _check_people(r, profile, has_identity, has_works)
    _check_events_and_money(r, profile)
    _check_opportunities(r, profile)
    _check_brief(r, profile)
    _check_delivery(r, profile)
    _check_schedule(r, profile)
    _check_window_cadence(r, profile)
    return r


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def print_report(path: str, report: Report) -> None:
    print(f"Profile: {path}")
    for title, problems in (("ERRORS", report.errors), ("WARNINGS", report.warnings)):
        print()
        print(f"{title} ({len(problems)})")
        if not problems:
            print("  none")
        for problem in problems:
            print(f"  - {problem['path']}: {problem['message']}")
    print()
    if report.errors:
        print(f"Result: {len(report.errors)} error(s), {len(report.warnings)} warning(s). "
              "Fix the errors before running the brief.")
    else:
        print(f"Result: valid, {len(report.warnings)} warning(s).")


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="validate_profile.py",
        description="Check profile.yaml for errors (exit 2) and warnings (exit 0). "
                    "YAML paths count list positions from 0.")
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--workspace", help="Workspace whose profile.yaml to check "
                                           "(default: $WRB_HOME or ~/.research-brief)")
    where.add_argument("--profile", help="Path of the profile YAML to check")
    parser.add_argument("--json", action="store_true", help="Print the result as JSON")
    args = parser.parse_args(argv)

    workspace = wc.workspace_dir(args.workspace)
    path = str(wc.profile_path(workspace, args.profile))
    try:
        try:
            profile = wc.load_profile(workspace, args.profile)
        except UnicodeDecodeError:
            raise wc.ConfigError(f"{path} is not UTF-8 text; save it with UTF-8 encoding") from None
        except OSError as exc:
            raise wc.ConfigError(f"Cannot read {path}: {exc}") from None
    except wc.ConfigError as exc:
        if args.json:
            print(json.dumps({"profile": path, "valid": False,
                              "errors": [{"path": "", "code": "unreadable_profile", "message": str(exc)}],
                              "warnings": []}, ensure_ascii=False, indent=2))
        else:
            wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG
    report = validate(profile)
    if args.json:
        print(json.dumps({"profile": path, "valid": not report.errors, "errors": report.errors,
                          "warnings": report.warnings}, ensure_ascii=False, indent=2))
    else:
        print_report(path, report)
    return wc.EXIT_CONFIG if report.errors else wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
