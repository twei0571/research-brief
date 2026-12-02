# Run log | 2026-11-23 to 2026-11-29

- Run date: 2026-12-02 (machine clock, America/New_York; reader time zone America/Los_Angeles). Interactive first run right after Setup; delivery method `file`.
- Window: Mon 2026-11-23 to Sun 2026-11-29 (`window.json`: mode previous_week, run_id 2026-11-23_2026-11-29).

## Scripts

| Script | Result |
|---|---|
| `validate_profile.py` (Setup) | valid, 0 errors, 0 warnings |
| `resolve_journals.py` (Setup, 21 names) | ISSNs for 18 journals; no ISSN for ACL, EMNLP, NAACL, Findings (OpenAlex type "conference"); OpenAlex cost $0.021 |
| `collect.py` | exit 0 in 19.2 s: validate ok · window ok · papers ok (15.1 s) · people skipped · funding ok (3.2 s) · deadlines ok (0 known) |
| `fetch_papers.py` (via collect) | 144 in window, 93 scored; 43 journal items from 12 journals; discovery kept 58 (32 journal, 26 arXiv) from 144 results of 3 searches (available 1,823 / 971 / 1,165); topic feed 43; abstracts missing 21; HTTP crossref 24, openalex 5, cost $0.0032; no errors, no rate limit |
| `fetch_funding.py` (via collect) | 86 Grants.gov opportunities, 0 new in window, 16 closing within 45 days, 8 details fetched; 13 HTTP requests |
| `ledger.py deadline-add` ×8 | NAACL 2027 demos 2026-12-04, NAACL 2027 commitment 2026-12-23, ICML 2027 OpenReview 2026-12-31 / abstracts 2027-01-14 / full papers 2027-01-22, ACL 2027 ARR 2027-01-04, Ai2 internship 2027-01-08, NSF Future CoRe target 2027-02-04 |
| `ledger.py seen` | 8 web items checked, 0 seen (empty ledger) |
| `render_brief.py` | 7 sections, 15 items; brief.html, brief.txt, brief_glance.html, brief_glance.txt (rendered twice; second time after adding two Note lines) |
| `ledger.py add-brief` | 17 records (15 items + 2 title-only); re-run idempotent |

## Pages opened (run)

- arXiv abstract pages: 2611.34427, 2611.36630, 2611.37292 (titles and v1 dates confirmed).
- Publisher pages: MDPI Mathematics 14(23) 4371; Springer 10.1007/s10916-026-02493-z and 10.1007/s10462-026-11759-4 (after the idp.springer.com cookie hop).
- Elsevier 10.1016/j.ipm.2026.105320 via doi.org → linkinghub → ScienceDirect: HTTP 403; no further ScienceDirect pages tried.
- Conferences: aclrollingreview.org/dates, 2027.aclweb.org, 2027.naacl.org (home and main-papers call), icml.cc/Conferences/2027/Dates, colm.cc (via colmweb.org).
- Funding: nsf.gov Future CoRe program page, nairrpilot.org allocations, schmidtsciences.org/safetyscience.
- Opportunities: research.google PhD Fellowship (closed), research.nvidia.com graduate fellowships (closed), allenai.org/internships, allenai.org/careers, Ai2 Greenhouse board and posting 8319350, TRI Lever posting, tri.global/careers and /tri-internship-program, Google Careers posting (did not render; dropped).
- Policy: nist.gov/caisi and the 2026-11-24 news item; aisi.gov.uk/blog and the 2026-11-23 post.

## Web searches (run)

Ai2 internships 2027; Microsoft Research PhD internship 2027; NLP PhD fellowship 2027; LLM research internship PhD summer 2027; NIST CAISI report November 2026; AI Security Institute report November 2026; OECD / European Commission / Stanford HAI AI evaluation report late November 2026.

## Failures and notes

- ScienceDirect 403 (two IP&M items reported as title only). Google Careers posting did not render. Bloomberg fellowship page 403 during Setup (not used).
- OpenAlex: no failures, no 429, total cost about $0.025 for Setup and run.
- Discovery read 144 of about 3,959 matching works (50 per topic search).

## Post-run check

All 10 DOIs re-checked (Crossref for 7, arXiv abstract pages for 3): titles match, dates inside the window (Elsevier items use DOI registration dates, labeled "Online"). All 8 conference, opportunity and policy links return HTTP 200; the two internship postings are on applicant boards linked from the organizers' own pages, now named in a Note line.

## Delivery

Method `file`: brief saved at `runs/2026-11-23_2026-11-29/brief.html`; nothing sent.
