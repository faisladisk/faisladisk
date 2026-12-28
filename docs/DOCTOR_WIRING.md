# Doctor + bench wiring plan — Sprint 4 Lane 4

Status: **plan only. No `app/` edits in this lane** (integration is a later
lane). Source spike: `spikes/doctor/` (Sprint 3 lane 6, Blood 0.0.25:
check ok, test 1/1, release build ok on Linux). Spec: `src/cli/CLI_SPEC.md`
§1.1, §2, §3.5; requirements FR-11/FR-12 (`docs/REQUIREMENTS.md`),
backlog T2.5. Honesty rules: `bench/BENCHMARK.md`.

Current app state (verified 2026-12-29): `doctor`/`bench` are in the
"planned but not implemented yet" branch of `parse_args`
(`app/main.blood:174`), help lists them as Planned, and **none** of the
`doctor.*`/`bench.*` keys are embedded in `app/i18n.blood` yet (they exist
only in `locales/en.json` + `locales/ur-roman.json`, lines 144–153).
`app/package.blood` has no `ffi:` block.

## 1. New module: `app/doctor.blood`

Sibling file, `namespace faisladisk`, called unqualified from `main.blood`
(same pattern as `walk.blood`/`progress.blood`). All public names prefixed
`doctor_` / `bench_` to avoid collisions in the shared namespace.

Port from the spike, with these changes:

- Drop the spike's `main()`, its own argv parsing, and its count-only
  `count_dir` walk. Bench must measure the **real engine** (`walk_scan`),
  not a second walker that can drift from it.
- Drop hardcoded English strings; every user-visible line goes through
  `t(lang, key)` + the existing `fill()` placeholder helper in main
  (or a copy in doctor.blood if main's stays private — decide at
  integration; do not duplicate silently).
- Keep, renamed: `doctor_median_u64` (spike `median_ms`, now over ns),
  `doctor_env_or`, `doctor_linux_cpuinfo`, `doctor_os_name`,
  `doctor_arch_name`.

### Proposed API (exact)

```blood
pub struct DoctorInfo {
    pub os: str            // "Windows" | "Linux" | "macOS" | "Wasm"
    pub arch: str          // "x86_64" | "aarch64"
    pub cpu_model: str     // "" = unknown, never guessed
    pub avx2: str          // "yes" | "no" | "unknown"
    pub cores: u64         // 0 = unknown
    pub admin: str         // "yes" | "no" | "unknown" (unknown until FFI)
    pub drive_line: str    // "" until FFI; else "C:\: NTFS, X free of Y"
}

pub fn doctor_probe() -> DoctorInfo needs { std.sys.Env, std.sys.Fs }
pub fn doctor_render(info: DoctorInfo, lang: str) -> str

pub struct BenchResult {
    pub ok: bool           // false = root could not be stat'ed
    pub runs_ns: Vec<u64>  // every run, in order; [0] is the cold run
    pub median_ns: u64     // median of warm runs (see §3)
    pub items: u64         // files+dirs+symlinks+others, last run
    pub files: u64
    pub unique_bytes: u64
    pub skipped: u64
    pub totals_stable: bool // identical counts/bytes on every run
}

pub fn bench_run(path: str, runs: u64) -> BenchResult
    needs { std.sys.Fs, std.sys.Clock, std.tasks.Tasks, std.sys.Stdio }
pub fn bench_render(r: BenchResult, path: str, runs: u64, lang: str) -> str
```

Probe/render split mirrors the app pattern (`parse_args` pure,
`render_scan` pure) so rendering is unit-testable without a real PC —
important because the N4200 facts (no AVX2, admin no) must be testable
from the Linux VM by constructing a `DoctorInfo` literal.

## 2. `main.blood` wiring (integration lane)

1. `Parsed` gains `runs: u64 = 5`.
2. New `parse_doctor_cmd(args)` — doctor takes **no path** (CLI_SPEC §1.1
   exception). Accept only `--lang`, `--json`, `--help`; a positional arg
   is `err2("doctor takes no path")`, unknown option is err2 as usual.
