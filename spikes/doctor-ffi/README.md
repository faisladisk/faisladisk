# Doctor FFI spike (Sprint 5 Lane 5)

Status: **UNCOMPILED-ON-WINDOWS.** `blood check` ok, `blood test` **7/7**
on Linux (Blood 0.0.25). No `app/` wiring in this lane.

Upgrades the Sprint 4 doctor's honest unknowns (proven on Zefi's N4200:
AVX2 unknown, admin unknown, drive unknown) to real probes:

| Fact | Call | Expected on N4200 |
|---|---|---|
| AVX2 | kernel32 `IsProcessorFeaturePresent(40)` | `no` |
| Admin | shell32 `IsUserAnAdmin()` | `no` (unless elevated) |
| Drive type | kernel32 `GetDriveTypeW("C:\\")` | `fixed` |
| Filesystem | kernel32 `GetVolumeInformationW` fs-name buffer | `NTFS` |
| Free/total | kernel32 `GetDiskFreeSpaceExW` | real bytes |

Design rules (docs/DOCTOR_WIRING.md §4): each fact fails soft to
`unknown` independently; doctor never exits nonzero for a weird PC;
no write/delete/elevate symbol in the package (symbol list in
`package.blood` is the audit surface: 7 read-only symbols,
kernel32 + shell32).

Pure helpers tested on Linux: `yes_no`, `drive_type_name`,
`fs_name_from_utf16` (exact-unit match NTFS/exFAT/FAT32/ReFS/FAT,
else `other`, empty `unknown`), `free_percent_tenths` (integer
tenths, clamped), `PF_AVX2 == 40`.

Blood lessons: no `vec!` macro (push loop), `str.push` takes `str`
not `u8` (hence exact-unit fs matching instead of a decoder),
array literals need `Vec<u16>` annotation to pass as Vec.

## Proof still needed (CI + N4200)

1. Windows link with `libs: ["kernel32", "shell32"]` (first shell32
   use in the project) + `tick=` smoke.
2. Probe print mode in CI: AVX2/admin/drive/fs/free lines on the
   runner (expect fixed/NTFS; AVX2 likely yes on runner, admin yes).
3. N4200 receipt: AVX2 `no`, admin `no`, C: fixed/NTFS, free bytes
   vs Explorer within rounding.
4. SDK constant audit: PF_AVX2=40, DRIVE_* 0–6.
5. App merge only via the Sprint 5 Windows-only build mechanism —
   never externs declared in `app/` first (Linux link breaks,
   proven Sprint 4).
