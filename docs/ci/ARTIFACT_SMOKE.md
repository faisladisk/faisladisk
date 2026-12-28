# FaislaDisk Windows CI — Artifact, Smoke Test & N4200 Handoff (Lane 5/6)

Design only — nothing here is proven on a Windows runner yet. This replaces
the last two gated steps of the `windows` job in `.github/workflows/ci.yml`
(currently: a bare `--version` smoke step and an exe-only artifact upload).
Assumptions from the other lanes: build step leaves `dist/faisladisk.exe`,
`BLOOD_CPU=x86-64` is set job-wide, steps stay gated behind
`vars.BLOOD_CI_ENABLED == 'true'`, runner is pinned `windows-2022`.

CLI contract used below (verified in `app/main.blood`, Sprint 2):
`--version` prints `faisladisk 0.1.0-alpha` exit 0; `scan <path> --json`
emits `"schema": "faisladisk.export/1"`; `scan` with no path and scan of a
nonexistent path exit 2.

## Design decisions

1. **Smoke before upload.** A broken exe must never become the artifact
   Zefi downloads. Order: smoke → stage + hash → upload. If smoke fails,
   only the diagnostics artifact is uploaded (see 4).
2. **Artifact = portable bundle, not bare exe** (per `packaging/PACKAGING.md`):
   `faisladisk.exe` + `README.md` + `LICENSE` + `SHA256SUMS.txt` +
   `BUILD-INFO.txt`, flat in one folder. `actions/upload-artifact` zips it
   automatically — do not pre-zip. Locales are embedded in the binary
   (Sprint 2 i18n module), so no `locales/` folder yet; add it here if
   that ever changes.
3. **Hash inside the artifact.** `SHA256SUMS.txt` uses the standard
   `<sha256>  <filename>` format (lowercase hex, two spaces) so Zefi can
   verify on the N4200 with `Get-FileHash` before first run — the
   SmartScreen click-through is only justified after the hash matches
   (PACKAGING.md unsigned-reality rules). Hash covers the exe; README/
   LICENSE hashes are included too so tampering with docs is visible.
4. **Failure diagnostics always captured.** Smoke output is tee'd to
   `smoke.log` whether it passes or not. On any failure in the gated
   steps, a separate `faisladisk-windows-diagnostics-<sha>` artifact
   (7-day retention) carries `smoke.log`, toolchain versions, env
   (`BLOOD_VERSION`, `BLOOD_CPU`), and exe size/hash if it exists. This
   is the evidence for Q3–Q6 debugging instead of screenshot archaeology.
5. **Step summary.** Hash, exe size, Blood version and `BLOOD_CPU` go to
   `$GITHUB_STEP_SUMMARY` so the run page itself is the receipt Zefi
   compares against on the N4200.
6. **Retention 14 days** for the build artifact (matches current ci.yml
   and GITHUB_SETUP Step 7); it is a CI artifact, not a release — public
   releases go through `release.yml` with its own ZIP + `.sha256`.
7. **No AVX2 check on the runner** — the runner CPU has AVX2, so a
   wrongly-tuned exe would still pass smoke there. The only real proof
   is the N4200 run (checklist below); the guard on CI side is asserting
   `BLOOD_CPU=x86-64` in the smoke step so the env var can never
   silently disappear.

## Exact YAML — replace the last two gated steps in ci.yml

