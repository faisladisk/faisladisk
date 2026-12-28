# Volume geometry spike — Sprint 6 Lane 3

**Status: UNCOMPILED-ON-WINDOWS.** Pure parser proven on Linux
(`blood check` ok, `blood test` **9/9**); Win32 link/runtime unproven
until windows-2022 CI + N4200 check against `fsutil fsinfo ntfsinfo`.

## What this is

The first step of the MFT fast scan after the elevated helper opens the
volume (`docs/MFT_HELPER.md` §5 step 3):
`DeviceIoControl(FSCTL_GET_NTFS_VOLUME_DATA = 0x00090064)` →
96-byte `NTFS_VOLUME_DATA_BUFFER` → validated geometry → bootstrap
seek offset for `$MFT` record 0.

- `parse_volume_data(buf, bytes_returned) -> (Option<VolumeGeometry>, reason)`
  — pure byte-offset parser (layout table in `main.blood` header).
  Byte parsing instead of trusting `@repr(C) NtfsVolumeData`
  (`src/ffi`, `spikes/mft-helper`): validation must happen before any
  derived offset is used on an elevated handle, and pure parsing is
  fuzzable/Linux-testable. CI must assert byte-parse and `@repr(C)`
  agree field-for-field on a real volume.
- Validation stricter than `geometry_sane()` in `spikes/mft-helper`:
  sector ∈ {512, 4096}; cluster power-of-two, sector-multiple,
  ≤ 2 MiB; record ∈ {1024, 4096} with `ClustersPerFileRecordSegment`
  consistency when record ≥ cluster; free/reserved ≤ total;
  `NumberSectors` agrees with `TotalClusters` within one cluster;
  MFT start/zone inside volume; `$MFT` valid length ≤ volume bytes.
  Every rejection carries a `GEO_*` reason for the localised
  "Fast scan unavailable — using standard scan" fallback.
- Derived values computed once, overflow-checked (`mul_checked`):
  `volume_bytes`, `free_bytes`, `sectors_per_cluster`,
  `mft_byte_offset` (bootstrap seek), `mft_record_count` (floor —
  torn tail record never streamed). Callers never redo this math on
  unvalidated fields.
- `query_volume_geometry(handle)` — typed FFI skeleton, byte-buffer
  `DeviceIoControl` variant so the parser sees exactly the kernel's
  bytes; `bytes_returned == 96` enforced inside the parser.
  `GetLastError` captured immediately on IOCTL failure (non-NTFS /
  access-denied → walk fallback, no retry).
- Symbol audit: `CreateFileW`, `CloseHandle`, `GetLastError`,
  `GetTickCount64`, `DeviceIoControl` — read-only, no
  write/delete/lock/dismount. Service deliberately **not** `shareable`
  (single-threaded helper; PoolTasks use is a compile error).
- `main()` keeps the `tick=<n>` CI smoke contract.

## Tests (9, synthetic buffers, explicit LE packing)

Typical 512/4 KiB/1 KiB volume with exact derived values; 4Kn
4096/4096/4096; short buffer / wrong `bytes_returned`; bad
sector/cluster/record incl. contradicting clusters-per-record;
inconsistent totals (free > total, sectors disagree, negatives);
MFT fields outside volume; overflow rejected never wrapped;
all-zero (non-NTFS shape) rejected; FSCTL constant.

## Limits / CI proof still needed

- Windows link + runtime; SDK offset/constant audit vs winioctl.h.
- Real geometry vs `fsutil fsinfo ntfsinfo C:` on CI runner and
  Zefi's N4200 (sector/cluster/record/MFT start + valid length).
- `@repr(C)` vs byte-parse field agreement on the same buffer.
- Non-NTFS volume (exFAT/ReFS) failure shape → clean walk fallback.
- Integration: helper sends parsed geometry as `FRAME_VOLUME_INFO`
  (explicit LE packing, `docs/MFT_HELPER.md` §4); parent re-validates
  with this same parser before trusting chunk totals.
