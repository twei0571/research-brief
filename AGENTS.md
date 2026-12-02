# AGENTS.md

Instructions for AI coding agents working on this repository.

## What this is

Research Brief is an Agent Skill (`skills/research-brief/SKILL.md` plus Python scripts) that
compiles a short, verified research brief: new papers from chosen journals, citations of the
reader's work, conferences, funding, opportunities and policy reports. The scripts do the
deterministic work (API calls, dates, deduplication, rendering, sending); the agent running
the skill does the judgment. `tools/` holds the installer and the zip builder.

## Rules

- `docs/DESIGN.md` is the contract between the scripts, the skill instructions and the tests.
  When an interface changes, change DESIGN.md first, then the code, then the tests.
- Run scripts with plain `python`, not `python -I` (isolated mode hides user-level PyYAML).
  Scripts use the standard library plus PyYAML and must work from any current folder.
- Tests: `python -m unittest discover -s tests`. They are offline; `WRB_LIVE_TESTS=1` enables
  the few that call real APIs.
- Never commit `profile.yaml`, `secrets.yaml`, a ledger, run output (`runs/`) or any personal
  data (names, email addresses, local paths). Example profiles use fictional readers.
- Keep `SKILL.md` under 150 lines; put details in `references/`.
- Keep the skill instructions agent-neutral (DESIGN.md §10.13): name capabilities ("your
  shell tool", "your web search tool"), not one vendor's tool names; resolve paths relative to
  the skill folder; say "Claude" only where a statement is Claude-specific.
- Do not weaken the verification rules in `references/verification.md`, and do not add code
  that scrapes sites which forbid automated access (Google Scholar included).
- Commit messages carry no AI attribution trailers (no `Co-Authored-By` lines for agents).
- `evals/` (Claude Code plugin-eval format) and `.claude-plugin/` (Claude Code marketplace)
  are Claude Code specific; keep them working, but nothing else may depend on them.
