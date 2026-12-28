# MFT optimisation profile — Lane A (2026-12-29)

Live context (N4200, Windows): 740,864 records received, Downloads
subtree scan **67.659 s** vs walk 2.4 s, skipped=9,181,
allocated_source=mft, totals ~correct (33,236 items, 7.0 GiB).
Note the 67.659 s is `fast_attempt`'s whole timer
(`app/main.blood:677` start → `:725` elapsed): UAC/helper launch,
volume read, pipe transfer, parse, merge and build — not
`mft_build` alone. No `app/*` files were edited for this profile.

## TL;DR

There is no single O(n²) blow-up in the subtree path. The 67 s is
**constant-factor byte/record copying everywhere, amplified by a
slow CPU**: ~11 byte-at-a-time passes over the 759 MB raw $MFT
(740,864 × 1 KiB) across helper → pipe → parent → parser, plus a
deep clone of every kept record, plus a tree builder that does
~5 full-volume passes to answer a 33k-item subtree question.
Ancestor accumulation O(files × depth) is real but is **not** the
subtree problem — it only bites on volume-root scans, where the
builder is ~9× slower than for a subtree (Linux: 3.1 s vs 0.35 s).
Fix the copy passes first; that is where an order of magnitude is.

## Synthetic benchmark (Linux, before)

`bench/mft-opt-profile/` — generator + phase timings against a
scratch copy of the current `app/mft.blood` (Blood 0.0.25,
`--release`). Composition: 740,864 records; 60,004 dirs (8.1%);
Downloads subtree 3,000 dirs + 30,236 files = 33,236 items,
~7.0 GiB logical; rest of volume 57,000 dirs + 650,608 files of
which 9,181 are kept skips (`ok=false`, no names/streams, as the
parser returns them); DOS-alias second name on every 3rd file;
1 stream per live record (as parsed). Two tree shapes: "deep"
(parent = uniform earlier dir, expected dir depth ≈ 11 — deeper
than a real Windows volume, so ancestor costs are an upper bound)
and "8-ary" (depth ≈ 5, realistic). Machine: AMD EPYC 9D25,
shared/throttled (1.5 CPU), so treat numbers as ranges; medians
of 3 runs below. Generation is untimed. Kept-record count on the
real volume is unknown (`main.blood:692-694` drops empty/
not-in-use before build), so 740k live records is an upper bound.

| Phase | Linux median | Notes |
|---|---|---|
| `mft_parse_chunk`, 741k valid records | **1,950 ms** | 4 MiB chunk ×181, incl. chunk.clone() |
| parse, 741k deleted (not-in-use) | 1,638 ms | still copies + fixups before flag check |
| parse, 741k all-zero (empty) | 716 ms | pure copy + zero-scan + empty-record alloc |
| parse + retain + `push(rec.clone())` (main pattern) | **2,637 ms** | `app/main.blood:688-696` shape |
| `push(rec.clone())` ×740k alone | 573 ms | deep clone: names + streams Vecs |
| whole-Vec `records.clone()` | ~945 ms | 489–2,053 across runs (throttle noise) |
| `mft_merge_extensions`, zero extensions | 96 ms | 2 passes + 740k-entry Map, for nothing |
| `mft_build` missing root | 245 ms | pass 1 index + 2 resolve_root scans only |
| `mft_build` Downloads from full volume (8-ary / deep) | **346 / 439 ms** | the live-scan shape |
| `mft_build` subtree records only (33k) | 62 ms | ideal pruned input: 85% of build is outside-subtree work |
| `mft_build` volume root (8-ary / deep) | **3,132 / 5,786 ms** | ancestor accumulation + largest sort dominate |
| sort 671k largest entries alone | 813 ms | full path strings, size-desc/path tie-break |
| wire/parent pattern: 4 byte-push copies of 759 MB | **3,595 ms** | see hotspot 1 |
| byte-push 64 MiB | 41 ms | ≈1.6 GB/s best case; 0.85 GB/s with alloc churn |
| `chunk.clone()` 4 MiB ×181 (759 MB) | 30 ms | Vec clone is memcpy: ~25 GB/s, ~30–50× push |
| Map insert ×740k / get_cloned ×740k | 38–81 / 10 ms | Maps are *not* slow per-op on Linux |
| `records[i]` access ×3 passes | 9–15 ms | no deep copy on index — clones are explicit |
| utf16→utf8 decode, all names (~900k) | 110 ms | pass 2 decodes every name in the volume |

