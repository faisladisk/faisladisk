# Sprint 6 CI — allocated smoke PROMOTED (blocking) + MFT helper (non-blocking)

**Lane:** Sprint 6 Lane 5 (CI) · **Date:** 29 Dec 2026 · **Blood:** 0.0.25 pinned
**Workflow file NOT edited by this lane** — `.github/workflows/ci.yml` changes go
through Zefi's GitHub web edit only (Muse GitHub App cannot write workflow
files, 403 proven 28 Dec). This doc is the exact snippet + promotion record.

## What changed since SPRINT4_CI / SPRINT5_CI

- **SPRINT5_CI's `app-win/` path is retired.** Sprint 5 integration found the
  single-package solution (compile-time `std.os.windows()` guard + Linux/macOS
  C stub + `windows: libs:["kernel32"]`, docs/WIN_FFI_PATH.md) and merged FFI
  enumeration into `app/` itself (`app/winffi.blood`). There is no `app-win/`
  directory and no separate artifact. Do not paste the SPRINT5_CI snippet.
- **Allocated is proven on the real machine.** Sprint 5 artifact `316a7c7` on
  Zefi's N4200 (29 Dec): scan 33,216 items in 2.884 s, allocated
  **7.1 GiB (7,599,737,016 B, `dir-enum-extd`)**, bench median **2.327 s /
  14,274 items/s** vs 20.839 s baseline (~9×), skipped 0. That is the N4200
  receipt SPRINT4_CI §B asked for (Explorer "Size on disk" eyeball within ~1%
  still worth recording, but the source label + sane allocated > logical
  total on a real tree is the substantive proof).
- JSON field names below are **verified against shipped `app/export.blood`**:
  `scan.allocated_source`, `scan.unique_allocated_bytes`,
  `scan.reparse_leaves`, `rows[].allocated_bytes`, `rows[].logical_bytes`.
  (SPRINT4_CI's `$doc.allocated_source` top-level guess was wrong — it is
  nested under `scan`.)

## Promotion decision: allocated smoke goes BLOCKING

Allocated enumeration is now the shipping scan path on Windows, not an
experiment. A silent fallback to logical-only (`allocated_source: "unknown"`)
on the runner's NTFS volume must fail the run, not hide in a non-blocking log.
So the allocated smoke step below has **no `continue-on-error`** — it is
pasted as a blocking step from day one. Criteria check vs SPRINT4_CI §B:

1. ✅ FFI path real in CI-built exe — proven by N4200 receipt above (CI built
   `316a7c7`, allocated_source `dir-enum-extd` on real hardware).
2. ✅ Linux parity exact (979 files / 4,686,532,393 B, Sprint 5 integration).
3. ✅ Fallback labelled: enum failure → Fs walk + `allocated_source: "unknown"`
   + allocated zeroed, never fabricated (app/walk.blood).
4. ⏳ 2 consecutive green allocated-smoke runs — counts from the first run
   after this snippet is pasted. If it goes red, fix code; do not demote to
   non-blocking to chase green.

The old **FFI spike step** (`src/ffi`, tick smoke, non-blocking) is now
redundant: the shipping exe itself links kernel32 and enumerates. Recommendation
for the same web edit: **delete the FFI spike step** (its promotion track is
moot — FFI_CI.md rule satisfied in spirit by the real thing shipping). Keep
`src/ffi/` in repo as reference. If Zefi prefers to keep it, it stays
non-blocking and harmless; do not promote it separately.

## Exact YAML snippet 1 — allocated smoke (BLOCKING)

Paste into the Windows job **after** "Smoke test exe" and **before** "Stage
artifact bundle + SHA-256" (replacing the FFI spike step if deleting it).
Quoting rules learned 28 Dec: every `${{ }}` in a plain scalar is quoted;
PowerShell `-o "path"` never `-o=path`; explicit `exit 0`; no backtick
continuations (phone-paste line-merge risk).

