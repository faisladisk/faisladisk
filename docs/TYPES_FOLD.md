# Types fold — extension totals inside the walk (Sprint 4, Lane 5 design)

Status: **design only, no `app/` edits in this lane.** Implementation is a
follow-up integration step; this doc is the exact spec for it.

## 1. Problem

`faisladisk types <path>` does not use the walker. `app/main.blood:367-488`
has its own serial recursive pass (`type_walk`) that re-lists and re-stats
the whole tree. Consequences today:

- `types` is single-threaded while `scan`/`largest` are 4-worker parallel
  (Sprint 3). On Zefi's N4200 Downloads tree that is the difference between
  the 38.2 s serial baseline and the 21.5 s parallel result.
- `types` stats **every** entry (dirs and symlinks included) — the exact
  per-entry-stat hotspot Sprint 3 profiling identified (93% of syscall
  time; 5,508 wasted stats on Downloads). The walker already fixed this
  with kind-first stat; `type_walk` did not get the fix.
- No progress indicator on `types` (scan/largest have one since Sprint 3).
- Two traversals to maintain; every future engine improvement (FFI
  enumeration, MFT) would have to be wired twice, and `types` would
  silently keep the slow path.

Goal: extension totals become a by-product of the one walk, `type_walk`
is deleted, and `types` output stays byte-identical (modulo the two
documented deltas in §6).

## 2. Current `types` semantics (the parity contract)

Read from `app/main.blood` as of Sprint 3 (`eb6f65a`). Anything not listed
as a delta in §6 must not change.

