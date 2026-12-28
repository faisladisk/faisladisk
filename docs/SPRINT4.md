# FaislaDisk — Sprint 4 Plan: Windows FFI Enumeration + Allocated Size

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 4 = Phase 1d / Phase 2 bridge**,
ordered by Zefi 29 Dec 2026 (00:32 PKT): *"Sprint 4 chalao — Windows FFI
enumeration."* Sequence re-confirmed same night: speed/MFT first, GUI later
(Phase 4). Open-core direction noted (free MIT core, possible paid Pro later)
— no licence change this sprint.

**Entry state (proven, not claimed):**

- Sprint 3 integrated + pushed (local `eb6f65a`, GitHub `2fd3d28`): parallel
  walk (4 workers, chunked rounds) + stderr progress + `--quiet` + speed opts
  (kind-first stat, dedup only `nlink > 1`) live in `app/`; 43/43 Blood tests,
  QA 26 pass / 0 fail, synthetic parity exact (979 files, 4,686,532,393
  unique B), large tree 20,000 files median 0.030 s on the Linux VM (warm,
  not N4200, no speed claim).
- **Sprint 3 N4200 retest done:** new CI artifact scanned `D:\Downloads` in
  **21.470 s, 33,222 items, 7.0 GiB**, Roman Urdu verdicts correct
  (node_modules `[Mehfooz]`, installers `[Jaanch lein]`). Baseline was
  38.182 s / 37,907 items / 9.8 GiB single-threaded — per-item ~1.56× faster
  (1.01 → 0.65 ms/item), **but the tree changed and cache was warm**, so this
  is a direction receipt, not a clean benchmark or a ≥2× claim. The Sprint 3
  ≤ ~19 s target is therefore **not proven met**; the real number stands.
- Speed profiling (Sprint 3 Lane 3): per-entry `stat` = 93% of syscall time.
  Parallelism helped; the per-file stat is now the bottleneck.
- FFI design ready (`docs/FFI_ALLOCATED.md`, Sprint 3 Lane 4): enumerate each
  directory once via `GetFileInformationByHandleEx(FileIdExtdDirectoryInfo
  =0x13, 64 KiB buffer)` — every entry carries AllocationSize, EndOfFile,
  attributes, ReparsePointTag, 128-bit FileId, write time, name. ~11k
  syscalls vs ~130k per-file at Downloads scale; allocated + reparse arrive
  while the scan gets faster. Fallback ladder Extd 0x13 → IdBoth 0x0A →
  Full 0x0E → logical-only. **Design only — nothing has run on Windows yet.**
- MFT helper groundwork done (`docs/MFT_HELPER.md` + `spikes/mft-helper/`,
  tests 6/6): named-pipe protocol, helper takes zero commands, ADR-005
  same-binary `--elevated-helper`. Phase 2, not this sprint's build target.
- HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time only
  for the N4200 retest at the sprint gate.

> **Status honesty:** items below are *done* only when the parent build +
> tests + CI run prove them. Lane reports are claims until then.

## 1. Sprint goal (one sentence)

> **Replace the Windows walk's per-file stat with directory-batched FFI
> enumeration** so allocated size and reparse tags are reported for real —
> and the N4200 scan gets faster, not slower, for carrying them.

In scope: kernel32 FFI wiring in `app/` (Windows path; Linux walk unchanged),
`FileIdExtdDirectoryInfo` enumeration with the documented fallback ladder,
allocated bytes end-to-end (summary, largest, JSON/CSV, `allocated_source`
labelling — never fabricated, FR-02), reparse-tag → verdict flag wiring
(`is_reparse`/`is_cloud`, cloud placeholders never opened), hardlink dedup on
128-bit FileId, UTF-16/long-path handling, CI proof on `windows-2022`
(incl. FFI step promotion decision: 2 consecutive green → blocking),
N4200 retest receipt, docs/README truth update.
Out of scope: MFT engine itself (Phase 2 — helper protocol exists, wiring is
Sprint 5+), GUI (Phase 4), any delete, doctor/bench full FFI (AVX2/admin/
drive) beyond what enumeration needs, public alpha release (parity gate vs
WizTree/WinDirStat still pending), speed *claims* (receipts first).

## 2. Why FFI enumeration is the risk now

Two debts meet here. **Correctness:** allocated size is the product's primary
ranking size (spec: logical/allocated/reclaimable never conflated), yet the
app still reports logical only with `allocated_bytes: 0` unknown — MVP
criteria depending on allocated stay open, and the parity gate (allocated
within 0.05% of WinDirStat/WizTree) cannot even be attempted. **Speed:** the
stat-per-file walk costs 0.65 ms/item on the N4200; a full C: drive is still
minutes. Batched enumeration attacks both at once — one syscall per 64 KiB
of directory entries instead of list + stat per file — but it is also the
first real Win32 FFI surface in the shipped binary: `@ptr` buffers, UTF-16,
struct layout by byte offset, shareable extern across 4 workers. If Blood
0.0.25 cannot express this cleanly, ADR-001's pivot review re-opens. That is
exactly the Spiral bet: burn the riskiest unknown first.

## 3. Acceptance criteria (sprint exit; parent verifies, then ticks)

