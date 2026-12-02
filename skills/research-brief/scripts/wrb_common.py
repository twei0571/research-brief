"""Shared helpers for the research-brief scripts.

Standard library only, plus PyYAML for reading profile.yaml / secrets.yaml.
Every script in this folder imports this module after putting its own folder
on sys.path, so the scripts also work under `python -I` (isolated mode).
"""
from __future__ import annotations

import datetime as dt
import html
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
from typing import Any, Iterable

VERSION = "0.1.0"
REPO_URL = "https://github.com/twei0571/research-brief"
USER_AGENT = f"research-brief/{VERSION} (+{REPO_URL})"
DEFAULT_WORKSPACE = Path.home() / ".research-brief"

EXIT_OK = 0        # everything worked
EXIT_PARTIAL = 1   # output written, but at least one source failed
EXIT_CONFIG = 2    # bad arguments, missing profile, invalid configuration

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WINDOW_MODES = ["previous_week", "previous_two_weeks", "previous_month", "last_n_days"]


class ConfigError(Exception):
    """Raised for user-fixable configuration problems (exit code 2)."""


class HttpError(Exception):
    def __init__(self, status: int | None, url: str, message: str):
        host = urllib.parse.urlsplit(url).hostname or "the service"
        hint = f" If this runs in a sandbox, allow outbound access to {host}." if status is None else ""
        super().__init__(f"HTTP {status} for {url}: {message}{hint}")
        self.status = status
        self.url = url
        self.message = message
        self.host = host


# ---------------------------------------------------------------------------
# Console output
# ---------------------------------------------------------------------------

def eprint(*args: Any) -> None:
    print(*args, file=sys.stderr)


