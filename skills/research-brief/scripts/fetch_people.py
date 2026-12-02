"""New works that cite the reader's own work, and new works by followed authors (OpenAlex).

  python fetch_people.py [--workspace W] [--profile P] [--start S --end E] [--date D]
                         [--run-dir R] [--max-own-works 200]

Writes <run dir>/people.json (DESIGN.md §7).

Requests: free single-record lookups for the reader and each followed author; one list
request for the reader's works (most cited first, up to --max-own-works); one per 50 of those
works for citing works (OpenAlex `cites:` OR-filter); one per 50 followed authors. Each list
request costs $0.0001 of the OpenAlex budget (no API key: about $0.10 a day per IP address).

Readers without an OpenAlex author record (new researchers) list their papers' DOIs in
reader.identity.works; one list request per 50 DOIs resolves them to OpenAlex work ids, which are
used in the `cites:` query (alone, or together with the author's works).
"""
from __future__ import annotations

import argparse
import collections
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
ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
AUTHOR_RE = re.compile(r"^A\d+$")
BATCH = 50              # values per OpenAlex OR-filter
MAX_PER_BATCH = 1000    # works read per batch (5 pages of 200)
MIN_TITLE_KEY = 12      # shorter normalized titles are not used to match the ledger
# Not papers: skipped in both lists unless --all-types (counted in stats.skipped_non_papers).
NON_PAPER_TYPES = {"dataset", "software", "erratum", "paratext", "peer-review",
                   "supplementary-materials", "retraction", "grant"}

AUTHOR_SELECT = "id,display_name,orcid,works_count"
OWN_SELECT = "id,doi,display_name,publication_year,cited_by_count"
WORK_SELECT = "id,doi,display_name,publication_date,type,primary_location,authorships,abstract_inverted_index"
CITING_SELECT = WORK_SELECT + ",referenced_works"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def short_id(value: Any) -> str | None:
    """'https://openalex.org/A123' -> 'A123'."""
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


def norm_url(url: Any) -> str | None:
    if not url:
        return None
    text = re.sub(r"^https?://(www\.)?", "", str(url).strip().strip("<>"), flags=re.I).rstrip("/")
    return text.lower() or None


def error_text(exc: Exception) -> str:
    """Error message for the output files, without the API key or contact email from the URL."""
    return re.sub(r"(api_key|mailto)=[^&\s]+", r"\1=***", str(exc))[:300]


def chunks(items: list, size: int) -> list[list]:
    return [items[i:i + size] for i in range(0, len(items), size)]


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

    def works(self, flt: str, select: str, max_items: int, sort: str | None = None) -> tuple[list[dict], int | None]:
        """Cursor-paged /works listing. Returns (works, total count reported by OpenAlex)."""
        works: list[dict] = []
        cursor: str | None = "*"
        total = None
        while cursor and len(works) < max_items:
            params = {"filter": flt, "select": select, "per-page": min(200, max_items - len(works)), "cursor": cursor}
            if sort:
                params["sort"] = sort
            data = self.openalex("/works", params)
            meta = data.get("meta") or {}
            if total is None and isinstance(meta.get("count"), int):
                total = meta["count"]
            batch = data.get("results") or []
            works.extend(batch)
            cursor = meta.get("next_cursor")
            if not batch:
                break
        return works[:max_items], total

    def summary(self) -> str:
        if not self.calls:
            return "none"
        parts = [f"{service} {n}" for service, n in sorted(self.calls.items())]
        if self.openalex_cost:
            parts.append(f"OpenAlex cost ${self.openalex_cost:.4f}")
        return ", ".join(parts)


