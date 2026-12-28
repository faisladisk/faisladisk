# Spike: Core verdict engine in Blood

Sprint 1 Lane 3 — port of `src/core/verdict.py` (50 rules, first-match-wins)
to Blood 0.0.25. Standalone package; not yet wired into the app tree.

## Run

```sh
../../toolchain/blood-0.0.25/blood check
../../toolchain/blood-0.0.25/blood test
../../toolchain/blood-0.0.25/blood build -o faisla-core-demo && ./faisla-core-demo
```

## Result (28 Dec 2026)

- `blood check` ok; `blood test` **8/8 test blocks pass, 51 asserts**.
- Demo binary **184 KB**; prints verdicts for 7 sample paths + size formatting.
- **All 50 Python rules ported** (verified by rule-id diff vs `verdict.py`),
  plus the `unknown` → Review/low fallback. Rule order preserved.
- Canonicalisation: `\\?\`/`\\.\` prefix strip, `/`→`\`, ASCII case-fold,
  lexical `.`/`..` (never above drive), trailing dots/spaces per segment,
  duplicate separators. Bypass tests: mixed case, forward slashes,
  `..\..` escape, `Windows.`/`Windows ` trailing-char tricks.
- Anchoring preserved: `AppData\Local\Microsoft\Windows\Explorer\thumbcache`
  is Safe (thumbnail-icon-cache), not the Windows tree; `D:\backup\Windows`
  is Review, not Do-not-delete.
- `format_size`: binary KiB/MiB/GiB vs decimal KB/MB/GB, 1 decimal,
  integer-math rounding (no float formatting dependency).

## Deviations from the Python reference (deliberate / to reconcile)

1. **Reasons are rule-id keys, not prose** (ADR-006: core emits i18n keys,
   EN/Roman Urdu text lives in `locales/`). Python embeds both strings.
2. **ASCII-only case-fold** (26 `replace` calls; Blood std has no
   `to_lowercase`). Non-ASCII filename bytes pass through unchanged —
   correct for matching ASCII rule segments, but e.g. Turkish İ in a
   folder name won't fold. Acceptable; revisit if std grows case APIs.
3. **Sub-pattern trims** inside ported rules: NTFS metadata names 8 of 16
   (`$mft $logfile $bitmap $boot $badclus $secure $usnjrnl` + `$extend`),
   registry hives 4 of 7 (dropped `software/system/default` — too generic
   without the config-dir context check), archive extensions add `bz2`.
   Restore full sets when rule table becomes data-driven.
4. `age_days: i64 = -1` sentinel instead of `Option<f64>`; `is_dir` /
   `hardlink_count` fields dropped (no rule used them).
5. UNC paths: leading `\\` is not preserved in `canonicalise` output
   (segments only); matching still works since rules are segment-based.

## Blood notes for Sprint 1

- `$` in string literals must be escaped `$$` (interpolation).
- Read params moving into structs need `.clone()` (rule ids, paths).
- Test block names must not collide with function names.
- `str.split/replace/starts_with/ends_with/trim`, `Vec.pop() ?? ""`,
  stateful `loop (x: T = ..) { continue(..) / break v }` all work as documented.
