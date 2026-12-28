# ADR-003: Struct-of-Arrays index keyed by MFT record number

**Date:** 28 Dec 2026 · **Status:** Accepted

## Context

Incumbent analysers use ~250–470 bytes/file at million-file scale. FaislaDisk's wedge is
low-spec-first: ≤96 B/file retained (stretch 64), peak RSS < 200 MB at 1M files on an
8 GB N4200 machine. The MFT already gives every file a dense integer identity — its
record number — and every `$FILE_NAME` carries its parent's record reference. A
pointer-chasing tree of heap objects would waste both memory and cache.

## Decision

Store the scan index as **Struct-of-Arrays columns indexed by MFT record number**
(walk engine assigns synthetic dense IDs in the same layout):

- Columns: parent u32; allocated u64 + logical u64 (deferrable); name offset u32 +
  length u16 + flags u16; first-child u32 + child count u32 (CSR children);
  mtime u32 (optional) + sequence u16. Core ~38–46 B/file.
- Names live in per-worker UTF-16 arenas (~30–50 B/file); no UTF-8 conversion during
  scan, lazy conversion for visible rows/export.
- Record number *is* the index: no hashmap in the hot path, parent lookup O(1),
  parse workers write disjoint slices lock-free.
- Aggregation by counting-sort on depth, O(n), iterative; largest-files via bounded
  heap K=1000; treemap layout capped at 20–50k rectangles.
- Raw MFT is streamed in chunks and never retained; no per-file allocations.

## Alternatives considered

- **Array-of-Structs / object tree:** simpler code, but pointer chasing, per-node
  allocation, and padding blow the memory cap and cache behaviour on a CPU with no L3.
- **Hashmap keyed by path or file ID:** needed only if identity were sparse; MFT record
  numbers are dense, so a hashmap is pure overhead in the hot path.
- **SQLite/on-disk index:** durable and queryable, but slower, heavier, and filenames
  at rest raise the privacy bar; revisit only if Phase 3 cache needs it.

## Consequences

- Code is less ergonomic than objects: column accessors in `src/core` hide the layout;
  domain types (logical/allocated/reclaimable) stay distinct at API boundaries.
- Extension records merge after the streaming pass; orphans/cycles get explicit buckets.
- Memory math is a release gate: benchmark harness reports B/file and peak RSS on every
  perf-relevant change (Definition of Done, `docs/SDLC.md`).
- The layout is engine-agnostic, so walk and MFT results share aggregation, verdicts,
  export, and (Phase 4) GUI code unchanged.