class Reported:
    """Items sent in earlier briefs (ledger/reported.jsonl), matched by DOI, URL or title.

    Records of the current run are ignored, so rebuilding this week's brief does not hide
    this week's items.
    """

    def __init__(self, workspace: Path, current_run_id: str | None, warnings: list):
        self.dois: set[str] = set()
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
            for value in (rec.get("doi"), rec.get("url")):
                doi = wc.normalize_doi(value)
                if doi:
                    self.dois.add(doi)
            url = norm_url(rec.get("url"))
            if url:
                self.urls.add(url)
            title = wc.norm_title(rec.get("title"))
            if len(title) >= MIN_TITLE_KEY:
                self.titles.add(title)

    def seen(self, doi: str | None, url: str | None, title: str | None) -> bool:
        if doi and doi in self.dois:
            return True
        if url and norm_url(url) in self.urls:
            return True
        key = wc.norm_title(title)
        return len(key) >= MIN_TITLE_KEY and key in self.titles


def work_record(work: dict, reported: Reported) -> dict:
    """WORK as defined in DESIGN.md §7 (fetch_people.py)."""
    location = work.get("primary_location") or {}
    source = location.get("source") or {}
    doi = wc.normalize_doi(work.get("doi"))
    authorships = work.get("authorships") or []
    names = [((a.get("author") or {}).get("display_name") or a.get("raw_author_name")) for a in authorships]
    title = clean_title(work.get("display_name") or work.get("title"))
    url = wc.doi_url(doi) or location.get("landing_page_url") or work.get("id")
    return {
        "openalex_id": short_id(work.get("id")),
        "doi": doi,
        "url": url,
        "title": title,
        "venue": source.get("display_name"),
        "publication_date": work.get("publication_date"),
        "type": work.get("type"),
        "authors": [n for n in names if n][:3],
        "author_count": len(authorships),
        "abstract": wc.openalex_abstract(work.get("abstract_inverted_index")),
        "previously_reported": reported.seen(doi, url, title),
    }


def author_ids_of(work: dict) -> set[str]:
    return {sid for sid in (short_id((a.get("author") or {}).get("id")) for a in work.get("authorships") or []) if sid}


def sort_key(rec: dict) -> tuple:
    return (rec.get("publication_date") or "", rec.get("title") or "")


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

def reader_identity(profile: dict) -> tuple[list[str], str | None]:
    """OpenAlex author id(s) and ORCID from reader.identity. Malformed values are config errors."""
    identity = wc.get_path(profile, "reader.identity", {}) or {}
    if not isinstance(identity, dict):
        raise wc.ConfigError("reader.identity must be a mapping")
    raw = identity.get("openalex_author_id")
    values = raw if isinstance(raw, list) else re.split(r"[,\s|]+", str(raw or ""))
    ids: list[str] = []
    for value in values:
        if not str(value).strip():
            continue
        aid = short_id(str(value))
        if not aid or not AUTHOR_RE.match(aid):
            raise wc.ConfigError(f"reader.identity.openalex_author_id {value!r} is not an OpenAlex author id "
                                 "(A followed by digits)")
        if aid not in ids:
            ids.append(aid)
    orcid = None
    if identity.get("orcid"):
        orcid = norm_orcid(identity["orcid"])
        if not orcid:
            raise wc.ConfigError(f"reader.identity.orcid {identity['orcid']!r} is not an ORCID iD (0000-0000-0000-000X)")
    return ids, orcid


def reader_works(profile: dict, warnings: list) -> list[str]:
    """reader.identity.works as normalized, de-duplicated DOIs; unusable values become warnings."""
    identity = wc.get_path(profile, "reader.identity", {}) or {}
    raw = identity.get("works") if isinstance(identity, dict) else None
    if not raw:
        return []
    if not isinstance(raw, list):
        warnings.append("reader.identity.works is not a list; ignored.")
        return []
    dois: list[str] = []
    for value in raw:
        doi = wc.normalize_doi(str(value))
        if not doi:
            warnings.append(f"reader.identity.works {value!r} is not a DOI; skipped.")
        elif doi not in dois:
            dois.append(doi)
    return dois


