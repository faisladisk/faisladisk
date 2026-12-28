# mft-subtree spike (MFT optimisation Lane C: path/largest)

Problem: `scan D:\Downloads --fast` on the N4200 took **67.659 s** over
**740,864 whole-volume $MFT records** although only the Downloads
subtree (~33k items) is reported. This spike analyses the build-side
half of that cost (`app/mft.blood` `mft_build`), prototypes an
early-subtree-filter + deferred-path replacement, and differential-tests
it against a faithful instrumented copy of the current algorithm.
**No `app/` files were edited.**

## Where the current build spends whole-volume work

For a subtree scan, `mft_build` today:

1. **Root resolution** (`mft_resolve_root`): scans *all* records per
   path component, with an index-map `get_cloned` per record, and a
   second full pass when the typed case differs (`users` vs `Users`).
   Cheap only when the component records happen to sit early in the
   record vec and case matches exactly.
2. **Link building** (pass 2): decodes the UTF-16 name
   (`utf16_to_utf8_lossy`) and allocates an `MftLink` for *every*
   canonical name on the volume — ~740k string decodes to report a
   33k-item subtree. This is the single biggest build-side waste.
3. **Directory resolution + link walk**: every directory's parent
   chain is resolved through 3 hash maps (`index`/`primary`/`state_by`,
   plus `path_by` strings for in-tree dirs); every link then does a
   primary-map lookup + name string compare (dir-alias check) and a
   state lookup before outside links are dropped.
4. **Largest**: a full path string is built for *every* in-subtree
   file (~32k paths for Downloads), all sorted, then truncated to
   `top_n` (default 10). The walk engine retains bounded top-N;
   the MFT engine does not.
5. **Top folders**: a `WalkDirTotal` + cloned path for every
   in-subtree folder (~5.5k), sorted, truncated to `top_n`.
6. **Aggregation**: each in-subtree file walks its ancestor chain
   through 3 hash maps (get+insert × size/files/allocated per
   ancestor) — O(files × depth) map operations.

Note the boundary of this lane: record *parsing* (chunk copies, fixup,
attribute walk, name/stream Vec allocation for 740,864 records, plus
the per-record clone in `main.blood` `fast_attempt`) is paid before
`mft_build` runs and is **not** fixed here. If parse dominates the
67.659 s on the N4200, build-side filtering alone will not reach
WizTree-class times; the filter then has to move into/before the
parser (see "Next step" below). Instrument parse vs merge vs build
on the N4200 before claiming a speedup factor.

## Prototype (`main.blood`)

`naive_build` = current algorithm, instrumented with work counters.
`fast_build` = proposed shape, same summary semantics:

- **Dense SoA arrays indexed by `record_number`** (MFT record numbers
  are positions in `$MFT`): index, primary parent, state byte, depth,
  seen byte, folder totals. No hash maps in hot passes. Eligibility
  guard (max record ≤ 4M and not absurdly sparse vs record count)
  with fallback; production should use a map-keyed variant of the
  same filter for sparse numbering instead of falling back to naive.
  Prototype footprint 46 B/slot (33.5 MB at 727k slots); a production
  layout (folder totals only for in-tree dirs via a slot map,
  `u16` depth/primary-name, seen folded into state, visiting state
  instead of a stamp array) lands near **17 B/slot (~12 MB)**.
- **Root resolution over directory links only**, collected in pass 1
  (directories are the minority; no name decoding). A full-record
  scan remains only on the error path (final component is a
  file/missing) to preserve `root_found` vs `ok` parity.
- **Directory-state marking by memoised parent chains** over
  directory records only: IN / OUTSIDE / ORPHAN / CYCLE in a dense
  byte array, depth assigned on unwind, cycle check via visit stamp.
  Chosen over children-adjacency BFS: BFS first builds adjacency for
  *every* directory on the volume (map of Vecs), then traverses the
  subtree; parent-chain marking touches each directory once, builds
  nothing, and also yields ORPHAN/CYCLE classification volume-wide,
  which `skipped` parity requires (current code counts orphan/cycle
  links anywhere on the volume, not just in the subtree).
- **Per-name gate on the parent directory's state byte**: OUTSIDE =
  skip with zero decode/allocation (canonical test not even run);
  ORPHAN/CYCLE = `skipped++` (canonical names only, DOS aliases
  excluded); IN = account totals, still without decoding the name.
  Hardlinks gate per name, so a record with links inside and outside
  counts once, inside — identical to current semantics.
