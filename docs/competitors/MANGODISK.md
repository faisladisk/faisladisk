# Competitor research — MangoDisk

Checked 2026-12-29 against MangoDisk's official site/docs and GitHub repo
(primary sources first; secondary sources only for release recency).
This is a feature/positioning study for FaislaDisk planning. It is **not**
a benchmark: MangoDisk has not been run on the N4200 test PC, and no speed,
memory, or accuracy comparison is claimed here.

> **Clean-room rule (binding).** MangoDisk is GPL-3.0; FaislaDisk is MIT
> with a possible paid Pro tier. Do not copy MangoDisk code, cleanup-rule
> files, UI text, icons, screenshots, or layout assets into FaislaDisk.
> Feature *ideas* at this level of generality (treemap, duplicate finder,
> scan-history compare) are standard category features and are fine to
> re-implement independently; rule *content* (which exact paths/caches are
> safe to delete) must be derived and tested by us, from primary vendor
> documentation, not lifted from their rule library. When in doubt, stop
> and ask Zefi before using anything from the repo.

## 1. What MangoDisk is

- **Positioning:** "safety-first disk cleaner and space analyzer" — a
  cleaner first, analyser second. The pitch is reclaiming space and
  tidying the whole system, not just showing where space went. [1][2]
- **Platforms:** macOS (12.5+), Windows 10+ 64-bit, Linux (Ubuntu 22.04+
  recommended, `.deb`/AppImage). Desktop GUI plus a standalone CLI sharing
  the same cleanup engine (prebuilt CLI for macOS/Windows; Linux CLI is
  build-from-source for now). [1]
- **Licence/price:** free, open source, ad-free, GPL-3.0, all core features
  free for personal and commercial use. A supporter tier exists mainly
  around a hosted AI-explanations service. [1]
- **Stack:** Tauri 2 desktop shell, Rust core (scanning/filesystem/safety),
  Vue 3 + TypeScript UI. [1] Implication for us: a WebView-based GUI,
  heavier than a native Blood exe; their Windows download is tens of MB
  (secondary listings quote ~15–50 MB depending on version/package) vs
  FaislaDisk's sub-MB CLI. Verify exact size before quoting publicly. [6][7]
- **Maturity/traction:** repo created 2026-08-01; at check time ~7,900
  stars, ~530 forks, 32 releases, latest release in the 3.0.x line
  (Dec 2026). Very young, very fast-moving, single-maintainer risk. [1][7]
- **Install channels:** official download page, GitHub Releases, Homebrew
  cask/tap (macOS), WinGet (`MangoDisk.MangoDisk`, CLI `MangoDisk.CLI`),
  PowerShell one-liner, Linux `.deb`/AppImage. [1]

## 2. Feature inventory

### Storage (the part that overlaps FaislaDisk)

| Feature | What it does (per official docs) |
|---|---|
| Deep Cleanup | One scan across system/user caches, app caches/logs/update packages, browser caches (Chrome/Edge/Firefox/Brave/Arc/Opera…), developer-tool and Xcode caches, container (Docker) build caches, project build artifacts (Node/Rust/Gradle/Swift/Python/.NET/Godot/CMake…), AI-tool caches/logs, and local AI models (Ollama/LM Studio/Hugging Face/ComfyUI) with per-model choice. Shows reclaimable estimate first; start from recommended items or review one by one. Custom cleanup rules by folder/name/size/mtime are documented. [1][3] |
| Large File Cleanup | Largest files across a disk/folder (installers, videos, archives) with type/size filters; an Installers category; filter/sort by logical file size **or** size-on-disk, switchable after the scan without rescanning. [1][4] |
| Duplicate File Cleanup | Content-based exact-duplicate detection (not name-based); smart selection keeps at least one copy per group; protected locations always kept; newer versions can replace removed copies with hard/symbolic links so paths keep working. [1][4] |
| Disk Space Analysis — Space Distribution | Folder/file list sorted largest-first (size, file count, % of parent, proportional bar) beside a switchable **treemap / sunburst** chart; depth selector (treemap 1–6, sunburst 2–6) without rescanning; hover cross-highlighting; breadcrumb path bar with back/forward/home and same-level dropdown; small items grouped as "Other" (clickable); exclusions (folders + name rules) with an on-page note; cancel anytime; right-click open / show in file manager / delete. [2] |
| Disk Space Analysis — Space Changes | Optional scan history: compare two scans of the same drive/folder to see what grew/shrank; rescan after cleanup to verify freed space. [1][2] |
| Windows scan modes | **Standard scan** measures space actually occupied on disk; **Fast scan** sums logical file sizes for a quicker first look. Docs explicitly warn the two totals can differ (e.g. system compression). macOS/Linux are Standard-only. [2] |
| Exclusions | Folder and name-based exclusion rules apply across analysis; excluded items are not counted and the UI says so (totals may then differ from OS-reported used space). [2] |

