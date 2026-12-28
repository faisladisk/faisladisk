# WizTree — Competitor Research

**Checked:** 29 December 2026 (PKT) · **Vendor:** Antibody Software Limited, New Zealand · **Site:** diskanalyzer.com
**Current versions found:** Windows **4.35** (16 Dec 2026, security update), WizTreeMac **1.01** and WizTreeNix (Linux) **1.01** (17 Nov 2026).
**Winget:** `AntibodySoftware.WizTree`

> Clean-room rule: this document records publicly documented features for product
> planning only. No WizTree code, assets, text, or UI layout is to be copied.

## What it is

The speed benchmark in this category. On NTFS with administrator rights it reads
the Master File Table (MFT) directly instead of walking folders, so a full drive
scan finishes in seconds. It shows the result as a size-sorted folder tree, a
colour treemap, a flat largest-files list, and a file-type breakdown, and lets
the user delete from its menus. Recent independent test (25 Dec 2026, 1.32M
files, no admin): WizTree 4.35 **7.2 s** vs WinDirStat 2.9.3 14.5 s vs TreeSize
Free ~18 s, with WizTree and WinDirStat agreeing on the 579 GB total.

## Feature list (current)

### Scanning engine
- **NTFS MFT direct read** (admin required for the fast path); bypasses folder walking.
- **Fallback enumeration** for non-NTFS (FAT/FAT32/exFAT), network drives, USB
  drives, individual folders, and MTP/PTP devices (phones/cameras over USB).
- **Allocated vs logical size** distinction; allocated totals count hard-linked
  storage once, with linked entries marked.
- **Rescan selected folder** (Ctrl+F5, added 4.34) without rescanning the drive.
- **Post-scan deletion marking:** files deleted after a scan are shown struck
  through via filesystem change notifications (Windows/macOS).
- Cross-platform now: Windows, macOS (12+, Intel + Apple Silicon), Linux
  (AppImage x86_64/Arm64; direct ext2/3/4 + Btrfs metadata reading, embedded SMB
  client on Mac/Linux per 1.01 reviews).

### Views
- **Tree View** — Explorer-like folder tree sorted by size, drill-down.
- **Visual Treemap** — every file/folder a rectangle sized by space used;
  zoomable, exportable to image (PNG via CLI).
- **File View** — flat list of every file/folder sorted by size (largest first).
- **File Types view** (F8) — usage grouped by extension; treemap toggle F9.
- Dark mode, high-DPI support, drag and drop, 1024-based or 1000-based units.

### Find / filter
- **File-name search filter** with wildcards (e.g. `*.mp3`); filters by name,
  type, size, date; regular-expression filters reported in 4.34-era reviews.
- **Duplicate finder** — groups by **name + size + optionally modified date**.
  It does **not** hash or compare file contents, so renamed copies are missed
  and same-name/same-size different files can false-positive.

### Export / import / automation
- **CSV export** of all or selected file info (also copy to clipboard).
- **MFT dump** — extract the raw MFT to a file.
- **Import** exported CSV and dumped MFT files back for viewing (manual
  change-tracking over time; no built-in snapshot diff/trend view).
- **Command-line support** — CSV/MFT export and treemap image via parameters
  (`/export=` style on Windows), suitable for scheduled auditing scripts.
- **Windows Explorer context menu** ("Scan with WizTree", incl. Windows 11
  new menu from 4.34); portable ZIP build (runs from USB, no install).
- Installer ~5.1 MB / portable ~7.9 MB (4.35) — small footprint.

### Deletion
- Delete files/folders from context menus (Recycle Bin / permanent options in
  the UI). **No safety guidance:** the vendor's own warning is "take care not
  to remove any files that are required for the correct operation of your PC" —
  the tool shows what is big, never what is safe to remove.

## Pricing / licensing

Free for **personal use only**, with all features; free build shows a donation
button and adds a donation message to exports, no support. Any business/
commercial use requires a paid supporter code (perpetual for covered versions,
one year of upgrades, code hides the donate button, one code covers
Windows/Mac/Linux):

| Licence | Scope | Price (USD) |
|---|---|---|
| Individual (supporter) | 1 person | $25 |
| Micro Business | up to 5 staff | $100 |
| Small Business | up to 20 staff | $200 |
| Medium Business | up to 50 staff | $350 |
| Large Business | up to 100 staff | $500 |
| Enterprise | unlimited, one site | $750 |
| Enterprise multi-site | unlimited, many sites | $1,800 |

