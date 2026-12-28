# FaislaDisk — Backlog

Technique: risk-driven iterative–incremental (Spiral) as 1-week Agile
sprints, walking skeleton first, trunk-based, TDD (see `SDLC.md`).
Requirement IDs trace to `REQUIREMENTS.md`. Estimates are hours at
5–8 hrs/week student pace — estimates, not commitments (Spec §8).

## Definition of Done (every story/task)

- [ ] Code merged to trunk (small commits, feature flag if incomplete)
- [ ] Tests green: unit + property/fixture tests for new behaviour
- [ ] Docs/ADR updated if behaviour or architecture changed
- [ ] Benchmark note in `bench/` if perf-relevant (parity before claims)
- [ ] No TODO without a backlog ID; safety rules (read-only, no network,
      no placeholder reads) unbroken

## Lane ownership map (Sprint 0, 8 lanes)

One owner per directory; parent integrates, builds, verifies — lane
reports are claims until build/tests prove them.

| Lane | Owns | Scope |
|---|---|---|
| 1 Toolchain | `toolchain/` | Pinned Blood spike, Fs audit, hello build |
| 2 Requirements | `README.md`, `LICENSE`, `TRADEMARK.md`, `CONTRIBUTING.md`, `docs/BACKLOG.md`, `docs/REQUIREMENTS.md` | This scaffold |
| 3 Architecture | `docs/adr/`, architecture docs | ADRs, module boundaries |
| 4 Core | `src/core/` | Domain types, verdict engine + tests |
| 5 MFT | `src/mft/`, fixtures | MFT parser prototype vs synthetic records |
| 6 CLI/i18n | `src/cli/`, `locales/` | CLI spec, EN + Roman Urdu strings |
| 7 QA/Bench | `tests/`, `bench/` | Edge corpus, property tests, benchmark harness |
| 8 DevOps | `.github/`, `packaging/` | Windows CI (`BLOOD_CPU=x86-64`), ZIP + SHA-256 |

`src/scan/` (walker engine) is claimed in Sprint 1 by the lane that
finishes Sprint 0 first — record the owner here when claimed.

---

## Sprint 0 — Walking skeleton / feasibility (current, Phase 0)

**Epic E0: Prove Blood can build and reach the disk.** Gate: toolchain +
FFI path credible, else pivot decision (Rust) before more investment.

- **US-0.1** As developer, I can build a pinned-Blood hello on Linux and in
  GitHub Actions Windows, so the pipeline exists before features.
  - T0.1 Pin Blood version + archive SHA-256 in `toolchain/PINNED.md` (NFR-12)
  - T0.2 Hello + `std.sys.Fs` surface audit on Linux VM
  - T0.3 Actions `windows-2022` build with `BLOOD_CPU=x86-64`; artifact runs
    on N4200 (NFR-07) — *needs Zefi to run the exe once*
- **US-0.2** As developer, I know whether Win32 FFI can express volume/MFT
  access, so Phase 2 is de-risked early.
  - T0.4 FFI spike: `GetTickCount64`, `CreateFileW` + `GetFileSizeEx`,
    UTF-16 buffers, >4 GB file, Unicode filename
  - T0.5 Volume spike: admin `\\.\C:`, `FSCTL_GET_NTFS_VOLUME_DATA`, first
    MFT records parse; graceful non-admin failure (FR-20 groundwork)
  - T0.6 Parallel-walk spike: PoolTasks + shareable extern, bounded threads
- **US-0.3** As a user, the repo explains what FaislaDisk is and promises,
  so expectations are honest from day one.
  - T0.7 README/LICENSE/TRADEMARK/CONTRIBUTING/REQUIREMENTS/BACKLOG (Lane 2)
  - T0.8 ADRs: language pin, SoA index, elevation split, clean-room (Lane 3)
- **US-0.4** As developer, core domain types + verdict engine exist with
  tests, so every later lane builds on one vocabulary.
  - T0.9 Types: sizes (logical/allocated/reclaimable), verdict, scan snapshot
  - T0.10 Verdict rules + protected-set tests (FR-17–FR-19)
- **US-0.5** As developer, the MFT parser prototype survives synthetic
  records, so corrupt-input behaviour is proven before real volumes.
  - T0.11 Byte-offset record parser + fixup validation (NFR-08)
  - T0.12 Synthetic fixtures: valid, `BAAD`, fixup mismatch, truncated
- **US-0.6** As developer, CLI surface + i18n skeleton exist, so strings are
  externalised from day one (NFR-11).
  - T0.13 CLI spec (commands/flags/exit codes, FR-13); `locales/en`, `locales/ur-roman` seed strings
- **US-0.7** As developer, QA harness exists before features, so parity and
  edge behaviour are measurable from Sprint 1.
  - T0.14 Edge corpus list + property-test plan (Spec §6.4, §6.6)
  - T0.15 Benchmark harness skeleton + protocol doc (NFR-14)
