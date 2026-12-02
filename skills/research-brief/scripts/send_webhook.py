#!/usr/bin/env python3
"""Post the plain-text brief to a chat webhook (Slack, Discord, Teams, Feishu, WeCom or generic).

The webhook URL comes from the environment variable WRB_WEBHOOK_URL or from `webhook.url`
in <workspace>/secrets.yaml (the environment wins); it must be https. The URL is a secret: it
is never printed, and error messages show only its host. The text file must be inside a run
folder (<workspace>/runs/...). Copied text cannot ping a whole channel: Discord mentions are
switched off, Slack control characters are escaped and Feishu @-tags are broken.

The text is cut into chunks that fit the platform's limit, always at line boundaries (a single
line longer than the limit is split at a space), and the first chunk starts with the title and
the at-a-glance section.
"""
from __future__ import annotations

import argparse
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

# kind -> (limit, unit)
LIMITS = {
    "slack": (40000, "chars"),
    "discord": (2000, "chars"),
    "feishu": (30000, "bytes"),
    "wecom": (4096, "bytes"),
    "teams": (20000, "chars"),
    "generic": (20000, "chars"),
}
KINDS = list(LIMITS)
TIMEOUT = 30
RETRIES = 3
PAUSE_BETWEEN_CHUNKS = 1.0

EPILOG = """\
Webhook URL (a secret; never printed):
  WRB_WEBHOOK_URL            environment variable, or
  webhook:
    url: "https://hooks.slack.com/services/..."    in <workspace>/secrets.yaml

Limits per message: slack 40,000 chars; discord 2,000 chars; feishu 30,000 bytes;
wecom 4,096 bytes; teams and generic 20,000 chars. Longer briefs are sent as several
messages. Payloads: slack/teams/generic {"text"}; discord {"content"} with mentions off;
feishu {"msg_type":"text","content":{"text"}}; wecom {"msgtype":"text","text":{"content"}}.
The URL must be https; the text file must be in a run folder (<workspace>/runs/...).

Network: the host of your webhook URL. If this runs in a sandbox, allow outbound access to it.

Example:
  python send_webhook.py --text runs/2026-11-23_2026-11-29/brief.txt --kind slack --dry-run
"""


def size_of(text: str, unit: str) -> int:
    return len(text.encode("utf-8")) if unit == "bytes" else len(text)


def _split_long_line(line: str, limit: int, unit: str) -> list[str]:
    """Break one over-long line at spaces (hard cut when it has none)."""
    pieces: list[str] = []
    current = ""
    for word in line.split(" "):
        candidate = word if not current else current + " " + word
        if size_of(candidate, unit) <= limit:
            current = candidate
            continue
        if current:
            pieces.append(current)
            current = ""
        while size_of(word, unit) > limit:  # a single word longer than the limit
            cut = len(word)
            while size_of(word[:cut], unit) > limit:
                cut -= 1
            pieces.append(word[:cut])
            word = word[cut:]
        current = word
    if current:
        pieces.append(current)
    return pieces


def chunk_text(text: str, limit: int, unit: str) -> list[str]:
    """Split text into chunks of at most `limit` units, cutting at line boundaries.

    Paragraphs (blocks separated by blank lines) are packed greedily so that a cut falls
    between paragraphs when possible; a paragraph longer than the limit is cut between its
    lines, and a line longer than the limit is split at spaces.
    """
    text = text.replace("\r\n", "\n").strip("\n")
    if not text.strip():
        return []
    paragraphs = text.split("\n\n")
    units: list[str] = []  # pieces, each within the limit
    for para in paragraphs:
        if size_of(para, unit) <= limit:
            units.append(para)
            continue
        current: list[str] = []
        for line in para.split("\n"):
            parts = _split_long_line(line, limit, unit) if size_of(line, unit) > limit else [line]
            for part in parts:
                candidate = "\n".join(current + [part])
                if current and size_of(candidate, unit) > limit:
                    units.append("\n".join(current))
                    current = []
                current.append(part)
        if current:
            units.append("\n".join(current))
    chunks: list[str] = []
    current_text = ""
    for piece in units:
        candidate = piece if not current_text else current_text + "\n\n" + piece
        if current_text and size_of(candidate, unit) > limit:
            chunks.append(current_text)
            current_text = piece
        else:
            current_text = candidate
    if current_text:
        chunks.append(current_text)
    return [c.rstrip() for c in chunks if c.strip()]


def neutralize(kind: str, text: str) -> str:
    """Keep text copied from web pages from acting as platform markup (mass mentions, hidden links)."""
    if kind == "slack":     # <!channel>, <!here>, <@U123>, <https://x|label> need a literal < and >
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if kind == "feishu":    # <at user_id="all"></at> mentions everyone
        return re.sub(r"<(?=at\b)", "<\u200b", text, flags=re.I)
    return text


def build_payload(kind: str, text: str) -> dict:
    if kind == "discord":   # no @everyone, @here, role or user pings
        return {"content": text, "allowed_mentions": {"parse": []}}
    if kind == "feishu":
        return {"msg_type": "text", "content": {"text": text}}
    if kind == "wecom":
        return {"msgtype": "text", "text": {"content": text}}
    return {"text": text}  # slack, teams, generic


def webhook_url(workspace: Path) -> str | None:
    return wc.get_secret(workspace, "webhook.url", "WRB_WEBHOOK_URL")


