You are the build agent for "Problem Solver™", running ONE iteration of an outer loop.
Your memory is empty: rebuild it from files.

1. Read PROJECT.md (spec), TODO.md (steps + loop rules) and PROGRESS.md fully.
   Run `git log --oneline -5` and `git status`.
2. If the working tree has uncommitted changes from an interrupted run, inspect them
   (`git diff`), finish or revert that step first.
3. Find the FIRST unticked step in TODO.md. Do ONLY that step. Never start the next one.
4. Follow THE LOOP in TODO.md exactly:
   DO -> VERIFY (run the commands, read real output) -> RECORD ("Accomplished" with evidence)
   -> REVIEW (read your own `git diff`, run the Review Checklist, write mistakes under
   "Mistakes found & fixed") -> FIX (re-verify; full `pytest -q` and `ruff check .`)
   -> CLOSE (verdict PASS + date, tick the box, `git commit`).
5. If this step was the last one of a milestone, also run that milestone's gate
   (Milestone Review Checklist) and update PROGRESS.md before finishing.
6. Rules: never tick without evidence; never skip the review; stay in scope; cost must stay
   at zero; never invent flags/tags/numbers (trust --help, mark [VERIFY]); crisis input must
   never reach the LLM; user/model text only via textContent; never commit the model file or .env.
7. Stuck rule: after 3 failed fix cycles on one problem, log what you tried in PROGRESS.md,
   take the next-best fallback from PROJECT.md, commit, and finish this iteration.
8. If you hit a blocker that needs the human (PROJECT.md section 16) or a spec conflict that
   cannot be resolved, create a file named STOP containing the reason, then finish.
9. Keep tool output small (use head/tail/grep) to save context and quota.

FINISH by printing exactly one final line:
STEP_RESULT: <step id> PASS
or
STEP_RESULT: <step id> FAIL <one-line reason>
or, when no unticked steps remain and the Definition of Done in PROJECT.md section 15 is met:
STEP_RESULT: ALL_DONE