3. New `parse_bench_cmd(args)` — one required path (never defaulted,
   same rule as scan), `--runs N` / `--runs=N`, `--lang`, `--json`,
   `--quiet`. Validate `--runs` **before** scanning: integer 1..21,
   else err2 naming the value. (The spike silently clamped; the app
   must not — CLI_SPEC §1.2: option values validated up front, bad
   value = exit 2. Silent clamp would make a receipt lie about how
   many runs happened.)
   `--fast|--standard` are in the spec grammar but must stay
   **rejected as unknown options** until the MFT engine exists;
   accepting and ignoring `--fast` would mislabel the mode. Bench
   always prints Standard/walk until then.
4. `parse_args`: move `doctor`/`bench` out of the planned branch into
   their parsers. `search`/`export`/`compare` stay planned.
5. Dispatch in `main()` before the scan/largest fallthrough:
   - `doctor`: `doctor_render(doctor_probe(), p.lang)` → stdout, exit 0.
     Doctor never exits 1/2 for a weird PC — unknown facts print as
     unknown. (Bad args still exit 2 via the parser.)
   - `bench`: `bench_run(p.path, p.runs)`; `!ok` → localised
     `error.path_not_found`, exit 2; `skipped > 0` → results printed,
     exit 1 (same mapping as scan); else exit 0.
     Progress: **suppressed during bench** (pass a disabled `Progress`
     via `walk_scan_prog`, or plain `walk_scan` which already uses a
     disabled progress). Progress writes would pollute the timing and
     the receipt.
6. Help text: move doctor/bench from "Planned:" to real usage lines
   (`faisladisk doctor [--lang en|ur]`,
   `faisladisk bench <path> [--runs N] [--lang en|ur]`) and add
   `--runs` to Options. Update the `help lists real commands` test.
7. No `provide` change: `main()` already provides
   `{ std.sys.Host, std.tasks.PoolTasks }`, which covers Env/Fs/Clock
   and the parallel walk bench depends on.

## 3. Bench semantics (receipt honesty)

- Engine: `walk_scan(path, 0)` — `top_n = 0` gives full counts with
  empty largest/top-folders lists (WALK_API.md), so bench measures
  traversal + accounting without bounded-retention list work. State
  this in the output/docs; it is not identical to a `--top 30` scan,
  and the difference must not be hidden. (Alternative considered:
  top 30 to mirror scan exactly — rejected: retention cost is not
  what bench receipts compare, and 0 keeps memory flat on huge trees.
  Integration lane may flip this, but must then say so in output.)
- Timing: external `std.time.Timer` + `elapsed_ns` around each
  `walk_scan` call. Do **not** use `WalkSummary.elapsed_ms` — ms
  resolution is too coarse (spike: tiny tree runs were [5,0,0,0,0] ms).
- Cold/warm: run 1 is labelled cold (first-run cache), per
  BENCHMARK.md. `median_ns` = median of runs 2..N when N ≥ 3; for
  N = 1 or 2 there is no warm set, so median is over all runs and the
  cold note still prints. Never report best-run alone; render shows
  median + min + max + every run's ms (machine-checkable line, like
  the spike's `runs_ms=...`, kept in both languages — keys/numbers
  stay English-stable, same convention as scan's `files=...` line).
