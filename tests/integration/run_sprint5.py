#!/usr/bin/env python3
"""FaislaDisk Sprint 5 QA: allocated_source strict when known + doctor/bench.
Stdlib only. Writes RESULTS_SPRINT5.md. Exit 1 on any FAIL."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; BIN=ROOT/"app"/"faisladisk"
RESULTS=Path(__file__).with_name("RESULTS_SPRINT5.md"); checks=[]
KNOWN={"dir-enum-extd","dir-enum-idboth","dir-enum-full","mft","file-probe"}
def record(n,s,d): checks.append((n,s,d)); print(f"[{s}] {n}: {d}")
def run(a):
 p=subprocess.run([str(BIN)]+a,capture_output=True,text=True,timeout=120); return p.returncode,p.stdout,p.stderr
def finish():
 np=sum(s=="PASS" for _,s,_ in checks); nf=sum(s=="FAIL" for _,s,_ in checks); npend=sum(s=="PENDING" for _,s,_ in checks)
 lines=["# Sprint 5 QA results","",f"**{np} PASS, {nf} FAIL, {npend} PENDING**","","| Check | Status | Detail |","|---|---|---|"]
 lines+=[f"| {n} | {s} | {d.replace('|','/')} |" for n,s,d in checks]
 RESULTS.write_text("\n".join(lines)+"\n"); print(f"\n{np} PASS, {nf} FAIL, {npend} PENDING -> {RESULTS}")
 return 1 if nf else 0
def main():
 if not BIN.exists(): record("binary exists","FAIL",str(BIN)); return finish()
 record("binary exists","PASS",f"{BIN.stat().st_size} bytes")
 rc,out,err=run(["doctor"])
 record("doctor", "PASS" if rc==0 and "OS:" in out and "Logical CPUs:" in out and "unknown" in out else "FAIL", out.replace(chr(10)," | ")[:200])
 rc,out,err=run(["doctor","--lang","ur"])
 record("doctor --lang ur","PASS" if rc==0 and out.strip() else "FAIL",f"rc={rc}")
 for args,name in [(["doctor","extra"],"doctor extra arg"),(["bench"],"bench no path"),(["bench","/nonexistent-xyz"],"bench bad path"),(["bench","app","--runs","0"],"bench runs 0"),(["bench","app","--runs","99"],"bench runs 99"),(["bench","app","--json"],"bench --json rejected")]:
  rc,out,err=run(args); record(f"error: {name}","PASS" if rc==2 else "FAIL",f"rc={rc} {(err or out).strip()[:80]}")
 with tempfile.TemporaryDirectory() as td:
  t=Path(td); (t/"a.bin").write_bytes(b"x"*5000); (t/"sub").mkdir(); (t/"sub"/"b.txt").write_bytes(b"y"*100); (t/"empty").write_bytes(b"")
  try: os.link(t/"a.bin",t/"a-hard.bin")
  except OSError: pass
  rc,out,err=run(["bench",str(t),"--runs","3"])
  m=re.search(r"runs_ms=([\d,]+) median_ms=(\d+) items=(\d+).*items_per_sec=(\d+)",out)
  record("bench runs=3 receipt","PASS" if rc==0 and m and len(m.group(1).split(","))==3 else "FAIL",out.strip().splitlines()[-1][:160] if out.strip() else err[:120])
  rc,out,err=run(["scan",str(t),"--top","10","--json"])
  try: doc=json.loads(out); rows=doc.get("rows",[]); scan=doc.get("scan",{})
  except Exception as e: doc,rows,scan={},[],{}; record("scan --json","FAIL",str(e))
  if doc:
   src=scan.get("allocated_source"); ua=scan.get("unique_allocated_bytes")
   record("scan --json schema+stderr","PASS" if doc.get("schema")=="faisladisk.export/1" and err=="" else "FAIL",f"rows={len(rows)} stderr={len(err)}B")
   if src=="unknown":
    ok=all(r.get("allocated_bytes")==0 for r in rows) and ua==0
    record("allocated unknown honest (FFI pending)","PENDING" if ok else "FAIL",f"source=unknown unique_allocated={ua} rows alloc all zero={ok}")
   elif src in KNOWN:
    bad=[r for r in rows if r.get("logical_bytes",0)>0 and not r.get("allocated_bytes",0)>0]
    record("allocated strict when known","PASS" if not bad and ua>0 else "FAIL",f"source={src} unique_allocated={ua} bad rows={len(bad)}")
    # allocated should be cluster-ish: >= logical for non-sparse fixture rows (tolerant: allow resident small)
    record("allocated >= logical (fixture)","PASS" if all(r.get("allocated_bytes",0)>=r.get("logical_bytes",0) or r.get("logical_bytes",0)<4096 for r in rows) else "FAIL",str([(r.get('logical_bytes'),r.get('allocated_bytes')) for r in rows]))
   else:
    record("allocated_source valid enum","FAIL",f"source={src!r} not in {sorted(KNOWN|{'unknown'})}")
  rc,out,err=run(["scan",str(t),"--lang","ur","--top","5"])
  record("scan --lang ur","PASS" if rc==0 and "cheezein" in out else "FAIL",f"rc={rc}")
 return finish()
if __name__=="__main__": sys.exit(main())
