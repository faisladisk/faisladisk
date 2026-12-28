# FaislaDisk — Sprint 2 Plan, Merge Record & Alpha Readiness

**Technique:** risk-driven iterative–incremental (Spiral), short Agile sprints,
trunk-based, TDD (`SDLC.md`). **Sprint 2 = Phase 1b** (backlog Epic E2,
US-2.1…US-2.4, T2.1…T2.10), ordered by Zefi 28 Dec 2026:
*"Sprint 2 chalao — scan ko app mein merge karo."*
**Entry state:** Sprint 1 committed (`a3b40aa`) — CLI scaffold 10/10 tests,
Blood walker parity-exact on synthetic tree, verdict port 50/50 rules,
export 10/10 + parse-back, FFI spike credible, integration 36 PASS.
But `faisladisk scan` was still a stub: proven spikes, no merged product.
**HEC deadline 31 Dec 2026 remains Zefi's priority; lanes need his time
only at the GitHub-claim / N4200-proof gate.**

> **Status honesty:** this document is written by the docs lane while the
> merge lanes run. "Merged" below = the sprint's merge contract. An item is
> only *done* when the parent integration build + tests prove it; the
> parent ticks the acceptance boxes and updates README/BACKLOG after
> integration (exact README text is drafted in §5 for that step).

## 1. Sprint goal (one sentence)

> **Merge the proven spikes into `app/` so `faisladisk scan <path>` works
> end-to-end in one Blood binary** — walk → aggregate → verdicts → table /
> JSON / CSV, read-only, hardlink/reparse-correct — and reach an honest
> alpha decision: Linux dev-alpha possible, Windows alpha gated on
> GitHub CI + N4200 proof + parity.

In scope: spike merge, `largest`/`types`/`search` (FR-06…08), scan flags
`--depth/--top/--min-size/--exclude/--bytes`, CSV export (FR-09),
verdicts in CLI output EN + Roman Urdu (FR-17…19), alpha checklist +
release-notes draft. Out of scope: MFT engine (Phase 2), GUI, any delete,
winget submission, speed claims (parity gate not yet run on real drive).

## 2. What merges (spike → app contract)

| From (Sprint 1 spike) | Into | Merge contract |
|---|---|---|
| `spikes/walk/main.blood` — recursive walker, hardlink dedup by `file_id`, symlink leaves, skipped+counted, top-10 largest/folders, `elapsed_ms` | `app/` scan engine | Same accounting semantics; parity numbers must not move (979 files / 4,686,532,393 unique B on seed-42 default tree) |
| `spikes/core/main.blood` — 50 verdict rules, canonicalisation, `format_size` | `app/` core | Rule order preserved; reasons as i18n keys (ADR-006); protected set never Safe (FR-18) |
| `spikes/export/main.blood` — `faisladisk.export/1` JSON + CSV, escaping, formula guard, BOM+CRLF | `app/` export | Schema unchanged; Python parse-back must still pass on merged binary output |
| `app/main.blood` — arg parsing, exit codes 0/1/2, help/version | stays | `scan` stub replaced by real engine; planned-command errors shrink as views land |
| `locales/en.json` + `ur-roman.json` (165/165 keys) | app rendering | `--lang en|ur-roman`; missing key falls back to English, never prints raw key |

Known merge risks: Blood module/namespace layout in one package, ownership
checker friction at module boundaries, string-API gaps (no `to_lowercase`),
single-threaded walk retained this sprint (parallel = Sprint 3).

## 3. Acceptance criteria (sprint exit; parent verifies, then ticks)

- [ ] `faisladisk scan <path>` on seed-42 default tree reproduces manifest
      totals exactly (files/unique/dirs/symlinks, apparent + unique bytes)
      through the merged `app/` binary — not the spike binary.
- [ ] `scan --top N` table: top folders, %, item counts, verdict + reason
      per row, summary line (items, elapsed, method=walk, complete/partial).
- [ ] `largest` / `types` / `search` correct on synthetic fixtures with
      golden totals; filters (`--ext`, `--min-size`, `--older-than`) work.
