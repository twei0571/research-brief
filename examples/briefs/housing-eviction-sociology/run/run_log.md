# Run log | 2026-11-23 to 2026-11-29

- Run date: 2026-12-02 (America/Chicago reader; machine clock US Eastern). Interactive first run right after Setup; delivery method `file`.
- Window (window.json): start 2026-11-23, end 2026-11-29, mode previous_week, run_id 2026-11-23_2026-11-29.

## Scripts
- `collect.py --details 8`: exit 0. validate ok · window ok · papers ok (26.9 s) · people skipped (people.enabled false) · funding ok (3.3 s) · deadlines ok (0 known).
  - Papers: 193 in window, 76 with score > 0, 4 excluded, 6 dropped; discovery kept 55 of 150 results (4 searches; 1 preprint); topic feed 28 of 38; abstracts crossref 78 / openalex 91 / missing 24; HTTP crossref 38, openalex 8 (OpenAlex-reported cost $0.0044). No OpenAlex errors or rate limits.
  - Funding: Grants.gov 24 unique opportunities, 0 new in the window, 15 closing within 60 days, 8 detail records; 14 requests.
- `ledger.py seen` (MSS, W.T. Grant): not seen. `ledger.py deadline-add` x5 (MSS 2026-12-21, MSS 2027-01-15, ASA 2027-02-25, W.T. Grant 2027-01-06, RSF Dissertation Research Grants 2027-02-02).
- `render_brief.py --lang en`: exit 0, 6 sections, 11 items (run twice; second after a wording fix in the lead).
- `ledger.py add-brief`: 11 items added.
- `export_references.py`: not run (delivery.attach_references false).

## Pages opened (WebFetch)
- Papers: doi.org -> tandfonline.com for B1 (403); mdpi.com for C2 (ok); onlinelibrary.wiley.com for C3 (403); osf.io for C4 (did not render). C1 (tandfonline.com) not attempted after the block. Crossref API records for C1-C4 (dates), and for all 9 DOIs in the post-check.
- Conferences: asanet.org annual meeting; populationassociation.org home, /paa2027, Demography special-issue post (2026-11-24, low fertility, off-topic); urbanaffairsassociation.org home, /conference/, /conference/important-dates/; appam.org; themss.org home and /2027-annual-meeting-information (twice); sssp1.org (502 x3 across home and a subpage).
- Funding: russellsage.org home, /apply/summer-institutes, /apply/application-deadlines (twice), /grants/dissertation-research; wtgrantfoundation.org home (twice), /funding/research-grants-on-reducing-inequality (twice); nsf.gov Sociology program; equitablegrowth.org funding pages (3; the 2027 early-career RFP requires an issued PhD); horowitz-foundation.org home (twice), /grants, /apply (deadline December 1, passed).
- Opportunities: irp.wisc.edu home, /training/, dissertation fellowship, national dissertation award, graduate research fellows, graduate student workshop; aauw.org American Fellowships (closed); spencer.org NAEd/Spencer (fall deadline); asanet.org/ddrig (2027 cycle not opening); dworakpeck.usc.edu HPRI (high school/undergraduate); poverty.ucdavis.edu BPSIR (undergraduate, archived); icpsr.umich.edu (403, setup).
- Policy: huduser.gov (did not render); jchs.harvard.edu (403); evictionlab.org (403, setup).

## Web searches (17)
Setup: SSSP 2027, APPAM 2027, HUD DDRG, NSF Sociology, Equitable Growth RFP. Run: ASA Student Forum travel awards, SSSP call (x2), eviction report November 2026, JCHS, Urban Institute, HUD PD&R, NLIHC, GAO, dissertation fellowships, eviction postdocs, summer institutes.

## Post-check
- Crossref: all 9 DOIs (B1-B5, C1-C4) match their titles; online/posted dates 2026-11-23 to 2026-11-27, all inside the window and identical to the brief.
- Non-DOI links: D1 (themss.org) and E1 (wtgrantfoundation.org) re-opened; both are the organizers' own pages and confirm every date and amount in the items.
- Fixes before render: lead sentence on B1 narrowed (tenant protections moderate exit; subsidies help recovery); B2 and C2 paraphrases tightened to the abstract wording; one Run-notes line corrected.

## Delivery
- Method `file`: nothing sent. Brief at `runs/2026-11-23_2026-11-29/brief.html` (also brief.md, brief.txt, brief_glance.html, brief_glance.txt).
- Scheduling (weekly, Monday 07:30 America/Chicago) is in the profile; no scheduled task was created in this example run.
