# FaislaDisk CLI Specification

**Sprint 0 · Lane 6 (CLI UX + i18n) · 28 Dec 2026**
Binary: `faisladisk` (canonical; `faisla` may ship as an alias, never the public brand).
Source: product spec §4.2, renamed DiskBlood → FaislaDisk. Strings: `locales/en.json`,
`locales/ur-roman.json` (165 keys each, identical key sets — see §9).

Design rules, non-negotiable:

1. **Read-only.** No command deletes, moves, or modifies anything (Phase 1–4).
   The footer of every human-readable report says so (`app.readonly_note`).
2. **stdout is data, stderr is chatter.** Progress, warnings, and the fallback
   notice go to stderr; results go to stdout. `--json` stdout is pure JSON.
3. **Verdict is never colour-only.** Every verdict prints as icon + text
   (`✓ Safe`, `? Review`, `✕ Do not delete`) so it survives piping, colour-blindness,
   and screenshots. Colour is decoration only; `NO_COLOR` and non-TTY disable it.
4. **Allocated size is the headline** (what deleting would actually free);
   logical size is available via `--logical` / `--bytes` and always in JSON/CSV.
5. **Honest incompleteness.** Skipped items, unaccounted space, and fallback mode
   are printed, never hidden. Exit code 1 signals "incomplete" to scripts.

---

## 1. Command grammar

```text
faisladisk <command> [args] [options]
faisladisk --help | --version            # also: help, version, -h, -V
faisladisk <command> --help
```

### 1.1 Commands

```text
faisladisk scan    <path> [--fast|--standard] [--depth N=2] [--top N=30]
                          [--min-size SIZE] [--exclude GLOB]...
faisladisk largest <path> [--top N=50] [--ext mp4,mkv,iso]
                          [--older-than DUR] [--min-size SIZE] [--exclude GLOB]...
faisladisk types   <path> [--top N=20] [--exclude GLOB]...
faisladisk search  <path> <pattern> [--min-size SIZE] [--older-than DUR]
                          [--top N=100] [--exclude GLOB]...
faisladisk export  <path> --output FILE [--format json|csv]
                          [--view folders|largest|types] [--top N]
faisladisk compare <old.json> <new.json> [--top N=30]
faisladisk doctor
faisladisk bench   <path> [--runs N=5] [--fast|--standard]
```

