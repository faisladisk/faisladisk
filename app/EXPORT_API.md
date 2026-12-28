# Export module API — `app/export.blood` (Sprint 2, Lane 3)

For Lane 4 (`scan --json` / `--csv`) and later merge lanes. Schema:
`faisladisk.export/1` per `src/cli/CLI_SPEC.md` §5. Adapted from
`spikes/export/main.blood` (Sprint 1, 10/10 tests + Python parse-back).

## Namespace / calling convention

`export.blood` declares `namespace faisladisk` — same package/namespace as
`app/main.blood`, so call everything **unqualified** from sibling files:

```blood
let doc = json_document(summary, rows)?   // str, pure JSON, ends with \n
let csv = csv_document(rows)?            // str, BOM + CRLF, write as-is
```

No `main`, no I/O, no effects beyond `fails { std.Malformed }` on the
escaping/document builders (UTF-8 validation of the built buffer; in
practice unreachable for valid `str` inputs — handle with `?` and map to
exit 3 internal if it ever fires).

## Types (construct with named fields, all required)

```blood
pub struct ExportRow {
    path: str,                  // absolute path, backslash form on Windows
    kind: str,                  // "folder" | "file" | "reparse" | "cloud_placeholder"
    allocated_bytes: u64,       // headline size; 0 + note if unknown (Linux walk)
    logical_bytes: u64,
    percent_tenths: u64,        // percent_of_used × 10 (181 = 18.1%); integer, no floats
    items: u64,                 // subtree item count (1 for a file)
    modified_at: str,           // ISO 8601 with offset, or "" if unknown
    verdict: str,               // "safe" | "review" | "do_not_delete" | "unknown" (stable EN enum)
    verdict_reason_key: str,    // e.g. "reason.windows_system"
    verdict_reason: str,        // localised prose (EN or Roman Urdu per --lang)
}

pub struct ExportSummary {
    root: str, mode: str,       // mode: "fast" | "standard"
    engine: str,                // "mft" | "walk"
    elevated: bool,
    filesystem: str,            // "NTFS" | "exFAT" | ... | "" if unknown
    started_at: str, generated_at: str,   // ISO 8601 with offset
    duration_ms: u64,
    items_scanned: u64, items_skipped: u64,
    complete: bool,             // false if skipped>0 or Ctrl+C partial (exit 1)
    drive_total_bytes: u64, drive_used_bytes: u64, drive_free_bytes: u64,
    unaccounted_bytes: u64, excluded_bytes: u64,
    hardlink_duplicates: u64, reparse_leaves: u64, cloud_placeholders: u64,
    view: str,                  // "folders" | "largest" | "types" | "search"
}
```

Unknown numeric drive fields: pass `0` (schema has no nulls in v1).
`percent_tenths` is computed by the caller: `allocated * 1000 / used`
(guard divide-by-zero → 0).

## Functions

| Function | Signature | Notes |
|---|---|---|
| `json_document` | `(ExportSummary, Vec<ExportRow>) -> str fails { std.Malformed }` | Full envelope incl. `totals_by_verdict` computed from rows. Pure JSON for stdout (`--json`): print exactly this, nothing else. |
| `csv_document` | `(Vec<ExportRow>) -> str fails { std.Malformed }` | UTF-8 BOM + CRLF + fixed columns `path,kind,allocated_bytes,logical_bytes,percent_of_used,items,modified_at,verdict,verdict_reason_key`. Write bytes as-is to the `--csv` file. |
| `json_escape` | `(str) -> str fails { std.Malformed }` | Escapes `"` `\` + U+0000–001F; Urdu/emoji pass through byte-identical. No surrounding quotes. |
| `csv_cell` | `(str) -> str fails { std.Malformed }` | RFC 4180 quoting + formula-injection guard (leading `= + - @` after spaces/tabs gets `'` prefix). |
| `csv_guard` | `(str) -> str` | Guard only, no quoting. |
| `percent_text` | `(u64) -> str` | Tenths → one-decimal text (`181 → "18.1"`). |
| `export_demo_summary` / `export_demo_rows` | `() -> ExportSummary` / `() -> Vec<ExportRow>` | Nasty-filename fixtures used by tests; also handy for Lane 4 smoke output before walker merge. |

## Lane 4 integration notes

- `--json`: stdout = `json_document(...)` only; progress suppressed (CLI_SPEC §1.2).
- `--csv FILE`: file content = `csv_document(rows)`; human summary still prints
  unless `--quiet`; print `export.done` + `export.privacy_warning` to stderr.
- Rows order = caller's ranking (module preserves input order).
- `totals_by_verdict` counts only rows passed in (post `--top` truncation) —
  if Lane 4 wants whole-scan totals, pass all rows or extend the API here first.
- Types view rows (`category/extensions/...`) are **not** in this module yet;
  same escapers apply when that view lands.

## Sprint 4 allocated fields
- `ExportSummary.allocated_source` + `unique_allocated_bytes` added;
  JSON `scan.allocated_source` / `scan.unique_allocated_bytes` are additive
  under schema `faisladisk.export/1`. Row `allocated_bytes` is real only
  when source != "unknown" (0 = unknown on Fs walk). Percent uses allocated
  denominator when known, else logical. Missing `allocated_source` in old
  files means "unknown".
