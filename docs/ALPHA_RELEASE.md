# FaislaDisk — Alpha Release Plan

**Date:** 29 Dec 2026 (Sprint 5). Companion: `ALPHA_CHECKLIST.md`
(Sprint 2 scorecard, now partly stale), `packaging/PACKAGING.md`,
`docs/OPEN_CORE.md`, `bench/BENCHMARK.md`.
**Rule: no public alpha before the parity gate passes. No "fastest"
claim anywhere until the benchmark protocol in `bench/BENCHMARK.md`
is satisfied on Zefi's N4200 — and even then the claim is scoped
("fastest on this PC, this drive, this mode"), never global.**

## 1. Where we actually are (proven only)

- Windows exe builds in CI (`windows-2022`, Blood 0.0.25 pinned,
  `BLOOD_CPU=x86-64`), runs on Zefi's Pentium N4200, hash-verified.
- `scan`/`largest`/`types`/`doctor`/`bench`, EN + Roman Urdu,
  verdicts, JSON export, progress, parallel walk: live.
- N4200 receipt: Downloads 33,229 items, bench median 20.839 s
  (1,594 items/s), skipped 0. Baseline, not a claim.
- **Not yet:** allocated sizes on Windows (FFI enumeration parser
  proven 10/10 on Linux; app merge needs Windows-only build path —
  Sprint 5), MFT fast scan, GUI, parity vs WizTree/WinDirStat,
  code signing, winget, domain/handles.

## 2. Parity gate (publish blocker)

Run on Zefi's N4200, same drive/folder, same admin mode, cold and
warm separated, warm median of 5 interleaved runs
(`bench/BENCHMARK.md`):

- [ ] Item count within 0.1% of WinDirStat and WizTree
- [ ] Allocated bytes within 0.05%; every difference categorised
      (hardlinks, reparse, cloud placeholders, ADS, resident files)
- [ ] Top-20 folders match apart from near-ties
- [ ] Junctions/cloud placeholders never followed or opened
- [ ] Receipts committed to `bench/` including losses
- [ ] Peak RAM recorded; read-only/no-network observed, not assumed

Fail = fix or publish the gap honestly in release notes; the alpha
does not ship with silent wrong totals.

## 3. Portable ZIP

- `FaislaDisk-<version>-windows-x64.zip`: exe + LICENSE + README
  (EN + Roman Urdu quick start, SmartScreen note) + `SHA256SUMS.txt`.
- Built only by CI from a tagged commit; `release.yml` still needs
  uploading via GitHub web editor (Muse GitHub App cannot write
  workflow files) — paste carefully, merged-line risk on phone.
- Draft GitHub release first; Zefi publishes manually. Version
  `v0.1.0-alpha`, prerelease flag on.
- Verify-before-run instructions in notes: `Get-FileHash` vs
  SHA256SUMS, SmartScreen "More info → Run anyway", never disable
  Defender/UAC/SmartScreen.

## 4. Signing

- Alpha ships **unsigned** with the hash + SmartScreen guidance
  above. No packing/obfuscation (AV false-positive hygiene).
- Next: SignPath Foundation free OSS signing — needs public repo
  (done), public releases, and their approval; apply after first
  alpha, before any wider announcement.
- Paid cert / Microsoft Store signing is a Pro-era decision
  (`OPEN_CORE.md`), not an alpha blocker.

## 5. winget

- ID `Zefi.FaislaDisk`, moniker `faisladisk`; template in
  `packaging/winget-manifest-template.yaml`.
- Submit only after: signed or at least stable unsigned release URL,
  parity gate passed, `winget search FaislaDisk` re-checked live.
- Publisher string final before first submission; manifests point at
  the GitHub release ZIP with its SHA-256.

## 6. Pre-announcement checklist

- [ ] Parity gate (§2) passed, receipts committed
- [ ] README truth pass: status, install, honest limits, no speed
      claim, allocated labelled by source
- [ ] Claim domain (faisladisk.com first) + @faisladisk handles
      (X, YouTube, then TikTok/Instagram) — or explicitly defer
- [ ] TRADEMARK.md current; always full "FaislaDisk", never bare
      "Faisla"
- [ ] Issue templates + SECURITY note (read-only, no telemetry,
      report wrong verdicts with path pattern, no personal paths)
- [ ] Zefi sign-off on announcement text below

## 7. Announcement draft — English

> **FaislaDisk v0.1.0-alpha** — a free, open-source (MIT) Windows
> storage analyser built for low-spec PCs, in the Blood language.
> It scans a drive or folder and tells you, in plain English or
> Roman Urdu, whether each large file is **Safe** to delete,
> **Review** first, or **Do not delete** — and why.
>
> Alpha honesty: CLI only (GUI later), folder-walk scan (MFT fast
> scan in progress), unsigned build — verify the SHA-256 before
> running. Read-only: it never deletes or changes anything, no
> telemetry, no account. Benchmarks and parity receipts are in the
> repo, including where we are slower.
>
> github.com/faisladisk/faisladisk

## 8. Announcement draft — Roman Urdu

> **FaislaDisk v0.1.0-alpha** aa gaya hai — kam-spec PC ke liye bana
> free, open-source (MIT) Windows storage analyser, Blood language
> mein. Drive ya folder scan karke har bari file ka faisla deta hai:
> **Mehfooz** (delete kar sakte hain), **Jaanch lein** (pehle
> dekhein), ya **Delete na karein** — wajah ke saath, English ya
> Roman Urdu mein.
>
> Alpha ki sachai: abhi sirf CLI hai (GUI baad mein), scan folder
> walk se hota hai (MFT fast scan par kaam jaari hai), build
> unsigned hai — chalane se pehle SHA-256 verify karein. Sirf scan
> hota hai, kuch delete ya tabdeel nahi hota; koi telemetry nahi,
> koi account nahi. Benchmark aur parity receipts repo mein hain,
> jahan hum slow hain wo bhi likha hai.
>
> github.com/faisladisk/faisladisk

## 9. What we never claim

- "Fastest" (until §2 + benchmark protocol, scoped to that PC/drive)
- Safety absolutes ("100% safe to delete") — verdicts advise, the
  user decides; read-only alpha deletes nothing
- Launch dates, Pro features/pricing, GUI date
- Allocated accuracy before FFI parity vs fsutil/WizTree
