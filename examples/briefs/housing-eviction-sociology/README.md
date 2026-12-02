# Sample brief: sociology (housing and eviction)

A real brief, compiled on 2026-12-02 by the skill in Claude Code for a PhD student in sociology who studies housing insecurity, eviction and neighborhood inequality in US cities
(a fictional reader), for the week of Monday 2026-11-23 to Sunday 2026-11-29.

The reader was set up from a five-sentence description only (no ORCID, no Google Scholar), and
the run used `verification: standard` with delivery set to `file`. The profile is
[`housing-eviction-sociology.yaml`](../../profiles/housing-eviction-sociology.yaml).

Setup drafted the topics, keywords, journals (American Sociological Review, Social Forces,
City & Community, Housing Policy Debate, Demography and others), SocArXiv preprints, conferences,
federal and foundation funders, dissertation fellowships and housing policy sources. The Key
journals had only book reviews and editorials that week, so that section is left out and named
in the Run notes.

After the run, the title line was set to the skill's default title, "Research Brief", and the
HTML and text files were rendered again; nothing else in the brief was changed.

- [brief.md](brief.md): the Markdown source the agent wrote
- [brief.html](brief.html): the email body produced by `render_brief.py`
- [brief.txt](brief.txt): the plain-text alternative
- [run/run_log.md](run/run_log.md): the run log (scripts run, pages opened, pages that blocked
  access), and [run/papers_screening.md](run/papers_screening.md): every paper in the window as
  the agent screened it (abstract excerpts removed; local paths replaced by `<workspace>`)
- [brief_glance.html](brief_glance.html) / [brief_glance.txt](brief_glance.txt): the short
  body used by `delivery.body: glance`
- [screenshot.png](screenshot.png): the top of the HTML as an email client shows it

How it was checked: every DOI was checked again against Crossref afterwards (titles match; dates inside the
window). The conference and funding links open on the Midwest Sociological Society's and the
William T. Grant Foundation's own sites. The Run notes record what was screened, which pages
blocked automated access, and open calls (ASA 2027, Russell Sage Foundation) recorded for later
reminders.
