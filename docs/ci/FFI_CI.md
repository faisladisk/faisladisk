# FFI Compile Check in Windows CI — Staged Recommendation

**Lane:** Windows CI Lane 4/6 · **Date:** 28 Dec 2026 · **Blood:** 0.0.25 pinned

## Recommendation

**Stage it. First Windows CI build = `app/` only (blocking). FFI spike
(`src/ffi/`) = separate non-blocking step in the same job, after the app
exe smoke test.** Do not merge FFI into the app package for this milestone,
and do not let an FFI link failure turn the first Windows build red.

## Why (evidence from the code)

- `app/package.blood` has **no FFI at all** — no `ffi:` block, and
  `app/*.blood` contains no `extern service` / `Kernel32` reference
  (grep-verified). The app is pure std (`Fs`, `Env`, `Stdio`), already
  proven on Linux (38/38 tests, parity-exact scan). Its Windows build
  therefore tests exactly one new variable: Blood-on-Windows + `lld-link`
  + `BLOOD_CPU=x86-64`. If that fails, the cause is unambiguous.
- `src/ffi/` is a **separate package** (`name: "ffi"`, `entry: "ffi.main"`)
  with its own `ffi: Ffi { symbols: [10 kernel32 symbols], windows: Link {
  libs: ["kernel32"] } }`. On Linux it typechecks and fails only at link
  (`undefined symbol: GetTickCount64`) — see `src/ffi/FFI_SPIKE.md`.
  Its Windows link is genuinely unproven: explicit `kernel32` lib entry,
  duplicate-symbol binding (`GetFileInformationByHandleEx` ×2), `@ptr`
  flat pointers, `@repr(C)` out-params. Any of these could fail
  independently of the app build.
- The spike already has a smoke `main()` (`win32.blood:207`):
  `provide { Kernel32 }`, calls `GetTickCount64()`, prints `tick=<n>`.
  That is exactly FFI_SPIKE.md CI checklist items 1–2 (link + smoke) —
  no new code needed to test it in CI.
- Mixing both into one blocking step would conflate two failure domains
  on the very first Windows run, where diagnosis time is scarcest.
  Keeping FFI non-blocking preserves the signal (we learn whether it
  links) without risking the headline milestone (a running
  `faisladisk.exe` for the N4200 test).

## Exact step snippet (add after the app smoke step, same gated job)

```yaml
      # ---- FFI spike: NON-BLOCKING until link+smoke proven (FFI_CI.md) ----
      - name: FFI spike check + link + smoke (non-blocking)
        if: vars.BLOOD_CI_ENABLED == 'true'
        continue-on-error: true
        working-directory: src/ffi
        env:
          BLOOD_CPU: x86-64
        shell: pwsh
        run: |
          blood check
          blood build -o "$env:RUNNER_TEMP\ffi-spike.exe"
          $out = & "$env:RUNNER_TEMP\ffi-spike.exe"
          Write-Host $out
          if ($out -notmatch '^tick=[1-9][0-9]*') { throw "FFI smoke failed: $out" }
```

Notes for the integrator:

- `blood build` with no entry argument uses `entry: "ffi.main"` from
  `src/ffi/package.blood` (same convention the Linux spike used:
  `blood build -o /tmp/ffi-spike-bin`). If the app step ends up needing an
  explicit entry argument on Windows, mirror that here (`ffi.main`).
- Output goes to `RUNNER_TEMP`, **not** `dist/` — the spike exe must never
  land in the uploaded artifact. It is a link proof, not a product.
- `continue-on-error: true` is the whole point of staging; remove it only
  via the promotion rule below, not casually.
- No admin needed: `GetTickCount64` is unprivileged. Volume/`DeviceIoControl`
  checks (FFI_SPIKE.md items 3–8) stay out of CI until Sprint 3 — they
  need fixtures (sparse >4 GiB file, junction, admin volume open) that
  deserve their own step design, and item 6 needs elevation the runner
  may or may not grant cleanly.

## Promotion rule (when FFI becomes blocking)

1. FFI step green on **two consecutive** Windows CI runs (link + `tick=`
   smoke), then
2. drop `continue-on-error`, and
3. only then plan merging the FFI surface into the app/helper package
   (Sprint 3, ADR-005 helper mode) — at which point FFI_SPIKE.md items
   3–5 (CreateFileW/UTF-16, allocated size, duplicate-symbol dispatch)
   become their own CI steps with fixtures.

If the FFI step fails while the app build passes: app milestone stands,
FFI failure log is the input to the ADR-001 pivot-gate review
(FFI_SPIKE.md: "if 1 fails, the pivot gate is re-opened") — it does not
block shipping the walk-scan exe.

## What this lane did not do

No workflow file edited (integrator owns `ci.yml`); no code changed.
Snippet assumes the gated job already installs Blood and puts `blood` on
PATH (Lanes 1–3); if install lands elsewhere, adjust only the `blood`
invocation, not the staging structure.
