# FaislaDisk — NTFS $MFT parser (Sprint 0 reference implementation)

Python executable specification for the Sprint 3 Blood port. Parses raw NTFS
FILE records **by byte offset** (no packed structs — Blood FFI cannot express
them, spec §5.2). Blood port must reproduce this behaviour exactly; these
fixtures + tests become its conformance suite.

## Files

| File | What |
|---|---|
| `mft_parser.py` | Parser: `parse_record(buf, sector_size)`, `parse_mft_stream(data, record_size, sector_size)`, `decode_runlist(data)`. Never raises on bad input — returns skip reason + detail. |
| `make_fixtures.py` | Synthetic record builder (valid fixup) + 13 fixtures + expected manifest. `python3 make_fixtures.py` writes `fixtures/*.bin` + `manifest.json`. |
| `test_mft.py` | 20 unittest cases. `python3 -m unittest test_mft -v` |
| `fixtures/` | Generated `.bin` records (regenerable; safe to delete/rebuild). |

## Record layout used

All integers little-endian. Sources: linux-ntfs docs / forensic literature —
Microsoft publishes no complete on-disk spec, so **every offset is
"verify against a real volume" before shipping** (spec §5.2 format risk).

### FILE record header (48 bytes, NTFS 3.1+)

| Off | Size | Field |
|---|---|---|
| 0 | 4 | Signature `FILE` (`BAAD` = chkdsk-corrupt) |
| 4 | 2 | USA (fixup) offset |
| 6 | 2 | USA count in u16s = sectors + 1 |
| 8 | 8 | $LogFile LSN |
| 16 | 2 | Sequence number |
| 18 | 2 | Hardlink count |
| 20 | 2 | First attribute offset |
| 22 | 2 | Flags: `0x1` in-use, `0x2` directory |
| 24 | 4 | Bytes used |
| 28 | 4 | Bytes allocated (record size, usually 1024; 4096 possible) |
| 32 | 8 | Base record reference (0 = base; nonzero = extension record) |
| 40 | 2 | Next attribute instance |
| 42 | 2 | Reserved / alignment |
| 44 | 4 | Record number (NTFS 3.1+) |

MFT references are 48-bit record number + 16-bit sequence.

### Fixup (Update Sequence Array)

USA = `[USN, original tail word sector 0, sector 1, ...]`. On disk, the last
2 bytes of every sector are overwritten with the USN. Validation: USA count
must equal `record_len / sector_size + 1`, every sector tail must equal the
USN, then originals are restored. Any mismatch ⇒ skip + count
(`fixup_mismatch`), never abort the scan.

### Attribute header

Common: type u32 @0, total length u32 @4 (8-aligned), non-resident flag u8 @8,
name length (chars) u8 @9, name offset u16 @10, flags u16 @12
(`0x1` compressed, `0x4000` encrypted, `0x8000` sparse), instance u16 @14.
Walk terminates at type `0xFFFFFFFF`; lengths are bounds-checked and progress
is monotonic — a bad length stops the walk with a diagnostic, keeping
whatever was already parsed.

Resident (header 24): value length u32 @16, value offset u16 @20.
Non-resident (header 64): lowest VCN u64 @16, highest VCN u64 @24, runlist
offset u16 @32, compression unit u16 @34, **allocated size u64 @40**,
real size u64 @48, initialized size u64 @56.

### Attribute values parsed

- `$STANDARD_INFORMATION` (0x10): FILETIMEs @0/8/16/24, DOS permissions u32 @32.
- `$FILE_NAME` (0x30): parent ref u64 @0, times @8–39, cached allocated @40 /
  real @48 (**cache only, never totalled**), DOS flags u32 @56, reparse tag
  u32 @60, name length u8 @64, namespace u8 @65 (0 POSIX, 1 Win32, 2 DOS,
  3 Win32&DOS), UTF-16LE name @66. DOS alias dropped when a Win32 name exists
  for the same parent.
- `$DATA` (0x80) + `$INDEX_ALLOCATION` (0xA0): resident ⇒ allocated 0;
  non-resident allocated/real from header. Named $DATA = ADS.
- `$REPARSE_POINT` (0xC0): tag u32 @0. Record is a leaf — never followed.
- `$ATTRIBUTE_LIST` (0x20): presence flagged only in Sprint 0. Extension
  records are flagged with their base reference; **merging is Sprint 3**.

### Runlist

Sequence of runs, terminated by `0x00`. Header byte: low nibble = length-field
size, high nibble = offset-field size. Length is unsigned LE clusters; offset
is a **signed LE delta** from the previous run's LCN. Offset size 0 = sparse
hole (LCN `None`).

## Accounting rules implemented

- `total_allocated` = Σ allocated over non-resident `$DATA` +
  `$INDEX_ALLOCATION` streams, **only the lowest-VCN=0 extent** of each
  (type, name) stream, **once per record** — hardlinks share the record, so
  they can never double-count. Duplicate VCN-0 extents are diagnosed and
  counted once.
- `total_logical` = unnamed `$DATA` real size (resident value length if
  resident). ADS logical sizes are per-stream, not folded in.
- Directory space (`$INDEX_ALLOCATION`) counts toward allocated.

## Skip reasons (counted in stream stats, never fatal)

`empty` (zero slot) · `bad_signature` (incl. `BAAD`) · `truncated` ·
`fixup_mismatch` · `not_in_use` (deleted) · `corrupt` (structural nonsense).
Non-fatal per-attribute problems land in `record.diagnostics`.

## Fixtures (13, all synthetic)

normal file (+DOS alias +ADS) · folder · hardlinked (2 names/parents) ·
resident · multi-run sparse with backwards delta · symlink reparse ·
corrupt fixup · truncated · deleted · base+$ATTRIBUTE_LIST · extension
record · BAAD · empty slot. Plus robustness tests: every prefix length of a
valid record, 1000 seeded random mutations, random garbage — parser must
never raise.

## What real-MFT validation still needs (Windows, admin)

Synthetic fixtures validate logic against the *documented* layout only.
Before Sprint 3 trusts this on a real drive:

1. **Admin dump**: on Zefi's PC, open `\\.\C:` (GENERIC_READ, share R/W),
   `FSCTL_GET_NTFS_VOLUME_DATA` for sector/cluster/record sizes +
   `MftStartLcn`/`MftValidDataLength`; bootstrap record 0, decode its $DATA
   runlist, dump first N MB of $MFT + a sample of known files' records.
2. **Cross-check fields** against ground truth: names/parents vs Explorer,
   allocated vs `fsutil file queryextents` / WizTree / WinDirStat totals
   (parity gate: counts within 0.1%, allocated within 0.05%, spec §5).
3. **Layout variants**: 4096-byte records (large-record/4Kn volumes),
   sector size ≠ 512, $MFT fragmented into many extents, records where
   header record-number field is absent/zero (pre-3.1 or nonstandard).
4. **Hard cases on real data**: extension records + non-resident
   `$ATTRIBUTE_LIST` (merge + targeted read), compressed/sparse/CompactOS
   (WOF) allocated accounting vs `compact.exe`, OneDrive cloud placeholders
   (reparse tag family + recall attributes — never open contents), dedup,
   encrypted (EFS), long/Unicode/Urdu names, orphan + parent-cycle records.
5. **System records 0–23** folding, `$BadClus` separate, root record 5 tree
   reconstruction, reconciliation `used = Σ allocated + unaccounted`.
6. **Fuzz** the Blood port seeded with these fixtures + real records
   (structure-aware), per spec §7; Python reference stays the oracle.
