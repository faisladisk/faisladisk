# Doctor FFI merge plan — Sprint 7 Lane 5

Status: **design only. No `app/` edits in this lane.** Source spike:
`spikes/doctor-ffi/` (Blood 0.0.25, Linux check ok, pure-helper tests
7/7, **UNCOMPILED-ON-WINDOWS**). Current app doctor:
`app/doctor.blood` (std-only; AVX2/admin/drive print honest `unknown`
on Windows, proven on Zefi's N4200 in Sprint 4).

## 0. Why this can merge now

The spike README and `app/doctor.blood`'s header both say doctor FFI
must wait for a Windows-only build mechanism, because adding kernel32
externs to the app package broke the Linux link in Sprint 4
(`undefined symbol: GetTickCount64`). That mechanism now exists and is
proven in production code, not just probes:

- Sprint 5 merged single-package FFI into `app/` per
  `docs/WIN_FFI_PATH.md` option 1: every extern call site dominated by
  compile-time `if std.os.windows()`, Linux/macOS link satisfied by
  `app/ffi_stub.c` sentinels, Windows links real `kernel32`
  (`app/package.blood`).
- It runs on the N4200: Sprint 5 artifact scanned `D:\Downloads` with
  `allocated_source=dir-enum-extd`, bench median 2.327 s vs the
  20.839 s Fs-walk baseline. The guard+stub contract is therefore
  settled; doctor FFI is an additive extension of the same surface,
  not a new mechanism.

Integration must update the two stale headers (`app/doctor.blood`,
`spikes/doctor-ffi/README.md`) in the same commit so they stop
claiming the blocker exists.

## 1. Facts and calls (unchanged from spike)

| Fact | Call | Library | Expected on N4200 |
|---|---|---|---|
| AVX2 | `IsProcessorFeaturePresent(40)` (`PF_AVX2`) | kernel32 | `no` |
| Admin | `IsUserAnAdmin()` | shell32 | `no` unless elevated |
| Drive type | `GetDriveTypeW(root)` | kernel32 | `fixed` |
| Filesystem | `GetVolumeInformationW(root, …)` fs-name buffer | kernel32 | `NTFS` |
| Free/total | `GetDiskFreeSpaceExW(root, …)` | kernel32 | real bytes |

Semantics to state in code comments, because doctor output is the
bug-report attachment:

- `IsUserAnAdmin` answers **is this process token elevated**, not
  "is the account an administrator". That is exactly the fact Fast
  scan (MFT helper) needs, and the render wording must not claim
  more.
- `IsProcessorFeaturePresent`/`IsUserAnAdmin` have no failure mode
  distinct from `FALSE`, so on Windows their result is always
  yes/no. Every other fact fails soft to `unknown` independently.
- `GetDiskFreeSpaceExW` free = `free_available` (quota-aware, what
  the user can actually use), not `total_free`.
- Read-only surface only: no write/delete/elevate symbol. The
  package symbol list stays the audit surface.

## 2. Package + stub changes (`app/package.blood`, `app/ffi_stub.c`)

Add five symbols to the existing `ffi:` block (total 5 → 10;
`GetLastError`/`GetTickCount64` from the spike are already present —
do not duplicate):

```blood
symbols: [
    "CreateFileW", "CloseHandle", "GetLastError",
    "GetTickCount64", "GetFileInformationByHandleEx",
    // doctor probes (Sprint 7)
    "IsProcessorFeaturePresent", "GetDriveTypeW",
    "GetVolumeInformationW", "GetDiskFreeSpaceExW",
    "IsUserAnAdmin",
]
windows: Link { libs: ["kernel32", "shell32"] }
```

`shell32` is the project's first non-kernel32 library; that link is a
CI proof item (§6), not an assumption.

Add matching sentinels to `app/ffi_stub.c` (Linux/macOS only, never
called — same contract as the existing five):

```c
int IsProcessorFeaturePresent(uint32_t feature) { (void)feature; return 0; }
uint32_t GetDriveTypeW(const uint16_t *root) { (void)root; return 0; } /* DRIVE_UNKNOWN */
int GetVolumeInformationW(const uint16_t *root, uint16_t *vol, uint32_t vol_size,
                          uint32_t *serial, uint32_t *max_comp, uint32_t *flags,
                          uint16_t *fs, uint32_t fs_size) { /* all (void) */ return 0; }
int GetDiskFreeSpaceExW(const uint16_t *root, uint64_t *avail,
                        uint64_t *total, uint64_t *total_free) { /* all (void) */ return 0; }
int IsUserAnAdmin(void) { return 0; }
```

Sentinel choice: `0`/`FALSE` everywhere. If a guard bug ever called
one on Linux, drive facts degrade to `unknown` (the `FALSE` returns
are checked) and AVX2/admin would read `no` — a wrong-but-safe
doctor line, never fabricated `yes`, never UB. The guard (§4) plus
the Linux doctor test (§6) are what keep this theoretical.

## 3. Service declarations: extend `Kernel32`, add `Shell32`

Do **not** copy the spike's standalone `extern service Kernel32` into
`app/doctor.blood` — the app already has one in `app/winffi.blood`
(`shareable`, roots-only `provide` in `main`). Two services binding
overlapping symbols (`GetLastError`) invites drift. Instead:

- Add the four kernel32 doctor methods to the existing `Kernel32`
  service in `app/winffi.blood`, spike signatures verbatim
  (`@ptr root: [u16]`, `Option<std.ffi.Ptr<…>>` NULLs,
  `@ptr mut` 1-element `u64` out-buffers). `shareable` is harmless
  for doctor (single-threaded) and required for the walk workers
  already using the service.
- Declare `extern service Shell32 { fn is_user_an_admin() -> i32 }`
  in `app/doctor.blood`, **not** `shareable`: only the main thread
  calls it, and least-privilege says pool workers never reach it.
- `app/main.blood` root provide gains one entry:
  `provide { std.sys.Host, std.tasks.PoolTasks, Kernel32, Shell32 }`.
  Unconditional provide is the proven shape (WIN_FFI_PATH probe p4);
  the guard lives at the call site, not the provide site.

## 4. Guard placement in `app/doctor.blood`

Mirror the walk dispatcher exactly (`app/walk.blood`
`walk_scan_dir`/`walk_expand_dir`): the Windows probe is a separate
function, called only under the compile-time guard; the else path is
today's std-only behaviour.

```blood
pub fn doctor_probe() -> DoctorInfo
    needs { std.sys.Env, std.sys.Fs, Kernel32, Shell32 }
{
    let (model, linux_avx2, linux_cores) = doctor_linux_cpuinfo()
    // … existing cpu_model / cores logic unchanged …
    let avx2 = linux_avx2
    let admin = "unknown"
    let drive = DoctorDriveFacts::unknown()   // §5 shape
    if std.os.windows() {
        let facts = doctor_probe_windows(doctor_system_root())
        avx2 = facts.avx2
        admin = facts.admin
        drive = facts.drive
    }
    DoctorInfo { os: …, arch: …, cpu_model, avx2, cores, admin, drive }
}

fn doctor_probe_windows(root: str) -> DoctorFfiFacts
    needs { Kernel32, Shell32 }
{
    // spike probe() body, renamed helpers (§5); every extern call
    // in the app doctor path lives inside this function.
}
```

Rules:

- `doctor_probe_windows` is **never called from tests**. On Linux it
  would hit the stubs and manufacture `no`/`unknown` facts that look
  like real answers. Pure helpers carry the test coverage (§6).
- `needs` rows propagate `doctor_probe` → `main` dispatch only;
  `bench_run` and the walk are untouched (bench already needs
  `Kernel32` for enumeration; it must not gain `Shell32`).
- Doctor still never exits nonzero for a weird PC; bad args remain
  exit 2 via the existing parser. `--json` stays rejected until a
  doctor JSON schema is designed (DOCTOR_WIRING §3 decision stands).

### Which drive?

Doctor takes no path, so it probes the **system drive**:
`doctor_system_root()` reads `SYSTEMDRIVE` env, validates it against
`^[A-Za-z]:$` (pure helper, unit-tested), and returns e.g. `"C:\\"`.
Missing/malformed env falls back to `"C:\\"` — and the render prints
the drive letter actually probed, so the fallback is visible, never
silent. No username, no path beyond the drive letter (DOCTOR_WIRING
§4 privacy rule). Multi-drive listing stays out of scope.

## 5. Data shape + render changes

Replace the pre-rendered English `drive_line: str` (it bypasses i18n)
with structured facts, and port the spike's pure helpers under
`doctor_` prefixes (shared `faisladisk` namespace — unprefixed
`yes_no`/`units_eq` would collide or pollute):

```blood
pub struct DoctorDriveFacts {
    pub root: str          // "C:\\" as probed
    pub drive_type: str    // fixed|removable|remote|cdrom|ramdisk|unknown
    pub filesystem: str    // NTFS|exFAT|FAT32|ReFS|FAT|other|unknown
    pub free_bytes: u64    // valid only when space_known
    pub total_bytes: u64
    pub space_known: bool
}
```

`DoctorInfo.drive_line` → `DoctorInfo.drive: DoctorDriveFacts`.
Helper renames: `yes_no` → `doctor_bool_yes_no` (existing
`doctor_yes_no(lang, v)` is the localiser — no overloads),
`drive_type_name` → `doctor_drive_type_name`,
`fs_name_from_utf16` → `doctor_fs_name_from_utf16`,
`units_eq` → `doctor_units_eq`,
`free_percent_tenths` → `doctor_free_percent_tenths`.
Reuse `winffi_utf16_nul` instead of the spike's `utf16_nul`.
Constants `PF_AVX2`/`DRIVE_*` become `DOCTOR_PF_AVX2`/`DOCTOR_DRIVE_*`
or stay private to doctor.blood; either way, no bare `DRIVE_FIXED`
in the shared namespace.

Render (`doctor_render`, still pure and literal-testable):

- Full facts: existing unused key `doctor.drive`
  (`{drive}: {filesystem}, {free} free of {total}`) finally gets
  used. Pass the drive **letter** (`C`) so the template's colon
  doesn't double; sizes via `format_size` (binary units, consistent
  with scan output). Add drive type by extending the template in
  both locales: `{drive}: {filesystem} ({type}), {free} free of
  {total}` with `type` localised only if a key exists — v1 prints
  the English type token (`fixed`) in both languages, same
  convention as the machine-readable receipt lines; revisit if
  Zefi wants it localised.
