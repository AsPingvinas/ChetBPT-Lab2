# Progress log

## Current status
- Milestone: M1 (done; M1 gate PASS 2026-12-05; M0 gate PASS 2026-12-05)
- Last verified command + result: M1 gate re-ran `.venv\Scripts\python.exe -m pytest web/tests/test_safety.py web/tests/test_prompts.py -q` → 61 passed; full `pytest -q` → 61 passed in 0.13s; `ruff check .` → All checks passed!. S1.5 added 16 prompt tests (`pytest web/tests/test_prompts.py -q` → 16 passed) covering message structure, persona/chaos lines, rules/format, defaults, token budget and invalid-option `ValueError`s.
- Known problems: Python 3.12 (the specified app runtime) is not installed on this host; the S0.2 development venv uses available Python 3.13. Python 3.12 compatibility remains [VERIFY]. `pytest-asyncio` emits a `PytestDeprecationWarning` because `asyncio_default_fixture_loop_scope` is unset; harmless now, configure it when async tests arrive (M2).
- Safety: `CRISIS_MSG` in `web/app/safety.py` contains the emergency number **112** `[HUMAN-VERIFY]` and the Lithuanian emotional-support number **116 123** `[HUMAN-VERIFY]`. The human must confirm both before they appear on any slide.

## Decisions made (with reason)
- 2026-12-05 — Follow `PROJECT.md` and `TODO.md` strictly, one step at a time, with evidence per step.
- 2026-12-05 — Used the available Python 3.13 only for the local development venv because Python 3.12 is not installed; the specified Python 3.12 runtime decision is unchanged.
- 2026-12-05 — Completed the overdue M0 gate after S1.1: the §5 layout is tracked, S0.1/S0.2 have PASS evidence, lint is clean, and `pytest -q` runs (0 tests until S1.3).
- 2026-12-05 — Passed the M1 gate: every §6.6 safety-table row is covered by `test_safety.py`, the prompt builder is covered by `test_prompts.py`, `pytest web/tests/test_safety.py web/tests/test_prompts.py -q` → 61 passed, full suite → 61 passed, `ruff check .` clean.

## Corrections to PROJECT.md (tool flags, names, versions)
- None yet.

## Measurements
- Cold start time:
- Tokens/sec on this laptop:
- Format-compliance (x/10):

## Ideas (not approved, do not build)
- None yet.

## Human to-do (agent cannot do these)
- [ ] Confirm with the lecturer that "AI in Containers" via Docker Compose on a laptop is acceptable.
- [ ] Get permission to install Docker (and WSL2 on Windows) on the borrowed laptop; check Docker's licence terms.
- [ ] `[HUMAN-VERIFY]` Verify the helpline numbers (112, 116 123) before putting them on a slide.
- [ ] Allow port 8000 through the laptop firewall; test the phone connection over a hotspot.
- [ ] Build the actual slides and upload them to Moodle before the defence day.
- [ ] Rehearse the talk to ≤ 10 minutes; record the fallback video.
- [ ] Remove personal logins and the project from the borrowed laptop afterwards.
