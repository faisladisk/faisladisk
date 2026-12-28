# Windows CI enable karne ke steps — Zefi ke liye

**Date:** 28 Dec 2026 · **Repo:** github.com/faisladisk/faisladisk
Pehla CI run green ho chuka hai (Linux + Windows probe). Ab asal Windows
exe banane ke liye 4 steps hain. Kul ~10 minute, zyada tar intezaar.

## Step 1 — Nayi ci.yml GitHub par replace karo (2 minute)

Muse app workflow files nahi likh sakta, is liye ye tumhein web se
karna hai — bilkul waisay jaisay pehli ci.yml add ki thi.

1. Winsa jo nayi `ci.yml` file bheje, download karke kholo, **poora
   content copy** karo.
2. Browser mein kholo:
   `https://github.com/faisladisk/faisladisk/edit/main/.github/workflows/ci.yml`
3. Editor mein purana content select-all karke delete karo, naya paste karo.
4. **Commit changes** → "Commit directly to the main branch" → confirm.

Commit hote hi CI chalega, lekin Windows build steps abhi **skipped**
rahenge kyunke gate band hai. Ye sahi hai — Step 2 gate kholega.

## Step 2 — BLOOD_CI_ENABLED variable on karo (1 minute)

1. Repo page → **Settings** tab.
2. Left menu: **Secrets and variables → Actions**.
3. **Variables** tab → **New repository variable**.
4. Name: exact `BLOOD_CI_ENABLED` · Value: exact `true`
5. **Add variable** dabao.

⚠️ Naam/value mein spelling ki ghalti hui to steps skipped rahenge aur
run phir bhi green dikhega — green dekh kar samajhna mat ke exe ban gaya.
Artifact ka hona asal saboot hai (Step 3).

## Step 3 — Run chalao aur artifact dekho (3-8 minute)

1. Repo → **Actions** tab → left mein **CI** → **Run workflow** →
   branch `main` → **Run workflow**. (Ya Step 1 ke commit wala run hi
   kaafi hai agar variable pehle on kar diya tha — order ulta ho to
   naya run lazmi hai.)
2. Run kholo. Do jobs dikhenge:
   - **Linux** — green hona chahiye.
   - **Windows build (gated)** — is baar steps skipped nahi, asal
     chalenge: probe → Blood install → check/test → build → smoke →
     FFI spike (non-blocking, fail ho to bhi job green reh sakta hai)
     → artifact upload.
3. Job green ho to run page ke neeche **Artifacts** mein
   `faisladisk-windows-x64-<sha>` milega. Run page par summary table
   mein exe size + SHA-256 bhi hoga — screenshot Winsa ko bhej do.

**Agar Windows job red ho:** ghabrana nahi, pehla gated run proof ke
liye hai. Red step khol kar error ka screenshot Winsa ko bhejo, aur
`faisladisk-windows-diagnostics-<sha>` artifact bhi wahi hoga — Winsa
usi se fix karega. Khud workflow edit mat karo.

## Step 4 — Artifact N4200 PC par test karo (5 minute)

1. Artifact ZIP download karke extract karo. Sirf apne repo ka
   artifact — kahin aur se exe nahi.
2. **Hash pehle, run baad mein.** Extracted folder mein PowerShell:
   ```powershell
   Get-FileHash .\faisladisk.exe -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt
   ```
   Dono hash bilkul same honay chahiye. Match na ho to **mat chalao**,
   screenshot Winsa ko bhejo.
3. `.\faisladisk.exe --version` — output `faisladisk 0.1.0-alpha`
   aana chahiye. SmartScreen aaye ("Windows protected your PC") to
   pehle confirm karo file isi run se hai + hash match hai, phir
   **More info → Run anyway**. SmartScreen/Defender/UAC kabhi disable
   nahi karna.
4. Chhota scan (seedha poori C: drive nahi):
   ```powershell
   .\faisladisk.exe scan $env:USERPROFILE\Documents --top 5
   .\faisladisk.exe scan $env:USERPROFILE\Documents --lang ur
   ```
5. Winsa ko ye report bhejo:
   - Version output
   - Scan chala ya crash; crash ho to exact error + screenshot
     (foran band / `0xc000001d` / "illegal instruction" = AVX2 leak,
     ye sab se important signal hai)
   - Scan time (output mein `elapsed_ms`) 
   - SmartScreen aaya ya nahi; Defender ne kuch kaha ya nahi

Pass = version + dono scans bina crash, hash match ke saath. Yehi
sprint gate ka N4200 proof hai — is ke baghair "Windows build works"
claim nahi hoga, chahe CI kitna hi green ho.

## Kya NAHI karna

- Variable ka naam/value guess mat karo — exact `BLOOD_CI_ENABLED` / `true`.
- Red run par khud ci.yml edit mat karo — screenshot Winsa ko, fix lane se aayega.
- Hash match kiye baghair exe mat chalao.
- SmartScreen/Defender/UAC disable mat karo.
