# Delivery

The brief is always saved first, in the run folder `R`: `brief.md` (source), `brief.html`
(email body) and `brief.txt` (plain-text alternative), produced by `render_brief.py`, which
also writes `brief_glance.html` and `brief_glance.txt` (title, at-a-glance section and one line
saying the full brief is attached). Then it is delivered according to `delivery.method`.

Subject: fill `delivery.subject` with `{title}` (= `brief.title`), `{start}` and `{end}`
(the window). Default: `Research Brief | 2026-11-23 to 2026-11-29`.

Recipients: exactly the addresses in `delivery.to`, nobody else. By default this is the email
of the reader's own AI account (when the agent knows it), which Setup shows to the reader and
writes only after they confirm it ([setup.md](setup.md#step-4-delivery-and-schedule)). Never send to an address the
reader has not confirmed, and never add one during a run. With an empty list, `auto` skips
the email methods; `gmail` and `smtp` need at least one address (`validate_profile.py` reports
an error otherwise); `webhook` does not use `delivery.to`.

## Order of attempts

| `delivery.method` | Tries, in order |
|---|---|
| `auto` | Email connector → SMTP (if configured) → webhook (if a URL is configured) → file |
| `gmail` | Email connector (retry once) → file |
| `smtp` | SMTP (retry once) → file |
| `webhook` | webhook (retry once) → file |
| `file` | file only |

For unattended runs, SMTP or webhook delivery is recommended: they read the files directly,
so the brief's text does not pass through the model. Most command-line agents (Codex CLI,
Gemini CLI, Copilot CLI and others) have no mail connector, so SMTP or a webhook is the default
there; with `auto`, a missing connector simply moves on to SMTP. Claude Code can use the Gmail
connector when the reader has connected it on claude.ai.

"File" means: the brief stays in the run folder and the final message tells the reader the
path of `brief.html`.

## Email connector (Gmail connector in Claude, Gmail plugin in the ChatGPT/Codex app)

Available when the reader has connected their mail account to the agent (the Gmail connector in
Claude's connector settings; the Gmail plugin in the ChatGPT/Codex app) and a tool for sending
messages is present in the session (its name usually contains `gmail` and `send`, for example
`send_message`). Most command-line agents have no such tool; use SMTP or a webhook there.
Parameter names below follow the Gmail connector in Claude; use the matching fields of the tool
you have.

- `to`: the list from `delivery.to`.
- `subject`: as above.
- With `delivery.body: full` and `delivery.format: html`: send `htmlBody` only (the content of
  `R/brief.html`) and no `body`; this halves the tokens. The plain-text file stays in the run
  folder. When the format is `text`, send only `body` (the content of `R/brief.txt`; never
  Markdown).
- With `delivery.body: glance`: send `R/brief_glance.html` as `htmlBody` and attach
  `R/brief.html` (and the reference files, if any) as file references, which costs no tokens.
- The reader's own account sends the message to the reader's own address(es) listed in the
  profile; this was configured during setup, so send without asking again. For any address
  not in `delivery.to`, do not send.

If the tool fails, retry once; then continue down the fallback order.

## SMTP

`send_email.py` sends a multipart message (plain text + HTML) through any SMTP server:

```
python "S/scripts/send_email.py" --workspace W --html "R/brief.html" --text "R/brief.txt" \
    --subject "<subject>" --to "a@example.org,b@example.org"
```

Settings come from environment variables or from `W/secrets.yaml` (never from `profile.yaml`):

| Environment variable | `secrets.yaml` key | Example |
|---|---|---|
| `WRB_SMTP_HOST` | `smtp.host` | `smtp.gmail.com` |
| `WRB_SMTP_PORT` | `smtp.port` | `465` (ssl) or `587` (starttls) |
| `WRB_SMTP_SECURITY` | `smtp.security` | `ssl` or `starttls` |
| `WRB_SMTP_USER` | `smtp.user` | the sending account |
| `WRB_SMTP_PASSWORD` | `smtp.password` | an app password, not the account password |
| `WRB_SMTP_FROM` | `smtp.from` | `Research Brief <me@example.org>` |

For Gmail, create an app password (Google Account → Security → 2-Step Verification → App
passwords) and use `smtp.gmail.com`, port 465, `ssl`. University mail servers usually work
with port 587 and `starttls`; ask the university IT pages for the host name.

With `delivery.body: glance`, send the glance files and attach the full brief:

```
python "S/scripts/send_email.py" --workspace W --html "R/brief_glance.html" --text "R/brief_glance.txt" \
    --attach "R/brief.html" --subject "<subject>" --to "a@example.org"
```

`--attach` can be repeated (add `R/references.ris` and `R/references.bib` for
`delivery.attach_references`). `--dry-run` shows what would be sent without connecting. Never
print or log the password. On macOS or Linux keep `secrets.yaml` at mode 600.

The script refuses (exit 2) any `--html`, `--text` or `--attach` file outside the run folders
(`W/runs/`) and any `--to` address that is not in `delivery.to`.

## Webhook

`delivery.method: webhook` posts the plain-text brief to a chat channel:

```
python "S/scripts/send_webhook.py" --workspace W --text "R/brief.txt" --kind slack
```

`--kind` (from `delivery.webhook.kind`) is `slack`, `discord`, `teams`, `feishu`, `wecom` or
`generic`. The script splits the text into chunks within each platform's limit (Slack 40,000
characters; Discord 2,000; Feishu 30,000 bytes; WeCom 4,096 bytes; Teams and generic 20,000);
the first chunk starts with the title and the at-a-glance section. The URL comes from
`WRB_WEBHOOK_URL` or `webhook.url` in `W/secrets.yaml`, never from the profile; it must be
https, and the script never prints it. The text file must be in the run folder. Copied text
cannot ping a whole channel: Discord mentions are switched off, Slack's `<!channel>`-style
codes are escaped and Feishu @-tags are broken. `--dry-run` shows the chunks. Exit code 1 means an HTTP failure: retry once,
then fall back to file. The webhook has no recipients list; whoever is in the channel sees the
brief, so confirm the channel with the reader.

## Reference file for Zotero

With `delivery.attach_references: true`, run after `render_brief.py`:

```
python "S/scripts/export_references.py" --brief "R/brief.md" --out-dir "R"
```

It fetches the citation record for every item with a DOI from `doi.org` (items without a DOI
get a minimal record) and writes `references.ris` and `references.bib`. Attach both to the
email. Exit code 1 means some DOIs failed; send what exists and mention it in the Run notes.

## Plain-text only

`delivery.format: text` sends `brief.txt` only. Use it for mail systems that strip HTML. With
the email connector, send only `body`; with SMTP, leave out `--html`:

```
python "S/scripts/send_email.py" --workspace W --text "R/brief.txt" --subject "<subject>" --to "a@example.org"
```
