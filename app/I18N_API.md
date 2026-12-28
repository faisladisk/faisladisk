# FaislaDisk i18n API (Sprint 2, Lane 5)

Embedded EN + Roman Urdu strings for scan output. Source of truth remains
`locales/en.json` + `locales/ur-roman.json` (165 keys each); `app/i18n.blood`
embeds the subset scan output needs today. Strings are copied verbatim from
the JSON files — edit the JSON first, then regenerate/re-copy the subset.

## API (`app/i18n.blood`, namespace `faisladisk`)

```blood
pub fn t(lang: str, key: str) -> str
pub fn normalize_lang(lang: str) -> str   // "ur-roman" or "en"
pub fn embedded_keys() -> Vec<str>        // every embedded key, both languages
pub fn has_key(key: str) -> bool          // key is in the embedded subset
```

Sibling files in `app/` (same namespace) call them unqualified: `t(lang, "scan.done")`.

## Semantics

- `lang`: `"ur-roman"`, `"ur_roman"`, `"ur"`, `"urdu"`, `"roman-urdu"` → Roman Urdu.
  Anything else (including `"en"` and unknown values) → English. Never errors.
- Fallback chain: requested language → English → the key itself.
  A missing Urdu string falls back to English; an unknown key returns the key
  (bug-visible in output, never a crash, never an empty string).
- Placeholders (`{path}`, `{size}`, `{count}`, …) are **not** substituted by
  `t()` — callers replace them, same convention as the locale JSON files.
- Roman Urdu is proper Urdu in Roman script (aap-form), copied from
  `locales/ur-roman.json`; technical terms stay English as users speak them.

## Embedded subset

Scan-output keys only: app tagline/readonly note, `scan.*` summary lines,
table columns (`col.*`), `largest.*` totals, `verdict.*` labels, and the
`error.*` messages scan can hit. Exact count: see `embedded_keys()` /
lane report. Help text, doctor/bench/compare/export strings are not embedded yet.

## Deferred decision: full 165-key loading

Not done in Sprint 2. Options when help/doctor/bench land:

1. **Embed all 165** (generate `i18n.blood` from JSON at build/dev time):
   single portable exe, no runtime file dependency — preferred for the
   portable-ZIP product; cost is a bigger generated source file.
2. **Load JSON at runtime** from beside the exe: translators edit without
   recompiling, but a missing/moved `locales/` folder breaks the UI and
   needs a JSON parser + fallback path in the binary anyway.

Recommendation: option 1 with a generator script checked into the repo and a
CI parity check (embedded keys == JSON keys) once the full set is embedded.
Until then, parity is enforced only over the embedded subset by tests in
`i18n.blood` (every embedded key resolves non-empty in both languages).
