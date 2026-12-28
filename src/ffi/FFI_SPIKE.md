# Sprint 1 Lane 5 — Windows FFI Spike

**Date:** 28 Dec 2026 · **Blood:** 0.0.25 (pinned, see `toolchain/PINNED.md`)
**Verdict: FFI path CREDIBLE** — every declaration FaislaDisk needs is
expressible and typechecks today; what remains unproven is exactly and only
the Windows link + runtime behaviour, which the CI Windows job must prove
(checklist at the end). No blocker found. No Windows machine was available;
nothing here has run on Windows.

## What was actually done (evidence)

Draft package in this directory (`package.blood` + `win32.blood`, marked
UNCOMPILED-ON-WINDOWS), then on the Linux VM:

```
$ blood check
ok: check

$ blood build -o /tmp/ffi-spike-bin
error: native link failed for ffi.main -> /tmp/ffi-spike-bin
ld.lld: error: undefined symbol: GetTickCount64
```

That is the best possible Linux outcome: the full declaration surface —
`shareable extern service`, 10 kernel32 symbols, `@repr(C)` structs,
`@repr(transparent)` handle, `@ptr` flat pointers, `Option<Ptr<u8>>` NULLs,
scalar/struct out-params, duplicate C symbol bound to two Blood functions
(`GetFileInformationByHandleEx` ×2), `std.utf16` conversion, and the
`provide { Kernel32 }` wiring — **typechecks**, and codegen emits a real
reference to `GetTickCount64` that only fails at native link because Linux
has no kernel32. The compiler also taught two things by error message:
an entry point cannot list an `extern service` in `needs` (must `provide`
it in the body), and `entry:` is `"<namespace>.main"`, not the file stem.

## Grounding (exact sources, Blood 0.0.25)

- `blood guide ffi`: `extern service Name { fn op(p: T) -> R = "c_symbol"; }`;
  needs `ffi: Ffi { symbols: [...] }` in `package.blood` (exact or trailing
  `*`); external FFI deps need `Dep { allow_ffi: true }`.
- `blood guide ffi`: link config `Ffi.{common,macos,linux,windows}` `Link`
  fields `c_sources, include_dirs, c_flags, libs, lib_dirs, frameworks,
  ld_flags`; Windows `ld_flags` include `-Wl,/SUBSYSTEM:WINDOWS` and
  `-Wl,/DELAYLOAD:<name>.dll`.
- `blood guide ffi`: `x: [T]`/`mut x: [T]` = `(ptr, size_t)`;
  `@ptr x: [T]`, `@ptr mut x: [T]`, `@ptr x: Option<[T]>` = flat `T *`.
- `blood guide ffi`: flat `@repr(C)` struct — `s: S` = `const S *`,
  `mut s: S` = `S *`, `move s: S` = by value; returns by value.
- `blood guide ffi`: handles `@repr(transparent) struct H { priv raw: u64 }`
  (`priv` required); NULL traps `assertion_failed`, use `Option<H>`.
- `blood guide ffi`: `std.ffi.{Ptr,MutPtr}` `from_raw/read/write`/arithmetic
  need `std.Unsafe` (local `ffi` packages only); `raw/null/is_null` don't.
  `std.ffi.CStr` is `const char *` — useless for `W` APIs, hence UTF-16.
- `blood guide ffi`: "Buffers free after last use, even if C holds the
  address. Keep it to block end: `defer keep(v)`."
- `blood guide concurrency`: "Workers reach only `shareable` services and
  state… most `std.os`, `Bytes.read_from_fd` and C calls don't [lend the
  slot]" — a blocking `ReadFile` occupies its PoolTasks thread.
- `std.sig:3249` `shareable extern service std.os.Libc` (+ fn-per-symbol
  shape, e.g. `read(fd, mut buf: [u8]) -> i64 fails { Errno } = "read"`) —
  the pattern `win32.blood` copies, minus `fails { Errno }` (Win32 errors
  are not errno; we read `GetLastError` ourselves).