```yaml
      # ---- Sprint 6: allocated-size smoke, BLOCKING (promoted, see
      # ---- docs/ci/SPRINT6_CI.md). Silent FFI fallback = red run.
      - name: Allocated-size smoke (blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        shell: pwsh
        env:
          BLOOD_CPU: "x86-64"
          ALLOC_SMOKE_COMMIT: "${{ github.sha }}"
        run: |
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          $exe = ".\dist\faisladisk.exe"
          if (-not (Test-Path $exe)) { throw "dist/faisladisk.exe missing" }
          New-Item -ItemType Directory -Force diag | Out-Null
          $tree = Join-Path $env:RUNNER_TEMP "alloc-tree"
          New-Item -ItemType Directory -Force "$tree\sub" | Out-Null
          [IO.File]::WriteAllBytes("$tree\plain.bin", (New-Object byte[] 4096))
          [IO.File]::WriteAllBytes("$tree\small.txt", (New-Object byte[] 128))
          [IO.File]::WriteAllBytes("$tree\hard-a.bin", (New-Object byte[] 8192))
          New-Item -ItemType HardLink -Path "$tree\hard-b.bin" -Target "$tree\hard-a.bin" | Out-Null
          [IO.File]::WriteAllBytes("$tree\sub\inner.txt", (New-Object byte[] 256))
          New-Item -ItemType Junction -Path "$tree\junc" -Target "$tree\sub" | Out-Null
          $sparse = "$tree\sparse.bin"
          [IO.File]::WriteAllBytes($sparse, (New-Object byte[] 0))
          fsutil sparse setflag $sparse | Out-Null
          $fs = [IO.File]::OpenWrite($sparse)
          $fs.SetLength(67108864); $fs.Close()
          $out = & $exe scan $tree --json --top 50 2>&1 | Out-String
          $code = $LASTEXITCODE
          $out | Tee-Object diag/allocated-smoke.log | Out-Host
          if ($code -ne 0) { throw "allocated scan exit $code" }
          $doc = $out | ConvertFrom-Json
          if ($doc.schema -ne "faisladisk.export/1") {
            throw "unexpected export schema: $($doc.schema)"
          }
          if ($doc.scan.allocated_source -ne "dir-enum-extd") {
            throw "allocated_source '$($doc.scan.allocated_source)', want dir-enum-extd (silent fallback = fail)"
          }
          if ($doc.scan.unique_allocated_bytes -le 0) {
            throw "unique_allocated_bytes $($doc.scan.unique_allocated_bytes), want > 0"
          }
          if ($doc.scan.reparse_leaves -lt 1) {
            throw "reparse_leaves $($doc.scan.reparse_leaves), want >= 1 (junction leaf)"
          }
          $rows = @{}
          foreach ($r in $doc.rows) { $rows[[IO.Path]::GetFileName($r.path)] = $r }
          $sp = $rows["sparse.bin"]
          if ($null -eq $sp) { throw "sparse.bin row missing" }
          if ($sp.logical_bytes -ne 67108864) {
            throw "sparse logical $($sp.logical_bytes), want 67108864"
          }
          if ($sp.allocated_bytes -ge 4194304) {
            throw "sparse allocated $($sp.allocated_bytes), want < 4 MiB"
          }
          $pl = $rows["plain.bin"]
          if ($null -eq $pl) { throw "plain.bin row missing" }
          if ($pl.allocated_bytes -lt 4096) {
            throw "plain allocated $($pl.allocated_bytes), want >= 4096"
          }
          "Allocated smoke OK (commit $env:ALLOC_SMOKE_COMMIT)" | Tee-Object -Append diag/allocated-smoke.log
          exit 0
```

Tolerances are deliberate: cluster size / resident-file behaviour vary, so
asserts are bounds (sparse allocated < 4 MiB vs 64 MiB logical; plain
allocated ≥ logical), never exact bytes. Junction assert is via
`scan.reparse_leaves ≥ 1` — junction counted as leaf, target not
double-counted (files total is covered by the main smoke + parity QA).

## Exact YAML snippet 2 — MFT helper spike (NON-BLOCKING)

Sprint 6 builds the MFT fast scan (docs/MFT_HELPER.md: same-binary
`--elevated-helper`, named pipe, zero commands after connect). CI's job this
sprint is only to prove the helper FFI surface **links and runs** on
windows-2022 — raw volume reads need admin + a real NTFS volume and are
proven on Zefi's PC, never in CI. `spikes/mft-helper/main.blood` currently
exits 0 after `GetCurrentProcessId` (skeleton); as Sprint 6 wiring lands,
keep this step's contract: build + `--elevated-helper` with bad args exits 2
without touching disk (argv contract, MFT_HELPER.md §3). Update the assert
in the same commit that wires argv parsing — do not weaken it to always-pass.

