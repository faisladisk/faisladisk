# FaislaDisk — GitHub Claim + CI Activation Guide

**For:** Zefi · **Date:** 28 Dec 2026 (Sprint 1, Lane 7) · **Status:** docs only —
nothing has been created, pushed, or claimed yet. Har step tum khud apne
GitHub account se karoge; password/token kabhi chat mein mat bhejna.

**Current local state (verified 28 Dec):** repo `~/workspace/faisladisk/`,
branch `main`, 1 commit (Sprint 0 walking skeleton), **koi remote nahi**.
GitHub par `faisladisk` org/user aur repo naam **looks free** tha (404 /
0 search results, 28 Dec check) — lekin ye guarantee nahi, claim sirf
create karne se hota hai.

---

## Step 0 — Pehle do faislay (2 minute)

### Faisla A: Personal repo ya Org?

| | Personal repo | Org `faisladisk` ⭐ recommended |
|---|---|---|
| URL | `github.com/m-huzaifa-mughl/faisladisk` | `github.com/faisladisk/faisladisk` |
| Naam claim | Sirf repo naam tumhare username ke neeche | Poora brand namespace claim ho jata hai |
| Setup | Sab se fast, kuch extra nahi | Org banana + 2FA/MFA sambhalna parega |
| Future | Baad mein org mein transfer ho sakta hai (redirects milte hain) | Team/contributors, winget publisher consistency asaan |
| Risk | Koi aur `faisladisk` org le sakta hai | Ek extra account-surface manage karna hai |

**Recommendation:** org banao — naam claim karna hi is step ka maqsad hai,
aur `faisladisk` abhi looks-free hai. Agar time kam hai to personal repo
se shuru karo, transfer baad mein mumkin hai. Dono surat mein repo naam
exact **`faisladisk`** (lowercase, ek word — brand hamesha **FaislaDisk**,
kabhi sirf "Faisla" nahi).

### Faisla B: Public ya Private?

| | Public ⭐ recommended | Private |
|---|---|---|
| Portfolio | MIT open-source kaam duniya ko dikhta hai, CV link banta hai | Chhupa rehta hai, portfolio value zero |
| Naam claim | Search mein naam tumhara sabit hota hai | Naam sirf tumhare account ke andar reserved |
| GitHub Actions | Standard runners par minutes ki tension nahi | Free quota limited, Windows jobs mehngay minutes khate hain |
| SignPath (future signing) | Public repo + public releases lazmi shart hai | Signing route band |
| Risk | Pre-alpha code sab ko dikhega (README mein status saaf likha hai) | — |

**Recommendation:** **Public.** README pehle se "pre-alpha / Sprint 0,
no download" saaf kehta hai, is liye adhoora code dikhna masla nahi —
balke build-in-public portfolio banta hai.

---

## Step 1 — Apna GitHub username spelling confirm karo

Hamare record mein username **`m-huzaifa-mughl`** hai (aakhir mein
"mughl", "mughal" nahi) — ye spelling **unconfirmed** hai, CV par bhi
verify karna baaki tha.

1. Browser mein `github.com` kholo, login karo.
2. Top-right apni profile photo/avatar par click karo.
3. Menu ke sab se oopar tumhara exact username likha hoga — screenshot
   lo ya spelling note karo. **Screen par kya dikhega:** "Signed in as
   *username*" ya profile naam.
4. Agar spelling `m-huzaifa-mughl` se mukhtalif hai to Winsa ko batao
   (CV + docs update ho jayenge). Username abhi **rename mat karo** —
   purane links toot sakte hain, ye alag faisla hai.

## Step 2 — (Org path) `faisladisk` organization banao

Personal path chuna hai to ye step skip karo.

1. Top-right **+** icon → **New organization**.
2. Plan: **Free** choose karo.
3. Organization account name: exact `faisladisk` type karo.
   **Screen par kya dikhega:** naam ke neeche green tick / "available"
   ya red "already taken". Agar taken aaye to ruk jao aur Winsa ko
   batao — backup naam shortlist se aayega, khud se variant mat banao.
4. Contact email apna do, "My personal account" / owner tum khud rakho.
5. Create ke baad: org **Settings → Authentication security** mein
   **Require two-factor authentication** on kar do (SignPath ki future
   shart bhi hai, aur account safety bhi).

## Step 3 — Repo `faisladisk` create karo (khali, bina init ke)

1. `github.com/new` kholo.
2. **Owner:** org path par `faisladisk`, personal path par apna username.
3. **Repository name:** exact `faisladisk`.
4. **Description:** `Fast, low-spec-first Windows storage analyser with
   Safe / Review / Do-not-delete verdicts — English + Roman Urdu.`
5. **Public** select karo (Step 0 ka faisla).
6. **Teenon checkbox khali rakho:** "Add a README file", "Add .gitignore",
   "Choose a license" — ye sab local repo mein pehle se hain; GitHub se
   init karne se push conflict hoga.
