# Run log | 2026-11-23 to 2026-11-29

- Run date: 2026-12-01 (America/New_York). Interactive first run right after Setup; delivery.method = file.
- Window: Mon 2026-11-23 to Sun 2026-11-29, mode previous_week (window.json).

## Scripts

| Script | Result |
|---|---|
| resolve_journals.py (Setup) | 18 journals resolved via OpenAlex (18 calls). JGR Atmospheres kept with its current ISSNs only. |
| validate_profile.py | valid, 0 errors, 0 warnings |
| collect.py --details 8 | exit 0 in 36 s. validate ok · window ok · papers ok · people skipped (people.enabled false) · funding ok · deadlines ok (0 known) |
| fetch_papers.py (via collect) | 705 items in window (673 journal items from 18 journals, 27 discovery, 5 preprints from 137 OpenAlex results); 50 scored > 0; 426 score-0 titles of scored_only journals omitted; 21 notices dropped; 15 discovery results filtered. HTTP: Crossref 39 calls (3 failed, retried, no errors recorded), OpenAlex 17 calls (0 failed, no 429; reported cost $0.0044). |
| fetch_funding.py (via collect) | 21 Grants.gov opportunities from 6 keyword searches; 0 new in window; 7 closing within 45 days (none relevant); 8 detail records |
| ledger.py deadline-add | 5 deadlines recorded: EGU27 abstracts 2027-01-12; Atmospheric Chemistry GRC 2027-07-04; EDF Climate Corps 2026-12-20; NASA OSTEM summer 2027-03-01 and fall 2027-05-24 |
| render_brief.py | brief.html, brief.txt, brief_glance.html, brief_glance.txt; 7 sections, 12 items, no warnings |
| ledger.py add-brief | 13 items recorded (12 items + 1 title-only entry) |

## Pages opened (this run, after collection)

- Papers: doi.org redirects for B1, D1, D2, title-only entry, Optics Letters paper; amt.copernicus.org (B4, B6: type and dates); gmd.copernicus.org (D1); opg.optica.org (Optics Letters paper: Published 2026-12-01, dropped).
- Blocked or empty: pubs.acs.org (403, B1 Top item: indexed abstract used); linkinghub.elsevier.com (JS redirect) and sciencedirect.com (403) for the title-only entry; eartharxiv.org view page and PDF (empty render, D2 record used).
- Conferences (Setup and run): egu27.eu; grc.org (Atmospheric Chemistry 2027); gml.noaa.gov/gmac; carleton.ca/canch4; eemdl.utexas.edu; cvent.utexas.edu (EEMDL 2026 event); events.ecmwf.int (IWGGMS-22). Blocked: agu.org, annual.ametsoc.org (403).
- Funding: nsf.gov GEO Core (NSF 26-516) and AGS Atmosphere Cluster (archived) and GEO core page; science.nasa.gov SARA solicitations page (ROSES-26 not confirmed); energy.gov methane mitigation technologies and HGEO solicitations. Blocked: cpo.noaa.gov (403). 404: science.nasa.gov ROSES-2026 and solicitations index URLs.
- Opportunities: science.osti.gov/wdts/scgsr (closed); nasa.gov internship programs; business.edf.org Climate Corps US fellows (twice); edec.ucar.edu Graduate Visitor Program (closed). LLNL careers page returned 406.
- Policy: iea.org (403), unep.org (403), carbon-pulse.com (403, news lead only).

## Web searches (23)

EGU27 deadline; IWGGMS 2027; NOAA GMAC 2027; AMS 2027 student items; Atmospheric Chemistry GRC 2027; methane conferences 2027; EEMDL; NSF atmospheric chemistry; NASA ROSES-2026 FINESST/CMS; DOE SCGSR; NASA internships summer 2027; EDF Climate Corps 2027; NCAR GVP 2027; EPA methane November 2026; UNEP IMEO Eye on Methane 2026; EU methane regulation November 2026; IEA methane November 2026; IEA progress report (iea.org); EPA GHGRP November 2026 (epa.gov); CCAC Global Methane Pledge November 2026; GHG remote sensing summer school 2027; methane PhD internship 2027; SSIM-GHG 2027.

## Checks after writing

- Crossref API for all 11 DOIs in brief.md: every title matches; every online/posted date is inside the window (title-only entry: no online date deposited, DOI created 2026-11-28, labeled "Online").
- Conference and opportunity links (egu27.eu, business.edf.org) were opened on the organizers' own sites during this run.

## Delivery

- Method file: nothing sent. Brief at runs/2026-11-23_2026-11-29/brief.html.
- Scheduled task not created (test run); the profile's schedule block is weekly, Monday 07:30 America/New_York.
