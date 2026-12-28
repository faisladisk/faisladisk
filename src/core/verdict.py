"""FaislaDisk verdict engine — executable specification (Sprint 0, Lane 4).

Language-agnostic reference implementation; the Blood port (Sprint 1+) must
reproduce this behaviour exactly, including rule ORDER (first match wins).

Design principles (from DiskBlood_Spec_v1.md §6):
  * Conservative: unknown = REVIEW, never SAFE by default.
  * Protected system paths are DO_NOT_DELETE and are matched before any
    "safe cache" rule, except a small set of explicitly-safe subpaths that
    Windows itself treats as disposable (none inside \\Windows\\ — those are
    REVIEW with a "use Settings/DISM" reason, matching the Phase-5 blocklist).
  * Path matching is done on a canonicalised form so blocklist bypasses
    (``..\\``, ``\\\\?\\`` prefixes, mixed case, trailing dots/spaces, forward
    slashes) cannot smuggle a protected path past the rules.
  * Every verdict carries a one-line reason in English AND Roman Urdu plus a
    confidence level. Verdict is never colour-only in the UI (icon + text).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional


class Verdict(Enum):
    SAFE = "safe"                    # can be deleted; app/OS recreates or re-downloads it
    REVIEW = "review"                # user must decide; may hold personal/important data
    DO_NOT_DELETE = "do_not_delete"  # deleting by hand can break Windows/apps or lose data


class Confidence(Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass(frozen=True)
class ItemContext:
    """Everything the engine may look at. Paths are Windows paths (any drive)."""

    path: str
    is_dir: bool = False
    age_days: Optional[float] = None      # days since last modified, if known
    is_reparse: bool = False              # junction / symlink / cloud reparse point
    is_cloud_placeholder: bool = False    # OneDrive-style placeholder (never open it)
    hardlink_count: int = 1


@dataclass(frozen=True)
class VerdictResult:
    verdict: Verdict
    confidence: Confidence
    rule_id: str
    reason_en: str
    reason_ru: str  # Roman Urdu
    action_en: str = ""   # supported way to reclaim, when hand-deleting is wrong
    action_ru: str = ""


# --------------------------------------------------------------------------
# Path canonicalisation (blocklist-bypass resistance, spec §6.6)
# --------------------------------------------------------------------------

def canonicalise(path: str) -> str:
    """Return a lower-case, backslash path with lexical ``.``/``..`` resolved.

    Strips ``\\\\?\\`` / ``\\\\.\\`` prefixes, converts ``/`` to ``\\``, removes
    trailing dots/spaces from each segment (Windows ignores them), collapses
    duplicate separators. Drive letter is kept (``c:\\windows``); UNC paths
    keep a leading ``\\\\``.
    """
    p = path.strip().replace("/", "\\")
    if p.startswith("\\\\?\\") or p.startswith("\\\\.\\"):
        p = p[4:]
    unc = p.startswith("\\\\")
    parts: list[str] = []
    for seg in p.split("\\"):
        seg = seg.strip().lower()
        if seg in ("", "."):
            continue
        if seg == "..":
            if parts and not re.fullmatch(r"[a-z]:", parts[-1]):
                parts.pop()
            continue
        parts.append(seg.rstrip(". "))
    joined = "\\".join(parts)
    if unc:
        return "\\\\" + joined
    if re.fullmatch(r"[a-z]:", parts[0] if parts else ""):
        return joined if len(parts) > 1 else joined + "\\"
    return "\\" + joined


def _segments(canon: str) -> list[str]:
    return [s for s in canon.split("\\") if s]


def _has(canon: str, *seq: str) -> bool:
    """True if segment sequence ``seq`` appears contiguously in the path."""
    segs = _segments(canon)
    n = len(seq)
    return any(segs[i:i + n] == list(seq) for i in range(len(segs) - n + 1))


def _name(canon: str) -> str:
    segs = _segments(canon)
    return segs[-1] if segs else ""


def _ext(canon: str) -> str:
    name = _name(canon)
    return name.rsplit(".", 1)[-1] if "." in name[1:] else ""


def _at_root(canon: str, *seq: str) -> bool:
    """True if ``seq`` starts right after the drive letter (C:\\Windows\\...).

    Anchoring matters: AppData\\Local\\Microsoft\\Windows\\Explorer contains a
    'windows' segment but is NOT the Windows tree.
    """
    segs = _segments(canon)
    start = 1 if segs and re.fullmatch(r"[a-z]:", segs[0]) else 0
    return segs[start:start + len(seq)] == list(seq)


def _under_user(canon: str, *seq: str) -> bool:
    return _has(canon, "users") and _has(canon, *seq)


# --------------------------------------------------------------------------
# Rule table — ORDER IS SEMANTIC. Protected first, safe caches after,
# personal-content heuristics after that, unknown last (= REVIEW).
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Rule:
    rule_id: str
    verdict: Verdict
    confidence: Confidence
    reason_en: str
    reason_ru: str
    match: Callable[[str, ItemContext], bool]
    action_en: str = ""
    action_ru: str = ""


DND, REV, SAFE = Verdict.DO_NOT_DELETE, Verdict.REVIEW, Verdict.SAFE
HI, MED, LO = Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW

_NTFS_META = {"$mft", "$mftmirr", "$logfile", "$volume", "$attrdef", "$bitmap",
              "$boot", "$badclus", "$secure", "$upcase", "$extend", "$quota",
              "$objid", "$reparse", "$usnjrnl", "$rmmetadata"}
_INSTALLER_EXT = {"msi", "exe", "msix", "appx", "appxbundle"}
_ARCHIVE_EXT = {"zip", "rar", "7z", "tar", "gz", "iso", "img"}
_MEDIA_EXT = {"mp4", "mkv", "avi", "mov", "mp3", "flac", "wav", "jpg", "jpeg",
              "png", "heic", "raw", "psd"}
_VM_EXT = {"vhdx", "vhd", "vmdk", "vdi", "qcow2"}

RULES: list[Rule] = [
    # --- 0. Drive root / NTFS metadata / paging & hibernation files -------
    Rule("drive-root", DND, HI,
         "This is the whole drive — never delete it.",
         "Ye poori drive hai — isay kabhi delete na karein.",
         lambda c, x: bool(re.fullmatch(r"[a-z]:\\", c))),
    Rule("ntfs-metadata", DND, HI,
         "NTFS system metadata — Windows manages this itself.",
         "Ye NTFS ki system metadata hai — Windows khud isay sambhalta hai.",
         lambda c, x: _name(c) in _NTFS_META or _has(c, "$extend")),
    Rule("pagefile-hiberfil", DND, HI,
         "Windows paging/hibernation file — never delete by hand.",
         "Ye Windows ki paging/hibernation file hai — haath se kabhi delete na karein.",
         lambda c, x: _name(c) in {"pagefile.sys", "swapfile.sys", "hiberfil.sys"},
         "Shrink via Settings > System > About / powercfg /hibernate off.",
         "Settings ya powercfg /hibernate off se kam karein."),
    Rule("crash-dump", SAFE, MED,
         "Crash dump — only useful for debugging a blue screen.",
         "Crash dump hai — sirf blue screen ki debugging ke kaam ki hai.",
         lambda c, x: _name(c) in {"memory.dmp"} or _at_root(c, "windows", "minidump")),

    # --- 1. Protected system trees (Phase-5 blocklist, spec §6.3) ---------
    Rule("winsxs", DND, HI,
         "WinSxS component store — hand-deleting breaks Windows Update.",
         "Ye WinSxS component store hai — haath se delete karne se Windows Update toot sakta hai.",
         lambda c, x: _at_root(c, "windows", "winsxs"),
         "Clean with DISM /Online /Cleanup-Image /StartComponentCleanup.",
         "DISM cleanup se saaf karein, haath se nahi."),
    Rule("windows-update-cache", REV, HI,
         "Windows Update download cache — clean it the supported way.",
         "Ye Windows Update ka download cache hai — sahi tareeqay se saaf karein.",
         lambda c, x: _at_root(c, "windows", "softwaredistribution")),
    Rule("windows-temp", REV, HI,
         "Windows temp folder — use Storage settings, not hand-deletion.",
         "Ye Windows ka temp folder hai — Settings > Storage se saaf karein.",
         lambda c, x: _at_root(c, "windows", "temp")),
    Rule("windows-tree", DND, HI,
         "Windows system files — deleting these can stop Windows from starting.",
         "Ye Windows ki system files hain — delete karne se Windows start hona band ho sakta hai.",
         lambda c, x: _at_root(c, "windows"),
         "Reclaim space via Settings > Storage or DISM.",
         "Jagah Settings > Storage ya DISM se khali karein."),
    Rule("program-files", DND, HI,
         "Installed programs live here — uninstall apps properly instead.",
         "Yahan installed programs hain — apps ko uninstall karein, folder delete na karein.",
         lambda c, x: _at_root(c, "program files") or _at_root(c, "program files (x86)"),
         "Uninstall via Settings > Apps.",
         "Settings > Apps se uninstall karein."),
    Rule("programdata", DND, HI,
         "Shared app data for all users — apps may break if removed.",
         "Ye tamam users ka shared app data hai — delete karne se apps toot sakti hain.",
         lambda c, x: _at_root(c, "programdata")),
    Rule("system-volume-info", DND, HI,
         "Restore points and system data — Windows manages this folder.",
         "Is mein restore points aur system data hai — Windows khud isay sambhalta hai.",
         lambda c, x: _at_root(c, "system volume information")),
    Rule("recycle-bin-store", DND, HI,
         "Recycle Bin storage — empty it from the Recycle Bin itself.",
         "Ye Recycle Bin ki storage hai — Recycle Bin khol kar khali karein.",
         lambda c, x: _at_root(c, "$recycle.bin") or _at_root(c, "recycler")),
    Rule("recovery-efi-boot", DND, HI,
         "Recovery/boot files — needed to start or repair Windows.",
         "Ye recovery/boot files hain — Windows start ya repair karne ke liye zaroori hain.",
         lambda c, x: _at_root(c, "recovery") or _at_root(c, "efi") or _name(c) in {"bootmgr", "bootnxt"}),
    Rule("windows-old", REV, HI,
         "Previous Windows installation — deleting removes the rollback option.",
         "Ye purani Windows installation hai — delete karne se wapas jaane ka option khatam ho jayega.",
         lambda c, x: _at_root(c, "windows.old"),
         "Remove via Settings > Storage > Temporary files.",
         "Settings > Storage > Temporary files se hatayein."),
    Rule("upgrade-leftovers", REV, MED,
         "Windows upgrade leftovers — usually removable via Storage settings.",
         "Ye Windows upgrade ki bachi hui files hain — aam tor par Storage settings se hat jati hain.",
         lambda c, x: _at_root(c, "$winreagent") or _at_root(c, "esd") or _at_root(c, "windows10upgrade")),

    # --- 2. Identity / secrets / profile-critical -------------------------
    Rule("registry-hive", DND, HI,
         "Registry/profile hive — deleting it destroys the user profile.",
         "Ye registry/profile hive hai — delete karne se user profile tabah ho jayega.",
         lambda c, x: _name(c) in {"ntuser.dat", "usrclass.dat", "sam", "security",
                                   "software", "system", "default"}
         and (_has(c, "users") or _has(c, "config"))),
    Rule("ssh-gnupg-keys", DND, HI,
         "Private keys — losing these can lock you out of servers/accounts.",
         "Ye private keys hain — kho jayein to servers/accounts se lock ho sakte hain.",
         lambda c, x: _has(c, ".ssh") or _has(c, ".gnupg")),
    Rule("credentials-vault", DND, HI,
         "Saved credentials/vault data — deleting loses stored passwords.",
         "Is mein saved passwords/credentials hain — delete karne se wo kho jayenge.",
         lambda c, x: _has(c, "microsoft", "credentials") or _has(c, "microsoft", "vault")
         or _has(c, "microsoft", "protect")),
    Rule("appdata-microsoft", DND, MED,
         "Microsoft app settings/data — removing can reset apps and settings.",
         "Ye Microsoft apps ki settings/data hai — hatane se apps aur settings reset ho sakti hain.",
         lambda c, x: (_has(c, "appdata", "roaming", "microsoft")
                        or _has(c, "appdata", "local", "microsoft"))
         and not _has(c, "cache") and not _name(c).startswith(("thumbcache", "iconcache"))),
    Rule("browser-profile", REV, HI,
         "Browser profile — may contain passwords, history and sessions.",
         "Ye browser profile hai — is mein passwords, history aur sessions ho sakte hain.",
         lambda c, x: (_has(c, "google", "chrome", "user data")
                       or _has(c, "mozilla", "firefox", "profiles")
                       or _has(c, "microsoft", "edge", "user data")
                       or _has(c, "bravesoftware"))
         and not _has(c, "cache")),
    Rule("git-repo", REV, HI,
         "Git repository data — deleting loses commit history not pushed anywhere.",
         "Ye Git repository ka data hai — delete karne se wo history kho jayegi jo kahin push nahi hui.",
         lambda c, x: _has(c, ".git")),
    Rule("cloud-placeholder", REV, HI,
         "Cloud placeholder — the real file lives online; deleting may delete the cloud copy.",
         "Ye cloud placeholder hai — asal file online hai; delete karne se cloud wali copy bhi ja sakti hai.",
         lambda c, x: x.is_cloud_placeholder),
    Rule("reparse-point", REV, HI,
         "Junction/link — deleting through it can delete the target's files.",
         "Ye junction/link hai — is ke zariye delete karne se asal files bhi ja sakti hain.",
         lambda c, x: x.is_reparse),
    Rule("vm-disk", REV, HI,
         "Virtual disk (WSL/Docker/VM) — never delete while it may be running.",
         "Ye virtual disk hai (WSL/Docker/VM) — chaltay hue kabhi delete na karein.",
         lambda c, x: _ext(c) in _VM_EXT),
    Rule("onedrive-tree", REV, MED,
         "OneDrive folder — changes here sync to the cloud.",
         "Ye OneDrive folder hai — yahan ki tabdeeli cloud par sync hoti hai.",
         lambda c, x: _has(c, "onedrive")),

    # --- 3. Safe caches / temp / reinstallable dev artefacts --------------
    Rule("user-temp", SAFE, HI,
         "Temporary files — apps recreate these as needed. Close apps first.",
         "Temporary files hain — apps zaroorat par dobara bana leti hain. Pehle apps band kar lein.",
         lambda c, x: _has(c, "appdata", "local", "temp") or _name(c) == "temp"
         and _under_user(c, "appdata")),
    Rule("thumbnail-icon-cache", SAFE, HI,
         "Thumbnail/icon cache — Windows rebuilds it automatically.",
         "Thumbnail/icon cache hai — Windows khud dobara bana leta hai.",
         lambda c, x: _has(c, "microsoft", "windows", "explorer")
         and _name(c).startswith(("thumbcache", "iconcache"))),
    Rule("browser-cache", SAFE, MED,
         "Browser cache — the browser re-downloads what it needs.",
         "Browser cache hai — browser zaroorat ki cheezein dobara download kar leta hai.",
         lambda c, x: _has(c, "cache") and (_has(c, "chrome") or _has(c, "edge")
                                            or _has(c, "firefox") or _has(c, "brave"))),
    Rule("generic-cache-dir", SAFE, MED,
         "Cache folder — contents are re-created or re-downloaded by the app.",
         "Cache folder hai — app is ka data dobara bana ya download kar leti hai.",
         lambda c, x: bool({"cache", ".cache", "caches", "code cache",
                            "gpucache", "shadercache"} & set(_segments(c)))
         and _has(c, "appdata")),
    Rule("steam-shader-cache", SAFE, MED,
         "Steam shader cache — Steam rebuilds it; first launch may stutter.",
         "Steam shader cache hai — Steam dobara bana leta hai; pehli launch par halki rukawat aa sakti hai.",
         lambda c, x: _has(c, "steam", "shadercache") or _has(c, "steamapps", "shadercache")),
    Rule("node-modules", SAFE, MED,
         "node_modules — reinstallable with npm/yarn install.",
         "node_modules hai — npm/yarn install se dobara aa jata hai.",
         lambda c, x: _has(c, "node_modules")),
    Rule("python-cache-venv", SAFE, MED,
         "Python cache/virtualenv — recreatable from the project's requirements.",
         "Python cache/virtualenv hai — project ki requirements se dobara ban jata hai.",
         lambda c, x: _has(c, "__pycache__") or _has(c, ".pytest_cache")
         or _name(c) in {".venv", "venv"}),
    Rule("package-caches", SAFE, MED,
         "Package-manager cache — packages re-download on next install.",
         "Package-manager ka cache hai — packages agli install par dobara download ho jayenge.",
         lambda c, x: _has(c, ".npm") or _has(c, ".yarn", "cache")
         or _has(c, "pip", "cache") or _has(c, ".nuget", "packages")
         or _has(c, ".gradle", "caches") or _has(c, ".cargo", "registry")),
    Rule("build-output", REV, MED,
         "Build output folder — usually regenerable, but check for release files first.",
         "Build output folder hai — aam tor par dobara ban jata hai, magar pehle release files check kar lein.",
         lambda c, x: _name(c) in {"target", "build", "dist", "out", "bin", "obj"}
         and not _at_root(c, "windows")),
    Rule("old-logs", SAFE, LO,
         "Old log file — only needed for troubleshooting past problems.",
         "Purani log file hai — sirf guzray hue maslon ki jaanch ke kaam ki hai.",
         lambda c, x: _ext(c) in {"log", "tmp", "temp", "dmp"}
         and (x.age_days is not None and x.age_days > 30)),

    # --- 4. Games / SDKs / emulators (uninstall, don't hand-delete) -------
    Rule("steam-library", REV, HI,
         "Installed Steam games — uninstall via Steam so it stays consistent.",
         "Installed Steam games hain — Steam se uninstall karein taake sab theek rahe.",
         lambda c, x: _has(c, "steamapps", "common")),
    Rule("xbox-games", REV, HI,
         "Xbox/Game Pass install — uninstall via the Xbox app or Settings.",
         "Xbox/Game Pass ki install hai — Xbox app ya Settings se uninstall karein.",
         lambda c, x: _has(c, "xboxgames") or _has(c, "windowsapps")),
    Rule("android-sdk-emulator", REV, MED,
         "Android SDK/emulator images — removable, but re-download is large.",
         "Android SDK/emulator images hain — hat sakti hain, magar dobara download bara hoga.",
         lambda c, x: _has(c, "android", "sdk") or _has(c, ".android", "avd")),
    Rule("vscode-extensions", REV, MED,
         "Editor extensions — re-installable, but settings may live alongside.",
         "Editor extensions hain — dobara install ho sakti hain, magar settings bhi saath ho sakti hain.",
         lambda c, x: _has(c, ".vscode", "extensions") or _has(c, ".cursor", "extensions")),

    # --- 5. Personal content heuristics ------------------------------------
    Rule("downloads-installer-old", SAFE, MED,
         "Old installer in Downloads — the app is already installed or re-downloadable.",
         "Downloads mein purana installer hai — app install ho chuki hai ya dobara download ho sakta hai.",
         lambda c, x: _has(c, "downloads") and _ext(c) in _INSTALLER_EXT
         and (x.age_days is not None and x.age_days > 90)),
    Rule("downloads-installer", REV, MED,
         "Installer in Downloads — safe only if the app is installed and you can re-download it.",
         "Downloads mein installer hai — sirf tab safe hai jab app install ho aur dobara download mumkin ho.",
         lambda c, x: _has(c, "downloads") and _ext(c) in _INSTALLER_EXT),
    Rule("downloads-archive", REV, MED,
         "Archive/disc image in Downloads — check what's inside before deleting.",
         "Downloads mein archive/disc image hai — delete se pehle andar ka data check kar lein.",
         lambda c, x: _has(c, "downloads") and _ext(c) in _ARCHIVE_EXT),
    Rule("personal-folders", REV, HI,
         "Personal folder (Documents/Pictures/Desktop/…) — your own files live here.",
         "Ye personal folder hai (Documents/Pictures/Desktop) — aap ki apni files yahan hoti hain.",
         lambda c, x: _under_user(c, "documents") or _under_user(c, "pictures")
         or _under_user(c, "desktop") or _under_user(c, "videos")
         or _under_user(c, "music") or _under_user(c, "saved games")),
    Rule("downloads-generic", REV, MED,
         "Downloads folder — mixed personal files; review item by item.",
         "Downloads folder hai — mili-juli personal files hoti hain; ek ek karke check karein.",
         lambda c, x: _has(c, "downloads")),
    Rule("appdata-generic", REV, MED,
         "App data/settings — deleting may reset or break the app.",
         "App data/settings hain — delete karne se app reset ya toot sakti hai.",
         lambda c, x: _has(c, "appdata")),
    Rule("media-file", REV, MED,
         "Media file — personal content; only you know if another copy exists.",
         "Media file hai — personal content hai; sirf aap jantay hain ke doosri copy hai ya nahi.",
         lambda c, x: _ext(c) in _MEDIA_EXT),
    Rule("backup-file", REV, MED,
         "Backup file — deleting removes your safety copy.",
         "Backup file hai — delete karne se aap ki safety copy khatam ho jayegi.",
         lambda c, x: _ext(c) in {"bak", "backup", "old", "orig"}),
    Rule("archive-file", REV, LO,
         "Archive — contents unknown until opened; check before deleting.",
         "Archive hai — kholay baghair andar ka pata nahi; delete se pehle check kar lein.",
         lambda c, x: _ext(c) in _ARCHIVE_EXT),
    Rule("user-profile-root", REV, HI,
         "Your user profile — contains documents, settings and app data.",
         "Ye aap ka user profile hai — is mein documents, settings aur app data hai.",
         lambda c, x: bool(re.fullmatch(r"[a-z]:\\users\\[^\\]+\\?", c))),
    Rule("users-tree", REV, MED,
         "User profiles area — personal files and settings live here.",
         "Ye user profiles ki jagah hai — personal files aur settings yahan hoti hain.",
         lambda c, x: _has(c, "users")),
]

UNKNOWN = VerdictResult(
    Verdict.REVIEW, Confidence.LOW, "unknown",
    "Unknown item — FaislaDisk can't prove it's safe, so review it yourself.",
    "Na-maloom item hai — FaislaDisk is ke safe honay ki guarantee nahi de sakta, khud check karein.",
)


def verdict_for(item: ItemContext) -> VerdictResult:
    """First matching rule wins; no match = REVIEW (never SAFE by default)."""
    canon = canonicalise(item.path)
    for rule in RULES:
        if rule.match(canon, item):
            return VerdictResult(rule.verdict, rule.confidence, rule.rule_id,
                                 rule.reason_en, rule.reason_ru,
                                 rule.action_en, rule.action_ru)
    return UNKNOWN


def is_blocklisted(path: str) -> bool:
    """Phase-5 cleanup gate: DO_NOT_DELETE verdict = never offered for deletion."""
    return verdict_for(ItemContext(path)).verdict is Verdict.DO_NOT_DELETE
