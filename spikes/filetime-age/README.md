# spikes/filetime-age — age from FILETIME (Sprint 7, Lane 4)

Pure-logic spike: convert the Windows enumeration path's
`LastWriteTime` FILETIME into `age_days` so `search --older-than`
(and age-based verdict rules) work on Windows. No `app/` edits in
this lane.

## Why

Sprint 6 shipped `search` with `--older-than`, but integration
recorded age as unknown (-1) on both paths, so the filter can never
match and `render_search` prints `search.age_unknown`
unconditionally whenever `--older-than` is given. The data is
already in hand: `app/winffi.blood` parses `LastWriteTime` at
offset 24 into `WinffiDirEntry.write_filetime`; `walk_account_enum_file`
just never converts it.

## Semantics (tested)

- FILETIME = 100 ns ticks since 1601-01-01 UTC.
- Age = tick **difference** / 864,000,000,000 ticks-per-day, floored.
  Never convert an absolute FILETIME to Unix ns: ×100 overflows i64
  at current dates (1.34e17 × 100 > 9.22e18).
- "Now" converts the safe direction:
  `filetime_from_unix_ns(std.sys.Clock.wall().ns)` = ns/100 +
  116,444,736,000,000,000. No new FFI symbol needed
  (`GetSystemTimeAsFileTime` unnecessary; `std.sys.Clock.wall()`
  exists in Blood 0.0.25 std.sig).
- `write <= 0` → `-1` unknown (0 = unset; negative = raw u64 top bit
  set, i.e. corrupt/year-30828+, because the parser stores i64).
- `write > now` → `0` known-not-old (clock skew / copied files):
  never satisfies older-than, never triggers age-based Safe rules,
  and is not counted as unknown.
- Exactly 90 days matches `--older-than 90d` (`age >= threshold`,
  mirroring `search_consider`); 89d23h floors to 89 and does not.
- `enum_older_than` also counts unknown-age entries so the render
  layer can show the age-unavailable note only when true.

## Evidence (Blood 0.0.25, Linux)

- `blood check` ok; `blood test` **7/7** (epoch anchors, floor
  boundaries, unknown/future, predicate mirror, enum end-to-end,
  no-filter, no-overflow large values).
- Release build runs: `filetime-age spike: 1 matched, 1 unknown-age`
  (uses live `Clock.wall()`).

Blood lesson: array literals need `Vec<EnumAgeEntry>` annotation
when passed where a Vec is expected.

## Integration recipe (parent/integration lane)

1. `app/winffi.blood`: add `WINFFI_TICKS_PER_DAY`,
   `WINFFI_UNIX_EPOCH_FILETIME`, `winffi_filetime_from_unix_ns`,
   `winffi_age_days(write, now)` + these tests (renamed).
2. Capture `now_filetime` **once** per scan in
   `walk_scan_prog_search` (`std.sys.Clock.wall().ns`), store on
   `WalkState`, thread through `WalkBucket` to workers — one clock
   read, one consistent age boundary for the whole scan, no
   per-file syscall. (`needs { std.sys.Clock }` already on
   `walk_scan*`.)
3. `walk_account_enum_file`: `let age = winffi_age_days(e.write_filetime, w.now_filetime)`;
   pass `age_days: age` into `SearchHit`; extend
   `walk_consider_largest` with an `age_days` param so
   `WalkEntry.age_days` is real for largest too (merge path must
   preserve it).
4. `app/main.blood`: `verdict_for(f.path, false, f.age_days)`
   instead of `-1` in `largest_section` and `export_rows_of`
   (search render already passes `f.age_days`). Age-based rules
   (old installer/log → Safe) then fire on Windows.
5. Unknown-age honesty: count unknown ages during the walk
   (e.g. `WalkSummary.search_unknown_age`, merged additively) and
   print `search.age_unknown` only when `--older-than` was given
   **and** count > 0. Current wording ("could not match anything")
   is wrong when some files matched — adjust EN + Roman Urdu keys
   together (parity test).
6. Fs fallback bonus (same shape, optional this sprint):
   `std.sys.Stat.modified` is a `std.time.Timestamp` (Unix ns), so
   `walk_account_file` can compute age as
   `(now_ns - st.modified.ns) / 86_400_000_000_000` with the same
   unknown/future rules — older-than then works on Linux and on
   enum-fallback dirs too. If deferred, Fs entries stay -1 and the
   unknown count in step 5 keeps the note honest.
7. MFT path later: `$STANDARD_INFORMATION` modified FILETIME
   (`src/mft` `modified_filetime`) reuses `winffi_age_days` as-is.

## Windows proof still needed (CI + N4200)

- Create a file, set `(Get-Item f).LastWriteTime = (Get-Date).AddDays(-120)`,
  `faisladisk search <dir> f --older-than 90d` must match;
  `--older-than 180d` must not. Future-dated file must not match
  `--older-than 0d`… (age 0 passes 0d by design — use 1d to prove
  future ≠ old). No `search.age_unknown` note when all ages known.
- Parity: scan totals unchanged (age is metadata only);
  `bench D:\Downloads` vs 2.327 s median — expect no measurable
  change (one division per file, no syscall).
