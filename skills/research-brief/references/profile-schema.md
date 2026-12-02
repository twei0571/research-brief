# Profile reference (`profile.yaml`, schema_version 1)

The profile lives in the workspace (`~/.research-brief/profile.yaml` by default). It is
plain YAML: the reader can edit it by hand, or ask the agent to change it. After any edit, run
`validate_profile.py`. Before a large change, copy the file to
`profile.backup-YYYYMMDD.yaml`.

A commented starting point is [../templates/profile.template.yaml](../templates/profile.template.yaml).

## Contents
- [Fields](#fields)
- [Editing recipes](#editing-recipes)
- [Keyword advice](#keyword-advice)

## Fields

| Field | Meaning | Default |
|---|---|---|
| `schema_version` | Always `1` | required |
| `reader.name` | Used in the greeting line only | empty |
| `reader.role`, `reader.field`, `reader.country` | Used to judge relevance and funding eligibility | empty |
| `reader.language` | Language the brief is written in (`en`, `zh-CN`, `es`, …); titles stay as published | `en` |
| `reader.summary` | 2–5 sentences describing the research; the main yardstick for relevance | required in practice |
| `reader.identity.orcid` / `.openalex_author_id` | Enables "new papers citing your work". `openalex_author_id` may hold several ids (a list, or separated by commas) when OpenAlex splits the reader into more than one record | empty |
| `reader.identity.works` | DOIs of the reader's own papers; citation tracking uses them when OpenAlex has no author record | empty |
| `reader.identity.google_scholar_url` / `.homepage` | Kept for reference and for re-running setup | empty |
| `audience.type` | `individual` or `team` | `individual` |
| `audience.team_name` | Name of the team; in a team brief it takes the place of `reader.name` in the greeting line | empty |
| `audience.members[]` | `name`, `focus`, `keywords` for each team member; items get a "For:" line | none |
| `topics.core[]` | `name` + `keywords`; weight 3 in screening | required |
| `topics.adjacent[]` | `name` + `keywords`; weight 1 | none |
| `topics.exclude_keywords` | Items matching any of these are dropped | none |
| `papers.groups[]` | `name`, `cap`, `journals[]` (`name`, `issn` list, optional `scored_only`); one section per group | required |
| `papers.groups[].journals[].scored_only` | `true`: the screening file lists only keyword-matched items of this journal (for high-volume journals) | `false` |
| `papers.preprints` | `enabled`, `cap`, `servers` (empty = any server); shown under "Other journals and preprints" | on, cap 2 |
| `papers.discovery` | `enabled`, `cap`: keyword search beyond the listed journals; shown under "Other journals and preprints" | on, cap 3 |
| `papers.discovery.openalex_topics` | OpenAlex topic ids (`T…`) for a keyword-free "Topic feed" of new journal papers; ids are printed in `footprint.md` | empty |
| `watch[]` | `name`, `url`, `rule`, `cap`: a page whose matching items are always reported | none |
| `people` | `enabled`, `citations_of_my_work`, `follow_authors[]` (`name`, `openalex_author_id`, or `orcid` instead of the OpenAlex id), `cap` | off |
| `conferences` | `enabled`, `cap`, `remind_within_days`, `include_student_items`, `watch_list[]` (`name`, `url`, `notes`) | on |
| `funding` | `enabled`, `cap`, `remind_within_days`, `eligibility`, `grants_gov` (`enabled`, `keywords`), `sources[]` (`name`, `url`) | on |
| `policy` | `enabled`, `cap`, `sources[]` (organization names) | on |
| `opportunities.enabled` | Section for fellowships, internships, jobs, awards, summer schools (students, early career) | `false` |
| `opportunities.cap` / `.remind_within_days` | Items per brief; reminder horizon | `5` / `45` |
| `opportunities.kinds` | Any of `fellowships`, `internships`, `jobs`, `awards`, `summer_schools` | all five |
| `opportunities.sources[]` | `name`, `url`: official pages checked every run | none |
| `opportunities.search_terms` | Web search phrases, for example "hydrology postdoc" | none |
| `brief.title` | Title and subject prefix | `Research Brief` |
| `brief.window` | `previous_week`, `previous_two_weeks`, `previous_month`, `last_n_days` (with `brief.days`). When not set it follows `schedule.cadence`; an explicit value wins | from the cadence (`previous_week`) |
| `brief.week_starts` | First day of the week for the window | `monday` |
| `brief.timezone` | Shown in the header | `America/New_York` |
| `brief.length_words` | Target length `[min, max]`: approximate words of `brief.md`, Run notes included, links not counted | `[800, 2000]` |
| `brief.at_a_glance_bullets` | Bullets in the opening section, if bullets are used | `5` |
| `brief.verification` | `strict` (open every paper's page) or `standard` (report from a complete record; see [verification.md](verification.md)) | `strict` |
| `brief.translate_labels` | `true`: section headings and field labels in `reader.language` | `false` |
| `brief.second_language` | A second language for a bilingual brief (for example `zh-CN`): headings show both languages, and the lead, summaries and relevance lines are repeated in it; titles get a translated line | empty |
| `delivery.method` | `auto`, `gmail`, `smtp`, `webhook`, `file` | `auto` |
| `delivery.body` | `full` (whole brief in the body) or `glance` (short body, full brief attached) | `full` |
| `delivery.attach_references` | `true`: attach `references.ris` and `references.bib` | `false` |
| `delivery.webhook.kind` | `slack`, `discord`, `teams`, `feishu`, `wecom` or `generic` | `generic` |
| `delivery.to` | Recipient addresses; setup proposes the email of the reader's AI account (when the agent knows it) and writes it only after the reader confirms it. `send_email.py` sends to no other address | empty (`gmail` and `smtp` need at least one) |
| `delivery.subject` | Template with `{title}`, `{start}`, `{end}` | `{title} \| {start} to {end}` |
| `delivery.format` | `html` (with plain-text alternative) or `text` | `html` |
| `schedule.cadence` | `daily`, `weekly`, `biweekly` or `monthly`; used to create the scheduled task and to set the window | `weekly` |
| `schedule.day` | weekly/biweekly: a weekday; monthly: 1–28 or `"first monday"`; ignored for daily | `monday` |
| `schedule.time` | Local time of the run, `"HH:MM"` in quotes | `"07:30"` |
| `schedule.timezone` | Time zone of `schedule.time`, e.g. `America/New_York` | `brief.timezone` |
| `services.contact_email` | Optional; sent to Crossref/OpenAlex for faster access | empty |

Secrets never go in the profile. They belong in `<workspace>/secrets.yaml` or environment
variables: `openalex_api_key` / `OPENALEX_API_KEY`, the `smtp:` block (see
[delivery.md](delivery.md)), `webhook.url` / `WRB_WEBHOOK_URL`, and `zotero.user_id` /
`zotero.api_key` (`ZOTERO_USER_ID`, `ZOTERO_API_KEY`).

## Editing recipes

**Add a journal.** Run `resolve_journals.py "Journal name"`, then add
`{name: "…", issn: ["…"]}` to the right `papers.groups[].journals` list.

**Track one journal section regardless of topic** (for example all "Analysis" articles of a
journal). Add a `watch` entry with the listing URL and a rule:
```yaml
watch:
  - name: "Nature Climate Change: Analysis articles"
    url: "https://www.nature.com/nclimate/research-articles?type=analysis"
    rule: "Every article of type Analysis published in the window, regardless of topic."
    cap: 10
```

**See who cites your work.** Set `reader.identity.orcid` (or `openalex_author_id`) and
`people.enabled: true`, `people.citations_of_my_work: true`.

**Follow a researcher.** Find their OpenAlex author id (`research_footprint.py --name "…"
--affiliation "…"` lists candidates), then add `{name: "…", openalex_author_id: "A…"}` to
`people.follow_authors`.

**Brief for a team.** Set `audience.type: team`, list `audience.members` with their focus and
keywords, and put every member's address in `delivery.to`. Keep the team's workspace in a
shared folder so everyone's edits go to one profile.

**Daily instead of weekly.** Set `schedule.cadence: daily` and `schedule.time` (the day is
ignored), remove `brief.window` and `brief.days` if they are set, then change the scheduled
task to run every day ([scheduling.md](scheduling.md)). Each brief covers yesterday. Lower the
caps; a day has far fewer papers than a week.

**Every two weeks or monthly.** `schedule.cadence: biweekly` or `monthly` (with `day` 1–28 or
`"first monday"` for monthly), remove an explicit `brief.window`, and change the scheduled task
to match. The window becomes `previous_two_weeks` or `previous_month`.

**Fewer items.** Lower the caps; move broad keywords from `core` to `adjacent`; add
`exclude_keywords` for recurring false positives.

**Only show keyword matches for a high-volume journal.** Add `scored_only: true` to its entry:
`{name: "Nature Communications", issn: ["2041-1723"], scored_only: true}`. `validate_profile.py`
warns about unmarked high-volume journals.

**Track citations when OpenAlex has no author record.** List the DOIs of the reader's own
papers: `reader.identity.works: ["10.1234/abc", "10.1234/def"]`, with
`people.enabled: true` and `people.citations_of_my_work: true`.

**Get a keyword-free topic feed.** Copy topic ids from `footprint.md` into
`papers.discovery.openalex_topics: ["T10052", "T12345"]`. A "Topic feed" list appears in the
screening file.

**Switch to standard verification.** `brief.verification: standard`: papers with a complete
record are reported without opening each page. Use it when runs are too slow or too costly;
keep `strict` when every line must be checked against the page.

**Send to Slack, Feishu or WeCom.** `delivery.method: webhook` and `delivery.webhook.kind:
slack` (or `feishu`, `wecom`, `discord`, `teams`, `generic`). Put the URL in `secrets.yaml`
(`webhook: {url: "…"}`) or `WRB_WEBHOOK_URL`, never in the profile.

**Short email with the full brief attached.** `delivery.body: glance`.

**Attach a reference file for Zotero.** `delivery.attach_references: true`; the email carries
`references.ris` and `references.bib`, which Zotero imports directly.

**Opportunities for a student.**
```yaml
opportunities:
  enabled: true
  cap: 5
  remind_within_days: 45
  kinds: [fellowships, internships, summer_schools]
  sources:
    - {name: "Program name", url: "https://…"}      # official page you opened
  search_terms: ["hydrology internship"]
```

**Brief in Chinese.** `reader.language: zh-CN`; add `brief.translate_labels: true` to translate
headings and field labels too.

**Bilingual brief (English and Chinese).** Keep `reader.language: en` and add
`brief.second_language: zh-CN`. Facts appear once; the lead, summaries and relevance lines appear
in both languages ([sections.md](sections.md#bilingual-briefs)).

**Several briefs** (for example a personal one and a lab one): use one workspace per brief and
pass `--workspace` (or set `WRB_HOME`) in each scheduled task.

## Keyword advice

- Two- or three-word phrases work best. Single generic words ("energy", "model", "policy")
  match hundreds of papers a week and push the good ones down.
- Matching ignores case, hyphens and simple plurals: "heat pump" also matches "heat-pumps".
  Add British spellings and abbreviations separately ("modelling", "LCA").
- The words of a keyword must be adjacent: "methane (CH4) plumes" does not match "methane
  plume". Add the variant ("CH4 plume") or a shorter phrase when that matters.
- A keyword in the title counts twice as much as one only in the abstract.
- If a relevant paper was missed, the Run notes usually suggest the keyword that would have
  caught it.
