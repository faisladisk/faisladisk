# FaislaDisk — Sprint 3 Plan: Speed + Progress

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 3 = Phase 1c**, ordered by Zefi
29 Dec 2026 (00:19 PKT): *"Sprint 3 chalao — parallel walk + progress + speed."*
**Entry state (proven, not claimed):**

- Sprint 2 merged: `faisladisk scan/largest/types` end-to-end in one Blood
  binary, 38/38 tests, synthetic-tree parity exact (979 files,
  4,686,532,393 unique B), Roman Urdu output working.
- **Windows CI proven:** run #11 Success (Linux 11s, Windows gated build 42s),
  artifact `faisladisk-windows-x64-670d792…` (222 KB ZIP), exe 467,968 bytes,
  Blood 0.0.25 pinned, `BLOOD_CPU=x86-64`. Q3 (install), Q4 (runner),
  Q6 (Windows check/test) all proved on the runner.
- **First real scan on Zefi's Pentium N4200:** hash matched CI summary,
  `faisladisk 0.1.0-alpha` ran with no AVX2 crash, and
  `scan D:\Downloads --lang ur --top 10` completed: **37,907 items,
  32,399 files, 9.8 GiB, 38.182 s** single-threaded walk, verdicts +
  Roman Urdu correct, read-only confirmed ("Sirf scan hua hai").
- HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time
  only for the N4200 retest at the sprint gate.

> **Status honesty:** items below are *done* only when the parent build +
> tests + CI run prove them. Lane reports are claims until then.

## 1. Sprint goal (one sentence)

> **Make the walk fast and visible on low-spec hardware** — parallel walk
> (≤4 threads) merged into `app/`, live progress on stderr, and a measured
> speed receipt on a Downloads-class tree — without moving a single total.

In scope: parallel walker merge (from `spikes/parallel/`, GO verdict:
40,001 files 118.7 ms → 54.2 ms = 2.19× on the Linux VM), progress
indicator (stderr, ≤4/s, 2/s low-spec, no fake %), Ctrl+C partial-result
behaviour, doctor/bench groundwork if lanes allow, FFI spike promotion
check (non-blocking step green twice → blocking), docs/README truth update.
Out of scope: MFT engine (Phase 2), GUI, any delete, allocated-size
reporting (FFI wiring is Sprint 4 unless it lands free), public alpha
release (parity gate vs WizTree/WinDirStat still pending), speed *claims*
(receipts first, claims only after parity gate).

## 2. Why speed is the risk now

The first N4200 scan took **38.2 s for ~38k items** (~1,000 items/s).
A full C: drive (~600k files assumed) would take ~10 minutes single-threaded
— unusable, and silent (no progress) the whole time. Spec Phase 1 target is
15–40 s cold for a full drive walk; parallel walk is the first step, MFT
(Phase 2) is the real answer. Sprint 3 must prove the parallel design holds
on Windows + N4200, not just the Linux VM spike.

## 3. Acceptance criteria (sprint exit; parent verifies, then ticks)

- [ ] **Parity unmoved:** seed-42 default tree totals exact through the
      parallel `app/` binary (979 files / 4,686,532,393 unique B);
      hardlink dedup exact across workers; symlink leaves never followed;
      skipped counted, exit codes 0/1/2 unchanged.
- [ ] **Downloads-class target:** a ~38k-item tree scans in **≤ 15 s** on
      the Linux VM benchmark (median of 5, warm) and the N4200 retest of
      `D:\Downloads` beats the 38.2 s baseline by **≥ 2×** (≤ ~19 s),
      same totals (37,907 items / 9.8 GiB, allowing for files changed
      since). If the target misses, publish the real number and the reason
      — never adjust the target after the fact.
- [ ] **Progress visible:** stderr progress (items + elapsed, ≤4 updates/s,
      2/s low-spec), stdout stays pipe-clean, `--json` output unaffected,
      `NO_COLOR`/non-TTY respected, no fake percentage.
- [ ] **Cancellation:** Ctrl+C stops promptly and reports partial results
      as partial (exit 1), never as a complete scan.
- [ ] **CI green:** Linux + Windows gated build both green with the
      parallel walker; smoke (version/help/JSON/Roman Urdu/error codes)
      still passing; artifact produced.
- [ ] **N4200 retest:** Zefi downloads the new artifact, hash-verifies
      first, runs `--version` + `scan D:\Downloads --lang ur --top 10`;
      no AVX2 crash (`0xc000001d` absent), progress visible, time recorded
      against the 38.2 s baseline.
- [ ] **FFI promotion decision recorded:** if the non-blocking kernel32
      spike step is green on two consecutive CI runs, promote it to
      blocking; if red, log feeds the ADR-001 pivot review and Sprint 4
      FFI plan. Either way the decision is written down, not assumed.
- [ ] All Blood tests green in `app/`; integration script re-run vs the
      parallel binary, results appended to `tests/integration/`.
- [ ] README/docs match reality at sprint exit (no stale Sprint 0 text).

## 4. Lane map (8 lanes, one owner per directory)

| Lane | Owns | Deliverable |
|---|---|---|
| 1 Parallel walk | `app/walk.blood` | ≤4-thread work queue merged, totals identical |
| 2 Progress + cancel | `app/main.blood` (render) | stderr progress, Ctrl+C partial |
| 3 FFI readiness | `src/ffi/` | spike promotion evidence, Sprint 4 wiring plan |
| 4 Doctor/bench | `app/` commands | `doctor`/`bench` or honest deferral note |
| 5 QA + benchmark | `tests/`, `bench/` | parity re-run, Downloads-class receipt |
| 6 CI/DevOps | `.github/workflows/` | CI green with parallel build, artifact |
| 7 i18n/help | `locales/`, `app/i18n.blood` | progress strings EN + Roman Urdu, key parity |
| 8 Docs/governance | `docs/`, `README.md` | this file, README truth, risk register |

Parent integrates, builds, verifies; contract changes need a parent
decision + doc update in the same sprint.

## 5. Honest gaps (carried, not hidden)

- Allocated bytes still **not reported** (logical only, labelled) until
  Win32 FFI wiring lands; MVP criteria depending on allocated stay open.
- No parity run vs WizTree/WinDirStat yet — **no speed claims** until the
  parity gate (counts within 0.1%, allocated within 0.05%) passes on the
  N4200 with published receipts, including losses.
- Junction/cloud-placeholder/ADS behaviour specified, still untested on
  real NTFS fixtures.
- `release.yml` still local-only (GitHub App cannot write workflow files);
  no public download yet — CI artifacts only, 14-day retention.
- Local git history and GitHub history diverge (snapshot push + web
  edits); reconcile before any PC git push, never force-push blindly.
- Blood remains pre-alpha; pin 0.0.25 holds, upgrades only between
  sprints with a full test pass.

## 6. Sprint 4 preview (refine at Sprint 3 gate)

1. Win32 FFI wiring: allocated size, reparse tags, UTF-16/Urdu + long
   paths behind the walker.
2. Parity run vs WinDirStat/WizTree on N4200 → alpha publish gate.
3. MFT helper groundwork (ADR-005 elevated-helper skeleton, volume data
   proof) — Phase 2 start.
4. Repo hygiene: branch protection, topics, README evidence section,
   fixtures regeneration, `release.yml` upload.
