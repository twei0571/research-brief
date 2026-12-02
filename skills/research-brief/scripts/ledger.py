#!/usr/bin/env python3
"""Ledger of what earlier briefs reported, and of known conference / funding deadlines.

Files (inside the workspace, never inside the skill folder):
  ledger/reported.jsonl   one JSON object per item sent in a brief
  ledger/deadlines.jsonl  deadline records; the latest record per key wins

Subcommands:
  add-brief      record the items of a brief (idempotent per run_id + item_id)
  seen           which of the given DOIs / URLs / titles were already reported (JSON)
  recent         items from the last N runs (JSON)
  deadline-add   record a deadline (kind conference | funding | opportunity; key = slug of kind + name + what)

`seen` and `deadline-add` also read their values from a JSON file (--from-file), so text copied
from web pages never has to pass through a shell command line.
  deadline-list  upcoming open deadlines (JSON)
  feedback       record "more like / less like" item ids of a brief (ledger/feedback.jsonl)
  feedback-list  recorded feedback of the last N runs (JSON)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

REPORTED_FILE = "reported.jsonl"
DEADLINES_FILE = "deadlines.jsonl"
FEEDBACK_FILE = "feedback.jsonl"
DEADLINE_KINDS = ["conference", "funding", "opportunity"]

_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$")
_ITEM = re.compile(r"^\[([^\]\s]+)\][ \t]+(.+)$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_DOI = re.compile(r"10\.\d{4,9}/[^\s<>\"'\]]+")
_URL = re.compile(r"https?://[^\s<>\"'\]]+", re.I)
_RUN_ID = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}$")
_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_SECTION_LETTER = re.compile(r"^([A-Z])\.\s")
_TITLE_ONLY_LABEL = re.compile(r"also noted.{0,12}title[- ]only", re.I)
_LIST_LINE = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])[ \t]+(.*)$")
_FIRST_MD_LINK = re.compile(r"\[([^\[\]]+)\]\((?:https?://|mailto:)")

# Inline Markdown removed from titles before they go into the ledger.
_MD_LINK = re.compile(r"\[([^\[\]]+)\]\((?:https?://|mailto:)[^\s()<>]*(?:\([^\s()<>]*\)[^\s()<>]*)*\)")
_AUTOLINK = re.compile(r"<((?:https?://|mailto:)[^\s<>]+)>")
_BOLD = re.compile(r"\*\*(?=\S)(.+?)(?<=\S)\*\*")
_ITALIC = re.compile(r"(?<![\w\\])_(?=\S)(.+?)(?<=\S)_(?!\w)")
_ESCAPE = re.compile(r"\\([\\`*_\[\]()<>#|])")


# ---------------------------------------------------------------------------
# Brief parsing (DESIGN.md section 8)
# ---------------------------------------------------------------------------

def plain_inline(text: str) -> str:
    """Drop inline Markdown (links keep their text, emphasis markers go) and collapse spaces."""
    text = _MD_LINK.sub(r"\1", text or "")
    text = _AUTOLINK.sub(r"\1", text)
    text = _BOLD.sub(r"\1", text)
    text = _ITALIC.sub(r"\1", text)
    text = _ESCAPE.sub(r"\1", text)
    return " ".join(text.split())


def _trim_link(value: str) -> str:
    """Remove trailing sentence punctuation and unbalanced closing parentheses."""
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


def parse_brief_items(text: str) -> list[dict]:
    """Items of a brief: `### [ID] title` plus the lines that follow it until the next heading.

    Returns dicts with item_id, title (inline Markdown removed), section (nearest preceding
    `## ` heading), doi (first 10.xxxx/... in the block, normalized), url (first http(s) URL
    in the block) and line (1-based line number of the heading).

    Title-only entries (DESIGN.md 10.4) are recorded the same way. They are the list lines
    that follow a line saying "Also noted (title only)" (as a paragraph, a bold label or a
    heading) and look like `- [Title](https://doi.org/...) · Journal · Online YYYY-MM-DD`;
    their item_id is `<section letter>t<n>` (B1, B2 are items; Bt1, Bt2 are title-only entries).
    A section may be missing from the brief, and any section letter may appear.
    """
    items: list[dict] = []
    section: str | None = None
    current: dict | None = None
    fence: str | None = None
    title_only = False
    counters: dict[str, int] = {}

    def close() -> None:
        if current is not None:
            block = "\n".join(current.pop("block"))
            current["doi"] = first_doi(block)
            current["url"] = first_url(block)
            items.append(current)

    def add_title_only(entry: str, lineno: int) -> None:
        link = _FIRST_MD_LINK.search(entry)
        title = plain_inline(link.group(1)) if link else plain_inline(entry.split(" · ")[0])
        if not title:
            return
        match = _SECTION_LETTER.match(section or "")
        letter = match.group(1) if match else "X"
        counters[letter] = counters.get(letter, 0) + 1
        items.append({"item_id": f"{letter}t{counters[letter]}", "title": title, "section": section,
                      "line": lineno, "doi": first_doi(entry), "url": first_url(entry)})

    for lineno, line in enumerate(text.splitlines(), 1):
        if fence is not None:                      # inside a fenced code block
            if line.strip().startswith(fence):
                fence = None
            if current is not None:
                current["block"].append(line)
            continue
        fence_match = _FENCE.match(line)
        if fence_match:
            fence = fence_match.group(1)[0] * 3
            title_only = False
            if current is not None:
                current["block"].append(line)
            continue
        heading = _HEADING.match(line)
        if heading:
            close()
            current = None
            title_only = False
            level, heading_text = len(heading.group(1)), (heading.group(2) or "").strip()
            if level == 1:
                section = None
            elif level == 2:
                # A bilingual heading ("B. New papers · 新论文") is filed under its first language.
                section = plain_inline(heading_text).split(" · ")[0].strip() or None
            elif level == 3:
                item = _ITEM.match(heading_text)
                if item:
                    current = {"item_id": item.group(1), "title": plain_inline(item.group(2)),
                               "section": section, "line": lineno, "block": [line]}
            if level >= 3 and _TITLE_ONLY_LABEL.search(heading_text) and not _ITEM.match(heading_text):
                title_only = True
            continue
        if _TITLE_ONLY_LABEL.search(line) and not _LIST_LINE.match(line):
            close()                                 # the label ends the item above it
            current = None
            title_only = True
            continue
        if title_only:
            entry = _LIST_LINE.match(line)
            if entry:
                add_title_only(entry.group(1), lineno)
                continue
            if line.strip():                        # other text ends the list
                title_only = False
        if current is not None:
            current["block"].append(line)
    close()
    return items


def title_of_brief(text: str) -> str | None:
    for line in text.splitlines():
        heading = _HEADING.match(line)
        if heading and len(heading.group(1)) == 1:
            return (heading.group(2) or "").strip()
    return None


def infer_run_id(brief: Path, text: str) -> str:
    """runs/<start>_<end>/brief.md gives the run id; otherwise the two dates in the `# ` title."""
    if _RUN_ID.match(brief.parent.name):
        return brief.parent.name
    dates = _ISO_DATE.findall(title_of_brief(text) or "")
    if len(dates) >= 2:
        return f"{dates[0]}_{dates[1]}"
    raise wc.ConfigError(
        f"Cannot tell the run id of {brief}: it is not in runs/<start>_<end>/ and its title has "
        "no start and end dates. Pass --run-id START_END, for example --run-id 2026-11-23_2026-11-29."
    )


# ---------------------------------------------------------------------------
# JSONL storage
# ---------------------------------------------------------------------------

def ledger_dir(workspace: Path) -> Path:
    return workspace / "ledger"


def read_jsonl(path: Path) -> list[dict]:
    """All JSON objects in a JSONL file; malformed lines are skipped with a warning on stderr."""
    records: list[dict] = []
    if not path.exists():
        return records
    with open(path, encoding="utf-8-sig") as fh:
        for number, line in enumerate(fh, 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                wc.eprint(f"Warning: {path} line {number} is not valid JSON; skipped.")
                continue
            if isinstance(obj, dict):
                records.append(obj)
    return records


def append_jsonl(path: Path, records: list[dict]) -> None:
    """Append records, one json.dumps per line, in append mode (never rewrites existing lines)."""
    if not records:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    prefix = ""
    if path.exists() and path.stat().st_size > 0:
        with open(path, "rb") as fh:
            fh.seek(-1, os.SEEK_END)
            if fh.read(1) != b"\n":      # last line was cut off: start on a fresh line
                prefix = "\n"
    payload = "".join(json.dumps(rec, ensure_ascii=False) + "\n" for rec in records)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(prefix + payload)


def print_json(obj: object) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def resolve_input(value: str, workspace: Path) -> Path:
    """A path as given, or relative to the workspace (runs/<id>/brief.md)."""
    path = Path(value).expanduser()
    if path.exists():
        return path.resolve()
    if not path.is_absolute() and (workspace / path).exists():
        return (workspace / path).resolve()
    where = f" (also looked in {workspace / path})" if not path.is_absolute() else ""
    raise wc.ConfigError(f"File not found: {path}{where}")


def read_json_file(value: str, workspace: Path) -> object:
    """The parsed content of a --from-file JSON file."""
    path = resolve_input(value, workspace)
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {path}: {exc}") from None
    except ValueError as exc:
        raise wc.ConfigError(f"{path} is not valid JSON: {exc}") from None


def _string_list(value: object, where: str) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return list(value)
    raise wc.ConfigError(f"{where} must be a string or a list of strings")


# ---------------------------------------------------------------------------
# Matching keys
# ---------------------------------------------------------------------------

def title_key(title: str | None) -> str:
    """Case- and punctuation-insensitive title key that keeps non-Latin letters."""
    return "".join(wc.norm_text(plain_inline(title or "")).split())


def url_key(url: str | None) -> str:
    """Scheme-, www-, fragment- and trailing-slash-insensitive URL key."""
    if not url:
        return ""
    parts = urllib.parse.urlsplit(url.strip())
    host = parts.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    key = host + parts.path.rstrip("/")
    return f"{key}?{parts.query}" if parts.query else key


def slug(text: str) -> str:
    return "-".join(wc.norm_text(text).split())


def deadline_key(kind: str, name: str, what: str) -> str:
    return slug(f"{kind} {name} {what}")


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------

def cmd_add_brief(args: argparse.Namespace, workspace: Path) -> int:
    brief = resolve_input(args.brief, workspace)
    try:
        text = brief.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {brief}: {exc}") from exc
    run_id = (args.run_id or "").strip() or infer_run_id(brief, text)
    parsed = parse_brief_items(text)

    path = ledger_dir(workspace) / REPORTED_FILE
    known = {(r.get("run_id"), r.get("item_id")) for r in read_jsonl(path)}
    recorded_at = wc.now_iso()
    new: list[dict] = []
    duplicates: list[str] = []
    ids_in_brief: set[str] = set()
    skipped = 0
    for item in parsed:
        if item["item_id"] in ids_in_brief:
            duplicates.append(item["item_id"])
            continue
        ids_in_brief.add(item["item_id"])
        if (run_id, item["item_id"]) in known:
            skipped += 1
            continue
        new.append({"run_id": run_id, "item_id": item["item_id"], "section": item["section"],
                    "title": item["title"], "doi": item["doi"], "url": item["url"],
                    "recorded_at": recorded_at})
    append_jsonl(path, new)

    print(f"Brief: {brief}")
    print(f"Run id: {run_id}")
    print(f"Items in brief: {len(parsed)} · added: {len(new)} · already recorded: {skipped}")
    without_link = [rec["item_id"] for rec in new if not rec["doi"] and not rec["url"]]
    if without_link:
        print(f"Note: no DOI or URL found for {', '.join(without_link)}")
    if duplicates:
        wc.eprint(f"Warning: item ids used twice in the brief (only the first was recorded): "
                  f"{', '.join(duplicates)}")
    if not parsed:
        print("Note: no `### [ID] title` items found; nothing to record.")
    print(f"Ledger: {path}")
    return wc.EXIT_OK


def _public(rec: dict) -> dict:
    return {k: rec.get(k) for k in ("run_id", "item_id", "section", "title", "doi", "url", "recorded_at")}


def cmd_seen(args: argparse.Namespace, workspace: Path) -> int:
    values = {"doi": list(args.doi or []), "url": list(args.url or []), "title": list(args.title or [])}
    if args.from_file:
        data = read_json_file(args.from_file, workspace)
        if not isinstance(data, dict) or set(data) - set(values):
            raise wc.ConfigError("--from-file must hold a JSON object with the keys doi, url and/or title, "
                                 'each a string or a list of strings, e.g. {"title": ["..."], "url": ["https://..."]}')
        for key in values:
            values[key] += _string_list(data.get(key), f"{key} in {args.from_file}")
    queries = [(kind, v) for kind in ("doi", "url", "title") for v in values[kind]]
    if not queries:
        raise wc.ConfigError("Give at least one --doi, --url or --title, or a --from-file.")
    path = ledger_dir(workspace) / REPORTED_FILE
    records = read_jsonl(path)
    by_doi: dict[str, list[dict]] = {}
    by_url: dict[str, list[dict]] = {}
    by_title: dict[str, list[dict]] = {}
    for rec in records:
        doi = wc.normalize_doi(rec.get("doi")) or wc.normalize_doi(rec.get("url"))
        if doi:
            by_doi.setdefault(doi, []).append(rec)
        if url_key(rec.get("url")):
            by_url.setdefault(url_key(rec.get("url")), []).append(rec)
        if title_key(rec.get("title")):
            by_title.setdefault(title_key(rec.get("title")), []).append(rec)

    results = []
    for kind, value in queries:
        matches: list[dict] = []
        if kind == "doi":
            key = wc.normalize_doi(value) or ""
            matches = by_doi.get(key, []) if key else []
        elif kind == "url":
            key = url_key(value)
            doi = wc.normalize_doi(value)
            matches = list(by_url.get(key, [])) if key else []
            for rec in by_doi.get(doi or "", []) if doi else []:
                if rec not in matches:
                    matches.append(rec)
        else:
            key = title_key(value)
            matches = by_title.get(key, []) if key else []
        results.append({"type": kind, "value": value, "key": key or None, "seen": bool(matches),
                        "matches": [_public(m) for m in matches]})
    print_json({"ledger": str(path), "records": len(records), "checked": len(results),
                "seen_count": sum(1 for r in results if r["seen"]), "results": results})
    return wc.EXIT_OK


def _run_sort_key(run_id: str, first_recorded: str, first_index: int) -> tuple:
    """Order runs by window end date (from the run id), else by when they were first recorded."""
    when = run_id[-10:] if _RUN_ID.match(run_id or "") else (first_recorded or "")[:10]
    return (when, first_index)


def cmd_recent(args: argparse.Namespace, workspace: Path) -> int:
    if args.runs < 1:
        raise wc.ConfigError("--runs must be at least 1")
    path = ledger_dir(workspace) / REPORTED_FILE
    runs: dict[str, dict] = {}
    for index, rec in enumerate(read_jsonl(path)):
        run_id = str(rec.get("run_id") or "")
        run = runs.setdefault(run_id, {"run_id": run_id, "first_index": index,
                                       "first_recorded": rec.get("recorded_at") or "", "items": []})
        run["items"].append(_public(rec))
    ordered = sorted(runs.values(), reverse=True,
                     key=lambda r: _run_sort_key(r["run_id"], r["first_recorded"], r["first_index"]))
    chosen = ordered[: args.runs]
    print_json({
        "ledger": str(path),
        "runs_requested": args.runs,
        "runs": [{"run_id": r["run_id"], "item_count": len(r["items"]), "items": r["items"]} for r in chosen],
        "item_count": sum(len(r["items"]) for r in chosen),
    })
    return wc.EXIT_OK


def _iso_date(value: str, flag: str) -> dt.date:
    text = (value or "").strip()
    try:
        if len(text) != 10:
            raise ValueError
        return dt.date.fromisoformat(text)
    except ValueError:
        raise wc.ConfigError(f"{flag} must be a date in the form YYYY-MM-DD, got {value!r}") from None


def latest_deadlines(path: Path) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for rec in read_jsonl(path):
        key = rec.get("key") or deadline_key(str(rec.get("kind") or ""), str(rec.get("name") or ""),
                                             str(rec.get("what") or ""))
        latest.pop(key, None)            # re-insert so dict order follows the latest record
        latest[key] = dict(rec, key=key)
    return latest


DEADLINE_FIELDS = ("kind", "name", "what", "date", "url", "checked", "status", "notes")
DEADLINE_STATUSES = ["open", "closed", "changed"]


def _deadline_record(entry: dict, label) -> dict:
    """Validate one deadline (from the command line or a --from-file entry); return the record."""
    def text(field: str) -> str:
        value = entry.get(field)
        if value is not None and not isinstance(value, str):
            raise wc.ConfigError(f"{label(field)} must be text, got {value!r}")
        return (value or "").strip()

    kind, name, what, url = text("kind"), text("name"), text("what"), text("url")
    status = text("status") or "open"
    if kind not in DEADLINE_KINDS:
        raise wc.ConfigError(f"{label('kind')} must be one of {', '.join(DEADLINE_KINDS)}, got {kind!r}")
    if status not in DEADLINE_STATUSES:
        raise wc.ConfigError(f"{label('status')} must be one of {', '.join(DEADLINE_STATUSES)}, got {status!r}")
    if not name or not what:
        raise wc.ConfigError(f"{label('name')} and {label('what')} must not be empty")
    if not re.match(r"^https?://\S+$", url, re.I):
        raise wc.ConfigError(f"{label('url')} must start with http:// or https://, got {url!r}")
    date = _iso_date(text("date"), label("date"))
    checked = _iso_date(text("checked"), label("checked")) if text("checked") else dt.date.today()
    return {"key": deadline_key(kind, name, what), "kind": kind, "name": name, "what": what,
            "date": date.isoformat(), "url": url, "checked": checked.isoformat(), "status": status,
            "notes": text("notes") or None, "recorded_at": wc.now_iso()}


def cmd_deadline_add(args: argparse.Namespace, workspace: Path) -> int:
    flags = {field: getattr(args, field) for field in DEADLINE_FIELDS if field != "status"}
    if args.from_file:
        if any(value is not None for value in flags.values()):
            raise wc.ConfigError("Give either --from-file or the --kind, --name, --what, --date and --url "
                                 "options, not both")
        data = read_json_file(args.from_file, workspace)
        entries = data if isinstance(data, list) else [data]
        if not entries or not all(isinstance(e, dict) for e in entries):
            raise wc.ConfigError("--from-file must hold a JSON object, or a list of objects, with the keys "
                                 f"{', '.join(DEADLINE_FIELDS)} (checked, status and notes are optional)")
        records = []
        for n, entry in enumerate(entries, 1):
            unknown = sorted(set(entry) - set(DEADLINE_FIELDS))
            if unknown:
                raise wc.ConfigError(f"entry {n} in {args.from_file} has unknown keys: {', '.join(unknown)}")
            records.append(_deadline_record(entry, lambda f, n=n: f"{f} (entry {n})"))
    else:
        missing = [f"--{field}" for field in ("kind", "name", "what", "date", "url") if flags[field] is None]
        if missing:
            raise wc.ConfigError("Give --from-file, or all of --kind, --name, --what, --date and --url "
                                 f"(missing: {', '.join(missing)})")
        records = [_deadline_record(dict(flags, status=args.status), lambda f: f"--{f}")]
    path = ledger_dir(workspace) / DEADLINES_FILE
    known = latest_deadlines(path)
    append_jsonl(path, records)
    for record in records:
        previous = known.get(record["key"])
        print(f"Recorded {record['kind']} deadline {record['key']}: {record['date']} ({record['status']})")
        if previous:
            print(f"Replaces the earlier record: {previous.get('date')} ({previous.get('status')}, "
                  f"checked {previous.get('checked')})")
        known[record["key"]] = record
    print(f"Ledger: {path}")
    return wc.EXIT_OK


def cmd_deadline_list(args: argparse.Namespace, workspace: Path) -> int:
    if args.within < 0:
        raise wc.ConfigError("--within must be zero or more days")
    start = _iso_date(args.from_date, "--from") if args.from_date else dt.date.today()
    end = start + dt.timedelta(days=args.within)
    path = ledger_dir(workspace) / DEADLINES_FILE
    rows = []
    for rec in latest_deadlines(path).values():
        if args.kind and rec.get("kind") != args.kind:
            continue
        try:
            when = dt.date.fromisoformat(str(rec.get("date") or ""))
        except ValueError:
            when = None
        if not args.all:
            if when is None or rec.get("status") == "closed" or not (start <= when <= end):
                continue
        rows.append(dict(rec, days_left=(when - start).days if when else None))
    rows.sort(key=lambda r: (r.get("date") is None, str(r.get("date") or ""),
                             str(r.get("kind") or ""), str(r.get("name") or "")))
    print_json({"ledger": str(path), "from": start.isoformat(),
                "to": None if args.all else end.isoformat(), "within_days": args.within,
                "kind": args.kind, "all": bool(args.all), "count": len(rows), "deadlines": rows})
    return wc.EXIT_OK


def _split_ids(values: list[str] | None) -> list[str]:
    ids: list[str] = []
    for value in values or []:
        for part in re.split(r"[,\s]+", value):
            part = part.strip().strip("[]")
            if part and part not in ids:
                ids.append(part)
    return ids


def _latest_run_id(records: list[dict]) -> str | None:
    runs: dict[str, tuple] = {}
    for index, rec in enumerate(records):
        run_id = str(rec.get("run_id") or "")
        if run_id and run_id not in runs:
            runs[run_id] = _run_sort_key(run_id, rec.get("recorded_at") or "", index)
    return max(runs, key=runs.get) if runs else None


def cmd_feedback(args: argparse.Namespace, workspace: Path) -> int:
    more, less = _split_ids(args.more), _split_ids(args.less)
    note = (args.note or "").strip()
    if not (more or less or note):
        raise wc.ConfigError("Give at least one of --more, --less or --note.")
    both = [i for i in more if i.lower() in {j.lower() for j in less}]
    if both:
        raise wc.ConfigError(f"Item ids in both --more and --less: {', '.join(both)}")
    reported = read_jsonl(ledger_dir(workspace) / REPORTED_FILE)
    run_id = (args.run_id or "").strip()
    if run_id.lower() == "latest":
        run_id = _latest_run_id(reported) or ""
        if not run_id:
            raise wc.ConfigError("The ledger has no reported items yet, so there is no latest run. "
                                 "Run add-brief first or pass --run-id.")
    elif not run_id:
        raise wc.ConfigError("--run-id is required (a run id such as 2026-11-23_2026-11-29, or latest).")
    in_run = {str(rec.get("item_id")).lower(): rec for rec in reported if rec.get("run_id") == run_id}
    if not in_run and (more or less):
        wc.eprint(f"Warning: the ledger has no items for run {run_id}; titles and DOIs are left empty.")
    missing: list[str] = []

    def resolve(ids: list[str]) -> list[dict]:
        out = []
        for item_id in ids:
            rec = in_run.get(item_id.lower())
            if rec is None:
                missing.append(item_id)
            out.append({"item_id": rec["item_id"] if rec else item_id,
                        "title": rec.get("title") if rec else None,
                        "doi": rec.get("doi") if rec else None})
        return out

    record = {"run_id": run_id, "more": resolve(more), "less": resolve(less), "note": note or None,
              "recorded_at": wc.now_iso()}
    path = ledger_dir(workspace) / FEEDBACK_FILE
    append_jsonl(path, [record])
    print(f"Recorded feedback for run {run_id}: more {len(more)} · less {len(less)}"
          + (" · note" if note else ""))
    for label, entries in (("more", record["more"]), ("less", record["less"])):
        for entry in entries:
            print(f"  {label}: [{entry['item_id']}] {entry['title'] or '(not in the ledger)'}")
    print(f"Ledger: {path}")
    if missing and run_id in {str(r.get("run_id")) for r in reported}:
        wc.eprint(f"Warning: not recorded for run {run_id}: {', '.join(missing)} "
                  "(check the ids; they were stored without a title)")
        return wc.EXIT_PARTIAL
    return wc.EXIT_OK


def cmd_feedback_list(args: argparse.Namespace, workspace: Path) -> int:
    if args.runs < 1:
        raise wc.ConfigError("--runs must be at least 1")
    path = ledger_dir(workspace) / FEEDBACK_FILE
    records = read_jsonl(path)
    first: dict[str, tuple] = {}
    for index, rec in enumerate(records):
        run_id = str(rec.get("run_id") or "")
        first.setdefault(run_id, _run_sort_key(run_id, rec.get("recorded_at") or "", index))
    chosen = set(sorted(first, key=first.get, reverse=True)[: args.runs])
    rows = [rec for rec in records if str(rec.get("run_id") or "") in chosen]
    print_json({"ledger": str(path), "runs_requested": args.runs, "run_ids": sorted(chosen, reverse=True),
                "count": len(rows), "feedback": rows})
    return wc.EXIT_OK


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ledger.py",
        description="Record what each brief reported, check what was already reported, "
                    "keep track of conference, funding and opportunity deadlines, and store reader feedback.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Examples:\n"
               "  python ledger.py add-brief --brief runs/2026-11-23_2026-11-29/brief.md\n"
               "  python ledger.py seen --doi 10.1029/2026GL000001 --title \"Some title\"\n"
               "  python ledger.py seen --from-file runs/2026-11-23_2026-11-29/seen.json\n"
               "  python ledger.py recent --runs 4\n"
               "  python ledger.py deadline-add --kind conference --name \"EGU27\" "
               "--what \"Abstract submission\" --date 2027-01-15 --url https://example.org/cfp\n"
               "  python ledger.py deadline-add --from-file runs/2026-11-23_2026-11-29/deadlines.json\n"
               "  python ledger.py deadline-list --within 45\n"
               "  python ledger.py feedback --run-id latest --more B2,C1 --less D5 --note \"fewer policy items\"\n"
               "  python ledger.py feedback-list --runs 8\n",
    )
    parser.add_argument("--workspace", help="Workspace folder (default: $WRB_HOME or ~/.research-brief)")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    def with_workspace(p: argparse.ArgumentParser) -> argparse.ArgumentParser:
        p.add_argument("--workspace", default=argparse.SUPPRESS,
                       help="Workspace folder (default: $WRB_HOME or ~/.research-brief)")
        return p

    p = with_workspace(sub.add_parser("add-brief", help="record the items of a brief (idempotent)"))
    p.add_argument("--brief", required=True, help="brief.md (absolute, relative, or relative to the workspace)")
    p.add_argument("--run-id", help="Run id, e.g. 2026-11-23_2026-11-29 (default: the brief's runs/<id>/ "
                                    "folder, else the dates in its title)")
    p.set_defaults(func=cmd_add_brief)

    p = with_workspace(sub.add_parser("seen", help="which DOIs / URLs / titles were already reported (JSON)"))
    p.add_argument("--doi", action="append", help="DOI or https://doi.org/... (repeatable)")
    p.add_argument("--url", action="append", help="URL (repeatable)")
    p.add_argument("--title", action="append", help="Title (repeatable; case and punctuation are ignored)")
    p.add_argument("--from-file", metavar="JSON",
                   help='JSON object {"doi": [...], "url": [...], "title": [...]} (each key optional); '
                        "use it for text copied from web pages")
    p.set_defaults(func=cmd_seen)

    p = with_workspace(sub.add_parser("recent", help="items from the last N runs (JSON)"))
    p.add_argument("--runs", type=int, default=4, help="Number of runs (default 4)")
    p.set_defaults(func=cmd_recent)

    p = with_workspace(sub.add_parser("deadline-add", help="record a conference, funding or opportunity deadline"))
    p.add_argument("--kind", choices=DEADLINE_KINDS)
    p.add_argument("--name", help="Conference or program name")
    p.add_argument("--what", help="Which deadline, e.g. 'Abstract submission'")
    p.add_argument("--date", help="Deadline date YYYY-MM-DD")
    p.add_argument("--url", help="Official page where the date was checked")
    p.add_argument("--checked", help="Date the page was checked, YYYY-MM-DD (default: today)")
    p.add_argument("--status", choices=DEADLINE_STATUSES, default="open")
    p.add_argument("--notes", help="Free text")
    p.add_argument("--from-file", metavar="JSON",
                   help="JSON object, or list of objects, with kind, name, what, date, url and optional "
                        "checked, status and notes; replaces the options above (use it for text copied "
                        "from web pages)")
    p.set_defaults(func=cmd_deadline_add)

    p = with_workspace(sub.add_parser("deadline-list", help="upcoming open deadlines (JSON)"))
    p.add_argument("--within", type=int, default=45, help="Days ahead to include (default 45)")
    p.add_argument("--from", dest="from_date", help="Start date YYYY-MM-DD (default: today)")
    p.add_argument("--kind", choices=DEADLINE_KINDS)
    p.add_argument("--all", action="store_true",
                   help="Every known deadline (latest record per key), including closed and past ones")
    p.set_defaults(func=cmd_deadline_list)

    p = with_workspace(sub.add_parser("feedback", help="record more-like / less-like item ids of a brief"))
    p.add_argument("--run-id", required=True, help="Run id, e.g. 2026-11-23_2026-11-29, or latest")
    p.add_argument("--more", action="append", help="Item ids the reader wants more of, e.g. B2,C1 (repeatable)")
    p.add_argument("--less", action="append", help="Item ids the reader wants less of, e.g. D5 (repeatable)")
    p.add_argument("--note", help="Free text from the reader")
    p.set_defaults(func=cmd_feedback)

    p = with_workspace(sub.add_parser("feedback-list", help="recorded feedback of the last N runs (JSON)"))
    p.add_argument("--runs", type=int, default=8, help="Number of runs (default 8)")
    p.set_defaults(func=cmd_feedback_list)
    return parser


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    args = build_parser().parse_args(argv)
    try:
        return args.func(args, wc.workspace_dir(args.workspace))
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
