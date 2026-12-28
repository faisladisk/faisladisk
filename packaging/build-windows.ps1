<#
.SYNOPSIS
  FaislaDisk local Windows build — DRAFT (Sprint 0, 28 Dec 2026).

.DESCRIPTION
  Mirrors .github/workflows/release.yml for a Windows machine that already
  has the toolchain. NOT a proven recipe: Blood install/build steps depend
  on Lane 1 spike results (see TODO questions in .github/workflows/ci.yml).
  Releases are built on GitHub Actions windows-2022, never on Zefi's PC —
  this script is for local verification only.

  Requirements (upstream): Windows 10/11 x64, Clang 16+, lld-link,
  MSVC C++ Build Tools, Windows SDK. PowerShell 5.1+ (7 recommended).
  https://useblood.dev/blog/how-to-install-blood/
  https://github.com/anomalyco/blood/issues/4301

.EXAMPLE
  pwsh -File packaging/build-windows.ps1 -Version 0.1.0-alpha.1 -ProbeOnly
#>
[CmdletBinding()]
param(
  [string]$Version = "0.0.0-dev",
  [string]$BloodVersion = "0.0.25",   # TODO(Lane 1): pinned version, sync toolchain/PINNED.md
  [switch]$ProbeOnly,                  # toolchain probe only, no build
  [switch]$SkipPackage                 # build exe only, no ZIP/SHA-256
)

$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

# CRITICAL: default Blood tuning is x86-64-v3 (AVX2). Pentium N4200 has no
# AVX2 — without this the exe crashes on Zefi's PC. Never remove.
$env:BLOOD_CPU = "x86-64"

function Probe-Toolchain {
  Write-Host "== Toolchain probe =="
  Write-Host "PowerShell $($PSVersionTable.PSVersion)"
  $clang = Get-Command clang -ErrorAction SilentlyContinue
  if ($clang) { clang --version | Select-Object -First 1 }
  else { Write-Warning "clang not on PATH (need Clang 16+; winget install LLVM.LLVM)" }
  $lld = Get-Command lld-link -ErrorAction SilentlyContinue
  if ($lld) { Write-Host "lld-link: $($lld.Source)" }
  else { Write-Warning "lld-link not found (ships with LLVM)" }
  $sdk = Get-ChildItem "C:\Program Files (x86)\Windows Kits\10\Include" -ErrorAction SilentlyContinue
  if ($sdk) { Write-Host "Windows SDK: $(($sdk | Select-Object -ExpandProperty Name) -join ', ')" }
  else { Write-Warning "Windows SDK not found (VS Build Tools C++ workload)" }
  $blood = Get-Command blood -ErrorAction SilentlyContinue
  if ($blood) { blood --version }
  else { Write-Warning "blood not on PATH — install step is TODO(Lane 1), see ci.yml header" }
  Write-Host "BLOOD_CPU=$env:BLOOD_CPU"
}

Probe-Toolchain
if ($ProbeOnly) { return }

# --- Build (TODO Lane 1/2: unproven draft) ---
# TODO(Lane 1): pinned Blood install (asset names, install.ps1 flags,
# blood.exe path) — exact questions in .github/workflows/ci.yml header.
# TODO(Lane 2): real entry module name replacing faisladisk.main.
New-Item -ItemType Directory -Force dist | Out-Null
blood build faisladisk.main -o dist/faisladisk.exe
if ($LASTEXITCODE -ne 0) { throw "blood build failed ($LASTEXITCODE)" }
.\dist\faisladisk.exe --version

if ($SkipPackage) { return }

# --- Package portable ZIP + SHA-256 (layout: packaging/PACKAGING.md) ---
$stage = "stage/FaislaDisk-$Version-windows-x64"
New-Item -ItemType Directory -Force $stage | Out-Null
Copy-Item dist/faisladisk.exe $stage/
Copy-Item LICENSE $stage/ -ErrorAction SilentlyContinue
Copy-Item README.md $stage/ -ErrorAction SilentlyContinue
# TODO(Lane 6): bundle locales/ if strings are external files.
$zipName = "FaislaDisk-$Version-windows-x64.zip"
Compress-Archive -Path $stage -DestinationPath $zipName -Force
$hash = (Get-FileHash $zipName -Algorithm SHA256).Hash.ToLower()
"$hash  $zipName" | Out-File -Encoding ascii "$zipName.sha256"
Write-Host "Packaged $zipName"
Write-Host "SHA-256  $hash"
