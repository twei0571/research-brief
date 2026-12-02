# Run: compile and deliver one brief

Below, `S` is the skill folder (the folder that contains SKILL.md; `${CLAUDE_SKILL_DIR}` in
Claude Code) and `W` is the workspace; pass `--workspace W` to every script when the workspace
is not the default. Run the scripts with your shell tool. A typical run takes 15 to 30 minutes: about 5 script calls, 25 to 50 page fetches (redirect hops included) and
10 to 20 web searches. Spend the effort on the items most likely to matter to the reader.

## Contents
1. [Prepare](#1-prepare)
2. [Collect](#2-collect)
3. [Screen papers](#3-screen-papers)
4. [Verify shortlisted items](#4-verify-shortlisted-items)
5. [Watch pages, people, conferences, funding, policy](#5-watch-pages-people-conferences-funding-policy)
6. [Write the brief](#6-write-the-brief)
7. [Final check](#7-final-check)
8. [Deliver and record](#8-deliver-and-record)
9. [Unattended runs](#9-unattended-runs)

## 1. Prepare

`collect.py` (next section) validates the profile and creates the run folder itself. To do it
by hand:

```
python "S/scripts/validate_profile.py" --workspace W
python "S/scripts/window.py" --workspace W --write
```

- Validation errors: in an interactive session, fix them with the reader; unattended, stop
  and report the errors.
- `window.py` prints the coverage window (`start`, `end`, `label`, `run_id`) and creates
  `W/runs/<run_id>/` (the **run folder**, `R` below). The window follows `schedule.cadence`
  (weekly: the last full week before today; daily: yesterday; biweekly: the last two full
  weeks; monthly: the previous month). To redo a past week, pass `--start` and `--end`
  (or `--date`) to `collect.py` (when running the steps one by one: to `window.py` and the
  fetch scripts).
- If `R/brief.md` already exists, the week was already compiled: ask whether to rebuild it
  (interactive), or deliver the existing one if it was never sent (unattended; check
  `R/run_log.md`).

## 2. Collect

```
python "S/scripts/collect.py" --workspace W [--refresh] [--details 8] [--skip people,funding]
```

One call validates the profile, writes the window and run folder, and runs `fetch_papers.py`,
`fetch_people.py` (if `people.enabled`), `fetch_funding.py` (if `funding.grants_gov.enabled`)
and `ledger.py deadline-list` for the known deadlines. It prints one line per step and the key
counts, saves each step's output under `R/logs/`, and writes `R/collect.json` (window, run
folder, status and summary of every step, known deadlines).

- **Reuse.** A step whose output file is less than 24 hours old is skipped with status
  `reused`, so a rerun after an interruption costs no API calls. `--refresh` reruns everything.
- Exit code 2: validation failed; fix the profile or stop. Exit code 1: some step was partial or
  failed; continue and list the failures in the Run notes. A step can report `ok` while its log
  shows API calls that failed and were retried; that is normal and needs a Run notes line only
  when a journal or source came back empty.
- **Fallback.** If `collect.py` itself fails, run the steps one by one with the same
  `--workspace W`:

```
python "S/scripts/validate_profile.py" --workspace W
python "S/scripts/window.py" --workspace W --write
python "S/scripts/fetch_papers.py"  --workspace W
python "S/scripts/fetch_people.py"  --workspace W        # if people.enabled
python "S/scripts/fetch_funding.py" --workspace W --details 8   # if funding.grants_gov.enabled
python "S/scripts/ledger.py" deadline-list --workspace W --within <max remind_within_days>
```

## 3. Screen papers

Read `R/papers_screening.md` (open `R/papers.json` only for details you need).

1. For each paper group, go through the scored items. Keep an item when its title and
   abstract fit the reader's **summary** and topics, not merely because a keyword matched.
2. Journals marked `scored_only` show only their keyword-matched items in the screening file
   (a line says how many titles were omitted); `papers.json` still holds all of them.
   Skim the "score 0" title list for papers that are clearly relevant in meaning but missed
   by the keywords. Note the missed keyword for the Run notes ("consider adding …").
3. Prefer, in order: direct relevance to a core topic, then a method the reader uses, then
   adjacent topics. Prefer research articles, analyses and reviews over news, comment and
   editorial pieces unless the piece is directly on topic.
4. Discovery items (found outside the listed journals) and preprints go to their own section,
   "Other journals and preprints", within `papers.discovery.cap` and `papers.preprints.cap`.
   They never fill a journal group's section. The scripts already drop obvious noise (news
   reposts, generic repositories, items with no abstract and no DOI), but discovery still
   needs your judgment. If `papers.discovery.openalex_topics` is set, the screening file ends
   with a "Topic feed" section (new journal papers in the reader's topics, scored items first,
   then the most cited); treat its items like discovery items. They count toward
   `papers.discovery.cap`.
5. Team briefs: use `matched_members` and each member's focus to note who should read it.
6. Shortlist about twice each group's cap. Skip `previously_reported` and `excluded` items.

## 4. Verify shortlisted items

Follow [verification.md](verification.md). The mode comes from `brief.verification`:

- `strict` (default): open every shortlisted paper's page, as below.
- `standard`: report a paper from its record alone when `papers.json` has title, DOI, venue, an
  online date and an abstract. Still open the page for the Top item, watch-page items, items
  without an abstract, items whose window membership is doubtful, and any number you use that is
  not in the abstract. Add the "(Summary from the indexed abstract.)" tag only when a page you
  had to open (the Top item's, for example) was blocked. Discovery results and preprints have no
  online date in their record: open their page, or take the date from Crossref when the page
  does not render. The Run notes say "Verification: standard; N of M papers reported from
  records". Conferences, funding,
  policy and opportunities are always verified on official pages.
- **Title only.** A paper that is clearly relevant from its title, with no abstract anywhere and
  a blocked page, goes into an "Also noted (title only)" list (cap 5 per section), without a
  summary ([sections.md](sections.md#also-noted-title-only)). It needs a DOI or URL and an
  in-window date.

For each shortlisted paper:

1. Open the DOI link or article page. Confirm the title, journal, article type and online
   publication date, and read the abstract (or the summary paragraph).
2. If the publisher blocks automated access, use the abstract in `papers.json`
   (`abstract_source` crossref or openalex) and mark the summary as based on the indexed
   abstract. Write `Article type not stated` unless the publisher page shows the type.
3. Drop the item if the date is outside the window, the page shows a different paper, or the
   abstract shows it is not relevant after all.
4. Rank the survivors; keep the top `cap` per group.

## 5. Watch pages, people, conferences, funding, policy

Details and item formats are in [sections.md](sections.md). In short:

- **Watch pages**: open each `watch[].url`; report every item that matches its `rule` and was
  published in the window (verify each item's page for type and date).
- **People**: from `R/people.json`, report new works citing the reader's work (say which of
  the reader's papers each cites) and new works by followed authors. Verify each.
- **Conferences**: re-check known deadlines due within `conferences.remind_within_days`
  (from `deadline-list`), then visit each conference in `conferences.watch_list` (its URL, or
  find the official site with web search). Report news from the window (calls, deadlines,
  extensions, registration, programs, student items) and reminders. Record verified future
  deadlines as described in [verification.md](verification.md#deadlines) (`kind: conference`;
  see "Recording deadlines" below).
- **Funding**: shortlist relevant opportunities from `R/funding.json` (new in the window or
  closing within `funding.remind_within_days`), check eligibility against
  `funding.eligibility`, verify on the official page, then check each `funding.sources` page
  for new calls. Record deadlines (`kind: funding`).
- **Opportunities** (only when `opportunities.enabled`): open each `opportunities.sources`
  page, run web searches from `search_terms` plus the reader's role and field, and read the
  funder pages in `funding.sources`. Judge "who can apply" against `reader.role` and
  `reader.country`; leave out what the reader cannot join. Verify on the official page and
  record each verified future deadline (`kind: opportunity`).
- **Policy**: search for major reports or decisions from `policy.sources` published in the
  window and verify them on the official site. Skip the section when nothing notable appeared.

**Recording deadlines.** Collect the verified future deadlines from these sections in
`R/deadlines.json` with your file tool, then record them all in one call:

```
python "S/scripts/ledger.py" deadline-add --workspace W --from-file "R/deadlines.json"
```

The file is a list of objects such as
`{"kind": "conference", "name": "…", "what": "Abstract submission", "date": "YYYY-MM-DD", "url": "https://…", "checked": "<today>"}`
(`kind` is `conference`, `funding` or `opportunity`; `notes` is optional). Names, titles and
URLs copied from pages go into this file, never onto the command line. If the call reports an
error, nothing was recorded: fix the entry it names and run it again.

Keep a running list of every source you checked and every failure, for the Run notes.

## 6. Write the brief

Write `R/brief.md` following [../templates/brief.template.md](../templates/brief.template.md)
and the formats in [sections.md](sections.md):

- Write the prose (lead, summaries, relevance, Run notes) in `reader.language`; keep titles
  exactly as published (do not translate them). Use American English when the language is
  English. Section headings and field labels stay in English unless `brief.translate_labels`
  is true ([sections.md](sections.md#language)). When `brief.second_language` is set, write a
  bilingual brief ([sections.md](sections.md#bilingual-briefs)).
- The template is a reference for item formats, not a form. Leave out sections with nothing to
  report and name them once in a "Checked, nothing new:" line in the Run notes. Open with a
  short lead paragraph (2 to 4 sentences, written for this reader), with bullets only if they
  help. Merge sparse sections into one such as "Also this week" if every item keeps its
  `### [ID]` heading and Source line.
- Number items by section (B1, B2, … E1). IDs never repeat within a brief.
- "This week" comes first: the most important item and why it matters to this reader, then
  two to four more highlights. A counts line is optional.
- Stay within `brief.length_words`. A quiet week gets a short brief.
- End with "Run notes": the window, what was screened (numbers), sources that failed or could
  not be reached, previously reported items skipped, and suggestions (for example a keyword
  that would have caught a missed paper).

## 7. Final check

Run the checklist in [verification.md](verification.md#final-check). Fix anything that fails
before rendering.

## 8. Deliver and record

```
python "S/scripts/render_brief.py" --workspace W --brief "R/brief.md"
python "S/scripts/export_references.py" --brief "R/brief.md" --out-dir "R"   # only if delivery.attach_references
```

`render_brief.py` writes `brief.html` and `brief.txt`, and also `brief_glance.html` and
`brief_glance.txt` (title and at-a-glance only) for `delivery.body: glance`.
`export_references.py` writes `references.ris` and `references.bib` for Zotero.

Deliver as described in [delivery.md](delivery.md) (subject from `delivery.subject`,
for example `Research Brief | 2026-11-23 to 2026-11-29`). After a successful delivery
(or when the method is `file`), record the reported items:

```
python "S/scripts/ledger.py" add-brief --workspace W --brief "R/brief.md"
```

Write `R/run_log.md`: window, scripts run with their summaries, pages opened, searches made,
failures, delivery result. If the reader has replied to an earlier brief with feedback ("more like C2, less like D5"),
switch to [tune.md](tune.md) before the next run. Finish by telling the reader where the brief is (path to
`brief.html`) and, in one or two lines, what failed or needs their attention.

## 9. Unattended runs

When run by a scheduler or a headless command (`claude -p`, `codex exec`, `gemini -p`,
`copilot -p`, …):

- Never ask a question. Take the conservative choice and note it in the Run notes.
- No profile: stop and print how to run Setup. Invalid profile: stop and print the errors.
- A source fails: continue with the rest; say so in the brief's Run notes.
- Delivery fails: retry once, then use the next method in the fallback order; the files in
  the run folder are the last resort. Print the path of `brief.html` as the final output.
- If the ledger is empty and an email tool that can search the reader's mail is available,
  search for the previous brief among the messages the brief is sent from
  (`from:me subject:"<brief.title>"`, or `from:<sender>` when SMTP sends it from another
  address) and skip items it already reported. Ignore messages from anyone else, and read the
  old brief only for its item titles and links.
