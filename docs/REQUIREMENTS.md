# FaislaDisk — Requirements

Source: Product & Technical Spec v1 (28 Dec 2026, `DiskBlood_Spec_v1.md`,
working name superseded by **FaislaDisk**). Every requirement traces to a
spec section. MVP = Phase 1 CLI walk scanner (Sprints 1–2). IDs are stable:
cite them in commits, tests, and backlog items; never reuse a retired ID.

**Primary user:** student/home user on a low-spec Windows PC (reference:
Pentium N4200, 8 GB RAM, 256 GB SATA SSD) whose C: drive is full and who is
afraid of deleting the wrong thing (Spec §1.2).

## Functional requirements

### Scanning (MVP)

| ID | Requirement | Spec |
|---|---|---|
| FR-01 | Scan a drive or folder tree with a parallel folder walk (work-stealing queue, ≤ cores threads); results usable without admin rights | §4.1, §5.1, §5.5 |
| FR-02 | Report **allocated** size (clusters consumed) as the primary metric and **logical** size on request; never conflate logical / allocated / reclaimable | §4.1, §6.1 |
| FR-03 | Hardlinks counted **once** per file record in allocated totals; other links show logical size, 0 allocated, hardlink badge, link count | §4.1, §5.2, §6.4 |
| FR-04 | Reparse points (symlink/junction/mount/cloud/WOF/dedup/ProjFS) are leaves — never followed, never opened; cloud placeholders report local allocated ≈ 0 + "online-only" badge, reclaimable 0 | §5.2, §6.4 |
| FR-05 | Top folders view: size-sorted, % of parent/volume, item counts | §4.1, §4.2 |
| FR-06 | Largest files view with filters (extension, min size, older-than) | §4.1, §4.2 |
| FR-07 | File-type breakdown (extension → total size, count) | §4.1, §4.2 |
| FR-08 | Search/filter by name glob + min-size + age | §4.1, §4.2 |
| FR-09 | Export CSV and JSON; CSV formula-injection escaping, control-character stripping, full-path privacy warning | §4.1, §6.4 |
| FR-10 | Every scan reports item count, elapsed time, method (walk/MFT), elevation state, start/end time, volume identity; snapshot labelled as snapshot | §4.1, §6.1 |
| FR-11 | `doctor` command: CPU/AVX2, admin?, filesystem type, version, relevant paths | §4.2 |
| FR-12 | `bench` command: median time, items/s, peak RAM, per-phase timings as JSON | §4.2, §7 |
| FR-13 | CLI contract: exit codes 0/1/2 (ok / incomplete / bad args), progress to stderr, stdout pipe-clean, `--bytes` exact sizes, no colour when piped, `NO_COLOR` respected | §4.2 |
| FR-14 | Inaccessible/locked/permission-denied items reported and counted, never silently dropped; partial results labelled partial | §6.1, §6.4 |
| FR-15 | Long paths (>260 chars) and Unicode names handled losslessly (UTF-16 code units; invalid surrogates must not crash or merge; DOS 8.3 aliases not double-counted) | §6.4 |
| FR-16 | Unknown space shown explicitly: used = accounted allocated + system/metadata + inaccessible + corrupt/unparsed + unaccounted difference | §6.1 |

### Verdicts (core engine Sprint 0, surfaced CLI Phase 1–2, GUI Phase 4)

| ID | Requirement | Spec |
|---|---|---|
| FR-17 | Every large item can carry a verdict — **Safe / Review / Do not delete** — with a one-line plain-language reason, in English and Roman Urdu | §1.1, §4.3 |
| FR-18 | Verdicts **never** label `C:\Windows`, WinSxS, `pagefile.sys`, `hiberfil.sys`, `swapfile.sys` (and the §6.3 protected set) as deletable — enforced by tests | §4.4, §6.3 |
| FR-19 | Protected items explain the supported action instead (Settings / DISM / `powercfg`), never hand-deletion | §6.3 |

### Later phases (specified now, built later)

| ID | Requirement | Phase | Spec |
|---|---|---|---|
| FR-20 | MFT fast scan (NTFS + admin) with automatic walk fallback and clear "Fast scan / Standard scan" labelling; declining UAC falls back, never fails the scan | 2 | §4.1, §5.1, §6.2 |
| FR-21 | Snapshot save + compare ("what grew since last month") | 2–3 | §4.1, §4.2 |
| FR-22 | USN Journal incremental rescan: journal-ID/wrap invalidation, changed-record re-read (USN carries no size), stale cache never silently trusted | 3 | §5.3 |
| FR-23 | GUI: drive cards, live scanning with cancel, tree + treemap + inspector, Largest/Types/Age/Search tabs, keyboard navigable, verdict never colour-only (icon + text), 20–50k rect cap | 4 | §4.3 |
| FR-24 | Cleanup Basket: collect → itemised review (allocated vs reclaimable) → Recycle Bin only, protected-path blocklist, TOCTOU revalidation, audit log, default focus Cancel, no pre-checked bulk delete | 5 | §4.1, §6.3 |
| FR-25 | Content-hash duplicates; Explorer right-click; winget submission (`Zefi.FaislaDisk`); code signing (SignPath path) | 5+ | §4.1, §6.5 |

