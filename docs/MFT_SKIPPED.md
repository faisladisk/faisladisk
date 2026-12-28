# MFT `skipped=9181` — audit, correct semantics, exact fix

Lane E (correctness). Audit of `app/mft.blood` skip counting against the
Downloads receipt: MFT `skipped=9181`, walk `skipped=0`, files
28358 vs 28352, dirs 4878 vs 4877, totals near-identical.
**No `app/*.blood` file was edited for this doc; §5 is the proposed
patch, ready to apply verbatim.**

## 1. Verdict

`9181` is not 9,181 unreadable items in Downloads. It is (almost
certainly, §4) the count of **extension records on the whole volume**,
plus possibly small contributions from volume-wide orphan links and
unreadable records — none of which are items in the requested subtree,
and none of which make the Downloads totals incomplete.

The bug is semantic, in `mft_build` pass 1 / pass 3: `skipped` is
counted **volume-wide and per-record**, while every consumer treats it
as **in-subtree and per-item** (walk parity):

- `app/walk.blood`: `skipped` increments only for an entry/dir inside
  the walked root that could not be listed/stated (e.g. lines 398,
  414, 533, 548). Nothing outside the root can increment it.
- `app/main.blood:436,448-450`: printed beside the subtree totals,
  followed by i18n `scan.skipped` = "Skipped {count} items (access
  denied or unreadable). Totals may be incomplete."
- `app/main.blood:543-544`: export `items_skipped`, `complete:
  s.skipped == 0`. `app/main.blood:837`: exit 1 iff `skipped > 0`.

So today every `--fast` scan of any folder on a volume that contains
even one extension record exits 1, exports `complete:false`, and tells
the user 9,181 items were access-denied/unreadable and totals may be
incomplete — while the totals are in fact complete (they match the
walk). That false alarm is the user-visible defect; the count itself
is the diagnostic that exposes it.

Arithmetic bound, independent of which category dominates: walk
`skipped=0` and MFT files/dirs are walk **+6/+1**, so in-subtree
unreadable items ≈ 0 (at most a handful could hide under the +6).
Therefore ≥ ~9,175 of the 9,181 increments came from records/links
that are not in-subtree items at all. (The +6 files / +1 dir delta is
a separate parity question — scan-to-scan churn, a hardlink/DOS-only
name, or an entry the enum walk misses; it is not caused by, and does
not explain, `skipped`.)

## 2. Where `skipped` is incremented today

Exactly four sites, all in `mft_build` (`app/mft.blood`):

| # | Site | Increment per | Scope |
|---|------|---------------|-------|
| S1 | pass 1, line 918: `if !rec.ok` | unreadable record (skip 2 bad sig / 3 truncated / 4 fixup / 6 corrupt; 1/5 already filtered by caller, §3) | **whole volume** |
| S2 | pass 1, line 920: `else if rec.is_extension` | extension record | **whole volume** |
| S3 | pass 1, line 926: duplicate `record_number` | duplicate record | **whole volume** |
| S4 | pass 3, line 1069: link state orphan/cycle | orphan/cycle **link** | **whole volume** (unknown scope, §3) |

Pass 1 runs before the root is even resolved (root resolution is line
941), so S1–S3 cannot possibly be subtree-scoped as written. Pass 3
correctly excludes provably-outside links (line 1063–1066,
`MFT_ST_OUTSIDE` → `continue`, not counted) but counts every
orphan/cycle link on the volume.

`skipped = S1 + S2 + S3 + S4`, with no decomposition retained — which
is why the receipt alone cannot prove the split (§4 ranks it, §6
instruments it).

## 3. Category-by-category audit

### Extension records — counted, must not be (S2) 🔴
`mft_merge_extensions` (`app/mft.blood:489`) merges each extension
record into its base (names, reparse tag, VCN=0-only streams) and
returns the unresolved count. `fast_attempt` (`app/main.blood:699-708`)
falls back to walk if `unresolved_ext > 0` — so on any scan that
actually reports MFT numbers, **every extension record was resolved
and merged**, and its item is counted via the base record. But merge
does not remove extension records from the vector, and pass 1 then
counts each one as `skipped` (line 919–920), wherever its base lives.
An extension record is not an item, not unreadable, and not missing
from totals. This is a pure false count, volume-wide.

