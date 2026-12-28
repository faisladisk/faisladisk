# Competitors — WinDirStat, TreeSize, SpaceSniffer, BleachBit, CCleaner

Research date: 2026-12-29. Storage-relevant features only.
Clean-room rule: feature ideas only — never copy code, assets, text or
rule databases (WinDirStat/BleachBit GPL, others proprietary).

## 1. WinDirStat (free, GPLv3+, 2.9.3 Oct 2026)

- Three linked views: sortable directory tree, extension statistics,
  treemap (area=size, colour=type); selection syncs across views.
  Sunburst + flame-graph views, dark mode, configurable layouts.
- Direct NTFS MFT scan when elevated (local NTFS only); logical vs
  allocated size, hardlinks, free/unknown space shown.
- Largest Files, Duplicate Files (hash, sparse sampling >64 MiB =
  "probable"), Search (name/size/owner/type/regex), File Watcher
  (live created/deleted/modified/renamed events).
- Cleanup: delete/move, NTFS compression, hardlink dedup,
  user-defined commands, Windows Disk Cleanup launch.
- Permissions scan, storage-cost estimate by file age, deleted-file
  recovery (NTFS/exFAT/FAT, admin), MTP device scan.
- CSV/JSON export + CLI reports, saved/reloaded scans.
- Install: MSI/Store/winget/Chocolatey/Scoop; Win7–11, x64/x86/ARM64.
- Weakness: fast scan needs admin+local NTFS; dense UI for beginners.

## 2. TreeSize (JAM Software; Free private-only, Personal/Professional paid)

- Explorer-like size tree + treemap/pie/bar charts; statistics by
  type, owner, file age; allocated/wasted space, % of parent.
- MFT scan for local NTFS; parallel threads (Free 2, Pro up to 32).
- Paid: Top-100 largest, duplicate search (name/size/date or
  MD5/SHA256) with hardlink/symlink dedup, rule-based duplicate
  selection (newest/oldest/outside-folder, saved rules), snapshot
  comparison (growth over time), full-text + custom file search
  (largest/oldest/temp/invalid shortcuts), archive-to-ZIP actions.
- Exports PDF (Free); Excel/CSV/HTML/XML/SQLite/text (paid),
  depth/size-limited reports. Pro: scheduled scans, CLI automation,
  email reports, portable USB, server/SharePoint/S3/FTP/WebDAV/SSH,
  MTP phones. SMART disk health. 24 languages.
- Pricing seen Dec 2026: Personal ~$25.20/yr or $50 perpetual,
  Professional from ~$49/user/yr (verify before quoting).
- Weakness: best features paywalled; Free barred from commercial use
  and Windows Server; subscription stops working if not renewed.

## 3. SpaceSniffer (freeware, portable, Uderzo Software, 2.2.x)

- Single portable exe (<2 MB), no install/registry; XML config
  beside exe; USB-toolkit friendly. Win7–11 x64.
- Zoomable treemap only (no tree table): double-click zoom in,
  right-click/breadcrumb out; progressive rendering while scanning;
  live filesystem updates; multiple views on one scan.
- Filter language: `*.mp4`, `>100mb`, `<3months`, `>2years`,
  chained with `;`, negation `|`, saved presets.
- Four-colour tagging (Ctrl+1–4 red/yellow/green/blue), filter by
  tag (`:yellow`, `:all`) — manual keep/review/delete workflow.
- Text report export (customisable depth/files), Explorer
  integration, NTFS ADS display, unknown-space area when unelevated.
- Weakness: no MFT fast scan, no duplicates, no verdicts/safety
  guidance, dated UI, closed source.

## 4. BleachBit (free, GPLv3, 6.0.x; cleaner, not analyser)

- Per-application cleaners (Chrome/Edge/Firefox/VLC/system temp,
  logs, caches, cookies, history); tick → **preview every file with
  path+size → delete**. Cookie keep-list per site.
- winapp2.ini import = 2,500+ community cleaners (Windows);
  CleanerML XML for custom cleaners; CLI scripting/automation.
- Shred files (overwrite), wipe free space, vacuum SQLite DBs
  (Firefox/Chrome), strip private entries from INI/JSON/SQLite
  without deleting whole file, registry MRU cleanup.
- Portable Windows build, 61 languages, no account/telemetry/paid tier.
- Weakness: no disk-usage map, no duplicate finder, no largest-file
  view; careless selection deletes passwords/cookies.

