# Research Brief

[![tests](https://github.com/twei0571/research-brief/actions/workflows/tests.yml/badge.svg)](https://github.com/twei0571/research-brief/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](#requirements)

**An AI agent skill that reads your journals on the schedule you set (weekly by default) and
sends you one short, verified brief:** the new papers that matter to your research, who cited your work, conference
deadlines, funding calls and opportunities you can apply for, and policy reports in your field.

It is built for researchers and research teams in fields that publish in journals (ecology,
energy, environment, earth sciences, engineering, public health, social sciences, and more), not only
on arXiv. Set it up by pasting your Google Scholar, ORCID or homepage link.

It is built and tested in Claude Code. Because it is a plain folder with a `SKILL.md` and
Python scripts, written to the open [Agent Skills](https://agentskills.io/specification)
standard, it also installs in OpenAI Codex, Gemini CLI, GitHub Copilot, Cursor and other
agents that support skills ([Works with](#works-with)).

[中文说明](README.zh-CN.md) · [Sample briefs from five fields](#sample-briefs-from-five-fields) · [Works with](#works-with) · [How it works](#how-it-works) · [Profile reference](skills/research-brief/references/profile-schema.md)

<p align="center">
  <img src="examples/briefs/oil-gas-methane/screenshot.png" width="640" alt="The top of a sample brief rendered as an email: the week's highlights and the first verified paper summary">
</p>

<details>
<summary><b>Show the full sample brief</b> (papers, preprints, conferences, opportunities and run notes)</summary>
<p align="center">
  <img src="examples/briefs/oil-gas-methane/screenshot-full.png" width="640" alt="The complete sample brief rendered as an email, from the week's highlights to the run notes">
</p>
</details>

<sub>A real brief from 2026-12-01 for the example profile of a fictional PhD student who
studies methane emissions from oil and gas, set up from a five-sentence description. Full text: [Markdown](examples/briefs/oil-gas-methane/brief.md) ·
[HTML](examples/briefs/oil-gas-methane/brief.html) · [plain text](examples/briefs/oil-gas-methane/brief.txt) ·
[how it was made](examples/briefs/oil-gas-methane/README.md). Briefs from four more fields, and a
bilingual one, are [below](#sample-briefs-from-five-fields).</sub>

## Sample briefs from five fields

Real briefs for the week of 23 to 29 November 2026. Each was compiled by the skill for a
fictional reader set up from a five-sentence description. Open the one nearest to your field:
the sections are the same, filled with what that field publishes and announces. Each sample
folder also holds the run's log and the full screening list, so you can see what was checked
and what was left out.

| Field | Reader (fictional) | One item from that week | Open |
|---|---|---|---|
| **Energy and environment** | PhD student measuring methane emissions from oil and gas with satellites and aircraft | Aerial detections at 64 gas compressor stations put annual emissions 84% above the bottom-up inventory | [Brief](examples/briefs/oil-gas-methane/brief.md) · [Profile](examples/profiles/oil-gas-methane.yaml) |
| **Ecology** | PhD student studying wild bees and other pollinators in farmland | A review of clovers, vetches and other keel-flowered legumes as food for large wild bees, and how farms can grow them | [Brief](examples/briefs/pollinator-ecology/brief.md) · [Profile](examples/profiles/pollinator-ecology.yaml) |
| **Medicine** | Postdoc in clinical epidemiology: GLP-1 receptor agonists and SGLT2 inhibitors in real-world data | In the All of Us program, only 6.85% of eligible adults with type 2 diabetes and cardiorenal disease started an SGLT2 inhibitor within a year | [Brief](examples/briefs/clinical-epidemiology-glp1/brief.md) · [Profile](examples/profiles/clinical-epidemiology-glp1.yaml) |
| **Sociology** | PhD student studying eviction, housing insecurity and neighborhood inequality | In subsidized housing, 21% of households are behind on rent each month; extra subsidies help them recover and stay | [Brief](examples/briefs/housing-eviction-sociology/brief.md) · [Profile](examples/profiles/housing-eviction-sociology.yaml) |
| **Computer science** | PhD student in NLP: factual accuracy and hallucination of large language models | Only about half of the claims a verifier flagged were real hallucinations, and the correction step introduced 35% of the errors left at the end | [Brief](examples/briefs/nlp-llm-factuality/brief.md) · [Profile](examples/profiles/nlp-llm-factuality.yaml) |
| **Bilingual (English + 中文)** | The energy and environment brief, in two languages | Headings, the opening paragraph and every summary in English and Chinese; dates, links and numbers once | [Brief](examples/briefs/oil-gas-methane-zh-en/brief.md) · [About](examples/briefs/oil-gas-methane-zh-en/README.md) |

Each folder also says how its brief was made and checked. Previews:

<details>
<summary><b>Ecology</b></summary>
<p align="center">
  <img src="examples/briefs/pollinator-ecology/screenshot.png" width="640" alt="Ecology">
</p>
</details>
<details>
<summary><b>Medicine</b></summary>
<p align="center">
  <img src="examples/briefs/clinical-epidemiology-glp1/screenshot.png" width="640" alt="Medicine">
</p>
</details>
<details>
<summary><b>Sociology</b></summary>
<p align="center">
  <img src="examples/briefs/housing-eviction-sociology/screenshot.png" width="640" alt="Sociology">
</p>
</details>
<details>
<summary><b>Computer science</b></summary>
<p align="center">
  <img src="examples/briefs/nlp-llm-factuality/screenshot.png" width="640" alt="Computer science">
</p>
</details>
<details>
<summary><b>Bilingual (English + 中文)</b></summary>
<p align="center">
  <img src="examples/briefs/oil-gas-methane-zh-en/screenshot.png" width="640" alt="Bilingual (English + 中文)">
</p>
</details>


## What it feels like

```text
Setup  You:    Set up my research brief: https://scholar.google.com/citations?user=...
       Agent:  I found three areas (oil and gas methane, satellite and aircraft plume
               detection, inversions checked against inventories) and nine journals you
               publish in. Draft profile below; confirm?
Run    You:    Run my research brief.
       Agent:  Done. 10 papers, 1 conference deadline, 1 fellowship. Emailed, and saved to
               ~/.research-brief/runs/2026-11-23_2026-11-29/.
Tune   You:    More like B1, less like D2.
       Agent:  B1 matched "methane emissions" and "emissions inventory"; D2 only
               "Sentinel-5P", in a paper on CO2. I suggest moving "Sentinel-5P" to
               adjacent, so a satellite name alone no longer lifts a paper. Apply?
```

## Why another digest?

| | Typical alerts and AI digests | Research Brief |
|---|---|---|
| Sources | One journal per alert, or arXiv only | Complete tables of contents of the journals you choose (Crossref), plus preprints and discovery beyond your list (OpenAlex) |
| Scope | Papers | Papers, citations of your work, followed authors, conferences, funding, opportunities, policy reports |
| Volume | Daily floods | One brief on your schedule (weekly by default; daily, every two weeks or monthly), capped per section, no repeats |
| Trust | Summaries can be invented | Every item comes from a page or record opened during the run; missing facts say "not stated" |
| Setup | Keyword lists | Paste a Scholar / ORCID / homepage link; the agent drafts topics, keywords and journals for you to confirm |
| Teams | One reader | Team mode tags each item with the members it concerns |

A detail that matters: Elsevier and Cell Press journals register only the print-issue date
(often months ahead) with Crossref, so a naive "published this week" query misses every new
paper in them. This skill uses the date each paper actually went online.

## Quick start

### Requirements

- An AI agent that supports Agent Skills and can run Python and search the web (see the
  table below).
- Python 3.9 or newer with PyYAML (`python -m pip install pyyaml`).
- In sandboxed environments, allow outbound access to `api.crossref.org`,
  `api.openalex.org`, `api.grants.gov`, `pub.orcid.org`, `api.zotero.org` and `doi.org`.

### Works with

| Agent | Install | Run it on a schedule |
|---|---|---|
| **[Claude Code](https://code.claude.com/docs/en/skills)** (CLI, desktop, IDE): tested end to end | `/plugin marketplace add twei0571/research-brief` then `/plugin install research-brief@research-brief`, or `install.py` | scheduled task in the Claude desktop app, or cron / Task Scheduler with `claude -p` |
| [OpenAI Codex](https://learn.chatgpt.com/docs/build-skills) (CLI, IDE, ChatGPT app) | `install.py`, or `npx skills add … -a codex` | scheduled task in the ChatGPT desktop app (app running), or cron with `codex exec` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `gemini skills install https://github.com/twei0571/research-brief --path skills/research-brief --scope user` | cron / Task Scheduler with `gemini -p` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) (CLI, VS Code, cloud agent) | `gh skill install twei0571/research-brief research-brief --scope user` | cron / Task Scheduler with `copilot -p` |
| [Cursor](https://cursor.com/docs/context/skills) | `install.py`, or `npx skills add … -a cursor` | run it from the editor (Cursor Automations run in the cloud and cannot see local files) |
| Other Agent Skills tools ([OpenCode](https://opencode.ai/docs/skills/), [Amp](https://ampcode.com/docs/customize/skills), Windsurf, Goose) | `install.py`, or `npx skills add` | cron / Task Scheduler with the tool's own non-interactive mode |
| ChatGPT (Business, Enterprise, Edu) | upload the zip: Skills, Add, Upload from your computer | ChatGPT scheduled tasks |

The skill is built and tested end to end in Claude Code. The other agents load the same
folder through the Agent Skills standard, with install and scheduling commands taken from each
vendor's documentation. If you run it in one of them, an [issue](https://github.com/twei0571/research-brief/issues) saying what
worked, or what did not, helps the next reader.

Every agent except Claude Code reads `~/.agents/skills/`; `python tools/install.py` puts the
skill there and in `~/.claude/skills/`.

Headless commands for cron or Windows Task Scheduler (the tools must be allowed to run
Python and reach the web without asking):

```bash
PROMPT="Use the research-brief skill to compile and deliver my research brief. This is an unattended run: do not ask questions."
claude -p "$PROMPT" --allowedTools "Bash(python *scripts/*.py*),WebSearch,WebFetch,Read,Write"
codex exec --sandbox workspace-write -c sandbox_workspace_write.network_access=true -c web_search=live "$PROMPT"
gemini -p "$PROMPT"    # with a policy file that allows python and the web tools
copilot -p "$PROMPT" -s --allow-tool='shell(python:*)' --allow-url=<host> --no-ask-user
```

For Copilot, repeat `--allow-url` for each host listed under Requirements. For Gemini CLI,
the policy file is in [scheduling.md](skills/research-brief/references/scheduling.md); avoid
`--approval-mode=yolo`, which approves every tool call while the run reads pages written by
strangers. The skill follows
the [Agent Skills specification](https://agentskills.io/specification); vendor pages are
linked in the table.

### Install

For any agent:

```bash
git clone https://github.com/twei0571/research-brief
python research-brief/tools/install.py
```

This copies the skill folder to `~/.agents/skills/research-brief` and
`~/.claude/skills/research-brief`, and prints each path. Options: `--target`
(`agents`, `claude`, `copilot`, `gemini`, `cursor` or `all`), `--link` (a symlink, so `git pull`
updates the skill), `--dry-run`, and `--force` (keeps a dated backup of an existing folder in `skill-backups/`, next to the
skills folder).

<details>
<summary>One-line installs per agent, and zip upload</summary>

Claude Code (CLI, desktop or IDE):

```text
/plugin marketplace add twei0571/research-brief
/plugin install research-brief@research-brief
```

Gemini CLI:

```bash
gemini skills install https://github.com/twei0571/research-brief --path skills/research-brief --scope user
```

GitHub Copilot (GitHub CLI 2.90 or newer; `gh skill` is in preview):

```bash
gh skill install twei0571/research-brief research-brief --scope user
```

Any agent supported by the [skills CLI](https://www.npmjs.com/package/skills) (Node 22.20 or
newer); agent ids include `claude-code`, `codex`, `gemini-cli`, `github-copilot`, `cursor`,
`opencode` and `amp`:

```bash
npx skills add twei0571/research-brief --skill research-brief -a <agent> -g
```

Zip upload: download `research-brief.zip` from the
[Releases page](https://github.com/twei0571/research-brief/releases).

- claude.ai: Customize, Skills, "+", Upload a skill. Code execution must be on.
- ChatGPT (Business, Enterprise, Edu): Skills, Add, Upload from your computer.

In these hosted sandboxes the scripts may not reach the bibliographic APIs; the skill then
falls back to web search and says that coverage is partial. An agent on your own computer
gives the most complete results.
</details>

### Set up

About five minutes. Tell your agent "Set up my research brief" and give a Google
Scholar, ORCID or homepage link, a CV, or a few sentences about your work. The agent
identifies your research areas, journals and frequent coauthors, drafts a profile, and asks
you to confirm it. It then asks about conferences, funding, opportunities, recipients and
schedule: where to send the brief (default: the email of the account you use with the agent,
when the agent knows it; you always confirm it) and how often (daily, weekly, every two weeks,
monthly) and at what time. The profile is saved in `~/.research-brief/profile.yaml`.

### Run

Say "Run my research brief." The agent collects, screens and verifies the new items,
writes the brief, delivers it, and saves `brief.md`, `brief.html` and `brief.txt` in
`~/.research-brief/runs/<week>/`.

### Schedule

Say "Run it every Monday at 7:30." Where the agent's app has a built-in scheduler (scheduled
tasks in the Claude desktop app or the ChatGPT/Codex desktop app), the agent uses it.
Otherwise cron or Windows Task Scheduler runs the agent's headless mode (commands above).
Cloud scheduled tasks do not see skills installed on your computer. See
[scheduling](skills/research-brief/references/scheduling.md).

Schedule it outside your working hours, overnight or early in the morning. A run takes 15 to
30 minutes and counts toward your AI plan's usage limits like any other task, so an off-hours
run leaves your daytime allowance for your own work. The computer needs to be on at that
time; Windows Task Scheduler can wake a sleeping computer for the task ("Wake the computer to
run this task" on the Conditions tab).

## What a brief contains

Sections with nothing to report are left out, and one line says what was checked.

| Section | Source | Notes |
|---|---|---|
| This week | the items below | a short lead for you, the most important item first |
| New papers (one section per journal group) | Crossref, OpenAlex | caps per group; high-volume journals can be limited to keyword matches |
| Other journals and preprints | OpenAlex discovery | relevant papers outside your journal list |
| Also noted (title only) | Crossref | clearly relevant titles with no abstract and a blocked page; no summary written |
| Watched pages | any web page | e.g. every "Analysis" article of one journal, regardless of topic |
| Your work and people you follow | OpenAlex | new papers citing your work (and which paper they cite); new papers by followed authors |
| Conferences | official sites | calls, deadlines, extensions, student travel grants; reminders |
| Funding | Grants.gov + funders you name | eligibility judged against your role |
| Opportunities | official sites, web search | fellowships, internships, jobs, awards, summer schools for students and early-career researchers |
| Policy and reports | official sites | only when something notable appeared |
| Run notes | the run | what was screened, what failed, keywords worth adding |

## How it works

```mermaid
flowchart LR
    P[profile.yaml] --> C[collect.py<br/>runs the steps below]
    C --> F1[fetch_papers.py<br/>Crossref + OpenAlex]
    C --> F2[fetch_people.py<br/>citations, followed authors]
    C --> F3[fetch_funding.py<br/>Grants.gov]
    L[(ledger:<br/>reported items,<br/>deadlines, feedback)] --> S
    F1 --> S[AI agent screens<br/>and verifies]
    F2 --> S
    F3 --> S
    W[web: watched pages,<br/>conferences, funders,<br/>opportunities, policy] --> S
    S --> B[brief.md] --> R[render_brief.py<br/>HTML + text] --> D[Gmail / SMTP /<br/>webhook / file]
    B --> L
```

Scripts do the deterministic work: API calls, publication-date logic, deduplication,
rendering, sending. The AI agent does the judgment: relevance to your research, reading the source,
writing the summary, deciding what matters most.

`collect.py` runs validation, the date window and every fetch step in one command, reuses
outputs younger than 24 hours, and writes `collect.json` with the status of each step.

Verification has two modes (`brief.verification`). **Strict** (default) opens the page of
every reported paper. **Standard** reports a paper from its record alone when the record has
title, DOI, venue, online date and abstract, and still opens pages for the top item, watched
pages, items without an abstract and doubtful dates; it is faster and uses fewer tokens.
Conferences, funding, opportunities and policy are always checked on official pages. The rules are in
[verification.md](skills/research-brief/references/verification.md).

## Configuration

Everything lives in one YAML file. A short excerpt:

```yaml
topics:
  core:
    - name: "Wildfire smoke and health"
      keywords: ["wildfire smoke", "smoke exposure", "wildfire PM2.5"]
papers:
  groups:
    - name: "Key journals"
      cap: 6
      journals:
        - {name: "Environmental Health Perspectives", issn: ["0091-6765", "1552-9924"]}
        - {name: "Nature Communications", issn: ["2041-1723"], scored_only: true}
opportunities:
  enabled: true
  kinds: [fellowships, internships, summer_schools]
  search_terms: ["air quality postdoc"]
brief: {verification: standard}
delivery: {method: auto, to: ["me@example.edu"], body: glance}
schedule:
  cadence: weekly    # daily | weekly | biweekly | monthly
  day: monday
  time: "07:30"
```

Full reference: [profile-schema.md](skills/research-brief/references/profile-schema.md).
Examples: [oil and gas methane (PhD student)](examples/profiles/oil-gas-methane.yaml),
[pollinator ecology (PhD student)](examples/profiles/pollinator-ecology.yaml),
[clinical epidemiology (postdoc)](examples/profiles/clinical-epidemiology-glp1.yaml),
[housing and eviction (PhD student, sociology)](examples/profiles/housing-eviction-sociology.yaml),
[LLM factuality (PhD student, computer science)](examples/profiles/nlp-llm-factuality.yaml),
[air quality and health (faculty)](examples/profiles/air-quality-health.yaml),
[hydrology lab (team brief)](examples/profiles/hydrology-lab-team.yaml).

## Delivery

`delivery.method: auto` tries these in order and falls back to files.

- **Email connector**: sends from your own account through an email tool connected to your
  agent, such as the Gmail connector in Claude or the Gmail plugin in the ChatGPT/Codex app.
  Command-line agents usually have no email connector; they use SMTP or a webhook.
- **SMTP**: any mailbox. For Gmail, use an app password.
- **Webhook**: Slack, Discord, Teams, Feishu, WeCom or a generic endpoint.
- **File**: Markdown, HTML and plain text in the run folder.

`body: glance` sends a short body (the opening section) and attaches the full `brief.html`,
which saves tokens when an email connector is used. `attach_references: true` attaches
`references.ris` and `references.bib` for Zotero, EndNote or Mendeley. For unattended runs,
SMTP or a webhook is recommended, because they read the files directly. Details:
[delivery.md](skills/research-brief/references/delivery.md).

## Learning from your feedback

Reply to a brief with item ids, for example "more like C2, less like D5". The agent records
them in the ledger, looks at the keywords, topics and journals that produced those items,
proposes profile changes (add a phrase, move a keyword to adjacent, add an exclude keyword,
adjust a cap), and applies them after you agree. See
[tune.md](skills/research-brief/references/tune.md).

## Privacy and data sources

- Your profile, secrets and history stay in `~/.research-brief/` on your machine.
- Outside services receive only search terms, ISSNs, DOIs, author IDs and URLs:
  [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/),
  [OpenAlex](https://openalex.org/), [Grants.gov](https://www.grants.gov/), ORCID, Zotero
  (only if you import a library, with your own key), `doi.org` for reference export, and the
  web pages the agent opens to verify items.
- OpenAlex without a key shares a $0.10 daily budget among everyone behind one IP address,
  about 100 searches. A free key at https://openalex.org/settings/api gives $1 per day; put it
  in `~/.research-brief/secrets.yaml` as `openalex_api_key: ...`.
- Google Scholar is never scraped. The agent may read your Scholar page once during setup; if
  Scholar blocks it, it uses OpenAlex with your name and institution instead.
- Email goes only to the addresses in your profile.

## FAQ

**Which AI agents does it work with?** It is built and tested in Claude Code. It also
installs in any agent that supports Agent Skills (`SKILL.md`), can run Python and can search
the web: OpenAI Codex, Gemini CLI, GitHub Copilot, Cursor, OpenCode, Amp and others. See
[Works with](#works-with).

**Can the brief be in another language, or in two?** English is the default. When you talk to
the agent in another language, setup asks whether you want English, your language alone
(`reader.language`), or a bilingual brief, English first and then your language
(`brief.second_language`, for example `zh-CN`). In a bilingual brief, headings, the opening
paragraph and every summary appear in both languages, while dates, links and numbers appear
once. See the [bilingual sample](examples/briefs/oil-gas-methane-zh-en/).

**Does it need Claude?** No. The instructions name capabilities (a shell, web search, web
fetch, an email tool if there is one), not vendor tools, so any agent that supports Agent
Skills and can run Python and web search can follow them.

**Why is "Key journals" empty some weeks?** No paper in those journals matched your topics
that week. The brief does not pad a section.

**Why do some dates say "Online" instead of "Published online"?** Elsevier, Cell Press and
RSC deposit no online date. The brief then shows the DOI registration date and labels it that way.

**Why did a paper from last month appear?** It was newly indexed: some publishers register
DOIs in batches (One Earth, for example), so a paper can show up weeks after it went online.

**Why does a summary say "from the indexed abstract"?** The publisher blocked automated
access (ScienceDirect, Nature, IOP, ACS, AGU, IEA and LBNL pages have all done this), so the
summary rests on the abstract in Crossref or OpenAlex.

**What if OpenAlex returns 429 or says the budget is used?** You hit the daily limit shared
by your IP address. Add a free API key (see Privacy), or rerun the next day.

**Does it read Google Scholar?** It never scrapes Scholar; the agent may open your profile page
once during setup, and uses ORCID/OpenAlex otherwise. Your homepage or a pasted description
also work.

**How long does a run take?** Usually 15 to 30 minutes and 50 to 100 tool calls. Standard
verification mode cuts both. Scheduled outside your working hours, it does not compete with
your own use of the agent (see [Schedule](#schedule)).

**Nature Communications or PNAS floods the screening list. What now?** Set `scored_only: true`
on those journals so only keyword-matched titles are listed.

**Why does discovery show odd items?** Discovery searches by keyword across all of OpenAlex.
Tighten `exclude_keywords` and keep the default discovery filters on.

**I am new and OpenAlex has no author record for me.** List DOIs of your papers under
`reader.identity.works`; citation tracking then uses them.

**The email connector uses many tokens.** Send `body: glance` with the full brief attached,
or use SMTP, which reads the files without passing them through the model.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `No module named yaml` | PyYAML missing | `python -m pip install pyyaml` |
| `No module named yaml` although PyYAML is installed | the script was run with `python -I` (isolated mode hides user-level packages) | run it with plain `python` |
| Exit code 2 | configuration problem (profile, SMTP or webhook settings) | read the message; run `validate_profile.py --profile ...` |
| 403 when opening a publisher page | publisher blocks automated access | expected; the item uses the indexed abstract, or goes under title only |
| Grants.gov detail pages fail in fetch tools | site needs a browser | use the details already in `funding.json`; the script has them |
| Claude Code cloud scheduled task cannot find the skill | cloud tasks do not see `~/.claude/skills` | use a desktop-app scheduled task, or put the skill in the repository's `.claude/skills/` (or enable it on your claude.ai account) |
| OpenAlex 429 or "budget" error | shared daily budget used | add a free API key, or rerun tomorrow |
| Zotero import returns 403 | wrong API key or library id | check the key's library access and the numeric user or group id |
| Codex cannot reach the APIs | the sandbox blocks network access and web search by default | enable network access in the sandbox (`-c sandbox_workspace_write.network_access=true`) and live web search (`-c web_search=live`) |
| Copilot CLI blocks a URL | the host is not on the allow list | add `--allow-url=<host>` |

## Limitations

- Many publisher sites block automated access; the brief then summarizes the indexed
  abstract and says so.
- Conference, opportunity and non-federal funding coverage depends on the sources in your
  profile and on web search. Grants.gov covers US federal funding only.
- Journals poorly covered by Crossref are not tracked yet (see the roadmap).
- A run is a long task, counted against your AI plan like any other task.
- End-to-end testing so far is in Claude Code; reports from the other agents in
  [Works with](#works-with) are welcome.
- In conference- and arXiv-first fields such as computer science, proceedings without an ISSN
  (ACL, NeurIPS) are not tracked as journals, and each topic search reads its first 50 results,
  so a busy week's preprints are sampled rather than covered in full
  ([computer science sample](examples/briefs/nlp-llm-factuality/)).
- The brief tells you what to read. It does not replace reading it.

## Roadmap

Done in this version: webhook delivery, Zotero library import, RIS/BibTeX export, feedback
loop, topic feed, opportunities, standard verification mode, one-command `collect.py`,
support for any Agent Skills tool with `tools/install.py`.

Later: arXiv category feeds and deeper preprint search for arXiv-first fields; end-to-end
tests in Codex, Gemini CLI, Copilot and Cursor; Zotero sync-back of
selected papers; RSS for journals poorly covered by Crossref; more chat platforms; shared
per-field conference and funding calendars.

## Related projects

- [zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily): daily arXiv
  recommendations based on your Zotero library, by email via GitHub Actions.
- [claude-scholar daily-paper-generator](https://github.com/Galaxy-Dawn/claude-scholar):
  daily arXiv/bioRxiv picks with bilingual summaries.
- [dailypaper-skills](https://github.com/huangkiki/dailypaper-skills): daily arXiv and
  Hugging Face papers into Obsidian notes.
- [research-article-weekly](https://github.com/aipoch/medical-research-skills): weekly PubMed
  report for a keyword.
- [ConferenceWatch](https://github.com/Zsun79/ConferenceWatch) and
  [ai-deadlines](https://github.com/mlciv/ai-deadlines): AI/ML conference deadlines.

This project focuses on journal-based fields and on putting papers, people, conferences,
funding and policy into one verified email on your schedule.

## Contributing

Issues and pull requests are welcome, especially example profiles for new fields and fixes
for publishers whose metadata comes out wrong. See [CONTRIBUTING.md](CONTRIBUTING.md) and
[docs/DESIGN.md](docs/DESIGN.md); AI coding agents working on the repository read
[AGENTS.md](AGENTS.md).

Two folders are Claude Code specific: `evals/` uses Claude Code's plugin-eval format, and
`.claude-plugin/` is the Claude Code marketplace entry. Other agents ignore both.

## Citation

See [CITATION.cff](CITATION.cff), or use "Cite this repository" in the GitHub sidebar.

## License

[MIT](LICENSE)

Built by a PhD student to replace a hand-maintained weekly alert prompt; issues and profiles
from other fields are welcome.
