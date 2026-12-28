# Allocated accounting wiring — exact code changes (Sprint 4 Lane 2)

**Date:** 29 Dec 2026 · **Status:** DESIGN, no `app/` edits in this lane.
Inputs: `docs/FFI_ALLOCATED.md` (Option B directory enumeration), current
`app/walk.blood`, `app/export.blood`, `app/main.blood` export path
(`export_rows` line ~315 hard-codes `allocated_bytes: 0`, percent from
logical `f.size * 1000 / s.unique_bytes`).

## Principle

Allocated is a **parallel accounting dimension**, never a replacement that
silently changes meaning: logical fields keep today's exact semantics and
parity (manifest 979 files / unique 4,686,532,393 B must not move), allocated
fields are additive and carry a source label. Unknown allocated is `0` +
`allocated_source: "unknown"` — never logical copied into allocated (FR-02).

## 1. WalkSummary / WalkEntry / WalkDirTotal changes (`app/walk.blood`)

```blood
pub struct WalkEntry {
    pub path: str
    pub size: u64              // logical, unchanged
    pub allocated: u64 = 0     // NEW; 0 when source unknown
    pub reparse_tag: u32 = 0   // NEW; 0 = not reparse / unknown
    pub age_days: i64 = -1     // NEW; -1 unknown (today's sentinel)
}

pub struct WalkDirTotal {
    pub path: str
    pub size: u64              // logical subtree, unchanged
    pub files: u64
    pub allocated: u64 = 0     // NEW; subtree allocated (files + dir index if counted)
}

pub struct WalkSummary {
    ... existing fields unchanged ...
    pub apparent_allocated: u64 = 0   // NEW: every name counted
    pub unique_allocated: u64 = 0     // NEW: once per file id
    pub dir_allocated: u64 = 0        // NEW: directory index allocation total
    pub reparse_leaves: u64 = 0       // NEW: all reparse tags (incl. symlinks)
    pub cloud_placeholders: u64 = 0   // NEW: cloud-tag/recall subset
    pub allocated_source: str = "unknown"  // NEW: see §3
}
```

Internal mirrors: `WalkState` gains the same five counters + `allocated_source`;
`WalkMulti` gains `allocated: u64` (merge subtracts allocated duplicate exactly
like logical `size`); `WalkExpanded` gains `direct_allocated: u64`;
`walk_finish` rebuilds expanded-dir allocated via a second path map, same
reverse-order pass. `walk_merge_into` sums all new counters and applies the
cross-partial allocated subtraction.

Accounting rules (from FFI_ALLOCATED caveats, decided here):
- Hardlink: apparent_allocated every name, unique_allocated once per FileId.
  Dedup key on Windows = volume serial + 128-bit FileId (16 bytes hex);
  nlink unknown from enumeration → dedup **every** file by FileId on the
  enum path (no nlink shortcut; FileId present for all entries). Linux path
  keeps nlink>1 shortcut, allocated stays 0/unknown.
- Directories: count dir index allocation in `dir_allocated` and in
  `WalkDirTotal.allocated`, **not** in unique/apparent_allocated (files only),
  so file totals stay comparable across engines; headline "on disk" =
  unique_allocated + dir_allocated, labelled as such. (WizTree counts dir
  allocation inside folder totals — ours matches via WalkDirTotal.)
