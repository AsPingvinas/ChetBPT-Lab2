# Outer loop (Windows PowerShell). Runs OpenCode one TODO step at a time until done,
# a STOP file appears, progress stalls, or limits/failures repeat. Safe to Ctrl+C and re-run.
$MaxIters = if ($env:MAX_ITERS) { [int]$env:MAX_ITERS } else { 200 }
$MaxFails = if ($env:MAX_FAILS) { [int]$env:MAX_FAILS } else { 6 }
$MaxStale = if ($env:MAX_STALE) { [int]$env:MAX_STALE } else { 3 }
$Model = $env:MODEL                      # e.g. "opencode/deepseek-v4.1-flash-free"
$PromptFile = "step_prompt.md"
$LimitRe = '(?im)^\s*(?:error|failed|fatal)\s*:[^\r\n]*(?:429|rate.?limit|quota|usage limit|too many requests|limit reached)'

git rev-parse --git-dir *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Not a git repo. Run 'git init' first."; exit 1 }
foreach ($f in @($PromptFile, "TODO.md", "PROJECT.md")) {
  if (-not (Test-Path $f)) { Write-Host "Missing $f"; exit 1 }
}
if (-not $Model -or $Model -notmatch '-free$') {
  Write-Host "Set MODEL to a verified free model ID ending in -free; refusing paid/default models."
  exit 1
}
New-Item -ItemType Directory -Force logs | Out-Null
$fails = 0; $stale = 0

function Get-Snapshot {
  $head = (git rev-parse HEAD 2>$null)
  $dirty = (git status --porcelain | Out-String)
  $todo = (Get-FileHash TODO.md).Hash
  return "$head|$dirty|$todo"
}

for ($i = 1; $i -le $MaxIters; $i++) {
  if (Test-Path STOP) { Write-Host "STOP file found:"; Get-Content STOP; break }
  $left = @(Select-String -Path TODO.md -Pattern '^- \[ \] Done').Count
  if ($left -eq 0) { Write-Host "All steps ticked."; break }
  Write-Host "=== iteration $i | $left steps left | $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
  $before = Get-Snapshot
  $prompt = Get-Content $PromptFile -Raw
  $out = & opencode.cmd run --model $Model $prompt 2>&1 | Out-String
  $code = $LASTEXITCODE
  Add-Content logs/loop.log "`n===== iteration $i $(Get-Date) (exit $code) =====`n$out"
  $res = ($out -split "`n" | Where-Object { $_ -match 'STEP_RESULT' } | Select-Object -Last 1)
  if ($res) { Write-Host $res }
  if ($out -match 'STEP_RESULT: ALL_DONE') { Write-Host "Agent reports ALL_DONE."; break }

  if ($code -ne 0 -or $out -match $LimitRe) {
    $fails++
    if ($fails -ge $MaxFails) { Write-Host "Too many failures/limits in a row. Stopping. See logs/loop.log"; break }
    $wait = [Math]::Min(3600, 60 * [Math]::Pow(2, $fails - 1))
    Write-Host "Run failed or hit a limit ($fails/$MaxFails). Sleeping $wait s..."
    Start-Sleep -Seconds $wait
    continue
  }
  $fails = 0

  if ((Get-Snapshot) -eq $before) {
    $stale++; Write-Host "No progress ($stale/$MaxStale)."
    if ($stale -ge $MaxStale) { Write-Host "Stalled. Stopping. Read logs/loop.log and PROGRESS.md"; break }
  } else { $stale = 0 }
  Start-Sleep -Seconds 5
}
$remaining = @(Select-String -Path TODO.md -Pattern '^- \[ \] Done').Count
Write-Host "Loop ended. Steps left: $remaining. Log: logs/loop.log"
