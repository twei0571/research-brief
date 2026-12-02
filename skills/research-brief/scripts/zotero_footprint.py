"""Work out a reader's interests from a Zotero library (Web API v3).

Run once during setup (or when tuning). The agent reads zotero_footprint.md to draft or adjust the
profile; this script never writes the profile.

  python zotero_footprint.py --user-id 123456 --api-key KEY --out-dir <workspace>/setup
  python zotero_footprint.py --group-id 2405685 --limit 100
  python zotero_footprint.py --user-id 123456 --collection ABCD2345

The key comes from --api-key, the ZOTERO_API_KEY environment variable or secrets.yaml
(zotero.api_key); the user id from --user-id, ZOTERO_USER_ID or secrets.yaml (zotero.user_id).
Public group libraries need no key. Attachments and notes are excluded.

Writes zotero_footprint.json and zotero_footprint.md to --out-dir (default: current folder).
Exit codes: 0 ok, 1 partial (output written, something failed), 2 configuration error.
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

ZOTERO = "https://api.zotero.org"
OPENALEX = "https://api.openalex.org"
PAGE_SIZE = 100
ISSN_LOOKUPS = 15           # venues whose ISSN is resolved through OpenAlex (top N by count)
RECENT_TITLES = 20
TOP_KEYWORDS = 15
TOP_AUTHORS = 10
MAX_TAGS = 40
MAX_VENUES = 40
ISSN_RE = re.compile(r"\b\d{4}-\d{3}[\dXx]\b")
ITEM_TYPE_FILTER = "-attachment || note"

STOP_WORDS = set("""a about above after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each few for from further had has have having
he her here hers him his how i if in into is it its itself just me more most my no nor not now of off on once
only or other our out over own same she should so some such than that the their them then there these they this
those through to too under until up upon us very was we were what when where which while who whom why will with
would you your via vs versus using use based toward towards new study studies analysis approach case review
effect effects role evidence results""".split())


# ---------------------------------------------------------------------------
# HTTP (Zotero needs the response headers, so it has its own small fetch helper)
# ---------------------------------------------------------------------------

def zotero_get(url: str, headers: dict, retries: int = 3, timeout: int = 40) -> tuple[Any, dict]:
    """GET a Zotero URL; return (decoded JSON, lower-cased response headers). Raises wc.HttpError."""
    shown = wc.redact_url(url)
    hdrs = {"User-Agent": wc.USER_AGENT, "Accept": "application/json"}
    hdrs.update(headers)
    last: Exception | None = None
    for attempt in range(retries):
        wait = 2 * (3 ** attempt)
        try:
            request = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return (json.loads(raw) if raw.strip() else []), resp_headers
        except urllib.error.HTTPError as exc:
            last = wc.HttpError(exc.code, shown, str(exc.reason))
            if exc.code not in (429, 500, 502, 503, 504):
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            backoff = exc.headers.get("Backoff") if exc.headers else None
            for value in (retry_after, backoff):
                if value and value.isdigit():
                    if int(value) > 60:
                        raise last
                    wait = int(value)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
            last = wc.HttpError(None, shown, str(exc))
        if attempt < retries - 1:
            time.sleep(wait)
    assert last is not None
    raise last


def items_url(kind: str, library_id: str, collection: str | None, start: int, page: int) -> str:
    base = f"{ZOTERO}/{kind}/{library_id}"
    if collection:
        base += f"/collections/{urllib.parse.quote(collection, safe='')}"
    query = urllib.parse.urlencode({"format": "json", "limit": page, "start": start,
                                    "sort": "dateAdded", "direction": "desc",
                                    "itemType": ITEM_TYPE_FILTER}, quote_via=urllib.parse.quote, safe="-")
    return f"{base}/items?{query}"


def fetch_items(kind: str, library_id: str, collection: str | None, api_key: str | None,
                limit: int, errors: list) -> tuple[list[dict], int | None]:
    """Page through the library until `limit` items or Total-Results. Returns (items, total)."""
    headers = {"Zotero-API-Version": "3"}
    if api_key:
        headers["Zotero-API-Key"] = api_key
    items: list[dict] = []
    total: int | None = None
    while len(items) < limit and (total is None or len(items) < total):
        url = items_url(kind, library_id, collection, len(items), min(PAGE_SIZE, limit - len(items)))
        try:
            data, resp_headers = zotero_get(url, headers)
        except wc.HttpError as exc:
            errors.append({"source": "zotero", "step": "items", "error": str(exc)})
            break
        if resp_headers.get("total-results", "").isdigit():
            total = int(resp_headers["total-results"])
        if not isinstance(data, list) or not data:
            break
        items.extend(data)
    return items[:limit], total


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------

def item_year(data: dict) -> int | None:
    m = re.search(r"\b(1[5-9]\d\d|20\d\d)\b", data.get("date") or "")
    return int(m.group(1)) if m else None


def creator_name(c: dict) -> str | None:
    if c.get("name"):
        return str(c["name"]).strip() or None
    last, first = (c.get("lastName") or "").strip(), (c.get("firstName") or "").strip()
    return (f"{first} {last}".strip()) or None


def title_bigrams(title: str) -> list[str]:
    """Adjacent non-stop-word pairs; a stop word or a number breaks the chain."""
    out: list[str] = []
    prev: str | None = None
    for tok in wc.norm_text(title).split():
        if tok in STOP_WORDS or len(tok) < 3 or tok.isdigit():
            prev = None
            continue
        if prev:
            out.append(f"{prev} {tok}")
        prev = tok
    return out


def aggregate(items: list[dict]) -> dict:
    venues: dict[str, dict] = {}
    tags: collections.Counter = collections.Counter()
    authors: collections.Counter = collections.Counter()
    years: collections.Counter = collections.Counter()
    bigrams: collections.Counter = collections.Counter()
    no_venue = 0
    analyzed = 0
    for it in items:
        data = it.get("data") or {}
        if data.get("itemType") in ("attachment", "note"):
            continue
        analyzed += 1
        venue = (data.get("publicationTitle") or "").strip()
        if venue:
            key = wc.norm_text(venue)
            v = venues.setdefault(key, {"name": venue, "count": 0, "issn": [], "issn_source": None,
                                        "last_year": None})
            v["count"] += 1
            for issn in ISSN_RE.findall(data.get("ISSN") or ""):
                issn = issn.upper()
                if issn not in v["issn"]:
                    v["issn"].append(issn)
                    v["issn_source"] = "zotero"
            y = item_year(data)
            if y and (v["last_year"] is None or y > v["last_year"]):
                v["last_year"] = y
        else:
            no_venue += 1
        for t in data.get("tags") or []:
            tag = (t.get("tag") or "").strip()
            if tag:
                tags[tag] += 1
        for c in data.get("creators") or []:
            if c.get("creatorType", "author") == "author":
                name = creator_name(c)
                if name:
                    authors[name] += 1
        y = item_year(data)
        if y:
            years[y] += 1
        for b in set(title_bigrams(data.get("title") or "")):
            bigrams[b] += 1
    ranked = sorted(venues.values(), key=lambda v: (-v["count"], v["name"].casefold()))[:MAX_VENUES]
    recent = []
    for it in items:
        data = it.get("data") or {}
        if data.get("itemType") in ("attachment", "note") or not data.get("title"):
            continue
        recent.append({"title": data["title"].strip(), "year": item_year(data),
                       "venue": (data.get("publicationTitle") or "").strip() or None,
                       "doi": (data.get("DOI") or "").strip() or None,
                       "date_added": data.get("dateAdded")})
        if len(recent) >= RECENT_TITLES:
            break
    keywords = [{"phrase": p, "count": n} for p, n in
                sorted(((p, n) for p, n in bigrams.items() if n >= 2), key=lambda x: (-x[1], x[0]))[:TOP_KEYWORDS]]
    return {
        "analyzed": analyzed,
        "venues": ranked,
        "no_venue": no_venue,
        "tags": [{"tag": t, "count": n} for t, n in sorted(tags.items(), key=lambda x: (-x[1], x[0].casefold()))[:MAX_TAGS]],
        "authors": [{"name": a, "count": n} for a, n in sorted(authors.items(), key=lambda x: (-x[1], x[0]))[:TOP_AUTHORS]],
        "years": [{"year": y, "count": n} for y, n in sorted(years.items(), reverse=True)],
        "recent_titles": recent,
        "suggested_keywords": keywords,
    }


def resolve_issns(venues: list[dict], oa_params: dict, errors: list, notes: list) -> int:
    """Fill missing ISSNs for the top venues from OpenAlex /sources?search=. Returns calls made."""
    calls = 0
    for v in venues:
        if calls >= ISSN_LOOKUPS:
            break
        if v["issn"]:
            continue
        calls += 1
        params = dict(oa_params)
        params.update({"search": v["name"], "per-page": 5, "select": "display_name,issn,issn_l,type"})
        try:
            resp = wc.http_json(f"{OPENALEX}/sources", params=params)
        except wc.HttpError as exc:
            errors.append({"source": "openalex", "step": "issn", "error": str(exc)})
            notes.append("ISSN resolution stopped after an OpenAlex error; remaining venues keep no ISSN.")
            break
        want = wc.norm_text(v["name"])
        for src in (resp or {}).get("results") or []:
            if wc.norm_text(src.get("display_name")) == want:
                issns = [i.upper() for i in (src.get("issn") or [])]
                if src.get("issn_l") and src["issn_l"].upper() not in issns:
                    issns.insert(0, src["issn_l"].upper())
                if issns:
                    v["issn"] = issns
                    v["issn_source"] = "openalex"
                break
    return calls


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def yaml_str(text: Any) -> str:
    return json.dumps(str(text or ""), ensure_ascii=False)


def render_md(out: dict) -> str:
    lib = out["library"]
    agg = out["aggregates"]
    lines = [f"# Zotero footprint: {lib['kind']} {lib['id']}" + (f", collection {lib['collection']}" if lib.get("collection") else ""), ""]
    lines.append(f"_Generated {out['generated_at']} from the Zotero Web API; the {out['items_fetched']} most recently "
                 f"added items"
                 + (f" of {out['total_results']}" if out.get("total_results") is not None else "")
                 + " (attachments and notes excluded)._")
    lines += ["", f"- **Analyzed:** {agg['analyzed']} items"]
    if agg["years"]:
        lines.append("- **Publication years:** " + " · ".join(f"{y['year']} ({y['count']})" for y in agg["years"][:12]))

    lines += ["", "## Venues", "", "Journals and other venues, with the line to paste into `papers.groups[].journals` "
              "(ISSNs marked OpenAlex were looked up by name; check them):", ""]
    for n, v in enumerate(agg["venues"], 1):
        lines.append(f"{n}. {v['name']} — {v['count']} item{'s' if v['count'] != 1 else ''}, last {v['last_year'] or 'n/a'}")
        if v["issn"]:
            issn = ", ".join(yaml_str(i) for i in v["issn"])
            src = " (OpenAlex)" if v.get("issn_source") == "openalex" else ""
            lines.append(f"   `- {{name: {yaml_str(v['name'])}, issn: [{issn}]}}`{src}")
        else:
            lines.append(f"   `- {{name: {yaml_str(v['name'])}}}` (no ISSN found)")
    if not agg["venues"]:
        lines.append("No venues recorded.")
    if agg["no_venue"]:
        lines.append(f"\nItems without a publication title: {agg['no_venue']}")

    lines += ["", "## Tags", ""]
    lines.append(" · ".join(f"{t['tag']} ({t['count']})" for t in agg["tags"]) or "No tags.")

    lines += ["", "## Suggested keywords", "",
              "Title bigrams after stop-word filtering, with the number of items (candidates only; ask the reader):", ""]
    lines.append(" · ".join(f"{k['phrase']} ({k['count']})" for k in agg["suggested_keywords"]) or "None recurred.")

    lines += ["", "## Frequently read authors", "",
              "Candidates for `people.follow_authors` (ask the reader before adding anyone):", ""]
    for n, a in enumerate(agg["authors"], 1):
        lines.append(f"{n}. {a['name']} — {a['count']} item{'s' if a['count'] != 1 else ''}")
    if not agg["authors"]:
        lines.append("No authors recorded.")

    lines += ["", f"## {len(agg['recent_titles'])} most recently added", ""]
    for n, w in enumerate(agg["recent_titles"], 1):
        parts = [str(w["year"] or "n.d."), w["title"]]
        if w["venue"]:
            parts.append(w["venue"])
        if w["doi"]:
            parts.append(f"https://doi.org/{w['doi']}")
        lines.append(f"{n}. " + " · ".join(parts))

    notes = list(out.get("notes") or [])
    for e in out.get("errors") or []:
        notes.append(f"Error ({e.get('source')}, {e.get('step')}): {e.get('error')}")
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Draft journals, keywords and authors from a Zotero library.")
    who = parser.add_mutually_exclusive_group()
    who.add_argument("--user-id", help="Zotero numeric user id (see zotero.org/settings/keys)")
    who.add_argument("--group-id", help="Zotero group id (public groups need no key)")
    parser.add_argument("--api-key", help="Zotero API key (else ZOTERO_API_KEY or secrets.yaml zotero.api_key)")
    parser.add_argument("--collection", help="Collection key: read only this collection")
    parser.add_argument("--limit", type=int, default=300, help="Most recently added items to read (default 300)")
    parser.add_argument("--out-dir", help="Output folder (default: current folder)")
    wc.add_common_args(parser, window=False)
    return parser


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    args = build_parser().parse_args(argv)
    try:
        if args.limit < 1:
            raise wc.ConfigError("--limit must be at least 1")
        workspace = wc.workspace_dir(args.workspace)
        api_key = args.api_key or wc.get_secret(workspace, "zotero.api_key", "ZOTERO_API_KEY")
        if args.group_id:
            kind, library_id = "groups", str(args.group_id).strip()
        else:
            user_id = args.user_id or wc.get_secret(workspace, "zotero.user_id", "ZOTERO_USER_ID")
            if not user_id:
                raise wc.ConfigError("No Zotero library given: pass --user-id (with an API key) or --group-id, "
                                     "or set zotero.user_id in secrets.yaml / ZOTERO_USER_ID.")
            kind, library_id = "users", str(user_id).strip()
        if not library_id.isdigit():
            raise wc.ConfigError(f"Zotero library id must be numeric, got {library_id!r}")
        profile = {}
        profile_path = wc.profile_path(workspace, args.profile)
        if args.profile or profile_path.exists():
            profile = wc.load_profile(workspace, args.profile)
        oa_params = wc.openalex_params(workspace, profile)
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG

    errors: list[dict] = []
    notes: list[str] = []
    if kind == "users" and not api_key:
        notes.append("No API key: a private user library cannot be read without one.")
    items, total = fetch_items(kind, library_id, args.collection, api_key, args.limit, errors)
    agg = aggregate(items)
    oa_calls = resolve_issns(agg["venues"], oa_params, errors, notes) if agg["venues"] else 0
    out = {
        "generated_at": wc.now_iso(),
        "library": {"kind": kind, "id": library_id, "collection": args.collection},
        "items_fetched": len(items),
        "total_results": total,
        "limit": args.limit,
        "openalex_calls": oa_calls,
        "aggregates": agg,
        "notes": notes,
        "errors": errors,
    }
    out_dir = Path(args.out_dir).expanduser() if args.out_dir else Path.cwd()
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / "zotero_footprint.json", out_dir / "zotero_footprint.md"
    wc.write_json(json_path, out)
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(render_md(out))

    print(f"Zotero footprint: {kind}/{library_id}: {len(items)} items fetched"
          + (f" of {total}" if total is not None else "") + f", {agg['analyzed']} analyzed")
    print("  Top venues: " + "; ".join(f"{v['name']} ({v['count']})" for v in agg["venues"][:6]))
    print("  Top tags: " + "; ".join(f"{t['tag']} ({t['count']})" for t in agg["tags"][:6]))
    print("  Suggested keywords: " + "; ".join(k["phrase"] for k in agg["suggested_keywords"][:6]))
    print(f"  OpenAlex ISSN lookups: {oa_calls}")
    print(f"  Wrote {json_path}")
    print(f"  Wrote {md_path}")
    for e in errors:
        wc.eprint(f"  Error ({e.get('source')}, {e.get('step')}): {e.get('error')}")
    return wc.EXIT_PARTIAL if errors else wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
