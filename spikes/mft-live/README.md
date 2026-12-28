# MFT live parent pipe + launch spike (Sprint 7 Lane 1)

Parent (unelevated) side of the ADR-005 elevated-helper channel.
Design: `docs/MFT_HELPER.md` §2. Helper side: `helper/` (Lane 2).
Integration merges both into `app/` — one binary, `--fast` drives the
session, `--elevated-helper` is the same exe re-invoked after UAC.

- `parent.blood` — pure orchestration, tested on Linux:
  - `parent_plan(nonce, volume_guid)` builds pipe name + validated
    ShellExecuteEx parameters + pipe flags from validated parts only
    (no user text, no quoting surface). Degenerate nonce (RNG-failure
    sentinel) or bad GUID ⇒ no plan ⇒ walk.
  - `ParentSession` state machine: idle → pipe_created →
    awaiting_connect → authenticating → streaming → done | fallback.
    Every Win32 outcome is fed in as data; the machine decides.
    Authentication = pipe client PID == launched PID **and** HELLO
    nonce/version/claimed-PID match, before any payload is trusted.
  - Watchdog: 30 s to connect after launch (ShellExecuteEx returns
    only after UAC consent), 30 s frame silence while streaming;
    boundary-exact, clock-anomaly safe. Firing = close pipe + walk.
  - Fallback reasons map to locale keys (existing
    `error.fast_needs_admin` / `error.fast_not_ntfs` /
    `error.fast_unavailable`; one new key `error.fast_declined` for
    UAC decline, EN + Roman Urdu at integration). One attempt per
    `--fast`, never auto-retried, partial MFT data discarded.
  - Progress = records received / VOLUME_INFO total (permille),
    `.None` until the total is known — no fake percentage.
  - Cleanup contract: CancelIoEx → DisconnectNamedPipe → CloseHandle
    pipe → CloseHandle event. No terminate/wait action exists: the
    parent cannot kill an elevated process; closing the pipe is the
    helper's stop signal.
  - FFI declarations + guard-dominated wrappers (`fill_nonce` via
    BCryptGenRandom, `create_pipe`, `launch_helper` with exe-path
    validation — `GetModuleFileNameW` path only, never argv[0]).
- `parent_shim.c` — structs Blood cannot fill: SECURITY_ATTRIBUTES
  with per-user DACL (SDDL `D:P(A;;GA;;;OW)`, owner only; elevated
  helper is same user) inside the only pipe-creation entry point, so
  the DACL cannot be forgotten as NULL; SHELLEXECUTEINFOW `runas`
  launch returning helper PID. Windows branch real, off-Windows stubs.
- `package.blood` — audit surface: pipe create/connect/identify/read,
  event wait, module path, RNG, clock, two shim symbols. No
  write/delete/lock/terminate symbol anywhere.

Key wiring decisions:

1. **Pipe before elevation, `max_instances = 1`, inbound only,
   FIRST_PIPE_INSTANCE.** Squat-proof, exactly one client ever, no
   parent→helper data channel exists.
2. **Overlapped pipe + event, 250 ms wait slices.** A synchronous
   connect/read would block cancel and the watchdog; the parent must
   never block unboundedly on a process it cannot kill. Same pattern
   for connect and the read loop (`READ_BUFFER_BYTES` 256 KiB feeds
   FrameStream from `spikes/mft-helper`).
3. **1 MiB pipe in-buffer = backpressure.** Helper blocks on a full
   pipe while the parent parses 4 MiB chunks — pacing for the N4200,
   no credit protocol.
4. **PID + nonce both required.** Nonce is same-user visible in the
   helper command line; PID alone is reuse-prone. Together they bind
   the pipe client to the process the parent launched.

Status: UNCOMPILED-ON-WINDOWS. On Linux: `blood check` ok,
`blood test` 8/8, `blood build --dev` links and runs exit 0 (stub
branch), `gcc -fsyntax-only -Wall -Wextra` clean on the stub branch.

Integration checklist:

- [ ] Merge `parent.blood` + `helper/` into `app/`; one shared
      wire-format module (protocol constants duplicated here marked).
- [ ] Add `error.fast_declined` EN + Roman Urdu, locale key parity.
- [ ] Overlapped connect/read executor loop obeying `ParentSession`
      (OVERLAPPED struct via shim or verified Blood idiom — open item:
      `Option<Ptr<u8>>` cannot yet carry a caller-built OVERLAPPED;
      likely a small shim owning OVERLAPPED+event per operation).
- [ ] Volume GUID lookup for the scan path (drive → GUID) parent-side.
- [ ] CI windows-2022: link kernel32/shell32/advapi32/bcrypt, SDDL
      conversion, constants vs SDK headers, UAC-decline path cannot
      run in CI — N4200 manual proof: decline ⇒ walk + notice, accept
      ⇒ HELLO auth, bench `--fast` vs 2.327 s walk baseline, parity
      gate (counts ≤0.1%, allocated ≤0.05%) before any speed claim.
