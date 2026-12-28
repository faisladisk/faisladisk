# ADR-004: Read-only until Phase 5; cleanup is Recycle-Bin-only

**Date:** 28 Dec 2026 · **Status:** Accepted

## Context

FaislaDisk's differentiator is trust: Safe / Review / Do-not-delete verdicts for users
who fear deleting the wrong thing. A storage tool that deletes early, permanently, or
opaquely destroys that trust — and one bad deletion on a user's only PC destroys the
product. The binary also reads raw disk, which already attracts SmartScreen/AV scrutiny;
adding delete capability early compounds both risks. Spec §6.1/§6.3 set the rules;
this ADR records them as an architecture constraint, not a feature toggle.

## Decision

- **Phases 0–4 are strictly read-only.** No delete/move/rename/truncate/compact/repair/
  defrag/ACL changes, no Recycle Bin emptying, no `chkdsk`, no volume lock/dismount —
  anywhere in the binary, helper included. Verdicts advise; they never act.
- **Phase 5 cleanup (own release gate, Sprint 10+):** Cleanup Basket with itemised
  review, allocated-vs-reclaimable shown, warnings, default focus on Cancel, no
  pre-checked bulk delete. Deletion is **Recycle Bin only**
  (`IFileOperation`/`FOF_ALLOWUNDO`); no permanent delete in the first cleanup release.
- **Protected-path blocklist** by canonical path + file identity (`\Windows\**`,
  Program Files, ProgramData, System Volume Information, `$Recycle.Bin`, Recovery,
  pagefile/swapfile/hiberfil, NTFS metadata, own exe/cache). WinSxS/hiberfil/pagefile
  get explanations + supported actions (DISM/`powercfg`/Settings), never hand-deletion.
- **TOCTOU revalidation** immediately before each delete (volume GUID, file ID +
  sequence, canonical path, size/mtime, not-now-a-reparse-point, hardlink count); any
  mismatch aborts that item. Never delete through junctions/symlinks/cloud points;
  locked files are skipped and reported, never force-closed.
- Cloud placeholders are never opened (hydration) in any phase.

## Alternatives considered

- **Delete from v1 (most competitors):** faster feature parity, but unproven parser +
  delete = unacceptable blast radius; also undercuts the safety wedge.
- **Permanent delete option in Phase 5:** user demand will exist, but Recycle Bin is
  the undo story that makes verdicts trustworthy; revisit only after Phase 5 proves out.
- **"Cleaner" automation (registry, boosters):** explicitly a non-goal, forever.

## Consequences

- Early releases can be audited as provably non-destructive (chaos tests assert zero
  writes, zero network during scan).
- Verdict engine and blocklist get phases of real-world exposure before they can act.
- Marketing honesty: "read-only, cannot delete anything" is a feature until Phase 5,
  then "Recycle Bin only, everything restorable."
