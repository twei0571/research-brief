# Setup: build the reader's profile

Goal: a validated `<workspace>/profile.yaml` that the reader recognizes as "my research", and
a first brief they can look at. Aim for 5 to 10 minutes of the reader's time and at most four
rounds of questions. Use a structured question tool if your agent has one (AskUserQuestion in
Claude Code); otherwise ask in plain text with numbered options. Batch related questions into
one round.

Network: the scripts call only `api.crossref.org`, `api.openalex.org`, `api.grants.gov`,
`pub.orcid.org`, `api.zotero.org` (Zotero import only) and `doi.org` (reference export only).
If Setup runs in a sandbox (a cloud or web agent, a cloud task, or a command-line agent whose
sandbox blocks the network by default), tell the reader to allow outbound access to those hosts
first; a network error from a script ends with the host to allow.

Setup is interactive. If you are running unattended (scheduled task, headless run), do not
start Setup: stop and tell the reader to run it in an interactive session.

## Contents
- [Step 0. Check what exists](#step-0-check-what-exists)
- [Step 1. Learn the reader's research from links](#step-1-learn-the-readers-research-from-links)
- [Step 2. Draft and confirm topics, journals and people](#step-2-draft-and-confirm-topics-journals-and-people)
- [Step 3. Conferences, funding and policy](#step-3-conferences-funding-and-policy)
- [Step 3b. Opportunities](#step-3b-opportunities-students-and-early-career-readers)
- [Step 4. Delivery and schedule](#step-4-delivery-and-schedule)
- [Step 5. Write and validate the profile](#step-5-write-and-validate-the-profile)
- [Step 6. First brief](#step-6-first-brief)
- [Optional services](#optional-services)

## Step 0. Check what exists

1. Resolve the workspace (`--workspace`, `$WRB_HOME`, or `~/.research-brief/`) and
   create it if needed.
2. If `profile.yaml` already exists, ask whether to edit it or start over. Never overwrite it
   silently: copy it to `profile.backup-YYYYMMDD.yaml` first.
3. If the reader already has a digest prompt or template (for example the instructions of an
   existing scheduled task), offer to import it. Map its parts onto the schema in
   [profile-schema.md](profile-schema.md) and continue from Step 2 with that draft.

## Step 1. Learn the reader's research from links

Ask in one round:

- "Share whatever is easiest: your **Google Scholar** profile, **ORCID**, a personal or lab
  **homepage**, a **CV** (PDF or Word), or a few recent papers. Or describe your research in
  three to five sentences."
- Role (PhD student, postdoc, faculty, research staff, industry researcher) and country (used
  for funding eligibility).
- Language: English by default. If the reader writes to you in another language, or names one,
  ask once: "English, <their language>, or bilingual (English first, then <their language>)?"
  Bilingual sets `reader.language: en` and `brief.second_language: <tag>` (for example `zh-CN`);
  their language alone sets `reader.language: <tag>`, with `brief.translate_labels: true` if
  they also want headings and labels translated.
- Is the brief for **you alone** or for a **team** (a lab or project group)? For a team, ask for
  each member's name or role and focus in one line.

Then work out the reader's research footprint:

| Input | What to do |
|---|---|
| ORCID iD or a link containing one | `research_footprint.py --orcid <id> --out-dir <workspace>/setup` |
| OpenAlex author link or id | `research_footprint.py --openalex-author <A…> --out-dir …` |
| Google Scholar link | Try to open it once with your web fetch tool to read the name, affiliation, listed interests and recent titles. Google Scholar usually blocks automated access; if it does, do not retry or try to get around it. Ask for (or take from the homepage) the name and institution, then run `research_footprint.py --name "<name>" --affiliation "<institution>" --out-dir …` |
| Homepage, lab page, CV | Read it (with your web fetch tool, or open the local file). Extract name, affiliation, research statement, recent titles, and an ORCID if shown. Then run `research_footprint.py` with the ORCID, or with name and affiliation. |
| Zotero library (user id and an API key, or a public library) | `zotero_footprint.py --user-id <id> [--collection <key>] --out-dir <workspace>/setup`. The key comes from `ZOTERO_API_KEY` or `secrets.yaml` (`zotero.api_key`); never put it in the profile. The output lists venues, tags, frequently read authors and suggested keywords: it shows what the reader *reads*, so ask which parts are their own research. |
| No OpenAlex author record (new researcher, few papers) | Ask for the DOIs of their own papers, run `research_footprint.py --dois 10.x/a,10.x/b --out-dir …`, and list the same DOIs under `reader.identity.works` so citation tracking works. |
| Description only | Skip the script and draft from the description. |

A footprint found by **name** never comes back as `ok`: it has `status: "candidate"`. Show the
candidate (name, institutions, ORCID, works count, top topics) and ask "Is this you?" before
using anything from it; never assume. If the reader's stated field clearly differs from the
candidate's topics, say so ("these topics look like <X>, not <Y>"). On "no", ask for an ORCID,
a homepage or the DOIs of their papers.

If `footprint.json` reports `status: "ambiguous"`, show the candidates (name, institution,
number of works, top topics) and ask the reader which one is theirs, or whether several are.
OpenAlex sometimes splits one person into several records; pass them together
(`--openalex-author A1,A2`) to merge them, and write all of them in
`reader.identity.openalex_author_id` (a list, or separated by commas). Never pick for the reader. With `not_found`, ask
for an ORCID or a homepage, or draft from the reader's own description.

Read `footprint.md` together with what the reader wrote. Their own words take priority over
database topics, which can be coarse or outdated.

## Step 2. Draft and confirm topics, journals and people

Draft, then show it compactly in one message and ask the reader to correct it:

- **Summary** (`reader.summary`): two to five sentences in plain words, in the reader's own
  terms. This is what you will judge relevance against in every run.
- **Core topics** (2 to 4) and **adjacent topics** (2 to 4), each with 4 to 10 keywords.
  Keep the total under 60 keywords; `validate_profile.py` warns above that.
  - Prefer specific phrases ("wildfire smoke exposure") over single generic words
    ("water", "energy"), which flood the screening list.
  - Include spelling variants and abbreviations (modeling / modelling, LCA / life cycle
    assessment).
  - Put methods the reader uses (a model name, a technique) in a core topic of their own.
    Each core topic also runs one discovery search across all of OpenAlex, so tie method
    phrases to the field ("methane inversion" rather than "inverse modeling") and put generic
    method terms in an adjacent topic.
  - Use `exclude_keywords` for recurring false positives (for example "clinical" for an
    epidemiologist who studies only air pollution).
- **Journals**: 8 to 20, from the venues where the reader publishes (footprint) plus the
  field's flagship journals. Mark high-volume journals (Nature Communications, PNAS,
  Scientific Reports, PLOS ONE, Science Advances, iScience, Heliyon, Sustainability, Energies,
  IJERPH, Applied Sciences) with `scored_only: true`: they publish so many papers that listing
  all titles would drown the screening file, so only keyword-matched items are shown. Split them into groups when the reader wants different caps,
  typically "Key journals" (cap 5 to 8) and "Field journals" (cap 4 to 6).
- **Preprints**: on or off, and which servers matter (arXiv, bioRxiv, medRxiv, EarthArXiv,
  SSRN, SocArXiv, PsyArXiv, OSF Preprints, Research Square). A server name matches OpenAlex
  source names as a substring ("SocArXiv" works). Cap 1 to 3; 4 to 6 where most new work
  appears first as preprints (computer science, much of physics).
- **Conference-first fields** (computer science, parts of engineering): proceedings such as
  ACL or NeurIPS have no ISSN, so follow them through conference deadlines and preprints, not
  journal groups. Set `conferences.remind_within_days` to 45 to 60 so paper deadlines show up
  early. Discovery reads the first 50 results of each topic search, so in very active areas
  the brief samples the window's preprints rather than covering all of them; say so to the
  reader.
- **Topic feed** (optional): copy the OpenAlex topic ids (`T…`) that `footprint.md` prints
  next to the reader's main topics into `papers.discovery.openalex_topics`. Each run the most
  cited new journal papers in those topics are listed without any keyword, which catches
  papers the keywords miss. Show the topic names and ask which to keep. Without a footprint
  (setup from a description), look ids up with
  `https://api.openalex.org/topics?search=<phrase>&select=id,display_name`, or leave the list
  empty.
- **Watch pages** (optional): a page to check in every run where everything matching a rule is
  reported regardless of topic, such as one journal's "Analysis" article listing.
- **People** (optional): `reader.identity` (ORCID or OpenAlex id) enables "new papers citing
  your work"; frequent coauthors from the footprint are candidates for `follow_authors`. Ask
  before adding anyone.

For a team, write the shared topics from the overlap of members' interests and put each
member's own keywords in `audience.members[].keywords`.

## Step 3. Conferences, funding and policy

Propose, then ask which to keep (one round):

- **Conferences**: 3 to 8 meetings that fit the field and career stage, plus student items
  (travel grants, student paper awards) for students. Find each official site with web search
  and keep a URL only if you opened it and it is the organizer's site.
- **Funding**: describe eligibility in one line (`funding.eligibility`), for example "PhD
  student at a US university; the advisor can be PI". For US-based readers enable
  `grants_gov` with 3 to 6 specific keywords. Add 3 to 6 funders or programs (government,
  foundations, the reader's university) with official URLs you opened.
- **Policy and reports**: 3 to 6 organizations whose reports matter to the reader (agencies,
  national laboratories, international bodies). Leave the section off if the reader does not
  care.

## Step 3b. Opportunities (students and early-career readers)

When `reader.role` is a student, postdoc or other early-career role, propose the
`opportunities` block ([profile-schema.md](profile-schema.md)); leave it off for faculty unless
asked. Propose in one round: `kinds` (any of fellowships, internships, jobs, awards,
summer_schools), 3 to 6 sources (official program or lab pages you opened; no job boards you
have not opened), and 2 to 4 `search_terms` such as "hydrology postdoc". Fellowships,
internships, jobs and awards go here; grants that need a PI stay under Funding.

## Step 4. Delivery and schedule

Ask in one round: where to send the brief, and how often and when.

- **Recipient.** The default is the email address of the reader's own AI account (the account
  they use with you) when you know it. Find it in this order:
  1. the account email given in the session context;
  2. if an email tool connected to the reader's account is present, the sender address of a
     recent sent message (for Gmail, search `in:sent`);
  3. otherwise ask for it.

  Always show the address and ask: "Send the brief to this address?" Write `delivery.to` only
  after the reader says yes, and add any other addresses they name (for a team, every
  member's address). Nothing is ever sent to an address the reader has not confirmed.
- **No address and no mail connector.** Offer SMTP setup (settings in
  `<workspace>/secrets.yaml` or environment variables, see [delivery.md](delivery.md)), or
  keep `delivery.method: file` so the brief is only saved as Markdown and HTML.
- **Delivery method.** Default: `gmail` when an email tool connected to the reader's account
  is present (the Gmail connector in Claude; the Gmail plugin in the ChatGPT/Codex app), else
  `smtp` when the reader has SMTP settings, else `file`. Agents without an email connector
  (most command-line agents) deliver by SMTP or a webhook: offer SMTP setup, or a webhook for a
  chat channel. Other choices:
  - `webhook` posts to Slack, Discord, Teams, Feishu, WeCom or a generic endpoint (set
    `delivery.webhook.kind`; the URL goes in `secrets.yaml` as `webhook.url` or in
    `WRB_WEBHOOK_URL`, never in the profile);
  - `auto` tries the email connector, then SMTP, then webhook (if a URL is configured), then
    file.

  SMTP passwords and webhook URLs never go in `profile.yaml`. On macOS or Linux run
  `chmod 600 <workspace>/secrets.yaml` after creating it.
- **Email size**: `delivery.body: glance` sends a short body (title and at-a-glance) and
  attaches the full brief; `delivery.attach_references: true` also attaches `references.ris`
  and `references.bib` for Zotero.
- **Email connector token note**: sending a long HTML body through a connector costs the
  brief's full text in tokens. For unattended runs, recommend SMTP or a webhook (the scripts
  read the files directly), or `body: glance` with the connector.
- **Cadence.** Ask "How often, and when?" and offer daily, weekly (the default), every two
  weeks, or monthly, then the day and the local time. Suggest a time outside the reader's
  working hours (overnight or early morning): a run uses 15 to 30 minutes of the reader's AI
  plan, and an off-hours run keeps that away from their working day. Write the answer as the
  `schedule` block:

  ```yaml
  schedule:
    cadence: weekly        # daily | weekly | biweekly | monthly
    day: monday            # weekly/biweekly: weekday; monthly: 1-28 or "first monday"; daily: ignored
    time: "07:30"          # local time, HH:MM
    timezone: "America/New_York"
  ```

  Leave `brief.window` unset: it follows the cadence (a daily brief covers yesterday, weekly
  the previous week, biweekly the previous two weeks, monthly the previous month). Then follow
  [scheduling.md](scheduling.md) to create the scheduled task from this block.

## Step 5. Write and validate the profile

1. Resolve journal ISSNs: `resolve_journals.py "<name>" "<name>" …`. Paste the ISSNs. Ask the
   reader when a name is ambiguous. Drop ISSNs of discontinued or merged titles: the JGR
   sections, for example, also return the pre-2013 all-sections ISSNs (0148-0227, 2156-2202).
   The resolver can also pick a historic ISSN (NEJM, JAMA, The Lancet) or an edition in another
   language (it once picked a Chinese edition for "The BMJ"): check each pick at
   `https://api.crossref.org/journals/<issn>/works?rows=1&sort=published&order=desc` and keep
   ISSNs with items from the past year.
2. Start from [../templates/profile.template.yaml](../templates/profile.template.yaml) and
   write `<workspace>/profile.yaml`. Keep the comments; they help the reader edit it later.
3. Run `validate_profile.py --workspace <workspace>`. Fix every error; mention warnings that
   matter.
4. Tell the reader where the profile lives and that they can edit it by hand or by asking you
   ("add Water Resources Research to my journals", "stop the policy section").

## Step 6. First brief

Offer to run a first brief now for the most recent complete week, with delivery set to
`file` (or sent only to the reader). Follow [run.md](run.md). Then ask what to change: too
many or too few items, wrong topics, missing journals. Adjust keywords and caps; a second run
is usually much better than the first.

## Optional services

- **OpenAlex API key** (recommended on shared networks such as universities). Without a key,
  everyone behind the same IP address shares a small free daily budget. The reader can create
  a free key at https://openalex.org/settings/api and store it as `openalex_api_key:` in
  `<workspace>/secrets.yaml` or as the `OPENALEX_API_KEY` environment variable. Do not request
  a key on the reader's behalf with their email address unless they explicitly ask you to.
- **Contact email for Crossref and OpenAlex** (`services.contact_email`): these services give
  faster, more reliable access to clients that identify themselves. Set it only if the reader
  agrees; it is sent with every request.
