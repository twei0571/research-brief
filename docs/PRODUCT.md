# Product brief

## Problem

Researchers keep up with their field through a patchwork: journal alert emails, Google
Scholar alerts, conference mailing lists, funder newsletters, colleagues' tips. The result
is either too much (daily alert floods) or too little (missed deadlines, missed papers in
journals nobody set an alert for). Existing AI digest tools mostly watch arXiv, which leaves
out the many fields that publish in journals, and they cover papers only, not the
conferences, funding calls and policy reports that also shape a researcher's week.

## Who it is for

- **Individual researchers** (PhD students, postdocs, faculty, research staff) in fields that
  publish mainly in journals: energy, environment, earth sciences, engineering, public
  health, social sciences, and also fields that use preprints.
- **Research teams** (a lab, a project, a center) that want one shared brief with each item
  tagged for the members it concerns.

## Jobs to be done

1. "Tell me which new papers in my area are worth my time this week, and why."
2. "Don't let me miss a conference deadline or a funding call I could apply for."
3. "Show me who is building on my work."
4. "Set it up from my Google Scholar or homepage; don't make me write keyword lists."
5. "Make it trustworthy: I should never chase a paper that does not exist."

## Principles

1. **Verified**: every item comes from a page or record opened during the run; nothing is
   invented; missing facts are written as "not stated".
2. **Relevant, not exhaustive**: caps per section; empty sections are fine.
3. **Regular and quiet**: one email on the reader's schedule (weekly by default; daily, every two
   weeks or monthly), no repeats.
4. **Journal-first**: complete tables of contents of chosen journals via Crossref, with the
   publisher-specific date pitfalls handled, plus discovery beyond the list.
5. **Private by default**: profile, secrets and history stay on the reader's machine.
6. **Portable**: one skill folder written to the open Agent Skills standard. It is built and
   tested in Claude Code and installs in any agent that supports `SKILL.md` and can run Python
   and search the web (OpenAI Codex, Gemini CLI, GitHub Copilot, Cursor and others). The instructions name capabilities,
   not vendor tools. Email through a connected email tool or any SMTP server; plain files as
   the fallback.

## Scope of v0.1

- Agents: any Agent Skills tool; `tools/install.py` installs the skill in `~/.agents/skills/`
  (read by every supported agent except Claude Code) and `~/.claude/skills/`. Claude Code is
  tested end to end; the other agents follow their vendors' documentation. Scheduling through
  built-in schedulers (Claude desktop app, ChatGPT/Codex app) or cron / Task Scheduler with the
  agent's headless mode.
- Setup from links: Google Scholar (best effort), ORCID, OpenAlex, a Zotero library,
  homepage or CV, or a short description; drafts topics, keywords, journals, people to follow.
  Readers with no OpenAlex author record can supply their own DOIs.
- Sections: at a glance; papers by journal group (with preprints, a keyword-free topic feed
  and filtered discovery, `scored_only` for high-volume journals); title-only mentions;
  watched pages; citations of the reader's work and new papers by followed authors;
  conferences (with deadline reminders); funding (Grants.gov plus named funders, with
  eligibility labels); opportunities for students and early-career researchers (fellowships,
  internships, jobs, awards, summer schools); policy and reports; run notes. Empty sections
  are left out.
- Verification modes: strict (default) and standard.
- One-command collection (`collect.py`) with reuse of fresh outputs.
- Team mode, custom cadence, any brief language.
- Delivery by an email connector (such as the Gmail connector in Claude), SMTP (with attachments), webhook (Slack, Discord, Teams,
  Feishu, WeCom, generic), or files; compact `glance` body; RIS and BibTeX export.
- Feedback loop: "more like C2, less like D5" is recorded and turned into proposed keyword
  changes.
- Ledger of reported items, known deadlines and feedback.

## Not in v0.1

- A web dashboard or a hosted service.
- Full-text reading behind paywalls (the brief uses what is openly accessible).
- Writing selected papers back to Zotero.

## Roadmap ideas

- RSS feeds for journals that are poorly covered by Crossref.
- Zotero sync-back of selected papers.
- More chat platforms.
- End-to-end tests in agents other than Claude Code.
- Shared conference and funding calendars per field, contributed by users.

## How we will know it works

- The reader keeps it running after four weeks.
- At least one item per brief is something the reader says they would have missed.
- Zero fabricated items reported by users.