Linux-equivalent subtree-scan CPU sum (wire 4 passes + parse/
retain + merge + build) ≈ **6.7 s**, before helper-side copies
(another ~4 passes, below), volume read, pipe/kernel copies,
UAC, and memory pressure. At an illustrative 5× N4200 slowdown
that is ~34 s of the 67.7 s, with helper copies + I/O + paging
plausibly accounting for the rest. **The N4200 factor is
unmeasured** — run this same bench on the device (it is pure
Blood, no FFI) to pin it before promising a target time.

Memory: raw chunks are retained whole (`parent.blood:1121`
`chunks.push(raw)`, held in `outcome` while `main.blood:688`
parses) = **759 MB**, plus ~740k parsed records (struct + names
Vec + name_utf16 alloc + streams Vec + stream ≈ 350–600 B each,
estimate) ≈ 260–445 MB, plus builder links/Maps. Peak >1.2 GB
on an 8 GB machine running Windows — cache/paging pressure is a
real, unmeasured contributor.

## Ranked hotspots

### 1. Byte-at-a-time copy passes over 759 MB — ~11 passes (BIGGEST)

Every stage copies the raw $MFT with `while … push(buf[i])`:

| # | Pass | Location |
|---|---|---|
| 1 | helper zero-fill chunk buffer | `helper.blood:990` → `helper_zeros` `:144-152` |
| 2 | helper read scratch zero-fill (1 MiB slices) | `helper.blood:852` |
| 3 | helper scratch → dst copy loop | `helper.blood:862-865` |
| 4 | helper write scratch copy | `helper.blood:760-765` (`helper_write_all`) |
| 5 | parent read_buf → data | `parent.blood:1065-1069` |
| 6 | wire stream append | `wire.blood:415-419` (`wire_frame_stream_feed`) |
| 7 | wire frame payload copy | `wire.blood:266-270` (`wire_parse_frame`) |
| 8 | parent chunk payload → raw | `parent.blood:426-431` (`parent_chunk_records`) |
| 9 | parser chunk → raw record | `mft.blood:464-468` (`mft_parse_chunk`) |
| 10 | parser raw → mutable buf (for fixup) | `mft.blood:225-226` (`mft_parse_record`) |
| 11 | parser all-zero scan, **no early exit** | `mft.blood:209-214` (read-only pass) |

Plus small ones: runlist copy `mft.blood:372-376`, utf16 unit
pushes `mft.blood:120-127`, wire rest-copy `wire.blood:432-437`.
Measured: 4 passes = 3.6 s Linux; 11 passes ≈ 8–10 s
Linux-equivalent, i.e. plausibly **40–60 s of the N4200's 67.7 s**
on its own. Fix is mechanical and semantics-free: bulk copies.
Blood stdlib already has them — `Vec.slice(a,b)`, `Vec.clone()`
(memcpy, measured 25 GB/s), `Vec.filled`, `Bytes.push_bytes([u8])`,
`Vec.with_capacity`. Parser specifically: slice the record out of
the chunk instead of push-copying it (pass 9), clone that slice
once for fixup (pass 10 becomes memcpy), and check the `FILE`
signature before the zero scan — only scan for all-zero when the
signature is absent, to preserve the empty-vs-bad-sig skip codes
(pass 11 disappears for valid/deleted records; deleted records
currently also pay copy+fixup before the in-use flag check at
`mft.blood:242`). Helper/parent/wire passes need the FFI
sub-slicing question answered (comments at `helper.blood:748-751`
and `:828` say scratch copies exist because `@ptr` passes the
slice base) — even keeping the copies, `slice`/`push_bytes`
turns each into memcpy. **Estimated gain: parse 1.95 s → ~0.5 s
Linux; pipeline copies ~8–10 s → <0.5 s Linux-equivalent.
This alone should take the N4200 scan from 67.7 s to roughly
15–25 s** (factor-dependent).

### 2. Per-record allocation + retained streams + deep clone in main

`mft_parse_record` (`mft.blood:208`) allocates per record: raw
Vec, buf Vec, names Vec, one `name_utf16` Vec per name, streams
Vec, one stream struct (+ its `name_utf16` Vec) per stream,
runlist Vec, seen-types/names Vecs (`:252-253`). Streams are then
**retained through merge and build although `mft_build` never
reads them** (only `mft_merge_extensions` does, and only
VCN-0 extents). `main.blood:694` then deep-clones every kept
record (`records.push(rec.clone())`, measured +0.57 s Linux for
740k) because parsed chunks are dropped per iteration.
Fixes, in order: (a) move records out of the parsed chunk
instead of cloning (ownership permitting; else parse directly
into the retained Vec with `Vec.with_capacity`); (b) slim the
record — drop `streams` after totals are computed, or split a
`MftSlimRecord` (names + totals + flags) for build, keeping
stream detail only where merge needs it; (c) `with_capacity`
on chunk/record Vecs to kill realloc copying. **Estimated:
parse+retain 2.64 s → ~1.2 s Linux after hotspot 1 + this;
peak memory roughly halves.**

