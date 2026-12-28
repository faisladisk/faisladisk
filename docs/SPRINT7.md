# FaislaDisk — Sprint 7 Plan: MFT Helper Live

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 7 = Phase 2 core**, ordered by Zefi
29 Dec 2026 (00:58 PKT): *"Sprint 7 chalao — MFT helper live."*
Sequence stands: speed/MFT first, GUI later (Phase 4).

**Entry state (proven, not claimed):**

- Sprint 6 integrated + pushed (local `c4c940a`, GitHub `be505b1`):
  **69/69 Blood tests**, QA Sprint 6 **15 PASS / 0 FAIL / 0 PENDING**,
  Linux parity exact (979 files / 4,686,532,393 unique B).
- **`search` command live:** `search <path> <pattern>` with glob/bare-word
  substring, `--min-size`, `--older-than`, `--exclude`, `--top`, verdict
  column, JSON `view:"search"` on `faisladisk.export/1`. Age is unknown
  (-1) on both paths today, so `--older-than` matches nothing yet and
  says so (`search.age_unknown`) — enum `write_filetime` age is owed.
- **`--fast` / `--standard` flags live with honest fallback:** `--fast`
  prints a stderr notice (EN + Roman Urdu) that MFT is not available yet
  and runs the Standard scan; exit code unaffected; JSON reports the
  real engine (`scan.mode:"standard"`, `scan.engine:"walk"`) — never a
  fake Fast label. Conflict `--fast --standard` = rc 2.
- MFT groundwork proven on Linux: Blood parser port 7/7
  (`spikes/mft-blood/`), helper IPC frame codec + state machine +
  strict argv + ShellExecuteEx C-shim draft 12/12 (`spikes/mft-helper/`),
  volume-geometry parser 9/9 (`spikes/volume-geometry/`), parity
  harness (`bench/parity.py`, 7/7; allocated PENDING until both sides
  known). All Windows runtime/link paths **UNCOMPILED-ON-WINDOWS**.
- N4200 baseline stands: bench median **2.327 s / 33,216 items /
  14,274 items/s**, allocated live 7.1 GiB (`dir-enum-extd`), walk mode
  warm median — no "fastest" claim until the parity gate passes.
- HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time
  only for the admin MFT test + parity run at the gate.

> **Status honesty:** items below are *done* only when parent build +
> tests + CI + N4200 run prove them. Lane reports are claims until then.

## 1. Sprint goal (one sentence)

> **The elevated MFT helper runs live: admin `--fast` reads `$MFT`
> through the zero-command named-pipe protocol and labels itself Fast,
> while every failure path falls back to Standard, labelled, never
> silent** — parity gate vs WizTree/WinDirStat immediately after.

In scope: helper wiring into the shipping binary (same-binary
`--elevated-helper`, ADR-005), pipe DACL, parent reader/watchdog,
MFT chunk stream → accounting, extension-record merge, `--fast` real
mode + `scan.mode/engine` truth, CI allocated-smoke promotion,
N4200 admin receipt. Out of scope: GUI (Phase 4), USN cache (Phase 3),
any delete, "fastest" claim before parity passes.

## 2. Acceptance criteria (sprint exit; parent verifies)

- [ ] **Helper live:** admin run elevates via UAC, streams `$MFT`,
      mode labelled Fast (`scan.engine:"mft"`); UAC decline /
      non-admin / non-NTFS falls back Standard, labelled, exit code
      unaffected, no disable-UAC advice ever.
- [ ] **Protocol safety:** parent-created pipe with per-user DACL,
      nonce + client-PID auth, zero commands after connect, seq-gap =
      latched failure, helper read-only symbols only, placeholders
      never opened, reparse leaves.
- [ ] **Parity gate:** counts within 0.1%, allocated within 0.05% vs
      WizTree/WinDirStat same mode; top-20 folders match apart from
      near-ties; differences categorised, receipts committed incl. losses.
- [ ] **N4200 receipt:** admin bench vs 2.327 s walk median; publish
      real number either way.
- [ ] CI green (allocated smoke blocking per `docs/ci/SPRINT6_CI.md`);
      all tests green; README/docs match reality.

## 3. Honest gaps (carried)

- Windows helper runtime (shell32 link, UAC path, pipe DACL, raw
  volume read) unproven until CI + N4200 admin run.
- Allocated parity vs fsutil/WizTree unproven until the gate run.
- Search age unknown; full-drive cold scale unmeasured;
  `release.yml` local-only; local/GitHub history divergence;
  Blood pre-alpha pin 0.0.25.
