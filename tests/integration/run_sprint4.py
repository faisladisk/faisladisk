#!/usr/bin/env python3
"""FaislaDisk Sprint 4 integration QA (Windows FFI enumeration lane).

Checks current binary behaviour; allocated-on-disk fields are PENDING
(not FAIL) until FFI enumeration lands, then validated strictly.
Stdlib only. Writes RESULTS_SPRINT4.md next to this script.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIN = ROOT / "app" / "faisladisk"
RESULTS = Path(__file__).with_name("RESULTS_SPRINT4.md")
checks = []

def record(name, status, detail):
    checks.append((name, status, detail)); print(f"[{status}] {name}: {detail}")

def run(args, timeout=120):
    p = subprocess.run([str(BIN)] + args, capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr

def main():
    if not BIN.exists():
        record("binary exists", "FAIL", f"{BIN} missing"); return finish()
    record("binary exists", "PASS", f"{BIN.stat().st_size} bytes")

    rc, out, err = run(["--version"])
    record("--version", "PASS" if rc == 0 and "faisladisk" in out else "FAIL", out.strip() or err.strip())
    rc, out, err = run(["--help"])
    record("--help", "PASS" if rc == 0 and "scan" in out else "FAIL", f"rc={rc}")

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "a.bin").write_bytes(b"x" * 5000)
        (t / "sub").mkdir(); (t / "sub" / "b.txt").write_bytes(b"y" * 100)
        (t / "empty").write_bytes(b"")
        try: os.link(t / "a.bin", t / "a-hard.bin")
        except OSError: pass
        try: os.symlink(t / "a.bin", t / "a-link")
        except OSError: pass

        rc, out, err = run(["scan", str(t), "--top", "10"])
        ok = rc == 0 and "files=" in out and "Read-only" in out
        record("scan human", "PASS" if ok else "FAIL", f"rc={rc} " + (re.search(r"files=\d+.*", out).group(0) if "files=" in out else out[:120]))

        rc, out, err = run(["scan", str(t), "--top", "10", "--json"])
        try:
            doc = json.loads(out); rows = doc.get("rows", [])
            record("scan --json pure + schema", "PASS" if doc.get("schema") == "faisladisk.export/1" and err == "" else "FAIL",
                   f"schema={doc.get('schema')} rows={len(rows)} stderr={len(err)}B")
        except Exception as e:
            rows = []; record("scan --json pure + schema", "FAIL", str(e)); doc = {}

        # Allocated fields: pending detection vs strict validation
        alloc = [r.get("allocated_bytes") for r in rows]
        source = doc.get("scan", {}).get("allocated_source")
        ffi_src = any(re.search(r"GetFileInformationByHandleEx|FileIdExtdDirectoryInfo|FindFirstFileEx|allocated_source",
                                f.read_text(errors="ignore")) for f in (ROOT / "app").glob("*.blood"))
        if rows and all(a == 0 for a in alloc) and source in (None, "unknown"):
            record("allocated_bytes populated (FFI)", "PENDING",
                   f"all {len(alloc)} rows allocated_bytes=0 (unknown, not fabricated); allocated_source unknown/absent; FFI in app source={ffi_src}")
        elif rows and any((a or 0) > 0 for a in alloc):
            bad = [r for r in rows if r.get("logical_bytes", 0) > 0 and not (r.get("allocated_bytes", 0) > 0)]
            record("allocated_bytes populated (FFI)", "PASS" if not bad else "FAIL",
                   f"allocated={alloc} source={source} rows missing allocated={len(bad)}")
            record("allocated_source labelled", "PASS" if source else "FAIL", f"allocated_source={source}")
        else:
            record("allocated_bytes populated (FFI)", "FAIL", f"rows={len(rows)} allocated={alloc}")

        rc, out, err = run(["scan", str(t), "--lang", "ur", "--top", "5"])
        record("scan --lang ur", "PASS" if rc == 0 and ("cheezein" in out or "Jaanch" in out) else "FAIL", f"rc={rc}")
        rc, out, err = run(["scan", str(t), "--quiet", "--top", "5"])
        record("scan --quiet stderr clean", "PASS" if rc == 0 and err == "" else "FAIL", f"rc={rc} stderr={len(err)}B")
        for cmd in ("largest", "types"):
            rc, out, err = run([cmd, str(t)])
            record(f"{cmd} command", "PASS" if rc == 0 and out.strip() else "FAIL", f"rc={rc}")

        # Error paths: all must rc=2 with named error, no crash
        errors = [
            ([], "no args"), (["scan"], "scan no path"), (["bogus"], "unknown command"),
            (["scan", str(t), "--bogus"], "unknown flag"),
            (["scan", str(t), "--top", "abc"], "--top abc"),
            (["scan", str(t), "--top", "0"], "--top 0"),
            (["scan", str(t), "--top", "-5"], "--top -5"),
            (["scan", str(t), "--top"], "--top missing value"),
            (["scan", str(t), "--lang", "xx"], "--lang xx"),
            (["scan", "/nonexistent-faisladisk-xyz"], "nonexistent path"),
            (["largest", "/nonexistent-faisladisk-xyz"], "largest nonexistent"),
            (["types", "/nonexistent-faisladisk-xyz"], "types nonexistent"),
            (["scan", str(t / "a.bin")], "file as path (rc 0 or 2, no crash)"),
        ]
        for args, name in errors:
            rc, out, err = run(args)
            if "file as path" in name:
                record(f"error: {name}", "PASS" if rc in (0, 2) else "FAIL", f"rc={rc}")
            else:
                record(f"error: {name}", "PASS" if rc == 2 and (err.strip() or out.strip()) else "FAIL",
                       f"rc={rc} msg={(err or out).strip()[:80]}")
    return finish()

def finish():
    p = sum(s == "PASS" for _, s, _ in checks); f = sum(s == "FAIL" for _, s, _ in checks)
    pend = sum(s == "PENDING" for _, s, _ in checks)
    lines = ["# Sprint 4 QA results", "",
             f"**{p} PASS, {f} FAIL, {pend} PENDING** (Linux VM binary; Windows FFI/N4200 proof is CI + retest)", "",
             "| Check | Status | Detail |", "|---|---|---|"]
    lines += [f"| {n} | {s} | {d.replace('|','/')} |" for n, s, d in checks]
    lines += ["", "PENDING = allocated-on-disk not yet wired (allocated_bytes=0 = unknown, never fabricated).",
              "Re-run after FFI enumeration lands: allocated checks flip to strict PASS/FAIL automatically."]
    RESULTS.write_text("\n".join(lines) + "\n")
    print(f"\n{p} PASS, {f} FAIL, {pend} PENDING -> {RESULTS}")
    return 1 if f else 0

if __name__ == "__main__":
    sys.exit(main())
