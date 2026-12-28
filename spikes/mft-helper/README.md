# MFT elevated-helper spike (Sprint 3 Lane 5, Sprint 6 Lane 2)

Draft Blood FFI for the ADR-005 helper: same binary `--elevated-helper`,
parent-created named pipe, volume open + `FSCTL_GET_NTFS_VOLUME_DATA` +
$MFT bootstrap/runlist/stream sequence. Design: `docs/MFT_HELPER.md`.

- `package.blood` — 12 kernel32 symbols + 1 shim symbol, no
  write/delete/lock anywhere. `helper_shim.c` compiles on every OS
  (common `c_sources`): real `ShellExecuteExW(runas)` on Windows,
  sentinels elsewhere so Linux/macOS dev builds link.
- `main.blood` — protocol constants, FFI declarations (helper client +
  parent pipe server), pure logic with tests: frame header/codec,
  payload builders, stream reassembler + protocol state machine
  (HELLO → VOLUME_INFO → MFT_CHUNK* → END|ERROR, seq continuity, END
  totals), nonce hex, strict argv schema (pipe name bound to nonce),
  runlist decode ported from `src/mft/mft_parser.py`, extent validation,
  chunk planning, geometry sanity, and the `launch_elevated_helper`
  draft (guard-dominated, UAC decline = 1223 → walk fallback).
- `helper_shim.c` — why: `SHELLEXECUTEINFOW` is a struct of pointers to
  caller buffers; Blood 0.0.25 cannot fill it without `std.Unsafe`.
  The shim owns the struct, returns the helper PID
  (`SEE_MASK_NOCLOSEPROCESS` + `GetProcessId`) for the parent's
  `GetNamedPipeClientProcessId` cross-check.

Status: UNCOMPILED-ON-WINDOWS. On Linux: `blood check` ok,
`blood test` 12/12, `blood build --dev` links and runs (stub branch).
Windows link + runtime proof is the gated CI job, then a real admin
dump on Zefi's PC (MFT_HELPER.md §8). Known open items: partial
`WriteFile` buffer offsetting under `@ptr` (flagged in `write_all`),
per-user pipe DACL construction (security_attrs must not stay NULL in
the shipping parent), `GetModuleFileNameW` for the exe path to elevate
(argv[0] is not trustworthy), parent watchdog/reader-thread wiring.
