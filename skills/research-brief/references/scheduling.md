# Scheduling: run the brief automatically

The `schedule` block of the profile is the source for the scheduled task: create the task
with its cadence, day, time and time zone (defaults: weekly, monday, 07:30, `brief.timezone`).
The coverage window follows the cadence unless `brief.window` is set explicitly:

| `schedule.cadence` | Task runs | Each brief covers (`brief.window`) |
|---|---|---|
| `daily` | every day at `time` | yesterday (`last_n_days`, `days: 1`) |
| `weekly` | every `day` at `time` | the previous week (`previous_week`) |
| `biweekly` | every other `day` at `time` | the previous two weeks (`previous_two_weeks`) |
| `monthly` | on `day` (1-28 or "first monday") at `time` | the previous month (`previous_month`) |

If the scheduler cannot express the cadence (every other week, the first Monday of a month),
tell the reader and pick the nearest option together; the window still follows the cadence.
When the reader changes the cadence, update the `schedule` block first, then the task.

Suggest a time outside the reader's working hours (overnight or early morning). A run takes
15 to 30 minutes and counts toward the reader's AI plan usage, so an off-hours run leaves the
daytime allowance for their own work. The computer must be on at that time; Windows Task
Scheduler can wake it ("Wake the computer to run this task" on the Conditions tab).

Every scheduled run uses the same instruction:

> Use the research-brief skill to compile and deliver my research brief. This is an
> unattended run: do not ask questions.

Pick the option that matches the agent the reader uses. Option A is simpler where it exists;
Option B works with any agent that has a headless command. Product names, menus and flags
change; when a step below does not match what the reader sees, follow the agent's current
documentation. Only the Claude Code setup has been tested end to end; the others follow
their vendors' documentation.

## Option A. Your agent's built-in scheduler

### Claude: desktop app scheduled task (recommended for Claude)

Runs on the reader's computer, so it sees the skill installed in `~/.claude/skills/`, the
workspace in `~/.research-brief/`, and the reader's connectors (such as Gmail).

