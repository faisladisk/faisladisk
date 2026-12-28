# Sprint 1 Integration Results — Lane 6 (QA + Benchmark Baseline)

**Date:** 28 Dec 2026 · **Seed:** 42 · **Result: 36 PASS, 0 FAIL, 0 SKIP**
**Environment:** Linux VM (AMD EPYC 9D25 host, 4 vCPU, 7.8 GiB RAM,
kernel 7.0.0-58-generic, Python 3.12.3) — **NOT the Pentium N4200
reference hardware; no speed claim is supported by these numbers.**
Command: `python3 tests/integration/run_integration.py --seed 42 --blood-wait 5`
(trees in `/tmp`, deleted after; verified cleaned).

## Correctness — oracle vs manifest (exact, no tolerance)

| Tree | Files | Unique | Dirs | Symlinks | Items | Apparent logical B | Unique logical B | Zero-byte |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| small | 66 | 65 | 23 | 3 | 92 | 39,951,479 | 39,943,287 | 17 |
| default | 979 | 978 | 41 | 3 | 1,023 | 4,686,540,585 | 4,686,532,393 | 149 |
| big10x (hardlink replicas) | 9,790 | 978 | 420 | 30 | 10,240 | 46,865,405,850 | 4,686,532,393 | 1,490 |

Every value above matched the generator manifest exactly (small/default)
or the derived expectation (big10x: entries/apparent ×10, unique unchanged
because all replicas share inodes). Hardlink delta apparent−unique =
**8,192 B** at every scale, as designed. Generator skipped = 0.
Allocated (observed, `st_blocks`): default apparent 156,061,696 B /
unique 156,053,504 B — far below logical because the 4.5 GB huge file is
sparse; logical and allocated are never conflated.

## Blood walker (`spikes/walk/walk-bin`, 246,512 B) — landed during run

Exit 0, `key=value` output parsed and compared field-by-field to the
default-tree manifest: **all 7 fields exact** — files 979, unique_files
978, dirs 41, symlinks 3, zero_byte_files 149,
logical_bytes_apparent 4,686,540,585, logical_bytes_unique 4,686,532,393.
Also reported `others=0`, `skipped=0`, `hardlink_aliases=1`,
`elapsed_ms=4` (self-timed scan). This is the first end-to-end proof that
the Blood walk engine reproduces ground truth on the fixture, including
hardlink dedup, symlink leaves, Unicode names, deep path, and sparse
>4 GiB logical size.

## Benchmark baseline (warm, median of 5, 1 warmup discarded, startup included)

| Tool / tree | Median | Min | Max | Range | Mean | Peak child RSS |
|---|---:|---:|---:|---:|---:|---:|
| Python oracle, default (979 files) | 0.135037 s | 0.067399 | 0.272723 | 0.205324 | 0.156696 | 15,396,864 B |
| Python oracle, big10x (9,790 files) | 0.173131 s | 0.148839 | 0.177619 | 0.028780 | 0.169317 | 15,458,304 B |
| Blood walker, default (979 files) | **0.005908 s** | 0.004908 | 0.013826 | 0.008918 | 0.008382 | 15,335,424 B |
| Blood walker, big10x (9,790 files) | **0.076600 s** | 0.034482 | 0.078691 | 0.044209 | 0.062868 | 15,310,848 B |

Caveats, plainly: shared VM (ranges are wide; oracle-default range
0.205 s shows neighbour noise), warm cache only, Python oracle time is
mostly interpreter startup, big10x is hardlink replicas (same inodes,
cache-friendly), and none of this is N4200/Windows/NTFS. The useful
signal is only that the Blood walker is ~23× the oracle's wall time at
979 files and ~2.3× at 9,790 on this VM, with flat ~15 MB RSS — a
baseline to regress against, not a marketing number. First run of the
session (before the walker landed) gave oracle medians 0.136595 s /
0.264016 s, consistent within VM noise.

## Not covered here (still Sprint 1/2 exit items)

- Windows/NTFS behaviour: junctions, ADS, allocated bytes via Win32,
  OneDrive placeholders, reserved names, permission-denied/locked files.
- Real-drive parity vs WizTree/WinDirStat and any N4200 timing.
- Cold-cache runs (harness labels only; needs reboot sessions on the PC).
- `large` generator scale (24k files, ~3.4 GB real content) — deliberately
  not generated on this VM; big10x hardlink replication used instead.
