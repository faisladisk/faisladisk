# FaislaDisk — Risk Register

Reviewed each sprint (Spiral: riskiest unknown first). Likelihood/Impact:
L/M/H. Owner = lane/role accountable for mitigation. Status as of
29 Dec 2026 (Sprint 7 start; Sprint 6 shipped `search` live +
`--fast` honest fallback, 69/69 tests, pushed `be505b1`; MFT parser/
helper-IPC/geometry spikes proven on Linux, Windows runtime unproven;
N4200 bench median 2.327 s / 33,216 items / 14,274 items/s stands,
see `docs/SPRINT7.md`). This register is decision input, not decoration:
a risk hitting its trigger forces the stated contingency or a gate decision.

| ID | Risk | L | I | Mitigation (in place / planned) | Trigger → Contingency | Owner |
|---|---|---|---|---|---|---|
| R-01 | **Blood breaking churn** — pre-alpha 0.0.25, 7 releases in ~5 days, no compat before 1.0; upgrade breaks build/API mid-phase | H | M | Hard pin version + SHA-256 (`toolchain/PINNED.md`, NFR-12); upgrade only between sprints with full test pass; small language surface (core/scan/mft/cli boundaries, ADR-001) keeps port cost low | Pinned version becomes unbuildable/unavailable → stay on pin (archive kept locally); forced migration → budget one sprint, else pivot review at gate | Lane 1/7 (toolchain/DevOps) |
| R-02 | **Win32 FFI — PROVEN Sprint 5** single-package guard+stub; allocated live `dir-enum-extd` on N4200. Residual: only Extd class, no idboth/full ladder; ADS unnamed-stream only | M | H | Fallback labelled unknown + Fs walk on enum failure; ladder deferred | No clean build path → two-package layout cost accepted explicitly, wait on upstream, or Rust pivot decision at gate (ADR-001) | Lane 1/2 (FFI), parent gate |
| R-03 | **Windows CI build — PROVEN 28 Dec 2026** (run #11 green, artifact exe 467,968 B, Q3/Q4/Q6 proved). Residual: Blood Windows target still experimental; runner image/toolchain drift could break a future build | L | M | Pinned `windows-2022`, pinned Blood 0.0.25 + SHA-256, `BLOOD_CPU=x86-64` asserted in steps; gated job on every push | CI red after documented attempts → escalate upstream with evidence; never silently drop the Windows job | Lane 6/7 (DevOps) |
| R-04 | **N4200 speed — 9× receipt in** (bench median 2.327 s / 33,216 items / 14,274 items/s vs 20.839 s baseline, 29 Dec). Residual: walk mode warm median; full-drive cold + MFT unmeasured | M | H | Sprint 6 MFT + parity gate; publish losses | Retest misses target → publish real number + reason, reposition honestly (Gate G2 rule), never fake numbers | Zefi (run) + Lane 1/5 |
| R-05 | **HEC / coursework time** — HEC deadline 31 Dec 2026, 5–8 hrs/week cap; build competes with application + semester | H | M | Lanes need Zefi only for N4200 run + gate decisions; resumable sprints, trunk stays green; HEC explicitly first (SDLC note) | HEC consumes sprint → pause, carry items explicitly to next sprint; two consecutive lost sprints → re-plan phases, cut scope before quality | Zefi / parent |
| R-06 | **Name squatting / brand collision** — FaislaDisk looks free (GitHub/domains/winget, 28 Dec checks) but GitHub org/repo claimed 28 Dec, domains/handles unclaimed; bare "Faisla" already crowded (faisla.ai, faisla.app taken) | M | M | Always full **FaislaDisk** compound (TRADEMARK.md); claim order ready: GitHub repo/org → faisladisk.com → X/YouTube handles; winget `Zefi.FaislaDisk` at release | Name taken before claim → fall back to shortlist (JagahDo/Halqo/Velume) before public release; never ship under bare Faisla | Zefi (claims), parent |
| R-07 | **SmartScreen / AV false positives** — unsigned exe doing raw-disk reads looks like malware to heuristics; user fear kills adoption | H | M | Portable ZIP + SHA-256, honest README, draft-only releases, never suggest disabling protections (NFR-10); SignPath Foundation route documented for post-release signing; unelevated main + minimal helper | AV flags alpha → publish hashes + VirusTotal-style transparency, submit false-positive reports; signing moves earlier in roadmap | Lane 7 (DevOps) |
| R-08 | **MFT helper live / parity failure** — elevated pipe protocol, DACL, UAC decline, extension records, ADS, WOF/dedup accounting, orphans; totals diverge from WizTree/WinDirStat | M | H | Parser 7/7 + IPC 12/12 + geometry 9/9 on Linux; zero-command nonce+PID protocol; labelled Standard fallback on every failure; parity gate (0.1% counts, 0.05% allocated) before any claim; Phase 2 gate G2 | Helper fails on Windows/N4200 → ship walk-only alpha honestly, `--fast` stays labelled fallback; parity miss unexplained >0.1% → block release claim, categorise, fix or reposition | Lane 1/2, parent gate |
| R-09 | **Safety incident** — verdict or future cleanup labels protected item deletable; placeholder hydration; TOCTOU delete | L | H | Read-only until Phase 5 (NFR-01); unknown ⇒ Review; protected-set tests (FR-18); never open placeholders; Phase 5 own gate + Recycle-Bin-only + blocklist revalidation | Any protected-set test failure → release blocker, fix before anything ships; incident → stop, disclose, revert feature | Lane 3 (core), Zefi sign-off Phase 5 |
| R-10 | **Scope creep** — GUI/duplicates/cleanup pulled forward; MVP never ships | M | M | Phase gates + non-goals list (REQUIREMENTS.md); Sprint 1 out-of-scope written in SPRINT1.md; one sprint refined ahead only | New feature demand mid-sprint → backlog it for next sprint unless it burns down a top risk | Parent |
| R-11 | **Solo-bus-factor / context loss** — one developer + AI lanes; decisions evaporate between sessions | M | M | ADRs, backlog IDs, contracts in SPRINT1.md, lane ownership map; parent integrates + verifies, reports are claims until tests prove them | Lane output contradicts contract → contract wins or parent amends doc same sprint; no silent divergence | Parent |

## Top-3 watchlist for Sprint 7

1. **R-08 MFT helper live + parity** — first elevated run on Windows/
   N4200 (UAC, pipe DACL, raw volume) and totals vs WizTree/WinDirStat
   decide alpha publish.
2. **R-04 speed on N4200** — admin MFT bench vs 2.327 s walk median.
3. **R-05 HEC time** — deadline 31 Dec; lanes need Zefi only for the
   admin N4200 test, build stays resumable.
