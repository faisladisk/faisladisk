# FFI allocated size + reparse — wiring design (Sprint 3 Lane 4)

**Date:** 29 Dec 2026 · **Blood:** 0.0.25 pinned · **Status:** DESIGN, ready for CI proof.
Nothing here has run on Windows yet. No `app/` edits in this lane.

## TL;DR recommendation

Do **not** open every file. Enumerate each directory once with
`GetFileInformationByHandleEx(dir_handle, FileIdExtdDirectoryInfo=0x13, buf, 64 KiB)`
in a loop. Each returned `FILE_ID_EXTD_DIR_INFO` entry already carries
`AllocationSize`, `EndOfFile`, `FileAttributes`, `ReparsePointTag`, a 128-bit
`FileId`, write time, and the name — i.e. allocated + logical + reparse tag +
hardlink identity for **every child of the directory in one syscall per
64 KiB buffer**, with zero per-file opens. This replaces `Fs.list` + per-file
`Fs.stat` on Windows and is the batching answer; `FindFirstFileEx` is not
needed (it has no allocated size). Per-file `CreateFileW` +
`FileStandardInfo`/`FileAttributeTagInfo` stays as the **fallback/probe path**
(single-file query, CI parity oracle), not the scan path.

Why this matters now: first real N4200 scan (28 Dec) took 38.2 s for
37,907 items in `D:\Downloads` with the single-threaded logical-only walk.
Adding 4 syscalls/file on top of that walk would make the headline feature
(allocated bytes) arrive with a slower scan. Directory-batched enumeration
removes syscalls instead of adding them.

## Current state (verified from repo)

- `src/ffi/win32.blood` already declares: `CreateFileW`, `CloseHandle`,
  `GetLastError`, `GetTickCount64`, `GetFileSizeEx`,
  `GetFileInformationByHandle`, and two `GetFileInformationByHandleEx`
  variants (`FileStandardInfo` class 1, `FileAttrTagInfo` class 9) bound to
  the same symbol. Structs `FileStandardInfo` (24 B, `alloc_size` first) and
  `FileAttrTagInfo` (8 B) are declared; constants
  `FILE_STANDARD_INFO_CLASS=1`, `FILE_ATTRIBUTE_TAG_INFO_CLASS=9`,
  `FILE_ID_INFO_CLASS=18` exist. All typechecked on Linux only
  (`FFI_SPIKE.md`); Windows link/runtime unproven.
- CI (`.github/workflows/ci.yml`) has a **non-blocking** FFI step:
  `blood check`, build to `$RUNNER_TEMP\ffi-spike.exe`, assert `tick=[1-9]…`.
  Promotion rule in `docs/ci/FFI_CI.md`: 2 consecutive green runs → drop
  `continue-on-error`.
- `app/walk.blood` reports logical bytes only; `app/main.blood` exports
  `allocated_bytes: 0` (unknown, never fabricated, FR-02).
  `app/core.blood` already accepts `is_reparse`/`is_cloud` flags
  (`verdict_for_flags`) — the flags exist, the scanner just never sets them
  from real tags yet. Export schema already has `reparse_leaves` /
  `cloud_placeholders` counters (currently symlinks / 0).

## Option A — per-file open (fallback / oracle only)

Per file: `CreateFileW(path, FILE_READ_ATTRIBUTES=0x80, share R/W/D, NULL,
OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT, NULL)`
→ `GetFileInformationByHandleEx(h, 1, FileStandardInfo, 24)` →
optionally `(h, 9, FileAttrTagInfo, 8)` → `CloseHandle`. **4 syscalls/file**
(3 if tag skipped when attrs say not-reparse).

Cost analysis (estimates, to be measured in CI/N4200 — not claims):

| Scale | Warm-cache @ ~5–20 µs/open+query+close | With AV filter @ ~50–200 µs/file |
|---|---|---|
| 32k files (Downloads) | +0.2–0.6 s | +1.6–6.4 s |
| 600k files (full C: guess) | +3–12 s | +30–120 s |