- **Largest / top_folders by size threshold, paths deferred**:
  retain numeric candidate refs for in-subtree files, find the
  `top_n`-th size, materialise paths only for `size > threshold`
  plus the `size == threshold` tie group (exact size-desc/path-asc
  semantics; tie group is the only unbounded case and is counted).
  Folder paths are reconstructed on demand from primary-parent
  chains, memoised only for directories actually touched.
- **Reverse-depth aggregation**: files add to their parent folder
  only; in-tree folders roll into their parent deepest-first.
  O(files + dirs) dense adds instead of O(files × depth) map walks.

Parity traps covered by differential tests: hardlink across the
subtree boundary, dir-alias primary-link choice (primary outside +
alias inside stays outside), orphan DOS alias (one skipped, not two),
orphan/cycle dir + child skipped counts surviving the filter,
nameless dir/file, duplicate/extension/not-ok/system counting,
reparse + cloud leaves, missing/file/reparse roots, case-insensitive
root components, threshold ties (50 equal-size files), `top_n` 0/1/51,
whole-volume root (filter degenerates to all-IN), generated
66k-record subtree scan and 7.4k-record volume scan.

## Evidence (Blood 0.0.25, Linux VM, release)

`blood check` ok · `blood test` **8/8** differential tests.

Synthetic whole-volume shape (727,504 records: 680k outside files +
10k outside dirs, Downloads subtree 32k files + 5.5k dirs, top 10),
build only, records pre-parsed, 3 runs:

```
naive: 290–487ms root_scan=9 decoded=727502 links=727502 paths=43000
       dir_paths=5500 largest_peak=32000 folder_entries=5500
       accumulate=135770 map_ops=4797834
fast:  103–165ms root_scan=6 decoded=48 links=0 paths=48
       dir_paths=38 largest_peak=32000 folder_entries=10
       accumulate=37500 map_ops=96 tie_group=2 dense_bytes=33511000
parity=true (files=32000 dirs=5500)
```

Counters are the point, not VM milliseconds: name decodes
727,502 → 48, link structs 727,502 → 0, path strings 43,000 → 48,
folder entries 5,500 → 10, hot-path map ops ~4.8M → 96.
`largest_peak` stays 32,000 in both — fast retains numeric refs
(size/allocated/indices, no strings) instead of path entries; a
bounded-heap variant could cap refs at `top_n` + tie pool if memory
matters more than the extra compare work. `root_scan` is small in
both here because the synthetic `Users\Zefi\Downloads` records sit
early and case matches; with lower-case components the naive scan
goes whole-volume per component (covered in the counter test),
the fast scan stays directory-links-only.

These are VM numbers on synthetic records. They prove work
elimination, not an N4200 wall-clock claim.

## Integration recipe (app/mft.blood, not done here)

1. Replace `MftBuilder` maps with the dense arrays + `dir_links` /
   `dir_recs` collection in pass 1; keep pass-1 counting identical.
2. Swap `mft_resolve_root` for the directory-link version (keep the
   final-component fallback scan for `root_found` parity).
3. Primary-parent + state marking pass; in-tree dir seeding and
   orphan/cycle dir skipped counting as in `fast_build`.
4. Pass 3 per-name state gate; totals identical; candidate refs
   instead of `largest.push(path…)`; delete `mft_link_path` /
   `path_by` from the hot path (keep on-demand reconstruction).
5. Reverse-depth rollup replaces `mft_accumulate*`; threshold
   selection replaces sort-all-then-truncate for both lists.
6. Re-run app tests + walk/MFT parity fixtures; then N4200 receipt:
   same Downloads tree, `--fast` before/after, with parse/merge/build
   split timings added to the debug output first.

## Next step if parse dominates

Two-phase parse: phase 1 lightweight scan of each record header +
`$FILE_NAME` parent refs for *directories only* (skip stream
materialisation, runlist decode, name Vec allocation for files),
mark subtree states as here; phase 2 full-parse only records whose
parent is IN (plus extension records of in-subtree bases). That is
the only shape that avoids touching ~700k out-of-subtree records
beyond a header skim, and it needs the helper stream to stay
seekable/re-readable or the raw chunks retained.