`<path>` is a drive root (`C:\`), a folder (`C:\Users\Zefi\Downloads`), or `.`/`..`
relative paths. A bare drive letter (`C:`) is accepted and normalised to `C:\`.
Omitting `<path>` is a usage error (exit 2) — never silently scan the cwd, because
a user in `C:\Windows\System32` would get a confusing, scary report. Exception:
`doctor` takes no path.

`export` is `scan`/`largest`/`types` with a file sink; `--json`/`--csv` on those
commands are shorthand for the same thing (§5). `compare` reads two JSON exports
(schema §5.1), never live-scans.

### 1.2 Global options (valid on every command)

| Option | Meaning |
|---|---|
| `--lang en\|ur-roman` | UI language. Default: `FAISLADISK_LANG` env, else Windows UI language (`ur*` → `ur-roman`), else `en`. |
| `--json` | JSON to stdout; progress suppressed entirely. |
| `--csv FILE` | CSV to FILE; human summary still prints unless `--quiet`. |
| `--bytes` | Exact byte counts instead of human units (human output only; JSON/CSV always exact). |
| `--allocated` / `--logical` | Ranking metric. Default allocated. Last one wins. |
| `--quiet` / `-q` | No progress, no hints; results only. Errors still print. |
| `--no-color` | Disable colour. `NO_COLOR` env and non-TTY stdout also disable. |
| `--top N` | Max rows (1–100000). Truncation is announced (`misc.and_more`). |
| `--exclude GLOB` | Repeatable. Case-insensitive, `*`/`?` wildcards, matched against full path. Excluded bytes are reported in the summary, not silently dropped. |
| `--min-size SIZE` | `500KB`, `100MB`, `1GB`, `2TB`, or bare bytes. 1024-based (1 KB = 1024 B), matching Explorer. |
| `--older-than DUR` | `90d`, `6mo`, `1y` — last-modified older than this. |
| `--help`/`-h`, `--version`/`-V` | Help/version; exit 0. |

Parsing rules: `--opt=value` and `--opt value` both accepted; short flags may not
be bundled (only `-h -V -q` exist); `--` ends option parsing (for paths starting
with `-`); unknown option → exit 2 with `error.bad_args` naming the option and the
help command. Option values are validated before any scanning starts, so a typo
never costs a 40-second scan.

### 1.3 Scan-mode selection

| Request | Condition | Behaviour |
|---|---|---|
| (none) | NTFS + admin | Fast scan (MFT) |
| (none) | otherwise | Standard scan (walk), labelled as such |
| `--fast` | NTFS + admin | Fast scan |
| `--fast` | not admin | **Fallback to Standard** + stderr notice `error.fast_needs_admin`. Not an error; exit code unaffected. Never prompt for elevation from the CLI, never suggest disabling UAC. |
| `--fast` | non-NTFS | Fallback + `error.fast_not_ntfs` naming the filesystem. |
| `--standard` | any | Walk, even if admin. Used for parity benchmarking. |

The mode actually used is always printed in the summary line (`scan.done`) and in
JSON (`scan.mode`, `scan.engine`, `scan.elevated`).

---

## 2. Exit codes

| Code | Meaning | Examples |
|---|---|---|
| 0 | Success, complete results | Normal scan; `--help`; fallback Standard scan that completed |
| 1 | Completed but **incomplete** | Items skipped (access denied), drive partially unreadable, Ctrl+C partial results, unaccounted space > 5% of used |
| 2 | Bad arguments / cannot start | Unknown command/option, invalid value, path not found, not a folder, export file unwritable, compare schema mismatch |
| 3 | Internal error | Bug; `error.internal` printed, no files changed, doctor output requested |

Scripts can therefore do: `faisladisk scan C:\ --json > out.json || [ $? -eq 1 ]`.
Ctrl+C: first press stops scanning and prints partial results (exit 1,
`error.cancelled`); second press exits immediately (130, shell convention).

---

## 3. Human output mockups

Sizes: one decimal, 1024-based (`68.4 GB`); percentages of used space for drives,
of scanned total for folders. Item counts use thousands separators. Paths are
never truncated from the left (the leaf name matters); if a row exceeds terminal
width, the reason column wraps, the path does not. Minimum supported width 80.

### 3.1 `scan` — English

```text
C:\  238.5 GB total · 231.2 GB used · 7.3 GB free
Scanned 412,806 items in 3.42s (Fast scan · MFT · admin)

Largest folders
  SIZE     %    ITEMS   PATH
  68.4 GB  30%  96,210  C:\Users\Zefi
  41.9 GB  18%  88,540  C:\Windows            ✕ Do not delete — Windows system folder…
  18.2 GB   8%   1,204  C:\Users\Zefi\Downloads  ? Review — 6.1 GB untouched >1y
   9.7 GB   4%  12,408  C:\Program Files      ? Review — uninstall, don't delete
   4.1 GB   2%   3,902  C:\Users\Zefi\AppData\Local\Temp  ✓ Safe — cache/temp

Unaccounted space: 12.6 GB (5%) — system files, other users, or metadata not visible in this mode.
Skipped 214 items (access denied or unreadable). Totals may be incomplete.
Read-only scan. Nothing was deleted or changed.
Run 'faisladisk largest C:\' to see the largest files with verdicts.
```

### 3.2 `scan` — Roman Urdu (`--lang ur-roman`)

```text
C:\  kul 238.5 GB · istemal 231.2 GB · khali 7.3 GB
412,806 cheezein 3.42 second mein scan huin (Tez scan · MFT · admin)

Sab se bare folders
  SIZE     %    CHEEZEIN  PATH
  68.4 GB  30%  96,210    C:\Users\Zefi
  41.9 GB  18%  88,540    C:\Windows            ✕ Delete na karein — Windows ki system…
  18.2 GB   8%   1,204    C:\Users\Zefi\Downloads  ? Jaanch lein — 6.1 GB saal bhar se…
   4.1 GB   2%   3,902    C:\Users\Zefi\AppData\Local\Temp  ✓ Mehfooz — cache/temp

Na-maloom jagah: 12.6 GB (5%) — system files, doosre users, ya is mode mein nazar na aane wala data.
214 cheezein chhor di gayin (ijazat nahi mili ya parhi nahi ja sakin). Kul jama adhoora ho sakta hai.
Sirf scan hua hai. Kuch delete ya tabdeel nahi hua.
```

Headers, verdicts, reasons, and notices come from the locale files; paths, sizes,
and numbers are locale-independent (digits stay Western Arabic in both languages —
Roman Urdu users read `412,806` natively; no digit shaping).

### 3.3 `largest` — verdict column

```text
Largest files in C:\Users\Zefi
  SIZE     MODIFIED     VERDICT         PATH
  14.2 GB  8 months ago ? Review        C:\Users\Zefi\Videos\match-recording.mp4
   6.8 GB  1 years ago  ✓ Safe          C:\Users\Zefi\Downloads\ubuntu-24.04.iso
   4.0 GB  today        ✕ Do not delete C:\pagefile.sys
   2.3 GB  2 years ago  ✓ Safe          C:\Users\Zefi\Downloads\setup-old.exe

Safe to delete (your call): 9.1 GB across 2 files.
Review first: 14.2 GB across 1 files.
Do not delete: 4.0 GB across 1 files.
```

Full reason text per file is in `--json` and in `search` output; the table shows
verdict only, to keep one row per file at 80 columns. A `--reasons` flag (Phase 2)
adds the wrapped reason column. Roman Urdu verdicts: `✓ Mehfooz`, `? Jaanch lein`,
`✕ Delete na karein`; totals use `largest.safe_total` etc.

### 3.4 `types`

```text
Space by file type in C:\Users\Zefi
  TYPE                    SIZE     %    FILES
  Video (.mp4 .mkv .avi)  52.1 GB  41%    312
  Archives (zip/rar/iso)  21.4 GB  17%    148
  Images                  12.9 GB  10%  9,204
  Documents                3.2 GB   3%  4,811
  Cache & temp             2.8 GB   2% 18,442
  Other                   34.0 GB  27% 63,310
```

Categories are fixed (`cat.*` keys); extension→category mapping lives in core, not
in locale files. `--top` limits extension rows inside the JSON view; human view
always shows all six categories + Other.

### 3.5 `doctor` / `bench` (shape only)

```text
FaislaDisk doctor — this PC
CPU: Intel Pentium N4200 (AVX2: no)
Admin rights: no — Standard scan will be used (Fast scan needs admin)
C:\: NTFS, 7.3 GB free of 238.5 GB

Benchmark: C:\ (5 runs, Standard scan)
Median 8.41s · 412,806 items · 49,085 items/s · peak RAM 96 MB
Cold (first) run: 21.7s. Warm runs use the Windows cache and are faster.
```

---

## 4. Progress display (slow-PC rules)

The reference machine is a Pentium N4200 with Intel HD graphics; progress UI must
never compete with the scan for CPU.

1. Progress goes to **stderr**, one line, carriage-return overwritten:
   `Scanning… 128,440 items · 96.2 GB · 41,200/s` (`progress.scanning`).
2. **Update at most 4×/second** (every 250 ms), and only if counters changed.
   On detected low-spec (≤4 cores or `doctor` class), **2×/second**.
   Rationale: console writes + formatting on N4200 measurably slow a walk scan.
3. No spinner animation frames between updates; no percentage bar (total item
   count is unknown until the walk ends — a fake % would lie). Elapsed time
   (`progress.elapsed`) may append after 10 s. ETA is shown only in MFT mode,
   where record count is known up front; otherwise `progress.eta_unknown` once,
   not repeatedly.
4. Current-folder line (`progress.current_folder`) only in `--verbose`-style
   debugging later; default off — path formatting per directory is the expensive part.
5. Progress is **suppressed** when: stderr is not a TTY, `--quiet`, `--json`,
   or `TERM=dumb`. The final summary always prints (unless `--quiet`).
6. After 30 s, print `progress.press_ctrl_c` once. On slow PCs also print
   `progress.slow_pc_note` once at start, so throttled updates don't look frozen.
7. On completion the progress line is cleared and replaced by the summary;
   in captured logs (non-TTY) no progress lines appear at all.

---

## 5. Machine-readable output

### 5.1 JSON schema (versioned)

Top-level envelope, identical for scan/largest/types/search/export:

```json
{
  "schema": "faisladisk.export/1",
  "tool": { "name": "FaislaDisk", "version": "0.1.0" },
  "generated_at": "2026-12-28T22:30:00+05:00",
  "scan": {
    "root": "C:\\",
    "mode": "fast",
    "engine": "mft",
    "elevated": true,
    "filesystem": "NTFS",
    "started_at": "2026-12-28T22:29:56+05:00",
    "duration_ms": 3420,
    "items_scanned": 412806,
    "items_skipped": 214,
    "complete": false,
    "drive": { "total_bytes": 256060514304, "used_bytes": 248302632960, "free_bytes": 7757881344 },
    "unaccounted_bytes": 13529146982,
    "excluded_bytes": 0,
    "hardlink_duplicates": 1180,
    "reparse_leaves": 342,
    "cloud_placeholders": 57
  },
  "view": "folders",
  "rows": [
    {
      "path": "C:\\Windows",
      "kind": "folder",
      "allocated_bytes": 44979724288 ,
      "logical_bytes": 46170898432 ,
      "percent_of_used": 18.1,
      "items": 88540,
      "modified_at": "2026-12-20T09:14:00+05:00",
      "verdict": "do_not_delete",
      "verdict_reason_key": "reason.windows_system",
      "verdict_reason": "Windows system file/folder. …"
    }
  ],
  "totals_by_verdict": {
    "safe":          { "files": 2, "allocated_bytes": 9771050598 },
    "review":        { "files": 1, "allocated_bytes": 15247133900 },
    "do_not_delete": { "files": 1, "allocated_bytes": 4294967296 }
  }
}
```

Field rules:

- `schema` is `faisladisk.export/<major>`; **major bumps only on breaking change**
  (field removed/renamed/type changed). Adding optional fields is minor and does
  not bump. `compare` refuses mismatched majors (`error.compare_schema`).
- All sizes are integer bytes (`*_bytes`, u64). Percentages are numbers with one
  decimal. Timestamps ISO 8601 with offset. Paths are absolute, backslash form,
  JSON-escaped. `kind`: `folder|file|reparse|cloud_placeholder`.
- `verdict`: `safe|review|do_not_delete|unknown` — stable English enum in every
  locale (scripts must not break when `--lang` changes). `verdict_reason` is
  localised prose; `verdict_reason_key` is the stable locale key.
- `types` view rows: `{category, extensions[], files, allocated_bytes, logical_bytes, percent_of_used}`.
- `complete:false` + exit 1 whenever items were skipped or Ctrl+C partial.
- Unknown fields must be ignored by consumers (forward compatibility).

### 5.2 CSV schema

One header row, UTF-8 with BOM (Excel on Windows), CRLF, RFC 4180 quoting.
Columns, fixed order, never localised:

```text
path,kind,allocated_bytes,logical_bytes,percent_of_used,items,modified_at,verdict,verdict_reason_key
```

`types` view: `category,extensions,files,allocated_bytes,logical_bytes,percent_of_used`
(extensions `;`-joined). Verdict enum as in JSON. Export prints
`export.done` + `export.privacy_warning` to stderr — file names are private data.

---

## 6. Error message catalogue

All errors: stderr, localised, first line = what happened, following lines = what
to do next. No stack traces, no raw Win32 codes in the headline (detail in
parentheses where useful). Keys in locale files:

| Situation | Key | Exit |
|---|---|---|
| Path does not exist | `error.path_not_found` (suggests `C:\`) | 2 |
| Path is a file | `error.not_a_directory` | 2 |
| Access denied (per-item, scan continues) | counted; summary `scan.skipped`; `error.access_denied` only if root itself denied | 1 (root: 2) |
| `--fast` without admin | `error.fast_needs_admin` → Standard fallback | 0/1 per scan |
| `--fast` on FAT32/exFAT/ReFS | `error.fast_not_ntfs` → Standard fallback | 0/1 per scan |
| Unknown option/command | `error.bad_args` / `error.unknown_command` | 2 |
| Bad/missing option value | `error.bad_value` / `error.missing_value` | 2 |
| Drive disconnected / BitLocker locked | `error.drive_not_ready` | 2 |
| Export path unwritable | `error.export_failed` | 2 |
| Compare schema mismatch | `error.compare_schema` | 2 |
| Ctrl+C partial | `error.cancelled` + partial summary | 1 |
| Internal bug | `error.internal` (requests doctor output) | 3 |

Never printed, ever: suggestions to disable UAC/SmartScreen/Defender; "clean now"
upsells; permanent-delete instructions.

---

## 7. Verdict presentation

| Enum | EN | Roman Urdu | Icon | Colour (TTY only) |
|---|---|---|---|---|
| `safe` | Safe | Mehfooz | ✓ | green |
| `review` | Review | Jaanch lein | ? | yellow |
| `do_not_delete` | Do not delete | Delete na karein | ✕ | red |
| `unknown` | Unknown | Na-maloom | · | none |

Reasons are the `reason.*` keys (19 at Sprint 0): windows_system, winsxs,
pagefile, hiberfil, program_files, appdata, cache, temp_old, download_installer,
old_download, user_media, user_document, recycle_bin, system_volume_info,
other_user, cloud_placeholder, large_old, duplicate_candidate, unknown.
Reason prose must always answer two questions: *what is it* and *what happens /
what to do instead*. New reasons require both locale strings in the same commit
(key-parity check, §9, enforces this).

---

## 8. i18n rules

- Locale files are flat JSON objects, `dot.case` keys, `{placeholder}` interpolation.
  Placeholders must match exactly across locales for the same key.
- Roman Urdu = proper Urdu in Roman script (aap-form, standard spellings:
  *mehfooz, jaanch, khali, wajah*), **not** Punjabi/Mirpuri forms. Technical terms
  (scan, file, folder, admin, cache, download) stay English, as users speak them.
- Missing key at runtime → fall back to English string, never print the raw key.
  Missing placeholder value → leave `{placeholder}` visible (bug-visible, not silent).
- Numbers/dates: Western digits both locales; thousands separator `,`; relative
  times via `time.*` keys. No plural-rule engine in v1 — strings are worded to
  work for 1 and many ("1 files" is avoided in prose by using counts in totals
  lines only where the mockup grammar tolerates it; revisit if users complain).

## 9. Validation (Sprint 0, done)

```text
python3: json.load both files → parse OK
key sets identical (en == ur-roman), 165 keys each
placeholder sets identical per key
no empty values
```

Re-run on every locale change; CI (Lane 8) should wire this as a check.
