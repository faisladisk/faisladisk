# Sprint 7 CI — MFT helper live: argv-contract smoke (non-blocking → blocking)

**Lane:** Sprint 7 Lane 7 (CI) · **Date:** 29 Dec 2026 · **Blood:** 0.0.25 pinned
**Workflow file NOT edited by this lane** — `.github/workflows/ci.yml` changes go
through Zefi's GitHub web edit only (Muse GitHub App cannot write workflow
files, 403 proven 28 Dec). This doc is the exact snippet + promotion record.

## Context: what Sprint 7 changes

Sprint 6 shipped `--fast` as an honest fallback (stderr notice + Standard
enumeration scan, JSON `scan.mode:"standard"`, `scan.engine:"walk"`) and the
MFT groundwork as spikes (`spikes/mft-helper/` frame codec + strict argv +
ShellExecuteEx shim, `spikes/mft-blood/` parser, `spikes/volume-geometry/`).
Sprint 7 wires the helper **live into the shipping exe**: same binary
re-invoked as `--elevated-helper` (ADR-005, docs/MFT_HELPER.md), parent-created
named pipe, nonce + PID auth, zero commands after connect.

CI's job is therefore **not** to prove a live MFT dump. It cannot:

- The windows-2022 runner token is already elevated and UAC behaviour there
  says nothing about Zefi's PC. A live `--fast` run in CI would either
  silently elevate (proving nothing about the UAC-decline path) or scan the
  runner's whole volume `$MFT` (slow, and totals would be the runner's, not a
  fixture's).
- Raw volume proof, parity vs enumeration, and the bench receipt happen on
  the N4200 (SPRINT6_CI §B), never in CI.

What CI **can** prove, and what this snippet asserts:

1. The shipping exe links the helper FFI surface (kernel32 + shell32 shim)
   with `BLOOD_CPU=x86-64` — build already covers this; smoke proves it runs.
2. **Argv contract:** `--elevated-helper` with missing/malformed args exits
   **2**, prints a named error, and touches neither pipe nor disk. This is
   the security boundary (MFT_HELPER.md §3): a helper pointed at someone
   else's pipe or a malformed nonce/GUID must refuse to start.
3. **No accidental elevation:** bad-args invocations must return promptly
   (timeout-guarded) with no UAC prompt and no hang — a hang here would mean
   argv validation happens after pipe/volume work, which is a defect.
4. `--fast`/`--standard` conflict still exits 2 (regression guard from
   Sprint 6 QA).

## Pre-paste verification (do not skip)

Field/argv names below follow docs/MFT_HELPER.md §3 and the Sprint 6 spike
(`parse_helper_argv`: `--elevated-helper --pipe <name> --volume <guid>
--nonce <hex32> --mode mft`, pipe name bound to nonce hex). Before pasting,
verify against the **shipped Sprint 7 binary** on Linux/VM:

- `--elevated-helper` alone → exit 2 (not 0, not a scan).
- `--elevated-helper --pipe x --volume not-a-guid --nonce zz --mode mft`
  → exit 2.
- Error goes to stderr and names the problem; nothing on stdout that looks
  like scan output.

If integration chose different flag spellings, fix this snippet in the same
commit — do not paste asserts against an unverified contract (SPRINT5_CI
lesson).

## Exact YAML snippet — helper argv-contract smoke (NON-BLOCKING first)

Paste into the Windows job **after** "Smoke test exe" (and after the Sprint 6
allocated smoke if pasted) and **before** "Stage artifact bundle + SHA-256".
If the Sprint 6 MFT-helper **spike** step was pasted, this step **replaces**
it: the helper now lives in the shipping exe, so building
`spikes/mft-helper` separately proves nothing new. Keep the spike in repo as
reference.

Quoting rules learned 28 Dec: every `${{ }}` in a plain scalar is quoted;
PowerShell `-o "path"` never `-o=path`; explicit `exit 0`; no backtick
continuations (phone-paste line-merge risk).

```yaml
      # ---- Sprint 7: MFT helper argv-contract smoke, NON-BLOCKING until
      # ---- promotion criteria in docs/ci/SPRINT7_CI.md are met.
      # ---- Bad helper args must exit 2 fast, no UAC, no pipe/disk touch.
      # ---- Live MFT proof happens on Zefi's PC, never in CI.
      - name: MFT helper argv-contract smoke (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        shell: pwsh
        env:
          BLOOD_CPU: "x86-64"
          HELPER_SMOKE_COMMIT: "${{ github.sha }}"
        run: |
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          $exe = ".\dist\faisladisk.exe"
          if (-not (Test-Path $exe)) { throw "dist/faisladisk.exe missing" }
          New-Item -ItemType Directory -Force diag | Out-Null
          $log = "diag/helper-smoke.log"
          function Invoke-Expect2($label, $argList) {
            $job = Start-Job -ScriptBlock {
              param($e, $a)
              $o = & $e @a 2>&1 | Out-String
              [pscustomobject]@{ Code = $LASTEXITCODE; Out = $o }
            } -ArgumentList (Resolve-Path $exe).Path, $argList
            if (-not (Wait-Job $job -Timeout 30)) {
              Stop-Job $job; Remove-Job $job -Force
              throw "$label hung >30s (argv validation must precede pipe/disk/UAC)"
            }
            $r = Receive-Job $job; Remove-Job $job
            "$label exit=$($r.Code)" | Tee-Object -Append $log | Out-Host
            $r.Out | Tee-Object -Append $log | Out-Host
            if ($r.Code -ne 2) { throw "$label exit $($r.Code), want 2" }
          }
          Invoke-Expect2 "helper-no-args" @("--elevated-helper")
          Invoke-Expect2 "helper-bad-guid" @("--elevated-helper", "--pipe", "x", "--volume", "not-a-guid", "--nonce", "zz", "--mode", "mft")
          Invoke-Expect2 "helper-bad-mode" @("--elevated-helper", "--pipe", "x", "--volume", "00000000-0000-0000-0000-000000000000", "--nonce", "00000000000000000000000000000000", "--mode", "bogus")
          Invoke-Expect2 "fast-standard-conflict" @("scan", ".", "--fast", "--standard")
          "Helper argv smoke OK (commit $env:HELPER_SMOKE_COMMIT)" | Tee-Object -Append $log
          exit 0
```

