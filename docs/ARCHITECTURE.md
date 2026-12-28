# FaislaDisk — Architecture

**Status:** Sprint 0 baseline, 28 Dec 2026 · **Product:** Windows storage analyser in Blood
(pre-alpha), low-spec-first (Pentium N4200, 4 cores, 8 GB RAM, no AVX2), MIT, read-only
until Phase 5. Companion docs: `docs/SDLC.md`, `docs/adr/ADR-001..006`, Spec v1 §5–6.

## 1. System overview

FaislaDisk has two scan engines feeding one in-memory index, one verdict engine, and
(Phase 4) one GUI. The main process always runs **unelevated**; only a short-lived helper
ever holds admin rights, and only to stream raw NTFS metadata (ADR-005).

```mermaid
flowchart TB
    subgraph MAIN["faisladisk.exe — unelevated (asInvoker)"]
        CLI["src/cli<br/>args, tables, CSV/JSON export"]
        GUI["GUI (Phase 4)<br/>tree + treemap + inspector"]
        CORE["src/core<br/>domain types, SoA index,<br/>aggregation, verdict engine, i18n"]
        SCAN["src/scan<br/>volume probe, walk engine,<br/>engine selection"]
        MFT["src/mft<br/>MFT record parser (byte-offset,<br/>bounds-checked, fuzzed)"]
        CLI --> CORE
        GUI --> CORE
        SCAN --> CORE
        MFT --> CORE
        SCAN --> MFT
    end
    subgraph HELPER["faisladisk.exe --elevated-helper — admin, short-lived"]
        RAW["Open \\\\.\\C: GENERIC_READ<br/>FSCTL_GET_NTFS_VOLUME_DATA<br/>stream $MFT chunks"]
    end
    DISK[("NTFS volume<br/>$MFT")]
    FS[("Filesystem<br/>FindFirstFileExW")]
    SCAN -- "spawn + UAC (user consent)" --> HELPER
    HELPER -- "named pipe: length-prefixed<br/>raw record chunks (untrusted)" --> MFT
    RAW --> DISK
    SCAN --> FS
```

## 2. Data flow: scan → index → verdict → UI

1. **Probe** (`src/scan`): identify target volume by GUID/serial, filesystem type,
   cluster/record size, elevation state. Engine selection per Spec §5.1 fallback matrix:
   NTFS+admin-consent → MFT; otherwise → walk. Single-folder targets always walk.
   Probe failure never fails the scan — it degrades to walk with a visible notice.
2. **Scan**:
   - *MFT path:* helper streams raw `$MFT` in 8–16 MB chunks over a named pipe;
     3 parser workers in the main process parse disjoint record ranges (fixup validation,
     attribute walk, bounds checks — Spec §5.2) into disjoint SoA slices.
   - *Walk path:* 4 threads max, work-stealing directory queue,
     `FindFirstFileExW(FindExInfoBasic + FIND_FIRST_EX_LARGE_FETCH)`, hardlink dedup
     by file ID, reparse points recorded as leaves and never followed.
3. **Index** (`src/core`): Struct-of-Arrays keyed by MFT record number (walk path assigns
   synthetic IDs). Aggregation is O(n) counting-sort by depth, iterative, no recursion.
   Extension records merge into base records after the streaming pass; orphans and
   parent-cycle breaks land in an "[Orphaned]" node; NTFS system records 0–23 fold into
   "[System / NTFS metadata]". Totals must reconcile:
   `used = Σ allocated + metadata + inaccessible + corrupt + unaccounted`, or say why not.
4. **Verdict** (`src/core`): pure function over (path class, extension, size, age,
   reparse/cloud flags, protected-path rules) → `Safe | Review | DoNotDelete` + reason
   key. No I/O, no locale strings — returns i18n keys (ADR-006). Deterministic and
   property-testable; identical input ⇒ identical verdict on every engine.
5. **Present** (`src/cli`, later GUI): top folders/files (bounded heap K=1000, never a
   full sort), type breakdown, search/filter, CSV/JSON export. Names stay UTF-16 in the
   arena; conversion happens lazily for visible rows/export only. Every result carries
   snapshot metadata: start/end time, volume identity, method (MFT/walk), elevation.
6. **Incremental (Phase 3):** USN Journal delta → re-read changed MFT records → patch
   index + ancestors. Journal ID change or wrap ⇒ full rescan (Spec §5.3).

## 3. Module boundaries (`src/`)

| Module | Owns | Must never |
|---|---|---|
| `src/core` | Domain types (sizes: logical/allocated/reclaimable as distinct types), SoA index, aggregation, verdict rules, i18n key lookup, snapshot metadata | Do I/O, call Win32, format locale strings, know which engine produced the index |
| `src/scan` | Volume probe, engine selection, walk engine, helper spawn/IPC client, cancellation | Parse MFT bytes, delete/modify anything, follow reparse points, open file contents (cloud hydration) |
| `src/mft` | Pure byte-buffer → record parsing: fixup, attributes, runlists, extension merge inputs | Open handles, allocate unboundedly, trust any offset/length, panic on corrupt input |
| `src/cli` | Argument parsing, rendering, export (CSV formula-injection escaping), exit codes | Contain verdict or scan logic (thin shell over core/scan) |

