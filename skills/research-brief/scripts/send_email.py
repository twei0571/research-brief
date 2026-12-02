#!/usr/bin/env python3
"""Send a rendered brief by SMTP as multipart/alternative (plain text + HTML), or as plain text.

Settings come from environment variables (WRB_SMTP_HOST, WRB_SMTP_PORT, WRB_SMTP_USER,
WRB_SMTP_PASSWORD, WRB_SMTP_FROM, WRB_SMTP_SECURITY) or from the `smtp:` block of
<workspace>/secrets.yaml; an environment variable wins over the file, key by key.
The password is never printed. The script sends only files from a run folder
(<workspace>/runs/...) and only to addresses listed in `delivery.to` of the profile.
"""
from __future__ import annotations

import argparse
import os
import mimetypes
import re
import smtplib
import socket
import ssl
import sys
from email.message import EmailMessage
from email.utils import formatdate, make_msgid, parseaddr
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wrb_common as wc  # noqa: E402

SETTINGS = [  # (key in secrets.yaml smtp: block, environment variable)
    ("host", "WRB_SMTP_HOST"),
    ("port", "WRB_SMTP_PORT"),
    ("user", "WRB_SMTP_USER"),
    ("password", "WRB_SMTP_PASSWORD"),
    ("from", "WRB_SMTP_FROM"),
    ("security", "WRB_SMTP_SECURITY"),
]
SECURITY_MODES = ("ssl", "starttls")
_EMAIL = re.compile(r"^[^@\s<>(),;:\"]+@[^@\s<>(),;:\"]+\.[^@\s<>(),;:\"]+$")
TIMEOUT = 60

EPILOG = """\
SMTP settings (an environment variable wins over secrets.yaml):
  WRB_SMTP_HOST       server, e.g. smtp.gmail.com
  WRB_SMTP_PORT       465 for ssl, 587 for starttls (default follows the security mode)
  WRB_SMTP_USER       login name, usually your full email address
  WRB_SMTP_PASSWORD   password or app password (never printed)
  WRB_SMTP_FROM       From address (default: the login name)
  WRB_SMTP_SECURITY   ssl or starttls (default: ssl on port 465, otherwise starttls)

or the same keys in <workspace>/secrets.yaml:
  smtp:
    host: smtp.gmail.com
    port: 465
    user: you@gmail.com
    password: "your-app-password"
    from: you@gmail.com
    security: ssl

Gmail: the normal Google account password does not work for SMTP. Turn on
2-Step Verification for the account, create an app password at
https://myaccount.google.com/apppasswords, and use that 16-character code
(without spaces) as the password, with host smtp.gmail.com, port 465 + ssl
(or 587 + starttls) and your full Gmail address as the user. School or company
accounts may have app passwords turned off; use your agent's email connector (if it has one) or file
delivery instead. Keep secrets.yaml private; it lives in the workspace, never
in the skill folder.

Safety: --html, --text and --attach must be files inside <workspace>/runs/, and every
--to address must be listed in delivery.to of <workspace>/profile.yaml.

Example:
  python send_email.py --html runs/2026-11-23_2026-11-29/brief.html \\
      --text runs/2026-11-23_2026-11-29/brief.txt \\
      --subject "Research Brief | 2026-11-23 to 2026-11-29" \\
      --to you@example.edu --dry-run
"""


class SendError(Exception):
    """Sending failed; `code` is the exit code to use."""

    def __init__(self, message: str, code: int = wc.EXIT_PARTIAL):
        super().__init__(message)
        self.code = code


def parse_recipients(values: list[str]) -> list[str]:
    recipients: list[str] = []
    bad: list[str] = []
    for value in values:
        for part in re.split(r"[,;]", value):
            part = part.strip()
            if not part:
                continue
            address = parseaddr(part)[1].strip()
            if not _EMAIL.match(address):
                bad.append(part)
            elif address.lower() not in (r.lower() for r in recipients):
                recipients.append(address)
    if bad:
        raise wc.ConfigError("Not a valid email address: " + ", ".join(repr(b) for b in bad))
    if not recipients:
        raise wc.ConfigError("--to needs at least one email address")
    return recipients


