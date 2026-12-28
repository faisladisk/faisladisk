# src/ffi — Win32 FFI boundary

All raw Win32/kernel32 access for FaislaDisk lives here and nowhere else.
`scan` and the elevated helper (ADR-005) call this module; `core` never sees
a handle, a raw pointer, or a Win32 error code.

| File | What |
|---|---|
| `win32.blood` | Draft kernel32 declarations (`shareable extern service Kernel32`), `@repr(C)` structs, UTF-16 path helper. **UNCOMPILED-ON-WINDOWS** — typechecked on Linux only. |
| `package.blood` | Spike package manifest: `ffi: Ffi { symbols: [...], windows: Link { libs: ["kernel32"] } }`. In the real workspace this block merges into the root package. |
| `FFI_SPIKE.md` | Sprint 1 Lane 5 spike report: grounding citations, verdict, CI proof checklist. |

Rules (from spec §5.7/§6, ADR-005):

- Read-only surface: no write/delete/move APIs are declared here, ever, in
  the helper path. Adding a symbol to `package.blood` is a reviewed change.
- `std.Unsafe` (raw `Ptr`/`MutPtr` ops) is confined to this local package;
  downloaded dependencies cannot use it.
- Every failed call reads `GetLastError` immediately, same thread.
- Buffers passed to C stay live until the call returns (`defer keep(v)`
  pattern from `blood guide ffi` if a buffer's last Blood use precedes it).
