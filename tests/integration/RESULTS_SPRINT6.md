# Sprint 6 QA results

**15 PASS, 0 FAIL, 0 PENDING**

| Check | Status | Detail |
|---|---|---|
| binary exists | PASS | 787488 bytes |
| standard scan totals vs ground truth | PASS | rc=0 totals=((4, 3, 1, 1, 0, 0, 1), 5100, 10100) expected=((4, 3, 1, 1, 0, 0, 1), 5100, 10100) |
| mode labelled standard | PASS | Scanned 6 items in 0.000s (Standard scan · folder walk) |
| --fast flag landed | PASS | rc=0 |
| --fast fallback notice+exit | PASS | rc=0 stderr='Fast scan (MFT) is not available yet in this build. Falling back to Standard scan (folder walk) — slower, same answers.' |
| --fast parity vs standard | PASS | fast=((4, 3, 1, 1, 0, 0, 1), 5100, 10100) standard=((4, 3, 1, 1, 0, 0, 1), 5100, 10100) |
| --standard forces walk | PASS | rc=0 totals=((4, 3, 1, 1, 0, 0, 1), 5100, 10100) stderr='' |
| --fast --json mode field | PASS | rc=0 mode=standard engine=walk stderr='Fast scan (MFT) is not available yet in this build. Falling back to Standard sca' |
| --fast+--standard conflict | PASS | rc=2 error: --fast and --standard cannot be combined
Run 'faisladisk --help' for usage. (expected rc=2 named error) |
| bench --fast | PASS | rc=0 Fast scan (MFT) is not available yet in this build. Falling back to Standard scan (folder walk) — slower, same answers. |
| parity: 3x standard identical | PASS | [((4, 3, 1, 1, 0, 0, 1), 5100, 10100), ((4, 3, 1, 1, 0, 0, 1), 5100, 10100), ((4, 3, 1, 1, 0, 0, 1), 5100, 10100)] |
| parity: JSON used_bytes == human unique | PASS | json used=5100 human unique=5100 |
| error: typo flag | PASS | rc=2 error: unknown option '--fastt' for scan
Run 'faisladisk --help' for usage. |
| error: fast no path | PASS | rc=2 error: scan needs a path, e.g. 'faisladisk scan C:\' (path is never defaulted)
R |
| error: largest --fast unknown-or-ok | PASS | rc=0 (0 if supported, 2 if named unknown; never crash) |
