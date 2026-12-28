# FaislaDisk — Verdict Rules (Sprint 0, Lane 4)

Executable spec: `verdict.py` (reference implementation) + `test_core.py`. The Blood port must reproduce rule **order** exactly — first match wins.

## Principles

- **Conservative:** unknown = **Review**, never Safe by default. Safe requires a positive rule.
- **Protected first:** system trees match before any safe-cache rule. Nothing inside `\Windows\` is ever Safe (Phase-5 blocklist, spec §6.3) — Windows temp/update cache are Review with a Settings/DISM action instead.
- **Anchored matching:** `\Windows\`, `\Program Files\` etc. only match at drive root, so `AppData\Local\Microsoft\Windows\Explorer\thumbcache` is not mistaken for the Windows tree.
- **Bypass-resistant canonicalisation:** `..\`, `\\?\` prefixes, `/` separators, mixed case, trailing dots/spaces are normalised before matching (tested).
- **Bilingual:** every rule carries a one-line reason in English and Roman Urdu; verdict is icon + text in UI, never colour-only.
- **Confidence:** high = structural certainty; medium = heuristic with known exceptions; low = weak signal (age/extension only).
- Age-gated rules (old installer >90d, old logs >30d) fall back to Review when age is unknown.

## Rule table (50 rules, in evaluation order)

| # | Rule | Verdict | Confidence | Reason (EN) | Reason (Roman Urdu) |
|---|---|---|---|---|---|
| 1 | `drive-root` | do_not_delete | high | This is the whole drive — never delete it. | Ye poori drive hai — isay kabhi delete na karein. |
| 2 | `ntfs-metadata` | do_not_delete | high | NTFS system metadata — Windows manages this itself. | Ye NTFS ki system metadata hai — Windows khud isay sambhalta hai. |
| 3 | `pagefile-hiberfil` | do_not_delete | high | Windows paging/hibernation file — never delete by hand. | Ye Windows ki paging/hibernation file hai — haath se kabhi delete na karein. |
| 4 | `crash-dump` | safe | medium | Crash dump — only useful for debugging a blue screen. | Crash dump hai — sirf blue screen ki debugging ke kaam ki hai. |
| 5 | `winsxs` | do_not_delete | high | WinSxS component store — hand-deleting breaks Windows Update. | Ye WinSxS component store hai — haath se delete karne se Windows Update toot sakta hai. |
| 6 | `windows-update-cache` | review | high | Windows Update download cache — clean it the supported way. | Ye Windows Update ka download cache hai — sahi tareeqay se saaf karein. |
| 7 | `windows-temp` | review | high | Windows temp folder — use Storage settings, not hand-deletion. | Ye Windows ka temp folder hai — Settings > Storage se saaf karein. |
| 8 | `windows-tree` | do_not_delete | high | Windows system files — deleting these can stop Windows from starting. | Ye Windows ki system files hain — delete karne se Windows start hona band ho sakta hai. |
| 9 | `program-files` | do_not_delete | high | Installed programs live here — uninstall apps properly instead. | Yahan installed programs hain — apps ko uninstall karein, folder delete na karein. |
| 10 | `programdata` | do_not_delete | high | Shared app data for all users — apps may break if removed. | Ye tamam users ka shared app data hai — delete karne se apps toot sakti hain. |
| 11 | `system-volume-info` | do_not_delete | high | Restore points and system data — Windows manages this folder. | Is mein restore points aur system data hai — Windows khud isay sambhalta hai. |
| 12 | `recycle-bin-store` | do_not_delete | high | Recycle Bin storage — empty it from the Recycle Bin itself. | Ye Recycle Bin ki storage hai — Recycle Bin khol kar khali karein. |
| 13 | `recovery-efi-boot` | do_not_delete | high | Recovery/boot files — needed to start or repair Windows. | Ye recovery/boot files hain — Windows start ya repair karne ke liye zaroori hain. |
| 14 | `windows-old` | review | high | Previous Windows installation — deleting removes the rollback option. | Ye purani Windows installation hai — delete karne se wapas jaane ka option khatam ho jayega. |
| 15 | `upgrade-leftovers` | review | medium | Windows upgrade leftovers — usually removable via Storage settings. | Ye Windows upgrade ki bachi hui files hain — aam tor par Storage settings se hat jati hain. |
| 16 | `registry-hive` | do_not_delete | high | Registry/profile hive — deleting it destroys the user profile. | Ye registry/profile hive hai — delete karne se user profile tabah ho jayega. |
| 17 | `ssh-gnupg-keys` | do_not_delete | high | Private keys — losing these can lock you out of servers/accounts. | Ye private keys hain — kho jayein to servers/accounts se lock ho sakte hain. |
| 18 | `credentials-vault` | do_not_delete | high | Saved credentials/vault data — deleting loses stored passwords. | Is mein saved passwords/credentials hain — delete karne se wo kho jayenge. |
| 19 | `appdata-microsoft` | do_not_delete | medium | Microsoft app settings/data — removing can reset apps and settings. | Ye Microsoft apps ki settings/data hai — hatane se apps aur settings reset ho sakti hain. |
| 20 | `browser-profile` | review | high | Browser profile — may contain passwords, history and sessions. | Ye browser profile hai — is mein passwords, history aur sessions ho sakte hain. |
| 21 | `git-repo` | review | high | Git repository data — deleting loses commit history not pushed anywhere. | Ye Git repository ka data hai — delete karne se wo history kho jayegi jo kahin push nahi hui. |
| 22 | `cloud-placeholder` | review | high | Cloud placeholder — the real file lives online; deleting may delete the cloud copy. | Ye cloud placeholder hai — asal file online hai; delete karne se cloud wali copy bhi ja sakti hai. |
| 23 | `reparse-point` | review | high | Junction/link — deleting through it can delete the target's files. | Ye junction/link hai — is ke zariye delete karne se asal files bhi ja sakti hain. |
| 24 | `vm-disk` | review | high | Virtual disk (WSL/Docker/VM) — never delete while it may be running. | Ye virtual disk hai (WSL/Docker/VM) — chaltay hue kabhi delete na karein. |
| 25 | `onedrive-tree` | review | medium | OneDrive folder — changes here sync to the cloud. | Ye OneDrive folder hai — yahan ki tabdeeli cloud par sync hoti hai. |
| 26 | `user-temp` | safe | high | Temporary files — apps recreate these as needed. Close apps first. | Temporary files hain — apps zaroorat par dobara bana leti hain. Pehle apps band kar lein. |
| 27 | `thumbnail-icon-cache` | safe | high | Thumbnail/icon cache — Windows rebuilds it automatically. | Thumbnail/icon cache hai — Windows khud dobara bana leta hai. |
| 28 | `browser-cache` | safe | medium | Browser cache — the browser re-downloads what it needs. | Browser cache hai — browser zaroorat ki cheezein dobara download kar leta hai. |
| 29 | `generic-cache-dir` | safe | medium | Cache folder — contents are re-created or re-downloaded by the app. | Cache folder hai — app is ka data dobara bana ya download kar leti hai. |
| 30 | `steam-shader-cache` | safe | medium | Steam shader cache — Steam rebuilds it; first launch may stutter. | Steam shader cache hai — Steam dobara bana leta hai; pehli launch par halki rukawat aa sakti hai. |
| 31 | `node-modules` | safe | medium | node_modules — reinstallable with npm/yarn install. | node_modules hai — npm/yarn install se dobara aa jata hai. |
| 32 | `python-cache-venv` | safe | medium | Python cache/virtualenv — recreatable from the project's requirements. | Python cache/virtualenv hai — project ki requirements se dobara ban jata hai. |
| 33 | `package-caches` | safe | medium | Package-manager cache — packages re-download on next install. | Package-manager ka cache hai — packages agli install par dobara download ho jayenge. |
| 34 | `build-output` | review | medium | Build output folder — usually regenerable, but check for release files first. | Build output folder hai — aam tor par dobara ban jata hai, magar pehle release files check kar lein. |
| 35 | `old-logs` | safe | low | Old log file — only needed for troubleshooting past problems. | Purani log file hai — sirf guzray hue maslon ki jaanch ke kaam ki hai. |
| 36 | `steam-library` | review | high | Installed Steam games — uninstall via Steam so it stays consistent. | Installed Steam games hain — Steam se uninstall karein taake sab theek rahe. |
| 37 | `xbox-games` | review | high | Xbox/Game Pass install — uninstall via the Xbox app or Settings. | Xbox/Game Pass ki install hai — Xbox app ya Settings se uninstall karein. |
| 38 | `android-sdk-emulator` | review | medium | Android SDK/emulator images — removable, but re-download is large. | Android SDK/emulator images hain — hat sakti hain, magar dobara download bara hoga. |
| 39 | `vscode-extensions` | review | medium | Editor extensions — re-installable, but settings may live alongside. | Editor extensions hain — dobara install ho sakti hain, magar settings bhi saath ho sakti hain. |
| 40 | `downloads-installer-old` | safe | medium | Old installer in Downloads — the app is already installed or re-downloadable. | Downloads mein purana installer hai — app install ho chuki hai ya dobara download ho sakta hai. |
| 41 | `downloads-installer` | review | medium | Installer in Downloads — safe only if the app is installed and you can re-download it. | Downloads mein installer hai — sirf tab safe hai jab app install ho aur dobara download mumkin ho. |
| 42 | `downloads-archive` | review | medium | Archive/disc image in Downloads — check what's inside before deleting. | Downloads mein archive/disc image hai — delete se pehle andar ka data check kar lein. |
| 43 | `personal-folders` | review | high | Personal folder (Documents/Pictures/Desktop/…) — your own files live here. | Ye personal folder hai (Documents/Pictures/Desktop) — aap ki apni files yahan hoti hain. |
| 44 | `downloads-generic` | review | medium | Downloads folder — mixed personal files; review item by item. | Downloads folder hai — mili-juli personal files hoti hain; ek ek karke check karein. |
| 45 | `appdata-generic` | review | medium | App data/settings — deleting may reset or break the app. | App data/settings hain — delete karne se app reset ya toot sakti hai. |
| 46 | `media-file` | review | medium | Media file — personal content; only you know if another copy exists. | Media file hai — personal content hai; sirf aap jantay hain ke doosri copy hai ya nahi. |
| 47 | `backup-file` | review | medium | Backup file — deleting removes your safety copy. | Backup file hai — delete karne se aap ki safety copy khatam ho jayegi. |
| 48 | `archive-file` | review | low | Archive — contents unknown until opened; check before deleting. | Archive hai — kholay baghair andar ka pata nahi; delete se pehle check kar lein. |
| 49 | `user-profile-root` | review | high | Your user profile — contains documents, settings and app data. | Ye aap ka user profile hai — is mein documents, settings aur app data hai. |
| 50 | `users-tree` | review | medium | User profiles area — personal files and settings live here. | Ye user profiles ki jagah hai — personal files aur settings yahan hoti hain. |
| — | `unknown` (fallback) | review | low | Unknown item — can't prove it's safe, review it yourself. | Na-maloom item hai — khud check karein. |

## Aggregation semantics (`aggregate.py`)

- Allocated = primary metric; logical kept separate, never conflated; reclaimable is Phase-5 only, not computed here.
- Hardlinks: unique totals count each file identity once; apparent totals count every link; `unique <= apparent` invariant (tested).
- Resident files: allocated 0 is correct (inside $MFT).
- `reconcile()` surfaces unaccounted space explicitly (spec §6.1.5), including negative churn — never clamped/hidden.
- `format_size`: binary (KiB/MiB/GiB, default) vs decimal (KB/MB/GB) is explicit — `GB` always means 10^9.
- `type_breakdown` dedups hardlinks; extensionless files group under `""`.
