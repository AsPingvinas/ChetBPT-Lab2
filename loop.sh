#!/usr/bin/env bash
# Outer loop: runs OpenCode one TODO step at a time until work is done, a STOP file appears,
# progress stalls, or free-tier limits keep failing. Safe to Ctrl+C and re-run (state is in git + TODO.md).
set -u
MAX_ITERS="${MAX_ITERS:-200}"        # hard cap on iterations
MAX_FAILS="${MAX_FAILS:-6}"          # consecutive failed/rate-limited runs before giving up
MAX_STALE="${MAX_STALE:-3}"          # consecutive runs with no git/TODO change before giving up
MODEL="${MODEL:-}"                   # e.g. "opencode/deepseek-v4.1-flash-free"
PROMPT_FILE="step_prompt.md"
LIMIT_RE='429|rate.?limit|quota|usage limit|too many requests|limit reached'

git rev-parse --git-dir >/dev/null 2>&1 || { echo "Not a git repo. Run 'git init' first."; exit 1; }
[ -f "$PROMPT_FILE" ] && [ -f TODO.md ] && [ -f PROJECT.md ] || { echo "Missing prompt/TODO.md/PROJECT.md"; exit 1; }
case "$MODEL" in
  */*-free) ;;
  *) echo "Set MODEL to a verified free model ID ending in -free; refusing paid/default models."; exit 1 ;;
esac
mkdir -p logs
fails=0; stale=0

snapshot() { echo "$(git rev-parse HEAD 2>/dev/null)-$(git status --porcelain | md5sum | cut -c1-8)-$(md5sum TODO.md | cut -c1-8)"; }

for i in $(seq 1 "$MAX_ITERS"); do
  [ -f STOP ] && { echo "STOP file found:"; cat STOP; break; }
  left=$(grep -c '^- \[ \] Done' TODO.md)
  [ "$left" -eq 0 ] && { echo "All steps ticked."; break; }
  echo "=== iteration $i | $left steps left | $(date '+%F %T') ==="
  before=$(snapshot)
  if [ -n "$MODEL" ]; then
    out=$(opencode run --model "$MODEL" "$(cat "$PROMPT_FILE")" 2>&1); code=$?   # [VERIFY flag name: opencode run --help]
  else
    out=$(opencode run "$(cat "$PROMPT_FILE")" 2>&1); code=$?
  fi
  printf '\n===== iteration %s %s (exit %s) =====\n%s\n' "$i" "$(date '+%F %T')" "$code" "$out" >> logs/loop.log
  echo "$out" | grep 'STEP_RESULT' | tail -1
  echo "$out" | grep -q 'STEP_RESULT: ALL_DONE' && { echo "Agent reports ALL_DONE."; break; }

  if [ "$code" -ne 0 ] || echo "$out" | grep -Eiq "$LIMIT_RE"; then
    fails=$((fails+1))
    [ "$fails" -ge "$MAX_FAILS" ] && { echo "Too many failures/limits in a row. Stopping. See logs/loop.log"; break; }
    wait=$(( 60 * (2 ** (fails-1)) )); [ "$wait" -gt 3600 ] && wait=3600
    echo "Run failed or hit a limit ($fails/$MAX_FAILS). Sleeping ${wait}s..."; sleep "$wait"; continue
  fi
  fails=0

  if [ "$(snapshot)" = "$before" ]; then
    stale=$((stale+1)); echo "No progress ($stale/$MAX_STALE)."
    [ "$stale" -ge "$MAX_STALE" ] && { echo "Stalled. Stopping. Read logs/loop.log and PROGRESS.md"; break; }
  else
    stale=0
  fi
  sleep 5
done
echo "Loop ended. Steps left: $(grep -c '^- \[ \] Done' TODO.md). Log: logs/loop.log"
