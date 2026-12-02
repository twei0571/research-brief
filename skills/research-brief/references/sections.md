# Sections and item formats

## Contents
- [Section order](#section-order)
- [Markdown rules](#markdown-rules)
- [Language](#language)
- [A. This week](#a-this-week)
- [Papers](#papers) (dates, article types, links)
- [Also noted (title only)](#also-noted-title-only)
- [Other journals and preprints](#other-journals-and-preprints)
- [Watch pages](#watch-pages)
- [Your work and people you follow](#your-work-and-people-you-follow)
- [Conferences](#conferences)
- [Funding opportunities](#funding-opportunities)
- [Opportunities](#opportunities)
- [Policy and reports](#policy-and-reports)
- [Run notes](#run-notes)

## Section order

The table lists the sections a brief can have, in order. A brief contains only the sections
that have something to report; the rest are left out. Letters go in order to the sections that
are present, so letters differ between readers and weeks. IDs are the letter plus a number
(B1, B2).

| Order | Section | Can appear when | Cap |
|---|---|---|---|
| A | This week (opening) | always | `brief.at_a_glance_bullets` bullets in total, if bullets are used |
| B, C, … | New papers: `<group name>` (one section per paper group, only papers from that group's journals) | the group has items | `papers.groups[].cap` |
| next | Other journals and preprints | discovery or preprints enabled | `papers.discovery.cap` + `papers.preprints.cap` (each limit applies separately) |
| next | `<watch name>` (one section per watch page) | `watch` not empty | `watch[].cap` |
| next | Your work and people you follow | `people.enabled` | `people.cap` |
| next | Conferences | `conferences.enabled` | `conferences.cap` |
| next | Funding opportunities | `funding.enabled` | `funding.cap` |
| next | Opportunities | `opportunities.enabled` | `opportunities.cap` |
| next | Policy and reports | `policy.enabled` | `policy.cap` |
| last | Run notes (no letter) | always | |

- **Sections without items are omitted.** List them once, in the Run notes (or right after the
  opening), as `Checked, nothing new: Nature Climate Change Analysis articles · Conferences · Funding.`
  Never print "No new items this week." more than once; prefer to leave it out.
- Sparse sections may be merged into one, such as "Also this week", with items from several
  kinds, provided every item keeps its `### [ID]` heading and a Source line. Watch pages,
  people and opportunities keep their own sections when they have items.
- Items beyond a cap are left out. The Run notes may give how many relevant items were left
  out and suggest raising the cap; do not list them.

## Markdown rules

`render_brief.py` and `ledger.py` parse the brief. The parser needs only this:

- `# ` title once; `## <Letter>. <Name>` section headings; `### [<ID>] <title>` for items;
  `- **Label:** value` bullets for fields. Opportunities carry their link in **Link** instead of
  **Source**. Everything else (paragraphs, plain bullets, `---`)
  is free.
- **Required in every item:** the title line, a link (in **Source**, or in **Link** for
  conferences, funding and opportunities) and a **Summary**. Other fields (Relevance, For, Cites,
  Deadline, …) are added when they carry information.
  You may add one or two fields of your own, such as **Method** or **Why now**.
- Links as `<https://…>` or `[text](https://…)`. For papers, use the DOI link whenever the
  record has a DOI (arXiv DOIs look like `10.48550/arXiv.2611.31960`); otherwise the page URL.
  The ledger recognizes repeats by DOI first.
- Inline `**bold**` and `_italic_` are fine. Do not use backticks or code formatting.

## Language

The prose (opening, summaries, relevance lines, Run notes) is written in `reader.language`
(English by default); a bilingual brief adds a second language
([Bilingual briefs](#bilingual-briefs)).
Titles stay as published. Section headings and field labels stay in English unless
`brief.translate_labels: true`; then use the reader's language. For `zh-CN`:

| English | zh-CN |
|---|---|
| Source | 来源 |
| Summary | 摘要 |
| Relevance | 相关性 |
| Cites | 引用 |
| Author | 作者 |
| Event | 会议 |
| What | 事项 |
| Key date | 关键日期 |
| Link | 链接 |
| Note | 备注 |
| Funder | 资助方 |
| Who can apply | 申请资格 |
| Deadline | 截止 |
| Award | 金额 |

Two labels always stay in English, whatever `translate_labels` says, because the scripts parse
them: "Also noted (title only)" and "Checked, nothing new".

The parser does not depend on the other label text; headings still need the `## <Letter>. ` prefix
and items the `### [<ID>] ` form.

### Bilingual briefs

When `brief.second_language` is set (for example `zh-CN`) and differs from `reader.language`,
the brief is bilingual: it is written in `reader.language` first, and the prose a reader acts on
is repeated in the second language.

- Section headings carry both languages, joined by ` · `:
  `## B. New papers: Key journals · 新论文：重点期刊`. The `# ` title line, the header line and the
  Run notes stay in `reader.language` only.
- The opening lead paragraph is followed by the same paragraph in the second language. Opening
  bullets (such as Counts) may be repeated in the second language right below each one; the
  pair counts as one bullet for `brief.at_a_glance_bullets`.
- Each item keeps one title (as published), one Source or Link line and its facts (dates,
  deadlines, amounts, links) once. After the item's own fields, add with labels in the second
  language: for papers, the translated title, the summary and the relevance line (level
  translated too); for conferences, funding, opportunities and policy items, the summary, and
  the Note when it asks the reader to act (zh-CN label `备注`).
- Numbers, units and IDs are identical in both versions. Dates and names follow the second
  language's usual forms (2027 年 1 月 12 日; standard translated names of places and
  organizations). Use the field's standard term; when there is none, give the English term in
  parentheses at first use. Tags such as "(Summary from the indexed abstract.)" and "Not yet
  peer reviewed." are translated too (zh-CN: （摘要依据索引摘要撰写。）, 尚未经同行评审。).
- Keep the `- **Label:** value` form with an ASCII colon, so the renderer reads the labels.
- `brief.length_words` counts the first-language text. The ledger records each section under
  its first-language heading, so a bilingual brief and a one-language brief file items alike.

For `zh-CN`:

```markdown
### [B1] Exact title as published
- **Source:** Journal · Article · Published online 2026-11-24 · <https://doi.org/10.xxxx/…>
- **Summary:** What was done, the main finding with its key number, why it matters.
- **Relevance:** High — one short reason.
- **标题:** 标题的中文译名
- **摘要:** 与英文摘要内容一致的中文摘要，数字相同。
- **相关性:** 高——理由。
```

## A. This week

A short lead paragraph (2 to 4 sentences, written for this reader) says what mattered, with IDs
in brackets; bullets are optional (a lone Counts bullet after the paragraph is fine). If
highlight bullets are used, they follow this pattern:

- First bullet: `**Top item:**` the single most important item, why it matters to this
  reader, and its ID.
- Then highlights, each ending with the ID in brackets.
- Optional last bullet: `**Counts:**` one number per section that is present, for example
  `5 papers · 3 from other journals and preprints · 2 conference items · 1 funding call`.
- `brief.at_a_glance_bullets` is the total number of bullets, Counts included.

## Papers

```markdown
### [B1] Exact title as published
- **Source:** Nature Climate Change · Analysis · Published online 2026-11-27 · <https://doi.org/10.1038/…>
- **Summary:** What was done, the main finding with its key number, and why it matters to the reader. Two or three sentences.
- **Relevance:** High — one short reason tied to the reader's topics.
- **For:** Member A, Member B
```

**Source** = venue · article type · date · link.

- **Article type** comes only from the publisher's page (Article, Analysis, Review, Original
  Paper, Perspective, …). Generic database types such as "article" or "journal-article" do not
  count. Without one, write `Article type not stated`.
- **Date label**, by what you could establish:

  | Situation | Label |
  |---|---|
  | Publisher page shows the online date | `Published online YYYY-MM-DD` |
  | Only the record's `online_date` with `date_basis: published-online` | `Published online YYYY-MM-DD` |
  | Only the DOI registration date (`date_basis: doi-registered`) | `Online YYYY-MM-DD` |
  | Discovery item (`date_basis: openalex-publication-date`) | the publisher page's date with the matching label; if none is shown, `Published YYYY-MM-DD` |
  | Discovery item whose page is blocked, dated from Crossref (`https://api.crossref.org/works/<doi>`) | `Published online YYYY-MM-DD` when Crossref has an online date, else `Online YYYY-MM-DD` |
  | Accepted manuscript posted before the final version | `Accepted manuscript online YYYY-MM-DD` |
  | Paper first indexed this week but online earlier ([verification.md](verification.md), late indexing) | `Published online YYYY-MM-DD (newly indexed)` |

- **Summary**: when it is based on the indexed abstract instead of the publisher page (the
  page blocked automated access, or showed no abstract), end it with
  `(Summary from the indexed abstract.)` This applies to every item whose page you opened or
  tried, including discovery items and preprints opened only for their date. An openly
  available PDF of the same paper counts as the publisher page. A preprint that needs both
  ends with "Not yet peer reviewed." and then the tag.
- **Relevance**: `High` (directly on a core topic or method) or `Medium` (adjacent, or useful
  context). Do not report Low.
- **For** appears only in team briefs.

In the item above, **Source**, a link and **Summary** are required; **Relevance** and **For**
are optional.

## Also noted (title only)

Within a papers section, after its items, an optional list (cap 5 per section) of papers that
are clearly relevant from the title but have no abstract anywhere and a page that blocks
automated access. No summary is written:

```markdown
**Also noted (title only):**
- [Exact title as published](https://doi.org/10.xxxx/…) · Journal · Online 2026-11-26
```

Each entry needs a DOI or URL and a date inside the window. The ledger records them like items
(section = the enclosing section, id `<letter>t<n>`, for example `Bt1`).

## Other journals and preprints

Papers found by discovery (outside the reader's journal list) and preprints. Same format as
papers. Preprints use `Preprint (<server>) · Posted YYYY-MM-DD · <link>`, and their summary
ends with "Not yet peer reviewed." When the preprint record says the paper was accepted
somewhere, end with that instead: "Preprint; the arXiv record states that it was accepted at
<venue>." Discovery results are noisier than journal tables of
contents (news reposts, vendor lists, off-topic matches): report only research papers that
clearly fit the reader.

## Watch pages

Same format as papers. The section heading is the watch entry's `name`. Report every item
that matches the `rule` and was published in the window, even off-topic ones; add
`Relevance` only when the item touches the reader's topics. When nothing qualifies, say in the
Run notes what the latest matching item was (for example "latest Analysis article:
2026-08-25"), so the reader knows the page was checked.

## Your work and people you follow

```markdown
### [D1] Title of the citing paper
- **Source:** Journal · Published online 2026-11-25 · <https://doi.org/…>
- **Cites:** your paper "Short title of the reader's paper" (2024)
- **Summary:** One or two sentences on the paper and, if the abstract shows it, how it uses the reader's work.

### [D2] Title of a new paper by a followed author
- **Source:** Journal · Published online 2026-11-26 · <https://doi.org/…>
- **Author:** Name of the followed author (first or last author, if clear)
- **Summary:** …
```

Do not speculate about how a paper uses the reader's work when the abstract does not say;
write "The abstract does not say how the work is used." Skip self-citations unless the
reader's team asked for them.

## Conferences

```markdown
### [E1] EGU General Assembly 2027: call for abstracts open
- **Event:** Full official name · dates · city, country (or "not stated")
- **What:** Call for abstracts; abstracts due 2027-01-15
- **Key date:** 2027-01-15 (New)
- **Link:** <https://…>
- **Summary:** The field's main annual meeting is taking abstracts until 15 January.
- **Note:** Student travel grants available; apply with the abstract.
```

- **Key date** is an action deadline (abstract or paper submission, registration, award or
  travel-grant application). The meeting's own dates go in **Event**.
- Label: `New` (announced in the window) or `Reminder` (announced earlier). On a first run,
  use `New` only when the page shows an announcement date inside the window. Open calls due
  after the reminder horizon are not reported yet: record them with `ledger.py deadline-add`
  and list them in the Run notes ("Recorded for later reminders"). Deadlines are
  counted from the **run date** (the day the brief is compiled), not from the window end:
  report only deadlines on or after the run date, and as reminders only those within
  `conferences.remind_within_days` of it. A deadline that passed before the run date is not
  reported.
- Re-verify a reminder on the official page before reporting it; if the date changed, report
  the new date and say it changed.
- Include student items (travel grants, student paper competitions, early-career workshops)
  when `include_student_items` is true.
- Make sure the site is the right meeting: acronyms collide (ISEE is both the International
  Society for Environmental Epidemiology and the International Society for Ecological Economics). Prefer the `url` in the
  profile.

## Funding opportunities

```markdown
### [F1] Program name as published
- **Funder:** Agency or foundation · program office if stated
- **Who can apply:** One line. Label: Apply directly / Through your advisor or institution
- **Deadline:** 2027-02-10 (New) — or (Reminder)
- **Award:** Up to $500,000 over 3 years — or "not stated"
- **Link:** <https://…>
- **Summary:** One or two sentences on what it funds and why it fits the reader.
```

- Judge eligibility against `funding.eligibility`. Leave out calls the reader clearly cannot
  join (for example faculty-only calls for a student, unless the advisor route applies).
- Check that the deadline is one the reader can actually meet: multi-phase calls (a deadline
  only for a later phase or for earlier awardees), letters of intent or pre-proposals due
  earlier, limited submissions handled by the institution. Report the next deadline the
  reader can meet, with the same run-date rule as conferences.
- For NIH notices, the Grants.gov close date is the notice's expiration date, not the next
  application due date: take the due dates from the notice itself, and leave the item out
  when they have all passed.
- Grants.gov detail pages often do not load in automated tools. The Grants.gov record in
  `funding.json` (with its details) is then the verification source, plus the agency's own
  program page when it is linked. Still give the Grants.gov page as the link; it opens in a
  normal browser.

## Opportunities

For students and early-career readers (`opportunities.enabled`). Fellowships, internships,
jobs, awards and summer schools go here; grants with a PI requirement stay in Funding.

```markdown
### [G1] Program or position title as published
- **Kind:** Fellowship | Internship | Job | Award | Summer school
- **Who:** Organization · location or "remote" · duration if stated
- **Who can apply:** One line, judged against `reader.role` and `reader.country`
- **Deadline:** 2027-02-01 (New) — or (Reminder), or rolling
- **Link:** <https://…>
- **Summary:** What it offers and why it fits the reader (1 to 2 sentences).
```

Sources: the `opportunities.sources` pages, web search with `search_terms` plus the reader's
role and field, and funder pages already in `funding.sources`. Official pages only. Deadline
rules are the same as for conferences (counted from the run date; reminders within
`opportunities.remind_within_days`). Record each verified future deadline with
`ledger.py deadline-add --kind opportunity`. A posting with no deadline is labeled
`not stated (rolling)`. Required fields: title, **Link**, **Summary**; **Who can apply** and **Deadline** whenever the page states them.

## Policy and reports

```markdown
### [H1] Report title as published
- **Source:** Organization · Report type · Published 2026-11-24 · <https://…>
- **Summary:** Two sentences with the key number.
- **Relevance:** High / Medium — reason.
```

Only official sources (the organization's own site). News coverage is a lead, not a source.
Leave the section out when nothing notable appeared, and name it in the "Checked, nothing new" line.

## Run notes

```markdown
## Run notes

- Window: Mon 2026-11-23 to Sun 2026-11-29 (America/New_York).
- Screened: 347 journal items from 13 journals, 95 discovery results, 1 watch page, 5 conference sites, 17 Grants.gov opportunities, 3 funder pages.
- Verification: standard; 6 of 8 papers reported from records.
- Not reachable: ScienceDirect for [C1]–[C3] (indexed abstracts used); agu.org.
- Checked, nothing new: Nature Climate Change Analysis articles (latest is from 2026-08-25) · Policy · AGU27 call not out yet.
- Skipped as previously reported: 2.
- Suggestions: add the keyword "wetland restoration"; it would have caught [C3].
- Profile change applied after your feedback: moved "wetland" to adjacent topics.
```

The "Verification" line appears in standard mode; the "Profile change" line only after a Tune
round ([tune.md](tune.md)).

The header line's "items screened" is the number of records the scripts returned: items in
`papers.json` plus Grants.gov records plus works in `people.json`.