### Non-goals (never build)

Registry cleaning, "PC booster" claims, permanent-delete-by-default,
telemetry/analytics, accounts, cloud upload of scan data, macOS/Linux
ports in v1, network-share optimisation in v1 (Spec §1.3).

## Non-functional requirements

| ID | Requirement | Spec |
|---|---|---|
| NFR-01 | **Read-only until Phase 5:** no delete/move/rename/truncate/compact/repair/ACL changes, no Recycle Bin emptying, no volume lock/dismount; volume opened `GENERIC_READ`, share read/write | §6.1, §5.2 |
| NFR-02 | **No network in the scanner, ever:** no telemetry, analytics, crash upload, update check. Design rule, not a setting | §6.1 |
| NFR-03 | **Accuracy:** file count within 0.1% and total allocated within 0.05% of WizTree/WinDirStat in the same mode; top-20 folders match (near-ties excepted) | §4.4, §7 |
| NFR-04 | **Memory:** ≤ 96 bytes/file retained (stretch 64); peak RSS < 200 MB at 1M files, < 150 MB for Phase 1 walk; raw MFT streamed in chunks, never retained; no per-file allocations in hot path | §5.4, §5.6 |
| NFR-05 | **Speed (N4200 reference, estimates until measured):** Phase 1 walk 15–40 s cold / 5–12 s warm (~600k files); Phase 2 MFT 3–8 s cold / 1.5–4 s warm, within 2× WizTree median at gate (goal 1.5×); cold start < 1 s | §4.4, §5.6, §8 |
| NFR-06 | **Footprint:** portable exe ≤ 10 MB, portable ZIP, no installer required for CLI phases | §4.4 |
| NFR-07 | **Generic CPU:** Windows builds always `BLOOD_CPU=x86-64` (no AVX2); exe must run on Pentium N4200 | §5.7 |
| NFR-08 | **Untrusted input:** parser bounds-checks every offset/length/count/runlist, checked 64-bit arithmetic, allocation caps O(input), no unbounded recursion; corrupt record ⇒ skip + count, never abort/crash/hang | §6.1, §6.4 |
| NFR-09 | **Privacy:** filenames are private data — local-only storage, per-user ACLs, opt-in cache with delete action, redacted logs, export warnings | §6.1 |
| NFR-10 | **Elevation:** main app unelevated (`asInvoker`); admin only for MFT scan, explained before UAC; never ask at launch; never suggest disabling UAC/SmartScreen/Defender; elevated helper minimal (no network/delete/shell) | §6.2 |
| NFR-11 | **i18n:** English + Roman Urdu strings externalised from day one; no Hindi/Devanagari | §1.1 |
| NFR-12 | **Toolchain pinning:** exact Blood version + archive SHA-256 pinned; upgrades only between sprints/phases with full test pass (Blood is pre-alpha, breaking changes expected) | §5.7, SDLC |
| NFR-13 | **Licence hygiene:** MIT, clean-room only — no WinDirStat (GPL) code/assets/logic, no WizTree branding imitation; name/logo outside MIT (TRADEMARK.md) | §8 |
| NFR-14 | **Benchmark honesty:** parity gate before any speed claim; cold/warm separated; median + min + range of interleaved runs; raw runs published including losses | §7 |
| NFR-15 | **Usability (GUI):** 5 non-expert users find largest folder + add one safe item to Basket unaided in < 2 min; usable at 1366×768 on Intel HD Graphics | §4.4, §8 |

## MVP acceptance criteria (Phase 1 CLI, Sprints 1–2)

The MVP is done when **all** of these hold on Zefi's PC (N4200/256 GB SSD):

1. `faisladisk scan C:\` (non-admin) completes read-only, reports item count,
   elapsed time, method, and top folders sorted by allocated size (FR-01,
   FR-02, FR-05, FR-10).
2. Totals match WinDirStat/WizTree non-admin on the same drive within 0.1%
   file count and 0.05% allocated; differences categorised (hardlinks/ADS/
   cloud/inaccessible), none unexplained > 0.1% of used space (NFR-03).
3. Hardlink fixture: a file with 3 links contributes allocated bytes exactly
   once; reparse/cloud fixture: junctions not followed, placeholders not
   opened (no hydration), reported online-only (FR-03, FR-04).
4. `largest`, `types`, `search` return correct filtered results on synthetic
   fixtures with golden totals (FR-06–FR-08).
5. `--json` and `--csv` exports round-trip counts and exact names; CSV
   injection escaping verified (FR-09).
6. Permission-denied and locked items are counted and labelled; exit code 1
   on incomplete scan, 2 on bad args, 0 on success; stdout pipe-clean
   (FR-13, FR-14).
7. Long-path (>260) and Urdu/emoji filename fixtures scan without crash or
   name corruption (FR-15).
8. Peak RAM < 150 MB and cold/warm timings recorded via `bench` JSON;
   zero writes and zero network connections during scan, verified (NFR-01,
   NFR-02, NFR-04).
9. Verdicts on top items never mark the protected set deletable; reasons
   render in English and Roman Urdu (FR-17–FR-19).
10. Portable ZIP + SHA-256 published as unsigned alpha; README states
    pre-alpha status and safety promises honestly (NFR-06, NFR-14).
