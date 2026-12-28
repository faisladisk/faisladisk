# Progress indicator API — `spikes/progress/progress.blood` (Sprint 3, Lane 2)

Design + spike for CLI_SPEC.md §4 (slow-PC progress rules). Read-only,
stderr-only, throttled counter line. **No fake percentage** — total item
count is unknown during a walk, so the line shows items · size · rate.

## Blood std findings (0.0.25, verified)

| Need | API | Evidence |
|---|---|---|
| stderr without newline | `std.sys.Stdio.write_err_bytes(bytes)` `fails { IoError }` | already used in `app/main.blood`; spike writes `\r…` with 0 LF bytes |
| isatty | `std.sys.Stdio.is_tty(fd: i32) -> bool` (fd 2 = stderr) | pipe: all false; PTY: all true |
| monotonic clock | `std.sys.Clock.now() -> u64` **nanoseconds** | 100 ms sleep → delta 100,088,265–100,095,736 |
| sleep | `std.sys.Clock.sleep(std.time.millis(n))` | demo pacing |
| env | `std.sys.Env.var("TERM") -> Option<str>` | `TERM=dumb` suppresses even on PTY |
| services | `needs { std.sys.Stdio, std.sys.Env, std.sys.Clock }`, covered by existing `provide { std.sys.Host }` | check + build green |

`eprintln` is **not** used (adds newline; double-newline trap noted Sprint 1).

## Public API (exact, spike namespace `progress`)

```blood
pub struct Progress { pub enabled: bool, pub interval_ms: u64, pub template: str, .. }

pub fn progress_new(json: bool, quiet: bool, interval_ms: u64, template: str, force: bool)
    -> Progress needs { std.sys.Stdio, std.sys.Env, std.sys.Clock }
pub fn progress_tick(mut p: Progress, items: u64, bytes: u64)
    needs { std.sys.Stdio, std.sys.Clock }
pub fn progress_finish(mut p: Progress) needs { std.sys.Stdio }

// pure, unit-tested:
pub fn progress_enabled(is_tty: bool, json: bool, quiet: bool, term_dumb: bool, force: bool) -> bool
pub fn progress_due(elapsed_ms: u64, since_emit_ms: u64, interval_ms: u64, changed: bool, shown: bool) -> bool
pub fn progress_line(template: str, items: u64, bytes: u64, elapsed_ms: u64) -> str
pub fn group_u64(n: u64) -> str          // 128440 -> "128,440"
pub fn progress_size(bytes: u64) -> str   // binary units; reuse core format_size in app
```

Semantics:

- `interval_ms`: **500** low-spec default (2/s, N4200), 250 otherwise (4/s).
  `0` falls back to 500. Spec §4.2.
- Suppressed when stderr is not a TTY, `json`, `quiet`, or `TERM=dumb`
  (§4.5). `force` is a test/demo override only — production passes `false`;
  even `force` cannot override `json`/`quiet`.
- First line only after one full interval → fast scans never flicker.
- Later lines only when interval elapsed **and** counters changed.
- Line is `\r` + text, padded with spaces if shorter than the previous line.
  `progress_finish` overwrites with spaces + `\r` before the stdout summary.
- stderr write failure disables progress silently; it never fails the scan.
- `template` is the localised `progress.scanning` string
  (`Scanning… {items} items · {size} · {rate}/s` /
  `Scan ho raha hai… {items} cheezein · {size} · {rate}/second`), already in
  `locales/*.json` and embedded in `app/i18n.blood`. Rate is integer
  items/sec over total elapsed (stable, no jitter smoothing needed at 2/s).
- Deferred per spec: elapsed suffix after 10 s (§4.3), Ctrl+C hint after
  30 s (§4.6), slow-PC note (§4.6), current-folder line (§4.4, verbose only).
  Add inside `progress_tick` when integrating; templates already exist,
  but `progress.elapsed`/`press_ctrl_c`/`slow_pc_note` are **not yet
  embedded** in `app/i18n.blood` (only `progress.scanning` is).

## Integration snippet (app/, integrator applies — this lane did not edit app/)

Copy `progress.blood` → `app/progress.blood`, change `namespace progress`
→ `namespace faisladisk`, prefix public names `prog_` if collisions arise
(shared-namespace rule), reuse `format_size` from `core.blood` instead of
`progress_size`. `--quiet` flag does not exist in `app/main.blood` yet —
add to `Parsed`/parser (spec §3) or pass `false` until it lands.

```blood
// in main(), scan/largest branch, before walk_scan:
let prog = progress_new(p.json, p.quiet, 500, t(p.lang.clone(), "progress.scanning"), false)
let s = walk_scan(p.path.clone(), p.top)   // see walker hook below
progress_finish(mut prog)
```

Walker hook — `walk_scan` currently takes no callback. Two options:

1. **Counter-in-state (recommended v1):** add `mut prog: Progress` (or a
   `Progress` field) to `WalkState` in `app/walk.blood`; in `scan_dir`,
   after accounting each directory (batched, not per file), call
   `progress_tick(mut w.prog, w.files + w.dirs, w.apparent_bytes)`.
   `walk_scan` gains `needs { std.sys.Stdio }` (Clock already needed).
   Batching keeps even the `Clock.now()` read off the per-file hot path.
2. **Callback:** `walk_scan(root, top, on_progress: (u64, u64) -> () needs {...})`.
   More flexible, but Blood closure + service-needs plumbing through the
   recursive walker is unproven; option 1 is a smaller diff.

Parallel walk (Sprint 3 Lane 1): `par_map` blocks the main thread and takes
buckets by `view`, so a `Shared<Atomic<u64>>` counter inside a bucket
**does not compile** (linear `Shared` cannot be consumed by the worker —
probed 2026-12-29, check refused). Recommended shape instead: split the
frontier into chunks (e.g. 8–16 dirs/chunk), `par_map` one chunk, merge
partials, `progress_tick` on the main thread between chunks with merged
totals. Worst case one huge directory delays an update past the interval —
acceptable v1; a `shareable service` progress counter is the later fix if
that bites on the N4200.

## Evidence (2026-12-29, Linux VM, Blood 0.0.25)

- `blood check` ok; `blood test` **3/3** (suppression, throttle, formatting
  incl. real totals: `Scanning… 37,907 items · 9.8 GiB · 992/s`).
- Built `progress-bin` 410,992 bytes (`BLOOD_CPU=x86-64`, gitignored).
- Pipe (non-TTY): `progress_enabled=false`, **stderr 0 bytes**, stdout clean.
- `--force` into pipe (simulated 3 s scan): 6 updates at 500 ms spacing,
  8 CR / **0 LF**, final clear line; first update at ~500 ms
  (`6,317 items · 1.6 GiB · 12,533/s`), last `37,907 items · 9.8 GiB`.
- `--json --force` and `--quiet --force`: stderr 0 bytes (suppression wins).
- `--lang ur --force`: `Scan ho raha hai… 6,317 cheezein · 1.6 GiB · 12,533/second`.
- Real PTY: `is_tty(0/1/2)=true`, `progress_enabled=true`, line updates;
  PTY + `TERM=dumb`: `progress_enabled=false`.
- Windows console behaviour **unproven** (CI/N4200): `\r` overwrite and
  `is_tty(2)` need one gated-CI smoke + N4200 run. Legacy conhost and
  Windows Terminal both honour `\r`; PowerShell redirection makes stderr
  non-TTY, which correctly suppresses.
