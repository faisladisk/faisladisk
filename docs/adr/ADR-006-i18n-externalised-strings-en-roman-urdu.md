# ADR-006: Externalised UI strings, English + Roman Urdu from day one

**Date:** 28 Dec 2026 · **Status:** Accepted

## Context

FaislaDisk's primary user is a Pakistani student/home user on a low-spec PC who fears
deleting the wrong thing. Verdict explanations only build trust if understood, so
English + Roman Urdu is a product feature, not localisation garnish (Spec §1.1).
Retrofitting i18n after strings are scattered through CLI/GUI/verdict code is the
classic expensive mistake; Blood has no mature i18n ecosystem to lean on.

## Decision

- **All user-facing strings are externalised** into locale files under `locales/`
  (`en`, `ur-roman`) keyed by stable IDs (e.g. `verdict.safe.cache_reason`,
  `scan.elevation.why`). Code — especially `src/core` — emits **keys + parameters**,
  never literal sentences. The verdict engine returns reason keys; presentation layers
  render them.
- **Roman Urdu means Roman script** (Latin alphabet, as Zefi writes), not Urdu script
  and never Hindi/Devanagari. Technical terms users already know in English (cache,
  driver, Recycle Bin) stay English inside Roman Urdu sentences.
- **Fallback chain:** missing key in `ur-roman` → English string → key ID visible in
  dev builds (never blank, never crash). Locale completeness is checked in CI: every
  key in `en` must exist in `ur-roman` or be explicitly allow-listed as pending.
- **Formatting is locale-aware at the edge:** sizes (KB/MB/GB), counts, and dates are
  formatted by presentation code from raw values in `core`; no pre-formatted strings
  cross module boundaries. Pluralisation handled per-locale in the string table.
- CLI `--lang en|ur-roman` from the first release; GUI (Phase 4) inherits the same
  tables. New strings land in both locales in the same commit (Definition of Done).

## Alternatives considered

- **English-only v1, Urdu later:** ships faster, but verdict trust for the primary
  user is the wedge; retrofit cost lands exactly when GUI work peaks.
- **Urdu script (Nastaliq) instead of Roman:** formally correct, but Zefi's audience
  reads/types Roman Urdu daily; Nastaliq rendering in CLI/terminal is poor. Roman first;
  Urdu script can be a third locale later using the same keys.
- **Hardcoded bilingual strings in code:** no files to manage, but unmaintainable,
  untestable for completeness, and blocks community translation.

## Consequences

- Slightly more ceremony per new string; CI key-parity check keeps locales honest.
- Verdict rules stay pure and language-free; adding a locale never touches `core`.
- Translation quality is reviewable as data: Roman Urdu strings can be corrected
  without recompiling logic, and native-speaker review is a file diff.
