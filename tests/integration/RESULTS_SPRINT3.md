# FaislaDisk Sprint 3 — Integration QA Results

**24 PASS, 0 FAIL, 4 PENDING** · binary `app/faisladisk` size=748432 · Linux VM (not N4200)

PENDING = Sprint 3 feature not landed yet at QA run time (re-run after merge).

| Check | Status | Detail |
|---|---|---|
| sprint3 binary landed (poll) | PASS | size=748432 sprint2_size=420128 polled=90s |
| parallel walk in app source | PASS | found in main.blood |
| progress emission in app source | PENDING | i18n key exists; no emitter yet |
| --version | PASS | rc=0 out='faisladisk 0.1.0-alpha' |
| parallel parity: 5x scan identical totals | PASS | identical=True totals={'files': 979, 'unique_files': 978, 'dirs': 41, 'symlinks': 3, 'skipped': 0, 'zero_byte_files': 149, 'total_unique': 4686532393, 'total_apparent': 4686540585} times_s=[0.026, 0.012, 0.008, 0.007, 0.01] |
| parallel parity: totals vs manifest | PASS | manifest={'files': 979, 'unique_files': 978, 'dirs': 41, 'apparent': 4686540585, 'unique': 4686532393} scan={'files': 979, 'unique_files': 978, 'dirs': 41, 'symlinks': 3, 'skipped': 0, 'zero_byte_files': 149, 'total_unique': 4686532393, 'total_apparent': 4686540585} |
| largest ordering stable across 3 runs | PASS | distinct_outputs=1 |
| progress on stderr only (human) | PENDING | no progress emitted yet (stderr_bytes=0); large scan took 0.18s |
| --json stdout is pure JSON | PASS | rc=0 schema=faisladisk.export/1 stderr_bytes=0 |
| scan --lang ur still works | PASS | rc=0 |
| large tree totals vs manifest | PASS | manifest_files=20000 scan_files=20000 manifest_unique=50010000 scan_unique=50010000 |
| large tree timing median-of-3 | PASS | median_s=0.065 runs_s=[0.065, 0.035, 0.076] files=20000 (Linux VM warm, not N4200, no speed claim) |
| error path: no args | PASS | rc=2 want=2 err="error: no command given\nRun 'faisladisk --help' for usage." |
| error path: scan without path | PASS | rc=2 want=2 err="error: scan needs a path, e.g. 'faisladisk scan C:\\' (path is never defaulted)\nRun 'faisladisk --hel" |
| error path: unknown command | PASS | rc=2 want=2 err="error: unknown command 'frobnicate'\nRun 'faisladisk --help' for usage." |
| error path: unknown flag | PASS | rc=2 want=2 err="error: unknown option '--bogus' for scan\nRun 'faisladisk --help' for usage." |
| error path: --top non-numeric | PASS | rc=2 want=2 err="error: invalid --top value 'abc' (expected 1-100000)\nRun 'faisladisk --help' for usage." |
| error path: --top zero | PASS | rc=2 want=2 err="error: invalid --top value '0' (expected 1-100000)\nRun 'faisladisk --help' for usage." |
| error path: --top negative | PASS | rc=2 want=2 err="error: invalid --top value '-5' (expected 1-100000)\nRun 'faisladisk --help' for usage." |
| error path: --top missing value | PASS | rc=2 want=2 err="error: --top needs a value (1-100000)\nRun 'faisladisk --help' for usage." |
| error path: --lang invalid | PASS | rc=2 (2=reject, 0=fallback both acceptable) err="error: invalid --lang value 'xx' (expected en or ur)\nRun 'faisladisk --help' for usage." |
| error path: scan nonexistent path | PASS | rc=2 want=2 err='Path not found: /tmp/fd_s3_does_not_exist_xyz\nCheck the spelling, or try a drive like C:\\' |
| error path: largest nonexistent path | PASS | rc=2 want=2 err='Path not found: /tmp/fd_s3_does_not_exist_xyz\nCheck the spelling, or try a drive like C:\\' |
| error path: types nonexistent path | PASS | rc=2 want=2 err='Path not found: /tmp/fd_s3_does_not_exist_xyz\nCheck the spelling, or try a drive like C:\\' |
| error path: file as scan path | PASS | rc=0 out_head='FaislaDisk scan: /etc/hosts\nScanned 1 items in 0.000s (Standard scan · folder walk)\nfiles=1 unique_files=1 dirs=0 symlin' |
| planned command: search | PASS | rc=2 out='' err="error: command 'search' is planned but not implemented yet\nRun 'faisladisk --help' for usage." |
| planned command: doctor | PENDING | rc=0 out='FaislaDisk doctor — this PC\nOS: Linux (x86_64)\nFaislaDisk: 0.1.0-alpha (Blood 0.0.25 pinned, BLOOD_C' err='' |
| planned command: bench | PENDING | rc=2 out='' err="error: bench needs a path, e.g. 'faisladisk bench C:\\' (path is never defaulted)\nRun 'faisladisk --h" |

Ground truth: `tests/gen_test_tree.py` seed 42 manifests (default + large).
Parity = 5 repeated scans, identical totals (parallel race detector).
Timing warm median-of-3, startup included, no speed claim.
Synthetic trees in /tmp cleaned after run.