### Deleted / empty slots — not counted in the fast path ✅, counted by the API ⚠️
Parser codes: 1 empty (all-zero / sparse-run fill), 5 not-in-use
(deleted). `fast_attempt` drops both before build
(`app/main.blood:692-695`), so they contribute **0** to the 9,181 on
the current build. But `mft_build` itself counts them via S1
(`!rec.ok`) — the API is only correct because its sole caller
pre-filters. Any other caller (tests, future lanes) gets deleted
slots in `skipped`. Fix in build (§5B), keep the caller filter as a
memory optimisation.
Leak path worth knowing: parse checks signature (line 219) and fixup
(line 228) **before** the in-use flag (line 242), so a stale deleted
slot with a damaged header/USA surfaces as skip 2/4, escapes the
caller's 1/5 filter, and lands in S1. On a healthy volume this should
be rare; it is the only way the deleted-slot population can leak in.

### NTFS metadata (<16, except root 5) — excluded, with two leaks ⚠️
Pass 1 line 921 excludes metadata base records, not counted — correct
(a walk never sees `$MFT`/`$LogFile`). But the check is third, after
S1/S2, so:
- a metadata **extension** record (e.g. `$MFT`'s own, allocated a
  normal record number ≥16 with base 0) is counted by S2;
- a corrupt/unreadable metadata record is counted by S1.
- Metadata **children** leak through S4: `$Extend` is record 11,
  excluded from the index, so resolving a child (`$Quota`, `$ObjId`,
  `$UsnJrnl`, `$RmMetadata` subtree, …) hits "parent not in index" →
  `MFT_ST_ORPHAN` (line 809) → counted in S4. Guaranteed handful on
  every NTFS volume, at any scan root. Fix: chain reaching a metadata
  record is outside walk scope, not orphan (§5D).

### Orphan / cycle links — counted volume-wide, scope unknown (S4) 🔴
`mft_resolve_dir` returns orphan when the parent chain hits: parent
not in index (809), parent not a real directory / reparse parent
(817), or a nameless non-root dir (828); cycle when the chain loops
(804). A link is `MFT_ST_IN` only if its chain reaches the requested
root, `MFT_ST_OUTSIDE` only if it reaches the volume root (5) cleanly
(826) or a memoised outside dir. Everything else — anywhere on the
volume — is counted in S4, per link, so one broken/reparse/nameless/
metadata ancestor taints its **entire descendant subtree** link by
link.
Crucially, an orphan/cycle link is never *provably* in-subtree: if
its chain reached the requested root it would be `IN` by construction.
Its true scope is unknown. Counting unknown-scope links against a
subtree scan breaks walk parity (the walk of Downloads cannot see
them, and Downloads totals are not incomplete because of them).
They belong in diagnostics; they are `skipped` only when the scan
root **is** the volume root, where every link is in scope (§5E).

### Unreadable records (S1: skip 2/3/4/6) — counted volume-wide, scope unknown 🔴
Bad signature (incl. `BAAD`/`CHKD`), truncated, fixup mismatch,
corrupt attribute offset. Names are discarded (`mft_empty_record`),
so the record cannot be attributed to any subtree — yet it is charged
to whichever folder was scanned. Same rule as orphans: diagnostic;
`skipped` only for a volume-root scan (§5B/§5C). Note skip 3 is
near-impossible in the streamed path (record-aligned chunks capped at
`mft_valid_data_length`, helper planner), and skip 6 requires an
in-use `FILE` record passing fixup with a bogus attribute offset.
9,181 of S1 would mean severe volume corruption — inconsistent with
totals matching the walk.

### Duplicates (S3) — counted, should be diagnostic (+ integrity gate) ⚠️
`record_number` is assigned by position in `mft_parse_chunk`
(`first_record + i`), chunks are record-aligned, and the stream is
capped at valid length — so duplicates are ~impossible unless the
helper streams overlapping extents. The first copy is indexed and
counted normally; the duplicate does not make totals incomplete.
Diagnostic only. If it ever fires it signals stream overlap (other
records presumably missing), so §5F optionally gates it to walk
fallback like `unresolved_ext`, rather than reporting it as skips.

### DOS aliases — not counted ✅
Pass 2 drops a DOS-namespace name when a non-DOS name exists in the
same parent (`mft_name_is_canonical`, lines 610–618; drop at
974–976), silently, no `skipped` increment. Win32&DOS (ns 3) is one
name, kept once. A DOS-only name is kept as the canonical link —
correct, the walk sees that name too. No change. (Existing test
"dos alias dropped, win32 kept" should also assert `skipped == 0`.)