```yaml
      - name: Smoke test exe (version, help, scan, error codes)
        if: vars.BLOOD_CI_ENABLED == 'true'
        shell: pwsh
        run: |
          # Native exe exit codes must not throw; we assert them manually.
          $PSNativeCommandUseErrorActionPreference = $false
          $ErrorActionPreference = "Stop"
          if ($env:BLOOD_CPU -ne "x86-64") {
            throw "BLOOD_CPU='$env:BLOOD_CPU' — must be x86-64 (N4200 has no AVX2)"
          }
          $exe = ".\dist\faisladisk.exe"
          if (-not (Test-Path $exe)) { throw "dist/faisladisk.exe missing" }
          New-Item -ItemType Directory -Force diag | Out-Null

          function Invoke-Smoke([string[]]$CliArgs) {
            $out = & $exe @CliArgs 2>&1 | Out-String
            $code = $LASTEXITCODE
            "faisladisk $($CliArgs -join ' ')  -> exit $code" |
              Tee-Object -Append diag/smoke.log
            $out | Tee-Object -Append diag/smoke.log | Out-Host
            return @{ Code = $code; Out = $out }
          }

          $v = Invoke-Smoke @("--version")
          if ($v.Code -ne 0 -or $v.Out -notmatch "faisladisk \d+\.\d+\.\d+") {
            throw "--version failed (exit $($v.Code)): $($v.Out)"
          }
          $h = Invoke-Smoke @("--help")
          if ($h.Code -ne 0) { throw "--help exit $($h.Code)" }

          # Known tiny tree: 2 files, exact byte counts known.
          $tree = Join-Path $env:RUNNER_TEMP "smoke-tree"
          New-Item -ItemType Directory -Force "$tree\sub" | Out-Null
          [IO.File]::WriteAllBytes("$tree\a.bin", (New-Object byte[] 4096))
          [IO.File]::WriteAllBytes("$tree\sub\b.txt", (New-Object byte[] 128))
          $s = Invoke-Smoke @("scan", $tree, "--json")
          if ($s.Code -ne 0) { throw "scan exit $($s.Code)" }
          $doc = $s.Out | ConvertFrom-Json
          if ($doc.schema -ne "faisladisk.export/1") {
            throw "unexpected export schema: $($doc.schema)"
          }
          $u = Invoke-Smoke @("scan", $tree, "--lang", "ur")
          if ($u.Code -ne 0) { throw "scan --lang ur exit $($u.Code)" }

          # Error contract: no path and missing path are exit 2, never a crash.
          $e1 = Invoke-Smoke @("scan")
          if ($e1.Code -ne 2) { throw "scan-no-path exit $($e1.Code), want 2" }
          $e2 = Invoke-Smoke @("scan", "$tree\does-not-exist")
          if ($e2.Code -ne 2) { throw "scan-missing exit $($e2.Code), want 2" }
          "Smoke OK" | Tee-Object -Append diag/smoke.log

      - name: Stage artifact bundle + SHA-256
        if: vars.BLOOD_CI_ENABLED == 'true'
        shell: pwsh
        run: |
          $ErrorActionPreference = "Stop"
          $stage = "dist-artifact"
          New-Item -ItemType Directory -Force $stage | Out-Null
          Copy-Item dist/faisladisk.exe, README.md, LICENSE $stage
          @(
            "FaislaDisk CI build (not a public release)"
            "commit: ${{ github.sha }}"
            "run: ${{ github.server_url }}/${{ github.repository }}/actions/runs/${{ github.run_id }}"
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
          $exe = Get-Item "$stage/faisladisk.exe"
          $hash = (Get-FileHash $exe.FullName -Algorithm SHA256).Hash.ToLower()
          @(
            "## FaislaDisk Windows CI artifact"
            ""
            "| | |"
            "|---|---|"
            "| exe size | $($exe.Length) bytes |"
            "| exe SHA-256 | ``$hash`` |"
            "| Blood | $env:BLOOD_VERSION |"
            "| BLOOD_CPU | $env:BLOOD_CPU |"
          ) | Out-File $env:GITHUB_STEP_SUMMARY -Append -Encoding utf8
          Get-Content "$stage/SHA256SUMS.txt"

      - name: Upload build artifact
        if: vars.BLOOD_CI_ENABLED == 'true'
        uses: actions/upload-artifact@v4
        with:
          name: faisladisk-windows-x64-${{ github.sha }}
          path: dist-artifact/
          if-no-files-found: error
          retention-days: 14

      - name: Collect failure diagnostics
        if: failure() && vars.BLOOD_CI_ENABLED == 'true'
        shell: pwsh
        run: |
          $ErrorActionPreference = "Continue"
          New-Item -ItemType Directory -Force diag | Out-Null
          @(
            "BLOOD_VERSION=$env:BLOOD_VERSION"
            "BLOOD_CPU=$env:BLOOD_CPU"
            "commit=${{ github.sha }}"
          ) | Out-File diag/env.txt -Encoding utf8
          blood --version *>> diag/env.txt
          clang --version *>> diag/env.txt
          if (Test-Path dist/faisladisk.exe) {
            Get-Item dist/faisladisk.exe |
              Select-Object Name, Length | Out-String >> diag/env.txt
            (Get-FileHash dist/faisladisk.exe -Algorithm SHA256).Hash >>
              diag/env.txt
          } else {
            "dist/faisladisk.exe: MISSING" >> diag/env.txt
          }
          Get-ChildItem -Recurse dist, blood-root -ErrorAction SilentlyContinue |
            Select-Object FullName, Length | Out-String >> diag/files.txt
          exit 0

      - name: Upload failure diagnostics
        if: failure() && vars.BLOOD_CI_ENABLED == 'true'
        uses: actions/upload-artifact@v4
        with:
          name: faisladisk-windows-diagnostics-${{ github.sha }}
          path: diag/
          if-no-files-found: ignore
          retention-days: 7
```

