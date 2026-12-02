#!/usr/bin/env python3
"""Export the references of a brief as RIS and BibTeX files.

For every item of the brief (`### [ID] title`) and every "Also noted (title only)" entry
that has a DOI, ask https://doi.org/<doi> for the citation record by content negotiation
(Accept: application/x-research-info-systems and application/x-bibtex). Items without a
DOI get a minimal record built from the brief (title, URL, year). Writes references.ris
and references.bib next to the brief (or in --out-dir); import them into Zotero, EndNote
or Mendeley. Exit 1 when a DOI lookup failed; the file then holds a minimal record for it.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

HOST = "doi.org"
TIMEOUT = 20
RETRIES = 3
RIS_ACCEPT = "application/x-research-info-systems"
BIB_ACCEPT = "application/x-bibtex"

EPILOG = """\
Network: this script calls only doi.org. If it runs in a sandbox, allow outbound access to doi.org.

Example:
  python export_references.py --brief runs/2026-11-23_2026-11-29/brief.md
"""

# --- brief parsing (the same rules as ledger.py, copied so the script stands alone) ---------
_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_ITEM = re.compile(r"^\[([^\]\s]+)\][ \t]+(.+)$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_DOI = re.compile(r"10\.\d{4,9}/[^\s<>\"'\]]+")
_URL = re.compile(r"https?://[^\s<>\"'\]]+", re.I)
_ISO_DATE = re.compile(r"\b(\d{4})-\d{2}-\d{2}\b")
_MD_LINK = re.compile(r"\[([^\[\]]+)\]\((?:https?://|mailto:)[^\s()<>]*(?:\([^\s()<>]*\)[^\s()<>]*)*\)")
_AUTOLINK = re.compile(r"<((?:https?://|mailto:)[^\s<>]+)>")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC = re.compile(r"(?<![\w\\])_(?=\S)(.+?)(?<=\S)_(?!\w)")
_ESCAPE = re.compile(r"\\([\\`*_\[\]()<>#|])")
_NOTED = re.compile(r"^\s*(?:[-*]\s+)?[*_]*also noted\b", re.I)
_NOTED_ENTRY = re.compile(r"^\s*[-*]\s+\[([^\[\]]+)\]\((https?://[^\s()<>]+(?:\([^\s()<>]*\)[^\s()<>]*)*)\)(.*)$")


def plain_inline(text: str) -> str:
    text = _MD_LINK.sub(r"\1", text or "")
    text = _AUTOLINK.sub(r"\1", text)
    text = _BOLD.sub(r"\1", text)
    text = _ITALIC.sub(r"\1", text)
    text = _ESCAPE.sub(r"\1", text)
    return " ".join(text.split())


def _trim_link(value: str) -> str:
    while value:
        last = value[-1]
        if last in ".,;:!?*'\"":
            value = value[:-1]
        elif last == ")" and value.count("(") < value.count(")"):
            value = value[:-1]
        else:
            break
    return value


def first_doi(text: str) -> str | None:
    for match in _DOI.finditer(text):
        doi = wc.normalize_doi(_trim_link(match.group(0)))
        if doi:
            return doi
    return None


def first_url(text: str) -> str | None:
    for match in _URL.finditer(text):
        url = _trim_link(match.group(0))
        if len(url) > len("https://"):
            return url
    return None


def parse_references(text: str) -> list[dict]:
    """Items and title-only entries: dicts with ref_id, title, doi, url, year, journal, kind."""
    refs: list[dict] = []
    current: dict | None = None
    noted = False
    fence: str | None = None
    counter = {"noted": 0}

    def close() -> None:
        if current is not None:
            block = "\n".join(current.pop("block"))
            current["doi"] = first_doi(block)
            current["url"] = first_url(block)
            m = _ISO_DATE.search(block)
            current["year"] = m.group(1) if m else None
            current["journal"] = None
            current["kind"] = "item"
            refs.append(current)

    for line in text.splitlines():
        if fence is not None:
            if line.strip().startswith(fence):
                fence = None
            if current is not None:
                current["block"].append(line)
            continue
        fence_match = _FENCE.match(line)
        if fence_match:
            fence = fence_match.group(1)[0] * 3
            if current is not None:
                current["block"].append(line)
            continue
        heading = _HEADING.match(line)
        if heading:
            close()
            current = None
            noted = False
            level, heading_text = len(heading.group(1)), (heading.group(2) or "").strip()
            if level == 3:
                item = _ITEM.match(heading_text)
                if item:
                    current = {"ref_id": item.group(1), "title": plain_inline(item.group(2)),
                               "block": [line]}
            continue
        if _NOTED.match(line):
            close()
            current = None
            noted = True
            continue
        if noted:
            entry = _NOTED_ENTRY.match(line)
            if entry:
                counter["noted"] += 1
                url = _trim_link(entry.group(2))
                rest = entry.group(3)
                parts = [p.strip() for p in rest.split("·") if p.strip()]
                m = _ISO_DATE.search(rest)
                refs.append({"ref_id": f"noted{counter['noted']}", "title": plain_inline(entry.group(1)),
                             "doi": first_doi(url), "url": url, "year": m.group(1) if m else None,
                             "journal": plain_inline(parts[0]) if parts and not _ISO_DATE.search(parts[0]) else None,
                             "kind": "title_only"})
            elif line.strip() and not line.lstrip().startswith(("-", "*")):
                noted = False
            continue
        if current is not None:
            current["block"].append(line)
    close()
    return refs


# --- network -------------------------------------------------------------------------------
def fetch_record(doi: str, accept: str) -> str:
    """GET https://doi.org/<doi> with content negotiation; raises wc.HttpError."""
    url = f"https://{HOST}/{doi}"
    last: wc.HttpError | None = None
    for attempt in range(RETRIES):
        request = urllib.request.Request(url, headers={"User-Agent": wc.USER_AGENT, "Accept": accept})
        wait = 2 * (3 ** attempt)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as resp:
                return resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = wc.HttpError(exc.code, url, str(exc.reason))
            if exc.code not in (429, 500, 502, 503, 504):
                break
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after and retry_after.isdigit():
                wait = min(int(retry_after), 60)
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = wc.HttpError(None, url, str(getattr(exc, "reason", exc)))
        if attempt < RETRIES - 1:
            time.sleep(wait)
    assert last is not None
    raise last


