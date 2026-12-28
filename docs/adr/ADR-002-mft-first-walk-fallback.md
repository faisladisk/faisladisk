# ADR-002: MFT-first scanning with folder-walk fallback

**Date:** 28 Dec 2026 · **Status:** Accepted

## Context

Folder-walk scanning is 10–30× slower than NTFS MFT scanning at million-file scale;
every credible "fastest" claim (WizTree, modern WinDirStat) rests on reading the raw
`$MFT`. But MFT access needs admin rights, only exists on NTFS, and is pointless for a
single small folder. FaislaDisk must be fast on Zefi's low-spec PC *and* work for users
who decline UAC, on exFAT/ReFS/network volumes, and for folder targets.

## Decision

Two engines, one index. A volume probe selects per scan (Spec §5.1):

- **NTFS + user-consented elevation → MFT engine:** raw `\\.\C:` read-only handle,
  `FSCTL_GET_NTFS_VOLUME_DATA`, bootstrap record 0 for the `$MFT` runlist, stream
  8–16 MB chunks, parallel byte-offset record parsing with mandatory fixup validation.
- **Everything else → walk engine:** parallel `FindFirstFileExW`
  (`FindExInfoBasic + FIND_FIRST_EX_LARGE_FETCH`), work-stealing queue, ≤4 threads,
  hardlink dedup by file ID, reparse points as leaves.
- NTFS without admin: walk + one clear elevation offer. exFAT/FAT32/ReFS/network: walk
  (ReFS is never parsed as NTFS). Single folder: walk even on NTFS+admin.
  Any MFT-path failure degrades to walk with a visible notice — never a failed scan.

Allocated size (clusters consumed, summed over all streams, once per record regardless
of hardlinks) is the primary metric in both engines; logical and reclaimable are
separate, never conflated. Results are labelled with method + elevation + snapshot time.

## Alternatives considered

- **Walk-only (dust/dua style):** simple, no admin, but cannot approach WizTree-class
  speed; kills the core product claim.
- **MFT-only, admin required:** fastest, but excludes non-admin users and non-NTFS
  volumes; UAC-at-launch is a trust and adoption killer.
- **USN Journal as primary source:** carries no sizes; useful only as Phase 3
  incremental updater on top of an MFT index.

## Consequences

- Two engines must agree: parity gate vs WizTree/WinDirStat (counts within 0.1%,
  allocated within 0.05%, top-20 match) before any speed claim; differences categorised
  (hardlinks/ADS/cloud/sparse/metadata), unexplained >0.1% blocks release.
- Walk engine ships first (Phase 1 MVP, Sprint 1–2) as the walking skeleton; MFT engine
  is Phase 2 (Sprint 3–5) behind the Phase 2 go/no-go gate.
- Parser treats disk bytes as untrusted: bounds-checked, fuzzed, corrupt records skipped
  and counted (see ARCHITECTURE.md §6–7).