CreateFile is the expensive part (name lookup, security check, filter-driver
stack — Defender minifilter sees every open). On the N4200 the CPU side is
also real. Parallel workers (Sprint 3) divide wall time but multiply filter
contention. Verdict: acceptable for a one-off probe or a handful of files,
wrong as the scan path. It is, however, the **parity oracle**: CI compares
Option B's `AllocationSize` against Option A's `alloc_size` on fixture files.

Safety rules if Option A is ever used on user files:
- Access mask `FILE_READ_ATTRIBUTES` (0x80), **never** `GENERIC_READ` —
  no data access, so no cloud hydration trigger.
- `FILE_FLAG_OPEN_REPARSE_POINT` (0x0020_0000) so links/placeholders open as
  themselves, never their targets.
- Share mode `FILE_SHARE_READ|WRITE|DELETE` so locked files still open.
- Check attrs first (from enumeration): if `FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS`
  (0x0040_0000) or `FILE_ATTRIBUTE_RECALL_ON_OPEN` (0x0004_0000) is set, do
  not open at all — report from enumeration data only.

## Option B — directory-batched enumeration (recommended scan path)

One handle per directory, reused 64 KiB buffer, loop until
`ERROR_NO_MORE_FILES` (18):

```
CreateFileW(dir, FILE_LIST_DIRECTORY=0x1 | FILE_READ_ATTRIBUTES=0x80,
            share R/W/D, NULL, OPEN_EXISTING,
            FILE_FLAG_BACKUP_SEMANTICS, NULL)
loop:
  GetFileInformationByHandleEx(h, 0x13, buf, 65536)   // FileIdExtdDirectoryInfo
  if fail: GetLastError()==18 -> done; else error/skip dir
  walk entries by NextEntryOffset (0 = last), parse by byte offset
CloseHandle
```

`FILE_ID_EXTD_DIR_INFO` layout (Microsoft Learn, winbase.h; class 0x13,
restart class 0x14; min server 2012 / Win8-era client). Header is 88 bytes,
name follows as UTF-16 without NUL, `FileNameLength` in **bytes**:

| Offset | Field | Type |
|---|---|---|
| 0 | NextEntryOffset | u32 |
| 4 | FileIndex | u32 |
| 8 | CreationTime | i64 |
| 16 | LastAccessTime | i64 |
| 24 | LastWriteTime | i64 |
| 32 | ChangeTime | i64 |
| 40 | EndOfFile (logical) | i64 |
| 48 | **AllocationSize** | i64 |
| 56 | FileAttributes | u32 |
| 60 | FileNameLength (bytes) | u32 |
| 64 | EaSize | u32 |
| 68 | **ReparsePointTag** (valid iff attrs & 0x400) | u32 |
| 72 | FileId (128-bit) | 16 B |
| 88 | FileName | UTF-16LE |

Parse by byte offset from a `Vec<u8>` (same discipline as MFT records —
no `@repr(C)` over a variable-length buffer, bounds-check every field,
`NextEntryOffset` must be 8-aligned and within the buffer or the directory
is aborted as corrupt). This is untrusted-input parsing; fuzz it like the
MFT parser (prefix truncation + mutations) before it ships.

What each entry gives the walker, replacing `Fs.list`+`Fs.stat`:
- logical = `EndOfFile`, allocated = `AllocationSize` (cluster multiple;
  sparse/compressed files report true on-disk allocation),
- `is_dir` = attrs & 0x10, `is_reparse` = attrs & 0x400 + tag,
  `is_cloud` = tag in Cloud Files range (below) or recall attrs,
- hardlink identity = FileId 128-bit (low 64 bits are the NTFS file
  reference on NTFS; dedup key = full 16 bytes + volume serial),
- `age_days` finally real: LastWriteTime (FILETIME) → days vs now,
  feeding `verdict_for_flags` instead of the `-1` unknown sentinel,
- name as UTF-16 → `std.utf16` WTF-8 for lossless round-trip.