- Reparse leaves: allocated as reported (link's own), counted in
  apparent/unique allocated, never followed; cloud placeholders likewise,
  never opened. Symlinks also increment existing `symlinks` (back-compat);
  `reparse_leaves` is the superset.
- Resident files reporting AllocationSize 0: keep 0, do not invent a cluster.
- ADS: enumeration AllocationSize = unnamed stream; document, MFT sums all.

## 2. Export changes (`app/export.blood`, `app/main.blood`)

`ExportSummary` gains two fields (additive):
```blood
allocated_source: str,        // §3 enum string
unique_allocated_bytes: u64,  // scan-level headline; 0 when unknown
```
`ExportRow` unchanged — `allocated_bytes` already exists; main fills it from
`WalkEntry.allocated` instead of `0`. Percent rule: when
`allocated_source != "unknown"` and `unique_allocated > 0`, percent =
`allocated * 1000 / unique_allocated`; else today's logical percent.
`totals_by_verdict` already sums `allocated_bytes` — it becomes truthful
automatically; when unknown it sums 0 and consumers must check
`allocated_source` (document in EXPORT_API.md).

Human output (`main.blood` summary): add one line only when known:
`total_allocated=<size> (<bytes> bytes, <source label>)`; when unknown print
nothing new (today's output byte-identical on Linux). Largest-files rows show
allocated size as headline when known, logical in parentheses if different
(sparse/compressed/cloud) — i18n keys `scan.allocated` EN/Roman Urdu needed.

## 3. allocated_source labelling

Closed enum, string in JSON/human, never free text:

| Value | Meaning | Allocated fields |
|---|---|---|
| `"dir-enum-extd"` | FileIdExtdDirectoryInfo 0x13 | real, 128-bit id dedup |
| `"dir-enum-idboth"` | FileIdBothDirectoryInfo 0x0A | real, 64-bit id dedup |
| `"dir-enum-full"` | FileFullDirectoryInfo 0x0E | real, **no id** — dedup path-based, hardlink duplicates may double-count; flagged |
| `"mft"` | MFT engine (Phase 2) | real, all streams summed |
| `"unknown"` | Fs.list+stat walk (Linux, fallback) | all zero |

Human labels: EN "allocated on disk", Roman Urdu "disk par asal jagah";
unknown → no allocated line (never "0 B allocated" as if measured).

## 4. Fallback ladder (per volume, decided once)

1. First directory: try 0x13. On `ERROR_INVALID_PARAMETER`(87) /
   `ERROR_NOT_SUPPORTED`(50) → try 0x0A, then 0x0E, then Fs walk.
2. Decision cached per scan (volume of root); **never mix classes mid-scan**.
   A later directory failing with a class error after success = skipped+counted,
   not a class switch.
3. Per-directory errors (access denied, vanished): skipped+counted, scan
   continues (existing contract). Corrupt buffer (parser bounds fail):
   directory aborted, skipped+counted, never partial-trust.
4. Root itself unenumerable → `ok=false`, exit 2 (existing contract).
5. exFAT/FAT32/network may return AllocationSize == logical: accept as
   reported but source label still names the class; parity gate compares
   against Option A probe, not against logical.
6. Single-file root: Option A probe (`FileStandardInfo`) for allocated+tag;
   source = `"dir-enum-extd"` is wrong for it — use `"file-probe"` added to
   enum for this case only. Symlink root: leaf, allocated 0, source unknown.

## 5. JSON schema compatibility (`faisladisk.export/1`)

Additive only, schema string stays `faisladisk.export/1`:
- `scan.allocated_source` (string, §3) — new.
- `scan.unique_allocated_bytes` (number) — new.
- Row `allocated_bytes` semantics tighten: real when source known, 0 when
  unknown (today always 0 — no consumer can depend on it being 0).
- `reparse_leaves` / `cloud_placeholders` already in schema; values become
  real counts (today symlinks / 0).
- No field removed, renamed, or retyped; CSV columns unchanged (allocated
  column becomes real). Old parsers ignore new keys; new parsers must treat
  missing `allocated_source` (old files) as `"unknown"`.
- Bump to `/2` only if a field meaning changes incompatibly — not here.

## 6. Test/parity gates before wiring ships

- Linux: manifest parity unchanged; allocated all-zero, source unknown;
  JSON snapshot diff = only two new keys.
- Windows CI fixtures (FFI_ALLOCATED §CI 1–9): B==A allocated parity,
  hardlink counted once, junction/symlink tags, sparse/compressed,
  multi-buffer dir, Urdu name. Plus: totals_by_verdict allocated sums to
  row sum; percent uses allocated denominator.
- N4200: Downloads retest — allocated headline vs Explorer/WizTree folder
  size spot-check, scan time vs 21.470 s Sprint 3 baseline (enum should not
  regress; expect faster, publish real number either way).

## Open parent decisions

1. Dir allocation in folder totals: recommended yes (above), confirm.
2. `"file-probe"` enum value for single-file root vs reuse unknown+0.
3. Human headline switch: allocated-first when known (recommended) vs
   logical-first always.
