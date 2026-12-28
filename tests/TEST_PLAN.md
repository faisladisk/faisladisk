# FaislaDisk — Test Plan

Status: Sprint 0 (QA strategy). Source of truth for requirements:
`~/workspace/your_files/DiskBlood_Spec_v1.md` §6.4, §6.6, §7 and the phase
exit gates in §8. Companion files: `edge_corpus.md` (enumerated cases),
`gen_test_tree.py` (synthetic fixture + manifest), `../bench/BENCHMARK.md`
(parity + timing protocol), `../bench/bench_harness.py` (timing harness).

## Principles

1. **Parity before speed.** No timing result is reported, and no "fastest"
   claim is made, unless the parity gate (§5) passes in the same mode
   (admin vs admin, non-admin vs non-admin).
2. **Never test on Zefi's real drive.** Fixtures are synthetic trees
   (`gen_test_tree.py`), scripted NTFS VHDs, or captured MFT record blobs.
   Real-drive runs are benchmark sessions (§7 of spec), not correctness tests,
   and are read-only until Phase 5.
3. **Read-only until Phase 5.** Every scan test asserts zero writes and zero
   network connections. Cleanup tests exist only from Phase 5 and run against
   disposable VHDs.
4. **Disk input is untrusted.** MFT bytes, filenames, and reparse data are
   adversarial inputs: bounds-checked parsing, fuzzing, no panic/hang on
   arbitrary bytes.
5. **Exact on synthetic, tolerant on real.** Synthetic fixtures must match
   manifest totals *exactly*. Real-drive parity uses the spec tolerances
   (counts ≤0.1%, allocated ≤0.05%, top-20 match) because live volumes churn.
6. **Clean-room.** WinDirStat is GPL: it is a black-box parity oracle only.
   No code, assets, or translated logic may be copied into tests or product.

## Test levels

| Level | What | Where it runs | Tools |
|---|---|---|---|
| L1 Unit | Pure functions: size formatting, verdict rules, path canonicalisation, runlist decoding, fixup validation, CSV escaping | CI (Linux + Windows runner), every commit | Blood `blood test`; Python reference tests for QA tooling |
| L2 Property | Invariants over generated inputs (see list below) with shrinking counterexamples | CI every commit (bounded iterations); nightly long run | Blood property tests + model checking |
| L3 Fixture | Scanner vs `gen_test_tree.py` manifest (exact totals); MFT parser vs captured/synthetic record blobs incl. corrupt fixtures | CI; fixture regenerated from seed, never committed as bulk data | `gen_test_tree.py --verify`, golden JSON |
| L4 Integration | End-to-end CLI scan of fixture tree/VHD: walk engine, MFT engine (elevated helper), export round-trip, cancellation, permission-denied trees | Windows runner (admin + non-admin jobs); Zefi's N4200 for smoke only | CLI `--json` output diffed vs manifest |
| L5 Parity | FaislaDisk vs WizTree 4.35 / WinDirStat 2.9.3, same volume/elevation, back-to-back | Zefi's PC benchmark sessions; VHD fixture on Windows runner where licences allow | `bench_harness.py`, parity checklist in BENCHMARK.md |
| L6 Perf | Cold/warm timing, peak RAM, exe size, cold start; regression vs previous release | N4200 (reference hardware); CI perf smoke is informational only | `bench_harness.py`, `--bench` JSON |
| L7 Chaos | Mutate files mid-scan, disconnect removable/network mid-scan, near-full disk, OneDrive placeholders with no-hydration assertion, locked files | Windows runner + manual N4200 checklist | Scripted mutator; hydration = placeholder state unchanged + zero reads of content |
| L8 Fuzz | Structure-aware MFT parser fuzzing; filename/path fuzzing for exports | Nightly + pre-release long campaigns; corpus in repo | See fuzzing plan below |

### Property invariants (L2, from spec §6.6)

- Allocated total = Σ allocated over unique records (hardlinks counted once).
- Unique folder total ≤ apparent folder total, always.
- Every live record appears exactly once: in the tree or the orphan bucket.
- A corrupt record never changes any other record's contribution.
- No arithmetic overflow for any record count/size combination (u64 checked).
- Cancellation yields a labelled partial result, never a silent complete one.
- Export → import round-trip preserves counts and exact UTF-16 names.
- Arbitrary input bytes never panic or hang (bounded iterations everywhere).
- Memory is O(input) with the stated cap (≤96 B/file retained target).

## Entry / exit criteria per sprint

Sprints map to spec phases. A sprint does not start until its entry criteria
hold; it does not close until exit criteria are evidenced (test output /
benchmark JSON committed under `bench/` receipts, including losses).

