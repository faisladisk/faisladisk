# RyTuneX — competitor / adjacent-product research

Researched 2026-12-29 for FaislaDisk feature planning. Zefi named it as
"rytunesX"; the actual product is **RyTuneX** (no second "s").

## Verdict up front: optimizer, not a storage analyser

RyTuneX is **not** in FaislaDisk's core domain. It is a Windows
**system-tuning / debloat / privacy optimizer** — closer to a
"PC booster + debloater" than to WizTree / WinDirStat / MangoDisk.
It has no disk-usage tree, no treemap, no MFT scan, no
largest-files/folders analysis, and no per-file delete verdicts.
Its only storage-adjacent feature is a cache cleaner (below).

So: treat it as an **adjacent product to learn UX/safety patterns
from**, not a feature checklist to clone. Several of its headline
features (registry/service/policy tweaks, latency tuning, telemetry
blocking) sit outside FaislaDisk's stated scope — the spec says
never registry cleaning, never "PC booster" claims, read-only until
the cleanup phase, no telemetry/accounts. Copying its tweak engine
would break that positioning and add real breakage risk on low-spec
machines.

## What it is

- Author: Rayen Ghanmi (`rayenghanmi/RyTuneX` on GitHub).
- Free and open source, **AGPL-3.0** (strong copyleft — do not copy
  code into FaislaDisk's MIT codebase; ideas/UX patterns only).
- ~5,732 GitHub stars, 189 forks, 25 releases at research time;
  repo created 2023-12-30, actively maintained.
- Windows 10 (20H1+) and Windows 11; aimed at competitive gamers,
  power users, and sysadmins.
- Stack: WinUI 3 + Windows App SDK 2.5.1, C# 14 / .NET 10,
  Native AOT (x64) / ReadyToRun + trimming (x86), sub-2-second
  cold start claimed. Deep OS interop via Win32 P/Invoke, Windows
  Deployment API, COM Task Scheduler, WMI, and PowerShell.
- Distribution: Microsoft Store only (winget
  `winget install --id 9PDH8M7HF2SQ`); sideload packages
  discontinued for authenticity/security. This is a useful
  distribution lesson: Store/winget presence is the trust route
  for an unsigned-by-default Windows utility — matches FaislaDisk's
  planned winget `Zefi.FaislaDisk` + later Store path.
- 16 UI languages listed in README (English, French, Arabic,
  Simplified/Traditional Chinese, German, Japanese, Russian,
  Spanish, Korean, Portuguese-BR, Italian, Turkish, Hebrew,
  Vietnamese, Indonesian) — no Urdu/Roman Urdu, which remains a
  FaislaDisk differentiator.
- Separate Android edition (Jetpack Compose, Shizuku no-root
  debloat/tuning). Out of scope for FaislaDisk; noted only so it
  isn't confused with the Windows product.

## Feature inventory (from upstream README / docs)

### Tuning engine
- Hardware-aware recommendations with domain scoring
  (Performance / Privacy / Features) and preset filters
  (`Recommended`, `Safe`, `Moderate`).
- **Risk classification badges** per tweak: `Safe`, `Cosmetic`,
  `Moderate`, `Caution`, with on-demand technical-inspection
  flyouts explaining what a tweak does.
- **Per-item rollback**: prior state snapshotted before each
  change, plus a one-click "Revert All Changes" failsafe.
  Docs describe registry backups under
  `HKLM\SOFTWARE\RyTuneX\ItemBackups\{tag}`.
- Low-level latency/OS tuning: timer resolution, HPET, dynamic
  tick, memory caching, power throttling, GPU/input latency,
  MMCSS/GameDVR-type gaming tweaks; automated re-application
  after Windows Update reverts settings.

### Debloat & deep clean (the storage-adjacent part)
- Bulk uninstall of pre-installed UWP and Win32 bloatware via
  native Windows Deployment APIs.
- **Deep Clean**: asynchronous scan/reclaim across **12 targeted
  cache locations** — shader cache, Windows Update leftovers,
  crash dumps, browser caches, Prefetch, etc. (full list in
  upstream docs; categories named in README are examples).
- Note the shape: it deletes known cache *categories*, it does
  not analyse arbitrary user folders or explain individual files.

### Privacy & AI hardening
- Telemetry, activity history, launch tracking, advertising ID,
  background-app/data-collection toggles; disabling Copilot /
  Windows Recall / other Windows AI components; web-search
  injection removal.

### Network & security
- TCP/IP tuning (Nagle's algorithm, RSS, ECN, CTCP, network
  throttling, NetBIOS), custom DNS profiles.
- Security-status audit: Defender, Firewall, BitLocker,
  SmartScreen state.

### System management
- Home dashboard: real-time CPU/GPU/RAM/disk/network graphs.
- Startup apps (COM Task Scheduler + registry), live processes,
  Windows services, 27+ Group Policy categories, WinGet package
  install/manage, system repair routines (DISM/SFC/CHKDSK with a
  ConPTY terminal stream per docs).
- Features/customisation: context-menu entries (Take Ownership,
  Copy File Path), notifications, taskbar layout.
- System info: hardware specs, battery health, Copilot+ AI
  hardware detection, driver export/import.
- Multi-threaded stress test: CPU/RAM/GPU sustained load,
  thread controls, real-time thermal telemetry, emergency
  temperature cutoffs.
- README warning: create a system restore point before deep
  tuning — an honest signal of the risk class of this category.

## Overlap with FaislaDisk

| Area | RyTuneX | FaislaDisk today |
| --- | --- | --- |
| Core job | Tune/debloat/harden Windows | Explain disk usage + delete verdicts |
| Disk analysis | None (no tree/treemap/largest) | Walk + FFI enum, MFT fast scan in progress |
| Cleanup | Deletes 12 cache categories + uninstalls bloatware | Read-only; Cleanup Basket planned Phase 5, Recycle Bin only |
| Safety model | Risk badges + per-item rollback + restore-point warning | Safe / Review / Do-not-delete verdicts, never Safe by default |
| Hardware awareness | Recommendation scoring by CPU/RAM/disk/chassis | `doctor` (OS/CPU/AVX2/admin/drive), low-spec-first |
| Languages | 16, no Urdu | English + Roman Urdu |
| Licence | AGPL-3.0 | MIT (open-core Pro planned) |
| Distribution | Microsoft Store / winget only | Portable ZIP + SHA-256 first; winget/Store later |

## Ideas worth borrowing (patterns, not code)

1. **Risk badges + "explain this" flyout.** FaislaDisk verdicts
   already do the badge half; the GUI should add RyTuneX-style
   per-item explanation ("why is this Review? what breaks if I
   delete it?") — the verdict engine's reason strings are the
   data source.
2. **Per-item rollback discipline.** For Phase 5 Cleanup Basket:
   snapshot/audit-log every action, one-click undo where possible
   (Recycle Bin restore), dry-run first. RyTuneX proves users
   trust destructive tools that make reversal a first-class UI.
3. **Cache-category catalogue.** Its 12 deep-clean targets
   (shader cache, Windows Update, crash dumps, browser caches,
   Prefetch…) are a checklist to cross-check against FaislaDisk's
   50 verdict rules — any category users expect to see labelled
   Safe/Review should have a rule. Verify each independently;
   do not import its lists or code (AGPL).
4. **Hardware-aware scoring on the home screen.** A simple
   "disk health / reclaimable" score in the GUI home view,
   computed from scan + doctor facts, mirrors its
   Performance/Privacy/Features scores without tweak claims.
5. **Preset filters.** `Recommended / Safe / Moderate` maps to
   cleanup presets: "Safe only", "Safe + old installers",
   "Everything reviewable" — user picks risk appetite explicitly.
6. **Store-first distribution + winget id in README.** Already
   FaislaDisk's plan; RyTuneX shows it works for this audience.
7. **Post-update re-check.** Its re-apply-after-Windows-Update
   idea translates to: scheduled re-scan / "space changed since
   last scan" snapshot compare (already a planned Pro feature).

## Explicitly not borrowing

- Registry/service/Group-Policy tweak engine, latency/HPET/timer
  tuning, telemetry blocking, Copilot/Recall disabling, network
  stack tweaks, stress testing, bloatware uninstaller. All are
  optimizer territory: high breakage/support risk, outside the
  spec's never-list (registry cleaning, PC-booster claims), and
  they would dilute the one job FaislaDisk does better than
  anyone for its user — "har file ka faisla".
- Any AGPL-3.0 code, tweak lists, or assets. Clean-room only,
  same rule as WinDirStat's GPL code.

## Sources

- Upstream repo + README (primary): https://github.com/rayenghanmi/RyTuneX
- Upstream docs site: https://rayenghanmi.github.io/rytunex/docs.html
- Secondary summaries cross-checked against README:
  https://opensourcedex.com/tool/rytunex and
  https://www.xzju.com/en/soft/rytunex.html (v1.8.1 changelog
  dated 2026-12-16 there; treat third-party feature prose as
  corroboration only, README wins on conflicts).

Unverified: exact 12 deep-clean target list and tweak counts
(README names examples only); real-world performance gains of its
tweaks (project claims, not independently benchmarked here);
Store rating/download counts.
