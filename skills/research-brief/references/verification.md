# Verification rules

A brief is only useful if the reader can trust every line without checking it. These rules
apply to every section.

## What counts as a source

An item may be reported only if, during this run, you opened at least one of:

1. **The primary page**: the article page or DOI landing page, the conference organizer's
   site, the funder's program page, the organization's report page; or
2. **A bibliographic record fetched by the scripts in this run**: the Crossref or OpenAlex
   record in `papers.json` / `people.json`, or the Grants.gov record in `funding.json`.

Search result snippets, news articles, social media posts, mailing lists and your own memory
are **leads**: follow them to a primary page before reporting anything. If you cannot reach a
primary page or record, leave the item out (or, for a high-value item, mention it in the Run
notes as "not verified").

Following a site's own redirects (cookie or consent pages, sign-in hops that end on the
article) is normal browsing. An openly available PDF of the paper on the publisher's or
preprint server's site is a primary page too.

When a site blocks automated access, do not retry with tricks, other user agents, mirrors,
caches or archives. Use the bibliographic record and say so in the summary.

## Facts

- Titles exactly as published, including capitalization and special characters. In
  `brief.md`, put a backslash before any `[`, `]`, `<` or `>` in copied text (titles, names,
  quotes) so it stays plain text; the renderer and the ledger remove the backslash.
- Every name, number, date, deadline and amount must appear on the source you opened. If it
  does not, write "not stated". Never estimate, round up, or fill in a "typical" value.
- Summaries describe what the source says. Do not add claims about importance that the source
  does not support; the `Relevance` line is where you explain why it matters to the reader.
- No adjectives such as "groundbreaking", "novel" or "first-ever" unless quoting.
- Never present a preprint as peer reviewed.
- Web fetch tools may return a paraphrase rather than the page's exact text. Take numbers
  from the abstract text in `papers.json` / `people.json` when it is there. Otherwise ask the
  fetch tool a targeted question ("What value does the abstract give for X?") and report only
  numbers it confirms.
- Database records can carry small errors (misspelled author names, "&" for "and" in journal
  names). The publisher page wins when they differ.

## Dates

- Papers: the online publication date. Prefer the date on the publisher page; otherwise the
  `online_date` in `papers.json`. Its `date_basis` is `published-online`, `doi-registered`
  (the publisher deposits no online date; registration is the closest proxy) or
  `openalex-publication-date` (discovery items). Print-issue dates do not count. How to label
  each case: [sections.md](sections.md#papers).
- Inside the window (inclusive) → eligible. Outside → excluded, except conference, funding and
  opportunity deadlines reported as "Reminder", opportunities with a rolling deadline, and the
  late-indexing case below.
- **Late indexing.** Some journals register DOIs in batches, so a paper can appear in the
  indexes this week although the publisher page shows an earlier online date. If the item has
  `date_basis: doi-registered`, was registered inside the window, was never reported before,
  and went online no more than 60 days before the window, include it and print the true date
  with a note: `Published online 2026-10-30 (newly indexed)`.
- If you cannot establish the date, exclude the item, or label it "(date unverified)" only
  when it is clearly important; never more than one or two such items per brief.

## No repeats

- Skip items with `previously_reported: true` in the script outputs.
- For items found by web search (conferences, funding, policy, watch pages), check them
  before writing them in: list their URLs and titles in `R/seen.json`
  (`{"url": ["https://…"], "title": ["…"]}`) with your file tool and run
  `python "S/scripts/ledger.py" seen --workspace W --from-file "R/seen.json"`. Titles copied
  from pages never go onto the command line.
- A reminder about a deadline that was announced in an earlier brief is not a repeat; it is
  labeled "Reminder".

## Deadlines

Conference, funding and opportunity deadlines are counted from the run date (the day the
brief is compiled). Report only deadlines on or after the run date. A funding program or
opportunity that takes applications at any time (or states no deadline) is labeled "rolling"
and has no deadline to record. Record every verified future
deadline that is relevant and that the reader can meet, whether or not it is reported this
week (`ledger.py deadline-add`), so a later brief can remind the reader. Do not record past
deadlines or calls the reader cannot apply for.

## Verification modes

`brief.verification` in the profile:

- **`strict`** (default): every reported paper's page is opened, as in "What counts as a source".
- **`standard`**: a paper may be reported from its record alone (`papers.json` / `people.json`)
  when the record has a title, DOI, venue, an online date (`date_basis` published-online or
  doi-registered) and an abstract. Pages are still opened for: the Top item; watch-page items
  (the article type comes from the page); items without an abstract; items whose window
  membership is doubtful; and any number in a summary that is not in the abstract text. The
  tag "(Summary from the indexed abstract.)" is added only when a page this mode requires you
  to open (the Top item's, for example) was blocked. The Run notes state
  "Verification: standard; N of M papers reported from records".
  Discovery results and preprints have no online date in their record (`date_basis:
  openalex-publication-date`), so they are never reported from the record alone: open their
  page for the date, and if it does not render, take the online or posted date from Crossref
  (`https://api.crossref.org/works/<doi>`).
- In both modes, conferences, funding, policy and opportunities are verified on official pages.

**Title only.** A paper that is clearly relevant from its title, with no abstract in any record
and a page that blocks automated access, may go into an "Also noted (title only)" list
([sections.md](sections.md#also-noted-title-only)). No summary is written, and nothing is said
about its content. It needs a DOI or URL and an online date inside the window.

## Final check

Before rendering, confirm every line of this list. Fix the brief, or remove the item.

1. Every item has a link that you opened in this run, or whose record the scripts fetched. In
   standard mode, papers reported from records are checked against the record: title, DOI,
   venue and date match it.
2. Every paper's date is inside the window (or the paper is labeled "newly indexed"); every
   conference, funding and opportunity item is labeled `New`, `Reminder` or (funding and
   opportunities) `rolling`.
3. No item appears in `ledger/reported.jsonl`; no item appears twice in this brief.
4. Every number and date in each summary appears in its source (the abstract or the page).
   Title-only entries carry a DOI or URL and an in-window date, and no summary.
5. Every section respects its cap. Sections with nothing are omitted and named once in the
   "Checked, nothing new" line.
6. IDs are unique and the "at a glance" bullets cite existing IDs.
7. Watch sections contain only items that match their rule.
8. The brief is in `reader.language` and within `brief.length_words` (quiet weeks may be shorter).
   If `brief.second_language` is set, the lead and every summary and relevance line also appear
   in that language, with the same numbers.
9. Run notes list the window, what was screened, every failure, the "Checked, nothing new"
   line, and (standard mode) the verification line.
10. Recipients are exactly `delivery.to`.
