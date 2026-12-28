# doctor + bench spike (Sprint 3 lane 6)

Standalone Blood package proving `faisladisk doctor` and
`faisladisk bench <path> [--runs N]` (CLI_SPEC §3.5) with std only.
No app/ edits. Binary not committed (build: `blood build --release -o doctor-bin`).

## Verified (Blood 0.0.25, Linux VM, 2026-12-29)

- `blood check` ok, `blood test` 1/1 (median), release build ok.
- `doctor`: OS/arch via `std.os.target()` / `std.os.host_cpu()`; CPU model +
  AVX2 from `/proc/cpuinfo` on Linux (AMD EPYC, AVX2 yes on VM);
  `std.cpu.has_avx512_*` probes work (all false on VM).
- `bench ../../app --runs 5`: runs_ms=[5,0,0,0,0], items=12 — ms resolution
  too coarse for tiny trees. `bench ../.. --runs 3`: [25,4,3] median 4 ms,
  555 items, 138,750 items/s. Cold first run visible (25 vs 3-4 ms).
- Bad path: exit 2. `--runs` clamped 1..21, default 5.

## std API findings (std.sig v0.0.25)

| Need | std API | Verdict |
|---|---|---|
| OS / arch | `std.os.target()`, `std.os.host_cpu()` | ✅ |
| AVX2 detect | only `std.cpu.has_avx512_v4/vnni/vbmi2/bitalg` | ❌ no has_avx2 |
| CPU model | none (Linux: /proc/cpuinfo; Windows: PROCESSOR_IDENTIFIER env) | ⚠️ workaround |
| CPU count | `std.os.cpu_count()` needs Libc; NUMBER_OF_PROCESSORS env on Windows | ⚠️ untested on Windows |
| Admin check | none | ❌ FFI: shell32 IsUserAnAdmin |
| Drive type / NTFS / free | none (no statvfs) | ❌ FFI: GetDriveTypeW, GetVolumeInformationW, GetDiskFreeSpaceExW |
| Env vars | `std.os.env()` needs Env, fails NotFound | ✅ |
| Timing | `std.time.Timer` needs Clock, `elapsed_ms` + `elapsed_ns` | ✅ use elapsed_ns in app bench (ms too coarse on small trees) |

## Integration plan (app/, later lane)

1. Add `app/doctor.blood` (sibling module): `doctor_report(lang) -> str`,
   `bench_run(path, runs, lang) -> (str, u8)` reusing `walk_scan` instead of
   the spike's count-only walk, so bench measures the real engine and
   reports items/files/bytes from WalkSummary.
2. main.blood: accept `doctor` (no path) and `bench <path> [--runs N]`
   actions; exit codes per spec (0 ok, 2 bad path/args).
3. i18n keys: doctor.* / bench.* in locales + embedded subset (EN + Roman Urdu).
4. Windows FFI (src/ffi, Sprint 3+): IsUserAnAdmin, IsProcessorFeaturePresent
   (PF_AVX2_INSTRUCTIONS_AVAILABLE=40), GetDriveTypeW/GetVolumeInformationW/
   GetDiskFreeSpaceExW — doctor then prints admin yes/no, AVX2 yes/no,
   `C:\: NTFS, X free of Y` exactly as CLI_SPEC §3.5 mockup. Until FFI lands,
   doctor prints "unknown" lines honestly, never guesses.
5. Bench honesty rules (BENCHMARK.md): label first run cold, median of warm
   runs, never compare across modes; `--fast|--standard` flags arrive with
   MFT engine.
