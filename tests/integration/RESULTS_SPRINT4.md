# Sprint 4 QA results

**22 PASS, 0 FAIL, 1 PENDING** (Linux VM binary; Windows FFI/N4200 proof is CI + retest)

| Check | Status | Detail |
|---|---|---|
| binary exists | PASS | 748432 bytes |
| --version | PASS | faisladisk 0.1.0-alpha |
| --help | PASS | rc=0 |
| scan human | PASS | rc=0 files=4 unique_files=3 dirs=1 symlinks=1 others=0 skipped=0 zero_byte_files=1 |
| scan --json pure + schema | PASS | schema=faisladisk.export/1 rows=4 stderr=0B |
| allocated_bytes populated (FFI) | PENDING | all 4 rows allocated_bytes=0 (unknown, not fabricated); allocated_source unknown/absent; FFI in app source=True |
| scan --lang ur | PASS | rc=0 |
| scan --quiet stderr clean | PASS | rc=0 stderr=0B |
| largest command | PASS | rc=0 |
| types command | PASS | rc=0 |
| error: no args | PASS | rc=2 msg=error: no command given
Run 'faisladisk --help' for usage. |
| error: scan no path | PASS | rc=2 msg=error: scan needs a path, e.g. 'faisladisk scan C:\' (path is never defaulted)
R |
| error: unknown command | PASS | rc=2 msg=error: unknown command 'bogus'
Run 'faisladisk --help' for usage. |
| error: unknown flag | PASS | rc=2 msg=error: unknown option '--bogus' for scan
Run 'faisladisk --help' for usage. |
| error: --top abc | PASS | rc=2 msg=error: invalid --top value 'abc' (expected 1-100000)
Run 'faisladisk --help' for |
| error: --top 0 | PASS | rc=2 msg=error: invalid --top value '0' (expected 1-100000)
Run 'faisladisk --help' for u |
| error: --top -5 | PASS | rc=2 msg=error: invalid --top value '-5' (expected 1-100000)
Run 'faisladisk --help' for  |
| error: --top missing value | PASS | rc=2 msg=error: --top needs a value (1-100000)
Run 'faisladisk --help' for usage. |
| error: --lang xx | PASS | rc=2 msg=error: invalid --lang value 'xx' (expected en or ur)
Run 'faisladisk --help' for |
| error: nonexistent path | PASS | rc=2 msg=Path not found: /nonexistent-faisladisk-xyz
Check the spelling, or try a drive l |
| error: largest nonexistent | PASS | rc=2 msg=Path not found: /nonexistent-faisladisk-xyz
Check the spelling, or try a drive l |
| error: types nonexistent | PASS | rc=2 msg=Path not found: /nonexistent-faisladisk-xyz
Check the spelling, or try a drive l |
| error: file as path (rc 0 or 2, no crash) | PASS | rc=0 |

PENDING = allocated-on-disk not yet wired (allocated_bytes=0 = unknown, never fabricated).
Re-run after FFI enumeration lands: allocated checks flip to strict PASS/FAIL automatically.