def load_settings(workspace: Path) -> tuple[dict, list[str]]:
    """Resolved SMTP settings plus a list of problems (empty when sending can be attempted)."""
    try:
        raw = {key: wc.get_secret(workspace, f"smtp.{key}", env) for key, env in SETTINGS}
    except UnicodeDecodeError:
        raise wc.ConfigError(f"{workspace / 'secrets.yaml'} is not UTF-8 text; save it with UTF-8 encoding") from None
    except OSError as exc:
        raise wc.ConfigError(f"Cannot read {workspace / 'secrets.yaml'}: {exc}") from None
    problems: list[str] = []
    secrets_path = workspace / "secrets.yaml"

    def missing(key: str, env: str) -> str:
        return (f"missing SMTP {key}: set the environment variable {env}, "
                f"or `{key}:` under `smtp:` in {secrets_path}")

    security = (raw["security"] or "").strip().lower() or None
    if security == "tls":
        security = "starttls"
    if security and security not in SECURITY_MODES:
        problems.append(f"SMTP security must be ssl or starttls, got {raw['security']!r}")
        security = None
    port = None
    if raw["port"]:
        try:
            port = int(str(raw["port"]).strip())
            if not 0 < port < 65536:
                raise ValueError
        except ValueError:
            problems.append(f"SMTP port must be a number such as 465 or 587, got {raw['port']!r}")
            port = None
    if security is None:
        security = "ssl" if port == 465 else "starttls"
    if port is None:
        port = 465 if security == "ssl" else 587

    host = (raw["host"] or "").strip()
    user = (raw["user"] or "").strip() or None
    password = raw["password"] or None
    sender = (raw["from"] or "").strip() or user or ""
    if not host:
        problems.append(missing("host", "WRB_SMTP_HOST"))
    if user and not password:
        problems.append(missing("password", "WRB_SMTP_PASSWORD"))
    if password and not user:
        problems.append(missing("user", "WRB_SMTP_USER"))
    if not sender:
        problems.append(missing("from", "WRB_SMTP_FROM") + " (or set the user)")
    elif not _EMAIL.match(parseaddr(sender)[1]):
        problems.append(f"SMTP From address is not a valid email address: {sender!r}")
    settings = {"host": host, "port": port, "security": security, "user": user,
                "password": password, "from": sender}
    return settings, problems


def load_attachments(values: list[str] | None) -> list[tuple[Path, str, str]]:
    """Resolve --attach paths to (path, maintype, subtype); the content type is guessed from the name."""
    found: list[tuple[Path, str, str]] = []
    for value in values or []:
        path = Path(value).expanduser()
        if not path.is_file():
            raise wc.ConfigError(f"Attachment not found: {path}")
        guessed = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        maintype, _, subtype = guessed.partition("/")
        found.append((path, maintype, subtype or "octet-stream"))
    return found


def allowed_recipients(workspace: Path) -> set[str]:
    """Lower-cased addresses in delivery.to of the profile (a list or a comma-separated string)."""
    raw = wc.get_path(wc.load_profile(workspace), "delivery.to")
    values = raw if isinstance(raw, list) else [raw] if isinstance(raw, str) else []
    allowed: set[str] = set()
    for value in values:
        for part in re.split(r"[,;]", str(value or "")):
            address = parseaddr(part)[1].strip().lower()
            if address:
                allowed.add(address)
    return allowed


def build_message(subject: str, sender: str, recipients: list[str], text: str, html_body: str | None,
                  attachments: list[tuple[Path, str, str]] | None = None) -> EmailMessage:
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Date"] = formatdate(localtime=True)
    domain = parseaddr(sender)[1].rpartition("@")[2] or None
    msg["Message-ID"] = make_msgid(domain=domain)
    msg.set_content(text)
    if html_body is not None:
        msg.add_alternative(html_body, subtype="html")
    for path, maintype, subtype in attachments or []:
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise wc.ConfigError(f"Cannot read attachment {path}: {exc}") from None
        msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=path.name)
    return msg


def _scrub(message: str, secret: str | None) -> str:
    return message.replace(secret, "********") if secret else message


def send(settings: dict, msg: EmailMessage, recipients: list[str]) -> dict:
    """Send the message; returns refused recipients ({} when all were accepted)."""
    host, port, security = settings["host"], settings["port"], settings["security"]
    context = ssl.create_default_context()
    envelope_from = parseaddr(settings["from"])[1]
    try:
        if security == "ssl":
            server = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT, context=context)
        else:
            server = smtplib.SMTP(host, port, timeout=TIMEOUT)
        with server:
            if security == "starttls":
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
            if settings["user"]:
                server.login(settings["user"], settings["password"])
            refused = server.send_message(msg, from_addr=envelope_from, to_addrs=recipients)
    except smtplib.SMTPAuthenticationError as exc:
        raise SendError(
            f"The SMTP server {host}:{port} rejected the login for {settings['user']} "
            f"({exc.smtp_code}). Check the user and password; Gmail and many other providers need "
            "an app password instead of the account password (see send_email.py --help).",
            wc.EXIT_CONFIG) from None
    except smtplib.SMTPNotSupportedError:
        raise SendError(f"{host}:{port} does not offer STARTTLS. Use security ssl with port 465, "
                        "or check the host and port.", wc.EXIT_CONFIG) from None
    except smtplib.SMTPRecipientsRefused as exc:
        raise SendError("Every recipient was refused: " + ", ".join(sorted(exc.recipients)),
                        wc.EXIT_CONFIG) from None
    except smtplib.SMTPSenderRefused as exc:
        raise SendError(f"The server refused the sender {exc.sender} ({exc.smtp_code}). The From address "
                        "usually has to be the login address or an alias of it.", wc.EXIT_CONFIG) from None
    except ssl.SSLError as exc:
        raise SendError(f"TLS failed with {host}:{port} ({exc.__class__.__name__}). Port 465 needs "
                        "security ssl and port 587 needs security starttls.", wc.EXIT_CONFIG) from None
    except socket.gaierror:
        raise SendError(f"Cannot resolve the SMTP host {host!r}; check WRB_SMTP_HOST / smtp.host.",
                        wc.EXIT_CONFIG) from None
    except (smtplib.SMTPException, OSError) as exc:
        raise SendError(f"Sending through {host}:{port} failed: "
                        f"{_scrub(str(exc), settings['password']) or exc.__class__.__name__}") from None
    return dict(refused or {})


