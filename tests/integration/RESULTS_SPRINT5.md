# Sprint 5 QA results

**12 PASS, 0 FAIL, 1 PENDING**

| Check | Status | Detail |
|---|---|---|
| binary exists | PASS | 787488 bytes |
| doctor | PASS | FaislaDisk doctor — this PC / OS: Linux (x86_64) / FaislaDisk: 0.1.0-alpha (Blood 0.0.25 pinned, BLOOD_CPU=x86-64 build) / CPU: AMD EPYC 9D25 126-Core Processor (AVX2: yes) / Logical CPUs: 4 / Admin r |
| doctor --lang ur | PASS | rc=0 |
| error: doctor extra arg | PASS | rc=2 error: doctor takes no path
Run 'faisladisk --help' for usage. |
| error: bench no path | PASS | rc=2 error: bench needs a path, e.g. 'faisladisk bench C:\' (path is never defaulted) |
| error: bench bad path | PASS | rc=2 Path not found: /nonexistent-xyz
Check the spelling, or try a drive like C:\ |
| error: bench runs 0 | PASS | rc=2 error: invalid --runs value '0' (expected 1-21)
Run 'faisladisk --help' for usag |
| error: bench runs 99 | PASS | rc=2 error: invalid --runs value '99' (expected 1-21)
Run 'faisladisk --help' for usa |
| error: bench --json rejected | PASS | rc=2 error: --json not supported for bench yet
Run 'faisladisk --help' for usage. |
| bench runs=3 receipt | PASS | runs_ms=0,0,0 median_ms=0 items=5 files=4 unique_bytes=5100 skipped=0 items_per_sec=174440 |
| scan --json schema+stderr | PASS | rows=4 stderr=0B |
| allocated unknown honest (FFI pending) | PENDING | source=unknown unique_allocated=0 rows alloc all zero=True |
| scan --lang ur | PASS | rc=0 |
