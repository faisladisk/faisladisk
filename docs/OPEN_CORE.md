# FaislaDisk — Open-Core Strategy

Status: **strategy note, not a public promise.** Written Sprint 4
(2026-12-29) after Zefi's decision: FaislaDisk will not stay personal-only;
if it turns out good it may be open-sourced (already public) and **maybe
paid**. This document records the intended free/paid boundary so build
decisions (especially GUI, Phase 4, and Cleanup, Phase 5) do not paint
the project into a corner. Nothing here is announced to users until Zefi
says so explicitly.

## 1. The model in one paragraph

**Open core.** The scan engine and CLI are free and MIT-licensed, forever,
in the public repo `faisladisk/faisladisk`. A future **FaislaDisk Pro**
edition — new code, not yet written — may be sold: the GUI, the Cleanup
Basket, snapshot compare, and similar convenience/safety-workflow
features, plus a commercial-use licence and support. Free builds trust,
stars, and users; Pro is where money could come from. This mirrors the
category (WizTree: free personal / paid commercial; TreeSize: free /
paid), but FaislaDisk's free tier is genuinely open source, which neither
of those is.

## 2. Free vs Pro boundary (intended)

### Free — MIT, public repo, no account, no telemetry (unchanged)

- CLI: `scan`, `largest`, `types`, `search`, `export`, `doctor`, `bench`
- Parallel folder-walk engine; MFT fast scan when it lands (the engine is
  the product's credibility — crippling it for upsell would kill trust)
- Safety verdicts (Safe / Review / Do not delete) with reasons, EN +
  Roman Urdu
- JSON/CSV export (`faisladisk.export/1`)
- Portable ZIP releases with SHA-256; winget/Scoop/Chocolatey packaging
- Bug fixes and correctness work, always

### Pro — paid, new code, closed or source-available (decision later)

- **GUI** (Phase 4): treemap + folder tree + inspector, verdict colours,
  WizTree/MangoDisk-class UX. The GUI is the single most sellable surface.
- **Cleanup Basket** (Phase 5): reviewed deletion workflow, Recycle Bin
  only, protected-path blocklist, dry-run + audit log. Safety-critical;
  selling it funds the care it needs. (Whether cleanup belongs in Pro or
  free is an explicit open question — see §7.)
- **Snapshot compare**: scan today vs last month, "what grew?"
- **Duplicate finder**, age/size rule builder, scheduled scans/reports
- **Commercial-use licence + priority support** for offices/IT shops
- Signed installer, auto-update (Pro only; the free scanner keeps its
  no-network rule — update checks would live in the Pro shell, never in
  the scan engine)

### Boundary rules

1. **Nothing already public ever moves behind a paywall.** MIT code
   already published stays free for everyone, including forks. Pro is
   *new* code only.
2. **No artificial crippling.** No file-count caps, no nag screens, no
   "results blurred until you pay" in the free tier. The free CLI must
   stay a complete, respectable tool on its own.
3. **Verdicts stay free.** The safety judgement is the brand; charging
   for "is this safe to delete?" would contradict the positioning.
4. **No telemetry in either tier** without a new explicit decision.
   Licence validation, if Pro ever needs it, must work offline
   (signed licence key), not phone-home.

## 3. Licence reality (read before promising anything)

- The repo is **MIT** (`LICENSE`). Everything already pushed — engine,
  CLI, verdicts, MFT parser prototype, docs — is irrevocably free for
  anyone to use, modify, sell, and fork. That cannot be undone and
  should not be regretted: it is the trust engine.
- Therefore Pro cannot be "the same app with a licence key". It must be
  **separately developed code** (GUI/Pro features) that Zefi chooses not
  to publish, or publishes under different terms. Keep Pro code in a
  **separate private repo** from day one; never commit it to the public
  repo "temporarily".
- **Dual licensing** (MIT free + paid commercial licence for the same
  code) is only possible for code Zefi solely owns. See §5 — outside
  contributions complicate this fast.
- Blood itself is MIT; no licence conflict with selling a Blood-built
  binary. WinDirStat is GPL — the clean-room rule in `CONTRIBUTING.md`
  is also a commercial-protection rule: GPL contamination would force
  source disclosure of anything derived. Keep it absolute.

## 4. Trademark is the moat

- MIT licenses code, **not the name**. `TRADEMARK.md` already states:
  forks must rebrand; always full "FaislaDisk", never bare "Faisla"
  (crowded: faisla.ai etc.); CLI binary `faisladisk`; winget ID
  `Zefi.FaislaDisk`.
- Anyone may legally sell a fork of the free engine — but not *as
  FaislaDisk*. The name, logo, GitHub org, and (later) domain/handles
  are the defensible assets. Claim order when Zefi decides: domain
  `faisladisk.com` first (looked unregistered 2026-12-28, confirm at
  registrar), then X/YouTube handles. No purchase without explicit
  go-ahead.
- Cheap formal step later: IPO-Pakistan trademark search (Form TM-55,
  classes 9 + 42) before any paid launch. Not legal advice; registers
  (USPTO/EUIPO/IPO-Pakistan) are unverified as of 2026-12-28.

## 5. Contributions & CLA caution

- Today: solo project, AI-assisted lanes, no outside contributors. That
  is the cleanest possible position for future dual licensing / Pro.
- **Before accepting the first outside PR of substance**, decide:
  - **CLA (Contributor Licence Agreement):** contributor grants Zefi the
    right to relicense their contribution (needed if contributed code
    might ever ship in Pro or under a commercial licence). Standard
    practice (e.g. Apache-style ICLA or a lightweight CLA bot).
  - **Or DCO only** (Developer Certificate of Origin sign-off): simpler,
    friendlier, but contributions stay MIT-only forever — fine if Pro is
    strictly separate code and never absorbs community PRs.
- Practical rule until decided: accept typo/docs/small-fix PRs freely;
  for feature-sized PRs, ask first and record the contributor's licence
  grant in the PR thread. Never silently merge substantial code into
  anything Pro-adjacent.
- AI-generated code in this repo: Zefi directs and owns the output as
  project author; keep commit authorship accurate (already done).

## 6. Pricing & channels (when/if Pro exists — not now)

- **Shape:** one-time purchase, not subscription, fits the category and
  the audience (students, home users, low-spec PCs). Indicative band to
  validate later: **USD 9–19 personal / USD 29–49 commercial**, with a
  generous free tier making the price feel like support + GUI, not a
  ransom. Pakistan pricing (PKR, Easypaisa/JazzCash via local channel)
  deserves a deliberate decision — global USD pricing excludes the home
  audience that Roman Urdu UI serves.
- **Channels:**
  - **Gumroad** — fastest to first sale, handles global payments/tax as
    merchant of record; Zefi already has a Gumroad store (ClientFlow HQ,
    currently unpublished drafts). Fees are the trade-off.
  - **Microsoft Store** — trust + SmartScreen relief + discoverability;
    slower review, revenue share, packaging requirements. Good second
    channel once the GUI is stable.
  - **Direct (own site + payment processor)** — best margin, most
    compliance burden (tax, refunds, chargebacks). Later, if ever.
  - Free tier distribution stays GitHub Releases + winget.
- **Code signing** matters commercially: unsigned exe → SmartScreen
  warnings kill conversion. SignPath Foundation (free for OSS) can sign
  the free build; Pro may need a paid OV/EV certificate or Store
  distribution. Budget for this before launch, not after.
- **Refunds/support:** publish a simple policy (e.g. 30-day refund,
  email support, no SLA on personal tier) before the first sale.

## 7. Open questions for Zefi (decide before Phase 4 GUI build)

1. GUI: Pro-only, or free basic GUI + Pro advanced? (Free basic GUI
   grows users fastest; Pro-only GUI monetises earliest.)
2. Cleanup Basket: Pro feature, or free because safety should not be
   paywalled? (Reputation vs revenue.)
3. Pro source: fully closed, or source-available (visible, not MIT)?
4. CLA vs DCO for outside contributions (§5).
5. Pricing: USD-only, or PKR local pricing from day one?
6. Name assets: claim domain/handles now (cheap, defensive) or wait
   until alpha?

## 8. What NOT to promise (publicly or to ourselves)

- **No "fastest" claim** until the parity gate passes vs WizTree/
  WinDirStat on the N4200, cold + warm, same mode, losses published
  (protocol in spec / `bench/BENCHMARK.md`). Current honest numbers:
  Downloads 38.182 s single-thread → 21.470 s parallel (tree changed,
  warm cache — not a clean claim).
- **No launch dates, no Pro feature list, no pricing** announced before
  the GUI exists and runs on the N4200. This doc is internal.
- **No "free forever" promises beyond the MIT code itself.** The MIT
  grant is already irrevocable for published code; do not additionally
  promise that every future feature will be free.
- **No safety absolutes.** Verdicts are guidance ("Review" means a human
  decides), never "100% safe to delete". Cleanup, when it ships, is
  Recycle-Bin-only with dry-run first. Marketing must not outrun this.
- **No telemetry/account/cloud promises in reverse either** — do not
  promise "never any account ever" if Pro licensing might need optional
  accounts later; promise only what the free scanner does today:
  no network, no telemetry, read-only.
- **No income expectations.** Category leaders took years; Blood is
  pre-alpha; treat any revenue as upside, not plan. HEC/FastAPI/studies
  stay the priority; FaislaDisk pace is 5–8 hrs/week sustainable.

## 9. Immediate implications (Sprint 4+)

- Keep building the free engine in public; it is marketing and moat.
- GUI spike (when scheduled) starts in a **separate private repo** until
  Zefi answers §7 Q1/Q3 — moving code public→private is impossible,
  private→public is one click.
- Add CLA/DCO decision to backlog before first outside PR.
- README stays honest: free CLI, alpha, no speed claims, Pro not
  mentioned until Zefi decides to announce.
