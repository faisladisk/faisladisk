#!/usr/bin/env python3
"""FaislaDisk Sprint 7 QA: MFT helper live (--fast) + search + doctor.
Auto-flip: on Linux/non-admin/non-NTFS --fast must honestly fall back
(notice on stderr, mode=standard, engine=walk, totals == standard);
those checks PASS and 'MFT helper live' is PENDING. When the helper
lands (Windows admin NTFS): mode=fast, engine=mft,
allocated_source=mft, elevated=true, totals parity vs standard strict.
Search: bare-word/glob/min-size/exclude/older-than/zero-match/errors.
Doctor: facts labelled, unknown honest, ur parity, error paths.
Stdlib only. Writes RESULTS_SPRINT7.md. Exit 1 on any FAIL."""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]; BIN=ROOT/"app"/"faisladisk"
RESULTS=Path(__file__).with_name("RESULTS_SPRINT7.md"); checks=[]
def record(n,s,d): checks.append((n,s,d)); print(f"[{s}] {n}: {d}")
def run(a,env=None):
 e=dict(os.environ); e.update(env or {})
 p=subprocess.run([str(BIN)]+a,capture_output=True,text=True,timeout=120,env=e); return p.returncode,p.stdout,p.stderr
def totals(out):
 m=re.search(r"files=(\d+) unique_files=(\d+) dirs=(\d+) symlinks=(\d+) others=(\d+) skipped=(\d+) zero_byte_files=(\d+)",out)
 b=re.search(r"total_unique=.*?(\d+) bytes\)",out); a=re.search(r"total_apparent=.*?(\d+) bytes\)",out)
 return (tuple(map(int,m.groups())),int(b.group(1)),int(a.group(1))) if m and b and a else None
def jdoc(out):
 try: return json.loads(out)
 except Exception: return {}
def finish():
 np=sum(s=="PASS" for _,s,_ in checks); nf=sum(s=="FAIL" for _,s,_ in checks); npend=sum(s=="PENDING" for _,s,_ in checks)
 lines=["# Sprint 7 QA results","",f"**{np} PASS, {nf} FAIL, {npend} PENDING**","","| Check | Status | Detail |","|---|---|---|"]
 lines+=[f"| {n} | {s} | {d.replace('|','/')} |" for n,s,d in checks]
 RESULTS.write_text("\n".join(lines)+"\n"); print(f"\n{np} PASS, {nf} FAIL, {npend} PENDING -> {RESULTS}")
 return 1 if nf else 0