Dependency direction is one-way: `cli → scan/mft → core`. `core` depends on nothing;
`mft` depends only on `core` types. This is what makes the parser fuzzable in isolation
and the verdict engine testable without a disk. Win32 FFI (`extern service`, kernel32)
is confined to `src/scan` and the helper entry point; `std.Unsafe` raw pointers live
only there. Future GUI is another thin shell beside `cli`, not a rewrite.

## 4. Threading model (4 weak cores, no oversubscription)

- **MFT scan:** 1 reader (pipe/disk, large sequential reads, double/triple buffer) +
  3 parse workers on disjoint record ranges writing disjoint SoA slices — lock-free by
  construction, no shared mutable state, no atomics in the hot path.
- **Walk scan:** ≤4 threads, work-stealing directory queue; enumeration is syscall-bound,
  more threads only thrash Defender and the cache.
- **Aggregation/verdict:** single-threaded O(n) passes; measured budget 0.2–0.6 s at
  ~600k files — parallelising it would cost more in synchronisation than it saves.
- **UI thread** (Phase 4) never blocks on scan; progress via counters, cancellation is
  cooperative and yields a labelled partial snapshot.
- Blood structured concurrency (`scope`/`fork`, `PoolTasks`); foreign calls from worker
  tasks require `shareable extern service` (Sprint 0 spike verifies scaling).

## 5. Memory budget (cap 96 B/file, stretch 64)

SoA columns indexed by record number — record number *is* the index, no hashmap in the
hot path, parent is an O(1) index (ADR-003):

| Field | Bytes |
|---|---|
| parent index (u32) | 4 |
| allocated (u64) + logical (u64, deferrable column) | 16 |
| name offset (u32) + length (u16) + flags (u16) | 8 |
| first-child (u32) + child count (u32), CSR children | 8 |
| mtime (u32, optional) + sequence (u16) | 6 |
| **Core columns** | **~38–46** |
| Name arena (UTF-16, avg 15–25 chars, per-worker arenas) | 30–50 |
| **Total retained** | **~64–96 B/file** |

At 1M files: 64–96 MB retained, **peak RSS < 200 MB** (vs incumbents ~250–470 B/file).
Rules that protect the budget: stream MFT chunks, never retain the raw MFT; parse in
place, copy only names; no UTF-16→UTF-8 during scan; no per-file allocation; chunk
buffers are the only large transient (≤ 3 × 16 MB). Walk path budget: peak < 150 MB.

## 6. Error handling

Blood typed effects (`fails {...}`) make failure modes part of signatures; no exceptions
across module boundaries, no panics on untrusted input.

- **Record-level:** corrupt/`BAAD`/fixup-mismatch/attribute-loop ⇒ skip record, increment
  diagnostics counter, continue. A bad record never aborts a scan and never changes
  other records' totals (property-tested).
- **Engine-level:** volume open/FSCTL/helper failure ⇒ fall back to walk, surface the
  reason in UI + snapshot metadata. Elevation declined ⇒ walk, no nagging.
- **Partial results are labelled, never silent:** "size incomplete" (unsupported
  non-resident `$ATTRIBUTE_LIST`), inaccessible counts (walk), unaccounted space line,
  stale indicator when USN shows churn during scan.
- **Checked arithmetic everywhere** in the parser: 64-bit sizes, runlist extents validated
  against volume bounds, allocation caps proportional to input size, iteration caps on
  attribute walks. Fail a record, never the process.
- **Cancellation** at any point yields a consistent, labelled partial snapshot or nothing
  — never a half-aggregated index presented as complete.

## 7. Security boundaries

- **Privilege split (ADR-005):** main app `asInvoker`; helper is the same binary
  re-invoked as `--elevated-helper` after explicit UAC consent, opens the volume
  `GENERIC_READ` with share read/write, never locks/dismounts/writes, streams chunks,
  exits. Fixed request schema (volume GUID + mode), no shell, no network, no delete APIs
  reachable in helper mode. Parser runs unelevated: a parser exploit is not an admin exploit.
- **IPC:** named pipe with per-user ACL, length-prefixed frames, hard frame-size cap.
  Helper output is treated as untrusted bytes by `src/mft` exactly like raw disk bytes.
- **Disk is untrusted input** (Spec §6.1.6): full bounds-checking + structure-aware
  fuzzing gate before any public release; extra care because Blood's ownership checker
  has known gaps and FFI bypasses it.
- **No network, ever:** no telemetry/analytics/crash-upload/update-check in scanner or
  helper. Design rule, not a setting.
- **Filenames are private:** local-only cache (opt-in, per-user ACL), redacted logs,
  export warnings, "delete cached scan" action.
- **Read-only until Phase 5** (ADR-004): no delete/move/rename/ACL/chkdsk anywhere in
  the binary; Phase 5 cleanup is Recycle-Bin-only behind its own release gate.
- **Never** ask for admin at launch; never suggest disabling UAC/SmartScreen/Defender.
  Unsigned-exe SmartScreen friction is documented honestly; SignPath Foundation signing
  is the planned path after first public release (Spec §6.5).

## 8. Build & release shape

GitHub Actions Windows runner (`windows-2022` pinned) builds with `BLOOD_CPU=x86-64`
(no AVX2 — N4200-safe); releases are never built on Zefi's PC. Portable ZIP + SHA-256
first, winget `Zefi.FaislaDisk` at v1. Blood version + archive SHA-256 pinned per phase
(ADR-001); upgrades only between sprints with full test pass.
