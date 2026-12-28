# FaislaDisk — Feature Roadmap (Must / Should / Pro / Never)

Status: **internal synthesis, not a public promise.** Written 2026-12-29,
synthesising the product spec (`DiskBlood_Spec_v1.md`, positioning §1.1,
feature tiers §4.1, non-goals §1.3, safety §6), `docs/REQUIREMENTS.md`
(FR/NFR traceability), `docs/BACKLOG.md` (phases/gates), and
`docs/OPEN_CORE.md` (free/paid boundary). No launch dates, no pricing, and
no "fastest" claim are made here — those stay gated exactly as
`OPEN_CORE.md` §8 states.

Purpose: one page that decides where any proposed feature belongs, so
competitor-inspired ideas (WizTree, MangoDisk, RyTunesX, or any other
industry tool) enter the roadmap through the same test instead of by
imitation. A feature is admitted only if it serves the wedge, in order:
(1) low-spec-first, proven on N4200-class hardware; (2) safety verdicts
that teach; (3) free/MIT everywhere; (4) English + Roman Urdu;
(5) Blood showcase, last.

## Tier definitions

| Tier | Meaning | Licence / price |
|---|---|---|
| **MUST** | Without it FaislaDisk is not a credible analyser, or a safety promise is broken. Ships before any alpha claim that depends on it. | Free, MIT, public repo |
| **SHOULD** | Makes the free tool complete and respectable; scheduled after MUST, before or alongside v1.0. Cutting it delays polish, not credibility. | Free, MIT, public repo |
| **PRO** | New code only, convenience/workflow value a user can live without. Never a crippled version of a free feature. | Paid, separate private repo (`OPEN_CORE.md` §3) |
| **NEVER** | Refused regardless of competitor parity or revenue. Adding one breaks positioning or safety. | — |

Boundary rules (from `OPEN_CORE.md` §2, restated because every tier
decision depends on them): nothing already public ever moves behind a
paywall; no artificial crippling (no file-count caps, nags, or blurred
results); verdicts stay free; no telemetry in either tier without a new
explicit decision; Pro licence validation, if ever needed, works offline.

## MUST — free core (credibility + safety)

Status key: ✅ proven on N4200/CI · 🔧 in progress · ⬜ planned.

