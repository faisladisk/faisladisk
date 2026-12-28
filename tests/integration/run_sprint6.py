#!/usr/bin/env python3
"""FaislaDisk Sprint 6 QA: --fast/--standard behaviour + parity checks.
Spec: src/cli/CLI_SPEC.md 1.3 - --fast without admin/NTFS falls back to
Standard with stderr notice, exit code unaffected; mode always labelled;
--standard forces walk. Parity: fast-fallback totals must equal standard
totals exactly on a known fixture (hardlink dedup, symlink leaf).
Auto-flip: if --fast is still unknown option, those checks are PENDING.
Stdlib only. Writes RESULTS_SPRINT6.md. Exit 1 on any FAIL."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; BIN=ROOT/"app"/"faisladisk"
RESULTS=Path(__file__).with_name("RESULTS_SPRINT6.md"); checks=[]
def record(n,s,d): checks.append((n,s,d)); print(f"[{s}] {n}: {d}")
def run(a):
 p=subprocess.run([str(BIN)]+a,capture_output=True,text=True,timeout=120); return p.returncode,p.stdout,p.stderr
def totals(out):
 m=re.search(r"files=(\d+) unique_files=(\d+) dirs=(\d+) symlinks=(\d+) others=(\d+) skipped=(\d+) zero_byte_files=(\d+)",out)
 b=re.search(r"total_unique=.*?(\d+) bytes\)",out); a=re.search(r"total_apparent=.*?(\d+) bytes\)",out)
 return (tuple(map(int,m.groups())),int(b.group(1)),int(a.group(1))) if m and b and a else None
def finish():
 np=sum(s=="PASS" for _,s,_ in checks); nf=sum(s=="FAIL" for _,s,_ in checks); npend=sum(s=="PENDING" for _,s,_ in checks)
 lines=["# Sprint 6 QA results","",f"**{np} PASS, {nf} FAIL, {npend} PENDING**","","| Check | Status | Detail |","|---|---|---|"]
 lines+=[f"| {n} | {s} | {d.replace('|','/')} |" for n,s,d in checks]
 RESULTS.write_text("\n".join(lines)+"\n"); print(f"\n{np} PASS, {nf} FAIL, {npend} PENDING -> {RESULTS}")
 return 1 if nf else 0
def main():
 if not BIN.exists(): record("binary exists","FAIL",str(BIN)); return finish()
 record("binary exists","PASS",f"{BIN.stat().st_size} bytes")
 with tempfile.TemporaryDirectory() as td:
  t=Path(td); (t/"a.bin").write_bytes(b"x"*5000); (t/"sub").mkdir(); (t/"sub"/"b.txt").write_bytes(b"y"*100); (t/"empty").write_bytes(b"")
  hard=True
  try: os.link(t/"a.bin",t/"a-hard.bin")
  except OSError: hard=False
  sym=True
  try: os.symlink(t/"sub",t/"linkdir")
  except OSError: sym=False
  # ground truth: files 4 (a,hard,b,empty) unique 3, dirs 1, symlinks 1, unique bytes 5100, apparent 10100
  exp=((4,3,1,1,0,0,1),5100,10100) if hard and sym else None
  rc,out,err=run(["scan",str(t),"--top","10"])
  base=totals(out)
  record("standard scan totals vs ground truth","PASS" if rc==0 and (exp is None or base==exp) else "FAIL",f"rc={rc} totals={base} expected={exp}")
  record("mode labelled standard","PASS" if "Standard" in out or "Aam scan" in out else "FAIL",out.splitlines()[1][:100] if len(out.splitlines())>1 else out[:100])
  rc_f,out_f,err_f=run(["scan",str(t),"--top","10","--fast"])
  landed=not (rc_f==2 and "unknown option '--fast'" in err_f)
  if not landed:
   record("--fast flag landed","PENDING","unknown option '--fast' rc=2; Sprint 6 fast lane not in binary yet, re-run after merge")
   for n in ["--fast fallback notice+exit","--fast parity vs standard","--standard forces walk","--fast --json mode field","--fast+--standard conflict","bench --fast"]:
    record(n,"PENDING","awaits --fast landing")
  else:
   record("--fast flag landed","PASS",f"rc={rc_f}")
   # On Linux/non-admin/non-NTFS: fallback, notice on stderr, exit unaffected, never UAC-disable advice
   notice=bool(re.search(r"fast|admin|NTFS|Standard",err_f,re.I))
   record("--fast fallback notice+exit","PASS" if rc_f==0 and notice and "disable" not in err_f.lower() else "FAIL",f"rc={rc_f} stderr={err_f.strip()[:140]!r}")
   record("--fast parity vs standard","PASS" if totals(out_f)==base else "FAIL",f"fast={totals(out_f)} standard={base}")
   rc_s,out_s,err_s=run(["scan",str(t),"--top","10","--standard"])
   record("--standard forces walk","PASS" if rc_s==0 and totals(out_s)==base else "FAIL",f"rc={rc_s} totals={totals(out_s)} stderr={err_s.strip()[:80]!r}")
   rc_j,out_j,err_j=run(["scan",str(t),"--top","10","--fast","--json"])
   try: doc=json.loads(out_j); mode=doc.get("scan",{}).get("mode"); eng=doc.get("scan",{}).get("engine")
   except Exception: mode=eng=None
   record("--fast --json mode field","PASS" if rc_j==0 and mode in ("standard","fast") and eng else "FAIL",f"rc={rc_j} mode={mode} engine={eng} stderr={err_j.strip()[:80]!r}")
   rc_c,out_c,err_c=run(["scan",str(t),"--fast","--standard"])
   record("--fast+--standard conflict","PASS" if rc_c==2 else "FAIL",f"rc={rc_c} {(err_c or out_c).strip()[:100]} (expected rc=2 named error)")
   rc_b,out_b,err_b=run(["bench",str(t),"--runs","3","--fast"])
   record("bench --fast","PASS" if rc_b==0 and "median_ms=" in out_b else "FAIL",f"rc={rc_b} {(err_b or out_b).strip()[-120:]}")
  # parity script checks: repeated standard scans identical (race detector)
  tots=[totals(run(["scan",str(t),"--top","10"])[1]) for _ in range(3)]
  record("parity: 3x standard identical","PASS" if len(set(map(str,tots)))==1 and tots[0]==base else "FAIL",str(tots))
  rc,out,err=run(["scan",str(t),"--top","10","--json"])
  try: doc=json.loads(out); used=doc["scan"]["drive"]["used_bytes"]
  except Exception: used=None
  record("parity: JSON used_bytes == human unique","PASS" if base and used==base[1] else "FAIL",f"json used={used} human unique={base[1] if base else None}")
  for args,name in [(["scan",str(t),"--fastt"],"typo flag"),(["scan","--fast"],"fast no path"),(["largest",str(t),"--fast"],"largest --fast unknown-or-ok")]:
   rc,out,err=run(args)
   if name.startswith("largest"):
    record(f"error: {name}","PASS" if rc in (0,2) else "FAIL",f"rc={rc} (0 if supported, 2 if named unknown; never crash)")
   else:
    record(f"error: {name}","PASS" if rc==2 else "FAIL",f"rc={rc} {(err or out).strip()[:80]}")
 return finish()
if __name__=="__main__": sys.exit(main())
