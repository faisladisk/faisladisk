# FaislaDisk — Sprint 6 Plan: MFT Fast Scan + Parity Gate

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 6 = Phase 2 start**, ordered by Zefi
29 Dec 2026 (00:53 PKT): *"Sprint 6 chalao — MFT fast scan + parity gate."*
Sequence stands: speed/MFT first, GUI later (Phase 4).

**Entry state (proven, not claimed):**

- Sprint 5 integrated + pushed (local `7895ad7`, GitHub `316a7c7`):
  single-package Windows FFI enumeration via compile-time
  `std.os.windows()` guard + Linux/macOS C stub + Windows kernel32 libs
  (`docs/WIN_FFI_PATH.md`); 63/63 Blood tests; Linux parity exact
  (979 files / 4,686,532,393 unique B, `allocated_source:"unknown"`).
- **9× N4200 receipt (Sprint 5 artifact `316a7c7`, 29 Dec):**
  `bench D:\Downloads`, 5 runs — **median 2.327 s, 33,216 items,
  14,274 items/s** (runs 2393/2336/2327/2321/2326 ms, cold 2.393 s,
  skipped 0) vs Sprint 4 baseline median 20.839 s / 1,594 items/s =
  **~9× faster**, same tree class. Scan: 33,216 items in 2.884 s,
  **allocated live: "Disk par asal jagah: 7.1 GiB
  (7,599,737,016 bytes, dir-enum-extd)"** — real FFI enumeration, no
  fallback. Still walk mode, warm-cache median — no "fastest" claim
  until the parity gate vs WizTree/WinDirStat passes.
- MFT groundwork ready: parser prototype 20/20 synthetic fixtures,
  elevated-helper design (`docs/MFT_HELPER.md`, named pipe, zero
  commands, nonce+PID auth), ADR-005 same-binary `--elevated-helper`.
- HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time
  only for admin MFT test + parity run at the gate.

> **Status honesty:** items below are *done* only when parent build +
> tests + CI + N4200 run prove them. Lane reports are claims until then.

## 1. Sprint goal (one sentence)

> **Admin `$MFT` fast scan live with labelled walk fallback, and the
> parity gate run against WizTree/WinDirStat on the N4200** — totals
> proven, speed published incl. losses.

In scope: elevated helper wiring, MFT record stream → accounting,
extension-record merge, allocated parity, parity receipts (same PC/
drive/mode, cold vs warm, median-of-5), alpha publish decision.
Out of scope: GUI (Phase 4), USN cache (Phase 3), any delete,
"fastest" claim before parity passes.

## 2. Acceptance criteria (sprint exit; parent verifies)

- [ ] **MFT scan live:** admin run reads `$MFT`, mode labelled Fast;
      non-admin/non-NTFS falls back Standard, labelled, never silent.
- [ ] **Parity gate:** counts within 0.1%, allocated within 0.05% vs
      WizTree/WinDirStat same mode; top-20 folders match apart from
      near-ties; differences categorised, receipts committed incl. losses.
- [ ] **N4200 receipt:** bench vs 2.327 s walk median; publish real
      number either way.
- [ ] **Safety:** helper read-only symbols only, zero-command protocol,
      placeholders never opened, reparse leaves.
- [ ] CI green; all tests green; README/docs match reality.

## 3. Honest gaps (carried)

- Allocated parity vs fsutil/WizTree unproven until this sprint's run.
- Full-drive cold scale unmeasured; `release.yml` local-only;
  local/GitHub history divergence; Blood pre-alpha pin 0.0.25.