- [ ] **FFI enumeration live on Windows:** `app/` scan on `windows-2022` CI
      enumerates via `GetFileInformationByHandleEx` Extd (0x13); fallback
      ladder exercised or unit-proven (IdBoth → Full → logical-only, each
      step labelled, never silent); Linux build/tests unchanged and green.
- [ ] **Allocated reported, never fabricated:** summary + largest + export
      carry real allocated bytes on Windows with `allocated_source` stated;
      on Linux/fallback the unknown stays unknown (0 + label, FR-02).
      Allocated ≥ logical sanity holds per file except documented
      sparse/compressed/resident cases, counted not hidden.
- [ ] **Parity unmoved:** seed-42 totals exact through the Linux binary
      (979 files / 4,686,532,393 unique B); Windows CI scan of a known tree
      matches counts/logical bytes; hardlink dedup exact on 128-bit FileId;
      reparse points are leaves, never followed; cloud placeholders counted,
      never opened.
- [ ] **N4200 target:** `D:\Downloads` retest beats the Sprint 3 receipt
      (21.470 s / 33,222 items) on a per-item basis — target **≤ 0.45 ms/item**
      (≈ ≤15 s at current tree size) with allocated on. Same honesty rule:
      tree/cache caveats recorded with the number; if the target misses,
      publish the real number and the reason — never adjust the target after
      the fact, never claim ≥2× from a changed tree.
- [ ] **CI green + FFI promotion decided:** Linux + Windows gated build
      green with FFI enumeration; smoke (version/help/JSON/Roman Urdu/error
      codes) passing; artifact produced. If the FFI step is green on two
      consecutive runs, `continue-on-error` drops; if red, the log feeds the
      ADR-001 pivot review. Decision written down either way.
- [ ] **N4200 retest:** Zefi downloads the artifact, hash-verifies first,
      runs `--version` + `scan D:\Downloads --lang ur --top 10`; no AVX2
      crash (`0xc000001d` absent), progress visible, allocated column
      present, time + item count recorded against the 21.470 s receipt.
- [ ] **Safety invariants hold:** read-only (no write/delete symbol in the
      FFI surface), no network, unknown ⇒ Review, protected-set tests green.
- [ ] All Blood tests green in `app/`; integration QA re-run, results
      appended to `tests/integration/`.
- [ ] README/docs match reality at sprint exit (Sprint 3 numbers with
      caveats, no stale claims).

## 4. Lane map (8 lanes, one owner per directory)

| Lane | Owns | Deliverable |
|---|---|---|
| 1 FFI enumeration core | `app/` FFI module | Extd enumeration + fallback ladder, byte-offset parsing |
| 2 Walker integration | `app/walk.blood` | Windows path swap, totals identical, progress kept |
| 3 Allocated end-to-end | `app/main.blood`, export | allocated in summary/largest/JSON/CSV + source label |
| 4 Reparse/cloud verdicts | `app/core.blood` wiring | tag → `is_reparse`/`is_cloud`, never-open proof |
| 5 QA + parity fixtures | `tests/`, `bench/` | known-tree Windows receipts, allocated sanity cases |
| 6 CI/DevOps | `.github/workflows/` | FFI step promotion, artifact + smoke with allocated |
| 7 i18n/help | `locales/`, `app/i18n.blood` | allocated/source strings EN + Roman Urdu, key parity |
| 8 Docs/governance | `docs/`, `README.md` | this file, README truth, risk register |

Parent integrates, builds, verifies; contract changes need a parent
decision + doc update in the same sprint.

## 5. Honest gaps (carried, not hidden)

- Allocated parity vs fsutil/WizTree/WinDirStat **unproven** until a real
  NTFS comparison run; ADS, resident files, WOF/CompactOS, dedup accounting
  are specified in `FFI_ALLOCATED.md`, not yet measured.
- Sprint 3 speed receipt is confounded (tree shrank 9.8 → 7.0 GiB, warm
  cache); no ≥2× or "fastest" claim exists. Clean cold/warm median-of-5
  receipts belong to the parity gate, on the N4200.
- Junction/cloud-placeholder/ADS behaviour still untested on real NTFS
  fixtures; `DirEntry.kind` unknown ⇒ `others` caveat from Sprint 3 stands
  until FFI attrs replace it on Windows.
- `types` still does a second full walk; progress not wired there.
- `release.yml` still local-only (GitHub App cannot write workflow files);
  no public download yet — CI artifacts only, 14-day retention.
- Local git history and GitHub history diverge (snapshot push + web edits);
  reconcile before any PC git push, never force-push blindly.
- Blood remains pre-alpha; pin 0.0.25 holds, upgrades only between sprints
  with a full test pass. GUI stays Phase 4; open-core/paid is a direction,
  not a sprint deliverable.

## 6. Sprint 5 preview (refine at Sprint 4 gate)

1. Parity run vs WinDirStat/WizTree on N4200 (counts 0.1%, allocated 0.05%)
   → alpha publish gate decision.
2. MFT helper wiring (ADR-005): elevated same-binary helper, volume proof,
   record streaming into the parser — Phase 2 start.
3. Doctor/bench full FFI (AVX2 via `IsProcessorFeaturePresent`, admin,
   drive type/free space).
4. Repo hygiene: branch protection, topics, fixtures regeneration,
   `release.yml` upload, open-core boundary doc if Zefi confirms.