### 3. Builder processes the whole volume for a subtree question

`mft_build` (`mft.blood:899`) runs pass 1 index (`:914`), pass 2
canonical links (`:963`), folder seeding (`:1008`) and pass 3
link accounting (`:1047`) over **all** records/links, then
discards everything outside the subtree in pass 3
(`mft_link_state` per link, `:1062`). Pass 2 also utf16-decodes
**every** canonical name in the volume into a link string
(`:978-982`, measured 110 ms Linux decode + ~700k string allocs)
and folder seeding calls `mft_resolve_dir` for every directory
in the volume (`:1014`). Result: 346 ms vs 62 ms for pruned
input — **85% of build time is outside-subtree work**, and it
scales with volume size, not answer size. Fix: children
adjacency (counting-sort links by `parent_record`, dense) +
BFS from the resolved root; only in-tree links get decoded,
pathed and accounted. Links should store `(rec_idx, name_idx)`
and decode lazily. Care: orphan/cycle/outside `skipped`
semantics must be preserved — classify non-visited links with a
memoised parent-pointer state array (O(n), no paths) rather
than by visiting them in pass 3. **Estimated: subtree build
346 ms → ~80–120 ms Linux; bigger win is memory + not scaling
with volume.** (For a volume-root scan this hotspot vanishes —
everything is in-tree — which is why hotspot 4 matters there.)

### 4. Ancestor accumulation O(files × depth × 3 Map ops) — volume-root scans

`mft_accumulate_all` (`mft.blood:1196-1218`) walks every file
link up its full ancestor chain doing 3× (`mft_map_or_zero`
get_cloned + insert) + 1 primary get_cloned **per level**;
`mft_accumulate` (`:1178`) does the same for reparse/dir-alloc.
8-ary volume: 671k files × ~6 levels ≈ 4M iterations ≈ 28M Map
ops — the bulk of the 3.1 s volume build (deep shape: 5.8 s).
For the Downloads subtree it is only 30k files × ~5 levels and
is **not** a problem (~tens of ms). Fix is the already-noted
reverse-depth aggregation (header comment `mft.blood:44-45`):
add each file/reparse/dir-alloc to its parent dir only, then
propagate dir totals to parents in decreasing-depth order —
O(files + dirs) Map ops, semantics identical (hardlink apparent
totals still add per link to that link's parent; propagation
sums them upward exactly as the chain walk does). Depth comes
free from the BFS in hotspot 3, or from resolve memoisation.
**Estimated: volume build 3.1 s → ~1.2–1.5 s Linux (with
hotspot 5); subtree build unchanged.**

### 5. Largest/top-folders: build every path, sort everything, keep 10

