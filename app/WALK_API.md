# Walker module API — `app/walk.blood` (Sprint 3, Lane 1: parallel walk)

For integration into `app/main.blood`. Read-only folder-walk engine.
Sprint 3: internals replaced with the 4-worker frontier + `par_map` design
from `spikes/parallel` (main thread expands frontier dirs, round-robin into
exactly 4 buckets, one worker per bucket, partials merge on main thread,
exact cross-worker hardlink dedup). Same `WalkSummary` API and results as
the Sprint 2 serial walker — parity-exact vs synthetic manifests (small +
default) and identical counts vs the serial binary on a 44k-file tree.
Tiny trees (frontier < 2 dirs) scan serially, no pool overhead.
Sizes are **logical bytes** (`Stat.len`); allocated-on-disk is not known here
(Win32 FFI / MFT later — never fabricate it, FR-02).

## Module / namespace

`walk.blood` is a sibling file in package `faisladisk`
(`app/package.blood`, entry `faisladisk.main`) and declares
`namespace faisladisk` — same namespace as `main.blood`.
Blood guide (`blood guide style`, "Packages, folders, files" +
"Visibility"): internal files keep the parent namespace; sibling files in
the same package and namespace call each other by short name.
So `main.blood` calls the API below **unqualified** (no import needed).
All public walker names are `Walk*` / `walk_*` prefixed to avoid collisions
with other lanes' modules in the shared namespace.

## Public API (exact)

```blood
pub struct WalkEntry {
    pub path: str
    pub size: u64          // logical bytes
}

pub struct WalkDirTotal {
    pub path: str
    pub size: u64          // apparent logical bytes of subtree
    pub files: u64         // files in subtree (incl. hardlink aliases)
}

pub struct WalkSummary {
    pub root: str
    pub ok: bool           // false = root itself could not be stat'ed
    pub files: u64
    pub unique_files: u64  // files - hardlink_aliases
    pub dirs: u64          // directories below root (root not counted)
    pub symlinks: u64      // symlink/reparse leaves, never followed
    pub others: u64
    pub skipped: u64       // unreadable entries, counted, never fatal
    pub zero_byte_files: u64
    pub hardlink_aliases: u64
    pub apparent_bytes: u64  // logical, hardlink counted per name
    pub unique_bytes: u64    // logical, deduped by file_id
    pub elapsed_ms: u64
    pub largest: Vec<WalkEntry>       // sorted desc by size, len <= effective top_n
    pub top_folders: Vec<WalkDirTotal> // sorted desc by size, root excluded
}

pub fn walk_scan(root: str, top_n: u64) -> WalkSummary needs { std.sys.Fs, std.sys.Clock, std.tasks.Tasks }
```

## Semantics Lane 4 must rely on

- `top_n` bounds both `largest` and `top_folders`. Effective cap is
  `min(top_n, 1000)` (bounded retention / memory budget); `top_n = 0`
  returns empty lists but full counts. CLI default 30 is fine as-is.
- Root may be a directory, a single file, or a symlink leaf.
  `ok == false` only when the root itself cannot be stat'ed
  (missing/inaccessible) → CLI exit 2. Counts are zero then.
- `skipped > 0` with `ok == true` → completed-with-skips → CLI exit 1.
  Otherwise exit 0. (Exit-code mapping stays Lane 4's job.)
- Symlinks/reparse points are counted as leaves; targets are never
  opened or followed (cloud-placeholder safety, FR-04).
- Hardlinks: `apparent_bytes` counts every name, `unique_bytes` counts
  each `file_id` (dev:low:high) once; files with no file_id count in both.
- `largest` ties: bounded-retention order, not stable — sort/display as-is.
- `top_folders[].size` is apparent subtree bytes (aliases included),
  matching the spike's parity numbers.
- **Caller must provide the task pool (Sprint 3 change):** `main()`'s
  provide block must become
  `provide { std.sys.Host, std.tasks.PoolTasks }` — Blood refuses
  `provide { PoolTasks }` inside a non-entry function, so `walk_scan`
  declares `needs { std.tasks.Tasks }` and the pool is wired at `main`.
  A helper fn calling `walk_scan` must declare
  `needs { std.sys.Fs, std.sys.Clock, std.tasks.Tasks }`.
  `walk_scan` itself does no stdio, no writes, no network.
- `top_folders` includes frontier-expanded dirs with reconstructed
  subtree totals, matching the serial walker exactly (the spike omitted
  expanded dirs; the merge fixed that).
- Known limits: `Fs.list` not `list_lossless` (non-UTF8 names), `/` path
  joining (Windows separator is FFI-walk work), one retained entry per
  directory before top-N truncation, frontier expansion is main-thread
  (chain-shaped trees expand serially until branching appears).

## Integration sketch for Lane 4

```blood
let s = walk_scan(path.clone(), top)
if !s.ok { /* exit 2, cannot access path */ }
// render s.files, s.unique_bytes, s.largest[i].path/.size, ...
// exit code: if s.skipped > 0 { 1 } else { 0 }
```

## Sprint 3 integration update
- `walk_scan_prog(root, top_n, mut prog)` added: chunked par_map rounds
  (16 frontier dirs/round), `progress_tick` between rounds. `walk_scan`
  wraps it with a disabled Progress. Both need `std.sys.Stdio` added.
- Speed opts ported: kind-first (stat files only, race-guarded),
  hardlink dedup bookkeeping only when `nlink > 1`. Parity exact vs
  manifest (Sprint 3 QA 26 PASS / 0 FAIL).
- Limitation: one huge frontier dir can delay a progress update past
  the 500 ms interval; no shared counter across workers in Blood 0.0.25.

## Sprint 4 integration update
- Allocated dimension added (docs/ALLOCATED_WIRING.md): `WalkEntry.allocated/
  reparse_tag/age_days`, `WalkDirTotal.allocated`, summary
  `apparent_allocated/unique_allocated/dir_allocated/reparse_leaves/
  cloud_placeholders/allocated_source`. On the Fs walk (Linux + Windows
  fallback) allocated stays 0 with `allocated_source="unknown"` — never
  fabricated. Human allocated line prints only when source is known.
- Types folded in (docs/TYPES_FOLD.md): `walk_scan_prog(root, top_n,
  collect_types, mut prog)`; `summary.types` sorted bytes-desc/ext-asc,
  apparent logical bytes, 8192-ext cap with `(other)` bucket. Parity exact
  on default tree (979 files / 4,686,540,585 apparent bytes), deterministic
  across 5 runs. Deltas D1-D3 as documented.
- FFI enumeration NOT in app yet — exact blocker: adding the kernel32
  `ffi:` block + extern service to the app package breaks the Linux build
  at native link (`undefined symbol: GetTickCount64`, reproduced Sprint 4
  with spikes/ffi-enum). Blood 0.0.25 package.blood has no target-conditional
  FFI found. Spike stays in spikes/ffi-enum (parser 10/10); app wiring needs
  a Windows-only build path (separate package/binary or upstream conditional)
  proven in CI before merge.