Syscall count: ~1 open + ⌈entries·~120 B / 64 KiB⌉ queries + 1 close **per
directory**. Downloads (5,508 dirs, 32,399 files): ≈ 11k syscalls total vs
≈130k for Option A, and it *replaces* the current list+stat calls.
Expected effect: allocated+reparse data for free, scan faster than today
even before parallel workers; MFT engine later still wins on full-drive
admin scans (no per-directory opens at all).

### Fallback ladder (filesystem support)

`FileIdExtdDirectoryInfo` needs a filesystem that supports 128-bit IDs
(NTFS/ReFS yes; some network redirectors / third-party FS may return
`ERROR_INVALID_PARAMETER` 87 or `ERROR_NOT_SUPPORTED` 50). Ladder, decided
once per volume on first directory:
1. `FileIdExtdDirectoryInfo` (0x13) — alloc + tag + 128-bit id.
2. `FileIdBothDirectoryInfo` (0x0A) — same fields, 64-bit id, tag hides in
   `EaSize` when reparse (header 104 B incl. short name; verify offsets in CI).
3. `FileFullDirectoryInfo` (0x0E) — alloc + attrs, tag in `EaSize`, no id
   (hardlink dedup degrades to path-based, flagged in output).
4. Current `Fs.list`+`Fs.stat` logical-only walk (allocated unknown = 0).

Never silently mix classes within one scan; record the class used in the
scan header/JSON (`allocated_source: "dir-enum-extd" | "dir-enum-full" |
"unknown"` — schema addition, parent decision).

### Reparse tag → verdict mapping

| Tag | Meaning | Scanner behaviour |
|---|---|---|
| 0xA000000C | symlink | leaf, never follow/open; alloc = link's own (small) |
| 0xA0000003 | junction / mount point | leaf, never follow (cycle risk) |
| 0x9000001A + Cloud Files range (tag & 0xFFFF0000 patterns; verify set in CI) | cloud placeholder | leaf, never open; allocated as reported (often 0/small), logical = full size; `is_cloud=true` |
| 0x80000013 | dedup | count allocated as reported; note reclaimable ≠ logical |
| 0x80000017 / WOF (0x80000017 is WOF backing) | CompactOS/WOF | allocated < logical is real; verdict normal |
| other / unknown | — | leaf, `is_reparse=true`, tag shown in JSON |

Exact Cloud Files tag set must be pinned from SDK headers in CI
(`IO_REPARSE_TAG_CLOUD*` in winnt.h) — do not hard-code from memory.
Attrs are the second signal: `FILE_ATTRIBUTE_PINNED` 0x00080000,
`UNPINNED` 0x00100000, `RECALL_ON_OPEN` 0x00040000,
`RECALL_ON_DATA_ACCESS` 0x00400000.

### Accounting caveats (parity gate must cover)

- **ADS:** directory-entry `AllocationSize` covers the unnamed `$DATA`
  stream; named alternate data streams may not be included. MFT engine sums
  all streams. Walk-vs-MFT parity tolerance must either exclude ADS-heavy
  trees or Option A probe (`FileStreamInfo` class 7) sums streams for the
  top-N only. Document in output until MFT lands.
- **Resident files:** tiny files resident in the MFT record may report
  `AllocationSize` 0. That is arguably truthful (no cluster allocated) but
  differs from tools that charge a cluster. CI fixture must record what
  Windows actually returns; headline stays "allocated as reported".
- **Hardlinks:** every link entry repeats the same AllocationSize/FileId —
  count allocated once per FileId (existing dedup), apparent sums all.
- **Directories themselves** also consume clusters; entry for a child dir
  reports its index allocation. Decide (parent): count dir allocated in
  folder totals or only files. WizTree counts it. Recommend count it,
  labelled, once MFT parity is checked.
- **Compressed/sparse:** AllocationSize is post-compression allocation —
  correct for "space freed if deleted" only approximately (shared
  compression units); verdict text must not promise exact reclaim.

## Option C — FindFirstFileEx (rejected as primary)