def read_text_file(path_value: str, label: str) -> str:
    path = Path(path_value).expanduser()
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise wc.ConfigError(f"{label} file not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise wc.ConfigError(f"Cannot read {label} file {path}: {exc}") from None


def run(args: argparse.Namespace) -> int:
    workspace = wc.workspace_dir(args.workspace)
    recipients = parse_recipients(args.to)
    allowed = allowed_recipients(workspace)
    outside = [r for r in recipients if r.lower() not in allowed]
    if outside:
        raise wc.ConfigError(f"Not in delivery.to of {wc.profile_path(workspace)}: {', '.join(outside)}. "
                             "send_email.py sends only to the addresses listed there; add an address only "
                             "after the reader confirms it.")
    subject = " ".join(args.subject.split())
    if not subject:
        raise wc.ConfigError("--subject must not be empty")
    html_body = read_text_file(str(wc.run_file(workspace, args.html, "--html")), "HTML") if args.html else None
    text_body = read_text_file(str(wc.run_file(workspace, args.text, "--text")), "Text")
    attachments = load_attachments([str(wc.run_file(workspace, v, "--attach")) for v in args.attach or []])
    settings, problems = load_settings(workspace)
    msg = build_message(subject, settings["from"] or "unset@invalid.example", recipients, text_body, html_body,
                        attachments)
    size = len(msg.as_bytes())
    login = (f"login as {settings['user']}, password "
             f"{'set (hidden)' if settings['password'] else 'NOT set'}") if settings["user"] else "no login"

    if args.dry_run:
        print("DRY RUN: nothing was sent.")
        print(f"  To:      {', '.join(recipients)} ({len(recipients)} recipient{'s' if len(recipients) != 1 else ''})")
        print(f"  Subject: {subject}")
        print(f"  From:    {settings['from'] or '(not set)'}")
        print(f"  SMTP:    {settings['host'] or '(host not set)'}:{settings['port']} "
              f"({settings['security']}), {login}")
        html_size = f" · HTML {len(html_body.encode('utf-8')):,} bytes" if html_body is not None else " (no HTML)"
        print(f"  Sizes:   text {len(text_body.encode('utf-8')):,} bytes{html_size} · message {size:,} bytes")
        for path, maintype, subtype in attachments:
            print(f"  Attach:  {path.name} ({maintype}/{subtype}, {path.stat().st_size:,} bytes)")
        if problems:
            for problem in problems:
                wc.eprint(f"Problem: {problem}")
            return wc.EXIT_CONFIG
        return wc.EXIT_OK

    if problems:
        raise wc.ConfigError("SMTP is not configured:\n  - " + "\n  - ".join(problems)
                             + "\nSee send_email.py --help.")
    try:
        refused = send(settings, msg, recipients)
    except SendError as exc:
        wc.eprint(f"Error: {_scrub(str(exc), settings['password'])}")
        return exc.code
    accepted = [r for r in recipients if r not in refused]
    if attachments:
        print(f"Attachments: {', '.join(p.name for p, _, _ in attachments)}")
    print(f"Sent \"{subject}\" to {', '.join(accepted)} via {settings['host']}:{settings['port']} "
          f"({settings['security']}); message {size:,} bytes.")
    if refused:
        wc.eprint("Refused by the server: " + ", ".join(sorted(refused)))
        return wc.EXIT_PARTIAL
    return wc.EXIT_OK


def main(argv: list[str] | None = None) -> int:
    wc.configure_stdout()
    parser = argparse.ArgumentParser(
        prog="send_email.py",
        description="Send the rendered brief by SMTP (multipart/alternative: plain text + HTML).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=EPILOG,
    )
    parser.add_argument("--html", help="HTML version (brief.html); leave it out to send plain text only")
    parser.add_argument("--text", required=True, help="Plain-text version (brief.txt)")
    parser.add_argument("--subject", required=True, help="Subject line")
    parser.add_argument("--to", required=True, action="append",
                        help="Recipients, comma-separated (the option may be repeated)")
    parser.add_argument("--attach", action="append", metavar="PATH",
                        help="Attach a file (repeatable); the content type is guessed from the file name")
    parser.add_argument("--workspace", help="Workspace holding secrets.yaml "
                                            "(default: $WRB_HOME or ~/.research-brief)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print recipients, subject, sizes and the SMTP server; send nothing")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except wc.ConfigError as exc:
        wc.eprint(f"Error: {exc}")
        return wc.EXIT_CONFIG


if __name__ == "__main__":
    sys.exit(main())