### Sprint 0 — Spikes (spec Phase 0)
- Entry: this test plan + edge corpus reviewed; fixture generator verified.
- Exit: toolchain/FFI/MFT-read spikes pass or blocker documented; edge corpus
  v1 complete; benchmark harness smoke-tested; go/no-go recorded.

### Sprint 1 — CLI walk scanner (spec Phase 1)
- Entry: Sprint 0 go; verdict-engine reference tests green.
- Exit:
  - L1/L2 green in CI; L3 exact match vs manifest at all three scales.
  - L4: permission-denied, locked-file, long-path, Unicode/Urdu-name cases
    from `edge_corpus.md` (walk-applicable subset) pass.
  - L5 non-admin parity vs WinDirStat/WizTree on Zefi's SSD within 0.1%
    counts; every material difference categorised.
  - Zero writes / zero network asserted during scan.
  - First portable ZIP published (unsigned alpha) with SHA-256.

### Sprint 2 — MFT engine (spec Phase 2)
- Entry: Sprint 1 exit; corrupt-fixture corpus seeded.
- Exit:
  - L3 MFT fixtures incl. ADS, sparse/compressed allocated, extension
    records, corrupt/`BAAD`/fixup-mismatch records: skip + count, no crash.
  - L8 fuzz campaign ≥24 h cumulative, zero unresolved crashes/hangs,
    regression corpus committed.
  - L5 admin parity: counts ≤0.1%, allocated ≤0.05%, top-20 folders match
    (near-ties excepted); unexplained >0.1% of used space blocks release.
  - L6: within 2× WizTree median on N4200 (gate), 1.5× is the product goal;
    peak RAM ≤200 MB at 1M files; benchmarks published including losses.
  - Auto-fallback to walk engine verified (non-admin, non-NTFS, corrupt MFT).

### Sprint 3 — USN cache / incremental (spec Phase 3)
- Entry: Sprint 2 exit.
- Exit: reopen-after-changes totals identical to fresh full scan on fixtures
  (exact) and within parity tolerances on real drive; stale-cache labelling
  tested; cache file treated as untrusted input (fuzzed); filenames in cache
  documented as private data, local-only.

### Sprint 4 — Treemap GUI (spec Phase 4)
- Entry: Sprint 2 exit (GUI may overlap Sprint 3 only if parity holds).
- Exit: GUI totals identical to CLI `--json` on same fixture (single source
  of truth); bidi/control-character filename rendering safe; EN + Roman Urdu
  strings complete; keyboard-only navigation; cold start <1 s on N4200;
  10k-rectangle treemap interactive on Intel HD Graphics.

### Sprint 5 — Cleanup (spec Phase 5)
- Entry: Sprints 1–4 exits; safety review of blocklist + TOCTOU design.
- Exit (all on disposable VHDs):
  - Blocklist bypass suite passes: `..\`, junctions, 8.3 names, long-path
    prefixes, case/trailing-dot/Unicode tricks, reserved names.
  - TOCTOU replacement tests: any identity mismatch aborts that item.
  - Recycle-Bin-only deletion; restore verified; reclaimable-vs-actual-freed
    measured and honest.
  - **Any unintended deletion in testing halts Phase 5** (spec §8 risk table).

## Fuzzing plan (MFT parser first)

- **Targets, in order:** (1) MFT record parser (fixup, attributes, runlists,
  attribute lists, extension records); (2) filename/path handling incl.
  exports; (3) cache/USN record parser (Sprint 3); (4) verdict-rule inputs.
- **Seeds:** valid records captured from synthetic NTFS VHDs + hand-built
  minimal records; structure-aware mutation (field-level: lengths, offsets,
  flags, runlist headers) preferred over blind byte flips, which mostly die
  at the fixup check.
- **Oracles:** no panic, no hang (per-input timeout), bounded allocation,
  totals invariant (corrupt record ⇒ skipped + counted, others unchanged),
  partial results labelled.
- **Cadence:** short campaign (≥10 min) on every parser change in CI;
  nightly ≥2 h; pre-release ≥24 h cumulative. Every crash/hang becomes a
  permanent regression fixture before the fix lands.
- **Corpus hygiene:** minimised reproducers only; no records from real user
  drives (filenames are private data).

## Defect policy

- Parity failures are release blockers, not bugs to triage later.
- A speed regression >10% median on the reference fixture blocks release
  unless explained and accepted in the benchmark receipt.
- Edge cases discovered in the wild are added to `edge_corpus.md` with a
  fixture before they are fixed (regression-first).
