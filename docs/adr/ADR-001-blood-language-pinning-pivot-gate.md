# ADR-001: Build in Blood, pinned toolchain, with a Rust pivot gate

**Date:** 28 Dec 2026 · **Status:** Accepted (Sprint 0 gate pending)

## Context

Zefi chose Blood (Anomaly's language) for FaislaDisk. Blood is early pre-alpha
(v0.0.25, 27 Dec 2026), self-hosting, LLVM-based, with ownership checking without a GC
or lifetime annotations, typed effects, refinement types, and built-in property-based
testing. Its Windows x64 target is experimental and CI-tested; there is **no backward
compatibility before 1.0** and releases landed every few days in Dec 2026. The target PC
(Pentium N4200) has no AVX2, so builds must set `BLOOD_CPU=x86-64`. FFI can express
kernel32 linking, but packed structs/bitfields are not representable, and raw pointers
require `std.Unsafe` in local `ffi` packages. Headline Blood benchmarks are
project-reported and workload-specific; we do not rely on them.

## Decision

Build FaislaDisk in Blood, with the **exact Blood version + archive SHA-256 pinned**
(`toolchain/PINNED.md`, `toolchain:` in `package.blood`). Upgrades happen only between
sprints/phases, on a branch, with the full test suite green before merging. Releases
build on GitHub Actions Windows runners (`windows-2022`, `BLOOD_CPU=x86-64`), never on
Zefi's PC. Architecture keeps language-specific surface small (FFI confined to
`src/scan` + helper; `core`/`mft` are pure logic) so a pivot stays cheap.

**Pivot gate:** at the end of Sprint 0 (and again at Phase 2), if Blood cannot cleanly
do volume ioctls / raw MFT reads / reproducible Windows CI within the spike budget,
pivot to Rust instead of sinking more weeks. If spikes pass, stay with Blood even if
slow — the showcase value is part of the product.

## Alternatives considered

- **Rust from day one:** mature Windows/FFI story, but abandons Zefi's explicit goal
  (build in Blood) and the portfolio differentiation; kept as the pivot target.
- **C#/.NET or Go:** faster GUI path, but GC/runtime weight fights the ≤96 B/file,
  low-spec positioning and neither is the point of the project.
- **Track Blood HEAD unpinned:** fastest fixes, but breaking changes would land
  mid-sprint on a solo 5–8 hrs/week schedule — rejected.

## Consequences

- Sprint 0 is feasibility-first (Spiral): hello build, Fs audit, FFI spike
  (`CreateFileW`, `DeviceIoControl`, UTF-16), Actions Windows build run on the N4200.
- MFT parsing is byte-offset based, never packed `@repr(C)` structs.
- Every Blood upgrade is a deliberate, tested event; pin bumps are their own commits.
- If the pivot gate fires, `core` design, fixtures, verdict rules, and docs carry over;
  only `scan`/`mft` implementation language changes.
