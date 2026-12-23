# opslayer - Agent Rules

opslayer is a CLI + MCP control layer for the dtac.io homelab. One package,
three transports (CLI, MCP, and both wire the same `operations/` functions).

## Read order at session start

1. `README.md` - what the project is and how the pieces fit.
2. `AGENTS.md` (this file) - rules and discipline.
3. `docs/ROADMAP.md` - current targets and undone work.

## Absolute rules (do not violate)

- `.env` - READ-ONLY, OPERATOR-OWNED. NEVER write, edit, append, truncate,
  copy, or display any `.env` or `.env.*` file, by hand or via tools
  (Read/Edit/Write/Grep/bash/cat). The only sanctioned reader is
  `python-dotenv` via `config.py::Config.load()`. Application code reads
  `os.environ`; nothing prints values.
- No destructive filesystem commands. NEVER run `rm -rf`, `unlink`, `shred`,
  `dd`, `wipefs`, `mkfs`, or similar. If a file needs removing, list it for
  the operator.
- Git safety. NEVER commit, stage, amend, push, or rebase unless the operator
  explicitly asks. Leave the tree dirty by default.
- Do not send secrets, `.env` contents, key material, internal hostnames, or
  internal IPs to Tavily or any external service.
- Keep temp files in `./tmp/`, never `/tmp/`.
- Non-ASCII characters are not allowed in docs or code. All written files
  (source, markdown, YAML, TOML, JSON) must be pure ASCII. Verify every
  written or edited file with `grep -nP '[^\x00-\x7F]' <file>` and fix any
  match before finishing.
- Use `workdir` instead of `cd <dir> && <cmd>`. Do not background with `&`;
  use the background process tool.
- Do not use the shell for text file operations; use Read/Edit/Write/Glob/Grep.
- This repo is public. No LAN addresses, credentials, or topology names in
  source. Only `.env.example` is committed; the safety net is `.gitignore` +
  the detect-secrets gate.

## Layout

```
src/opslayer/       installable package: CLI, config, events, runners, operations
    cli.py          Typer CLI (thin transport over operations)
    mcp_server.py   FastMCP server (thin transport over operations)
    config.py       Frozen Config dataclass from .env
    events.py       Append-only event log
    runners.py      Subprocess wrappers for external tools
    operations/     The only real logic lives here
tests/              Functional tests; shared fixtures in tests/framework/
    TEST_MANIFEST.md Maintained by hand alongside the tests
```

## Testing discipline (applies to ALL agents)

- ALL business logic gets **functional tests**. The test surface is the
  operations layer (`src/opslayer/operations/`) and the transport layer
  (`cli.py`, `mcp_server.py`). Tests stub external dependencies at the
  boundary (subprocess calls via `runners.py`, boto3 client, SSH) using
  monkeypatch -- never make real network calls.
- Red-green-refactor: write the test first (skip it), implement, unskip,
  run the full suite. New test domains go in `tests/test_<module>.py`;
  shared fixtures live in `tests/framework/`.
- `tests/conftest.py` provides session-level and per-test fixtures:
  config isolation, events recording, and runner stubs. Per-test `.env`
  files go to `tmp_path` -- never touch the real repo-root `.env`.
- Update `tests/TEST_MANIFEST.md` whenever tests change.
- Run: `python -m pytest tests/ -v --tb=short`. Single domain:
  `python -m pytest tests/test_deploy.py -v`.
- Coverage: `python -m pytest tests/ --cov=opslayer --cov-report=term-missing`.
- **No shell operators in command strings** handed to executors or
  `subprocess.run(shell=False)`: never chain with `&&`, `||`, `;`, `|`;
  list targets as separate args.

## Secret hygiene (public repo - non-negotiable)

- No hooks by design; instead the secret scan runs as part of the test suite
  (`pytest` - see `tests/test_secrets.py`) and on demand:
  `scripts/scan-secrets.sh`.
- Regenerate the baseline only after legitimate additions:
  `scripts/scan-secrets.sh --baseline`.
- Run a full scan before any push: `scripts/scan-secrets.sh`.

## Tooling

- `python -m pytest tests/ -v --tb=short` - run tests with verbose output.
- `python -m pytest tests/ --cov=opslayer --cov-report=term-missing` -
  run tests with coverage.
- `ruff check src/ tests/` - lint source and tests.
- `ruff format --check src/ tests/` - check formatting.
- `scripts/scan-secrets.sh` - detect-secrets scan.
- `python -m py_compile <file>` - validate Python files (gates 1-3).

## Session checkpoints & handoff (applies to ALL agents)

Any agent that performs **non-trivial** work (multi-step edits, refactors,
runs, multi-file changes) MUST write a session checkpoint before ending the
session:

- **Where:** `docs/checkpoints/<YYYYMMDD>-<slug>.md` (the canonical
  checkpoint directory). Append, never overwrite prior checkpoints.
- **When:** Before the session ends -- not "later."
- **Minimum contents:**
  1. Goal of the work performed.
  2. Files touched (created / edited / deleted) with one-line rationale each.
  3. Commands run and their outcome.
  4. Current state / next step -- what is left to do, what is blocked.
  5. Any decisions made and why.
- **Do NOT write a checkpoint for:** single-file edits or bug fixes,
  exploration or dead ends, trivial config changes.
- **Content rules:** no verbatim conversation logs; no long code blocks; be
  honest about tradeoffs.