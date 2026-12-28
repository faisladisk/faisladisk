# mft-tree spike (Sprint 7 Lane 3)

Tree builder from parsed $MFT records: parent refs → paths → totals.
Pure logic, no Fs/FFI. Input `TreeRecord` mirrors `spikes/mft-blood`
`MftRecord` (record_number, is_directory, reparse_tag, total_allocated,
total_logical, names[] with parent_record + namespace + UTF-16 name);
integration copies this as `app/mfttree.blood` and adapts field-for-field.
One gap: `attrs` (cloud recall bits) needs $FILE_NAME file_attributes,
which the parser does not surface yet.

Semantics mirror `app/walk.blood` WalkSummary for parity comparison:

- Iterative, memoised parent-chain path resolution; cycles / missing
  parents / reparse parents counted as diagnostics, never hang.
- Canonical names only: DOS alias dropped when a Win32/POSIX name exists
  in the same parent; volume-root "." dropped.
- Hardlinks: apparent totals per canonical link, unique once per record,
  `hardlink_aliases = links - unique_files`.
- Reparse = leaf: `reparse_leaves` all, `symlinks` symlink-tag only,
  allocated counts, logical does not (walk enum semantics). Cloud
  placeholders via recall attr bits, never opened (nothing is opened).
- Folder subtree totals: apparent logical, file-link count, allocated
  including own + descendant dir index allocation and reparse allocated;
  root excluded from `top_folders`; `largest` size-desc, path tie-break.
- Subtree scans: `root_record` may be any directory record; chains that
  reach volume root (5) without passing it count as `outside_links`.
- NTFS metadata records (< 16 except root 5) excluded + counted — a walk
  never sees $MFT/$LogFile, so parity excludes them.
- Extension / not-ok / duplicate records skipped + counted;
  `attr_list_records` counted so integration can fall back to walk when
  extension merging is incomplete (allocated would undercount).

Cost O(records + links × depth) ancestor accumulation; production SoA
version should aggregate reverse-depth. Semantics identical.

Evidence (Blood 0.0.25, Linux): `blood check` ok, `blood test` **9/9**
— sample tree exact totals/paths/folder rollups, subtree root, DOS
alias, orphan+cycle, extension/duplicate/nameless, reparse+cloud,
Urdu name path, 100k-record scale totals exact, missing root.
Release build runs: `mft-tree spike: files=5 dirs=3 unique_bytes=5110`.

Not yet: app wiring, MftRecord adapter, extension-record merge (caller),
real-volume parity vs walk/WizTree, reverse-depth aggregation.
