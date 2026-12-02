# Sample brief: energy and environment (oil and gas methane)

A real brief, compiled on 2026-12-01 (US Eastern time) by the skill in Claude Code for a fictional PhD
student who studies methane emissions from oil and gas, for the week of Monday 2026-11-23 to
Sunday 2026-11-29.

The reader was set up from a five-sentence description only (no ORCID, no Google Scholar):
Setup drafted the topics, keywords, 18 journals, conferences, funders, policy sources and
opportunity sources, and the run followed with `verification: standard` and delivery set to
`file`. The profile is [`oil-gas-methane.yaml`](../../profiles/oil-gas-methane.yaml). After the
run, the keyword suggestions from its Run notes were applied to it: "methane detection",
"methane budget" and "methane sources" added; "inverse modeling" moved from the core topics to
an adjacent topic, because it pulled off-topic papers into discovery; "beef cattle" added to
the exclude list. The suggested exclusion "rice paddy" was left out, because it would also drop
national inversions such as [B2].

Three edits were made to the brief after the run: the units in [B2] and [B4] were set as
superscripts (Tg a⁻¹, kg h⁻¹), the last sentence of the [D2] summary was rewritten from the
abstract for clarity, and the title line was set to the skill's default title, "Research Brief"
(the HTML and text files were rendered again).

- [brief.md](brief.md): the Markdown source the agent wrote
- [brief.html](brief.html): the email body produced by `render_brief.py`
- [brief.txt](brief.txt): the plain-text alternative
- [run/run_log.md](run/run_log.md): the run log (scripts run, pages opened, pages that blocked
  access), and [run/papers_screening.md](run/papers_screening.md): every paper in the window as
  the agent screened it (abstract excerpts removed; local paths replaced by `<workspace>`)
- [brief_glance.html](brief_glance.html) / [brief_glance.txt](brief_glance.txt): the short
  body used by `delivery.body: glance` (the full brief goes as an attachment)
- [screenshot.png](screenshot.png) / [screenshot-full.png](screenshot-full.png): the top and
  the whole of the HTML as an email client shows it (820 px wide, rendered at 2x)

How it was checked: every DOI was checked again against Crossref afterwards; titles match and
every online or posted date falls inside the window. The conference and fellowship links open
on the organizers' own sites. The Run notes record what was screened (726 items), which pages
blocked automated access (pubs.acs.org, ScienceDirect, agu.org, iea.org and others), one paper
dropped because its page dated it after the window, and what was checked without anything new
(funding, policy).

A bilingual (English and Chinese) version of this brief is in
[../oil-gas-methane-zh-en/](../oil-gas-methane-zh-en/).