Notes for whoever merges this into ci.yml (parent lane):

- Also add `timeout-minutes: 20` to the `windows` job so a hung exe
  fails fast instead of eating the 6-hour default.
- `diag/` and `dist-artifact/` must stay out of git (`.gitignore`
  already covers `dist/`-style outputs — verify, extend if needed).
- If the build lane lands the exe somewhere other than
  `dist/faisladisk.exe`, change it in exactly three places above
  (smoke `$exe`, stage `Copy-Item`, diagnostics `Test-Path`).

## Failure → meaning (extends GITHUB_SETUP Step 7)

| Symptom | Likely cause |
|---|---|
| Smoke: `BLOOD_CPU=''` throw | env var dropped from workflow — release-blocking, fix before anything else |
| `--version` exit ≠ 0 / no output | entry module or runtime init broken on Windows (Q5) |
| `scan --json` parse/schema fail | export path broken on Windows paths (backslash handling) |
| `scan` no-path exit ≠ 2 | CLI error contract regressed |
| Smoke green, artifact missing | staging path wrong — check `dist-artifact/` listing in log |
| Everything green on runner, crash on N4200 | AVX2 tuning leaked in despite env (Q5 proof point) — see below |

## N4200 handoff checklist (Zefi, ~5 minutes)

1. Actions run page → **Artifacts** → `faisladisk-windows-x64-<sha>`
   download, extract. Sirf apne repo ka artifact — kahin aur se exe nahi.
2. Hash verify pehle, run baad mein (PowerShell, extracted folder mein):
   ```powershell
   Get-FileHash .\faisladisk.exe -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt   # dono hash bilkul same honay chahiye
   ```
   Match na ho to **mat chalao**, screenshot Winsa ko bhejo.
3. `.\faisladisk.exe --version` — SmartScreen aaye to pehle confirm karo
   file isi run se hai + hash match hai, phir **More info → Run anyway**.
   SmartScreen/Defender/UAC kabhi disable nahi karna.
4. Chhota scan: `.\faisladisk.exe scan $env:USERPROFILE\Documents --top 5`
   aur Roman Urdu: `.\faisladisk.exe scan $env:USERPROFILE\Documents --lang ur`
   — seedha poori C: drive nahi, pehle chhota folder.
5. Report template (Winsa ko yehi bhejo):
   - Version output: …
   - Scan chala / crash hua; agar crash to exact error + screenshot
     (foran band / `0xc000001d` / "illegal instruction" = AVX2 leak, Q5 fail)
   - Scan time (output mein `elapsed_ms` hai) + folder size
   - SmartScreen aaya ya nahi; Defender ne kuch kaha ya nahi

Pass = version + dono scans bina crash ke, hash match ke saath. Yehi
Sprint gate ka N4200 proof hai; is ke baghair "Windows build works"
claim nahi hoga, chahe CI kitna hi green ho.