7. **Create repository** dabao.
   **Screen par kya dikhega:** khali repo page, "Quick setup" box mein
   `git remote add origin ...` wali commands. Wahi URL Step 4 mein lagega.

## Step 4 — Local `main` push karo

Apne PC par terminal (PowerShell/Git Bash) mein — ya Winsa ko bolo, wo
VM se commands tayyar dega, lekin push tumhare account se hoga:

```powershell
cd <faisladisk-folder>          # jahan local repo hai
git status                      # "nothing to commit, working tree clean" aana chahiye
git remote add origin https://github.com/faisladisk/faisladisk.git
git branch -M main
git push -u origin main
```

- Personal path par URL hoga:
  `https://github.com/<tumhara-username>/faisladisk.git`
- Push par browser login / credential manager khulega — wahi se approve
  karo. **Token/password chat mein kabhi paste mat karna.**
- **Screen par kya dikhega:** push ke baad GitHub repo page refresh
  karne par README, `docs/`, `src/`, `.github/` folders nazar aayenge.
- Sanity check: repo mein `toolchain/` ke andar sirf `PINNED.md` +
  `SPIKE_REPORT.md` hon — 140 MB wala Blood archive **nahi** hona chahiye
  (gitignored hai). Agar archive dikhe to ruk kar Winsa ko batao.
- Koi secret, scan export, ya personal file repo mein nahi honi chahiye
  (`.gitignore` ye rokta hai, phir bhi ek nazar file list dekh lo).

## Step 5 — Actions enable karo aur pehla run dekho

1. Repo page par **Actions** tab kholo.
2. Agar "Workflows aren't being run on this fork/repository" jaisa
   banner aaye to **I understand my workflows, enable them** dabao.
3. Push ke saath **CI** workflow khud chalega (push to `main` trigger).
   **Screen par kya dikhega:** do jobs —
   - **Linux (docs + python tests):** green ✅ hona chahiye (YAML +
     Python reference tests).
   - **Windows build (skeleton, gated):** sirf **Toolchain probe** step
     chalega; Blood install/build steps **skipped** (grey) dikhenge.
     **Ye failure nahi hai** — ye design hai, Step 6 dekho.
4. Manual dobara chalana ho: Actions → CI → **Run workflow** →
   branch `main` → Run.
5. Windows job ke probe step ko khol kar output note karo (screenshot
   Winsa ko bhejna useful hoga): `clang --version`, `lld-link` ka path,
   Windows SDK versions, aur line `BLOOD_CPU=x86-64`. Ye output Q4 ka
   jawab hai (neeche table).

## Step 6 — `BLOOD_CI_ENABLED` kab on karna hai (abhi NAHI)

Windows build steps repo variable `BLOOD_CI_ENABLED=true` ke peeche
gated hain. **Abhi on mat karo** — pehle neeche wale sawalon ke jawab
`ci.yml` mein fix hone chahiye, warna pehla build red hoga aur wajah
samajh nahi aayegi.

### CI questions Q1–Q6 — Sprint 0 ke baad updated status

| # | Sawal | Status |
|---|---|---|
| Q1 | Pinned Blood version? Windows ZIP hai? | ✅ **Answered:** Blood **0.0.25** pinned; `blood-0.0.25-windows-x86_64.zip` release mein mojood hai (`toolchain/PINNED.md`) |
| Q2 | Exact asset naam + SHA-256? | ✅ **Answered:** Windows ZIP SHA-256 `5a1b0c39…b914` (poora hash PINNED.md mein); Linux archive hash locally verify bhi ho chuka |
| Q3 | `install.ps1` flags (`-ArchivePath/-ChecksumsPath/-InstallRoot/-NoPathUpdate`) clean runner par chalte hain? `blood.exe` kahan land hota hai? | ⏳ **Open** — pehle gated run ya upstream docs se confirm hoga; `ci.yml` ka install step abhi draft hai |
| Q4 | Runner ke preinstalled Clang 16+/lld-link/MSVC/SDK kaafi hain ya LLVM install step lagega? | ⏳ **Open** — Step 5 ke probe output se pata chalega |
| Q5 | Exact build command + entry module? `BLOOD_CPU=x86-64` exe N4200 par chalta hai? | 🟡 **Partial:** `BLOOD_CPU=x86-64` rule pakka hai (har workflow mein set hai); entry module (`faisladisk.main` placeholder) aur N4200 run-proof baaki hai |
| Q6 | `blood test` Windows par chalta hai? | ⏳ **Open** — gated run mein test hoga |

**On karne ka tareeqa (jab Winsa kahe ke Q3–Q6 fix ho gaye):**
Repo **Settings → Secrets and variables → Actions → Variables** tab →
**New repository variable** → Name: `BLOOD_CI_ENABLED`, Value: `true` →
Add. Phir Actions → CI → Run workflow.

## Step 7 — Pehla asal Windows CI run: checklist

Jab gated steps on hon, run khol kar ye verify karo:

