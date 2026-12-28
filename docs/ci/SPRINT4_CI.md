# Sprint 4 CI — allocated-size smoke + FFI promotion criteria

**Lane:** Sprint 4 Lane 3 (CI design) · **Date:** 29 Dec 2026 · **Blood:** 0.0.25 pinned
**Workflow file NOT edited by this lane** — `.github/workflows/ci.yml` changes go
through Zefi's GitHub web edit only (Muse GitHub App cannot write workflow
files, 403 proven 28 Dec). This doc is the exact snippet + instructions.

## Where we are

- Run #11 (28 Dec) + Sprint 3 push run: Linux green, Windows gated green,
  artifact produced, exe proven on Zefi's N4200 (Downloads 21.470 s /
  33,222 items after parallel walk).
- FFI spike step exists in ci.yml as **non-blocking** (`continue-on-error: true`,
  `src/ffi`, `tick=` smoke). Its result in recent runs has **not been inspected**
  — first action below.
- Sprint 4 wires Win32 FFI enumeration (`GetFileInformationByHandleEx`,
  `FileIdExtdDirectoryInfo`, per docs/FFI_ALLOCATED.md) into the app:
  allocated bytes + reparse tag arrive during enumeration. Today
  `allocated_bytes: 0` (unknown, never fabricated, FR-02) in export rows.
  CI must prove allocated numbers are real before any user sees them.

## Step 0 — inspect the existing FFI step (no edit needed)

Before adding anything: open the latest run → Windows job → "FFI spike check +
link + smoke (non-blocking)" log. Record: green/red, and if red, the exact
linker/compiler error. This decides which promotion track below applies.
Non-blocking red does not fail the run — the job summary will not show it;
you must open the step log.

## Allocated smoke design (new step, non-blocking first)

Fixtures built in `RUNNER_TEMP` (never in repo, never in artifact):

| Fixture | How | Expected |
|---|---|---|
| `plain.bin` 4096 B written | `[IO.File]::WriteAllBytes` | allocated = cluster multiple ≥ 4096, logical 4096 |
| `small.txt` 128 B | WriteAllBytes | allocated = 1 cluster (resident files may report 0 — see tolerance) |
| `sparse.bin` 64 MiB sparse | `fsutil sparse setflag` + `fsutil sparse setrange 0 67108864` (or SetLength after flag) | logical 67,108,864; allocated ≪ logical (< 4 MiB) |
| hardlink pair `hard-a.bin`/`hard-b.bin` 8192 B | `New-Item -ItemType HardLink` | unique allocated counts once; apparent counts twice |
| junction `junc` → `sub` | `New-Item -ItemType Junction` | counted as symlink/reparse leaf, never followed, target files not double-counted |
| compressed dir (optional) | `compact /c` on subdir | allocated ≤ logical; skip if compact fails (runner FS dependent) |

Assertions (tolerant by design — cluster size and resident-file behaviour
vary; exact-byte asserts would be flaky and wrong):

1. `scan <tree> --json` exit 0, schema `faisladisk.export/1`.
2. Every row: `allocated_bytes` is a multiple of the volume cluster size
   (query via `fsutil fsinfo ntfsinfo` / `Get-Volume` AllocationUnitSize;
   if query fails, assert multiple of 512) **or** 0 for resident/small.
3. `sparse.bin` row: logical = 67,108,864 and allocated < logical / 16.
4. `plain.bin` row: allocated ≥ logical and allocated < logical + 1 MiB.
5. Totals: unique allocated ≤ apparent allocated; hardlink delta =
   exactly one copy's allocated.
6. Junction: `symlinks` (or reparse counter) ≥ 1 and total files equals
   fixture count without junction contents.
7. `allocated_source` field (when Sprint 4 adds it per FFI_ALLOCATED.md
   §fallback ladder) equals `"dir-enum-extd"` on the runner's NTFS volume;
   `"logical-only"` in CI = FFI path silently fell back = **fail the smoke**
   (that is the whole point of the step).
8. Cross-check one file against `fsutil file queryfileid` / allocated from
   `GetCompressedFileSize` via a small pwsh P/Invoke **only if** simple;
   otherwise log both numbers to diag for eyeball parity. Do not block on
   P/Invoke complexity in v1 of the step.

All output tee'd to `diag/allocated-smoke.log` (existing diagnostics upload
already grabs `diag/` on failure; also append the log path to step summary
on success so numbers are visible without downloading).

