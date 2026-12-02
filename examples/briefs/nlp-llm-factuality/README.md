# Sample brief: computer science (natural language processing)

A real brief, compiled on 2026-12-02 by the skill in Claude Code for a PhD student in natural language processing who studies factual accuracy and hallucination in large language models
(a fictional reader), for the week of Monday 2026-11-23 to Sunday 2026-11-29.

The reader was set up from a five-sentence description only (no ORCID, no Google Scholar), and
the run used `verification: standard` with delivery set to `file`. The profile is
[`nlp-llm-factuality.yaml`](../../profiles/nlp-llm-factuality.yaml).

Setup drafted the topics, keywords, journals that Crossref covers (TACL, Computational
Linguistics, JAIR and others), arXiv preprints, conference deadlines (ACL, EMNLP, NAACL, ICML),
funders, PhD fellowships and research internships, and AI evaluation policy sources. After the
run, two Run-notes suggestions were applied to the profile: the preprint cap went from 3 to 6
and the conference reminder horizon from 30 to 45 days.

What this example shows about conference- and arXiv-first fields: the preprints and conference
deadlines carry the brief, while ACL, EMNLP and NAACL proceedings have no ISSN and are not
tracked as journals. Each topic search reads its first 50 results, so in a week with thousands
of new arXiv papers the brief samples them rather than covering all of them; the Run notes say
so.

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

How it was checked: every DOI was checked again against Crossref or arXiv afterwards (titles match; dates inside
the window). The conference links open on the organizers' sites; the two internships are on the
organizations' applicant boards, linked from their own careers pages (each item names that
page).
