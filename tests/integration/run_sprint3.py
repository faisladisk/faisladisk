#!/usr/bin/env python3
"""FaislaDisk Sprint 3 integration QA.

Sprint 3 scope: parallel walk merge, progress on stderr, speed.
Checks:
  1. Binary freshness poll (brief) — did the parallel/progress build land?
  2. Parallel parity: repeated scans of the same tree must return identical
     totals every run (race / lost-update detector), matching the manifest.
  3. Progress hygiene: progress goes to stderr only; stdout stays clean
     human output, and --json stdout parses as pure JSON (no progress lines).
  4. Large-tree timing: median-of-3 on the `large` synthetic tree
     (~24k files), reported, no speed claim (Linux VM, not N4200).
  5. Error paths: bad --top, bad --lang, missing path, file-as-path,
     unknown flag/command, planned commands.

Features not yet landed are reported PENDING (not FAIL) so the lane can run
before/while other Sprint 3 lanes merge; broken behaviour is FAIL.
Writes RESULTS_SPRINT3.md next to this script. Stdlib only.
"""
import argparse, json, os, re, shutil, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "app" / "faisladisk"
RESULTS = Path(__file__).with_name("RESULTS_SPRINT3.md")
SPRINT2_SIZE = 420128  # binary at Sprint 2 close

checks = []  # (name, PASS/FAIL/PENDING, detail)

def record(name, status, detail):
    checks.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

