# FaislaDisk — Alpha Readiness Checklist

**Date:** 28 Dec 2026 (Sprint 2, docs lane). **Rule:** no alpha claim
without evidence. "Done" needs a pointer to proof; anything requiring
Windows/NTFS/N4200 is blocked until the GitHub → CI → N4200 chain runs,
however good the Linux evidence is. Parent/Zefi sign off each item;
this file is the record (backlog T2.10).

## 1. MVP acceptance status (REQUIREMENTS.md, 10 items, on N4200)

| # | Criterion (short) | Status | Evidence / blocker |
|---|---|---|---|
| 1 | `scan C:\` non-admin completes, count/time/method/top folders by allocated | **Partial** | Walker parity-exact on Linux synthetic tree (`tests/integration/RESULTS_SPRINT1.md`); merged `app/` scan is Sprint 2's job. Allocated size not yet reported (logical, labelled); C:\ on N4200 blocked on Windows build |
| 2 | Totals vs WinDirStat/WizTree ≤0.1% count, ≤0.05% allocated, differences categorised | **Blocked** | No Windows binary, no real-drive run. Parity protocol ready (`bench/BENCHMARK.md`); needs GitHub CI artifact + N4200 session |
| 3 | Hardlink allocated once; junction/cloud not followed/opened, online-only | **Partial** | Hardlink dedup exact (8,192 B delta, 3-link logic in core tests); symlink leaves proven. Junction/cloud-placeholder/ADS need NTFS fixtures — untested |
| 4 | `largest`/`types`/`search` correct on fixtures, golden totals | **Partial** | Walker top-10 largest proven; `types`/`search` + filters are Sprint 2 merge scope, golden totals from `gen_test_tree.py` manifest ready |
| 5 | `--json`/`--csv` round-trip, CSV injection escaping | **Partial** | Export spike 10/10 tests + Python parse-back (Urdu, quotes, control chars, `=cmd` guard, BOM+CRLF). Must re-prove through merged `app/` binary |
| 6 | Denied/locked counted+labelled; exit 0/1/2; stdout pipe-clean | **Partial** | Exit codes proven in CLI scaffold (10/10); skipped+counted implemented in walker. Locked/permission-denied not live-tested (VM root bypasses chmod); Windows semantics untested |
| 7 | Long path >260 + Urdu/emoji names, no crash/corruption | **Partial** | 438-char deep path + Urdu/emoji names pass on Linux fixture. Windows `\\?\` long-path + UTF-16 round-trip blocked on FFI/CI; non-UTF8 names (`list_lossless`) not yet wired |
| 8 | Peak RAM <150 MB, `bench` JSON timings, zero writes/network verified | **Partial** | ~15 MB peak RSS on VM synthetic (not N4200, not 600k files); bench harness smoke-tested, `bench` command not built; read-only/no-network by design, not yet verified by observation (strace/ProcMon) |
| 9 | Verdicts never mark protected set deletable; EN + Roman Urdu reasons | **Partial** | 50/50 rules ported, 51 asserts incl. bypass cases; locales 165/165 parity. Rendering verdicts in merged CLI output is Sprint 2 scope |
| 10 | Portable ZIP + SHA-256 published as unsigned alpha; README honest | **Blocked** | ZIP/release workflow drafted + YAML-validated (`.github/workflows/release.yml`), winget template ready. Nothing published; README still Sprint-0-stale (exact fix drafted in `SPRINT2.md` §5) |

**Score at Sprint 2 entry: 0 done / 8 partial / 2 blocked.** That is the
honest shape of a Linux-proven, Windows-unproven product. Sprint 2 can
close the Linux half of items 1/4/5/6/9; items 2/10 and the Windows half
of the rest wait on Sprint 3's critical path.

## 2. Alpha decision

### Linux dev-alpha — **possible after Sprint 2 merge, internal only**
- [ ] Merged `app/` binary passes Sprint 2 acceptance (`SPRINT2.md` §3)
- [ ] Integration script green against merged binary, results recorded
- [ ] ZIP/tarball + SHA-256 built locally, labelled `linux-x86_64-dev`
- [ ] Release notes (§6 draft) marked "developer preview, not the
      Windows product" — **do not market as the FaislaDisk alpha**;
      positioning is Windows/low-spec, a Linux alpha proves the engine,
      not the product

### Windows alpha — **blocked, in this order**
- [ ] Zefi claims GitHub org/repo `faisladisk` (`docs/GITHUB_SETUP.md`;
      username spelling `m-huzaifa-mughl` confirmed first)
- [ ] Push `main`; Linux CI green; Windows probe job output recorded
- [ ] CI questions Q3–Q6 answered; gated Windows build enabled
      (`windows-2022`, pinned Blood 0.0.25, `BLOOD_CPU=x86-64`)
- [ ] Artifact exe runs on Zefi's N4200 (no AVX2 crash; SmartScreen
      "More info → Run anyway"; protections never disabled)
- [ ] FFI allocated-size + reparse-tag wired and checked vs `fsutil`
- [ ] Parity run vs WinDirStat/WizTree non-admin on N4200; receipts in
      `bench/` incl. losses (NFR-03/14) — **publish gate**
- [ ] Portable ZIP + `SHA256SUMS.txt` from release workflow (draft
      release, human publishes); README updated per `SPRINT2.md` §5
- [ ] Release notes finalised from draft; version `v0.1.0-alpha` tagged

## 3. Packaging readiness

| Piece | State |
|---|---|
| Portable ZIP layout + SHA-256 mechanics | Drafted, YAML-validated (`packaging/PACKAGING.md`, `release.yml`) |
| Unsigned/SmartScreen guidance | Written (verify hash → Run anyway; never disable protections) |
| Code signing | SignPath Foundation route documented; needs public repo + releases first |
| winget `Zefi.FaislaDisk` | Manifest template ready; submission is Phase 5+, after alpha proves out |
| Domain/handles | Unclaimed (faisladisk.com etc. looked unregistered 28 Dec); claim before public alpha announcement |

## 4. Sign-off

- [ ] Parent integration verification (build + tests + demo scan) — date/commit:
- [ ] Zefi alpha decision (Linux dev-alpha / wait for Windows) — date:
- [ ] MVP items re-scored after Sprint 2 merge — new score: __ / 10 done