**Success kaisa dikhta hai:**
- [ ] Install step: ZIP download + SHA-256 verify pass, `blood --version`
      output `blood 0.0.25 ...` dikhaye.
- [ ] Build step: `dist/faisladisk.exe` bane, size print ho (KBs–few MB).
- [ ] Smoke step: `faisladisk.exe --version` bina crash ke version de.
- [ ] Artifact: run page ke neeche **Artifacts** mein
      `faisladisk-windows-x64-<commit-sha>` mile (14 din retention).
- [ ] Probe/log mein `BLOOD_CPU=x86-64` har jagah confirm ho — ye
      gayab ho to exe N4200 par crash karega, release-blocking bug hai.

**Failure kaisa dikhta hai (aur matlab):**
- Install step red, `install.ps1` parameter error → Q3 ka jawab "nahi",
  flags fix honge.
- `blood` command not found → `blood.exe` ka path ghalat assume hua (Q3).
- `lld-link`/Clang error → runner toolchain kaafi nahi, LLVM install
  step lagega (Q4).
- Entry module error → `faisladisk.main` placeholder asal module se
  badalna hai (Q5).
- Smoke crash → `--version` contract ya AVX2 issue; log screenshot bhejo.

Jo bhi ho, **poora red step ka log/screenshot Winsa ko bhejo** — khud se
workflow edit mat karo, fix lane ke through aayega taake pin/hash
discipline na toote.

## Step 8 — Artifact apne N4200 PC par test karo

1. Run page → Artifacts → `faisladisk-windows-x64-...` download karo,
   ZIP extract karo. Sirf apne repo ke CI artifact par bharosa karo —
   kahin aur se exe mat uthao.
2. **SmartScreen aayega** ("Windows protected your PC") kyunke exe
   unsigned hai — ye expected hai. Pehle confirm karo file tumhare hi
   repo ke run se aayi hai, phir **More info → Run anyway**.
   **SmartScreen/Defender/UAC kabhi disable mat karna** — na apne liye,
   na users ko kehna hai (packaging policy, `packaging/PACKAGING.md`).
3. Terminal mein pehle chhota test: `.\faisladisk.exe --version`,
   phir ek chhote folder par scan — seedha poori C: drive nahi.
4. **AVX2 crash check:** agar exe foran band ho jaye / "illegal
   instruction" type error aaye to matlab `BLOOD_CPU=x86-64` kahin
   miss hua — screenshot + exact error Winsa ko bhejo, ye Q5 ka proof
   point hai.
5. Result note karo: chala / crash / SmartScreen ke baad chala, scan
   time, koi ajeeb behaviour. Yehi N4200 proof Sprint gate ka hissa hai.

## Step 9 — Branch protection (minimal, solo-friendly)

Repo **Settings → Branches → Add branch protection rule**
(ya naye UI mein **Settings → Rules → Rulesets → New ruleset**):

- Branch name pattern: `main`
- ✅ **Require status checks to pass** → Linux CI job select karo
  (Windows job gate on hone ke baad add hoga).
- ✅ **Block force pushes** aur **Restrict deletions** (default on
  hote hain, confirm kar lo).
- ❌ Required reviews **mat** lagao — solo dev apni PR khud approve
  nahi kar sakta, kaam ruk jayega. Contributors aane par lagayenge.
- Admin bypass apne liye rehne do taake emergency fix rukay nahi.

## Step 10 — Push ke baad chhoti safai (5 minute)

- [ ] Repo **About** (gear icon): description + topics lagao —
      `windows`, `disk-usage`, `storage-analyser`, `blood-lang`,
      `open-source`, `urdu`.
- [ ] README render check: status "pre-alpha", koi download link ka
      jhoota waada nahi, brand har jagah **FaislaDisk**.
- [ ] **Issues** on rakho (bug reports ke liye), **Wiki/Projects** off
      kar sakte ho — backlog repo ke `docs/BACKLOG.md` mein hai.
- [ ] Org path par: org profile mein naam "FaislaDisk", description
      wahi one-liner, website khali (domain abhi claim nahi hua —
      `faisladisk.com` looks-unregistered tha, khareedna alag faisla hai).

---

## Kya NAHI karna

- `BLOOD_CI_ENABLED=true` waqt se pehle on nahi karna (Step 6).
- Token/password/OTP chat ya screenshot mein share nahi karna.
- Repo GitHub se README/license ke saath init nahi karna (Step 3).
- SmartScreen/Defender/UAC disable nahi karna, users ko bhi nahi kehna.
- Naam ke variants (`faisla-disk`, `faisladisk-app`) claim nahi karne —
  ek hi canonical naam: repo/binary `faisladisk`, brand **FaislaDisk**.
- Domain/handles abhi claim nahi — wo alag approved step hoga
  (availability report: X/YouTube handles likely-free, unverified).

**Agla gate:** repo live + Linux CI green + probe output = Sprint 1 ka
pehla milestone. Us ke baad Q3–Q6 fix karke gated Windows build on
hoga, phir N4200 artifact proof (Step 8).