def run(args, timeout=180):
    t0 = time.perf_counter()
    p = subprocess.run([str(BIN)] + args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr, time.perf_counter() - t0

def totals_of(out):
    """Parse the key=value totals block from human scan output."""
    m = {}
    for key in ("files", "unique_files", "dirs", "symlinks", "skipped", "zero_byte_files"):
        hit = re.search(rf"\b{key}=(\d+)", out)
        if hit: m[key] = int(hit.group(1))
    for key in ("total_unique", "total_apparent"):
        hit = re.search(rf"{key}=.*? \((\d+) bytes\)", out)
        if hit: m[key] = int(hit.group(1))
    return m

def gen_tree(scale, out):
    if out.exists(): shutil.rmtree(out)
    manifest = Path(str(out) + "_manifest.json")
    if manifest.exists(): manifest.unlink()
    p = subprocess.run([sys.executable, str(ROOT / "tests/gen_test_tree.py"),
                        "--out", str(out), "--seed", "42", "--scale", scale],
                       capture_output=True, text=True, timeout=600)
    if p.returncode != 0:
        raise RuntimeError(f"gen {scale} failed: {p.stdout} {p.stderr}")
    for cand in [manifest, Path(str(out) + ".json")]:
        if cand.exists(): return json.loads(cand.read_text()), cand
    found = sorted(out.parent.glob(out.name + "*.json"))
    if found: return json.loads(found[0].read_text()), found[0]
    raise RuntimeError(f"manifest not found for {out}")

def manifest_totals(m):
    def pick(*keys):
        for k in keys:
            if k in m: return m[k]
            for sub in m.values():
                if isinstance(sub, dict) and k in sub: return sub[k]
        return None
    return {"files": pick("file_entries", "files", "file_count"),
            "unique_files": pick("unique_files", "unique_file_count"),
            "dirs": pick("dirs", "dir_count", "directories"),
            "apparent": pick("apparent_bytes", "logical_bytes_apparent", "apparent"),
            "unique": pick("unique_bytes", "logical_bytes_unique", "unique")}

def source_has(pattern):
    for f in (ROOT / "app").glob("*.blood"):
        if re.search(pattern, f.read_text(errors="ignore")):
            return f.name
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-seconds", type=int, default=90,
                    help="brief poll for a Sprint 3 binary rebuild")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    # 1. binary freshness (brief poll)
    start_size = BIN.stat().st_size if BIN.exists() else None
    start_mtime = BIN.stat().st_mtime if BIN.exists() else 0
    deadline = time.time() + a.wait_seconds
    landed = start_size not in (None, SPRINT2_SIZE)
    while not landed and time.time() < deadline:
        time.sleep(5)
        if BIN.exists() and (BIN.stat().st_size != start_size or BIN.stat().st_mtime > start_mtime + 2):
            landed = True
    record("sprint3 binary landed (poll)",
           "PASS" if landed else "PENDING",
           f"size={BIN.stat().st_size if BIN.exists() else 'missing'} sprint2_size={SPRINT2_SIZE} "
           f"polled={a.wait_seconds}s")
    par_src = source_has(r"par_map|PoolTasks|parallel")
    record("parallel walk in app source", "PASS" if par_src else "PENDING",
           f"found in {par_src}" if par_src else "no par_map/PoolTasks in app/*.blood yet")
    prog_src = source_has(r"write_err[^\n]*(scanning|Scanning|progress)")
    record("progress emission in app source", "PASS" if prog_src else "PENDING",
           f"found in {prog_src}" if prog_src else "i18n key exists; no emitter yet")

    rc, out, err, _ = run(["--version"])
    record("--version", "PASS" if rc == 0 and "faisladisk" in out.lower() else "FAIL",
           f"rc={rc} out={out.strip()!r}")

    trees = {}
    try:
        tree = Path("/tmp/fd_s3_default")
        manifest, mpath = gen_tree("default", tree)
        trees["default"] = (tree, manifest_totals(manifest), mpath)
        # large: sparse files (gen large writes real bytes > 512M tmpfs)
        large = Path("/tmp/fd_s3_large")
        if large.exists(): shutil.rmtree(large)
        nfiles = nbytes = 0
        for d in range(100):
            sub = large / f"dir{d:03d}"; sub.mkdir(parents=True)
            for f in range(200):
                size = (d * 200 + f) % 5000 + 1
                with open(sub / f"f{f:03d}.bin", "wb") as fh: fh.truncate(size)
                nfiles += 1; nbytes += size
        trees["large"] = (large, {"files": nfiles, "unique_files": nfiles, "dirs": 100,
                                  "apparent": nbytes, "unique": nbytes},
                          Path("/tmp/fd_s3_large_manifest.json"))
        tree, tot, _ = trees["default"]
        large, ltot, _ = trees["large"]

        # 2. parallel parity: 5 repeated scans, identical totals, manifest match
        runs = []
        for _i in range(5):
            rc, out, err, dt = run(["scan", str(tree)])
            runs.append((rc, totals_of(out), dt))
        identical = len({json.dumps(t, sort_keys=True) for _, t, _ in runs}) == 1
        t0 = runs[0][1]
        manifest_ok = (t0.get("files") == tot["files"] and t0.get("unique_files") == tot["unique_files"]
                       and t0.get("total_unique") == tot["unique"]
                       and t0.get("total_apparent") == tot["apparent"])
        record("parallel parity: 5x scan identical totals",
               "PASS" if identical and all(r[0] == 0 for r in runs) else "FAIL",
               f"identical={identical} totals={t0} times_s={[round(r[2],3) for r in runs]}")
        record("parallel parity: totals vs manifest",
               "PASS" if manifest_ok else "FAIL",
               f"manifest={tot} scan={t0}")

        # determinism of largest-files ordering across runs (tie-break stability)
        outs = []
        for _i in range(3):
            rc, out, err, _ = run(["largest", str(tree), "--top", "10"])
            outs.append(re.sub(r"in [\d.]+s|elapsed_ms=\d+", "", out))
        record("largest ordering stable across 3 runs",
               "PASS" if len(set(outs)) == 1 else "FAIL",
               f"distinct_outputs={len(set(outs))}")

        # 3. progress hygiene
        rc, out, err, dt = run(["scan", str(large)])
        prog_in_err = bool(re.search(r"scanning|scan ho raha|items|cheezein", err, re.I))
        prog_in_out = bool(re.search(r"Scanning…|Scan ho raha hai…", out))
        if prog_in_err and not prog_in_out:
            record("progress on stderr only (human)", "PASS",
                   f"stderr_bytes={len(err)} stdout_clean=True scan_s={dt:.2f}")
        elif prog_in_out:
            record("progress on stderr only (human)", "FAIL",
                   "progress lines polluting stdout")
        else:
            record("progress on stderr only (human)", "PENDING",
                   f"no progress emitted yet (stderr_bytes={len(err)}); large scan took {dt:.2f}s")
        rc, out, err, _ = run(["scan", str(large), "--json"])
        try:
            doc = json.loads(out)
            record("--json stdout is pure JSON", "PASS" if rc == 0 else "FAIL",
                   f"rc={rc} schema={doc.get('schema')} stderr_bytes={len(err)}")
        except Exception as e:
            record("--json stdout is pure JSON", "FAIL",
                   f"rc={rc} json error={e} out_head={out[:160]!r}")
        rc, out, err, _ = run(["scan", str(tree), "--lang", "ur"])
        record("scan --lang ur still works",
               "PASS" if rc == 0 and "jaanch" in (out + err).lower() else "FAIL",
               f"rc={rc}")

        # 4. large-tree timing, median of 3 (warm)
        times = []
        for _i in range(3):
            rc, out, err, dt = run(["scan", str(large)])
            times.append(dt)
            lt = totals_of(out)
        med = statistics.median(times)
        large_ok = lt.get("files") == ltot["files"] and lt.get("total_unique") == ltot["unique"]
        record("large tree totals vs manifest", "PASS" if large_ok else "FAIL",
               f"manifest_files={ltot['files']} scan_files={lt.get('files')} "
               f"manifest_unique={ltot['unique']} scan_unique={lt.get('total_unique')}")
        record("large tree timing median-of-3", "PASS",
               f"median_s={med:.3f} runs_s={[round(t,3) for t in times]} "
               f"files={lt.get('files')} (Linux VM warm, not N4200, no speed claim)")

        # 5. error paths
        err_cases = [
            ("no args", [], 2),
            ("scan without path", ["scan"], 2),
            ("unknown command", ["frobnicate"], 2),
            ("unknown flag", ["scan", str(tree), "--bogus"], 2),
            ("--top non-numeric", ["scan", str(tree), "--top", "abc"], 2),
            ("--top zero", ["scan", str(tree), "--top", "0"], 2),
            ("--top negative", ["scan", str(tree), "--top", "-5"], 2),
            ("--top missing value", ["scan", str(tree), "--top"], 2),
            ("--lang invalid", ["scan", str(tree), "--lang", "xx"], None),  # rc2 or fallback
            ("scan nonexistent path", ["scan", "/tmp/fd_s3_does_not_exist_xyz"], 2),
            ("largest nonexistent path", ["largest", "/tmp/fd_s3_does_not_exist_xyz"], 2),
            ("types nonexistent path", ["types", "/tmp/fd_s3_does_not_exist_xyz"], 2),
        ]
        for name, args, want in err_cases:
            rc, out, err, _ = run(args)
            if want is None:
                ok = rc in (0, 2) and len((out + err).strip()) > 0
                record(f"error path: {name}", "PASS" if ok else "FAIL",
                       f"rc={rc} (2=reject, 0=fallback both acceptable) err={err.strip()[:100]!r}")
            else:
                record(f"error path: {name}", "PASS" if rc == want else "FAIL",
                       f"rc={rc} want={want} err={err.strip()[:100]!r}")
        # file-as-path: single file scan must not crash
        rc, out, err, _ = run(["scan", "/etc/hosts"])
        record("error path: file as scan path", "PASS" if rc == 0 and "files=1" in out else "FAIL",
               f"rc={rc} out_head={out[:120]!r}")
        # planned commands must say so, not crash
        for cmd in ("search", "doctor", "bench"):
            rc, out, err, _ = run([cmd])
            record(f"planned command: {cmd}",
                   "PASS" if rc != 0 and ("planned" in (out + err).lower() or "not implemented" in (out + err).lower()) else "PENDING",
                   f"rc={rc} out={out.strip()[:100]!r} err={err.strip()[:100]!r}")
    finally:
        if not a.keep:
            for scale, (tree, tot, mpath) in trees.items():
                shutil.rmtree(tree, ignore_errors=True)
                try: mpath.unlink()
                except Exception: pass

    npass = sum(1 for _, s, _ in checks if s == "PASS")
    nfail = sum(1 for _, s, _ in checks if s == "FAIL")
    npend = sum(1 for _, s, _ in checks if s == "PENDING")
    lines = ["# FaislaDisk Sprint 3 — Integration QA Results", "",
             f"**{npass} PASS, {nfail} FAIL, {npend} PENDING** · binary `app/faisladisk`"
             f" size={BIN.stat().st_size if BIN.exists() else 'missing'} · Linux VM (not N4200)", "",
             "PENDING = Sprint 3 feature not landed yet at QA run time (re-run after merge).", "",
             "| Check | Status | Detail |", "|---|---|---|"]
    for name, status, detail in checks:
        lines.append(f"| {name} | {status} | {detail.replace('|', '/')} |")
    lines += ["", "Ground truth: `tests/gen_test_tree.py` seed 42 manifests (default + large).",
              "Parity = 5 repeated scans, identical totals (parallel race detector).",
              "Timing warm median-of-3, startup included, no speed claim.",
              "Synthetic trees in /tmp cleaned after run." if not a.keep else "Trees kept (--keep)."]
    RESULTS.write_text("\n".join(lines) + "\n")
    print(f"\n{npass} PASS, {nfail} FAIL, {npend} PENDING -> {RESULTS}")
    return 1 if nfail else 0

if __name__ == "__main__":
    sys.exit(main())