def resolve_dois(client: Client, dois: list[str], errors: list, warnings: list) -> dict[str, dict]:
    """OpenAlex work records of the reader's DOIs (one list request per 50), keyed by short work id."""
    found: dict[str, dict] = {}
    seen_dois: set[str] = set()
    for chunk in chunks(dois, BATCH):
        try:
            works, _ = client.works("doi:" + "|".join(chunk), OWN_SELECT, BATCH)
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": "reader's works by DOI", "error": error_text(exc)})
            continue
        for w in works:
            sid = short_id(w.get("id"))
            doi = wc.normalize_doi(w.get("doi"))
            if sid:
                found.setdefault(sid, w)
            if doi:
                seen_dois.add(doi)
    if found:
        for doi in dois:
            if doi not in seen_dois:
                warnings.append(f"reader.identity.works: DOI {doi} was not found in OpenAlex; skipped.")
    elif not any(e["step"] == "reader's works by DOI" for e in errors):
        warnings.append("reader.identity.works: none of the DOIs was found in OpenAlex.")
    return found


def follow_entries(profile: dict, warnings: list) -> list[dict]:
    """people.follow_authors as [{name, id, orcid}]; unusable entries become warnings."""
    raw = wc.get_path(profile, "people.follow_authors", []) or []
    if not isinstance(raw, list):
        warnings.append("people.follow_authors is not a list; no followed authors checked.")
        return []
    entries = []
    for n, entry in enumerate(raw, 1):
        if isinstance(entry, str):
            entry = {"openalex_author_id": entry} if AUTHOR_RE.match(short_id(entry) or "") else {"name": entry}
        if not isinstance(entry, dict):
            warnings.append(f"people.follow_authors entry {n} is not a mapping; skipped.")
            continue
        name = str(entry.get("name") or "").strip() or None
        label = name or f"entry {n}"
        aid = short_id(entry.get("openalex_author_id")) if entry.get("openalex_author_id") else None
        if aid and not AUTHOR_RE.match(aid):
            warnings.append(f"people.follow_authors {label}: {entry.get('openalex_author_id')!r} is not an "
                            "OpenAlex author id; skipped.")
            continue
        orcid = norm_orcid(entry.get("orcid")) if entry.get("orcid") else None
        if not aid and not orcid:
            warnings.append(f"people.follow_authors {label}: no openalex_author_id; skipped "
                            "(find the id with research_footprint.py --name).")
            continue
        entries.append({"name": name, "id": aid, "orcid": orcid})
    return entries


# ---------------------------------------------------------------------------
# Citations of the reader's work
# ---------------------------------------------------------------------------

def resolve_reader(client: Client, ids: list[str], orcid: str | None, errors: list, warnings: list) -> dict | None:
    """Look up the reader's OpenAlex record(s) (free single-record requests)."""
    records = []
    lookups = [(f"/authors/{aid}", aid) for aid in ids] if ids else [(f"/authors/orcid:{orcid}", f"ORCID {orcid}")]
    for path, label in lookups:
        try:
            records.append(client.openalex(path, {"select": AUTHOR_SELECT}))
        except wc.HttpError as exc:
            if exc.status == 404:
                errors.append({"source": "openalex", "step": "reader lookup",
                               "error": f"OpenAlex has no author record for {label} (reader.identity)."})
            else:
                errors.append({"source": "openalex", "step": "reader lookup", "error": error_text(exc)})
    records = [r for r in records if short_id(r.get("id"))]
    if not records:
        return None
    canonical: list[str] = []
    for r in records:
        sid = short_id(r.get("id"))
        if sid not in canonical:
            canonical.append(sid)
    for aid in ids:
        if aid not in canonical:
            warnings.append(f"reader.identity.openalex_author_id {aid} now resolves to "
                            f"{', '.join(canonical)} in OpenAlex; consider updating the profile.")
    main = max(records, key=lambda r: r.get("works_count") or 0)
    return {"ids": canonical, "display_name": main.get("display_name")}


