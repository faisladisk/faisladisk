# MFT elevated-helper spike (Sprint 3 Lane 5)

Draft Blood FFI for the ADR-005 helper: same binary `--elevated-helper`,
named-pipe client, volume open + `FSCTL_GET_NTFS_VOLUME_DATA` + $MFT
bootstrap/runlist/stream sequence. Design: `docs/MFT_HELPER.md`.

- `package.blood` — 8 kernel32 symbols, no write/delete/lock anywhere.
- `main.blood` — protocol constants, FFI declarations, pure logic
  (frame header, runlist decode ported from `src/mft/mft_parser.py`,
  extent validation, chunk planning, geometry sanity) with tests, and a
  typed entry skeleton mapping to MFT_HELPER.md §5.

Status: UNCOMPILED-ON-WINDOWS. On Linux: `blood check` ok,
`blood test` 6/6 (pure logic only; the VM test engine needs no kernel32
link). Windows link + runtime proof is the gated CI job, then a real
admin dump on Zefi's PC (MFT_HELPER.md §8). Known open idiom: partial
`WriteFile` buffer offsetting under `@ptr` — flagged in `write_all`.
