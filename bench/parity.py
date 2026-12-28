#!/usr/bin/env python3
"""Parity gate: compare two faisladisk.export/1 JSON exports.

Tolerances (bench/BENCHMARK.md): counts within 0.1%, allocated within
0.05%, top-20 rows identical set (near-ties documented). Allocated check
is PENDING (exit 2) when either side allocated_source=unknown — never
fabricate a pass. Exit 0 pass, 1 fail, 2 pending/bad input.
"""
import json, sys, argparse

def load(p):
    d=json.load(open(p,encoding='utf-8'))
    assert d.get('schema')=='faisladisk.export/1', f"{p}: bad schema"
    return d

def rel(a,b): return 0.0 if a==b==0 else abs(a-b)/max(a,b)

def compare(A,B,count_tol=0.001,alloc_tol=0.0005,top=20):
    checks=[]; pending=False
    sa,sb=A['scan'],B['scan']
    for k in ('items_scanned','items_skipped','hardlink_duplicates','reparse_leaves','cloud_placeholders'):
        a,b=sa.get(k,0),sb.get(k,0); ok=rel(a,b)<=count_tol
        checks.append((k,a,b,rel(a,b),ok))
    # logical used bytes
    a,b=sa['drive']['used_bytes'],sb['drive']['used_bytes']
    checks.append(('used_bytes(logical)',a,b,rel(a,b),rel(a,b)<=alloc_tol))
    # allocated
    if sa.get('allocated_source')=='unknown' or sb.get('allocated_source')=='unknown':
        pending=True; checks.append(('unique_allocated_bytes',sa.get('unique_allocated_bytes'),sb.get('unique_allocated_bytes'),None,None))
    else:
        a,b=sa['unique_allocated_bytes'],sb['unique_allocated_bytes']
        checks.append(('unique_allocated_bytes',a,b,rel(a,b),rel(a,b)<=alloc_tol))
    # top rows by allocated if known else logical
    key='allocated_bytes' if not pending else 'logical_bytes'
    ta=sorted(A['rows'],key=lambda r:-r[key])[:top]
    tb=sorted(B['rows'],key=lambda r:-r[key])[:top]
    pa={r['path'] for r in ta}; pb={r['path'] for r in tb}
    # near-tie: differing paths whose size within 0.1% of cutoff are excused
    def cutoff(t): return t[-1][key] if t else 0
    ca,cb=cutoff(ta),cutoff(tb)
    def excused(paths,rows,cut):
        m={r['path']:r[key] for r in rows}
        return all(rel(m[p],cut)<=0.001 for p in paths)
    only_a,only_b=pa-pb,pb-pa
    top_ok = (not only_a and not only_b) or (excused(only_a,ta,cb) and excused(only_b,tb,ca))
    checks.append((f'top{top}_paths({key})',sorted(only_a),sorted(only_b),None,top_ok))
    failed=[c for c in checks if c[4] is False]
    return checks,pending,failed

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('a'); ap.add_argument('b')
    ap.add_argument('--count-tol',type=float,default=0.001)
    ap.add_argument('--alloc-tol',type=float,default=0.0005)
    ap.add_argument('--top',type=int,default=20)
    ap.add_argument('--json',action='store_true')
    x=ap.parse_args()
    try: A,B=load(x.a),load(x.b)
    except Exception as e: print(f'ERROR {e}'); return 2
    checks,pending,failed=compare(A,B,x.count_tol,x.alloc_tol,x.top)
    if x.json:
        print(json.dumps({'pending':pending,'failed':[c[0] for c in failed],
          'checks':[{'name':c[0],'a':c[1],'b':c[2],'rel_diff':c[3],'ok':c[4]} for c in checks]},indent=2))
    else:
        for name,a,b,r,ok in checks:
            st='PENDING' if ok is None else ('PASS' if ok else 'FAIL')
            print(f"{st} {name}: {a} vs {b}" + (f" rel={r:.6f}" if r is not None else ""))
        print('PARITY', 'FAIL' if failed else ('PENDING allocated unknown' if pending else 'PASS'))
    return 1 if failed else (2 if pending else 0)

if __name__=='__main__': sys.exit(main())
