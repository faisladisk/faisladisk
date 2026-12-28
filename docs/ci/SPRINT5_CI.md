# Sprint 5 CI — Windows-only `app-win` build path (non-blocking → promotion)

**Lane:** Sprint 5 Lane 4 (CI design) · **Date:** 29 Dec 2026 · **Blood:** 0.0.25 pinned
**Workflow file NOT edited by this lane** — `.github/workflows/ci.yml` changes go
through Zefi's GitHub web edit only (Muse GitHub App cannot write workflow
files, 403 proven 28 Dec). This doc is the exact snippet + promotion rules.

## Why `app-win` exists

Sprint 4 integration proved the blocker: adding the kernel32 `ffi:` block to
`app/package.blood` breaks the Linux native link (`undefined symbol:
GetTickCount64`, reproduced from spikes/ffi-enum). Blood 0.0.25
`package.blood` has no target-conditional FFI. So the Windows FFI build gets
its own package directory:

- `app/` — unchanged, no `ffi:` block, builds on Linux + Windows, stays the
  shipping exe until promotion. Logical totals, parity, verdicts live here.
- `app-win/` — Windows-only twin: same modules plus FFI enumeration
  (`GetFileInformationByHandleEx`, `FileIdExtdDirectoryInfo=0x13`, parser from
  `spikes/ffi-enum`, 10/10 Linux tests) and a `package.blood` carrying the
  kernel32 `ffi:` block. It is **never built on Linux** — CI builds it only in
  the Windows job, non-blocking first.

Duplication is deliberate and temporary: it is the price of no conditional
FFI in Blood 0.0.25. If upstream adds target-conditional FFI, `app-win/`
collapses back into `app/` and this doc is retired. Until then, any logic
change lands in `app/` first and is mirrored to `app-win/` in the same commit
— CI parity asserts below exist to catch drift.

## Exact YAML snippet

Paste into the Windows job **after** the existing FFI spike step and **before**
"Stage artifact bundle + SHA-256". Quoting rules learned 28 Dec: every
`${{ }}` in a plain scalar is quoted; PowerShell `-o "path"` never `-o=path`;
explicit `exit 0` after intentional non-zero tests. Snippet follows all three.

