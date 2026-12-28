# FaislaDisk app (Blood package)

Sprint 2: **real scan, end to end.** Package `faisladisk`, entry
`faisladisk.main`, Blood 0.0.25 pinned (see `../toolchain/PINNED.md`).
Sibling modules in namespace `faisladisk`, called unqualified:
`walk.blood` (engine), `core.blood` (verdicts), `export.blood`
(JSON/CSV), `i18n.blood` (EN + Roman Urdu), `main.blood` (CLI +
integration). No stub scan remains.

## Build / test / run (Linux VM)

```sh
B=../toolchain/blood-0.0.25/blood
$B check
$B test
$B build
./faisladisk --version
./faisladisk scan . --top 5
./faisladisk scan /tmp/tree --top 5 --json
./faisladisk largest /tmp/tree --top 10 --lang ur
./faisladisk types /tmp/tree --top 10
./faisladisk scan                  # error, exit 2 (path never defaulted)
```

Windows build is CI's job (GitHub Actions, `BLOOD_CPU=x86-64`); not proven here.

## What works

- `scan <path> [--top N] [--json] [--lang en|ur]` — summary (files/dirs/
  unique+apparent logical bytes, human sizes, elapsed, skipped),
  largest folders, largest files **with verdict column**
  (Safe / Review / Do not delete + rule id) and per-verdict totals.
- `largest <path>` — summary + largest-files section only.
- `types <path>` — extension breakdown (own recursive pass in
  `main.blood`; walker retains no per-extension data), human + `--json`.
- `--json` (scan/largest) emits the `faisladisk.export/1` envelope via
  `export.blood`; allocated bytes are 0 = unknown on Linux walk
  (never fabricated, FR-02). Percent is vs unique total.
- `--lang ur` renders summary/verdicts/notes in Roman Urdu via
  `i18n.blood`; help text remains English for now.
- Exit codes: 0 ok, 1 completed with skips, 2 bad args / root not
  accessible, 3 internal encoding failure.
- Read-only: symlinks/reparse leaves never followed, hardlinks deduped
  by file_id, unreadable entries skipped + counted.

## Verified 28 Dec 2026 (Sprint 2 integration)

`blood check` ok · `blood test` **38/38 pass** (all modules) ·
binary **420,128 bytes**.
Synthetic small tree (seed 42, `tests/gen_test_tree.py`): scan output
**parity-exact vs manifest** — 66 files / 65 unique / 23 dirs /
3 symlinks / apparent 39,951,479 B / unique 39,943,287 B, exit 0.
`--json` parse-back via Python `json.loads` ok (schema
`faisladisk.export/1`). `types` and `largest --lang ur` verified on
the same tree; missing path exits 2 with localised error.
Built binary `app/faisladisk` is a local artifact, not source.

## Blood notes (0.0.25)

- `std.os.args()` needs `{ std.sys.Env }` inside `provide { std.sys.Host }`;
  `main() -> u8` returns the exit status.
- Sibling `.blood` files sharing `namespace faisladisk` compose cleanly;
  no single-file fallback was needed.
- Ownership: values moved into structs from read params need `.clone()`;
  string slices escaping locals need `.clone()`.