`FindFirstFileExW(FindExInfoBasic, FIND_FIRST_EX_LARGE_FETCH)` is a fast
enumeration and `WIN32_FIND_DATAW.dwReserved0` carries the reparse tag, but
there is **no allocated size and no file ID** — we'd still need Option A per
file for the headline number. Strictly dominated by Option B. Keep only as
a mental fallback if `GetFileInformationByHandleEx` directory classes prove
broken in Blood FFI (they share the same symbol, so unlikely to differ).

`GetCompressedFileSizeW` also rejected: returns compressed-on-disk size
(= logical for normal files, not cluster-rounded allocation) — wrong number
for the headline, one syscall/file anyway.

## Blood code snippets (ready to drop into src/ffi, CI-proof shape)

Additions to `win32.blood` — constants + one buffer variant of the existing
symbol (third binding of `GetFileInformationByHandleEx`; duplicate-symbol
behaviour is itself a CI checklist item):

```blood
pub const FILE_LIST_DIRECTORY: u32 = 0x0000_0001u32
pub const FILE_READ_ATTRIBUTES: u32 = 0x0000_0080u32
pub const FILE_FLAG_OPEN_REPARSE_POINT: u32 = 0x0020_0000u32
pub const FILE_ID_EXTD_DIRECTORY_INFO_CLASS: i32 = 0x13i32
pub const FILE_ID_BOTH_DIRECTORY_INFO_CLASS: i32 = 0x0Ai32
pub const FILE_FULL_DIRECTORY_INFO_CLASS: i32 = 0x0Ei32
pub const ERROR_NO_MORE_FILES: u32 = 18u32
pub const ATTR_DIRECTORY: u32 = 0x0000_0010u32
pub const ATTR_REPARSE_POINT: u32 = 0x0000_0400u32
pub const ATTR_RECALL_ON_OPEN: u32 = 0x0004_0000u32
pub const ATTR_RECALL_ON_DATA_ACCESS: u32 = 0x0040_0000u32
pub const TAG_SYMLINK: u32 = 0xA000_000Cu32
pub const TAG_JUNCTION: u32 = 0xA000_0003u32

// inside shareable extern service Kernel32, beside the two existing variants:
// @ptr mut buf = flat u8*; explicit u32 length (DWORD), as with ReadFile.
fn get_dir_info_extd(h: WinHandle, class: i32, @ptr mut buf: [u8], size: u32) -> i32
    = "GetFileInformationByHandleEx"
```

Package manifest: no new symbol (`GetFileInformationByHandleEx` already in
`symbols:`), so `package.blood` is unchanged — a reviewed-change-free win.

Entry parser (pure, unit-testable on Linux with synthetic buffers — do this
before CI so the Windows run only proves the syscall, not the parsing):

```blood
pub struct DirEntryInfo {
    pub name_utf16: Vec<u16>
    pub logical: u64
    pub allocated: u64
    pub attrs: u32
    pub reparse_tag: u32   // 0 when attrs & ATTR_REPARSE_POINT == 0
    pub file_id_lo: u64
    pub file_id_hi: u64
    pub write_filetime: i64
}

fn rd_u32(buf: Vec<u8>, off: u64) -> u32 {
    buf[off] as u32 | (buf[off + 1] as u32 << 8)
        | (buf[off + 2] as u32 << 16) | (buf[off + 3] as u32 << 24)
}
fn rd_i64(buf: Vec<u8>, off: u64) -> i64 {
    let lo = rd_u32(buf, off) as u64
    let hi = rd_u32(buf, off + 4) as u64
    (lo | (hi << 32)) as i64
}

// Parse one 64 KiB enumeration buffer. Returns entries + ok=false on any
// bounds violation (caller aborts this directory, counts it skipped).
pub fn parse_dir_buffer(buf: Vec<u8>, valid: u64) -> (Vec<DirEntryInfo>, bool) {
    let out: Vec<DirEntryInfo> = []
    let off: u64 = 0
    while true {
        if off + 88 > valid { return (out, false) }
        let next = rd_u32(buf, off) as u64
        let name_bytes = rd_u32(buf, off + 60) as u64
        if off + 88 + name_bytes > valid { return (out, false) }
        let attrs = rd_u32(buf, off + 56)
        let name: Vec<u16> = []
        let i: u64 = 0
        while i + 1 < name_bytes {
            name.push(buf[off + 88 + i] as u16
                | (buf[off + 88 + i + 1] as u16 << 8))
            i = i + 2
        }
        out.push(DirEntryInfo {
            name_utf16: name,
            logical: rd_i64(buf, off + 40) as u64,
            allocated: rd_i64(buf, off + 48) as u64,
            attrs: attrs,
            reparse_tag: if attrs & ATTR_REPARSE_POINT != 0 {
                rd_u32(buf, off + 68)
            } else { 0u32 },
            file_id_lo: rd_i64(buf, off + 72) as u64,
            file_id_hi: rd_i64(buf, off + 80) as u64,
            write_filetime: rd_i64(buf, off + 24),
        })
        if next == 0 { return (out, true) }
        if next % 8 != 0 || off + next <= off { return (out, false) }
        off = off + next
    }
}
```