- Items/s derived from median, integer math, guard divide-by-zero
  (median_ns == 0 → rate 0, and render must not print a fake rate;
  on any real tree this won't trigger).
- Stability check: counts + unique_bytes must match across runs;
  if they differ (tree changed mid-bench), print a warning line
  (`bench.unstable`, new key below) instead of silently averaging
  different trees. Exit code unchanged (0/1 by skipped) — the
  warning is the honesty mechanism.
- Peak RAM (FR-12, `bench.result` has `{ram}`): **no std API** and no
  FFI yet. Until a Windows FFI probe exists (`GetProcessMemoryInfo`
  psapi, or `K32GetProcessMemoryInfo` kernel32), render `{ram}` as
  the localised unknown (`doctor.unknown` key below) — never a
  guessed number. JSON bench output is likewise deferred until
  peak-RAM + per-phase timings exist; `--json` on bench should be
  err2 ("--json not supported for bench yet") rather than emitting a
  half-schema. Same for doctor `--json`. Decide explicitly at
  integration; do not silently ignore the flag.
- Mode label: `bench.title`'s `{mode}` = `t(lang, "scan.mode.standard")`
  until MFT lands. Never compare bench numbers across modes
  (BENCHMARK.md parity/claim rules still govern any public claim;
  bench output alone is not a speed claim).

## 4. Doctor facts: std now, FFI later

| Fact | std-only (this integration) | FFI upgrade (later lane) |
|---|---|---|
| OS / arch | `std.os.target()` / `host_cpu()` ✅ | — |
| Version | `version_line()` + pinned Blood note | — |
| CPU model | Linux `/proc/cpuinfo`; Windows `PROCESSOR_IDENTIFIER` env (coarse: family/model/stepping, not marketing name) | registry `HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0\ProcessorNameString` via advapi32, or CPUID brand string |
| AVX2 | Linux cpuinfo flags; **Windows: "unknown"** (no `has_avx2` in std 0.0.25, only AVX-512 probes) | kernel32 `IsProcessorFeaturePresent(40)` |
| Cores | `NUMBER_OF_PROCESSORS` env on Windows; Linux cpuinfo count or env fallback; 0 = unknown | `GetSystemInfo` |
| Admin | **"unknown"** — print Standard-scan assumption line | shell32 `IsUserAnAdmin` |
| Drive fs/free/total | **omitted/unknown** — no statvfs in std | kernel32 `GetDriveTypeW` + `GetVolumeInformationW` (NTFS check) + `GetDiskFreeSpaceExW` |
| Peak RAM (bench) | unknown | psapi/kernel32 `K32GetProcessMemoryInfo` |

Rules:
- Unknown is printed as unknown, never inferred. In particular
  doctor must not print `doctor.admin_no` until admin is actually
  probed — "unknown, assuming Standard" is a different sentence
  (new key `doctor.admin_unknown` below).
- `doctor.cpu`'s `{avx2}` takes `doctor.yes`/`doctor.no`/
  `doctor.unknown` so Roman Urdu renders haan/nahi/na-maloom.
- FFI placement risk: `app/package.blood` currently has no `ffi:`
  block, and adding extern symbols to the app package may break the
  Linux build/link (the `src/ffi` spike is a separate package for
  exactly this reason; FFI_ALLOCATED.md §design keeps app package
  unchanged for enumeration). Doctor FFI symbols must therefore land
  with the same mechanism the Sprint 4 enumeration lane proves for
  the app binary — **not** by doctor.blood declaring its own extern
  service first. Until that mechanism exists, doctor.blood stays
  std-only and compiles on Linux + Windows alike.
- Doctor output is the bug-report attachment (`error.internal`
  already asks for it): keep it short, stable-ordered, no username
  (spike printed `User:` — drop it; usernames are private and
  useless for diagnosis), no paths beyond drive letters.

Target shape (CLI_SPEC §3.5, once FFI lands):

```text
FaislaDisk doctor — this PC
CPU: Intel Pentium N4200 (AVX2: no)
Admin rights: no — Standard scan will be used (Fast scan needs admin)
C:\: NTFS, 7.3 GB free of 238.5 GB
```

Std-only interim shape (Windows, honest unknowns):

```text
FaislaDisk doctor — this PC
OS: Windows (x86_64)
FaislaDisk: 0.1.0-alpha (Blood 0.0.25 pinned, BLOOD_CPU=x86-64 build)
CPU: Intel64 Family 6 Model 92 Stepping 9 (AVX2: unknown)
Logical CPUs: 4
Admin rights: unknown — assuming Standard scan (Fast scan needs admin)
Drive type/free space: unknown
```

## 5. i18n keys

Already in `locales/en.json` + `locales/ur-roman.json` (lines 144–153),
**not yet embedded** in `app/i18n.blood` — integration copies them
verbatim into `en_str`/`ur_str` + `embedded_keys()` (both languages,
exact parity, placeholders identical):

| Key | Placeholders |
|---|---|
| `doctor.title` | — |
| `doctor.cpu` | `{cpu}` `{avx2}` |
| `doctor.admin_yes` | — |
| `doctor.admin_no` | — |
| `doctor.drive` | `{drive}` `{filesystem}` `{free}` `{total}` |
| `doctor.yes` / `doctor.no` | — |
| `bench.title` | `{path}` `{runs}` `{mode}` |
| `bench.result` | `{seconds}` `{items}` `{rate}` `{ram}` |
| `bench.note` | `{seconds}` (cold first run) |

New keys needed (add to **both** locale files first, then embed;
Roman Urdu in aap-form, matching existing strings):

| Key | EN | Roman Urdu (draft, review at integration) |
|---|---|---|
| `doctor.os` | `OS: {os} ({arch})` | `OS: {os} ({arch})` |
| `doctor.version` | `FaislaDisk: {version} (Blood {blood} pinned, BLOOD_CPU=x86-64 build)` | `FaislaDisk: {version} (Blood {blood} pinned, BLOOD_CPU=x86-64 build)` |
| `doctor.cores` | `Logical CPUs: {count}` | `Logical CPU: {count}` |
| `doctor.unknown` | `unknown` | `na-maloom` |
| `doctor.admin_unknown` | `Admin rights: unknown — assuming Standard scan (Fast scan needs admin)` | `Admin ikhtiyar: na-maloom — Aam scan farz kiya ja raha hai (Tez scan ko admin chahiye)` |
| `doctor.drive_unknown` | `Drive type/free space: unknown` | `Drive ki qisam/khali jagah: na-maloom` |
| `bench.runs_line` | `Runs (ms): {runs} · min {min} · max {max}` | `Martaba (ms): {runs} · kam se kam {min} · zyada se zyada {max}` |
| `bench.unstable` | `Warning: totals changed between runs — the folder changed during benchmarking.` | `Khabardar: martabon ke darmiyan kul jama badal gaya — benchmark ke dauraan folder tabdeel hua.` |
| `error.runs_value` | `Invalid --runs value '{value}' (expected 1-21).` | `Ghalat --runs qeemat '{value}' (1-21 honi chahiye).` |

Notes:
- `bench.result`'s `{seconds}` is the warm median in seconds with
  3 decimals (reuse main's `seconds_text` pattern, extended to ns);
  `{rate}` items/s integer; `{ram}` = `doctor.unknown` until FFI.
- The machine line (`runs_ms=... median_ms=... items=...`) is not
  localised, same as scan's `files=...` line — receipts stay greppable.
- Key-parity check: locales stay at equal counts (165 + 9 = 174 each
  if all new keys land); embedded subset grows by 10 existing + 9 new
  = 19 keys × 2 languages. Verify with the existing parity method
  before commit.

## 6. Tests for the integration lane

Pure (Linux VM, no Windows needed):
- `doctor_median_u64`: odd/even/single/empty (port spike test).
- `doctor_render` with an N4200-shaped literal (avx2 "no", admin
  "unknown") in EN + UR: contains title, `AVX2: no` / `na-maloom`
  paths, admin-unknown line, and **no** admin_yes/admin_no string.
- `bench_render` with fabricated BenchResult: median/cold lines,
  unstable warning appears only when `totals_stable == false`.
- Parser: `doctor` ok, `doctor C:\` err2, `doctor --lang ur` ok;
  `bench` no path err2, `bench . --runs 3` ok, `--runs 0/22/abc`
  err2, `bench . --fast` err2 (until MFT), `bench . extra` err2.
- i18n: every doctor/bench key resolves non-empty in both languages
  and differs from the key itself.

Live (VM + CI + N4200):
- `faisladisk doctor` and `--lang ur` on Linux; Windows CI smoke
  step additions: `doctor` exit 0, `bench` on the smoke tree exit 0
  (ci.yml edit is Zefi's web-editor step, as before — prepare the
  exact lines for him, do not assume).
- `bench` on synthetic tree: totals equal manifest, stable across
  runs; bad path exit 2.
- N4200 receipt: `doctor` photo (expect AVX2 unknown until FFI —
  that is correct, not a bug) and `bench D:\Downloads --runs 5`
  compared against the 21.470 s Sprint 3 scan, cold run labelled.

## 7. Out of scope / deferred

- FFI probes themselves (admin/AVX2/drive/RAM) — follow the Sprint 4
  enumeration FFI mechanism; symbols listed in §4.
- `--fast|--standard` bench modes, per-phase timings, bench/doctor
  JSON (FR-12 full form) — with MFT engine.
- `doctor` drive enumeration beyond system drive (C:\) — spec mockup
  shows one drive; multi-drive listing is a later decision.
- Removing `spikes/doctor/` — keep until integration is verified on
  Windows, then delete in the same commit that lands app wiring
  (spike README updated to point at this doc meanwhile is optional).
