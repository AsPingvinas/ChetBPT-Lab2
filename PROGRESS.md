# Progress log

## Current status
- Milestone: M3 (in progress; S3.2 done; S3.1 done; M2 gate PASS 2026-12-05; M1 gate PASS 2026-12-05; M0 gate PASS 2026-12-05)
- Last verified command + result: S3.2 implemented `web/app/hall.py` bounded deque HallOfFame with safety filter rejection and length capping, and `web/tests/test_hall.py` with 9 tests; `pytest web/tests/test_hall.py -q` → 9 passed; full `pytest web/tests/ -q` → 137 passed; `ruff check .` clean.
- Last verified command + result: S2.3 added the fake llama.cpp server to `web/tests/conftest.py` (`httpx.MockTransport`, split SSE chunks, normal/slow/error/harmful modes, health probe) and `web/tests/test_llm_client.py` (5 tests); `pytest web/tests/test_llm_client.py -q` → `5 passed in 0.19s`; full `pytest -q` → `109 passed in 0.57s`; `ruff check .` → `All checks passed!`; `ruff format --check` → already formatted. `pytest.ini` now sets strict asyncio mode and the fixture loop scope (deprecation warning gone).
- Known problems: Python 3.12 (the specified app runtime) is not installed on this host; the S0.2 development venv uses available Python 3.13. Python 3.12 compatibility remains [VERIFY]. llama.cpp's `/health` readiness route used by `wait_for_llm()` is assumed and remains `[VERIFY]` until the real image runs in M5.
- Safety: `CRISIS_MSG` in `web/app/safety.py` contains the emergency number **112** `[HUMAN-VERIFY]` and the Lithuanian emotional-support number **116 123** `[HUMAN-VERIFY]`. The human must confirm both before they appear on any slide.

## Decisions made (with reason)
- 2026-12-05 — Follow `PROJECT.md` and `TODO.md` strictly, one step at a time, with evidence per step.
- 2026-12-05 — Used the available Python 3.13 only for the local development venv because Python 3.12 is not installed; the specified Python 3.12 runtime decision is unchanged.
- 2026-12-05 — Completed the overdue M0 gate after S1.1: the §5 layout is tracked, S0.1/S0.2 have PASS evidence, lint is clean, and `pytest -q` runs (0 tests until S1.3).
- 2026-12-05 — Passed the M1 gate: every §6.6 safety-table row is covered by `test_safety.py`, the prompt builder is covered by `test_prompts.py`, `pytest web/tests/test_safety.py web/tests/test_prompts.py -q` → 61 passed, full suite → 61 passed, `ruff check .` clean.
- 2026-12-05 — S2.1 uses plain `os.environ` + a frozen dataclass (no new dependency) per §5/§6.1; `Settings.from_env()` is injectable for tests and `get_settings()` caches one validated instance per process.
- 2026-12-05 — S2.2 implements the client with `httpx` (already a dependency), `asyncio.timeout` for the 90 s total generation budget, and a `/health` polling helper for the ~120 s startup window. The reusable fake server and its committed client tests are deliberately left to S2.3, so S2.2 was verified with a temporary `httpx.MockTransport` script.
- 2026-12-05 — S2.3 uses `httpx.MockTransport` for the fake llama.cpp server (no socket, no model) as §6.9 permits. §5 lists no dedicated client-test module, so added `web/tests/test_llm_client.py` and a root `pytest.ini` (`asyncio_mode = strict`, `asyncio_default_fixture_loop_scope = function`) as the minimal changes required by M2's acceptance ("streaming test passes against the fake server") and to silence the pytest-asyncio deprecation warning noted under S2.2.
- 2026-12-05 — S3.1 rate limiter uses plain `os.environ` + a frozen dataclass (no new dependency) per §5/§6.1; in-memory sliding window per IP with global pruning after two windows to keep memory bounded; injectable ``now`` clock for testability; no external services or paid APIs.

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