| Aspect | Current behaviour |
|---|---|
| Traversal | Serial recursion, `Fs.list` + `Fs.stat` on every entry |
| Counted | Regular files only; symlinks/others are leaves, never followed |
| Bytes | Logical `Stat.len`, **apparent** — hardlink aliases count per name |
| `files` / `total_bytes` | Sum over all counted files (= apparent totals) |
| Extension | Substring after last `.` in the entry **name**; `(none)` if: no dot, dot is first char (`.gitignore`), trailing dot (empty ext), or ext longer than 16 chars |
| Extension case | **Case-sensitive** — `movie.MKV` → `MKV`, distinct from `mkv`. (The local is named `lower_name` but nothing lowercases it; test at `main.blood:615` asserts `"MKV"`.) |
| Compound ext | Last component only: `archive.tar.gz` → `gz` |
| Root = file | Counted once; ext parsed from the full root path (separator guard in `ext_of_name` stops at `/` and `\`) |
| Root = symlink/other | `files=0`, empty table, exit 0 |
| Root missing | Exit 2, localised path-not-found error |
| Skipped | +1 per failed `Fs.list`, +1 per failed entry `Fs.stat`; `skipped > 0` → exit 1 |
| Sort | Bytes descending; ties in insertion order (unstable across traversals) |
| `--top N` | Truncates **after** sort, human and JSON alike |
| Human output | `FaislaDisk types: <path>`, `files=… total=… (… bytes) skipped=…`, rows `  <size>  <n> files  .<ext>`, read-only note |
| JSON output | Bespoke envelope (not `faisladisk.export/1`): `{tool,version,command:"types",root,files,total_bytes,skipped,types:[{ext,files,bytes}]}` |
| Progress | None |

Golden reference (Sprint 2 QA, default synthetic tree, seed 42):
`files=979 total=4.4 GiB (4686540585 bytes) skipped=0`, top row
`.bin 111 files 4.2 GiB`, then `.zip`/`.tmp` 17.2 MiB. Note
4,686,540,585 = **apparent** bytes (unique is 4,686,532,393; the 8,192 B
delta is the hardlink alias counted twice) — confirming apparent
semantics.

## 3. Design

### 3.1 Where the data lives

Extension totals are walk state, aggregated per partial and merged like
every other counter. New public type in `app/walk.blood` (replacing
`TypeTotal` in `main.blood`, renamed to the `Walk*` prefix convention):

```blood
pub struct WalkTypeTotal {
    pub ext: str      // as written in the name, case preserved; "(none)" bucket
    pub files: u64    // names counted (hardlink aliases included)
    pub bytes: u64    // apparent logical bytes
}
```

`WalkSummary` gains one field:

```blood
pub types: Vec<WalkTypeTotal>  // sorted bytes desc, ext asc on ties; empty unless collected
```

`WalkState` gains:

```blood
collect_types: bool
types: Vec<WalkTypeTotal> = []
type_index: std.Map<str, u64> = std.Map.new<str, u64>()  // ext -> index into types
```

The index map matters: the current `type_add` is a linear scan per file,
O(files × distinct exts). A `node_modules`-heavy tree has hundreds of
distinct extensions; 33k files × ~200 exts is ~6.6M string compares on
the N4200 for zero benefit. Map lookup + Vec append is O(1) amortised.
(This also fixes the same latent cost in today's serial `types`.)

### 3.2 Opt-in collection

Collection is **opt-in**, not always-on:

- `walk_scan_prog(root, top_n, mut prog)` gains a `collect_types: bool`
  parameter (internal API, one caller in `main()` plus the `walk_scan`
  wrapper, which passes `false`). If a future caller list grows, promote
  to a `WalkOptions` struct then — not now.
- `WalkBucket` carries `collect_types` through to each worker's
  `WalkState`, exactly as `top_n` already propagates.
- `scan`/`largest` pass `false` → zero per-file cost on the hot path,
  no behaviour or timing change to the proven Sprint 3 numbers.
- `types` passes `true`.

Rationale: ext parsing allocates a substring per file. On a million-file
tree that is real work on a low-spec CPU, and `scan` does not display it.
When the GUI (Phase 4) wants types + folders + largest from one scan, it
passes `true` once — that is the payoff of folding instead of a second
pass. Revisit always-on only with an A/B bench showing <2% scan cost.

### 3.3 Accounting point

One call site: `walk_account_file` (`app/walk.blood`), which already
receives `path` and `st` for every counted file in every path through
the engine — main-thread frontier expansion, worker buckets, serial
tiny-tree path, and single-file root. That single choke point is what
makes parity achievable; do **not** add accounting in `walk_scan_dir` /
`walk_expand_dir` separately.

```blood
fn walk_account_file(mut w: WalkState, path: str, st: std.sys.Stat) {
    // ... existing counting unchanged ...
    if w.collect_types {
        walk_type_add(mut w, walk_ext_of_name(path), st.len)
    }
    walk_consider_largest(mut w, move path.clone(), st.len)
}
```

- `walk_ext_of_name` is `ext_of_name` moved verbatim from `main.blood`
  (renamed `walk_` prefix). It already guards `/` and `\`, so feeding it
  the full path instead of the entry name is equivalent: the scan stops
  at the last separator, and a dot in a parent directory name
  (`D:\my.dir\README`) correctly yields `(none)`. Add a unit test for
  exactly that case (§7) since it is the one place path-vs-name could
  diverge.
- Apparent semantics fall out naturally: `walk_account_file` runs per
  name, before/independent of hardlink dedup. Do not gate on
  `counted_unique`.
- Zero-byte files count (files +1, bytes +0), as today.

`walk_type_add` with the index map and a distinct-extension cap:

```blood
fn walk_type_add(mut w: WalkState, ext: str, size: u64) {
    match w.type_index.get_cloned(ext.clone()) {
        .Some(i) => {
            w.types[i].files = w.types[i].files + 1
            w.types[i].bytes = w.types[i].bytes + size
        }
        .None => {
            if w.types.len() >= 8192 {
                // Overflow bucket: pathological trees only. See §5.
                walk_type_add_capped(mut w, "(other)", size)  // index-map path, no cap check
            } else {
                w.type_index.insert(ext.clone(), w.types.len())
                w.types.push(WalkTypeTotal { ext, files: 1, bytes: size })
            }
        }
    }
}
```

(Exact Blood spelling of map get/insert to match `walk_finish`'s existing
`size_by_path` usage; the shape above is the contract.)

### 3.4 Merge

In `walk_merge_into`, after the scalar counters:

```blood
for ty in part.types {
    walk_type_add_n(mut total, ty.ext.clone(), ty.files, ty.bytes)
}
```

where `walk_type_add_n` is `walk_type_add` generalised to add
`(files, bytes)` instead of `(1, size)`. Merge cost is
O(partials × distinct exts) — trivial. No cross-worker correction needed
(unlike hardlink unique bytes): apparent totals are purely additive, so
merge is exact regardless of bucket assignment or chunk rounds. This is
the property that makes the fold safe under parallelism.

Main-thread frontier partial: its `types` are already in `w` before
rounds start; worker partials merge into it. Serial tiny-tree path
accumulates directly. Single-file root goes through
`walk_account_file`. All four paths covered by the one call site.

### 3.5 Finish / sort

In `walk_finish`, before constructing the summary:

```blood
let types = w.types
types.sort_by { (a, b) => b.bytes.cmp(a.bytes) /* then a.ext.cmp(b.ext) */ }
```

Tie-break by `ext` ascending is new (see delta D2, §6) — deterministic
output across runs and bucket assignments, which parity testing and any
future snapshot-compare feature need. The full list is retained in the
summary (bounded by the 8,192 cap, §5); `--top` truncation stays a
rendering concern in `main.blood`, as today. `top_n` must **not** bound
`types` retention — `types --top 3` still needs correct global totals,
and a future GUI wants the whole table.

### 3.6 `run_types` rewrite

`type_walk`, `TypeState`, `type_add`, and `TypeTotal` are deleted from
`main.blood`. `run_types` becomes a renderer over `WalkSummary`, and
`main()` routes `types` through the same progress + walk path as
`scan`/`largest` instead of its current special case:

```blood
// in main(): one path for scan/largest/types
let prog = progress_new(p.json, p.quiet, 500, t(lang, "progress.scanning"), false)
let s = walk_scan_prog(p.path.clone(), p.top, p.action == "types", mut prog)
progress_finish(mut prog)
if !s.ok { /* path-not-found, exit 2 — unchanged */ }
let code: u8 = if s.skipped > 0 { 1 } else { 0 }
if p.action == "types" { render_types(s, p) }
```

`render_types` reproduces today's output exactly, sourcing fields as:

| Output field | Source |
|---|---|
| `files` | `s.files` |
| `total_bytes` / `total=` | `s.apparent_bytes` |
| `skipped` | `s.skipped` |
| rows | `s.types`, truncated to `p.top` after sort |
| exit code | 2 if `!s.ok`, else 1 if `s.skipped > 0`, else 0 |

Human and JSON formats unchanged byte-for-byte (including the bespoke
JSON envelope — migrating `types` JSON to `faisladisk.export/1` with
category rows per CLI_SPEC §3.4/§export is a separate, deliberate change,
not smuggled into this fold).

Free wins from the rewrite: parallel scan, progress counter (stderr,
suppressed for `--json`/`--quiet`/non-TTY by existing `progress_new`),
kind-first stat, `--quiet` support. `types` on Downloads should land in
the same ~21 s class as `scan` instead of the serial ~38 s class
(measure on N4200; do not claim until measured).

## 4. What does not change

- `scan` / `largest` output, timing, and retention: `collect_types=false`
  skips all new work; `WalkSummary.types` is empty for them.
- Verdicts, export schema, i18n strings (no new strings needed;
  `progress.scanning` already exists in both languages).
- Read-only guarantee; symlink/reparse leaves never followed; cloud
  placeholders never opened (ext comes from the name already in hand).
- Allocated bytes: still not fabricated. `WalkTypeTotal.bytes` is
  apparent **logical** bytes and must be labelled as such in WALK_API.md.
  When FFI enumeration lands (Sprint 4), add `allocated_bytes` as a
  separate field on `WalkTypeTotal` populated from the same accounting
  point — do not repurpose `bytes`, or every parity golden breaks.

## 5. Memory bound

Distinct extensions are the only new retention. Real trees: tens to low
hundreds. Pathological/adversarial trees (generated filenames) could
mint unbounded distinct ≤16-char extensions, so cap distinct entries at
**8,192** per partial; further new extensions fold into an `(other)`
bucket (files/bytes still exact in aggregate; only the label is lossy).
Worst-case retention ≈ 8,192 × (ext string + 16 B counters + map entry)
— well under 1 MB per partial, ×5 partials (main + 4 workers) still
trivial against the 64–96 B/file budget. Note the cap is per-partial, so
a merged summary can hold up to ~5×8,192 entries in the pathological
case before `walk_finish`; if that ever matters, re-apply the cap during
merge. It cannot trigger on the synthetic fixtures or Downloads — parity
goldens are unaffected. `(other)` vs existing `(none)`: distinct labels,
both parenthesised so they can never collide with a real extension
(real exts cannot contain `(`… they can, e.g. `file.(none)` yields ext
`(none)` today too — pre-existing quirk, preserved; do not "fix" in
this fold).

## 6. Documented deltas (the only allowed output changes)

- **D1 — `skipped` counting narrows.** Today `types` stats dirs and
  symlinks and counts failures; the walker kind-first path never stats
  them, so an unreadable dir entry that fails stat but lists fine counts
  as skipped today and not after the fold. Directory *listing* failures
  and file stat failures still count identically. This is the Sprint 3
  speed fix arriving in `types`; exit-code behaviour is unchanged in
  every case except that narrow race. Parity fixtures must not depend
  on the old count (synthetic trees have `skipped=0`).
- **D2 — Tie order becomes deterministic** (bytes desc, then ext asc).
  Today ties follow serial traversal order; after parallelisation there
  is no stable traversal order to preserve. Row *sets* are identical;
  equal-bytes rows may swap relative order vs the old binary. Golden
  comparisons must canonicalise (§7) rather than diff raw text.
- **D3 — Progress line may appear on stderr** for interactive `types`
  runs >500 ms. Stdout is unchanged; `--json`/`--quiet`/pipe output is
  byte-identical. This is a feature (scan/largest parity), listed so
  nobody mistakes it for a regression.

Explicitly **not** in this fold (separate decisions, own parity deltas):
lowercasing extensions (`MKV`+`mkv` merge — arguably correct, but it
changes totals per row and the existing unit test asserts case
preservation); category grouping per CLI_SPEC §3.4 (Video/Archives/…);
`export/1` JSON migration; allocated bytes (awaits FFI).

## 7. Parity tests

### 7.1 Golden capture (before implementation)

On the current binary, capture and commit as fixtures:

```bash
python3 tests/gen_test_tree.py --out /tmp/fd_types_small   --scale small
python3 tests/gen_test_tree.py --out /tmp/fd_types_default # seed 42
./app/faisladisk types /tmp/fd_types_small   --top 100000 --json > tests/fixtures/types_small.json
./app/faisladisk types /tmp/fd_types_default --top 100000 --json > tests/fixtures/types_default.json
```

(`--top 100000` defeats truncation; note `walk_effective_top` caps
`top_n` at 1000 for largest/folders but must not cap types rows —
`render_types` truncates by `p.top` directly, so 100000 shows all.)

### 7.2 After implementation

1. **Golden equality, canonicalised:** parse old/new JSON, compare
   `files`, `total_bytes`, `skipped` exactly; compare `types` as a map
   ext → (files, bytes) exactly (immune to D2 tie order); additionally
   assert new rows are sorted bytes-desc/ext-asc.
2. **Invariants on every fixture:** `sum(types.files) == s.files`;
   `sum(types.bytes) == s.apparent_bytes`; with hardlink fixture,
   `total_bytes - unique_bytes == 8192` on the default tree (alias
   counted per name — the apparent-semantics proof).
3. **Determinism:** 5 repeated `types --json` runs on the default tree
   byte-identical (parallel merge must not leak ordering). Mirror the
   Sprint 3 QA parity loop.
4. **Unit tests (Blood, in walk.blood):**
   - `walk_ext_of_name`: `movie.MKV`→`MKV`, `archive.tar.gz`→`gz`,
     `README`→`(none)`, `.gitignore`→`(none)`, `trailing.`→`(none)`,
     17-char ext→`(none)`, `C:\my.dir\README`→`(none)`,
     `D:\Downloads/a.mkv`→`mkv` (path-fed cases are new).
   - Merge: two hand-built partials with overlapping exts merge to exact
     sums (mirror the existing hardlink-merge test shape).
   - Cap: synthetic state at 8,192 entries, one more ext lands in
     `(other)` with exact aggregate files/bytes.
   - `collect_types=false` → `summary.types` empty, all other fields
     unchanged (scan regression guard).
5. **Edge roots:** single file root (`types file.mkv` → 1 file, ext
   `mkv`); symlink root → `files=0` exit 0; missing root → exit 2 with
   localised error; empty dir → `files=0`, no rows, exit 0;
   `--top 3` truncates rows but not `files`/`total_bytes`;
   `--lang ur` human output unchanged apart from D3.
6. **QA script:** extend `tests/integration/run_sprint3.py` (or its
   Sprint 4 successor) with checks 1–3 and 5; existing
   `types nonexistent path → rc 2` check must keep passing.
7. **N4200 receipt:** same Downloads tree, `types` before/after wall
   time + identical totals; publish the real number, no extrapolated
   claim. Also re-run `scan` timing to confirm `collect_types=false`
   cost is nil.

## 8. Implementation checklist (integration step)

1. `app/walk.blood`: `WalkTypeTotal`, `WalkSummary.types`,
   `WalkState.{collect_types,types,type_index}`, `WalkBucket.collect_types`,
   `walk_ext_of_name` (moved), `walk_type_add(_n)`, accounting call in
   `walk_account_file`, merge loop, sort in `walk_finish`,
   `collect_types` param on `walk_scan_prog` (+ `false` in `walk_scan`).
2. `app/main.blood`: delete `TypeTotal`/`TypeState`/`type_add`/`type_walk`/
   `ext_of_name`; `render_types` over `WalkSummary`; route `types`
   through the shared progress/walk path; move the `ext of name` test to
   walk.blood as `walk_ext_of_name` cases (§7.2.4); fix the one
   `WalkSummary {…}` literal in the render test (`types: []`).
3. `app/WALK_API.md`: document `WalkTypeTotal`, `types` field,
   `collect_types` opt-in, apparent-logical labelling, cap + `(other)`,
   deltas D1–D3.
4. `blood check` + `blood test` (all green, count grows by the new unit
   tests), release build, QA script, golden comparison (§7.2.1).
5. Push via connector (contents only), CI artifact, N4200 `types`
   retest hash-first (§7.2.7).

Estimated size: ~120 lines added in walk.blood, ~110 lines deleted in
main.blood, net ≈ 0. Risk is concentrated in parity, which §7 pins down;
the engine change itself is additive and behind an opt-in flag.
