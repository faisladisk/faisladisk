# FaislaDisk — Packaging & Release

Sprint 0 (28 Dec 2026), DevOps lane. Companion files: `.github/workflows/ci.yml`,
`.github/workflows/release.yml`, `packaging/build-windows.ps1`,
`packaging/winget-manifest-template.yaml`.

**Honesty box:** the ZIP/SHA-256/release mechanics below are standard and
implemented in the workflows. The Blood install + build steps inside them are
an **unproven draft**, gated behind repo variable `BLOOD_CI_ENABLED=true`,
until Lane 1's toolchain spike verifies them (exact TODO questions are in the
header of `ci.yml`). No public release before Sprint 0 go/no-go.

## Build recipe (Windows)

- **Builder:** GitHub Actions `windows-2022` runner (pinned image, not
  `windows-latest` — spec §5 notes a recent Clang/MSVC mismatch there).
  Never build releases on Zefi's PC (several GB of toolchain; 256 GB SSD).
  No documented Linux→Windows exe linking: linking needs MSVC/UCRT/SDK libs
  on a Windows host, so the Windows runner is the pipeline.
- **Blood:** pre-alpha, Windows x64 experimental. Pin exact version +
  archive SHA-256 in `toolchain/PINNED.md`; upgrade only between
  sprints/phases, on a branch, full test pass. Windows native builds need
  Clang 16+, `lld-link`, MSVC C++ Build Tools, Windows SDK
  (https://useblood.dev/blog/how-to-install-blood/); upstream
  `tools/install/install.ps1` runs in Windows PowerShell 5.1, verifies
  SHA-256 against `SHA256SUMS.txt`, and updates user PATH unless
  `-NoPathUpdate` (https://github.com/anomalyco/blood/issues/4301).
  Note: v0.0.19 shipped **no** Windows archive; v0.0.22 shipped
  `blood-0.0.22-windows-x86_64.zip` — always confirm the pinned release
  actually contains a Windows ZIP.
- **CPU target (critical):** `BLOOD_CPU=x86-64` on every Windows build.
  Default tuning is x86-64-v3 (AVX2); Zefi's Pentium N4200 has no AVX2 and
  the exe would crash. This env var is set in both workflows and in
  `build-windows.ps1`; removing it is a release-blocking bug.
- **Local draft:** `packaging/build-windows.ps1` mirrors the CI steps for a
  Windows machine that already has the toolchain (probe + TODO build +
  ZIP/SHA-256). It is a draft, not a proven recipe.

## Portable ZIP layout

One ZIP per release, no installer in v1 (spec: portable, ≤10 MB exe goal):

```
FaislaDisk-<version>-windows-x64.zip
└── FaislaDisk-<version>-windows-x64/
    ├── faisladisk.exe      # canonical binary name (brand = FaislaDisk)
    ├── LICENSE             # MIT
    ├── README.md           # quick start EN + Roman Urdu, SmartScreen note
    └── locales/            # TODO Lane 6: en + roman-urdu strings if external
FaislaDisk-<version>-windows-x64.zip.sha256   # "<sha256>  <zipname>"
```

Rules: unzip-anywhere, no admin to run (admin only offered for MFT fast
scan), no writes outside its folder except explicit exports/cache, no
network ever (spec §6.1), no bundled offers, no packing/obfuscation
(AV false-positive hygiene). Version in folder name so side-by-side
versions never clash. SHA-256 published beside every ZIP and in release
notes; users verify before first run.

## Unsigned reality: SmartScreen / AV

An unsigned exe that reads raw disk (`\\.\C:` + MFT parsing) **will**
trigger SmartScreen ("Windows protected your PC") and may draw AV false
positives — that behaviour resembles credential-theft malware (spec §6.5).
Plan, in order:

1. **Unsigned alpha first:** portable ZIP + published SHA-256, honest
   click-through docs in README + release notes (verify hash → More info →
   Run anyway). **Never** tell users to disable SmartScreen/Defender/UAC.
2. **Reputation hygiene:** same binary name/publisher strings every release,
   builds only from public repo CI, no packers, submit false positives to
   Defender/AV vendors with the release hash when flagged.
3. **SignPath Foundation** (free signing for OSS): the realistic signing
   path — paid OV/EV certs are out of scope. Conditions include OSI-approved
   licence (MIT ✓), no proprietary components, actively maintained,
   **already released in the form to be signed**, documented download page,
   MFA for team members, automated verifiable builds
   (https://signpath.org/terms.html). Certificate is issued to SignPath
   Foundation, so they appear as publisher and set technical constraints;
   signing runs from GitHub Actions as trusted build system. Apply only
   after first public releases exist; add a Code Signing Policy section to
   README when applying. Until then every release note repeats the
   unsigned/SmartScreen paragraph (template in `release.yml`).

## winget submission (later, Phase 5-ish per spec §4.1)

- Package ID: **`Zefi.FaislaDisk`** (publisher choice is Zefi's; decide
  before first submission — changing publisher later = new package identity.
  Publisher string should match Add/Remove Programs entry if an installer
  ever ships). Optional moniker `faisladisk`.
- Template: `packaging/winget-manifest-template.yaml` (version + locale +
  installer documents; split into the 3-file layout winget-pkgs expects).
- Requirements at submission time: publicly downloadable installer/ZIP at a
  stable HTTPS URL (GitHub Releases asset), **silent install support is
  mandatory** (portable ZIP + nested exe is supported:
  `InstallerType: zip`, `NestedInstallerType: portable`), manifest fields
  incl. `InstallerSha256` of the exact file. Author with `wingetcreate new`
  or manual YAML, validate with `winget validate --manifest` +
  `winget install --manifest`, then one PR per version to
  microsoft/winget-pkgs. Each new release = new manifest folder + PR
  (automatable later). Before first PR, run live `winget search FaislaDisk`
  on Zefi's PC to confirm the namespace is still free (28 Dec 2026 check:
  looks free, search-index evidence only).

## Release checklist (per tag)

1. Sprint/phase gate passed; CHANGELOG updated; version bumped everywhere.
2. Blood pin unchanged since last release, or upgrade branch fully tested.
3. Tag `vX.Y.Z` (pre-release suffix `-alpha.N` etc. until v1.0) → release
   workflow builds on windows-2022 with `BLOOD_CPU=x86-64`, packages ZIP +
   SHA-256, opens **draft** release.
4. Human: download draft ZIP, verify SHA-256, smoke-test exe
   (`--version`, `doctor`, one standard scan) — ideally on the N4200 —
   fill release-notes Changes section, then publish.
5. Post-release: update README download link/hash, winget PR if applicable,
   announce only where Zefi approves.

## Open questions (owners)

- Lane 1: pinned Blood version + Windows ZIP asset names/SHA-256,
  install.ps1 flags + blood.exe path on runner, runner Clang/lld-link/MSVC
  sufficiency, exact `blood build` entry command, N4200 run proof.
- Lane 2/6: entry module name, `--version`/`doctor` CLI contract, locales
  bundling (external files vs embedded).
- Zefi: winget publisher string (`Zefi` vs real-name/org), when to apply to
  SignPath, domain/handle claims (nothing claimed yet).