def valid_ris(text: str) -> bool:
    return bool(re.match(r"\s*TY\s{1,2}-", text))


def valid_bib(text: str) -> bool:
    return text.lstrip().startswith("@")


# --- minimal records -----------------------------------------------------------------------
def bib_key(ref: dict, used: set[str]) -> str:
    base = re.sub(r"[^A-Za-z0-9]+", "", ref["title"])[:20] or "item"
    key = f"{base}{ref.get('year') or ''}"
    n, unique = 2, key
    while unique in used:
        unique, n = f"{key}{n}", n + 1
    used.add(unique)
    return unique


def bib_escape(value: str) -> str:
    return value.replace("{", "\\{").replace("}", "\\}")


def minimal_ris(ref: dict, note: str | None = None) -> str:
    lines = ["TY  - JOUR" if ref.get("doi") else "TY  - ELEC", f"TI  - {ref['title']}"]
    if ref.get("journal"):
        lines.append(f"JO  - {ref['journal']}")
    if ref.get("year"):
        lines.append(f"PY  - {ref['year']}")
    if ref.get("doi"):
        lines.append(f"DO  - {ref['doi']}")
    if ref.get("url"):
        lines.append(f"UR  - {ref['url']}")
    if note:
        lines.append(f"N1  - {note}")
    lines.append("ER  - ")
    return "\n".join(lines) + "\n"


def minimal_bib(ref: dict, used: set[str]) -> str:
    fields = [("title", ref["title"]), ("journal", ref.get("journal")), ("year", ref.get("year")),
              ("doi", ref.get("doi")), ("url", ref.get("url"))]
    kind = "article" if ref.get("doi") and ref.get("journal") else "misc"
    body = ",\n".join(f"  {k} = {{{bib_escape(str(v))}}}" for k, v in fields if v)
    return f"@{kind}{{{bib_key(ref, used)},\n{body}\n}}\n"


# --- main ----------------------------------------------------------------------------------
def export(brief: Path, out_dir: Path) -> int:
    try:
        text = brief.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise wc.ConfigError(f"Brief not found: {brief}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {brief}: {exc}") from None
    refs = parse_references(text)
    ris_parts: list[str] = []
    bib_parts: list[str] = []
    used_keys: set[str] = set()
    cache: dict[str, tuple[str | None, str | None]] = {}
    failed: list[tuple[str, str]] = []
    n_doi = n_minimal = 0

    for ref in refs:
        doi = ref["doi"]
        if not doi:
            n_minimal += 1
            ris_parts.append(minimal_ris(ref))
            bib_parts.append(minimal_bib(ref, used_keys))
            continue
        if doi not in cache:
            ris = bib = None
            errors = []
            for accept, check, slot in ((RIS_ACCEPT, valid_ris, "ris"), (BIB_ACCEPT, valid_bib, "bib")):
                try:
                    body = fetch_record(doi, accept)
                    if not check(body):
                        raise wc.HttpError(None, f"https://{HOST}/{doi}",
                                           f"the response is not in {slot.upper()} format")
                    if slot == "ris":
                        ris = body
                    else:
                        bib = body
                except wc.HttpError as exc:
                    errors.append(f"{slot.upper()}: {exc}")
            cache[doi] = (ris, bib)
            if errors:
                failed.append((doi, "; ".join(errors)))
        ris, bib = cache[doi]
        n_doi += 1
        ris_parts.append((ris.strip() + "\n") if ris else minimal_ris(ref, "Minimal record: the DOI lookup failed"))
        bib_parts.append((bib.strip() + "\n") if bib else minimal_bib(ref, used_keys))

    out_dir.mkdir(parents=True, exist_ok=True)
    ris_path, bib_path = out_dir / "references.ris", out_dir / "references.bib"
    ris_path.write_text("\n".join(ris_parts), encoding="utf-8")
    bib_path.write_text("\n".join(bib_parts), encoding="utf-8")

    print(f"References: {len(refs)} entries ({sum(1 for r in refs if r['kind'] == 'title_only')} title-only), "
          f"{len(cache)} unique DOIs")
    print(f"  Citation records from doi.org: {len(cache) - len(failed)} of {len(cache)}; "
          f"minimal records (no DOI): {n_minimal}")
    print(f"  Wrote {ris_path}")
    print(f"  Wrote {bib_path}")
    for doi, message in failed:
        wc.eprint(f"  Failed: {doi}: {message}")
    return wc.EXIT_PARTIAL if failed else wc.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="export_references.py",
        description="Write references.ris and references.bib for the items of a brief (DOI content negotiation).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG)
    parser.add_argument("--brief", required=True, help="brief.md")
    parser.add_argument("--out-dir", help="Folder for the two files (default: the brief's folder)")
    args = parser.parse_args(argv)
    brief = Path(args.brief).expanduser()
    out_dir = Path(args.out_dir).expanduser() if args.out_dir else brief.resolve().parent
    try:
        return export(brief, out_dir)
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
