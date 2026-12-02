# Tune: change the profile, with or without feedback

Tune mode changes `profile.yaml` for a reader who already has one. There are two entry points:
a plain request ("add Water Resources Research", "stop the policy section") and feedback on a brief ("more like
C2, less like D5"). In both, show what will change, apply it only after the reader agrees,
then run `validate_profile.py`. Before a large change, copy the profile to
`profile.backup-YYYYMMDD.yaml`. Field details and recipes: [profile-schema.md](profile-schema.md).

## The feedback loop

The reader replies to a brief with item ids, for example "more like C2, less like D5", "多推
C2 这类，少推 D5 这类", or "B3 is exactly what I want". Steps:

1. **Record it.**
   `python "S/scripts/ledger.py" feedback --workspace W --run-id latest --more C2 --less D5 --note "…"`
   (`--run-id` takes a run id when the reply is about an older brief; ids are comma-separated).
   The script resolves each id through `ledger/reported.jsonl` and appends to
   `ledger/feedback.jsonl`. `feedback-list --runs 8` shows earlier feedback; read it so one
   reply does not undo another.
2. **Find out why the items matched.** Open that run's `papers.json` (or `people.json`,
   `funding.json`) and read each item's `matched_keywords`, `matched_topics`, `topic`, journal and
   `score`. Reading the item's abstract helps when no keyword matched.
3. **Propose edits** that explain the reader's preference, and say which item each edit comes from:
   - **More like X**: add the phrase that describes X to a core topic; move an adjacent keyword
     to core; add X's journal to a group (resolve its ISSN with `resolve_journals.py`); add its
     topic id to `papers.discovery.openalex_topics`; raise a cap if the section is always full
     of good items.
   - **Less like Y**: move the keyword that caught Y from core to adjacent; add an
     `exclude_keywords` entry only if it is specific enough not to hide good papers (check
     what else it would have dropped in `papers_screening.md`); mark Y's journal
     `scored_only: true`; lower a cap.
   - Prefer one or two precise edits over many. Never add a single generic word.
4. **Show the diff** (old and new lines) and ask. Apply only what the reader accepts.
5. **Validate**: `validate_profile.py --workspace W`; fix every error.
6. **Note it** in the next brief's Run notes: `Profile change applied after your feedback: …`.

If the feedback names an id that is not in the ledger, say so and ask which item the reader
means; do not guess.

## Plain change requests

| The reader says | Do this |
|---|---|
| "add Water Resources Research to my journals" / 加一个期刊 | `resolve_journals.py "Water Resources Research"`, add the entry to the right group; confirm if the name is ambiguous |
| "this journal floods me" | `scored_only: true` on that journal |
| "stop the policy section" / "no funding" | `policy.enabled: false` / `funding.enabled: false`; tell the reader the section will no longer appear |
| "every day" / "daily" | `schedule.cadence: daily`; remove `brief.window` / `brief.days` if present; then update the scheduled task to match ([scheduling.md](scheduling.md)) |
| "every two weeks" / "monthly" | `schedule.cadence: biweekly` or `monthly` (cadence is daily \| weekly \| biweekly \| monthly); remove `brief.window` / `brief.days` if present; then update the scheduled task to match ([scheduling.md](scheduling.md)) |
| "follow Dr. X" | find the OpenAlex id (`research_footprint.py --name … --affiliation …`), confirm it is the right person, add to `people.follow_authors` |
| "track this journal section" | add a `watch` entry with the listing URL and a rule |
| "too many papers" | lower caps; move broad keywords to adjacent; add `exclude_keywords` |
| "I missed a paper about …" | add the phrase to the right topic; the Run notes often suggest it already |
| "send it to Slack / Feishu" | `delivery.method: webhook` with `delivery.webhook.kind`; URL in `secrets.yaml` |
| "shorter email" | `delivery.body: glance` |
| "write it in Chinese" | `reader.language: zh-CN`, optionally `brief.translate_labels: true` |
| "make it bilingual" / 中英双语 | `brief.second_language: zh-CN` (keep `reader.language: en`); remove it to go back to one language |
| "add a recipient" | add to `delivery.to`; never add an address the reader did not give |

## After the change

Tell the reader what changed in one or two lines and when it takes effect (the next run). If
the reader wants to see the effect now, offer to rebuild the current week with `collect.py
--refresh`, delivered to the reader only.