def is_paper(work: dict, all_types: bool, stats: dict) -> bool:
    if all_types or (work.get("type") or "") not in NON_PAPER_TYPES:
        return True
    skipped = stats.setdefault("skipped_non_papers", {})
    skipped[work.get("type")] = skipped.get(work.get("type"), 0) + 1
    return False


def find_citations(client: Client, reader: dict | None, dois: list[str], max_own: int, window: dict,
                   reported: Reported, errors: list, warnings: list, stats: dict,
                   all_types: bool = False) -> list[dict]:
    """Works citing the reader's works: those of the author record(s) and those resolved from DOIs."""
    own_by_id: dict[str, dict] = {}
    total = None
    if reader:
        flt = "author.id:" + "|".join(reader["ids"])
        try:
            own, total = client.works(flt, OWN_SELECT, max_own, sort="cited_by_count:desc")
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": "reader's works", "error": error_text(exc)})
            own = []
        for w in own:
            sid = short_id(w.get("id"))
            if sid:
                own_by_id.setdefault(sid, w)
        if total and total > len(own_by_id):
            warnings.append(f"Citations were checked for the reader's {len(own_by_id)} most cited works "
                            f"of {total} (--max-own-works).")
    author_count = len(own_by_id)
    if reader and not own_by_id and dois:
        warnings.append("The reader's OpenAlex author record lists no works; using reader.identity.works.")
    doi_new = 0
    if dois:
        for sid, w in resolve_dois(client, dois, errors, warnings).items():
            if sid not in own_by_id:
                own_by_id[sid] = w
                doi_new += 1
    if author_count and doi_new:
        source = "author+dois"
    elif author_count:
        source = "author"
    else:
        source = "dois" if (doi_new or not reader) else "author"
    stats["works_source"] = source
    stats["own_works_total"] = total + doi_new if (reader and total is not None) else len(own_by_id)
    stats["own_works_considered"] = len(own_by_id)

    citing: dict[str, dict] = {}
    seen: set[str] = set()      # a work citing works in several batches is returned once per batch
    batches = 0
    for chunk in chunks(list(own_by_id), BATCH):
        cites = (f"cites:{'|'.join(chunk)},from_publication_date:{window['start']},"
                 f"to_publication_date:{window['end']}")
        try:
            works, count = client.works(cites, CITING_SELECT, MAX_PER_BATCH)
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": f"citing works, batch {batches + 1}", "error": error_text(exc)})
            batches += 1
            continue
        batches += 1
        if count and count > len(works):
            warnings.append(f"Citing works batch {batches}: read {len(works)} of {count}.")
        for w in works:
            sid = short_id(w.get("id"))
            if not sid or sid in seen:
                continue
            seen.add(sid)
            if is_paper(w, all_types, stats):
                citing[sid] = w
    stats["cites_batches"] = batches

    reader_ids = set(reader["ids"]) if reader else set()
    out = []
    for w in citing.values():
        cited, seen_refs = [], set()
        for ref in w.get("referenced_works") or []:
            rid = short_id(ref)
            if rid in own_by_id and rid not in seen_refs:
                seen_refs.add(rid)
                own_work = own_by_id[rid]
                cited.append({"openalex_id": rid,
                              "title": clean_title(own_work.get("display_name") or own_work.get("title")),
                              "year": own_work.get("publication_year")})
        rec = work_record(w, reported)
        rec["cites"] = cited
        rec["self_citation"] = bool(reader_ids & author_ids_of(w))
        out.append(rec)
    out.sort(key=sort_key, reverse=True)
    stats["citing_works"] = len(out)
    stats["self_citations"] = sum(1 for r in out if r["self_citation"])
    return out


# ---------------------------------------------------------------------------
# Followed authors
# ---------------------------------------------------------------------------

