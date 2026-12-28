# FaislaDisk app — Core API (Sprint 2, Lane 2)

Module: `app/core.blood`, namespace `faisladisk` (same package/namespace as
`app/main.blood`; sibling files call these by short name, no import needed).

## Types

```blood
pub struct CoreVerdict {
    verdict: str,     // "safe" | "review" | "do_not_delete"  (stable enum strings,
                      //  matches locales keys verdict.safe / verdict.review /
                      //  verdict.do_not_delete and export schema)
    rule: str,        // rule id, e.g. "winsxs", "user-temp", "unknown"
                      //  (i18n reason key per ADR-006; prose in locales/*.json)
    confidence: str,  // "high" | "medium" | "low"
}
```

## Functions

```blood
// Main entry. age_days: -1 = unknown age. is_dir accepted for the scanner
// contract; current 50 rules are path/age based (order preserved from
// spikes/core, first match wins, unknown => review/low, never safe).
pub fn verdict_for(path: str, is_dir: bool, age_days: i64) -> CoreVerdict

// Same, with scanner flags (cloud placeholder / reparse point => review).
pub fn verdict_for_flags(path: str, is_dir: bool, age_days: i64,
                         is_reparse: bool, is_cloud: bool) -> CoreVerdict

// Phase-5 delete gate: true iff verdict is do_not_delete.
pub fn is_blocklisted(path: str) -> bool

// Binary units, 1 decimal: 1536 -> "1.5 KiB", 1073741824 -> "1.0 GiB".
pub fn format_size(bytes: u64) -> str
// Decimal units: 1000000000 -> "1.0 GB".
pub fn format_size_decimal(bytes: u64) -> str

// Canonical lower-case backslash path (bypass-resistant), for display/debug.
pub fn canonicalise_path(path: str) -> str
```

## Example (Lane 4 scan output)

```blood
let v = verdict_for(path.clone(), is_dir, age_days)
// v.verdict == "do_not_delete", v.rule == "winsxs", v.confidence == "high"
let label = format_size(size_bytes)   // "1.5 KiB"
```

Notes: pure functions, no I/O, no effects needed. Path may use `/` or `\`,
mixed case, `\\?\` prefix, `..` segments, trailing dots/spaces — all
canonicalised before matching; protected trees are anchored at drive root
(`AppData\...\Microsoft\Windows` is NOT the Windows tree).
