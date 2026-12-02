#!/usr/bin/env python3
"""Resolve journal names to ISSNs for profile.yaml.

Usage:
  python resolve_journals.py "Water Resources Research" "Journal of Hydrology" ... [--json OUT]
                             [--workspace W] [--profile P]

For each name: OpenAlex /sources?search= (5 candidates; prefer type "journal", then an exact
case-insensitive name match, then works_count), falling back to Crossref /journals?query=
when OpenAlex fails or has no candidate with an ISSN. Prints a YAML snippet ready to paste
under papers.groups[].journals, followed by one comment line per query with the match and any
ambiguity (the whole output stays valid YAML). --json writes
[{query, best, candidates, ambiguous, notes, errors}].

fetch_papers.py imports ApiClient and resolve_name() from this file.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

OPENALEX_SOURCES = "https://api.openalex.org/sources"
CROSSREF_JOURNALS = "https://api.crossref.org/journals"
SOURCE_SELECT = "id,display_name,issn_l,issn,host_organization_name,works_count,type,homepage_url"
CANDIDATES = 5
ISSN_RE = re.compile(r"^\d{4}-\d{3}[\dX]$")


# ---------------------------------------------------------------------------
# HTTP client with per-service call counts
# ---------------------------------------------------------------------------

class ApiClient:
    """Calls wc.http_json, adds the per-service parameters (API key, optional mailto) and
    counts calls per service. OpenAlex reports a cost per call in meta.cost_usd; it is summed
    so a run can say how much of the shared free daily budget it used."""

    def __init__(self, workspace: Path, profile: dict | None):
        self.service_params = {
            "crossref": wc.crossref_params(profile),
            "openalex": wc.openalex_params(workspace, profile),
        }
        self.calls: dict[str, int] = {}
        self.failures: dict[str, int] = {}
        self.cost_usd: dict[str, float] = {}

    def get(self, service: str, url: str, params: dict | None = None) -> Any:
        merged = dict(params or {})
        merged.update(self.service_params.get(service) or {})
        self.calls[service] = self.calls.get(service, 0) + 1
        try:
            data = wc.http_json(url, params=merged)
        except Exception:
            self.failures[service] = self.failures.get(service, 0) + 1
            raise
        if isinstance(data, dict):
            cost = (data.get("meta") or {}).get("cost_usd")
            if isinstance(cost, (int, float)):
                self.cost_usd[service] = self.cost_usd.get(service, 0.0) + float(cost)
        return data

    def stats(self) -> dict:
        services = sorted(set(self.calls) | {"crossref", "openalex"})
        return {s: {"calls": self.calls.get(s, 0), "failed": self.failures.get(s, 0),
                    "cost_usd": round(self.cost_usd[s], 6) if s in self.cost_usd else None}
                for s in services}

    def summary(self) -> str:
        parts = []
        for service in sorted(set(self.calls) | {"crossref", "openalex"}):
            text = f"{service} {self.calls.get(service, 0)}"
            if self.failures.get(service):
                text += f" ({self.failures[service]} failed)"
            parts.append(text)
        line = ", ".join(parts)
        if "openalex" in self.cost_usd:
            line += f"; OpenAlex-reported cost ${self.cost_usd['openalex']:.4f}"
        return line


# ---------------------------------------------------------------------------
# Candidates and ranking
# ---------------------------------------------------------------------------

def name_key(name: str | None) -> str:
    """Comparable form of a journal name: case, punctuation, '&' vs 'and' and a leading
    'The' do not matter."""
    text = (name or "").casefold().replace("&", " and ")
    words = re.sub(r"[^\w]+", " ", text).replace("_", " ").split()
    if words and words[0] == "the":
        words = words[1:]
    return " ".join(words)


def short_openalex_id(value: str | None) -> str | None:
    if not value:
        return None
    return str(value).rstrip("/").rsplit("/", 1)[-1] or None


def ordered_issns(candidate: dict | None) -> list[str]:
    """ISSN-L first, then the other ISSNs; valid, upper-case, no duplicates."""
    out: list[str] = []
    if not candidate:
        return out
    for value in [candidate.get("issn_l")] + list(candidate.get("issn") or []):
        text = str(value or "").strip().upper()
        if ISSN_RE.match(text) and text not in out:
            out.append(text)
    return out


def openalex_candidate(src: dict) -> dict:
    return {
        "display_name": src.get("display_name"),
        "issn_l": src.get("issn_l"),
        "issn": list(src.get("issn") or []),
        "publisher": src.get("host_organization_name"),
        "openalex_id": short_openalex_id(src.get("id")),
        "works_count": src.get("works_count"),
        "type": src.get("type"),
        "homepage_url": src.get("homepage_url"),
        "source": "openalex",
    }


def crossref_candidate(item: dict) -> dict:
    by_type = {}
    for entry in item.get("issn-type") or []:
        if isinstance(entry, dict) and entry.get("value"):
            by_type.setdefault(entry.get("type"), entry["value"])
    issns = [v for v in (by_type.get("print"), by_type.get("electronic")) if v]
    for value in item.get("ISSN") or []:
        if value not in issns:
            issns.append(value)
    counts = item.get("counts") or {}
    return {
        "display_name": item.get("title"),
        "issn_l": None,                      # Crossref does not report an ISSN-L
        "issn": issns,
        "publisher": item.get("publisher"),
        "openalex_id": None,
        "works_count": counts.get("total-dois"),
        "type": "journal",                   # /journals lists journals only
        "homepage_url": None,
        "source": "crossref",
    }


def rank(query: str, candidates: list[dict]) -> list[dict]:
    """Journal type first, then exact name match, then having an ISSN, then works_count."""
    qkey = name_key(query)

    def key(c: dict) -> tuple:
        return (c.get("type") == "journal", name_key(c.get("display_name")) == qkey,
                bool(ordered_issns(c)), c.get("works_count") or 0)

    return sorted(candidates, key=key, reverse=True)


def assess(query: str, ranked: list[dict]) -> tuple[bool, list[str]]:
    """Return (ambiguous, notes) for a ranked candidate list."""
    if not ranked:
        return True, ["no match"]
    qkey = name_key(query)
    best = ranked[0]
    notes: list[str] = []
    exact = [c for c in ranked if name_key(c.get("display_name")) == qkey]
    exact_journals = [c for c in exact if c.get("type") == "journal"]
    if name_key(best.get("display_name")) != qkey:
        note = f"no exact name match; best guess {best.get('display_name')!r}"
        if exact:
            note += (f"; the exact name {exact[0].get('display_name')!r} is of type "
                     f"{exact[0].get('type')!r}")
        others = [c.get("display_name") for c in ranked[1:4] if c.get("display_name") and c not in exact]
        if others:
            note += "; other candidates: " + "; ".join(repr(o) for o in others)
        notes.append(note)
    if len(exact_journals) > 1:
        described = [f"{c.get('display_name')} ({c.get('publisher') or 'publisher unknown'}, "
                     f"ISSN {', '.join(ordered_issns(c)) or 'none'})" for c in exact_journals]
        notes.append(f"{len(exact_journals)} journals share this name: " + "; ".join(described))
    if best.get("type") != "journal":
        notes.append(f"best match is of type {best.get('type')!r}, not a journal")
    if not ordered_issns(best):
        notes.append("best match has no ISSN")
    return bool(notes), notes


def resolve_name(api: ApiClient, query: str) -> dict:
    """Resolve one journal name. Never raises for HTTP problems; they go to `errors`."""
    result: dict = {"query": query, "best": None, "candidates": [], "ambiguous": True,
                    "notes": [], "errors": []}
    candidates: list[dict] = []
    try:
        data = api.get("openalex", OPENALEX_SOURCES,
                       {"search": query, "per-page": CANDIDATES, "select": SOURCE_SELECT})
        candidates = [openalex_candidate(s) for s in (data.get("results") or [])
                      if isinstance(s, dict)]
    except Exception as exc:  # HttpError or an unexpected network exception
        result["errors"].append(f"OpenAlex sources search failed: {exc}")
    if not any(ordered_issns(c) for c in candidates):
        try:
            data = api.get("crossref", CROSSREF_JOURNALS, {"query": query, "rows": CANDIDATES})
            fallback = [crossref_candidate(i) for i in ((data.get("message") or {}).get("items") or [])
                        if isinstance(i, dict)]
            if fallback:
                candidates = fallback
        except Exception as exc:
            result["errors"].append(f"Crossref journals search failed: {exc}")
    ranked = rank(query, candidates)
    result["candidates"] = ranked
    result["best"] = ranked[0] if ranked else None
    result["ambiguous"], result["notes"] = assess(query, ranked)
    return result


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def yaml_entry(result: dict) -> list[str]:
    best = result.get("best")
    issns = ordered_issns(best)
    query = result["query"].strip()
    name = (best or {}).get("display_name") or query
    # Exact match: keep the user's spelling ("Resources, Conservation and Recycling" rather than
    # OpenAlex's "Resources Conservation and Recycling") unless it was typed all in lower case.
    if best and name_key(name) == name_key(query) and query != query.lower():
        name = query
    lines = [f"- name: {json.dumps(name, ensure_ascii=False)}"]
    if issns:
        lines.append(f"  issn: [{', '.join(json.dumps(i) for i in issns)}]")
    else:
        lines.append("  issn: []  # not resolved: add the ISSN by hand")
    return lines


def describe(result: dict) -> str:
    best = result.get("best")
    if not best:
        text = f"# {result['query']} -> NOT FOUND"
    else:
        works = best.get("works_count")
        bits = [best.get("display_name") or "?", best.get("publisher") or "publisher unknown",
                "ISSN " + (", ".join(ordered_issns(best)) or "none")]
        if best.get("openalex_id"):
            bits.append(f"OpenAlex {best['openalex_id']}")
        if isinstance(works, int):
            bits.append(f"{works:,} works")
        bits.append(f"via {best.get('source')}")
        text = f"# {result['query']} -> " + " | ".join(bits)
    if result.get("ambiguous") and best:
        text += " | CHECK: " + "; ".join(result["notes"])
    elif result.get("notes") and not best:
        text += " | " + "; ".join(result["notes"])
    if result.get("errors"):
        text += " | errors: " + "; ".join(result["errors"])
    return text


def load_profile_optional(workspace: Path, profile_arg: str | None) -> dict | None:
    """Used for services.contact_email only. Setup runs before the profile exists, so a
    missing (or still half-written) default profile is not an error."""
    if profile_arg:
        return wc.load_profile(workspace, profile_arg)
    path = wc.profile_path(workspace)
    if not path.exists():
        return None
    try:
        return wc.load_yaml(path)
    except wc.ConfigError as exc:
        wc.eprint(f"Note: ignoring the profile ({exc})")
        return None


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(description="Resolve journal names to ISSNs (OpenAlex, Crossref).")
    parser.add_argument("names", nargs="+", help="Journal names, e.g. \"Water Resources Research\"")
    parser.add_argument("--json", dest="json_out", help="Also write the full results to this JSON file")
    wc.add_common_args(parser, window=False)
    args = parser.parse_args(argv)
    try:
        workspace = wc.workspace_dir(args.workspace)
        profile = load_profile_optional(workspace, args.profile)
        api = ApiClient(workspace, profile)
        names = [n.strip() for n in args.names if n and n.strip()]
        if not names:
            raise wc.ConfigError("Give at least one journal name")
        results = [resolve_name(api, name) for name in names]
    except wc.ConfigError as exc:
        wc.eprint(f"Configuration error: {exc}")
        return wc.EXIT_CONFIG

    print("# Paste under papers.groups[].journals in profile.yaml")
    for result in results:
        print("\n".join(yaml_entry(result)))
    print("")
    for result in results:
        print(describe(result))
    print(f"# HTTP calls: {api.summary()}")
    if args.json_out:
        out = Path(args.json_out).expanduser().resolve()
        wc.write_json(out, results)
        print(f"# Wrote {out}")
    return wc.EXIT_PARTIAL if any(r["errors"] for r in results) else wc.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