- `std.sig:5780` `WinByHandleFileInfo`, `std.sig:5782`
  `WinFileStandardInfo { alloc_size, eof_size, num_links, delete_pending,
  dir, _pad }`, `std.sig:5783`-area `WinFileAttrTagInfo` — std's own
  Windows layer already mirrors the three layouts we declare.
- `std.sig:6914-6915` `std.utf16.utf8_to_utf16_into / utf8_to_utf16`;
  `6919-6925` strict/lossy/WTF-8 decode back. UTF-16 conversion is std,
  not hand-rolled. (`std.sig:5870` internal `utf8_to_utf16_nul` exists but
  is not public surface we should depend on.)
- Spec §5.7: packed structs/bitfields/explicit enum discriminants not yet
  representable → MFT records parsed by byte offset (unchanged); raw
  pointers need `std.Unsafe`, restricted to local `ffi` packages — our own
  package qualifies, downloaded deps cannot.
- ADR-005: helper opens volume by GUID, `GENERIC_READ`, share read/write,
  `FSCTL_GET_NTFS_VOLUME_DATA`, streams `$MFT` chunks, exits; fixed schema.

## Declaration map (win32.blood)

| Need | Declaration | Notes |
|---|---|---|
| Open file/volume | `CreateFileW(@ptr path: [u16], access, share, Option<Ptr<u8>> security, disposition, flags, Option<WinHandle> template) -> WinHandle` | `@ptr` is load-bearing: a plain `[u16]` slice would inject a `size_t` and shift all args |
| Failure check | compare `raw == 0xFFFF…FFFF`, then `GetLastError() -> u32` | `INVALID_HANDLE_VALUE` is -1, **not NULL** — the guide's `Option<H>` pattern does not cover CreateFileW failure |
| Logical size | `GetFileSizeEx(h, mut size: i64) -> i32` | scalar out-param |
| Identity/nlink/times | `GetFileInformationByHandle(h, mut ByHandleFileInfo)` | 52-byte struct, mirrors `std.sig:5780` |
| **Allocated size** | `GetFileInformationByHandleEx(h, 1, mut FileStandardInfo, 24)` | the field `std.sys.Fs` doesn't expose (Sprint 0 audit) |
| Reparse tag | same symbol, class 9, `FileAttrTagInfo` | junction vs symlink vs cloud placeholder |
| Volume geometry | `DeviceIoControl(h, 0x00090064, None, 0, mut NtfsVolumeData, 96, mut bytes_returned, None)` | check `bytes_returned == 96` before trusting fields |
| MFT stream | `SetFilePointerEx` + `ReadFile(h, @ptr mut buf: [u8], u32 len, mut read, None)` | explicit `u32` length: Win32 takes DWORD, slice would inject size_t |
| Smoke test | `GetTickCount64() -> u64` | zero-arg link proof; first CI assertion |
| Close | `CloseHandle(h) -> i32` | every handle closed on every path (`defer`) |

Struct layouts are naturally aligned (52 / 24 / 8 / 96 bytes), so Blood's
missing packed-struct support does not bite here. It still bites for MFT
records — byte-offset parsing stands.

## UTF-16 approach

