# Evals

Trigger and behavior cases for the research-brief skill, in the format of
`claude plugin eval` (documented at https://code.claude.com/docs/en/plugin-evals.md; requires
Claude Code 2.1.269 or later). Each folder is one case: `prompt.md` (the prompt, run limits, tags)
plus `graders/*.md` (pass/fail checks).

| Group | Cases | What is checked |
|---|---|---|
| Positive triggers (9) | `trigger-*`: set up, run, schedule, feedback, Google Scholar link, "what's new in my field" (English and Chinese) | the `research-brief` skill is invoked |
| Negative triggers (4) | `negative-*`: summarize a paper, write a methods section, fix a bug, an unrelated email | the skill is not invoked (`tool_used` with `min: 0`, `max: 0`, `arm: both`) |
| Behavior (2) | `behavior-no-profile`, `behavior-delivery-file` | no profile: setup is explained, nothing invented or sent; file delivery: no email tool and no `send_email.py` in the trace |

## Run

These runs call the model (each case runs 3 times, with and without the plugin by default, plus a
judge call per `llm` grader), so they use your plan or API budget. Nothing in this repository runs
them automatically.

```bash
# from the repository root
claude plugin eval . --case "trigger-*" --runs 1 --ablation none   # cheapest check: triggers only
claude plugin eval .                                               # full suite, 3 runs per arm
claude plugin eval . --tag behavior --judge-model sonnet
```

Results go to `evals/results/<timestamp>/` (`report.html`, `aggregate-result.json`); that folder is
git-ignored. Run `claude plugin eval --help` for the current options.

## Notes

- Positive triggers only grade whether the skill was invoked; the no-plugin baseline cannot invoke it, so
  those graders are reported as indicators, not scored in the baseline comparison.
- The behavior cases point the skill at a workspace folder named in the prompt, so a real profile in
  `~/.research-brief` should not be read. If a run shows the skill using your real workspace, set
  `WRB_HOME` to an empty folder in the shell before running and check the trace.
- The skill-creator plugin has its own `evals/evals.json` format; it does not read these files.