- Partial facts must not collapse to `drive_unknown` and lose the
  NTFS answer Fast-scan eligibility depends on. Two new keys,
  both locale files + embedded i18n, exact parity:
  `doctor.drive_fs_only` (`{drive}: {filesystem} ({type}), free
  space unknown`) and `doctor.drive_space_only` (`{drive}:
  filesystem unknown, {free} free of {total}`).
- Nothing known: existing `doctor.drive_unknown`, unchanged.
- Fix `doctor.admin_yes` wording: today it claims "Fast scan
  available on NTFS" from the admin fact alone, which is false on
  an exFAT system drive. Neutralise to "Admin rights: yes — Fast
  scan can be requested (NTFS drive still required)" + Roman Urdu
  equivalent, both locales. (`admin_no`/`admin_unknown` already
  honest.)

Expected N4200 output after merge:

```text
FaislaDisk doctor — this PC
OS: Windows (x86_64)
FaislaDisk: 0.1.0-alpha (Blood 0.0.25 pinned, BLOOD_CPU=x86-64 build)
CPU: Intel64 Family 6 Model 92 Stepping 9 (AVX2: no)
Logical CPUs: 4
Admin rights: no — Standard scan will be used (Fast scan needs admin)
C: NTFS (fixed), <free> free of <total>
```