def main():
 if not BIN.exists(): record("binary exists","FAIL",str(BIN)); return finish()
 record("binary exists","PASS",f"{BIN.stat().st_size} bytes")
 with tempfile.TemporaryDirectory() as td:
  t=Path(td); (t/"big.iso").write_bytes(b"x"*5000); (t/"sub").mkdir()
  (t/"sub"/"small.iso").write_bytes(b"y"*100); (t/"notes.txt").write_bytes(b"z"*2000); (t/"empty").write_bytes(b"")
  hard=sym=True
  try: os.link(t/"big.iso",t/"big-hard.iso")
  except OSError: hard=False
  try: os.symlink(t/"sub",t/"linkdir")
  except OSError: sym=False
  # ground truth: files 5 unique 4, dirs 1, symlinks 1, unique 7100, apparent 12100
  exp=((5,4,1,1,0,0,1),7100,12100) if hard and sym else None
  rc,out,err=run(["scan",str(t),"--top","10"]); base=totals(out)
  record("standard totals vs ground truth","PASS" if rc==0 and (exp is None or base==exp) else "FAIL",f"rc={rc} totals={base} expected={exp}")
  # ---- fast ----
  rc_f,out_f,err_f=run(["scan",str(t),"--top","10","--fast"])
  rc_j,out_j,err_j=run(["scan",str(t),"--top","10","--fast","--json"])
  sc=jdoc(out_j).get("scan",{}); mode,eng=sc.get("mode"),sc.get("engine")
  alloc,elev=sc.get("allocated_source"),sc.get("elevated")
  live=(mode=="fast")
  record("MFT helper live","PASS" if live else "PENDING",
   f"mode={mode} engine={eng}" + ("" if live else "; honest fallback here (Linux/non-admin/non-NTFS), strict on Windows admin NTFS"))
  if live:
   record("fast labels truthful","PASS" if eng=="mft" and alloc=="mft" and elev is True and not err_j.strip() else "FAIL",
    f"engine={eng} allocated_source={alloc} elevated={elev} stderr={err_j.strip()[:80]!r}")
  else:
   record("fast fallback labels truthful","PASS" if mode=="standard" and eng=="walk" and alloc!="mft" and elev is False else "FAIL",
    f"mode={mode} engine={eng} allocated_source={alloc} elevated={elev} (never fake fast/mft)")
   record("fast fallback notice+exit","PASS" if rc_f==0 and re.search(r"fast|MFT|Standard",err_f,re.I) and "disable" not in err_f.lower() else "FAIL",
    f"rc={rc_f} stderr={err_f.strip()[:140]!r}")
   rc_u,out_u,err_u=run(["scan",str(t),"--fast","--lang","ur","--top","3"])
   record("fast fallback notice ur","PASS" if rc_u==0 and "Tez scan" in err_u and "Aam scan" in err_u else "FAIL",f"rc={rc_u} stderr={err_u.strip()[:120]!r}")
  record("fast parity vs standard","PASS" if rc_f==0 and totals(out_f)==base else "FAIL",f"fast={totals(out_f)} standard={base}")
  record("fast json pure+schema","PASS" if rc_j==0 and jdoc(out_j).get("schema")=="faisladisk.export/1" else "FAIL",f"rc={rc_j} schema={jdoc(out_j).get('schema')}")
  rc_c,out_c,err_c=run(["scan",str(t),"--fast","--standard"])
  record("fast+standard conflict","PASS" if rc_c==2 and "fast" in err_c.lower() else "FAIL",f"rc={rc_c} {err_c.strip()[:100]}")
  for cmd in ["largest","types"]:
   rc_x,out_x,err_x=run([cmd,str(t),"--fast","--json"]); dx=jdoc(out_x); sx=dx.get("scan",dx)
   # NOTE: types JSON is flat (top-level mode/engine, own schema); scan/largest/search nest under scan{}
   record(f"{cmd} --fast","PASS" if rc_x==0 and sx.get("mode") in ("standard","fast") and sx.get("engine") else "FAIL",
    f"rc={rc_x} mode={sx.get('mode')} engine={sx.get('engine')}")
  rc_b,out_b,err_b=run(["bench",str(t),"--runs","3","--fast"])
  record("bench --fast","PASS" if rc_b==0 and "median_ms=" in out_b else "FAIL",f"rc={rc_b} {(err_b or out_b).strip()[-100:]}")
  rc_h,out_h,err_h=run(["--elevated-helper"])
  if "unknown command" in err_h:
   record("elevated helper entry","PENDING","--elevated-helper unknown command; helper wiring not in binary yet")
  else:
   record("elevated helper entry","PASS" if rc_h==2 else "FAIL",f"rc={rc_h} bad-args must exit 2, never run: {(err_h or out_h).strip()[:100]}")
  # ---- FAISLADISK_DEBUG diagnostics (stage+code only, no paths/nonce) ----
  rc_d,out_d,err_d=run(["scan",str(t),"--fast"],env={"FAISLADISK_DEBUG":"1"})
  dbg=[l for l in err_d.splitlines() if l.startswith("faisladisk-debug ")]
  record("debug env emits stage lines","PASS" if rc_d==0 and dbg and all(re.fullmatch(r"faisladisk-debug stage=[a-z_]+ (win32_error|value)=\d+",l) for l in dbg) else "FAIL",
   f"rc={rc_d} debug={dbg[:4]}")
  record("debug lines leak no path/nonce","PASS" if dbg and str(t) not in "\n".join(dbg) and "pipe" not in "\n".join(dbg) else "FAIL",
   "debug lines carry stage+code/count only")
  rc_n,out_n,err_n=run(["scan",str(t),"--fast"],env={"FAISLADISK_DEBUG":"0"})
  record("debug off by default","PASS" if "faisladisk-debug" not in err_n else "FAIL","no debug lines without FAISLADISK_DEBUG=1")
  # Regression: main must pass full argv incl. --elevated-helper to
  # helper_run (stripping it made every elevated helper exit 2).
  # Valid argv off-Windows exits 8; on Windows it would try the pipe,
  # so only assert the exact code off-Windows.
  if sys.platform != "win32":
   rc_v,_,_=run(["--elevated-helper","--pipe",r"\\.\pipe\faisladisk-mft-000102030405060708090a0b0c0d0eff","--volume","12345678-1234-1234-1234-123456789abc","--nonce","000102030405060708090a0b0c0d0eff","--mode","mft"])
   record("helper valid argv reaches helper_run","PASS" if rc_v==8 else "FAIL",f"rc={rc_v} expected 8 not-windows (2 = argv stripped/bad)")
  # ---- search ----
  rc,out,err=run(["search",str(t),"iso","--json"]); d=jdoc(out); s=d.get("scan",{})
  # big.iso + big-hard.iso (apparent) + small.iso = 3 matched, 10100 bytes
  exp_m,exp_b=(3,10100) if hard else (2,5100)
  record("search bare-word json","PASS" if rc==0 and d.get("view")=="search" and s.get("matched")==exp_m and s.get("matched_bytes")==exp_b and len(d.get("rows",[]))==exp_m else "FAIL",
   f"rc={rc} matched={s.get('matched')} bytes={s.get('matched_bytes')} expected {exp_m}/{exp_b}")
  record("search rows sorted+verdict","PASS" if [r["logical_bytes"] for r in d.get("rows",[])]==sorted((r["logical_bytes"] for r in d.get("rows",[])),reverse=True) and all(r.get("verdict") for r in d.get("rows",[])) else "FAIL",
   str([(r["path"].rsplit('/',1)[-1],r["logical_bytes"],r.get("verdict")) for r in d.get("rows",[])]))
  rc,out,err=run(["search",str(t),"*.txt"])
  record("search glob","PASS" if rc==0 and "notes.txt" in out and "big.iso" not in out else "FAIL",f"rc={rc} {out.splitlines()[1] if len(out.splitlines())>1 else out[:80]}")
  rc,out,err=run(["search",str(t),"iso","--min-size","1KB","--json"]); s=jdoc(out).get("scan",{})
  record("search --min-size","PASS" if rc==0 and s.get("matched")==exp_m-1 else "FAIL",f"rc={rc} matched={s.get('matched')} expected {exp_m-1} (small.iso filtered)")
  rc,out,err=run(["search",str(t),"iso","--exclude","*/sub/*","--json"]); s=jdoc(out).get("scan",{})
  record("search --exclude","PASS" if rc==0 and s.get("matched")==exp_m-1 else "FAIL",f"rc={rc} matched={s.get('matched')} expected {exp_m-1}")
  rc,out,err=run(["search",str(t),"zzz"])
  record("search zero-match exit 0","PASS" if rc==0 and "Nothing matched" in out else "FAIL",f"rc={rc} {out.splitlines()[1] if len(out.splitlines())>1 else out[:80]}")
  rc,out,err=run(["search",str(t),"iso","--older-than","90d"])
  record("search --older-than honest","PASS" if rc==0 and ("unavailable" in out or "matched" in out.lower()) else "FAIL",f"rc={rc} {out.strip().splitlines()[1][:110] if len(out.strip().splitlines())>1 else out[:80]}")
  rc,out,err=run(["search",str(t),"iso","--fast","--json"]); s=jdoc(out).get("scan",{})
  record("search --fast parity","PASS" if rc==0 and s.get("matched")==exp_m and s.get("mode") in ("standard","fast") else "FAIL",f"rc={rc} matched={s.get('matched')} mode={s.get('mode')}")
  rc,out,err=run(["search",str(t),"iso","--lang","ur"])
  record("search ur","PASS" if rc==0 and ("Jaanch lein" in out or "cheezein" in out) else "FAIL",f"rc={rc} {out.splitlines()[0][:90] if out else err[:90]}")
  for args,name in [(["search",str(t)],"no pattern"),(["search",str(t),""],"empty pattern"),
                    (["search",str(t),"iso","--min-size","abc"],"bad min-size"),
                    (["search",str(t),"iso","--older-than","xyz"],"bad older-than"),
                    (["search","/nonexistent-fd-qa","iso"],"bad path")]:
   rc,out,err=run(args)
   record(f"search error: {name}","PASS" if rc==2 and err.strip() else "FAIL",f"rc={rc} {(err or out).strip()[:90]}")
  # ---- doctor ----
  rc,out,err=run(["doctor"])
  facts=all(k in out for k in ["OS:","CPU:","Logical CPUs:","Admin","Drive"])
  record("doctor facts","PASS" if rc==0 and facts and "Blood 0.0.25" in out else "FAIL",f"rc={rc} lines={len(out.splitlines())}")
  record("doctor honest unknown","PASS" if rc==0 and ("unknown" in out or "Admin rights: yes" in out or "Admin rights: no" in out) else "FAIL",
   [l for l in out.splitlines() if "Admin" in l or "Drive" in l].__str__()[:130])
  record("doctor no username leak","PASS" if os.environ.get("USER","") not in out or not os.environ.get("USER") else "FAIL","username absent from doctor output")
  rc,out,err=run(["doctor","--lang","ur"])
  record("doctor ur","PASS" if rc==0 and "ye PC" in out and "na-maloom" in out or (rc==0 and "ye PC" in out) else "FAIL",f"rc={rc} {out.splitlines()[0] if out else err[:80]}")
  for args,name in [(["doctor","extra"],"path arg"),(["doctor","--json"],"json flag"),(["doctor","--lang","xx"],"bad lang")]:
   rc,out,err=run(args)
   record(f"doctor error: {name}","PASS" if rc==2 else "FAIL",f"rc={rc} {(err or out).strip()[:90]}")
 return finish()
if __name__=="__main__": sys.exit(main())
