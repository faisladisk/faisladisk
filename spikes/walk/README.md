# Spike: folder-walk scan engine in Blood (Sprint 1, Lane 2)

Standalone Blood package proving the Phase 1 MVP walk engine. Read-only;
symlinks/reparse points are leaves and are never followed. Sizes are
**logical bytes** (`Stat.len`) — allocated-on-disk size is not in Blood's
public Fs API and arrives via Win32 FFI / the MFT engine (see
`toolchain/SPIKE_REPORT.md` Fs audit).

## Build & run

```sh
cd spikes/walk
../../toolchain/blood-0.0.25/blood check
../../toolchain/blood-0.0.25/blood test
../../toolchain/blood-0.0.25/blood build --release -o walk-bin
./walk-bin <path>     # exit 0 ok, 1 completed with skips, 2 cannot start
```

## What it does

- Recursive walk via `std.sys.Fs.list` + `Fs.stat` (lstat-like: symlinks
  report their own kind and are counted as leaves, targets never opened).
- Counts: files, unique files, dirs (below root), symlinks, others,
  skipped (unreadable, counted never fatal), zero-byte files.
- Totals: `logical_bytes_apparent` (hardlink counted per name) and
  `logical_bytes_unique` (dedup by `Stat.file_id()` dev:low:high;
  `hardlink_aliases` = names beyond the first).
- Top-10 largest files (bounded retention, never stores every file) and
  top-10 folders by apparent subtree logical bytes + subtree file count
  (root itself excluded from the folder list).
- Elapsed wall time via `std.time.Timer` (`elapsed_ms`).
- Single-file and symlink roots handled; missing root exits 2.

Scan logic is separated for the `app/` merge: `Walker` state,
`account_file` (dedup/accounting), `consider_largest` (bounded top-K),
`scan_dir` (recursion), `scan_root` (root kinds), `report` (rendering).

## Parity evidence (28 Dec 2026, this VM, Blood 0.0.25)

`blood check` ok; `blood test` 2/2; release binary **246,512 bytes**.

Small tree (`gen_test_tree.py --seed 42 --scale small`) — **exact match**
with manifest on every total: files 66, unique 65, dirs 23, symlinks 3,
zero-byte 17, apparent 39,951,479 B, unique 39,943,287 B
(difference = 8,192 B hardlink alias, counted once in unique).
Largest file `special/large.bin` 33,554,432 B matches manifest.
Scan elapsed 1 ms (warm cache, 92 items).

Default tree (`--scale default`) — also **exact**: files 979, unique 978,
dirs 41, symlinks 3, zero-byte 149, apparent 4,686,540,585 B,
unique 4,686,532,393 B. Elapsed 124 ms wall including process start.

No allocated-vs-logical mismatch exists in these numbers because both
manifest and walker report logical bytes; allocated parity is a Windows
FFI/MFT gate, not this spike.

## Known limits (next integration step)

- Single-threaded recursion (architecture target: ≤4-thread work-stealing
  queue; recursion depth = path depth, fine for spikes, revisit for app).
- `Fs.list` (UTF-8 names) not `list_lossless` — non-UTF8 names on real
  drives need the lossless variant in `app/`.
- Unreadable-entry skip path is implemented (catch → skipped+1, exit 1)
  but could not be live-tested on this VM (runs as root, chmod 000 is
  bypassed); test on Windows / non-root in Sprint 1 integration.
- Dir totals retain one entry per directory (fine; files are bounded).
- Path joining assumes `/` separator — Windows separator handling belongs
  to the FFI/`FindFirstFileExW` walk in `app/`.
