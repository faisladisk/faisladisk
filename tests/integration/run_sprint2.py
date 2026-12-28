#!/usr/bin/env python3
"""FaislaDisk Sprint 2 integration QA.

Polls for the Lane-4-updated app/faisladisk binary, then verifies the merged
scan end-to-end against deterministic synthetic trees (gen_test_tree.py
manifests are ground truth). Writes RESULTS_SPRINT2.md next to this script.
Stdlib only. Cleans its /tmp trees unless --keep.
"""
import argparse, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "app" / "faisladisk"
BASELINE_SIZE = 164256          # Sprint 1 stub binary
BASELINE_MTIME = 1798479159     # 2026-12-28 17:32:39 UTC, Sprint 1 stub binary
RESULTS = Path(__file__).with_name("RESULTS_SPRINT2.md")

checks = []  # (name, status PASS/FAIL/SKIP, detail)

def record(name, ok, detail, skip=False):
    status = "SKIP" if skip else ("PASS" if ok else "FAIL")
    checks.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")
    return ok

def run(args, timeout=120):
    p = subprocess.run([str(BIN)] + args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr

def numbers_in(text):
    """All integers in text, comma-grouped or plain."""
    return {int(m.replace(",", "")) for m in re.findall(r"\d{1,3}(?:,\d{3})+|\d+", text)}

def flatten(obj, out=None):
    out = [] if out is None else out
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.append(k); flatten(v, out)
    elif isinstance(obj, list):
        for v in obj: flatten(v, out)
    else:
        out.append(obj)
    return out

def poll_binary(wait_s):
    start = time.time(); seen = []
    while True:
        if BIN.exists():
            st = BIN.stat(); seen.append((int(st.st_mtime), st.st_size))
            if st.st_size != BASELINE_SIZE or st.st_mtime > BASELINE_MTIME + 120:
                return True, f"updated binary size={st.st_size} mtime={int(st.st_mtime)} after {time.time()-start:.0f}s poll"
        if time.time() - start >= wait_s:
            return False, f"no update within {wait_s}s; observed (mtime,size)={seen[-1] if seen else 'missing'} baseline size={BASELINE_SIZE}"
        time.sleep(5)

def gen_tree(scale, out):
    if out.exists(): shutil.rmtree(out)
    manifest = Path(str(out) + "_manifest.json")
    if manifest.exists(): manifest.unlink()
    p = subprocess.run([sys.executable, str(ROOT/"tests/gen_test_tree.py"),
                        "--out", str(out), "--seed", "42", "--scale", scale],
                       capture_output=True, text=True, timeout=300)
    if p.returncode != 0:
        raise RuntimeError(f"gen {scale} failed: {p.stdout} {p.stderr}")
    # manifest sits beside the tree; find it
    for cand in [manifest, Path(str(out)+".json"), out.parent/(out.name+"_manifest.json")]:
        if cand.exists(): return json.loads(cand.read_text()), cand
    found = sorted(out.parent.glob(out.name + "*.json"))
    if found: return json.loads(found[0].read_text()), found[0]
    raise RuntimeError(f"manifest not found for {out}: {p.stdout}")

def manifest_totals(m):
    # tolerate schema variants from Sprint 1 generator
    def pick(*keys):
        for k in keys:
            if k in m: return m[k]
            for sub in m.values():
                if isinstance(sub, dict) and k in sub: return sub[k]
        return None
    return {
        "files": pick("file_entries", "files", "file_count"),
        "unique_files": pick("unique_files", "unique_file_count"),
        "dirs": pick("dirs", "dir_count", "directories"),
        "apparent": pick("apparent_bytes", "logical_bytes_apparent", "apparent"),
        "unique": pick("unique_bytes", "logical_bytes_unique", "unique"),
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-seconds", type=int, default=240)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()

    updated, detail = poll_binary(a.wait_seconds)
    record("binary updated by Lane 4", updated, detail)
    if BIN.exists():
        record("binary executable", os.access(BIN, os.X_OK), f"size={BIN.stat().st_size}")

    rc, out, err = run(["--version"])
    record("--version", rc == 0 and "faisladisk" in out.lower(), f"rc={rc} out={out.strip()!r}")
    rc, out, err = run(["--help"])
    record("--help", rc == 0 and "scan" in out.lower(), f"rc={rc} bytes={len(out)}")

    trees = {}
    try:
        for scale in ("small", "default"):
            tree = Path(f"/tmp/fd_s2_{scale}")
            manifest, mpath = gen_tree(scale, tree)
            tot = manifest_totals(manifest); trees[scale] = (tree, tot, mpath)
            rc, out, err = run(["scan", str(tree)])
            nums = numbers_in(out + err)
            present = {k: (v in nums if isinstance(v, int) else None) for k, v in tot.items()}
            ok = rc == 0 and "not implemented" not in (out+err).lower() and \
                 present.get("apparent") and present.get("unique") and present.get("files")
            record(f"scan {scale} totals vs manifest", bool(ok),
                   f"rc={rc} manifest={tot} present_in_output={present} out_head={out[:200]!r} err_head={err[:120]!r}")

        tree, tot, _ = trees["default"]
        rc, out, err = run(["scan", str(tree), "--json"])
        try:
            doc = json.loads(out); flat = flatten(doc)
            fields_ok = any(isinstance(x, str) and "faisladisk" in x.lower() for x in flat)
            # export/1 schema carries drive.used_bytes; explicit unique/apparent
            # totals may or may not be present — report which.
            used = doc.get("scan", {}).get("drive", {}).get("used_bytes") if isinstance(doc, dict) else None
            explicit = tot["unique"] in flat and tot["apparent"] in flat
            totals_ok = explicit or used in (tot["unique"], tot["apparent"])
            record("scan --json parse + fields", rc == 0 and fields_ok and totals_ok,
                   f"rc={rc} schema={doc.get('schema') if isinstance(doc,dict) else '?'} tool_field={fields_ok} drive.used_bytes={used} manifest_unique={tot['unique']} manifest_apparent={tot['apparent']} explicit_totals_present={explicit} rows={len(doc.get('rows',[])) if isinstance(doc,dict) else '?'}")
        except Exception as e:
            record("scan --json parse + fields", False, f"rc={rc} json error={e} out_head={out[:200]!r}")

        urdu_markers = ["mehfooz", "jaanch", "delete na", "khali", "faisla", "kul ", "filein", "jagah"]
        ur_ok, ur_detail = False, ""
        for variant in (["scan", str(tree), "--lang", "ur"],
                        ["scan", str(tree), "--lang", "ur-roman"],
                        ["--lang", "ur", "scan", str(tree)]):
            rc, out, err = run(variant)
            hits = [m for m in urdu_markers if m in (out+err).lower()]
            ur_detail += f"{variant[0]}..{variant[-1]} rc={rc} markers={hits}; "
            if rc == 0 and hits and "not implemented" not in (out+err).lower():
                ur_ok = True; break
        record("scan --lang ur Roman Urdu output", ur_ok, ur_detail)

        for cmd in ("largest", "types"):
            rc, out, err = run([cmd, str(tree)])
            not_impl = "not implemented" in (out+err).lower() or "planned" in (out+err).lower()
            if not_impl:
                record(f"{cmd} command", False, f"not implemented yet rc={rc} out={out.strip()[:120]!r}", skip=True)
            else:
                record(f"{cmd} command", rc == 0 and len(out.strip()) > 0,
                       f"rc={rc} out_head={out[:200]!r} err_head={err[:120]!r}")

        for name, args, want in [
            ("no args exit code", [], 2),
            ("scan without path exit code", ["scan"], 2),
            ("unknown flag exit code", ["scan", str(tree), "--bogus"], 2),
            ("unknown command exit code", ["frobnicate"], 2),
        ]:
            rc, out, err = run(args)
            record(name, rc == want, f"rc={rc} want={want} err_head={err[:120]!r}")
        rc, out, err = run(["scan", "/tmp/fd_s2_does_not_exist_xyz"])
        record("scan nonexistent path", rc != 0 and len((out+err).strip()) > 0,
               f"rc={rc} out={out.strip()[:120]!r} err={err.strip()[:160]!r}")

        # benchmark: median of 5 via bench harness
        bench_json = Path("/tmp/fd_s2_bench.json")
        p = subprocess.run([sys.executable, str(ROOT/"bench/bench_harness.py"),
                            "--runs", "5", "--mode", "warm", "--label", "faisladisk-scan-default",
                            "--json-out", str(bench_json), "--",
                            str(BIN), "scan", str(tree)],
                           capture_output=True, text=True, timeout=300)
        try:
            b = json.loads(bench_json.read_text())
            flat = flatten(b)
            med = next((b[k] for k in b if "median" in k.lower()), None) if isinstance(b, dict) else None
            if med is None:  # nested
                def find(o):
                    if isinstance(o, dict):
                        for k, v in o.items():
                            if "median" in k.lower() and isinstance(v, (int, float)): return v
                            r = find(v)
                            if r is not None: return r
                    elif isinstance(o, list):
                        for v in o:
                            r = find(v)
                            if r is not None: return r
                    return None
                med = find(b)
            record("benchmark scan default median-of-5", p.returncode == 0 and med is not None,
                   f"harness_rc={p.returncode} median_s={med} (Linux VM warm, not N4200, no speed claim)")
        except Exception as e:
            record("benchmark scan default median-of-5", False,
                   f"harness_rc={p.returncode} error={e} out={p.stdout[:200]!r} err={p.stderr[:200]!r}")
    finally:
        if not a.keep:
            for scale, (tree, tot, mpath) in trees.items():
                shutil.rmtree(tree, ignore_errors=True)
                try: mpath.unlink()
                except Exception: pass

    npass = sum(1 for _, s, _ in checks if s == "PASS")
    nfail = sum(1 for _, s, _ in checks if s == "FAIL")
    nskip = sum(1 for _, s, _ in checks if s == "SKIP")
    lines = ["# FaislaDisk Sprint 2 — Integration QA Results", "",
             f"**{npass} PASS, {nfail} FAIL, {nskip} SKIP** · binary `app/faisladisk`"
             f" size={BIN.stat().st_size if BIN.exists() else 'missing'} · Linux VM (not N4200)", "",
             "| Check | Status | Detail |", "|---|---|---|"]
    for name, status, detail in checks:
        lines.append(f"| {name} | {status} | {detail.replace('|','/')} |")
    lines += ["", "Ground truth: `tests/gen_test_tree.py` seed 42 manifests (small + default).",
              "Benchmark via `bench/bench_harness.py`, warm, median of 5, startup included.",
              "Synthetic trees in /tmp cleaned after run." if not a.keep else "Trees kept (--keep)."]
    RESULTS.write_text("\n".join(lines) + "\n")
    print(f"\n{npass} PASS, {nfail} FAIL, {nskip} SKIP -> {RESULTS}")
    return 1 if nfail else 0

if __name__ == "__main__":
    sys.exit(main())