### Beyond storage (scope FaislaDisk has deliberately not taken)

- **Privacy Cleanup:** browser/app/system activity traces — history,
  cookies, recent items, clipboard. [1][3]
- **App Uninstall + leftover cleanup:** removes apps with caches, settings,
  leftovers; distinguishes required / recreatable / may-contain-user-data
  items; extra care around personal-file locations. [1][5]
- **Startup Item Management:** disable/re-enable startup items; Windows
  services and scheduled tasks in newer versions. [1][6]
- **System Optimization:** built-in, pre-tested settings only (no arbitrary
  registry/commands/scripts from outside); verifies the setting after
  applying; warns about admin/restart/risk beforehand. [1][5]
- **System Maintenance:** one-click fixes for search/icons/audio/network
  issues. [1]
- **Context Menus (Windows):** browse/disable/restore/remove right-click
  menu entries by location or app, per-file-type tailoring, custom
  shortcuts (copy path, open terminal…). [1]
- **Operation History:** log of past cleanups/system changes with space
  freed and completion state. [1]
- **System Monitoring:** real-time CPU/GPU/memory/network/disk activity,
  temperatures/power/battery/disk health where supported, disk-write
  trends and SSD write-life estimate; menu-bar/taskbar/tray/floating
  window surfaces; memory-release action. [1][6]
- **AI Explanations:** per-item "what is this / what happens if I act"
  explanations for cleanup/privacy/startup/optimization/maintenance items,
  using the item description + scan results; hosted service for supporters,
  custom AI services also mentioned in changelog. [1][4]
