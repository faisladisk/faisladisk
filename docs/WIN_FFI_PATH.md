# Windows FFI build path — Blood 0.0.25 (Sprint 5 Lane 1)

Question: how does kernel32 directory enumeration
(`spikes/ffi-enum/`, parser 10/10) enter the shipping app without breaking
the Linux build? Sprint 4 recorded the blocker as "no target-conditional
FFI found; adding the `ffi:` block breaks Linux at native link
(`undefined symbol: GetTickCount64`)" (`app/WALK_API.md`).

**Answer: Blood 0.0.25 has no `cfg`/conditional compilation, but it has
two mechanisms that compose into a single-package solution** — per-OS
`Ffi` link config (`linux: Link { c_sources: [...] }` stub) and
compile-time target intrinsics (`std.os.windows()`) whose dead branch is
eliminated in release builds. Both were probe-verified on this VM with the
pinned toolchain (`toolchain/blood-0.0.25/blood`, Blood 0.0.25) in
`/tmp/winffi/p1..p5` (throwaway probes, not committed).

## Evidence

Guide/help/std.sig findings:

- `blood guide ffi`: `extern service` needs `ffi: Ffi { symbols: [...] }`;
  C build config is per-OS: `Ffi.{common,macos,linux,windows}` `Link`
  fields `c_sources`, `include_dirs`, `c_flags`, `libs`, `lib_dirs`,
  `frameworks`, `ld_flags`. Windows-only extras:
  `-Wl,/SUBSYSTEM:WINDOWS`, `-Wl,/DELAYLOAD:<name>.dll`.
  External FFI deps need `Dep { allow_ffi: true }` or a root `Grant`.
- `blood guide packages`: no conditional deps, no per-target file
  inclusion. `batches`/`unloaded` exist as fields but are documented only
  for test batches — no target marks. Workspace = several packages, each
  built separately.
- `blood guide traps` / `language`: no `cfg`, no conditional compilation
  mentioned anywhere; "Not here yet" lists no imports/dyn/etc.
- `share/skill/std.sig:3220-3224`: `enum std.os.Os { Linux, MacOs,
  Windows, Wasm }`, `std.os.target()`/`target_os()` are
  `@intrinsic("target_os_enum")`/`@intrinsic("target_os")`,
  `std.os.linux()` is `@intrinsic("target_linux")`; std itself uses
  `const X = match std.os.target() { .Linux => .., .Windows => .. }`
  (e.g. `SO_REUSEPORT`, std.sig:3576) — target is a compile-time const.
- No `dlopen`/`dlsym`/`LoadLibrary`/`GetProcAddress` in std.sig/pkg.sig.
  `"@indirect"` symbols exist (guide ffi) but are for callback wiring,
  never matched by `*`; no documented dynamic-loading route.
- `blood build -h`: `--target TRIPLE` exists; supported list includes
  `windows-x64`/`windows-arm64` (from the unrecognized-target error).

Probe results (Linux VM, Blood 0.0.25, `GetTickCount64` extern service,
`windows: Link { libs: ["kernel32"] }`):

| Probe | Shape | Result |
|---|---|---|
| p1 | call under `if std.os.windows() { provide { Kernel32 } { .. } }` in `main` | check ✅, **release build ✅, runs** (`not windows`); symbol absent from binary (`nm`/`strings` clean) |
| p2 | same call under a **runtime** guard (env var) | check ✅, build ❌ `ld.lld: undefined symbol: GetTickCount64` — exact Sprint 4 error reproduced |
| p3 | `shareable extern service`, `needs { Kernel32 }` propagated, guard at provide site in `main`, pure test block | check ✅, **test 1/1 ✅**, release build ✅, runs fallback |
| p4 | unconditional `provide { Kernel32 }` at `main` root, guard **inside** callee (`scan_like`) | release build ✅ runs fallback; **dev build ❌** undefined symbol; test ✅ |
| p5 | runtime guard **+** `linux: Link { c_sources: ["stub.c"] }` defining the symbol | **release ✅ and dev ✅**, runs; stub callable (returns sentinel 0) |
| p4 cross | `blood build --release --target windows-x64` (and `x86_64-pc-windows-msvc`) from Linux | ❌ `lld-link: could not open 'kernel32.lib'` (+ `synchronization.lib`, `bcrypt.lib`) — no Windows SDK on VM |