Enumeration loop (Windows-only path; `provide { Kernel32 }` at entry as in
the spike; buffer reused across directories per worker):

```blood
pub fn enum_dir(path: str, mut buf: Vec<u8>) -> (Vec<DirEntryInfo>, u32)
    needs { Kernel32 } {
    let wide = utf16_nul(path)   // caller prepends \\?\ for long paths
    let h = Kernel32.create_file_w(wide,
        FILE_LIST_DIRECTORY | FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS, None)
    if handle_is_invalid(h) { return ([], Kernel32.get_last_error()) }
    defer Kernel32.close_handle(h)
    let all: Vec<DirEntryInfo> = []
    while true {
        let ok = Kernel32.get_dir_info_extd(h,
            FILE_ID_EXTD_DIRECTORY_INFO_CLASS, buf, buf.len() as u32)
        if ok == 0 {
            let err = Kernel32.get_last_error()
            if err == ERROR_NO_MORE_FILES { return (all, 0u32) }
            return (all, err)
        }
        let (entries, parsed) = parse_dir_buffer(buf, buf.len())
        if !parsed { return (all, 0xFFFF_FFFFu32) }  // corrupt buffer sentinel
        for e in entries { all.push(e) }
    }
}
```

Open questions the snippets deliberately leave for the compiler/CI to answer
(each is a one-line fix if Blood disagrees): `defer` with a service call,
`for e in entries` move semantics, `needs { Kernel32 }` on a non-entry fn
(guide says entry must `provide`; interior `needs` should be fine),
`buf.len() as u32`, and whether the third duplicate-symbol binding links.

Option A probe (CI oracle + single-file query), using declarations that
already exist:

```blood
pub fn probe_file(path: str) -> (u64, u32, u32) needs { Kernel32 } {
    // returns (allocated, reparse_tag, win32_error)
    let wide = utf16_nul(path)
    let h = Kernel32.create_file_w(wide, FILE_READ_ATTRIBUTES,
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        None, OPEN_EXISTING,
        FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT, None)
    if handle_is_invalid(h) { return (0u64, 0u32, Kernel32.get_last_error()) }
    defer Kernel32.close_handle(h)
    let std_info = FileStandardInfo { alloc_size: 0, eof_size: 0,
        num_links: 0, delete_pending: 0, dir: 0, _pad: 0 }
    if Kernel32.get_file_standard_info(h, FILE_STANDARD_INFO_CLASS,
            std_info, 24u32) == 0 {
        return (0u64, 0u32, Kernel32.get_last_error())
    }
    let tag_info = FileAttrTagInfo { attrs: 0, reparse_tag: 0 }
    let tag: u32 = 0
    if Kernel32.get_file_attr_tag_info(h, FILE_ATTRIBUTE_TAG_INFO_CLASS,
            tag_info, 8u32) != 0 {
        tag = tag_info.reparse_tag
    }
    (std_info.alloc_size as u64, tag, 0u32)
}
```

## CI proof plan (extends existing non-blocking FFI step)

