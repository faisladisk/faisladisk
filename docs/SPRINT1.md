# FaislaDisk — Sprint 1 Plan & Governance

**Technique:** risk-driven iterative–incremental (Spiral) as short Agile sprints,
walking skeleton first, trunk-based, TDD (`SDLC.md`). **Sprint 1 = Phase 1a**
(backlog Epic E1, US-1.1…US-1.3, T1.1…T1.9).
**Entry state (28 Dec 2026):** Sprint 0 Linux half GO — Blood 0.0.25 pinned +
SHA-256 verified, hello + Fs probe built/run, core verdict engine 30/30 tests,
MFT parser prototype 20/20, locales 165/165 parity, CI/packaging drafted.
Windows build proof is still open and is this sprint's first risk to burn down.

## Sprint goal (one sentence)

> **Vertical slice:** `faisladisk scan <path>` works end-to-end in Blood on
> Linux (walk → aggregate → verdicts → table/JSON), read-only, with correct
> hardlink/reparse accounting — and the Windows CI path is ready to produce a
> `BLOOD_CPU=x86-64` exe for the N4200 proof run.

In scope: parallel walk (≤4 threads), allocated-vs-logical reporting,
hardlink dedup, reparse leaves, top-folders + scan summary, verdicts on top
rows, JSON export (`faisladisk.export/1`), exit codes 0/1/2, EN + Roman Urdu.
Out of scope (Sprint 2+): `largest`/`types`/`search` views, CSV, `doctor`/`bench`,
MFT engine, GUI, any delete. No speed claims this sprint (parity gate is Sprint 2).

## Lane assignments (one owner per directory; parent integrates + verifies)

| Lane | Owns | Deliverable | Backlog |
|---|---|---|---|
| 1 App/CLI | `app/` (Blood entry, arg parsing, table render) | `faisladisk scan <path> [--top N] [--json] [--lang …]`, exit codes, stderr progress | T1.4, FR-10/13 |
| 2 Walker | `src/scan/` | Parallel walker emitting `WalkerEntry` stream + `ScanSummary`; ≤4 threads, iterative, bounded memory | T1.1, T1.5–T1.8 |
| 3 Core | `src/core/` (Blood port) | Verdict engine + aggregation ported from Python reference; rule order preserved; property tests | T0.9/0.10 → Blood |
| 4 Export | `src/export/` | JSON envelope/rows per CLI_SPEC §5.1; CSV escaping groundwork; privacy warning | FR-09 (JSON half) |
| 5 Win32 FFI spike | `toolchain/ffi/` | Allocated size + reparse tag via kernel32 FFI design/probe; `CreateFileW`/`GetFileSizeEx` evidence or documented blocker | T0.4, T1.2 |
| 6 QA | `tests/`, `bench/` | Golden-total fixtures (hardlink/junction/long-path/Unicode), integration test vs synthetic tree, parity protocol ready | T1.9 |
| 7 DevOps | `.github/`, `packaging/` | Enable gated Windows job: pinned Blood install, `BLOOD_CPU=x86-64` build, artifact upload; Linux CI runs Blood tests | T0.3 |
| 8 Governance | `docs/SPRINT1.md`, `docs/RISK_REGISTER.md` | This plan, risk register, Sprint 2 preview (no BACKLOG.md edits — parent updates post-integration) | — |

## Interface contracts (frozen for Sprint 1; change = parent decision + doc update)

### Walker → Core/App: `WalkerEntry` (one per filesystem item, streamed, not retained raw)

| Field | Type | Notes |
|---|---|---|
| `path` | string (lossless; `list_lossless` bytes preserved) | Absolute; never truncated from left |
| `kind` | `file \| dir \| symlink \| other` | Blood `FileKind`; reparse detail via FFI lane later |
| `logical_bytes` | u64 | `Stat.len`; symlink = own length (lstat-like, confirm on Windows) |
| `allocated_bytes` | u64 + `allocated_known: bool` | FFI/MFT only; Linux walk may report `known=false` → UI labels logical, never fakes allocated (FR-02) |
| `file_id` | `{dev, low, high}` u64×3, optional | Hardlink dedup key (FR-03); absent ⇒ no dedup, counted + noted |
| `nlink` | u64 | Link count; badge when >1 |
| `modified_unix` | i64, optional | Age for verdicts/filters |
| `is_reparse` / `is_cloud_placeholder` | bool | Leaf, never followed/opened (FR-04, NFR-01) |
| `error` | optional enum (`access_denied`, `vanished`, `io`) | Counted in summary, never silently dropped (FR-14) |

`ScanSummary`: `root, started_at, duration_ms, items_scanned, items_skipped,
complete: bool, hardlink_duplicates, reparse_leaves, cloud_placeholders,
excluded_bytes, unaccounted_bytes (optional until drive totals exist)`.
Aggregation (core) is O(n), iterative; retained index ≤96 B/file target (NFR-04).