def configure_stdout() -> None:
    """Make stdout/stderr UTF-8 so titles with non-ASCII characters never crash on Windows."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Workspace, profile, secrets
# ---------------------------------------------------------------------------

def workspace_dir(arg: str | None = None) -> Path:
    """Workspace = folder holding profile.yaml, secrets.yaml, ledger/ and runs/.

    Resolution order: --workspace argument, WRB_HOME environment variable,
    ~/.research-brief.
    """
    if arg:
        return Path(arg).expanduser().resolve()
    env = os.environ.get("WRB_HOME")
    if env:
        return Path(env).expanduser().resolve()
    return DEFAULT_WORKSPACE


def run_file(workspace: Path, value: str, label: str) -> Path:
    """A file the delivery scripts may send: it must be inside <workspace>/runs/.

    A relative path is taken from the current folder, or else from the workspace.
    """
    path = Path(value).expanduser()
    if not path.is_absolute() and not path.exists() and (workspace / path).exists():
        path = workspace / path
    resolved = path.resolve()
    runs = (workspace / "runs").resolve()
    if runs not in resolved.parents:
        raise ConfigError(f"{label} {path} is not inside the run folders ({runs}); the delivery scripts "
                          "send only files from a run folder")
    return resolved


def load_yaml(path: Path) -> dict:
    try:
        import yaml  # type: ignore
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise ConfigError("PyYAML is required. Install it with: python -m pip install pyyaml") from exc
    try:
        with open(path, encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{path} is not valid YAML: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise ConfigError(f"{path} is not UTF-8 text; re-save it with UTF-8 encoding") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path} must contain a YAML mapping at the top level")
    return data


def profile_path(workspace: Path, profile: str | None = None) -> Path:
    return Path(profile).expanduser().resolve() if profile else workspace / "profile.yaml"


def load_profile(workspace: Path, profile: str | None = None) -> dict:
    path = profile_path(workspace, profile)
    if not path.exists():
        raise ConfigError(
            f"No profile found at {path}. Run the setup first "
            "(ask your AI agent: 'set up my weekly research brief')."
        )
    return load_yaml(path)


def load_secrets(workspace: Path) -> dict:
    path = workspace / "secrets.yaml"
    return load_yaml(path) if path.exists() else {}


def get_secret(workspace: Path, key: str, env_name: str | None = None) -> str | None:
    """Environment variable first, then workspace/secrets.yaml (dotted keys allowed, e.g. 'smtp.host')."""
    if env_name and os.environ.get(env_name):
        return os.environ[env_name]
    node: Any = load_secrets(workspace)
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return None if node in (None, "") else str(node)


def get_path(data: dict, dotted: str, default: Any = None) -> Any:
    """Safe nested lookup: get_path(profile, 'papers.discovery.enabled', True)."""
    node: Any = data
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node or node[part] is None:
            return default
        node = node[part]
    return node


def ensure_run_dir(workspace: Path, run_id: str) -> Path:
    path = workspace / "runs" / run_id
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------------------
# Dates and the coverage window
# ---------------------------------------------------------------------------

def parse_date(value: str | dt.date | None) -> dt.date | None:
    if value is None or value == "":
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y/%m/%d", "%b %d, %Y", "%B %d, %Y", "%d %B %Y", "%d %b %Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    match = re.match(r"^(\d{4})-(\d{2})-(\d{2})", text)  # ISO datetime
    if match:
        return dt.date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    raise ValueError(f"Unrecognized date: {value!r}")


def coverage_window(run_date: dt.date | None = None, mode: str = "previous_week",
                    week_starts: str = "monday", days: int = 7) -> dict:
    """Return the coverage window for a run.

    previous_week       the last complete week before the week containing run_date
    previous_two_weeks  the two complete weeks before the week containing run_date
    previous_month      the previous calendar month
    last_n_days         the `days` days ending yesterday
    """
    run_date = run_date or dt.date.today()
    mode = (mode or "previous_week").lower()
    if mode not in WINDOW_MODES:
        raise ConfigError(f"brief.window must be one of {WINDOW_MODES}, got {mode!r}")
    first_day = str(week_starts or "monday").lower()
    if first_day not in WEEKDAYS:
        raise ConfigError(f"brief.week_starts must be one of {WEEKDAYS}, got {week_starts!r}")
    start_idx = WEEKDAYS.index(first_day)
    this_week_start = run_date - dt.timedelta(days=(run_date.weekday() - start_idx) % 7)
    if mode == "previous_week":
        start, end = this_week_start - dt.timedelta(days=7), this_week_start - dt.timedelta(days=1)
    elif mode == "previous_two_weeks":
        start, end = this_week_start - dt.timedelta(days=14), this_week_start - dt.timedelta(days=1)
    elif mode == "previous_month":
        first_this_month = run_date.replace(day=1)
        end = first_this_month - dt.timedelta(days=1)
        start = end.replace(day=1)
    else:
        if days < 1:
            raise ConfigError("brief.days must be >= 1")
        end = run_date - dt.timedelta(days=1)
        start = end - dt.timedelta(days=days - 1)
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "run_date": run_date.isoformat(),
        "mode": mode,
        "label": f"{start.isoformat()} to {end.isoformat()}",
        "run_id": f"{start.isoformat()}_{end.isoformat()}",
    }


def window_from_args(args: Any, profile: dict | None) -> dict:
    """Use --start/--end when both are given, otherwise compute from the profile (and --date)."""
    start_arg, end_arg = getattr(args, "start", None), getattr(args, "end", None)
    if bool(start_arg) != bool(end_arg):
        raise ConfigError("--start and --end must be given together")
    try:
        run_date = parse_date(getattr(args, "date", None))
        if start_arg and end_arg:
            start, end = parse_date(start_arg), parse_date(end_arg)
            if start is None or end is None or start > end:
                raise ConfigError("--start must be on or before --end")
            run_date = run_date or dt.date.today()
            return {
                "start": start.isoformat(), "end": end.isoformat(), "run_date": run_date.isoformat(),
                "mode": "explicit", "label": f"{start.isoformat()} to {end.isoformat()}",
                "run_id": f"{start.isoformat()}_{end.isoformat()}",
            }
        profile = profile or {}
        mode, days = window_mode_for(profile)
        return coverage_window(run_date, mode, get_path(profile, "brief.week_starts", "monday"), days)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc


CADENCE_WINDOWS = {
    "daily": ("last_n_days", 1),
    "weekly": ("previous_week", 7),
    "biweekly": ("previous_two_weeks", 14),
    "monthly": ("previous_month", 30),
}


def window_mode_for(profile: dict) -> tuple[str, int]:
    """(window mode, days): an explicit brief.window wins, else schedule.cadence decides, else weekly."""
    explicit = get_path(profile, "brief.window")
    if explicit:
        return str(explicit), int(get_path(profile, "brief.days", 7))
    cadence = str(get_path(profile, "schedule.cadence", "weekly") or "weekly").lower()
    if cadence not in CADENCE_WINDOWS:
        raise ConfigError(f"schedule.cadence must be one of {list(CADENCE_WINDOWS)}, got {cadence!r}")
    mode, days = CADENCE_WINDOWS[cadence]
    return mode, int(get_path(profile, "brief.days", days))


def add_common_args(parser: Any, window: bool = True) -> None:
    parser.add_argument("--workspace", help="Workspace folder (default: $WRB_HOME or ~/.research-brief)")
    parser.add_argument("--profile", help="Profile YAML (default: <workspace>/profile.yaml)")
    if window:
        parser.add_argument("--start", help="Window start YYYY-MM-DD (overrides the profile window)")
        parser.add_argument("--end", help="Window end YYYY-MM-DD (overrides the profile window)")
        parser.add_argument("--date", help="Pretend today is YYYY-MM-DD when computing the window")
        parser.add_argument("--run-dir", help="Folder for outputs (default: <workspace>/runs/<start>_<end>)")


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------

_SECRET_PARAMS = re.compile(r"((?:api_key|mailto)=)[^&\s]+", re.I)
_BUDGET_WORDS = re.compile(r"budget|quota|exhausted|daily limit|credits", re.I)


def redact_url(url: str) -> str:
    """Hide API keys and contact emails before a URL goes into a message or a file."""
    return _SECRET_PARAMS.sub(r"\1REDACTED", url)


def http_json(url: str, params: dict | None = None, data: Any = None, headers: dict | None = None,
              method: str | None = None, retries: int = 3, timeout: int = 40,
              safe: str = ":|,/") -> Any:
    """GET (or POST when `data` is given) a URL and decode JSON, with retries.

    Retries on network errors (including failures while reading the body), HTTP 429 and 5xx,
    with backoff (honors Retry-After up to 60 s). A 429 that signals an exhausted daily budget,
    or asks to wait more than 60 s, is not retried. Raises HttpError when all attempts fail;
    its message never contains API keys or contact emails.
    """
    if params:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")}, safe=safe)
        url = f"{url}{'&' if '?' in url else '?'}{query}"
    shown_url = redact_url(url)
    body = None
    hdrs = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if data is not None:
        body = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    last: Exception | None = None
    for attempt in range(retries):
        request = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            last = HttpError(exc.code, shown_url, redact_url(detail or str(exc.reason)))
            if exc.code not in (429, 500, 502, 503, 504):
                break
            wait = 2 * (3 ** attempt)
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if exc.code == 429 and (_BUDGET_WORDS.search(detail or "")
                                    or (retry_after and retry_after.isdigit() and int(retry_after) > 60)):
                break
            if retry_after and retry_after.isdigit():
                wait = min(int(retry_after), 60)
        except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError) as exc:
            # URLError, timeouts, TLS errors, IncompleteRead while reading the body, bad JSON.
            last = HttpError(None, shown_url, redact_url(str(exc)))
            wait = 2 * (3 ** attempt)
        if attempt < retries - 1:
            time.sleep(wait)
    assert last is not None
    raise last


def crossref_params(profile: dict | None) -> dict:
    """Crossref 'polite pool' parameter, only if the user chose to set a contact email."""
    email = get_path(profile or {}, "services.contact_email")
    return {"mailto": email} if email else {}


def openalex_params(workspace: Path, profile: dict | None) -> dict:
    """OpenAlex API key (env OPENALEX_API_KEY or secrets.yaml openalex_api_key) and optional mailto."""
    params: dict = {}
    key = get_secret(workspace, "openalex_api_key", "OPENALEX_API_KEY")
    if key:
        params["api_key"] = key
    email = get_path(profile or {}, "services.contact_email")
    if email:
        params["mailto"] = email
    return params


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

_NON_WORD = re.compile(r"[^\w]+", re.UNICODE)


def norm_text(text: str | None) -> str:
    """Lowercase, turn punctuation/hyphens/underscores into spaces, collapse whitespace."""
    if not text:
        return ""
    return " ".join(_NON_WORD.sub(" ", text.casefold()).replace("_", " ").split())


_VOWELS = set("aeiou")


def _number_variants(word: str) -> str:
    """Regex for the last word of a keyword that matches its singular and plural forms."""
    if len(word) > 4 and word.endswith("ies"):                       # estuaries -> estuary
        return re.escape(word[:-3]) + "(?:y|ies)"
    if len(word) > 2 and word.endswith("y") and word[-2] not in _VOWELS:  # estuary -> estuaries
        return re.escape(word[:-1]) + "(?:y|ies)"
    if len(word) > 4 and word.endswith("sis"):                       # analysis -> analyses
        return re.escape(word[:-2]) + "(?:is|es)"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):  # minerals -> mineral
        return re.escape(word[:-1]) + "(?:s|es)?"
    return re.escape(word) + "(?:s|es)?"                             # mineral -> minerals


def keyword_pattern(keyword: str) -> re.Pattern | None:
    """Phrase pattern that tolerates case, hyphen/space differences and singular/plural forms."""
    words = norm_text(keyword).split()
    if not words:
        return None
    body = r"\s+".join([re.escape(w) for w in words[:-1]] + [_number_variants(words[-1])])
    return re.compile(r"(?<!\w)" + body + r"(?!\w)")


def keyword_hits(normalized_text: str, keywords: Iterable[str]) -> list[str]:
    """Return the keywords (as written in the profile) that occur in already-normalized text."""
    hits = []
    for kw in keywords:
        pat = keyword_pattern(kw)
        if pat and pat.search(normalized_text):
            hits.append(kw)
    return hits


def norm_title(title: str | None) -> str:
    """Deduplication key: casefolded letters and digits of any script (keeps Chinese, Greek)."""
    return re.sub(r"[\W_]+", "", (title or "").casefold())


def normalize_doi(value: str | None) -> str | None:
    """'https://doi.org/10.1/X', 'doi.org/10.1/X', 'doi:10.1/X', '10.1/X' -> '10.1/x' (else None)."""
    if not value:
        return None
    text = urllib.parse.unquote(str(value).strip()).lstrip("([<").rstrip(">")
    text = re.sub(r"^(?:https?://)?(?:www\.|dx\.)?doi\.org/", "", text, flags=re.I)
    text = re.sub(r"^doi:\s*", "", text, flags=re.I)
    text = text.strip().rstrip(".,;")
    while text.endswith(")") and text.count("(") < text.count(")"):  # "(doi:10.1/x)" -> keep balanced parens
        text = text[:-1].rstrip(".,;")
    return text.lower() if re.match(r"^10\.\d{4,9}/\S+$", text) else None


def doi_url(doi: str | None) -> str | None:
    return f"https://doi.org/{doi}" if doi else None


# Inline tags are removed without a space (CO<sub>2</sub> -> CO2, <span>M</span>odern -> Modern);
# other tags become a space. Only real tag shapes are matched, so "x < y > z" survives.
_INLINE_TAG = re.compile(
    r"</?(?:jats:)?(?:sub|sup|i|b|em|strong|italic|bold|sc|u|span|inline-formula|tex-math|mml:[\w-]+)"
    r"(?:\s[^<>]*)?/?>", re.I)
_ANY_TAG = re.compile(r"</?[A-Za-z][\w:.-]*(?:\s[^<>]*)?/?>")


def strip_tags(text: str | None) -> str | None:
    """Remove JATS/HTML markup (also markup that was HTML-escaped) and collapse whitespace."""
    if not text:
        return None
    clean = _ANY_TAG.sub(" ", _INLINE_TAG.sub("", text))
    clean = html.unescape(clean)
    clean = _ANY_TAG.sub(" ", _INLINE_TAG.sub("", clean))
    clean = " ".join(clean.split())
    return clean or None


def clean_title(text: str | None) -> str | None:
    """Titles: remove markup only (never drop leading words)."""
    return strip_tags(text)


def strip_markup(text: str | None) -> str | None:
    """Abstracts: remove markup and a leading 'Abstract' / 'Summary' label."""
    clean = strip_tags(text)
    if not clean:
        return None
    clean = re.sub(r"^(abstract|summary)\s*[:.]?\s+", "", clean, flags=re.I)
    return clean or None


def openalex_abstract(inverted: dict | None) -> str | None:
    """Rebuild plain text from an OpenAlex abstract_inverted_index."""
    if not inverted:
        return None
    positions: list[tuple[int, str]] = []
    for word, idxs in inverted.items():
        for i in idxs:
            positions.append((i, word))
    positions.sort()
    text = " ".join(w for _, w in positions).strip()
    return text or None


def truncate(text: str | None, limit: int) -> str:
    if not text:
        return ""
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# JSON files
# ---------------------------------------------------------------------------

def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