Fixtures created in pwsh on the runner, then `ffi-spike.exe probe <dir>`
(new spike main mode) prints `name logical allocated attrs tag id_lo` lines;
pwsh asserts:

1. Normal file 100 B → allocated is cluster multiple (4096 on runner) and
   equals Option A `probe_file` alloc for the same file. **B == A parity.**
2. Sparse file (`fsutil sparse setflag`, 100 MiB logical, 4 KiB written) →
   allocated ≪ logical, B == A.
3. Compressed file (`compact /c`) → allocated ≤ logical, B == A.
4. Hardlink pair (`mklink /H`) → same FileId, counted once.
5. Junction (`mklink /J`) + symlink (`mklink`, may need privilege — skip
   gracefully) → tag 0xA0000003 / 0xA000000C, not followed.
6. Unicode/Urdu filename + >260-char path via `\\?\` → name round-trips.
7. Directory with >64 KiB of entries (2,000 files) → multi-buffer loop,
   count exact, terminates on ERROR_NO_MORE_FILES.
8. SDK constants audit: grep runner SDK `winbase.h`/`winnt.h` for class
   values 0x13/0x0A/0x0E, tag values, Cloud Files tag set; fail on drift.
9. Timing line (informational, not a gate): enum 2,000-file dir, print ms;
   compare Option A loop over same files. Feeds the cost table above with
   real numbers.

Promotion: existing rule (2 green → blocking), then app integration lane
wires `enum_dir` into the Windows walker behind the fallback ladder, sets
`is_reparse`/`is_cloud`/`age_days`, and exports real `allocated_bytes`.
Linux walk unchanged (allocated unknown).

## Risks

- **R1 Duplicate-symbol ×3:** third binding of `GetFileInformationByHandleEx`
  may fail to link where ×2 worked. Mitigation: single generic buffer
  variant + parse Option A structs from bytes too (drop typed variants).
- **R2 Buffer lifetime:** guide rule — buffers free after last use; the
  64 KiB `Vec<u8>` must stay live across the call (`defer keep(buf)` if the
  compiler frees early). Same for `wide` path buffer.
- **R3 Alignment:** entries are 8-aligned by contract; our byte-offset
  parser doesn't care, but `NextEntryOffset` validation must not reject
  valid unaligned-name entries (only the offset itself is aligned).
- **R4 Filesystem variance:** exFAT/FAT32/network shares may reject 0x13 or
  return AllocationSize = logical. Fallback ladder + `allocated_source`
  labelling; never present logical as allocated (FR-02).
- **R5 Cloud placeholder semantics:** enumeration itself must not hydrate
  (it shouldn't — no data access); CI can't easily fixture OneDrive, so
  N4200 manual test with a placeholder file is a release gate, and the
  never-open rule for recall attrs is defence in depth.
- **R6 ADS/resident/dir-allocation accounting** (above): walk numbers will
  differ slightly from MFT/WizTree until parity rules are pinned. Publish
  the definition; parity gate compares like-for-like.
- **R7 Blood unknowns:** `defer`+service call, interior `needs { Kernel32 }`,
  iterator move semantics — each could need a small reshaping; parser half
  is pure and testable on Linux first to shrink the Windows debug loop.
- **R8 TOCTOU/churn:** entries can vanish between enum and any later probe;
  treat per-entry errors as skipped+counted (existing walker contract),
  never abort the scan.

## Sources

- Microsoft Learn, FILE_ID_EXTD_DIR_INFO (winbase.h): class 0x13/0x14,
  AllocationSize cluster multiple, ReparsePointTag valid iff reparse attr —
  https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_id_extd_dir_info
- Repo: `src/ffi/FFI_SPIKE.md`, `src/ffi/win32.blood`, `docs/ci/FFI_CI.md`,
  `app/walk.blood`, `app/core.blood` (flags), `app/main.blood` (export 0s).
- Cost figures are engineering estimates pending CI fixture 9 + N4200 runs;
  the 38.2 s / 37,907-item baseline is Zefi's real Downloads scan, 28 Dec 2026.
