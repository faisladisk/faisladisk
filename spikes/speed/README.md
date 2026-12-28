# Spike: walk speed profiling + optimisation prototype (Sprint 3, Lane 3)

**Baseline:** Zefi's N4200, `D:\Downloads` — 37,907 items, 32,399 files,
5,508 dirs, 9.8 GiB, **38.182 s** single-threaded (≈1.0 ms/item).
**This VM (4 cores, warm cache):** same-class trees scan in 80–200 ms
(≈3.6 µs/item) — ~280× faster per item. The gap is Windows/NTFS/Defender/
cold-cache/N4200, not Blood codegen. VM numbers rank optimisations;
they do **not** predict N4200 seconds.

## Benchmarks (11 interleaved warm runs, wall incl. process start, median)

| Tree | app `scan --top 10` | parallel spike (4 workers) | speed baseline | speed opt |
|---|---|---|---|---|
| gen_test_tree `--scale large` (24,019 files, 137 dirs) | 86.6 ms | 44.1 ms (min 32.6) | 85.1 ms | **78.3 ms** |
| Downloads-shaped (33,000 files, 5,555 dirs) | 199.2 ms | 117.3 ms (min 94.9) | 215.5 ms | **175.7 ms** |

Totals (files/unique/dirs/symlinks/zero/aliases/apparent/unique/top
folder) identical across app, parallel, baseline and opt on both trees,
and exact vs the large-tree manifest. `blood check` ok, `blood test` 2/2.

## Hotspots (evidence)

1. **Per-entry stat dominates.** strace on app/large: `newfstatat`
   24,160 calls = 93% of syscall time. `Fs.list` itself is getdents-only
   and `DirEntry` already carries `kind` — yet app stats *every* entry,
   including dirs/symlinks whose size it never uses. On Downloads shape
   that is 5,508 wasted stats (14.5% of items).
2. **Per-file dedup bookkeeping.** app formats `"${dev}:${low}:${high}"`
   and inserts into a `Set<str>` for *every* file, even `nlink == 1`
   (unique by definition). The parallel spike already avoids this.
3. **Per-file path clone.** `walk_account_file` clones the path before
   `consider_largest`, which usually discards it.
4. **Top-N linear min-scan per file** (top=30 default): real but minor
   next to stat; cached threshold removes it for free.
5. **Not hotspots:** dir-total sort (5.5k dirs, once), verdicts (top rows
   only), rendering. `types` does a *second full walk* — fold extension
   totals into the main walk before shipping types as a scan view.

User/sys split (Downloads-shaped, single run): baseline user 63 ms /
sys 136 ms → opt user **38 ms** / sys 136 ms. The opt wins are mostly
user-space (allocs/hash/clone); syscall time only falls via the skipped
dir/symlink stats (38,556 → 33,001 `newfstatat`).

## Prototype (`main.blood`, modes `baseline|opt`)

Opt = kind-first (stat files only, race-guarded), dedup only when
`nlink > 1`, no per-file clone, cached top-N threshold, trailing-slash
invariant (no `ends_with` per entry). Result: **~8% faster on large,
~12–18% on Downloads-shaped**, user time −40%. Same semantics; safe to
port into `app/walk.blood` (parent lane owns that merge).

## What actually moves the N4200 number (ranked)

1. **Parallel walk (Sprint 3 main lane):** 1.7–2.7× here; on the N4200
   expect ~2–2.5× if Defender/NTFS serialise less than feared →
   38 s → roughly **15–19 s**. Must be measured on the N4200.
2. **Windows FFI enumeration:** `FindFirstFileExW`
   (`FIND_FIRST_EX_LARGE_FETCH` + basic-info level) returns size/attrs
   in the enumeration itself — **zero per-file stat calls**, which is
   93% of syscall time here and likely the Defender trigger on Windows.
   This is the single biggest walk-mode win available; MFT remains the
   Phase 2 endgame (seconds).
3. **Opt prototype port:** ~10–15% single-threaded, free, do it with (1).
4. Progress indicator does not speed anything but ends the
   "screen khaamosh" problem Zefi hit; keep it stderr, ≤2/s low-spec.

`list_lossless`: not a speed lever (same enumeration, wider names);
adopt for correctness (non-UTF8 names), measure after.

## Caveats

- Shared VM, RAM-tight, warm cache only; medians noisy (parallel max
  113 ms vs median 44 ms). No cold-cache, Defender, NTFS or N4200 data.
- Downloads-shaped tree is sparse small files on ext4-like storage;
  real Downloads has deep app trees + big installers.
- Extrapolated N4200 figures are estimates to verify, not claims.
  No "fastest" claim until the parity gate (BENCHMARK.md) passes.

## Reproduce

```sh
cd spikes/speed
../../toolchain/blood-0.0.25/blood check && ../../toolchain/blood-0.0.25/blood test
BLOOD_CPU=x86-64 ../../toolchain/blood-0.0.25/blood build --release -o speed-bin
./speed-bin baseline <path>   # app logic
./speed-bin opt <path>        # optimised, identical totals
```
