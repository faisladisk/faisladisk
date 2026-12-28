# Sprint 7 QA results

**37 PASS, 0 FAIL, 1 PENDING**

| Check | Status | Detail |
|---|---|---|
| binary exists | PASS | 864608 bytes |
| standard totals vs ground truth | PASS | rc=0 totals=((5, 4, 1, 1, 0, 0, 1), 7100, 12100) expected=((5, 4, 1, 1, 0, 0, 1), 7100, 12100) |
| MFT helper live | PENDING | mode=standard engine=walk; honest fallback here (Linux/non-admin/non-NTFS), strict on Windows admin NTFS |
| fast fallback labels truthful | PASS | mode=standard engine=walk allocated_source=unknown elevated=False (never fake fast/mft) |
| fast fallback notice+exit | PASS | rc=0 stderr='Fast scan (MFT) could not run here. Falling back to Standard scan (folder walk) — slower, same answers.' |
| fast fallback notice ur | PASS | rc=0 stderr='Tez scan (MFT) yahan nahi chal saka. Aam scan (folder walk) par wapas ja rahe hain — sust hai, jawab wohi milenge.' |
| fast parity vs standard | PASS | fast=((5, 4, 1, 1, 0, 0, 1), 7100, 12100) standard=((5, 4, 1, 1, 0, 0, 1), 7100, 12100) |
| fast json pure+schema | PASS | rc=0 schema=faisladisk.export/1 |
| fast+standard conflict | PASS | rc=2 error: --fast and --standard cannot be combined
Run 'faisladisk --help' for usage. |
| largest --fast | PASS | rc=0 mode=standard engine=walk |
| types --fast | PASS | rc=0 mode=standard engine=walk |
| bench --fast | PASS | rc=0 t scan (MFT) could not run here. Falling back to Standard scan (folder walk) — slower, same answers. |
| elevated helper entry | PASS | rc=2 bad-args must exit 2, never run:  |
| debug env emits stage lines | PASS | rc=0 debug=['faisladisk-debug stage=root_components win32_error=0'] |
| debug lines leak no path/nonce | PASS | debug lines carry stage+code/count only |
| debug off by default | PASS | no debug lines without FAISLADISK_DEBUG=1 |
| helper valid argv reaches helper_run | PASS | rc=8 expected 8 not-windows (2 = argv stripped/bad) |
| search bare-word json | PASS | rc=0 matched=3 bytes=10100 expected 3/10100 |
| search rows sorted+verdict | PASS | [('big-hard.iso', 5000, 'review'), ('big.iso', 5000, 'review'), ('small.iso', 100, 'review')] |
| search glob | PASS | rc=0 1 files · 2.0 KiB total |
| search --min-size | PASS | rc=0 matched=2 expected 2 (small.iso filtered) |
| search --exclude | PASS | rc=0 matched=2 expected 2 |
| search zero-match exit 0 | PASS | rc=0 Nothing matched "zzz" in /tmp/tmp1ednezmt. |
| search --older-than honest | PASS | rc=0 Nothing matched "iso" in /tmp/tmp1ednezmt. |
| search --fast parity | PASS | rc=0 matched=3 mode=standard |
| search ur | PASS | rc=0 /tmp/tmp1ednezmt mein "iso" se milti files |
| search error: no pattern | PASS | rc=2 error: search needs a pattern, e.g. 'faisladisk search D:\Downloads *.iso'
Run 'faisladisk |
| search error: empty pattern | PASS | rc=2 error: search needs a pattern, e.g. 'faisladisk search D:\Downloads *.iso'
Run 'faisladisk |
| search error: bad min-size | PASS | rc=2 error: invalid --min-size value 'abc' (e.g. 500KB, 100MB)
Run 'faisladisk --help' for usag |
| search error: bad older-than | PASS | rc=2 error: invalid --older-than value 'xyz' (e.g. 90d, 6mo, 1y)
Run 'faisladisk --help' for us |
| search error: bad path | PASS | rc=2 Path not found: /nonexistent-fd-qa
Check the spelling, or try a drive like C:\ |
| doctor facts | PASS | rc=0 lines=7 |
| doctor honest unknown | PASS | ['Admin rights: unknown — assuming Standard scan (Fast scan needs admin)', 'Drive type/free space: unknown'] |
| doctor no username leak | PASS | username absent from doctor output |
| doctor ur | PASS | rc=0 FaislaDisk doctor — ye PC |
| doctor error: path arg | PASS | rc=2 error: doctor takes no path
Run 'faisladisk --help' for usage. |
| doctor error: json flag | PASS | rc=2 error: --json not supported for doctor yet
Run 'faisladisk --help' for usage. |
| doctor error: bad lang | PASS | rc=2 error: invalid --lang value 'xx' (expected en or ur)
Run 'faisladisk --help' for usage. |
