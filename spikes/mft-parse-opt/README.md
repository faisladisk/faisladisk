# Spike: MFT parser memory (Lane D)

**Context:** 740,864 MFT records streamed; v1 holds every raw chunk in
memory, then parses. Analysis of `app/mft.blood` (`mft_parse_chunk`) plus
its callers (`app/parent.blood`, `app/main.blood`, `app/wire.blood`), and a
working streaming SoA/arena prototype in this directory. No `app/*` edits.

## Where the memory goes today (740,864 records × 1024 B)

| Retained | Size | Source |
|---|---|---|
| Raw chunks `Vec<Vec<u8>>`, held through parse **and** `mft_build` | **723.5 MiB** (2.9 GiB if 4096 B records) | `parent.blood` `chunks.push(raw)`, `ParentOutcome.chunks`; `main.blood` keeps `outcome` alive |
| Parsed `Vec<MftRecord>` | ~280 MiB est. (~400 B/rec: 112 B struct + `Vec<MftName>` 48 B/name + `Vec<MftStream>` 80 B/stream + per-name heap) | `mft_parse_chunk` → `records` in `main.blood` |
| `mft_build` working set | 7 `std.Map`s (index/primary/state/path/folder×3/seen) + `links` (UTF-8 `str` per canonical name) + `path_by` (full path string per dir) + `largest` (**full path string per file**, sorted, then top-N taken) | `mft_build` |

Peak is therefore **>1 GiB** before counting transients — vs ADR-003's
≤96 B/file retained / <200 MB peak at 1M. The raw MFT alone is 7× the
entire budget. ADR-003 already decided the fix (SoA, stream, never retain
raw); v1 simply hasn't implemented it.

## Allocations/clones per record (parse path)

Measured with the spike's legacy mode, which replicates the allocation
shape of `app/mft.blood` exactly: **21 heap allocs and 6,368 heap bytes
per record** (cumulative counters, 200k records).

1. **Byte-copy chain before parsing even starts** — every MFT byte is
   push-copied ~8 times: pipe `read_buf`→`data` (`parent.blood`), `data`→
   frame-stream `buf`, `buf`→frame `payload` (`wire_parse_frame`),
   `payload`→`raw` (`parent_chunk_records`), retained in `chunks`,
   `chunk.clone()` at the `mft_parse_chunk` call site in `main.blood`
   (needless: the parameter borrows — `blood lint` flags the same shape),
   chunk→per-record `raw` Vec, `raw`→`buf` Vec for fixup. Push loops, no
   `with_capacity`/`append_copy` anywhere, so each copy also pays Vec
   growth reallocs.
2. **Full 1024-byte zero scan on every record** (`all_zero` loop has no
   early break) before the signature check.
3. **Per name:** `mft_utf16_at` allocates a fresh `Vec<u16>` push-by-push
   (growth reallocs), retained in `MftName` — including DOS aliases that
   `mft_build` later drops. In `mft_build` each surviving name is cloned
   again into `utf16_to_utf8_lossy(name.clone())`.
4. **Per stream:** `MftStream` (80 B) + `aname` Vec (allocated even when
   empty-named in effect), runlist copied into a fresh `rl` Vec just to
   count runs (run count is never used by `mft_build`), `aname.clone()`
   into `seen_names`, then a second O(streams²) dedup loop over retained
   streams to compute totals that could have been folded during the scan.
5. **Extension merge:** `records[base_idx].clone()` deep-clones the base
   record (names+streams) per extension record, plus a `Map` index —
   record number is already a dense index.
6. **`mft_build`:** `get_cloned` hash lookups everywhere (index, primary,
   state, path, 3 folder maps, seen) where SoA columns indexed by record
   number would be O(1) array reads; folder accumulation walks ancestors
   per file with 3 map inserts per level — O(files × depth) hash ops
   (header already notes reverse-depth aggregation as the fix); root
   resolution rescans all records per path component.

## Proposal: streaming parse into SoA + name arena (prototype here)

```text
parent:  frame payload ──parse in place──▶ Soa columns + arena   (chunk dropped)
         (no chunks Vec, no ParentOutcome.chunks; END validation unchanged:
          totals are counted during streaming, failure discards the Soa)
```

- **Fixup in place** on the disposable chunk (`mut buf: [u8]` slice —
  verified in Blood 0.0.25): zero record copies. If a chunk must stay
  pristine, one reusable 4 KiB scratch + bulk copy is the fallback;
  virtual fixup (substitute USA words on read) is not worth the branch
  in every reader.
