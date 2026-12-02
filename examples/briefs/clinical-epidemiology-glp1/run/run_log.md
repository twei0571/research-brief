# Run log: 2026-11-23_2026-11-29

- Run date: 2026-12-02 (America/New_York). First run for this profile; Setup done in the same session from the reader's description only (no ORCID, Google Scholar or homepage; no footprint script).
- Window: Mon 2026-11-23 to Sun 2026-11-29 (`previous_week`, from `schedule.cadence: weekly`; window.json confirms).
- Profile: `<workspace>/profile.yaml` (validate_profile: 0 errors, 0 warnings). Verification mode: standard. Delivery: file.
- Scheduled task: not created (sample run; the `schedule` block is in the profile).

## Scripts

| Step | Command | Result |
|---|---|---|
| Setup | resolve_journals.py (18 names, then "BMJ", "British Medical Journal") | 18 resolved; "The BMJ" first resolved to the Chinese edition (ISSN 1007-9742), fixed with ISSNs 1756-1833/0959-8138 after a Crossref check; old NEJM, Lancet and JAMA ISSNs dropped |
| Setup | validate_profile.py | valid, 0 warnings |
| Collect | collect.py --details 8 | exit 0 in 21.5 s; 387 papers in window (258 from 18 journals, 93 discovery, 4 preprints, 32 topic feed), 154 scored; 63 Grants.gov records, 0 new in window, 6 closing within 45 days; people skipped; 0 known deadlines. OpenAlex: 10 calls, no errors, no rate limit |
| Ledger | ledger.py seen (PCORI announcement, Stanford posting) | not previously reported |
| Ledger | ledger.py deadline-add x5 | ADA abstracts 2027-01-05, ADA late-breaking 2027-03-08, SER abstracts 2027-01-13, SER travel awards 2027-01-13, PCORI LOI 2027-01-06 |
| Render | render_brief.py --lang en | 7 sections, 14 items; brief.html, brief.txt, brief_glance.html/.txt |
| Ledger | ledger.py add-brief | 16 items recorded (14 items + 2 title-only) |

## Pages opened (run)

- Papers: doi.org redirects for 10.2337/dc26-2145, 10.1016/s2213-8587(26)00249-4, 10.1111/dom.71575, 10.3390/biomedicines14122721, 10.1161/circoutcomes.125.013268, 10.1093/ejhf/xuag345; mdpi.com (D1, opened), academic.oup.com (D3, opened), medrxiv.org (D4, D5, opened); diabetesjournals.org article and PDF (403), linkinghub.elsevier.com (JavaScript redirect) and thelancet.com (403), dom-pubs.onlinelibrary.wiley.com (403), ahajournals.org (403).
- Crossref works records for D1 to D5 (dates), then for all 14 DOIs in the final check.
- Conferences: professional.diabetes.org/scientific-sessions/abstracts (opened). SER, ISPE, EASD and ASN Kidney Week pages and the ADA Scientific Sessions page were opened during Setup in the same session.
- Funding: pcori.org funding list and the Methods announcement (opened twice), NIH Guide PAR-25-069 and PAR-25-070 (opened). NIDDK current opportunities and ADA current funding opportunities opened during Setup.
- Opportunities: facultypositions.stanford.edu posting (opened twice); careers.uh.edu (404); training.nih.gov (403). NIDDK K awards, NIH K99 and NIH LRP pages opened during Setup.

## Searches

- Opportunities: "pharmacoepidemiology assistant professor faculty position 2026 apply"; "clinical epidemiology assistant professor diabetes cardiometabolic position December 2026"; "cardiometabolic epidemiology postdoctoral fellowship 2027 application deadline".
- Policy: FDA approvals (semaglutide, tirzepatide, orforglipron) November 2026; EMA CHMP November 2026; CMS Medicare GLP-1 coverage November 2026; ADA Standards of Care 2027; FDA GLP-1 label or safety communications week of 23 November; KDIGO or ACC/AHA guidelines November 2026. Nothing dated in the window was found.

## Decisions and exclusions

- Top item [D1]: its page opened, so the summary is from the publisher page.
- Title only: the Diabetes Care semaglutide vs dapagliflozin trial and the Lancet Diabetes & Endocrinology CagriSema substudy (no abstract in Crossref or OpenAlex; publisher pages blocked).
- Dropped after screening: NEJM Perspective on semaglutide coverage restrictions (kept for a draft, cut for length), JAMA letters on dapagliflozin and AKI (correspondence), retatrutide and exercise meta-analyses, many off-field target trial emulations from discovery.
- Funding: NCI PAR-25-069/070 (incretin mimetics and cancer risk) left out: Grants.gov close date 2027-01-07 is the expiration date; the last NIH Guide due dates were 2026-10-05/11-05 (R01) and 2026-10-16/11-16 (R21).
- Conferences: ADA (2027-01-05, 34 days) and SER (2027-01-13, 42 days) deadlines are beyond `conferences.remind_within_days: 30`; recorded for later reminders.
- AHA meetings and AHA funding pages (professional.heart.org) return 403 to automated fetches, so AHA EPI|Lifestyle was not added to the watch list.

## Post-run check (2026-12-02)

- All 14 DOIs queried at api.crossref.org/works: titles match exactly; dates in the window (published-online or posted 2026-11-23 to 2026-11-29; B2 and the CagriSema substudy have no online date in Crossref and are labeled "Online" with the DOI registration date 2026-11-25, as the skill's rules require).
- E1 (pcori.org) and F1 (facultypositions.stanford.edu) re-opened: both on the organizer's own site, details unchanged. Fix applied: F1 location changed from "California, United States" to "Stanford, California" as stated on the page; re-rendered.

## Delivery

- Method: file. Brief at `<workspace>/runs/2026-11-23_2026-11-29/brief.html`. Nothing was sent.