Prices checked on vendor pages via December 2026 reviews; non-profit discounts
noted; taxes may apply (EU/NZ). A separate distribution licence (~$1,200/yr,
Nov 2026) permits bundling the portable build. Closed source.

## Gaps / weaknesses (where FaislaDisk can win)

1. **No delete-safety judgement.** No Safe / Review / Do-not-delete verdicts, no
   reasons, no protected-path guardrails — exactly FaislaDisk's core feature
   (50-rule verdict engine, plain-language reasons). Every comparison found
   repeats: "none of them knows what is safe to delete."
2. **Free tier is personal-only.** Offices, shops, freelancers working for
   clients, and students on institute PCs technically need a paid code from
   $100. FaislaDisk is MIT — free for commercial use, forever, no nag.
3. **Donation nag + export watermark message** in the free build; closed source,
   so users cannot audit what an elevated raw-disk tool does. FaislaDisk:
   open source, no telemetry, no account, no upsell in the free core.
4. **Duplicate finder is name+size(+date) only** — no content hashing, misses
   renamed duplicates. A hash-verified duplicate finder (planned Pro) beats it
   on correctness; even the free core can label matches honestly.
5. **CSV-only export.** No JSON, no HTML/PDF/Excel reports, no built-in
   snapshot comparison or trend history (import-and-eyeball only), no
   scheduling/email delivery. FaislaDisk already emits versioned JSON
   (`faisladisk.export/1`) + CSV; snapshot compare is on the roadmap.
6. **No Roman Urdu / local-language guidance** for non-technical users, and no
   low-spec positioning: it is fast, but not benchmarked or marketed for
   Pentium-class/8 GB machines, and gives no doctor/bench self-check.
   FaislaDisk: English + Roman Urdu, N4200-benchmarked, `doctor` + `bench`.
7. **Admin-or-slow cliff on NTFS** and totals can read slightly under Windows'
   "space used" (directory indexes not counted as files) without an explicit
   unaccounted-space explanation. FaislaDisk labels its engine/source
   (`dir-enum-extd`, `mft`, `unknown`) and plans explicit unknown-space lines.
8. **Minimal reporting/automation depth** by design (per July 2026 comparison):
   no bar/pie/sunburst charts, no dedicated report types (oldest, temporary,
   owners, age), no cloud/SSH scanning. Room for FaislaDisk reports (age,
   types, largest, search filters already live) without bloating the core.
9. **Deletion is immediate from menus** — no review basket, dry-run, or audit
   log. FaislaDisk's planned Cleanup Basket (review → Recycle Bin only →
   audit log, protected-path blocklist) is a safety differentiator.
10. **Speed is the whole brand.** If FaislaDisk reaches parity-gate speed on
    low-spec hardware, WizTree has no second act (verdicts, language, licence,
    openness) to answer with. Do not claim "fastest" until the parity gate
    passes on the same PC/mode; publish losses.

## What to match (table stakes)

MFT fast scan with labelled fallback · treemap + tree + largest + types views ·
search/filter with wildcards · duplicate grouping · CSV export + CLI automation ·
portable build · Explorer context menu · allocated-size accounting with
hardlink dedup · small binary · dark mode/high-DPI in GUI.

## Sources

- Official about/features page: https://www.diskanalyzer.com/about
- Version/pricing checks, Dec 2026: https://safedatarecovery.com/reviews/wiztree/ ·
  https://thesoftwarefeatures.com/wiztree-features/ ·
  https://magazineinside.com/tech/wiztree/ ·
  https://www.listvero.com/tools/wiztree ·
  https://pcrookie.net/wiztree-guide/
- Duplicate-finder limits: https://www.foldermanifest.com/blog/wiztree-guide
- 4.34/Mac/Nix detail: https://www.sflorg.com/2026/11/rev11292601.html
- Head-to-head timings + licence comparison: https://www.rakibulinux.com/blogs/treesize-vs-wiztree-vs-windirstat ·
  https://www.foldersizes.com/compare ·
  https://www.softwr.com/news/disk-space-analysers-and-usb-tools ·
  https://toolpicnic.com/blog/wiztree-vs-treesize-vs-windirstat
- Feature checklist cross-check: https://alternativeto.net/software/wiztree/about/