## Exact YAML snippet (paste after the FFI spike step, before artifact staging)

Quoting rules learned 28 Dec: every `${{ }}` inside a plain scalar is quoted;
PowerShell `-o "path"` never `-o=path`; intentional non-zero exits need
explicit `exit 0` at step end. Snippet follows all three.

```yaml
      # ---- Sprint 4: allocated-size smoke, NON-BLOCKING until promotion
      # ---- criteria in docs/ci/SPRINT4_CI.md are met (2 green + N4200 parity)
      - name: Allocated-size smoke (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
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
          New-Item -ItemType HardLink -Path "$tree\hard-b.bin" `
            -Target "$tree\hard-a.bin" | Out-Null
          [IO.File]::WriteAllBytes("$tree\sub\inner.txt", (New-Object byte[] 256))
          New-Item -ItemType Junction -Path "$tree\junc" `
            -Target "$tree\sub" | Out-Null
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
          if ($doc.allocated_source -eq "logical-only") {
            throw "FFI enumeration fell back to logical-only in CI"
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
          if ($pl.allocated_bytes -lt 4096) {
            throw "plain allocated $($pl.allocated_bytes), want >= 4096"
          }
          "Allocated smoke OK (commit $env:ALLOC_SMOKE_COMMIT)" |
            Tee-Object -Append diag/allocated-smoke.log
          exit 0
```

Notes for whoever pastes (Zefi, web editor):

- Field names `rows`, `logical_bytes`, `allocated_source` must match what
  Sprint 4 lanes actually ship in export JSON — **check `app/export.blood`
  first and adjust the snippet**, do not paste blind. If `allocated_source`
  is not shipped yet, delete that one `if` block (keep the rest).
- Paste via https://github.com/faisladisk/faisladisk/edit/main/.github/workflows/ci.yml
  — phone paste merges lines (proven 28 Dec); after paste, check the
  backtick-continuation lines (`HardLink`, `Junction`) and the `foreach`
  line did not merge with neighbours before committing.
- Commit message suggestion: `ci: allocated-size smoke (non-blocking)`.

## FFI promotion criteria (non-blocking → blocking)

Two separate promotions; do not conflate them.

### A. Existing FFI spike step (`src/ffi`, tick smoke)

Promote (remove `continue-on-error`) when **all** hold:

1. Step green on **2 consecutive** Windows runs (FFI_CI.md rule, unchanged).
2. No `BLOOD_CPU` or pin change between those runs (same toolchain).
3. Log shows `tick=<positive>` from the built exe, not just a green check.

If red: app milestone stands; error log feeds ADR-001 pivot review. Do not
retry-loop the workflow to chase green — fix code, then count runs.

### B. Allocated smoke step (new, Sprint 4)

Promote when **all** hold:

1. Allocated smoke green on **2 consecutive** Windows runs, including the
   sparse + hardlink + junction asserts (not skipped fixtures).
2. `allocated_source` = `"dir-enum-extd"` in CI logs (real FFI path, no
   silent fallback) on both runs.
3. **N4200 parity receipt:** Zefi runs the artifact exe on `D:\Downloads`,
   allocated totals eyeballed against Explorer folder Properties
   (Size on disk) within ~1% — recorded in tracking, numbers quoted.
   CI green alone never promotes; the low-spec real machine is the gate
   (same rule as BLOOD_CPU proof).
4. Linux parity still exact (979 files / 4,686,532,393 B) — FFI path must
   not change logical totals anywhere.
5. Fallback ladder proven at least once: forced logical-only run
   (env flag or non-NTFS path) still scans correctly with
   `allocated_bytes: 0` labelled unknown, exit 0.

After promotion: remove `continue-on-error` from the allocated step in the
same web edit that records the promotion in this doc (date + run numbers +
N4200 receipt). Only then may README/release notes claim allocated sizes.

## Failure diagnostics additions (same web edit, optional)

- Existing diagnostics step already uploads `diag/`; allocated smoke writes
  `diag/allocated-smoke.log`, so failures are captured with no extra YAML.
- Add one line to the diagnostics `env.txt` block if editing anyway:
  `"allocated_source check: see diag/allocated-smoke.log"`. Not required.

## What this lane did not do

No workflow edit, no code change, no run triggered. Snippet is design +
paste-ready text; field names flagged for verification against shipped
Sprint 4 export schema before paste.
