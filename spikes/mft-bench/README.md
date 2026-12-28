# Spike: MFT `mft_build` optimisation bench (Lane F)

Deterministic synthetic $MFT-like record set + in-process timing of the
**real** `app/mft.blood` `mft_build`, so optimisation lanes get
before/after numbers on Linux without a Windows volume, admin rights,
or Zefi's N4200. VM numbers rank optimisations; they do **not**
predict N4200 seconds (same caveat as `spikes/speed`).

## How it stays honest

- `mft.blood` in this folder is a **verbatim copy of `app/mft.blood`**
  (namespace line only, SHA-256 in its header), rewritten by
  `bench/mft_bench.py` on every run. Never hand-edit it; edit
  `app/mft.blood` and re-run. `--check-sync` fails if the copy is
  stale. (Filename is `mft.blood`, not `mft_under_test.blood`: Blood's
  package loader silently ignores underscore filenames — `blood check`
  passed, `blood build` then reported unbound names.)
- `types.blood` copies `WalkEntry`/`WalkDirTotal` field-for-field from
  `app/walk.blood`, the only sibling types `mft.blood` references.
- The copied file brings its 21 app tests with it; `blood test` here
  runs those + 2 generator tests (23/23 at baseline).
- Every run prints a summary **checksum** (counts, byte totals,
  largest/top-folder sizes + path lengths). It must match across runs
  and across before/after; a mismatch means semantics changed and the
  ratio is not a pure speedup (harness exits 1).
- Generation and the `records.clone()` handed to `mft_build` are timed
  separately and **excluded** from `build_us` (the app moves its
  records in; clone is bench scaffolding, reported for scale).

## Synthetic shape (defaults)

740,000 records (well-used Windows C:), Downloads subtree 33,216
descendants (Zefi's `D:\Downloads` receipt: 33,216 items). Quotas of
the non-Downloads remainder: Windows 36%, AppData 20%, Program Files
13%, (x86) 9%, ProgramData 6%, source 5%, Documents 4%, media 3%,
Public/Desktop 2%, misc 2%. Depth-shaped branching (wide shallow
WinSxS-like, deep AppData/node_modules-like; Downloads ~14.3% dirs vs
14.5% real: 5,508/37,907 in `spikes/speed`), max depth ~14. Records
are **shuffled before record numbers are assigned**
(`record_number` == MFT index, parents scattered) so no optimisation
wins by assuming parent-first order. Sprinkled: DOS aliases ~25%,
hardlink extra names ~0.4%, reparse/cloud ~0.15%, zero-byte ~5%,
resident small files (allocated 0), extension/not-ok file records
~0.1% each, orphans ~0.02%, attr-list flags ~1%, metadata records
0–15 (root = 5). File sizes bucketed to ~380 KB mean (248 GB logical
at 740k; Downloads ~14 GB — fatter than Zefi's 9.8 GiB, noted).

Scenarios per process: `volume` = `mft_build(records, [], "C:\\", 30)`;
`downloads` = same 740k records, root `Users\Zefi\Downloads` — the
case that pays full-volume passes for a 33k answer, and the one
subtree optimisations should move.

## Run

```sh
# Baseline / current code (sync + build + 5 runs + 1 warmup)
python3 bench/mft_bench.py --runs 7 --save bench/receipts/<date>_mft-before.json

# Before/after in one session, ABBA-interleaved (preferred on this
# shared VM; save the old binary BEFORE editing app/mft.blood)
cp spikes/mft-bench/mft-bench-bin /tmp/mft-bench-before
# ...optimise app/mft.blood...
python3 bench/mft_bench.py --runs 7 --compare-bin /tmp/mft-bench-before

# Cross-session receipt comparison (weaker: machine state differs)
python3 bench/mft_bench.py --runs 7 --compare bench/receipts/<date>_mft-before.json

# Quick shape/scale probe, no rebuild
python3 bench/mft_bench.py --total 100000 --runs 3 --no-build
spikes/mft-bench/mft-bench-bin --total 740000 --scenario downloads

# Guards / tests
python3 bench/mft_bench.py --check-sync
python3 bench/test_mft_bench.py
cd spikes/mft-bench && ../../toolchain/blood-0.0.25/blood test
```

## Baseline (2026-12-28, this VM, shared load — see receipt)

Filled from `bench/receipts/2026-12-28_mft-baseline.json` after the
baseline run; medians of 7, warmup 1 discarded. Other MFT lanes were
running concurrently, so ranges are wide — re-run on a quiet VM (or
use `--compare-bin` ABBA) before quoting a ratio.

| Scenario | median | min | range | rec/s | files | dirs | checksum |
|---|---:|---:|---:|---:|---:|---:|---|
| volume `C:\` | **4,736.5 ms** | 4,040.8 | 2,530.9 | 156,233 | 652,168 | 88,053 | 17069653283289040080 |
| downloads subtree | **400.1 ms** | 373.6 | 255.2 | 1,849,325 | 28,545 | 4,723 | 3471797572169405037 |

Shape: 740,000 records, 88,053 dirs / 651,931 files, 905,168 names
(162,579 DOS aliases, 2,605 hardlinks, 973 reparse), max depth 14,
depth peak at 8. Gen median 1,645.8 ms and clone median ~382/334 ms
excluded; wall/process median 7.56 s; peak child RSS 640.1 MB.
`app/mft.blood` sha256 `fb30749a86e0…` (full hash in receipt).
Reading: a Downloads answer costs 400 ms because it still passes over
all 740k records; a volume answer costs 4.7 s on this VM — ancestor
accumulation + full-path materialisation + sorting every file are the
suspects the optimisation lanes are chasing. Re-baseline on a quiet
VM before quoting ratios; ABBA `--compare-bin` is the ratio path.

## Caveats

- Synthetic ≠ NTFS: no $MFT read/parse cost (`mft_parse_chunk` not
  timed), no fixup/runlist work, name lengths and size distribution
  are approximations. It ranks `mft_build` changes only.
- Peak RSS at 740k is dominated by the record set + clone + builder
  maps/paths; the harness reports peak child RSS per session.
- No speed claim from these numbers (BENCHMARK.md parity gate first);
  the N4200 + WizTree/WinDirStat gate remains the claim path.