### Outside-subtree records/links — links correct ✅, records counted 🔴
Normal outside links: `MFT_ST_OUTSIDE` → not counted, not skipped
(1063–1066). Correct already; the subtree test asserts `skipped == 0`
on the sample tree. But outside **records** are counted by S1/S2/S3
before scope exists, and outside links whose chain breaks before
reaching the volume root are counted by S4. That asymmetry is the
whole bug: the builder knows how to exclude outside items, but pass 1
and the orphan path never ask.

### Nameless / dir-alias / hardlink — not counted ✅
Nameless in-use record: indexed, no links, not skipped (asserted in
test). It has no directory entry, so no walk could see it; never
`skipped` at any root. Extra dir names: pass 3 alias `continue`, not
skipped. Hardlink aliases: counted in `files` + `hardlink_aliases`,
not skipped. All correct, no change. (Record-level `diagnostics`
from attribute parsing are ignored by build; an in-subtree record
with malformed attributes is still accounted, possibly imperfectly —
surfacing that is a separate decision, not part of this fix.)

## 4. What the 9,181 most likely is

Ranked by (a) guaranteed presence at scale on a real volume,
(b) volume-wide scope, (c) zero effect on files/dirs/totals — all
three must hold to match the receipt:

1. **S2 extension records — the bulk, near-certainly.** Present on
   every real NTFS volume (fragmented files, many-hardlink files,
   large directories, `$MFT` itself); volume-wide; merged into bases
   so totals are untouched; and the `unresolved_ext` gate proves they
   were all successfully merged on this scan. 9,181 extension records
   on a volume whose Downloads subtree alone is 33k items is
   unremarkable.
2. **S4 orphan links — small contribution expected.** The `$Extend`
   metadata-parent leak guarantees a handful; more only if a large
   tree hangs under a deleted/reparse/nameless parent. Cannot be
   ruled out as a larger share without decomposition, but 9.1k
   orphan links on a healthy volume would be surprising.
3. **S1 unreadable records — expected ~0.** Would require mass
   corruption or thousands of header-damaged deleted slots (§3 leak).
4. **S3 duplicates — expected 0** by construction (§3).
5. **Deleted/empty, metadata bases, DOS aliases, outside links —
   exactly 0** on the current build (§3).

Honest limit: the receipt has no decomposition, so "extension
records dominate" is an inference from code + totals, not a measured
split. §5 adds the counters and §6 the one-run confirmation; do not
quote a split until that run exists.

## 5. Correct semantics + exact proposed patch

### Semantics (the contract)
> `MftSummary.skipped` = number of items **inside the requested
> subtree** that should have been counted in
> files/dirs/reparse but could not be read/accounted, making the
> subtree totals incomplete. Identical meaning to
> `WalkSummary.skipped`. Everything else — extension records,
> deleted/empty slots, metadata, duplicates, outside-subtree
> anything, and unknown-scope unreadable records / orphan / cycle
> links — is **diagnostics**, never `skipped`. Exception that proves
> the rule: on a **volume-root** scan, unreadable records and
> orphan/cycle links *are* in scope and do count as `skipped`
> (deleted/empty/extension/metadata still never do).

Attribution note: a corrupt record or orphan link cannot be proven
in- or out-of-subtree (§3). The contract chooses "not charged to a
subtree scan" over the current "charged to every scan", because the
walk — the parity reference — reports `skipped=0` for that subtree,
and the MFT totals demonstrably match it. The volume-wide counts stay
visible as diagnostics (§5A/§5F) so real corruption is not hidden,
just not misattributed.