```yaml
      # ---- Sprint 5: Windows-only app-win (FFI enumeration), NON-BLOCKING
      # ---- until promotion criteria in docs/ci/SPRINT5_CI.md are met.
      # ---- app/ remains the shipping exe; app-win artifact is separate.
      - name: Build app-win FFI exe (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        shell: pwsh
        working-directory: app-win
        env:
          BLOOD_CPU: "x86-64"
          APP_WIN_COMMIT: "${{ github.sha }}"
        run: |
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          if ($env:BLOOD_CPU -ne "x86-64") { throw "BLOOD_CPU must be x86-64" }
          New-Item -ItemType Directory -Force ..\dist-win | Out-Null
          blood check
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          blood test
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          blood build --release -o "..\dist-win\faisladisk.exe"
          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
          Get-Item ..\dist-win\faisladisk.exe | Select-Object Name, Length
          "app-win build OK (commit $env:APP_WIN_COMMIT)" | Out-Host
          exit 0

      - name: Smoke app-win allocated + parity (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        shell: pwsh
        env:
          BLOOD_CPU: "x86-64"
          APP_WIN_COMMIT: "${{ github.sha }}"
        run: |
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          $exeWin = ".\dist-win\faisladisk.exe"
          $exeApp = ".\dist\faisladisk.exe"
          if (-not (Test-Path $exeWin)) { throw "dist-win/faisladisk.exe missing" }
          if (-not (Test-Path $exeApp)) { throw "dist/faisladisk.exe missing" }
          New-Item -ItemType Directory -Force diag | Out-Null
          $tree = Join-Path $env:RUNNER_TEMP "appwin-tree"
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
          $outWin = & $exeWin scan $tree --json --top 50 2>&1 | Out-String
          $codeWin = $LASTEXITCODE
          $outWin | Tee-Object diag/appwin-smoke.log | Out-Host
          if ($codeWin -ne 0) { throw "app-win scan exit $codeWin" }
          $docWin = $outWin | ConvertFrom-Json
          if ($docWin.schema -ne "faisladisk.export/1") {
            throw "unexpected export schema: $($docWin.schema)"
          }
          if ($docWin.scan.allocated_source -ne "dir-enum-extd") {
            throw "allocated_source '$($docWin.scan.allocated_source)', want dir-enum-extd (silent fallback = fail)"
          }
          $outApp = & $exeApp scan $tree --json --top 50 2>&1 | Out-String
          if ($LASTEXITCODE -ne 0) { throw "app scan exit $LASTEXITCODE" }
          $docApp = $outApp | ConvertFrom-Json
          if ($docWin.scan.files -ne $docApp.scan.files) {
            throw "parity files win=$($docWin.scan.files) app=$($docApp.scan.files)"
          }
          if ($docWin.scan.unique_bytes -ne $docApp.scan.unique_bytes) {
            throw "parity unique_bytes win=$($docWin.scan.unique_bytes) app=$($docApp.scan.unique_bytes)"
          }
          $rows = @{}
          foreach ($r in $docWin.rows) { $rows[[IO.Path]::GetFileName($r.path)] = $r }
          $sp = $rows["sparse.bin"]
          if ($null -eq $sp) { throw "sparse.bin row missing" }
          if ($sp.allocated_bytes -ge 4194304) {
            throw "sparse allocated $($sp.allocated_bytes), want < 4 MiB"
          }
          $pl = $rows["plain.bin"]
          if ($pl.allocated_bytes -lt 4096) {
            throw "plain allocated $($pl.allocated_bytes), want >= 4096"
          }
          $v = & $exeWin --version 2>&1 | Out-String
          if ($LASTEXITCODE -ne 0 -or $v -notmatch "faisladisk \d+\.\d+\.\d+") {
            throw "app-win --version failed: $v"
          }
          $e = & $exeWin scan 2>&1 | Out-String
          if ($LASTEXITCODE -ne 2) { throw "app-win scan-no-path exit $LASTEXITCODE, want 2" }
          "app-win smoke OK (commit $env:APP_WIN_COMMIT)" |
            Tee-Object -Append diag/appwin-smoke.log
          exit 0

      - name: Stage app-win artifact bundle (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        shell: pwsh
        env:
          APP_WIN_COMMIT: "${{ github.sha }}"
        run: |
          $ErrorActionPreference = "Stop"
          $stage = "dist-win-artifact"
          New-Item -ItemType Directory -Force $stage | Out-Null
          Copy-Item dist-win/faisladisk.exe, README.md, LICENSE $stage
          @(
            "FaislaDisk app-win CI build (FFI enumeration, NOT a public release)"
            "commit: $env:APP_WIN_COMMIT"
            "blood: $env:BLOOD_VERSION"
            "BLOOD_CPU: $env:BLOOD_CPU"
            "runner: windows-2022"
          ) | Set-Content "$stage/BUILD-INFO.txt" -Encoding utf8
          Push-Location $stage
          Get-ChildItem faisladisk.exe, README.md, LICENSE |
            ForEach-Object {
              "{0}  {1}" -f (Get-FileHash $_.Name -Algorithm SHA256).Hash.ToLower(), $_.Name
            } | Set-Content SHA256SUMS.txt -Encoding ascii
          Pop-Location
          Get-Content "$stage/SHA256SUMS.txt"
          exit 0

      - name: Upload app-win artifact (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        uses: actions/upload-artifact@v4
        with:
          name: "faisladisk-windows-x64-appwin-${{ github.sha }}"
          path: dist-win-artifact/
          if-no-files-found: warn
          retention-days: 14
```

Notes for whoever pastes (Zefi, web editor):

