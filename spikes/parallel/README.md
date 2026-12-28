# Spike: parallel folder-walk with PoolTasks (Sprint 2, Lane 6)

**Verdict: GO.** Blood structured concurrency works for the walk engine:
`std.sys.Fs` is usable inside `par_map` workers (no shareability blocker),
partials merge exactly, and 4 workers give a real speedup at scale.
Correctness (totals vs manifest / single-thread walker) is exact on every
tree tested, including a cross-worker hardlink.

## Build & run

```sh
cd spikes/parallel
../../toolchain/blood-0.0.25/blood check
../../toolchain/blood-0.0.25/blood test
../../toolchain/blood-0.0.25/blood build --release -o parallel-bin
./parallel-bin <path>   # exit 0 ok, 1 completed with skips, 2 cannot start
```

Blood 0.0.25 pinned. Release binary 498,456 bytes. `blood test` 3/3
(includes a merge test proving cross-partial hardlink subtraction).

## Design

- **Frontier expansion (main thread):** if the root has fewer than 8 child
  dirs (2 per worker — e.g. one huge `Users`), dirs are expanded on the
  main thread, accounting their files there, until 8 frontier dirs exist.
  A higher target (24, first attempt) never triggers on chain-shaped trees
  and expansion consumed the whole tree on the main thread
  (`frontier_dirs=0`, totals still exact) — caught and fixed.
- **Static partitioning:** frontier dirs round-robin into exactly 4 buckets,
  one `std.tasks.par_map` task per bucket under `provide { PoolTasks }`.
  At most 4 workers regardless of pool width (`pool_width` reported).
- **No shared mutable state:** each worker scans into its own `Partial`
  (counts, apparent/unique bytes, bounded top-10 largest, dir totals) and
  returns it by value — `Partial` (incl. `Set`/`Vec` fields) is Portable
  through `par_map`, verified by compilation + run.
- **Exact cross-worker hardlink dedup without retaining every file:**
  each Partial records first occurrences of multi-link files only
  (`nlink > 1` → `multi` list). Merge subtracts a size once per extra
  partial that counted the same file_id as unique. Single-link files are
  unique by definition, so dedup state stays tiny on real drives.
- Symlinks/reparse are leaves, unreadable entries skipped+counted,
  logical bytes only — identical semantics to `spikes/walk`.

Blood notes: `for` loops borrow elements, so bucket/frontier strings and
merge inputs need `.clone()` / `get_cloned(i)`; task code needs
`std.tasks.Tasks`, `main` provides `std.tasks.PoolTasks` and omits `Tasks`
from its own `needs` (per `blood guide concurrency`).

## Evidence (28 Dec 2026, this VM, 4 cores, warm cache)

Totals vs manifest and vs single-thread `spikes/walk` — **exact match**
(files, unique, dirs, symlinks, zero-byte, aliases, apparent, unique bytes)
on all three trees:

| Tree | Files | Apparent | Unique | Frontier | Single median | Parallel median |
|---|---|---|---|---|---|---|
| Default synthetic (seed 42) | 979 | 4,686,540,585 | 4,686,532,393 | 13 | 4.13 ms | 4.32 ms |
| Big synthetic (200 dirs × 200) | 40,001 | 74,351,570 | 74,351,200 | 200 | 118.72 ms | **54.22 ms (2.19×)** |
| Imbalanced (1 huge dir, 12 subdirs) | 1,201 | 1,200,005 | 1,200,005 | 12 (expanded) | — | totals exact |

Timing: 9 interleaved warm runs each, wall clock incl. process start,
median reported. At 979 files the scan is ~4 ms and parallelism is
overhead-neutral; at 40k files it is 2.19× on 4 cores (syscall-bound,
sub-linear as ARCHITECTURE §4 predicted). The big tree's hardlink alias
lives in a different top dir than its original, so cross-worker dedup is
proven live, not just in the unit test. Missing root / no args exit 2.

This is a Linux VM baseline, **not** an N4200 or Windows number — no speed
claim. Windows enumeration (`FindFirstFileExW` via shareable FFI) and
Defender/cache behaviour are the Sprint 3 unknowns.

## Limits / Sprint 3 design input

- Static round-robin buckets can imbalance when frontier subtrees differ
  wildly; Sprint 3 should use a work-stealing directory queue
  (`par_map_dynamic` over frontier dirs, or Channel-fed workers) per
  ARCHITECTURE §4, keeping the Partial-merge contract unchanged.
- Largest-folders list omits dirs expanded on the main thread (their
  subtree totals are split across frontier children); the SoA index in
  the real engine makes this moot.
- No cancellation yet: wire `scope_token()` for cooperative cancel →
  labelled partial snapshot (ARCHITECTURE §4).
- `Fs.list` not `list_lossless`; `/` path joining — same known limits as
  `spikes/walk`, resolved in the Windows FFI walk.
- Recursion depth = path depth per worker, same as single-thread spike.
