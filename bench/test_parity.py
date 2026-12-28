import copy,sys; sys.path.insert(0,'bench')
from parity import compare
def doc(alloc=1000000,src='dir-enum-extd',items=10000):
    return {'schema':'faisladisk.export/1','scan':{'items_scanned':items,'items_skipped':0,'hardlink_duplicates':0,'reparse_leaves':0,'cloud_placeholders':0,'drive':{'used_bytes':900000},'allocated_source':src,'unique_allocated_bytes':alloc},
    'rows':[{'path':f'C:/f{i}','allocated_bytes':1000-i,'logical_bytes':900-i} for i in range(25)]}
def run(a,b): return compare(a,b)
# identical pass
c,p,f=run(doc(),doc()); assert not f and not p
# count within 0.1% pass, beyond fail
assert not run(doc(),doc(items=10005))[2]
assert run(doc(),doc(items=10100))[2]
# allocated within 0.05% pass, beyond fail
assert not run(doc(),doc(alloc=1000400))[2]
assert run(doc(),doc(alloc=1001000))[2]
# unknown allocated pending not fail
c,p,f=run(doc(src='unknown',alloc=0),doc()); assert p and not f
# top mismatch fail
b=doc(); b['rows'][0]['path']='C:/other'; assert run(doc(),b)[2]
print('test_parity: 7/7 pass')
