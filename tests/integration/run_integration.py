#!/usr/bin/env python3
"""FaislaDisk Sprint 1 integration QA + benchmark baseline (Lane 6).

Generates seeded synthetic trees (tests/gen_test_tree.py) in /tmp, walks them
with an in-script Python oracle, and checks counts / unique / apparent totals
against the generator manifest EXACTLY (synthetic parity has no tolerance,
per tests/TEST_PLAN.md principle 5 and bench/BENCHMARK.md parity gate).

If a Blood walker binary appears under spikes/walk/ during the run it is
executed against the default tree and its output compared opportunistically
(exit code + expected totals present in stdout); absence is recorded, not
treated as failure of this lane.

Benchmarks time the oracle walk via bench/bench_harness.py (warm, median of
5). These numbers are a Linux-VM baseline ONLY -- not the Pentium N4200
reference hardware, and they support no speed claim.

Usage:
    python3 run_integration.py [--seed 42] [--blood-wait 20] [--keep]
    python3 run_integration.py --oracle-only <tree>   # JSON totals, for bench

Exit code 0 iff every check PASSes (Blood-walker absence = SKIP, not FAIL).
Trees are deleted afterwards unless --keep.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent  # ~/workspace/faisladisk
GEN = ROOT / "tests" / "gen_test_tree.py"
HARNESS = ROOT / "bench" / "bench_harness.py"
BLOOD_DIR = ROOT / "spikes" / "walk"


# ---------------------------------------------------------------- oracle ---
def oracle_walk(root: Path) -> dict:
    """Reference walk: never follow symlinks; hardlinks deduped by inode.

    apparent = every file name counted; unique = each (dev, inode) once.
    Allocated from st_blocks*512 where available (Linux), else None.
    """
    files = dirs = symlinks = zero = 0
    apparent = unique = 0
    alloc_apparent = alloc_unique = 0
    alloc_known = True
    seen: set[tuple[int, int]] = set()
    stack = [root]
    while stack:
        current = stack.pop()
        with os.scandir(current) as it:
            for entry in it:
                st = entry.stat(follow_symlinks=False)
                if entry.is_symlink():
                    symlinks += 1
                elif entry.is_dir(follow_symlinks=False):
                    dirs += 1
                    stack.append(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    files += 1
                    apparent += st.st_size
                    if st.st_size == 0:
                        zero += 1
                    blocks = getattr(st, "st_blocks", None)
                    if blocks is None:
                        alloc_known = False
                        alloc = 0
                    else:
                        alloc = blocks * 512
                    alloc_apparent += alloc
                    key = (st.st_dev, st.st_ino)
                    if key not in seen:
                        seen.add(key)
                        unique += st.st_size
                        alloc_unique += alloc
                # other kinds (fifo/socket/device): not in fixture, ignored
    return {
        "file_entries": files,
        "unique_files": len(seen),
        "dir_count": dirs,
        "symlink_count": symlinks,
        "item_count": files + dirs + symlinks,
        "logical_bytes_apparent": apparent,
        "logical_bytes_unique": unique,
        "zero_byte_files": zero,
        "allocated_bytes_apparent": alloc_apparent if alloc_known else None,
        "allocated_bytes_unique": alloc_unique if alloc_known else None,
    }


# ---------------------------------------------------------------- checks ---
class Checks:
    def __init__(self) -> None:
        self.rows: list[dict] = []

    def add(self, name: str, ok: bool | None, detail: str) -> None:
        status = "PASS" if ok else ("SKIP" if ok is None else "FAIL")
        self.rows.append({"check": name, "status": status, "detail": detail})
        print(f"[{status}] {name}: {detail}")

    @property
    def failed(self) -> int:
        return sum(1 for r in self.rows if r["status"] == "FAIL")


def generate(work: Path, scale: str, seed: int) -> tuple[Path, dict]:
    tree = work / f"tree_{scale}"
    proc = subprocess.run(
        [sys.executable, str(GEN), "--out", str(tree),
         "--seed", str(seed), "--scale", scale],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"gen {scale} failed:\n{proc.stdout}\n{proc.stderr}")
    manifest = json.loads(
        (work / f"tree_{scale}.manifest.json").read_text(encoding="utf-8"))
    return tree, manifest


def check_tree(checks: Checks, scale: str, tree: Path, manifest: dict) -> dict:
    expected = manifest["totals"]
    got = oracle_walk(tree)
    for key in ("file_entries", "unique_files", "dir_count", "symlink_count",
                "item_count", "logical_bytes_apparent",
                "logical_bytes_unique", "zero_byte_files"):
        checks.add(f"{scale}.{key}", got[key] == expected[key],
                   f"oracle={got[key]} manifest={expected[key]}")
    checks.add(f"{scale}.unique<=apparent",
               got["logical_bytes_unique"] <= got["logical_bytes_apparent"],
               f"unique={got['logical_bytes_unique']} "
               f"apparent={got['logical_bytes_apparent']} "
               f"(hardlink delta="
               f"{got['logical_bytes_apparent'] - got['logical_bytes_unique']})")
    checks.add(f"{scale}.skipped", len(manifest["skipped"]) == 0,
               f"generator skipped={len(manifest['skipped'])} "
               f"{manifest['skipped'] if manifest['skipped'] else ''}")
    return got


# ------------------------------------------------------------ blood walker --
def find_blood_binary() -> Path | None:
    if not BLOOD_DIR.is_dir():
        return None
    candidates = []
    for p in sorted(BLOOD_DIR.rglob("*")):
        if p.is_file() and os.access(p, os.X_OK) and p.suffix not in (
                ".py", ".md", ".blood", ".json", ".txt", ".sh"):
            candidates.append(p)
    # Prefer names that look like the walker itself.
    for pref in ("faisladisk", "walk", "walker", "main"):
        for p in candidates:
            if pref in p.name.lower():
                return p
    return candidates[0] if candidates else None


def check_blood(checks: Checks, tree: Path, manifest: dict,
                wait_seconds: int) -> dict:
    """Poll spikes/walk/ a few times; never block forever."""
    binary = find_blood_binary()
    deadline = time.monotonic() + wait_seconds
    polls = 0
    while binary is None and time.monotonic() < deadline:
        time.sleep(5)
        polls += 1
        binary = find_blood_binary()
    if binary is None:
        checks.add("blood_walker.present", None,
                   f"no executable under spikes/walk/ after {polls} extra "
                   f"polls over ~{wait_seconds}s; other lane not landed yet")
        return {"present": False, "polls": polls}
    checks.add("blood_walker.present", True, f"binary={binary}")
    try:
        proc = subprocess.run([str(binary), str(tree)], capture_output=True,
                              text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        checks.add("blood_walker.runs", False, f"{type(exc).__name__}: {exc}")
        return {"present": True, "binary": str(binary), "error": str(exc)}
    checks.add("blood_walker.runs", proc.returncode == 0,
               f"exit={proc.returncode} stdout[:200]={proc.stdout[:200]!r} "
               f"stderr[:200]={proc.stderr[:200]!r}")
    # Parse key=value output (Sprint 1 walker contract) and compare exactly;
    # fall back to substring presence if the format ever changes.
    parsed: dict[str, int] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            k, _, v = line.partition("=")
            try:
                parsed[k.strip()] = int(v.strip())
            except ValueError:
                pass
    t = manifest["totals"]
    field_map = {"files": "file_entries", "unique_files": "unique_files",
                 "dirs": "dir_count", "symlinks": "symlink_count",
                 "zero_byte_files": "zero_byte_files",
                 "logical_bytes_apparent": "logical_bytes_apparent",
                 "logical_bytes_unique": "logical_bytes_unique"}
    if parsed:
        for out_key, manifest_key in field_map.items():
            if out_key in parsed:
                checks.add(f"blood_walker.{manifest_key}",
                           parsed[out_key] == t[manifest_key],
                           f"blood={parsed[out_key]} "
                           f"manifest={t[manifest_key]}")
    else:
        for key in ("file_entries", "logical_bytes_apparent",
                    "logical_bytes_unique"):
            checks.add(f"blood_walker.output_contains.{key}",
                       str(t[key]) in proc.stdout,
                       f"expected {t[key]} in stdout (unparsed format)")
    return {"present": True, "binary": str(binary),
            "exit": proc.returncode, "parsed": parsed,
            "stdout_head": proc.stdout[:500]}


# --------------------------------------------------------------- benchmark --
def replicate_hardlinked(src: Path, dst: Path, copies: int) -> None:
    """Larger synthetic: `copies` hardlinked replicas of the default tree.

    Entry count scales x copies; unique bytes stay ~1x (same inodes) --
    exactly the hardlink-dedup stress a walk must handle. Cheap on disk.
    """
    for i in range(copies):
        replica = dst / f"replica_{i:02d}"
        for dirpath, dirnames, filenames in os.walk(src, followlinks=False):
            rel = Path(dirpath).relative_to(src)
            (replica / rel).mkdir(parents=True, exist_ok=True)
            for name in dirnames:
                p = Path(dirpath) / name
                if p.is_symlink():
                    target = os.readlink(p)
                    link = replica / rel / name
                    if not link.exists() and not link.is_symlink():
                        os.symlink(target, link)
            for name in filenames:
                p = Path(dirpath) / name
                link = replica / rel / name
                if p.is_symlink():
                    if not link.exists() and not link.is_symlink():
                        os.symlink(os.readlink(p), link)
                elif not link.exists():
                    os.link(p, link)


def bench(checks: Checks, work: Path, label: str, tree: Path,
          runs: int = 5, command: list[str] | None = None) -> dict:
    out_json = work / f"bench_{label}.json"
    cmd = command or [sys.executable, str(Path(__file__).resolve()),
                      "--oracle-only", str(tree)]
    proc = subprocess.run(
        [sys.executable, str(HARNESS), "--runs", str(runs), "--warmup", "1",
         "--mode", "warm", "--label", label,
         "--note", "Linux VM baseline, NOT N4200, no speed claim",
         "--json-out", str(out_json), "--", *cmd],
        capture_output=True, text=True)
    if proc.returncode != 0 or not out_json.exists():
        checks.add(f"bench.{label}", False,
                   f"harness exit={proc.returncode} "
                   f"stderr[:300]={proc.stderr[:300]!r}")
        return {"label": label, "error": proc.stderr[:500]}
    data = json.loads(out_json.read_text(encoding="utf-8"))
    # Harness schema: tolerate either flat or nested-per-tool layouts.
    tool = data
    for key in ("tools", "results", "runs_summary"):
        if isinstance(data.get(key), list) and data[key]:
            tool = data[key][0]
            break
        if isinstance(data.get(key), dict):
            tool = next(iter(data[key].values()), data)
            break
    stats = tool.get("stats") or tool.get("summary") or tool
    median = stats.get("median_s") or stats.get("median") or stats.get("median_seconds")
    checks.add(f"bench.{label}", median is not None,
               f"median={median}s raw_keys={sorted(stats)[:12]}")
    return {"label": label, "tree": str(tree), "harness": data,
            "median_s": median}


# ------------------------------------------------------------------- main --
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--blood-wait", type=int, default=20,
                    help="seconds to poll for spikes/walk/ binary")
    ap.add_argument("--keep", action="store_true",
                    help="keep /tmp trees (default: clean up)")
    ap.add_argument("--oracle-only", type=Path, default=None,
                    help="walk one tree, print JSON totals, exit")
    ap.add_argument("--json-out", type=Path, default=None,
                    help="write full results JSON here")
    args = ap.parse_args()

    if args.oracle_only is not None:
        print(json.dumps(oracle_walk(args.oracle_only), sort_keys=True))
        return 0

    work = Path(f"/tmp/fd_integration_{os.getpid()}")
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    checks = Checks()
    results: dict = {"seed": args.seed, "work": str(work), "trees": {}}
    try:
        trees: dict[str, tuple[Path, dict]] = {}
        for scale in ("small", "default"):
            tree, manifest = generate(work, scale, args.seed)
            trees[scale] = (tree, manifest)
            got = check_tree(checks, scale, tree, manifest)
            results["trees"][scale] = {
                "manifest_totals": manifest["totals"], "oracle": got}

        # Benchmark baseline: default tree, then 10x hardlinked replica.
        default_tree, default_manifest = trees["default"]
        benches = [bench(checks, work, "oracle_default_979", default_tree)]
        big = work / "tree_big10x"
        replicate_hardlinked(default_tree, big, copies=10)
        big_got = oracle_walk(big)
        t = default_manifest["totals"]
        checks.add("big10x.file_entries",
                   big_got["file_entries"] == t["file_entries"] * 10,
                   f"oracle={big_got['file_entries']} "
                   f"expected={t['file_entries'] * 10}")
        checks.add("big10x.apparent",
                   big_got["logical_bytes_apparent"]
                   == t["logical_bytes_apparent"] * 10,
                   f"oracle={big_got['logical_bytes_apparent']} "
                   f"expected={t['logical_bytes_apparent'] * 10}")
        checks.add("big10x.unique_unchanged",
                   big_got["logical_bytes_unique"]
                   == t["logical_bytes_unique"],
                   f"oracle={big_got['logical_bytes_unique']} "
                   f"expected={t['logical_bytes_unique']} "
                   f"(all replicas share inodes)")
        results["trees"]["big10x"] = {"oracle": big_got}
        benches.append(bench(checks, work, "oracle_big10x_9790", big))
        results["benchmarks"] = benches

        # Blood walker last: gives the parallel lane maximum time to land.
        results["blood_walker"] = check_blood(
            checks, default_tree, default_manifest, args.blood_wait)
        if results["blood_walker"].get("present"):
            binary = results["blood_walker"]["binary"]
            benches.append(bench(
                checks, work, "blood_walker_default_979", default_tree,
                command=[binary, str(default_tree)]))
            benches.append(bench(
                checks, work, "blood_walker_big10x_9790", big,
                command=[binary, str(big)]))
            results["benchmarks"] = benches
    finally:
        results["checks"] = checks.rows
        results["failed"] = checks.failed
        if args.json_out:
            args.json_out.write_text(
                json.dumps(results, indent=2, default=str), encoding="utf-8")
        if args.keep:
            print(f"kept: {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)
            print(f"cleaned: {work}")
    passed = sum(1 for r in checks.rows if r["status"] == "PASS")
    skipped = sum(1 for r in checks.rows if r["status"] == "SKIP")
    print(f"TOTAL: {passed} PASS, {checks.failed} FAIL, {skipped} SKIP")
    return 1 if checks.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
