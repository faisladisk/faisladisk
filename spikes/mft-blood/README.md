# mft-blood spike (Sprint 6 Lane 1)

Blood port of `src/mft/mft_parser.py`: pure byte-offset NTFS FILE-record
parser, bounds-checked, never panics on untrusted input. Skip codes for
empty/BAAD/truncated/fixup/deleted/corrupt; fixup (USA) mandatory;
allocated once per record (hardlink-safe) from lowest-VCN=0
$DATA/$INDEX_ALLOCATION; resident allocated 0; reparse leaf + tag;
DOS-alias canonical-name count; runlist decode with sparse holes and
signed LCN deltas (header low nibble = length size, high = offset size).

Synthetic-record builder included (1024 B record, 512 B sectors, USA
fixup applied) — tests: normal, resident, hardlink+DOS alias, sparse/
negative-delta runlist, reparse symlink, all skip reasons, directory +
attribute-list. `blood check` ok, `blood test` 7/7 (Blood 0.0.25, Linux).

Not yet: stream/chunk parsing, extension-record merge, ADS name totals
beyond stream list, real-volume validation (parity gate), app wiring.
Names are UTF-16 units (lossless); decoding is caller's job.
