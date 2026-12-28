# Progress spike (Sprint 3, Lane 2)

Throttled stderr progress line per CLI_SPEC.md §4: 500 ms low-spec (2/s),
no fake %, suppressed on non-TTY / `--json` / `--quiet` / `TERM=dumb`.

- `progress.blood` — reusable `Progress` API + unit tests (see PROGRESS_API.md)
- `main.blood` — demo: simulated 3 s scan to the real N4200 Downloads totals
  (37,907 items · 9.8 GiB). Flags: `--json`, `--quiet`, `--force` (pipe test
  hook), `--lang ur`.

Run:

```sh
../../toolchain/blood-0.0.25/blood check
../../toolchain/blood-0.0.25/blood test
BLOOD_CPU=x86-64 ../../toolchain/blood-0.0.25/blood build --release -o progress-bin
./progress-bin            # pipe: progress suppressed, stderr empty
./progress-bin --force    # see the \r updates in a pipe
./progress-bin --lang ur --force
```

In a real terminal, plain `./progress-bin` shows the updating line.