- [ ] `--json` validates as `faisladisk.export/1` and round-trips via
      Python `json.loads`; `--csv` passes injection-escaping checks.
- [ ] Exit codes: 0 success, 1 incomplete (skipped items), 2 bad args;
      stdout pipe-clean, progress on stderr, `NO_COLOR` respected.
- [ ] Verdicts render in English and Roman Urdu; protected-set test green
      in merged binary (Windows/WinSxS/pagefile/hiberfil never Safe).
- [ ] Allocated never fabricated: on Linux walk, allocated is labelled
      unknown/logical — never guessed (FR-02).
- [ ] All Blood tests green in `app/`; integration script re-run vs merged
      binary, results appended to `tests/integration/`.
- [ ] Alpha decision recorded in `ALPHA_CHECKLIST.md` (Linux dev-alpha
      yes/no, Windows alpha blocked-on list) — no silent alpha claim.

## 4. MVP checklist status (summary; full table in ALPHA_CHECKLIST.md)

Against the 10-item MVP acceptance in `REQUIREMENTS.md` (all must hold
**on Zefi's N4200 PC**): **0 done, 8 partial, 2 blocked** at sprint entry.
Everything provable on Linux synthetic fixtures is proven or merging;
everything requiring Windows/NTFS/N4200 (real-drive parity, junction/
cloud fixtures, allocated bytes, portable ZIP on target) is blocked on
the GitHub claim → Windows CI → N4200 run chain. That chain, not more
features, is the critical path to alpha.

## 5. Exact README changes for parent to apply after integration

README currently says "Status: pre-alpha, Sprint 0" and "Build:
Placeholder" — both stale since Sprint 1. Apply verbatim once the merged
binary passes §3 (adjust only the bracketed facts if integration differs):

**Replace the status blockquote with:**

```markdown
> **Status: pre-alpha, Sprint 2 (CLI scanner merging).** `faisladisk scan`
> works on Linux against synthetic fixtures with exact totals; the Windows
> build is not yet proven in CI and there is no public download yet.
> Anything may change without notice — Blood itself has no backward
> compatibility before 1.0, and neither do we yet.
```

**Replace "Planned CLI" heading + intro line with:**

```markdown
## CLI (Phase 1 MVP, read-only)

Working today (Linux): `scan`, `largest`, `types`, `search` with
`--top/--min-size/--json/--csv/--lang en|ur-roman`. `doctor`/`bench`
are specified in `src/cli/CLI_SPEC.md` and land next. On Windows the
same binary is the target; allocated-size and MFT fast scan arrive
with the Win32 FFI / Phase 2 engine.
```

**Replace the Build placeholder with:**

```markdown
## Build

Blood **0.0.25** is pinned (archive SHA-256 in `toolchain/PINNED.md`);
do not chase latest. With the toolchain unpacked:

```sh
cd app
../toolchain/blood-0.0.25/blood check
../toolchain/blood-0.0.25/blood test
../toolchain/blood-0.0.25/blood build   # produces ./faisladisk
./faisladisk scan <path> --top 20
```

Windows releases are built only in GitHub Actions (`windows-2022`,
`BLOOD_CPU=x86-64` — no AVX2, runs on Pentium N4200) and published as
portable ZIP + `SHA256SUMS.txt`, unsigned alpha first. Never build
releases on the target low-spec PC.
```

**Roadmap table:** change Phase 0 row marker from "(current)" to Phase 1
row, and Phase 1 scope to "CLI walk scanner — **current (Sprint 2)**".
**Add** after Safety promises, one line:
`Current evidence: synthetic-tree parity exact (seed 42, 979 files);
real-drive parity vs WizTree/WinDirStat not yet run — no speed claims yet.`

## 6. Release notes draft — v0.1.0-alpha (do not publish yet)

```markdown
# FaislaDisk v0.1.0-alpha — first CLI alpha (unsigned)

Har file ka faisla — delete karun ya nahi. FaislaDisk is a read-only
storage analyser written in Blood, built for low-spec PCs. Every large
item gets a verdict — Safe / Review / Do not delete — in English or
Roman Urdu.

## What's in
- `scan`, `largest`, `types`, `search` (folder-walk engine, read-only)
- Hardlinks counted once; symlinks/junctions never followed;
  cloud placeholders never opened (no hydration)
- Verdicts with plain-language reasons; Windows/WinSxS/pagefile/
  hiberfil are never marked deletable (test-enforced)
- JSON (`faisladisk.export/1`) + CSV export with injection escaping
- English + Roman Urdu UI; exit codes 0/1/2; pipe-clean stdout

## What's NOT in yet (honest list)
- No MFT fast scan (Phase 2), no GUI (Phase 4), no delete of any kind
- Allocated size on Windows pending Win32 FFI wiring; Linux walk
  reports logical size and labels it as such
- No parity/speed claim vs WizTree/WinDirStat yet — receipts will be
  published with the parity run, including losses

## Safety
Read-only. No network, no telemetry, no account. Unsigned alpha:
Windows SmartScreen may warn — verify the SHA-256, then
"More info → Run anyway". Never disable SmartScreen/Defender/UAC
for this or any tool.

## Verify
SHA256SUMS.txt is published beside the ZIP. MIT licence; the
FaislaDisk name/logo are not under MIT (see TRADEMARK.md).
Independent project, not affiliated with Anomaly/Blood.
```

Publish gate: Windows ZIP exists from CI + runs on N4200 + parity run
recorded. Until then this draft stays a draft.

## 7. Sprint 3 plan (preview — refine at Sprint 2 gate)

1. **GitHub claim + Windows CI proof (critical path, needs Zefi ~15 min):**
   org/repo `faisladisk` per `docs/GITHUB_SETUP.md`, push, Linux CI green,
   answer FFI/CI questions Q3–Q6, enable gated Windows job
   (`BLOOD_CPU=x86-64`), artifact runs on N4200 (SmartScreen handled,
   protections never disabled).
2. **Win32 FFI wiring:** allocated size (`FileStandardInfo.alloc_size`),
   reparse tag, UTF-16/Urdu + >260-char paths, >4 GiB files — the
   `src/ffi/` draft proven on the runner, then merged behind the walker.
3. **Parallel walk:** ≤4-thread work queue (FR-01 as specified),
   bounded memory, cancellation; benchmark vs single-thread baseline.
4. **Parity run:** non-admin totals vs WinDirStat/WizTree on N4200,
   differences categorised, receipts in `bench/` (NFR-03/14) — the
   alpha publish gate.
5. **`doctor` + `bench`** commands (FR-11/12); unknown-space
   reconciliation line (FR-16) once drive totals exist via FFI.
6. **MFT helper groundwork (Phase 2 start):** elevated-helper mode
   skeleton (ADR-005), volume open + `FSCTL_GET_NTFS_VOLUME_DATA`
   proof on CI/N4200; parser port from Python oracle begins only
   after that proof.

## 8. Honest gaps (carried, not hidden)

- Windows exe **unproven**: no CI run, no N4200 run, AVX2 rule untested
  on target. Everything Windows is design + draft code.
- Allocated bytes **not yet reported** by the walk engine (logical only,
  labelled). MVP criterion 1/2 cannot close without FFI + parity.
- Walk is **single-threaded**; FR-01 parallel requirement unmet until
  Sprint 3. Synthetic-tree speed (5.9 ms median, VM) says nothing
  about a 600k-file C: drive on N4200.
- Junction/cloud-placeholder/ADS/reserved-name behaviour **specified,
  untested** (needs NTFS). Permission-denied path implemented, not
  live-tested (VM runs as root).
- Non-UTF8 filenames: `Fs.list` not `list_lossless` yet (FR-15 partial).
- Name/domain/handles **unclaimed** — squatting risk grows with
  publicity; claim order ready in `GITHUB_SETUP.md`.
- Blood is pre-alpha: pin 0.0.25 holds, but any upgrade may break
  syntax/API; upgrade only between sprints with full test pass.