- **CLI:** `mangodisk clean` is read-only scan by default; `--apply` applies
  the desktop app's smart recommendations; `--apply --selection all
  --dry-run` previews; `--format json --no-progress` for scripts;
  non-interactive cleanup requires explicit `--yes`. [1]

## 3. Safety and privacy model (their strongest card)

- Scans are **read-only by default**; interactive cleanup/deletion/
  uninstall/system changes show what will change and ask for confirmation;
  results land in Operation History. [1][5]
- Cleanup rules and optimizations ship only after safe operating limits are
  defined and tested on real systems; rules and revision history are public
  (declarative TOML rules, build-validated). [1]
- Risk labels in the UI: Deep Cleanup items are "Low risk" vs "Needs
  review"; uninstaller separates required / recreatable / user-data items.
  This is the closest competitor analogue to FaislaDisk verdicts — but it
  labels *cleanup candidates*, not every large file/folder. [5]
- **Local-only scanning:** file contents/names/paths/scan results and
  cleanup history stay on-device; update checks and website visits are
  separate. Permissions are requested only when a feature needs a
  protected location. [5]
- **The sharp edge:** deletion from Disk Space Analysis, Large Files, and
  Duplicates is **permanent — it bypasses Trash/Recycle Bin** (with
  confirmation; system-protected items cannot be deleted directly).
  Cache/settings removal may also be unrecoverable. Their own docs warn
  accordingly. [2][3][5]
- Cloud placeholders: changelog records preventing macOS cloud-placeholder
  recall during scans — same never-hydrate principle as FaislaDisk. [3]

## 4. Engineering notes relevant to us

- Their internal crate docs describe a Windows volume-wide NTFS layout
  fast path for analysis, with an explicit logged fallback to
  directory-walking when name exclusions are active (aggregates cannot
  represent name exclusions); unfiltered scans keep the native fast path.
  Read-only metadata reuses directory-enumeration facts instead of opening
  every file — the same lesson as our FFI enumeration. [8]
- Windows file-space measurement retains `GetCompressedFileSizeW` per file
  because WOF compression can hide behind ordinary attributes; they
  explicitly refuse to substitute directory `AllocationSize` without
  revalidating accounting semantics, and call for WOF fixtures. **Directly
  relevant:** FaislaDisk ranks by allocated size from enumeration; WOF/
  CompactOS-compressed files are a parity edge case to fixture and label,
  not silently misreport. [8]
- Benchmark discipline in their docs: repeatable fixture workloads,
  result-row digests, separate full-traversal counts, and an explicit
  "do not clear OS caches or change security settings to manufacture a
  speedup" rule. Same spirit as our parity gate; worth matching in
  `bench/` methodology. [8]
- Duplicate detection is content-based with keep-one-copy and
  protected-location guarantees, plus link replacement — a mature safety
  design to learn from at the *behaviour* level. [1][4]

## 5. FaislaDisk vs MangoDisk — honest map

Already have / ahead:

- **Verdicts on everything large** (Safe / Review / Do not delete + reason,
  EN + Roman Urdu) vs their risk labels on cleanup candidates only.
- **Low-spec proof:** N4200 receipts, generic-CPU build, tiny portable exe,
  RAM ceiling targets. MangoDisk is a Tauri/WebView app; no low-spec
  positioning found.
- **Recycle-Bin-only cleanup promise** (Phase 5) vs their permanent delete.
- **No network in the scanner, ever** vs local scanning + update checks +
  optional hosted AI.
- **MIT + commercial use** vs GPL-3.0 (matters for Pro/open-core).
- MFT fast scan in progress with parity gate; allocated-vs-logical labelled
  from the start.

Gaps MangoDisk exposes (candidate features, §6):

- No GUI yet (treemap/sunburst/list drill-down is their centrepiece).
- No duplicate finder, no scan-history/snapshot compare in the CLI today
  (snapshot compare is already in our Phase 3 plan).
- No deep-cleanup rule engine (caches/build artifacts/AI models) — our
  verdicts identify *that* node_modules is safe; we don't yet offer a
  grouped "reclaimable by category" cleanup view.
- No operation history/audit log until Phase 5 (already planned).
- No exclusions UX beyond CLI flags; no installers category view (search
  covers it partially); no size-on-disk vs logical toggle in `largest`
  output yet.
- No app uninstaller, startup manager, privacy cleanup, system
  optimization/maintenance, context-menu manager, resource monitor, or AI
  explanations — see reject/defer list before chasing these.

## 6. Adopt / adapt / reject for FaislaDisk

**Adopt (fits roadmap, high value):**

1. **Space Changes / snapshot compare** — already Phase 3 (USN cache);
   MangoDisk validates the UX: "where did my free space go?" Compare two
   scans, show grew/shrank, verify cleanup. Keep ours local-only files.
2. **Duplicate finder with keep-one-copy + protected locations** — already
   Phase 5 backlog; add link-replacement as an evaluated option, Recycle
   Bin only, never permanent.
3. **Treemap + list drill-down GUI** — Phase 4; consider sunburst as a
   second view only if Blood `pkg/ui` performance on Intel HD 505 allows.
   Depth-without-rescan and "Other" grouping are good patterns.
4. **Operation history / audit log** — Phase 5 Cleanup Basket; record
   freed space and completion state like they do.
5. **Exclusions with visible note** — folder + name rules in GUI/CLI,
   always labelled so totals reconcile or say why not.
6. **Installers category + logical/allocated toggle in `largest`** — cheap
   CLI wins; we already compute both sizes. (Zefi's own Downloads: 4.6 GiB
   of installers — this view earns its place.)

**Adapt (same need, FaislaDisk way):**

7. **Deep Cleanup → verdict-grouped reclaimable view.** Instead of a
   separate rule-driven cleaner that deletes permanently, group scan
   results by verdict + category (caches, build artifacts, AI models,
   installers) with reclaimable totals, feeding the Phase 5 Cleanup
   Basket. Rules must be ours, tested, and every item keeps its verdict
   reason in EN/Roman Urdu. AI-model awareness (Ollama/HF/ComfyUI folders
   are huge and re-downloadable) is a genuinely useful category to add to
   the verdict engine.
8. **Risk labels → keep verdicts.** Their Low-risk/Needs-review is weaker
   than Safe/Review/Do-not-delete with reasons; do not dilute ours.
9. **AI explanations → plain-language reasons first.** No network in the
   scanner is non-negotiable; richer offline explanations per rule are the
   FaislaDisk version. A hosted AI add-on would break the privacy promise.
10. **CLI dry-run/JSON discipline** — we already have JSON + read-only;
    when cleanup lands, `--dry-run` + explicit confirmation flags mirror
    their `--apply/--yes` separation.

**Reject / defer (scope discipline):**

11. **Permanent delete** — never; Recycle Bin only (ADR-004).
12. **Privacy cleanup, startup manager, system optimization/maintenance,
    context-menu manager, resource monitor, app uninstaller** — this is
    the CCleaner-suite direction. It dilutes the analyser identity, adds
    huge safety surface (registry, services, browser profiles), and
    conflicts with "no PC booster" positioning. Revisit only as separate
    Pro-era decisions by Zefi, one at a time, never as silent scope creep.
13. **Cross-platform GUI chase** — Windows-first, low-spec-first stays;
    macOS/Linux GUI is not our wedge.
14. **Hosted AI / accounts / supporter gating in the scanner** — no.

## 7. Open questions / verify before acting

- Run MangoDisk on the N4200 (same Downloads tree + a full-drive scan) for
  time/RAM/install-size receipts before any public comparison. Until then:
  no speed claims either way.
- Confirm current version, installer size, and whether Windows analysis
  uses the NTFS fast path by default for unfiltered scans. [8]
- Check WOF/CompactOS behaviour in our allocated accounting against their
  warning; add fixtures. [8]
- Watch their release cadence: 32 releases in ~5 months means this doc
  goes stale fast — re-check before GUI phase planning.

## Sources

1. MangoDisk GitHub repo (README: features, safety, install, CLI, stack,
   licence) — https://github.com/harry0703/MangoDisk
2. MangoDisk docs, Disk Space Analysis —
   https://mangodisk.app/docs/features/disk-analysis
3. MangoDisk docs index / getting started / changelog (feature pages:
   deep-clean, large-files, duplicate-files, privacy-cleanup) —
   https://mangodisk.app/llms.txt ·
   https://mangodisk.app/docs/getting-started ·
   https://mangodisk.app/changelog
4. MangoDisk changelog (duplicate link replacement, large-file
   size-on-disk sorting, installers category, AI services) —
   https://mangodisk.app/changelog
5. MangoDisk docs, Safe Cleanup and Privacy —
   https://mangodisk.app/docs/safety
6. Neowin, MangoDisk 2.0.0 / 2.1.1 feature lists and changelogs
   (secondary) — https://www.neowin.net/software/mangodisk-200/ ·
   https://www.neowin.net/software/mangodisk-211/
7. Secondary release listings for version/size recency —
   https://opennavo.com/apps/mangodisk/versions
8. MangoDisk Rust crates README (NTFS fast path, exclusions fallback,
   `GetCompressedFileSizeW`/WOF accounting, benchmark discipline) —
   https://github.com/harry0703/mangodisk/blob/HEAD/src-tauri/crates/README.md