1. In the Claude desktop app, create a new scheduled task.
2. Schedule: from the `schedule` block, for example weekly, Monday 07:30 local time.
3. Paste the instruction above (the run's first step is a single `collect.py` call). Pick the
   narrowest permission setting that lets it run the skill's Python scripts, search and fetch
   the web, read and write files, and send through the Gmail connector without prompting.
   Avoid settings that skip every permission check: the run reads pages written by strangers.
4. Run it once manually to confirm it works.

Limits: the task runs only while the app is open and the computer is awake; a missed run is
caught up later.

### Claude Code: cloud scheduled task (routine)

Runs in Anthropic's cloud, on a schedule, even when the computer is off. Create it with
`/schedule` in Claude Code (or on the web). Requirements:

- **The skill must be in the repository the task uses** (`.claude/skills/research-brief/`)
  or enabled on the reader's claude.ai account; skills that exist only in `~/.claude/skills/`
  on a laptop are not visible in the cloud.
- **Network access**: allow `api.crossref.org`, `api.openalex.org`, `api.grants.gov`,
  `pub.orcid.org`, `doi.org` (reference export), `api.zotero.org` (Zotero import only) and the
  publisher and organization sites the brief opens. The simplest setting is full network
  access for that environment.
- **Delivery**: SMTP or webhook delivery reads the files directly and costs the fewest tokens;
  put the secrets in the environment's secret settings, not in the repository.
- **State**: the cloud workspace starts fresh each run, so the local ledger is empty. Keep the
  profile in the repository (for example `brief/profile.yaml` with `WRB_HOME=brief`) and let
  the run fall back to searching Gmail for the previous brief to avoid repeats, or commit the
  `ledger/` folder back to the repository after each run.
- Connectors such as Gmail are available to cloud tasks.

### ChatGPT / Codex app: scheduled tasks

Create a scheduled task in the app with the cadence from the `schedule` block and the
instruction above. Scheduled tasks can use installed skills. The app must be running at the
scheduled time for the task to reach local files (the skill in `~/.agents/skills/` and the
workspace in `~/.research-brief/`). Delivery: the Gmail plugin if the reader has connected it,
otherwise SMTP or a webhook.

### Cursor: Automations

Cursor Automations run in the cloud and cannot see files on the reader's computer. They suit
this skill only when the skill and the profile are in a repository the automation uses (as in
the Claude Code cloud task above: profile in the repository, `WRB_HOME` pointing to it, ledger
committed back or accepted as empty) and delivery is SMTP or a webhook with the secrets in the
automation's secret settings. Otherwise use Option B.

## Option B. cron or Windows Task Scheduler with a headless command

For any agent with a non-interactive mode. Each command below runs the standard instruction
once; the scheduler supplies the cadence. Tools and network access must be pre-approved,
because nobody is there to answer a prompt.

| Agent | Headless command |
|---|---|
| Claude Code | `claude -p "<instruction>" --allowedTools "Bash(python *scripts/*.py*),WebSearch,WebFetch,Read,Write"` |
| OpenAI Codex | `codex exec --sandbox workspace-write -c sandbox_workspace_write.network_access=true -c web_search=live "<instruction>"` |
| Gemini CLI | `gemini -p "<instruction>"` with the policy file below |
| GitHub Copilot CLI | `copilot -p "<instruction>" -s --allow-tool='shell(python:*)' --allow-url=api.crossref.org --allow-url=api.openalex.org --allow-url=api.grants.gov --no-ask-user` |

`<instruction>` is the standard text above. Notes per agent:

- **Claude Code**: headless runs load skills from `~/.claude/skills/`. `Bash(python *scripts/*.py*)`
  approves the skill's scripts (`python ".../scripts/collect.py" ...`) and nothing else that
  runs Python without a script, such as `python -c`. To send
  through a connector, add its exact tool name to `--allowedTools`; otherwise use SMTP or a
  webhook unless you have confirmed that the Gmail connector works in headless runs on your
  machine.
- **Codex**: `workspace-write` lets Codex write only inside the folder it starts in, so start
  it from the workspace (`cd ~/.research-brief`, or the folder `WRB_HOME` names).
  `network_access=true` lets the scripts reach the APIs; `-c web_search=live` turns on live web search.
- **Gemini CLI**: approve only the tools the run needs with a policy file, for example
  `~/.gemini/policies/research-brief.toml` (see the Gemini CLI policy engine documentation):

  ```toml
  [[rule]]
  toolName = "run_shell_command"
  commandPrefix = ["python ", "python3 "]
  decision = "allow"
  priority = 100

  [[rule]]
  toolName = "google_web_search"
  decision = "allow"
  priority = 100

  [[rule]]
  toolName = "web_fetch"
  decision = "allow"
  priority = 100

  [[rule]]
  toolName = "read_file"
  decision = "allow"
  priority = 100

  [[rule]]
  toolName = "write_file"
  decision = "allow"
  priority = 100
  ```

  Avoid `--approval-mode=yolo`, which approves every tool call; if you use it anyway, add
  `--sandbox`.
- **Copilot CLI**: `-s` prints only the final answer. The run also opens publisher,
  conference and funder pages, so add an `--allow-url` for each site the brief needs
  (`pub.orcid.org`, `doi.org`, the journals' domains), or use a broader URL permission
  setting from the Copilot CLI documentation.
- **Other agents** (OpenCode, Amp, Windsurf, Goose, …): use their own non-interactive mode
  with the same instruction, and pre-approve Python, web search and web fetch.

Scheduler entries:

- **cron** (macOS, Linux), from the `schedule` block (weekly Mondays 07:30: `30 7 * * 1`;
  daily 07:30: `30 7 * * *`; monthly on the 1st: `30 7 1 * *`):
  `30 7 * * 1 cd ~/.research-brief && /path/to/<agent command> >> ~/.research-brief/scheduler.log 2>&1`
  (use the full path to the agent's executable; cron has a minimal `PATH`).
- **Windows Task Scheduler**: create a task with the cadence of the `schedule` block whose
  action runs a small `.cmd` file containing the same command, with output redirected to a log
  file.
- If the run happens in a sandbox, allow the API hosts listed in SKILL.md (Requirements) and
  the publisher and organization sites the brief opens.
- Delivery: command-line agents usually have no mail connector, so use SMTP
  (`delivery.method: smtp`) or a webhook ([delivery.md](delivery.md)).

## After scheduling

- The first scheduled run should be checked by the reader: open the email (or `brief.html`)
  and `runs/<window>/run_log.md`.
- To pause: disable the scheduled task. To change the cadence, day or time: edit the
  `schedule` block, then the task. To change content: edit the profile (see
  [profile-schema.md](profile-schema.md)).