### 5A. `MftSummary` diagnostics (`app/mft.blood`, after line 734 `attr_list_records`)
```blood
    pub extension_records: u64 = 0
    pub unreadable_records: u64 = 0
    pub duplicate_records: u64 = 0
    pub orphan_links: u64 = 0
    pub cycle_links: u64 = 0
```
Defaulted fields; the sole struct literal (line 900) is unaffected.
Also replace the header comment at lines 36–43 ("extension / not-ok /
duplicate records skipped + counted … Orphan/cycle/outside links are
counted in skipped…") with the §5 contract text.

### 5B. Pass 1 replacement (`app/mft.blood` lines 913–937)
Reorder (metadata → deleted/empty → unreadable → extension →
duplicate/index) and count diagnostics, never `skipped`:
```blood
    // Pass 1: index usable records, count the rest as diagnostics.
    // Nothing here is `skipped`: pass 1 is volume-wide and runs
    // before the root is resolved, so no record here can be
    // attributed to the requested subtree (see docs/MFT_SKIPPED.md).
    let i: u64 = 0
    while i < records.len() {
        let rec = records[i]
        if rec.record_number < 16 && rec.record_number != MFT_VOLUME_ROOT_RECORD {
            // NTFS metadata: excluded, never skipped (a walk never
            // sees it). Checked first so a corrupt metadata record
            // cannot leak into the counts below. Metadata extension
            // records carry a normal record number and land in the
            // extension branch.
        } else if rec.skip == MFT_SKIP_EMPTY || rec.skip == MFT_SKIP_NOT_IN_USE {
            // Deleted / never-used slot: not an item. main.blood
            // already drops these; build must not count them either.
        } else if !rec.ok {
            // Bad sig / truncated / fixup / corrupt. Names are gone,
            // so scope is unknown: diagnostic here, folded into
            // skipped below only for a volume-root scan.
            summary.unreadable_records = summary.unreadable_records + 1
        } else if rec.is_extension {
            // Part of its base item, merged by the caller
            // (mft_merge_extensions) and counted via the base.
            // Unresolved extensions are the caller's fallback gate,
            // not a skip.
            summary.extension_records = summary.extension_records + 1
        } else {
            match b.index.get_cloned(rec.record_number) {
                .Some(_) => {
                    summary.duplicate_records = summary.duplicate_records + 1
                }
                .None => {
                    b.index.insert(rec.record_number, i)
                    if rec.has_attr_list {
                        summary.attr_list_records = summary.attr_list_records + 1
                    }
                }
            }
        }
        i = i + 1
    }
```

### 5C. Volume-root fold-in (`app/mft.blood`, inside the root check, after `summary.ok = true`, line 956)
```blood
            summary.ok = true
            summary.dir_allocated = records[root_idx].total_allocated
            if root_record == MFT_VOLUME_ROOT_RECORD {
                // Whole-volume scan: unreadable records are in
                // scope and do make totals incomplete.
                summary.skipped = summary.skipped + summary.unreadable_records
            }
```
`root_record == 5` iff `root_components` is effectively empty:
resolution starts at 5 and each component descends to a child record;
no component resolves back to 5 (`.` is ignored, root has no
hardlink). Root-not-found / file-root early returns keep
`skipped == 0` with diagnostics reported; the caller falls back.

### 5D. Metadata-parent chains are outside, not orphan (`app/mft.blood` `mft_resolve_dir`, ~line 782)
Change
```blood
        } else {
            match b.state_by.get_cloned(cur) {
```
to
```blood
        } else if cur < 16 && cur != MFT_VOLUME_ROOT_RECORD {
            // Chain reached NTFS metadata ($Extend & co, excluded
            // from the index): outside walk scope, not an orphan.
            result = MFT_ST_OUTSIDE
            done = true
        } else {
            match b.state_by.get_cloned(cur) {
```

### 5E. Pass 3 orphan/cycle replacement (`app/mft.blood` lines 1067–1071)
```blood
        if st != MFT_ST_IN {
            // Cycle or orphan chain: never followed. Scope is
            // unknown (the chain broke before reaching either the
            // requested root or the volume root), so this is a
            // diagnostic, not a skip -- except on a volume-root
            // scan, where every link is in scope.
            if st == MFT_ST_CYCLE {
                summary.cycle_links = summary.cycle_links + 1
            } else {
                summary.orphan_links = summary.orphan_links + 1
            }
            if b.root_record == MFT_VOLUME_ROOT_RECORD {
                summary.skipped = summary.skipped + 1
            }
            continue
        }
```

### 5F. Caller: drop merged extensions + debug decomposition (`app/main.blood` `fast_attempt`, lines 699–702)
```blood
    let unresolved_ext = mft_merge_extensions(mut records)
    parent_debug_value("mft_unresolved_extensions", unresolved_ext)
    // Merged extension records are part of their base item; drop
    // them so build never sees (or counts) them. Unresolved ones
    // are dropped too -- the gate below falls back on
    // unresolved_ext > 0 before any number is reported.
    let kept: Vec<MftRecord> = []
    let dropped_ext: u64 = 0
    for rec in records {
        if rec.is_extension {
            dropped_ext = dropped_ext + 1
        } else {
            kept.push(rec.clone())
        }
    }
    records = kept
    parent_debug_value("mft_extension_records", dropped_ext)
    let m = mft_build(records, comps, p.path.clone(), p.top)
    parent_debug_value("mft_attr_list_records", m.attr_list_records)
    parent_debug_value("mft_unreadable_records", m.unreadable_records)
    parent_debug_value("mft_duplicate_records", m.duplicate_records)
    parent_debug_value("mft_orphan_links", m.orphan_links)
    parent_debug_value("mft_cycle_links", m.cycle_links)
    parent_debug_value("mft_records_seen", m.records_seen)
```
Optional, separate decision: add `|| m.duplicate_records > 0` to the
fallback gate (line 704) — duplicates imply stream overlap, i.e.
missing records, which is a fallback condition, not a skip count.
Note `records_seen` then excludes extensions in the fast path;
it is diagnostic-only. If that matters, debug-print
`records.len()` before the drop as well.

### 5G. Tests (`app/mft.blood`)
- "extension, duplicate, not-ok and nameless counted" (line 1529,
  volume-root scan): now `skipped == 1` (the not-ok record, in scope
  at volume root), `extension_records == 1`,
  `duplicate_records == 1`, `unreadable_records == 1`, files
  unchanged. Rename to reflect diagnostics.
- "orphan and cycle counted, never hangs" (line 1513, volume-root):
  `skipped == 4` unchanged; add `orphan_links + cycle_links == 4`
  (orphan file 1; A/B/inside cycle-tainted 3 — verify split against
  `mft_resolve_dir` memoisation when applying).
- New: same orphan/cycle + extension/not-ok/duplicate records under
  a subtree root (e.g. `["Downloads"]` sample tree): `skipped == 0`,
  diagnostics identical to the volume-root run, subtree totals
  unchanged. This is the regression test for the 9,181.
- New: metadata child — file with `parent_record: 11`, plus record
  11 excluded — at both volume root and subtree root:
  `skipped == 0`, `orphan_links == 0`, file not counted.
- New: deleted/empty records (`ok: false, skip: 1` / `skip: 5`)
  fed directly to `mft_build`: `skipped == 0`,
  `unreadable_records == 0`, both roots.
- New: merged extension whose base is in-subtree: file counted once,
  `skipped == 0`, `extension_records == 1` (build-level; caller-drop
  path covered by the debug counter).
- "dos alias dropped, win32 kept": add `assert s.skipped == 0`.
- "subtree root excludes outside records": already asserts
  `skipped == 0`; extend the sample with an outside extension +
  outside orphan and keep the assert — that combination is exactly
  what the old code got wrong.

## 6. Verification (one run on the N4200)

```powershell
$env:FAISLADISK_DEBUG = "1"
.\faisladisk.exe scan D:\Downloads --fast   # same root as the receipt
```
Expect, if §4 is right:
- `mft_extension_records` ≈ 9,181 minus small
  `mft_orphan_links`/`mft_unreadable_records` (the decomposition is
  the proof; quote it, not this prediction);
- headline `skipped=0`, no "access denied or unreadable" line,
  exit code 0, export `complete:true`;
- files/dirs/totals unchanged from the MFT receipt (28358 / 4878,
  modulo churn) — the patch must move **only** `skipped`;
- walk scan of the same root still `skipped=0` (parity restored).
Also run a volume-root fast scan (`scan D:\ --fast`) once: there
`skipped` may legitimately be > 0 from unreadable/orphan diagnostics,
and the debug counters must reconcile:
`skipped == unreadable_records + orphan_links + cycle_links`.

## 7. Out of scope / not changed

- The +6 files / +1 dir MFT-vs-walk delta (separate parity lane).
- `unresolved_ext > 0` fallback gate is volume-wide (an unresolved
  extension outside the subtree forces walk fallback for a subtree
  scan). Same attribution flaw, different symptom (availability, not
  false skips); narrowing it needs base-scope attribution in
  `mft_merge_extensions`. Flagged, not fixed here.
- In-subtree records with attribute-level `diagnostics > 0` (§3).
- No `app/*.blood` edits in this lane, per assignment.