Two wiring rules proven along the way:

- `provide { Kernel32 }` for an extern service is **roots-only**
  (`main`/tests). A helper doing `provide` is refused
  (`service_wiring`); helpers declare `needs { Kernel32 }` and the effect
  propagates to `main` (guide effects: roots wire provide).
- Dead-branch elimination is an **optimiser** behaviour: release builds
  drop the Windows branch and its symbol references; dev builds keep
  them and fail to link on Linux. Guard-only is therefore not sufficient.

## Ranked options

### 1. Single package: guard + per-OS C stub (recommended)

Keep one `app/` package and one entry. Add to `app/package.blood`:

```blood
ffi: Ffi {
    symbols: [
        "CreateFileW", "CloseHandle", "GetLastError",
        "GetTickCount64", "GetFileInformationByHandleEx",
    ]
    linux: Link { c_sources: ["ffi_stub.c"] }
    macos: Link { c_sources: ["ffi_stub.c"] }
    windows: Link { libs: ["kernel32"] }
}
```

- `app/ffi_stub.c` defines each symbol returning an error sentinel
  (`INVALID_HANDLE_VALUE`-shaped `-1` for `CreateFileW`, `0`/`FALSE`
  elsewhere, `GetLastError` → `ERROR_CALL_NOT_IMPLEMENTED`-shaped 120).
  It is compiled **only** on Linux/macOS; on Windows the real kernel32
  symbols link. The stub is defence-in-depth, never expected to run:
- Every extern call site is dominated by `if std.os.windows() { .. }`
  (or `match std.os.target()`), with the Fs walk as the else branch and
  `allocated_source="unknown"` there. In release builds the Windows
  branch + symbols are eliminated on Linux (p1/p4); in dev builds the
  stub satisfies the linker (p5). Either mechanism alone has a hole;
  together they cover dev/release/test on Linux and release on Windows.
- `shareable extern service Kernel32` (already the ffi-enum shape) so
  `par_map` workers can enumerate; `needs { Kernel32 }` propagates
  through `walk_scan_prog`/bucket fns to `main`, which adds
  `Kernel32` to its root `provide { std.sys.Host, std.tasks.PoolTasks,
  Kernel32 }`. No duplicate dispatch: the same `run` path executes on
  both OSes, branching only at enumeration.
- Audit surface unchanged: exact symbol list, read-only, stub adds no
  capability (it can only fail). Clean-room/MIT unaffected (own C code).
- Risks: stub signatures must match symbol names exactly (calling
  convention irrelevant — never called on Linux, and the guard makes a
  call a bug the sentinel surfaces as a scan error, not UB); a future
  Blood version could change DCE or `c_sources` semantics — pinned
  0.0.25 + CI matrix below catches it; wasm target would need its own
  answer (not a current target).

### 2. Guard-only single package (no stub) — rejected as sole mechanism

Release-only proof (p1/p3/p4) but **dev build breaks on Linux** (p4).
Local development, `blood build --dev`, and any future non-optimised CI
step would fail. Acceptable only as the runtime half of option 1.

### 3. Separate Windows package/binary sharing a library

Workspace with a shared lib package plus `app` (portable) and a Windows
entry package carrying the `ffi:` block (guide packages: `.Path` deps,
`allow_ffi` for external FFI deps). CI builds different packages per OS.
Clean isolation, but: entry/dispatch/`provide` wiring duplicated,
effect rows diverge between entries, two binaries to version/test, and
the shared-lib split forces a package-boundary refactor of today's
single-namespace `app/*.blood` siblings. Fallback if option 1 fails in
Windows CI (e.g. stub accidentally compiled there, or symbol clash R1).

