# FaislaDisk — Benchmark Protocol

Claims discipline from spec §7. The point of this document: any number we
publish must survive a sceptical reader re-running it. **Parity gate first —
speed claims are void unless it passes.**

Reference hardware: Zefi's PC — Intel Pentium N4200 (no AVX2), 8 GB RAM,
256 GB SanDisk SSD, Intel HD Graphics. Low-spec-first is the positioning;
numbers from faster machines are supplementary and labelled as such.

## The parity gate (run before any timing is trusted)

Same volume, same elevation mode (admin vs admin; non-admin reported
separately), back-to-back, pinned versions (WizTree 4.35, WinDirStat 2.9.3,
FaislaDisk build hash recorded):

| Check | Tolerance |
|---|---|
| File count | within 0.1% |
| Folder count | within 0.1% |
| Total allocated bytes | within 0.05% |
| Top-20 folders by allocated | identical set (near-ties excepted, documented) |
| Synthetic fixture (`gen_test_tree.py`) | **exact** manifest match — no tolerance |

Every material difference is categorised before timing proceeds:
hardlinks / ADS / cloud placeholders / sparse / compressed / metadata /
inaccessible / corrupt records / live churn. **Unexplained difference
>0.1% of used space, or any unexplained top-20 mismatch, blocks release**
and voids the session's timings.

Accounting definitions must match before comparing: allocated (on-disk,
summed across streams, hardlinks once per record) is the primary metric;
logical and reclaimable are reported separately and never substituted.

## Fixed conditions (recorded in every receipt)

- Pinned tool versions + build hashes; portable builds where available.
- Same drive/volume; free space and file count recorded before the session.
- AC power; Windows power plan recorded; other apps closed.
- Defender **on**, state recorded (never advise disabling protections).
- No installs/updates mid-session; background load noted if abnormal.
- FaislaDisk built with `BLOOD_CPU=x86-64` (N4200 has no AVX2) — build
  config recorded, since it affects both correctness and speed.

## Timing definitions

- **Headline: click-to-results** (process start → results usable).
- Scan-only time reported alongside; export (CSV/JSON) timed separately and
  never folded into scan time.
- FaislaDisk `--bench` emits per-phase JSON (read / parse / tree / aggregate /
  layout / render) so bottlenecks are attributable, not guessed.
- Record per run: wall time, peak private bytes/RAM, CPU time, item counts,
  totals, mode (admin/non-admin), cache state (cold/warm), versions.

## Cold vs warm

- **Cold** = first run after reboot. One tool per reboot; rotate tool order
  across 3 sessions; 5 min idle after boot before the run. The harness
  cannot manufacture cold state — `--mode cold` only labels.
- **Warm** = 5 runs per tool, **interleaved ABBA** (A B B A A B…) so thermal
  and background drift hit both tools equally. `bench_harness.py --compare`
  does this in one session.
- Report **median + min + range** for every tool/mode. Never best-run alone,
  never a mean without the median.

## Claim rules

- "Fastest on Zefi's PC" only if FaislaDisk's median beats **both** WizTree
  and WinDirStat, cold **and** warm, same mode, parity gate passed.
- Otherwise report the honest ratio with context, e.g. "1.3× slower than
  WizTree, 4× less RAM" — still a good low-spec story.
- Phase gates (spec §8): Sprint 1 walk totals within 0.1% non-admin;
  Sprint 2 MFT scan within **2× WizTree median** (gate), 1.5× product goal;
  peak RAM ≤200 MB at 1M files; exe ≤10 MB; cold start <1 s.
- Re-run at each phase gate. Publish raw runs in `bench/` receipts,
  **including losses**. A receipt with only wins is marketing, not data.

## Receipt format

One JSON per session from `bench_harness.py --json-out`, plus a short
Markdown note: date, hardware, versions/hashes, conditions checklist,
parity-gate result with categorised differences, cold/warm tables
(median/min/range), RAM, and the claim (if any) the data supports.
File naming: `bench/receipts/YYYY-MM-DD_<mode>_<tools>.json`.

## Harness usage

```powershell
# Warm, interleaved FaislaDisk vs WizTree (5 runs each, ABBA)
python bench_harness.py --runs 5 --mode warm --warmup 1 `
  --label faisladisk --compare-label wiztree `
  --compare "WizTree64.exe C:\ /export=C:\temp\wiz.csv" `
  -- faisladisk.exe scan C:\ --json

# Single tool, cold session (first run after reboot; one tool only)
python bench_harness.py --runs 1 --mode cold --label faisladisk `
  --json-out receipts\2026-01-15_cold_faisladisk.json `
  -- faisladisk.exe scan C:\ --json
```

Notes: on Windows the harness cannot read child peak RSS (reported `null`);
take peak private bytes from FaislaDisk `--bench` JSON / Task Manager
sampling and record it in the receipt note. Exit code 1 from the harness
means at least one run failed — investigate before publishing anything.

## MFT build micro-bench (synthetic, Linux)

`bench/mft_bench.py` times `app/mft.blood`'s `mft_build` (synced
verbatim into `spikes/mft-bench/`, checksum-parity checked) on a
deterministic synthetic 740k-record volume with a 33,216-item
Downloads subtree: volume-root and Downloads-subtree scenarios,
median/min/range, ABBA `--compare-bin` for before/after in one
session. It ranks MFT optimisation changes only — no parse/IO cost,
no N4200 prediction, no claim without the parity gate above.
See `spikes/mft-bench/README.md`.
