# spikes/ffi-enum — Windows FFI directory enumeration (Sprint 4 Lane 1)

Design: `docs/FFI_ALLOCATED.md` Option B. Status: **draft,
UNCOMPILED-ON-WINDOWS** — `blood check` + `blood test` green on Linux
(Blood 0.0.25), Windows link/runtime unproven.

## What it proves so far

- `parse_dir_buffer` — pure byte-offset parser for
  `FILE_ID_EXTD_DIR_INFO` (88-byte header): logical, allocated, attrs,
  reparse tag (gated on the reparse attr), 128-bit FileId, write
  FILETIME, UTF-16 name. Bounds-checked throughout; unaligned/overrunning
  `NextEntryOffset`, truncated header/name, odd name byte count and
  `valid > buf.len()` all rejected without panic.
- 10 tests against synthetic buffers built by `build_entry` (also the
  future fuzz-seed generator): single file, chained entries, symlink tag
  gating, cloud recall attrs (`entry_never_open`), Urdu UTF-16 name,
  corruption cases.
- Recursive enum accounting (Sprint 5 Lane 3): `enum_account_tree` over
  synthetic `EnumDir` trees keyed by FileId — apparent vs unique logical/
  allocated, hardlink allocated dedup once per 128-bit FileId (unknown
  (0,0) never deduped), dir index allocation separate, reparse/cloud
  leaves never followed, dot entries ignored, error/missing dirs and
  ancestor cycles counted skipped. `enum_merge` subtracts cross-worker
  duplicate unique allocated (parallel merge). 6 new tests, 16/16 total.
  Production walker still needs paths (largest/top-folders) and a hash
  set instead of the linear seen-scan.
- FFI surface typechecks: `shareable extern service Kernel32` with
  `CreateFileW`, `CloseHandle`, `GetLastError`, `GetTickCount64`,
  `GetFileInformationByHandleEx` (buffer variant, `@ptr mut [u8]`).
  Read-only symbol list — no write/delete/lock reachable.

## What it does not prove yet

- Windows link (incl. third binding of `GetFileInformationByHandleEx`
  alongside the two typed variants in `src/ffi` — risk R1) and runtime
  behaviour: CI fixtures 1–9 in `docs/FFI_ALLOCATED.md` (allocated parity
  vs per-file probe, sparse/compressed, hardlink FileId, junction tag,
  Urdu/>260-char names, >64 KiB multi-buffer directory, SDK constant
  audit, timing line).
- `enum_dir` parses against the full buffer because the API does not
  report bytes filled; correctness relies on the `NextEntryOffset` chain
  terminating with 0 at the last entry. Verify on a real directory in CI.
- Fallback ladder (0x13 → 0x0A → 0x0E → Fs walk), `allocated_source`
  labelling, and app walker wiring are integration-lane work; nothing in
  `app/` was touched.

## Blood lessons hit

- `mut` required at FFI call sites for `@ptr mut` params; hoist
  `buf.len()` before the call or the live view blocks mutation.
- `for` elements are borrowed — pushing them into a longer-lived Vec
  needs an owned copy (manual field clone; no Clone derive used).
- `while true` bodies still need a trailing return expression for the
  typechecker.