| Feature | Why it is MUST | Trace | Status |
|---|---|---|---|
| Parallel folder-walk scan, no admin needed | Baseline every user can run; fallback for every fast-path failure | FR-01, Phase 1 | ✅ |
| Windows FFI directory enumeration (allocated size per directory, one call) | Allocated is the primary metric; per-file stat was the bottleneck (20.839 s → 2.327 s median on N4200) | FR-02 | ✅ |
| Allocated vs logical, never conflated; reclaimable only in cleanup phase | Wrong size = wrong delete decision | FR-02, Spec §6.1 | ✅ |
| Hardlink dedup (allocated once per record, badge + link count) | Double-counting destroys trust in totals | FR-03 | ✅ |
| Reparse points as leaves; cloud placeholders never opened/hydrated | Following junctions loops; opening placeholders downloads gigabytes | FR-04, NFR-01 | ✅ |
| Top folders, largest files, file-type breakdown, search/filter (glob, min-size, exclude) | The four questions every analyser must answer | FR-05–FR-08 | ✅ (age filter 🔧) |
| Safety verdicts Safe / Review / Do not delete + one-line reason, EN + Roman Urdu | The wedge. Competitors show sizes; FaislaDisk teaches | FR-17–FR-19 | ✅ |
| Protected set never labelled deletable (Windows, WinSxS, pagefile/hiberfil/swapfile…), supported action explained instead | A single wrong "Safe" ends the product's reputation | FR-18, FR-19 | ✅ (test-enforced) |
| Unknown/unaccounted space shown explicitly; partial results labelled partial | Totals must reconcile or say why not | FR-14, FR-16 | ✅ |
| Long paths (`\\?\`) + lossless Unicode/Urdu names; DOS aliases not double-counted | Silent merging/skipping corrupts totals | FR-15 | ✅ |
| Read-only scanner: no delete/move/rename/repair, volume `GENERIC_READ` only | Safety promise until Phase 5 gate | NFR-01 | ✅ |
| No network in the scanner, ever (no telemetry/account/update check) | Design rule, not a setting | NFR-02 | ✅ |
| Generic-CPU build (`BLOOD_CPU=x86-64`, runs on N4200, no AVX2), small portable exe, RAM ceiling ≤96 B/file, peak <200 MB @1M | Low-spec-first is positioning #1 | NFR-04, NFR-06, NFR-07 | ✅ |
| CLI contract: exit codes 0/1/2, progress on stderr, pipe-clean stdout, `NO_COLOR`, `--bytes` | Scriptable CLI is the secondary user's reason to stay | FR-13 | ✅ |
| JSON/CSV export with formula-injection escaping + path-privacy warning | Export is how results leave the tool safely | FR-09 | ✅ |
| `doctor` (CPU/AVX2, admin?, filesystem, version) + `bench` (median, items/s) | Honest self-diagnosis + reproducible receipts | FR-10–FR-12 | ✅ (FFI facts 🔧) |
| MFT fast scan (NTFS + admin) via elevated zero-command helper, automatic labelled walk fallback; UAC decline never fails the scan | Walk is 10–30× slower than MFT at scale; any speed claim lives or dies here | FR-20, Phase 2, Sprint 7 | 🔧 |
| Parity gate vs WizTree/WinDirStat, same mode: counts ≤0.1%, allocated ≤0.05%, top-20 folders match; receipts published incl. losses | No speed/accuracy claim before this passes | NFR-03, NFR-14 | ⬜ (harness ✅) |
| Untrusted-input parser discipline: bounds-checked offsets, fixup validation, corrupt record = skip + count, never crash/hang | Disk metadata is hostile input, especially elevated | NFR-08 | ✅ |
| Portable ZIP + SHA-256, honest SmartScreen guidance, never "disable your antivirus" | Unsigned-alpha trust path | Spec §6.5 | 🔧 |
| English + Roman Urdu strings externalised; no Hindi/Devanagari | Positioning #4; retrofitting i18n is the expensive path | NFR-11 | ✅ |

**MUST exit gate:** MFT live + parity gate passed + alpha ZIP published
with receipts. Until then: no "fastest", no public download claims beyond
CI artifacts, GUI work does not jump the queue (Zefi's sequence decision,
2026-12-29: speed/MFT first, GUI Phase 4).

## SHOULD — free completeness (after MUST, v1.0 shape)

| Feature | Notes | Trace |
|---|---|---|
| Age view + working `--older-than` (FILETIME age on enum/MFT paths) | "Untouched >1y" is a top Review signal; unknown age must stay honest | FR-06, FR-08 |
| Snapshot save + compare ("what grew since last month") — CLI `compare` on exported JSON | Free in CLI form; the polished visual compare is Pro (below) | FR-21 |
| USN Journal incremental rescan (index persistence, journal checkpoint, wrap invalidation, stale cache never silently trusted) | Instant reopen; may swap order with GUI if Zefi reprioritises | FR-22, Phase 3 |
| `--depth/--top/--min-size/--exclude` uniformly on scan views; age/size filters everywhere they make sense | Consistency is a feature | FR-13 |
| Drive/volume summary line (total/used/free, filesystem, Fast-scan availability) in CLI | Home-screen facts without a GUI | Spec §4.2 |
| Explorer right-click "Scan with FaislaDisk" | Discoverability; must not require installer/admin | FR-25 |
| winget submission (`Zefi.FaislaDisk`) + Scoop/Chocolatey packaging | Only after parity + stable release URL + live re-check | FR-25, `OPEN_CORE.md` §6 |
| Code signing for the free build (SignPath Foundation OSS route) | Kills SmartScreen friction honestly | Spec §6.5 |
| Scheduled CLI reports (headless scan → JSON/CSV on a schedule the user sets) | Scriptable; no background service, no telemetry | Spec §4.1 |
| Duplicate *candidates* by name+size+date in CLI, clearly labelled "not content-verified" | Cheap signal; content-hash proof is Pro | Spec §3 gap |
| Benchmark panel data in `doctor`/`bench --json` (per-phase timings, peak RAM) | Receipts stay reproducible by anyone | FR-12, Spec §7 |
| Accessibility basics in any UI surface: verdict = icon + text, never colour-only; keyboard navigation; 1366×768 usable | Colour-only meaning is a safety bug | FR-23, NFR-15 |

## PRO — paid, new code only (separate private repo from day one)

Nothing here exists yet; nothing here may be promised publicly before it
runs on the N4200 (`OPEN_CORE.md` §8). Indicative shape only: one-time
purchase, offline licence key, no phone-home.

| Feature | Why it can be paid | Gate / open question |
|---|---|---|
| GUI: drive cards, live scanning with cancel, folder tree + treemap + inspector, Largest/Types/Age/Search tabs, dark/light, verdict colours + icons | The single most sellable surface; WizTree/MangoDisk-class UX | Phase 4; `pkg/ui` spike on Intel HD 505 first. Open: Pro-only vs free-basic + Pro-advanced (`OPEN_CORE.md` §7 Q1) |
| Cleanup Basket: collect → itemised review (allocated vs reclaimable) → Recycle Bin only, protected-path blocklist, TOCTOU revalidation, dry-run, audit log, default focus Cancel | Safety-critical workflow; selling it funds the care it needs | Phase 5, own safety gate, Zefi sign-off. Open: Pro vs free-because-safety (`OPEN_CORE.md` §7 Q2) |
| Visual snapshot compare ("what grew", treemap diff, growth alerts) | CLI compare stays free; visualisation is convenience | After FR-21 |
| Content-hash duplicate finder (hash-verified groups, keep-one workflow) | Real I/O cost, real value; name+size candidates stay free | Phase 5+ (FR-25) |
| Age/size rule builder + saved cleanup rules | Power-user automation | After Basket |
| Scheduled scans + reports with notifications (Pro shell only; engine keeps no-network rule) | Convenience, not credibility | — |
| Commercial-use licence + priority support for offices/IT shops | The free tier is already MIT/commercial-legal; this sells support, not permission | — |
| Signed installer + auto-update in the Pro shell (never in the scan engine) | Trust/conversion; free tier stays portable ZIP | — |
| Multi-drive / network-share dashboards, fleet/IT reporting | Tertiary audience; v1 explicitly excludes network-share optimisation | Post-v1 only |

## NEVER — refused at any tier

From Spec §1.3/§6 and `OPEN_CORE.md` §2/§8. Competitor parity is not a
counter-argument.

- Registry cleaning; "PC booster"/"speed up your PC" claims; scareware
  counts ("12,483 problems found!").
- Permanent-delete-by-default; any delete outside the Phase 5 Basket
  gate; emptying the Recycle Bin; force-closing/killing processes that
  lock files; deleting through junctions/symlinks/cloud reparse points.
- Hand-deleting protected items (WinSxS, pagefile, hiberfil…) or
  suggesting it; the supported action (Settings/DISM/`powercfg`) is
  explained instead.
- Telemetry, analytics, crash upload, accounts, or cloud upload of scan
  data in the scanner; update checks inside the scan engine.
- Artificial crippling of the free tier: file-count caps, nag screens,
  blurred/locked results, verdicts behind a paywall, MFT engine held
  back for upsell.
- Safety absolutes in UI or marketing ("100% safe to delete"); verdicts
  are guidance, Review means a human decides.
- Suggesting users disable UAC, SmartScreen, or Defender — ever.
- Asking for admin at launch; elevation only for MFT scan, explained
  before the UAC prompt; helper with network/delete/shell capability.
- Opening/hydrating cloud placeholders; following reparse points;
  parsing ReFS/exFAT/FAT32 as NTFS.
- Copying WinDirStat (GPL) code/assets/logic or imitating WizTree
  branding; clean-room only (also a commercial-protection rule).
- macOS/Linux ports and network-share optimisation in v1 (scope, not
  ideology — revisit only by explicit decision after v1).
- "Fastest" or launch-date/pricing promises before the parity gate and
  a running GUI exist.

## Sequencing (phases, not dates)

1. **Phase 1 — CLI walk engine** ✅ (Sprints 1–6: scan/largest/types/
   search/doctor/bench, verdicts, export, FFI enumeration, 9× receipt).
2. **Phase 2 — MFT engine** 🔧 (Sprint 7: helper live → parity gate →
   alpha ZIP). Gate G2: parity ≤0.1% and within 2× WizTree median, else
   reposition on UX/safety/RAM (Spec §8).
3. **Phase 3 — USN cache** (SHOULD) and **Phase 4 — GUI** (PRO) — order
   may swap by Zefi's call; GUI spike starts in a private repo until
   `OPEN_CORE.md` §7 Q1/Q3 are answered.
4. **Phase 5 — Cleanup Basket + duplicates** (PRO), own safety gate,
   Zefi sign-off required before any delete code ships.
5. **Packaging/signing/winget** (SHOULD) trail the parity gate, never
   precede it.

Pace assumption throughout: 5–8 hrs/week sustainable, resumable sprints;
HEC/studies outrank this roadmap (Spec §8 kill/pivot criteria stand).

## Admission test for new feature ideas

Any idea — competitor-inspired or original — must answer, in writing in
the sprint doc that proposes it:

1. Which wedge item (1–5, top of this doc) does it serve, and for which
   user (primary student/home, secondary developer, tertiary office)?
2. Tier: MUST / SHOULD / PRO / NEVER — and if PRO, is it genuinely new
   code that the free tool remains respectable without?
3. Safety: does it delete, elevate, open placeholders, follow reparse
   points, or touch the network? Each "yes" needs its gate named.
4. Low-spec cost: RAM/file, threads, cold-start, and N4200 test plan.
5. Claim discipline: what receipt proves it works, and what will we
   publish if it loses?

An idea that fails 1 or lands in NEVER is rejected however common it is
in the category. An idea that passes becomes a backlog item with an
FR/NFR trace — this doc is updated in the same commit that schedules it.

## Open decisions (owned by Zefi, from `OPEN_CORE.md` §7)

1. GUI Pro-only vs free-basic + Pro-advanced.
2. Cleanup Basket Pro vs free.
3. Pro source closed vs source-available.
4. CLA vs DCO before the first substantial outside PR.
5. USD-only vs PKR local pricing from day one.
6. Claim domain/handles now (defensive) vs at alpha.

Until answered, defaults hold: build free engine in public, GUI spike
private, README silent on Pro, no purchases/claims without explicit
go-ahead.
