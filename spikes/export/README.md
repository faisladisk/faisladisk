# Spike: Export writers (JSON/CSV) in Blood

Sprint 1 Lane 4/8. Standalone Blood package proving the `faisladisk.export/1`
writers from `src/cli/CLI_SPEC.md` §5, with hand-rolled escaping (not
`std.json`) so byte-level correctness for Windows paths and hostile filenames
is proven, not assumed.

## Run

```bash
B=../../toolchain/blood-0.0.25/blood
$B check .            # ok
$B test .             # 10/10 passed
$B build . -o export-demo
./export-demo         # JSON document, -----CSV----- marker, CSV document
```

## What is implemented (`main.blood`)

- `json_escape` — escapes `"` `\` and U+0000–U+001F (`\b \f \n \r \t`, else
  `\u00XX`); every other byte passes through, so Urdu/emoji UTF-8 is
  byte-identical and readable. DEL (0x7F) passes through (legal JSON).
- `json_document(Summary, Vec<Row>)` — full `faisladisk.export/1` envelope:
  schema, tool, generated_at, scan block (mode/engine/elevated/filesystem/
  counts/complete/drive/unaccounted/excluded/hardlinks/reparse/cloud), view,
  rows (path, kind, allocated/logical bytes, percent_of_used, items,
  modified_at, verdict, verdict_reason_key, verdict_reason), and
  `totals_by_verdict` computed from the rows.
- Percent is stored as tenths (`181` → `18.1`) and formatted without floats,
  so JSON numbers always carry exactly one decimal.
- `csv_cell` — RFC 4180 quoting (comma/quote/CR/LF trigger quoting, embedded
  quotes doubled) **plus formula-injection guard**: a text cell whose first
  non-space/tab character is `=`, `+`, `-` or `@` gets a leading apostrophe
  (OWASP), so a filename like `@SUM(1+1)` or `=cmd|...` cannot execute in
  Excel/Sheets. Accepted trade-off: such a path shows a leading `'` in CSV;
  JSON is the lossless format. A path merely *containing* `=` later
  (`C:\...\=cmd.iso`) is not guarded — it cannot be a formula.
- `csv_document` — fixed non-localised columns per CLI_SPEC §5.2.

## BOM + CRLF decision

**UTF-8 BOM: yes, always. Line endings: CRLF.** Excel on Windows mis-decodes
BOM-less UTF-8, turning Urdu filenames into mojibake; the 3-byte BOM prevents
that and every modern parser strips it. CRLF is RFC 4180 / Excel convention.
Both are asserted in tests (first three bytes 239/187/191, header ends CRLF).

## Demo output (abridged, real run)

```json
{
  "schema": "faisladisk.export/1",
  "tool": { "name": "FaislaDisk", "version": "0.1.0" },
  "generated_at": "2026-12-28T22:30:00+05:00",
  "scan": {
    "root": "C:\\",
    "mode": "standard",
    ...
  },
  "rows": [
    {
      "path": "C:\\Users\\Zefi\\Documents\\اردو نوٹس, \"final\".txt",
      ...
      "verdict_reason": "Aap ki apni file hai — mehfooz rakhein ya backup lein."
    },
    {
      "path": "C:\\Temp\\line\nbreak\ttab\u0001ctrl.tmp",
      ...
    }
  ],
  "totals_by_verdict": {
    "safe": { "files": 1, "allocated_bytes": 1048576 },
    "review": { "files": 2, "allocated_bytes": 4294975488 },
    "do_not_delete": { "files": 1, "allocated_bytes": 44979724288 }
  }
}
```

```csv
<BOM>path,kind,allocated_bytes,logical_bytes,percent_of_used,items,modified_at,verdict,verdict_reason_key<CRLF>
C:\Windows,folder,44979724288,46170898432,18.1,88540,2026-12-20T09:14:00+05:00,do_not_delete,reason.windows_system<CRLF>
"C:\Users\Zefi\Documents\اردو نوٹس, ""final"".txt",file,8192,5000,0.0,1,...,review,reason.user_document<CRLF>
"@SUM(1+1)\+plus\-minus"  →  guarded to  '@SUM(1+1)\+plus\-minus<CRLF>
```

## Verification evidence (28 Dec 2026)

- `blood check .` → ok; `blood test .` → **10/10 passed** (escaping, percent,
  CSV quoting, formula guard incl. space/tab-prefixed triggers, Urdu
  passthrough, BOM/CRLF/header, schema + totals).
- `blood build` → 195 KB binary; demo run output split at the CSV marker and
  **parsed back independently with Python**: `json.loads` OK (schema, 5 rows,
  percent as float 18.1, totals match); exact round-trip assertions passed
  for the Urdu+comma+quote path, the newline/tab/U+0001 path, and root `C:\`.
- CSV parsed back with Python `csv` (utf-8-sig): BOM present, 6 CRLF, 6 rows
  × 9 columns, nasty paths round-trip exactly, `@SUM...` cell carries the
  guard apostrophe. All parse-back assertions passed.

## Notes for integration

- Writers take already-computed `Summary`/`Row` values; scanner/verdict lanes
  populate them. `verdict` stays the stable English enum; prose is localised
  upstream via `verdict_reason_key`.
- `types` view rows (category/extensions) are not in this spike; same
  escaping functions apply, extensions `;`-joined then passed through
  `csv_cell`/`json_str`.
- Blood syntax learned: `\u{1}` escapes work in string literals; slice views
  need `.clone()` to escape a local; unannotated integer accumulators are
  refused (annotate `u64`).
