# Sample brief: medicine (clinical epidemiology)

A real brief, compiled on 2026-12-02 by the skill in Claude Code for a postdoctoral fellow in clinical epidemiology who studies the cardiovascular and kidney outcomes of GLP-1 receptor agonists and SGLT2 inhibitors
(a fictional reader), for the week of Monday 2026-11-23 to Sunday 2026-11-29.

The reader was set up from a five-sentence description only (no ORCID, no Google Scholar), and
the run used `verification: standard` with delivery set to `file`. The profile is
[`clinical-epidemiology-glp1.yaml`](../../profiles/clinical-epidemiology-glp1.yaml).

Setup drafted the topics, keywords, journals (Diabetes Care, JAMA Internal Medicine, The BMJ
and others, plus NEJM and The Lancet for the major trials), conferences, NIH and other funders,
career opportunities and guideline sources. During setup the journal resolver picked a
Chinese-language edition for "The BMJ"; its ISSNs were corrected by hand after a Crossref check
(setup.md now asks for that check).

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
window). The funding and job links open on PCORI's and Stanford's own sites. Two NIH notices
that Grants.gov listed as "closing soon" were left out because their last due dates had passed;
the Run notes record this, the pages that blocked automated access, and open calls (ADA, SER)
recorded for later reminders.