## 5. CCleaner (Gen Digital; free + Professional subscription)

- Health Check one-click: privacy trackers + junk + startup items +
  software updates in one pass. Custom Clean per-category rules
  (browsers, Windows, apps; AI-tools leftovers category in 7.x).
- Disk Analyzer (usage by file type, largest files/folders, multi-
  drive incl. USB), Duplicate Finder (name/size/content, keep
  newest/oldest, Recycle Bin), Large File Finder.
- Performance Optimizer (sleep background apps), Startup Manager,
  Software/Driver Updater, Uninstaller, Registry Cleaner,
  Drive Wiper / Erase Free Space, Cloud Drive Cleaner
  (OneDrive/Google Drive duplicates+old files, Gmail cleanup).
- Scheduled/automatic cleaning + real-time monitoring (paid).
- Weakness: upsell-heavy, telemetry/privacy distrust, 2017 supply-
  chain incident history, registry-cleaner/booster claims — exactly
  the anti-pattern FaislaDisk's spec rejects.

## Feature matrix (storage-relevant)

| Feature | WinDirStat | TreeSize | SpaceSniffer | BleachBit | CCleaner | FaislaDisk now |
|---|---|---|---|---|---|---|
| Treemap | ✅ | ✅ | ✅ core | ❌ | ❌ | ⏳ Phase 4 |
| Tree/table + types | ✅ | ✅ | ❌ | ❌ | partial | ✅ CLI |
| MFT fast scan | ✅ admin | ✅ | ❌ | ❌ | ❌ | 🔨 Sprint 7 |
| Allocated vs logical | ✅ | ✅ | partial | ❌ | partial | ✅ |
| Largest files | ✅ | paid | filter | ❌ | ✅ | ✅ |
| Search/filter | ✅ regex | paid adv. | ✅ filter lang | ❌ | partial | ✅ glob |
| Duplicates | ✅ hash | paid | ❌ | ❌ | ✅ | ⏳ planned Pro |
| Snapshot compare | saved scans | paid | ❌ | ❌ | ❌ | ⏳ planned Pro |
| File-age stats | cost est. | ✅ | filter | ❌ | ❌ | age in search |
| Cleanup actions | ✅ | ✅ | manual | ✅ core | ✅ core | ⏳ Phase 5 basket |
| Preview-before-delete | partial | partial | tags | ✅ best | analyze | planned |
| Portable | ✅ | Pro USB | ✅ core | ✅ | partial | ✅ ZIP |
| Export CSV/JSON | ✅ | paid | text | ❌ | ❌ | ✅ |
| CLI/automation | ✅ | Pro | ❌ | ✅ | ❌ | ✅ core |
| Safety verdicts | ❌ | ❌ | manual tags | descriptions | ❌ | ✅ differentiator |
| Roman Urdu / low-spec | ❌ | ❌ | ❌ | ❌ | ❌ | ✅ differentiator |
| Licence | GPL free | paid tiers | freeware | GPL free | freemium | MIT free + Pro |

## Takeaways for FaislaDisk

1. Table stakes to match: treemap+tree linked views, duplicates,
   snapshot compare, age stats, preview-before-delete, portable.
2. Borrow ideas, clean-room: SpaceSniffer filter language + colour
   tags (= our verdict colours, automated), BleachBit preview list
   (= Cleanup Basket), TreeSize duplicate-selection rules +
   snapshot growth, WinDirStat file watcher + unknown-space honesty.
3. Never: registry cleaner, booster claims, telemetry, upsell nags,
   subscription lock-in of already-free features (CCleaner/TreeSize
   anti-pattern; open-core doc already forbids).
4. Wedge stays: verdicts with reasons + Roman Urdu + low-spec-first
   + MIT free commercial use — none of the five offer this combo.

## Sources (accessed 2026-12-29)

- https://en.wikipedia.org/wiki/WinDirStat
- https://www.neowin.net/software/windirstat-290/
- https://findalternative.to/treesize/about
- https://www.jam-software.com/sites/default/files/2019-04/TreeSizeProfessional_Data_Sheet_EN.pdf
- https://jikefan.com/en/app/spacesniffer/2.2.0.27
- https://www.bleachbit.org/features
- https://findalternative.to/bleachbit/about
- https://www.ccleaner.com/legal/products-policy
- https://www.freewarepub.org/software/ccleaner/
