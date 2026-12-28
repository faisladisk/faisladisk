# FaislaDisk Sprint 2 — Integration QA Results

**16 PASS, 0 FAIL, 0 SKIP** · binary `app/faisladisk` size=420128 · Linux VM (not N4200)

| Check | Status | Detail |
|---|---|---|
| binary updated by Lane 4 | PASS | updated binary size=420128 mtime=1798479450 after 0s poll |
| binary executable | PASS | size=420128 |
| --version | PASS | rc=0 out='faisladisk 0.1.0-alpha' |
| --help | PASS | rc=0 bytes=1113 |
| scan small totals vs manifest | PASS | rc=0 manifest={'files': 66, 'unique_files': 65, 'dirs': 23, 'apparent': 39951479, 'unique': 39943287} present_in_output={'files': True, 'unique_files': True, 'dirs': True, 'apparent': True, 'unique': True} out_head='FaislaDisk scan: /tmp/fd_s2_small\nScanned 92 items in 0.000s (Standard scan · folder walk)\nfiles=66 unique_files=65 dirs=23 symlinks=3 others=0 skipped=0 zero_byte_files=17\ntotal_unique=38.1 MiB (3994' err_head='' |
| scan default totals vs manifest | PASS | rc=0 manifest={'files': 979, 'unique_files': 978, 'dirs': 41, 'apparent': 4686540585, 'unique': 4686532393} present_in_output={'files': True, 'unique_files': True, 'dirs': True, 'apparent': True, 'unique': True} out_head='FaislaDisk scan: /tmp/fd_s2_default\nScanned 1023 items in 0.003s (Standard scan · folder walk)\nfiles=979 unique_files=978 dirs=41 symlinks=3 others=0 skipped=0 zero_byte_files=149\ntotal_unique=4.4 GiB' err_head='' |
| scan --json parse + fields | PASS | rc=0 schema=faisladisk.export/1 tool_field=True drive.used_bytes=4686532393 manifest_unique=4686532393 manifest_apparent=4686540585 explicit_totals_present=False rows=30 |
| scan --lang ur Roman Urdu output | PASS | scan..ur rc=0 markers=['mehfooz', 'jaanch', 'delete na', 'faisla'];  |
| largest command | PASS | rc=0 out_head='Scanned 1023 items in 0.002s (Standard scan · folder walk)\nfiles=979 unique_files=978 dirs=41 symlinks=3 others=0 skipped=0 zero_byte_files=149\ntotal_unique=4.4 GiB (4686532393 bytes)\ntotal_apparent=4' err_head='' |
| types command | PASS | rc=0 out_head='FaislaDisk types: /tmp/fd_s2_default\nfiles=979 total=4.4 GiB (4686540585 bytes) skipped=0\n\n  4.2 GiB  111 files  .bin\n  17.2 MiB  108 files  .zip\n  17.2 MiB  111 files  .tmp\n  16.2 MiB  108 files  .jp' err_head='' |
| no args exit code | PASS | rc=2 want=2 err_head="error: no command given\nRun 'faisladisk --help' for usage.\n" |
| scan without path exit code | PASS | rc=2 want=2 err_head="error: scan needs a path, e.g. 'faisladisk scan C:\\' (path is never defaulted)\nRun 'faisladisk --help' for usage.\n" |
| unknown flag exit code | PASS | rc=2 want=2 err_head="error: unknown option '--bogus' for scan\nRun 'faisladisk --help' for usage.\n" |
| unknown command exit code | PASS | rc=2 want=2 err_head="error: unknown command 'frobnicate'\nRun 'faisladisk --help' for usage.\n" |
| scan nonexistent path | PASS | rc=2 out='' err='Path not found: /tmp/fd_s2_does_not_exist_xyz\nCheck the spelling, or try a drive like C:\\' |
| benchmark scan default median-of-5 | PASS | harness_rc=0 median_s=0.004646 (Linux VM warm, not N4200, no speed claim) |

Ground truth: `tests/gen_test_tree.py` seed 42 manifests (small + default).
Benchmark via `bench/bench_harness.py`, warm, median of 5, startup included.
Synthetic trees in /tmp cleaned after run.
