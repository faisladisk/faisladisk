"""Tests for verdict.py + aggregate.py. Run: python3 test_core.py
(pytest-compatible test_* functions too; no pytest dependency required.)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from verdict import (RULES, Confidence, ItemContext, Verdict, canonicalise,
                     is_blocklisted, verdict_for)
from aggregate import (FileEntry, format_size, percent, reconcile, rollup,
                       top_n, type_breakdown)

DND, REV, SAFE = Verdict.DO_NOT_DELETE, Verdict.REVIEW, Verdict.SAFE


def v(path, **kw):
    return verdict_for(ItemContext(path, **kw))


# --- protected paths: spec success criterion, enforced by tests ----------
def test_windows_never_deletable():
    for p in [r"C:\Windows", r"C:\Windows\System32\kernel32.dll",
              r"C:\Windows\WinSxS\amd64_x", r"D:\Windows\SysWOW64\a.dll",
              r"C:\Windows\Fonts\arial.ttf"]:
        assert v(p).verdict is DND, p

def test_paging_files():
    for name in ["pagefile.sys", "hiberfil.sys", "swapfile.sys"]:
        assert v("C:\\" + name).verdict is DND

def test_program_files_and_programdata():
    assert v(r"C:\Program Files\Steam\steam.exe").verdict is DND
    assert v(r"C:\Program Files (x86)\App\a.exe").verdict is DND
    assert v(r"C:\ProgramData\Microsoft\Cache").verdict is DND

def test_system_stores():
    assert v(r"C:\System Volume Information\restore").verdict is DND
    assert v(r"C:\$Recycle.Bin\S-1-5-21\file").verdict is DND
    assert v(r"C:\Recovery\WindowsRE\winre.wim").verdict is DND
    assert v(r"C:\$MFT").verdict is DND
    assert v("C:\\").verdict is DND

def test_blocklist_bypass_attempts():
    # ..\, long-path prefix, forward slashes, case, trailing dots/spaces
    for p in [r"C:\Users\Zefi\..\..\Windows\System32\x.dll",
              r"\\?\C:\Windows\System32\x.dll",
              "c:/windows/system32/x.dll",
              r"C:\WINDOWS.\SYSTEM32 \x.dll",
              r"C:\Users\..\Program Files\evil.exe"]:
        assert v(p).verdict is DND, p
        assert is_blocklisted(p), p

def test_canonicalise():
    assert canonicalise(r"\\?\C:\Windows\..\Users") == r"c:\users"
    assert canonicalise("C:/Users//Zefi/") == r"c:\users\zefi"
    assert canonicalise(r"C:\a\b\..\..\c") == r"c:\c"

def test_secrets_and_profile():
    assert v(r"C:\Users\Zefi\.ssh\id_ed25519").verdict is DND
    assert v(r"C:\Users\Zefi\NTUSER.DAT").verdict is DND
    assert v(r"C:\Users\Zefi\AppData\Roaming\Microsoft\Credentials\x").verdict is DND

def test_windows_temp_and_update_are_review_not_safe():
    # Inside \Windows\ => never SAFE (Phase-5 blocklist), guided instead.
    assert v(r"C:\Windows\Temp\a.tmp").verdict is REV
    assert v(r"C:\Windows\SoftwareDistribution\Download\x").verdict is REV
    assert v(r"C:\Windows.old\Windows").verdict is REV

# --- safe caches ----------------------------------------------------------
def test_user_temp_safe():
    r = v(r"C:\Users\Zefi\AppData\Local\Temp\setup123.tmp")
    assert r.verdict is SAFE and r.confidence is Confidence.HIGH

def test_caches_safe():
    assert v(r"C:\Users\Zefi\AppData\Local\Google\Chrome\User Data\Default\Cache\f").verdict is SAFE
    assert v(r"C:\Users\Zefi\AppData\Local\Microsoft\Windows\Explorer\thumbcache_256.db").verdict is SAFE
    assert v(r"C:\Users\Zefi\AppData\Local\SomeApp\Cache\data").verdict is SAFE

def test_dev_artefacts_safe():
    assert v(r"C:\dev\app\node_modules\react\index.js").verdict is SAFE
    assert v(r"C:\dev\app\__pycache__\m.pyc").verdict is SAFE
    assert v(r"C:\Users\Zefi\.npm\_cacache\x").verdict is SAFE
    assert v(r"C:\dev\app\target\debug\app.exe").verdict is REV  # build output: check first

def test_git_and_browser_profile_review():
    assert v(r"C:\dev\app\.git\objects\pack\p").verdict is REV
    assert v(r"C:\Users\Zefi\AppData\Local\Google\Chrome\User Data\Default\Login Data").verdict is REV

# --- personal heuristics ---------------------------------------------------
def test_personal_folders_review():
    for p in [r"C:\Users\Zefi\Documents\thesis.docx",
              r"C:\Users\Zefi\Pictures\family.jpg",
              r"C:\Users\Zefi\Desktop\notes.txt"]:
        assert v(p).verdict is REV, p

def test_downloads_installer_age_gate():
    p = r"C:\Users\Zefi\Downloads\setup.msi"
    assert v(p, age_days=200).verdict is SAFE
    assert v(p, age_days=5).verdict is REV
    assert v(p).verdict is REV  # unknown age => conservative

def test_unknown_is_review_never_safe():
    r = v(r"C:\RandomFolder\mystery.bin")
    assert r.verdict is REV and r.rule_id == "unknown"
    assert r.reason_en and r.reason_ru

def test_cloud_and_reparse_and_vm_review():
    assert v(r"C:\Users\Zefi\OneDrive\big.zip", is_cloud_placeholder=True).verdict is REV
    assert v(r"C:\link", is_reparse=True).verdict is REV
    assert v(r"C:\Users\Zefi\AppData\Local\Packages\Ubuntu\LocalState\ext4.vhdx").verdict is REV

def test_games_review_not_safe():
    assert v(r"C:\Program Files (x86)\Steam\steamapps\common\Game\data.pak").verdict is DND
    assert v(r"D:\SteamLibrary\steamapps\common\Game\data.pak").verdict is REV
    assert v(r"D:\SteamLibrary\steamapps\shadercache\123").verdict is SAFE

def test_every_rule_has_bilingual_reason():
    for rule in RULES:
        assert rule.reason_en.strip() and rule.reason_ru.strip(), rule.rule_id
    ids = [r.rule_id for r in RULES]
    assert len(ids) == len(set(ids)), "duplicate rule ids"

def test_old_logs():
    assert v(r"C:\Users\Zefi\AppData\Local\App\debug.log", age_days=90).verdict is SAFE
    assert v(r"C:\Users\Zefi\AppData\Local\App\debug.log", age_days=2).verdict is REV

# --- aggregation -----------------------------------------------------------
def _entries():
    return [
        FileEntry(r"C:\Users\Zefi\a.txt", 100, 4096, file_id="1"),
        FileEntry(r"C:\Users\Zefi\sub\b.mp4", 10_000, 12_288, file_id="2"),
        FileEntry(r"C:\Users\Zefi\sub\link-to-a.txt", 100, 4096, file_id="1"),  # hardlink
        FileEntry(r"C:\Windows\c.dll", 500, 4096, file_id="3"),
        FileEntry(r"C:\Users\Zefi\resident.txt", 50, 0, file_id="4"),  # resident in $MFT
    ]

def test_rollup_totals_and_hardlink_dedup():
    root = rollup(_entries())
    assert root.allocated_unique == 4096 + 12_288 + 4096 + 0
    assert root.allocated_apparent == root.allocated_unique + 4096
    assert root.logical_unique == 100 + 10_000 + 500 + 50
    assert root.file_count == 5
    assert root.hardlink_dupes == 1
    assert root.allocated_unique <= root.allocated_apparent

def test_rollup_folder_subtotals():
    root = rollup(_entries())
    users = root.children["c:"].children["users"]
    assert users.allocated_unique == 4096 + 12_288
    sub = users.children["zefi"].children["sub"]
    assert sub.file_count == 2 and sub.hardlink_dupes == 1

def test_rollup_root_prefix_and_implicit_dirs():
    root = rollup([FileEntry(r"C:\a\b\c\d.txt", 10, 4096)], root_path=r"C:\a")
    assert root.children["b"].children["c"].children["d.txt"].allocated_unique == 4096

def test_rollup_no_file_id_assumes_unique():
    root = rollup([FileEntry(r"C:\x\a", 1, 100), FileEntry(r"C:\x\b", 1, 100)])
    assert root.allocated_unique == 200 and root.hardlink_dupes == 0

def test_negative_size_rejected():
    try:
        FileEntry(r"C:\x", -1, 0)
        assert False, "should have raised"
    except ValueError:
        pass

def test_top_n():
    root = rollup(_entries())
    top = top_n(root, 3, files_only=True)
    assert top[0].name == "b.mp4"
    assert all(not t.is_dir for t in top)
    dirs = top_n(root, 2, dirs_only=True)
    assert dirs[0].allocated_unique >= dirs[1].allocated_unique
    assert top_n(root, 0) == []

def test_type_breakdown_dedups_hardlinks():
    rows = dict((ext, (c, log, alloc)) for ext, c, log, alloc in type_breakdown(_entries()))
    assert rows["txt"] == (2, 150, 4096)      # link-to-a.txt not double-counted
    assert rows["mp4"] == (1, 10_000, 12_288)
    assert rows["dll"][0] == 1

def test_type_breakdown_extensionless_and_case():
    rows = type_breakdown([FileEntry(r"C:\x\README", 1, 10),
                           FileEntry(r"C:\x\Photo.JPG", 1, 20),
                           FileEntry(r"C:\x\.gitignore", 1, 5)])
    d = {r[0]: r for r in rows}
    assert d[""][1] == 2 and d["jpg"][3] == 20

def test_percent():
    assert percent(50, 200) == 25.0
    assert percent(10, 0) == 0.0
    assert percent(0, 0) == 0.0

def test_reconcile_surfaces_unaccounted():
    r = reconcile(volume_used=1000, accounted=800, metadata=100, inaccessible=50, corrupt=10)
    assert r.unaccounted == 40
    assert reconcile(100, 100).unaccounted == 0
    assert reconcile(100, 120).unaccounted == -20  # churn: shown, not clamped

def test_format_size_binary_vs_decimal_explicit():
    assert format_size(0) == "0 B"
    assert format_size(512) == "512 B"
    assert format_size(1024) == "1.0 KiB"
    assert format_size(1536) == "1.5 KiB"
    assert format_size(1000, binary=False) == "1.0 KB"
    assert format_size(1024 ** 3) == "1.0 GiB"
    assert format_size(10 ** 9, binary=False) == "1.0 GB"
    assert format_size(238_500_000_000, binary=False) == "238.5 GB"
    try:
        format_size(-1)
        assert False
    except ValueError:
        pass


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {name}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed; {len(RULES)} verdict rules")
    sys.exit(1 if failed else 0)