`std.utf16.utf8_to_utf16(path)` + push `0u16` (`utf16_nul` in win32.blood).
Caller prepends `\\?\` (or `\\?\Volume{GUID}\` in the helper, ADR-005)
before conversion for long paths. The `Vec<u16>` local stays live across
the call, satisfying the guide's buffer-lifetime rule. Reverse direction
(names coming back from Win32/MFT): `utf16_to_utf8_lossy` for display,
WTF-8 pair (`utf16_to_wtf8`/`wtf8_to_utf16`) where a name must round-trip
back into a Win32 call losslessly — lone surrogates in real filenames make
strict UTF-8 the wrong default.

## shareable + std.Unsafe rules

- `Kernel32` is declared `shareable extern service` because PoolTasks
  workers call it in parallel during the walk scan; per guide concurrency
  only shareable services are reachable from workers. Blocking calls
  (`ReadFile` on a slow disk) hold their thread — pool sizing (1 reader +
  3 workers on N4200) already assumes this.
- `std.Unsafe` is needed only for raw `Ptr`/`MutPtr` manipulation. The
  current draft avoids it entirely: NULLs are `Option<Ptr<u8>>.None`,
  buffers are `@ptr` slices, structs are `mut` out-params. If Sprint 3
  needs pointer arithmetic (e.g. overlapped I/O), it stays inside this
  local package — spec §5.7: downloaded deps cannot use `std.Unsafe`,
  our own package can. Keep the `needs { std.Unsafe }` surface grep-able
  and tiny; it is the audit boundary.

## Implications for the Sprint 3 MFT helper (ADR-005)

1. Helper needs only 5 symbols: `CreateFileW`, `DeviceIoControl`,
   `SetFilePointerEx`, `ReadFile`, `CloseHandle` (+ `GetLastError`).
   Ship the helper mode with exactly that reachable surface — no
   write/delete symbol is even declared in this module.
2. `NtfsVolumeData.mft_start_lcn * bytes_per_cluster` = `$MFT` byte
   offset; `mft_valid_data_length` bounds the stream. Fragmented `$MFT`
   (extents beyond the first) needs record-0 `$DATA` runlist parsing —
   already in the Sprint 0 MFT parser lane's scope, not FFI's.
3. Chunk reads of 8–16 MB via one reused `Vec<u8>` + `@ptr mut` slice;
   `bytes_read` checked per chunk, short read = error, never silent EOF
   mid-record (parser also bounds-checks, defence in depth).
4. Non-admin / access-denied path: `CreateFileW` on the volume returns
   INVALID_HANDLE + `ERROR_ACCESS_DENIED (5)` → main process falls back
   to walk scan with the localised notice (CLI spec). Never suggest
   disabling UAC.
5. `FILE_FLAG_BACKUP_SEMANTICS` is for opening directories in the walk
   engine; the volume open uses `GENERIC_READ` + share read/write/delete
   and no lock/dismount, per ADR-005.

## What the CI Windows job must prove first (in order)

1. **Link:** `blood build` with `BLOOD_CPU=x86-64` on windows-2022 links
   kernel32 from `windows: Link { libs: ["kernel32"] }` — or document that
   the default link already includes it and the explicit entry is inert.
2. **Smoke:** exe runs, `GetTickCount64` returns non-zero, exit code 0.
   Then Zefi runs the same exe on the N4200 (no AVX2 crash).
3. **CreateFileW + UTF-16:** open a file with a Unicode/Urdu name and a
   >260-char `\\?\` path; `GetFileSizeEx` matches a >4 GiB sparse file.
4. **Allocated size:** `FileStandardInfo.alloc_size` vs `fsutil`/Explorer
   for normal, sparse, and compressed files; reparse tag for a junction,
   a symlink, and (if available) a OneDrive placeholder — without opening
   (hydrating) the placeholder.
5. **Duplicate-symbol binding:** both `GetFileInformationByHandleEx`
   variants link and dispatch correctly (typechecked on Linux, link
   behaviour on Windows unverified).
6. **Volume path (admin):** `CreateFileW(\\?\Volume{GUID})` +
   `FSCTL_GET_NTFS_VOLUME_DATA`, `bytes_returned == 96`, geometry matches
   `fsutil fsinfo ntfsinfo`; non-admin run fails gracefully with code 5.
7. **SDK constants audit:** class IDs (1/9/18), FSCTL code, struct sizes
   (52/24/8/96) asserted against the runner's SDK headers — add a CI
   static-assert step so a wrong constant fails the build, not the scan.
8. **Parallel calls:** `shareable` service called from PoolTasks workers
   concurrently (walk-scan shape) without trap or serialisation surprise.

Until 1–3 pass, Sprint 3 planning treats FFI as credible-but-unproven;
if 1 fails, the pivot gate (ADR-001) is re-opened before more MFT work.
