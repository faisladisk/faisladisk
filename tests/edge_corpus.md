# FaislaDisk — Edge Case Corpus

Enumerated required behaviours. Source: spec §6.4/§6.6 plus Sprint 0 QA
expansion. Each case gets a fixture (synthetic tree, NTFS VHD, or MFT record
blob) before its sprint closes; "Level" refers to TEST_PLAN.md levels.
Cases discovered later are appended with the next EC number — never renumber.

Engines: **W** = walk fallback, **M** = MFT engine, **B** = both.
Verdict column = expected Safe/Review/Do-not-delete behaviour where relevant.

## Links and reparse points

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-01 | Hardlink, 2+ names same record | Allocated counted once per record; apparent vs unique folder totals both shown; link count displayed | B | L2/L3 |
| EC-02 | Hardlink across folders/drives | Cross-folder: unique total unchanged. Cross-volume hardlink impossible on NTFS — must not be assumed | B | L3 |
| EC-03 | Junction to folder on same volume | Leaf: never followed, target counted once at its real path, no double count | B | L3/L4 |
| EC-04 | Junction to another volume | Leaf; volume boundary not crossed unless multi-volume explicitly selected | B | L4 |
| EC-05 | Cyclic junction (A→B→A, self-junction) | Terminates; cycle shown as leaf, no hang, no stack overflow | B | L3/L7 |
| EC-06 | Symlink to file / dir / dangling target | Leaf in all three; dangling reported, not an error | B | L3 |
| EC-07 | Symlink loop | Terminates, leaf treatment | B | L3 |
| EC-08 | OneDrive/cloud placeholder (recall-on-open) | **Never open contents** (no hydration); local allocated ≈0, cloud size shown separately, reclaimable 0 | B | L4/L7 |
| EC-09 | Reparse point with unknown tag | Leaf, labelled unknown reparse, size = reparse data only | M | L3 |
| EC-10 | Mount point / subst drive / volume GUID alias | Same volume deduped by GUID/serial; not scanned twice | B | L4 |

## Sizes and allocation

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-11 | Zero-byte files (many) | Counted, allocated 0, not hidden | B | L3 |
| EC-12 | Resident file (data inside $MFT) | Allocated 0, explained in UI, logical size shown | M | L3 |
| EC-13 | Sparse file (logical ≫ allocated) | Both numbers shown, badge; reclaimable = allocated, never logical | B | L3 |
| EC-14 | NTFS-compressed file/folder | Allocated reflects compression; logical ≠ reclaimable; badge | B | L3/L5 |
| EC-15 | CompactOS / WOF-backed file | Allocated accounting verified vs `compact.exe`/WizTree before parity claimed (spec §6 open item) | M | L5 |
| EC-16 | File >4 GiB, file >2^63-adjacent sizes in fixtures | u64 math, no 32-bit truncation anywhere (FFI `GetFileSizeEx` path) | B | L1/L3 |
| EC-17 | ADS: named alternate data streams | Allocated summed across all streams; per-stream breakdown on demand; unnamed stream not double-counted | B | L3 |
| EC-18 | ADS-only size (main stream 0, named stream large) | File not reported as empty; stream visible in breakdown | B | L3 |
| EC-19 | $BadClus / NTFS metadata / index space | Separate system bucket, non-reclaimable, never in user totals | M | L3/L5 |
| EC-20 | Unknown/unaccounted space (volume used − Σ accounted) | Shown explicitly as its own line, never silently absorbed | B | L5 |