Notes on the snippet:

- `Start-Job` + 30 s timeout is deliberate: the failure mode being guarded
  against is a helper that blocks on pipe connect or waits on UAC. A plain
  `& $exe ...` would hang the step until the 20-minute job timeout and teach
  us nothing. 30 s is generous for an argv rejection (should be <1 s).
- No **valid** helper invocation is ever run in CI. A well-formed argv would
  try to connect to a pipe that does not exist (best case) or, if the parent
  side is ever wired into the smoke by mistake, elevate and read a real
  volume. Valid-path proof is the N4200 receipt.
- `--fast` itself is **not** run in CI for the reasons above. If integration
  adds a documented no-elevate test hook (e.g. an env var that forces the
  fallback path), a follow-up snippet may assert `--fast --json` on a
  fixture yields `scan.mode:"standard"` + fallback notice with totals equal
  to `--standard`. Until that hook exists and is documented, do not add a
  live `--fast` step.
- `diag/helper-smoke.log` is captured by the existing failure-diagnostics
  upload — no extra YAML. While non-blocking, a red step does not trigger
  `if: failure()` upload; open the step log directly.

## Paste notes (Zefi, web editor)

- Paste via
  https://github.com/faisladisk/faisladisk/edit/main/.github/workflows/ci.yml
  — phone paste merges lines (proven 28 Dec). After paste, check the long
  `Invoke-Expect2 "helper-bad-guid"` line and the `throw` lines did not merge
  with neighbours. The snippet avoids backtick continuations for this reason.
- Sync local `ci.yml` from GitHub first if it has drifted (local copy may lag
  the web-edited one; SPRINT6_CI snippets may or may not be pasted yet — this
  step is independent of them and replaces only the Sprint 6 MFT **spike**
  step if present).
- Commit message suggestion:
  `ci: MFT helper argv-contract smoke non-blocking (Sprint 7)`.

## Promotion criteria

Three separate gates; do not conflate them.

### A. Helper argv smoke → BLOCKING in CI

1. Step green on **2 consecutive** Windows runs, same Blood pin +
   `BLOOD_CPU=x86-64`, log shows all four cases exit 2 promptly.
2. Pre-paste argv verification (above) recorded — contract asserted is the
   contract shipped.
3. Promotion edit: delete `continue-on-error: true` and the
   `(non-blocking)` suffix, same commit updates this doc. Demotion afterwards
   only via a recorded decision here with date + reason — never silently to
   make a run green (same rule as allocated smoke, SPRINT6_CI §C).

### B. MFT fast scan shipping (unchanged from SPRINT6_CI §B)

CI green here does **not** ship the fast scan. Still required, on Zefi's PC:

1. **Parity vs enumeration walk**, same drive/mode: count within 0.1%,
   allocated within 0.05% with categorised differences, top-20 folders match
   apart from near-ties; receipts committed, losses published.
2. **N4200 receipt:** hash-verified artifact, admin `--fast` full-drive scan
   + `bench`, vs enumeration baseline 2.327 s / 33,216 items (Downloads).
   No "fastest" claim until parity passes cold + warm vs WizTree/WinDirStat
   same-mode.
3. **Fallback proven:** UAC declined, non-admin, and non-NTFS path all fall
   back to enumeration walk, labelled (`scan.mode`/`scan.engine` honest),
   exit 0, no UAC-disable suggestion ever.
4. Safety invariants: helper zero commands after connect, nonce + PID auth,
   per-user pipe DACL (not NULL security_attrs), exe path via
   `GetModuleFileNameW` (not argv[0]), read-only symbol audit, junction/cloud
   placeholders never opened.

### C. Allocated smoke stays blocking

Unchanged from SPRINT6_CI. The helper work must not regress
`allocated_source: "dir-enum-extd"` on the Standard path; if the allocated
smoke goes red during Sprint 7, fix code — do not demote either step.

## What this lane did not do

No workflow edit, no code change, no run triggered. Snippet is paste-ready
text; argv spellings follow docs/MFT_HELPER.md §3 + Sprint 6 spike and must
be verified against the shipped Sprint 7 binary before paste (see pre-paste
verification). Live `--fast` deliberately excluded from CI.