- Paste via
  https://github.com/faisladisk/faisladisk/edit/main/.github/workflows/ci.yml
  — phone paste merges lines (proven 28 Dec). After paste, check the long
  `HardLink` / `Junction` lines and every `throw` line did not merge with
  neighbours before committing. This snippet deliberately avoids backtick
  continuations to reduce merge risk.
- Field names `scan.allocated_source`, `scan.files`, `scan.unique_bytes`,
  `rows[].allocated_bytes` must match shipped `app-win/export.blood` JSON —
  **verify before paste, adjust names, do not paste blind.** Sprint 4 shipped
  `scan.allocated_source` + `scan.unique_allocated_bytes` in `app/`; if
  `files`/`unique_bytes` sit at a different level, fix the two parity lines.
- Commit message suggestion: `ci: app-win FFI build + smoke (non-blocking)`.
- The main artifact (`faisladisk-windows-x64-<sha>`) is untouched: still built
  from `app/`. The app-win artifact name carries `-appwin-` so the two can
  never be confused on the run page or on Zefi's PC.

## Promotion: non-blocking → shipping exe

Promote only when **all** hold — same discipline as SPRINT4_CI.md, applied to
the whole `app-win` path:

1. **2 consecutive** Windows runs green on all three app-win steps (build,
   smoke, artifact), same Blood pin + `BLOOD_CPU=x86-64`, no skipped fixtures.
   Log must show `allocated_source` = `dir-enum-extd` both times — silent
   fallback to logical-only is a fail, not a pass.
2. **Parity unmoved:** app-win vs app logical totals identical in CI smoke
   (files + unique_bytes) and Linux parity still exact
   (979 files / 4,686,532,393 B). FFI changes allocated, never logical.
3. **N4200 receipt:** Zefi downloads the `-appwin-` artifact, hash-verifies,
   runs `doctor` + `bench D:\Downloads` + `scan D:\Downloads --lang ur`.
   Allocated total eyeballed vs Explorer Properties "Size on disk" within
   ~1%; bench median vs Sprint 4 baseline **20.839 s / 33,229 items /
   1,594 items/s** recorded with real numbers, win or lose. No AVX2 crash.
   CI green alone never promotes.
4. **Fallback proven once:** forced logical-only run (non-NTFS path or env
   flag if implemented) still scans, `allocated_source` labelled unknown,
   exit 0. Junction/cloud placeholders never opened (smoke junction assert).
5. FFI spike step (`src/ffi`) and allocated smoke (SPRINT4_CI.md) promotion
   tracks are **separate** — app-win promotion does not auto-promote them,
   and vice versa. Record each decision with date + run numbers.

### Promotion edit (one web edit, after criteria met)

1. Remove `continue-on-error: true` from the three app-win steps.
2. Point the shipping artifact at app-win: in "Stage artifact bundle", copy
   `dist-win/faisladisk.exe` instead of `dist/faisladisk.exe` (keep the
   `app/` build + smoke as the parity reference, or drop it in a later
   sprint once app-win is boring). Keep artifact name
   `faisladisk-windows-x64-<sha>` for the shipping bundle; the `-appwin-`
   artifact can then be deleted from the workflow.
3. Update this doc + README in the same commit: promotion date, run numbers,
   N4200 receipt. Only after this may README/release notes claim allocated
   sizes or FFI enumeration speed.

If app-win stays red: shipping exe from `app/` is unaffected (that is the
point of non-blocking). Error log feeds ADR-001 pivot review; do not
retry-loop the workflow — fix code, then count runs from zero.

## Diagnostics

Existing failure-diagnostics upload already grabs `diag/`; app-win smoke
writes `diag/appwin-smoke.log`, so failures are captured with no extra YAML.
Note: `continue-on-error` step failures do **not** trigger `if: failure()`
diagnostics — open the step log on the run page to see app-win reds. That is
expected during the non-blocking phase; promotion removes the blind spot.

## What this lane did not do

No workflow edit, no `app-win/` code, no run triggered. Snippet is
paste-ready text; JSON field names flagged for verification against the
shipped app-win export schema before paste.
