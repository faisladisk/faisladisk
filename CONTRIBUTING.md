# Contributing to FaislaDisk

FaislaDisk is a solo project (Zefi) built in short sprints with AI subagent
lanes. Contributions are welcome, but please read this first — the safety
rules below are not negotiable and PRs that break them will be closed.

## Before you start

- Read [`docs/SDLC.md`](docs/SDLC.md) (technique + sprint plan),
  [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md) (FR/NFR IDs), and
  [`docs/BACKLOG.md`](docs/BACKLOG.md) (epics, stories, Definition of Done).
- Pick work from the backlog, or open an issue first for anything larger
  than a typo fix. Reference the backlog/requirement ID in your PR.
- **Clean-room rule:** WinDirStat is GPL — do not copy its code, assets, or
  translated logic; FaislaDisk is MIT and must stay that way. WizTree is a
  benchmark/UX reference at feature level only; do not imitate its branding.

## Non-negotiable rules

1. **Read-only until Phase 5.** No delete/move/rename/truncate/repair code
   paths in the scanner. Cleanup work happens only in its own phase, behind
   its own gate.
2. **No network in the scanner, ever.** No telemetry, analytics, crash
   upload, or update checks — not even opt-in, not even "anonymous".
3. **Never open cloud placeholders** (OneDrive etc.); reading them triggers
   hydration. Detect and report, never read contents.
4. **Disk is untrusted input.** Parser code bounds-checks every offset,
   length, count, and runlist; checked 64-bit arithmetic; a corrupt record
   fails that record, never the process.
5. **Brand:** always "FaislaDisk", never bare "Faisla" (see `TRADEMARK.md`).

## Development workflow

- **Trunk-based:** small, frequent commits to trunk; feature flags over
  long-lived branches. Keep PRs small enough to review in one sitting.
- **TDD:** red → green → refactor. New behaviour needs a test; parser and
  accounting changes need property tests and/or synthetic fixtures.
  Fuzz regressions get a corpus entry, not just a fix.
- **Pinned toolchain:** build with the exact Blood version in
  `toolchain/PINNED.md`. Upgrades happen between sprints, never mid-PR.
  Windows builds must set `BLOOD_CPU=x86-64` (the target PC has no AVX2).
- **Definition of Done:** code + tests green + docs/ADR updated +
  benchmark note if perf-relevant + no TODO without a backlog ID.
- Architecture decisions go in `docs/adr/` (one dated file per decision).

## Benchmarks & claims

Speed claims follow the protocol in the spec: parity gate first (counts
within 0.1%, allocated within 0.05% vs WizTree/WinDirStat, same mode),
cold/warm separated, median of interleaved runs, losses published too.
Do not add "fastest" language anywhere without receipts in `bench/`.

## Language

UI strings live in `locales/` (English + Roman Urdu). New user-facing text
must be added to both, or marked with a backlog ID for translation.
Roman Urdu only — no Hindi/Devanagari.
