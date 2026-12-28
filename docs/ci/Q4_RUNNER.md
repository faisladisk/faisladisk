# Q4 — windows-2022 runner toolchain: does it satisfy Blood?

**Verdict: YES, preinstalled. No LLVM install step needed.** Only a PATH
ensure + version assert step is recommended (below), because the image
installs LLVM via Chocolatey and PATH presence is not documented as
guaranteed. Keep `runs-on: windows-2022` pinned.

Checked 2026-12-28 against the official `actions/runner-images`
Windows2022 readme, image version **20261101.353.1** (the readme is
regenerated per image release; versions below drift upward over time —
re-check if a build breaks):

| Blood need | Runner image | Satisfied? |
|---|---|---|
| Clang 16+ | **LLVM 20.1.8** (Language and Runtime section) | ✅ 20.1.8 ≥ 16 |
| `lld-link.exe` | Ships in the same LLVM install (`C:\Program Files\LLVM\bin\lld-link.exe`); not listed separately in the readme | ✅ expected — assert in probe (below) |
| MSVC C++ Build Tools | **Visual Studio Enterprise 2022 17.14.37827.9** at `C:\Program Files\Microsoft Visual Studio\2022\Enterprise`, incl. `Microsoft.VisualStudio.Component.VC.Tools.x86.x64` | ✅ |
| Windows SDK | VS components `Windows10SDK`, `Windows10SDK.19041`, `Windows11SDK.22621`, `Windows11SDK.26100` | ✅ |
| Chocolatey (fallback installer) | Chocolatey 2.7.5 | ✅ if ever needed |
| VSWhere (locate VS/MSVC) | VSWhere 3.1.7 | ✅ |

Caveats, honestly:

- The readme lists "LLVM 20.1.8" but does not promise `clang`/`lld-link`
  are on `PATH` for workflow steps. The image build installs LLVM via
  `choco install llvm` on x64, which normally registers
  `C:\Program Files\LLVM\bin`. Our CI run #1 probe step already ran
  `clang --version` + `Get-Command lld-link` with
  `ErrorActionPreference=Continue`, so a green run does **not** prove
  they resolved — check that run's probe log, and use the asserting
  snippet below from now on so a missing tool fails loudly.
- MSVC headers/libs are **not** on the default PATH/INCLUDE/LIB of a
  plain pwsh step (that needs a VS developer environment). If Blood's
  build only shells out to `clang` + `lld-link` and finds the SDK
  itself, no dev-env step is needed. If linking fails with missing
  `kernel32.lib`/UCRT or missing headers, add a dev-env step before the
  build (e.g. `ilammy/msvc-dev-cmd@v1` with `arch: x64`, or invoke
  `VsDevCmd.bat` from the VS path above). Decide from the first gated
  build log, not preemptively.
- Image versions drift: LLVM was 20.1.8 across image versions
  20260824–20261207 in search results. Pinning `windows-2022` pins the
  OS/VS generation, not exact tool patch versions — the version assert
  below is the guard.

## Exact snippet for ci.yml (replace/augment the probe step)

```yaml
      - name: Toolchain probe + assert (Q4)
        shell: pwsh
        run: |
          $ErrorActionPreference = "Stop"
          # LLVM is preinstalled (20.1.8 on image 20261101.353.1) via
          # Chocolatey; PATH registration is not documented, so ensure it.
          $llvmBin = "C:\Program Files\LLVM\bin"
          if (Test-Path $llvmBin) { $llvmBin | Out-File $env:GITHUB_PATH -Append; $env:Path = "$llvmBin;$env:Path" }
          clang --version
          lld-link --version
          $clangVer = (clang --version | Select-Object -First 1)
          if ($clangVer -notmatch 'version (\d+)\.' -or [int]$Matches[1] -lt 16) {
            throw "Clang 16+ required by Blood, found: $clangVer"
          }
          Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\Include" |
            Select-Object -ExpandProperty Name
          & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" `
            -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 `
            -property installationPath
          "BLOOD_CPU=$env:BLOOD_CPU (must stay x86-64 for N4200)"
```

Fallback only if the assert ever fails on a future image (do not add
preemptively — it costs minutes and a second LLVM can shadow the
preinstalled one):

```yaml
      - name: Install LLVM (fallback, only if probe assert fails)
        shell: pwsh
        run: |
          choco install llvm --version=20.1.8 -y --no-progress
          "C:\Program Files\LLVM\bin" | Out-File $env:GITHUB_PATH -Append
```

## Evidence

- Official image readme (LLVM 20.1.8, Chocolatey 2.7.5, VSWhere 3.1.7,
  VS Enterprise 2022 17.14.37827.9 + VC.Tools.x86.x64 + Windows
  10/11 SDK components):
  https://raw.githubusercontent.com/actions/runner-images/win22/20261101.353/images/windows/Windows2022-Readme.md
- Newer image readme showing LLVM still 20.1.8 (20261207):
  https://github.summe.workers.dev/actions/runner-images/blob/releases/win22/20261207/images/windows/Windows2022-Readme.md
- Blood requirements source already cited in ci.yml header:
  https://useblood.dev/blog/how-to-install-blood/ and
  https://github.com/anomalyco/blood/issues/4301
