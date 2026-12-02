# Sample brief: ecology (pollinators in farmland)

A real brief, compiled on 2026-12-02 (UTC) by the skill in Claude Code for a fictional PhD
student in pollinator ecology, for the week of Monday 2026-11-23 to Sunday 2026-11-29.

The reader was set up from a five-sentence description only (no ORCID, no Google Scholar):
Setup drafted the topics, keywords, 15 journals, conferences, funders and opportunity sources,
and the run followed with `verification: standard` and delivery set to `file`. The profile is
[`pollinator-ecology.yaml`](../../profiles/pollinator-ecology.yaml); after the run, the keyword
suggestions from its Run notes were applied to it (three broad method keywords moved out of the
core topics; "prairie strip", "flower cover" and "floral resources" added) and the official
ESA 2027 URL was filled in.

After the run, the title line was set to the skill's default title, "Research Brief", and the
HTML and text files were rendered again; nothing else in the brief was changed.

- [brief.md](brief.md): the Markdown source the agent wrote
- [brief.html](brief.html): the email body produced by `render_brief.py`
- [brief.txt](brief.txt): the plain-text alternative
- [run/run_log.md](run/run_log.md): the run log (scripts run, pages opened, pages that blocked
  access), and [run/papers_screening.md](run/papers_screening.md): every paper in the window as
  the agent screened it (abstract excerpts removed; local paths replaced by `<workspace>`)
- [brief_glance.html](brief_glance.html) / [brief_glance.txt](brief_glance.txt): the short
  body used by `delivery.body: glance` (the full brief goes as an attachment)
- [screenshot.png](screenshot.png): the top of the HTML as an email client shows it

How it was checked: all nine DOIs were checked again against Crossref afterwards; titles match
and every online or posted date falls inside the window. The conference and award links open on
the organizers' own sites. The Run notes record what was screened, which pages blocked
automated access (bioRxiv, Wiley) and what was checked without anything new (funding, policy).