- **Gate G0:** spikes pass or documented blocker + workaround; go/no-go
  recorded in `docs/adr/`. HEC deadline (31 Dec) stays Zefi's priority;
  Sprint 0 needs his time only for T0.3's on-PC run.

## Sprint 1 — CLI walk scanner core (Phase 1a)

**Epic E1: Read-only parallel walk with correct accounting.**

- **US-1.1** As a user with a full C:, I run `faisladisk scan C:\` without
  admin and see where space went, sorted by allocated size.
  - T1.1 Work-stealing parallel walker, bulk enumeration, ≤4 threads (FR-01)
  - T1.2 Allocated vs logical size via Win32 FFI; `--allocated|--logical` (FR-02)
  - T1.3 SoA index + aggregation, O(n), iterative; memory budget check (NFR-04)
  - T1.4 Top-folders output: size, %, items; scan summary line (FR-05, FR-10)
- **US-1.2** As a user, totals are trustworthy: hardlinks, junctions, and
  cloud files are not double-counted or followed.
  - T1.5 Hardlink dedup via file ID; badge + link count (FR-03)
  - T1.6 Reparse-point leaf handling; placeholder detection, no hydration (FR-04)
  - T1.7 Inaccessible/locked accounting + partial labelling; exit codes (FR-13, FR-14)
- **US-1.3** As a user, long paths and Urdu/emoji names just work.
  - T1.8 `\\?\` long-path handling; lossless UTF-16 names (FR-15)
  - T1.9 Fixtures: hardlinks/junctions/long-path/Unicode golden totals (Lane 7)

## Sprint 2 — CLI views, export, alpha release (Phase 1b)

**Epic E2: Useful answers + first portable alpha.**

- **US-2.1** As a user, I can ask "what's biggest / what type / find X".
  - T2.1 `largest` with ext/min-size/older-than filters, bounded heap K=1000 (FR-06)
  - T2.2 `types` breakdown (FR-07); `search` glob + filters (FR-08)
  - T2.3 `--depth/--top/--min-size/--exclude` on `scan`; `--bytes`, `NO_COLOR` (FR-13)
- **US-2.2** As a developer-user, I can pipe results into scripts safely.
  - T2.4 JSON export; CSV export with injection escaping + path warning (FR-09)
  - T2.5 `doctor` command (FR-11); `bench` JSON timings + peak RAM (FR-12)
- **US-2.3** As a user, big items tell me if they're safe to delete.
  - T2.6 Verdicts + reasons in CLI output, EN + Roman Urdu (FR-17–FR-19)
  - T2.7 Unknown-space reconciliation line (FR-16)
- **US-2.4** As Zefi, I can publish an honest unsigned alpha.
  - T2.8 Parity run vs WinDirStat/WizTree non-admin on N4200; receipts in `bench/` (NFR-03, NFR-14)
  - T2.9 Portable ZIP + `SHA256SUMS.txt`; README build section filled in (NFR-06)
  - T2.10 MVP acceptance checklist (REQUIREMENTS.md) signed off item by item

## Later phases (coarse — refine one sprint ahead)

- **Sprints 3–5, Phase 2 MFT engine (E3):** elevated helper + UAC explainer
  (FR-20, NFR-10); `$MFT` bootstrap/runlist streaming; attribute walk (ADS,
  resident, extension records, attribute lists); tree reconstruction, orphan
  + system buckets; auto-fallback matrix; fuzz campaign; parity + speed
  gate vs WizTree/WinDirStat on N4200, published incl. losses.
  **Gate G2:** parity within 0.1%, within 2× WizTree median, else reposition.
- **Sprint 6, Phase 3 USN cache (E4):** index persistence + journal
  checkpoint; delta replay with record re-read; wrap/ID invalidation;
  snapshot compare (FR-21, FR-22). *(May swap with GUI if Zefi reprioritises.)*
- **Sprints 7–9, Phase 4 GUI (E5):** `pkg/ui` spike on Intel HD 505 first;
  drive cards, scanning w/ cancel, tree+treemap+inspector, tabs, verdict
  icon+text, dark/light, 1366×768 (FR-23, NFR-15); screenshots/GIF.
- **Sprint 10+, Phase 5 Cleanup (E6):** Cleanup Basket, blocklist + TOCTOU
  revalidation, Recycle-Bin-only delete, audit log, restore tests (FR-24);
  duplicates (content hash), Explorer menu, winget, SignPath signing (FR-25).
  Own safety gate; Zefi sign-off required.

## Risks tracked in backlog

Blood breaking changes (pin, NFR-12) · FFI gaps for ioctls (T0.5 decides) ·
MFT complexity (fixtures + parity gate) · SmartScreen/AV false positives
(ZIP+hashes, honest docs, never disable protections) · scope creep (phase
gates, non-goals list) · HEC/coursework conflicts (5–8 hrs/week cap,
resumable sprints). Kill/pivot criteria: Spec §8, gates G0 and G2.