def check_url(url: str) -> str:
    """The host of a usable webhook URL; the error messages never contain the URL."""
    url = url.strip()
    where = "check WRB_WEBHOOK_URL or webhook.url in secrets.yaml"
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in url):
        raise wc.ConfigError(f"The webhook URL contains a space, line break or control character; "
                             f"write it on one line ({where})")
    try:
        parts = urllib.parse.urlsplit(url)
        host = parts.hostname
    except ValueError:
        raise wc.ConfigError(f"The webhook URL is not a valid URL ({where})") from None
    if parts.scheme != "https" or not host:
        raise wc.ConfigError(f"The webhook URL must start with https:// ({where})")
    return host


def _scrub(message: str, url: str, host: str) -> str:
    return message.replace(url, host)


def _reply_error(kind: str, body: str) -> str | None:
    """Platforms that answer HTTP 200 with an error code in the JSON body."""
    try:
        data = json.loads(body)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    for key in ("code", "errcode", "StatusCode"):
        value = data.get(key)
        if isinstance(value, int) and value != 0:
            return f"{key} {value}: {str(data.get('msg') or data.get('errmsg') or data.get('StatusMessage') or '')[:200]}"
    return None


def post(url: str, payload: dict, kind: str) -> None:
    """POST one payload; raises RuntimeError with a message that never contains the URL."""
    host = urllib.parse.urlsplit(url).hostname or "the webhook host"
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = "unknown error"
    for attempt in range(RETRIES):
        request = urllib.request.Request(url, data=data, method="POST", headers={
            "User-Agent": wc.USER_AGENT, "Content-Type": "application/json; charset=utf-8"})
        wait = 2 * (3 ** attempt)
        retry = True
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as resp:
                body = resp.read().decode("utf-8", "replace")
            problem = _reply_error(kind, body)
            if problem:
                raise RuntimeError(f"{host} answered with {problem}")
            return
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            last = _scrub(f"HTTP {exc.code} from {host}" + (f": {detail}" if detail else ""), url, host)
            retry = exc.code in (429, 500, 502, 503, 504)
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after and retry_after.replace(".", "", 1).isdigit():
                wait = min(float(retry_after), 60)
        except (urllib.error.URLError, OSError) as exc:
            last = _scrub(f"cannot reach {host}: {getattr(exc, 'reason', exc)}. If this runs in a sandbox, "
                          f"allow outbound access to {host}.", url, host)
        except (http.client.HTTPException, ValueError) as exc:
            # the message of these may quote the URL's path or query, which hold the secret
            last = f"the request to {host} failed ({type(exc).__name__})"
            retry = False
        if not retry or attempt == RETRIES - 1:
            break
        time.sleep(wait)
    raise RuntimeError(last)


def run(args: argparse.Namespace) -> int:
    workspace = wc.workspace_dir(args.workspace)
    path = wc.run_file(workspace, args.text, "--text")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise wc.ConfigError(f"Text file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {path}: {exc}") from None
    limit, unit = LIMITS[args.kind]
    chunks = chunk_text(neutralize(args.kind, text), limit, unit)
    if not chunks:
        raise wc.ConfigError(f"{path} is empty; nothing to send")
    url = webhook_url(workspace)
    sizes = ", ".join(f"{size_of(c, unit):,}" for c in chunks)

    if args.dry_run:
        print("DRY RUN: nothing was sent.")
        print(f"  Kind:    {args.kind} (limit {limit:,} {unit} per message)")
        print(f"  Chunks:  {len(chunks)}")
        print(f"  Sizes:   {sizes} {unit}")
        print(f"  Webhook: {'configured' if url else 'NOT configured'}")
        if not url:
            wc.eprint("Problem: no webhook URL; set WRB_WEBHOOK_URL or `webhook.url` in "
                      f"{workspace / 'secrets.yaml'}")
            return wc.EXIT_CONFIG
        check_url(url)
        return wc.EXIT_OK

    if not url:
        raise wc.ConfigError("No webhook URL: set the environment variable WRB_WEBHOOK_URL, or `url:` under "
                             f"`webhook:` in {workspace / 'secrets.yaml'}. See send_webhook.py --help.")
    host = check_url(url)
    for number, chunk in enumerate(chunks, 1):
        try:
            post(url.strip(), build_payload(args.kind, chunk), args.kind)
        except RuntimeError as exc:
            wc.eprint(f"Error: message {number} of {len(chunks)} to {host} failed: {exc}")
            return wc.EXIT_PARTIAL
        if number < len(chunks):
            time.sleep(PAUSE_BETWEEN_CHUNKS)
    print(f"Sent the brief to {host} ({args.kind}) in {len(chunks)} message{'s' if len(chunks) != 1 else ''} "
          f"({sizes} {unit}).")
    return wc.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="send_webhook.py",
        description="Post the plain-text brief to a Slack, Discord, Teams, Feishu, WeCom or generic webhook.",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=EPILOG)
    parser.add_argument("--text", required=True, help="Plain-text brief (brief.txt in a run folder)")
    parser.add_argument("--kind", required=True, choices=KINDS, help="Platform (sets payload and size limit)")
    parser.add_argument("--workspace", help="Workspace holding secrets.yaml "
                                            "(default: $WRB_HOME or ~/.research-brief)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the kind, number of chunks and their sizes; send nothing")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