- **Columns (28 B/record):** parent u32, allocated u64, logical u64,
  name_off u32, name_len u16, flags u16 (ok/dir/extension/attr-list/skip
  code packed). Slot = record_number (deleted/empty slots stay as
  flag-only rows; 740k × 28 B = 20 MiB). Rare data goes to side tables,
  not columns: reparse leaves (slot, tag, attrs), extension records
  (slot, base), overflow links for 2nd+ canonical names (hardlinks).
  `with_capacity(total_records)` from VOLUME_INFO — the count is known
  before streaming starts.
- **Names:** appended once into a single `Vec<u16>` arena
  (`with_capacity(records × ~20)`); per-record name descriptors live in
  reusable scratch Vecs (truncated, capacity retained). DOS aliases are
  compacted out of the arena tail at record end — never retained, never
  converted. UTF-16 stays (ADR-003): conversion happens lazily for the
  ≤1000 largest + ≤1000 folders actually displayed, by walking parent
  columns — no `links`/`path_by`/`largest`-for-every-file strings.
  (UTF-8 arena would roughly halve name bytes for ASCII names but pays
  conversion + case-fold complexity during scan; only revisit if arena
  dominates after SoA lands.)
- **Streams folded, never retained:** allocated/logical accumulated
  during the attr scan; VCN=0 dedup compares stream-name bytes in place
  in the chunk against scratch descriptors; runlist validated in place
  from a slice (or dropped if diagnostics parity isn't required —
  allocated/real are header fields). Extension merge folds into base
  columns in place via the ext side table.
- **Build over columns:** state u8 / primary-link u32 / folder totals as
  extra columns (allocated on demand), counting-sort by depth for
  aggregation, bounded heap K=top_n for largest (path materialised only
  for winners). Zero hashmaps in the hot path, per ADR-003.

## Spike results (this VM, release, synthetic records)

Synthetic mix: 20-unit Win32 name, DOS alias on even records, hardlink
every 7th, resident every 5th, dir every 16th, deleted/empty sprinkled.
Totals (ok/allocated/logical) identical between modes; tests 2/2,
`blood check` ok.

| 200,000 records | legacy shape | SoA streaming |
|---|---|---|
| parse time (median of 3) | ~745 ms | **~27 ms** (8–27) |
| heap allocations | 4,190,630 | **64** |
| cumulative heap bytes | 1.27 GB | **26 MB** |
| retained | ≥22.4 MB structs alone (~80 MB with names/streams est.) + 195 MiB raw input retained by caller | **14.9 MB total** (74.7 B/rec incl. 20-unit names) |

At 740,864 records the SoA mode retains **52.8 MiB** and parses in
~55 ms on this VM. VM numbers rank the change; they do not predict the
N4200 — but removing 21 allocs + ~8 byte-copies per record is exactly
the work a no-L3, 8 GB machine feels most. Name length is the main
sensitivity: retained ≈ 28 B + 2×name_units + ~2 B overflow per record.

## Ranked changes for `app/*` (parent lane owns the merge)

1. **Stream-parse, drop chunks** (`parent.blood`/`main.blood`): parse each
   MFT_CHUNK frame into SoA as it arrives; delete `ParentOutcome.chunks`.
   −723 MiB retained, the single biggest win. Failure semantics unchanged
   (discard Soa, fall back to walk). *Risk: medium — touches session
   validation; keep END/total checks as counters.*
2. **SoA columns + arena parser** replacing `Vec<MftRecord>` (this spike).
   −~280 MiB retained, ~21→~0 allocs/rec, DOS names never retained.
   *Risk: medium — `mft_build`/`mft_merge_extensions` rewritten over
   columns; parity tests from `mft.blood` must port.*
3. **Kill the byte-copy chain** (`wire.blood`/`parent.blood`): parse from
   the frame payload slice, `append_copy`/`with_capacity` where a copy is
   unavoidable, drop `chunk.clone()` in `main.blood`. Free CPU even
   before (1)/(2) land. *Risk: low.*
4. **`mft_build` over columns:** no maps, bounded-heap largest, paths
   only for winners, reverse-depth aggregation. Removes the per-file
   path strings + O(files×depth) map inserts. *Risk: medium, after (2).*
5. **Cheap parse fixes** if (2) is deferred: signature check before zero
   scan (+early break), `with_capacity` on `raw`/`buf`/name Vecs, decode
   runlist from a slice, fold stream totals during scan, drop
   `seen_names` clone. *Risk: low; maybe 2–3× parse, memory unchanged.*

## Reproduce

```sh
cd spikes/mft-parse-opt
../../toolchain/blood-0.0.25/blood test
BLOOD_CPU=x86-64 ../../toolchain/blood-0.0.25/blood build --release -o mft-parse-opt-bin
./mft-parse-opt-bin legacy 200000
./mft-parse-opt-bin soa 200000
./mft-parse-opt-bin soa 740864
```