## 6. Verification matrix (integration lane)

Linux VM (must all pass before push):

- `blood check`, `blood test` — existing 69 + ported spike tests
  (bool yes/no, drive-type names incl. unknown/no-root/99, fs-name
  NTFS/exFAT/other/empty, free-percent clamp, `PF_AVX2 == 40`)
  + new pure tests: `doctor_system_root` validation
  (`C:` ok, `c:` ok, `CC:`/`C`/`\\srv` rejected → fallback),
  render literals for full/partial/unknown drive in EN + Roman
  Urdu, N4200-shaped literal now with `avx2: "no"`, `admin: "no"`,
  NTFS drive (replacing today's unknown-shaped test, which stays
  as the Linux-shape test).
- `blood build --dev` **and** `--release` (dev is where a missing
  stub symbol bites — WIN_FFI_PATH p4).
- Live Linux `faisladisk doctor` + `--lang ur`: AVX2 from cpuinfo,
  admin/drive still `unknown`/`na-maloom`, exit 0. This is the
  guard proof: stubs linked but not called.
- Scan parity exact (979 files / 4,686,532,393 B) and QA sprint
  scripts green — doctor merge must not move scan numbers.
- i18n key parity locales ↔ embedded after the two new keys and
  the `admin_yes`/`drive` template edits.

Windows CI (existing gated workflow; snippet edits are Zefi's
web-editor step as before):

- Build links `kernel32` + `shell32` (first shell32 proof).
- Smoke additions: `faisladisk doctor` exit 0 with **no**
  `unknown` on the AVX2/admin/drive lines (runner: AVX2 likely
  yes, admin yes, C: fixed/NTFS); `doctor --lang ur` exit 0.
  Assert by absence of `unknown`, not exact values — runner
  hardware varies.
- SDK constant audit: `PF_AVX2=40`, `DRIVE_*` 0–6 against headers.

N4200 receipt (hash-first artifact, as Sprint 5):

- `doctor` EN + Roman Urdu photos: AVX2 `no`, admin `no`
  (unelevated), `C: NTFS (fixed)`, free/total vs Explorer within
  rounding. Optional elevated run: admin flips to `yes` — proves
  token semantics.
- `bench D:\Downloads` median stays in the 2.3 s class (doctor
  merge must not regress the walk).

## 7. Out of scope

- Peak RAM in bench (`K32GetProcessMemoryInfo`) — separate symbol,
  separate lane; `bench.result` `{ram}` stays `unknown`.
- CPU marketing name (registry/CPUID) — `PROCESSOR_IDENTIFIER`
  coarse string stays.
- Doctor `--json`, multi-drive listing, drive argument.
- Deleting `spikes/doctor-ffi/` — keep until the N4200 receipt
  lands, then remove in the same commit that records it (spike
  README updated to point here at merge time).