def find_followed(client: Client, entries: list[dict], window: dict, reported: Reported,
                  errors: list, warnings: list, stats: dict, all_types: bool = False) -> list[dict]:
    groups: list[dict] = []
    by_id: dict[str, dict] = {}
    for entry in entries:
        label = entry["name"] or entry["id"] or f"ORCID {entry['orcid']}"
        path = f"/authors/{entry['id']}" if entry["id"] else f"/authors/orcid:{entry['orcid']}"
        canonical, oa_name = entry["id"], None
        try:
            record = client.openalex(path, {"select": AUTHOR_SELECT})
            canonical = short_id(record.get("id")) or canonical
            oa_name = record.get("display_name")
        except wc.HttpError as exc:
            if exc.status == 404:
                warnings.append(f"Followed author {label}: no OpenAlex author record "
                                f"{entry['id'] or 'for ORCID ' + str(entry['orcid'])}; skipped.")
                continue
            errors.append({"source": "openalex", "step": f"followed author lookup ({label})", "error": error_text(exc)})
            if not canonical:
                continue
        if entry["id"] and canonical != entry["id"]:
            warnings.append(f"Followed author {label}: {entry['id']} now resolves to {canonical} in OpenAlex; "
                            "consider updating the profile.")
        if canonical in by_id:
            continue
        group = {"author": {"name": entry["name"] or oa_name, "openalex_author_id": canonical,
                            "openalex_name": oa_name}, "works": []}
        groups.append(group)
        by_id[canonical] = group

    seen_works: set[str] = set()
    assigned_works = unassigned = batches = 0
    for chunk in chunks(list(by_id), BATCH):
        flt = (f"author.id:{'|'.join(chunk)},from_publication_date:{window['start']},"
               f"to_publication_date:{window['end']}")
        batches += 1
        try:
            works, count = client.works(flt, WORK_SELECT, MAX_PER_BATCH)
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": f"followed authors' works, batch {batches}",
                           "error": error_text(exc)})
            continue
        if count and count > len(works):
            warnings.append(f"Followed authors batch {batches}: read {len(works)} of {count} works.")
        for w in works:
            wid = short_id(w.get("id"))
            if not wid or wid in seen_works:
                continue
            seen_works.add(wid)
            if not is_paper(w, all_types, stats):
                continue
            assigned = False
            for a in w.get("authorships") or []:
                aid = short_id((a.get("author") or {}).get("id"))
                group = by_id.get(aid or "")
                if group is None or any(x["openalex_id"] == wid for x in group["works"]):
                    continue
                rec = work_record(w, reported)
                rec["author_position"] = a.get("author_position")
                group["works"].append(rec)
                assigned = True
            if assigned:
                assigned_works += 1
            else:
                unassigned += 1
    for group in groups:
        group["works"].sort(key=sort_key, reverse=True)
    if unassigned:
        warnings.append(f"{unassigned} works returned for followed authors list none of their ids "
                        "(an OpenAlex record may have been merged).")
    stats["followed_batches"] = batches
    stats["followed_authors"] = len(groups)
    stats["followed_works"] = assigned_works
    return groups


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(description="Find new works citing the reader's work and new works by "
                                                 "followed authors (OpenAlex).")
    wc.add_common_args(parser)
    parser.add_argument("--max-own-works", type=int, default=200,
                        help="Check citations of at most this many of the reader's works, most cited first (default 200)")
    parser.add_argument("--all-types", action="store_true",
                        help="Keep datasets, software and other non-paper records (skipped by default)")
    args = parser.parse_args(argv)
    warnings: list[str] = []
    try:
        if args.max_own_works < 1:
            raise wc.ConfigError("--max-own-works must be at least 1")
        workspace = wc.workspace_dir(args.workspace)
        profile = wc.load_profile(workspace, args.profile)
        window = wc.window_from_args(args, profile)
        reader_ids, reader_orcid = reader_identity(profile)
        entries = follow_entries(profile, warnings)
        reader_dois = reader_works(profile, warnings)
        client = Client(wc.openalex_params(workspace, profile))
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG

    run_dir = Path(args.run_dir).expanduser().resolve() if args.run_dir else wc.ensure_run_dir(workspace, window["run_id"])
    errors: list[dict] = []
    stats: dict = {"own_works_total": None, "own_works_considered": 0, "cites_batches": 0, "citing_works": 0,
                   "self_citations": 0, "followed_batches": 0, "followed_authors": 0, "followed_works": 0,
                   "skipped_non_papers": {}}
    out: dict = {"window": window, "generated_at": wc.now_iso(), "reader": None, "citations": [],
                 "followed": [], "errors": errors, "warnings": warnings, "stats": stats}
    reported = Reported(workspace, window.get("run_id"), warnings)

    if not wc.get_path(profile, "people.enabled", False):      # people is off unless enabled: true
        print("people disabled")
        warnings.append("people.enabled is false or not set; nothing fetched.")
    else:
        if wc.get_path(profile, "people.citations_of_my_work", False):
            if not reader_ids and not reader_orcid and not reader_dois:
                warnings.append("people.citations_of_my_work is true but reader.identity has no orcid, "
                                "openalex_author_id or works (DOIs); citations were not checked.")
            else:
                lookup_errors: list[dict] = []     # a failed author lookup is only a warning if the DOIs work
                reader = (resolve_reader(client, reader_ids, reader_orcid, lookup_errors, warnings)
                          if (reader_ids or reader_orcid) else None)
                if not (reader or reader_dois):
                    errors.extend(lookup_errors)
                if reader or reader_dois:
                    out["citations"] = find_citations(client, reader, reader_dois, args.max_own_works, window,
                                                      reported, errors, warnings, stats, args.all_types)
                    if lookup_errors:
                        if reader_dois and stats["own_works_considered"] > 0:
                            warnings.extend(f"Reader lookup: {e['error']} Using reader.identity.works."
                                            for e in lookup_errors)
                        else:
                            errors.extend(lookup_errors)
                    ids = reader["ids"] if reader else []
                    out["reader"] = {"openalex_author_id": ids[0] if ids else None, "openalex_author_ids": ids,
                                     "display_name": reader["display_name"] if reader else None,
                                     "works_source": stats.get("works_source"),
                                     "works_considered": stats["own_works_considered"],
                                     "works_total": stats["own_works_total"]}
        if entries:
            out["followed"] = find_followed(client, entries, window, reported, errors, warnings, stats, args.all_types)
        if not wc.get_path(profile, "people.citations_of_my_work", False) and not entries:
            warnings.append("Nothing to fetch: citations_of_my_work is off and follow_authors is empty.")

    stats["http_calls"] = dict(client.calls)
    stats["openalex_cost_usd"] = round(client.openalex_cost, 6)
    path = run_dir / "people.json"
    wc.write_json(path, out)

    print(f"People: {window['label']}")
    if out["reader"]:
        r = out["reader"]
        who = (f"{r['display_name']} ({', '.join(r['openalex_author_ids'])})" if r["openalex_author_ids"]
               else "no OpenAlex author record")
        print(f"  Reader: {who}, works from {r['works_source']}; citations checked for "
              f"{r['works_considered']} of {r['works_total'] if r['works_total'] is not None else '?'} works "
              f"in {stats['cites_batches']} batches")
        print(f"  Citing works in the window: {stats['citing_works']} ({stats['self_citations']} self-citations, "
              f"{sum(1 for c in out['citations'] if c['previously_reported'])} previously reported)")
    for group in out["followed"]:
        print(f"  Followed: {group['author']['name']} ({group['author']['openalex_author_id']}): "
              f"{len(group['works'])} works")
    if stats["skipped_non_papers"]:
        print("  Skipped non-papers: " + ", ".join(f"{t} {n}" for t, n in sorted(stats["skipped_non_papers"].items()))
              + " (--all-types keeps them)")
    print(f"  HTTP requests: {client.summary()}")
    print(f"  Wrote {path}")
    for w in warnings:
        print(f"  Note: {w}")
    for e in errors:
        wc.eprint(f"  Error ({e['source']}, {e['step']}): {e['error']}")
    return wc.EXIT_PARTIAL if errors else wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
