# Q5+Q6 — Build/test commands (Windows CI)

Blood 0.0.25 help verified locally 28 Dec 2026:
`blood build [ENTRY] [-o OUT] [--dev|--release] [--target TRIPLE]`,
`blood test [TARGET...] [--dev|--release]`, `blood check [PATH|SYM...]`.
Entry comes from `app/package.blood` (`faisladisk.main`) — commands MUST
run with working directory `app/` (repo root has no package; current
ci.yml line 145 `blood build faisladisk.main -o dist/faisladisk.exe`
from root will fail). `-o` accepts `-o=path` (verified) and `-o path`
(spike report). `--release` explicit (default profile unconfirmed).
Local proof: `BLOOD_CPU=x86-64 blood build --release -o=/tmp/bin` in
`app/` → 412,992 B, `--version` ok. `blood test` 38/38 on Linux.

## PowerShell snippet (windows-2022, after Blood install step)

```powershell
$env:BLOOD_CPU = "x86-64"   # no AVX2 — N4200-safe, never remove
Set-Location app
blood check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
blood test
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
New-Item -ItemType Directory -Force ..\dist | Out-Null
blood build --release -o=..\dist\faisladisk.exe
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Set-Location ..
Get-Item dist\faisladisk.exe | Select-Object Name, Length
.\dist\faisladisk.exe --version
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$smoke = Join-Path $env:RUNNER_TEMP "fd-smoke"
New-Item -ItemType Directory -Force $smoke | Out-Null
Set-Content (Join-Path $smoke "a.txt") ("x" * 5000)
.\dist\faisladisk.exe scan $smoke --top 5
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
.\dist\faisladisk.exe scan $smoke --top 5 --lang ur
```

In YAML use `working-directory: app` for check/test/build steps and
adjust `-o=..\dist\faisladisk.exe`; smoke steps run from repo root.
`blood` must be on PATH from install step (Q3 lane) or use full path.

## Uncertainties (first gated run proves/disproves)

- Q6: `blood test` on Windows unproven — may need Clang/lld-link for
  native test engine; fallback `--engine vm` exists in help if native
  linking fails (pure tests only; walker Fs tests may not run on VM).
- Whether `BLOOD_CPU` env is honoured by Windows build (documented
  upstream; N4200 run is the real proof — AVX2 crash = env ignored).
- `-o` to non-existent directory: we pre-create `dist\` to be safe.
- Path separators in scan output on Windows (`/` joining in walker)
  cosmetic; exit codes are the smoke criterion.
- Test duration/timeout on runner unknown; `--timeout` flag available.
