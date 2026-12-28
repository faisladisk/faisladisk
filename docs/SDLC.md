# FaislaDisk — SDLC & Development Technique

**Chosen technique (28 Dec 2026, Zefi's instruction): Risk-Driven Iterative–Incremental
development (Spiral model) executed as short Agile sprints, with a Walking Skeleton first,
Trunk-Based Development, and Test-Driven Development (incl. Blood property-based tests).**

## Why this technique (and not Waterfall / pure Scrum / big-bang)

| Factor | Reality | Consequence |
|---|---|---|
| Language risk | Blood is early pre-alpha (v0.0.25, 27 Dec 2026), Windows target experimental, breaking changes expected | Biggest risk is *feasibility*, not requirements → Spiral: attack riskiest unknown first, every iteration |
| Requirements | Spec v1 already written; product shape stable (scan → verdicts → GUI) | No need for heavy upfront design (Waterfall would waste months before first proof) |
| Team | Solo developer (Zefi) + AI subagents, 5–8 hrs/week, student | Lightweight process: 1-week sprints, backlog in repo, no ceremonies theatre |
| Platform | Dev on Linux VM, ship Windows exe for Pentium N4200 (no AVX2) | CI-first: GitHub Actions Windows runner from Sprint 0, `BLOOD_CPU=x86-64` |
| Safety | Tool reads raw NTFS MFT, later deletes files | Read-only until Phase 5; parser fuzz/property tests are a release gate, not an afterthought |

**Rejected:** Waterfall (proof too late), pure Scrum (ceremony overhead for solo),
RAD/prototype-and-throw-away (parser correctness must be engineered, not hacked),
V-Model (too rigid for a pre-alpha language).

## SDLC phases mapped to product phases

1. **Planning & Feasibility** — done: Spec v1 + naming + availability checks (28 Dec 2026).
2. **Requirements** — Spec v1 §4; backlog in `docs/BACKLOG.md`, user stories + acceptance criteria.
3. **Design** — ADRs in `docs/adr/` (architecture decisions, one file each, dated).
4. **Implementation** — sprints below; trunk-based, small commits, feature flags over long branches.
5. **Testing** — TDD red→green→refactor; unit + property-based (Blood) + synthetic MFT fixtures +
   edge corpus + benchmark parity gate vs WizTree/WinDirStat before any speed claim.
6. **Deployment** — portable ZIP + SHA-256 first; winget (`Zefi.FaislaDisk`) at v1; signing later.
7. **Maintenance** — pinned Blood version per phase; upgrade only between sprints with full test pass.

## Sprint plan (each sprint = working, tested increment; go/no-go gate at Sprint 0 & Phase 2)

- **Sprint 0 — Walking Skeleton / Feasibility spikes (current):** pinned Blood toolchain builds
  hello + Fs audit on Linux; GitHub Actions Windows build recipe; repo scaffold, CI, backlog,
  ADRs; core domain types + verdict engine with tests; MFT parser prototype vs synthetic
  fixtures; benchmark harness; CLI/i18n skeleton. **Gate:** Blood can build + FFI path credible,
  else pivot decision (Rust) before more investment.
- **Sprint 1–2 — Phase 1 CLI walk scanner (MVP):** parallel folder walk, allocated vs logical,
  hardlink dedup, reparse skip, top/largest/types, CSV/JSON, timing. Read-only.
- **Sprint 3–5 — Phase 2 MFT engine:** elevated helper, raw $MFT parse, SoA index, parity gate.
  **Gate:** parity + speed vs WizTree/WinDirStat on N4200, published honestly.
- **Sprint 6 — Phase 3 USN incremental cache** (or GUI earlier if Zefi reprioritises).
- **Sprint 7–9 — Phase 4 GUI:** tree + treemap + inspector, EN/Roman Urdu, dark/light.
- **Sprint 10+ — Phase 5 Cleanup Basket:** Recycle-Bin-only, protected-path blocklist, audit log.

## Working agreements

- **Definition of Done:** code + tests green + docs/ADR updated + benchmark note if perf-relevant
  + no TODO without a backlog ID.
- **Subagent lanes:** one owner per directory (see `docs/BACKLOG.md` lane map); parent integrates,
  builds, and verifies — lane reports are claims until the build/tests prove them.
- **Version pinning:** exact Blood version + archive SHA-256 in `toolchain/PINNED.md`.
- **Brand rule:** always "FaislaDisk" (bare "Faisla" is crowded in tech); binary `faisladisk`.
- **Safety rule:** read-only until Phase 5; never open cloud placeholders; no telemetry, ever.
- **HEC note:** HEC deadline 31 Dec 2026 remains Zefi's priority; this build proceeds in
  parallel lanes that do not require his time until a gate decision is needed.
