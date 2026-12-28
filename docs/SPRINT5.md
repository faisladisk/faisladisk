# FaislaDisk — Sprint 5 Plan: Windows-Only FFI Build Path

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 5 = Phase 1e**, ordered by Zefi
29 Dec 2026 (00:42 PKT): *"Sprint 5 chalao — Windows-only FFI build path."*
Sequence stands: speed/MFT first, GUI later (Phase 4, WizTree/MangoDisk
inspiration, treemap + tree + verdict colours). Open-core direction recorded
in `docs/OPEN_CORE.md` (free MIT core; possible paid Pro as new code) — no
licence change, nothing public paywalled.

**Entry state (proven, not claimed):**

- Sprint 4 integrated + pushed (local `876509d`, GitHub `f0fe068`): allocated
  dimension end-to-end with `allocated_source` labelling (Fs path =
  `"unknown"`, zeros, never fabricated, FR-02), `doctor` + `bench` commands
  live (std-only, honest unknowns), `types` folded into the single walk
  (parity exact: 979 files / 4,686,540,585 apparent B), FFI enumeration
  spike parser 10/10 (`spikes/ffi-enum/`), open-core doc. 48/48 Blood tests,
  QA Sprint 4: 22 pass / 0 fail / 1 pending (allocated FFI).
- **Blocker proven, exact:** putting the kernel32 `ffi:` block in the app
  package breaks the Linux native link (`undefined symbol: GetTickCount64`,
  reproduced from the spike build). Blood 0.0.25 `package.blood` has no
  target-conditional FFI that we have found. So FFI enumeration did **not**
  merge into `app/` in Sprint 4 — the parser and design are ready, the
  build path is not.
- **Clean N4200 bench receipt (Sprint 4 artifact `f0fe068`, 29 Dec):**
  `bench D:\Downloads`, 5 runs — **median 20.839 s, 33,229 items,
  1,594 items/s**, cold (first) run 21.715 s, runs 21715/20871/20754/
  20839/20520 ms, skipped 0. `doctor` on the same PC: Windows x86_64,
  4 logical CPUs, Blood 0.0.25 pinned `BLOOD_CPU=x86-64`, AVX2/admin/drive
  honest `unknown` until FFI. This median replaces the confounded
  Sprint 3 single-scan receipt (21.470 s, tree changed/warm cache) as the
  baseline Sprint 5 must beat. Still a walk-mode number — no "fastest"
  claim until the parity gate vs WizTree/WinDirStat.
- HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time
  only for the N4200 retest at the sprint gate.

> **Status honesty:** items below are *done* only when the parent build +
> tests + CI run prove them. Lane reports are claims until then.

## 1. Sprint goal (one sentence)

> **Find and prove a Windows-only FFI build path** — separate package,
> conditional build, or upstream mechanism — so kernel32 enumeration ships
> in the Windows exe without breaking the Linux build, and allocated size
> becomes real on Windows.

In scope: build-path options evaluated with evidence (separate Windows
package/binary sharing modules, build-time package selection in CI,
`blood` target flags if any, upstream docs/issues check), FFI enumeration
wired behind that path with the fallback ladder (Extd 0x13 → IdBoth 0x0A →
Full 0x0E → logical-only, each labelled), allocated + reparse live on
Windows CI, doctor FFI facts riding the same path (AVX2/admin/drive) if
cheap, N4200 bench retest vs the 20.839 s median.
Out of scope: MFT engine (Phase 2), GUI (Phase 4), any delete, public
alpha (parity gate pending), speed claims.

## 2. Why this is the risk now

Sprint 4 burned down everything except the one thing that matters most:
the shipped Windows binary still stats per file and reports allocated as
unknown. The parser works, the accounting is wired, the labelling is
honest — the missing piece is purely *how FFI code enters a Blood build
for one target only*. If no clean path exists in 0.0.25, the options are
a two-package layout (more moving parts forever), waiting on upstream, or
the ADR-001 pivot review. That decision needs evidence, not preference —
exactly the Spiral bet.

## 3. Acceptance criteria (sprint exit; parent verifies, then ticks)

- [ ] **Build path decided with evidence:** options tried/recorded, chosen
      path documented (ADR or sprint doc), Linux `blood check/test/build`
      green and unchanged in behaviour.
- [ ] **FFI enumeration live in the Windows exe:** CI `windows-2022` scan
      enumerates via `GetFileInformationByHandleEx` Extd; fallback ladder
      labelled, never silent; allocated bytes real with
      `allocated_source` stated (not `"unknown"` on NTFS).
- [ ] **Parity unmoved:** seed-42 Linux totals exact (979 files /
      4,686,532,393 unique B); Windows known-tree counts/logical match;
      hardlink dedup on 128-bit FileId; reparse leaves; placeholders
      never opened.
- [ ] **N4200 bench beats baseline:** `bench D:\Downloads` median beats
      **20.839 s / 1,594 items/s** with allocated on; target ≤0.45 ms/item
      (≈ ≤15 s at current tree). Publish the real number either way.
- [ ] **CI green + promotion decided:** FFI step 2 consecutive green →
      blocking, else ADR-001 pivot review with the log as evidence.
- [ ] **Safety invariants:** read-only FFI surface (no write/delete
      symbol), no network, unknown ⇒ Review.
- [ ] All Blood tests green; QA re-run appended to `tests/integration/`.
- [ ] README/docs match reality at sprint exit.

## 4. Lane map (8 lanes, one owner per directory)

| Lane | Owns | Deliverable |
|---|---|---|
| 1 Build-path options | `docs/`, spikes | evidence per option, recommendation |
| 2 Windows package layout | package dirs | chosen layout builds both targets |
| 3 FFI enumeration wiring | FFI module | Extd + ladder in Windows path |
| 4 Walker integration | `app/walk.blood` | Windows path swap, totals identical |
| 5 Doctor FFI facts | `app/doctor.blood` | AVX2/admin/drive via same path |
| 6 QA + parity | `tests/` | allocated fixtures, bench receipt compare |
| 7 CI/DevOps | `docs/ci/` | workflow snippet for Zefi web-edit, promotion |
| 8 Docs/governance | `docs/`, `README.md` | this file, README truth, risk register |

## 5. Honest gaps (carried, not hidden)

- Allocated parity vs fsutil/WizTree/WinDirStat unproven until real NTFS
  comparison; ADS/resident/WOF accounting specified, not measured.
- Bench baseline is walk-mode, warm-cache median; cold full-drive scale
  unmeasured. No speed claim exists.
- `release.yml` local-only; CI artifacts only. Local/GitHub history
  divergence unreconciled. Blood pre-alpha, pin 0.0.25.

## 6. Sprint 6 preview (refine at Sprint 5 gate)

1. Parity run vs WinDirStat/WizTree on N4200 → alpha publish gate.
2. MFT helper wiring (ADR-005) — Phase 2 start.
3. Repo hygiene: branch protection, topics, fixtures, `release.yml`.
