# mft-opt spike (MFT optimisation Lane B)

Reverse-depth folder aggregation prototype for `app/mft.blood`
`mft_build`. **No `app/*` files were edited** — this spike is the
design + proof; integration is a separate, reviewed step.

## Problem

`mft_build` builds folder subtree totals by walking every contribution
up the whole ancestor chain:

- `mft_accumulate_all` per file link: per ancestor level, 3 hash-map
  get+insert pairs (`folder_size/files/alloc`) + 1 `primary` get
  ≈ 7 map ops/level.
- `mft_accumulate` per reparse link and per directory's own index
  allocation: ≈ 3 map ops/level.

Cost `O(links × depth)` hash operations. The `app/mft.blood` header
already flags it: *"Cost O(records + links * depth); reverse-depth
aggregation is a later optimisation, semantics identical."*
Context: 740,864 records, 67.659 s on the N4200 (whole scan; the
aggregation share of that total is **not** yet measured — see Limits).

## Design

Prototype boundary = exactly what `mft_build` holds after its
unchanged filtering passes:

- `dirs`: in-tree real directories **including the scan root**, each
  with primary parent record, path, own index allocation.
- `links`: accepted canonical links only (state `IN`, dir aliases
  dropped): file links + reparse leaves, hardlinks once per link.

Contract (guaranteed by `mft_resolve_dir` state resolution): every
non-root dir's parent is root or another in-tree dir; every link's
parent is root or in-tree; parent graph acyclic, reaches root.
Orphan/cycle/outside links never reach aggregation in app code.

Fast algorithm (`aggregate_fast` in `main.blood`):

1. **Dense slots**: slot = index in `dirs`; three `Vec<u64>`
   accumulators (size/files/alloc) seeded with own allocation.
   Only hash map is record→slot, touched once per dir + once per link.
2. **Direct seeding**: each link adds to its immediate parent slot
   only — O(1)/link. Reparse: alloc only. File: logical + 1 + alloc,
   per link, so hardlink apparent semantics are unchanged.
3. **Depth**: memoised parent walk over the slot array; each dir is
   pushed onto a chain at most once ⇒ O(dirs), not O(dirs × depth).
4. **Counting sort** slots by depth (flat arrays, O(dirs + max_depth),
   no comparison sort), then **propagate** each dir's completed
   subtree totals into its parent slot, deepest first. Parent is
   exactly one level shallower, so all descendants have already
   propagated into a dir before it propagates upward. Root also
   receives propagation (naive accumulates into root too), so root
   totals match bit-for-bit; app code may skip that final add (root
   excluded from `top_folders`, its folder totals unread).

Equivalence: naive `subtree[d]` = own alloc + all descendant file
links + descendant reparse alloc + descendant dirs' own alloc. Fast
computes `direct[d] + Σ subtree[child]`, the same contribution set
partitioned by immediate parent. Only addition order differs; u64
addition is associative/commutative and real totals are bounded by
volume size, so results are exact.

Complexity: `O(links + dirs + max_depth)` steps; 1 map get + 3 array
read-modify-writes per link, 1 propagation (3 array RMWs) per
non-root dir. Memory ≈ 6 `Vec<u64>` × dirs = 48 B/dir, replacing
three hash maps.

`aggregate_naive` is adapted line-for-line from the `mft_build`
seeding loop + `mft_accumulate`/`mft_accumulate_all`/`mft_map_or_zero`,
with counters added (`rollup_steps`, `map_ops`, `depth_steps`).

## Evidence (Blood 0.0.25, `toolchain/blood-0.0.25/blood`, Linux)

- `blood check` ok. `blood test` (cache bypassed): **8/8 passed**.
  Every test asserts naive ≡ fast on **all** per-dir totals
  (record/path/size/files/alloc) and the full `top_folders` list:
  - sample tree mirroring `mft_t_sample_records` (hardlink in two
    branches, reparse leaf, zero-byte) with exact known values
    matching the app test asserts (Users 5110/3 files/alloc 24576…);
  - deep chain 500 dirs: naive 251,000 rollup steps vs fast 1,000;
  - wide tree 200 dirs × 500 files (100k links): identical,
    naive 200,200 steps vs fast 100,200 (depth 1 — smallest win);
  - deterministic pseudo-random tree 2,000 dirs / 20k links
    (reparse leaves, hardlink duplicates, zero sizes): identical,
    naive steps > 2× fast, naive map ops > 4× fast;
  - dirs arriving child-before-parent (root last): identical;
  - subtree root ≠ volume root, file directly in root;
  - hardlink twice in same parent + shared ancestor (apparent ×3);
  - root-only, empty dirs, size-tie path ordering, `top_n` cap.
- Release scale run (`main`, 20,001 dirs / 100,756 links, random
  tree): identical totals; naive 1,536,547 steps / 9,809,966 map ops
  vs fast 120,756 steps (= links + non-root dirs) / 140,757 map ops
  — 12.7× fewer steps, 69.7× fewer map ops at that depth mix.
  (This VM, not the N4200; counters are the portable evidence.)

## Integration plan for `app/mft.blood` (not done here)

1. In the dir-seeding loop, drop the three folder maps and the
   own-alloc `mft_accumulate`; assign each in-tree dir a slot
   (root = slot 0), push record/parent_record/own_alloc arrays.
   `summary.dirs`/`dir_allocated` accounting unchanged.
2. After seeding, resolve `parent_slot` per dir via slot map
   (1 get/dir). Depth + counting sort + propagation as prototyped,
   as a private helper taking the slot arrays.
3. Pass 3: replace `mft_accumulate` (reparse) and
   `mft_accumulate_all` (file) with direct adds to
   `slot_by[link.parent_record]` (1 get/link; parent guaranteed
   in-tree/root by the existing state filter — a `None` there is a
   bug, count `skipped` defensively rather than panic). All other
   pass-3 accounting (unique/apparent, largest, reparse/cloud)
   untouched.
4. Build `top_folders` from the arrays (path via existing `path_by`),
   same sort/tie-break/cap. Delete `mft_accumulate`,
   `mft_accumulate_all`, and `mft_map_or_zero` (no other callers).
5. Optional follow-up: store `parent_slot` in `MftLink` to remove
   the per-link map get. Note this mostly *moves* the lookup
   (pass 2 must resolve parent record → slot/index); a true zero
   needs slots assigned to all real dirs in pass 1 plus a dense
   `slot_by_rec_idx` array, or a verified dense-by-record-number
   records vec. Start with 1 get/link: still ~7×depth → 1 map ops.
6. Verify: existing `app/mft.blood` tests unchanged-green, plus
   A/B summary equality on a real volume (parity harness) and
   phase timings on the N4200 before/after.

## Limits / next hotspots (hypotheses, not measured)

- This removes the `links × depth` factor from aggregation only.
  How much of the 67.659 s that is depends on the volume's depth
  distribution and phase split — instrument phases (parse / resolve /
  aggregate / largest-sort) on the N4200 before promising a number.
  Formula: naive map ops ≈ 7 × Σ file-link parent depths; fast ≈
  links + 2×dirs.
- Likely next bottlenecks in `mft_build`, same code read:
  `largest` pushes a path string per file link then full-sorts all
  files for `top_n ≤ 1000` (bounded heap + path only for winners);
  `path_by` string per dir; `mft_resolve_root` scans all records per
  root component (map get each, up to 2 passes); `mft_resolve_dir`
  linear chain scan for cycle detection (O(depth²) on first resolve
  of a deep chain, memoised after); `mft_parse_chunk` byte-copies
  every record. Each is a separate lane with its own parity proof.