Pass 3 pushes a `WalkEntry` with a fully-joined path string for
**every** in-tree file (`mft.blood:1111-1115` via
`mft_link_path` `:883`, which clones the parent path out of
`path_by` and joins), then sorts all of them (`:1120-1126`) to
keep `eff_top` (default 10). Sort alone measured 813 ms Linux
at 671k entries; path joins add ~671k string allocs. Subtree
(30k files) this is ~30–50 ms — noticeable but not dominant.
Fix: bounded top-N selection by size first (small Vec/heap,
`eff_top` ≤ 1000), build paths only for finalists. Care:
size-desc/**path-asc tie-break** must stay exact — keep all
candidates tied at the cut-off size, path them, then sort the
shortlist. Same for `top_folders` (`:1133-1158`, 60k entries).
**Estimated: volume build −0.8–1.0 s Linux; subtree −30 ms.**

### 6. `mft_resolve_root` linear scan per path component

`mft.blood:627-685`: for each component, up to 2 passes
(exact, then case-folded) over **all** records, each with an
index `get_cloned` (`:645`) and a names loop. One component
found late in MFT order ≈ up to 740k iterations; a nested path
(`Users\Zefi\Downloads`) is 3× that. Measured: missing-root
build (pass 1 + 2 full scans) = 245 ms Linux, so one scan
≈ 60–80 ms. Fix falls out of hotspot 3's children adjacency:
resolve each component by scanning only the current dir's
children. **Estimated: −60–200 ms Linux depending on depth/
position; removes a volume-size-dependent term.**

### 7. `mft_merge_extensions` unconditional two passes + Map

`mft.blood:489-568` builds a 740k-entry index Map and rescans
even when there are zero extension records: 96 ms Linux for
nothing, every scan. Fix: count extensions during parse/main
(or one cheap pre-scan) and early-return 0. Also clones the
base record per extension (`:510`) — fine at real extension
counts. **Estimated: −96 ms Linux in the common case.**

### 8. Map-heavy builder + path-string memoisation

Seven `std.Map<u64,…>` (`mft.blood:905-908, 1004-1006, 1045`)
keyed by record number, which is dense (`first_record + index`,
`:471`). Per-op Map cost measured low on Linux (get_cloned
≈13 ns), so this is a second-order term — but the subtree build
still makes ~5–6M Map ops and the volume build ~50M, and
`path_by.get_cloned` (`:792, :887, :1135`) clones a full path
string on every hit. `mft_join_path` (`:759-768`) allocates
`std.bytes.of_str(parent)` just to inspect the last byte
(use `parent.byte(len-1)`), and resolve-unwind clones
parent path + name + result per dir (`:854-856`).
`mft_resolve_dir`'s cycle check is a linear chain scan per
step (`:799-802`, O(depth²) per dir — fine at depth 6,
pathological on deep trees). Fix: dense `Vec` arrays indexed
by record number (index/primary/state/depth/folder totals,
sentinel = none; validate max record number first), parent
pointers instead of memoised path strings, build paths on
demand for finalists only. **Estimated: −20–40% of remaining
build time after hotspots 3–5; large memory saving.**

### Minor / not hotspots (checked)

- `records[i]` indexing does not deep-copy (9–15 ms ×3 passes).
- Map get/insert per-op is cheap; the problem is op *count*
  (hotspots 3/4), not the Map.
- Parser dup-scans over streams/names (`mft.blood:270-290`,
  `:383-393`, `:404-421` canonical count) are O(names²/streams²)
  per record but with 1–3 entries — negligible.
- `mft_canonical_name_count` is test-only in practice.
- Guard `guard <= b.links.len() + 2` in accumulate loops is
  one compare per level — negligible.
- Walk comparison is apples/oranges for subtree scans: walk
  visits 33k items, MFT must read/parse 740k records to find
  them. Even fully optimised, a small-subtree Fast scan has a
  whole-$MFT floor (759 MB read + parse); its win is volume/
  large-tree scans and allocated bytes. Consider telling the
  user that, or a size heuristic, once the floor is ~2–5 s.

## Suggested implementation order

1. **Bulk copies** (hotspot 1) — parser slice/clone + sig-first;
   helper/parent/wire `slice`/`push_bytes`/`filled`. Biggest,
   mechanical, semantics-free. Re-run bench + live scan.
2. **Move-not-clone + slim records** (hotspot 2) — kill
   `rec.clone()` in main, drop streams post-totals,
   `with_capacity`, stream-parse chunks and drop raw chunks
   instead of retaining 759 MB.
3. **Merge early-exit** (hotspot 7) — trivial.
4. **Children adjacency + BFS prune + lazy decode**
   (hotspots 3+6) — subtree build stops scaling with volume.
5. **Reverse-depth aggregation** (hotspot 4) — volume-root
   build; depth from BFS.
6. **Top-N selection, paths for finalists** (hotspot 5).
7. **Dense Vec arrays, parent pointers** (hotspot 8) — if
   build still matters after 4–6.

Rough cumulative expectation (Linux-equivalent, subtree scan):
6.7 s + helper copies → **~1.0–1.5 s** after steps 1–3,
**~0.8–1.2 s** after 4–6, plus irreducible volume read/pipe.
Volume-root build 3.1 s → **~0.7–1.0 s**. N4200 times scale by
the unmeasured device factor — measure it with this bench on
the N4200 before/after each step, and re-run the live Downloads
scan as the acceptance test (totals must stay 33,236 items /
7.0 GiB / skipped 9,181, allocated_source=mft).

## Reproduce

```sh
mkdir -p /tmp/mftbench
cp bench/mft-opt-profile/{package.blood,types.blood,main.blood} /tmp/mftbench/
cp app/mft.blood /tmp/mftbench/
cd /tmp/mftbench
../../toolchain/blood-0.0.25/blood build --release -o /tmp/mftbench-bin
/tmp/mftbench-bin
```

Caveats: synthetic names/sizes/depths are modelled, not sampled
from the real volume; real kept-record count, deleted/empty
mix, DOS-alias rate and Downloads' MFT position are unknown;
Linux host is shared/throttled (run-to-run variance up to ~2×
on clone phases); helper/pipe/disk/UAC time is inferred from
code + copy-pass measurement, not directly timed.