### 4. Helper process (separate exe) — wrong tool for enumeration

The ADR-005 elevated helper (`docs/MFT_HELPER.md`) is right for raw MFT
(admin, zero-command pipe). Directory enumeration is per-directory,
parallel, and unelevated; routing it through IPC means either chatty
round-trips or duplicating the walk engine in the helper. Keep helper
for MFT only.

### 5. FFI in a dependency package (`allow_ffi`) — does not solve linking

`Dep { allow_ffi: true }` is a permission grant, not conditional
linking. If app code references the dep's extern service, the symbol
reference exists on Linux exactly as in p2. Only helps if the dep is
never referenced — i.e. not integrated.

### 6. Cross-compile `--target windows-x64` from Linux — blocked on SDK

Target is recognised and codegen reaches `lld-link`, but linking needs
`kernel32.lib`/`synchronization.lib`/`bcrypt.lib` (Windows SDK import
libs) absent on the VM. Vendoring SDK libs has licensing/size problems;
GitHub Actions `windows-2022` already builds the exe (run #11 proven).
No change to CI shape.

### 7. Dynamic loading (`@indirect`, dlopen-style) — no supported route

No `dlopen`/`LoadLibrary` surface in std.sig; `@indirect` is callback
wiring, and raw function pointers need `std.Unsafe` in a local `ffi`
package. Building our own loader is pre-alpha-unsafe and unauditable
against the exact-symbol rule. Rejected.

### 8. Wait for upstream conditional FFI — gate, not a plan

Blood is pre-alpha and pinned; a future `cfg`-style feature would
simplify option 1 (stub deletable). Revisit at each toolchain upgrade
between sprints (ADR-001 pivot gate unchanged). Do not block Sprint 5
on it.

## Integration recipe (option 1, for the integration lane)

1. `app/package.blood`: add the `ffi:` block above (symbols = ffi-enum's
   five, nothing more).
2. `app/ffi_stub.c`: sentinel definitions for the five symbols, header
   comment stating Linux/macOS-only, never-called, guard contract.
3. Move `shareable extern service Kernel32` + `enum_dir` +
   `parse_dir_buffer` from `spikes/ffi-enum/main.blood` into
   `app/winffi.blood` (namespace `faisladisk`, `winffi_` prefix);
   parser tests move with it (must stay green on Linux).
4. Walk: bucket worker branches `if std.os.windows() { enum path } else
   { Fs path }`; allocated/reparse/FileId fill only on enum path,
   `allocated_source="dir-enum-extd"` there, `"unknown"` on Fs path
   (docs/ALLOCATED_WIRING.md). Fallback ladder per FFI_ALLOCATED.md.
5. `main`: root `provide` gains `Kernel32`; `needs` rows updated
   through `walk_scan_prog` callers.
6. Verification matrix before merge:
   - Linux: `blood check`, `blood test` (48+parser tests),
     `blood build --dev` **and** `--release`, scan parity exact
     (979 / 4,686,532,393 B), `allocated_source="unknown"`.
   - Windows CI (gated, existing workflow): check/test/release build,
     smoke + allocated fixtures (docs/ci/SPRINT4_CI.md), FFI tick step.
   - N4200: hash-first artifact, `bench D:\Downloads` vs 20.839 s /
     1,594 items/s baseline, allocated vs Explorer "Size on disk".
7. If Windows CI shows stub compiled on Windows or duplicate-symbol
   (R1, third `GetFileInformationByHandleEx` binding vs `src/ffi`),
   fall back to option 3 — do not weaken the guard/stub contract.

No `app/` edits were made by this lane; probes lived in `/tmp/winffi/`.
