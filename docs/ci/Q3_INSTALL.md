# Q3 — Blood install on windows-2022 (verified 28 Dec 2026)

## Verdict

Use upstream `install.ps1` from the **pinned v0.0.25 tag** in online mode
with `-ExpectedSha256` set to our pinned hash. Do **not** plain-unzip the
release ZIP: the installer verifies SHA-256 fail-closed before extraction,
smoke-runs `bin\blood.exe --version` in staging, and sets up the
`share\blood\std-store.current` layout the compiler expects. Plain unzip
skips all of that and risks a broken std-store layout.

Facts verified from the v0.0.25 script itself
(https://raw.githubusercontent.com/anomalyco/blood/v0.0.25/tools/install/install.ps1):

- `#Requires -Version 5.1` — runs in Windows PowerShell 5.1 and pwsh 7;
  no PowerShell 7 requirement.
- Parameters: `-Version`, `-Repo`, `-Arch`, `-ArchivePath`,
  `-ChecksumsPath`, `-ArchiveUrl`, `-ChecksumsUrl`, `-ExpectedSha256`,
  `-InstallRoot`, `-NoPathUpdate`, `-SkipDoctor`, `-EnvRegistrySubKey`.
- Default install root: `%LOCALAPPDATA%\Programs\Blood`; executable lands
  at `<InstallRoot>\bin\blood.exe`.
- `-ExpectedSha256` is checked against the release `SHA256SUMS.txt`
  **before download** and against the archive before extraction
  (fail-closed) — this is exactly our pinning discipline.
- Without `-NoPathUpdate` it edits HKCU user PATH; in CI always pass
  `-NoPathUpdate` and use `$GITHUB_PATH` instead.
- `-SkipDoctor` skips its non-blocking clang/lld-link/SDK doctor check
  (our probe step already covers this; keep logs clean). Doctor is
  non-blocking either way, so omitting it is also safe.
- Offline/CI example is in the script header:
  `-ArchivePath ... -ChecksumsPath ... -InstallRoot C:\tmp\blood-test -NoPathUpdate`.
- A real-world run of the same flags on v0.0.22 under PowerShell 5.1
  exited 0 with `blood-root\bin\blood.exe --version` working:
  https://github.com/anomalyco/blood/issues/4301
- Release asset + hash match our pin:
  https://github.com/anomalyco/blood/releases/tag/v0.0.25
  (`blood-0.0.25-windows-x86_64.zip`, SHA-256
  `5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914`,
  same as `toolchain/PINNED.md`).

## Ready-to-paste ci.yml step (replaces the draft install step)

```yaml
      - name: Install pinned Blood 0.0.25
        if: vars.BLOOD_CI_ENABLED == 'true'
        shell: pwsh
        env:
          BLOOD_SHA256: "5a1b0c39c73243f5371d05e60f9f9880255f1d8e3b5069a86c4c77f4bf81b914"
        run: |
          $ErrorActionPreference = "Stop"
          $root = Join-Path $env:RUNNER_TEMP "blood-root"
          Invoke-WebRequest "https://raw.githubusercontent.com/anomalyco/blood/v$env:BLOOD_VERSION/tools/install/install.ps1" -OutFile install-blood.ps1
          powershell -NoProfile -ExecutionPolicy Bypass -File install-blood.ps1 `
            -Version $env:BLOOD_VERSION `
            -ExpectedSha256 $env:BLOOD_SHA256 `
            -InstallRoot $root -NoPathUpdate -SkipDoctor
          if ($LASTEXITCODE -ne 0) { throw "install.ps1 failed: $LASTEXITCODE" }
          $blood = Join-Path $root "bin\blood.exe"
          if (-not (Test-Path $blood)) { throw "blood.exe not at $blood" }
          & $blood --version
          (Join-Path $root "bin") | Out-File -FilePath $env:GITHUB_PATH -Append -Encoding utf8
```

Notes: `powershell` (5.1) is used deliberately — proven path, and the
script requires only 5.1. `blood --version` in later steps works via
`GITHUB_PATH`; in the same step use the full path (PATH update applies
to subsequent steps only).

## Fallback A — offline archive mode (if online mode misbehaves)

Download zip + SHA256SUMS ourselves, verify pinned hash explicitly,
then hand both to the installer:

```powershell
$ver = $env:BLOOD_VERSION
$zip = "blood-$ver-windows-x86_64.zip"
$base = "https://github.com/anomalyco/blood/releases/download/v$ver"
Invoke-WebRequest "$base/$zip" -OutFile $zip
Invoke-WebRequest "$base/SHA256SUMS.txt" -OutFile SHA256SUMS.txt
$actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $env:BLOOD_SHA256) { throw "SHA-256 mismatch: $actual" }
powershell -NoProfile -ExecutionPolicy Bypass -File install-blood.ps1 `
  -ArchivePath $zip -ChecksumsPath SHA256SUMS.txt `
  -ExpectedSha256 $env:BLOOD_SHA256 `
  -InstallRoot $root -NoPathUpdate -SkipDoctor
```

## Fallback B — plain unzip (last resort only)

`Expand-Archive $zip -DestinationPath $root`, then expect
`$root\bin\blood.exe`. Not recommended: no staged smoke check, and the
`share\blood\std-store.current` switch the installer performs may be
missing, so `blood build` can fail finding std. Only use to diagnose
whether install.ps1 itself is the blocker.

## Failure reading

- `SHA-256 mismatch ... expected manifest digest` → upstream re-cut the
  release or our pin is stale; stop, do not update hash blindly.
- Parameter error → script at tag differs from this doc; re-read header.
- `blood.exe not at ...` → layout changed; list `$root` recursively in
  the log before changing paths.