### Core verdict input: `ItemContext` (exact, from `src/core/verdict.py`)

```text
ItemContext { path: str, is_dir: bool, age_days: float?,
              is_reparse: bool, is_cloud_placeholder: bool, hardlink_count: int }
→ VerdictResult { verdict: safe|review|do_not_delete, confidence: high|medium|low,
                  rule_id, reason_en, reason_ru, action_en, action_ru }
```

Unknown ⇒ `review`/low, never Safe by default. Protected set (Windows, WinSxS,
pagefile/hiberfil/swapfile, §6.3) never deletable — test-enforced (FR-18).
App maps `WalkerEntry → ItemContext` (age from `modified_unix`, hardlink_count
from `nlink`); core does no I/O and emits i18n keys/prose only.

### Export row schema (`faisladisk.export/1`, CLI_SPEC §5.1 — do not fork)

Envelope: `schema, tool{name,version}, generated_at, scan{root, mode, engine,
elevated, filesystem, started_at, duration_ms, items_scanned, items_skipped,
complete, drive?, unaccounted_bytes, excluded_bytes, hardlink_duplicates,
reparse_leaves, cloud_placeholders}, view, rows[], totals_by_verdict`.
Row: `path, kind(folder|file|reparse|cloud_placeholder), allocated_bytes,
logical_bytes, percent_of_used, items, modified_at, verdict
(safe|review|do_not_delete|unknown — stable English enum in every locale),
verdict_reason_key, verdict_reason (localised)`. Sizes integer bytes;
major-version bumps only on breaking change; consumers ignore unknown fields.

## Integration order (parent-run; each step must build + test green before next)

1. **Core (Lane 3)** — Blood verdict/aggregate + tests; Python reference stays oracle.
2. **Walker (Lane 2)** — entry stream vs synthetic tree; golden totals from Lane 6.
3. **App (Lane 1)** — wire walk → aggregate → verdict → table; exit codes; both locales.
4. **Export (Lane 4)** — `--json` envelope round-trips counts/names exactly.
5. **FFI + DevOps (Lanes 5, 7)** — Windows allocated/reparse path + CI artifact;
   N4200 exe run is the sprint's external proof (needs Zefi once, ~2 minutes).
6. **QA gate (Lane 6)** — edge fixtures, zero-write/zero-network check, RAM note.

## Acceptance criteria (sprint exit; all must hold)

- [ ] `faisladisk scan <path>` on Linux synthetic tree: top folders by size,
      %, items, summary line (items, elapsed, method, complete/partial) — FR-01/05/10.
- [ ] Hardlink fixture counted once in unique allocated/logical totals;
      reparse/cloud leaves not followed/opened — FR-03/04.
- [ ] Skipped/locked items counted + labelled; exit 0/1/2 per CLI_SPEC — FR-13/14.
- [ ] Long-path (>260) + Urdu/emoji names scan without crash/corruption — FR-15.
- [ ] Top rows carry verdict + reason in EN and Roman Urdu; protected set
      never Safe — FR-17…19.
- [ ] `--json` validates against `faisladisk.export/1`; counts round-trip — FR-09.
- [ ] Allocated never fabricated: unknown allocated is labelled, not guessed — FR-02.
- [ ] Windows CI job enabled and green, or blocker documented with exact
      upstream evidence + workaround; `BLOOD_CPU=x86-64` everywhere — NFR-07.
- [ ] Read-only + no-network verified; peak RAM noted on synthetic tree — NFR-01/02/04.
- [ ] Definition of Done per lane: code + tests green + docs updated +
      no TODO without backlog ID (BACKLOG.md DoD).

## Burndown view

Sprint 0: T0.1/T0.2/T0.7…T0.15 done on Linux; **T0.3 (Windows CI + N4200 run),
T0.4–T0.6 (FFI/volume/parallel spikes) carry into Sprint 1** as Lanes 5/7/2 —
they are the sprint's risk burndown, ahead of feature polish. Sprint 1 commits
T1.1…T1.9; anything slipping moves to Sprint 2 explicitly, not silently.
HEC deadline 31 Dec 2026 stays Zefi's priority: lanes need his time only for
the N4200 exe run; if HEC consumes the week, sprint pauses resumably (trunk
stays green) rather than crunching.

## Sprint 2 preview (Phase 1b — refine after Sprint 1 gate)

Merge FFI spikes into `app/` (allocated + reparse tag on Windows);
`largest`/`types`/`search` views (FR-06…08); CSV export + injection escaping;
`doctor`/`bench`; unknown-space reconciliation line (FR-16); parity run vs
WinDirStat/WizTree non-admin on N4200 with published receipts (NFR-03/14);
portable alpha ZIP + SHA-256; MVP acceptance checklist signed item by item.
Gate: parity within 0.1%/0.05% or differences categorised — no alpha claim
without it. Risks: see `RISK_REGISTER.md`.
