# FaislaDisk

**Har file ka faisla — delete karun ya nahi.**
*Every file gets a verdict: Safe, Review, or Do not delete.*

FaislaDisk is a Windows storage analyser — an alternative to WizTree / WinDirStat —
written in [Blood](https://blood-lang.org/) (Anomaly's early pre-alpha systems
language) and engineered to be **fast on low-spec PCs**, with honest, published
benchmarks.

> **Status: pre-alpha, Sprint 7 (MFT helper live).**
> The Windows exe is proven: GitHub Actions builds it (`windows-2022`,
> Blood 0.0.25 pinned, `BLOOD_CPU=x86-64`) and it runs on a Pentium N4200
> with no AVX2 crash. Parallel walk + progress + `doctor`/`bench` are live,
> and Windows FFI directory enumeration is live in the same package
> (compile-time guard + Linux stub). N4200 receipt (29 Dec):
> `bench D:\Downloads`, 5 runs, **median 2.327 s, 33,216 items,
> 14,274 items/s** — ~9× the Sprint 4 baseline (20.839 s / 1,594 items/s),
> walk mode, warm-cache median, not a benchmark claim. Allocated size is
> real on Windows: "Disk par asal jagah: 7.1 GiB (dir-enum-extd)".
> Sprint 6 shipped the `search` command (glob/bare-word, `--min-size`,
> `--exclude`, verdict column) and `--fast`/`--standard` flags with an
> honest labelled fallback until the MFT helper is live (69/69 tests).
> Sprint 7 wires the elevated `$MFT` helper live, then runs the parity
> gate vs WizTree/WinDirStat. No public
> download yet — CI artifacts only, and no speed claims until the parity
> gate vs WizTree/WinDirStat passes. Anything may change without notice —
> Blood itself has no backward compatibility before 1.0, and neither do we yet.

## Why another disk analyser?

The category is saturated, so FaislaDisk differentiates on, in order:

1. **Low-spec-first, proven.** Built and benchmarked on Pentium N4200-class
   hardware (4 weak cores, no AVX2, 8 GB RAM, SATA SSD) — not an i9 + NVMe.
   Generic-CPU build, low RAM ceiling (target ≤ 96 bytes/file retained,
   peak < 200 MB at 1M files), small portable exe.
2. **Safety-first verdicts.** Every large item gets a verdict —
   **Safe / Review / Do not delete** — with a one-line reason in plain
   language. Competitors show sizes; FaislaDisk teaches.
3. **Free everywhere.** MIT licence, commercial use allowed, portable ZIP,
   no telemetry, no account, no upsell.
4. **English + Roman Urdu UI.** Strings externalised from day one.
5. **Blood showcase** — deliberately last. Users don't care about the language.

## Safety promises (non-negotiable)

- **Read-only** until the Phase 5 cleanup release. No delete, move, rename,
  truncate, or repair — the scanner cannot change your disk.
- **No network in the scanner, ever.** No telemetry, analytics, crash upload,
  or update check. This is a design rule, not a setting.
- **Never opens cloud placeholders** (OneDrive etc.) — reading them would
  trigger hydration downloads. Online-only files are reported, not touched.
- **Three sizes, never conflated:** logical (apparent), allocated (clusters
  actually consumed — the default ranking), reclaimable (cleanup phase only).
- **Unknown space is shown,** not hidden: totals reconcile or say why not.
- When cleanup arrives (Phase 5), it will be **Recycle Bin only**, behind a
  protected-path blocklist, with an itemised confirmation and an audit log.
  No permanent delete in the first cleanup release. No registry cleaning,
  no "PC booster" claims — ever.

## CLI (Phase 1 MVP, read-only)

```text
faisladisk scan C:\ [--depth 2] [--top 30] [--min-size 100MB]
                    [--allocated|--logical] [--exclude <glob>]...
                    [--json|--csv <file>] [--quiet]
faisladisk largest C:\ [--top 50] [--ext mp4,mkv,iso] [--older-than 180d]
faisladisk types   C:\ [--top 20]
faisladisk search  C:\ "*.iso" [--min-size 1GB] [--older-than 1y]
faisladisk doctor            # CPU/AVX2, admin?, NTFS?, version, paths
faisladisk bench   C:\ [--runs 5] [--json]
```

Exit codes 0/1/2 (ok / scan incomplete / bad args); progress to stderr so
stdout stays pipe-clean; `NO_COLOR` respected.

## Roadmap

| Phase | Scope | Gate |
|---|---|---|
| 0 — Spikes ✅ | Pinned Blood toolchain, Windows CI build (`BLOOD_CPU=x86-64`, no AVX2), walking skeleton — all proven; first N4200 scan done | Blood feasible or pivot decision |
| 1 — CLI walk scanner ✅ | Parallel walk + FFI enumeration + progress + doctor/bench (bench median 2.327 s / 33,216 items / 14,274 items/s on N4200, ~9× Sprint 4, caveats above); allocated live (`dir-enum-extd`); hardlink dedup, top/largest/types, CSV/JSON. Read-only | Totals within 0.1% of WinDirStat/WizTree non-admin |
| **2 — MFT engine** (current, Sprint 7) | Elevated `$MFT` helper live + automatic labelled fallback, parity gate vs WizTree/WinDirStat; `search` command already live (Sprint 6) | Parity within 0.1%; within 2× WizTree on N4200, published incl. losses |
| 3 — USN cache | Incremental rescan via USN Journal, instant reopen | Stale cache detected/rebuilt, never silently wrong |
| 4 — GUI | Tree + treemap + inspector, verdicts, EN/Roman Urdu, dark/light | GUI = CLI results; usable at 1366×768 on Intel HD |
| 5 — Cleanup Basket | Collect → review → Recycle Bin only, blocklist, audit log | Zero deletions without confirm; blocklist unbypassable |

Development technique: risk-driven iterative–incremental (Spiral) as short
Agile sprints, walking skeleton first, trunk-based, TDD with property tests.
See [`docs/SDLC.md`](docs/SDLC.md), [`docs/REQUIREMENTS.md`](docs/REQUIREMENTS.md),
[`docs/BACKLOG.md`](docs/BACKLOG.md).

## Build

Blood **0.0.25** is pinned (archive SHA-256 in `toolchain/PINNED.md`);
do not chase latest. Windows builds happen only in GitHub Actions
(`windows-2022`, `BLOOD_CPU=x86-64` — no AVX2, runs on Pentium N4200)
and are published as CI artifacts with `SHA256SUMS.txt`; verify the hash
before running. Portable ZIP releases (unsigned alpha first) and winget
(`Zefi.FaislaDisk`) come after the parity gate. Never build releases on
the target low-spec PC; CI is the release pipeline.

## Licence & name

Code is [MIT](LICENSE) — free for personal and commercial use.
The **FaislaDisk name and logo are not covered by the MIT licence**;
forks must rebrand. See [`TRADEMARK.md`](TRADEMARK.md).
Always write the full compound **FaislaDisk** — never bare "Faisla".

FaislaDisk is an independent project, written in Blood but not affiliated
with Anomaly or the Blood project.
