# ADR-005: Unelevated main app + short-lived elevated helper

**Date:** 28 Dec 2026 · **Status:** Accepted

## Context

Raw `$MFT` access needs admin rights; parsing raw disk bytes is exactly the code most
exposed to hostile/corrupt input, in a pre-alpha language whose ownership checker has
known gaps, with FFI in the loop. Running the whole app (UI, parser, export) elevated
would turn any parser bug into an admin-context bug and train users to approve UAC for
a GUI. Spec §6.2 prefers a split; this ADR fixes the shape.

## Decision

- **Main process `faisladisk.exe` always runs unelevated (`asInvoker`):** UI/CLI, walk
  engine, MFT parser, index, verdicts, export. Never requests admin at launch.
- **Elevated helper is the same binary re-invoked as `--elevated-helper`** after the
  user explicitly chooses "Fast MFT scan" and approves UAC, with a plain-language
  explanation first (why admin, read-only, declining falls back to walk). One binary
  keeps packaging/signing simple; helper mode is a separate, minimal code path.
- **Helper does exactly three things:** open the volume by GUID with `GENERIC_READ`
  (share read/write, never lock/dismount/write), run `FSCTL_GET_NTFS_VOLUME_DATA`,
  stream `$MFT` chunks to the parent — then exit. Fixed request schema (volume GUID +
  mode); no shell, no network, no delete/write APIs reachable in helper mode, no
  arbitrary path or command input.
- **IPC:** named pipe with per-user ACL, length-prefixed frames, hard frame-size cap,
  chunk sequence + total-length validation. The main process treats helper output as
  untrusted bytes; `src/mft` bounds-checks everything regardless of source.
- If Blood/FFI makes the split impractical for the first MFT release, that deviation
  must be documented in a superseding ADR with compensating fuzzing — not silently
  shipped.

## Alternatives considered

- **Whole app elevated (`requireAdministrator` manifest):** simplest, worst security
  and trust posture; UAC on every launch; rejected.
- **Windows service (always-on, SYSTEM):** enables instant scans but is a permanent
  privileged attack surface and install friction for a portable tool; rejected.
- **Separate helper binary:** cleaner boundary on paper, but doubles signing/packaging
  and version-skew risk; same-binary mode with a minimal path is the pragmatic split.

## Consequences

- Parser exploit ≠ admin exploit; helper's tiny surface is auditable in one sitting.
- IPC adds a copy in the MFT path; chunk sizes (8–16 MB) keep overhead negligible vs
  the ~400 MB/s SATA read floor on the target PC — benchmark harness verifies.
- UAC prompt appears only for the fast scan, with consent copy in EN/Roman Urdu.
- Phase 3 USN reads reuse the same helper channel and schema discipline.
