#!/usr/bin/env python3
"""Generate a deterministic synthetic file tree with known totals.

FaislaDisk QA fixture generator (Python stdlib only).

The tree is the *ground truth* for scanner parity checks: every file/dir/link
created is recorded in a manifest JSON written NEXT TO the tree (never inside
it, so the manifest itself never pollutes scan counts). A scanner's output on
the tree must reproduce the manifest totals exactly (synthetic-fixture parity
is exact, unlike the 0.1%/0.05% tolerances used on real drives).

Usage:
    python gen_test_tree.py --out /tmp/fd_tree [--seed 42] [--scale small|default|large]
    python gen_test_tree.py --verify /tmp/fd_tree.manifest.json

Notes:
- Deterministic: same seed + scale => same names, sizes, totals (content bytes
  are a seeded pattern; large files are sparse-truncated and flagged).
- Hardlinks/symlinks are created when the OS allows; if creation fails the
  entry is recorded as skipped in the manifest instead of aborting.
- Allocated-on-disk bytes are filesystem-dependent, so the manifest records
  logical bytes exactly and allocated bytes only as observed at generation
  time (st_blocks where available) for reference.
- Safety: refuses to write into a non-empty directory unless --force is given
  AND the directory carries our marker file from a previous run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sys
from pathlib import Path

MARKER = ".faisladisk-test-tree"
SCHEMA = "faisladisk-test-tree/1"

# Size classes (logical bytes). "huge_sparse" uses truncate() so a >4 GiB
# logical file costs ~no disk; scanners must report logical vs allocated
# separately and never conflate them (spec section 6.4).
SIZE_CLASSES = {
    "zero": 0,
    "tiny": 37,            # resident-in-MFT territory on NTFS
    "small": 4_096,
    "medium": 1_048_576,   # 1 MiB
    "large": 33_554_432,   # 32 MiB (sparse-truncated)
    "huge_sparse": 4_500_000_000,  # >4 GiB logical, sparse
}
SPARSE_CLASSES = {"large", "huge_sparse"}

SCALES = {
    # dirs, files per dir (approx), include huge_sparse
    "small": {"dirs": 6, "files_per_dir": 8, "huge": False},
    "default": {"dirs": 24, "files_per_dir": 40, "huge": True},
    "large": {"dirs": 120, "files_per_dir": 200, "huge": True},
}

# Names exercising Unicode handling: Urdu script, Roman Urdu, emoji, RTL marks
# are deliberately NOT used (bidi spoofing is a UI/export concern, tested in
# edge_corpus EC-21 with crafted names, not in the bulk fixture).
UNICODE_NAMES = [
    "اردو_فائل.txt",
    "tasveer_تصویر.png",
    "report_📊_final.xlsx",
    "café_résumé.pdf",
    "naïve_über.log",
    "日本語ファイル.dat",
]
EXTENSIONS = [".txt", ".log", ".bin", ".jpg", ".mp4", ".zip", ".dll", ".tmp", ""]


def pattern_bytes(rng: random.Random, n: int) -> bytes:
    block = bytes(rng.randrange(256) for _ in range(4096))
    reps, rem = divmod(n, len(block))
    return block * reps + block[:rem]


def write_file(path: Path, size: int, rng: random.Random, sparse: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if sparse:
        with open(path, "wb") as fh:
            fh.truncate(size)
    elif size == 0:
        path.touch()
    else:
        path.write_bytes(pattern_bytes(rng, size))


def allocated_bytes(path: Path) -> int | None:
    try:
        st = os.stat(path, follow_symlinks=False)
    except OSError:
        return None
    blocks = getattr(st, "st_blocks", None)
    return blocks * 512 if blocks is not None else None


def generate(out: Path, seed: int, scale: str) -> dict:
    cfg = SCALES[scale]
    rng = random.Random(seed)
    entries: list[dict] = []
    skipped: list[dict] = []

    def record(path: Path, kind: str, size: int, **extra) -> None:
        entry = {
            "path": str(path.relative_to(out)),
            "kind": kind,  # file | dir | hardlink | symlink
            "logical_bytes": size,
            "allocated_bytes_observed": allocated_bytes(path),
        }
        entry.update(extra)
        entries.append(entry)

    # --- bulk tree: nested dirs with mixed size classes ---------------------
    class_cycle = ["zero", "tiny", "small", "small", "medium", "tiny", "small"]
    for d in range(cfg["dirs"]):
        # Two-level nesting for half the dirs so folder aggregation is tested.
        rel_dir = Path(f"dir_{d:03d}") if d % 2 == 0 else Path(f"dir_{d-1:03d}") / f"sub_{d:03d}"
        dir_path = out / rel_dir
        dir_path.mkdir(parents=True, exist_ok=True)
        record(dir_path, "dir", 0)
        for f in range(cfg["files_per_dir"]):
            cls = class_cycle[(d * 7 + f) % len(class_cycle)]
            size = SIZE_CLASSES[cls]
            # Deterministic jitter so files are not all identical sizes.
            if cls in ("small", "medium"):
                size += rng.randrange(0, 1024)
            name = f"file_{f:04d}{EXTENSIONS[(d + f) % len(EXTENSIONS)]}"
            fpath = dir_path / name
            write_file(fpath, size, rng, sparse=False)
            record(fpath, "file", size, size_class=cls)

    # --- special cases -------------------------------------------------------
    special = out / "special"
    special.mkdir(exist_ok=True)
    record(special, "dir", 0)

    for i, name in enumerate(UNICODE_NAMES):
        p = special / name
        size = 100 + i
        write_file(p, size, rng, sparse=False)
        record(p, "file", size, size_class="tiny", note="unicode name")

    # Empty dir chain + a dir with only zero-byte files.
    empty = special / "empty_dir"
    empty.mkdir(exist_ok=True)
    record(empty, "dir", 0)
    zeros = special / "only_zeros"
    zeros.mkdir(exist_ok=True)
    record(zeros, "dir", 0)
    for i in range(5):
        p = zeros / f"zero_{i}.tmp"
        write_file(p, 0, rng, sparse=False)
        record(p, "file", 0, size_class="zero")

    # Large + huge sparse files (logical >> allocated).
    for cls in ("large", "huge_sparse"):
        if cls == "huge_sparse" and not cfg["huge"]:
            continue
        p = special / f"{cls}.bin"
        write_file(p, SIZE_CLASSES[cls], rng, sparse=True)
        record(p, "file", SIZE_CLASSES[cls], size_class=cls, sparse=True)

    # Deep path: total path length > 260 chars (Windows MAX_PATH territory).
    deep = special
    for level in range(14):
        deep = deep / f"deep_level_{level:02d}_padding_padding"
    deep.mkdir(parents=True, exist_ok=True)
    # Record each intermediate dir so dir counts stay exact.
    cursor = special
    for level in range(14):
        cursor = cursor / f"deep_level_{level:02d}_padding_padding"
        record(cursor, "dir", 0, note="deep path")
    deep_file = deep / "bottom.txt"
    write_file(deep_file, 1234, rng, sparse=False)
    record(deep_file, "file", 1234, size_class="small",
           note="path length > 260 from tree root",
           rel_path_length=len(str(deep_file.relative_to(out))))

    # Hardlink pair: same inode, two names. Allocated/logical must count once
    # in unique totals, twice in apparent totals.
    orig = special / "hardlink_original.bin"
    write_file(orig, 8192, rng, sparse=False)
    record(orig, "file", 8192, size_class="small", link_group="hl1")
    link = special / "hardlink_alias.bin"
    try:
        os.link(orig, link)
        record(link, "hardlink", 8192, size_class="small", link_group="hl1",
               note="same inode as hardlink_original.bin")
    except OSError as exc:
        skipped.append({"path": str(link.relative_to(out)), "kind": "hardlink",
                        "reason": str(exc)})

    # Symlinks: to a file, to a dir, and dangling. Scanners must treat them as
    # leaves and never follow (cycle safety).
    for name, target in [
        ("symlink_to_file", "hardlink_original.bin"),
        ("symlink_to_dir", "only_zeros"),
        ("symlink_dangling", "does_not_exist.bin"),
    ]:
        p = special / name
        try:
            os.symlink(target, p)
            record(p, "symlink", 0, note=f"-> {target}; leaf, never follow")
        except OSError as exc:
            skipped.append({"path": str(p.relative_to(out)), "kind": "symlink",
                            "reason": str(exc)})

    # Case-sensitivity pair (distinct on Linux, same file on default NTFS —
    # manifest flags it; on Windows generation the second write overwrites).
    for name in ("CaseFile.txt", "casefile.txt"):
        p = special / name
        if p.exists() and name == "casefile.txt":
            skipped.append({"path": str(p.relative_to(out)), "kind": "file",
                            "reason": "case-insensitive filesystem merged pair"})
            continue
        write_file(p, 55, rng, sparse=False)
        record(p, "file", 55, size_class="tiny", note="case pair")

    (out / MARKER).write_text(f"{SCHEMA} seed={seed} scale={scale}\n")
    # Marker is inside the tree, so it is part of ground truth.
    marker_path = out / MARKER
    record(marker_path, "file", marker_path.stat().st_size, size_class="tiny",
           note="generator marker")

    return build_manifest(out, seed, scale, entries, skipped)


def build_manifest(out: Path, seed: int, scale: str,
                   entries: list[dict], skipped: list[dict]) -> dict:
    files = [e for e in entries if e["kind"] in ("file", "hardlink")]
    dirs = [e for e in entries if e["kind"] == "dir"]
    symlinks = [e for e in entries if e["kind"] == "symlink"]

    apparent = sum(e["logical_bytes"] for e in files)
    # Unique: count each link_group once; ungrouped files count themselves.
    seen_groups: set[str] = set()
    unique = 0
    unique_files = 0
    for e in files:
        group = e.get("link_group")
        if group:
            if group in seen_groups:
                continue
            seen_groups.add(group)
        unique += e["logical_bytes"]
        unique_files += 1

    by_ext: dict[str, dict] = {}
    for e in files:
        ext = Path(e["path"]).suffix.lower() or "(none)"
        bucket = by_ext.setdefault(ext, {"count": 0, "logical_bytes": 0})
        bucket["count"] += 1
        bucket["logical_bytes"] += e["logical_bytes"]

    top_level: dict[str, dict] = {}
    for e in files:
        top = Path(e["path"]).parts[0]
        bucket = top_level.setdefault(top, {"count": 0, "logical_bytes": 0})
        bucket["count"] += 1
        bucket["logical_bytes"] += e["logical_bytes"]

    largest = sorted(files, key=lambda e: -e["logical_bytes"])[:20]

    return {
        "schema": SCHEMA,
        "seed": seed,
        "scale": scale,
        "root_name": out.name,
        "totals": {
            "file_entries": len(files),          # names on disk (incl. hardlink alias)
            "unique_files": unique_files,        # inodes/records
            "dir_count": len(dirs),
            "symlink_count": len(symlinks),
            "item_count": len(files) + len(dirs) + len(symlinks),
            "logical_bytes_apparent": apparent,  # hardlink counted per name
            "logical_bytes_unique": unique,      # hardlink counted once
            "zero_byte_files": sum(1 for e in files if e["logical_bytes"] == 0),
        },
        "by_extension": dict(sorted(by_ext.items())),
        "by_top_level": dict(sorted(top_level.items())),
        "largest_20": [{"path": e["path"], "logical_bytes": e["logical_bytes"]}
                       for e in largest],
        "entries": sorted(entries, key=lambda e: e["path"]),
        "skipped": skipped,
    }


def verify(manifest_path: Path) -> int:
    """Re-walk the tree and check it still matches the manifest exactly."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    root = manifest_path.parent / manifest["root_name"]
    if not root.is_dir():
        print(f"FAIL: tree root not found: {root}")
        return 1

    found: dict[str, dict] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        for name in dirnames:
            p = Path(dirpath) / name
            rel = str(p.relative_to(root))
            kind = "symlink" if p.is_symlink() else "dir"
            found[rel] = {"kind": kind, "logical_bytes": 0}
        for name in filenames:
            p = Path(dirpath) / name
            rel = str(p.relative_to(root))
            if p.is_symlink():
                found[rel] = {"kind": "symlink", "logical_bytes": 0}
            else:
                found[rel] = {"kind": "file",
                              "logical_bytes": p.stat().st_size}

    expected = {e["path"]: e for e in manifest["entries"]}
    errors: list[str] = []
    for rel, exp in expected.items():
        got = found.get(rel)
        if got is None:
            errors.append(f"missing: {rel}")
            continue
        exp_kind = "file" if exp["kind"] == "hardlink" else exp["kind"]
        if got["kind"] != exp_kind:
            errors.append(f"kind mismatch {rel}: manifest {exp_kind}, disk {got['kind']}")
        if exp_kind == "file" and got["logical_bytes"] != exp["logical_bytes"]:
            errors.append(
                f"size mismatch {rel}: manifest {exp['logical_bytes']}, "
                f"disk {got['logical_bytes']}")
    for rel in found:
        if rel not in expected:
            errors.append(f"unexpected extra: {rel}")

    # Hardlink identity: alias and original must share an inode.
    hl = [e for e in manifest["entries"] if e.get("link_group") == "hl1"]
    if len(hl) == 2:
        inodes = {(root / e["path"]).stat().st_ino for e in hl}
        if len(inodes) != 1:
            errors.append("hardlink pair no longer shares an inode")

    totals = manifest["totals"]
    disk_files = [v for v in found.values() if v["kind"] == "file"]
    disk_apparent = sum(v["logical_bytes"] for v in disk_files)
    if disk_apparent != totals["logical_bytes_apparent"]:
        errors.append(
            f"apparent total mismatch: manifest {totals['logical_bytes_apparent']}, "
            f"disk {disk_apparent}")
    if len(disk_files) != totals["file_entries"]:
        errors.append(
            f"file count mismatch: manifest {totals['file_entries']}, "
            f"disk {len(disk_files)}")

    if errors:
        print(f"FAIL ({len(errors)} problems):")
        for err in errors[:20]:
            print(f"  {err}")
        return 1
    digest = hashlib.sha256(
        json.dumps(totals, sort_keys=True).encode()).hexdigest()[:16]
    print(f"OK: tree matches manifest exactly "
          f"({totals['file_entries']} file entries, {totals['dir_count']} dirs, "
          f"{totals['symlink_count']} symlinks, "
          f"apparent {totals['logical_bytes_apparent']} B, "
          f"unique {totals['logical_bytes_unique']} B, totals-hash {digest})")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="directory to create the tree in")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scale", choices=sorted(SCALES), default="default")
    parser.add_argument("--force", action="store_true",
                        help="replace an existing tree (only if it has our marker)")
    parser.add_argument("--verify", type=Path, metavar="MANIFEST",
                        help="verify an existing tree against its manifest and exit")
    args = parser.parse_args(argv)

    if args.verify:
        return verify(args.verify)
    if not args.out:
        parser.error("--out is required (or use --verify)")

    out = args.out
    if out.exists() and any(out.iterdir()):
        if not (args.force and (out / MARKER).exists()):
            print(f"refusing: {out} exists and is not empty "
                  f"(use --force only on a previous gen_test_tree output)")
            return 2
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)

    manifest = generate(out, args.seed, args.scale)
    manifest_path = out.parent / f"{out.name}.manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False),
                             encoding="utf-8")
    t = manifest["totals"]
    print(f"tree:     {out}")
    print(f"manifest: {manifest_path}")
    print(f"files={t['file_entries']} unique={t['unique_files']} "
          f"dirs={t['dir_count']} symlinks={t['symlink_count']} "
          f"apparent={t['logical_bytes_apparent']}B "
          f"unique_bytes={t['logical_bytes_unique']}B "
          f"skipped={len(manifest['skipped'])}")
    return verify(manifest_path)


if __name__ == "__main__":
    sys.exit(main())
