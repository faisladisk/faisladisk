# Search command — design + spike (Sprint 6, Lane 7)

Status: **design + pure-logic spike proven** (`spikes/search/`, check ok,
5/5 tests, release binary runs). Not yet wired into `app/` — `search`
still returns "planned but not implemented yet" (app/main.blood:263).
Integration is a small, mechanical step once the parent approves the
semantics below; no walker redesign needed.

## 1. Grammar (from CLI_SPEC §1.1, unchanged)

```text
faisladisk search <path> <pattern> [--min-size SIZE] [--older-than DUR]
                                   [--top N=100] [--exclude GLOB]...
                                   [--lang en|ur] [--json] [--quiet]
```

Examples Zefi would actually run:

```powershell
.\faisladisk.exe search D:\Downloads *.iso
.\faisladisk.exe search D:\Downloads pycharm --lang ur
.\faisladisk.exe search C:\ *.log --min-size 100MB --older-than 90d
.\faisladisk.exe search D:\ *node_modules*\*.json --top 20
```

Exit codes follow CLI_SPEC §2: 0 complete (including **zero matches** —
"nothing matched" is a successful answer, not an error), 1 skipped>0,
2 bad args / missing path / empty pattern, 3 internal.

## 2. Pattern semantics (spike-proven)

| Rule | Behaviour |
|---|---|
| `*` | any run of characters, including empty |
| `?` | exactly one **byte** in v1 (see limitation below) |
| other chars | literal; no character classes, no escaping in v1 |
| case | insensitive, ASCII fold only; non-ASCII (Urdu) byte-exact |
| no `/` or `\` in pattern | match against **basename** only |
| separator in pattern | match against **full path**; `\` and `/` equivalent |
| bare word (`pycharm`) | CLI wraps as `*pycharm*` (substring search) |
| `*.iso` | extension search; `iso` alone is substring, **not** extension |

Rationale: this is the WizTree/Explorer mental model — type a fragment,
get matches; type a glob, get glob. No regex in v1 (glob covers the
storage-analyser use cases; regex is a Pro/GUI-era question, and a
hand-rolled regex engine is a correctness liability).

Matcher: iterative two-pointer with star backtracking, no recursion,
no allocation beyond two byte views (`std.bytes.of_str`). Worst case
O(n·m) on adversarial patterns like `*a*a*a*b` against long names —
bounded in practice by path length (≤ ~32k with `\\?\`); a pattern
length cap of 1024 bytes at parse time (exit 2 beyond) keeps it sane.

**Limitation, documented not hidden:** `?` matches one byte, so
`????.txt` will not match a 4-character Urdu name (multi-byte UTF-8).
`*` works correctly for Urdu names. Char-wise `?` needs a UTF-8 decode
step; deferred until someone asks — note it in `--help` text.

## 3. Where it hooks into the walker

Search must see **every** file, not just `largest` — so it cannot be a
post-filter over `WalkSummary`. It follows the `collect_types` precedent
(Sprint 4 types fold) exactly:

- `WalkState` gains `search: SearchSpec` + `search_state: SearchState`,
  active only when `spec.pattern` is non-empty. Scan/largest/types pass
  an empty pattern → zero hot-path cost beyond one `len == 0` check per
  file at the choke point.
- `search_consider()` is called from the same two choke points as types:
  `walk_account_file` (Fs path) and `walk_account_enum_file` (Windows
  FFI path), with path/size/allocated/age_days already in hand.
- Parallel workers each own a `SearchState`; merge is additive counts +
  re-ranked bounded hits (`search_merge`, spike-tested). Equal-size ties
  at the top-N boundary may differ by merge order — same documented
  non-stability as `largest`.
- Retention is bounded: top `--top` (default 100, cap 1000 like walker)
  largest matches kept, but `matched` count and `matched_bytes` total
  cover **all** matches, so the summary line is truthful even when the
  table truncates (`misc.and_more` announcement per CLI_SPEC).
- Directories: v1 matches **files only** (storage question is "where is
  the space"). Folder-name search is a GUI-era feature; note in help.
  Reparse/cloud leaves: matched by name/size as reported, never opened
  (FR-04 unchanged).
- Hardlinks: each name is a separate match (apparent semantics, like
  types); `matched_bytes` is apparent. Unique-by-FileId would need the
  dedup set consulted — deferred, documented here so nobody "fixes" it
  silently.

## 4. Filters

- `--min-size SIZE`: CLI_SPEC format (`500KB`, `100MB`, bare bytes,
  1024-based). Compared against logical size; allocated variant waits
  for `--allocated` ranking work.
- `--older-than DUR`: `90d` / `6mo` / `1y` → days. Uses `age_days` from
  the enum path; **unknown age (-1) never matches** an older-than filter
  (unknown is not old — spike-tested). On the Fs fallback path age may
  be unknown for all entries; then older-than returns zero matches and
  the summary must say age was unavailable rather than implying "no old
  files" (honest incompleteness, CLI_SPEC rule 5).
- `--exclude GLOB` (repeatable): same glob matcher, full-path match,
  applied before pattern match; excluded count reported in summary.
  Shared with scan/largest/types when those gain `--exclude`.

## 5. Output

Human (existing locale keys already present: `search.title`,
`search.none`, `search.found` in locales/en.json:87-89):

```text
Files matching "*.iso" in D:\Downloads
3 files · 4.2 GiB total

   2.1 GiB  [Review]  D:\Downloads\ubuntu.iso
   ...
Read-only scan. Nothing was deleted or changed.
```

Verdict column included (core `verdict_for` per hit, age_days passed) —
search results are exactly where "can I delete this?" gets asked.
Roman Urdu via existing keys + verdict labels; new keys needed:
`search.excluded`, `search.age_unknown` (both languages, parity check).

JSON: same `faisladisk.export/1` envelope (CLI_SPEC §5), rows = hits
with allocated_bytes filled from enum path, plus additive
`scan.matched` / `scan.matched_bytes` / `scan.pattern`. No schema bump.

## 6. Integration checklist (for the merging lane)

1. Copy `spikes/search/search.blood` → `app/search.blood`,
   namespace `faisladisk`, prefix public names `search_` (already done
   in spike; `glob_match` → `search_glob_match` to avoid collisions).
2. `Parsed` gains `pattern`, `min_size`, `older_than_days`;
   `parse_search_cmd` validates pattern non-empty ≤1024 bytes, sizes and
   durations parsed **before** scanning (CLI_SPEC rule).
3. Walker: `SearchSpec` threaded like `collect_types`
   (`walk_scan_prog` signature grows or a `WalkOptions` struct —
   parent decision; options struct recommended, signature is already
   4 params).
4. `WalkSummary` gains `search_matched`, `search_matched_bytes`,
   `search_hits: Vec<WalkEntry>` (reuse WalkEntry, it already carries
   allocated/age_days).
5. Render + JSON + help text (remove `search` from planned branch,
   app/main.blood:263; help line app/main.blood:30 stops saying Planned).
6. Tests: spike tests move with the file; add parser tests (empty
   pattern rc2, bare-word wrap, bad size/duration rc2) and a synthetic-
   tree parity test (matched count vs `find -iname` oracle on the
   seed-42 tree).

## 7. Open questions for parent/Zefi

- Bare-word substring wrap: keep (recommended) or strict glob only?
- Files-only v1, or include folder matches with subtree sizes?
- `--top` default 100 (CLI_SPEC) vs 30 like scan?