## Names and paths

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-21 | Unicode names: Urdu script, emoji, CJK, combining marks | Stored losslessly as UTF-16 code units; display + export round-trip exact | B | L3 |
| EC-22 | Invalid UTF-16 surrogates in name | No crash, no merge with other files, lossy display only | M | L3/L8 |
| EC-23 | Bidi/control characters in name (spoofing) | Sanitised in UI and exports; no visual reordering trick | B | L4 |
| EC-24 | Long path >260 chars, deep nesting | Internal paths uncapped; `\\?\` forms; scan + export + delete-list all work | B | L3/L4 |
| EC-25 | Reserved names CON, PRN, AUX, NUL, COM1, LPT1 (with extensions) | Handled as data; never opened via Win32 name resolution that hits devices | B | L3/L4 |
| EC-26 | Trailing dots/spaces in names (`file.txt `, `folder.`) | Preserved distinctly; blocklist matching not bypassed by them | B | L3 |
| EC-27 | Case-only duplicates (`CaseFile.txt` vs `casefile.txt`) | Distinct where filesystem allows; no silent merge | B | L3 |
| EC-28 | DOS 8.3 alias alongside long name | Counted once, under long name | M | L3 |
| EC-29 | CSV formula-injection name (`=cmd...`, `+`, `-`, `@` prefix) | Escaped on export; control chars stripped; full-path warning shown | B | L1/L4 |

## Access, locking, churn

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-30 | Permission-denied folder (ACL) | Walk: reported inaccessible, scan continues, totals labelled partial. MFT: sized normally | B | L4 |
| EC-31 | Locked/open files, pagefile.sys, registry hives | MFT sizes them; walk reports inaccessible; never force-close/kill | B | L4 |
| EC-32 | Files created/deleted/resized mid-scan | Snapshot labelling; no crash; totals internally consistent | B | L7 |
| EC-33 | Removable/network drive disconnects mid-scan | Clean abort of that volume, partial labelled, no hang | W | L7 |
| EC-34 | Near-full disk (0 free bytes) | Scan works; cache/export failure handled gracefully | B | L7 |
| EC-35 | BitLocker-locked volume | Reported inaccessible; unlocked raw read assumption verified, not presumed | M | L4 |
| EC-36 | exFAT/FAT32/ReFS/network volume | Walk fallback automatically; no elevation prompt for network | W | L4 |
| EC-37 | Non-admin run on NTFS | Walk fallback with clear "run as admin for Fast scan" messaging, not an error | W | L4 |
| EC-38 | Cancellation mid-scan (Ctrl+C / GUI cancel) | Labelled partial results, prompt exit, no orphan helper process | B | L4 |

## MFT parser corruption (Sprint 2+)

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-39 | `BAAD` signature / fixup (USA) mismatch | Record skipped + counted, scan continues | M | L3/L8 |
| EC-40 | Truncated MFT / record beyond volume end | Bounds-checked, partial labelled, no OOB read | M | L3/L8 |
| EC-41 | Attribute length loop / overflow / overlapping attributes | Iteration capped, record skipped + counted | M | L8 |
| EC-42 | Runlist pointing outside volume / negative/huge runs | Rejected safely, allocated not inflated | M | L8 |
| EC-43 | Parent cycle / orphan record / missing parent | Orphan bucket, no infinite tree walk | M | L3 |
| EC-44 | Extension records / attribute list spanning records | Merged after independent parse; streams summed once | M | L3 |
| EC-45 | Deleted records, sequence-number reuse | Excluded from live totals, never shown reclaimable | M | L3 |
| EC-46 | Resident/non-resident flag lies, data size > allocated claims | Sanity-clamped, discrepancy counted in diagnostics | M | L8 |

## Safety verdicts and cleanup (Phase 5 gates)

| ID | Case | Expected behaviour | Eng | Level |
|---|---|---|---|---|
| EC-47 | pagefile.sys / hiberfil.sys / swapfile.sys | Do-not-delete with supported-action guidance (Settings/`powercfg`), never hand-delete | B | L1/L4 |
| EC-48 | WinSxS, System32, Program Files, own exe/cache | Do-not-delete / Review with plain-language reason EN + Roman Urdu | B | L1 |
| EC-49 | Blocklist bypass: `..\`, junction hop, 8.3 name, `\\?\` prefix, case/trailing-dot tricks | All resolve to canonical identity before blocklist check; bypass fails | B | L4 |
| EC-50 | TOCTOU: file replaced between scan and delete | Identity mismatch (volume GUID, file ID+sequence, size/mtime, reparse change, link count) aborts that item | B | L4/L7 |
| EC-51 | Delete through junction/symlink/cloud placeholder | Refused always | B | L4 |
| EC-52 | Recycle Bin delete + restore round-trip | Restorable; reclaimable-vs-actual-freed measured honestly | B | L4 |

## Fixture coverage today

`gen_test_tree.py` (Sprint 0) already produces ground truth for: EC-01,
EC-06, EC-07 (via dir symlink target), EC-11, EC-13 (sparse logical),
EC-16 (>4 GiB sparse logical), EC-21, EC-24, EC-27. Everything else needs
NTFS VHD fixtures or MFT record blobs in Sprints 1–2 — tracked as backlog,
not silently assumed covered.
