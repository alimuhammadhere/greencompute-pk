# Contributing to GreenCompute-PK

First off — thank you. This project exists because Pakistani students deserve tools that speak
to their grid, not Brussels' average.

## Ground rules (non-negotiable)

1. **Never fabricate data.** If you add or change a number, you must add its source, license,
   retrieval date, and verification steps to the nearest `SOURCES.md`. "I remember it's roughly
   400" is not a source.
2. **Label honesty.** Anything derived from a model stays labeled `MODELED`. Anything measured
   by hardware stays labeled `MEASURED`. No metric may appear without a source and an
   uncertainty note.
3. **No network calls in the library.** Bundled data only; no telemetry, ever.
4. **License hygiene.** Code contributions = MIT. Data contributions need a redistributable
   license (CC BY 4.0 or compatible) and embedded attribution. Do not paste proprietary or
   unclear-license data (e.g., IGES spreadsheets) into the repo.
5. **No copying CodeCarbon/other projects' code.** Studying and citing is fine; copying is not.

## Dev setup (beginner-friendly)

```bash
# Fork https://github.com/alimuhammadhere/greencompute-pk first, then clone your fork:
git clone https://github.com/alimuhammadhere/greencompute-pk.git && cd greencompute-pk
python -m venv .venv
# Windows: .venv\Scripts\activate   |  Linux/macOS: source .venv/bin/activate
pip install -e ".[dev]"
pytest                 # should pass out of the box; hardware is mocked in tests
ruff check src tests   # lint
mypy                   # strict type-check
```

## Where to start

1. `docs/PHASE0_RESEARCH.md` — what we know and don't (read §2 sources table).
2. `METHODOLOGY.md` — the contract every feature must honor.
3. Good first issues: see the `good first issue` label on GitHub (maintained by the author).
4. Windows EMI backend (needs a Windows 11 machine) is the highest-impact open item — see ROADMAP.md.

## Definition of done for a PR

- [ ] Tests added/updated; `pytest` green locally
- [ ] `ruff check`, `mypy` clean
- [ ] If data changed: `data_version` bumped, `CHANGELOG.md` entry, sources updated
- [ ] Docs touched if behavior changed; METHODOLOGY.md if a formula changed
- [ ] No secrets, no personal data, no network calls

## Commit style

Conventional-ish prefixes (`feat:`, `fix:`, `docs:`, `test:`, `chore:`), imperative mood,
body explains *why*. Reference issues where relevant.