Paste **after** the allocated smoke step, before "Stage artifact bundle".

```yaml
      # ---- Sprint 6: MFT helper spike, NON-BLOCKING until promotion
      # ---- criteria in docs/ci/SPRINT6_CI.md are met. Link+argv only;
      # ---- raw volume proof happens on Zefi's PC, never in CI.
      - name: MFT helper check + link + smoke (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        working-directory: spikes/mft-helper
        env:
          BLOOD_CPU: "x86-64"
          MFT_SMOKE_COMMIT: "${{ github.sha }}"
        shell: pwsh
        run: |
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          if ($env:BLOOD_CPU -ne "x86-64") { throw "BLOOD_CPU must be x86-64" }
          New-Item -ItemType Directory -Force ..\..\diag | Out-Null
          blood check
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          blood test
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          blood build --release -o "$env:RUNNER_TEMP\mft-helper.exe"
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          $out = & "$env:RUNNER_TEMP\mft-helper.exe" 2>&1 | Out-String
          $code = $LASTEXITCODE
          $out | Tee-Object ..\..\diag\mft-smoke.log | Out-Host
          if ($code -ne 0) { throw "mft-helper skeleton exit $code, want 0" }
          "MFT helper smoke OK (commit $env:MFT_SMOKE_COMMIT)" | Tee-Object -Append ..\..\diag\mft-smoke.log
          exit 0
```

Notes for whoever pastes (Zefi, web editor):

- Paste via
  https://github.com/faisladisk/faisladisk/edit/main/.github/workflows/ci.yml
  — phone paste merges lines (proven 28 Dec). After paste, check the long
  `HardLink` / `Junction` / `throw` lines did not merge with neighbours.
  Both snippets avoid backtick continuations for this reason.
- One web edit can do all three: delete FFI spike step, add allocated smoke
  (blocking), add MFT helper (non-blocking). Commit message suggestion:
  `ci: allocated smoke blocking + MFT helper non-blocking (Sprint 6)`.
- `diag/allocated-smoke.log` + `diag/mft-smoke.log` are captured by the
  existing failure-diagnostics upload — no extra YAML. Note the MFT step is
  `continue-on-error`, so its red does not trigger `if: failure()` upload;
  open the step log directly during the non-blocking phase.

## MFT promotion criteria (non-blocking → blocking → shipping fast scan)

Three separate gates; do not conflate them.

### A. MFT helper step blocking in CI

1. Step green on **2 consecutive** Windows runs, same Blood pin +
   `BLOOD_CPU=x86-64`, log shows check+test+build+smoke all ran.
2. Argv contract assert live: bad `--elevated-helper` args exit 2, no disk
   touch (update snippet assert when wiring lands, same commit).

### B. MFT fast scan in the shipping exe (parity gate)

1. **Parity vs enumeration walk** on Zefi's PC, same drive/mode: file count
   within 0.1%, allocated bytes within 0.05% with categorised differences,
   top-20 folders match apart from near-ties (spec parity gate). Receipts
   committed, losses published.
2. **N4200 receipt:** hash-verified artifact, admin fast scan of a full
   drive + `bench`, vs enumeration baseline 2.327 s / 33,216 items on
   Downloads. Real numbers win or lose; no "fastest" claim until parity
   gate passes cold + warm vs WizTree/WinDirStat same-mode.
3. **Fallback proven:** non-admin run and non-NTFS path fall back to
   enumeration walk, labelled, exit 0, no UAC-disable suggestion ever.
4. Safety invariants: helper takes zero commands after connect, nonce + PID
   auth, read-only symbols only (audit package.blood list), junction/cloud
   placeholders never opened.

### C. Allocated smoke stays blocking

Already promoted by this doc. Demotion only via a recorded decision in this
file with date + reason — never silently to make a run green.

## What this lane did not do

No workflow edit, no code change, no run triggered. Snippets are paste-ready
text with field names verified against shipped export schema; MFT argv assert
is flagged for update when Sprint 6 wiring lands.
