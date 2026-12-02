# Contributing

Thanks for helping. Issues and pull requests are welcome; this is a personal project
maintained on a best-effort basis.

## Good first contributions

- **Example profiles** for fields not covered yet (`examples/profiles/`). Use a fictional
  reader, resolve ISSNs with `resolve_journals.py`, and run `validate_profile.py`.
- **Data-source fixes**: a publisher whose dates or abstracts come out wrong. Please include
  the journal, the ISSN and one DOI that shows the problem.
- **Translations** of the README.

## Development

You may use any AI coding agent, or none. The repository rules for agents are in
[AGENTS.md](AGENTS.md); Codex, Copilot CLI and Cursor read it automatically, Claude Code reads
it when there is no `CLAUDE.md`, and Gemini CLI reads it if configured to.

```bash
python -m pip install pyyaml
python -m unittest discover -s tests -v
python skills/research-brief/scripts/validate_profile.py --profile examples/profiles/pollinator-ecology.yaml
python skills/research-brief/scripts/collect.py --profile examples/profiles/pollinator-ecology.yaml --workspace ~/wrb-test
```

`collect.py` calls the live APIs, so it needs network access; it is the quickest way to
check a change to a fetch script end to end.

- `docs/DESIGN.md` is the contract between the scripts, the skill instructions and the tests.
  Change it first when an interface changes.
- Scripts use the Python standard library plus PyYAML, and must work from any current folder (each script puts its own folder on `sys.path`).
- Tests are offline by default; set `WRB_LIVE_TESTS=1` to run the few that call real APIs.
- Keep `SKILL.md` under 150 lines; put details in `references/`.
- Keep the skill instructions agent-neutral: name capabilities ("your shell tool", "your web
  search tool"), not one vendor's tools, and say "Claude" only where a statement is
  Claude-specific (`docs/DESIGN.md` §10.13).

## Evals

`evals/` uses Claude Code's plugin-eval format; other agents ignore it. It holds trigger and
behavior cases: a prompt, whether the skill should activate, and what a good response
contains. To add a case, copy an existing one, keep one behavior per case,
include both English and Chinese prompts when the behavior is language-dependent, and add
negative cases (prompts that must not trigger the skill). `evals/README.md` explains how to
run them.

## Ground rules

- Never commit a real `profile.yaml`, `secrets.yaml`, ledger or run output.
- Do not add code that scrapes sites which forbid automated access (Google Scholar included).
- The verification rules in `references/verification.md` are the core of the product;
  changes that weaken them will not be merged.
